"""Technika z wideo (próba): powtórzenia, pauza i głębokość z serii punktów ciała."""

import math
import uuid

import pytest

from app.core.technique import (
    JOINTS,
    Frame,
    Point,
    analyze,
    bar_drift,
    down_phases,
    joint_angle,
    pick_side,
    result_change,
    result_headline,
    weakest_rep,
)
from tests.training_plan import make_plan

FPS = 20
KNEE = (0.5, 0.72)
HIP_X = 0.3
TOP = 0.5


def profile(
    bottoms: list[float], pauses: list[float], top: float = TOP
) -> list[tuple[float, float]]:
    """(czas, wysokość punktu): 1 s stania, zejście 1 s, pauza, wyjście 1 s, 1 s stania."""
    out, t = [], 0.0

    def hold(y: float, seconds: float):
        nonlocal t
        for _ in range(round(seconds * FPS)):
            out.append((t, y))
            t += 1 / FPS

    def move(a: float, b: float, seconds: float):
        nonlocal t
        steps = round(seconds * FPS)
        for i in range(steps):
            out.append((t, a + (b - a) * i / steps))
            t += 1 / FPS

    hold(top, 1)
    for bottom, pause in zip(bottoms, pauses, strict=True):
        move(top, bottom, 1)
        hold(bottom, pause)
        move(bottom, top, 1)
        hold(top, 1)
    return out


def squat_frames(bottoms, pauses, visibility=0.9) -> list[Frame]:
    frames = []
    for t, y in profile(bottoms, pauses):
        points = {
            "left_hip": Point(HIP_X, y, visibility),
            "left_knee": Point(*KNEE, visibility),
            "left_ankle": Point(0.5, 0.95, visibility),
            "right_hip": Point(HIP_X, y, 0.2),  # dalsza noga: zasłonięta
            "right_knee": Point(*KNEE, 0.2),
        }
        frames.append(Frame(t, points))
    return frames


def bench_frames(pauses) -> list[Frame]:
    return [
        Frame(t, {"left_wrist": Point(0.5, y, 0.9), "right_wrist": Point(0.52, y, 0.9)})
        for t, y in profile([0.6] * len(pauses), pauses, top=0.4)
    ]


def test_squat_depth_verdicts_and_pause():
    result = analyze("squat", squat_frames([0.78, 0.725, 0.68], [0.0, 0.0, 2.0]))
    assert result.side == "left"
    assert [r.verdict for r in result.reps] == ["deep", "borderline", "high"]
    deep = result.reps[0]
    assert deep.depth == pytest.approx(0.06 / ((0.2**2 + 0.06**2) ** 0.5), abs=0.03)
    assert result.reps[2].pause_s == pytest.approx(2.0, abs=0.15)
    assert deep.text.startswith("Powt. 1: głęboko, biodro ")
    assert "długości uda poniżej kolana" in deep.text
    assert deep.detail.startswith("biodro ") and deep.detail.endswith(" s")
    assert "powyżej kolana" in result.reps[2].text
    # Klatka pomiaru (z niej zdjęcie na ekranie) leży w najniższym miejscu powtórzenia.
    for rep, (start, end) in zip(result.reps, result.pauses, strict=True):
        assert start - 0.1 <= rep.bottom_s <= end + 0.1
    assert result.summary == "Powtórzeń: 3 (głęboko 1, na granicy 1, za płytko 1)."
    assert result.warnings == []


def test_bench_pause_lengths():
    result = analyze("bench", bench_frames([0.0, 1.0, 2.0]))
    assert len(result.reps) == 3
    assert [r.pause_s for r in result.reps] == pytest.approx([0.0, 1.0, 2.0], abs=0.15)
    assert result.reps[1].text == "Powt. 2: pauza 1 s."
    assert result.reps[1].detail == "pauza 1 s"
    assert result.summary.startswith("Powtórzeń: 3, pauza od ")
    assert len(result.pauses) == 3 and result.chart


def test_no_movement_means_no_reps():
    still = [Frame(i / FPS, {"left_wrist": Point(0.5, 0.5, 0.9)}) for i in range(60)]
    result = analyze("bench", still)
    assert result.reps == [] and result.summary == "Brak powtórzeń do oceny."
    assert any("Nie znalazłem powtórzeń" in w for w in result.warnings)


def test_lost_body_is_reported():
    frames = squat_frames([0.78], [1.0])
    for i in range(0, len(frames), 2):  # co druga klatka bez pewnych punktów
        frames[i] = Frame(frames[i].t, {})
    result = analyze("squat", frames)
    assert result.frames_used == len(frames) // 2
    assert "nie widział sylwetki na 50% klatek" in result.warnings[0]
    assert len(result.reps) == 1


def test_empty_input():
    result = analyze("squat", [])
    assert result.reps == [] and result.side is None


def test_helpers():
    assert down_phases([0.5] * 10) == []
    assert down_phases([0.5, 0.5, 0.8, 0.8, 0.5, 0.5, 0.8, 0.5]) == [(2, 3), (6, 6)]
    frames = [Frame(0, {"right_hip": Point(0, 0, 0.9), "left_hip": Point(0, 0, 0.3)})]
    assert pick_side(frames, ("hip",)) == "right"


# ---------------------------------------------------------------- API


def payload(frames: list[Frame], lift: str, aspect: float = 1.0) -> dict:
    def row(f: Frame):
        p = f.points
        return [[p[j].x / aspect, p[j].y, p[j].visibility] if j in p else None for j in JOINTS]

    return {"lift": lift, "aspect": aspect, "frames": [{"t": f.t, "p": row(f)} for f in frames]}


def test_api_analyzes_without_storing(logged_in):
    body = payload(squat_frames([0.78, 0.78], [0.0, 1.0]), "squat", aspect=0.5625)
    response = logged_in.post("/api/technique/analyze", json=body)
    assert response.status_code == 200, response.text
    data = response.json()
    assert [r["verdict"] for r in data["reps"]] == ["deep", "deep"]
    assert data["reps"][1]["pause_s"] == pytest.approx(1.0, abs=0.15)
    assert data["frames_total"] == data["frames_used"] == len(body["frames"])


def test_api_validates_input(logged_in):
    short = {"lift": "squat", "aspect": 1, "frames": [{"t": 0, "p": [[0.5, 0.5, 1]]}]}
    assert logged_in.post("/api/technique/analyze", json=short).status_code == 422
    assert (
        logged_in.post(
            "/api/technique/analyze", json={"lift": "curl", "aspect": 1, "frames": []}
        ).status_code
        == 422
    )


def test_api_requires_login(client):
    body = {"lift": "bench", "aspect": 1, "frames": []}
    assert client.post("/api/technique/analyze", json=body).status_code == 401


def test_model_jitter_does_not_change_the_result():
    """Model drga o kilka tysięcznych kadru z klatki na klatkę."""
    import random

    rng = random.Random(1)

    def shaken(frames: list[Frame]) -> list[Frame]:
        return [
            Frame(
                f.t,
                {
                    k: Point(p.x, p.y + rng.uniform(-0.003, 0.003), p.visibility)
                    for k, p in f.points.items()
                },
            )
            for f in frames
        ]

    squat = analyze("squat", shaken(squat_frames([0.78, 0.68], [2.0, 0.0])))
    assert [r.verdict for r in squat.reps] == ["deep", "high"]
    assert squat.reps[0].pause_s == pytest.approx(2.0, abs=0.25)
    bench = analyze("bench", shaken(bench_frames([0.0, 1.0, 2.0])))
    assert [r.pause_s for r in bench.reps] == pytest.approx([0.0, 1.0, 2.0], abs=0.25)


# ------------------------------------------------- martwy ciąg i sztanga (09.12.2026)


def lerp(a: tuple[float, float], b: tuple[float, float], k: float) -> tuple[float, float]:
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)


# Sylwetka z boku, przodem w prawo (+x). Start przy podłodze i zablokowanie u góry.
DL_START = {"shoulder": (0.56, 0.58), "hip": (0.42, 0.70), "knee": (0.54, 0.82)}
DL_TOP = {"shoulder": (0.50, 0.30), "hip": (0.50, 0.55), "knee": (0.50, 0.75)}
ANKLE = (0.50, 0.95)
BAR_FLOOR, BAR_TOP = 0.85, 0.62


def dl_frame(t: float, s: float, style: str) -> Frame:
    """Klatka martwego przy postępie `s` (0 podłoga, 1 góra) w danym stylu powtórzenia."""
    hip_k = min(1.0, 2 * s) if style == "hips_first" else s
    shoulder_k = s * s if style == "hips_first" else s
    top_shoulder = (0.60, 0.33) if style == "soft" else DL_TOP["shoulder"]
    shoulder = lerp(DL_START["shoulder"], top_shoulder, shoulder_k)
    hip = lerp(DL_START["hip"], DL_TOP["hip"], hip_k)
    knee = lerp(DL_START["knee"], DL_TOP["knee"], s)
    bar_x = 0.55 + (0.08 * math.sin(math.pi * s) if style == "drift" else -0.03 * s)
    bar = (bar_x, BAR_FLOOR + (BAR_TOP - BAR_FLOOR) * s)
    points = {
        "left_shoulder": Point(*shoulder, 0.9),
        "left_hip": Point(*hip, 0.9),
        "left_knee": Point(*knee, 0.9),
        "left_ankle": Point(*ANKLE, 0.9),
        "left_wrist": Point(*bar, 0.9),
        "right_hip": Point(*hip, 0.2),
    }
    return Frame(t, points)


def deadlift_frames(styles: list[str]) -> list[Frame]:
    """Każde powtórzenie: 1 s przy podłodze, 1 s w górę, 1 s u góry, 1 s w dół."""
    frames, t = [], 0.0

    def add(s: float, style: str):
        nonlocal t
        frames.append(dl_frame(t, s, style))
        t += 1 / FPS

    for style in styles:
        for _ in range(FPS):
            add(0.0, style)
        for i in range(FPS):
            add(i / FPS, style)
        for _ in range(FPS):
            add(1.0, style)
        for i in range(FPS):
            add(1 - i / FPS, style)
    for _ in range(FPS):
        add(0.0, styles[-1])
    return frames


def test_joint_angle():
    assert joint_angle(Point(0, 0, 1), Point(0, 1, 1), Point(0, 2, 1)) == pytest.approx(180)
    assert joint_angle(Point(1, 1, 1), Point(0, 1, 1), Point(0, 2, 1)) == pytest.approx(90)


def test_deadlift_start_lockout_and_hips():
    result = analyze("deadlift", deadlift_frames(["normal", "hips_first", "soft"]))
    assert len(result.reps) == 3
    normal, hips, soft = result.reps
    # Start: biodra w połowie między kolanem a barkiem, plecy ok. 41° do poziomu.
    assert normal.hip_start == pytest.approx(0.5, abs=0.05)
    assert normal.back_deg == pytest.approx(40.6, abs=3)
    assert normal.hips_first is False and hips.hips_first is True
    assert normal.hip_deg == pytest.approx(180, abs=2) and normal.knee_deg == pytest.approx(
        180, abs=2
    )
    assert [r.verdict for r in result.reps] == ["locked", "locked", "soft"]
    assert soft.hip_deg == pytest.approx(155.6, abs=2)
    assert normal.text.startswith(
        "Powt. 1: zablokowane, start: biodra na 50% wysokości kolano–bark"
    )
    assert "biodra wstają przed barkami" in hips.detail
    assert "u góry: biodro" in soft.detail
    assert result.summary == "Powtórzeń: 3 (zablokowane 2, niedoprostowane 1)."
    assert result.pauses == [] and result.chart and result.bar_path
    # Zdjęcie z dołu: chwila oderwania, przed wyjściem do góry.
    assert 0.8 <= normal.bottom_s <= 1.15


def test_bar_path_drift_in_deadlift_and_squat():
    dl = analyze("deadlift", deadlift_frames(["normal", "drift"]))
    straight, drifting = dl.reps
    assert straight.drift == pytest.approx(0.13, abs=0.03) and "odjeżdża" not in straight.detail
    assert drifting.drift > 0.3 and drifting.drift_dir == "forward"
    assert "sztanga odjeżdża do przodu" in drifting.detail

    frames = squat_frames([0.78], [0.5])
    with_bar = []
    for f in frames:
        hip = f.points["left_hip"]
        depth = (hip.y - TOP) / (0.78 - TOP)  # 0 u góry, 1 na dole
        wrist = Point(HIP_X + 0.1 + 0.07 * depth, hip.y - 0.25, 0.9)
        with_bar.append(Frame(f.t, {**f.points, "left_wrist": wrist}))
    squat = analyze("squat", with_bar)
    rep = squat.reps[0]
    assert rep.drift == pytest.approx(0.25, abs=0.05) and rep.drift_dir == "forward"
    assert "sztanga odjeżdża do przodu" in rep.text
    assert rep.start_s == 0 and rep.end_s == pytest.approx(frames[-1].t)


def test_bar_drift_needs_movement():
    track = [(i / FPS, 0.5, 0.5) for i in range(20)]
    assert bar_drift(track, (0, 1), 1) == (None, None)
    bench = analyze("bench", bench_frames([0.5]))
    assert bench.reps[0].drift_dir is None  # na ławie bez kierunku


# ------------------------------------------------- zapis przy ćwiczeniu (09.12.2026)


THUMB = "data:image/jpeg;base64,/9j/AAAA"


def test_result_headline_change_and_weakest():
    squat = [{"n": 1, "depth": 0.08}, {"n": 2, "depth": -0.02}]
    assert result_headline("squat", squat) == (
        pytest.approx(3.0),
        "głębokość średnio +3% uda, najpłycej −2%",
    )
    assert weakest_rep("squat", squat) == 2
    bench = [{"n": 1, "pause_s": 1.2}, {"n": 2, "pause_s": 0.8}]
    assert result_headline("bench", bench)[1] == "pauza średnio 1 s, najkrótsza 0,8 s"
    assert weakest_rep("bench", bench) == 2
    dl = [
        {"n": 1, "hip_deg": 176, "knee_deg": 178, "hip_start": 0.5},
        {"n": 2, "hip_deg": 165, "knee_deg": 179, "hip_start": 0.4},
    ]
    value, text = result_headline("deadlift", dl)
    assert value == 165 and text == "zablokowanie najsłabiej 165°, start biodra średnio 45%"
    assert weakest_rep("deadlift", dl) == 2
    assert result_headline("squat", [{"n": 1, "depth": None}]) == (None, "bez pomiaru głębokości")

    assert result_change("squat", 8, 5, "2.11") == "głębiej o 3 pp niż 2.11"
    assert result_change("squat", 2, 5, "2.11") == "płycej o 3 pp niż 2.11"
    assert result_change("squat", 5.2, 5, "2.11") == "głębokość jak 2.11"
    assert result_change("bench", 1.3, 1.0, "2.11") == "pauza dłuższa o 0,3 s niż 2.11"
    assert result_change("deadlift", 172, 165, "2.11") == "zablokowanie pełniejsze o 7° niż 2.11"
    assert result_change("squat", None, 5, "2.11") is None


def analyzed(client, lift="squat", bottoms=(0.78, 0.74)):
    body = payload(squat_frames(list(bottoms), [0.0] * len(bottoms)), lift)
    return client.post("/api/technique/analyze", json=body).json()


def save(client, result, key="t01-D1", index=1, at="2026-10-26T18:00:00+00:00", result_id=None):
    result_id = result_id or str(uuid.uuid4())
    body = {
        "session_key": key,
        "ex_index": index,
        "lift": result["lift"],
        "analyzed_at": at,
        "summary": result["summary"],
        "reps": result["reps"],
        "thumbs": {r["n"]: THUMB for r in result["reps"]},
        "frames_total": result["frames_total"],
        "frames_used": result["frames_used"],
    }
    return result_id, client.put(f"/api/technique/results/{result_id}", json=body)


def test_save_result_and_history(logged_in):
    assert logged_in.put("/api/training/plan", json={"plan": make_plan()}).status_code == 200
    first = analyzed(logged_in, bottoms=(0.75, 0.74))
    result_id, response = save(logged_in, first)
    assert response.status_code == 204, response.text
    assert save(logged_in, first, result_id=result_id)[1].status_code == 204  # powtórka
    later = analyzed(logged_in, bottoms=(0.80, 0.79))
    _, response = save(logged_in, later, key="t02-D1", index=0, at="2026-11-03T18:00:00+00:00")
    assert response.status_code == 204, response.text

    history = logged_in.get("/api/technique/results", params={"lift": "squat"}).json()
    assert len(history) == 2
    newest, oldest = history
    assert (newest["session_key"], newest["exercise"], newest["session_code"]) == (
        "t02-D1",
        "Przysiad",
        "D1",
    )
    assert newest["headline"].startswith("głębokość średnio +")
    assert newest["change"].startswith("głębiej o ") and newest["change"].endswith("niż 26.10")
    assert oldest["change"] is None
    assert newest["thumb"] == THUMB and newest["thumb_n"] in (1, 2)
    assert logged_in.get("/api/technique/results", params={"lift": "bench"}).json() == []

    # Tydzień pokazuje ostatnią analizę przy ćwiczeniu, bez miniatur.
    week = logged_in.get("/api/training/week/0").json()
    video = week["sessions"][0]["exercises"][1]["video"]
    assert video["id"] == result_id and video["headline"].startswith("głębokość")
    assert week["sessions"][0]["exercises"][2]["video"] is None  # akcesorium

    for _ in range(2):
        assert logged_in.delete(f"/api/technique/results/{result_id}").status_code == 204
    assert len(logged_in.get("/api/technique/results").json()) == 1


def test_save_result_validation(logged_in):
    assert logged_in.put("/api/training/plan", json={"plan": make_plan()}).status_code == 200
    result = analyzed(logged_in)
    assert save(logged_in, result, key="t09-D1")[1].status_code == 404
    assert save(logged_in, result, index=9)[1].status_code == 404
    bench = {**result, "lift": "bench"}
    response = save(logged_in, bench)[1]  # przysiad z planu zapisany jako ława
    assert response.status_code == 422 and "innego boju" in response.json()["detail"]
    assert save(logged_in, result, at="2026-10-26T18:00:00")[1].status_code == 422
    rid = str(uuid.uuid4())
    body = {
        "session_key": "t01-D1",
        "ex_index": 1,
        "lift": "squat",
        "analyzed_at": "2026-10-26T18:00:00+00:00",
        "summary": "x",
        "reps": [],
        "thumbs": {1: "data:image/png;base64,AAAA"},
        "frames_total": 1,
        "frames_used": 1,
    }
    assert logged_in.put(f"/api/technique/results/{rid}", json=body).status_code == 422
