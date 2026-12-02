"""Stan serwera oraz import danych zdrowotnych ze Skrótów (dokumentacja 6.2)."""

import datetime as dt
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import __version__
from app.api.deps import require_ingest_token, require_user
from app.config import Settings, get_settings
from app.core.health_daily import MIN_STEP_DAYS, steps_average
from app.core.health_ingest import IngestError, parse_ingest
from app.db import repo
from app.db.session import get_db
from app.services.health_steps import load_daily_steps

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


@router.post(
    "/health/ingest", response_model=IngestOut, dependencies=[Depends(require_ingest_token)]
)
def ingest(
    body: IngestIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> IngestOut:
    """Idempotentne: ta sama próbka (typ, początek, źródło) wysłana ponownie nie dubluje się."""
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
    except IngestError as exc:
        raise HTTPException(422, str(exc)) from exc
    inserted, updated = repo.upsert_health_samples(db, samples)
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
def summary(db: Session = Depends(get_db)) -> list[dict]:
    """Co i kiedy ostatnio dotarło: ekran diagnostyczny próby B."""
    return repo.health_summary(db)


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
) -> StepsOut:
    """Kroki z Apple Zdrowie: dzień po dniu i średnia, której używa profil."""
    zone = ZoneInfo(settings.default_timezone)
    daily = load_daily_steps(db, today - dt.timedelta(days=28), today, zone)
    average = steps_average(daily, today)
    week = [today - dt.timedelta(days=n) for n in range(6, -1, -1)]
    return StepsOut(
        days=[StepsDay(date=day, steps=daily.get(day)) for day in week],
        average=average.average if average else None,
        # Ile pełnych dni z krokami jest w oknie, także gdy to jeszcze za mało na średnią.
        min_days=MIN_STEP_DAYS,
        average_days=sum(1 for day, n in daily.items() if day < today and n > 0),
    )
