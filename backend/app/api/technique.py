"""Technika z wideo (próba, 07.12.2026): analiza punktów ciała wykrytych na telefonie.

Wideo zostaje na telefonie; przychodzą tylko współrzędne stawów z kolejnych klatek.
Od 09.12.2026 wynik można zapisać przy ćwiczeniu sesji: same liczby z analizy i małe
zdjęcia z dołu powtórzeń, żeby porównać głębokość, pauzę albo zablokowanie po miesiącu
(dokumentacja 5.7).
"""

import datetime as dt
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user_id, require_user
from app.api.training import Loaded
from app.core import season as season_core
from app.core import technique as core
from app.db.models import Plan, TechniqueResult
from app.db.session import get_db

router = APIRouter(
    prefix="/api/technique", tags=["technique"], dependencies=[Depends(require_user)]
)

MAX_FRAMES = 6000  # 5 minut po 20 klatek na sekundę
MAX_REPS = 30
MAX_THUMB_CHARS = 60_000  # miniatura 160–240 px w JPEG to kilka do kilkunastu kB
THUMB_PREFIX = "data:image/jpeg;base64,"
LIFT_OF_EXERCISE = {"S": "squat", "B": "bench", "D": "deadlift"}
LiftName = Literal["squat", "bench", "deadlift"]


class FrameIn(BaseModel):
    t: float = Field(ge=0, description="Sekundy od początku nagrania.")
    # Punkty w kolejności `core.JOINTS`: [x, y, pewność], x i y od 0 do 1; null = brak.
    p: list[list[float] | None] = Field(min_length=len(core.JOINTS), max_length=len(core.JOINTS))


class AnalyzeIn(BaseModel):
    lift: LiftName
    aspect: float = Field(gt=0.2, lt=5, description="Szerokość kadru / wysokość.")
    frames: list[FrameIn] = Field(max_length=MAX_FRAMES)


class RepOut(BaseModel):
    n: int = Field(ge=1, le=MAX_REPS)
    bottom_s: float
    pause_s: float
    depth: float | None
    verdict: str | None = Field(default=None, max_length=16)
    text: str = Field(max_length=500)
    detail: str = Field(max_length=500)
    start_s: float = 0.0
    end_s: float = 0.0
    drift: float | None = None
    drift_dir: str | None = Field(default=None, max_length=8)
    hip_start: float | None = None
    back_deg: float | None = None
    hips_first: bool | None = None
    hip_deg: float | None = None
    knee_deg: float | None = None


class AnalyzeOut(BaseModel):
    lift: str
    side: str | None
    frames_total: int
    frames_used: int
    reps: list[RepOut]
    chart: list[tuple[float, float]]
    pauses: list[tuple[float, float]]
    warnings: list[str]
    summary: str
    # Ścieżka sztangi (środek nadgarstków): (s, x, y), x i y od 0 do 1 jak w kadrze.
    bar_path: list[tuple[float, float, float]] = []


def _frame(raw: FrameIn, aspect: float) -> core.Frame:
    points = {}
    for name, value in zip(core.JOINTS, raw.p, strict=True):
        if value is not None and len(value) >= 3:
            points[name] = core.Point(value[0] * aspect, value[1], value[2])
    return core.Frame(raw.t, points)


@router.post("/analyze", response_model=AnalyzeOut)
def analyze(body: AnalyzeIn) -> AnalyzeOut:
    frames = sorted((_frame(f, body.aspect) for f in body.frames), key=lambda f: f.t)
    result = core.analyze(body.lift, frames)
    return AnalyzeOut(
        lift=result.lift,
        side=result.side,
        frames_total=result.frames_total,
        frames_used=result.frames_used,
        reps=[RepOut(**vars(r)) for r in result.reps],
        chart=result.chart,
        pauses=result.pauses,
        warnings=result.warnings,
        summary=result.summary,
        bar_path=[(t, x / body.aspect, y) for t, x, y in result.bar_path],
    )


# ---------------------------------------------------------------- zapis przy ćwiczeniu


class ResultIn(BaseModel):
    """Wynik analizy (z `POST /analyze`) z miniaturami, przy ćwiczeniu sesji."""

    session_key: str = Field(max_length=16)
    ex_index: int = Field(ge=0)
    lift: LiftName
    analyzed_at: dt.datetime
    summary: str = Field(max_length=500)
    reps: list[RepOut] = Field(max_length=MAX_REPS)
    thumbs: dict[int, str] = Field(default_factory=dict, max_length=MAX_REPS)
    frames_total: int = Field(ge=0, le=MAX_FRAMES)
    frames_used: int = Field(ge=0, le=MAX_FRAMES)

    @field_validator("analyzed_at")
    @classmethod
    def _aware(cls, value: dt.datetime) -> dt.datetime:
        if value.tzinfo is None:
            raise ValueError("Godzina analizy musi mieć strefę czasową.")
        return value

    @field_validator("thumbs")
    @classmethod
    def _jpegs(cls, value: dict[int, str]) -> dict[int, str]:
        for image in value.values():
            if not image.startswith(THUMB_PREFIX) or len(image) > MAX_THUMB_CHARS:
                raise ValueError("Miniatura to mały obrazek JPEG (adres danych).")
        return value


class ResultOut(BaseModel):
    id: uuid.UUID
    lift: str
    session_key: str
    ex_index: int
    exercise: str
    session_code: str
    session_date: dt.date
    analyzed_at: dt.datetime
    summary: str
    headline: str  # główna liczba zdaniem: „głębokość średnio +8% uda, …”
    change: str | None  # względem poprzedniej analizy tego boju
    reps: list[RepOut]
    thumb: str | None  # miniatura powtórzenia, na które warto spojrzeć
    thumb_n: int | None


def _own_result(db: Session, user_id: int, result_id: uuid.UUID) -> TechniqueResult | None:
    """Zapis konta albo None. Ten sam UUID na innym koncie: 404, bez zmiany tamtego zapisu."""
    row = db.get(TechniqueResult, result_id)
    if row is None:
        return None
    plan = db.get(Plan, row.plan_id)
    if plan is None or plan.user_id != user_id:
        raise HTTPException(404, "Nie ma takiej analizy.")
    return row


@router.put("/results/{result_id}", status_code=204)
def put_result(
    result_id: uuid.UUID,
    body: ResultIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Zapis analizy przy ćwiczeniu. Idempotentny (UUID z telefonu), więc może czekać
    w kolejce offline; powtórka zastępuje zapis w całości."""
    data = Loaded(db, user_id)
    slot = data.slot(body.session_key)
    exercises = slot.day.get("exercises") or []
    if body.ex_index >= len(exercises):
        raise HTTPException(404, "Nie ma takiego ćwiczenia w tej sesji.")
    expected = LIFT_OF_EXERCISE.get(exercises[body.ex_index].get("lift") or "")
    if expected and expected != body.lift:
        raise HTTPException(422, "Ta analiza dotyczy innego boju niż to ćwiczenie.")
    row = _own_result(db, user_id, result_id)
    if row is None:
        row = TechniqueResult(id=result_id)
        db.add(row)
    row.plan_id = data.plan_row.id
    row.session_key, row.ex_index, row.lift = body.session_key, body.ex_index, body.lift
    row.analyzed_at, row.summary = body.analyzed_at, body.summary
    row.reps = [r.model_dump() for r in body.reps]
    row.thumbs = {str(n): image for n, image in body.thumbs.items()}
    row.frames_total, row.frames_used = body.frames_total, body.frames_used
    db.commit()
    return Response(status_code=204)


@router.delete("/results/{result_id}", status_code=204)
def delete_result(
    result_id: uuid.UUID, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> Response:
    """Usunięcie zapisu; brak zapisu też kończy się sukcesem (powtórka z kolejki)."""
    row = _own_result(db, user_id, result_id)
    if row is not None:
        db.delete(row)
        db.commit()
    return Response(status_code=204)


@router.get("/results", response_model=list[ResultOut])
def list_results(
    lift: LiftName | None = Query(default=None),
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> list[ResultOut]:
    """Zapisane analizy od najnowszej, z główną liczbą i zmianą względem poprzedniej."""
    data = Loaded(db, user_id)
    slots = {s.key: s for s in season_core.all_sessions(data.season)}
    query = select(TechniqueResult).where(TechniqueResult.plan_id == data.plan_row.id)
    if lift:
        query = query.where(TechniqueResult.lift == lift)
    rows = sorted(db.scalars(query), key=lambda r: r.analyzed_at)
    out: list[ResultOut] = []
    previous: dict[str, tuple[float | None, dt.date]] = {}
    for row in rows:
        slot = slots.get(row.session_key)
        if slot is None:
            continue  # sesja zniknęła z planu (inny plan albo usunięty tydzień)
        exercises = slot.day.get("exercises") or []
        name = exercises[row.ex_index]["name"] if row.ex_index < len(exercises) else "?"
        value, headline = core.result_headline(row.lift, row.reps)
        day = slot.date  # porównanie po dniu treningu
        change = None
        if row.lift in previous:
            before, when = previous[row.lift]
            change = core.result_change(row.lift, value, before, f"{when.day}.{when.month:02d}")
        if value is not None:
            previous[row.lift] = (value, day)
        thumb_n = core.weakest_rep(row.lift, row.reps)
        out.append(
            ResultOut(
                id=row.id,
                lift=row.lift,
                session_key=row.session_key,
                ex_index=row.ex_index,
                exercise=name,
                session_code=slot.day["code"],
                session_date=slot.date,
                analyzed_at=row.analyzed_at,
                summary=row.summary,
                headline=headline,
                change=change,
                reps=[RepOut(**r) for r in row.reps],
                thumb=(row.thumbs or {}).get(str(thumb_n)) if thumb_n is not None else None,
                thumb_n=thumb_n,
            )
        )
    return out[::-1]
