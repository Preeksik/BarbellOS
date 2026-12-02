"""Zapotrzebowanie z wagi i dziennika w planie kalorii (etap 3, 02.12.2026)."""

import datetime as dt
import uuid

import pytest

from app.core.energy import (
    KCAL_PER_KG,
    TdeeEstimate,
    adaptive_tdee,
    blend_tdee,
    weight_trend,
)

D0 = dt.date(2026, 11, 1)
TODAY = dt.date(2026, 12, 2)


def days(n, start=D0):
    return [start + dt.timedelta(days=i) for i in range(n)]


def estimate(tdee, n_days=14):
    return TdeeEstimate(tdee, 2500, -0.5, n_days, n_days)


# ---------------------------------------------------------------- core


def test_half_logged_days_do_not_lower_the_result():
    span = days(15)
    trend = dict.fromkeys(span, 75.0)
    intake = dict.fromkeys(span, 3000.0)
    intake[span[3]] = 900.0  # zapomniana kolacja i reszta dnia
    intake[span[14]] = 600.0  # dzień, który jeszcze trwa
    result = adaptive_tdee(intake, trend)
    assert result.tdee_kcal == pytest.approx(3000)
    assert result.logged_days == 12  # 14 dni okna bez dwóch niepełnych


def test_too_many_half_days_give_no_result():
    span = days(15)
    intake = {d: (3000.0 if i % 2 else 800.0) for i, d in enumerate(span)}
    assert adaptive_tdee(intake, dict.fromkeys(span, 75.0)) is None


def test_four_weeks_window_when_asked():
    span = days(29)
    trend = {d: 76.0 - i / 28 for i, d in enumerate(span)}  # 1 kg w 28 dni
    result = adaptive_tdee(dict.fromkeys(span, 2500.0), trend, max_days=28)
    assert result.days == 28
    assert result.tdee_kcal == pytest.approx(2500 + KCAL_PER_KG / 28)


def test_blend_moves_from_formula_to_data():
    assert blend_tdee(2800, None).tdee_kcal == 2800
    assert blend_tdee(2800, None).note is None
    half = blend_tdee(2800, estimate(2600, 14))
    assert half.data_share == 0.5 and half.tdee_kcal == pytest.approx(2700)
    assert "50% danych, 50% wzoru = 2700 kcal" in half.note
    full = blend_tdee(2800, estimate(2600, 28))
    assert full.data_share == 1 and full.tdee_kcal == pytest.approx(2600)


def test_implausible_data_keeps_the_formula():
    for odd in (1800, 3800):  # o ponad 30% od wzoru
        result = blend_tdee(2800, estimate(odd))
        assert result.tdee_kcal == 2800 and result.data_share == 0
        assert result.note is None and "niepełny dziennik" in result.warning


def test_weight_trend_feeds_the_estimate():
    span = days(15)
    weights = {d: 80.0 - i * 0.1 for i, d in enumerate(span)}
    result = adaptive_tdee(dict.fromkeys(span, 2400.0), weight_trend(weights))
    assert result.trend_change_kg < 0 and result.tdee_kcal > 2400


# ---------------------------------------------------------------- API

PROFILE = {
    "sex": "male",
    "birth_date": "1998-05-10",
    "height_cm": 180,
    "weight_kg": 80,
    "lifestyle": "sitting",
    "steps_per_day": 5000,
    "strength_sessions_week": 4,
    "strength_minutes": 75,
    "goal": "maintain",
    "pace_kg_week": 0,
}


@pytest.fixture
def today(monkeypatch):
    monkeypatch.setattr("app.api.profile._today", lambda settings: TODAY)
    return TODAY


def log_day(client, day: dt.date, kcal: float):
    body = {
        "date": day.isoformat(),
        "meal_slot": "lunch",
        "amount": kcal / 5,  # 500 kcal na 100 g: realny produkt, dowolna suma dnia
        "source": "text",
        "estimate": {"name": "Dzień", "per_100": {"kcal": 500}},
    }
    assert client.put(f"/api/diary/entries/{uuid.uuid4()}", json=body).status_code == 200


def fill(client, n_days: int, kcal: float, kg_per_day: float = 0.0, today_kcal: float = 0.0):
    for n in range(n_days, 0, -1):
        day = TODAY - dt.timedelta(days=n)
        log_day(client, day, kcal)
        weight = {"kg": round(80 - (n_days - n) * kg_per_day, 2)}
        assert client.put(f"/api/weight/{day.isoformat()}", json=weight).status_code == 204
    if today_kcal:
        log_day(client, TODAY, today_kcal)


def test_plan_before_two_weeks_uses_the_formula(logged_in, today):
    logged_in.put("/api/profile", json=PROFILE)
    fill(logged_in, 10, 2600)
    body = logged_in.get("/api/profile").json()
    measured, plan = body["measured"], body["plan"]
    assert measured["tdee_kcal"] is None and measured["tdee_share"] == 0
    assert (measured["weight_days"], measured["food_days"]) == (10, 10)
    assert plan["tdee"] == plan["formula_tdee"]


def test_plan_after_three_weeks_leans_on_data(logged_in, today):
    logged_in.put("/api/profile", json=PROFILE)
    formula = logged_in.get("/api/profile").json()["plan"]["formula_tdee"]
    eaten = formula - 200  # stała waga przy tym jedzeniu: zapotrzebowanie niższe od wzoru
    fill(logged_in, 22, eaten, today_kcal=300)  # dzisiejsze śniadanie nie zaniża wyniku
    body = logged_in.get("/api/profile").json()
    measured, plan = body["measured"], body["plan"]
    assert measured["tdee_kcal"] == pytest.approx(eaten, abs=1)
    assert measured["tdee_share"] == 0.75  # 21 dni okna z 28
    assert plan["formula_tdee"] == formula
    assert plan["tdee"] == pytest.approx(formula - 0.75 * 200, abs=1)
    assert plan["kcal"] == round(plan["tdee"], -1)  # utrzymanie: cel = zapotrzebowanie
    assert any("z Twojej wagi i dziennika z 21 dni" in note for note in plan["notes"])


def test_plan_ignores_implausible_data(logged_in, today):
    logged_in.put("/api/profile", json=PROFILE)
    fill(logged_in, 22, 900)  # dziennik z jednym posiłkiem dziennie
    plan = logged_in.get("/api/profile").json()["plan"]
    assert plan["tdee"] == plan["formula_tdee"]
    assert any("niepełny dziennik" in w for w in plan["warnings"])


def test_manual_profile_skips_data(logged_in, today):
    logged_in.put("/api/profile", json={**PROFILE, "use_measurements": False})
    fill(logged_in, 22, 2000)
    body = logged_in.get("/api/profile").json()
    assert body["measured"] is None
    assert body["plan"]["tdee"] == body["plan"]["formula_tdee"]
