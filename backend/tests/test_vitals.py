"""Tętno, saturacja i energia aktywna z opaski (26.12.2026)."""

import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from app.core.coach import CoachInput, day_facts, facts_for_model, text_problems, week_facts
from app.core.health_daily import DAY_SOURCE
from app.core.health_ingest import MAX_DENSE_SAMPLES, IngestError, Sample, parse_ingest
from app.core.vitals import (
    HeartDay,
    HeartPoint,
    Spo2Day,
    condense,
    energy_days,
    heart_days,
    spo2_days,
)
from app.db.models import HealthSample
from tests.conftest import INGEST_TOKEN

ZONE = ZoneInfo("Europe/Warsaw")
DAY = dt.date(2026, 12, 2)


def at(hour: int, minute: int = 0, second: int = 0, day: int = 2) -> dt.datetime:
    return dt.datetime(2026, 12, day, hour, minute, second, tzinfo=ZONE)


def sample(when: dt.datetime, value: float | None, kind="heart_rate") -> Sample:
    return Sample(kind, "Zepp", when, None, value, None, "count/min")


# ---------------------------------------------------------------- zapis: średnie z 10 minut


def test_heart_rate_is_stored_as_ten_minute_means():
    stored = condense(
        [
            sample(at(8, 0), 60),
            sample(at(8, 9, 59), 70),
            sample(at(8, 10), 100),
            sample(at(8, 11), 0),
        ]
    )
    assert [(s.starts_at, s.value) for s in stored] == [(at(8, 0), 65), (at(8, 10), 100)]
    assert stored[0].ends_at == at(8, 10) and stored[0].source == "Zepp"


def test_partial_first_bucket_does_not_replace_a_full_one():
    whole = condense([sample(at(8, m), 60 + m) for m in range(20)])
    assert whole[0].value == 64.5
    # Następna wysyłka zaczyna się w środku przedziału 8:00.
    later = condense([sample(at(8, m), 60 + m) for m in range(7, 20)])
    assert [s.starts_at for s in later] == [at(8, 10)]
    assert later[0].value == whole[1].value
    # Jedyny przedział zostaje, choć niepełny: lepszy niż żaden.
    assert len(condense([sample(at(8, 7), 60)])) == 1


def test_day_of_heart_rate_is_at_most_144_rows():
    day = [sample(at(0) + dt.timedelta(minutes=m), 60) for m in range(24 * 60)]
    assert len(condense(day)) == 144


def test_spo2_fraction_becomes_percent():
    (only,) = condense([sample(at(3, 1), 0.97, "spo2"), sample(at(3, 2), 95, "spo2")])
    assert only.value == 96


def test_wrong_metric_is_a_readable_error():
    with pytest.raises(IngestError, match="tętno"):
        condense([sample(at(8), 5000), sample(at(9), None)])
    with pytest.raises(IngestError, match="saturację"):
        condense([sample(at(8), 20, "spo2")])


def test_other_types_are_untouched():
    rows = [sample(at(8, 1), 7000, "steps")]
    assert condense(rows) == rows and condense([]) == []


def test_continuous_types_have_a_higher_limit():
    start = at(0)
    starts = [(start + dt.timedelta(seconds=s)).isoformat() for s in range(6000)]
    assert len(parse_ingest("heart_rate", starts, [60] * 6000)) == 6000
    with pytest.raises(IngestError, match="5000"):
        parse_ingest("steps", starts, [60] * 6000)
    too_many = MAX_DENSE_SAMPLES + 1
    with pytest.raises(IngestError, match=str(MAX_DENSE_SAMPLES)):
        parse_ingest("heart_rate", [start.isoformat()] * too_many, [60] * too_many)


# ---------------------------------------------------------------- dni


def test_heart_day_has_points_hours_and_extremes():
    rows = [
        (at(8, 0), "Zepp", 60.4),
        (at(8, 10), "Zepp", 71.0),
        (at(17, 30), "Zepp", 140.2),
        (at(17, 30), "iPhone", 90.0),  # drugie urządzenie nie miesza się do średniej
        (at(23, 50, day=1), "Zepp", 55.0),
    ]
    days = heart_days(rows, ZONE)
    assert list(days) == [dt.date(2026, 12, 1), DAY]
    day = days[DAY]
    assert day.points == [HeartPoint(480, 60), HeartPoint(490, 71), HeartPoint(1050, 140)]
    assert day.hours == [HeartPoint(480, 66), HeartPoint(1020, 140)]
    assert day.average == 91
    assert day.low == HeartPoint(480, 60) and day.high == HeartPoint(1050, 140)


def test_days_are_local():
    utc = dt.datetime(2026, 12, 1, 23, 30, tzinfo=dt.UTC)  # 0:30 w Polsce
    assert heart_days([(utc, "Zepp", 50)], ZONE)[DAY].points == [HeartPoint(30, 50)]


def test_spo2_day():
    rows = [(at(2), "Zepp", 97.0), (at(3), "Zepp", 93.6), (at(4), "Zepp", 96.0)]
    assert spo2_days(rows, ZONE) == {DAY: Spo2Day(average=96, low=94)}


def test_energy_day_total_units_and_empty_days():
    rows = [
        (at(0), DAY_SOURCE, 500.0, "kcal"),
        (at(9), "Zepp", 900.0, "kcal"),  # suma dnia ze Zdrowia wygrywa
        (at(9, day=3), "Zepp", 418.4, "kJ"),
        (at(10, day=3), "Zepp", 100.0, None),
        (at(0, day=4), DAY_SOURCE, 0.0, "kcal"),  # brak pomiaru, nie zero kalorii
    ]
    assert energy_days(rows, ZONE) == {DAY: 500, dt.date(2026, 12, 3): 200}


# ---------------------------------------------------------------- fakty Coacha


def heart(average=70, high=150) -> HeartDay:
    top = HeartPoint(17 * 60 + 30, high)
    return HeartDay(average, HeartPoint(180, 48), top, [top], [])


def test_day_facts_need_consent_and_carry_no_rating():
    data = CoachInput(
        end=DAY, days=[], heart={DAY: heart()}, spo2={DAY: Spo2Day(96, 92)}, energy={DAY: 614}
    )
    facts = {f.key: f for f in day_facts(data)}
    assert facts["health.heart"].text == (
        "Tętno w ciągu dnia: średnio 70/min, najwyżej 150/min ok. 17:30 (średnie z 10 minut)."
    )
    assert facts["health.spo2"].text == "Saturacja z opaski: średnio 96%."
    assert facts["health.energy"].text == (
        "Energia aktywna: ok. 610 kcal. To szacunek opaski z dużym błędem, "
        "cel kalorii go nie uwzględnia."
    )
    assert {f.kind for f in facts.values()} == {"info"}
    assert facts_for_model(facts.values(), share_health=False) == []
    assert text_problems(["Najwyżej 150 około 17:30."], facts.values()) == []


def test_week_facts_need_four_days():
    days = [DAY - dt.timedelta(days=n) for n in range(4)]
    data = CoachInput(
        end=DAY,
        days=[],
        heart={d: heart(70 + n) for n, d in enumerate(days)},
        spo2={d: Spo2Day(96, 92) for d in days[:3]},
        energy={d: 600 + 10 * n for n, d in enumerate(days)}
        | {DAY - dt.timedelta(days=7): 5000},  # spoza tygodnia
    )
    facts = {f.key: f.text for f in week_facts(data)}
    assert facts["health.heart"] == "Tętno w ciągu dnia: średnio 72/min z 4 dni."
    assert "health.spo2" not in facts
    assert facts["health.energy"].startswith(
        "Energia aktywna: średnio dziennie z 4 dni ok. 620 kcal."
    )


# ---------------------------------------------------------------- API


def ingest(client, kind, starts, values, source="Zepp", unit=None):
    response = client.post(
        "/api/health/ingest",
        headers={"Authorization": f"Bearer {INGEST_TOKEN}"},
        json={"type": kind, "starts": starts, "values": values, "source": source, "unit": unit},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_continuous_heart_rate_through_the_api(logged_in, db_factory):
    starts = "\n".join(at(8, m).isoformat() for m in range(30))
    values = "\n".join(str(60 + m // 10) for m in range(30))
    first = ingest(logged_in, "heart_rate", starts, values, unit="count/min")
    assert first == {"received": 30, "inserted": 3, "updated": 0}
    again = ingest(logged_in, "heart_rate", starts, values, unit="count/min")
    assert (again["inserted"], again["updated"]) == (0, 0)
    with db_factory() as db:
        assert db.query(HealthSample).count() == 3
    body = logged_in.get("/api/health/heart-rate/2026-12-02").json()
    assert body["points"] == [{"minute": 480 + 10 * n, "bpm": 60 + n} for n in range(3)]
    assert body["hours"] == [{"minute": 480, "bpm": 61}]
    assert (body["average"], body["high"]) == (61, {"minute": 500, "bpm": 62})
    empty = logged_in.get("/api/health/heart-rate/2026-12-01").json()
    assert empty["average"] is None and empty["points"] == [] and empty["high"] is None


def test_wrong_metric_through_the_api(logged_in):
    response = logged_in.post(
        "/api/health/ingest",
        headers={"Authorization": f"Bearer {INGEST_TOKEN}"},
        json={"type": "heart_rate", "starts": [at(8).isoformat()], "values": [9000]},
    )
    assert response.status_code == 422 and "tętno" in response.json()["detail"]


def test_vitals_week(logged_in):
    ingest(logged_in, "heart_rate", [at(8).isoformat(), at(9).isoformat()], [60, 80])
    ingest(logged_in, "spo2", [at(3).isoformat(), at(4).isoformat()], ["0,97", "0,93"], unit="%")
    ingest(logged_in, "active_energy", [at(0, day=1).isoformat()], [612.4], DAY_SOURCE, "kcal")
    days = logged_in.get("/api/health/vitals", params={"today": "2026-12-02"}).json()["days"]
    assert [d["date"] for d in days][::6] == ["2026-11-26", "2026-12-02"]
    assert days[-1] == {
        "date": "2026-12-02",
        "heart_avg": 70,
        "heart_high": 80,
        "spo2_avg": 95,
        "spo2_low": 93,
        "energy_kcal": None,
    }
    assert days[-2]["energy_kcal"] == 612 and days[-2]["heart_avg"] is None


def test_vitals_require_login(client):
    assert client.get("/api/health/vitals?today=2026-12-02").status_code == 401
    assert client.get("/api/health/heart-rate/2026-12-02").status_code == 401


def test_coach_reads_the_band_without_today(logged_in, monkeypatch):
    monkeypatch.setattr("app.api.coach._today", lambda zone: DAY)
    for day in (1, 2):
        ingest(logged_in, "heart_rate", [at(8, day=day).isoformat()], [60])
        ingest(logged_in, "active_energy", [at(0, day=day).isoformat()], [600], DAY_SOURCE, "kcal")

    def keys(day: str) -> set[str]:
        return {f["key"] for f in logged_in.get(f"/api/coach/day/{day}").json()["facts"]}

    assert {"health.heart", "health.energy"} <= keys("2026-12-01")
    assert not {"health.heart", "health.energy"} & keys("2026-12-02")  # dzień jeszcze trwa
