"""Kroki z Apple Zdrowie na dzień i profil z pomiarów (etap 3, 02.12.2026)."""

import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from app.core.health_daily import DAY_SOURCE, daily_steps, steps_average
from app.db.models import HealthSample
from tests.conftest import INGEST_TOKEN

ZONE = ZoneInfo("Europe/Warsaw")
TODAY = dt.date(2026, 12, 2)


def at(day: int, hour: int) -> dt.datetime:
    return dt.datetime(2026, 12, day, hour, tzinfo=ZONE)


def test_devices_are_not_added_twice():
    samples = [
        (at(1, 9), "iPhone", 3000),
        (at(1, 18), "iPhone", 2000),
        (at(1, 9), "Zepp", 4000),
        (at(1, 19), "Zepp", 2500),  # opaska naliczyła więcej
    ]
    assert daily_steps(samples, ZONE) == {dt.date(2026, 12, 1): 6500}


def test_day_total_from_health_wins():
    samples = [(at(1, 0), DAY_SOURCE, 7100), (at(1, 9), "iPhone", 9000)]
    assert daily_steps(samples, ZONE) == {dt.date(2026, 12, 1): 7100}


def test_days_are_local():
    late = dt.datetime(2026, 11, 30, 23, 30, tzinfo=dt.UTC)  # 0:30 w Polsce
    assert daily_steps([(late, "iPhone", 100)], ZONE) == {dt.date(2026, 12, 1): 100}


def test_average_skips_today_and_empty_days():
    daily = {TODAY - dt.timedelta(days=n): 8000 for n in range(1, 8)}
    daily[TODAY] = 500  # dzień trwa
    daily[TODAY - dt.timedelta(days=8)] = 0
    daily[TODAY - dt.timedelta(days=40)] = 30000  # poza oknem
    assert steps_average(daily, TODAY).average == 8000
    assert steps_average(daily, TODAY).days == 7
    del daily[TODAY - dt.timedelta(days=1)]
    assert steps_average(daily, TODAY) is None  # za mało dni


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


def ingest(client, kind, starts, values, source, unit):
    response = client.post(
        "/api/health/ingest",
        headers={"Authorization": f"Bearer {INGEST_TOKEN}"},
        json={"type": kind, "starts": starts, "values": values, "source": source, "unit": unit},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def today(monkeypatch):
    """Dzisiejsza data serwera ustalona na 2.12.2026."""
    monkeypatch.setattr("app.api.profile._today", lambda settings: TODAY)
    return TODAY


def days_back(n):
    return [(TODAY - dt.timedelta(days=d)).isoformat() + "T00:00:00+01:00" for d in range(n, 0, -1)]


def test_steps_from_shortcut_text(logged_in):
    # Skrót wysyła tekst z jedną wartością w linii, z polskim przecinkiem i spacją tysięcy.
    starts = "\n".join(days_back(3))
    ingest(logged_in, "steps", starts, "7 512\n10 004,0\n6 001", DAY_SOURCE, "count")
    body = logged_in.get("/api/health/steps", params={"today": TODAY.isoformat()}).json()
    assert [d["steps"] for d in body["days"]] == [None, None, None, 7512, 10004, 6001, None]
    assert body["average"] is None and body["average_days"] == 3


def test_profile_uses_measurements(logged_in, today, db_factory):
    assert logged_in.put("/api/profile", json=PROFILE).status_code == 200
    ingest(logged_in, "steps", days_back(10), [9000] * 10, DAY_SOURCE, "count")
    for n in range(1, 6):
        day = (TODAY - dt.timedelta(days=n)).isoformat()
        assert logged_in.put(f"/api/weight/{day}", json={"kg": 76.0}).status_code == 204
    body = logged_in.get("/api/profile").json()
    measured = body["measured"]
    assert (measured["weight_kg"], measured["steps_per_day"], measured["steps_days"]) == (
        76.0,
        9000,
        10,
    )
    # Notatka planu pokazuje tę samą wagę co profil, także z częścią dziesiętną.
    for n in range(1, 6):
        day = (TODAY - dt.timedelta(days=n)).isoformat()
        logged_in.put(f"/api/weight/{day}", json={"kg": 75.8})
    assert logged_in.get("/api/profile").json()["plan"]["notes"][0].startswith("Masa ciała 75,8 kg")
    for n in range(1, 6):
        day = (TODAY - dt.timedelta(days=n)).isoformat()
        logged_in.put(f"/api/weight/{day}", json={"kg": 76.0})
    assert body["profile"]["weight_kg"] == 80  # wpisane zostaje jako zapas
    steps = next(p for p in body["plan"]["parts"] if p["key"] == "steps")
    assert "9 000 kroków" in steps["detail"]
    assert body["plan"]["notes"][:2] == [
        "Masa ciała 76 kg: trend z pomiarów (7 dni).",
        "Kroki 9000: średnia z Apple Zdrowie z 10 dni.",
    ]
    manual = logged_in.put("/api/profile", json={**PROFILE, "use_measurements": False}).json()
    assert manual["measured"] is None
    assert manual["profile"]["use_measurements"] is False
    steps = next(p for p in manual["plan"]["parts"] if p["key"] == "steps")
    assert "5 000 kroków" in steps["detail"]


def test_profile_without_measurements_falls_back(logged_in, today):
    body = logged_in.put("/api/profile", json=PROFILE).json()
    measured = body["measured"]
    assert (measured["weight_kg"], measured["steps_per_day"], measured["steps_days"]) == (
        None,
        None,
        0,
    )
    assert body["profile"]["use_measurements"] is True
    assert not any("pomiarów" in note for note in body["plan"]["notes"])


def test_steps_require_login(client):
    assert client.get("/api/health/steps", params={"today": "2026-12-02"}).status_code == 401


def test_health_weight_counts_in_profile(logged_in, today, db_factory):
    logged_in.put("/api/profile", json=PROFILE)
    with db_factory() as db:
        db.add_all(
            HealthSample(
                user_id=1,
                type="weight",
                starts_at=at(1, 6) - dt.timedelta(days=n),
                source="OKOK",
                value=77.0,
                unit="kg",
            )
            for n in range(3)
        )
        db.commit()
    assert logged_in.get("/api/profile").json()["measured"]["weight_kg"] == 77.0
