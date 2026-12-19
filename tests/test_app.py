import pytest

from app import create_app
from tests.conftest import TEST_PASSWORD_HASH, TEST_USER


def test_index_page_loads(auth_client):
    response = auth_client.get("/")
    assert response.status_code == 200
    assert "Çiftlik kayıtları" in response.get_data(as_text=True)


def test_unknown_page_returns_404(auth_client):
    response = auth_client.get("/yok-boyle-sayfa")
    assert response.status_code == 404
    assert "Aradığın sayfa yok." in response.get_data(as_text=True)


def test_security_headers_are_set(client):
    headers = client.get("/giris").headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"


def test_post_without_csrf_token_is_rejected():
    app = create_app(
        {
            "SECRET_KEY": "test-key",
            "ADMIN_USER": TEST_USER,
            "ADMIN_PASSWORD_HASH": TEST_PASSWORD_HASH,
        }
    )
    response = app.test_client().post("/giris", data={"username": "a", "password": "b"})
    assert response.status_code == 400


@pytest.mark.parametrize("name", ["SECRET_KEY", "ADMIN_USER", "ADMIN_PASSWORD_HASH"])
def test_required_settings(monkeypatch, name):
    config = {
        "SECRET_KEY": "test-key",
        "ADMIN_USER": TEST_USER,
        "ADMIN_PASSWORD_HASH": TEST_PASSWORD_HASH,
    }
    del config[name]
    monkeypatch.setenv(name, "")
    with pytest.raises(RuntimeError, match=name):
        create_app(config)


def test_session_cookie_is_protected(app):
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert app.config["PERMANENT_SESSION_LIFETIME"].total_seconds() == 2 * 3600


def test_fonts_are_served_locally(client):
    css = client.get("/static/style.css").get_data(as_text=True)
    assert "fonts/InterVariable.woff2" in css
    assert "http" not in css  # nothing loaded from other sites
    font = client.get("/static/fonts/InterVariable.woff2")
    assert font.status_code == 200 and font.data[:4] == b"wOF2"
    font.close()


def test_tab_icon_is_a_local_svg(client):
    page = client.get("/giris").get_data(as_text=True)
    assert '<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">' in page
    icon = client.get("/static/favicon.svg")
    assert icon.status_code == 200 and icon.mimetype == "image/svg+xml"
    icon.close()


def test_not_found_page_explains_and_links_home(auth_client):
    response = auth_client.get("/kayit/Yok")
    body = response.get_data(as_text=True)
    assert response.status_code == 404
    assert "Bağlantı eski olabilir" in body and 'class="button primary"' in body


def test_debug_mode_is_off_by_default():
    app = create_app(
        {
            "SECRET_KEY": "k",
            "ADMIN_USER": TEST_USER,
            "ADMIN_PASSWORD_HASH": TEST_PASSWORD_HASH,
        }
    )
    assert app.debug is False


def test_server_error_hides_details(caplog):
    app = create_app(
        {
            "SECRET_KEY": "k",
            "ADMIN_USER": TEST_USER,
            "ADMIN_PASSWORD_HASH": TEST_PASSWORD_HASH,
        }
    )

    @app.route("/patlat")
    def explode():
        raise RuntimeError("Invalid object name 'dbo.Gizli' SELECT * FROM Gizli")

    client = app.test_client()
    with client.session_transaction() as session:
        session["user"] = TEST_USER
    response = client.get("/patlat")
    body = response.get_data(as_text=True)
    assert response.status_code == 500
    assert "Beklenmeyen bir hata oldu" in body
    assert "Gizli" not in body
    assert "Traceback" not in body
