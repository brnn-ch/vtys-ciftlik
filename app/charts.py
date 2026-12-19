"""Geometry for the small SVG charts on the summary page.

The charts are drawn on the server as SVG: no JavaScript library is needed
and the page keeps loading files only from this site.
"""

import math
from dataclasses import dataclass


@dataclass
class Column:
    label: str
    value: float
    x: float
    y: float
    width: float
    height: float
    highlight: bool = False


def bar_chart(points, width=600, height=220, gap=0.35, top=28, bottom=24):
    """Columns for (label, value) pairs; the largest one is highlighted."""
    if not points:
        return []
    biggest = max(value for _, value in points) or 1
    slot = width / len(points)
    bar_width = slot * (1 - gap)
    usable = height - top - bottom
    columns = []
    for index, (label, value) in enumerate(points):
        bar_height = max(usable * value / biggest, 4 if value else 0)
        columns.append(
            Column(
                label=label,
                value=value,
                x=round(index * slot + (slot - bar_width) / 2, 1),
                y=round(height - bottom - bar_height, 1),
                width=round(bar_width, 1),
                height=round(bar_height, 1),
                highlight=value == biggest and value > 0,
            )
        )
    return columns


def sparkline(values, width=120, height=36, pad=3):
    """SVG path through the values, scaled to the box."""
    if len(values) < 2:
        return ""
    low, high = min(values), max(values)
    spread = (high - low) or 1
    step = (width - 2 * pad) / (len(values) - 1)
    points = [
        (pad + i * step, height - pad - (v - low) / spread * (height - 2 * pad))
        for i, v in enumerate(values)
    ]
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in points)


def area_under(line, width=120, height=36, pad=3):
    """Close a sparkline down to the bottom edge so it can be filled.

    The line always starts at x=pad and ends at x=width-pad, so two corner
    points are enough.
    """
    if not line:
        return ""
    return f"{line} L{width - pad},{height} L{pad},{height} Z"


@dataclass
class Slice:
    label: str
    value: float
    share: float
    path: str
    tone: str


def donut(items, tones, radius=80, thickness=26, center=100):
    """Ring segments for (label, value) pairs, as SVG paths."""
    total = sum(value for _, value in items)
    if not total:
        return []
    inner = radius - thickness
    slices, angle = [], -math.pi / 2
    for (label, value), tone in zip(items, tones, strict=False):
        sweep = 2 * math.pi * value / total
        # A full circle cannot be drawn as one arc, so it is kept just short.
        end = angle + min(sweep, 2 * math.pi - 0.001)
        large = 1 if sweep > math.pi else 0

        def point(r, a):
            return center + r * math.cos(a), center + r * math.sin(a)

        x1, y1 = point(radius, angle)
        x2, y2 = point(radius, end)
        x3, y3 = point(inner, end)
        x4, y4 = point(inner, angle)
        path = (
            f"M{x1:.2f},{y1:.2f} A{radius},{radius} 0 {large} 1 {x2:.2f},{y2:.2f} "
            f"L{x3:.2f},{y3:.2f} A{inner},{inner} 0 {large} 0 {x4:.2f},{y4:.2f} Z"
        )
        slices.append(Slice(label, value, value / total, path, tone))
        angle += sweep
    return slices


def heat_level(value, biggest, levels=5):
    """0 for no value, otherwise 1..levels by share of the biggest value."""
    if not value or not biggest:
        return 0
    return min(levels, math.ceil(value / biggest * levels))


def trend(current, previous):
    """Change in percent, or None when there is nothing to compare with."""
    if not previous:
        return None
    return round((current - previous) * 100 / previous, 1)
