"""The optional second account, GUEST_USER in .env."""

import pytest

from app import create_app
from scripts.hash_password import make_hash
from tests.conftest import (
    TEST_PASSWORD,
    TEST_PASSWORD_HASH,
    TEST_USER,
    SharedConnection,
)

GUEST = "misafir"
GUEST_PASSWORD = "misafir-parolasi-1"
CONFIG = {
    "TESTING": True,
    "SECRET_KEY": "test-key",
    "ADMIN_USER": TEST_USER,
    "ADMIN_PASSWORD_HASH": TEST_PASSWORD_HASH,
    "GUEST_USER": GUEST,
    "GUEST_PASSWORD_HASH": make_hash(GUEST_PASSWORD),
    "WTF_CSRF_ENABLED": False,
}


@pytest.fixture
def client():
    return create_app(CONFIG).test_client()


def login(client, username, password):
    data = {"username": username, "password": password}
    return client.post("/giris", data=data).status_code


@pytest.mark.parametrize(
    "username, password, status",
    [
        (TEST_USER, TEST_PASSWORD, 302),
        (GUEST, GUEST_PASSWORD, 302),
        (GUEST, TEST_PASSWORD, 401),
        (TEST_USER, GUEST_PASSWORD, 401),
        ("baskasi", GUEST_PASSWORD, 401),
    ],
)
def test_each_account_has_its_own_password(client, username, password, status):
    assert login(client, username, password) == status


def test_guest_login_is_locked_after_five_failures(client):
    for _ in range(5):
        assert login(client, GUEST, "yanlis-parola") == 401
    assert login(client, GUEST, GUEST_PASSWORD) == 429


@pytest.mark.parametrize("password", ["x", GUEST_PASSWORD])
def test_no_guest_account_without_the_setting(app, password):
    client = app.test_client()
    assert login(client, GUEST, password) == 401


def test_guest_can_add_and_delete(client, conn, monkeypatch):
    monkeypatch.setattr("app.views.get_connection", lambda: SharedConnection(conn))
    try:
        login(client, GUEST, GUEST_PASSWORD)
        form = {"Ad": "Misafir serası", "AlanM2": "100", "KurulusTarihi": ""}
        assert client.post("/kayit/Sera/yeni", data=form).status_code == 302
        find = "SELECT SeraId FROM Sera WHERE Ad = ?"
        row_id = conn.execute(find, form["Ad"]).fetchval()
        assert row_id
        assert client.post(f"/kayit/Sera/{row_id}/sil").status_code == 302
        assert conn.execute(find, form["Ad"]).fetchval() is None
    finally:
        conn.rollback()


def test_removed_guest_loses_the_open_session(client):
    login(client, GUEST, GUEST_PASSWORD)
    assert client.get("/").status_code == 200
    client.application.config.update(GUEST_USER="", GUEST_PASSWORD_HASH="")
    assert client.get("/").status_code == 302


@pytest.mark.parametrize(
    "change",
    [
        {"GUEST_PASSWORD_HASH": ""},
        {"GUEST_USER": ""},
        {"GUEST_USER": TEST_USER.upper()},
    ],
)
def test_half_filled_or_repeated_guest_is_rejected(change):
    with pytest.raises(RuntimeError, match="GUEST_USER"):
        create_app({**CONFIG, **change})
