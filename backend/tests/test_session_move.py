"""Przełożenie treningu (08.12.2026) i cel płynów w dzień treningowy.

Sztuczny plan (`tests/training_plan.py`): t01 D1 pon 26.10 i D2 śr 28.10, t02 D1 wt 03.11
i D2 śr 04.11, tydzień startowy OPT 26.11 i zawody (AMP, podejścia) 29.11.
"""

import datetime as dt

from app.core import season as s
from app.core.fluids import fluid_goal_ml, training_extra_ml
from tests.training_plan import make_plan

MEET = dt.date(2026, 11, 29)
UTC = dt.UTC


def planned():
    return s.build_season(make_plan(), MEET, None)


def dates(season) -> dict[str, dt.date]:
    return {x.key: x.date for x in s.all_sessions(season)}


# ---------- core: kalendarz z przełożeniami ----------


def test_no_moves_keep_plan_calendar():
    season = planned()
    assert s.apply_moves(season, {}) == season
    assert all(x.moved_from is None and not x.pushed for x in s.all_sessions(season))


def test_move_pushes_only_colliding_sessions():
    # D1 z wtorku na środę: środowy D2 idzie na czwartek, tydzień startowy zostaje.
    moved = s.apply_moves(planned(), {"t02-D1": dt.date(2026, 11, 4)})
    d1, d2 = moved[1].sessions
    assert (d1.date, d1.moved_from, d1.pushed) == (
        dt.date(2026, 11, 4),
        dt.date(2026, 11, 3),
        False,
    )
    assert (d2.date, d2.moved_from, d2.pushed) == (dt.date(2026, 11, 5), dt.date(2026, 11, 4), True)
    assert dates(moved)["t03-OPT"] == dt.date(2026, 11, 26)
    # Ramy tygodnia się nie zmieniają.
    assert (moved[1].start, moved[1].end) == (dt.date(2026, 11, 2), dt.date(2026, 11, 8))


def test_move_with_free_day_after_pushes_nothing():
    moved = s.apply_moves(planned(), {"t01-D2": dt.date(2026, 10, 29)})
    after = dates(moved)
    assert after["t01-D2"] == dt.date(2026, 10, 29)
    assert after["t02-D1"] == dt.date(2026, 11, 3)
    assert all(x.moved_from is None for x in moved[1].sessions)


def test_meet_never_moves():
    # Zapis przełożenia zawodów (np. sprzed zmiany planu) nie ma skutku.
    assert dates(s.apply_moves(planned(), {"t03-AMP": dt.date(2026, 11, 30)}))["t03-AMP"] == MEET


def test_move_errors():
    season = planned()
    assert s.move_errors(season, {}, "t02-D1", dt.date(2026, 11, 4)) == []
    assert s.move_errors(season, {}, "t02-D1", dt.date(2026, 11, 1)) == []  # wcześniej też
    assert "stałą datę" in s.move_errors(season, {}, "t03-AMP", dt.date(2026, 11, 28))[0]
    assert "najwyżej o 6 dni" in s.move_errors(season, {}, "t02-D1", dt.date(2026, 11, 10))[0]
    # Kolejność z planu zostaje: D2 nie wypadnie w dniu D1 ani przed nim.
    assert s.move_errors(season, {}, "t01-D2", dt.date(2026, 10, 26)) == [
        "Ten trening musi wypaść po poprzednim (D1, 26.10)."
    ]
    # Przełożony D1 przesuwa granicę dla D2.
    moves = {"t01-D1": dt.date(2026, 10, 27)}
    assert s.move_errors(season, moves, "t01-D2", dt.date(2026, 10, 27))
    # OPT na dzień zawodów albo po nich zepchnąłby zawody.
    for day in (dt.date(2026, 11, 29), dt.date(2026, 11, 30)):
        assert s.move_errors(season, {}, "t03-OPT", day) == [
            "Przełożenie zepchnęłoby kolejne treningi na test albo zawody."
        ]
    assert s.move_errors(season, {}, "t03-OPT", dt.date(2026, 11, 28)) == []
    # Powrót do daty z planu jest zawsze możliwy, gdy poprzedni trening na to pozwala.
    assert (
        s.move_errors(season, {"t02-D1": dt.date(2026, 11, 4)}, "t02-D1", dt.date(2026, 11, 3))
        == []
    )
    assert s.move_errors(season, {}, "t99-D1", dt.date(2026, 11, 3)) == [
        "Nie ma sesji t99-D1 w planie."
    ]


def test_auto_locate_follows_move():
    # Wtorek 3.11 bez przełożenia to dzień D1; po przełożeniu D1 na środę wtorek jest wolny.
    season = planned()
    now = dt.datetime(2026, 11, 3, 8, tzinfo=UTC)
    assert s.auto_locate(season, {}, dt.date(2026, 11, 3), now) == (1, 0, False)
    moved = s.apply_moves(season, {"t02-D1": dt.date(2026, 11, 4)})
    assert s.auto_locate(moved, {}, dt.date(2026, 11, 3), now) == (1, 0, True)
    assert s.auto_locate(moved, {}, dt.date(2026, 11, 4), now) == (1, 0, False)


def test_training_on():
    season = s.apply_moves(planned(), {"t02-D1": dt.date(2026, 11, 4)})
    zone = dt.UTC
    assert [x.key for x in s.training_on(season, {}, dt.date(2026, 11, 4), zone)] == ["t02-D1"]
    assert s.training_on(season, {}, dt.date(2026, 11, 3), zone) == []
    # Zapisany trening liczy się w dniu wykonania, nie w dniu z kalendarza.
    logs = {
        "t01-D1": {"entries": {0: {"kg": 150}}, "at": dt.datetime(2026, 10, 27, 18, tzinfo=UTC)}
    }
    assert s.training_on(season, logs, dt.date(2026, 10, 26), zone) == []
    assert [x.key for x in s.training_on(season, logs, dt.date(2026, 10, 27), zone)] == ["t01-D1"]


def test_training_extra_and_goal():
    assert training_extra_ml([90]) == 750
    assert training_extra_ml([None]) == 500  # bez czasu w planie: godzina
    assert training_extra_ml([85]) == 700  # 708 ml do 50 ml
    assert training_extra_ml([75]) == 650  # 625 ml: połówka w górę
    assert training_extra_ml([]) == 0
    assert fluid_goal_ml(86.4) == 3000
    assert fluid_goal_ml(86.4, 750) == 3800  # 3024 + 750 ml


# ---------- API ----------


def put_plan(client):
    assert client.put("/api/training/plan", json={"plan": make_plan()}).status_code == 200


def move(client, key: str, day: str):
    return client.put(f"/api/training/sessions/{key}/date", json={"date": day})


def test_move_session_api(logged_in):
    put_plan(logged_in)
    assert move(logged_in, "t02-D1", "2026-11-04").status_code == 204
    assert move(logged_in, "t02-D1", "2026-11-04").status_code == 204  # powtórka z kolejki
    d1, d2 = logged_in.get("/api/training/week/1").json()["sessions"]
    assert (d1["date"], d1["moved_from"], d1["pushed"]) == ("2026-11-04", "2026-11-03", False)
    assert (d2["date"], d2["moved_from"], d2["pushed"]) == ("2026-11-05", "2026-11-04", True)

    season = logged_in.get("/api/training/season", params={"today": "2026-11-03"}).json()
    assert season["position"] == {"week": 1, "day": 0, "rest": True}

    # Data z planu cofa przełożenie razem z przesunięciem kolejnego.
    assert move(logged_in, "t02-D1", "2026-11-03").status_code == 204
    d1, d2 = logged_in.get("/api/training/week/1").json()["sessions"]
    assert (d1["date"], d1["moved_from"], d2["date"], d2["pushed"]) == (
        "2026-11-03",
        None,
        "2026-11-04",
        False,
    )


def test_move_session_rejects(logged_in):
    put_plan(logged_in)
    response = move(logged_in, "t03-AMP", "2026-11-28")
    assert response.status_code == 422 and "stałą datę" in response.json()["detail"]
    assert move(logged_in, "t01-D2", "2026-10-26").status_code == 422
    assert move(logged_in, "t09-D1", "2026-11-03").status_code == 404
    assert move(logged_in, "t02-D1", "wtorek").status_code == 422


def test_fluid_goal_on_training_day(logged_in):
    put_plan(logged_in)
    for day in ("2026-11-03", "2026-11-04"):
        assert logged_in.put(f"/api/weight/{day}", json={"kg": 80}).status_code == 204

    # Wtorek z D1 (80 min): 2800 + 650 ml (667 do 50 ml) = 3450, do 100 ml w górę.
    goal = logged_in.get("/api/diary/fluid-goal/2026-11-03").json()
    assert (goal["goal_ml"], goal["training_ml"]) == (3500, 650)
    assert goal["note"].startswith("Dzień treningowy:") and "D1 (80\u00a0min)" in goal["note"]

    # Po przełożeniu D1 na środę wtorek jest wolny, a środa ma D1.
    assert move(logged_in, "t02-D1", "2026-11-04").status_code == 204
    rest = logged_in.get("/api/diary/fluid-goal/2026-11-03").json()
    assert (rest["goal_ml"], rest["training_ml"]) == (2800, 0)
    assert rest["note"].startswith("Dzień bez treningu:")
    assert logged_in.get("/api/diary/fluid-goal/2026-11-04").json()["goal_ml"] == 3500
