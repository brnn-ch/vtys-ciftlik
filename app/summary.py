"""Data for the summary page: key figures, charts and the planting chart."""

from dataclasses import dataclass
from datetime import date, timedelta

from app import charts, crud
from app.tables import TABLES

MONTHS = (
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
)  # fmt: skip
MONTHS_BACK = 6
MONTHS_AHEAD = 4
UPCOMING_DAYS = 30
TREND_MONTHS = 12
TOP_PRODUCTS = 4
DONUT_TONES = ("leaf", "lime", "orange", "soil", "sky")

FIGURES_SQL = """
    SELECT
        (SELECT COUNT(*) FROM Ekim WHERE Durum = 'Devam') AS AktifEkim,
        (SELECT COUNT(*) FROM Ekim
         WHERE Durum = 'Devam' AND TahminiHasatTarihi BETWEEN ? AND ?) AS YaklasanHasat
"""

# Totals for one period. Called for this year and for the same days of last
# year, so the two can be compared.
PERIOD_SQL = """
    SELECT
        (SELECT COALESCE(SUM(k.Miktar * k.BirimFiyat), 0)
         FROM Satis AS s
         JOIN SatisKalemi AS k ON k.SatisId = s.SatisId
         WHERE s.Tarih BETWEEN ? AND ?) AS Gelir,
        (SELECT COALESCE(SUM(h.Miktar), 0)
         FROM Hasat AS h
         JOIN Ekim AS e ON e.EkimId = h.EkimId
         JOIN Urun AS u ON u.UrunId = e.UrunId
         WHERE u.Birim = 'kg' AND h.Tarih BETWEEN ? AND ?) AS HasatKg,
        (SELECT COUNT(DISTINCT MusteriId)
         FROM Satis WHERE Tarih BETWEEN ? AND ?) AS Musteri
"""

MONTHLY_REVENUE_SQL = """
    SELECT YEAR(s.Tarih) AS Yil, MONTH(s.Tarih) AS Ay,
           SUM(k.Miktar * k.BirimFiyat) AS Gelir
    FROM Satis AS s
    JOIN SatisKalemi AS k ON k.SatisId = s.SatisId
    WHERE s.Tarih >= ? AND s.Tarih < ?
    GROUP BY YEAR(s.Tarih), MONTH(s.Tarih)
"""

MONTHLY_HARVEST_SQL = """
    SELECT YEAR(h.Tarih) AS Yil, MONTH(h.Tarih) AS Ay, SUM(h.Miktar) AS Miktar
    FROM Hasat AS h
    JOIN Ekim AS e ON e.EkimId = h.EkimId
    JOIN Urun AS u ON u.UrunId = e.UrunId
    WHERE u.Birim = 'kg' AND h.Tarih >= ? AND h.Tarih < ?
    GROUP BY YEAR(h.Tarih), MONTH(h.Tarih)
"""

PRODUCT_REVENUE_SQL = """
    SELECT u.Ad AS UrunAdi, SUM(k.Miktar * k.BirimFiyat) AS Gelir
    FROM SatisKalemi AS k
    JOIN Satis AS s ON s.SatisId = k.SatisId
    JOIN Urun AS u ON u.UrunId = k.UrunId
    WHERE s.Tarih BETWEEN ? AND ?
    GROUP BY u.Ad
    ORDER BY Gelir DESC
"""

# Water per square metre, so small greenhouse plots and large fields can be
# compared on the same scale.
IRRIGATION_SQL = """
    SELECT p.Ad AS ParselAdi, YEAR(su.Tarih) AS Yil, MONTH(su.Tarih) AS Ay,
           SUM(su.MiktarLt) / p.AlanM2 AS LitreM2
    FROM Sulama AS su
    JOIN Ekim AS e ON e.EkimId = su.EkimId
    JOIN Parsel AS p ON p.ParselId = e.ParselId
    WHERE su.Tarih >= ? AND su.Tarih < ?
    GROUP BY p.Ad, p.AlanM2, YEAR(su.Tarih), MONTH(su.Tarih)
"""

# Every plot, with the plantings that overlap the chart window. A harvested
# planting ends on its last harvest day, the others on the expected day.
PLANTINGS_SQL = """
    SELECT p.ParselId, p.Ad AS ParselAdi, e.EkimId, u.Ad AS UrunAdi,
           e.EkimTarihi, e.Durum,
           CASE WHEN e.Durum = 'Hasat edildi' AND h.SonHasat IS NOT NULL
                THEN h.SonHasat ELSE e.TahminiHasatTarihi END AS BitisTarihi
    FROM Parsel AS p
    LEFT JOIN Ekim AS e
        ON e.ParselId = p.ParselId
       AND e.EkimTarihi < ?
       AND e.TahminiHasatTarihi >= ?
    LEFT JOIN Urun AS u ON u.UrunId = e.UrunId
    LEFT JOIN (
        SELECT EkimId, MAX(Tarih) AS SonHasat FROM Hasat GROUP BY EkimId
    ) AS h ON h.EkimId = e.EkimId
    ORDER BY p.Ad, e.EkimTarihi
"""


def add_months(day, count):
    month = day.month - 1 + count
    return date(day.year + month // 12, month % 12 + 1, 1)


def month_name(day):
    return f"{MONTHS[day.month - 1]} {day.year}"


def short_month(day):
    return MONTHS[day.month - 1][:3]


def same_day_last_year(day):
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 29 February
        return day.replace(year=day.year - 1, day=28)


def last_months(today, count):
    """First days of the last `count` months, ending with this month."""
    return [add_months(today, i) for i in range(-count + 1, 1)]


def monthly_series(conn, sql, months):
    """Value per month for a query that returns Yil, Ay and one total."""
    after = add_months(months[-1], 1)
    totals = {
        (row[0], row[1]): float(row[2]) for row in conn.execute(sql, months[0], after)
    }
    return [totals.get((m.year, m.month), 0.0) for m in months]


@dataclass
class Figure:
    label: str
    value: str
    note: str
    change: float | None = None
    spark: str = ""

    @property
    def spark_area(self):
        return charts.area_under(self.spark)


def key_figures(conn, today, figures):
    start = date(today.year, 1, 1)
    last_start, last_end = date(today.year - 1, 1, 1), same_day_last_year(today)
    now = conn.execute(PERIOD_SQL, start, today, start, today, start, today).fetchone()
    before = conn.execute(
        PERIOD_SQL, last_start, last_end, last_start, last_end, last_start, last_end
    ).fetchone()
    months = last_months(today, TREND_MONTHS)
    revenue = monthly_series(conn, MONTHLY_REVENUE_SQL, months)
    harvest = monthly_series(conn, MONTHLY_HARVEST_SQL, months)
    compare = f"{today.year - 1} aynı dönemine göre"
    return [
        Figure(
            "Satış geliri",
            f"{format_whole(now.Gelir)} TL",
            compare,
            charts.trend(float(now.Gelir), float(before.Gelir)),
            charts.sparkline(revenue),
        ),
        Figure(
            "Hasat",
            f"{format_whole(now.HasatKg)} kg",
            compare,
            charts.trend(float(now.HasatKg), float(before.HasatKg)),
            charts.sparkline(harvest),
        ),
        Figure(
            "Devam eden ekim",
            str(figures.AktifEkim),
            f"{figures.YaklasanHasat} tanesi {UPCOMING_DAYS} gün içinde hasat",
        ),
        Figure(
            "Müşteri",
            str(now.Musteri),
            compare,
            charts.trend(now.Musteri, before.Musteri),
        ),
    ]


def format_whole(value):
    return f"{round(value):,}".replace(",", ".")


def revenue_columns(conn, today):
    months = last_months(today, TREND_MONTHS)
    values = monthly_series(conn, MONTHLY_REVENUE_SQL, months)
    labels = [short_month(m) for m in months]
    return charts.bar_chart(list(zip(labels, values, strict=True))), months


def product_slices(conn, today):
    rows = conn.execute(PRODUCT_REVENUE_SQL, date(today.year, 1, 1), today).fetchall()
    items = [(row.UrunAdi, float(row.Gelir)) for row in rows[:TOP_PRODUCTS]]
    rest = sum(float(row.Gelir) for row in rows[TOP_PRODUCTS:])
    if rest:
        items.append(("Diğer", rest))
    return charts.donut(items, DONUT_TONES)


@dataclass
class HeatRow:
    plot: str
    cells: list  # (litres per m², level) per month


def irrigation_heatmap(conn, today, plots):
    months = last_months(today, TREND_MONTHS)
    after = add_months(months[-1], 1)
    litres = {}
    for row in conn.execute(IRRIGATION_SQL, months[0], after):
        litres[(row.ParselAdi, row.Yil, row.Ay)] = float(row.LitreM2)
    biggest = max(litres.values(), default=0)
    rows = []
    for plot in plots:
        cells = []
        for m in months:
            value = litres.get((plot, m.year, m.month), 0.0)
            cells.append((value, charts.heat_level(value, biggest)))
        rows.append(HeatRow(plot, cells))
    return rows, months


@dataclass
class Bar:
    ekim_id: int
    product: str
    status: str
    start: date
    end: date
    lane: int = 0


@dataclass
class Row:
    plot: str
    bars: list
    lanes: int = 1


def window(today):
    """First day of the planting chart and the first day after it."""
    first = add_months(today, -MONTHS_BACK)
    return first, add_months(today, MONTHS_AHEAD + 1)


def place_in_lanes(bars):
    """Puts overlapping plantings of one plot on separate lines."""
    lane_ends = []
    for bar in bars:
        for lane, end in enumerate(lane_ends):
            if bar.start > end:
                bar.lane = lane
                lane_ends[lane] = bar.end
                break
        else:
            bar.lane = len(lane_ends)
            lane_ends.append(bar.end)
    return max(1, len(lane_ends))


def chart_rows(records):
    rows = {}
    for record in records:
        row = rows.setdefault(record.ParselAdi, Row(record.ParselAdi, []))
        if record.EkimId is not None:
            row.bars.append(
                Bar(
                    record.EkimId,
                    record.UrunAdi,
                    record.Durum,
                    record.EkimTarihi,
                    record.BitisTarihi,
                )
            )
    for row in rows.values():
        row.lanes = place_in_lanes(row.bars)
    return list(rows.values())


class Chart:
    """Turns dates into SVG coordinates for the planting chart."""

    LABEL_WIDTH = 110
    WIDTH = 1000
    HEADER = 28
    LANE = 30
    ROW_GAP = 8

    def __init__(self, first, after, today, months, rows):
        self.first, self.after, self.today = first, after, today
        self.months = months
        self.rows = rows
        self.days = (after - first).days

    def x(self, day):
        day = min(max(day, self.first), self.after)
        span = self.WIDTH - self.LABEL_WIDTH
        return round(self.LABEL_WIDTH + span * (day - self.first).days / self.days, 1)

    def row_top(self, index):
        top = self.HEADER
        for row in self.rows[:index]:
            top += row.lanes * self.LANE + self.ROW_GAP
        return top

    @property
    def height(self):
        return self.row_top(len(self.rows))

    def short_month(self, day):
        return short_month(day)


def load(conn, today=None):
    today = today or date.today()
    figures = conn.execute(
        FIGURES_SQL, today, today + timedelta(days=UPCOMING_DAYS)
    ).fetchone()
    first, after = window(today)
    rows = chart_rows(conn.execute(PLANTINGS_SQL, after, first).fetchall())
    chart_months = [add_months(first, i) for i in range(MONTHS_BACK + MONTHS_AHEAD + 1)]
    columns, revenue_months = revenue_columns(conn, today)
    heat_rows, heat_months = irrigation_heatmap(conn, today, [r.plot for r in rows])
    recent, _ = crud.list_rows(conn, TABLES["Satis"], page_size=5)
    return {
        "today": today,
        "title": month_name(today),
        "figures": figures,
        "key_figures": key_figures(conn, today, figures),
        "revenue_columns": columns,
        "revenue_range": f"{month_name(revenue_months[0])} - {month_name(revenue_months[-1])}",
        "product_slices": product_slices(conn, today),
        "heat_rows": heat_rows,
        "heat_months": heat_months,
        "recent_sales": recent,
        "upcoming_days": UPCOMING_DAYS,
        "chart": Chart(first, after, today, chart_months, rows),
    }
