"""Profil użytkownika i wyliczony z niego plan: kalorie i cele makroskładników.

Plan to propozycja. Cele dzienne zmieniają się dopiero, gdy użytkownik je zatwierdzi
(frontend zapisuje `plan.goals` przez `PUT /api/targets/{od_dnia}`).
"""

import datetime as dt
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_user_id, require_user
from app.api.diet import Per100 as Goals
from app.api.training import load_or_none
from app.api.weight import weights_for
from app.config import Settings, get_settings
from app.core.energy import (
    BLEND_FULL_DAYS,
    TdeeEstimate,
    adaptive_tdee,
    blend_tdee,
    weight_rate,
    weight_trend,
)
from app.core.health_daily import STEPS_WINDOW_DAYS, steps_average
from app.core.profile import Goal, Lifestyle, Profile, Sex, plan_for, profile_errors
from app.core.text_pl import num as _pl
from app.db import repo
from app.db.models import UserProfile, utcnow
from app.db.session import get_db
from app.services.health_steps import load_daily_steps

router = APIRouter(prefix="/api/profile", tags=["profile"], dependencies=[Depends(require_user)])

PROFILE_ID = 1
WEIGHT_WINDOW_DAYS = 35  # trend z 7 dni i zapas na przerwę w ważeniu


class ProfileBody(BaseModel):
    sex: Sex
    birth_date: dt.date
    height_cm: float
    weight_kg: float
    lifestyle: Lifestyle
    steps_per_day: int = Field(ge=0, le=40_000)
    strength_sessions_week: int = Field(ge=0, le=14)
    strength_minutes: int = Field(default=60, ge=0, le=240)
    cardio_minutes_week: int = Field(default=0, ge=0, le=1500)
    goal: Goal
    pace_kg_week: float
    protein_g_per_kg: float | None = None
    # Pominięte (zapis z kolejki sprzed tej wersji): tak jak domyślnie, z pomiarów.
    use_measurements: bool = True


class MeasuredOut(BaseModel):
    """Wartości z pomiarów, których użył plan zamiast wpisanych (None: za mało pomiarów)."""

    weight_kg: float | None
    steps_per_day: int | None
    steps_days: int  # z ilu dni średnia kroków
    # Zapotrzebowanie z wagi i dziennika (02.12.2026).
    tdee_kcal: float | None  # z danych; None: za mało danych
    tdee_share: float  # ile z danych bierze plan (0–1)
    weight_days: int  # dni z pomiarem wagi w ostatnich 28
    food_days: int  # pełne dni dziennika w ostatnich 28 (bez dzisiejszego)


class EnergyPartOut(BaseModel):
    key: str
    label: str
    kcal: float
    detail: str


class PlanOut(BaseModel):
    age: int
    bmr: float
    tdee: float
    parts: list[EnergyPartOut]
    kcal: float
    adjustment: float
    pace_kg_week: float
    protein_g_per_kg: float
    goals: Goals
    notes: list[str]
    warnings: list[str]
    formula_tdee: float  # zapotrzebowanie ze wzoru, do porównania z `tdee`


class ProfileOut(BaseModel):
    profile: ProfileBody | None  # None = profilu jeszcze nie wypełniono
    plan: PlanOut | None
    measured: MeasuredOut | None = None  # tylko przy `use_measurements`


def _today(settings: Settings) -> dt.date:
    """Dzisiejsza data w strefie użytkownika: od niej zależy wiek."""
    return dt.datetime.now(ZoneInfo(settings.default_timezone)).date()


def _measured(
    db: Session, user_id: int, today: dt.date, zone: ZoneInfo
) -> tuple[MeasuredOut, TdeeEstimate | None]:
    """Trend masy ciała, średnia kroków i zapotrzebowanie z wagi i dziennika."""
    data = load_or_none(db, user_id)
    first = today - dt.timedelta(days=WEIGHT_WINDOW_DAYS)
    weights = weights_for(db, user_id, data, first, today, zone)
    values = {day: m.kg for day, m in weights.items()}
    rate = weight_rate(values, today)
    steps_from = today - dt.timedelta(days=STEPS_WINDOW_DAYS)
    steps = steps_average(load_daily_steps(db, user_id, steps_from, today, zone), today)
    start = today - dt.timedelta(days=BLEND_FULL_DAYS)
    intake: dict[dt.date, float] = {}
    for entry in repo.meal_entries_between(db, start, today - dt.timedelta(days=1)):
        intake[entry.date] = intake.get(entry.date, 0.0) + (entry.kcal or 0.0)
    # Dzisiejszy dzień jeszcze trwa: jego jedzenie nie wchodzi do średniej.
    estimate = adaptive_tdee(intake, weight_trend(values), max_days=BLEND_FULL_DAYS)
    measured = MeasuredOut(
        weight_kg=round(rate.trend_kg, 1) if rate else None,
        steps_per_day=steps.average if steps else None,
        steps_days=steps.days if steps else 0,
        tdee_kcal=round(estimate.tdee_kcal) if estimate else None,
        tdee_share=0.0,
        weight_days=sum(1 for day in values if day >= start),
        food_days=sum(1 for kcal in intake.values() if kcal > 0),
    )
    return measured, estimate


def _out(
    row: UserProfile | None, today: dt.date, db: Session, user_id: int, zone: ZoneInfo
) -> ProfileOut:
    if row is None:
        return ProfileOut(profile=None, plan=None)
    body = ProfileBody(
        sex=row.sex,
        birth_date=row.birth_date,
        height_cm=row.height_cm,
        weight_kg=row.weight_kg,
        lifestyle=row.lifestyle,
        steps_per_day=row.steps_per_day,
        strength_sessions_week=row.strength_sessions_week,
        strength_minutes=row.strength_minutes,
        cardio_minutes_week=row.cardio_minutes_week,
        goal=row.goal,
        pace_kg_week=row.pace_kg_week,
        protein_g_per_kg=row.protein_g_per_kg,
        use_measurements=row.use_measurements,
    )
    fields = body.model_dump(exclude={"use_measurements"})
    measured = None
    estimate = None
    sources = []
    if row.use_measurements:
        measured, estimate = _measured(db, user_id, today, zone)
        if measured.weight_kg is not None:
            fields["weight_kg"] = measured.weight_kg
            sources.append(f"Masa ciała {_pl(measured.weight_kg, 1)} kg: trend z pomiarów (7 dni).")
        if measured.steps_per_day is not None:
            fields["steps_per_day"] = measured.steps_per_day
            sources.append(
                f"Kroki {measured.steps_per_day}: średnia z Apple Zdrowie "
                f"z {measured.steps_days} dni."
            )
    profile = Profile(**fields)
    blend = blend_tdee(plan_for(profile, today).formula_tdee, estimate)
    plan = plan_for(profile, today, blend.tdee_kcal if blend.data_share > 0 else None)
    if blend.note:
        sources.append(blend.note)
    if measured is not None:
        measured.tdee_share = round(blend.data_share, 2)
    return ProfileOut(
        profile=body,
        plan=PlanOut(
            **{
                **vars(plan),
                "goals": Goals(**plan.goals),
                "parts": [EnergyPartOut(**vars(part)) for part in plan.parts],
                "notes": [*sources, *plan.notes],
                "warnings": [*([blend.warning] if blend.warning else []), *plan.warnings],
            }
        ),
        measured=measured,
    )


@router.get("", response_model=ProfileOut)
def get_profile(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(current_user_id),
) -> ProfileOut:
    zone = ZoneInfo(settings.default_timezone)
    return _out(db.get(UserProfile, PROFILE_ID), _today(settings), db, user_id, zone)


@router.put("", response_model=ProfileOut)
def put_profile(
    body: ProfileBody,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(current_user_id),
) -> ProfileOut:
    """Zapisuje profil (idempotentne: cały profil jednym zapisem) i zwraca nowy plan."""
    today = _today(settings)
    if errors := profile_errors(Profile(**body.model_dump(exclude={"use_measurements"})), today):
        raise HTTPException(422, " ".join(errors))
    row = db.get(UserProfile, PROFILE_ID)
    if row is None:
        row = UserProfile(id=PROFILE_ID, **body.model_dump())
        db.add(row)
    else:
        for name, value in body.model_dump().items():
            setattr(row, name, value)
        row.updated_at = utcnow()
    db.commit()
    return _out(row, today, db, user_id, ZoneInfo(settings.default_timezone))
