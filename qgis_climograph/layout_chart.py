"""Construct a print-layout climograph entirely from native QGIS items."""

import calendar
import math

from qgis.PyQt.QtCore import QPointF, Qt
from qgis.PyQt.QtGui import QColor, QFont, QPolygonF
from qgis.core import (
    Qgis,
    QgsFillSymbol,
    QgsLayoutItemLabel,
    QgsLayoutItemPolygon,
    QgsLayoutItemPolyline,
    QgsLayoutMeasurement,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsLineSymbol,
    QgsTextFormat,
)

MM = Qgis.LayoutUnit.Millimeters
ALIGN = getattr(Qt, "AlignmentFlag", Qt)
HEIGHT_RATIO = 92 / 160


def _nice_step(value):
    power = 10 ** math.floor(math.log10(value))
    return next(step * power for step in (1, 2, 2.5, 5, 10) if step * power >= value)


def _climate_scales(temperatures, precipitation):
    low = min(0, min(temperatures))
    high = max(0, max(temperatures))
    step = _nice_step(max(1, (high - low) / 5))
    min_tick = math.floor(low / step)
    intervals = max(4, math.ceil(high / step) - min_tick)
    rain_step = _nice_step(max(1, max(precipitation) * 1.06 / intervals))
    return step, min_tick, intervals, rain_step


def add_climograph(
    layout,
    page_number,
    width_mm,
    title,
    period,
    attribution,
    temperatures,
    precipitation,
    colors,
    font_family,
):
    """Insert native artwork into an existing page and return the chart group."""
    title = title.strip()
    if not title:
        raise ValueError("Enter a chart title.")
    if (
        len(temperatures) != 12
        or len(precipitation) != 12
        or not all(math.isfinite(v) and -100 <= v <= 80 for v in temperatures)
        or not all(math.isfinite(v) and 0 <= v <= 10000 for v in precipitation)
    ):
        raise ValueError(
            "Enter valid temperature and precipitation values for all 12 months."
        )

    page = layout.pageCollection().page(page_number)
    if page is None:
        raise ValueError("Select an existing layout page.")
    size = layout.convertFromLayoutUnits(
        layout.convertToLayoutUnits(page.pageSize()), MM
    )
    width = min(width_mm, size.width() - 16, (size.height() - 16) / HEIGHT_RATIO)
    if width < 65:
        raise ValueError("Choose a page with room for a chart at least 65 mm wide.")
    scale = width / 160
    chart_name = f"Climograph · {title}"
    items = []
    undo = layout.undoStack()
    step, min_tick, intervals, rain_step = _climate_scales(temperatures, precipitation)

    def add(item, name, x, y, layer):
        item.setId(f"{title} · {name}")
        layout.addLayoutItem(item)
        item.attemptMove(
            QgsLayoutPoint(8 + x * scale, 8 + y * scale, MM), page=page_number
        )
        item.setZValue(layer)
        items.append(item)
        return item

    def shape(points, name, color, layer, line_width=None):
        x = min(p[0] for p in points)
        y = min(p[1] for p in points)
        nodes = QPolygonF(
            [
                QPointF(
                    layout.convertToLayoutUnits(
                        QgsLayoutMeasurement((px - x) * scale, MM)
                    ),
                    layout.convertToLayoutUnits(
                        QgsLayoutMeasurement((py - y) * scale, MM)
                    ),
                )
                for px, py in points
            ]
        )
        if line_width is None:
            item = QgsLayoutItemPolygon(nodes, layout)
            symbol = QgsFillSymbol.createSimple({"color": color, "outline_style": "no"})
        else:
            item = QgsLayoutItemPolyline(nodes, layout)
            symbol = QgsLineSymbol.createSimple(
                {
                    "line_color": color,
                    "line_width": str(max(0.08, line_width * scale)),
                    "joinstyle": "round",
                }
            )
        item.setSymbol(symbol)
        return add(item, name, x, y, layer)

    def rect(x, y, w, h, name, color, layer):
        return shape(
            [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], name, color, layer
        )

    def label(text, name, x, y, w, h, point_size, layer, align, bold=False):
        item = QgsLayoutItemLabel(layout)
        item.setText(text)
        item.setMargin(0)
        item.setHAlign(align)
        item.setVAlign(ALIGN.AlignVCenter)
        fmt = QgsTextFormat()
        font = QFont(font_family)
        font.setBold(bold)
        fmt.setFont(font)
        fmt.setSize(max(4.5, point_size * scale))
        fmt.setSizeUnit(Qgis.RenderUnit.Points)
        fmt.setColor(QColor(colors["text"]))
        item.setTextFormat(fmt)
        item.attemptResize(QgsLayoutSize(w * scale, h * scale, MM))
        return add(item, name, x, y, layer)

    # Reserve a stack above items already in the layout.
    layer = max((item.zValue() for item in layout.items()), default=0) + 1
    left, right, top, bottom = 14, 146, 30, 71
    month_width = (right - left) / 12
    xs = [left + (i + 0.5) * month_width for i in range(12)]
    ys = [
        bottom - (v / step - min_tick) * (bottom - top) / intervals
        for v in temperatures
    ]
    curve = [(left, ys[0]), *zip(xs, ys), (right, ys[-1])]

    undo.beginMacro("Add climograph")
    try:
        rect(0, 0, 160, 92, "Background", colors["background"], layer)
        shape(
            [(left, bottom), *curve, (right, bottom)],
            "Temperature fill",
            colors["fill"],
            layer + 1,
        )
        for i in range(intervals + 1):
            y = bottom - i * (bottom - top) / intervals
            shape(
                [(left, y), (right, y)],
                f"Grid {i + 1}",
                colors["grid"],
                layer + 2,
                0.17,
            )
            label(
                f"{(min_tick + i) * step:g}",
                f"Temperature tick {i + 1}",
                0,
                y - 2,
                12,
                4,
                7.7,
                layer + 6,
                ALIGN.AlignRight,
            )
            label(
                f"{i * rain_step:g}",
                f"Precipitation tick {i + 1}",
                148,
                y - 2,
                12,
                4,
                7.7,
                layer + 6,
                ALIGN.AlignLeft,
            )
        for month, x, value in zip(list(calendar.month_abbr)[1:], xs, precipitation):
            bar_height = value / (rain_step * intervals) * (bottom - top)
            if bar_height > 0:
                rect(
                    x - month_width * 0.27,
                    bottom - bar_height,
                    month_width * 0.54,
                    bar_height,
                    f"{month} precipitation bar",
                    colors["bars"],
                    layer + 3,
                )
            label(
                month,
                f"{month} label",
                x - month_width / 2,
                72,
                month_width,
                5,
                7.5,
                layer + 6,
                ALIGN.AlignHCenter,
            )
        shape(curve, "Temperature line", colors["line"], layer + 4, 0.45)
        shape(
            [(left, top), (right, top), (right, bottom), (left, bottom), (left, top)],
            "Plot frame",
            colors["text"],
            layer + 5,
            0.21,
        )
        label(
            title,
            "Title",
            3,
            2,
            154,
            10,
            min(18, 560 / len(title)),
            layer + 6,
            ALIGN.AlignLeft,
            True,
        )
        label(period, "Period", 3, 13, 154, 5, 9, layer + 6, ALIGN.AlignLeft)
        label(
            "Temperature (°C)",
            "Left axis title",
            14,
            23,
            57,
            5,
            9,
            layer + 6,
            ALIGN.AlignLeft,
            True,
        )
        label(
            "Precipitation (mm)",
            "Right axis title",
            89,
            23,
            57,
            5,
            9,
            layer + 6,
            ALIGN.AlignRight,
            True,
        )
        label(
            f"Annual precipitation: {math.fsum(precipitation):,.0f} mm",
            "Annual precipitation",
            14,
            78,
            132,
            5,
            8.5,
            layer + 6,
            ALIGN.AlignLeft,
            True,
        )
        label(
            attribution, "Data source", 14, 84, 132, 5, 7.6, layer + 6, ALIGN.AlignLeft
        )
        group = layout.groupItems(items)
        if group is None:
            raise RuntimeError("QGIS could not group the chart items.")
        group.setId(chart_name)
        group.setZValue(layer + 7)
    finally:
        undo.endMacro()
    layout.setSelectedItem(group)
    return group
