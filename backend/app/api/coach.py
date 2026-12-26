"""Coach (etap 5, 29.11.2026): fakty dnia i tygodnia policzone w kodzie oraz komentarz modelu.

Fakty (`core/coach.py`) są widoczne zawsze, także bez klucza AI. Komentarz powstaje dopiero
po stuknięciu przycisku. Do modelu idą same zdania z faktami: bez nazw produktów, notatek
i surowych próbek, a dane zdrowotne tylko za zgodą (dokumentacja 7).
"""

import datetime as dt
import logging
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.coach_prompts import coach_prompt
from app.ai.provider import AiResult
from app.ai.router import AiRouter, AllProvidersFailed, FailureKind, Task
from app.ai.schemas import CoachArea, CoachComment
from app.api.deps import current_user_id, get_ai_router, require_user
from app.api.training import Loaded, load_or_none
from app.api.weight import meet_limit, template, threshold, weights_for
from app.config import Settings, get_settings
from app.core import coach as core
from app.core import season
from app.core.caffeine import caffeine_day, entry_caffeine
from app.core.energy import adaptive_tdee, weight_trend
from app.core.fluids import fluids_ml
from app.core.meet_weight import Measurement, plan_days
from app.core.nutrients import MACRO_KEYS
from app.core.profile import Profile, plan_for
from app.core.supplements import supplement_daily
from app.core.targets import active_version, rows_to_goals
from app.core.week import day_totals, micro_week
from app.db import repo
from app.db.models import CoachNote, CoachSettings, MealEntry, UserProfile, utcnow
from app.db.session import get_db
from app.services.ai_calls import ai_slot, log_failures, release
from app.services.fluid_goal import fluid_goals
from app.services.health_recovery import load_nights
from app.services.health_steps import load_daily_steps
from app.services.health_vitals import load_vitals

router = APIRouter(prefix="/api/coach", tags=["coach"], dependencies=[Depends(require_user)])
log = logging.getLogger(__name__)

Scope = Literal["day", "week"]
WEIGHT_HISTORY_DAYS = 35  # okno trendu (do 21 dni) i pierwsza średnia z 7 dni
MAX_OBSERVATIONS = 4
MAX_STEPS = 2
MAX_TEXT = 500
ATTEMPTS = 2  # odpowiedź z wymyśloną liczbą: jedno ponowienie, potem błąd

AI_FAILURES: dict[FailureKind, tuple[int, str]] = {
    FailureKind.NOT_CONFIGURED: (
        503,
        "Funkcje AI są wyłączone: na serwerze nie ma klucza GEMINI_API_KEY.",
    ),
    FailureKind.RATE_LIMITED: (
        429,
        "Darmowy limit modelu jest wyczerpany. Fakty poniżej działają bez niego.",
    ),
    FailureKind.INVALID: (502, "Model dał nieprawidłową odpowiedź. Spróbuj ponownie."),
    FailureKind.ERROR: (502, "Model AI nie odpowiada. Spróbuj ponownie za chwilę."),
}


class FactOut(BaseModel):
    key: str
    area: Literal["diet", "training", "weight", "health", "link"]
    kind: Literal["info", "good", "warn"]
    text: str
    health: bool


class ObservationOut(BaseModel):
    area: Literal["diet", "training", "weight", "health", "link"]
    text: str


class NoteOut(BaseModel):
    headline: str
    observations: list[ObservationOut]
    next_steps: list[str]
    created_at: dt.datetime
    stale: bool  # fakty zmieniły się od czasu komentarza


class CoachOut(BaseModel):
    scope: Scope
    date: dt.date
    facts: list[FactOut]
    note: NoteOut | None
    share_health: bool


class SettingsBody(BaseModel):
    share_health: bool


def _share_health(db: Session, user_id: int) -> bool:
    row = db.get(CoachSettings, user_id)
    return bool(row and row.share_health)


def _sessions(data: Loaded, start: dt.date, zone: ZoneInfo) -> list[core.SessionInput]:
    out = []
    for slot in season.all_sessions(data.season):
        if slot.date < start - dt.timedelta(days=core.WEEK_DAYS):
            continue
        entry_log = data.logs.get(slot.key) or {}
        entries = entry_log.get("entries") or {}
        exercises = slot.day.get("exercises") or []
        status = season.session_status(exercises, entries)
        at = entry_log.get("at")
        saved = at.astimezone(zone).date() if at else None
        rpe = []
        for i, ex in enumerate(exercises):
            planned = core.parse_rpe(ex.get("rpe"))
            entered = season.number((entries.get(i) or {}).get("rpe"))
            if ex.get("lift") and ex.get("tier") == "main" and planned and entered:
                rpe.append(core.RpeSet(ex["lift"], *planned, min(10.0, entered)))
        out.append(
            core.SessionInput(
                title=slot.day.get("title") or slot.day["code"],
                planned=slot.date,
                performed=season.performed_date(slot.date, saved) if status != "none" else None,
                status=status,
                rpe=rpe,
            )
        )
    return out


def _micros(db: Session, user_id: int, end: dt.date) -> list[core.Micro]:
    start = end - dt.timedelta(days=core.WEEK_DAYS - 1)
    entries = repo.meal_entries_between(db, user_id, start, end)
    dictionary = {n.id: n for n in repo.micro_nutrients(db)}
    coverage = micro_week(
        ({"kcal": e.kcal, "micros": e.micros} for e in entries),
        {nid: n.rda for nid, n in dictionary.items()},
        len({e.date for e in entries}),
        supplement_daily(
            repo.supplement_intakes_between(db, user_id, start, end),
            repo.supplement_doses(db, user_id),
            core.WEEK_DAYS,
        ),
    )
    return [
        core.Micro(c.nutrient_id, dictionary[c.nutrient_id].name_pl, c.percent_rda, c.share_missing)
        for c in coverage
    ]


def _meet(db: Session, user_id: int, data: Loaded | None) -> core.Meet | None:
    limit = meet_limit(data)
    return core.Meet(data.meet, limit, threshold(db, user_id)) if limit and data.meet else None


def _meet_day(
    db: Session,
    user_id: int,
    data: Loaded | None,
    end: dt.date,
    weights: dict[dt.date, Measurement],
) -> tuple[float, float] | None:
    if data is None or data.meet is None:  # plan ogólny nie ma zawodów
        return None
    for day in plan_days(template(db, user_id), data.meet, weights, []):
        if day.date == end and day.weight_kg and day.target_kg is not None:
            return day.weight_kg, day.target_kg
    return None


def _pace(db: Session, user_id: int, end: dt.date) -> float | None:
    row = db.get(UserProfile, user_id)
    if row is None:
        return None
    fields = {name: getattr(row, name) for name in Profile.__dataclass_fields__}
    pace = plan_for(Profile(**fields), end).pace_kg_week
    return {"lose": -pace, "gain": pace}.get(row.goal, 0.0)


def _fluids(
    db: Session,
    user_id: int,
    data: Loaded | None,
    entries: list[MealEntry],
    start: dt.date,
    end: dt.date,
    zone: ZoneInfo,
) -> tuple[dict[dt.date, float], dict[dt.date, float]]:
    """Płyny z „Napojów” w dni z wpisanym napojem i cel płynów dni, które go mają (4.13)."""
    by_day: dict[dt.date, list[MealEntry]] = {}
    for e in entries:
        by_day.setdefault(e.date, []).append(e)
    drunk = {
        day: ml
        for day, items in by_day.items()
        if (ml := fluids_ml({"meal_slot": e.meal_slot, "amount": e.amount} for e in items)) > 0
    }
    goals = {
        day: goal.goal_ml
        for day, goal in fluid_goals(db, user_id, data, start, end, zone).items()
        if goal.goal_ml is not None
    }
    return drunk, goals


def _caffeine(
    db: Session,
    user_id: int,
    entries: list[MealEntry],
    start: dt.date,
    end: dt.date,
    zone: ZoneInfo,
) -> dict[dt.date, core.CaffeineInput]:
    """Kofeina dni, w których była, z godziną ostatniej w czasie lokalnym (4.14)."""
    doses = repo.caffeine_doses_between(db, user_id, start, end)
    out = {}
    for i in range((end - start).days + 1):
        day = start + dt.timedelta(days=i)
        result = caffeine_day(
            (
                {"caffeine_mg": entry_caffeine(e.micros), "created_at": e.created_at}
                for e in entries
                if e.date == day
            ),
            ({"mg": d.mg, "taken_at": d.taken_at} for d in doses if d.date == day),
            day,
            zone,
        )
        if result.total_mg > 0:
            last = result.last_at.astimezone(zone).time() if result.last_at else None
            out[day] = core.CaffeineInput(result.total_mg, last)
    return out


def _today(zone: ZoneInfo) -> dt.date:
    return dt.datetime.now(zone).date()


def _facts(
    db: Session, user_id: int, scope: Scope, end: dt.date, zone: ZoneInfo
) -> list[core.Fact]:
    start = end - dt.timedelta(days=core.HISTORY_DAYS - 1)
    # Średnie kroków i regeneracji patrzą 28 dni przed tygodniem.
    health_start = end - dt.timedelta(days=core.WEEK_DAYS + core.HISTORY_DAYS)
    today = _today(zone)
    steps = {  # dzisiejszy dzień jeszcze trwa: jego kroki zaniżyłyby wynik
        day: n
        for day, n in load_daily_steps(db, user_id, health_start, end, zone).items()
        if day < today
    }
    # Noc po ostatnim dniu (sen poranka `end` + 1) jest do zależności kofeiny i snu.
    last_night = end + dt.timedelta(days=1)
    sleep, hrv, resting = load_nights(db, user_id, health_start, last_night, zone)
    # Pełne dni tygodnia: dzisiejszy, jak przy krokach, jeszcze trwa.
    vitals_end = min(end, today - dt.timedelta(days=1))
    vitals = load_vitals(db, user_id, end - dt.timedelta(days=core.WEEK_DAYS - 1), vitals_end, zone)
    data = load_or_none(db, user_id)
    entries = repo.meal_entries_between(db, user_id, start, end)
    totals = day_totals(
        [start + dt.timedelta(days=i) for i in range(core.HISTORY_DAYS)],
        ({"date": e.date, **{k: getattr(e, k) for k in MACRO_KEYS}} for e in entries),
    )
    versions = repo.target_versions(db, user_id)
    goals_by_version: dict[dt.date, dict] = {}

    def goals(day: dt.date) -> dict:
        version = active_version(versions, day)
        if version is None:
            return {}
        if version not in goals_by_version:
            goals_by_version[version] = rows_to_goals(repo.target_rows(db, user_id, version))
        return goals_by_version[version]

    weights_from = end - dt.timedelta(days=WEIGHT_HISTORY_DAYS - 1)
    measured = weights_for(db, user_id, data, weights_from, end, zone)
    weights = {day: m.kg for day, m in measured.items()}
    fluids, fluid_goal = _fluids(db, user_id, data, entries, start, end, zone)
    built = core.CoachInput(
        end=end,
        days=[core.DayInput(d.date, d.entries, d.totals, goals(d.date)) for d in totals],
        sessions=_sessions(data, start, zone) if data else [],
        points=data.points if data else [],
        micros=_micros(db, user_id, end) if scope == "week" else [],
        weights=weights,
        tdee=adaptive_tdee(
            {d.date: d.totals["kcal"] for d in totals if d.entries > 0}, weight_trend(weights)
        ),
        pace_kg_week=_pace(db, user_id, end),
        meet=_meet(db, user_id, data),
        meet_day=_meet_day(db, user_id, data, end, measured),
        steps=steps,
        sleep=sleep,
        hrv=hrv,
        resting_hr=resting,
        heart=vitals.heart,
        spo2=vitals.spo2,
        energy=vitals.energy,
        fluids=fluids,
        fluid_goals=fluid_goal,
        caffeine=_caffeine(db, user_id, entries, start, end, zone),
    )
    return core.day_facts(built) if scope == "day" else core.week_facts(built)


def _note(db: Session, user_id: int, scope: Scope, date: dt.date) -> CoachNote | None:
    return db.scalars(
        select(CoachNote).where(
            CoachNote.user_id == user_id, CoachNote.scope == scope, CoachNote.date == date
        )
    ).first()


def _out(
    db: Session, user_id: int, scope: Scope, date: dt.date, facts: list[core.Fact]
) -> CoachOut:
    share = _share_health(db, user_id)
    row = _note(db, user_id, scope, date)
    note = None
    if row is not None and row.body is not None:
        sent = [f.text for f in core.facts_for_model(facts, share)]
        note = NoteOut(
            headline=row.text,
            observations=row.body["observations"],
            next_steps=row.body["next_steps"],
            created_at=row.created_at,
            stale=row.facts != sent,
        )
    return CoachOut(
        scope=scope,
        date=date,
        facts=[FactOut(**vars(f)) for f in facts],
        note=note,
        share_health=share,
    )


def _zone(settings: Settings = Depends(get_settings)) -> ZoneInfo:
    return ZoneInfo(settings.default_timezone)


@router.get("/settings", response_model=SettingsBody)
def get_coach_settings(
    db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> SettingsBody:
    return SettingsBody(share_health=_share_health(db, user_id))


@router.put("/settings", status_code=204)
def put_settings(
    body: SettingsBody, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> None:
    """Zgoda na dane zdrowotne w komentarzach (idempotentne)."""
    row = db.get(CoachSettings, user_id)
    if row is None:
        db.add(CoachSettings(user_id=user_id, share_health=body.share_health))
    else:
        row.share_health = body.share_health
    db.commit()


@router.get("/{scope}/{date}", response_model=CoachOut)
def get_coach(
    scope: Scope,
    date: dt.date,
    db: Session = Depends(get_db),
    zone: ZoneInfo = Depends(_zone),
    user_id: int = Depends(current_user_id),
) -> CoachOut:
    """Fakty i zapisany komentarz. Nie wywołuje modelu. Tydzień to 7 dni do `date` włącznie."""
    return _out(db, user_id, scope, date, _facts(db, user_id, scope, date, zone))


def _clean(result: AiResult) -> CoachComment:
    """Przycina odpowiedź: treść ma się mieścić na ekranie telefonu."""
    raw: CoachComment = result.data
    return CoachComment(
        headline=raw.headline.strip()[:MAX_TEXT],
        observations=[
            o.model_copy(update={"text": o.text.strip()[:MAX_TEXT]})
            for o in raw.observations
            if o.text.strip()
        ][:MAX_OBSERVATIONS],
        next_steps=[s.strip()[:MAX_TEXT] for s in raw.next_steps if s.strip()][:MAX_STEPS],
    )


def _prepare(
    db: Session, user_id: int, scope: Scope, date: dt.date, zone: ZoneInfo
) -> tuple[list[core.Fact], list[core.Fact]]:
    """Fakty i to, co idzie do modelu. Kończy transakcję: połączenie wraca do puli przed
    czekaniem na model (`services/ai_calls.py`)."""
    facts = _facts(db, user_id, scope, date, zone)
    sent = core.facts_for_model(facts, _share_health(db, user_id))
    release(db)
    return facts, sent


def _save(
    db: Session,
    user_id: int,
    scope: Scope,
    date: dt.date,
    facts: list[core.Fact],
    sent: list[core.Fact],
    note: CoachComment,
    run_id: int,
) -> CoachOut:
    row = _note(db, user_id, scope, date)
    if row is None:
        row = CoachNote(user_id=user_id, date=date, scope=scope)
        db.add(row)
    row.text = note.headline
    row.body = {
        "observations": [
            {"area": CoachArea(o.area).value, "text": o.text} for o in note.observations
        ],
        "next_steps": note.next_steps,
    }
    row.facts = [f.text for f in sent]
    row.created_at = utcnow()
    row.ai_run_id = run_id
    db.commit()
    return _out(db, user_id, scope, date, facts)


@router.post("/{scope}/{date}", response_model=CoachOut)
async def comment(
    scope: Scope,
    date: dt.date,
    db: Session = Depends(get_db),
    ai: AiRouter = Depends(get_ai_router),
    zone: ZoneInfo = Depends(_zone),
    user_id: int = Depends(current_user_id),
) -> CoachOut:
    """Nowy komentarz modelu do faktów; zastępuje poprzedni dla tego dnia i zakresu.

    Asynchroniczny: czekanie na model nie trzyma wątku, a praca z bazą idzie przez pulę.
    """
    facts, sent = await run_in_threadpool(_prepare, db, user_id, scope, date, zone)
    if not sent:
        raise HTTPException(422, "Za mało danych: nie ma czego skomentować.")
    task = Task.DAY_SUMMARY if scope == "day" else Task.WEEK_REVIEW
    problems: list[str] = []
    # Jedno miejsce w limicie planu na komentarz, razem z ponowieniem po odrzuceniu.
    async with ai_slot(db, user_id, task):
        for _ in range(ATTEMPTS):
            try:
                result = await ai.run(task, coach_prompt(scope, sent, problems), CoachComment)
            except AllProvidersFailed as exc:
                log.warning("Komentarz Coacha nieudany: %s", exc)
                await run_in_threadpool(log_failures, db, user_id, task, exc)
                status, message = AI_FAILURES[exc.kind]
                raise HTTPException(status, message) from exc
            note = _clean(result)
            texts = [note.headline, *(o.text for o in note.observations), *note.next_steps]
            problems = core.text_problems(texts, sent)
            if not note.headline:
                problems.append("pusta odpowiedź")
            run = await run_in_threadpool(
                repo.log_ai_run,
                db,
                user_id,
                task,
                result.provider,
                result.model,
                "invalid" if problems else "ok",
                result.input_tokens,
                result.output_tokens,
            )
            if not problems:
                break
            log.warning("Komentarz Coacha odrzucony: %s", "; ".join(problems))
        else:
            raise HTTPException(
                502, "Model użył liczb albo tematów spoza faktów, więc odrzuciłem jego komentarz."
            )
    return await run_in_threadpool(_save, db, user_id, scope, date, facts, sent, note, run.id)
