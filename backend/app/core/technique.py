"""Technika z wideo (próba, 07.12.2026): powtórzenia, pauza i głębokość z punktów ciała.

Telefon wykrywa na klatkach nagrania punkty ciała (MediaPipe Pose) i wysyła tylko ich
położenie; samo wideo zostaje na telefonie. Tutaj z tych punktów powstają liczby.

Współrzędne jak w obrazie: `y` rośnie w dół, więc niżej znaczy większe `y`. `x` jest już
przemnożone przez proporcje kadru, żeby odległości w poziomie i pionie były porównywalne.

[ZAŁOŻENIE] Progi poniżej są startowe; próba na prawdziwych nagraniach ma je skalibrować.
- Głębokość: środek stawu biodrowego względem środka stawu kolanowego, w długościach uda.
  Sędzia patrzy na fałdę biodra i górę kolana, a model widzi środki stawów, dlatego wynik
  bliski zera jest „na granicy”, a nie werdyktem.
- Pauza: czas, w którym ruchomy punkt (biodro w przysiadzie, nadgarstki na ławce) jest
  przy dole powtórzenia, w tolerancji ułamka całego zakresu ruchu.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from math import hypot
from statistics import mean
from typing import Literal

from app.core.text_pl import num

Lift = Literal["squat", "bench"]
JOINTS = (
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist",
    "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle",
)  # fmt: skip

MIN_VISIBILITY = 0.5  # punkt mniej pewny traktujemy jak niewidoczny
SMOOTH_FRAMES = 5  # średnia krocząca do szukania powtórzeń: szum modelu to kilka pikseli
PAUSE_SMOOTH_FRAMES = 3  # do pauzy lżej: mocne wygładzenie spłaszcza odbicie i udaje pauzę
DOWN_ENTER = 0.6  # dół powtórzenia: niżej niż 60% zakresu ruchu
DOWN_LEAVE = 0.3  # koniec powtórzenia: z powrotem wyżej niż 30% zakresu
MIN_RANGE = 0.04  # zakres ruchu (część wysokości kadru), poniżej którego to nie są powtórzenia
PAUSE_TOLERANCE = 0.03  # „stoi na dole”: w 3% zakresu ruchu od najniższego punktu
DEPTH_MARGIN = 0.05  # ±5% długości uda wokół kolana to „na granicy”
MIN_USED_SHARE = 0.7  # mniej klatek z sylwetką: ostrzeżenie o ustawieniu telefonu
MAX_CHART_POINTS = 300


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    visibility: float


@dataclass(frozen=True)
class Frame:
    t: float  # sekundy od początku nagrania
    points: dict[str, Point]


@dataclass(frozen=True)
class Rep:
    n: int
    bottom_s: float  # przysiad: klatka pomiaru głębokości; ława: środek najniższego miejsca
    pause_s: float
    depth: float | None = None  # przysiad: (biodro − kolano) / udo; dodatnie = biodro niżej
    verdict: str | None = None  # deep | borderline | high
    text: str = ""  # całe zdanie: „Powt. 1: głęboko, biodro …, pauza 0,2 s.”
    detail: str = ""  # bez numeru i oceny, pod światłem na ekranie: „biodro …, pauza 0,2 s”


@dataclass(frozen=True)
class Analysis:
    lift: Lift
    side: str | None  # left | right
    frames_total: int
    frames_used: int
    reps: list[Rep] = field(default_factory=list)
    chart: list[tuple[float, float]] = field(default_factory=list)  # (s, wysokość 0–1)
    pauses: list[tuple[float, float]] = field(default_factory=list)  # (początek, koniec) w s
    warnings: list[str] = field(default_factory=list)
    summary: str = ""


def _seen(point: Point | None) -> bool:
    return point is not None and point.visibility >= MIN_VISIBILITY


def pick_side(frames: Sequence[Frame], joints: Sequence[str]) -> str:
    """Strona ciała bliżej kamery: ta, której stawy model widzi pewniej."""

    def score(side: str) -> float:
        values = [
            f.points[f"{side}_{j}"].visibility
            for f in frames
            for j in joints
            if f"{side}_{j}" in f.points
        ]
        return mean(values) if values else 0.0

    return "left" if score("left") >= score("right") else "right"


def smooth(values: Sequence[float], window: int = SMOOTH_FRAMES) -> list[float]:
    """Średnia krocząca wyśrodkowana; na brzegach krótsze okno."""
    half = window // 2
    return [mean(values[max(0, i - half) : i + half + 1]) for i in range(len(values))]


def down_phases(ys: Sequence[float]) -> list[tuple[int, int]]:
    """Odcinki (indeks początku, końca) przy dole ruchu; `y` rośnie w dół."""
    if not ys:
        return []
    ordered = sorted(ys)
    lo = ordered[int(0.05 * (len(ordered) - 1))]
    hi = ordered[int(0.95 * (len(ordered) - 1))]
    if hi - lo < MIN_RANGE:
        return []
    enter, leave = lo + DOWN_ENTER * (hi - lo), lo + DOWN_LEAVE * (hi - lo)
    phases, start = [], None
    for i, y in enumerate(ys):
        if start is None and y > enter:
            start = i
        elif start is not None and y < leave:
            phases.append((start, i - 1))
            start = None
    if start is not None:
        phases.append((start, len(ys) - 1))
    return phases


def pause_around(ts: Sequence[float], ys: Sequence[float], bottom: int, tolerance: float):
    """Początek i koniec ciągłego odcinka przy najniższym punkcie (w tolerancji)."""
    limit = ys[bottom] - tolerance
    first = bottom
    while first > 0 and ys[first - 1] >= limit:
        first -= 1
    last = bottom
    while last < len(ys) - 1 and ys[last + 1] >= limit:
        last += 1
    return ts[first], ts[last]


VERDICT_TEXT = {"deep": "głęboko", "borderline": "na granicy", "high": "za płytko"}


def _verdict(depth: float) -> str:
    if depth >= DEPTH_MARGIN:
        return "deep"
    return "high" if depth <= -DEPTH_MARGIN else "borderline"


def _seconds(value: float) -> str:
    return f"{num(value, 1)} s"


def analyze(lift: Lift, frames: Sequence[Frame]) -> Analysis:
    """Powtórzenia z serii klatek: pauza zawsze, w przysiadzie także głębokość."""
    joints = ("hip", "knee", "ankle") if lift == "squat" else ("shoulder", "elbow", "wrist")
    side = pick_side(frames, joints) if frames else None

    rows: list[tuple[float, float, float | None, float | None]] = []  # t, y, kolano, udo
    for f in frames:
        if lift == "squat":
            hip, knee = f.points.get(f"{side}_hip"), f.points.get(f"{side}_knee")
            if _seen(hip) and _seen(knee):
                thigh = hypot(hip.x - knee.x, hip.y - knee.y)
                rows.append((f.t, hip.y, knee.y, thigh))
        else:
            wrists = [f.points.get(f"{s}_wrist") for s in ("left", "right")]
            seen = [w.y for w in wrists if _seen(w)]
            if seen:
                rows.append((f.t, mean(seen), None, None))

    warnings = []
    used = len(rows)
    if frames and used < MIN_USED_SHARE * len(frames):
        lost = round(100 * (1 - used / len(frames)))
        warnings.append(
            f"Model nie widział sylwetki na {lost}% klatek. Ustaw telefon tak, żeby było widać "
            "całe ciało, bokiem albo ukośnie, i żeby nikt nie wchodził w kadr."
        )
    result = Analysis(lift, side, len(frames), used, warnings=warnings)
    if used < SMOOTH_FRAMES:
        return _with_summary(result, warnings + ["Za mało klatek do analizy."])

    ts = [r[0] for r in rows]
    raw = [r[1] for r in rows]
    ys = smooth(raw)
    ys_pause = smooth(raw, PAUSE_SMOOTH_FRAMES)
    phases = down_phases(ys)
    ordered = sorted(ys)
    span = ordered[int(0.95 * (len(ys) - 1))] - ordered[int(0.05 * (len(ys) - 1))]
    knees = smooth([r[2] for r in rows]) if lift == "squat" else []
    thighs = [r[3] for r in rows] if lift == "squat" else []

    reps, pauses = [], []
    for n, (a, b) in enumerate(phases, start=1):
        bottom = max(range(a, b + 1), key=ys_pause.__getitem__)
        start, end = pause_around(ts, ys_pause, bottom, PAUSE_TOLERANCE * span)
        pauses.append((start, end))
        pause = end - start
        bottom_s = ts[bottom]
        detail = f"pauza {_seconds(pause)}"
        text = f"Powt. {n}: {detail}"
        depth = verdict = None
        if lift == "squat":
            # Najniższy surowy punkt: wygładzenie zaniżałoby szybkie odbicie z dołu.
            lowest = max(range(a, b + 1), key=raw.__getitem__)
            around = range(max(0, lowest - 2), min(len(ys), lowest + 3))
            thigh = mean(thighs[i] for i in around)
            if thigh > 0:
                depth = (raw[lowest] - knees[lowest]) / thigh
                verdict = _verdict(depth)
                bottom_s = ts[lowest]
                side_word = "poniżej" if depth >= 0 else "powyżej"
                detail = (
                    f"biodro {num(abs(depth) * 100)}% długości uda {side_word} kolana, "
                    f"pauza {_seconds(pause)}"
                )
                text = f"Powt. {n}: {VERDICT_TEXT[verdict]}, {detail}"
        reps.append(Rep(n, bottom_s, pause, depth, verdict, text + ".", detail))

    if not reps:
        warnings.append(
            "Nie znalazłem powtórzeń: ruch w kadrze był za mały albo model gubił sylwetkę."
        )
    top, low = (min(ys), max(ys)) if span > 0 else (0.0, 1.0)
    step = max(1, len(ys) // MAX_CHART_POINTS)
    chart = [
        (ts[i], 1 - (ys[i] - top) / (low - top) if low > top else 0.5)
        for i in range(0, len(ys), step)
    ]
    result = Analysis(lift, side, len(frames), used, reps, chart, pauses, warnings)
    return _with_summary(result, warnings)


def _with_summary(result: Analysis, warnings: list[str]) -> Analysis:
    reps = result.reps
    if not reps:
        summary = "Brak powtórzeń do oceny."
    elif result.lift == "squat":
        counts = {v: sum(1 for r in reps if r.verdict == v) for v in VERDICT_TEXT}
        parts = [f"{VERDICT_TEXT[v]} {c}" for v, c in counts.items() if c]
        summary = f"Powtórzeń: {len(reps)} ({', '.join(parts)})."
    else:
        pauses = [r.pause_s for r in reps]
        summary = (
            f"Powtórzeń: {len(reps)}, pauza od {_seconds(min(pauses))} do {_seconds(max(pauses))}."
        )
    return Analysis(
        result.lift,
        result.side,
        result.frames_total,
        result.frames_used,
        reps,
        result.chart,
        result.pauses,
        warnings,
        summary,
    )
