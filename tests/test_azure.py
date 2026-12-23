"""The --azure option of the setup scripts, without connecting to Azure."""

import io
import os

import pyodbc
import pytest

from app import db
from scripts import azure, create_app_user, init_db, setup_env

SERVER = "ornek.database.windows.net"


@pytest.fixture
def keep_env(monkeypatch):
    """Puts every database setting back after the test."""
    for name in (*azure.DB_SETTINGS, "DB_TRUST_CERT"):
        monkeypatch.setenv(name, "yerel")
    for name in ("DB_ADMIN_USER", "DB_ADMIN_PASSWORD"):
        monkeypatch.setenv(name, "")


def use(path):
    azure.use_azure(path, lambda _: "yonetici", lambda _: "Gizli;Parola")


def test_azure_settings_replace_the_local_ones(keep_env, tmp_path, capsys):
    path = tmp_path / ".env.azure"
    path.write_text(f"DB_SERVER={SERVER}\nDB_NAME=ciftlik\n", encoding="utf-8")
    before = path.read_bytes()
    use(path)
    text = db.build_connection_string(admin=True)
    assert f"SERVER={SERVER}" in text and "UID=yonetici" in text
    assert "PWD={Gizli;Parola}" in text
    assert "Trusted_Connection" not in text and "TrustServerCertificate" not in text
    assert "DB_USER" not in os.environ  # nothing left over from .env
    assert path.read_bytes() == before
    assert "Gizli" not in capsys.readouterr().out


@pytest.mark.parametrize(
    "server",
    [
        "",
        r".\SQLEXPRESS",
        "ornek.database.windows.net.kotu.com",
        "a;b.database.windows.net",
    ],
)
def test_other_servers_are_refused(keep_env, tmp_path, server):
    path = tmp_path / ".env.azure"
    path.write_text(f"DB_SERVER={server}\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        use(path)
    assert os.environ["DB_SERVER"] == "yerel"


def test_reset_needs_the_database_name():
    init_db.confirm_reset("ciftlik", lambda _: "ciftlik")
    with pytest.raises(SystemExit):
        init_db.confirm_reset("ciftlik", lambda _: "evet")


def test_azure_reset_stops_without_confirmation(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("connected")

    monkeypatch.setattr("sys.argv", ["init_db", "--azure"])
    monkeypatch.setattr(init_db, "use_azure", lambda: None)
    monkeypatch.setattr(init_db, "create_database", fail)
    monkeypatch.setattr(init_db, "get_connection", fail)
    monkeypatch.setattr("sys.stdin", io.StringIO("evet\n"))
    with pytest.raises(SystemExit):
        init_db.main()


def test_collation_check(conn):
    init_db.check_collation(conn)


def test_wrong_collation_is_refused(conn, monkeypatch):
    monkeypatch.setattr(init_db, "COLLATION", "Latin1_General_CI_AS")
    with pytest.raises(SystemExit, match="Turkish_CI_AS"):
        init_db.check_collation(conn)


def test_azure_user_statement(tx):
    show = create_app_user.AZURE_USER_SQL.replace(
        "EXEC sp_executesql @Sql", "SELECT @Sql"
    )
    assert show != create_app_user.AZURE_USER_SQL
    made = tx.execute(show, "yeni_kullanici", "Pa'rola1").fetchval()
    assert made == "CREATE USER [yeni_kullanici] WITH PASSWORD = 'Pa''rola1'"
    changed = tx.execute(show, "rol_uygulama", "Parola1").fetchval()
    assert changed.startswith("ALTER USER [rol_uygulama]")


def test_sql_server_understands_the_azure_user_statement(tx):
    # Error 33233 or a permission error, not a syntax error: the local
    # database does not allow users with their own password.
    with pytest.raises(pyodbc.Error) as error:
        tx.execute(create_app_user.AZURE_USER_SQL, "yeni_kullanici", "Parola-12345")
    assert "(33233)" in str(error.value) or "(15247)" in str(error.value)


def test_setup_writes_the_published_settings(tmp_path):
    path = tmp_path / ".env.azure"
    users, passwords = iter(["yonetici"]), iter(["yonetici-parola-1"])
    added = setup_env.update_env(
        path,
        lambda: next(users),
        lambda: next(passwords),
        lambda filled: setup_env.azure_lines(
            filled, lambda: SERVER, lambda: "misafir", lambda: "misafir-parola-1"
        ),
    )
    text = path.read_text(encoding="utf-8")
    assert f"DB_SERVER={SERVER}\n" in text and "COOKIE_SECURE=yes\n" in text
    assert "GUEST_USER=misafir\n" in text
    assert "parola-1" not in text
    assert len(added) == 8
