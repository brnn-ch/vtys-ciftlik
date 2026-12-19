import pytest

from app.auth import LoginLimiter
from scripts.hash_password import make_hash
from tests.conftest import TEST_PASSWORD, TEST_USER


def login(client, username=TEST_USER, password=TEST_PASSWORD):
    return client.post("/giris", data={"username": username, "password": password})


def test_pages_redirect_to_login_when_logged_out(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/giris")


def test_login_page_is_public(client):
    assert client.get("/giris").status_code == 200


def test_correct_login_opens_index(client):
    response = login(client)
    assert response.status_code == 302
    assert client.get("/").status_code == 200


@pytest.mark.parametrize(
    "username, password",
    [(TEST_USER, "yanlis-parola"), ("baskasi", TEST_PASSWORD)],
)
def test_wrong_login_gives_same_message(client, username, password):
    response = login(client, username, password)
    assert response.status_code == 401
    assert "Kullanıcı adı ya da parola hatalı." in response.get_data(as_text=True)
    assert client.get("/").status_code == 302


def test_logout_needs_post_and_ends_session(auth_client):
    assert auth_client.get("/cikis").status_code == 405
    auth_client.post("/cikis")
    assert auth_client.get("/").status_code == 302


def test_login_is_blocked_after_five_failures(client):
    for _ in range(5):
        login(client, password="yanlis-parola")
    # Even the right password is refused while blocked.
    response = login(client)
    assert response.status_code == 429
    assert client.get("/").status_code == 302


def test_limiter_forgets_old_failures():
    now = [0.0]
    limiter = LoginLimiter(max_failures=2, window_seconds=60, clock=lambda: now[0])
    limiter.record_failure("ip:1")
    limiter.record_failure("ip:1")
    assert limiter.is_blocked("ip:1")
    now[0] = 61.0
    assert not limiter.is_blocked("ip:1")


def test_successful_login_resets_failures(client, app):
    for _ in range(4):
        login(client, password="yanlis-parola")
    login(client)
    limiter = app.extensions["login_limiter"]
    assert not limiter.is_blocked(f"user:{TEST_USER}")


def test_password_is_never_logged(client, caplog):
    caplog.set_level("INFO")
    login(client, password="gizli-deneme-parolasi")
    login(client)
    assert "gizli-deneme-parolasi" not in caplog.text
    assert TEST_PASSWORD not in caplog.text
    assert "Login failed" in caplog.text


def test_hash_script_uses_scrypt_and_rejects_short_passwords():
    assert make_hash("uzun-bir-parola-1").startswith("scrypt:")
    with pytest.raises(ValueError):
        make_hash("kisa")
