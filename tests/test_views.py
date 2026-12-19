from datetime import date
from decimal import Decimal
from html import escape

import pytest

from app import crud
from app.tables import TABLES, menu
from app.views import format_cell, format_number, growth_percent

MENU_TABLES = [t.name for _, tables in menu() for t in tables]


def text(response):
    return response.get_data(as_text=True)


def sera_form(**changes):
    form = {"Ad": "Test serası", "AlanM2": "150,5", "KurulusTarihi": "2025-02-01"}
    form.update(changes)
    return form


def sera_id(conn, name):
    return conn.execute("SELECT SeraId FROM Sera WHERE Ad = ?", name).fetchval()


# Formatting


@pytest.mark.parametrize(
    "value, expected",
    [(Decimal("1234.5"), "1.234,50"), (1234567, "1.234.567"), (None, "")],
)
def test_turkish_number_format(value, expected):
    assert format_number(value) == expected


def test_cell_formats():
    assert format_cell(date(2026, 3, 9), "date") == "09.03.2026"
    assert format_cell(True, "bool") == "Evet"
    assert format_cell(None, "text") == ""


# Listing


def test_record_pages_need_login(client):
    assert client.get("/kayit/Sera").status_code == 302


@pytest.mark.parametrize("name", MENU_TABLES)
def test_every_list_page_loads(db_client, name):
    response = db_client.get(f"/kayit/{name}")
    assert response.status_code == 200
    assert TABLES[name].label in text(response)


@pytest.mark.parametrize(
    "path", ["/kayit/Gizli", "/kayit/SatisKalemi", "/kayit/sys.tables"]
)
def test_unknown_or_child_tables_give_404(db_client, path):
    assert db_client.get(path).status_code == 404


def test_list_shows_joined_names_not_ids(db_client, conn):
    parsel = conn.execute(
        "SELECT TOP 1 p.Ad FROM Ekim e JOIN Parsel p ON p.ParselId = e.ParselId"
    ).fetchval()
    assert parsel in text(db_client.get("/kayit/Ekim?q=" + parsel))


def test_pager_moves_between_pages(db_client):
    first = text(db_client.get("/kayit/Sulama"))
    assert "Sonraki sayfa" in first
    second = db_client.get("/kayit/Sulama?sayfa=2")
    assert "Sayfa 2 /" in text(second)


def test_bad_page_number_falls_back_to_first(db_client):
    assert "Sayfa 1 /" in text(db_client.get("/kayit/Sulama?sayfa=abc"))


def test_empty_search_says_so(db_client):
    assert "için kayıt bulunamadı" in text(db_client.get("/kayit/Sera?q=zzzz-yok"))


# Creating and editing


def test_create_saves_and_redirects(db_client, conn):
    response = db_client.post("/kayit/Sera/yeni", data=sera_form(IsitmaVar="on"))
    assert response.status_code == 302
    row = conn.execute(
        "SELECT AlanM2, IsitmaVar FROM Sera WHERE Ad = ?", "Test serası"
    ).fetchone()
    assert row.AlanM2 == Decimal("150.50") and row.IsitmaVar is True
    assert "Sera eklendi." in text(db_client.get("/kayit/Sera"))


def test_create_with_bad_values_shows_errors(db_client, conn):
    response = db_client.post("/kayit/Sera/yeni", data=sera_form(Ad="", AlanM2="-3"))
    assert response.status_code == 400
    body = text(response)
    assert "Bu alan zorunlu." in body
    assert "0 değerinden büyük olmalı." in body
    assert 'value="-3"' in body  # what the user typed is kept


def test_duplicate_name_gets_friendly_message(db_client, conn):
    existing = conn.execute("SELECT TOP 1 Ad FROM Sera").fetchval()
    response = db_client.post("/kayit/Sera/yeni", data=sera_form(Ad=existing))
    assert response.status_code == 400
    assert "Bu adda bir sera zaten var." in text(response)


def test_unknown_foreign_key_is_rejected(db_client):
    form = {
        "ParselId": "999999",
        "UrunId": "1",
        "EkimTarihi": "2026-03-01",
        "TahminiHasatTarihi": "2026-06-01",
        "TohumMaliyeti": "0",
        "Durum": "Devam",
    }
    response = db_client.post("/kayit/Ekim/yeni", data=form)
    assert response.status_code == 400
    assert "Listeden bir kayıt seç." in text(response)


def test_edit_form_is_filled_and_saves(db_client, conn):
    db_client.post("/kayit/Sera/yeni", data=sera_form())
    row_id = sera_id(conn, "Test serası")
    form_page = text(db_client.get(f"/kayit/Sera/{row_id}/duzenle"))
    assert 'value="150,50"' in form_page and 'value="2025-02-01"' in form_page

    response = db_client.post(
        f"/kayit/Sera/{row_id}/duzenle", data=sera_form(Ad="Yeni ad")
    )
    assert response.status_code == 302
    assert sera_id(conn, "Yeni ad") == row_id


def test_edit_missing_row_gives_404(db_client):
    assert db_client.get("/kayit/Sera/999999/duzenle").status_code == 404


def test_html_in_values_is_escaped(db_client):
    db_client.post("/kayit/Sera/yeni", data=sera_form(Ad="<script>x</script>"))
    body = text(db_client.get("/kayit/Sera"))
    assert "<script>x</script>" not in body
    assert "&lt;script&gt;" in body


# Deleting


def test_delete_asks_first_and_deletes_on_post(db_client, conn):
    db_client.post("/kayit/Sera/yeni", data=sera_form())
    row_id = sera_id(conn, "Test serası")

    page = db_client.get(f"/kayit/Sera/{row_id}/sil")
    assert "Sera silinsin mi?" in text(page)
    assert sera_id(conn, "Test serası") == row_id  # GET changes nothing

    assert db_client.post(f"/kayit/Sera/{row_id}/sil").status_code == 302
    assert sera_id(conn, "Test serası") is None


def test_delete_blocked_by_children_explains_why(db_client, conn):
    row_id = conn.execute(
        "SELECT TOP 1 SeraId FROM Parsel WHERE SeraId IS NOT NULL"
    ).fetchval()
    response = db_client.post(f"/kayit/Sera/{row_id}/sil", follow_redirects=True)
    assert "bağlı parseller var" in text(response)
    assert (
        conn.execute("SELECT COUNT(*) FROM Sera WHERE SeraId = ?", row_id).fetchval()
        == 1
    )


# Sales and their items


def unused_product(conn, sale_id, stock=0):
    """A product that is not in the sale and has at least this much stock."""
    return conn.execute(
        "SELECT TOP 1 UrunId FROM vw_UrunStok WHERE Stok >= ? AND UrunId NOT IN "
        "(SELECT UrunId FROM SatisKalemi WHERE SatisId = ?) ORDER BY UrunId",
        stock,
        sale_id,
    ).fetchval()


def test_sale_page_lists_items_and_total(db_client, conn):
    sale_id = conn.execute("SELECT TOP 1 SatisId FROM SatisKalemi").fetchval()
    body = text(db_client.get(f"/kayit/Satis/{sale_id}"))
    assert "Kalemler" in body and "Toplam" in body
    product = conn.execute(
        "SELECT TOP 1 u.Ad FROM SatisKalemi k JOIN Urun u ON u.UrunId = k.UrunId "
        "WHERE k.SatisId = ?",
        sale_id,
    ).fetchval()
    assert product in body


def test_add_item_to_sale(db_client, conn):
    sale_id = conn.execute("SELECT TOP 1 SatisId FROM Satis").fetchval()
    product_id = unused_product(conn, sale_id, stock=3)
    form = {"UrunId": str(product_id), "Miktar": "3", "BirimFiyat": "12,5"}
    assert db_client.post(f"/kayit/Satis/{sale_id}", data=form).status_code == 302
    row = conn.execute(
        "SELECT Miktar, BirimFiyat FROM SatisKalemi WHERE SatisId = ? AND UrunId = ?",
        sale_id,
        product_id,
    ).fetchone()
    assert row.BirimFiyat == Decimal("12.50")


def test_same_product_twice_gets_friendly_message(db_client, conn):
    # The product needs stock: the stock check runs before the insert.
    sale_id, product_id = conn.execute(
        "SELECT TOP 1 k.SatisId, k.UrunId FROM SatisKalemi AS k "
        "JOIN vw_UrunStok AS s ON s.UrunId = k.UrunId WHERE s.Stok >= 1"
    ).fetchone()
    form = {"UrunId": str(product_id), "Miktar": "1", "BirimFiyat": "1"}
    response = db_client.post(f"/kayit/Satis/{sale_id}", data=form)
    assert response.status_code == 400
    assert "Bu ürün bu satışta zaten var" in text(response)


def test_item_cannot_be_moved_to_another_sale(db_client, conn):
    item_id, sale_id, product_id = conn.execute(
        "SELECT TOP 1 SatisKalemiId, SatisId, UrunId FROM SatisKalemi"
    ).fetchone()
    other_sale = conn.execute(
        "SELECT TOP 1 SatisId FROM Satis WHERE SatisId <> ?", sale_id
    ).fetchval()
    form = {
        "SatisId": str(other_sale),
        "UrunId": str(product_id),
        "Miktar": "2",
        "BirimFiyat": "5",
    }
    response = db_client.post(f"/kayit/SatisKalemi/{item_id}/duzenle", data=form)
    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/kayit/Satis/{sale_id}")
    stored = conn.execute(
        "SELECT SatisId FROM SatisKalemi WHERE SatisKalemiId = ?", item_id
    ).fetchval()
    assert stored == sale_id


def test_missing_sale_gives_404(db_client):
    assert db_client.get("/kayit/Satis/999999").status_code == 404


# Growth bar on the planting list


def planting(durum="Devam", start=date(2026, 3, 1), end=date(2026, 5, 30)):
    return {"Durum": durum, "EkimTarihi": start, "TahminiHasatTarihi": end}


@pytest.mark.parametrize(
    "today, expected",
    [(date(2026, 2, 1), 0), (date(2026, 4, 15), 50), (date(2026, 8, 1), 100)],
)
def test_growth_percent_follows_dates(today, expected):
    assert growth_percent(planting(), today) == expected


def test_growth_percent_for_finished_and_cancelled():
    assert growth_percent(planting("Hasat edildi")) == 100
    assert growth_percent(planting("İptal")) is None


def test_planting_list_shows_growth(db_client):
    assert 'class="growth' in text(db_client.get("/kayit/Ekim"))


# Tabs and menu badge


def test_status_tabs_filter_the_list(db_client):
    body = text(db_client.get("/kayit/Ekim?sekme=Devam"))
    assert 'aria-current="page">Devam' in body
    assert "Hasat edildi</span>" not in body.split("<tbody>")[1]


def test_unknown_tab_is_ignored(db_client):
    response = db_client.get("/kayit/Ekim?sekme=x' OR 1=1")
    assert response.status_code == 200
    assert 'aria-current="page">Hepsi' in text(response)


def test_tab_counts_add_up(db_client, conn):
    from app import crud

    counts = crud.count_by(conn, TABLES["Ekim"], "Durum")
    assert sum(counts.values()) == conn.execute("SELECT COUNT(*) FROM Ekim").fetchval()


def test_menu_shows_ongoing_plantings(db_client, conn):
    ongoing = conn.execute(
        "SELECT COUNT(*) FROM Ekim WHERE Durum = 'Devam'"
    ).fetchval()
    assert f'<span class="badge" aria-label="{ongoing} devam ediyor">' in text(
        db_client.get("/kayit/Sera")
    )


def test_top_menu_groups_tables_in_dropdowns(db_client):
    body = text(db_client.get("/kayit/Ekim"))
    assert body.count('<details class="drop" name="menu">') == 3
    # The group holding the open page is marked, the others are not.
    assert '<summary class="current">Üretim' in body
    assert "<summary>Alan" in body


def test_menu_script_is_a_local_file(db_client):
    body = text(db_client.get("/"))
    assert '<script src="/static/menu.js" defer></script>' in body
    script = db_client.get("/static/menu.js")
    assert script.status_code == 200 and b"details.drop" in script.data
    script.close()


def test_form_and_sale_pages_show_where_they_are(db_client, conn):
    assert '<p class="eyebrow">Üretim • Ekimler</p>' in text(
        db_client.get("/kayit/Ekim/yeni")
    )
    sale_id = conn.execute("SELECT TOP 1 SatisId FROM Satis").fetchval()
    assert '<p class="eyebrow">Satış • Satışlar</p>' in text(
        db_client.get(f"/kayit/Satis/{sale_id}")
    )


def test_sale_page_shows_figures_as_cards(db_client, conn):
    sale_id = conn.execute("SELECT TOP 1 SatisId FROM Satis").fetchval()
    body = text(db_client.get(f"/kayit/Satis/{sale_id}"))
    assert body.count('<section class="card kpi') == 3
    assert '<span class="unit">TL</span>' in body


def test_sale_item_beyond_stock_gets_friendly_message(db_client, conn):
    product = conn.execute(
        "SELECT TOP 1 UrunId, Stok FROM vw_UrunStok ORDER BY UrunId"
    ).fetchone()
    sale_id = conn.execute(
        "SELECT TOP 1 SatisId FROM Satis WHERE SatisId NOT IN "
        "(SELECT SatisId FROM SatisKalemi WHERE UrunId = ?)",
        product.UrunId,
    ).fetchval()
    form = {
        "UrunId": str(product.UrunId),
        "Miktar": str(product.Stok + 1).replace(".", ","),
        "BirimFiyat": "10",
    }
    response = db_client.post(f"/kayit/Satis/{sale_id}", data=form)
    assert response.status_code == 400
    assert escape(crud.RULE_MESSAGES["STOK_YETERSIZ"]) in text(response)
    count = conn.execute(
        "SELECT COUNT(*) FROM SatisKalemi WHERE SatisId = ? AND UrunId = ?",
        sale_id,
        product.UrunId,
    ).fetchval()
    assert count == 0


def test_sale_item_cannot_be_moved_to_another_sale_by_form(db_client, conn):
    # SatisId comes from the page address; a SatisId field in the form is ignored.
    sale_id, other_id = [
        row.SatisId
        for row in conn.execute("SELECT TOP 2 SatisId FROM Satis ORDER BY SatisId")
    ]
    product_id = unused_product(conn, sale_id, stock=1)
    form = {
        "SatisId": str(other_id),
        "UrunId": str(product_id),
        "Miktar": "1",
        "BirimFiyat": "5",
    }
    assert db_client.post(f"/kayit/Satis/{sale_id}", data=form).status_code == 302
    owner = conn.execute(
        "SELECT SatisId FROM SatisKalemi WHERE UrunId = ? AND SatisId IN (?, ?) "
        "AND BirimFiyat = 5",
        product_id,
        sale_id,
        other_id,
    ).fetchval()
    assert owner == sale_id


def test_failed_save_does_not_log_personal_data(db_client, conn, caplog):
    phone = conn.execute("SELECT TOP 1 Telefon FROM Musteri").fetchval()
    form = {"Ad": "Deneme", "Tur": "Market", "Telefon": phone, "Sehir": "Bursa"}
    response = db_client.post("/kayit/Musteri/yeni", data=form)
    assert response.status_code == 400
    assert "başka bir müşteride kayıtlı" in text(response)
    assert "UQ_Musteri_Telefon" in caplog.text
    assert phone not in caplog.text
