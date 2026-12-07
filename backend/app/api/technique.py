"""Technika z wideo (próba, 07.12.2026): analiza punktów ciała wykrytych na telefonie.

Wideo zostaje na telefonie; przychodzą tylko współrzędne stawów z kolejnych klatek.
Wynik nie jest zapisywany: to próba, czy pomiar w ogóle działa (dokumentacja 5.7).
"""

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import require_user
from app.core import technique as core

router = APIRouter(
    prefix="/api/technique", tags=["technique"], dependencies=[Depends(require_user)]
)

MAX_FRAMES = 6000  # 5 minut po 20 klatek na sekundę


class FrameIn(BaseModel):
    t: float = Field(ge=0, description="Sekundy od początku nagrania.")
    # Punkty w kolejności `core.JOINTS`: [x, y, pewność], x i y od 0 do 1; null = brak.
    p: list[list[float] | None] = Field(min_length=len(core.JOINTS), max_length=len(core.JOINTS))


class AnalyzeIn(BaseModel):
    lift: Literal["squat", "bench"]
    aspect: float = Field(gt=0.2, lt=5, description="Szerokość kadru / wysokość.")
    frames: list[FrameIn] = Field(max_length=MAX_FRAMES)


class RepOut(BaseModel):
    n: int
    bottom_s: float
    pause_s: float
    depth: float | None
    verdict: str | None
    text: str
    detail: str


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
    )
