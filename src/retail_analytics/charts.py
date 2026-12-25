"""Inline SVG chart generation (no JavaScript or external assets).

Charts are generated server-side so the HTML report is a single portable
file that works offline and prints cleanly.
"""

from __future__ import annotations

from html import escape

PALETTE = ["#0f766e", "#2563eb", "#f59e0b", "#db2777", "#7c3aed", "#0891b2",
           "#65a30d", "#dc2626"]


def _fmt(value: float) -> str:
    if abs(value) >= 1000:
        return f"${value:,.0f}"
    return f"${value:,.2f}"


def bar_chart(rows: list[dict], label_key: str, value_key: str,
              width: int = 680, row_height: int = 30) -> str:
    if not rows:
        return '<p class="empty">No data available.</p>'
    maximum = max((abs(row[value_key]) for row in rows), default=0) or 1
    label_width, value_width = 190, 110
    bar_area = width - label_width - value_width
    height = row_height * len(rows) + 8
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" '
             f'aria-label="Bar chart" class="chart">']
    for index, row in enumerate(rows):
        y = index * row_height + 4
        bar_width = max(2, abs(row[value_key]) / maximum * bar_area)
        colour = PALETTE[index % len(PALETTE)]
        parts.append(
            f'<text x="{label_width - 8}" y="{y + 16}" text-anchor="end" '
            f'class="chart-label">{escape(str(row[label_key]))}</text>'
            f'<rect x="{label_width}" y="{y + 3}" width="{bar_width:.1f}" '
            f'height="{row_height - 10}" rx="4" fill="{colour}"/>'
            f'<text x="{label_width + bar_width + 8:.1f}" y="{y + 16}" '
            f'class="chart-value">{_fmt(row[value_key])}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def line_chart(points: list[dict], label_key: str, value_key: str,
               forecast: list[dict] | None = None,
               width: int = 680, height: int = 260) -> str:
    if not points:
        return '<p class="empty">No data available.</p>'
    forecast = forecast or []
    all_values = [p[value_key] for p in points] + [f["forecast_revenue_aud"] for f in forecast]
    maximum = max(all_values) * 1.1 or 1
    minimum = min(0.0, min(all_values))
    pad_left, pad_right, pad_top, pad_bottom = 64, 16, 16, 36
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    total_points = len(points) + len(forecast)

    def x_at(index: int) -> float:
        return pad_left + (plot_w * index / max(total_points - 1, 1))

    def y_at(value: float) -> float:
        return pad_top + plot_h - (value - minimum) / (maximum - minimum) * plot_h

    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" '
             f'aria-label="Revenue trend chart" class="chart">']
    for fraction in (0, 0.5, 1.0):
        value = minimum + (maximum - minimum) * fraction
        y = y_at(value)
        parts.append(
            f'<line x1="{pad_left}" y1="{y:.1f}" x2="{width - pad_right}" y2="{y:.1f}" '
            f'class="gridline"/><text x="{pad_left - 8}" y="{y + 4:.1f}" '
            f'text-anchor="end" class="chart-label">{_fmt(value)}</text>'
        )
    coords = " ".join(f"{x_at(i):.1f},{y_at(p[value_key]):.1f}"
                      for i, p in enumerate(points))
    parts.append(f'<polyline points="{coords}" fill="none" stroke="#0f766e" '
                 f'stroke-width="2.5"/>')
    for index, point in enumerate(points):
        parts.append(f'<circle cx="{x_at(index):.1f}" cy="{y_at(point[value_key]):.1f}" '
                     f'r="3.5" fill="#0f766e"/>')
    if forecast:
        start = len(points) - 1
        forecast_coords = [f"{x_at(start):.1f},{y_at(points[-1][value_key]):.1f}"]
        forecast_coords += [
            f"{x_at(len(points) + i):.1f},{y_at(f['forecast_revenue_aud']):.1f}"
            for i, f in enumerate(forecast)
        ]
        parts.append(f'<polyline points="{" ".join(forecast_coords)}" fill="none" '
                     f'stroke="#f59e0b" stroke-width="2.5" stroke-dasharray="6 4"/>')
    labels = [p[label_key] for p in points] + [f["month"] for f in forecast]
    step = max(1, len(labels) // 8)
    for index, label in enumerate(labels):
        if index % step == 0 or index == len(labels) - 1:
            parts.append(f'<text x="{x_at(index):.1f}" y="{height - 12}" '
                         f'text-anchor="middle" class="chart-label">{escape(str(label))}</text>')
    parts.append("</svg>")
    return "".join(parts)


def donut_chart(rows: list[dict], label_key: str, value_key: str,
                size: int = 240) -> str:
    total = sum(max(row[value_key], 0) for row in rows)
    if not rows or total <= 0:
        return '<p class="empty">No data available.</p>'
    import math

    centre, radius, stroke = size / 2, size / 2 - 34, 34
    circumference = 2 * math.pi * radius
    parts = [f'<svg viewBox="0 0 {size} {size}" role="img" '
             f'aria-label="Share chart" class="chart donut">']
    offset = 0.0
    for index, row in enumerate(rows):
        share = max(row[value_key], 0) / total
        dash = share * circumference
        parts.append(
            f'<circle cx="{centre}" cy="{centre}" r="{radius}" fill="none" '
            f'stroke="{PALETTE[index % len(PALETTE)]}" stroke-width="{stroke}" '
            f'stroke-dasharray="{dash:.1f} {circumference - dash:.1f}" '
            f'stroke-dashoffset="{-offset:.1f}" '
            f'transform="rotate(-90 {centre} {centre})"/>'
        )
        offset += dash
    parts.append(f'<text x="{centre}" y="{centre}" text-anchor="middle" '
                 f'class="donut-centre">{_fmt(total)}</text></svg>')
    legend = "".join(
        f'<li><span class="swatch" style="background:{PALETTE[i % len(PALETTE)]}"></span>'
        f'{escape(str(row[label_key]))} — {max(row[value_key], 0) / total * 100:.1f}%</li>'
        for i, row in enumerate(rows)
    )
    return "".join(parts) + f'<ul class="legend">{legend}</ul>'
