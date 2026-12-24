"""Kreator planu treningowego (etap 7, kroki 2–4): gotowe plany, plany z AI i plany własne.

Plan liczy `app/core/plan_builder.py`. Przy planie z AI model zwraca tylko szkic tygodnia
z dozwolonych ćwiczeń, a kod go sprawdza i rozwija (AGENTS.md, zasady 1 i 8). Plan własny
układa użytkownik z katalogu (`/catalog`); kod liczy czas, serie i ostrzeżenia, a model
w opcjonalnej ocenie tylko je komentuje. Podgląd niczego nie zapisuje; zapis tworzy nowy plan
(`source` = `preset`, `ai` albo `manual`) obok istniejących i robi go aktywnym. Wszystko
wymaga sieci, bez kolejki offline.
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

from app.ai.plan_prompts import plan_build_prompt, plan_review_prompt, plan_summary
from app.ai.router import AiRouter, AllProvidersFailed, FailureKind, Task
from app.ai.schemas import AiPlanBlueprint, AiPlanReview
from app.api.deps import current_user_id, get_ai_router, require_user
from app.api.training import Loaded, _activate
from app.core import plan_builder as builder
from app.core import season as core
from app.core.exercise_catalog import CATALOG
from app.core.progression import MUSCLE_GROUPS, OTHER_GROUP, OTHER_LABEL
from app.db import repo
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


# Ocena własnego planu: te same statusy co plan z AI, ale bez odsyłania do gotowych planów
# (plan już jest, ocena jest dodatkiem).
REVIEW_AI_FAILURES: dict[FailureKind, tuple[int, str]] = {
    FailureKind.NOT_CONFIGURED: (
        503,
        "Ocena AI jest wyłączona: na serwerze nie ma klucza modelu. Plan możesz zapisać bez oceny.",
    ),
    FailureKind.RATE_LIMITED: (
        429,
        "Limit modelu AI jest wyczerpany. Spróbuj później albo zapisz plan bez oceny.",
    ),
    FailureKind.INVALID: (
        502,
        "Model AI dał nieprawidłową odpowiedź. Spróbuj ponownie albo zapisz plan bez oceny.",
    ),
    FailureKind.ERROR: (
        503,
        "Model AI nie odpowiada (sieć albo przeciążenie). Spróbuj za chwilę albo zapisz plan "
        "bez oceny.",
    ),
}
assert REVIEW_AI_FAILURES.keys() == PLAN_AI_FAILURES.keys()


class CatalogExerciseOut(BaseModel):
    key: str
    name: str
    muscle_group: str
    muscle_label: str
    pattern: str
    equipment: str
    increment_kg: float
    is_compound: bool
    cue: str


class MuscleGroupOut(BaseModel):
    id: str
    label: str


class CatalogOut(BaseModel):
    exercises: list[CatalogExerciseOut]
    groups: list[MuscleGroupOut]


class ManualExerciseIn(BaseModel):
    """Ćwiczenie z katalogu (`exercise_key`) albo własne (`name` + `muscle_group`).
    Zakresy (serie 1–10, zapis powtórzeń i RPE) sprawdza `core/plan_builder.py`."""

    exercise_key: str | None = Field(default=None, max_length=64)
    name: str | None = Field(default=None, max_length=80)
    muscle_group: str | None = Field(default=None, max_length=32)
    sets: int = Field(default=3, ge=0, le=100)
    reps: str = Field(default="8-10", max_length=20)
    rpe: str | None = Field(default=None, max_length=10)
    increment_kg: float | None = Field(default=None, ge=0, le=100)
    note: str | None = Field(default=None, max_length=200)


class ManualDayIn(BaseModel):
    title: str = Field(default="", max_length=60)
    weekday: int = Field(ge=0, le=6)
    exercises: list[ManualExerciseIn] = Field(default=[], max_length=20)


class ManualPlanIn(BaseModel):
    name: str = Field(default="", max_length=NAME_MAX)
    weeks: Literal[4, 6, 8, 12] = 8
    start_date: dt.date
    goal: Literal["hypertrophy", "strength", "fat_loss", "general_fitness", "sport_support"] = (
        "hypertrophy"
    )
    experience: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    days: list[ManualDayIn] = Field(default=[], max_length=7)

    def to_core(self) -> builder.ManualPlanInput:
        return builder.ManualPlanInput(
            name=self.name,
            weeks=self.weeks,
            start_date=self.start_date,
            goal=self.goal,
            experience=self.experience,
            days=tuple(
                builder.ManualDay(
                    title=d.title,
                    weekday=d.weekday,
                    exercises=tuple(builder.ManualExercise(**e.model_dump()) for e in d.exercises),
                )
                for d in self.days
            ),
        )


class ManualReviewIn(BaseModel):
    plan: dict[str, Any]
    goal: Literal["hypertrophy", "strength", "fat_loss", "general_fitness", "sport_support"] = (
        "hypertrophy"
    )
    experience: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    notes: str | None = Field(default=None, max_length=1000)


class ManualReviewOut(BaseModel):
    verdict: Literal["solid", "needs_tweaks", "risky"]
    headline: str
    strengths: list[str]
    suggestions: list[str]
    ai_run_id: int


REVIEW_TEXT_MAX = 300
REVIEW_STRENGTHS_MAX = 3
REVIEW_SUGGESTIONS_MAX = 4


def _lines(items: list[str], limit: int) -> list[str]:
    """Teksty od modelu: jedna linia, bez pustych i powtórek, najwyżej `limit` pozycji."""
    out: list[str] = []
    for raw in items:
        text = " ".join(str(raw).split())[:REVIEW_TEXT_MAX]
        if text and text not in out:
            out.append(text)
    return out[:limit]


class CommitIn(BaseModel):
    plan: dict[str, Any]
    source: Literal["preset", "ai", "manual"]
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
    body: AiPreviewIn,
    db: Session = Depends(get_db),
    ai: AiRouter = Depends(get_ai_router),
    user_id: int = Depends(current_user_id),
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
        result, run_id = await run_logged(db, user_id, ai, Task.PLAN_BUILD, prompt, AiPlanBlueprint)
    except AllProvidersFailed as exc:
        log.warning("Plan z AI nieudany: %s", exc)
        status, message = PLAN_AI_FAILURES[exc.kind]
        raise HTTPException(status, message) from exc
    try:
        built = builder.compile_ai_blueprint(result.data.model_dump(), answers, constraints)
    except builder.AiPlanInvalid as exc:
        log.warning("Szkic planu z AI odrzucony: %s", exc)
        await run_in_threadpool(repo.reject_ai_run, db, user_id, run_id)
        raise HTTPException(502, f"{exc} Spróbuj ponownie albo ułóż plan z gotowych.") from exc
    return AiPreviewOut(
        plan=built.plan,
        summary=_summary(built.summary),
        warnings=list(built.warnings),
        rationale=built.rationale or "",
        ai_run_id=run_id,
    )


@router.get("/catalog", response_model=CatalogOut)
def catalog() -> CatalogOut:
    """Katalog ćwiczeń do planu własnego i partie (z „Inne” dla własnych ćwiczeń)."""
    return CatalogOut(
        exercises=[
            CatalogExerciseOut(
                key=e.key,
                name=e.name,
                muscle_group=e.muscle_group,
                muscle_label=MUSCLE_GROUPS[e.muscle_group],
                pattern=e.pattern,
                equipment=e.equipment,
                increment_kg=e.increment_kg,
                is_compound=e.is_compound,
                cue=e.cue,
            )
            for e in CATALOG
        ],
        groups=[
            *(MuscleGroupOut(id=g, label=label) for g, label in MUSCLE_GROUPS.items()),
            MuscleGroupOut(id=OTHER_GROUP, label=OTHER_LABEL),
        ],
    )


@router.post("/manual/preview", response_model=PreviewOut)
def preview_manual(body: ManualPlanIn) -> PreviewOut:
    """Plan ułożony samodzielnie: czas, serie na partię i ostrzeżenia, bez zapisu."""
    try:
        result = builder.compile_manual_plan(body.to_core())
    except builder.ManualPlanInvalid as exc:
        raise HTTPException(422, str(exc)) from exc
    return PreviewOut(
        plan=result.plan, summary=_summary(result.summary), warnings=list(result.warnings)
    )


@router.post("/manual/review", response_model=ManualReviewOut)
async def review_manual(
    body: ManualReviewIn,
    db: Session = Depends(get_db),
    ai: AiRouter = Depends(get_ai_router),
    user_id: int = Depends(current_user_id),
) -> ManualReviewOut:
    """Ocena AI planu własnego. Plan z przeglądarki jest kompilowany od nowa, więc serie, czas
    i ostrzeżenia w poleceniu policzył serwer; model je tylko komentuje."""
    try:
        spec = builder.manual_spec_from_plan(body.plan, body.goal, body.experience)
        result = builder.compile_manual_plan(spec)
    except builder.ManualPlanInvalid as exc:
        raise HTTPException(422, str(exc)) from exc
    prompt = plan_review_prompt(
        result.plan, result.summary, result.warnings, body.goal, body.experience, body.notes
    )
    await run_in_threadpool(release, db)
    try:
        review, run_id = await run_logged(db, user_id, ai, Task.PLAN_REVIEW, prompt, AiPlanReview)
    except AllProvidersFailed as exc:
        log.warning("Ocena planu przez AI nieudana: %s", exc)
        status, message = REVIEW_AI_FAILURES[exc.kind]
        raise HTTPException(status, message) from exc
    data = review.data
    return ManualReviewOut(
        verdict=data.verdict.value,
        headline=(_lines([data.headline], 1) or [""])[0],
        strengths=_lines(data.strengths, REVIEW_STRENGTHS_MAX),
        suggestions=_lines(data.suggestions, REVIEW_SUGGESTIONS_MAX),
        ai_run_id=run_id,
    )


def unique_name(db: Session, user_id: int, wanted: str) -> str:
    """Nazwa, której nie ma wśród niezarchiwizowanych planów: „Plan”, „Plan (2)”, …"""
    own = select(Plan.name).where(Plan.user_id == user_id, Plan.archived_at.is_(None))
    taken = set(db.scalars(own))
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
def commit_plan(
    body: CommitIn, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> CommitOut:
    """Zapisuje plan z podglądu jako nowy plan; nigdy nie nadpisuje istniejącego."""
    if errors := core.plan_errors(body.plan):
        raise HTTPException(422, " ".join(errors))
    if core.plan_mode(body.plan) != "general":
        raise HTTPException(422, "Kreator zapisuje tylko plany ogólne (meta.mode = general).")
    data = copy.deepcopy(body.plan)
    wanted = (body.custom_name or "").strip() or data["meta"].get("name") or ""
    name = unique_name(db, user_id, wanted)
    data["meta"]["name"] = name
    data["meta"]["source"] = body.source
    plan = Plan(
        user_id=user_id,
        name=name,
        data=data,
        mode="general",
        source=body.source,
        is_active=False,
    )
    db.add(plan)
    db.flush()
    db.add(PlanSettings(plan_id=plan.id, tm={}, adj={}, collars=False))
    if body.activate:
        _activate(db, plan)
    db.flush()
    season = Loaded(db, user_id, plan).season
    db.commit()
    return CommitOut(
        plan_id=plan.id,
        plan_name=name,
        weeks=len(season),
        sessions=len(core.all_sessions(season)),
    )
