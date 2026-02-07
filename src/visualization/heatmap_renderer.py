"""
Heatmap Renderer
================
Renders risk heatmaps in ASCII (terminal) and HTML formats.
"""

from typing import Dict

from src.engine.heatmap_generator import (
    HeatmapGrid,
    LIKELIHOOD_LABELS,
    IMPACT_LABELS,
    RATING_COLORS,
)
from src.models.risk_register import RiskRating


# ─── ASCII Terminal Renderer ──────────────────────────────────────────────

# Map rating to terminal background escape codes
ANSI_BG = {
    RiskRating.CRITICAL:  "\033[41m",   # Red bg
    RiskRating.HIGH:      "\033[43m",   # Yellow bg
    RiskRating.MEDIUM:    "\033[103m",  # Bright yellow bg
    RiskRating.LOW:       "\033[42m",   # Green bg
    RiskRating.VERY_LOW:  "\033[44m",   # Blue bg
}
ANSI_RESET = "\033[0m"


class HeatmapRenderer:
    """Renders HeatmapGrid to ASCII and HTML formats."""

    # ── ASCII Heatmap ─────────────────────────────────────────────────────

    @staticmethod
    def render_ascii(grid: HeatmapGrid, use_color: bool = True) -> str:
        """
        Render a 5×5 heatmap as an ASCII table.
        
        Returns a multiline string suitable for terminal display.
        """
        lines = []
        lines.append(f"\n  {grid.title}")
        lines.append(f"  Total risks plotted: {grid.total_risks()}")
        lines.append("")

        # Column header
        header = " " * 18
        for label in IMPACT_LABELS:
            header += f" {label:^13}"
        lines.append(header)

        lines.append(" " * 18 + "-" * (14 * 5))

        # Rows: likelihood 5 → 1 (top to bottom)
        for l in range(5, 0, -1):
            label = f"  {LIKELIHOOD_LABELS[l - 1]:<15}|"
            cells = []
            for i in range(1, 6):
                cell = grid.cells[(l, i)]
                count_str = str(cell.count) if cell.count else "·"
                if use_color and cell.count > 0:
                    bg = ANSI_BG.get(cell.rating, "")
                    cells.append(f"{bg}  {count_str:^9}  {ANSI_RESET}")
                else:
                    cells.append(f"  {count_str:^9}  ")
            lines.append(label + "|".join(cells) + "|")
            lines.append(" " * 18 + "-" * (14 * 5))

        # Legend
        lines.append("")
        lines.append("  Legend: [count] = number of risks in cell")
        lines.append("  Axes:  Y = Likelihood (bottom→top)  X = Impact (left→right)")
        lines.append("")

        return "\n".join(lines)

    # ── HTML Heatmap ──────────────────────────────────────────────────────

    @staticmethod
    def render_html(grid: HeatmapGrid) -> str:
        """
        Render a 5×5 heatmap as an HTML table with inline CSS.
        """
        html_parts = [
            f"<div style='font-family: Segoe UI, sans-serif;'>",
            f"<h3>{grid.title}</h3>",
            f"<p>Total risks plotted: {grid.total_risks()}</p>",
            "<table style='border-collapse: collapse; text-align: center;'>",
        ]

        # Header row — Impact labels
        html_parts.append("<tr><th style='padding:8px;'></th>")
        for label in IMPACT_LABELS:
            html_parts.append(
                f"<th style='padding:8px; font-size:0.85em; writing-mode: horizontal-tb;'>{label}</th>"
            )
        html_parts.append("</tr>")

        # Data rows — Likelihood 5→1
        for l in range(5, 0, -1):
            html_parts.append(f"<tr><td style='padding:8px; font-weight:bold; text-align:right;'>"
                              f"{LIKELIHOOD_LABELS[l-1]}</td>")
            for i in range(1, 6):
                cell = grid.cells[(l, i)]
                bg = cell.color
                text_color = "#fff" if cell.rating in (RiskRating.CRITICAL, RiskRating.HIGH, RiskRating.VERY_LOW) else "#333"
                count_display = str(cell.count) if cell.count else ""

                tooltip_risks = ", ".join(r["risk_id"] for r in cell.risks[:5])
                tooltip = f" title='{tooltip_risks}'" if tooltip_risks else ""

                html_parts.append(
                    f"<td{tooltip} style='"
                    f"background-color:{bg}; color:{text_color}; "
                    f"padding:16px 20px; border:1px solid #ddd; "
                    f"font-weight:bold; font-size:1.1em; min-width:60px; "
                    f"cursor:default;'>"
                    f"{count_display}</td>"
                )
            html_parts.append("</tr>")

        html_parts.append("</table>")

        # Axis labels
        html_parts.append(
            "<p style='font-size:0.8em; color:#666;'>"
            "Y-axis: Likelihood (bottom → top) &nbsp;|&nbsp; "
            "X-axis: Impact (left → right)</p>"
        )
        html_parts.append("</div>")

        return "\n".join(html_parts)

    # ── Comparison HTML ───────────────────────────────────────────────────

    @classmethod
    def render_comparison_html(
        cls, inherent: HeatmapGrid, residual: HeatmapGrid
    ) -> str:
        """Render side-by-side inherent vs residual heatmaps."""
        return (
            "<div style='display:flex; gap:40px; flex-wrap:wrap;'>"
            f"<div>{cls.render_html(inherent)}</div>"
            f"<div>{cls.render_html(residual)}</div>"
            "</div>"
        )
