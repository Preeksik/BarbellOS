"""Osobny token Skrótów na konto (etap 8, krok 4): tworzenie, import i unieważnienie."""

import hashlib

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models import AppUser, HealthSample, utcnow
from app.security import ingest_token_hash, new_ingest_token
from tests.conftest import INGEST_TOKEN
from tests.test_isolation_step2 import FRIEND, OWNER, rows

URL = "/api/auth/ingest-token"
BODY = {"type": "steps", "starts": ["2026-10-28T06:00:00Z"], "values": [5000], "source": "iPhone"}


def ingest(client, token: str | None, value=5000, scheme="Bearer"):
    headers = {} if token is None else {"Authorization": f"{scheme} {token}".encode()}
    return client.post("/api/health/ingest", json={**BODY, "values": [value]}, headers=headers)


def saved(db_factory) -> dict[int, float]:
    return {r["user_id"]: r["value"] for r in rows(db_factory, HealthSample)}


def create(client) -> str:
    response = client.post(URL)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()["token"]


def has_token(client) -> bool:
    return client.get("/api/auth/me").json()["user"]["has_ingest_token"]


def test_token_and_hash():
    tokens = {new_ingest_token() for _ in range(50)}
    assert len(tokens) == 50
    assert all(t.startswith("bos_") and len(t) == 47 for t in tokens)
    assert ingest_token_hash("abc") == hashlib.sha256(b"abc").hexdigest()


def test_token_is_shown_only_once(owner, friend, db_factory):
    assert has_token(friend) is False
    response = friend.post(URL)
    token = response.json()["token"]
    assert response.json() == {"token": token}
    me = friend.get("/api/auth/me")
    assert me.json()["user"] == {
        "id": FRIEND,
        "email": "kolega@example.com",
        "name": None,
        "tier": "free",
        "is_admin": False,
        "has_ingest_token": True,
    }
    with db_factory() as db:
        digest = db.get(AppUser, FRIEND).ingest_token_hash
    assert digest == ingest_token_hash(token)
    assert token not in me.text and digest not in me.text
    assert has_token(owner) is False  # drugie konto bez zmian


def test_each_token_writes_only_to_its_account(owner, friend, db_factory):
    mine, theirs = create(owner), create(friend)
    # Ciasteczko drugiego konta nie ma znaczenia: decyduje token.
    assert ingest(owner, theirs, 111).json() == {"received": 1, "inserted": 1, "updated": 0}
    assert saved(db_factory) == {FRIEND: 111}
    assert ingest(friend, mine, 222).status_code == 200
    assert saved(db_factory) == {FRIEND: 111, OWNER: 222}
    # Powtórka niczego nie dubluje, a nowa wartość zmienia tylko własną próbkę.
    assert ingest(friend, theirs, 333).json() == {"received": 1, "inserted": 0, "updated": 1}
    assert saved(db_factory) == {FRIEND: 333, OWNER: 222}
    assert friend.get("/api/health/summary").json()[0]["last_value"] == 333
    assert owner.get("/api/health/summary").json()[0]["last_value"] == 222


def test_new_token_replaces_the_previous_one(owner, friend, db_factory):
    old = create(friend)
    new = create(friend)
    assert old != new
    denied = ingest(friend, old)
    assert (denied.status_code, denied.json()["detail"]) == (401, "Nieprawidłowy token.")
    assert saved(db_factory) == {}
    assert ingest(friend, new).status_code == 200


def test_deleted_token_stops_working(owner, friend):
    token = create(friend)
    assert friend.delete(URL).status_code == 204
    assert ingest(friend, token).status_code == 401
    assert has_token(friend) is False
    assert friend.delete(URL).status_code == 204  # powtórka


def test_global_token_still_belongs_to_the_owner(owner, friend, db_factory):
    """Automatyzacja właściciela sprzed kroku 4, także gdy konta mają już własne tokeny."""
    assert ingest(owner, INGEST_TOKEN, 1).status_code == 200
    mine = create(owner)
    create(friend)
    assert ingest(friend, INGEST_TOKEN, 2).status_code == 200
    assert ingest(owner, mine, 3).status_code == 200  # oba tokeny właściciela działają
    owner.delete(URL)
    assert ingest(owner, INGEST_TOKEN, 4).status_code == 200
    assert saved(db_factory) == {OWNER: 4}


@pytest.mark.parametrize("own", [True, False])
def test_disabled_account_is_refused(owner, friend, db_factory, own):
    user_id = FRIEND if own else OWNER
    token = create(friend) if own else create(owner)
    with db_factory() as db:
        db.get(AppUser, user_id).disabled_at = utcnow()
        db.commit()
    assert ingest(owner, token).status_code == 401
    # Wspólny token należy do konta #1: odpada tylko razem z nim.
    assert ingest(owner, INGEST_TOKEN).status_code == (200 if own else 401)
    assert saved(db_factory).keys() == ({OWNER} if own else set())


def test_bad_authorization_header(owner, friend, db_factory, settings):
    token = create(friend)
    with db_factory() as db:
        digest = db.get(AppUser, FRIEND).ingest_token_hash
    for bad in (None, "", "   ", "zly", token[:-1], token.upper(), digest, "zażółć"):
        assert ingest(friend, bad).status_code == 401, bad
    assert ingest(friend, token, scheme="Basic").status_code == 401
    assert ingest(friend, token, scheme="bearer").status_code == 200
    # Bez tokenu na serwerze (lokalnie) pusty nagłówek nadal nie otwiera konta #1.
    settings.ingest_token = ""
    assert ingest(owner, "").status_code == 401
    assert ingest(owner, INGEST_TOKEN).status_code == 401


def test_token_endpoints_need_a_session(client, db_factory):
    assert client.post(URL).status_code == 401
    assert client.delete(URL).status_code == 401
    # Sam token Skrótów nie loguje do reszty aplikacji.
    headers = {"Authorization": f"Bearer {INGEST_TOKEN}"}
    assert client.post(URL, headers=headers).status_code == 401
    assert client.get("/api/health/summary", headers=headers).status_code == 401


def test_two_accounts_cannot_share_a_hash(owner, friend, db_factory):
    create(friend)
    with db_factory() as db:
        db.get(AppUser, OWNER).ingest_token_hash = db.get(AppUser, FRIEND).ingest_token_hash
        with pytest.raises(IntegrityError):
            db.commit()
