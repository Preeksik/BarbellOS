"""Konto właściciela (etap 8, krok 1): płynne przejście z jednego hasła na konta.

Dotychczasowy właściciel staje się kontem #1 (`pro`, admin) z e-mailem z OWNER_EMAIL
i hasłem z APP_PASSWORD_HASH. Hasło zmienione potem w aplikacji ma pierwszeństwo:
zmienna środowiskowa nigdy go nie nadpisuje.
"""

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import DEFAULT_OWNER_EMAIL, Settings
from app.core import accounts as rules
from app.db.models import AppUser

OWNER_ID = 1


def ensure_owner_user(db: Session, settings: Settings) -> AppUser:
    """Zwraca konto #1, zakładając je przy pustej tabeli. Bezpieczne do wielokrotnego wołania."""
    owner = db.get(AppUser, OWNER_ID)
    if owner is None:
        owner = _create_owner(db, settings)
    changed = False
    email = rules.normalize_email(settings.owner_email)
    if email != DEFAULT_OWNER_EMAIL and owner.email == DEFAULT_OWNER_EMAIL:
        # Właściciel wpisał swój e-mail w .env po wdrożeniu: konto #1 go przejmuje,
        # chyba że ten adres ma już inne konto.
        taken = db.scalar(select(AppUser.id).where(AppUser.email == email))
        if taken is None:
            owner.email, changed = email, True
    if not owner.password_hash and settings.app_password_hash:
        owner.password_hash, changed = settings.app_password_hash, True
    if changed:
        db.commit()
    return owner


def _create_owner(db: Session, settings: Settings) -> AppUser:
    owner = AppUser(
        id=OWNER_ID,
        email=rules.normalize_email(settings.owner_email),
        password_hash=settings.app_password_hash,  # lokalnie bez hasła puste (auth_disabled)
        tier="pro",
        is_admin=True,
    )
    db.add(owner)
    try:
        db.flush()
        if db.get_bind().dialect.name == "postgresql":
            # Jawne id nie przesuwa licznika Postgresa: bez tego pierwsza rejestracja
            # dostałaby id 1 i błąd klucza.
            db.execute(
                text(
                    "SELECT setval(pg_get_serial_sequence('app_user', 'id'), "
                    "(SELECT max(id) FROM app_user))"
                )
            )
        db.commit()
    except IntegrityError:
        # Dwa pierwsze żądania naraz: konto założyło to drugie.
        db.rollback()
        existing = db.get(AppUser, OWNER_ID)
        if existing is None:
            raise
        return existing
    return owner
