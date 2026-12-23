"""Wywołanie modelu z zapisem w liczniku kosztów (dokumentacja 7.2), bez trzymania wątku.

Model odpowiada sekundami (do minuty, z ponowieniem przy przeciążeniu dłużej). Synchroniczne
wywołanie trzymało przez ten czas wątek z puli serwera (ok. 40 wątków na wszystkie żądania),
więc kilkadziesiąt równoległych wywołań blokowało też zwykłe zapytania o dziennik
(13.12.2026). Teraz czekanie na model nie zajmuje wątku, a krótkie zapisy do bazy idą przez
pulę wątków, bo sesja SQLAlchemy jest synchroniczna.

Endpoint z modelem kończy transakcję przed wywołaniem (`release`), żeby w czasie czekania
nie trzymać połączenia z puli bazy.
"""

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.provider import AiResult
from app.ai.router import AiRouter, AllProvidersFailed, Task
from app.db import repo


def log_failures(db: Session, user_id: int, task: Task, exc: AllProvidersFailed) -> None:
    for failure in exc.called:
        repo.log_ai_run(db, user_id, task, failure.provider, "", failure.kind)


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
    trafiają do licznika, potem `AllProvidersFailed` idzie wyżej."""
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
