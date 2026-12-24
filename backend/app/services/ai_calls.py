"""Wywołanie modelu z zapisem w liczniku kosztów (dokumentacja 7.2), bez trzymania wątku.

Model odpowiada sekundami (do minuty, z ponowieniem przy przeciążeniu dłużej). Synchroniczne
wywołanie trzymało przez ten czas wątek z puli serwera (ok. 40 wątków na wszystkie żądania),
więc kilkadziesiąt równoległych wywołań blokowało też zwykłe zapytania o dziennik
(13.12.2026). Teraz czekanie na model nie zajmuje wątku, a krótkie zapisy do bazy idą przez
pulę wątków, bo sesja SQLAlchemy jest synchroniczna.

Endpoint z modelem kończy transakcję przed wywołaniem (`release`), żeby w czasie czekania
nie trzymać połączenia z puli bazy.

Tu jest też jedyna bramka limitów według planu konta (`ai_slot`, etap 8, krok 4): każde
wywołanie modelu przechodzi przez nią, zanim cokolwiek wyjdzie do dostawcy.
"""

from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from zoneinfo import ZoneInfo

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.provider import AiResult
from app.ai.router import AiRouter, AllProvidersFailed, Task
from app.config import get_settings
from app.core import ai_limits as limits
from app.db import repo
from app.db.models import utcnow

BUSY_MESSAGE = (
    "Poprzednie wywołanie AI jeszcze trwa i może wykorzystać ostatnie miejsce w limicie. "
    "Poczekaj na wynik i spróbuj ponownie."
)

# Wywołania w toku: (konto, grupa) -> liczba. Udane wywołanie trafia do bazy dopiero po
# odpowiedzi modelu, więc bez tego kilka żądań naraz przeszłoby na ostatnim wolnym miejscu.
# Pamięć procesu wystarcza: serwer to jedna instancja (jak `LoginLimiter`).
_in_flight: Counter[tuple[int, str]] = Counter()


class AiLimitExceeded(Exception):
    """Limit planu konta: model nie został wywołany i nic nie trafiło do licznika.

    W endpointach zamienia się na odpowiedź HTTP w `app/main.py`; zadania pomocnicze
    (`micros_fill`, `generic_search`) obsługują go same, po cichu.
    """

    def __init__(self, bucket: str, tier: str, used: int, limit: int, message: str) -> None:
        super().__init__(message)
        self.bucket, self.tier, self.used, self.limit = bucket, tier, used, limit
        self.message = message

    @property
    def status_code(self) -> int:
        """403: funkcji nie ma w planie konta. 429: limit miesiąca jest wykorzystany."""
        return 403 if self.limit == 0 else 429


def log_failures(db: Session, user_id: int, task: Task, exc: AllProvidersFailed) -> None:
    for failure in exc.called:
        repo.log_ai_run(db, user_id, task, failure.provider, "", failure.kind)


def _month_usage(db: Session, user_id: int, bucket: str) -> tuple[str, int]:
    """Plan konta i udane wywołania grupy w tym miesiącu. Kończy transakcję: połączenie
    wraca do puli przed czekaniem na model."""
    start, end = limits.current_month(utcnow(), ZoneInfo(get_settings().default_timezone))
    tier = limits.normalize_tier(repo.user_tier(db, user_id))
    used = repo.count_ok_ai_runs(db, user_id, limits.tasks_of(bucket), start, end)
    release(db)
    return tier, used


@asynccontextmanager
async def ai_slot(db: Session, user_id: int, task: Task) -> AsyncIterator[None]:
    """Miejsce w limicie konta na czas wywołania modelu; brak miejsca: `AiLimitExceeded`."""
    bucket = limits.bucket_of(task)
    key = (user_id, bucket)
    others = _in_flight[key]
    _in_flight[key] += 1
    try:
        tier, used = await run_in_threadpool(_month_usage, db, user_id, bucket)
        status = limits.bucket_status(tier, bucket, used)
        if not status.allowed:
            message = limits.denial_message(tier, status)
            raise AiLimitExceeded(bucket, tier, used, status.limit, message)
        if used + others >= status.limit:
            raise AiLimitExceeded(bucket, tier, used, status.limit, BUSY_MESSAGE)
        yield
    finally:
        _in_flight[key] -= 1
        if _in_flight[key] <= 0:
            del _in_flight[key]


async def run_logged(
    db: Session,
    user_id: int,
    ai: AiRouter,
    task: Task,
    prompt: str,
    schema: type[BaseModel],
    images: list[bytes] | None = None,
) -> tuple[AiResult, int]:
    """Wynik modelu i numer wywołania zapisanego na konto `user_id`. Nieudane próby też
    trafiają do licznika, potem `AllProvidersFailed` idzie wyżej. Bez miejsca w limicie
    planu: `AiLimitExceeded`, bez wywołania i bez wpisu w liczniku."""
    async with ai_slot(db, user_id, task):
        try:
            result = await ai.run(task, prompt, schema, images=images)
        except AllProvidersFailed as exc:
            await run_in_threadpool(log_failures, db, user_id, task, exc)
            raise
        run = await run_in_threadpool(
            repo.log_ai_run,
            db,
            user_id,
            task,
            result.provider,
            result.model,
            "ok",
            result.input_tokens,
            result.output_tokens,
        )
    return result, run.id


def release(db: Session) -> None:
    """Kończy transakcję sesji, żeby oddać połączenie do puli przed długim czekaniem."""
    db.commit()
