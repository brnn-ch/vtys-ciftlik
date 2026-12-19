"""Views, procedures and triggers in db/03_objects.sql."""

from datetime import date, timedelta

import pyodbc
import pytest

VIEWS = [
    "vw_UrunStok",
    "vw_ParselVerim",
    "vw_UrunGelirMaliyet",
    "vw_MusteriSatis",
    "vw_AylikGelir",
    "vw_SulamaVerim",
    "vw_EnCokSatanUrun",
]


def total_revenue(conn):
    return conn.execute("SELECT SUM(Miktar * BirimFiyat) FROM SatisKalemi").fetchval()


@pytest.mark.parametrize("view", VIEWS)
def test_view_returns_rows(conn, view):
    # The names come from the list above, not from user input.
    assert conn.execute(f"SELECT COUNT(*) FROM {view}").fetchval() > 0


def test_stock_is_harvest_minus_sales(conn):
    row = conn.execute(
        "SELECT SUM(HasatMiktari) AS h, SUM(SatilanMiktar) AS s, SUM(Stok) AS st "
        "FROM vw_UrunStok"
    ).fetchone()
    assert row.h == conn.execute("SELECT SUM(Miktar) FROM Hasat").fetchval()
    assert row.s == conn.execute("SELECT SUM(Miktar) FROM SatisKalemi").fetchval()
    assert row.st == row.h - row.s


def test_sample_data_has_no_negative_stock(conn):
    assert conn.execute("SELECT COUNT(*) FROM vw_UrunStok WHERE Stok < 0").fetchval() == 0


def test_plot_yield_adds_up_to_all_harvests(conn):
    total = conn.execute("SELECT SUM(ToplamHasat) FROM vw_ParselVerim").fetchval()
    assert total == conn.execute("SELECT SUM(Miktar) FROM Hasat").fetchval()


def test_product_costs_are_not_inflated_by_joins(conn):
    row = conn.execute(
        "SELECT SUM(Gelir) AS g, SUM(TohumMaliyeti) AS t, SUM(GubreMaliyeti) AS gb, "
        "SUM(Kar) AS k FROM vw_UrunGelirMaliyet"
    ).fetchone()
    assert row.g == total_revenue(conn)
    assert row.t == conn.execute("SELECT SUM(TohumMaliyeti) FROM Ekim").fetchval()
    assert row.gb == conn.execute("SELECT SUM(Maliyet) FROM Gubreleme").fetchval()
    assert row.k == row.g - row.t - row.gb


def test_customer_totals_match_sales(conn):
    row = conn.execute(
        "SELECT SUM(ToplamTutar) AS t, SUM(SatisSayisi) AS n, COUNT(*) AS c "
        "FROM vw_MusteriSatis"
    ).fetchone()
    assert row.t == total_revenue(conn)
    assert row.n == conn.execute("SELECT COUNT(*) FROM Satis").fetchval()
    assert row.c == conn.execute("SELECT COUNT(*) FROM Musteri").fetchval()


def test_monthly_revenue_adds_up(conn):
    total = conn.execute("SELECT SUM(Gelir) FROM vw_AylikGelir").fetchval()
    assert total == total_revenue(conn)


def test_irrigation_view_lists_every_harvested_sowing(conn):
    count = conn.execute("SELECT COUNT(*) FROM vw_SulamaVerim").fetchval()
    expected = conn.execute("SELECT COUNT(DISTINCT EkimId) FROM Hasat").fetchval()
    assert count == expected


def test_best_seller_is_ranked_first(conn):
    row = conn.execute(
        "SELECT TOP 1 Sira, Gelir FROM vw_EnCokSatanUrun ORDER BY Gelir DESC"
    ).fetchone()
    assert row.Sira == 1


@pytest.fixture
def free_slot(tx):
    """A product in stock and a sale that does not have it yet."""
    product = tx.execute(
        "SELECT TOP 1 UrunId, Stok FROM vw_UrunStok WHERE Stok >= 2 ORDER BY UrunId"
    ).fetchone()
    sale_id = tx.execute(
        "SELECT TOP 1 SatisId FROM Satis WHERE SatisId NOT IN "
        "(SELECT SatisId FROM SatisKalemi WHERE UrunId = ?) ORDER BY SatisId",
        product.UrunId,
    ).fetchval()
    return sale_id, product.UrunId, product.Stok


def stock_of(conn, product_id):
    return conn.execute(
        "SELECT Stok FROM vw_UrunStok WHERE UrunId = ?", product_id
    ).fetchval()


def test_add_item_procedure_uses_list_price(tx, free_slot):
    sale_id, product_id, stock = free_slot
    item_id = tx.execute(
        "EXEC sp_SatisKalemiEkle ?, ?, ?", sale_id, product_id, 1
    ).fetchval()
    row = tx.execute(
        "SELECT k.Miktar, k.BirimFiyat, u.BirimFiyat AS Liste "
        "FROM SatisKalemi AS k JOIN Urun AS u ON u.UrunId = k.UrunId "
        "WHERE k.SatisKalemiId = ?",
        item_id,
    ).fetchone()
    assert row.Miktar == 1
    assert row.BirimFiyat == row.Liste
    assert stock_of(tx, product_id) == stock - 1


def test_add_item_procedure_rejects_more_than_stock(tx, free_slot):
    sale_id, product_id, stock = free_slot
    with pytest.raises(pyodbc.Error, match="STOK_YETERSIZ"):
        tx.execute(
            "EXEC sp_SatisKalemiEkle ?, ?, ?", sale_id, product_id, stock + 1
        ).fetchall()
    assert stock_of(tx, product_id) == stock


def test_date_range_report_covers_all_sales(conn):
    rows = conn.execute(
        "EXEC sp_TarihAraligiRaporu ?, ?", date(2000, 1, 1), date(2100, 1, 1)
    ).fetchall()
    assert sum(row.Gelir for row in rows) == total_revenue(conn)
    assert [row.Gelir for row in rows] == sorted(
        (row.Gelir for row in rows), reverse=True
    )


def test_date_range_report_rejects_reversed_dates(conn):
    with pytest.raises(pyodbc.Error, match="TARIH_ARALIGI"):
        conn.execute(
            "EXEC sp_TarihAraligiRaporu ?, ?", date(2025, 2, 1), date(2025, 1, 1)
        ).fetchall()


def test_stock_trigger_rejects_direct_insert(tx, free_slot):
    sale_id, product_id, stock = free_slot
    with pytest.raises(pyodbc.Error, match="STOK_YETERSIZ"):
        tx.execute(
            "INSERT INTO SatisKalemi (SatisId, UrunId, Miktar, BirimFiyat) "
            "VALUES (?, ?, ?, 10)",
            sale_id,
            product_id,
            stock + 1,
        )
    assert stock_of(tx, product_id) == stock


def test_stock_trigger_allows_selling_all_stock(tx, free_slot):
    sale_id, product_id, stock = free_slot
    tx.execute(
        "INSERT INTO SatisKalemi (SatisId, UrunId, Miktar, BirimFiyat) "
        "VALUES (?, ?, ?, 10)",
        sale_id,
        product_id,
        stock,
    )
    assert stock_of(tx, product_id) == 0


def test_stock_trigger_rejects_raising_an_item(tx):
    item = tx.execute(
        "SELECT TOP 1 k.SatisKalemiId, k.Miktar, s.Stok "
        "FROM SatisKalemi AS k JOIN vw_UrunStok AS s ON s.UrunId = k.UrunId "
        "ORDER BY k.SatisKalemiId"
    ).fetchone()
    with pytest.raises(pyodbc.Error, match="STOK_YETERSIZ"):
        tx.execute(
            "UPDATE SatisKalemi SET Miktar = ? WHERE SatisKalemiId = ?",
            item.Miktar + item.Stok + 1,
            item.SatisKalemiId,
        )


def sowing(conn, status):
    return conn.execute(
        "SELECT TOP 1 EkimId, EkimTarihi FROM Ekim WHERE Durum = ? ORDER BY EkimId",
        status,
    ).fetchone()


def add_harvest(conn, sowing_id, day):
    conn.execute(
        "INSERT INTO Hasat (EkimId, Tarih, Miktar, Kalite) VALUES (?, ?, 5, 'A')",
        sowing_id,
        day,
    )


def test_harvest_trigger_allows_valid_harvest(tx):
    row = sowing(tx, "Devam")
    add_harvest(tx, row.EkimId, row.EkimTarihi + timedelta(days=60))


def test_harvest_trigger_rejects_cancelled_sowing(tx):
    row = sowing(tx, "İptal")
    with pytest.raises(pyodbc.Error, match="IPTAL_EKIM"):
        add_harvest(tx, row.EkimId, row.EkimTarihi + timedelta(days=60))


def test_harvest_trigger_rejects_date_before_sowing(tx):
    row = sowing(tx, "Devam")
    with pytest.raises(pyodbc.Error, match="HASAT_TARIHI"):
        add_harvest(tx, row.EkimId, row.EkimTarihi - timedelta(days=1))


def sold_out_harvest(conn):
    """A harvest of a product whose stock is smaller than that harvest."""
    return conn.execute(
        "SELECT TOP 1 h.HasatId, h.Miktar, s.Stok, e.EkimId "
        "FROM Hasat AS h JOIN Ekim AS e ON e.EkimId = h.EkimId "
        "JOIN vw_UrunStok AS s ON s.UrunId = e.UrunId "
        "WHERE s.Stok + 1 < h.Miktar ORDER BY h.HasatId"
    ).fetchone()


def test_harvest_trigger_rejects_deleting_sold_harvest(tx):
    row = sold_out_harvest(tx)
    with pytest.raises(pyodbc.Error, match="STOK_EKSI"):
        tx.execute("DELETE FROM Hasat WHERE HasatId = ?", row.HasatId)


def test_harvest_trigger_rejects_lowering_sold_harvest(tx):
    row = sold_out_harvest(tx)
    with pytest.raises(pyodbc.Error, match="STOK_EKSI"):
        tx.execute(
            "UPDATE Hasat SET Miktar = ? WHERE HasatId = ?",
            row.Miktar - row.Stok - 1,
            row.HasatId,
        )


def test_harvest_trigger_allows_deleting_unsold_harvest(tx):
    row = tx.execute(
        "SELECT TOP 1 h.HasatId FROM Hasat AS h "
        "JOIN Ekim AS e ON e.EkimId = h.EkimId "
        "JOIN vw_UrunStok AS s ON s.UrunId = e.UrunId "
        "WHERE s.Stok >= h.Miktar ORDER BY h.HasatId"
    ).fetchone()
    tx.execute("DELETE FROM Hasat WHERE HasatId = ?", row.HasatId)


def test_sowing_trigger_rejects_moving_sold_harvest(tx):
    row = sold_out_harvest(tx)
    other = tx.execute(
        "SELECT TOP 1 UrunId FROM Urun WHERE UrunId <> "
        "(SELECT UrunId FROM Ekim WHERE EkimId = ?)",
        row.EkimId,
    ).fetchval()
    with pytest.raises(pyodbc.Error, match="STOK_EKSI"):
        tx.execute("UPDATE Ekim SET UrunId = ? WHERE EkimId = ?", other, row.EkimId)
