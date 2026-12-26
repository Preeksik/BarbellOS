"""Konta i zaproszenia (etap 8, krok 1): czysta walidacja bez bazy i sieci."""

import datetime as dt
import re
import secrets
from collections.abc import Callable, Sequence

TIERS = ("free", "pro")
PASSWORD_MIN = 10
PASSWORD_MAX = 128
EMAIL_MAX = 254
NAME_MAX = 60
# Bez znaków, które łatwo pomylić przy przepisywaniu z ekranu: 0/O, 1/I/L.
INVITE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
INVITE_GROUPS, INVITE_GROUP_LEN = 3, 4

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s.]{2,}$")


def normalize_email(email: str) -> str:
    """E-mail zapisujemy zawsze małymi literami i bez spacji na brzegach."""
    return email.strip().lower()


def email_error(email: str) -> str | None:
    """Komunikat dla użytkownika albo None, gdy adres (już znormalizowany) jest poprawny."""
    if not email or len(email) > EMAIL_MAX or not _EMAIL.match(email):
        return "Podaj poprawny adres e-mail."
    return None


def normalize_name(name: str | None) -> str | None:
    """Imię i nazwisko z pojedynczymi spacjami; puste pole to brak (None), nie pusty tekst."""
    return " ".join((name or "").split()) or None


def name_error(name: str | None) -> str | None:
    if name is not None and len(name) > NAME_MAX:
        return f"Imię i nazwisko może mieć najwyżej {NAME_MAX} znaków."
    return None


def password_error(password: str) -> str | None:
    if len(password) < PASSWORD_MIN:
        return f"Hasło musi mieć co najmniej {PASSWORD_MIN} znaków."
    if not password.strip():
        return "Hasło nie może składać się z samych spacji."
    if len(password) > PASSWORD_MAX:
        return f"Hasło może mieć najwyżej {PASSWORD_MAX} znaków."
    return None


def new_invite_code(choice: Callable[[Sequence[str]], str] = secrets.choice) -> str:
    """Kod w postaci XXXX-XXXX-XXXX (ok. 59 bitów losowości z `secrets`)."""
    return "-".join(
        "".join(choice(INVITE_ALPHABET) for _ in range(INVITE_GROUP_LEN))
        for _ in range(INVITE_GROUPS)
    )


def normalize_invite_code(code: str) -> str:
    """Kod wpisany małymi literami, ze spacjami albo bez myślników daje ten sam zapis."""
    bare = re.sub(r"[\s-]", "", code).upper()
    if len(bare) != INVITE_GROUPS * INVITE_GROUP_LEN:
        return bare
    step = INVITE_GROUP_LEN
    return "-".join(bare[i : i + step] for i in range(0, len(bare), step))


def invite_error(
    used_at: dt.datetime | None, expires_at: dt.datetime | None, now: dt.datetime
) -> str | None:
    """Czy istniejący kod można jeszcze wykorzystać (komunikat albo None)."""
    if used_at is not None:
        return "Ten kod zaproszenia został już wykorzystany."
    if expires_at is not None and expires_at <= now:
        return "Ten kod zaproszenia wygasł. Poproś o nowy."
    return None


def invite_expiry(now: dt.datetime, days: int | None) -> dt.datetime | None:
    """Data wygaśnięcia nowego kodu; None = bez terminu."""
    return None if days is None else now + dt.timedelta(days=days)
