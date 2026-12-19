"""Runs against the real database; every change is rolled back."""

from datetime import date
from decimal import Decimal

import pyodbc
import pytest

from app import crud
from app.tables import TABLES

SERA = TABLES["Sera"]


def new_sera(**changes):
    values = {
        "Ad": "Test serası",
        "AlanM2": Decimal("120.50"),
        "IsitmaVar": True,
        "KurulusTarihi": date(2024, 1, 15),
    }
    values.update(changes)
    return values


@pytest.mark.parametrize("name", list(TABLES))
def test_every_list_query_runs(conn, name):
    table = TABLES[name]
    rows, total = crud.list_rows(conn, table)
    assert total > 0
    assert 0 < len(rows) <= crud.PAGE_SIZE
    for column in table.list_columns:
        assert column.alias in rows[0]


@pytest.mark.parametrize("name", [n for n, t in TABLES.items() if t.options_sql])
def test_every_options_query_runs(conn, name):
    assert crud.options(conn, TABLES[name])


def test_insert_get_update_delete(tx):
    new_id = crud.insert_row(tx, SERA, new_sera())
    assert crud.get_row(tx, SERA, new_id)["Ad"] == "Test serası"

    assert crud.update_row(tx, SERA, new_id, new_sera(Ad="Yeni ad")) == 1
    assert crud.get_row(tx, SERA, new_id)["Ad"] == "Yeni ad"

    assert crud.delete_row(tx, SERA, new_id) == 1
    assert crud.get_row(tx, SERA, new_id) is None


def test_pages_do_not_overlap(conn):
    table = TABLES["Sulama"]
    first, total = crud.list_rows(conn, table, page=1)
    second, _ = crud.list_rows(conn, table, page=2)
    assert total > crud.PAGE_SIZE
    assert not {r["Id"] for r in first} & {r["Id"] for r in second}


def test_search_uses_joined_names(conn):
    parsel = conn.execute("SELECT TOP 1 Ad FROM Parsel").fetchval()
    rows, total = crud.list_rows(conn, TABLES["Ekim"], search=parsel)
    assert total > 0
    assert all(parsel in row["ParselAdi"] for row in rows)


def test_search_text_is_not_sql(conn):
    _rows, total = crud.list_rows(conn, SERA, search="' OR 1=1 --")
    assert total == 0


def test_like_wildcards_match_literally(conn):
    _, total = crud.list_rows(conn, SERA, search="%")
    assert total == 0


def test_filters_limit_rows(conn):
    satis_id = conn.execute("SELECT TOP 1 SatisId FROM SatisKalemi").fetchval()
    rows, _ = crud.list_rows(conn, TABLES["SatisKalemi"], filters={"SatisId": satis_id})
    assert rows and all(row["SatisId"] == satis_id for row in rows)


def test_unique_violation_gets_friendly_message(tx):
    existing = tx.execute("SELECT TOP 1 Ad FROM Sera").fetchval()
    with pytest.raises(pyodbc.IntegrityError) as error:
        crud.insert_row(tx, SERA, new_sera(Ad=existing))
    assert crud.friendly_error(error.value) == "Bu adda bir sera zaten var."


def test_delete_with_children_gets_friendly_message(tx):
    sera_id = tx.execute(
        "SELECT TOP 1 SeraId FROM Parsel WHERE SeraId IS NOT NULL"
    ).fetchval()
    with pytest.raises(pyodbc.IntegrityError) as error:
        crud.delete_row(tx, SERA, sera_id)
    assert "bağlı parseller var" in crud.friendly_error(error.value)


def test_unknown_error_does_not_leak_details():
    message = crud.friendly_error(Exception("Invalid object name 'dbo.Gizli'"))
    assert message == crud.GENERIC_ERROR


def test_trigger_error_gets_friendly_message(tx):
    sowing_id = tx.execute(
        "SELECT TOP 1 EkimId FROM Ekim WHERE Durum = 'İptal'"
    ).fetchval()
    with pytest.raises(pyodbc.Error) as error:
        tx.execute(
            "INSERT INTO Hasat (EkimId, Tarih, Miktar, Kalite) "
            "VALUES (?, '2099-01-01', 1, 'A')",
            sowing_id,
        )
    assert crud.friendly_error(error.value) == crud.RULE_MESSAGES["IPTAL_EKIM"]


def test_rule_code_must_come_from_sql_server():
    # A code typed by a user inside a value is not enough.
    message = crud.friendly_error(Exception("Ad 'STOK_YETERSIZ: x' geçersiz"))
    assert message == crud.GENERIC_ERROR


def test_error_summary_keeps_only_codes():
    error = pyodbc.IntegrityError(
        "23000",
        "[23000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]Violation of "
        "UNIQUE KEY constraint 'UQ_Musteri_Telefon'. Cannot insert duplicate key in "
        "object 'dbo.Musteri'. The duplicate key value is (05321234567). "
        "(2627) (SQLExecDirectW)",
    )
    summary = crud.error_summary(error)
    assert summary == "sqlstate=23000 number=2627 rule=UQ_Musteri_Telefon"


def test_error_summary_names_trigger_rule():
    error = pyodbc.Error(
        "42000",
        "[42000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]STOK_YETERSIZ: "
        "Satılan miktar stoktan fazla. (50001) (SQLExecDirectW)",
    )
    assert crud.error_summary(error) == "sqlstate=42000 number=50001 rule=STOK_YETERSIZ"
