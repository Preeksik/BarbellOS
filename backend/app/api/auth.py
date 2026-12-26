"""Konta (etap 8, krok 1): e-mail i hasło -> ciasteczko sesji (HttpOnly, w prod Secure),
rejestracja z kodem zaproszenia, zmiana hasła i zaproszenia dla administratora."""

import datetime as dt
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.accounts import ensure_owner_user
from app.api.deps import require_admin, require_user, session_user_id
from app.config import Settings, get_settings
from app.core import accounts as rules
from app.db.models import AppUser, InviteCode, utcnow
from app.db.session import get_db
from app.security import (
    LoginLimiter,
    hash_password,
    ingest_token_hash,
    new_ingest_token,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
limiter = LoginLimiter()

BAD_LOGIN = "Nieprawidłowy e-mail lub hasło."
TOO_MANY = "Za dużo prób. Spróbuj za kilkanaście minut."
BAD_INVITE = "Nieprawidłowy kod zaproszenia."
INVITE_TRIES = 20  # kolejny kod z tej samej puli adresów wylosowałby się bez końca


@lru_cache
def _dummy_hash() -> str:
    """Hash do porównania, gdy konta nie ma: odpowiedź trwa tyle samo co przy złym haśle."""
    return hash_password("brak-takiego-konta")


class UserOut(BaseModel):
    id: int
    email: str
    name: str | None  # imię i nazwisko; None: menu pokazuje e-mail
    tier: str
    is_admin: bool
    has_ingest_token: bool  # czy konto ma token Skrótów; samego tokenu nie da się odczytać


class SessionOut(BaseModel):
    authenticated: bool
    auth_required: bool
    user: UserOut | None = None  # etap 8; starszy klient czyta tylko dwa pierwsze pola


class LoginIn(BaseModel):
    # Bez e-maila: konto #1 (zgodność ze starym klientem; nowy ekran zawsze wysyła e-mail).
    email: str | None = None
    password: str = Field(max_length=rules.PASSWORD_MAX)


class RegisterIn(BaseModel):
    invite_code: str = Field(max_length=64)
    email: str = Field(max_length=rules.EMAIL_MAX + 20)
    password: str = Field(max_length=rules.PASSWORD_MAX + 1)


class PasswordIn(BaseModel):
    current_password: str = Field(max_length=rules.PASSWORD_MAX)
    new_password: str = Field(max_length=rules.PASSWORD_MAX + 1)


class NameIn(BaseModel):
    name: str | None = Field(max_length=200)  # puste pole albo None usuwa


class IngestTokenOut(BaseModel):
    token: str


class InviteIn(BaseModel):
    tier: Literal["free", "pro"] = "free"
    note: str | None = Field(default=None, max_length=120)
    expires_days: int | None = Field(default=14, ge=1, le=365)


class InviteOut(BaseModel):
    code: str
    tier: str
    note: str | None
    created_at: dt.datetime
    expires_at: dt.datetime | None
    used_at: dt.datetime | None
    used_by_email: str | None


def _user_out(user: AppUser) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        tier=user.tier,
        is_admin=user.is_admin,
        has_ingest_token=user.ingest_token_hash is not None,
    )


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _sign_in(request: Request, user: AppUser) -> SessionOut:
    # Nowe ciasteczko bez śladu poprzedniej sesji (także starego `user = True`).
    request.session.clear()
    request.session["user_id"] = user.id
    return SessionOut(authenticated=True, auth_required=True, user=_user_out(user))


@router.get("/me", response_model=SessionOut)
def me(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SessionOut:
    if settings.auth_disabled:
        owner = ensure_owner_user(db, settings)
        return SessionOut(authenticated=True, auth_required=False, user=_user_out(owner))
    user_id = session_user_id(request, db, settings)
    user = db.get(AppUser, user_id) if user_id is not None else None
    if user is None or user.disabled_at is not None:
        if user_id is not None:
            request.session.clear()
        return SessionOut(authenticated=False, auth_required=True)
    return SessionOut(authenticated=True, auth_required=True, user=_user_out(user))


@router.post("/login", response_model=SessionOut)
def login(
    body: LoginIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SessionOut:
    owner = ensure_owner_user(db, settings)
    email = rules.normalize_email(body.email) if body.email is not None else None
    keys = [_client(request)] + ([f"email:{email}"] if email else [])
    if any(limiter.blocked(key) for key in keys):
        raise HTTPException(429, TOO_MANY)
    if email is None:
        user: AppUser | None = owner
    else:
        user = db.scalar(select(AppUser).where(AppUser.email == email))
    stored = user.password_hash if user is not None else _dummy_hash()
    valid = verify_password(body.password, stored or _dummy_hash())
    if not valid or user is None or user.disabled_at is not None:
        for key in keys:
            limiter.record_failure(key)
        raise HTTPException(401, BAD_LOGIN if email is not None else "Nieprawidłowe hasło.")
    for key in keys:
        limiter.reset(key)
    return _sign_in(request, user)


@router.post("/register", response_model=SessionOut)
def register(
    body: RegisterIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SessionOut:
    key = f"register:{_client(request)}"
    if limiter.blocked(key):
        raise HTTPException(429, TOO_MANY)
    email = rules.normalize_email(body.email)
    problem = rules.email_error(email) or rules.password_error(body.password)
    if problem:
        raise HTTPException(400, problem)
    ensure_owner_user(db, settings)  # zaproszenie musi mieć autora; konto #1 jest pierwsze
    invite = db.get(InviteCode, rules.normalize_invite_code(body.invite_code))
    problem = (
        BAD_INVITE
        if invite is None
        else rules.invite_error(invite.used_at, invite.expires_at, utcnow())
    )
    if problem:
        limiter.record_failure(key)  # zgadywanie kodów
        raise HTTPException(400, problem)
    if db.scalar(select(AppUser.id).where(AppUser.email == email)) is not None:
        raise HTTPException(400, "Konto z tym adresem już istnieje. Zaloguj się.")
    user = AppUser(
        email=email, password_hash=hash_password(body.password), tier=invite.tier, is_admin=False
    )
    db.add(user)
    try:
        db.flush()
        # Warunek w UPDATE: z dwóch rejestracji tym samym kodem naraz przejdzie jedna.
        claimed = db.execute(
            InviteCode.__table__.update()
            .where(InviteCode.code == invite.code, InviteCode.used_at.is_(None))
            .values(used_by=user.id, used_at=utcnow())
        ).rowcount
        if claimed != 1:
            raise HTTPException(400, "Ten kod zaproszenia został już wykorzystany.")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "Konto z tym adresem już istnieje. Zaloguj się.") from None
    except HTTPException:
        db.rollback()
        raise
    limiter.reset(key)
    return _sign_in(request, user)


@router.put("/name", response_model=UserOut)
def set_name(
    body: NameIn, user: AppUser = Depends(require_user), db: Session = Depends(get_db)
) -> UserOut:
    name = rules.normalize_name(body.name)
    problem = rules.name_error(name)
    if problem:
        raise HTTPException(400, problem)
    user.name = name
    db.commit()
    return _user_out(user)


@router.post("/password", status_code=204)
def change_password(
    body: PasswordIn,
    request: Request,
    user: AppUser = Depends(require_user),
    db: Session = Depends(get_db),
) -> Response:
    key = f"password:{user.id}"
    if limiter.blocked(key):
        raise HTTPException(429, TOO_MANY)
    if not verify_password(body.current_password, user.password_hash or _dummy_hash()):
        limiter.record_failure(key)
        raise HTTPException(400, "Obecne hasło jest nieprawidłowe.")
    problem = rules.password_error(body.new_password)
    if problem:
        raise HTTPException(400, problem)
    limiter.reset(key)
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return Response(status_code=204)


@router.post("/logout", status_code=204)
def logout(request: Request) -> Response:
    request.session.clear()
    return Response(status_code=204)


# ---------- token Skrótów (Apple Zdrowie) ----------


@router.post("/ingest-token", response_model=IngestTokenOut)
def create_ingest_token(
    response: Response, user: AppUser = Depends(require_user), db: Session = Depends(get_db)
) -> IngestTokenOut:
    """Nowy token Skrótów konta. Poprzedni od razu przestaje działać.

    Pełny token jest tylko w tej odpowiedzi: baza trzyma hash, więc nie da się go odczytać
    ponownie, tylko utworzyć następny.
    """
    token = new_ingest_token()
    user.ingest_token_hash = ingest_token_hash(token)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return IngestTokenOut(token=token)


@router.delete("/ingest-token", status_code=204)
def delete_ingest_token(
    user: AppUser = Depends(require_user), db: Session = Depends(get_db)
) -> Response:
    user.ingest_token_hash = None
    db.commit()
    return Response(status_code=204)


# ---------- zaproszenia (tylko administrator) ----------


def _invite_out(invite: InviteCode, used_by_email: str | None) -> InviteOut:
    return InviteOut(
        code=invite.code,
        tier=invite.tier,
        note=invite.note,
        created_at=invite.created_at,
        expires_at=invite.expires_at,
        used_at=invite.used_at,
        used_by_email=used_by_email,
    )


@router.get("/invites", response_model=list[InviteOut])
def list_invites(
    _: AppUser = Depends(require_admin), db: Session = Depends(get_db)
) -> list[InviteOut]:
    used_by = aliased(AppUser)
    rows = db.execute(
        select(InviteCode, used_by.email)
        .outerjoin(used_by, used_by.id == InviteCode.used_by)
        .order_by(InviteCode.created_at.desc(), InviteCode.code)
    ).all()
    return [_invite_out(invite, email) for invite, email in rows]


@router.post("/invites", response_model=InviteOut, status_code=201)
def create_invite(
    body: InviteIn, admin: AppUser = Depends(require_admin), db: Session = Depends(get_db)
) -> InviteOut:
    now = utcnow()
    for _ in range(INVITE_TRIES):
        code = rules.new_invite_code()
        if db.get(InviteCode, code) is None:
            break
    else:  # pragma: no cover - przy 31^12 kodach praktycznie niemożliwe
        raise HTTPException(500, "Nie udało się wylosować kodu. Spróbuj ponownie.")
    note = (body.note or "").strip() or None
    invite = InviteCode(
        code=code,
        tier=body.tier,
        note=note,
        created_by=admin.id,
        created_at=now,
        expires_at=rules.invite_expiry(now, body.expires_days),
    )
    db.add(invite)
    db.commit()
    return _invite_out(invite, None)


@router.delete("/invites/{code}", status_code=204)
def delete_invite(
    code: str, _: AppUser = Depends(require_admin), db: Session = Depends(get_db)
) -> Response:
    invite = db.get(InviteCode, rules.normalize_invite_code(code))
    if invite is None:
        raise HTTPException(404, "Nie ma takiego zaproszenia.")
    if invite.used_at is not None:
        raise HTTPException(409, "Wykorzystanego zaproszenia nie można usunąć.")
    db.delete(invite)
    db.commit()
    return Response(status_code=204)
