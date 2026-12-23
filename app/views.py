import logging
from datetime import date
from decimal import Decimal

import pyodbc
from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app import crud, summary
from app.db import PAUSED_DATABASE_ERROR, DatabaseUnavailable, get_connection
from app.tables import TABLES, menu, parse_form

bp = Blueprint("records", __name__)
log = logging.getLogger(__name__)


def get_db():
    """One database connection per request, closed in close_db."""
    if "db" not in g:
        try:
            g.db = get_connection()
        except pyodbc.Error as error:
            log.error("Database connection failed: %s", crud.error_summary(error))
            # The error page has the menu too; it must not try to connect again.
            g.db_unavailable = True
            waking = PAUSED_DATABASE_ERROR in str(error)
            raise DatabaseUnavailable(waking) from error
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        # Anything not committed by the view is thrown away.
        db.rollback()
        db.close()


def find_table(name, allow_child=False):
    """Looks the table up in app.tables; unknown names give 404."""
    table = TABLES.get(name)
    if table is None or (table.parent and not allow_child):
        abort(404)
    return table


def page_number():
    page = request.args.get("sayfa", "1")
    return int(page) if page.isdigit() and int(page) > 0 else 1


def format_number(value):
    """Turkish number format: 1.234,50"""
    if value is None:
        return ""
    if isinstance(value, int):
        return f"{value:,}".replace(",", ".")
    text = f"{Decimal(value):,.2f}"
    return text.replace(",", " ").replace(".", ",").replace(" ", ".")


def format_date(value):
    return value.strftime("%d.%m.%Y") if isinstance(value, date) else ""


def format_cell(value, kind):
    if kind == "decimal":
        return format_number(value)
    if kind == "date":
        return format_date(value)
    if kind == "bool":
        return "Evet" if value else "Hayır"
    return "" if value is None else value


@bp.app_context_processor
def inject_menu():
    """Menu groups, and the number of ongoing plantings for its badge."""
    badges = {}
    if session.get("user") and "db_unavailable" not in g:
        badges["Ekim"] = (
            get_db()
            .execute("SELECT COUNT(*) FROM Ekim WHERE Durum = 'Devam'")
            .fetchval()
        )
    return {"menu_groups": menu(), "menu_badges": badges}


TAG_TONES = {
    "Devam": "leaf",
    "Hasat edildi": "harvest",
    "İptal": "muted",
    "A": "leaf",
    "B": "harvest",
    "C": "soil",
    "Nakit": "leaf",
    "Kart": "lime",
    "Havale": "orange",
    "Toptancı": "leaf",
    "Market": "orange",
    "Bireysel": "lime",
}


@bp.app_template_filter("tone")
def tone_filter(value):
    """Colour group of a status or quality tag; other values stay neutral."""
    return TAG_TONES.get(value, "neutral")


@bp.app_template_filter("month")
def month_filter(day):
    return summary.month_name(day)


@bp.app_template_filter("month_short")
def month_short_filter(day):
    return summary.short_month(day)


@bp.app_template_filter("one_decimal")
def one_decimal_filter(value):
    """Turkish number with one decimal place: 12,5"""
    return f"{float(value):,.1f}".replace(",", " ").replace(".", ",").replace(" ", ".")


@bp.app_template_filter("cell")
def cell_filter(value, kind):
    return format_cell(value, kind)


def growth_percent(row, today=None):
    """How far a planting is from sowing to expected harvest, 0 to 100.

    Harvested plantings count as 100; cancelled ones have no progress.
    """
    if row["Durum"] == "Hasat edildi":
        return 100
    if row["Durum"] == "İptal":
        return None
    today = today or date.today()
    total = (row["TahminiHasatTarihi"] - row["EkimTarihi"]).days
    if total <= 0:
        return 100
    passed = (today - row["EkimTarihi"]).days
    return max(0, min(100, round(passed * 100 / total)))


@bp.app_template_filter("growth")
def growth_filter(row):
    return growth_percent(row)


@bp.route("/")
def index():
    return render_template("index.html", **summary.load(get_db()))


@bp.route("/kayit/<name>")
def list_view(name):
    table = find_table(name)
    search = request.args.get("q", "").strip()[:100]
    page = page_number()
    db = get_db()
    tabs, tab, filters = [], None, {}
    if table.tab_column:
        # Only the column's own choices are accepted as a tab.
        choices = table.column(table.tab_column).choices
        tab = request.args.get("sekme")
        if tab not in choices:
            tab = None
        else:
            filters[table.tab_column] = tab
        counts = crud.count_by(db, table, table.tab_column, search)
        tabs = [(choice, counts.get(choice, 0)) for choice in choices]
    rows, total = crud.list_rows(db, table, search=search, page=page, filters=filters)
    page_count = max(1, -(-total // crud.PAGE_SIZE))
    return render_template(
        "list.html",
        table=table,
        rows=rows,
        total=total,
        search=search,
        page=min(page, page_count),
        page_count=page_count,
        tabs=tabs,
        tab=tab,
        all_count=sum(count for _, count in tabs),
    )


def to_input(value, column):
    """Turns a stored value into the text shown in a form field."""
    if value is None:
        return ""
    if column.kind == "date":
        return value.isoformat()
    if column.kind == "decimal":
        return format(Decimal(value), "f").replace(".", ",")
    if column.kind == "bool":
        return "on" if value else ""
    return str(value)


def editable_columns(table):
    # A sale item's sale comes from the page, not from the form.
    return [
        c for c in table.columns if c.references != table.parent or not c.references
    ]


def form_options(db, table):
    return {
        c.name: crud.options(db, TABLES[c.references])
        for c in editable_columns(table)
        if c.kind == "fk"
    }


def record_summary(db, table, row_id):
    """The row as the list page shows it, with names instead of ids."""
    rows, _ = crud.list_rows(db, table, filters={"Id": row_id}, page_size=1)
    if not rows:
        abort(404)
    return rows[0]


def back_url(table, row):
    if table.parent:
        return url_for("records.sale_view", row_id=row[TABLES[table.parent].key])
    return url_for("records.list_view", name=table.name)


def save(table, row_id=None, fixed=None, insert=crud.insert_row):
    """Checks the posted form and inserts or updates the row.

    fixed holds values that do not come from the form, such as the sale of a
    sale item. insert writes a new row. Returns (saved, raw values, errors,
    options).
    """
    db = get_db()
    options = form_options(db, table)
    fk_ids = {name: {key for key, _ in pairs} for name, pairs in options.items()}
    form = {**request.form, **{k: str(v) for k, v in (fixed or {}).items()}}
    if fixed:
        for name in fixed:
            fk_ids[name] = {fixed[name]}
    values, errors = parse_form(table, form, fk_ids)
    if not errors:
        try:
            if row_id is None:
                insert(db, table, values)
            elif crud.update_row(db, table, row_id, values) == 0:
                abort(404)
            db.commit()
            return True, form, {}, options
        except pyodbc.Error as error:
            db.rollback()
            log.warning("Save failed on %s: %s", table.name, crud.error_summary(error))
            flash(crud.friendly_error(error), "error")
    return False, form, errors, options


def render_form(table, raw, errors, options, row_id=None, status=200, **extra):
    return render_template(
        "form.html",
        table=table,
        columns=editable_columns(table),
        raw=raw,
        errors=errors,
        options=options,
        row_id=row_id,
        **extra,
    ), status


@bp.route("/kayit/<name>/yeni", methods=["GET", "POST"])
def create_view(name):
    table = find_table(name)
    if request.method == "POST":
        saved, raw, errors, options = save(table)
        if saved:
            flash(f"{table.singular} eklendi.", "info")
            return redirect(url_for("records.list_view", name=table.name))
        return render_form(table, raw, errors, options, status=400)
    raw = {c.name: to_input(c.default, c) for c in table.columns}
    return render_form(table, raw, {}, form_options(get_db(), table))


@bp.route("/kayit/<name>/<int:row_id>/duzenle", methods=["GET", "POST"])
def edit_view(name, row_id):
    table = find_table(name, allow_child=True)
    db = get_db()
    row = crud.get_row(db, table, row_id)
    if row is None:
        abort(404)
    fixed = {
        c.name: row[c.name] for c in table.columns if c not in editable_columns(table)
    }
    if request.method == "POST":
        saved, raw, errors, options = save(table, row_id, fixed)
        if saved:
            flash(f"{table.singular} kaydedildi.", "info")
            return redirect(back_url(table, row))
        return render_form(
            table, raw, errors, options, row_id, status=400, back=back_url(table, row)
        )
    raw = {c.name: to_input(row[c.name], c) for c in table.columns}
    return render_form(
        table, raw, {}, form_options(db, table), row_id, back=back_url(table, row)
    )


@bp.route("/kayit/<name>/<int:row_id>/sil", methods=["GET", "POST"])
def delete_view(name, row_id):
    table = find_table(name, allow_child=True)
    db = get_db()
    row = crud.get_row(db, table, row_id)
    if row is None:
        abort(404)
    if request.method == "POST":
        try:
            crud.delete_row(db, table, row_id)
            db.commit()
        except pyodbc.Error as error:
            db.rollback()
            log.warning(
                "Delete failed on %s: %s", table.name, crud.error_summary(error)
            )
            flash(crud.friendly_error(error), "error")
            return redirect(url_for("records.edit_view", name=name, row_id=row_id))
        flash(f"{table.singular} silindi.", "info")
        return redirect(back_url(table, row))
    return render_template(
        "confirm_delete.html",
        table=table,
        row_id=row_id,
        summary=record_summary(db, table, row_id),
        back=url_for("records.edit_view", name=name, row_id=row_id),
    )


@bp.route("/kayit/Satis/<int:row_id>", methods=["GET", "POST"])
def sale_view(row_id):
    """A sale with its items. The form on this page adds an item."""
    sale_table, item_table = TABLES["Satis"], TABLES["SatisKalemi"]
    db = get_db()
    sale = record_summary(db, sale_table, row_id)
    raw, errors, status = {}, {}, 200
    if request.method == "POST":
        saved, raw, errors, _ = save(
            item_table, fixed={"SatisId": row_id}, insert=crud.add_sale_item
        )
        if saved:
            flash("Satış kalemi eklendi.", "info")
            return redirect(url_for("records.sale_view", row_id=row_id))
        status = 400
    items, _ = crud.list_rows(
        db, item_table, filters={"SatisId": row_id}, page_size=1000
    )
    return render_template(
        "sale.html",
        table=sale_table,
        item_table=item_table,
        sale=sale,
        items=items,
        columns=editable_columns(item_table),
        raw=raw,
        errors=errors,
        options=form_options(db, item_table),
    ), status
