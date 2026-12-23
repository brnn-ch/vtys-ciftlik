import re

PAGE_SIZE = 25

CONSTRAINT_MESSAGES = {
    "UQ_Sera_Ad": "Bu adda bir sera zaten var.",
    "UQ_Parsel_Ad": "Bu adda bir parsel zaten var.",
    "UQ_Urun_Ad_Cesit": "Bu ürün ve çeşit zaten kayıtlı.",
    "UQ_Musteri_Telefon": "Bu telefon numarası başka bir müşteride kayıtlı.",
    "UQ_SatisKalemi_Satis_Urun": "Bu ürün bu satışta zaten var, miktarını güncelle.",
    "CK_Ekim_Tarihler": "Tahmini hasat tarihi ekim tarihinden önce olamaz.",
    "FK_Parsel_Sera": "Bu seraya bağlı parseller var. Önce onları sil ya da taşı.",
    "FK_Ekim_Parsel": "Bu parselde ekim kaydı var. Önce ekimleri sil.",
    "FK_Ekim_Urun": "Bu ürünün ekim kaydı var. Önce ekimleri sil.",
    "FK_SatisKalemi_Urun": "Bu ürün satışlarda kullanılmış, silinemez.",
    "FK_Sulama_Ekim": "Bu ekimin sulama kayıtları var. Önce onları sil.",
    "FK_Gubreleme_Ekim": "Bu ekimin gübreleme kayıtları var. Önce onları sil.",
    "FK_Hasat_Ekim": "Bu ekimin hasat kayıtları var. Önce onları sil.",
    "FK_Satis_Musteri": "Bu müşterinin satışları var. Önce satışları sil.",
}
RULE_MESSAGES = {
    "STOK_YETERSIZ": "Stok yetersiz: bu üründen stoktakinden fazla satılamaz.",
    "IPTAL_EKIM": "İptal edilmiş bir ekime hasat girilemez.",
    "HASAT_TARIHI": "Hasat tarihi ekim tarihinden önce olamaz.",
    "STOK_EKSI": (
        "Bu değişiklik yapılamaz: ürünün satılmış miktarı stoktan fazla kalır."
    ),
}
RULE_CODE = re.compile(r"\]([A-Z_]+): ")
CONSTRAINT_NAME = re.compile(r"constraint ['\"]([A-Za-z0-9_]+)['\"]", re.IGNORECASE)
ERROR_NUMBER = re.compile(r"\((\d+)\) \(SQL")
GENERIC_ERROR = "Kayıt veri tabanı kurallarına uymuyor. Değerleri kontrol et."


def error_summary(error):
    text = str(error)
    state = error.args[0] if getattr(error, "args", None) else "-"
    number = ERROR_NUMBER.search(text)
    rule = RULE_CODE.search(text)
    constraint = CONSTRAINT_NAME.search(text)
    name = (rule or constraint).group(1) if (rule or constraint) else "-"
    return f"sqlstate={state} number={number.group(1) if number else '-'} rule={name}"


def friendly_error(error):
    rule = RULE_CODE.search(str(error))
    if rule and rule.group(1) in RULE_MESSAGES:
        return RULE_MESSAGES[rule.group(1)]
    match = CONSTRAINT_NAME.search(str(error))
    if match:
        return CONSTRAINT_MESSAGES.get(match.group(1), GENERIC_ERROR)
    return GENERIC_ERROR


def escape_like(text):
    return re.sub(r"([\\%_\[])", r"\\\1", text)


def rows_as_dicts(cursor):
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def filtered_query(table, search="", filters=None):
    conditions, params = [], []
    for name, value in (filters or {}).items():
        conditions.append(f"{name} = ?")
        params.append(value)
    if search:
        pattern = f"%{escape_like(search)}%"
        matches = [f"{name} LIKE ? ESCAPE '\\'" for name in table.search_sql]
        conditions.append("(" + " OR ".join(matches) + ")")
        params.extend([pattern] * len(table.search_sql))
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    return f"SELECT * FROM ({table.list_sql}) AS t{where}", params


def list_rows(conn, table, search="", page=1, filters=None, page_size=PAGE_SIZE):
    base, params = filtered_query(table, search, filters)
    total = conn.execute(f"SELECT COUNT(*) FROM ({base}) AS c", params).fetchval()
    page = max(1, page)
    cursor = conn.execute(
        f"{base} ORDER BY {table.order_sql} OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
        [*params, (page - 1) * page_size, page_size],
    )
    return rows_as_dicts(cursor), total


def get_row(conn, table, row_id):
    names = ", ".join(c.name for c in table.columns)
    cursor = conn.execute(
        f"SELECT {table.key}, {names} FROM {table.name} WHERE {table.key} = ?", row_id
    )
    rows = rows_as_dicts(cursor)
    return rows[0] if rows else None


def insert_row(conn, table, values):
    names = [c.name for c in table.columns]
    placeholders = ", ".join("?" for _ in names)
    return conn.execute(
        f"SET NOCOUNT ON; INSERT INTO {table.name} ({', '.join(names)}) "
        f"VALUES ({placeholders}); SELECT CAST(SCOPE_IDENTITY() AS INT);",
        [values[name] for name in names],
    ).fetchval()


def add_sale_item(conn, table, values):
    return conn.execute(
        "EXEC sp_SatisKalemiEkle ?, ?, ?, ?",
        values["SatisId"],
        values["UrunId"],
        values["Miktar"],
        values["BirimFiyat"],
    ).fetchval()


def update_row(conn, table, row_id, values):
    names = [c.name for c in table.columns]
    assignments = ", ".join(f"{name} = ?" for name in names)
    cursor = conn.execute(
        f"UPDATE {table.name} SET {assignments} WHERE {table.key} = ?",
        [*(values[name] for name in names), row_id],
    )
    return cursor.rowcount


def delete_row(conn, table, row_id):
    cursor = conn.execute(f"DELETE FROM {table.name} WHERE {table.key} = ?", row_id)
    return cursor.rowcount


def options(conn, table):
    return [(row[0], row[1]) for row in conn.execute(table.options_sql).fetchall()]


def count_by(conn, table, column, search=""):
    base, params = filtered_query(table, search)
    rows = conn.execute(
        f"SELECT {column}, COUNT(*) FROM ({base}) AS c GROUP BY {column}", params
    ).fetchall()
    return {row[0]: row[1] for row in rows}
