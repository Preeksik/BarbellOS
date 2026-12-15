"""Kreator planu treningowego (etap 7, kroki 2 i 3): gotowe plany ogólne i plany z AI.

Plan liczy `app/core/plan_builder.py` z odpowiedzi kwestionariusza. Przy planie z AI model
zwraca tylko szkic tygodnia z dozwolonych ćwiczeń, a kod go sprawdza i rozwija (AGENTS.md,
zasady 1 i 8). Podgląd niczego nie zapisuje; zapis tworzy nowy plan (`source` = `preset`
albo `ai`) obok istniejących i robi go aktywnym. Wszystko wymaga sieci, bez kolejki offline.
"""

import copy
import datetime as dt
import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.plan_prompts import plan_build_prompt, plan_summary
from app.ai.router import AiRouter, AllProvidersFailed, FailureKind, Task
from app.ai.schemas import AiPlanBlueprint
from app.api.deps import get_ai_router, require_user
from app.api.training import Loaded, _activate
from app.core import plan_builder as builder
from app.core import season as core
from app.db.models import Plan, PlanSettings
from app.db.session import get_db
from app.services.ai_calls import release, run_logged

log = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/training/builder", tags=["training"], dependencies=[Depends(require_user)]
)

NAME_MAX = 128


class AnswersIn(BaseModel):
    """Odpowiedzi z kreatora (`BuilderAnswers` w `core/plan_builder.py`)."""

    goal: Literal["hypertrophy", "strength", "fat_loss", "general_fitness", "sport_support"]
    experience: Literal["beginner", "intermediate", "advanced"]
    days_per_week: int = Field(ge=2, le=6)
    preferred_weekdays: list[int] | None = Field(default=None, max_length=7)
    session_minutes: Literal[30, 45, 60, 75, 90]
    equipment: Literal["full_gym", "home_barbell", "dumbbells_only"]
    other_sport: Literal["none", "endurance", "combat", "team_sport", "other"] = "none"
    other_sport_sessions: int = Field(default=0, ge=0, le=7)
    other_sport_weekdays: list[int] | None = Field(default=None, max_length=7)
    injuries: list[Literal["knees", "low_back", "shoulders", "elbows_wrists"]] = []
    priority: Literal["balanced", "upper", "lower", "back", "chest_arms", "sbd"] = "balanced"
    weeks: Literal[4, 6, 8, 12] = 8
    start_date: dt.date
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("preferred_weekdays", "other_sport_weekdays")
    @classmethod
    def _weekdays(cls, value: list[int] | None) -> list[int] | None:
        if value is not None and any(not 0 <= d <= 6 for d in value):
            raise ValueError("Dni tygodnia to liczby od 0 (poniedziałek) do 6 (niedziela).")
        return value

    def to_core(self) -> builder.BuilderAnswers:
        return builder.BuilderAnswers(
            goal=self.goal,
            experience=self.experience,
            days_per_week=self.days_per_week,
            session_minutes=self.session_minutes,
            equipment=self.equipment,
            start_date=self.start_date,
            weeks=self.weeks,
            preferred_weekdays=tuple(self.preferred_weekdays) if self.preferred_weekdays else None,
            other_sport=self.other_sport,
            other_sport_sessions=self.other_sport_sessions,
            other_sport_weekdays=(
                tuple(self.other_sport_weekdays) if self.other_sport_weekdays else None
            ),
            injuries=frozenset(self.injuries),
            priority=self.priority,
            notes=self.notes,
        )


class WeeklySetsOut(BaseModel):
    group: str
    label: str
    sets: int


class SummaryOut(BaseModel):
    name: str
    split_label: str
    weeks: int
    sessions_per_week: int
    est_minutes: int
    weekly_sets: list[WeeklySetsOut]
    adaptations: list[str]


class PreviewOut(BaseModel):
    plan: dict[str, Any]
    summary: SummaryOut
    warnings: list[str]


class AiPreviewIn(AnswersIn):
    """Odpowiedzi kreatora i opcjonalna prośba o poprawkę poprzedniej propozycji."""

    feedback: str | None = Field(default=None, max_length=500)
    previous_plan: dict[str, Any] | None = None


class AiPreviewOut(PreviewOut):
    rationale: str
    ai_run_id: int


PLAN_AI_FAILURES: dict[FailureKind, tuple[int, str]] = {
    FailureKind.NOT_CONFIGURED: (
        503,
        "Plan z AI jest wyłączony: na serwerze nie ma klucza modelu. Ułóż plan z gotowych.",
    ),
    FailureKind.RATE_LIMITED: (
        429,
        "Limit modelu AI jest wyczerpany. Spróbuj później albo ułóż plan z gotowych.",
    ),
    FailureKind.INVALID: (
        502,
        "Model AI dał nieprawidłową odpowiedź. Spróbuj ponownie albo ułóż plan z gotowych.",
    ),
    FailureKind.ERROR: (
        503,
        "Model AI nie odpowiada (sieć albo przeciążenie). Spróbuj za chwilę albo ułóż plan "
        "z gotowych.",
    ),
}


class CommitIn(BaseModel):
    plan: dict[str, Any]
    source: Literal["preset", "ai"]
    activate: bool = True
    custom_name: str | None = Field(default=None, max_length=NAME_MAX)


class CommitOut(BaseModel):
    plan_id: int
    plan_name: str
    weeks: int
    sessions: int


def _summary(summary: builder.BuildSummary) -> SummaryOut:
    return SummaryOut(
        name=summary.name,
        split_label=summary.split_label,
        weeks=summary.weeks,
        sessions_per_week=summary.sessions_per_week,
        est_minutes=summary.est_minutes,
        weekly_sets=[WeeklySetsOut(**vars(w)) for w in summary.weekly_sets],
        adaptations=list(summary.adaptations),
    )


@router.post("/preset/preview", response_model=PreviewOut)
def preview_preset(body: AnswersIn) -> PreviewOut:
    """Gotowy plan z odpowiedzi kreatora, bez zapisu."""
    result = builder.build_preset(body.to_core())
    return PreviewOut(
        plan=result.plan, summary=_summary(result.summary), warnings=list(result.warnings)
    )


@router.post("/ai/preview", response_model=AiPreviewOut)
async def preview_ai(
    body: AiPreviewIn, db: Session = Depends(get_db), ai: AiRouter = Depends(get_ai_router)
) -> AiPreviewOut:
    """Plan z AI, bez zapisu. Asynchroniczny: czekanie na model nie trzyma wątku ani
    połączenia z bazą (transakcja kończy się przed wywołaniem)."""
    answers = body.to_core()
    constraints = builder.compute_constraints(answers)
    feedback = (body.feedback or "").strip() or None
    previous = plan_summary(body.previous_plan) if feedback and body.previous_plan else None
    prompt = plan_build_prompt(answers, constraints, previous, feedback)
    await run_in_threadpool(release, db)
    try:
        result, run_id = await run_logged(db, ai, Task.PLAN_BUILD, prompt, AiPlanBlueprint)
    except AllProvidersFailed as exc:
        log.warning("Plan z AI nieudany: %s", exc)
        status, message = PLAN_AI_FAILURES[exc.kind]
        raise HTTPException(status, message) from exc
    try:
        built = builder.compile_ai_blueprint(result.data.model_dump(), answers, constraints)
    except builder.AiPlanInvalid as exc:
        log.warning("Szkic planu z AI odrzucony: %s", exc)
        raise HTTPException(502, f"{exc} Spróbuj ponownie albo ułóż plan z gotowych.") from exc
    return AiPreviewOut(
        plan=built.plan,
        summary=_summary(built.summary),
        warnings=list(built.warnings),
        rationale=built.rationale or "",
        ai_run_id=run_id,
    )


def unique_name(db: Session, wanted: str) -> str:
    """Nazwa, której nie ma wśród niezarchiwizowanych planów: „Plan”, „Plan (2)”, …"""
    taken = set(db.scalars(select(Plan.name).where(Plan.archived_at.is_(None))))
    base = wanted.strip()[:NAME_MAX] or "Plan treningowy"
    if base not in taken:
        return base
    n = 2
    while True:
        suffix = f" ({n})"
        name = base[: NAME_MAX - len(suffix)] + suffix
        if name not in taken:
            return name
        n += 1


@router.post("/commit", response_model=CommitOut)
def commit_plan(body: CommitIn, db: Session = Depends(get_db)) -> CommitOut:
    """Zapisuje plan z podglądu jako nowy plan; nigdy nie nadpisuje istniejącego."""
    if errors := core.plan_errors(body.plan):
        raise HTTPException(422, " ".join(errors))
    if core.plan_mode(body.plan) != "general":
        raise HTTPException(422, "Kreator zapisuje tylko plany ogólne (meta.mode = general).")
    data = copy.deepcopy(body.plan)
    wanted = (body.custom_name or "").strip() or data["meta"].get("name") or ""
    name = unique_name(db, wanted)
    data["meta"]["name"] = name
    data["meta"]["source"] = body.source
    plan = Plan(name=name, data=data, mode="general", source=body.source, is_active=False)
    db.add(plan)
    db.flush()
    db.add(PlanSettings(plan_id=plan.id, tm={}, adj={}, collars=False))
    if body.activate:
        _activate(db, plan)
    db.flush()
    season = Loaded(db, plan).season
    db.commit()
    return CommitOut(
        plan_id=plan.id,
        plan_name=name,
        weeks=len(season),
        sessions=len(core.all_sessions(season)),
    )
