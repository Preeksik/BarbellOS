"""Wybór dostawcy i poziomu modelu dla zadania, z przejściem na zapasowego przy limicie."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel

from app.ai.provider import (
    AiProvider,
    AiResult,
    InvalidResponse,
    Overloaded,
    ProviderUnavailable,
    RateLimited,
    Tier,
)


class Task(StrEnum):
    LABEL_TO_FOOD = "label_to_food"
    SUPPLEMENT_LABEL = "supplement_label"
    TEXT_TO_ITEMS = "text_to_items"
    MEAL_PHOTO = "meal_photo"
    DAY_SUMMARY = "day_summary"
    WEEK_REVIEW = "week_review"
    FOOD_QUERY = "food_query"  # nazwa produktu -> zapytanie do tabeli USDA
    GENERIC_NAMES = "generic_names"  # opisy rekordów USDA -> polskie nazwy w wyszukiwarce
    PLAN_BUILD = "plan_build"  # szkic tygodnia planu treningowego z kwestionariusza
    PLAN_REVIEW = "plan_review"  # komentarz do planu ułożonego samodzielnie


# Kolejność prób: (dostawca, poziom). Dostawca bez klucza jest pomijany, więc dopóki
# nie ma klucza Claude, wszystko idzie na Gemini. Drugi model Gemini jest zapasem: każdy
# model ma osobny limit i osobne obciążenie (HTTP 503 „high demand" dotyczy jednego modelu).
ROUTES: dict[Task, tuple[tuple[str, Tier], ...]] = {
    Task.LABEL_TO_FOOD: (("gemini", Tier.CHEAP), ("gemini", Tier.MID), ("claude", Tier.CHEAP)),
    Task.SUPPLEMENT_LABEL: (("gemini", Tier.CHEAP), ("gemini", Tier.MID), ("claude", Tier.CHEAP)),
    Task.TEXT_TO_ITEMS: (("gemini", Tier.CHEAP), ("gemini", Tier.MID), ("claude", Tier.CHEAP)),
    Task.MEAL_PHOTO: (("gemini", Tier.MID), ("gemini", Tier.CHEAP), ("claude", Tier.MID)),
    # Coach: Flash-Lite przed Flashem. Komentuje gotowe fakty, odpowiada w ok. 2 s, a Flash
    # 29.11.2026 cztery razy z rzędu przekroczył 60 s.
    Task.DAY_SUMMARY: (("claude", Tier.MID), ("gemini", Tier.CHEAP), ("gemini", Tier.MID)),
    Task.WEEK_REVIEW: (("claude", Tier.STRONG), ("gemini", Tier.CHEAP), ("gemini", Tier.MID)),
    Task.FOOD_QUERY: (("gemini", Tier.CHEAP), ("gemini", Tier.MID), ("claude", Tier.CHEAP)),
    Task.GENERIC_NAMES: (("gemini", Tier.CHEAP), ("gemini", Tier.MID), ("claude", Tier.CHEAP)),
    # Plan z AI: jak Coach, szybki model przed Flashem (szkic tygodnia, nie cały blok).
    Task.PLAN_BUILD: (("claude", Tier.MID), ("gemini", Tier.CHEAP), ("gemini", Tier.MID)),
    # Ocena własnego planu: liczby i ostrzeżenia liczy kod, model tylko komentuje.
    Task.PLAN_REVIEW: (("claude", Tier.MID), ("gemini", Tier.CHEAP), ("gemini", Tier.MID)),
}

# Odpowiedź niezgodna ze schematem: jedno ponowienie, potem błąd (dokumentacja 7).
ATTEMPTS_ON_INVALID = 2
# Przeciążenie dostawcy (HTTP 503 „high demand") zwykle mija po chwili: jedno ponowienie.
OVERLOAD_RETRY_DELAY_S = 3.0


class FailureKind(StrEnum):
    NOT_CONFIGURED = "not_configured"  # brak klucza: żadnego wywołania nie było
    RATE_LIMITED = "rate_limited"
    INVALID = "invalid"
    ERROR = "error"


@dataclass(frozen=True)
class Failure:
    provider: str
    kind: FailureKind
    detail: str


class AllProvidersFailed(Exception):
    def __init__(self, task: Task, failures: list[Failure]) -> None:
        self.task, self.failures = task, failures
        super().__init__(f"{task}: " + "; ".join(f"{f.provider}: {f.detail}" for f in failures))

    @property
    def kind(self) -> FailureKind:
        """Najważniejsza przyczyna: to ją widzi użytkownik."""
        kinds = {f.kind for f in self.failures}
        for kind in (FailureKind.RATE_LIMITED, FailureKind.INVALID, FailureKind.ERROR):
            if kind in kinds:
                return kind
        return FailureKind.NOT_CONFIGURED

    @property
    def called(self) -> list[Failure]:
        """Nieudane próby, w których model został naprawdę wywołany."""
        return [f for f in self.failures if f.kind != FailureKind.NOT_CONFIGURED]


class AiRouter:
    def __init__(
        self,
        providers: dict[str, AiProvider],
        # Przerwa przed ponowieniem nie blokuje serwera; w testach bez czekania.
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.providers, self.sleep = providers, sleep

    async def run(
        self,
        task: Task,
        prompt: str,
        schema: type[BaseModel],
        images: list[bytes] | None = None,
    ) -> AiResult:
        failures: list[Failure] = []
        for name, tier in ROUTES[task]:
            provider = self.providers.get(name)
            if provider is None or not provider.supports(tier):
                failures.append(Failure(name, FailureKind.NOT_CONFIGURED, "niedostępny"))
                continue
            try:
                return await self._call(provider, tier, prompt, schema, images)
            except RateLimited:
                failures.append(Failure(name, FailureKind.RATE_LIMITED, "limit"))
            except InvalidResponse as exc:
                failures.append(Failure(name, FailureKind.INVALID, f"zła odpowiedź ({exc})"))
            except ProviderUnavailable as exc:
                failures.append(Failure(name, FailureKind.ERROR, str(exc)))
        raise AllProvidersFailed(task, failures)

    async def _call(
        self,
        provider: AiProvider,
        tier: Tier,
        prompt: str,
        schema: type[BaseModel],
        images: list[bytes] | None,
    ) -> AiResult:
        try:
            return await self._call_with_schema_retry(provider, tier, prompt, schema, images)
        except Overloaded:
            await self.sleep(OVERLOAD_RETRY_DELAY_S)
            return await self._call_with_schema_retry(provider, tier, prompt, schema, images)

    @staticmethod
    async def _call_with_schema_retry(
        provider: AiProvider,
        tier: Tier,
        prompt: str,
        schema: type[BaseModel],
        images: list[bytes] | None,
    ) -> AiResult:
        for _ in range(ATTEMPTS_ON_INVALID - 1):
            try:
                return await provider.generate(tier, prompt, schema, images)
            except InvalidResponse:
                continue
        return await provider.generate(tier, prompt, schema, images)
