"""Konta na zaproszenia (etap 8, krok 1): walidacja, konto #1, rejestracja, logowanie."""

import datetime as dt
import json
from base64 import b64decode, b64encode

import itsdangerous
import pytest
from fastapi.testclient import TestClient

from app.accounts import OWNER_ID, ensure_owner_user
from app.config import DEFAULT_OWNER_EMAIL, Settings, get_settings
from app.core import accounts as rules
from app.db.models import AppUser, InviteCode, utcnow
from app.db.session import get_db
from app.main import create_app
from app.security import hash_password, verify_password
from tests.conftest import PASSWORD

NOW = dt.datetime(2026, 12, 20, 12, tzinfo=dt.UTC)
FRIEND_PASSWORD = "haslo-kolegi-123"

# ---------- czysta walidacja (core/accounts.py) ----------


def test_email_is_normalized_and_validated():
    assert rules.normalize_email("  Jan.Kowalski@Example.COM ") == "jan.kowalski@example.com"
    assert rules.email_error("jan@example.com") is None
    assert rules.email_error("jan+silownia@poczta.example.pl") is None
    for bad in ("", "jan", "jan@", "@example.com", "jan@example", "jan @example.com", "a@b.c"):
        assert rules.email_error(bad) == "Podaj poprawny adres e-mail.", bad
    assert rules.email_error("a" * 250 + "@x.pl") is not None  # ponad 254 znaki


def test_name_is_tidied_and_optional():
    assert rules.normalize_name("  Jan \n  Testowy ") == "Jan Testowy"
    assert rules.normalize_name("   ") is None and rules.normalize_name(None) is None
    assert rules.name_error(None) is None and rules.name_error("ż" * 60) is None
    assert "60" in rules.name_error("ż" * 61)


def test_password_length_limits():
    assert rules.password_error("a" * 9) == "Hasło musi mieć co najmniej 10 znaków."
    assert rules.password_error("a" * 10) is None
    assert rules.password_error("a" * 128) is None
    assert rules.password_error("a" * 129) == "Hasło może mieć najwyżej 128 znaków."


def test_password_of_whitespace_only_is_rejected():
    for blank in (" " * 12, "\t\n " * 5, "\u00a0" * 10):
        assert rules.password_error(blank) == "Hasło nie może składać się z samych spacji."
    assert rules.password_error("ala ma kota i psa") is None  # spacje w środku są dozwolone


def test_invite_code_format_without_confusing_characters():
    picks = iter("ABCDEFGHJKMN")
    assert rules.new_invite_code(lambda _alphabet: next(picks)) == "ABCD-EFGH-JKMN"
    assert not set("0O1IL") & set(rules.INVITE_ALPHABET)
    code = rules.new_invite_code()
    assert len(code) == 14 and code.count("-") == 2
    assert set(code.replace("-", "")) <= set(rules.INVITE_ALPHABET)
    # Przepisany z ekranu małymi literami, ze spacjami albo bez myślników.
    assert rules.normalize_invite_code(" abcd efgh-jkmn ") == "ABCD-EFGH-JKMN"
    assert rules.normalize_invite_code("abcdefghjkmn") == "ABCD-EFGH-JKMN"
    assert rules.normalize_invite_code("krotki") == "KROTKI"


def test_invite_used_or_expired():
    assert rules.invite_error(None, None, NOW) is None
    assert rules.invite_error(None, NOW + dt.timedelta(seconds=1), NOW) is None
    assert rules.invite_error(None, NOW, NOW) == "Ten kod zaproszenia wygasł. Poproś o nowy."
    used = rules.invite_error(NOW, None, NOW)
    assert used == "Ten kod zaproszenia został już wykorzystany."
    assert rules.invite_expiry(NOW, 14) == NOW + dt.timedelta(days=14)
    assert rules.invite_expiry(NOW, None) is None


# ---------- konto #1 (właściciel) ----------


def test_owner_account_is_created_once_from_settings(db_factory, settings):
    with db_factory() as db:
        owner = ensure_owner_user(db, settings)
        assert (owner.id, owner.email, owner.tier, owner.is_admin) == (
            OWNER_ID,
            DEFAULT_OWNER_EMAIL,
            "pro",
            True,
        )
        assert owner.password_hash == settings.app_password_hash
        assert owner.created_at.tzinfo is not None
        assert ensure_owner_user(db, settings).id == OWNER_ID  # idempotentnie
        assert db.query(AppUser).count() == 1


def test_owner_takes_real_email_but_keeps_password_changed_in_app(db_factory, settings):
    with db_factory() as db:
        ensure_owner_user(db, settings)
        owner = db.get(AppUser, OWNER_ID)
        owner.password_hash = hash_password("nowe-haslo-z-aplikacji")
        db.commit()

        later = settings.model_copy(
            update={"owner_email": "Ja@Example.com", "app_password_hash": hash_password("x" * 12)}
        )
        owner = ensure_owner_user(db, later)
        assert owner.email == "ja@example.com"
        assert verify_password("nowe-haslo-z-aplikacji", owner.password_hash)
        # Raz zmieniony e-mail zostaje: kolejna zmiana OWNER_EMAIL już go nie rusza.
        again = settings.model_copy(update={"owner_email": "inny@example.com"})
        assert ensure_owner_user(db, again).email == "ja@example.com"


def test_owner_without_password_gets_it_when_hash_appears(db_factory, settings):
    with db_factory() as db:
        dev = settings.model_copy(update={"environment": "dev", "app_password_hash": ""})
        assert ensure_owner_user(db, dev).password_hash == ""
        owner = ensure_owner_user(db, settings)
        assert owner.password_hash == settings.app_password_hash


def test_empty_owner_email_in_env_means_default():
    assert Settings(_env_file=None, owner_email="  ").owner_email == DEFAULT_OWNER_EMAIL
    assert Settings(_env_file=None, owner_email=" Ja@X.pl ").owner_email == "ja@x.pl"


def test_seed_creates_owner(db_factory, settings, monkeypatch, tmp_path):
    from app.tools import seed

    (tmp_path / "nutrients.json").write_text('{"nutrients": []}', encoding="utf-8")
    monkeypatch.setenv("SEED_DIR", str(tmp_path))
    monkeypatch.setattr(seed, "get_settings", lambda: settings)
    with db_factory() as db:
        engine = db.get_bind()
    monkeypatch.setattr(seed, "get_engine", lambda: engine)
    seed.main()
    seed.main()
    with db_factory() as db:
        assert [(u.id, u.is_admin) for u in db.query(AppUser)] == [(OWNER_ID, True)]


# ---------- logowanie, rejestracja, zaproszenia ----------


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def invite(client, **body) -> str:
    response = client.post("/api/auth/invites", json=body)
    assert response.status_code == 201, response.text
    return response.json()["code"]


def register(client, code, email="kolega@example.com", password=FRIEND_PASSWORD):
    return client.post(
        "/api/auth/register", json={"invite_code": code, "email": email, "password": password}
    )


def test_full_invite_cycle(client):
    assert login(client, "OWNER@barbellos.local ", PASSWORD).status_code == 200
    me = client.get("/api/auth/me").json()
    assert me["user"] == {
        "id": OWNER_ID,
        "email": DEFAULT_OWNER_EMAIL,
        "name": None,
        "tier": "pro",
        "is_admin": True,
        "has_ingest_token": False,
    }
    code = invite(client, tier="pro", note="  Kuba z sekcji ")
    listed = client.get("/api/auth/invites").json()
    assert [(i["code"], i["tier"], i["note"], i["used_at"]) for i in listed] == [
        (code, "pro", "Kuba z sekcji", None)
    ]
    expires = dt.datetime.fromisoformat(listed[0]["expires_at"])
    assert dt.timedelta(days=13) < expires - utcnow() <= dt.timedelta(days=14)
    assert client.post("/api/auth/logout").status_code == 204

    # Kod przepisany małymi literami; plan dziedziczony z zaproszenia, bez uprawnień admina.
    response = register(client, code.lower(), email=" Kolega@Example.com")
    assert response.status_code == 200, response.text
    user = response.json()["user"]
    assert (user["email"], user["tier"], user["is_admin"]) == ("kolega@example.com", "pro", False)
    assert user["id"] != OWNER_ID
    assert client.get("/api/auth/me").json()["user"]["id"] == user["id"]

    # Zwykły użytkownik nie zarządza zaproszeniami.
    assert client.get("/api/auth/invites").status_code == 403
    assert client.post("/api/auth/invites", json={}).status_code == 403
    assert client.delete(f"/api/auth/invites/{code}").status_code == 403
    client.post("/api/auth/logout")

    # Ten sam kod drugi raz.
    again = register(client, code, email="ktos@example.com")
    assert again.status_code == 400
    assert again.json()["detail"] == "Ten kod zaproszenia został już wykorzystany."

    assert login(client, DEFAULT_OWNER_EMAIL, PASSWORD).status_code == 200
    used = client.get("/api/auth/invites").json()[0]
    assert used["used_by_email"] == "kolega@example.com" and used["used_at"] is not None
    assert client.delete(f"/api/auth/invites/{code}").status_code == 409


def test_register_rejects_bad_input_and_expired_code(client, db_factory):
    login(client, DEFAULT_OWNER_EMAIL, PASSWORD)
    free = invite(client)  # domyślnie free, ważny 14 dni
    expired = invite(client, tier="pro")
    endless = invite(client, expires_days=None)
    client.post("/api/auth/logout")
    with db_factory() as db:
        db.get(InviteCode, expired).expires_at = utcnow() - dt.timedelta(minutes=1)
        db.commit()
        assert db.get(InviteCode, endless).expires_at is None

    def detail(code, **kw):
        response = register(client, code, **kw)
        assert response.status_code == 400
        return response.json()["detail"]

    assert detail(expired) == "Ten kod zaproszenia wygasł. Poproś o nowy."
    assert detail("ZZZZ-ZZZZ-ZZZZ") == "Nieprawidłowy kod zaproszenia."
    assert detail(free, email="nie-email") == "Podaj poprawny adres e-mail."
    assert detail(free, password="krotkie") == "Hasło musi mieć co najmniej 10 znaków."
    assert detail(free, email="OWNER@barbellos.local") == (
        "Konto z tym adresem już istnieje. Zaloguj się."
    )
    response = register(client, free)
    assert response.status_code == 200 and response.json()["user"]["tier"] == "free"


def test_invite_guessing_is_rate_limited(client):
    for _ in range(5):
        assert register(client, "ZZZZ-ZZZZ-ZZZZ").status_code == 400
    assert register(client, "ZZZZ-ZZZZ-ZZZZ").status_code == 429


def test_login_by_email_errors_and_rate_limit(client):
    wrong = login(client, DEFAULT_OWNER_EMAIL, "zle-haslo-123")
    assert wrong.status_code == 401
    assert wrong.json()["detail"] == "Nieprawidłowy e-mail lub hasło."
    # Nieistniejące konto: ten sam komunikat (bez zdradzania, czy adres jest w bazie).
    missing = login(client, "nikt@example.com", "zle-haslo-123")
    assert (missing.status_code, missing.json()["detail"]) == (401, wrong.json()["detail"])
    for _ in range(3):
        login(client, DEFAULT_OWNER_EMAIL, "zle-haslo-123")
    blocked = login(client, DEFAULT_OWNER_EMAIL, PASSWORD)  # piąta porażka z adresu IP
    assert blocked.status_code == 429


def test_disabled_account_cannot_log_in_and_loses_session(client, db_factory):
    login(client, DEFAULT_OWNER_EMAIL, PASSWORD)
    code = invite(client)
    client.post("/api/auth/logout")
    user_id = register(client, code).json()["user"]["id"]
    assert client.get("/api/profile").status_code == 200
    with db_factory() as db:
        db.get(AppUser, user_id).disabled_at = utcnow()
        db.commit()
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/auth/me").json()["authenticated"] is False
    assert login(client, "kolega@example.com", FRIEND_PASSWORD).status_code == 401


def test_change_password_and_logout(client):
    assert login(client, DEFAULT_OWNER_EMAIL, PASSWORD).status_code == 200
    url = "/api/auth/password"
    bad = client.post(url, json={"current_password": "zle", "new_password": "nowe-haslo-123"})
    assert (bad.status_code, bad.json()["detail"]) == (400, "Obecne hasło jest nieprawidłowe.")
    short = client.post(url, json={"current_password": PASSWORD, "new_password": "krotkie"})
    assert short.status_code == 400
    ok = client.post(url, json={"current_password": PASSWORD, "new_password": "nowe-haslo-123"})
    assert ok.status_code == 204

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").json()["authenticated"] is False
    assert client.get("/api/profile").status_code == 401
    assert (
        client.post(url, json={"current_password": "x", "new_password": "y" * 10}).status_code
        == 401
    )
    assert login(client, DEFAULT_OWNER_EMAIL, PASSWORD).status_code == 401
    assert login(client, DEFAULT_OWNER_EMAIL, "nowe-haslo-123").status_code == 200
    # Stary klient bez e-maila loguje się na konto #1 jego aktualnym hasłem.
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"password": "nowe-haslo-123"}).status_code == 200


def test_name_belongs_to_the_signed_in_account(client):
    assert client.put("/api/auth/name", json={"name": "Jan"}).status_code == 401
    assert login(client, DEFAULT_OWNER_EMAIL, PASSWORD).json()["user"]["name"] is None
    code = invite(client)
    assert client.put("/api/auth/name", json={"name": " Jan  Testowy "}).json()["name"] == (
        "Jan Testowy"
    )
    assert client.get("/api/auth/me").json()["user"]["name"] == "Jan Testowy"
    assert client.put("/api/auth/name", json={"name": "x" * 61}).status_code == 400
    # Drugie konto ma własne pole, a cudze id w treści nic nie zmienia.
    assert register(client, code).json()["user"]["name"] is None
    client.put("/api/auth/name", json={"name": "Ola", "id": OWNER_ID, "user_id": OWNER_ID})
    assert login(client, DEFAULT_OWNER_EMAIL, PASSWORD).json()["user"]["name"] == "Jan Testowy"
    # Puste pole usuwa imię.
    assert client.put("/api/auth/name", json={"name": " "}).json()["name"] is None


def test_delete_unused_invite(client):
    login(client, DEFAULT_OWNER_EMAIL, PASSWORD)
    code = invite(client)
    assert client.delete(f"/api/auth/invites/{code.lower()}").status_code == 204
    assert client.get("/api/auth/invites").json() == []
    assert client.delete(f"/api/auth/invites/{code}").status_code == 404
    bad = client.post("/api/auth/invites", json={"tier": "vip"})
    assert bad.status_code == 422


def _old_cookie(secret: str, session: dict) -> str:
    """Ciasteczko w formacie SessionMiddleware (Starlette) z dowolną zawartością sesji."""
    data = b64encode(json.dumps(session).encode("utf-8"))
    return itsdangerous.TimestampSigner(secret).sign(data).decode("utf-8")


def _cookie_session(client) -> dict:
    raw = client.cookies.get("barbellos_session")
    data = itsdangerous.TimestampSigner("test-secret-key").unsign(raw)
    return json.loads(b64decode(data))


def test_cookie_from_before_accounts_is_the_owner(client):
    """iPhone właściciela ma ciasteczko `user = True` sprzed etapu 8: nie musi logować się
    ponownie, a sesja dostaje `user_id = 1`, także gdy kont jeszcze nie było w bazie."""
    # Host bez kropki: httpx dopasowuje ciasteczka do „testserver.local”.
    client.cookies.set(
        "barbellos_session",
        _old_cookie("test-secret-key", {"user": True}),
        domain="testserver.local",
    )
    assert client.get("/api/profile").status_code == 200
    assert _cookie_session(client) == {"user_id": OWNER_ID}
    assert client.get("/api/auth/me").json()["user"]["id"] == OWNER_ID


def test_boolean_user_id_in_cookie_is_not_an_account(client):
    """W Pythonie `isinstance(True, int)` to prawda, a `True == 1`: sesja z `user_id = true`
    nie może dać dostępu do konta #1."""
    assert login(client, DEFAULT_OWNER_EMAIL, PASSWORD).status_code == 200  # konto #1 istnieje
    client.cookies.clear()
    client.cookies.set(
        "barbellos_session",
        _old_cookie("test-secret-key", {"user_id": True}),
        domain="testserver.local",
    )
    assert client.get("/api/auth/me").json()["authenticated"] is False
    assert client.get("/api/profile").status_code == 401


def test_local_mode_without_password_uses_owner(db_factory):
    dev = Settings(_env_file=None, environment="dev", app_password_hash="")

    def override_db():
        with db_factory() as db:
            yield db

    app = create_app(dev)
    app.dependency_overrides[get_settings] = lambda: dev
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as local:
        me = local.get("/api/auth/me").json()
        assert (me["authenticated"], me["auth_required"]) == (True, False)
        assert me["user"]["id"] == OWNER_ID and me["user"]["is_admin"] is True
        assert local.get("/api/auth/invites").status_code == 200


@pytest.mark.parametrize("email", [None, DEFAULT_OWNER_EMAIL])
def test_login_creates_owner_on_empty_database(client, db_factory, email):
    body = {"password": PASSWORD} | ({"email": email} if email else {})
    assert client.post("/api/auth/login", json=body).status_code == 200
    with db_factory() as db:
        assert db.get(AppUser, OWNER_ID) is not None
