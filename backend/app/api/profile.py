"""Profil użytkownika i wyliczony z niego plan: kalorie i cele makroskładników.

Plan to propozycja. Cele dzienne zmieniają się dopiero, gdy użytkownik je zatwierdzi
(frontend zapisuje `plan.goals` przez `PUT /api/targets/{od_dnia}`).
"""

import datetime as dt
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import require_user
from app.api.diet import Per100 as Goals
from app.api.training import load_or_none
from app.api.weight import weights_for
from app.config import Settings, get_settings
from app.core.energy import weight_rate
from app.core.health_daily import STEPS_WINDOW_DAYS, steps_average
from app.core.profile import Goal, Lifestyle, Profile, Sex, plan_for, profile_errors
from app.core.text_pl import num as _pl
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


class ProfileOut(BaseModel):
    profile: ProfileBody | None  # None = profilu jeszcze nie wypełniono
    plan: PlanOut | None
    measured: MeasuredOut | None = None  # tylko przy `use_measurements`


def _today(settings: Settings) -> dt.date:
    """Dzisiejsza data w strefie użytkownika: od niej zależy wiek."""
    return dt.datetime.now(ZoneInfo(settings.default_timezone)).date()


def _measured(db: Session, today: dt.date, zone: ZoneInfo) -> MeasuredOut:
    """Trend masy ciała (wpisy, Apple Zdrowie, trening) i średnia kroków z Apple Zdrowie."""
    data = load_or_none(db)
    weights = weights_for(db, data, today - dt.timedelta(days=WEIGHT_WINDOW_DAYS), today, zone)
    rate = weight_rate({day: m.kg for day, m in weights.items()}, today)
    steps = steps_average(
        load_daily_steps(db, today - dt.timedelta(days=STEPS_WINDOW_DAYS), today, zone), today
    )
    return MeasuredOut(
        weight_kg=round(rate.trend_kg, 1) if rate else None,
        steps_per_day=steps.average if steps else None,
        steps_days=steps.days if steps else 0,
    )


def _out(
    row: UserProfile | None, today: dt.date, db: Session | None = None, zone: ZoneInfo | None = None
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
    sources = []
    if row.use_measurements and db is not None and zone is not None:
        measured = _measured(db, today, zone)
        if measured.weight_kg is not None:
            fields["weight_kg"] = measured.weight_kg
            sources.append(f"Masa ciała {_pl(measured.weight_kg, 1)} kg: trend z pomiarów (7 dni).")
        if measured.steps_per_day is not None:
            fields["steps_per_day"] = measured.steps_per_day
            sources.append(
                f"Kroki {measured.steps_per_day}: średnia z Apple Zdrowie "
                f"z {measured.steps_days} dni."
            )
    plan = plan_for(Profile(**fields), today)
    return ProfileOut(
        profile=body,
        plan=PlanOut(
            **{
                **vars(plan),
                "goals": Goals(**plan.goals),
                "parts": [EnergyPartOut(**vars(part)) for part in plan.parts],
                "notes": [*sources, *plan.notes],
            }
        ),
        measured=measured,
    )


@router.get("", response_model=ProfileOut)
def get_profile(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> ProfileOut:
    zone = ZoneInfo(settings.default_timezone)
    return _out(db.get(UserProfile, PROFILE_ID), _today(settings), db, zone)


@router.put("", response_model=ProfileOut)
def put_profile(
    body: ProfileBody,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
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
    return _out(row, today, db, ZoneInfo(settings.default_timezone))
