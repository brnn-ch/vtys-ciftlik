"""The app connects as a limited user (db/04_app_role.sql, create_app_user)."""

import os

import pyodbc
import pytest

from scripts import create_app_user as setup

limited = pytest.mark.skipif(
    os.getenv("DB_AUTH", "").lower() != "sql",
    reason="Uygulama SQL kullanıcısıyla bağlanmıyor (DB_AUTH=sql değil).",
)


@limited
def test_app_user_is_not_an_admin(conn):
    row = conn.execute(
        "SELECT IS_SRVROLEMEMBER('sysadmin') AS sa, IS_MEMBER('db_owner') AS owner, "
        "IS_ROLEMEMBER('rol_uygulama') AS app"
    ).fetchone()
    assert (row.sa, row.owner, row.app) == (0, 0, 1)


@limited
@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE Deneme (Id INT)",
        "DROP TABLE Sera",
        "ALTER TABLE Sera ADD Deneme INT",
        "DROP VIEW vw_UrunStok",
        "DISABLE TRIGGER trg_SatisKalemi_Stok ON SatisKalemi",
        "CREATE DATABASE ciftlik_deneme",
    ],
)
def test_app_user_cannot_change_the_schema(tx, statement):
    with pytest.raises(pyodbc.Error):
        tx.execute(statement)


@limited
def test_app_user_can_use_tables_views_and_procedures(conn):
    checks = [
        ("dbo.SatisKalemi", "INSERT"),
        ("dbo.SatisKalemi", "DELETE"),
        ("dbo.vw_UrunStok", "SELECT"),
        ("dbo.sp_SatisKalemiEkle", "EXECUTE"),
    ]
    for name, permission in checks:
        allowed = conn.execute(
            "SELECT HAS_PERMS_BY_NAME(?, 'OBJECT', ?)", name, permission
        ).fetchval()
        assert allowed == 1, (name, permission)


def test_made_password_is_long_and_mixed():
    password = setup.make_password()
    assert len(password) == 32
    assert any(c.islower() for c in password)
    assert any(c.isupper() for c in password)
    assert any(c.isdigit() for c in password)


def test_app_settings_keep_existing_values():
    values = {"DB_USER": "uygulama", "DB_PASSWORD": "Var0lanParola"}
    assert setup.app_settings(values) == {
        "DB_AUTH": "sql",
        "DB_USER": "uygulama",
        "DB_PASSWORD": "Var0lanParola",
    }


def test_app_settings_fill_in_user_and_password():
    settings = setup.app_settings({"DB_USER": "", "DB_PASSWORD": ""})
    assert settings["DB_USER"] == setup.DEFAULT_USER
    assert len(settings["DB_PASSWORD"]) == 32


@pytest.mark.parametrize("name", ["a b", "x];DROP", "1abc"])
def test_app_settings_reject_bad_user_name(name):
    with pytest.raises(ValueError):
        setup.app_settings({"DB_USER": name})


def test_write_env_changes_only_given_settings(tmp_path):
    path = tmp_path / ".env"
    text = "DB_SERVER=x\nDB_AUTH=windows\n# not\nDB_PASSWORD=\n"
    setup.write_env(path, text, {"DB_AUTH": "sql", "DB_PASSWORD": "Yeni1"})
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines == ["DB_SERVER=x", "# not", "DB_AUTH=sql", "DB_PASSWORD=Yeni1"]
