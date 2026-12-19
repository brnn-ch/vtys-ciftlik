from app import charts


def test_bar_chart_highlights_biggest_and_fits_box():
    columns = charts.bar_chart(
        [("Oca", 10), ("Şub", 40), ("Mar", 0)], width=300, height=200
    )
    assert [c.highlight for c in columns] == [False, True, False]
    assert columns[2].height == 0
    for c in columns:
        assert 0 <= c.x and c.x + c.width <= 300
        assert c.y + c.height <= 200


def test_sparkline_needs_two_points():
    assert charts.sparkline([5]) == ""
    path = charts.sparkline([1, 3, 2])
    assert path.startswith("M") and path.count("L") == 2


def test_area_closes_the_line_at_the_bottom():
    assert charts.area_under("") == ""
    line = charts.sparkline([1, 3, 2])
    area = charts.area_under(line)
    assert area.startswith(line) and area.endswith("L117,36 L3,36 Z")


def test_donut_shares_add_up():
    slices = charts.donut([("A", 30), ("B", 70)], ("leaf", "lime"))
    assert [s.tone for s in slices] == ["leaf", "lime"]
    assert abs(sum(s.share for s in slices) - 1) < 1e-9
    assert charts.donut([("A", 0)], ("leaf",)) == []


def test_heat_level_scale():
    assert charts.heat_level(0, 100) == 0
    assert charts.heat_level(1, 100) == 1
    assert charts.heat_level(100, 100) == 5


def test_trend_percent():
    assert charts.trend(120, 100) == 20.0
    assert charts.trend(80, 100) == -20.0
    assert charts.trend(5, 0) is None
