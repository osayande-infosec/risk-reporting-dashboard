"""
Executive Dashboard Report
===========================
Generates executive-level risk dashboard output in Markdown and HTML,
combining heatmaps, KRI cards, top risks, and remediation status.
"""

import os
from datetime import datetime
from typing import Dict, List, Optional

from src.models.risk_register import RiskRegister, RiskRating
from src.models.kri_metrics import KRIDashboard, MetricStatus
from src.models.remediation import RemediationTracker
from src.engine.heatmap_generator import HeatmapGenerator
from src.engine.aggregator import RiskAggregator
from src.visualization.heatmap_renderer import HeatmapRenderer
from src.visualization.trend_charts import (
    render_html_kri_card,
    render_html_trend,
    sparkline,
    ascii_bar_chart,
)


class ExecutiveDashboard:
    """Generates executive risk dashboard reports."""

    def __init__(self, output_dir: str = "reports_output"):
        self.output_dir = output_dir
        self.heatmap_gen = HeatmapGenerator()

    # ── Markdown Dashboard ────────────────────────────────────────────────

    def generate_markdown(
        self,
        register: RiskRegister,
        tracker: RemediationTracker,
        kri_dashboard: KRIDashboard,
    ) -> str:
        """Generate a Markdown executive risk dashboard."""
        aggregator = RiskAggregator(register, tracker)
        snapshot = aggregator.executive_snapshot()
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

        lines = [
            "# Technology Risk Executive Dashboard",
            f"**Organization:** {register.organization}",
            f"**Report Date:** {now}",
            f"**Reporting Period:** {kri_dashboard.reporting_period}",
            "",
            "---",
            "",
            "## Portfolio Risk Summary",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Portfolio Risk Score | **{snapshot['portfolio_risk_score']}** / 100 |",
            f"| Total Risks | {snapshot['total_risks']} |",
            f"| Open Risks | {snapshot['open_risks']} |",
            f"| Overdue Risks | {snapshot['overdue_risks']} |",
            f"| Open Remediations | {snapshot['open_remediations']} |",
            f"| Overdue Remediations | {snapshot['overdue_remediations']} |",
            f"| SLA Compliance | {snapshot['sla_compliance']}% |",
            "",
            "## Risk Rating Distribution",
            "",
        ]

        dist = snapshot["rating_distribution"]
        bar_data = {
            "Critical": dist.get("critical", 0),
            "High": dist.get("high", 0),
            "Medium": dist.get("medium", 0),
            "Low": dist.get("low", 0),
            "Very Low": dist.get("very_low", 0),
        }
        lines.append("```")
        lines.append(ascii_bar_chart(bar_data, width=30))
        lines.append("```")
        lines.append("")

        # KRI Summary
        lines.append("## Key Risk Indicators")
        lines.append("")
        lines.append(f"Dashboard Health: **{kri_dashboard.overall_health().value.upper()}**")
        lines.append("")
        lines.append("| KRI | Value | Status | Trend |")
        lines.append("|-----|-------|--------|-------|")
        for m in kri_dashboard.metrics:
            status_icon = {"green": "🟢", "yellow": "🟡", "red": "🔴", "grey": "⚪"}.get(m.status.value, "⚪")
            trend_icon = {"improving": "↗", "stable": "→", "deteriorating": "↘"}.get(m.trend.value, "?")
            lines.append(
                f"| {m.name} | {m.current_value}{m.unit} | {status_icon} | {trend_icon} |"
            )
        lines.append("")

        # Top Risks
        lines.append("## Top Risks (by Residual Score)")
        lines.append("")
        lines.append("| Risk ID | Title | Rating | Score | Domain | Owner |")
        lines.append("|---------|-------|--------|-------|--------|-------|")
        for r in snapshot["top_risks"][:10]:
            lines.append(
                f"| {r['risk_id']} | {r['title'][:40]} | {r['residual_risk_rating']} "
                f"| {r['residual_risk_score']} | {r['domain']} | {r['risk_owner'][:20]} |"
            )
        lines.append("")

        # Domain breakdown
        lines.append("## Domain Risk Summary")
        lines.append("")
        lines.append("| Domain | Risks | Crit/High | Avg Score | Overdue Rem. |")
        lines.append("|--------|-------|-----------|-----------|--------------|")
        for d in snapshot["top_domains"]:
            lines.append(
                f"| {d['domain'].replace('_', ' ').title()} | {d['total_risks']} "
                f"| {d.get('critical', 0) + d.get('high', 0)} "
                f"| {d['avg_residual_score']} | {d['overdue_remediations']} |"
            )
        lines.append("")

        lines.append("---")
        lines.append(f"*Generated {now} — Technology Risk Reporting Dashboard v1.0*")

        return "\n".join(lines)

    # ── HTML Dashboard ────────────────────────────────────────────────────

    def generate_html(
        self,
        register: RiskRegister,
        tracker: RemediationTracker,
        kri_dashboard: KRIDashboard,
    ) -> str:
        """Generate a full HTML executive risk dashboard."""
        aggregator = RiskAggregator(register, tracker)
        snapshot = aggregator.executive_snapshot()
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

        # Heatmaps
        comparison = self.heatmap_gen.generate_comparison(register)
        heatmap_html = HeatmapRenderer.render_comparison_html(
            comparison["inherent"], comparison["residual"]
        )

        # KRI cards
        kri_cards = "".join(
            render_html_kri_card(
                m.name, m.current_value, m.unit,
                m.status.value, m.trend.value, m.target_value
            )
            for m in kri_dashboard.metrics
        )

        # Top risks table rows
        risk_rows = ""
        for r in snapshot["top_risks"][:10]:
            color = {"critical": "#c62828", "high": "#e65100", "medium": "#f9a825", "low": "#2e7d32"}.get(
                r["residual_risk_rating"], "#333"
            )
            risk_rows += (
                f"<tr><td>{r['risk_id']}</td><td>{r['title'][:50]}</td>"
                f"<td style='color:{color}; font-weight:bold;'>{r['residual_risk_rating'].upper()}</td>"
                f"<td>{r['residual_risk_score']}</td>"
                f"<td>{r['domain'].replace('_', ' ').title()}</td>"
                f"<td>{r['risk_owner']}</td></tr>"
            )

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Executive Risk Dashboard — {register.organization}</title>
<style>
  body {{ font-family: 'Segoe UI', Tahoma, sans-serif; margin: 30px; color: #333; }}
  h1 {{ color: #1a3c6e; border-bottom: 3px solid #1a3c6e; padding-bottom: 10px; }}
  h2 {{ color: #2c5f91; margin-top: 35px; }}
  table {{ border-collapse: collapse; width: 100%; margin: 15px 0; }}
  th, td {{ border: 1px solid #ddd; padding: 10px 14px; text-align: left; }}
  th {{ background-color: #1a3c6e; color: white; }}
  tr:nth-child(even) {{ background-color: #f9f9f9; }}
  .summary-box {{ display: flex; gap: 20px; flex-wrap: wrap; margin: 20px 0; }}
  .summary-card {{ background: #f5f5f5; border-radius: 8px; padding: 20px;
                   flex: 1; min-width: 150px; text-align: center; }}
  .summary-card h3 {{ margin: 0; font-size: 2em; }}
  .score-good {{ color: #2e7d32; }}
  .score-warn {{ color: #f57f17; }}
  .score-bad {{ color: #c62828; }}
  footer {{ margin-top: 40px; text-align: center; color: #888; font-size: 0.85em; }}
</style>
</head>
<body>

<h1>Technology Risk Executive Dashboard</h1>
<p><strong>Organization:</strong> {register.organization} &nbsp;|&nbsp;
   <strong>Period:</strong> {kri_dashboard.reporting_period} &nbsp;|&nbsp;
   <strong>Generated:</strong> {now}</p>

<h2>Portfolio Risk Summary</h2>
<div class="summary-box">
  <div class="summary-card">
    <p>Portfolio Score</p>
    <h3 class="{'score-good' if snapshot['portfolio_risk_score'] < 40 else 'score-warn' if snapshot['portfolio_risk_score'] < 60 else 'score-bad'}">{snapshot['portfolio_risk_score']}</h3>
    <p>/ 100</p>
  </div>
  <div class="summary-card">
    <p>Open Risks</p>
    <h3>{snapshot['open_risks']}</h3>
  </div>
  <div class="summary-card">
    <p>Overdue</p>
    <h3 class="score-bad">{snapshot['overdue_remediations']}</h3>
  </div>
  <div class="summary-card">
    <p>SLA Compliance</p>
    <h3 class="{'score-good' if snapshot['sla_compliance'] >= 90 else 'score-warn' if snapshot['sla_compliance'] >= 75 else 'score-bad'}">{snapshot['sla_compliance']}%</h3>
  </div>
</div>

<h2>Risk Heatmaps (Inherent vs Residual)</h2>
{heatmap_html}

<h2>Key Risk Indicators</h2>
<div style="display:flex; flex-wrap:wrap;">
{kri_cards}
</div>

<h2>Top Risks</h2>
<table>
  <tr><th>Risk ID</th><th>Title</th><th>Rating</th><th>Score</th><th>Domain</th><th>Owner</th></tr>
  {risk_rows}
</table>

<footer>
  Technology Risk Reporting Dashboard v1.0 — Generated {now}
</footer>

</body>
</html>"""
        return html

    # ── Save ──────────────────────────────────────────────────────────────

    def save(
        self,
        register: RiskRegister,
        tracker: RemediationTracker,
        kri_dashboard: KRIDashboard,
        format: str = "all",
    ) -> Dict[str, str]:
        """Save dashboard reports to disk."""
        os.makedirs(self.output_dir, exist_ok=True)
        ts = datetime.utcnow().strftime("%Y%m%d")
        saved = {}

        if format in ("markdown", "all"):
            path = os.path.join(self.output_dir, f"executive_dashboard_{ts}.md")
            with open(path, "w") as f:
                f.write(self.generate_markdown(register, tracker, kri_dashboard))
            saved["markdown"] = path

        if format in ("html", "all"):
            path = os.path.join(self.output_dir, f"executive_dashboard_{ts}.html")
            with open(path, "w") as f:
                f.write(self.generate_html(register, tracker, kri_dashboard))
            saved["html"] = path

        return saved
