import pytest

from app import db


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("DB_SERVER", r".\SQLEXPRESS")
    monkeypatch.setenv("DB_NAME", "ciftlik")
    monkeypatch.setenv("DB_AUTH", "windows")
    monkeypatch.setenv("DB_TRUST_CERT", "yes")
    return monkeypatch


def test_windows_auth_uses_trusted_connection(env):
    conn_str = db.build_connection_string()
    assert "Trusted_Connection=yes" in conn_str
    assert "UID=" not in conn_str
    assert r"SERVER=.\SQLEXPRESS" in conn_str
    assert "DATABASE=ciftlik" in conn_str
    assert "TrustServerCertificate=yes" in conn_str


def test_sql_auth_uses_user_and_escaped_password(env):
    env.setenv("DB_AUTH", "sql")
    env.setenv("DB_USER", "ciftlik_app")
    env.setenv("DB_PASSWORD", "a}b;c")
    conn_str = db.build_connection_string()
    assert "UID=ciftlik_app" in conn_str
    # A closing brace inside a braced ODBC value must be doubled.
    assert "PWD={a}}b;c}" in conn_str
    assert "Trusted_Connection" not in conn_str


def test_trust_cert_is_off_by_default(env):
    env.delenv("DB_TRUST_CERT")
    assert "TrustServerCertificate" not in db.build_connection_string()


def test_database_override(env):
    assert "DATABASE=master" in db.build_connection_string("master")


@pytest.mark.parametrize("name", ["ciftlik;DROP", "1abc", "a b", "", "x]y"])
def test_invalid_database_name_is_rejected(env, name):
    env.setenv("DB_NAME", name)
    with pytest.raises((ValueError, RuntimeError)):
        db.database_name()


def test_missing_setting_raises(env):
    env.delenv("DB_SERVER")
    with pytest.raises(RuntimeError):
        db.build_connection_string()


def test_unknown_auth_raises(env):
    env.setenv("DB_AUTH", "token")
    with pytest.raises(ValueError):
        db.build_connection_string()


def test_admin_connection_uses_windows_account(env):
    env.setenv("DB_AUTH", "sql")
    env.setenv("DB_USER", "ciftlik_app")
    env.setenv("DB_PASSWORD", "secret")
    conn_str = db.build_connection_string(admin=True)
    assert "Trusted_Connection=yes" in conn_str
    assert "UID=" not in conn_str
