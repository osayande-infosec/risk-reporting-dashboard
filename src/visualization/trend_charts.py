"""
Trend Charts
=============
Generates ASCII sparkline & bar charts and HTML trend visualizations
for KRI metrics and risk score history.
"""

from typing import Dict, List


# ─── ASCII Sparklines ────────────────────────────────────────────────────

SPARK_CHARS = "▁▂▃▄▅▆▇█"


def sparkline(values: List[float]) -> str:
    """
    Convert a list of numeric values to a Unicode sparkline string.
    
    >>> sparkline([1, 3, 5, 7, 5, 3, 1])
    '▁▃▅▇▅▃▁'
    """
    if not values:
        return ""
    mn, mx = min(values), max(values)
    rng = mx - mn or 1
    return "".join(
        SPARK_CHARS[min(int((v - mn) / rng * (len(SPARK_CHARS) - 1)), len(SPARK_CHARS) - 1)]
        for v in values
    )


def ascii_bar_chart(data: Dict[str, float], width: int = 40) -> str:
    """
    Render a horizontal ASCII bar chart.
    
    Args:
        data: Dict of label → value
        width: Max bar width in characters
    """
    if not data:
        return ""

    max_val = max(data.values()) or 1
    max_label = max(len(k) for k in data)
    lines = []
    for label, val in data.items():
        bar_len = int((val / max_val) * width)
        bar = "█" * bar_len
        lines.append(f"  {label:<{max_label}} │ {bar} {val}")
    return "\n".join(lines)


def trend_arrow(values: List[float]) -> str:
    """Return a directional arrow based on the last two values."""
    if len(values) < 2:
        return "→"
    delta = values[-1] - values[-2]
    if delta < -0.5:
        return "↘ Declining"
    elif delta > 0.5:
        return "↗ Improving"
    return "→ Stable"


# ─── HTML Trend Chart ────────────────────────────────────────────────────

def render_html_trend(
    title: str,
    labels: List[str],
    values: List[float],
    color: str = "#1a3c6e",
    target: float = None,
) -> str:
    """
    Render a simple SVG-based line chart in HTML.
    
    Args:
        title: Chart title
        labels: X-axis labels (e.g. months)
        values: Y-axis values
        color: Line color
        target: Optional target line value
    """
    if not values:
        return f"<p>No data for {title}</p>"

    width = 500
    height = 200
    padding = 40
    chart_w = width - 2 * padding
    chart_h = height - 2 * padding

    mn = min(values) * 0.9
    mx = max(values) * 1.1 or 1

    def x(i):
        return padding + (i / (len(values) - 1)) * chart_w if len(values) > 1 else padding + chart_w / 2

    def y(v):
        return padding + chart_h - ((v - mn) / (mx - mn)) * chart_h

    # Build SVG polyline
    points = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(values))

    svg_parts = [
        f"<div style='font-family: Segoe UI, sans-serif;'>",
        f"<h4 style='margin-bottom:4px;'>{title}</h4>",
        f"<svg width='{width}' height='{height}' style='background:#fafafa; border:1px solid #ddd; border-radius:4px;'>",
        # Axes
        f"<line x1='{padding}' y1='{padding}' x2='{padding}' y2='{padding + chart_h}' stroke='#ccc'/>",
        f"<line x1='{padding}' y1='{padding + chart_h}' x2='{padding + chart_w}' y2='{padding + chart_h}' stroke='#ccc'/>",
    ]

    # Target line
    if target is not None and mn <= target <= mx:
        ty = y(target)
        svg_parts.append(
            f"<line x1='{padding}' y1='{ty:.1f}' x2='{padding + chart_w}' y2='{ty:.1f}' "
            f"stroke='#e65100' stroke-dasharray='5,5' stroke-width='1'/>"
        )
        svg_parts.append(
            f"<text x='{padding + chart_w + 4}' y='{ty:.1f}' font-size='10' fill='#e65100'>Target</text>"
        )

    # Data line & dots
    svg_parts.append(
        f"<polyline points='{points}' fill='none' stroke='{color}' stroke-width='2'/>"
    )
    for i, v in enumerate(values):
        svg_parts.append(
            f"<circle cx='{x(i):.1f}' cy='{y(v):.1f}' r='4' fill='{color}'/>"
        )
        # Value label
        svg_parts.append(
            f"<text x='{x(i):.1f}' y='{y(v) - 8:.1f}' text-anchor='middle' "
            f"font-size='10' fill='#333'>{v}</text>"
        )

    # X-axis labels
    for i, label in enumerate(labels):
        svg_parts.append(
            f"<text x='{x(i):.1f}' y='{padding + chart_h + 16:.1f}' text-anchor='middle' "
            f"font-size='9' fill='#666'>{label}</text>"
        )

    svg_parts.append("</svg></div>")
    return "\n".join(svg_parts)


def render_html_kri_card(
    name: str,
    value: float,
    unit: str,
    status: str,
    trend: str,
    target: float,
) -> str:
    """Render a single KRI metric card as an HTML snippet."""
    color_map = {"green": "#2e7d32", "yellow": "#f57f17", "red": "#c62828", "grey": "#999"}
    border_color = color_map.get(status, "#999")
    trend_icon = {"improving": "↗", "stable": "→", "deteriorating": "↘"}.get(trend, "?")

    return (
        f"<div style='display:inline-block; width:200px; border:2px solid {border_color}; "
        f"border-radius:8px; padding:16px; margin:8px; text-align:center;'>"
        f"<div style='font-size:0.85em; color:#666;'>{name}</div>"
        f"<div style='font-size:2em; font-weight:bold; color:{border_color};'>{value}{unit}</div>"
        f"<div style='font-size:0.8em; color:#888;'>Target: {target}{unit} {trend_icon}</div>"
        f"</div>"
    )
