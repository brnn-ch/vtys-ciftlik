"""Create the database and run every SQL file in db/ in name order.

Usage: python -m scripts.init_db
Warning: the schema file drops the tables, so existing data is lost.
"""

import re
import sys

from app.db import PROJECT_ROOT, database_name, get_connection

SQL_DIR = PROJECT_ROOT / "db"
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
            conn.execute(f"CREATE DATABASE [{name}] COLLATE Turkish_CI_AS")
            print(f"{name} veri tabanı oluşturuldu.")


def run_sql_file(conn, path):
    for batch in split_batches(path.read_text(encoding="utf-8")):
        conn.execute(batch)
    conn.commit()
    print(f"{path.name} çalıştırıldı.")


def main():
    name = database_name()
    create_database(name)
    conn = get_connection(name, admin=True)
    try:
        for path in sorted(SQL_DIR.glob("*.sql")):
            run_sql_file(conn, path)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
