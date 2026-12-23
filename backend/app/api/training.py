"""Trening (etap 4, 25.11.2026): plan AMP 2027 przeniesiony ze starego pliku HTML.

Wszystko liczy serwer (`app/core/season.py`, `app/core/training.py`): daty sesji, ciężary
z TM, talerze, e1RM, status sesji, „ostatnio" i sugestie TM. Telefon wyświetla i zbiera
wpisy. Zapisy wpisów i sesji są idempotentne (PUT z kluczem sesji i indeksem ćwiczenia),
bo mogą czekać w kolejce offline (AGENTS.md, zasada 5).
"""

import datetime as dt
import re
from collections.abc import Mapping
from functools import cached_property
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import current_user_id, require_user
from app.core import meet, progression
from app.core import season as core
from app.core.technique import result_headline
from app.core.training import attempts_for, round_to_step
from app.core.warmup import warmup_for
from app.db.models import (
    Plan,
    PlanSettings,
    SessionLog,
    SessionMove,
    SetLog,
    TechniqueResult,
    TrainingSettings,
    utcnow,
)
from app.db.session import get_db

router = APIRouter(prefix="/api/training", tags=["training"], dependencies=[Depends(require_user)])

# Klucz sesji ze starego pliku: tydzień (z „b" dla powtórki) i kod dnia.
SESSION_KEY = re.compile(r"^t\d{2}b?-[A-Z0-9]{1,8}$")
LIFT_NAMES = {"S": "przysiad", "B": "ława", "D": "martwy"}


# ---------------------------------------------------------------- kontrakt


class EntryIn(BaseModel):
    """Wpis jednego ćwiczenia sesji (jak w starym pliku: jeden na ćwiczenie)."""

    kg: float | None = Field(default=None, ge=0, le=1000)
    reps: float | None = Field(default=None, ge=0, le=1000)  # akcesoria: także minuty
    rpe: float | None = Field(default=None, ge=0, le=10)
    done: bool = False
    ok: Literal["y", "n"] | None = None  # podejście zaliczone albo spalone


class EntryOut(EntryIn):
    pass


class SessionIn(BaseModel):
    gym: str | None = Field(default=None, max_length=64)
    bodyweight: float | None = Field(default=None, gt=20, lt=400)
    note: str | None = Field(default=None, max_length=5000)


class MoveIn(BaseModel):
    """Przełożenie treningu: nowy dzień. Data z planu cofa przełożenie."""

    date: dt.date


class EquipmentIn(BaseModel):
    """Sprzęt na siłowni i wybór siłowni. Brak pola = bez zmiany (zapisy z kolejki offline
    sprzed 18.12.2026 mają tylko talerze i zaciski)."""

    plates_25: bool | None = None  # bez talerzy 25 kg liczymy od 20 kg
    collars: bool | None = None  # zaciski 2 × 2,5 kg
    track_gym: bool | None = None  # różne siłownie (ustawienie użytkownika, nie planu)


class EquipmentOut(BaseModel):
    plates_25: bool
    collars: bool
    track_gym: bool  # także bez planu
    has_plan: bool
    plan_name: str | None = None  # wgrany plan (Profil pokazuje go przy imporcie)


class LastOut(BaseModel):
    kg: float
    reps: float | None
    rpe: float | None
    date: dt.date  # kiedy zapisano (jak w starym pliku), a bez znacznika: data sesji
    gym: str


class VideoBrief(BaseModel):
    """Ostatnia zapisana analiza wideo przy tym ćwiczeniu (09.12.2026), bez miniatur."""

    id: str
    summary: str
    headline: str
    analyzed_at: dt.datetime


class WarmupOut(BaseModel):
    kg: float
    reps: int
    plates: list[float]  # na stronę; pusty = pusta sztanga


class HintOut(BaseModel):
    """Podwójna progresja: add | reps | hold | reduce (`core.progression`)."""

    kind: Literal["add", "reps", "hold", "reduce"]
    kg: float
    reps: int
    text: str


class ExerciseOut(BaseModel):
    index: int
    name: str
    lift: str | None
    kind: str  # sets | single | acc | att
    tier: str  # main | var | acc
    sets: int | None
    reps: str | None  # liczba dla bojów, tekst dla akcesoriów („10/str.")
    percent_tm: float | None
    rpe: str | None  # tekst, bo bywa zakresem („8.5-9")
    weight_hint: str | None
    attempt: int | None
    cue: str | None
    load: float | None  # ciężar z planu (z TM albo stały)
    plates: list[float] | None  # talerze na stronę dla `load`
    entry: EntryOut
    e1rm: float | None  # z wpisu, zaokrąglony do 2,5 kg
    last: LastOut | None  # akcesoria: ostatni wpis tego ćwiczenia
    video: VideoBrief | None = None  # boje: ostatnia zapisana analiza wideo
    # Rozgrzewka pod ciężar z planu: pierwsze ćwiczenie boju w sesji (09.12.2026).
    warmup: list[WarmupOut] | None = None
    # Plan ogólny (etap 7): partia mięśniowa i podpowiedź progresji z ostatniego wyniku.
    muscle_group: str | None = None
    muscle_label: str | None = None
    progression: HintOut | None = None


class ThirdHint(BaseModel):
    """Trzecie podejście po drugim: failed | rules | need_rpe | limit | next."""

    kind: Literal["failed", "rules", "need_rpe", "limit", "next"]
    kg: float | None = None
    rpe: float | None = None


class SheetLift(BaseModel):
    lift: str
    max: float  # maks do podejść (zaokrąglony do 2,5 kg)
    from_singles: bool  # z singli albo z TM fazy zastępczej
    fallback_phase: int
    first: float
    second: float
    third: tuple[float, float]  # przedział trzeciego podejścia
    hint: ThirdHint


class SheetOut(BaseModel):
    """Arkusz podejść na teście albo zawodach: plan, podpowiedzi i wynik."""

    context: Literal["test", "meet"]
    lifts: list[SheetLift]
    best: dict[str, float | None]
    total: float | None
    gl: float | None
    bodyweight: float


class SessionOut(BaseModel):
    key: str
    code: str
    title: str
    date: dt.date
    minutes: int | None
    days_before_meet: int | None
    holiday: str | None
    note: str | None  # wskazówka z planu
    status: Literal["none", "part", "done"]
    gym: str | None
    bodyweight: float | None
    log_note: str | None  # notatka użytkownika
    exercises: list[ExerciseOut]
    sheet: SheetOut | None = None  # tylko sesje z podejściami
    moved_from: dt.date | None = None  # data z planu, gdy trening jest w innym dniu
    pushed: bool = False  # przesunięty, bo przełożono wcześniejszy trening


class TmSuggestion(BaseModel):
    lift: str
    kg: float


class BannerOut(BaseModel):
    """Pierwszy tydzień nowej fazy: obecne TM i podpowiedź z dziennika."""

    phase_name: str
    suggestions: list[TmSuggestion]


class WeekOut(BaseModel):
    index: int
    n: int
    key: str
    block_name: str
    focus: str | None
    start: dt.date
    end: dt.date
    repeat_of: int | None
    phase: int
    tm: dict[str, float]
    banner: BannerOut | None
    sessions: list[SessionOut]
    gyms: list[str]  # znane siłownie, od ostatnio odwiedzonej
    # Różne siłownie (Profil). Domyślnie True: stara kopia w pamięci telefonu bez tego pola
    # zachowuje się jak dotąd, więc bez podbijania CACHE_VERSION.
    track_gym: bool = True


class WeekSummary(BaseModel):
    index: int
    n: int
    key: str
    block_name: str
    plate: int | None  # kolor krążka na osi sezonu
    label: str | None  # TEST | AMP
    start: dt.date
    end: dt.date
    repeat_of: int | None
    done: int
    total: int
    holidays: list[str]  # święta w dniach treningowych tego tygodnia


class Countdown(BaseModel):
    days: int  # 0 = dziś
    label: str


class Position(BaseModel):
    week: int
    day: int
    rest: bool  # dziś wolne, pokazany najbliższy trening


class SeasonGroup(BaseModel):
    """Opis części sezonu (np. jesień do testu) z pliku planu."""

    title: str
    text: str
    last_week: int | None = None  # ostatni tydzień tej części; brak = do końca


class SeasonOut(BaseModel):
    plan_name: str | None  # None: planu jeszcze nie wgrano
    plan_id: int | None = None
    mode: Literal["powerlifting", "general"] = "powerlifting"
    headline: str | None
    countdowns: list[Countdown]
    position: Position | None
    current_week: int | None
    weeks: list[WeekSummary]
    groups: list[SeasonGroup] = []


class ImportIn(BaseModel):
    """Plan z pliku i (opcjonalnie) dziennik oraz ustawienia ze starego pliku HTML."""

    plan: dict[str, Any]
    settings: dict[str, Any] | None = None
    logs: dict[str, Any] | None = None


class ImportOut(BaseModel):
    plan_name: str
    weeks: int
    sessions: int
    imported_sessions: int
    skipped: list[str]
    plan_id: int | None = None
    created: bool = False  # nowy plan obok poprzednich (inna nazwa niż wgrane plany)


class PlanSummary(BaseModel):
    """Plan na liście w przełączniku (etap 7)."""

    id: int
    name: str
    mode: Literal["powerlifting", "general"]
    source: Literal["import", "preset", "ai", "manual"]
    is_active: bool
    created_at: dt.datetime
    weeks: int
    sessions: int
    done: int  # sesje zrobione w całości
    start: dt.date | None
    end: dt.date | None


class PlansOut(BaseModel):
    plans: list[PlanSummary]


class GroupVolumeOut(BaseModel):
    group: str
    label: str
    done: int
    planned: int


class WeekVolumeOut(BaseModel):
    index: int
    n: int
    key: str
    start: dt.date
    end: dt.date
    groups: list[GroupVolumeOut]


class RecordOut(BaseModel):
    name: str
    group: str | None
    label: str | None
    kg: float
    reps: int | None
    date: dt.date


class ProgressOut(BaseModel):
    """Postęp w planie: serie na partię w tygodniach i rekordy ćwiczeń (etap 7)."""

    current_week: int | None
    weeks: list[WeekVolumeOut]
    records: list[RecordOut]


# ---------------------------------------------------------------- dane


def active_plan(db: Session, user_id: int) -> Plan | None:
    """Aktywny plan konta (etap 7). Bez znacznika aktywności: najstarszy niezarchiwizowany."""
    return db.scalars(
        select(Plan)
        .where(Plan.user_id == user_id, Plan.archived_at.is_(None))
        .order_by(Plan.is_active.desc(), Plan.id)
        .limit(1)
    ).first()


class Loaded:
    """Plan, ustawienia i dziennik w kształcie, którego używa `app.core.season`.

    Domyślnie aktywny plan konta; inne plany i ich dzienniki zostają w bazie nietknięte.
    Dziennik, TM, przełożenia i analizy należą do konta przez plan (`plan.user_id`).
    """

    def __init__(self, db: Session, user_id: int, plan: Plan | None = None):
        self._db = db
        self.user_id = user_id
        if plan is not None and plan.user_id != user_id:
            raise HTTPException(404, "Nie ma takiego planu.")
        plan = plan or active_plan(db, user_id)
        if plan is None:
            raise HTTPException(404, "Plan treningowy nie jest jeszcze wgrany.")
        self.plan_row = plan
        self.plan: Mapping = plan.data
        self.mode = core.plan_mode(self.plan)
        self.settings = db.get(PlanSettings, plan.id) or PlanSettings(
            plan_id=plan.id, tm={}, adj={}, collars=False
        )
        meta = self.plan["meta"]
        default_meet = meta.get("default_meet_date")
        # Plan ogólny nie ma zawodów: bez daty nie ma odliczania, tygodnia startowego ani limitu.
        self.meet: dt.date | None = (
            None
            if self.mode == "general"
            else self.settings.meet_date
            or (dt.date.fromisoformat(default_meet) if default_meet else None)
        )
        # Kalendarz z planu (do sprawdzania przełożeń) i z przełożeniami (wszystko inne).
        self.planned_season = core.build_season(self.plan, self.meet, self.settings.adj)
        self.moves = {
            m.session_key: m.date
            for m in db.scalars(select(SessionMove).where(SessionMove.plan_id == plan.id))
        }
        self.season = core.apply_moves(self.planned_season, self.moves)
        self.logs: dict[str, dict] = {}
        for log in db.scalars(select(SessionLog).where(SessionLog.plan_id == plan.id)):
            self.logs[log.session_key] = {
                "entries": {},
                "gym": log.gym,
                "bodyweight": log.bodyweight,
                "note": log.note,
                "at": log.updated_at,
            }
        for row in db.scalars(select(SetLog).where(SetLog.plan_id == plan.id)):
            log = self.logs.setdefault(row.session_key, {"entries": {}, "at": None})
            log["entries"][row.ex_index] = _entry_dict(row)

    @cached_property
    def videos(self) -> dict[tuple[str, int], VideoBrief]:
        """Ostatnia zapisana analiza wideo przy każdym ćwiczeniu (bez miniatur)."""
        rows = self._db.execute(
            select(
                TechniqueResult.id,
                TechniqueResult.session_key,
                TechniqueResult.ex_index,
                TechniqueResult.lift,
                TechniqueResult.summary,
                TechniqueResult.reps,
                TechniqueResult.analyzed_at,
            )
            .where(TechniqueResult.plan_id == self.plan_row.id)
            .order_by(TechniqueResult.analyzed_at)
        )
        return {
            (r.session_key, r.ex_index): VideoBrief(
                id=str(r.id),
                summary=r.summary,
                headline=result_headline(r.lift, r.reps)[1],
                analyzed_at=r.analyzed_at,
            )
            for r in rows
        }

    @cached_property
    def gyms(self) -> list[str]:
        return core.known_gyms(self.season, self.logs)

    @cached_property
    def track_gym(self) -> bool:
        return tracks_gym(self._db, self.user_id)

    @cached_property
    def points(self) -> list[core.LiftPoint]:
        return core.lift_points(self.season, self.logs)

    def default_bodyweight(self, context: str) -> float:
        defaults = (self.plan.get("attempts") or {}).get("default_bodyweight") or {}
        weight_class = (self.plan.get("meta") or {}).get("weight_class_kg")
        return float(defaults.get(context) or weight_class or meet.DEFAULT_BODYWEIGHT)

    def context_max(self, context: str, lift: str) -> tuple[float, bool, int]:
        """Maks do podejść: (wartość, czy z singli, faza zastępcza)."""
        attempts = self.plan.get("attempts") or {}
        weeks = (attempts.get("context_weeks") or {}).get(context) or []
        phase = int((attempts.get("fallback_phase") or {}).get(context) or 1)
        value, from_singles = meet.context_max(self.points, weeks, self.tm(phase, lift), lift)
        return value, from_singles, phase

    def tm(self, phase: int, lift: str) -> float:
        """TM fazy; plan bez maksów (ogólny) ma 0, więc ciężar z procentu się nie liczy."""
        if not isinstance(self.plan.get("training_max"), Mapping):
            return 0.0
        return core.tm_value(self.plan, self.settings.tm, phase, lift)

    @property
    def general(self) -> bool:
        return self.mode == "general"

    def slot(self, key: str) -> core.SessionSlot:
        for slot in core.all_sessions(self.season):
            if slot.key == key:
                return slot
        raise HTTPException(404, f"Nie ma sesji {key} w planie.")


def load_or_none(db: Session, user_id: int) -> Loaded | None:
    """Jak `Loaded`, ale bez błędu, gdy planu jeszcze nie wgrano."""
    plan = active_plan(db, user_id)
    return Loaded(db, user_id, plan) if plan is not None else None


def _entry_dict(row: SetLog) -> dict:
    out: dict[str, Any] = {"kg": row.kg, "reps": row.reps, "rpe": row.rpe}
    if row.done:
        out["done"] = True
    if row.ok:
        out["ok"] = row.ok
    return out


def _text(value: object) -> str | None:
    return None if value is None else str(value)


def _warmup_indexes(exercises: list) -> set[int]:
    """Pierwsze ćwiczenie każdego boju w sesji (serie albo singiel): przed nim rozgrzewka."""
    first: dict[str, int] = {}
    for i, ex in enumerate(exercises):
        if ex.get("lift") in core.LIFTS and ex.get("kind") in ("sets", "single"):
            first.setdefault(ex["lift"], i)
    return set(first.values())


def _exercise_out(
    data: Loaded,
    week: core.WeekSlot,
    slot: core.SessionSlot,
    i: int,
    ex,
    warm: bool = False,
) -> dict:
    entries = (data.logs.get(slot.key) or {}).get("entries") or {}
    entry = entries.get(i) or {}
    lift = ex.get("lift")
    load = core.planned_load(ex, data.tm(week.phase, lift) if lift else 0.0)
    if load is not None and load <= 0:  # procent TM w planie bez maksów
        load = None
    e1 = core.entry_e1rm(ex, entry)
    last = hint = None
    if ex.get("kind") == "acc" or data.general:
        # Jedna siłownia: ostatni wynik bez względu na klub i bez nazwy klubu na karcie.
        gym = ""
        if data.track_gym:
            gym = (data.logs.get(slot.key) or {}).get("gym") or (data.gyms[0] if data.gyms else "")
        found = core.last_result(data.season, data.logs, ex["name"], gym, slot)
        if found:
            last = LastOut(
                kg=found["kg"],
                reps=found["reps"],
                rpe=found["rpe"],
                date=found["shown"],
                gym=found["gym"] if data.track_gym else "",
            )
        if data.general and (h := progression.progression_hint(ex, found)):
            hint = HintOut(kind=h.kind, kg=h.kg, reps=h.reps, text=h.text)
    group = progression.muscle_group(ex, data.plan)
    cue = ((data.plan.get("exercises") or {}).get(ex["name"]) or {}).get("cue")
    largest = 25 if data.settings.plates_25 is not False else 20
    warmup = (
        [
            WarmupOut(kg=w.kg, reps=w.reps, plates=w.plates)
            for w in warmup_for(load, lift, data.settings.collars, largest)
        ]
        if warm and load is not None
        else None
    )
    return {
        "index": i,
        "name": ex["name"],
        "lift": lift,
        "kind": ex.get("kind") or "acc",
        "tier": ex.get("tier") or "acc",
        "sets": ex.get("sets") if isinstance(ex.get("sets"), int) else None,
        "reps": _text(ex.get("reps")),
        "percent_tm": ex.get("percent_tm"),
        "rpe": _text(ex.get("rpe")),
        "weight_hint": _text(ex.get("weight_hint")),
        "attempt": ex.get("attempt"),
        # Wskazówka z planu dla tej pozycji ma pierwszeństwo przed ogólną (jak w starym pliku).
        "cue": ex.get("note") or cue,
        "load": load,
        "plates": (
            core.plates_for(load, data.settings.collars, largest) if load is not None else None
        ),
        "entry": EntryOut(
            kg=core.number(entry.get("kg")),
            reps=core.number(entry.get("reps")),
            rpe=core.number(entry.get("rpe")),
            done=bool(entry.get("done")),
            ok=entry.get("ok") if entry.get("ok") in ("y", "n") else None,
        ),
        "e1rm": round_to_step(e1) if e1 else None,
        "last": last,
        "video": data.videos.get((slot.key, i)) if lift else None,
        "warmup": warmup or None,
        "muscle_group": group,
        "muscle_label": progression.group_label(group),
        "progression": hint,
    }


def _session_out(data: Loaded, week: core.WeekSlot, slot: core.SessionSlot) -> SessionOut:
    log = data.logs.get(slot.key) or {}
    exercises = slot.day.get("exercises") or []
    warm = _warmup_indexes(exercises)
    return SessionOut(
        key=slot.key,
        code=slot.day["code"],
        title=slot.day.get("title") or slot.day["code"],
        date=slot.date,
        minutes=slot.day.get("minutes"),
        days_before_meet=slot.day.get("days_before_meet"),
        holiday=(data.plan.get("holidays") or {}).get(slot.date.isoformat()),
        note=slot.day.get("note"),
        status=core.session_status(exercises, log.get("entries") or {}),
        gym=log.get("gym"),
        bodyweight=log.get("bodyweight"),
        log_note=log.get("note"),
        exercises=[
            ExerciseOut(**_exercise_out(data, week, slot, i, ex, i in warm))
            for i, ex in enumerate(exercises)
        ],
        sheet=_sheet(data, slot) if any(e.get("kind") == "att" for e in exercises) else None,
        moved_from=slot.moved_from,
        pushed=slot.pushed,
    )


def _sheet(data: Loaded, slot: core.SessionSlot) -> SheetOut:
    """Arkusz podejść (`renderSheet`): plan z maksu, trzecie po drugim, wynik i GL."""
    context: Literal["test", "meet"] = "test" if slot.day["code"] == "TEST" else "meet"
    exercises = slot.day.get("exercises") or []
    log = data.logs.get(slot.key) or {}
    entries = log.get("entries") or {}
    lifts = []
    for lift in core.LIFTS:
        value, from_singles, phase = data.context_max(context, lift)
        plan = attempts_for(value, lift)
        second = next(
            (
                i
                for i, e in enumerate(exercises)
                if e.get("kind") == "att" and e.get("lift") == lift and e.get("attempt") == 2
            ),
            None,
        )
        hint = meet.third_hint(entries.get(second) if second is not None else None, lift)
        lifts.append(
            SheetLift(
                lift=lift,
                max=round_to_step(value),
                from_singles=from_singles,
                fallback_phase=phase,
                first=plan["first"],
                second=plan["second"],
                third=plan["third"],
                hint=ThirdHint(**hint),
            )
        )
    result = meet.sheet_result(
        exercises, entries, core.number(log.get("bodyweight")), data.default_bodyweight(context)
    )
    return SheetOut(
        context=context,
        lifts=lifts,
        best=result["best"],
        total=result["total"],
        gl=result["gl"],
        bodyweight=result["bodyweight"],
    )


def _block_name(plan: Mapping, template: Mapping) -> str:
    """Nazwa bloku tygodnia; plan ogólny może nie mieć bloków (wtedy pusto)."""
    block = template.get("block")
    if not block:
        return ""
    return ((plan.get("blocks") or {}).get(block) or {}).get("name") or str(block)


def _banner(data: Loaded, index: int) -> BannerOut | None:
    if data.general:
        return None
    week = data.season[index]
    first = next(i for i, w in enumerate(data.season) if w.phase == week.phase)
    if week.phase <= 1 or first != index:
        return None
    points = core.lift_points(data.season, data.logs)
    suggestions = []
    for lift in core.LIFTS:
        value = core.tm_suggestion(points, week.phase, lift, data.tm(week.phase, lift))
        if value is not None:
            suggestions.append(TmSuggestion(lift=lift, kg=value))
    phase_name = (data.plan.get("phases") or {}).get(str(week.phase)) or f"Faza {week.phase}"
    return BannerOut(phase_name=phase_name, suggestions=suggestions)


def _days_word(n: int) -> str:
    return "dzień" if n == 1 else "dni"


def _short_date(day: dt.date) -> str:
    return f"{day.day}.{day.month:02d}"


def _header(data: Loaded, today: dt.date) -> tuple[str, list[Countdown]]:
    season = data.season
    current = core.current_week(season, today)
    if today < season[0].start:
        line = f"Start {_short_date(season[0].start)}"
    elif current is not None:
        week = season[current]
        line = f"Tydzień {week.n} z {len(season)} · {_block_name(data.plan, week.template)}"
    elif today > season[-1].end:
        line = "Sezon zakończony"
    else:
        line = "Przerwa między blokami"
    countdowns: list[Countdown] = []
    meta = data.plan["meta"]
    if data.general or data.meet is None:
        return line, countdowns
    if meta.get("test_date"):
        test = dt.date.fromisoformat(meta["test_date"])
        days = (test - today).days
        if days > 0:
            countdowns.append(
                Countdown(days=days, label=f"{_days_word(days)} do testu {_short_date(test)}")
            )
        elif days == 0:
            countdowns.append(Countdown(days=0, label="test"))
    days = (data.meet - today).days
    confirmed = data.settings.meet_date is not None and data.meet.isoformat() != meta.get(
        "default_meet_date"
    )
    when = _short_date(data.meet) if confirmed else f"ok. {_short_date(data.meet)}"
    if days > 0:
        countdowns.append(Countdown(days=days, label=f"{_days_word(days)} do zawodów ({when})"))
    elif days == 0:
        countdowns.append(Countdown(days=0, label="zawody"))
    return line, countdowns


# ---------------------------------------------------------------- odczyt


@router.get("/season", response_model=SeasonOut)
def get_season(
    today: dt.date, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> SeasonOut:
    """Oś sezonu, nagłówek i sesja do pokazania. `today` to data z telefonu."""
    try:
        data = Loaded(db, user_id)
    except HTTPException as exc:
        if exc.status_code == 404:
            return SeasonOut(
                plan_name=None,
                headline=None,
                countdowns=[],
                position=None,
                current_week=None,
                weeks=[],
            )
        raise
    week, day, rest = core.auto_locate(data.season, data.logs, today, utcnow())
    headline, countdowns = _header(data, today)
    return SeasonOut(
        plan_name=data.plan_row.name,
        plan_id=data.plan_row.id,
        mode=data.mode,
        headline=headline,
        countdowns=countdowns,
        position=Position(week=week, day=day, rest=rest),
        current_week=core.current_week(data.season, today),
        weeks=[
            WeekSummary(
                index=i,
                n=w.n,
                key=w.key,
                block_name=_block_name(data.plan, w.template),
                plate=w.template.get("intensity_plate_kg"),
                label=w.template.get("label"),
                start=w.start,
                end=w.end,
                repeat_of=w.repeat_of,
                done=sum(
                    core.session_status(
                        s.day.get("exercises") or [],
                        (data.logs.get(s.key) or {}).get("entries") or {},
                    )
                    == "done"
                    for s in w.sessions
                ),
                total=len(w.sessions),
                holidays=[
                    name
                    for s in w.sessions
                    if (name := (data.plan.get("holidays") or {}).get(s.date.isoformat()))
                ],
            )
            for i, w in enumerate(data.season)
        ],
        groups=[
            SeasonGroup(**g)
            for g in ((data.plan.get("notes") or {}).get("season") or [])
            if isinstance(g, Mapping) and g.get("title")
        ],
    )


@router.get("/week/{index}", response_model=WeekOut)
def get_week(
    index: int, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> WeekOut:
    data = Loaded(db, user_id)
    if not 0 <= index < len(data.season):
        raise HTTPException(404, "Nie ma takiego tygodnia.")
    week = data.season[index]
    block = (data.plan.get("blocks") or {}).get(week.template.get("block")) or {}
    return WeekOut(
        index=index,
        n=week.n,
        key=week.key,
        block_name=_block_name(data.plan, week.template),
        focus=week.template.get("note") or block.get("focus"),
        start=week.start,
        end=week.end,
        repeat_of=week.repeat_of,
        phase=week.phase,
        tm={} if data.general else {lift: data.tm(week.phase, lift) for lift in core.LIFTS},
        banner=_banner(data, index),
        sessions=[_session_out(data, week, slot) for slot in week.sessions],
        gyms=data.gyms,
        track_gym=data.track_gym,
    )


# ---------------------------------------------------------------- zapis


def _session_row(db: Session, plan_id: int, key: str) -> SessionLog:
    row = db.get(SessionLog, (plan_id, key))
    if row is None:
        row = SessionLog(plan_id=plan_id, session_key=key)
        db.add(row)
    return row


@router.put("/sessions/{key}/entries/{index}", status_code=204)
def put_entry(
    key: str,
    index: int,
    body: EntryIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Wpis ćwiczenia w całości. Pusty wpis usuwa wiersz. Powtórka niczego nie zmienia."""
    data = Loaded(db, user_id)
    slot = data.slot(key)
    if not 0 <= index < len(slot.day.get("exercises") or []):
        raise HTTPException(404, "Nie ma takiego ćwiczenia w tej sesji.")
    plan_id = data.plan_row.id
    row = db.get(SetLog, (plan_id, key, index))
    empty = body.kg is None and body.reps is None and body.rpe is None
    if empty and not body.done and body.ok is None:
        if row is not None:
            db.delete(row)
    else:
        if row is None:
            row = SetLog(plan_id=plan_id, session_key=key, ex_index=index)
            db.add(row)
        row.kg, row.reps, row.rpe = body.kg, body.reps, body.rpe
        row.done, row.ok = body.done, body.ok
    # Znacznik sesji („ostatnio", kolejna sesja po zapisie) zmienia się przy każdym wpisie.
    _session_row(db, plan_id, key).updated_at = utcnow()
    db.commit()
    return Response(status_code=204)


@router.put("/sessions/{key}", status_code=204)
def put_session(
    key: str,
    body: SessionIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Siłownia, masa ciała i notatka sesji w całości."""
    data = Loaded(db, user_id)
    data.slot(key)
    row = _session_row(db, data.plan_row.id, key)
    row.gym = (body.gym or "").strip() or None
    row.bodyweight = body.bodyweight
    row.note = (body.note or "").strip() or None
    row.updated_at = utcnow()
    db.commit()
    return Response(status_code=204)


@router.put("/sessions/{key}/date", status_code=204)
def put_session_date(
    key: str,
    body: MoveIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Przełożenie treningu na inny dzień (08.12.2026). Data z planu cofa przełożenie.

    Zapisuje tylko tę decyzję; kolejne sesje przesuwa kalendarz (`core.apply_moves`).
    Powtórka niczego nie zmienia, więc zapis może czekać w kolejce offline.
    """
    data = Loaded(db, user_id)
    slot = data.slot(key)
    if errors := core.move_errors(data.planned_season, data.moves, key, body.date):
        raise HTTPException(422, " ".join(errors))
    planned = slot.moved_from or slot.date
    row = db.get(SessionMove, (data.plan_row.id, key))
    if body.date == planned:
        if row is not None:
            db.delete(row)
    elif row is None:
        db.add(SessionMove(plan_id=data.plan_row.id, session_key=key, date=body.date))
    else:
        row.date = body.date
    db.commit()
    return Response(status_code=204)


def tracks_gym(db: Session, user_id: int) -> bool:
    """Różne siłownie (Profil). Bez wiersza: jedna siłownia."""
    row = db.get(TrainingSettings, user_id)
    return bool(row and row.track_gym)


@router.get("/equipment", response_model=EquipmentOut)
def get_equipment(
    db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> EquipmentOut:
    plan = active_plan(db, user_id)
    settings = db.get(PlanSettings, plan.id) if plan else None
    return EquipmentOut(
        has_plan=plan is not None,
        plan_name=plan.name if plan else None,
        plates_25=settings.plates_25 if settings else True,
        collars=settings.collars if settings else False,
        track_gym=tracks_gym(db, user_id),
    )


@router.put("/equipment", status_code=204)
def put_equipment(
    body: EquipmentIn, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> Response:
    """Talerze i zaciski aktywnego planu oraz wybór siłowni; pole bez wartości zostaje.
    Powtórka niczego nie zmienia. Wybór siłowni działa też bez planu."""
    if body.track_gym is not None:
        row = db.get(TrainingSettings, user_id)
        if row is None:
            row = TrainingSettings(user_id=user_id)
            db.add(row)
        row.track_gym = body.track_gym
    if body.plates_25 is not None or body.collars is not None:
        plan = active_plan(db, user_id)
        if plan is None:
            if body.track_gym is None:
                raise HTTPException(404, "Najpierw wgraj plan treningowy.")
        else:
            settings = db.get(PlanSettings, plan.id)
            if settings is None:
                settings = PlanSettings(plan_id=plan.id, tm={}, adj={})
                db.add(settings)
            if body.plates_25 is not None:
                settings.plates_25 = body.plates_25
            if body.collars is not None:
                settings.collars = body.collars
    db.commit()
    return Response(status_code=204)


# ---------------------------------------------------------------- import


def _old_entry(raw: object) -> dict | None:
    """Wpis w formacie starego pliku: { kg, reps, rpe, done, ok }."""
    if not isinstance(raw, Mapping):
        return None
    try:
        entry = EntryIn(
            kg=core.number(raw.get("kg")),
            reps=core.number(raw.get("reps")),
            rpe=core.number(raw.get("rpe")),
            done=bool(raw.get("done")),
            ok=raw.get("ok") if raw.get("ok") in ("y", "n") else None,
        )
    except ValueError:
        return None
    return entry.model_dump()


def _old_time(value: object) -> dt.datetime | None:
    try:
        parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


@router.put("/plan", response_model=ImportOut)
def put_plan(
    body: ImportIn, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> ImportOut:
    """Wgrywa plan i opcjonalnie dziennik ze starego pliku HTML; wgrany plan staje się aktywny.

    Plan konta o tej samej nazwie co wgrany wcześniej (niezarchiwizowany) jest aktualizowany
    w miejscu: zostają jego dziennik, TM, przełożenia i analizy wideo (tak działał import
    AMP 2027). Inna nazwa to nowy plan obok poprzednich (etap 7): nic nie jest kasowane.
    Sesje z pliku zastępują te same sesje w bazie; pozostałe zostają. Wymaga sieci,
    więc nie idzie przez kolejkę offline.
    """
    if errors := core.plan_errors(body.plan):
        raise HTTPException(422, " ".join(errors))
    name = str((body.plan.get("meta") or {}).get("name") or "Plan treningowy")[:128]
    plan = db.scalars(
        select(Plan)
        .where(Plan.user_id == user_id, Plan.name == name, Plan.archived_at.is_(None))
        .order_by(Plan.id)
    ).first()
    created = plan is None
    if plan is None:
        plan = Plan(user_id=user_id, name=name, data=body.plan, source="import")
        db.add(plan)
    else:
        plan.data = body.plan
    plan.mode = core.plan_mode(body.plan)
    _activate(db, plan)
    db.flush()
    settings = db.get(PlanSettings, plan.id)
    if settings is None:
        settings = PlanSettings(plan_id=plan.id, tm={}, adj={}, collars=False)
        db.add(settings)
    old = body.settings or {}
    if isinstance(old.get("tm"), Mapping):
        settings.tm = {
            str(phase): {
                lift: float(v)
                for lift, v in values.items()
                if lift in core.LIFTS and isinstance(v, int | float) and v > 0
            }
            for phase, values in old["tm"].items()
            if isinstance(values, Mapping)
        }
    if isinstance(old.get("adj"), Mapping):
        settings.adj = {
            "ins": [k for k in old["adj"].get("ins") or [] if isinstance(k, str)],
            "rem": [k for k in old["adj"].get("rem") or [] if isinstance(k, str)],
        }
    if old.get("meet"):
        try:
            meet = dt.date.fromisoformat(str(old["meet"]))
        except ValueError:
            meet = None
        default = (body.plan.get("meta") or {}).get("default_meet_date")
        settings.meet_date = None if meet is None or meet.isoformat() == default else meet
    if isinstance(old.get("collars"), bool):
        settings.collars = old["collars"]
    db.flush()

    data = Loaded(db, user_id, plan)
    slots = {s.key: s for s in core.all_sessions(data.season)}
    imported, skipped = 0, []
    for key, raw in (body.logs or {}).items():
        slot = slots.get(key)
        if not SESSION_KEY.match(key) or slot is None or not isinstance(raw, Mapping):
            skipped.append(key)
            continue
        count = len(slot.day.get("exercises") or [])
        db.execute(delete(SetLog).where(SetLog.plan_id == plan.id, SetLog.session_key == key))
        entries = raw.get("e") if isinstance(raw.get("e"), Mapping) else {}
        for index_text, raw_entry in entries.items():
            index = int(index_text) if str(index_text).isdigit() else -1
            entry = _old_entry(raw_entry)
            if not 0 <= index < count or entry is None:
                skipped.append(f"{key}/{index_text}")
                continue
            db.add(SetLog(plan_id=plan.id, session_key=key, ex_index=index, **entry))
        row = _session_row(db, plan.id, key)
        row.gym = (str(raw.get("gym") or "").strip() or None) if raw.get("gym") else None
        bodyweight = core.number(raw.get("bw"))
        row.bodyweight = bodyweight if bodyweight and 20 < bodyweight < 400 else None
        row.note = str(raw.get("note") or "").strip() or None
        row.updated_at = _old_time(raw.get("at")) or utcnow()
        imported += 1
    db.commit()
    return ImportOut(
        plan_name=name,
        weeks=len(data.season),
        sessions=len(slots),
        imported_sessions=imported,
        skipped=skipped,
        plan_id=plan.id,
        created=created,
    )


# ---------------------------------------------------------------- wiele planów (etap 7)


def _activate(db: Session, plan: Plan) -> None:
    """Jeden aktywny plan konta: ten; pozostałe jego plany tracą znacznik (dane zostają)."""
    own = select(Plan).where(Plan.user_id == plan.user_id, Plan.is_active.is_(True))
    for other in db.scalars(own):
        if other is not plan:
            other.is_active = False
    plan.is_active, plan.archived_at = True, None


def _own_plan(db: Session, user_id: int, plan_id: int) -> Plan:
    """Plan konta, także zarchiwizowany. Cudzy plan wygląda jak nieistniejący (404)."""
    plan = db.get(Plan, plan_id)
    if plan is None or plan.user_id != user_id:
        raise HTTPException(404, "Nie ma takiego planu.")
    return plan


def _plan_row(db: Session, user_id: int, plan_id: int) -> Plan:
    plan = _own_plan(db, user_id, plan_id)
    if plan.archived_at is not None:
        raise HTTPException(404, "Nie ma takiego planu.")
    return plan


def _summary(db: Session, plan: Plan, active_id: int | None) -> PlanSummary:
    data = Loaded(db, plan.user_id, plan)
    sessions = core.all_sessions(data.season)
    done = sum(
        core.session_status(
            s.day.get("exercises") or [], (data.logs.get(s.key) or {}).get("entries") or {}
        )
        == "done"
        for s in sessions
    )
    return PlanSummary(
        id=plan.id,
        name=plan.name,
        mode=data.mode,
        source=plan.source if plan.source in ("import", "preset", "ai", "manual") else "import",
        is_active=plan.id == active_id,
        created_at=plan.created_at,
        weeks=len(data.season),
        sessions=len(sessions),
        done=done,
        start=data.season[0].start if data.season else None,
        end=data.season[-1].end if data.season else None,
    )


@router.get("/plans", response_model=PlansOut)
def get_plans(db: Session = Depends(get_db), user_id: int = Depends(current_user_id)) -> PlansOut:
    """Zapisane plany (bez zarchiwizowanych) z postępem; aktywny pierwszy."""
    active = active_plan(db, user_id)
    active_id = active.id if active else None
    rows = db.scalars(
        select(Plan).where(Plan.user_id == user_id, Plan.archived_at.is_(None)).order_by(Plan.id)
    )
    plans = [_summary(db, row, active_id) for row in rows]
    plans.sort(key=lambda p: (not p.is_active, -p.id))
    return PlansOut(plans=plans)


@router.put("/plans/{plan_id}/activate", status_code=204)
def activate_plan(
    plan_id: int, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> Response:
    """Przełącza aktywny plan. Dzienniki wszystkich planów zostają. Powtórka nic nie zmienia."""
    _activate(db, _plan_row(db, user_id, plan_id))
    db.commit()
    return Response(status_code=204)


@router.delete("/plans/{plan_id}", status_code=204)
def archive_plan(
    plan_id: int, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> Response:
    """Archiwizuje plan: znika z listy, ale dziennik, TM i analizy wideo zostają w bazie.

    Gdy był aktywny, aktywny staje się najnowszy z pozostałych. Ponowny import pliku o tej
    nazwie tworzy nowy plan (archiwum się nie zmienia).
    """
    plan = _own_plan(db, user_id, plan_id)
    if plan.archived_at is None:
        was_active = active_plan(db, user_id) is plan
        plan.archived_at, plan.is_active = utcnow(), False
        db.flush()
        if was_active:
            successor = db.scalars(
                select(Plan)
                .where(Plan.user_id == user_id, Plan.archived_at.is_(None))
                .order_by(Plan.id.desc())
                .limit(1)
            ).first()
            if successor is not None:
                successor.is_active = True
        db.commit()
    return Response(status_code=204)


@router.get("/progress", response_model=ProgressOut)
def get_progress(
    today: dt.date, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> ProgressOut:
    """Serie na partię w każdym tygodniu i najlepsze wyniki ćwiczeń aktywnego planu."""
    data = Loaded(db, user_id)
    volume = progression.weekly_volume(data.season, data.logs, data.plan)
    records = progression.exercise_records(data.season, data.logs, data.plan)
    return ProgressOut(
        current_week=core.current_week(data.season, today),
        weeks=[
            WeekVolumeOut(
                index=i,
                n=w.n,
                key=w.key,
                start=w.start,
                end=w.end,
                groups=[GroupVolumeOut(**vars(g)) for g in w.groups],
            )
            for i, w in enumerate(volume)
        ],
        records=[
            RecordOut(
                name=r.name,
                group=r.group,
                label=progression.group_label(r.group),
                kg=r.kg,
                reps=r.reps,
                date=r.date,
            )
            for r in records
        ],
    )
