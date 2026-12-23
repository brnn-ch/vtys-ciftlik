"""Behaviour of the published site: HTTPS, proxy headers, paused database."""

import pyodbc
import pytest

from app import create_app
from scripts.hash_password import make_hash
from tests.conftest import TEST_PASSWORD, TEST_PASSWORD_HASH, TEST_USER

HTTPS = {"X-Forwarded-Proto": "https"}


@pytest.fixture
def published():
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "ADMIN_USER": TEST_USER,
            "ADMIN_PASSWORD_HASH": TEST_PASSWORD_HASH,
            "GUEST_USER": "",
            "GUEST_PASSWORD_HASH": "",
            "SESSION_COOKIE_SECURE": True,
            "WTF_CSRF_ENABLED": False,
        }
    ).test_client()


def fail_login(client, address):
    return client.post(
        "/giris",
        data={"username": f"kisi-{address}", "password": "yanlis-parola"},
        headers={**HTTPS, "X-Forwarded-For": address},
    ).status_code


def test_http_is_redirected_to_https(published):
    response = published.get("/giris?a=1")
    assert response.status_code == 301
    assert response.headers["Location"] == "https://localhost/giris?a=1"


def test_https_page_has_hsts_and_secure_cookie(published):
    assert "Strict-Transport-Security" in published.get("/giris", headers=HTTPS).headers
    response = published.post(
        "/giris",
        data={"username": TEST_USER, "password": TEST_PASSWORD},
        headers=HTTPS,
    )
    assert response.status_code == 302
    assert "; Secure;" in response.headers["Set-Cookie"]


def test_local_site_stays_on_http(client):
    response = client.get("/giris")
    assert response.status_code == 200
    assert "Strict-Transport-Security" not in response.headers


def test_lock_ignores_the_port_of_the_visitor(published):
    codes = [fail_login(published, f"203.0.113.7:{50000 + i}") for i in range(6)]
    assert codes == [401] * 5 + [429]
    assert fail_login(published, "203.0.113.8:50000") == 401


def test_lock_ignores_addresses_the_visitor_made_up(published):
    # The proxy adds the real address at the end of the header.
    codes = [fail_login(published, f"10.0.0.{i}, 203.0.113.7:1") for i in range(6)]
    assert codes[-1] == 429


@pytest.mark.parametrize(
    "header, expected",
    [
        ("203.0.113.7:51234", "203.0.113.7"),
        ("203.0.113.7", "203.0.113.7"),
        ("[2001:db8::1]:443", "2001:db8::1"),
        ("2001:db8::1", "2001:db8::1"),
    ],
)
def test_logged_address_has_no_port(published, caplog, header, expected):
    fail_login(published, header)
    assert f"Login failed: ip={expected}\n" in caplog.text


def test_forwarded_address_is_not_trusted_locally(client, caplog):
    fail_login(client, "203.0.113.7")
    assert "ip=127.0.0.1" in caplog.text


@pytest.mark.parametrize("weak", ["admin", "guest"])
def test_weak_password_stops_the_published_site(weak):
    from werkzeug.security import generate_password_hash

    hashes = {"admin": TEST_PASSWORD_HASH, "guest": make_hash("misafir-parolasi-1")}
    hashes[weak] = generate_password_hash("1234")
    config = {
        "SECRET_KEY": "k",
        "ADMIN_USER": TEST_USER,
        "ADMIN_PASSWORD_HASH": hashes["admin"],
        "GUEST_USER": "misafir",
        "GUEST_PASSWORD_HASH": hashes["guest"],
    }
    with pytest.raises(RuntimeError, match="zayıf"):
        create_app({**config, "SESSION_COOKIE_SECURE": True})
    create_app({**config, "SESSION_COOKIE_SECURE": False})


def refuse_connection(monkeypatch, text):
    def connect():
        raise pyodbc.Error("HY000", f"[HY000] [Microsoft] {text} (SQLDriverConnect)")

    monkeypatch.setattr("app.views.get_connection", connect)


def test_paused_database_shows_a_page_that_reloads(auth_client, monkeypatch, caplog):
    refuse_connection(monkeypatch, "Database 'ciftlik' is not available. (40613)")
    response = auth_client.get("/")
    body = response.get_data(as_text=True)
    assert response.status_code == 503
    assert response.headers["Refresh"] == "10"
    assert "Veri tabanı uyanıyor." in body
    assert "SQLDriverConnect" not in body
    assert "number=40613" in caplog.text


def test_paused_database_does_not_reload_a_sent_form(auth_client, monkeypatch):
    refuse_connection(monkeypatch, "Database 'ciftlik' is not available. (40613)")
    response = auth_client.post("/kayit/Sera/yeni", data={"Ad": "X"})
    assert response.status_code == 503
    assert "Refresh" not in response.headers
    assert "işlem yapılmadı" in response.get_data(as_text=True)


def test_unreachable_database_is_explained(auth_client, monkeypatch):
    refuse_connection(monkeypatch, "Login timeout expired (0)")
    response = auth_client.get("/")
    assert response.status_code == 503
    assert "Refresh" not in response.headers
    assert "Veri tabanına ulaşılamıyor." in response.get_data(as_text=True)


def test_wsgi_module_gives_gunicorn_an_app():
    from wsgi import app

    assert app.test_client().get("/giris", headers=HTTPS).status_code == 200
