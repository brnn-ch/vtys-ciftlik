"""Create the database and run every SQL file in db/ in name order.

Usage: python -m scripts.init_db [--azure]
Warning: the schema file drops the tables, so existing data is lost.

With --azure the database in .env.azure is set up. It must already exist:
CREATE DATABASE on Azure could open a paid one. The script asks before it
deletes anything there.
"""

import argparse
import re
import sys

from app.db import PROJECT_ROOT, database_name, get_connection
from scripts.azure import use_azure

SQL_DIR = PROJECT_ROOT / "db"
COLLATION = "Turkish_CI_AS"
# pyodbc cannot run the GO keyword; it is a batch separator of SSMS and sqlcmd.
BATCH_SEPARATOR = re.compile(r"^\s*GO\s*$", re.IGNORECASE | re.MULTILINE)


def split_batches(sql):
    return [batch.strip() for batch in BATCH_SEPARATOR.split(sql) if batch.strip()]


def create_database(name):
    # CREATE DATABASE cannot run inside a transaction, so autocommit is on.
    # The name is checked by database_name() and quoted with brackets.
    # The SQL files write Turkish text as plain '...' strings, which use the
    # database's code page. Turkish_CI_AS has every Turkish letter, so it is
    # fixed here instead of taking the server's default.
    with get_connection("master", autocommit=True, admin=True) as conn:
        if conn.execute("SELECT DB_ID(?)", name).fetchval() is None:
            conn.execute(f"CREATE DATABASE [{name}] COLLATE {COLLATION}")
            print(f"{name} veri tabanı oluşturuldu.")


def check_collation(conn):
    found = conn.execute(
        "SELECT CONVERT(NVARCHAR(128), DATABASEPROPERTYEX(DB_NAME(), 'Collation'))"
    ).fetchval()
    if found != COLLATION:
        raise SystemExit(f"Veri tabanı {found} ile açılmış, {COLLATION} olmalı.")


def confirm_reset(name, ask=input):
    print(f"{name} içindeki bütün tablolar silinip örnek veriyle yeniden kurulacak.")
    if ask("Onaylamak için veri tabanının adını yaz: ").strip() != name:
        raise SystemExit("Vazgeçildi, hiçbir şey değişmedi.")


def run_sql_file(conn, path):
    for batch in split_batches(path.read_text(encoding="utf-8")):
        conn.execute(batch)
    conn.commit()
    print(f"{path.name} çalıştırıldı.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--azure", action="store_true")
    azure = parser.parse_args().azure
    if azure:
        use_azure()
    name = database_name()
    if azure:
        confirm_reset(name)
    else:
        create_database(name)
    conn = get_connection(name, admin=True)
    try:
        check_collation(conn)
        for path in sorted(SQL_DIR.glob("*.sql")):
            run_sql_file(conn, path)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
