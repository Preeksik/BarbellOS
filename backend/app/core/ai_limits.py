"""Miesięczne limity wywołań AI według planu konta (etap 8, krok 4).

Limit liczy się w grupach zadań, w miesiącu kalendarzowym w strefie użytkownika, i tylko
z udanych wywołań: awaria modelu niczego nie zabiera. Zużycie podaje baza, a wywołanie
zatrzymuje `services/ai_calls.py`, zanim dotrze do modelu.
"""

import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass
from zoneinfo import ZoneInfo

FREE, PRO = "free", "pro"
TIER_LABELS = {FREE: "Free", PRO: "Pro"}

DIET, COACH, PLAN, HELPER = "diet", "coach", "plan", "helper"
BUCKET_LABELS = {
    DIET: "Posiłki i etykiety",
    COACH: "Coach",
    PLAN: "Plan treningowy AI",
    HELPER: "Tłumaczenia nazw",
}
# Pomocnicze tłumaczenia nie mają licznika w Profilu: użytkownik ich nie wywołuje.
VISIBLE_BUCKETS = (DIET, COACH, PLAN)

# Zadanie (`ai.router.Task`) -> grupa. Tekst zamiast enuma: `core/` nie zna warstwy AI,
# a to, że każde zadanie ma grupę, pilnuje test.
BUCKET_OF_TASK: dict[str, str] = {
    "meal_photo": DIET,
    "text_to_items": DIET,
    "label_to_food": DIET,
    "supplement_label": DIET,
    "day_summary": COACH,
    "week_review": COACH,
    "plan_build": PLAN,
    "plan_review": PLAN,
    # Osobna grupa: automat witamin i wyszukiwarka nie zjadają limitu posiłków.
    "food_query": HELPER,
    "generic_names": HELPER,
}

LIMITS: dict[str, dict[str, int]] = {
    FREE: {DIET: 10, COACH: 2, PLAN: 0, HELPER: 60},
    PRO: {DIET: 300, COACH: 100, PLAN: 30, HELPER: 500},
}


@dataclass(frozen=True)
class BucketStatus:
    key: str
    label: str
    used: int
    limit: int

    @property
    def remaining(self) -> int:
        return max(0, self.limit - self.used)

    @property
    def allowed(self) -> bool:
        return self.used < self.limit


def normalize_tier(tier: str | None) -> str:
    """Nieznany plan dostaje limity `free`: literówka w bazie nie otwiera płatnych wywołań."""
    return tier if tier in LIMITS else FREE


def bucket_of(task: str) -> str:
    """Grupa zadania. Nowe zadanie bez grupy to błąd w kodzie, nie wywołanie bez limitu."""
    return BUCKET_OF_TASK[task]


def tasks_of(bucket: str) -> list[str]:
    return [task for task, b in BUCKET_OF_TASK.items() if b == bucket]


def bucket_status(tier: str | None, bucket: str, used: int) -> BucketStatus:
    limit = LIMITS[normalize_tier(tier)][bucket]
    return BucketStatus(key=bucket, label=BUCKET_LABELS[bucket], used=used, limit=limit)


def visible_limits(tier: str | None, ok_tasks: Iterable[str]) -> list[BucketStatus]:
    """Stan grup pokazywanych w Profilu. `ok_tasks`: zadanie każdego udanego wywołania."""
    used = dict.fromkeys(BUCKET_LABELS, 0)
    for task in ok_tasks:
        if task in BUCKET_OF_TASK:  # zadanie wycofane z aplikacji zostaje w historii
            used[BUCKET_OF_TASK[task]] += 1
    return [bucket_status(tier, bucket, used[bucket]) for bucket in VISIBLE_BUCKETS]


def denial_message(tier: str | None, status: BucketStatus) -> str:
    """Komunikat odmowy dla użytkownika."""
    if status.limit == 0:
        if status.key == PLAN:
            return "Kreator i ocena planu przez AI są dostępne w planie Pro."
        return f"{status.label}: funkcja dostępna w planie Pro."
    return (
        f"Wykorzystałeś miesięczny limit w grupie {status.label} "
        f"({status.used}/{status.limit}) w planie {TIER_LABELS[normalize_tier(tier)]}. "
        "Nowy limit od 1. dnia kolejnego miesiąca."
    )


def month_bounds(year: int, month: int, zone: ZoneInfo) -> tuple[dt.datetime, dt.datetime]:
    """Początek miesiąca i początek następnego, w strefie użytkownika."""
    start = dt.datetime(year, month, 1, tzinfo=zone)
    return start, dt.datetime(year + month // 12, month % 12 + 1, 1, tzinfo=zone)


def current_month(now: dt.datetime, zone: ZoneInfo) -> tuple[dt.datetime, dt.datetime]:
    local = now.astimezone(zone)
    return month_bounds(local.year, local.month, zone)
