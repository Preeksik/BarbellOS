"""Technika z wideo (próba): powtórzenia, pauza i głębokość z serii punktów ciała."""

import pytest

from app.core.technique import (
    JOINTS,
    Frame,
    Point,
    analyze,
    down_phases,
    pick_side,
)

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
            "/api/technique/analyze", json={"lift": "deadlift", "aspect": 1, "frames": []}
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
