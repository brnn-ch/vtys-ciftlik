"""Points the setup scripts at the Azure database instead of the local one."""

import os
import re
from getpass import getpass

from dotenv import dotenv_values

from app.db import PROJECT_ROOT, database_name

AZURE_ENV_PATH = PROJECT_ROOT / ".env.azure"
SERVER_PATTERN = re.compile(
    r"(tcp:)?[a-z0-9-]+\.database\.windows\.net(,1433)?", re.IGNORECASE
)
DB_SETTINGS = (
    "DB_SERVER",
    "DB_NAME",
    "DB_AUTH",
    "DB_USER",
    "DB_PASSWORD",
    "DB_DRIVER",
)


def is_azure_server(name):
    return SERVER_PATTERN.fullmatch(name) is not None


def use_azure(path=AZURE_ENV_PATH, ask_user=input, ask_password=getpass):
    """Loads .env.azure and asks for the server admin's login.

    The login is kept only in this process, never in a file.
    """
    values = dotenv_values(path)
    server = values.get("DB_SERVER") or ""
    if not is_azure_server(server):
        raise SystemExit(
            f"{path.name} içinde DB_SERVER bir Azure SQL adresi olmalı. "
            "Önce python -m scripts.setup_env --azure çalıştır."
        )
    # Every local setting is dropped first, so a name that is missing from
    # .env.azure cannot fall back to the local database.
    for name in DB_SETTINGS:
        os.environ.pop(name, None)
        if values.get(name):
            os.environ[name] = values[name]
    os.environ["DB_TRUST_CERT"] = "no"
    print(f"Sunucu: {server}, veri tabanı: {database_name()}")
    os.environ["DB_ADMIN_USER"] = ask_user("Azure SQL yönetici adı: ").strip()
    os.environ["DB_ADMIN_PASSWORD"] = ask_password("Azure SQL yönetici parolası: ")
