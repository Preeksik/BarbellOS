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

Od 09.12.2026 (rozbudowa próby):
- Martwy ciąg: powtórzenie to wyjście sztangi (nadgarstków) do góry. Przy oderwaniu od
  podłogi mierzymy wysokość bioder między kolanem a barkiem (0 = na wysokości kolana,
  1 = barku) i kąt pleców do poziomu, a w pierwszej części ciągu, czy biodra nie wstają
  szybciej niż barki. U góry kąty w biodrze i kolanie (180° = prosto) dają ocenę zablokowania.
- Ścieżka sztangi: nadgarstki trzymają sztangę we wszystkich trzech bojach, więc ich środek
  to przybliżenie sztangi (w przysiadzie z dokładnością do kilku cm). Odchylenie to rozpiętość
  ruchu sztangi w poziomie podzielona przez jej drogę w pionie w tym powtórzeniu.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from math import atan2, degrees, hypot
from statistics import mean
from typing import Literal

from app.core.text_pl import num

Lift = Literal["squat", "bench", "deadlift"]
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
MAX_PATH_POINTS = 600
# Martwy ciąg [ZAŁOŻENIE]: zablokowanie od 170° w biodrze i kolanie, 160–170° „na granicy”
# (z boku kamera widzi kąt w rzucie, a model myli się o kilka stopni).
LOCK_DEG = 170.0
LOCK_MARGIN_DEG = 10.0
HIPS_FIRST_RATIO = 1.5  # biodra wstają co najmniej 1,5 raza szybciej niż barki
HIPS_FIRST_PART = 1 / 3  # w pierwszej 1/3 drogi sztangi (zanim minie kolana)
# Ścieżka sztangi [ZAŁOŻENIE]: ponad 15% drogi w pionie to sztanga uciekająca z linii.
DRIFT_WARN = 0.15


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
    start_s: float = 0.0  # początek i koniec całego powtórzenia (do ścieżki sztangi)
    end_s: float = 0.0
    drift: float | None = None  # sztanga w poziomie / droga w pionie
    drift_dir: str | None = None  # forward | back (przysiad, martwy; na ławie bez kierunku)
    hip_start: float | None = None  # martwy: biodra przy oderwaniu, 0 kolano … 1 bark
    back_deg: float | None = None  # martwy: plecy do poziomu przy oderwaniu
    hips_first: bool | None = None  # martwy: biodra wstają szybciej niż barki
    hip_deg: float | None = None  # martwy: kąt w biodrze u góry
    knee_deg: float | None = None  # martwy: kąt w kolanie u góry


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
    bar_path: list[tuple[float, float, float]] = field(default_factory=list)  # (s, x, y)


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
LOCK_TEXT = {"locked": "zablokowane", "borderline": "na granicy", "soft": "niedoprostowane"}


def _verdict(depth: float) -> str:
    if depth >= DEPTH_MARGIN:
        return "deep"
    return "high" if depth <= -DEPTH_MARGIN else "borderline"


def _seconds(value: float) -> str:
    return f"{num(value, 1)} s"


def analyze(lift: Lift, frames: Sequence[Frame]) -> Analysis:
    """Powtórzenia z serii klatek: pauza zawsze, w przysiadzie także głębokość, w martwym
    pozycja startowa i zablokowanie; przy każdym powtórzeniu ścieżka sztangi."""
    if lift == "deadlift":
        return _deadlift(frames)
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

    track = bar_track(frames)
    facing = _facing(frames, side) if lift == "squat" else None
    windows = rep_windows(ts, phases)
    reps, pauses = [], []
    for n, (a, b) in enumerate(phases, start=1):
        window = windows[n - 1]
        drift, drift_dir = bar_drift(track, window, facing)
        drift_note = _drift_text(drift, drift_dir) if lift == "squat" else ""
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
        detail += drift_note
        text += drift_note
        reps.append(
            Rep(
                n,
                bottom_s,
                pause,
                depth,
                verdict,
                text + ".",
                detail,
                start_s=window[0],
                end_s=window[1],
                drift=drift,
                drift_dir=drift_dir,
            )
        )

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
    result = Analysis(
        lift, side, len(frames), used, reps, chart, pauses, warnings, bar_path=_path(track)
    )
    return _with_summary(result, warnings)


# ---------------------------------------------------------------- ścieżka sztangi


def bar_track(frames: Sequence[Frame]) -> list[tuple[float, float, float]]:
    """Sztanga z klatki na klatkę: środek widocznych nadgarstków (s, x, y), wygładzony."""
    raw = []
    for f in frames:
        seen = [w for w in (f.points.get("left_wrist"), f.points.get("right_wrist")) if _seen(w)]
        if seen:
            raw.append((f.t, mean(w.x for w in seen), mean(w.y for w in seen)))
    if len(raw) < SMOOTH_FRAMES:
        return []
    xs = smooth([r[1] for r in raw])
    ys = smooth([r[2] for r in raw])
    return [(r[0], x, y) for r, x, y in zip(raw, xs, ys, strict=True)]


def _path(track: Sequence[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    step = max(1, -(-len(track) // MAX_PATH_POINTS))
    return [(round(t, 3), round(x, 4), round(y, 4)) for t, x, y in track[::step]]


def rep_windows(
    ts: Sequence[float], phases: Sequence[tuple[int, int]]
) -> list[tuple[float, float]]:
    """Całe powtórzenia w czasie: granica w połowie między sąsiednimi fazami."""
    out = []
    for i, (a, b) in enumerate(phases):
        start = ts[0] if i == 0 else (ts[phases[i - 1][1]] + ts[a]) / 2
        end = ts[-1] if i == len(phases) - 1 else (ts[b] + ts[phases[i + 1][0]]) / 2
        out.append((start, end))
    return out


def _facing(frames: Sequence[Frame], side: str | None) -> int | None:
    """Kierunek „do przodu” w kadrze: kolano przed biodrem (+1 w prawo, -1 w lewo)."""
    diffs = [
        f.points[f"{side}_knee"].x - f.points[f"{side}_hip"].x
        for f in frames
        if _seen(f.points.get(f"{side}_knee")) and _seen(f.points.get(f"{side}_hip"))
    ]
    if not diffs:
        return None
    ordered = sorted(diffs)
    middle = ordered[len(ordered) // 2]
    return None if abs(middle) < 1e-3 else (1 if middle > 0 else -1)


def bar_drift(
    track: Sequence[tuple[float, float, float]], window: tuple[float, float], facing: int | None
) -> tuple[float | None, str | None]:
    """Odchylenie sztangi w poziomie w powtórzeniu (ułamek drogi w pionie) i kierunek."""
    points = [(x, y) for t, x, y in track if window[0] <= t <= window[1]]
    if len(points) < SMOOTH_FRAMES:
        return None, None
    ys = [p[1] for p in points]
    vertical = max(ys) - min(ys)
    if vertical < MIN_RANGE:
        return None, None
    xs = [p[0] for p in points]
    drift = (max(xs) - min(xs)) / vertical
    if facing is None:
        return drift, None
    forward = max(facing * (x - xs[0]) for x in xs)
    back = max(-facing * (x - xs[0]) for x in xs)
    return drift, "forward" if forward >= back else "back"


def _drift_text(drift: float | None, direction: str | None) -> str:
    if drift is None or drift <= DRIFT_WARN:
        return ""
    where = {"forward": " do przodu", "back": " do tyłu"}.get(direction or "", "")
    return f", sztanga odjeżdża{where} ({num(drift * 100)}% drogi w pionie)"


# ---------------------------------------------------------------- martwy ciąg


def joint_angle(a: Point, b: Point, c: Point) -> float:
    """Kąt w punkcie `b` między odcinkami do `a` i `c`, w stopniach (180 = prosto)."""
    v1, v2 = (a.x - b.x, a.y - b.y), (c.x - b.x, c.y - b.y)
    angle = abs(degrees(atan2(v1[0] * v2[1] - v1[1] * v2[0], v1[0] * v2[0] + v1[1] * v2[1])))
    return angle


def _lock_verdict(angle: float) -> str:
    if angle >= LOCK_DEG:
        return "locked"
    return "borderline" if angle >= LOCK_DEG - LOCK_MARGIN_DEG else "soft"


def _mean_or_none(values: list[float]) -> float | None:
    return mean(values) if values else None


def _deadlift(frames: Sequence[Frame]) -> Analysis:
    """Martwy ciąg: powtórzenia z ruchu sztangi, start (biodra, plecy) i zablokowanie u góry."""
    joints = ("shoulder", "hip", "knee", "ankle")
    side = pick_side(frames, joints) if frames else None
    rows: list[tuple[float, float, dict[str, Point]]] = []  # t, sztanga y, stawy strony
    for f in frames:
        wrists = [w for w in (f.points.get("left_wrist"), f.points.get("right_wrist")) if _seen(w)]
        if not wrists:
            continue
        body = {j: f.points[f"{side}_{j}"] for j in joints if _seen(f.points.get(f"{side}_{j}"))}
        rows.append((f.t, mean(w.y for w in wrists), body))

    warnings = []
    used = len(rows)
    if frames and used < MIN_USED_SHARE * len(frames):
        lost = round(100 * (1 - used / len(frames)))
        warnings.append(
            f"Model nie widział sztangi (rąk) na {lost}% klatek. Ustaw telefon z boku, "
            "na wysokości bioder, tak żeby było widać całe ciało od stóp po głowę."
        )
    result = Analysis("deadlift", side, len(frames), used, warnings=warnings)
    if used < SMOOTH_FRAMES:
        return _with_summary(result, warnings + ["Za mało klatek do analizy."])

    ts = [r[0] for r in rows]
    ys = smooth([r[1] for r in rows])
    # Powtórzenie to wyjście do góry: fazy przy górze ruchu (odwrócona wysokość).
    phases = down_phases([-y for y in ys])
    ordered = sorted(ys)
    span = ordered[int(0.95 * (len(ys) - 1))] - ordered[int(0.05 * (len(ys) - 1))]
    track = bar_track(frames)
    facing = _facing(frames, side)
    windows = rep_windows(ts, phases)

    def body_at(index: int, joint: str) -> Point | None:
        return rows[index][2].get(joint) if 0 <= index < len(rows) else None

    reps = []
    for n, (a, b) in enumerate(phases, start=1):
        top = min(range(a, b + 1), key=ys.__getitem__)
        hips, knees = [], []
        for i in range(max(0, top - 2), min(len(rows), top + 3)):
            sh, hip, knee, ankle = (body_at(i, j) for j in joints)
            if sh and hip and knee:
                hips.append(joint_angle(sh, hip, knee))
            if hip and knee and ankle:
                knees.append(joint_angle(hip, knee, ankle))
        hip_deg, knee_deg = _mean_or_none(hips), _mean_or_none(knees)

        # Oderwanie: ostatnia klatka przy podłodze przed wyjściem do góry.
        w0 = phases[n - 2][1] + 1 if n > 1 else 0
        hip_start = back_deg = hips_first = None
        liftoff = a
        if a > w0:
            floor = max(ys[w0:a])
            liftoff = max(i for i in range(w0, a) if ys[i] >= floor - PAUSE_TOLERANCE * span)
            ratios, backs = [], []
            for i in range(max(w0, liftoff - 1), min(a, liftoff + 2)):
                sh, hip, knee = body_at(i, "shoulder"), body_at(i, "hip"), body_at(i, "knee")
                if sh and hip and knee and knee.y - sh.y > 0:
                    ratios.append((knee.y - hip.y) / (knee.y - sh.y))
                    backs.append(degrees(atan2(hip.y - sh.y, abs(sh.x - hip.x))))
            hip_start, back_deg = _mean_or_none(ratios), _mean_or_none(backs)
            target = floor - HIPS_FIRST_PART * (floor - ys[top])
            later = next((i for i in range(liftoff, top + 1) if ys[i] <= target), None)
            start_hip, start_sh = body_at(liftoff, "hip"), body_at(liftoff, "shoulder")
            end_hip = body_at(later, "hip") if later is not None else None
            end_sh = body_at(later, "shoulder") if later is not None else None
            if start_hip and start_sh and end_hip and end_sh:
                hip_rise, sh_rise = start_hip.y - end_hip.y, start_sh.y - end_sh.y
                hips_first = hip_rise > 0 and (
                    sh_rise <= 0 or hip_rise / sh_rise >= HIPS_FIRST_RATIO
                )

        lock = min(v for v in (hip_deg, knee_deg) if v is not None) if hips or knees else None
        verdict = _lock_verdict(lock) if lock is not None else None
        window = windows[n - 1]
        drift, drift_dir = bar_drift(track, window, facing)
        parts = []
        if hip_start is not None and back_deg is not None:
            parts.append(
                f"start: biodra na {num(hip_start * 100)}% wysokości kolano–bark, "
                f"plecy {num(back_deg)}° do poziomu"
            )
        if hips_first:
            parts.append("biodra wstają przed barkami")
        if hip_deg is not None or knee_deg is not None:
            angles = [
                f"{name} {num(v)}°"
                for name, v in (("biodro", hip_deg), ("kolano", knee_deg))
                if v is not None
            ]
            parts.append("u góry: " + ", ".join(angles))
        detail = ", ".join(parts) or "brak pomiaru sylwetki"
        detail += _drift_text(drift, drift_dir)
        head = f"Powt. {n}: {LOCK_TEXT[verdict]}" if verdict else f"Powt. {n}"
        reps.append(
            Rep(
                n,
                ts[liftoff],
                0.0,
                None,
                verdict,
                f"{head}, {detail}.",
                detail,
                start_s=window[0],
                end_s=window[1],
                drift=drift,
                drift_dir=drift_dir,
                hip_start=hip_start,
                back_deg=back_deg,
                hips_first=hips_first,
                hip_deg=hip_deg,
                knee_deg=knee_deg,
            )
        )

    if not reps:
        warnings.append(
            "Nie znalazłem powtórzeń: ruch sztangi w kadrze był za mały albo model gubił ręce."
        )
    top_y, low_y = min(ys), max(ys)
    step = max(1, len(ys) // MAX_CHART_POINTS)
    chart = [
        (ts[i], 1 - (ys[i] - top_y) / (low_y - top_y) if low_y > top_y else 0.5)
        for i in range(0, len(ys), step)
    ]
    result = Analysis(
        "deadlift", side, len(frames), used, reps, chart, [], warnings, bar_path=_path(track)
    )
    return _with_summary(result, warnings)


def _with_summary(result: Analysis, warnings: list[str]) -> Analysis:
    reps = result.reps
    if not reps:
        summary = "Brak powtórzeń do oceny."
    elif result.lift in ("squat", "deadlift"):
        texts = VERDICT_TEXT if result.lift == "squat" else LOCK_TEXT
        counts = {v: sum(1 for r in reps if r.verdict == v) for v in texts}
        parts = [f"{texts[v]} {c}" for v, c in counts.items() if c]
        summary = f"Powtórzeń: {len(reps)}" + (f" ({', '.join(parts)})." if parts else ".")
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
        result.bar_path,
    )


# ---------------------------------------------------------------- zapisane wyniki (09.12.2026)


def _signed(value: float) -> str:
    return ("+" if value > 0 else "−" if value < 0 else "") + num(abs(value))


def _values(reps: Sequence[Mapping], key: str) -> list[float]:
    return [float(r[key]) for r in reps if r.get(key) is not None]


def _lock(rep: Mapping) -> float | None:
    angles = [float(rep[k]) for k in ("hip_deg", "knee_deg") if rep.get(k) is not None]
    return min(angles) if angles else None


def result_headline(lift: str, reps: Sequence[Mapping]) -> tuple[float | None, str]:
    """Główna liczba zapisanej analizy (do porównań w czasie) i zdanie o niej.

    Przysiad: średnia głębokość w % długości uda (+ = biodro pod kolanem); ława: średnia
    pauza w s; martwy: najsłabsze zablokowanie w stopniach (niższy kąt w biodrze lub kolanie).
    """
    if lift == "squat":
        depths = [d * 100 for d in _values(reps, "depth")]
        if not depths:
            return None, "bez pomiaru głębokości"
        return mean(depths), (
            f"głębokość średnio {_signed(mean(depths))}% uda, najpłycej {_signed(min(depths))}%"
        )
    if lift == "bench":
        pauses = _values(reps, "pause_s")
        if not pauses:
            return None, "bez pomiaru pauzy"
        return mean(pauses), (
            f"pauza średnio {_seconds(mean(pauses))}, najkrótsza {_seconds(min(pauses))}"
        )
    locks = [v for v in (_lock(r) for r in reps) if v is not None]
    starts = [h * 100 for h in _values(reps, "hip_start")]
    parts = []
    if locks:
        parts.append(f"zablokowanie najsłabiej {num(min(locks))}°")
    if starts:
        parts.append(f"start biodra średnio {num(mean(starts))}%")
    return (min(locks) if locks else None), ", ".join(parts) or "bez pomiaru sylwetki"


def result_change(lift: str, value: float | None, previous: float | None, when: str) -> str | None:
    """Zmiana głównej liczby względem poprzedniej analizy tego boju („głębiej o 3 pp …”)."""
    if value is None or previous is None:
        return None
    diff = value - previous
    if lift == "squat":
        if abs(diff) < 0.5:
            return f"głębokość jak {when}"
        word = "głębiej" if diff > 0 else "płycej"
        return f"{word} o {num(abs(diff))} pp niż {when}"
    if lift == "bench":
        if abs(diff) < 0.05:
            return f"pauza jak {when}"
        word = "dłuższa" if diff > 0 else "krótsza"
        return f"pauza {word} o {_seconds(abs(diff))} niż {when}"
    if abs(diff) < 1:
        return f"zablokowanie jak {when}"
    word = "pełniejsze" if diff > 0 else "słabsze"
    return f"zablokowanie {word} o {num(abs(diff))}° niż {when}"


def weakest_rep(lift: str, reps: Sequence[Mapping]) -> int | None:
    """Numer powtórzenia do miniatury w historii: najpłytsze, najkrótsza pauza, najsłabsze
    zablokowanie (to, na które warto spojrzeć)."""

    def key(rep: Mapping) -> float | None:
        if lift == "squat":
            return rep.get("depth")
        if lift == "bench":
            return rep.get("pause_s")
        return _lock(rep)

    scored = [(key(r), r["n"]) for r in reps if key(r) is not None]
    if scored:
        return min(scored)[1]
    return reps[0]["n"] if reps else None
