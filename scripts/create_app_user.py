"""Create the limited SQL Server login that the web app uses.

Usage: python -m scripts.create_app_user [--azure]  (after scripts.init_db)

Connects with the Windows account. Makes a random password if .env has none,
creates the login (or resets its password), adds the database user to
rol_uygulama (db/04_app_role.sql) and switches .env to DB_AUTH=sql.
SQL Server must accept SQL logins (mixed mode); see README.
No password is printed.

With --azure the user is made inside the database in .env.azure, without a
server login, and the password goes to .env.azure.
"""

import argparse
import secrets
import string
import sys

from app.db import DATABASE_NAME_PATTERN, database_name, get_connection
from scripts.azure import AZURE_ENV_PATH, use_azure
from scripts.setup_env import ENV_PATH, SETTING

DEFAULT_USER = "ciftlik_app"
ROLE = "rol_uygulama"

# CREATE LOGIN does not take parameters, so the statement is built inside
# SQL Server. QUOTENAME puts the name in brackets and doubles any quote in
# the password, and both values arrive as parameters, not as SQL text.
LOGIN_SQL = """
DECLARE @Ad SYSNAME = ?, @Parola NVARCHAR(128) = ?, @Veritabani SYSNAME = ?;
DECLARE @Sql NVARCHAR(MAX) =
    CASE WHEN SUSER_ID(@Ad) IS NULL
        THEN 'CREATE LOGIN ' + QUOTENAME(@Ad)
             + ' WITH PASSWORD = ' + QUOTENAME(@Parola, '''')
             + ', CHECK_POLICY = ON, DEFAULT_DATABASE = ' + QUOTENAME(@Veritabani)
        ELSE 'ALTER LOGIN ' + QUOTENAME(@Ad)
             + ' WITH PASSWORD = ' + QUOTENAME(@Parola, '''')
    END;
EXEC sp_executesql @Sql;
"""

# Azure SQL has no DEFAULT_DATABASE or CHECK_POLICY option. A user with its own
# password exists only in this database and cannot reach the server.
AZURE_USER_SQL = """
DECLARE @Ad SYSNAME = ?, @Parola NVARCHAR(128) = ?;
DECLARE @Sql NVARCHAR(MAX) =
    CASE WHEN DATABASE_PRINCIPAL_ID(@Ad) IS NULL THEN 'CREATE' ELSE 'ALTER' END
    + ' USER ' + QUOTENAME(@Ad) + ' WITH PASSWORD = ' + QUOTENAME(@Parola, '''');
EXEC sp_executesql @Sql;
"""

USER_SQL = """
DECLARE @Ad SYSNAME = ?, @Rol SYSNAME = ?;
IF DATABASE_PRINCIPAL_ID(@Rol) IS NULL
    THROW 50101, 'Rol yok. Önce python -m scripts.init_db çalıştır.', 1;
IF DATABASE_PRINCIPAL_ID(@Ad) IS NULL
BEGIN
    DECLARE @Olustur NVARCHAR(MAX) =
        'CREATE USER ' + QUOTENAME(@Ad) + ' FOR LOGIN ' + QUOTENAME(@Ad);
    EXEC sp_executesql @Olustur;
END;
DECLARE @Ekle NVARCHAR(MAX) =
    'ALTER ROLE ' + QUOTENAME(@Rol) + ' ADD MEMBER ' + QUOTENAME(@Ad);
EXEC sp_executesql @Ekle;
"""


def make_password(length=32):
    """Random password that meets the Windows complexity policy."""
    alphabet = string.ascii_letters + string.digits
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(length))
        if (
            any(c.islower() for c in password)
            and any(c.isupper() for c in password)
            and any(c.isdigit() for c in password)
        ):
            return password


def read_env(text):
    values = {}
    for line in text.splitlines():
        match = SETTING.match(line)
        if match:
            values[match.group(1)] = match.group(2).strip("'\"")
    return values


def write_env(path, text, changes):
    """Sets the given settings in .env and keeps every other line."""
    lines = [
        line
        for line in text.splitlines()
        if not (SETTING.match(line) and SETTING.match(line).group(1) in changes)
    ]
    lines += [f"{name}={value}" for name, value in changes.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def app_settings(values):
    """User name and password for the app. A missing password is made here."""
    user = values.get("DB_USER") or DEFAULT_USER
    if not DATABASE_NAME_PATTERN.match(user):
        raise ValueError("DB_USER yalnızca harf, rakam ve alt çizgi içerebilir.")
    password = values.get("DB_PASSWORD") or make_password()
    return {"DB_AUTH": "sql", "DB_USER": user, "DB_PASSWORD": password}


def create_login(user, password, database):
    with get_connection("master", autocommit=True, admin=True) as conn:
        conn.execute(LOGIN_SQL, user, password, database)
    with get_connection(database, autocommit=True, admin=True) as conn:
        conn.execute(USER_SQL, user, ROLE)


def create_azure_user(user, password, database):
    with get_connection(database, autocommit=True, admin=True) as conn:
        conn.execute(AZURE_USER_SQL, user, password)
        conn.execute(USER_SQL, user, ROLE)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--azure", action="store_true")
    if parser.parse_args().azure:
        use_azure()
        path, create = AZURE_ENV_PATH, create_azure_user
    else:
        path, create = ENV_PATH, create_login
    text = path.read_text(encoding="utf-8")
    settings = app_settings(read_env(text))
    create(settings["DB_USER"], settings["DB_PASSWORD"], database_name())
    write_env(path, text, settings)
    print(f"{settings['DB_USER']} kullanıcısı hazır, {path.name} güncellendi.")


if __name__ == "__main__":
    sys.exit(main())
