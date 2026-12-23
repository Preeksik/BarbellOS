"""Masa ciała i waga na start (30.11.2026, dokumentacja 7.4).

Zapisy są idempotentne (PUT z datą), bo mogą czekać w kolejce offline (AGENTS.md, zasada 5).
"""

import datetime as dt
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user_id, require_user
from app.api.training import Loaded, load_or_none
from app.config import Settings, get_settings
from app.core import meet_weight as core
from app.core import season
from app.core.energy import weight_rate, weight_trend
from app.db.models import BodyWeight, MeetWeek, MeetWeekCheck, utcnow
from app.db.session import get_db
from app.services.weights import load_weights

router = APIRouter(prefix="/api", tags=["weight"], dependencies=[Depends(require_user)])

HISTORY_DAYS = 90
Field_ = Literal["food", "sodium", "fluids", "after"]
assert set(Field_.__args__) == set(core.FIELDS)


class WeightIn(BaseModel):
    kg: float


class WeightEntryOut(BaseModel):
    date: dt.date
    kg: float
    source: Literal["manual", "health", "session"]
    trend: float | None


class StartOut(BaseModel):
    state: Literal["past", "no_weight", "within", "early", "diet", "fast", "final", "beyond"]
    meet_name: str
    meet_date: dt.date
    days: int
    limit_kg: float
    trend_kg: float | None
    over_kg: float | None
    pace_needed: float | None
    max_pace: float | None
    projected_kg: float | None
    warnings_from: dt.date
    message: str
    options: list[str]


class WeightOut(BaseModel):
    entries: list[WeightEntryOut]  # od najstarszego, ostatnie 90 dni
    trend_kg: float | None  # None, gdy ostatni pomiar jest starszy niż tydzień
    rate_week: float | None  # zmiana trendu na tydzień
    start: StartOut | None  # None: bez planu albo bez limitu kategorii


class TemplateDayBody(BaseModel):
    days_before: int
    target_kg: float | None = None
    food: str = Field(default="", max_length=500)
    sodium: str = Field(default="", max_length=500)
    fluids: str = Field(default="", max_length=500)
    after: str = Field(default="", max_length=500)


class MeetWeekIn(BaseModel):
    threshold_percent: float = core.DEFAULT_THRESHOLD
    days: list[TemplateDayBody] = Field(max_length=core.LAST_DAYS + 1)


class PlanItemOut(BaseModel):
    field: Field_
    label: str
    text: str
    done: bool


class PlanDayOut(BaseModel):
    date: dt.date
    days_before: int
    target_kg: float | None
    weight_kg: float | None
    diff_kg: float | None
    items: list[PlanItemOut]


class MeetWeekOut(BaseModel):
    meet_date: dt.date | None
    threshold_percent: float
    fields: dict[str, str]
    template: list[TemplateDayBody]  # zawsze 8 dni, od 7 przed startem do startu
    days: list[PlanDayOut]  # wypełnione dni z datami


class CheckIn(BaseModel):
    done: bool


def _zone(settings: Settings = Depends(get_settings)) -> ZoneInfo:
    return ZoneInfo(settings.default_timezone)


def weights_for(
    db: Session,
    user_id: int,
    data: Loaded | None,
    start: dt.date,
    end: dt.date,
    zone: ZoneInfo,
) -> dict[dt.date, core.Measurement]:
    return load_weights(
        db, user_id, data.season if data else [], data.logs if data else {}, start, end, zone
    )


def meet_limit(data: Loaded | None) -> float | None:
    """Limit kategorii na zawodach; plan bez zawodów (ogólny) go nie ma."""
    if data is None or data.meet is None:
        return None
    return season.number((data.plan.get("meta") or {}).get("weight_class_kg"))


def threshold(db: Session, user_id: int) -> float:
    row = db.get(MeetWeek, user_id)
    return row.threshold_percent if row else core.DEFAULT_THRESHOLD


def template(db: Session, user_id: int) -> list[core.TemplateDay]:
    row = db.get(MeetWeek, user_id)
    return [
        core.TemplateDay(
            d["days_before"],
            d.get("target_kg"),
            {k: d[k] for k in core.FIELDS if d.get(k)},
        )
        for d in (row.days if row else [])
    ]


def _checks(db: Session, user_id: int, start: dt.date, end: dt.date) -> list[tuple[dt.date, str]]:
    rows = db.scalars(
        select(MeetWeekCheck).where(
            MeetWeekCheck.user_id == user_id,
            MeetWeekCheck.date >= start,
            MeetWeekCheck.date <= end,
        )
    )
    return [(row.date, row.field) for row in rows]


@router.get("/weight", response_model=WeightOut)
def get_weight(
    today: dt.date = Query(),
    db: Session = Depends(get_db),
    zone: ZoneInfo = Depends(_zone),
    user_id: int = Depends(current_user_id),
) -> WeightOut:
    """Pomiary z 90 dni, trend i różnica do limitu na zawodach."""
    data = load_or_none(db, user_id)
    start = today - dt.timedelta(days=HISTORY_DAYS - 1)
    weights = weights_for(db, user_id, data, start, today, zone)
    values = {day: m.kg for day, m in weights.items()}
    trend = weight_trend(values)
    rate = weight_rate(values, today)
    limit = meet_limit(data)
    status = None
    if data is not None and data.meet is not None and limit:
        found = core.start_status(
            rate.trend_kg if rate else None,
            rate.per_week if rate else None,
            data.meet,
            limit,
            today,
            threshold(db, user_id),
        )
        meet_name = (data.plan.get("meta") or {}).get("meet_name") or "Zawody"
        status = StartOut(**{**vars(found), "options": list(found.options)}, meet_name=meet_name)
    return WeightOut(
        entries=[
            WeightEntryOut(date=day, kg=m.kg, source=m.source, trend=trend.get(day))
            for day, m in weights.items()
        ],
        trend_kg=rate.trend_kg if rate else None,
        rate_week=rate.per_week if rate else None,
        start=status,
    )


@router.put("/weight/{day}", status_code=204)
def put_weight(
    day: dt.date,
    body: WeightIn,
    db: Session = Depends(get_db),
    zone: ZoneInfo = Depends(_zone),
    user_id: int = Depends(current_user_id),
) -> None:
    """Poranna waga na dzień; ponowny zapis zastępuje."""
    if errors := core.weight_errors(body.kg, day, dt.datetime.now(zone).date()):
        raise HTTPException(422, " ".join(errors))
    row = db.get(BodyWeight, (user_id, day))
    if row is None:
        db.add(BodyWeight(user_id=user_id, date=day, kg=body.kg))
    else:
        row.kg, row.updated_at = body.kg, utcnow()
    db.commit()


@router.delete("/weight/{day}", status_code=204)
def delete_weight(
    day: dt.date, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> None:
    """Usuwa wpis ręczny. Pomiar z Apple Zdrowie albo z treningu z tego dnia wraca."""
    row = db.get(BodyWeight, (user_id, day))
    if row is not None:
        db.delete(row)
        db.commit()


@router.get("/meet-week", response_model=MeetWeekOut)
def get_meet_week(
    db: Session = Depends(get_db),
    zone: ZoneInfo = Depends(_zone),
    user_id: int = Depends(current_user_id),
) -> MeetWeekOut:
    """Szablon tygodnia startowego i ten sam szablon rozłożony na daty."""
    data = load_or_none(db, user_id)
    days = template(db, user_id)
    by_n = {d.days_before: d for d in days}
    rows = []
    for n in range(core.LAST_DAYS, -1, -1):
        day = by_n.get(n)
        rows.append(
            TemplateDayBody(
                days_before=n,
                target_kg=day.target_kg if day else None,
                **{k: (day.texts.get(k, "") if day else "") for k in core.FIELDS},
            )
        )
    plan = []
    if data is not None and data.meet is not None:
        start = data.meet - dt.timedelta(days=core.LAST_DAYS)
        plan = core.plan_days(
            days,
            data.meet,
            weights_for(db, user_id, data, start, data.meet, zone),
            _checks(db, user_id, start, data.meet),
        )
    return MeetWeekOut(
        meet_date=data.meet if data else None,
        threshold_percent=threshold(db, user_id),
        fields=core.FIELDS,
        template=rows,
        days=[
            PlanDayOut(**{**vars(d), "items": [PlanItemOut(**vars(i)) for i in d.items]})
            for d in plan
        ],
    )


@router.put("/meet-week", status_code=204)
def put_meet_week(
    body: MeetWeekIn, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> None:
    """Cały szablon jednym zapisem. Wartości wpisuje użytkownik, aplikacja ich nie zmienia."""
    days = [
        core.TemplateDay(
            d.days_before,
            d.target_kg,
            {k: text for k in core.FIELDS if (text := getattr(d, k).strip())},
        )
        for d in body.days
    ]
    if errors := core.template_errors(days, body.threshold_percent):
        raise HTTPException(422, " ".join(errors))
    stored = [
        {"days_before": d.days_before, "target_kg": d.target_kg, **d.texts}
        for d in days
        if d.texts or d.target_kg is not None
    ]
    row = db.get(MeetWeek, user_id)
    if row is None:
        db.add(MeetWeek(user_id=user_id, days=stored, threshold_percent=body.threshold_percent))
    else:
        row.days, row.threshold_percent = stored, body.threshold_percent
        row.updated_at = utcnow()
    db.commit()


@router.put("/meet-week/checks/{day}/{field}", status_code=204)
def put_check(
    day: dt.date,
    field: Field_,
    body: CheckIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> None:
    """Odhaczenie pozycji dnia: wiersz jest = zrobione."""
    row = db.get(MeetWeekCheck, (user_id, day, field))
    if body.done and row is None:
        db.add(MeetWeekCheck(user_id=user_id, date=day, field=field))
    elif not body.done and row is not None:
        db.delete(row)
    db.commit()
