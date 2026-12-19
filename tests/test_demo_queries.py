"""db/demo/queries.sql runs in SSMS without errors and leaves the data as it was."""

from app.db import PROJECT_ROOT
from scripts.init_db import split_batches

DEMO_FILE = PROJECT_ROOT / "db" / "demo" / "queries.sql"
# Error numbers the procedure and trigger blocks must show, in file order.
EXPECTED_ERRORS = [50004, 50001, 50001, 50002, 50003, 50005, 50005]


def run_batch(conn, batch):
    """Every result set of the batch, as lists of rows."""
    cursor = conn.execute(batch)
    results = []
    while True:
        if cursor.description:
            results.append(cursor.fetchall())
        if not cursor.nextset():
            return results


def snapshot(conn):
    return conn.execute(
        "SELECT (SELECT COUNT(*) FROM SatisKalemi), (SELECT SUM(Miktar) FROM Hasat), "
        "(SELECT CHECKSUM_AGG(CHECKSUM(EkimId, UrunId)) FROM Ekim)"
    ).fetchone()


def test_demo_file_is_not_run_by_init_db():
    db_dir = PROJECT_ROOT / "db"
    assert DEMO_FILE not in set(db_dir.glob("*.sql"))


def test_demo_queries_show_rows_and_errors(tx):
    before = tuple(snapshot(tx))
    results = []
    for batch in split_batches(DEMO_FILE.read_text(encoding="utf-8")):
        results.extend(run_batch(tx, batch))

    assert all(rows for rows in results)
    errors = [
        rows[0].HataNo
        for rows in results
        if rows and rows[0].cursor_description[0][0] == "HataNo"
    ]
    assert errors == EXPECTED_ERRORS
    assert tuple(snapshot(tx)) == before
