"""Masa ciała i waga na start (30.11.2026): logika, granice i endpointy."""

import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from app.core.energy import weight_rate
from app.core.meet_weight import (
    Measurement,
    TemplateDay,
    daily_average,
    merge_weights,
    plan_days,
    start_status,
    template_errors,
    weight_errors,
)
from app.core.text_pl import num, signed
from app.db.models import HealthSample
from tests.test_coach import GOOD
from tests.training_plan import make_plan

TODAY = dt.date(2026, 11, 1)
ZONE = ZoneInfo("Europe/Warsaw")


def after(n: int) -> dt.date:
    return TODAY + dt.timedelta(days=n)


def test_numbers_in_polish():
    assert (num(74.0, 1), num(74.25, 2), num(-0.04, 1), num(2500)) == ("74", "74,25", "0", "2500")
    assert (signed(0.5), signed(-0.5), signed(0.001)) == ("+0,5", "-0,5", "0")


def test_manual_weight_wins_over_health_and_session():
    merged = merge_weights(
        {TODAY: 75.0}, {TODAY: 75.6, after(1): 75.2}, {after(1): 76.0, after(2): 76.1}
    )
    assert merged == {
        TODAY: Measurement(75.0, "manual"),
        after(1): Measurement(75.2, "health"),
        after(2): Measurement(76.1, "session"),
    }


def test_health_samples_use_local_day():
    # 23:30 UTC to już następny dzień w Polsce.
    late = dt.datetime(2026, 10, 31, 23, 30, tzinfo=dt.UTC)
    morning = dt.datetime(2026, 11, 1, 6, tzinfo=dt.UTC)
    assert daily_average([(late, 75.0), (morning, 76.0)], ZONE) == {TODAY: 75.5}


def test_weight_errors():
    assert weight_errors(75, TODAY, TODAY) == []
    assert weight_errors(75, after(1), TODAY) == []  # telefon w innej strefie
    assert weight_errors(75, after(2), TODAY)
    assert weight_errors(7.5, TODAY, TODAY) and weight_errors(750, TODAY, TODAY)


def test_weight_rate():
    weights = {after(-n): 80 - (14 - n) * 0.1 for n in range(15)}
    rate = weight_rate(weights, TODAY)
    # Trend pierwszego dnia to sam pierwszy pomiar, a ostatniego średnia z 7 dni.
    assert rate.trend_kg == pytest.approx(78.9)
    assert rate.per_week == pytest.approx((78.9 - 80) / 2)
    assert weight_rate({TODAY: 80.0}, TODAY).per_week is None
    assert weight_rate({after(-8): 80.0}, TODAY) is None
    assert weight_rate({}, TODAY) is None
    # Pomiar z przyszłości względem oglądanego dnia się nie liczy.
    assert weight_rate({TODAY: 80.0, after(1): 60.0}, TODAY).trend_kg == 80.0


def status(trend, days, rate=None, **extra):
    return start_status(trend, rate, after(days), 74.0, TODAY, **extra)


@pytest.mark.parametrize(
    ("trend", "days", "state"),
    [
        (76.0, -1, "past"),
        (None, 30, "no_weight"),
        (74.0, 30, "within"),
        (76.0, 57, "early"),
        (76.0, 56, "diet"),
        (76.0, 14, "fast"),  # 1 kg na tydzień to ponad 1% z 76 kg
        (76.0, 8, "fast"),
        (75.0, 7, "final"),
        (76.0, 7, "beyond"),
        (74.1, 0, "final"),
        (76.0, 0, "beyond"),
    ],
)
def test_start_states(trend, days, state):
    assert status(trend, days).state == state


def test_start_pace_projection_and_texts():
    s = status(76.0, 28, rate=-0.4)
    assert s.pace_needed == pytest.approx(0.5) and s.max_pace == pytest.approx(0.76)
    assert s.projected_kg == pytest.approx(74.4)
    assert s.warnings_from == after(28 - 56)
    assert "0,5 kg na tydzień" in s.message and s.options == ()
    assert status(76.0, 90, rate=-0.4).projected_kg is None  # za daleko na prognozę
    assert "zapas 0,5 kg" in status(73.5, 1).message and "1 dzień" in status(73.5, 1).message
    assert status(75.0, 0).pace_needed is None
    assert status(75.0, 0).message.startswith("Start dziś")


def test_threshold_is_configurable():
    assert status(75.0, 5, threshold_percent=1.0).state == "beyond"
    beyond = status(76.0, 5)
    assert len(beyond.options) == 2 and "trener" in beyond.message
    assert status(76.0, 5, threshold_percent=3.0).state == "final"


def test_messages_contain_no_protocol():
    for trend, days in ((76.0, 5), (75.0, 5), (76.0, 20), (76.0, 90)):
        text = status(trend, days).message.lower()
        assert not any(word in text for word in ("wod", "sód", "sodu", "saun", "odwadni"))


def test_template_errors():
    ok = [TemplateDay(n, None, {}) for n in range(8)]
    assert template_errors(ok, 2) == []
    assert template_errors([TemplateDay(8, None, {})], 2)
    assert template_errors([TemplateDay(1, None, {}), TemplateDay(1, None, {})], 2)
    assert template_errors([TemplateDay(1, 7.4, {})], 2)
    assert template_errors(ok, 0.1) and template_errors(ok, 9)


def test_plan_days_compare_with_morning_weight():
    template = [
        TemplateDay(0, 74.0, {"after": "Śniadanie"}),
        TemplateDay(2, 74.8, {"food": "Ryż", "fluids": "Jak zwykle"}),
        TemplateDay(5, None, {}),  # pusty dzień nie zajmuje ekranu
    ]
    meet = after(2)
    weights = {TODAY: Measurement(75.2, "manual"), meet: Measurement(75.0, "session")}
    days = plan_days(template, meet, weights, [(TODAY, "food"), (meet, "food")])
    assert [d.days_before for d in days] == [2, 0]
    assert days[0].date == TODAY and days[0].diff_kg == pytest.approx(0.4)
    assert [(i.field, i.done) for i in days[0].items] == [("food", True), ("fluids", False)]
    assert days[1].weight_kg is None and days[1].diff_kg is None  # waga z treningu nie jest poranna


# ---------------------------------------------------------------- API


@pytest.fixture
def with_plan(logged_in):
    """Plan testowy: zawody 29.11.2026, limit 74 kg."""
    assert logged_in.put("/api/training/plan", json={"plan": make_plan()}).status_code == 200
    return logged_in


def get(client, today="2026-11-01"):
    response = client.get("/api/weight", params={"today": today})
    assert response.status_code == 200, response.text
    return response.json()


def put(client, day, kg):
    return client.put(f"/api/weight/{day}", json={"kg": kg})


def test_requires_login(client):
    assert client.get("/api/weight", params={"today": "2026-11-01"}).status_code == 401
    assert client.get("/api/meet-week").status_code == 401
    assert put(client, "2026-11-01", 75).status_code == 401


def test_without_plan(logged_in):
    body = get(logged_in)
    assert body == {"entries": [], "trend_kg": None, "rate_week": None, "start": None}
    week = logged_in.get("/api/meet-week").json()
    assert week["meet_date"] is None and week["days"] == []
    assert put(logged_in, "2026-11-01", 75).status_code == 204
    assert get(logged_in)["trend_kg"] == 75


def test_put_replaces_and_delete_returns_to_health(with_plan, db_factory):
    with db_factory() as db:
        db.add(
            HealthSample(
                user_id=1,
                type="weight",
                starts_at=dt.datetime(2026, 11, 1, 6, tzinfo=dt.UTC),
                source="OKOK",
                value=75.8,
                unit="kg",
            )
        )
        db.commit()
    for kg in (75.0, 75.4, 75.4):
        assert put(with_plan, "2026-11-01", kg).status_code == 204
    entry = get(with_plan)["entries"]
    assert entry == [{"date": "2026-11-01", "kg": 75.4, "source": "manual", "trend": 75.4}]
    for _ in range(2):
        assert with_plan.delete("/api/weight/2026-11-01").status_code == 204
    assert get(with_plan)["entries"][0]["source"] == "health"


def test_bad_weights_are_rejected(with_plan):
    assert put(with_plan, "2026-11-01", 7.5).status_code == 422
    assert put(with_plan, "2999-01-01", 75).status_code == 422
    assert get(with_plan)["entries"] == []


def test_start_uses_meet_date_and_limit(with_plan):
    put(with_plan, "2026-11-01", 76)
    start = get(with_plan)["start"]
    assert (start["days"], start["limit_kg"], start["over_kg"]) == (28, 74, 2)
    assert start["state"] == "diet" and start["meet_name"] == "Zawody testowe"
    later = {"date": "2026-12-06", "today": "2026-10-20"}
    assert with_plan.put("/api/training/meet", json=later).status_code == 204
    assert get(with_plan)["start"]["days"] == 35
    assert get(with_plan, "2026-11-01")["start"]["warnings_from"] == "2026-10-11"


def test_session_weight_counts_in_the_trend(with_plan):
    logs = {"t01-D1": {"e": {"0": {"kg": 150}}, "bw": 77.5, "at": "2026-10-26T18:30:00.000Z"}}
    with_plan.put("/api/training/plan", json={"plan": make_plan(), "logs": logs})
    assert get(with_plan)["entries"] == [
        {"date": "2026-10-26", "kg": 77.5, "source": "session", "trend": 77.5}
    ]


TEMPLATE = {
    "threshold_percent": 2.5,
    "days": [
        {"days_before": 2, "target_kg": 74.8, "food": " Ryż i kurczak ", "fluids": ""},
        {"days_before": 0, "after": "Śniadanie po ważeniu"},
        {"days_before": 5},
    ],
}


def test_meet_week_starts_empty(with_plan):
    body = with_plan.get("/api/meet-week").json()
    assert [d["days_before"] for d in body["template"]] == [7, 6, 5, 4, 3, 2, 1, 0]
    assert all(
        d["target_kg"] is None and not any(d[k] for k in body["fields"]) for d in body["template"]
    )
    assert body["days"] == [] and body["threshold_percent"] == 2.0


def test_meet_week_template_checks_and_weight(with_plan):
    assert with_plan.put("/api/meet-week", json=TEMPLATE).status_code == 204
    put(with_plan, "2026-11-27", 75.2)
    for _ in range(2):
        path = "/api/meet-week/checks/2026-11-27/food"
        assert with_plan.put(path, json={"done": True}).status_code == 204
    body = with_plan.get("/api/meet-week").json()
    assert body["threshold_percent"] == 2.5
    first, last = body["days"]
    assert first["date"] == "2026-11-27" and first["diff_kg"] == pytest.approx(0.4)
    assert first["items"] == [
        {"field": "food", "label": "Jedzenie", "text": "Ryż i kurczak", "done": True}
    ]
    assert last["date"] == "2026-11-29" and last["items"][0]["field"] == "after"
    for _ in range(2):
        with_plan.put("/api/meet-week/checks/2026-11-27/food", json={"done": False})
    assert with_plan.get("/api/meet-week").json()["days"][0]["items"][0]["done"] is False
    assert with_plan.put("/api/meet-week", json={"days": []}).status_code == 204
    assert with_plan.get("/api/meet-week").json()["days"] == []


def test_meet_week_rejects_nonsense(with_plan):
    two = {"days": [{"days_before": 1}, {"days_before": 1}]}
    for bad in ({"days": [{"days_before": 9}]}, two, {"threshold_percent": 50, "days": []}):
        assert with_plan.put("/api/meet-week", json=bad).status_code == 422
    assert (
        with_plan.put("/api/meet-week/checks/2026-11-27/sauna", json={"done": True}).status_code
        == 422
    )


def test_coach_gets_the_gap_but_never_the_template(with_plan, label_ai):
    with_plan.put("/api/meet-week", json=TEMPLATE)
    put(with_plan, "2026-11-27", 75.2)
    url = "/api/coach/day/2026-11-27"
    facts = {f["key"]: f for f in with_plan.get(url).json()["facts"]}
    assert facts["weight.meet_day"]["text"] == (
        "Poranna waga 75,2 kg, o 0,4 kg powyżej planu na ten dzień (74,8 kg)."
    )
    assert facts["weight.meet_day"]["health"] is True
    assert "próg 2,5%" in facts["weight.meet"]["text"]
    with_plan.put("/api/coach/settings", json={"share_health": True})
    label_ai.outcomes = [GOOD]
    assert with_plan.post(url).status_code == 200
    prompt = label_ai.calls[-1]["prompt"]
    assert "75,2 kg" in prompt and "Ryż" not in prompt and "Śniadanie" not in prompt
