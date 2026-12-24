"""Suplementacja (23.11.2026): lista suplementów i odhaczanie w Diecie.

Każdy zapis jest idempotentny, bo może czekać w kolejce offline (AGENTS.md, zasada 5):
suplement ma UUID z telefonu, a stan dnia zapisuje się w całości (lista wziętych).
"""

import datetime as dt
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.api.deps import current_user_id, require_user
from app.core.micros import MICRO_LIMITS
from app.core.supplements import (
    HISTORY_DAYS,
    Extra,
    as_yesterday,
    default_dose,
    extra_errors,
    last_days,
    portion_errors,
    portion_ratio,
    streak,
    supplement_errors,
    to_native,
)
from app.db import repo
from app.db.models import Supplement, SupplementIntake, SupplementNutrient, utcnow
from app.db.session import get_db

router = APIRouter(
    prefix="/api/supplements", tags=["supplements"], dependencies=[Depends(require_user)]
)

NOT_FOUND = "Nie ma takiego suplementu."
STREAK_LOOKBACK_DAYS = 366  # seria dłuższa niż rok i tak wyświetla się jako „365+"


class SupplementMicroIn(BaseModel):
    """Składnik w jednostce z opakowania (np. witamina D 2000 IU).

    Ilość na porcję z etykiety, a bez podanej porcji na jedną dawkę.
    """

    nutrient_id: str
    amount: float
    unit: str = Field(max_length=8)  # mg | µg | IU (IU tylko dla witaminy D)


class SupplementMicroOut(BaseModel):
    nutrient_id: str
    amount: float  # w dawce, którą bierzesz; jednostka słownika składników (mg albo µg)
    label_amount: float  # na porcję z etykiety (do formularza)


class ExtraIn(BaseModel):
    """Składnik spoza słownika (kolagen, MSM), ilość jak na etykiecie."""

    name: str = Field(max_length=200)
    amount: float
    unit: str = Field(max_length=16)


class ExtraOut(BaseModel):
    name: str
    amount: float  # w dawce, którą bierzesz
    label_amount: float
    unit: str


class SupplementIn(BaseModel):
    name: str = Field(max_length=200)
    dose: str | None = Field(default=None, max_length=200)
    # Skład dawki (24.11.2026): witaminy z suplementów liczą się do pokrycia norm tygodnia.
    micros: list[SupplementMicroIn] = Field(default_factory=list, max_length=20)
    # Porcja (30.11.2026): skład na `serving_amount`, a bierzesz `taken_amount`.
    serving_amount: float | None = None
    taken_amount: float | None = None
    amount_unit: str | None = Field(default=None, max_length=16)
    extras: list[ExtraIn] = Field(default_factory=list, max_length=30)
    # Tylko ten dzień. Pominięte: bez zmian; jawny null: zostaje na stałe.
    only_on: dt.date | None = None


class SupplementDayItem(BaseModel):
    id: uuid.UUID
    name: str
    dose: str | None
    taken: bool
    streak: int  # dni z rzędu do tego dnia (bez dziś, jeśli jeszcze nie wzięty)
    last7: list[bool]  # ostatnie 7 dni, od najstarszego
    micros: list[SupplementMicroOut]  # skład dawki
    serving_amount: float | None = None
    taken_amount: float | None = None
    amount_unit: str | None = None
    extras: list[ExtraOut] = []
    only_on: dt.date | None = None


class SupplementDayOut(BaseModel):
    date: dt.date
    supplements: list[SupplementDayItem]
    taken_ids: list[uuid.UUID]
    yesterday_ids: list[uuid.UUID]  # wzięte dzień wcześniej: podgląd „To co wczoraj"
    recent_once: list[SupplementDayItem] = []  # ostatnie jednorazowe, do ponownego dodania


class DayIn(BaseModel):
    taken_ids: list[uuid.UUID]


def _active(db: Session, user_id: int, day: dt.date) -> list[Supplement]:
    """Lista na dzień: stałe i jednorazowe z tego dnia."""
    return list(
        db.scalars(
            select(Supplement)
            .where(
                Supplement.user_id == user_id,
                Supplement.archived_at.is_(None),
                or_(Supplement.only_on.is_(None), Supplement.only_on == day),
            )
            # Jednorazowe pod stałymi (NULL w różnych bazach sortuje się różnie, stąd warunek).
            .order_by(Supplement.only_on.is_not(None), Supplement.created_at, Supplement.name)
        )
    )


RECENT_ONCE = 5


def _recent_once(db: Session, user_id: int, day: dt.date) -> list[Supplement]:
    """Ostatnie jednorazowe z innych dni, każda nazwa raz."""
    out: dict[str, Supplement] = {}
    for s in db.scalars(
        select(Supplement)
        .where(
            Supplement.user_id == user_id,
            Supplement.only_on.is_not(None),
            Supplement.only_on != day,
        )
        .order_by(Supplement.only_on.desc(), Supplement.created_at.desc())
        .limit(50)
    ):
        out.setdefault(s.name.casefold(), s)
    return list(out.values())[:RECENT_ONCE]


def _taken_on(db: Session, user_id: int, day: dt.date) -> set[uuid.UUID]:
    return set(repo.supplement_intakes_between(db, user_id, day, day))


def _set_day(db: Session, user_id: int, day: dt.date, wanted: list[uuid.UUID]) -> None:
    known = set(
        db.scalars(
            select(Supplement.id).where(Supplement.user_id == user_id, Supplement.id.in_(wanted))
        )
    )
    if missing := [str(i) for i in wanted if i not in known]:
        raise HTTPException(404, f"Nie ma suplementów: {', '.join(missing)}.")
    current = _taken_on(db, user_id, day)
    # Tylko to, co konto widziało na liście: odhaczenia usuniętych z listy to historia (4.12),
    # a odhaczenia innych kont z tego dnia nie mogą zniknąć.
    visible = {s.id for s in _active(db, user_id, day)}
    db.execute(
        delete(SupplementIntake).where(
            SupplementIntake.date == day,
            SupplementIntake.supplement_id.in_(visible - set(wanted)),
        )
    )
    db.add_all(
        SupplementIntake(date=day, supplement_id=i)
        for i in dict.fromkeys(wanted)
        if i not in current
    )
    db.commit()


@router.get("/day/{day}", response_model=SupplementDayOut)
def get_day(
    day: dt.date, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> SupplementDayOut:
    """Lista suplementów z tym, co wzięte w `day`, serią dni i ostatnim tygodniem."""
    supplements = _active(db, user_id, day)
    once = _recent_once(db, user_id, day)
    rows = db.execute(
        select(SupplementIntake.supplement_id, SupplementIntake.date)
        .join(Supplement, Supplement.id == SupplementIntake.supplement_id)
        .where(
            Supplement.user_id == user_id,
            SupplementIntake.date <= day,
            SupplementIntake.date > day - dt.timedelta(days=STREAK_LOOKBACK_DAYS),
        )
    ).all()
    taken_by: dict[uuid.UUID, set[dt.date]] = {}
    for supplement_id, taken_day in rows:
        taken_by.setdefault(supplement_id, set()).add(taken_day)
    active_ids = [s.id for s in supplements]
    yesterday = day - dt.timedelta(days=1)
    nutrients: dict[uuid.UUID, list[SupplementNutrient]] = {}
    for row in db.scalars(
        select(SupplementNutrient).where(
            SupplementNutrient.supplement_id.in_([*active_ids, *(s.id for s in once)])
        )
    ):
        nutrients.setdefault(row.supplement_id, []).append(row)

    def item(s: Supplement) -> SupplementDayItem:
        taken = taken_by.get(s.id, set())
        ratio = portion_ratio(s.serving_amount, s.taken_amount)
        return SupplementDayItem(
            id=s.id,
            name=s.name,
            dose=s.dose,
            taken=day in taken,
            streak=streak(taken, day),
            last7=last_days(taken, day, HISTORY_DAYS),
            micros=[
                SupplementMicroOut(
                    nutrient_id=n.nutrient_id,
                    amount=n.amount,
                    label_amount=n.label_amount if n.label_amount is not None else n.amount,
                )
                for n in nutrients.get(s.id, [])
            ],
            serving_amount=s.serving_amount,
            taken_amount=s.taken_amount,
            amount_unit=s.amount_unit,
            extras=[
                ExtraOut(
                    name=e["name"],
                    amount=round(e["amount"] * ratio, 4),
                    label_amount=e["amount"],
                    unit=e["unit"],
                )
                for e in s.extras or []
            ],
            only_on=s.only_on,
        )

    return SupplementDayOut(
        date=day,
        supplements=[item(s) for s in supplements],
        recent_once=[item(s) for s in once],
        taken_ids=[i for i in active_ids if day in taken_by.get(i, set())],
        yesterday_ids=[i for i in active_ids if yesterday in taken_by.get(i, set())],
    )


@router.put("/day/{day}", status_code=204)
def put_day(
    day: dt.date,
    body: DayIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Stan dnia w całości: wzięte są dokładnie te suplementy. Powtórka niczego nie zmienia."""
    _set_day(db, user_id, day, body.taken_ids)
    return Response(status_code=204)


@router.post("/day/{day}/as-yesterday", status_code=204)
def like_yesterday(
    day: dt.date, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> Response:
    """„To co wczoraj": odhacza to, co wzięte dzień wcześniej, niczego nie odznaczając.

    Idempotentne (suma zbiorów), więc może czekać w kolejce offline.
    """
    active = [s.id for s in _active(db, user_id, day)]
    yesterday = _taken_on(db, user_id, day - dt.timedelta(days=1))
    wanted = as_yesterday(_taken_on(db, user_id, day), yesterday, active)
    _set_day(db, user_id, day, wanted)
    return Response(status_code=204)


def _native_micros(
    db: Session, micros: list[SupplementMicroIn], ratio: float
) -> dict[str, tuple[float, float]]:
    """Skład w jednostkach słownika: (w dawce, na porcję z etykiety). Nieznane: 422."""
    # Kofeina (grupa `other`) ma własny kafelek z godziną wzięcia, nie listę suplementów.
    units = {n.id: n.unit for n in repo.micro_nutrients(db)}
    out: dict[str, tuple[float, float]] = {}
    for micro in micros:
        if micro.nutrient_id not in units:
            raise HTTPException(422, f"Nieznany składnik: {micro.nutrient_id}.")
        try:
            amount = to_native(
                micro.nutrient_id, micro.amount, micro.unit, units[micro.nutrient_id]
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        label, amount = amount, amount * ratio
        limit = MICRO_LIMITS.get(micro.nutrient_id)
        if limit is not None and amount > limit:
            raise HTTPException(
                422,
                f"Za duża dawka {micro.nutrient_id}: "
                f"najwyżej {limit:g} {units[micro.nutrient_id]}.",
            )
        out[micro.nutrient_id] = (round(amount, 4), round(label, 4))
    return out


@router.put("/{supplement_id}", status_code=204)
def put_supplement(
    supplement_id: uuid.UUID,
    body: SupplementIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Dodaje suplement albo zmienia nazwę i dawkę. Usunięty wraca na listę przy zapisie."""
    supplement = db.get(Supplement, supplement_id)
    if supplement is not None and supplement.user_id != user_id:
        raise HTTPException(404, NOT_FOUND)
    dose = (body.dose or "").strip() or default_dose(body.taken_amount, body.amount_unit)
    extras = [Extra(e.name.strip(), e.amount, e.unit) for e in body.extras]
    errors = [
        *supplement_errors(body.name, dose),
        *portion_errors(body.serving_amount, body.taken_amount, body.amount_unit),
        *extra_errors(extras),
    ]
    if errors:
        raise HTTPException(422, " ".join(errors))
    micros = _native_micros(db, body.micros, portion_ratio(body.serving_amount, body.taken_amount))
    created = supplement is None
    if created:
        supplement = Supplement(id=supplement_id, user_id=user_id)
        db.add(supplement)
    supplement.name, supplement.dose, supplement.archived_at = body.name.strip(), dose, None
    supplement.serving_amount, supplement.taken_amount = body.serving_amount, body.taken_amount
    supplement.amount_unit = body.amount_unit if body.serving_amount else None
    supplement.extras = [vars(e) for e in extras]
    if "only_on" in body.model_fields_set:
        supplement.only_on = body.only_on
    db.flush()
    if created and body.only_on is not None:
        # Jednorazowy dodaje się po to, żeby odhaczyć, że został wzięty.
        db.add(SupplementIntake(date=body.only_on, supplement_id=supplement_id))
    db.execute(delete(SupplementNutrient).where(SupplementNutrient.supplement_id == supplement_id))
    db.add_all(
        SupplementNutrient(
            supplement_id=supplement_id, nutrient_id=nid, amount=amount, label_amount=label
        )
        for nid, (amount, label) in micros.items()
    )
    db.commit()
    return Response(status_code=204)


@router.delete("/{supplement_id}", status_code=204)
def delete_supplement(
    supplement_id: uuid.UUID,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Usuwa z listy; historia odhaczeń zostaje. Usunięcie nieistniejącego też się udaje.

    Jednorazowy znika w całości: nie ma listy, z której by schodził, a pomyłkowy wpis nie
    może zostać w witaminach tygodnia.
    """
    supplement = db.get(Supplement, supplement_id)
    if supplement is not None and supplement.user_id != user_id:
        raise HTTPException(404, NOT_FOUND)
    if supplement is not None and supplement.only_on is not None:
        for table in (SupplementIntake, SupplementNutrient):
            db.execute(delete(table).where(table.supplement_id == supplement_id))
        db.delete(supplement)
        db.commit()
    elif supplement is not None and supplement.archived_at is None:
        supplement.archived_at = utcnow()
        db.commit()
    return Response(status_code=204)
