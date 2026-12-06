"""Regeneracja z próbek Apple Zdrowie (etap 3, 06.12.2026): sen, HRV i tętno na noc.

Próbki przysyła skrót (dokumentacja 6.2), a ocenę dnia robi `readiness.py` (6.3).

- **Noc** to doba od 18:00 dnia poprzedniego do 18:00 danego dnia, w strefie użytkownika.
  Noc z 1 na 2 grudnia (i ewentualna drzemka 2 grudnia po południu) należy do 2 grudnia,
  czyli do poranka, w którym patrzysz na wynik.
- **Sen** to suma odcinków snu (bez „w łóżku” i przebudzeń). Kilka urządzeń zapisuje ten
  sam sen, więc noc bierze jedno źródło, to z najdłuższym snem (jak kroki w `health_daily`).
  Same odcinki „w łóżku” (iPhone bez opaski) nie są snem i nie dają wyniku.
- **HRV i tętno spoczynkowe** biorą jedno źródło, to z największą liczbą próbek. Urządzenia
  mierzą HRV różnie (np. średnia z nocy, pojedyncze pomiary), więc mieszanie źródeł psułoby
  własną średnią, do której porównuje wskaźnik.
"""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from statistics import mean
from zoneinfo import ZoneInfo

from app.core.readiness import MIN_BASELINE_DAYS, readiness
from app.core.text_pl import num

NIGHT_SHIFT = timedelta(hours=6)  # 18:00 + 6 h = północ: noc należy do następnego dnia
SLEEP_BASELINE_DAYS = 14
HRV_BASELINE_DAYS = 28

# Fazy snu ze Zdrowia. Skróty podają nazwę fazy po angielsku albo po polsku, a starsze
# wersje liczbę z HealthKit (0 w łóżku, 1 sen, 2 przebudzenie, 3–5 fazy snu).
_AWAKE = ("awake", "przebudz", "wybudz", "czuwa")
_IN_BED = ("in bed", "inbed", "łóżk", "lozk")
_ASLEEP = ("asleep", "sleep", "sen", "śpi", "core", "deep", "rem", "głęb", "gleb", "podstaw")
_STAGE_CODES = {0: "in_bed", 1: "asleep", 2: "awake", 3: "asleep", 4: "asleep", 5: "asleep"}


def night_of(at: datetime, zone: ZoneInfo) -> date:
    """Do której nocy (poranka) należy chwila `at`."""
    return (at.astimezone(zone) + NIGHT_SHIFT).date()


def sleep_stage(label: str | None, value: float | None) -> str | None:
    """`asleep`, `awake`, `in_bed` albo None, gdy faza jest nieznana."""
    if label:
        text = label.strip().lower()
        for stage, words in (("awake", _AWAKE), ("in_bed", _IN_BED), ("asleep", _ASLEEP)):
            if any(word in text for word in words):
                return stage
        return None
    if value is not None and value == int(value):
        return _STAGE_CODES.get(int(value))
    return None


def _merged_minutes(spans: list[tuple[datetime, datetime]]) -> float:
    """Długość sumy odcinków; nakładające się liczą się raz."""
    total = 0.0
    current_start = current_end = None
    for start, end in sorted(spans):
        if current_end is None or start > current_end:
            if current_end is not None:
                total += (current_end - current_start).total_seconds()
            current_start, current_end = start, end
        else:
            current_end = max(current_end, end)
    if current_end is not None:
        total += (current_end - current_start).total_seconds()
    return total / 60


SleepSample = tuple[datetime, datetime | None, str, str | None, float | None]


def nightly_sleep(samples: Iterable[SleepSample], zone: ZoneInfo) -> dict[date, int]:
    """Minuty snu na noc z próbek (początek, koniec, źródło, faza, wartość)."""
    spans: dict[date, dict[str, list[tuple[datetime, datetime]]]] = {}
    for starts_at, ends_at, source, label, value in samples:
        if ends_at is None or ends_at <= starts_at or sleep_stage(label, value) != "asleep":
            continue
        spans.setdefault(night_of(starts_at, zone), {}).setdefault(source, []).append(
            (starts_at, ends_at)
        )
    out = {}
    for night, by_source in spans.items():
        minutes = max(_merged_minutes(parts) for parts in by_source.values())
        if minutes >= 1:
            out[night] = round(minutes)
    return dict(sorted(out.items()))


def _main_source(samples: list[tuple[datetime, str, float]]) -> str | None:
    counts = Counter(source for _, source, _ in samples)
    return max(sorted(counts), key=counts.__getitem__) if counts else None


def nightly_mean(
    samples: Iterable[tuple[datetime, str, float]], zone: ZoneInfo, by_night: bool = True
) -> dict[date, float]:
    """Średnia na noc (HRV) albo na dzień kalendarzowy (tętno), z głównego źródła."""
    rows = [row for row in samples if row[2] is not None and row[2] > 0]
    main = _main_source(rows)
    groups: dict[date, list[float]] = {}
    for at, source, value in rows:
        if source != main:
            continue
        key = night_of(at, zone) if by_night else at.astimezone(zone).date()
        groups.setdefault(key, []).append(value)
    return {key: mean(values) for key, values in sorted(groups.items())}


# ---------------------------------------------------------------- ocena dnia


@dataclass(frozen=True)
class Signal:
    key: str  # sleep | hrv | resting_hr
    name: str
    today: str | None  # None: brak pomiaru z tej nocy
    usual: str | None  # None: jeszcze za mało nocy na średnią
    flagged: bool


@dataclass(frozen=True)
class Recovery:
    state: str  # collecting | no_data | green | yellow | red
    headline: str
    signals: list[Signal]
    collected: int  # najwięcej nocy z pomiarem w oknie średniej
    needed: int = MIN_BASELINE_DAYS


def duration_text(minutes: float) -> str:
    """„7 h 05 min”."""
    total = round(minutes)
    return f"{total // 60} h {total % 60:02d} min"


def _history(values: Mapping[date, float], today: date, days: int) -> list[float]:
    start = today - timedelta(days=days)
    return [v for day, v in values.items() if start <= day < today]


HEADLINES = {
    "no_data": "Brak pomiarów z ostatniej nocy. Uruchom skrót po synchronizacji opaski.",
    "green": "W normie: pomiary z nocy nie odbiegają od Twoich średnich.",
    "yellow": "Jeden pomiar odbiega od Twojej normy. Trenuj według planu i pilnuj RPE.",
    "red": "Kilka pomiarów odbiega od normy naraz. Rozważ lżejszy trening: RPE z dolnej granicy planu.",  # noqa: E501
}


def recovery(
    sleep: Mapping[date, float],
    hrv: Mapping[date, float],
    resting_hr: Mapping[date, float],
    today: date,
) -> Recovery:
    """Stan regeneracji na rano `today`; historia to poprzednie noce (bez dzisiejszej)."""
    histories = {
        "sleep": _history(sleep, today, SLEEP_BASELINE_DAYS),
        "hrv": _history(hrv, today, HRV_BASELINE_DAYS),
        "resting_hr": _history(resting_hr, today, HRV_BASELINE_DAYS),
    }
    now = {"sleep": sleep.get(today), "hrv": hrv.get(today), "resting_hr": resting_hr.get(today)}
    result = readiness(
        now["sleep"],
        now["hrv"],
        now["resting_hr"],
        histories["sleep"],
        histories["hrv"],
        histories["resting_hr"],
    )
    flags = {"sleep_short": "sleep", "hrv_low": "hrv", "resting_hr_high": "resting_hr"}
    flagged = {flags[f] for f in result.factors}

    def usual(key: str) -> float | None:
        history = histories[key]
        return mean(history) if len(history) >= MIN_BASELINE_DAYS else None

    formats = {
        "sleep": ("Sen", duration_text),
        "hrv": ("HRV", lambda v: f"{num(v)} ms"),
        "resting_hr": ("Tętno spoczynkowe", lambda v: f"{num(v)}/min"),
    }
    signals = []
    for key, (name, fmt) in formats.items():
        if now[key] is None and not histories[key]:
            continue  # tego pomiaru jeszcze nie ma wcale
        base = usual(key)
        signals.append(
            Signal(
                key=key,
                name=name,
                today=fmt(now[key]) if now[key] is not None else None,
                usual=fmt(base) if base is not None else None,
                flagged=key in flagged,
            )
        )

    collected = max(len(h) for h in histories.values())
    state = result.state
    if (
        state == "collecting"
        and all(v is None for v in now.values())
        and collected >= MIN_BASELINE_DAYS
    ):
        state = "no_data"
    if state == "collecting":
        headline = (
            f"Zbieram dane: wskaźnik ruszy po {MIN_BASELINE_DAYS} nocach z pomiarami "
            f"(jest {collected})."
            if collected or any(v is not None for v in now.values())
            else "Wskaźnik ruszy, gdy dotrą dane z opaski: sen, HRV i tętno spoczynkowe."
        )
    else:
        headline = HEADLINES[state]
    return Recovery(state, headline, signals, collected)
