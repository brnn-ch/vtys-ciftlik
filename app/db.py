import os
import re
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_DRIVER = "ODBC Driver 18 for SQL Server"
DATABASE_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")

PAUSED_DATABASE_ERROR = "(40613)"


class DatabaseUnavailable(Exception):
    def __init__(self, waking):
        super().__init__("database is waking up" if waking else "no connection")
        self.waking = waking


def read_setting(name):
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} ayarı .env dosyasında yok.")
    return value


def database_name():
    name = read_setting("DB_NAME")
    if not DATABASE_NAME_PATTERN.match(name):
        raise ValueError("DB_NAME yalnızca harf, rakam ve alt çizgi içerebilir.")
    return name


def build_connection_string(database=None, admin=False):
    driver = os.getenv("DB_DRIVER", "").strip() or DEFAULT_DRIVER
    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={read_setting('DB_SERVER')}",
        f"DATABASE={database or database_name()}",
    ]
    user_setting, password_setting = "DB_USER", "DB_PASSWORD"
    if not admin:
        auth = read_setting("DB_AUTH").lower()
    elif os.getenv("DB_ADMIN_USER"):
        auth = "sql"
        user_setting, password_setting = "DB_ADMIN_USER", "DB_ADMIN_PASSWORD"
    else:
        auth = "windows"
    if auth == "windows":
        parts.append("Trusted_Connection=yes")
    elif auth == "sql":
        password = read_setting(password_setting).replace("}", "}}")
        parts.append(f"UID={read_setting(user_setting)}")
        parts.append(f"PWD={{{password}}}")
    else:
        raise ValueError("DB_AUTH 'windows' ya da 'sql' olmalı.")
    if os.getenv("DB_TRUST_CERT", "no").strip().lower() == "yes":
        parts.append("TrustServerCertificate=yes")
    return ";".join(parts)


def get_connection(database=None, autocommit=False, admin=False):
    return pyodbc.connect(
        build_connection_string(database, admin),
        autocommit=autocommit,
        timeout=10,
    )
