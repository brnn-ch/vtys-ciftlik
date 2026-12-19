from datetime import date
from decimal import Decimal

import pytest

from app.tables import TABLES, menu, parse_form, parse_value

EKIM = TABLES["Ekim"]
MUSTERI = TABLES["Musteri"]
SERA = TABLES["Sera"]


def test_every_schema_table_is_described():
    assert set(TABLES) == {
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


def test_menu_follows_farm_order_and_hides_sale_items():
    groups = menu()
    assert [name for name, _ in groups] == ["Alan", "Üretim", "Satış"]
    shown = {t.name for _, tables in groups for t in tables}
    assert "SatisKalemi" not in shown
    assert len(shown) == 9


def test_foreign_keys_point_to_tables_with_options():
    for table in TABLES.values():
        for column in table.columns:
            # A sale item's sale is fixed by the page it is added on.
            if column.kind == "fk" and column.references != table.parent:
                assert TABLES[column.references].options_sql, column.name


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("12,5", Decimal("12.5")),
        ("1 250.75", Decimal("1250.75")),
        ("0.01", Decimal("0.01")),
    ],
)
def test_decimal_accepts_comma_and_dot(raw, expected):
    assert parse_value(SERA.column("AlanM2"), raw) == (expected, None)


@pytest.mark.parametrize(
    "raw, message",
    [
        ("", "Bu alan zorunlu."),
        ("abc", "Sayı gir"),
        ("1,234", "2 basamak"),
        ("0", "büyük olmalı"),
        ("-5", "büyük olmalı"),
        ("100000000", "çok büyük"),
        ("NaN", "Sayı gir"),
    ],
)
def test_decimal_rejects_bad_values(raw, message):
    value, error = parse_value(SERA.column("AlanM2"), raw)
    assert value is None and message in error


def test_zero_is_allowed_where_check_allows_it():
    assert parse_value(EKIM.column("TohumMaliyeti"), "0") == (Decimal(0), None)


def test_choice_must_be_in_list():
    column = TABLES["Parsel"].column("ToprakTuru")
    assert parse_value(column, "Killi") == ("Killi", None)
    assert parse_value(column, "Taşlı")[1] == "Listeden bir değer seç."


def test_fk_must_be_existing_id():
    column = EKIM.column("ParselId")
    assert parse_value(column, "3", {1, 2, 3}) == (3, None)
    assert parse_value(column, "9", {1, 2, 3})[1] == "Listeden bir kayıt seç."
    assert parse_value(column, "1 OR 1=1", {1})[1] == "Listeden bir kayıt seç."


def test_optional_values_become_null():
    assert parse_value(SERA.column("KurulusTarihi"), "  ") == (None, None)
    assert parse_value(TABLES["Parsel"].column("SeraId"), "") == (None, None)


def test_bool_from_checkbox():
    column = SERA.column("IsitmaVar")
    assert parse_value(column, "on") == (True, None)
    assert parse_value(column, None) == (False, None)


def test_text_length_and_phone_pattern():
    assert (
        parse_value(SERA.column("Ad"), "x" * 51)[1] == "En fazla 50 karakter olabilir."
    )
    phone = MUSTERI.column("Telefon")
    assert parse_value(phone, "05551234567") == ("05551234567", None)
    assert "11 rakam" in parse_value(phone, "5551234")[1]


def test_date_parsing():
    column = EKIM.column("EkimTarihi")
    assert parse_value(column, "2026-03-01") == (date(2026, 3, 1), None)
    assert parse_value(column, "2026-02-30")[1] == "Geçerli bir tarih gir."


def test_ekim_dates_must_be_in_order():
    form = {
        "ParselId": "1",
        "UrunId": "1",
        "EkimTarihi": "2026-05-01",
        "TahminiHasatTarihi": "2026-04-01",
        "TohumMaliyeti": "0",
        "Durum": "Devam",
    }
    _values, errors = parse_form(EKIM, form, {"ParselId": {1}, "UrunId": {1}})
    assert "TahminiHasatTarihi" in errors


def test_parse_form_collects_every_error():
    _values, errors = parse_form(
        MUSTERI, {"Ad": "", "Tur": "X", "Telefon": "1", "Sehir": ""}
    )
    assert set(errors) == {"Ad", "Tur", "Telefon", "Sehir"}


def test_trail_shows_group_and_list_and_follows_the_parent():
    assert TABLES["Ekim"].trail == "Üretim • Ekimler"
    # Sale items have no menu group; they show their sale's place instead.
    assert TABLES["SatisKalemi"].trail == TABLES["Satis"].trail == "Satış • Satışlar"
