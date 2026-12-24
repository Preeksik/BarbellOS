"""Wspólne zależności endpointów."""

from collections.abc import Callable
from functools import lru_cache

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.accounts import ensure_owner_user
from app.ai.claude import ClaudeProvider
from app.ai.gemini import GeminiProvider
from app.ai.provider import Tier
from app.ai.router import AiRouter
from app.config import Settings, get_settings
from app.db.models import AppUser
from app.db.session import get_db
from app.fdc.client import FdcClient
from app.off.client import FoodDraft, fetch_product, search_products
from app.security import ingest_token_hash, token_matches


def session_user_id(request: Request, db: Session, settings: Settings) -> int | None:
    """Id konta z ciasteczka sesji.

    Ciasteczko sprzed kont (etap 8) ma tylko `user = True`: należało do właściciela, więc
    oznacza konto #1 i od razu dostaje `user_id`. iPhone właściciela nie musi logować się
    ponownie po wdrożeniu.
    """
    user_id = request.session.get("user_id")
    if user_id is None and request.session.get("user") is True:
        user_id = ensure_owner_user(db, settings).id
        request.session.pop("user", None)
        request.session["user_id"] = user_id
    # `isinstance(True, int)` to w Pythonie prawda, a `True == 1` wskazałoby konto właściciela.
    return user_id if isinstance(user_id, int) and not isinstance(user_id, bool) else None


def require_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AppUser:
    """Zalogowane konto. Lokalnie bez ustawionego hasła: konto właściciela bez logowania."""
    if settings.auth_disabled:
        return ensure_owner_user(db, settings)
    user_id = session_user_id(request, db, settings)
    user = db.get(AppUser, user_id) if user_id is not None else None
    if user is None or user.disabled_at is not None:
        request.session.clear()
        raise HTTPException(401, "Wymagane logowanie.")
    return user


def current_user_id(user: AppUser = Depends(require_user)) -> int:
    """Id zalogowanego konta: jedyne źródło `user_id` w zapytaniach (etap 8, krok 2).

    Nigdy nie bierz go z adresu ani z treści żądania: telefon mógłby podać cudze konto.
    """
    return user.id


def require_admin(user: AppUser = Depends(require_user)) -> AppUser:
    if not user.is_admin:
        raise HTTPException(403, "Tylko administrator może to zrobić.")
    return user


def require_ingest_token(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> int:
    """Id konta, na które trafiają próbki: `Authorization: Bearer <token>`.

    Token konta (Profil → „Apple Zdrowie”) wskazuje konto, które go utworzyło. Wspólny
    `INGEST_TOKEN` z serwera dalej oznacza konto #1, więc automatyzacja właściciela sprzed
    etapu 8 działa bez zmian. O koncie nigdy nie decyduje ciasteczko sesji.
    """
    denied = HTTPException(401, "Nieprawidłowy token.")
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        raise denied
    digest = ingest_token_hash(token)
    user = db.scalar(select(AppUser).where(AppUser.ingest_token_hash == digest))
    if user is None or not token_matches(digest, user.ingest_token_hash or ""):
        if not token_matches(token, settings.ingest_token):
            raise denied
        user = ensure_owner_user(db, settings)
    if user.disabled_at is not None:
        raise denied
    return user.id


OffFetcher = Callable[[str], FoodDraft | None]


def get_off_fetcher(settings: Settings = Depends(get_settings)) -> OffFetcher:
    return lambda barcode: fetch_product(barcode, settings.off_base_url, settings.off_user_agent)


# Zapytanie i zapisy marek do filtra (pusta krotka = bez filtra marki).
OffSearcher = Callable[[str, tuple[str, ...]], dict]


@lru_cache
def _fdc_client(api_key: str, base_url: str) -> FdcClient:
    # Jeden klient na proces: jego pamięć wyników oszczędza limit zapytań USDA.
    return FdcClient(api_key, base_url)


def get_fdc_client(settings: Settings = Depends(get_settings)) -> FdcClient:
    """Pusty FDC_API_KEY w .env oznacza klucz demonstracyjny (ok. 10 zapytań na godzinę)."""
    return _fdc_client(settings.fdc_api_key or "DEMO_KEY", settings.fdc_base_url)


def get_off_searcher(settings: Settings = Depends(get_settings)) -> OffSearcher:
    # 50 zamiast 20: serwer układa wyniki po swojemu (`core.search.order_hits`), a liczba
    # zapytań do bazy (limit na minutę) się nie zmienia.
    return lambda query, brands=(): search_products(
        query,
        settings.off_search_url,
        settings.off_user_agent,
        page_size=50,
        country=settings.off_search_country or None,
        brands=brands,
    )


def get_ai_router(settings: Settings = Depends(get_settings)) -> AiRouter:
    """Dostawcy modeli z konfiguracji. Dostawca bez klucza jest przez router pomijany."""
    return AiRouter(
        {
            "gemini": GeminiProvider(
                settings.gemini_api_key,
                {Tier.CHEAP: settings.gemini_model_cheap, Tier.MID: settings.gemini_model_mid},
                settings.gemini_base_url,
            ),
            "claude": ClaudeProvider(
                settings.anthropic_api_key,
                {
                    Tier.CHEAP: settings.claude_model_cheap,
                    Tier.MID: settings.claude_model_mid,
                    Tier.STRONG: settings.claude_model_strong,
                },
            ),
        }
    )
