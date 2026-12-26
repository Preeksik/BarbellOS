"""Stan serwera oraz import danych zdrowotnych ze Skrótów (dokumentacja 6.2)."""

import datetime as dt
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import __version__
from app.api.deps import current_user_id, require_ingest_token, require_user
from app.config import Settings, get_settings
from app.core.health_daily import MIN_STEP_DAYS, steps_average
from app.core.health_ingest import IngestError, parse_ingest
from app.core.recovery import HRV_BASELINE_DAYS, recovery
from app.core.vitals import condense
from app.db import repo
from app.db.session import get_db
from app.services.health_recovery import load_nights
from app.services.health_steps import load_daily_steps
from app.services.health_vitals import load_vitals

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/healthz")
def healthz() -> dict:
    """Lekki endpoint dla podtrzymania (cron co 14 min). Celowo nie dotyka bazy."""
    return {"status": "ok", "version": __version__}


class IngestIn(BaseModel):
    """Listy równoległe albo tekst z jedną wartością w linii (tak zwracają dane Skróty)."""

    type: str
    starts: list[str] | str
    values: list[float | str] | str
    ends: list[str] | str | None = None
    unit: str | None = None
    source: str = "shortcuts"


class IngestOut(BaseModel):
    received: int
    inserted: int
    updated: int


@router.post("/health/ingest", response_model=IngestOut)
def ingest(
    body: IngestIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(require_ingest_token),
) -> IngestOut:
    """Idempotentne: ta sama próbka (typ, początek, źródło) wysłana ponownie nie dubluje się.

    Próbki trafiają na konto wskazane przez token (`require_ingest_token`).
    """
    try:
        samples = parse_ingest(
            type=body.type,
            starts=body.starts,
            values=body.values,
            ends=body.ends,
            unit=body.unit,
            source=body.source,
            default_timezone=settings.default_timezone,
        )
        stored = condense(samples)  # tętno i saturacja: średnie z 10 minut
    except IngestError as exc:
        raise HTTPException(422, str(exc)) from exc
    inserted, updated = repo.upsert_health_samples(db, user_id, stored)
    return IngestOut(received=len(samples), inserted=inserted, updated=updated)


class TypeSummary(BaseModel):
    type: str
    count: int
    last_starts_at: datetime | None
    last_value: float | None
    last_label: str | None
    unit: str | None
    source: str | None
    last_received_at: datetime | None


@router.get(
    "/health/summary", response_model=list[TypeSummary], dependencies=[Depends(require_user)]
)
def summary(db: Session = Depends(get_db), user_id: int = Depends(current_user_id)) -> list[dict]:
    """Co i kiedy ostatnio dotarło: ekran diagnostyczny próby B."""
    return repo.health_summary(db, user_id)


class StepsDay(BaseModel):
    date: dt.date
    steps: int | None  # None: brak danych z tego dnia


class StepsOut(BaseModel):
    days: list[StepsDay]  # ostatnie 7 dni, od najstarszego, z dzisiejszym
    average: int | None  # średnia z 28 pełnych dni (jak w profilu)
    average_days: int  # pełne dni z krokami w oknie 28 dni
    min_days: int  # od ilu dni profil bierze średnią


@router.get("/health/steps", response_model=StepsOut, dependencies=[Depends(require_user)])
def steps(
    today: dt.date = Query(),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(current_user_id),
) -> StepsOut:
    """Kroki z Apple Zdrowie: dzień po dniu i średnia, której używa profil."""
    zone = ZoneInfo(settings.default_timezone)
    daily = load_daily_steps(db, user_id, today - dt.timedelta(days=28), today, zone)
    average = steps_average(daily, today)
    week = [today - dt.timedelta(days=n) for n in range(6, -1, -1)]
    return StepsOut(
        days=[StepsDay(date=day, steps=daily.get(day)) for day in week],
        average=average.average if average else None,
        # Ile pełnych dni z krokami jest w oknie, także gdy to jeszcze za mało na średnią.
        min_days=MIN_STEP_DAYS,
        average_days=sum(1 for day, n in daily.items() if day < today and n > 0),
    )


class RecoverySignal(BaseModel):
    key: str  # sleep | hrv | resting_hr
    name: str
    today: str | None  # None: brak pomiaru z tej nocy
    usual: str | None  # None: za mało nocy na średnią
    flagged: bool


class RecoveryNight(BaseModel):
    date: dt.date  # poranek po nocy
    sleep_min: int | None
    hrv_ms: float | None
    resting_hr: float | None


class RecoveryOut(BaseModel):
    state: str  # collecting | no_data | green | yellow | red
    headline: str
    signals: list[RecoverySignal]
    collected: int  # noce z pomiarem w oknie średniej
    needed: int  # od ilu nocy działa wskaźnik
    nights: list[RecoveryNight]  # ostatnie 7, od najstarszej, z dzisiejszą


@router.get("/health/recovery", response_model=RecoveryOut, dependencies=[Depends(require_user)])
def recovery_today(
    today: dt.date = Query(),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(current_user_id),
) -> RecoveryOut:
    """Wskaźnik regeneracji na dziś rano (dokumentacja 6.3) i ostatni tydzień nocy."""
    zone = ZoneInfo(settings.default_timezone)
    first = today - dt.timedelta(days=HRV_BASELINE_DAYS)
    sleep, hrv, resting = load_nights(db, user_id, first, today, zone)
    result = recovery(sleep, hrv, resting, today)
    week = [today - dt.timedelta(days=n) for n in range(6, -1, -1)]
    return RecoveryOut(
        state=result.state,
        headline=result.headline,
        signals=[RecoverySignal(**vars(s)) for s in result.signals],
        collected=result.collected,
        needed=result.needed,
        nights=[
            RecoveryNight(
                date=day,
                sleep_min=sleep.get(day),
                hrv_ms=round(hrv[day], 1) if day in hrv else None,
                resting_hr=round(resting[day], 1) if day in resting else None,
            )
            for day in week
        ],
    )


class HeartPointOut(BaseModel):
    minute: int  # od północy, według zegara użytkownika
    bpm: int


class HeartOut(BaseModel):
    date: dt.date
    average: int | None  # None: brak pomiarów z tego dnia
    low: HeartPointOut | None
    high: HeartPointOut | None
    points: list[HeartPointOut]  # średnie z 10 minut
    hours: list[HeartPointOut]  # średnie z godzin


@router.get(
    "/health/heart-rate/{day}", response_model=HeartOut, dependencies=[Depends(require_user)]
)
def heart_rate(
    day: dt.date,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(current_user_id),
) -> HeartOut:
    """Tętno jednego dnia do wykresu (dokumentacja 6.6)."""
    zone = ZoneInfo(settings.default_timezone)
    heart = load_vitals(db, user_id, day, day, zone).heart.get(day)
    if heart is None:
        return HeartOut(date=day, average=None, low=None, high=None, points=[], hours=[])
    return HeartOut(
        date=day,
        average=heart.average,
        low=HeartPointOut(**vars(heart.low)),
        high=HeartPointOut(**vars(heart.high)),
        points=[HeartPointOut(**vars(p)) for p in heart.points],
        hours=[HeartPointOut(**vars(p)) for p in heart.hours],
    )


class VitalsDay(BaseModel):
    date: dt.date
    heart_avg: int | None
    heart_high: int | None
    spo2_avg: int | None
    spo2_low: int | None
    energy_kcal: int | None  # szacunek opaski, nie wchodzi do celu kalorii


class VitalsOut(BaseModel):
    days: list[VitalsDay]  # ostatnie 7 dni, od najstarszego, z dzisiejszym


@router.get("/health/vitals", response_model=VitalsOut, dependencies=[Depends(require_user)])
def vitals(
    today: dt.date = Query(),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(current_user_id),
) -> VitalsOut:
    """Tętno, saturacja i energia aktywna z ostatniego tygodnia (dokumentacja 6.6)."""
    zone = ZoneInfo(settings.default_timezone)
    week = [today - dt.timedelta(days=n) for n in range(6, -1, -1)]
    data = load_vitals(db, user_id, week[0], today, zone)
    days = []
    for day in week:
        heart, spo2 = data.heart.get(day), data.spo2.get(day)
        days.append(
            VitalsDay(
                date=day,
                heart_avg=heart.average if heart else None,
                heart_high=heart.high.bpm if heart else None,
                spo2_avg=spo2.average if spo2 else None,
                spo2_low=spo2.low if spo2 else None,
                energy_kcal=data.energy.get(day),
            )
        )
    return VitalsOut(days=days)
