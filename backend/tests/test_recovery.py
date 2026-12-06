"""Regeneracja: sen, HRV i tętno na noc oraz wskaźnik na rano (etap 3, 06.12.2026)."""

import datetime as dt
from zoneinfo import ZoneInfo

from app.core.recovery import (
    duration_text,
    night_of,
    nightly_mean,
    nightly_sleep,
    recovery,
    sleep_stage,
)
from tests.conftest import INGEST_TOKEN

ZONE = ZoneInfo("Europe/Warsaw")
TODAY = dt.date(2026, 12, 28)


def at(day: int, hour: int, minute: int = 0) -> dt.datetime:
    return dt.datetime(2026, 12, day, hour, minute, tzinfo=ZONE)


# ---------------------------------------------------------------- noce


def test_night_runs_from_six_pm_to_six_pm():
    assert night_of(at(27, 23), ZONE) == dt.date(2026, 12, 28)
    assert night_of(at(28, 3), ZONE) == dt.date(2026, 12, 28)
    assert night_of(at(28, 15), ZONE) == dt.date(2026, 12, 28)  # drzemka
    assert night_of(at(28, 18, 30), ZONE) == dt.date(2026, 12, 29)
    utc = dt.datetime(2026, 12, 27, 23, 30, tzinfo=dt.UTC)  # 0:30 w Polsce
    assert night_of(utc, ZONE) == dt.date(2026, 12, 28)


def test_sleep_stages_in_both_languages_and_as_codes():
    for label in ("Core", "Deep", "REM", "Asleep", "Sen podstawowy", "Głęboki", "Sen (REM)"):
        assert sleep_stage(label, None) == "asleep", label
    for label in ("Awake", "Przebudzenie", "Czuwanie"):
        assert sleep_stage(label, None) == "awake", label
    for label in ("In Bed", "W łóżku"):
        assert sleep_stage(label, None) == "in_bed", label
    assert sleep_stage("Coś innego", None) is None
    assert [sleep_stage(None, code) for code in (0, 1, 2, 4)] == [
        "in_bed",
        "asleep",
        "awake",
        "asleep",
    ]


def test_sleep_counts_only_sleep_and_one_device():
    samples = [
        (at(27, 22, 30), at(28, 6, 30), "iPhone", "In Bed", None),  # 8 h w łóżku
        (at(27, 23), at(28, 2), "Zepp", "Core", None),
        (at(28, 2), at(28, 2, 20), "Zepp", "Awake", None),
        (at(28, 2, 20), at(28, 6), "Zepp", "Deep", None),
        (at(28, 1), at(28, 1, 30), "Zepp", "REM", None),  # nakłada się: liczy się raz
        (at(27, 23, 30), at(28, 5), "Watch", "Asleep", None),  # krócej niż Zepp
        (at(28, 14), at(28, 14, 30), "Zepp", "Core", None),  # drzemka
    ]
    assert nightly_sleep(samples, ZONE) == {dt.date(2026, 12, 28): 3 * 60 + 220 + 30}


def test_in_bed_alone_is_not_sleep():
    samples = [(at(27, 23), at(28, 7), "iPhone", "In Bed", None)]
    assert nightly_sleep(samples, ZONE) == {}
    assert nightly_sleep([(at(27, 23), None, "Zepp", "Core", None)], ZONE) == {}


def test_hrv_from_the_main_device_only():
    samples = [
        (at(27, 3), "Zepp", 58.0),
        (at(28, 3), "Zepp", 62.0),
        (at(28, 4), "Zepp", 64.0),
        (at(28, 12), "Watch", 30.0),  # inne urządzenie, rzadziej
    ]
    assert nightly_mean(samples, ZONE) == {dt.date(2026, 12, 27): 58.0, dt.date(2026, 12, 28): 63.0}


def test_resting_hr_by_calendar_day():
    samples = [(at(27, 20), "Zepp", 50.0), (at(28, 8), "Zepp", 54.0)]
    assert nightly_mean(samples, ZONE, by_night=False) == {
        dt.date(2026, 12, 27): 50.0,
        dt.date(2026, 12, 28): 54.0,
    }


# ---------------------------------------------------------------- wskaźnik


def history(value: float, days: int, extra: float = 0) -> dict[dt.date, float]:
    """Wartości z `days` nocy przed TODAY, na zmianę `value` i `value + extra`."""
    return {
        TODAY - dt.timedelta(days=n): value + (extra if n % 2 else 0) for n in range(1, days + 1)
    }


def test_waits_for_the_band():
    result = recovery({}, {}, {}, TODAY)
    assert result.state == "collecting" and result.signals == []
    assert "dotrą dane z opaski" in result.headline


def test_counts_nights_while_collecting():
    sleep = {**history(450, 5), TODAY: 400}
    result = recovery(sleep, {}, {}, TODAY)
    assert result.state == "collecting" and result.collected == 5
    assert "jest 5" in result.headline
    assert result.signals[0].today == "6 h 40 min" and result.signals[0].usual is None


def test_green_yellow_red():
    sleep, hrv, rhr = history(450, 14), history(60, 28, 2), history(50, 28, 2)
    green = recovery({**sleep, TODAY: 455}, {**hrv, TODAY: 61}, {**rhr, TODAY: 51}, TODAY)
    assert green.state == "green" and not any(s.flagged for s in green.signals)
    assert [s.usual for s in green.signals] == ["7 h 30 min", "61 ms", "51/min"]

    yellow = recovery({**sleep, TODAY: 300}, {**hrv, TODAY: 61}, {**rhr, TODAY: 51}, TODAY)
    assert yellow.state == "yellow"
    assert [s.key for s in yellow.signals if s.flagged] == ["sleep"]

    red = recovery({**sleep, TODAY: 300}, {**hrv, TODAY: 50}, {**rhr, TODAY: 58}, TODAY)
    assert red.state == "red" and "lżejszy trening" in red.headline
    assert all(s.flagged for s in red.signals)


def test_old_nights_and_today_are_not_in_the_average():
    sleep = {**history(450, 14), TODAY - dt.timedelta(days=20): 60, TODAY: 455}
    assert recovery(sleep, {}, {}, TODAY).signals[0].usual == "7 h 30 min"


def test_no_measurement_from_last_night():
    result = recovery(history(450, 14), history(60, 28, 2), {}, TODAY)
    assert result.state == "no_data" and "Brak pomiarów" in result.headline
    assert [s.today for s in result.signals] == [None, None]


def test_duration_text():
    assert duration_text(425) == "7 h 05 min"
    assert duration_text(59.6) == "1 h 00 min"


# ---------------------------------------------------------------- API


def ingest(client, kind, starts, values, source, unit=None, ends=None):
    body = {"type": kind, "starts": starts, "values": values, "source": source, "unit": unit}
    if ends is not None:
        body["ends"] = ends
    response = client.post(
        "/api/health/ingest", headers={"Authorization": f"Bearer {INGEST_TOKEN}"}, json=body
    )
    assert response.status_code == 200, response.text


def test_recovery_from_shortcut_samples(logged_in):
    nights = [TODAY - dt.timedelta(days=n) for n in range(14, -1, -1)]
    # Sen jako tekst ze Skrótów: fazy po jednej w linii, daty z polską strefą.
    starts, ends, stages = [], [], []
    for night in nights:
        evening = dt.datetime.combine(night - dt.timedelta(days=1), dt.time(23), ZONE)
        hours = 7.5 if night != TODAY else 5
        starts += [evening.isoformat(), (evening + dt.timedelta(hours=hours)).isoformat()]
        ends += [
            (evening + dt.timedelta(hours=hours)).isoformat(),
            (evening + dt.timedelta(hours=hours, minutes=10)).isoformat(),
        ]
        stages += ["Sen podstawowy", "Przebudzenie"]
    ingest(logged_in, "sleep", "\n".join(starts), "\n".join(stages), "Zepp", ends="\n".join(ends))
    hrv_at = [dt.datetime.combine(n, dt.time(4), ZONE).isoformat() for n in nights]
    ingest(logged_in, "hrv", hrv_at, [60, 62] * 7 + [61], "Zepp", "ms")

    body = logged_in.get("/api/health/recovery", params={"today": TODAY.isoformat()}).json()
    assert body["state"] == "yellow"
    sleep, hrv = body["signals"]
    assert (sleep["today"], sleep["usual"], sleep["flagged"]) == ("5 h 00 min", "7 h 30 min", True)
    assert (hrv["today"], hrv["flagged"]) == ("61 ms", False)
    assert len(body["nights"]) == 7 and body["nights"][-1]["date"] == TODAY.isoformat()
    assert body["nights"][-1]["sleep_min"] == 300
    assert body["nights"][-1]["resting_hr"] is None


def test_recovery_without_data(logged_in):
    body = logged_in.get("/api/health/recovery", params={"today": TODAY.isoformat()}).json()
    assert body["state"] == "collecting" and body["signals"] == []
    assert all(n["sleep_min"] is None for n in body["nights"])


def test_recovery_requires_login(client):
    assert client.get("/api/health/recovery", params={"today": "2026-12-28"}).status_code == 401
