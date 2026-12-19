import pytest

from scripts.generate_seed import SEED_FILE, build_seed_sql

MINIMUM_ROWS = {
    "Sera": 3,
    "Parsel": 8,
    "Urun": 10,
    "Ekim": 20,
    "Sulama": 100,
    "Gubreleme": 40,
    "Hasat": 30,
    "Musteri": 12,
    "Satis": 50,
    "SatisKalemi": 100,
}


def test_seed_file_matches_generator():
    # Fails when the generator was changed but the SQL file was not rebuilt.
    assert SEED_FILE.read_text(encoding="utf-8") == build_seed_sql()


@pytest.mark.parametrize("table, minimum", MINIMUM_ROWS.items())
def test_table_has_sample_rows(conn, table, minimum):
    # Table names come from the constant above, not from user input.
    count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchval()
    assert count >= minimum


def test_sales_never_exceed_harvest_up_to_sale_date(conn):
    rows = conn.execute(
        """
        SELECT s.SatisId, k.UrunId
        FROM Satis s
        JOIN SatisKalemi k ON k.SatisId = s.SatisId
        WHERE (SELECT SUM(k2.Miktar)
               FROM SatisKalemi k2
               JOIN Satis s2 ON s2.SatisId = k2.SatisId
               WHERE k2.UrunId = k.UrunId AND s2.Tarih <= s.Tarih)
            > (SELECT COALESCE(SUM(h.Miktar), 0)
               FROM Hasat h
               JOIN Ekim e ON e.EkimId = h.EkimId
               WHERE e.UrunId = k.UrunId AND h.Tarih <= s.Tarih)
        """
    ).fetchall()
    assert rows == []


def test_every_sale_has_items(conn):
    count = conn.execute(
        "SELECT COUNT(*) FROM Satis s "
        "WHERE NOT EXISTS (SELECT 1 FROM SatisKalemi k WHERE k.SatisId = s.SatisId)"
    ).fetchval()
    assert count == 0


@pytest.mark.parametrize("table", ["Sulama", "Gubreleme", "Hasat"])
def test_field_work_is_not_before_sowing(conn, table):
    count = conn.execute(
        f"SELECT COUNT(*) FROM {table} t JOIN Ekim e ON e.EkimId = t.EkimId "
        "WHERE t.Tarih < e.EkimTarihi"
    ).fetchval()
    assert count == 0


def test_cancelled_sowing_has_no_harvest(conn):
    count = conn.execute(
        "SELECT COUNT(*) FROM Hasat h JOIN Ekim e ON e.EkimId = h.EkimId "
        "WHERE e.Durum = 'İptal'"
    ).fetchval()
    assert count == 0


def test_all_three_sowing_statuses_exist(conn):
    rows = conn.execute("SELECT DISTINCT Durum FROM Ekim").fetchall()
    assert {row.Durum for row in rows} == {"Devam", "Hasat edildi", "İptal"}
