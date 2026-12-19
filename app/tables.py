"""Description of every table the interface can edit.

All table and column names used in SQL come from this file, never from the
request. Values from forms are always sent as query parameters.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

# DECIMAL(10, 2) holds at most 8 digits before the decimal point.
DECIMAL_LIMIT = Decimal(100000000)


@dataclass(frozen=True)
class Column:
    name: str
    label: str
    kind: str  # text, decimal, date, bool, choice, fk
    required: bool = True
    max_length: int | None = None
    choices: tuple = ()
    references: str | None = None  # table name for kind "fk"
    minimum: Decimal | None = None
    minimum_inclusive: bool = True
    pattern: str | None = None
    pattern_message: str | None = None
    default: object = None


@dataclass(frozen=True)
class ListColumn:
    alias: str
    label: str
    kind: str = "text"  # text, decimal, date, bool, tag


@dataclass(frozen=True)
class Table:
    name: str
    label: str
    singular: str
    key: str
    columns: tuple
    # SELECT ... FROM ... JOIN ..., without WHERE or ORDER BY.
    # The first selected column must be the key, named Id.
    list_sql: str
    list_columns: tuple
    order_sql: str
    search_sql: tuple
    # SELECT key, label FROM ... used for drop-down lists in other forms.
    options_sql: str | None = None
    group: str | None = None  # menu group; None hides it from the menu
    icon: str = ""  # symbol id in templates/_icons.html
    description: str = ""
    # A choice column whose values become tabs above the list.
    tab_column: str | None = None
    parent: str | None = None  # edited inside the parent's page
    checks: tuple = field(default_factory=tuple)

    def column(self, name):
        return next(c for c in self.columns if c.name == name)

    @property
    def trail(self):
        """'Group • List' line shown above page titles.

        A table edited inside its parent's page (sale items) shows the
        parent's place, because it has no menu entry of its own.
        """
        top = TABLES[self.parent] if self.parent else self
        return f"{top.group} • {top.label}" if top.group else ""


def ekim_dates_in_order(values):
    start, end = values.get("EkimTarihi"), values.get("TahminiHasatTarihi")
    if start and end and end < start:
        return "TahminiHasatTarihi", "Tahmini hasat tarihi ekim tarihinden önce olamaz."
    return None


POSITIVE = {"minimum": Decimal(0), "minimum_inclusive": False}
NON_NEGATIVE = {"minimum": Decimal(0)}

TABLES = {
    "Sera": Table(
        name="Sera",
        label="Seralar",
        singular="Sera",
        key="SeraId",
        icon="sera",
        description="Seralar, alanları ve içlerindeki parsel sayısı.",
        group="Alan",
        columns=(
            Column("Ad", "Ad", "text", max_length=50),
            Column("AlanM2", "Alan (m²)", "decimal", **POSITIVE),
            Column("IsitmaVar", "Isıtma var", "bool", required=False, default=False),
            Column("KurulusTarihi", "Kuruluş tarihi", "date", required=False),
        ),
        list_sql="""
            SELECT s.SeraId AS Id, s.Ad, s.AlanM2, s.IsitmaVar, s.KurulusTarihi,
                   COUNT(p.ParselId) AS ParselSayisi
            FROM Sera AS s
            LEFT JOIN Parsel AS p ON p.SeraId = s.SeraId
            GROUP BY s.SeraId, s.Ad, s.AlanM2, s.IsitmaVar, s.KurulusTarihi
        """,
        list_columns=(
            ListColumn("Ad", "Ad"),
            ListColumn("AlanM2", "Alan (m²)", "decimal"),
            ListColumn("IsitmaVar", "Isıtma", "bool"),
            ListColumn("KurulusTarihi", "Kuruluş", "date"),
            ListColumn("ParselSayisi", "Parsel sayısı", "decimal"),
        ),
        order_sql="Ad",
        search_sql=("Ad",),
        options_sql="SELECT SeraId, Ad FROM Sera ORDER BY Ad",
    ),
    "Parsel": Table(
        name="Parsel",
        label="Parseller",
        singular="Parsel",
        key="ParselId",
        icon="parsel",
        description="Ekim yapılan alanlar. Seraya bağlı olmayanlar açık alandır.",
        group="Alan",
        columns=(
            Column("Ad", "Ad", "text", max_length=50),
            Column("AlanM2", "Alan (m²)", "decimal", **POSITIVE),
            Column(
                "ToprakTuru",
                "Toprak türü",
                "choice",
                choices=("Tınlı", "Killi", "Kumlu", "Humuslu"),
            ),
            Column("SeraId", "Sera", "fk", required=False, references="Sera"),
        ),
        list_sql="""
            SELECT p.ParselId AS Id, p.Ad, p.AlanM2, p.ToprakTuru,
                   COALESCE(s.Ad, 'Açık alan') AS SeraAdi
            FROM Parsel AS p
            LEFT JOIN Sera AS s ON s.SeraId = p.SeraId
        """,
        list_columns=(
            ListColumn("Ad", "Ad"),
            ListColumn("AlanM2", "Alan (m²)", "decimal"),
            ListColumn("ToprakTuru", "Toprak türü"),
            ListColumn("SeraAdi", "Sera"),
        ),
        order_sql="Ad",
        search_sql=("Ad", "ToprakTuru", "SeraAdi"),
        options_sql="SELECT ParselId, Ad FROM Parsel ORDER BY Ad",
    ),
    "Urun": Table(
        name="Urun",
        label="Ürünler",
        singular="Ürün",
        key="UrunId",
        icon="urun",
        description="Yetiştirilen ürünler ve güncel liste fiyatları.",
        group="Üretim",
        columns=(
            Column("Ad", "Ad", "text", max_length=50),
            Column("Cesit", "Çeşit", "text", max_length=50),
            Column("Birim", "Birim", "choice", choices=("kg", "adet", "demet")),
            Column("BirimFiyat", "Birim fiyat (TL)", "decimal", **NON_NEGATIVE),
        ),
        list_sql="""
            SELECT UrunId AS Id, Ad, Cesit, Birim, BirimFiyat
            FROM Urun
        """,
        list_columns=(
            ListColumn("Ad", "Ad"),
            ListColumn("Cesit", "Çeşit"),
            ListColumn("Birim", "Birim"),
            ListColumn("BirimFiyat", "Birim fiyat (TL)", "decimal"),
        ),
        order_sql="Ad, Cesit",
        search_sql=("Ad", "Cesit"),
        options_sql=(
            "SELECT UrunId, Ad + ' (' + Cesit + ')' FROM Urun ORDER BY Ad, Cesit"
        ),
    ),
    "Ekim": Table(
        name="Ekim",
        label="Ekimler",
        singular="Ekim",
        key="EkimId",
        icon="ekim",
        description="Hangi parsele ne ekildiği ve ne zaman hasat edileceği.",
        tab_column="Durum",
        group="Üretim",
        columns=(
            Column("ParselId", "Parsel", "fk", references="Parsel"),
            Column("UrunId", "Ürün", "fk", references="Urun"),
            Column("EkimTarihi", "Ekim tarihi", "date"),
            Column("TahminiHasatTarihi", "Tahmini hasat tarihi", "date"),
            Column(
                "TohumMaliyeti",
                "Tohum maliyeti (TL)",
                "decimal",
                default=Decimal(0),
                **NON_NEGATIVE,
            ),
            Column(
                "Durum",
                "Durum",
                "choice",
                choices=("Devam", "Hasat edildi", "İptal"),
                default="Devam",
            ),
        ),
        list_sql="""
            SELECT e.EkimId AS Id, p.Ad AS ParselAdi,
                   u.Ad + ' (' + u.Cesit + ')' AS UrunAdi,
                   e.EkimTarihi, e.TahminiHasatTarihi, e.TohumMaliyeti, e.Durum
            FROM Ekim AS e
            JOIN Parsel AS p ON p.ParselId = e.ParselId
            JOIN Urun AS u ON u.UrunId = e.UrunId
        """,
        list_columns=(
            ListColumn("ParselAdi", "Parsel"),
            ListColumn("UrunAdi", "Ürün"),
            ListColumn("EkimTarihi", "Ekim", "date"),
            ListColumn("TahminiHasatTarihi", "Tahmini hasat", "date"),
            ListColumn("TohumMaliyeti", "Tohum maliyeti (TL)", "decimal"),
            ListColumn("Durum", "Durum", "tag"),
        ),
        order_sql="EkimTarihi DESC",
        search_sql=("ParselAdi", "UrunAdi", "Durum"),
        options_sql="""
            SELECT e.EkimId,
                   p.Ad + ' - ' + u.Ad + ' (' + CONVERT(CHAR(10), e.EkimTarihi, 104) + ')'
            FROM Ekim AS e
            JOIN Parsel AS p ON p.ParselId = e.ParselId
            JOIN Urun AS u ON u.UrunId = e.UrunId
            ORDER BY e.EkimTarihi DESC
        """,
        checks=(ekim_dates_in_order,),
    ),
    "Sulama": Table(
        name="Sulama",
        label="Sulamalar",
        singular="Sulama",
        key="SulamaId",
        icon="sulama",
        description="Ekimlere verilen su, tarih ve yönteme göre.",
        group="Üretim",
        columns=(
            Column("EkimId", "Ekim", "fk", references="Ekim"),
            Column("Tarih", "Tarih", "date"),
            Column("MiktarLt", "Miktar (litre)", "decimal", **POSITIVE),
            Column(
                "Yontem", "Yöntem", "choice", choices=("Damla", "Yağmurlama", "Salma")
            ),
        ),
        list_sql="""
            SELECT su.SulamaId AS Id, su.Tarih, p.Ad AS ParselAdi, u.Ad AS UrunAdi,
                   su.MiktarLt, su.Yontem
            FROM Sulama AS su
            JOIN Ekim AS e ON e.EkimId = su.EkimId
            JOIN Parsel AS p ON p.ParselId = e.ParselId
            JOIN Urun AS u ON u.UrunId = e.UrunId
        """,
        list_columns=(
            ListColumn("Tarih", "Tarih", "date"),
            ListColumn("ParselAdi", "Parsel"),
            ListColumn("UrunAdi", "Ürün"),
            ListColumn("MiktarLt", "Miktar (litre)", "decimal"),
            ListColumn("Yontem", "Yöntem"),
        ),
        order_sql="Tarih DESC",
        search_sql=("ParselAdi", "UrunAdi", "Yontem"),
    ),
    "Gubreleme": Table(
        name="Gubreleme",
        label="Gübrelemeler",
        singular="Gübreleme",
        key="GubrelemeId",
        icon="gubre",
        description="Ekimlere atılan gübre, miktarı ve maliyeti.",
        group="Üretim",
        columns=(
            Column("EkimId", "Ekim", "fk", references="Ekim"),
            Column("Tarih", "Tarih", "date"),
            Column("GubreAdi", "Gübre adı", "text", max_length=50),
            Column("MiktarKg", "Miktar (kg)", "decimal", **POSITIVE),
            Column("Maliyet", "Maliyet (TL)", "decimal", **NON_NEGATIVE),
        ),
        list_sql="""
            SELECT g.GubrelemeId AS Id, g.Tarih, p.Ad AS ParselAdi, u.Ad AS UrunAdi,
                   g.GubreAdi, g.MiktarKg, g.Maliyet
            FROM Gubreleme AS g
            JOIN Ekim AS e ON e.EkimId = g.EkimId
            JOIN Parsel AS p ON p.ParselId = e.ParselId
            JOIN Urun AS u ON u.UrunId = e.UrunId
        """,
        list_columns=(
            ListColumn("Tarih", "Tarih", "date"),
            ListColumn("ParselAdi", "Parsel"),
            ListColumn("UrunAdi", "Ürün"),
            ListColumn("GubreAdi", "Gübre"),
            ListColumn("MiktarKg", "Miktar (kg)", "decimal"),
            ListColumn("Maliyet", "Maliyet (TL)", "decimal"),
        ),
        order_sql="Tarih DESC",
        search_sql=("ParselAdi", "UrunAdi", "GubreAdi"),
    ),
    "Hasat": Table(
        name="Hasat",
        label="Hasatlar",
        singular="Hasat",
        key="HasatId",
        icon="hasat",
        description="Toplanan ürün miktarı ve kalitesi.",
        tab_column="Kalite",
        group="Üretim",
        columns=(
            Column("EkimId", "Ekim", "fk", references="Ekim"),
            Column("Tarih", "Tarih", "date"),
            Column("Miktar", "Miktar (ürünün biriminde)", "decimal", **POSITIVE),
            Column("Kalite", "Kalite", "choice", choices=("A", "B", "C")),
        ),
        list_sql="""
            SELECT h.HasatId AS Id, h.Tarih, p.Ad AS ParselAdi, u.Ad AS UrunAdi,
                   h.Miktar, u.Birim, h.Kalite
            FROM Hasat AS h
            JOIN Ekim AS e ON e.EkimId = h.EkimId
            JOIN Parsel AS p ON p.ParselId = e.ParselId
            JOIN Urun AS u ON u.UrunId = e.UrunId
        """,
        list_columns=(
            ListColumn("Tarih", "Tarih", "date"),
            ListColumn("ParselAdi", "Parsel"),
            ListColumn("UrunAdi", "Ürün"),
            ListColumn("Miktar", "Miktar", "decimal"),
            ListColumn("Birim", "Birim"),
            ListColumn("Kalite", "Kalite", "tag"),
        ),
        order_sql="Tarih DESC",
        search_sql=("ParselAdi", "UrunAdi", "Kalite"),
    ),
    "Musteri": Table(
        name="Musteri",
        label="Müşteriler",
        singular="Müşteri",
        key="MusteriId",
        icon="musteri",
        description="Ürün satılan kişi ve işletmeler.",
        tab_column="Tur",
        group="Satış",
        columns=(
            Column("Ad", "Ad", "text", max_length=100),
            Column("Tur", "Tür", "choice", choices=("Bireysel", "Market", "Toptancı")),
            Column(
                "Telefon",
                "Telefon",
                "text",
                max_length=15,
                pattern=r"0\d{10}",
                pattern_message="Telefon 0 ile başlayan 11 rakam olmalı, ör. 05551234567.",
            ),
            Column("Sehir", "Şehir", "text", max_length=50),
        ),
        list_sql="""
            SELECT m.MusteriId AS Id, m.Ad, m.Tur, m.Telefon, m.Sehir,
                   COUNT(s.SatisId) AS SatisSayisi
            FROM Musteri AS m
            LEFT JOIN Satis AS s ON s.MusteriId = m.MusteriId
            GROUP BY m.MusteriId, m.Ad, m.Tur, m.Telefon, m.Sehir
        """,
        list_columns=(
            ListColumn("Ad", "Ad"),
            ListColumn("Tur", "Tür", "tag"),
            ListColumn("Telefon", "Telefon"),
            ListColumn("Sehir", "Şehir"),
            ListColumn("SatisSayisi", "Satış sayısı", "decimal"),
        ),
        order_sql="Ad",
        search_sql=("Ad", "Telefon", "Sehir", "Tur"),
        options_sql=(
            "SELECT MusteriId, Ad + ' (' + Sehir + ')' FROM Musteri ORDER BY Ad"
        ),
    ),
    "Satis": Table(
        name="Satis",
        label="Satışlar",
        singular="Satış",
        key="SatisId",
        icon="satis",
        description="Satışlar, kalem sayıları ve toplam tutarları.",
        tab_column="OdemeTuru",
        group="Satış",
        columns=(
            Column("MusteriId", "Müşteri", "fk", references="Musteri"),
            Column("Tarih", "Tarih", "date"),
            Column(
                "OdemeTuru", "Ödeme türü", "choice", choices=("Nakit", "Kart", "Havale")
            ),
        ),
        list_sql="""
            SELECT s.SatisId AS Id, s.Tarih, m.Ad AS MusteriAdi, s.OdemeTuru,
                   COUNT(k.SatisKalemiId) AS KalemSayisi,
                   COALESCE(SUM(k.Miktar * k.BirimFiyat), 0) AS Toplam
            FROM Satis AS s
            JOIN Musteri AS m ON m.MusteriId = s.MusteriId
            LEFT JOIN SatisKalemi AS k ON k.SatisId = s.SatisId
            GROUP BY s.SatisId, s.Tarih, m.Ad, s.OdemeTuru
        """,
        list_columns=(
            ListColumn("Tarih", "Tarih", "date"),
            ListColumn("MusteriAdi", "Müşteri"),
            ListColumn("OdemeTuru", "Ödeme", "tag"),
            ListColumn("KalemSayisi", "Kalem", "decimal"),
            ListColumn("Toplam", "Toplam (TL)", "decimal"),
        ),
        order_sql="Tarih DESC, Id DESC",
        search_sql=("MusteriAdi", "OdemeTuru"),
    ),
    "SatisKalemi": Table(
        name="SatisKalemi",
        label="Satış kalemleri",
        singular="Satış kalemi",
        key="SatisKalemiId",
        parent="Satis",
        columns=(
            Column("SatisId", "Satış", "fk", references="Satis"),
            Column("UrunId", "Ürün", "fk", references="Urun"),
            Column("Miktar", "Miktar", "decimal", **POSITIVE),
            Column("BirimFiyat", "Birim fiyat (TL)", "decimal", **NON_NEGATIVE),
        ),
        list_sql="""
            SELECT k.SatisKalemiId AS Id, k.SatisId,
                   u.Ad + ' (' + u.Cesit + ')' AS UrunAdi,
                   k.Miktar, u.Birim, k.BirimFiyat,
                   k.Miktar * k.BirimFiyat AS Tutar
            FROM SatisKalemi AS k
            JOIN Urun AS u ON u.UrunId = k.UrunId
        """,
        list_columns=(
            ListColumn("UrunAdi", "Ürün"),
            ListColumn("Miktar", "Miktar", "decimal"),
            ListColumn("Birim", "Birim"),
            ListColumn("BirimFiyat", "Birim fiyat (TL)", "decimal"),
            ListColumn("Tutar", "Tutar (TL)", "decimal"),
        ),
        order_sql="UrunAdi",
        search_sql=("UrunAdi",),
    ),
}

MENU_GROUPS = ("Alan", "Üretim", "Satış")


def menu():
    """Menu groups in farm order: land, production, sales."""
    return [
        (group, [t for t in TABLES.values() if t.group == group])
        for group in MENU_GROUPS
    ]


def parse_decimal(text):
    try:
        value = Decimal(text.replace(" ", "").replace(",", "."))
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    return value


def parse_value(column, raw, fk_ids=None):
    """Turns one form field into a Python value. Returns (value, error)."""
    text = (raw or "").strip()
    if column.kind == "bool":
        return text in ("1", "on", "true"), None
    if not text:
        if column.required:
            return None, "Bu alan zorunlu."
        return None, None

    if column.kind == "text":
        if column.max_length and len(text) > column.max_length:
            return None, f"En fazla {column.max_length} karakter olabilir."
        if column.pattern and not re.fullmatch(column.pattern, text):
            return None, column.pattern_message
        return text, None

    if column.kind == "choice":
        if text not in column.choices:
            return None, "Listeden bir değer seç."
        return text, None

    if column.kind == "date":
        try:
            return date.fromisoformat(text), None
        except ValueError:
            return None, "Geçerli bir tarih gir."

    if column.kind == "fk":
        if not text.isdigit() or (fk_ids is not None and int(text) not in fk_ids):
            return None, "Listeden bir kayıt seç."
        return int(text), None

    if column.kind == "decimal":
        value = parse_decimal(text)
        if value is None:
            return None, "Sayı gir, ör. 12,50."
        if value != value.quantize(Decimal("0.01")):
            return None, "Virgülden sonra en fazla 2 basamak olabilir."
        if abs(value) >= DECIMAL_LIMIT:
            return None, "Sayı çok büyük."
        if column.minimum is not None:
            if column.minimum_inclusive and value < column.minimum:
                return None, f"En az {column.minimum} olabilir."
            if not column.minimum_inclusive and value <= column.minimum:
                return None, f"{column.minimum} değerinden büyük olmalı."
        return value, None

    raise ValueError(f"Bilinmeyen sütun türü: {column.kind}")


def parse_form(table, form, fk_ids=None):
    """Checks a submitted form against the table description.

    fk_ids maps a foreign key column name to the set of ids that exist.
    Returns (values, errors); errors maps a column name to a message.
    """
    fk_ids = fk_ids or {}
    values, errors = {}, {}
    for column in table.columns:
        value, error = parse_value(
            column, form.get(column.name), fk_ids.get(column.name)
        )
        if error:
            errors[column.name] = error
        else:
            values[column.name] = value
    if not errors:
        for check in table.checks:
            problem = check(values)
            if problem:
                errors[problem[0]] = problem[1]
    return values, errors
