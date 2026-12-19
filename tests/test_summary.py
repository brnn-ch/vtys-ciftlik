from datetime import date

from app import summary
from app.summary import Bar, add_months, place_in_lanes

TODAY = date(2026, 12, 13)


def test_add_months_crosses_years():
    assert add_months(date(2026, 12, 13), 1) == date(2027, 1, 1)
    assert add_months(date(2026, 3, 31), -6) == date(2025, 9, 1)


def test_month_name_is_turkish():
    assert summary.month_name(TODAY) == "Aralık 2026"


def test_overlapping_plantings_get_separate_lanes():
    bars = [
        Bar(1, "Domates", "Devam", date(2026, 1, 1), date(2026, 3, 1)),
        Bar(2, "Biber", "Devam", date(2026, 2, 1), date(2026, 4, 1)),
        Bar(3, "Marul", "Devam", date(2026, 3, 15), date(2026, 5, 1)),
    ]
    assert place_in_lanes(bars) == 2
    assert [b.lane for b in bars] == [0, 1, 0]


def test_plot_without_plantings_still_has_one_lane():
    assert place_in_lanes([]) == 1


def test_load_reads_figures_and_every_plot(conn):
    data = summary.load(conn, TODAY)
    plots = conn.execute("SELECT COUNT(*) FROM Parsel").fetchval()
    assert len(data["chart"].rows) == plots
    assert data["figures"].AktifEkim >= 0
    assert data["title"] == "Aralık 2026"


def test_bars_stay_inside_the_chart(conn):
    chart = summary.load(conn, TODAY)["chart"]
    for row in chart.rows:
        for bar in row.bars:
            assert chart.LABEL_WIDTH <= chart.x(bar.start) <= chart.WIDTH
            assert chart.x(bar.start) <= chart.x(bar.end) <= chart.WIDTH


def test_summary_page_shows_chart(db_client):
    body = db_client.get("/").get_data(as_text=True)
    assert 'class="timeline"' in body
    assert "Devam eden ekim" in body
    assert "/kayit/Ekim/" in body  # bars open their planting


def test_key_figures_and_charts(conn):
    data = summary.load(conn, TODAY)
    labels = [f.label for f in data["key_figures"]]
    assert labels == ["Satış geliri", "Hasat", "Devam eden ekim", "Müşteri"]
    assert len(data["revenue_columns"]) == summary.TREND_MONTHS
    assert data["product_slices"]
    assert len(data["heat_rows"]) == len(data["chart"].rows)
    assert all(len(r.cells) == summary.TREND_MONTHS for r in data["heat_rows"])
    assert 0 < len(data["recent_sales"]) <= 5


def test_same_day_last_year_handles_leap_day():
    from datetime import date

    assert summary.same_day_last_year(date(2028, 2, 29)) == date(2027, 2, 28)
