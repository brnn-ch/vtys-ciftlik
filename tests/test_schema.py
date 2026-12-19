import pyodbc
import pytest

EXPECTED_TABLES = {
    "Sera",
    "Parsel",
    "Urun",
    "Ekim",
    "Sulama",
    "Gubreleme",
    "Hasat",
    "Musteri",
    "Satis",
    "SatisKalemi",
}

# (child table, parent table)
EXPECTED_FOREIGN_KEYS = {
    ("Parsel", "Sera"),
    ("Ekim", "Parsel"),
    ("Ekim", "Urun"),
    ("Sulama", "Ekim"),
    ("Gubreleme", "Ekim"),
    ("Hasat", "Ekim"),
    ("Satis", "Musteri"),
    ("SatisKalemi", "Satis"),
    ("SatisKalemi", "Urun"),
}


def test_all_tables_exist(conn):
    rows = conn.execute("SELECT name FROM sys.tables").fetchall()
    assert EXPECTED_TABLES <= {row.name for row in rows}


def test_foreign_keys_exist(conn):
    rows = conn.execute(
        """
        SELECT OBJECT_NAME(parent_object_id) AS child,
               OBJECT_NAME(referenced_object_id) AS parent
        FROM sys.foreign_keys
        """
    ).fetchall()
    assert EXPECTED_FOREIGN_KEYS <= {(row.child, row.parent) for row in rows}


def test_sale_items_are_deleted_with_their_sale(conn):
    row = conn.execute(
        """
        SELECT delete_referential_action_desc AS action
        FROM sys.foreign_keys
        WHERE OBJECT_NAME(parent_object_id) = 'SatisKalemi'
          AND OBJECT_NAME(referenced_object_id) = 'Satis'
        """
    ).fetchone()
    assert row.action == "CASCADE"


# Each statement must be rejected by a CHECK, UNIQUE or FOREIGN KEY constraint.
# Valid parent rows come from the sample data (id 1 exists in every table).
INVALID_STATEMENTS = {
    "sera_zero_area": (
        "CK_Sera_AlanM2",
        "INSERT INTO Sera (Ad, AlanM2) VALUES ('Test', 0)",
    ),
    "sera_duplicate_name": (
        "UQ_Sera_Ad",
        "INSERT INTO Sera (Ad, AlanM2) VALUES ('Sera 1', 100)",
    ),
    "parsel_unknown_soil": (
        "CK_Parsel_ToprakTuru",
        ("INSERT INTO Parsel (Ad, AlanM2, ToprakTuru) VALUES ('Test', 100, 'Kaya')"),
    ),
    "parsel_missing_greenhouse": (
        "FK_Parsel_Sera",
        (
            "INSERT INTO Parsel (Ad, AlanM2, ToprakTuru, SeraId) "
            "VALUES ('Test', 100, 'Killi', 9999)"
        ),
    ),
    "urun_unknown_unit": (
        "CK_Urun_Birim",
        (
            "INSERT INTO Urun (Ad, Cesit, Birim, BirimFiyat) "
            "VALUES ('Test', 'Test', 'ton', 10)"
        ),
    ),
    "urun_negative_price": (
        "CK_Urun_BirimFiyat",
        (
            "INSERT INTO Urun (Ad, Cesit, Birim, BirimFiyat) "
            "VALUES ('Test', 'Test', 'kg', -1)"
        ),
    ),
    "ekim_harvest_before_sowing": (
        "CK_Ekim_Tarihler",
        (
            "INSERT INTO Ekim (ParselId, UrunId, EkimTarihi, TahminiHasatTarihi) "
            "VALUES (1, 1, '2026-05-01', '2026-04-01')"
        ),
    ),
    "ekim_unknown_status": (
        "CK_Ekim_Durum",
        (
            "INSERT INTO Ekim (ParselId, UrunId, EkimTarihi, TahminiHasatTarihi, Durum) "
            "VALUES (1, 1, '2026-05-01', '2026-08-01', 'Bilinmiyor')"
        ),
    ),
    "sulama_zero_amount": (
        "CK_Sulama_MiktarLt",
        (
            "INSERT INTO Sulama (EkimId, Tarih, MiktarLt, Yontem) "
            "VALUES (1, '2026-05-01', 0, 'Damla')"
        ),
    ),
    "sulama_unknown_method": (
        "CK_Sulama_Yontem",
        (
            "INSERT INTO Sulama (EkimId, Tarih, MiktarLt, Yontem) "
            "VALUES (1, '2026-05-01', 10, 'Kova')"
        ),
    ),
    "gubreleme_negative_cost": (
        "CK_Gubreleme_Maliyet",
        (
            "INSERT INTO Gubreleme (EkimId, Tarih, GubreAdi, MiktarKg, Maliyet) "
            "VALUES (1, '2026-05-01', 'Test', 5, -1)"
        ),
    ),
    "hasat_negative_amount": (
        "CK_Hasat_Miktar",
        (
            "INSERT INTO Hasat (EkimId, Tarih, Miktar, Kalite) "
            "VALUES (1, '2026-05-01', -5, 'A')"
        ),
    ),
    "hasat_unknown_quality": (
        "CK_Hasat_Kalite",
        (
            "INSERT INTO Hasat (EkimId, Tarih, Miktar, Kalite) "
            "VALUES (1, '2026-05-01', 5, 'D')"
        ),
    ),
    "musteri_duplicate_phone": (
        "UQ_Musteri_Telefon",
        (
            "INSERT INTO Musteri (Ad, Tur, Telefon, Sehir) "
            "SELECT 'Test', 'Bireysel', Telefon, 'İzmir' FROM Musteri WHERE MusteriId = 1"
        ),
    ),
    "satis_unknown_customer": (
        "FK_Satis_Musteri",
        (
            "INSERT INTO Satis (MusteriId, Tarih, OdemeTuru) "
            "VALUES (9999, '2026-05-01', 'Nakit')"
        ),
    ),
    "satis_unknown_payment": (
        "CK_Satis_OdemeTuru",
        (
            "INSERT INTO Satis (MusteriId, Tarih, OdemeTuru) "
            "VALUES (1, '2026-05-01', 'Çek')"
        ),
    ),
    "kalem_zero_amount": (
        "CK_SatisKalemi_Miktar",
        (
            "INSERT INTO SatisKalemi (SatisId, UrunId, Miktar, BirimFiyat) "
            "VALUES (1, 1, 0, 10)"
        ),
    ),
    "kalem_duplicate_product": (
        "UQ_SatisKalemi_Satis_Urun",
        (
            "INSERT INTO SatisKalemi (SatisId, UrunId, Miktar, BirimFiyat) "
            "SELECT SatisId, UrunId, 1, 10 FROM SatisKalemi WHERE SatisKalemiId = 1"
        ),
    ),
}


@pytest.mark.parametrize(
    "constraint, statement", INVALID_STATEMENTS.values(), ids=INVALID_STATEMENTS
)
def test_constraint_rejects_invalid_row(tx, constraint, statement):
    # Checking the constraint name makes sure the row fails for the intended
    # reason and not, for example, because a parent row is missing.
    with pytest.raises(pyodbc.IntegrityError, match=constraint):
        tx.execute(statement)


def test_valid_row_is_accepted(tx):
    tx.execute("INSERT INTO Sera (Ad, AlanM2, IsitmaVar) VALUES ('Test Sera', 250, 1)")
    count = tx.execute("SELECT COUNT(*) FROM Sera WHERE Ad = 'Test Sera'").fetchval()
    assert count == 1


def test_deleting_sale_removes_its_items(tx):
    sale_id = tx.execute("SELECT TOP 1 SatisId FROM SatisKalemi").fetchval()
    assert sale_id is not None
    tx.execute("DELETE FROM Satis WHERE SatisId = ?", sale_id)
    left = tx.execute(
        "SELECT COUNT(*) FROM SatisKalemi WHERE SatisId = ?", sale_id
    ).fetchval()
    assert left == 0


def test_parcel_with_sowings_cannot_be_deleted(tx):
    parcel_id = tx.execute("SELECT TOP 1 ParselId FROM Ekim").fetchval()
    assert parcel_id is not None
    with pytest.raises(pyodbc.IntegrityError):
        tx.execute("DELETE FROM Parsel WHERE ParselId = ?", parcel_id)


def test_database_keeps_turkish_letters_in_plain_strings(conn):
    # The SQL files write Turkish text without the N prefix, which only works
    # when the database code page has the Turkish letters.
    collation = conn.execute(
        "SELECT CAST(DATABASEPROPERTYEX(DB_NAME(), 'Collation') AS NVARCHAR(100))"
    ).fetchval()
    assert collation == "Turkish_CI_AS"
    assert conn.execute("SELECT 'İptal ığşçöü ĞŞÇÖÜ'").fetchval() == "İptal ığşçöü ĞŞÇÖÜ"
    assert conn.execute("SELECT COUNT(*) FROM Parsel WHERE ToprakTuru = 'Tınlı'").fetchval() > 0
