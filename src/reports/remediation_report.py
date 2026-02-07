"""
Remediation Status Report
=========================
Generates detailed remediation tracking reports with SLA analysis,
aging breakdown, owner accountability, and escalation summaries.
"""

import os
from datetime import datetime
from typing import Dict, List

from src.models.remediation import (
    RemediationItem,
    RemediationPriority,
    RemediationStatus,
    RemediationTracker,
)


class RemediationReport:
    """Generates remediation tracking reports."""

    def __init__(self, output_dir: str = "reports_output"):
        self.output_dir = output_dir

    # ── Markdown Report ───────────────────────────────────────────────────

    def generate_markdown(self, tracker: RemediationTracker) -> str:
        """Full remediation status report in Markdown."""
        summary = tracker.summary()
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

        lines = [
            "# Remediation Tracking Report",
            f"**Report Date:** {now}",
            "",
            "---",
            "",
            "## Summary",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Total Items | {summary['total_items']} |",
            f"| Open Items | {summary['open_items']} |",
            f"| Overdue Items | {summary['overdue_items']} |",
            f"| SLA Compliance Rate | {summary['sla_compliance_rate']}% |",
            "",
        ]

        # Priority distribution
        lines.append("## Open Items by Priority")
        lines.append("")
        lines.append("| Priority | Count |")
        lines.append("|----------|-------|")
        for p, c in summary["priority_distribution"].items():
            lines.append(f"| {p.upper()} | {c} |")
        lines.append("")

        # Aging distribution
        lines.append("## Aging Analysis")
        lines.append("")
        lines.append("| Bucket | Count |")
        lines.append("|--------|-------|")
        for bucket, count in summary["aging_distribution"].items():
            lines.append(f"| {bucket} | {count} |")
        lines.append("")

        # Overdue items detail
        overdue = tracker.get_overdue()
        if overdue:
            lines.append("## Overdue Items ⚠️")
            lines.append("")
            lines.append("| ID | Title | Priority | Due Date | Days Open | Assigned To |")
            lines.append("|----|-------|----------|----------|-----------|-------------|")
            for item in sorted(overdue, key=lambda x: x.days_open, reverse=True):
                lines.append(
                    f"| {item.item_id} | {item.title[:35]} | {item.priority.value} "
                    f"| {item.due_date} | {item.days_open} | {item.assigned_to} |"
                )
            lines.append("")

        # All open items
        open_items = tracker.get_open_items()
        lines.append("## All Open Items")
        lines.append("")
        lines.append("| ID | Title | Priority | Status | SLA | Due | Owner |")
        lines.append("|----|-------|----------|--------|-----|-----|-------|")
        for item in sorted(open_items, key=lambda x: list(RemediationPriority).index(x.priority)):
            lines.append(
                f"| {item.item_id} | {item.title[:30]} | {item.priority.value} "
                f"| {item.status.value} | {item.sla_status} | {item.due_date} "
                f"| {item.assigned_to[:20]} |"
            )
        lines.append("")

        # SLA Compliance Breakdown
        lines.append("## SLA Compliance by Priority")
        lines.append("")
        lines.append("| Priority | Total | Met | Breached | Compliance % |")
        lines.append("|----------|-------|-----|----------|--------------|")
        for priority in RemediationPriority:
            items = tracker.get_by_priority(priority)
            completed = [
                i for i in items
                if i.status in (RemediationStatus.CLOSED, RemediationStatus.VERIFIED)
            ]
            met = sum(1 for i in completed if i.sla_status == "MET")
            breached = len(completed) - met
            rate = (met / len(completed) * 100) if completed else 0
            lines.append(
                f"| {priority.value.upper()} | {len(completed)} | {met} | {breached} | {rate:.0f}% |"
            )
        lines.append("")

        lines.append("---")
        lines.append(f"*Generated {now} — Technology Risk Reporting Dashboard v1.0*")

        return "\n".join(lines)

    # ── HTML Report ───────────────────────────────────────────────────────

    def generate_html(self, tracker: RemediationTracker) -> str:
        """Full remediation tracking report in HTML."""
        summary = tracker.summary()
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

        overdue_rows = ""
        for item in sorted(tracker.get_overdue(), key=lambda x: x.days_open, reverse=True):
            overdue_rows += (
                f"<tr style='background:#fff3f3;'>"
                f"<td>{item.item_id}</td><td>{item.title}</td>"
                f"<td><strong>{item.priority.value.upper()}</strong></td>"
                f"<td>{item.due_date}</td><td>{item.days_open}</td>"
                f"<td>{item.assigned_to}</td></tr>"
            )

        open_rows = ""
        for item in sorted(tracker.get_open_items(), key=lambda x: list(RemediationPriority).index(x.priority)):
            sla_color = {"MET": "#2e7d32", "ON_TRACK": "#1565c0", "AT_RISK": "#f57f17", "BREACHED": "#c62828"}.get(
                item.sla_status, "#333"
            )
            open_rows += (
                f"<tr><td>{item.item_id}</td><td>{item.title}</td>"
                f"<td>{item.priority.value}</td><td>{item.status.value}</td>"
                f"<td style='color:{sla_color}; font-weight:bold;'>{item.sla_status}</td>"
                f"<td>{item.due_date}</td><td>{item.assigned_to}</td></tr>"
            )

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Remediation Tracking Report</title>
<style>
  body {{ font-family: 'Segoe UI', Tahoma, sans-serif; margin: 30px; color: #333; }}
  h1 {{ color: #1a3c6e; border-bottom: 3px solid #1a3c6e; padding-bottom: 10px; }}
  h2 {{ color: #2c5f91; margin-top: 30px; }}
  table {{ border-collapse: collapse; width: 100%; margin: 15px 0; }}
  th, td {{ border: 1px solid #ddd; padding: 10px 14px; text-align: left; }}
  th {{ background-color: #1a3c6e; color: white; }}
  tr:nth-child(even) {{ background-color: #f9f9f9; }}
  .summary-box {{ display: flex; gap: 20px; flex-wrap: wrap; margin: 20px 0; }}
  .summary-card {{ background: #f5f5f5; border-radius: 8px; padding: 20px;
                   flex: 1; min-width: 150px; text-align: center; }}
  .summary-card h3 {{ margin: 0; font-size: 2em; }}
  .score-good {{ color: #2e7d32; }}
  .score-bad {{ color: #c62828; }}
  footer {{ margin-top: 40px; text-align: center; color: #888; font-size: 0.85em; }}
</style>
</head>
<body>

<h1>Remediation Tracking Report</h1>
<p><strong>Report Date:</strong> {now}</p>

<div class="summary-box">
  <div class="summary-card"><p>Total</p><h3>{summary['total_items']}</h3></div>
  <div class="summary-card"><p>Open</p><h3>{summary['open_items']}</h3></div>
  <div class="summary-card"><p>Overdue</p><h3 class="score-bad">{summary['overdue_items']}</h3></div>
  <div class="summary-card"><p>SLA Rate</p><h3 class="{'score-good' if summary['sla_compliance_rate'] >= 90 else 'score-bad'}">{summary['sla_compliance_rate']}%</h3></div>
</div>

<h2>Overdue Items</h2>
<table>
  <tr><th>ID</th><th>Title</th><th>Priority</th><th>Due Date</th><th>Days Open</th><th>Owner</th></tr>
  {overdue_rows if overdue_rows else '<tr><td colspan="6" style="text-align:center;">No overdue items ✅</td></tr>'}
</table>

<h2>All Open Items</h2>
<table>
  <tr><th>ID</th><th>Title</th><th>Priority</th><th>Status</th><th>SLA</th><th>Due</th><th>Owner</th></tr>
  {open_rows if open_rows else '<tr><td colspan="7" style="text-align:center;">No open items</td></tr>'}
</table>

<footer>Technology Risk Reporting Dashboard v1.0 — Generated {now}</footer>
</body>
</html>"""
        return html

    # ── Save ──────────────────────────────────────────────────────────────

    def save(self, tracker: RemediationTracker, format: str = "all") -> Dict[str, str]:
        os.makedirs(self.output_dir, exist_ok=True)
        ts = datetime.utcnow().strftime("%Y%m%d")
        saved = {}
        if format in ("markdown", "all"):
            path = os.path.join(self.output_dir, f"remediation_report_{ts}.md")
            with open(path, "w") as f:
                f.write(self.generate_markdown(tracker))
            saved["markdown"] = path
        if format in ("html", "all"):
            path = os.path.join(self.output_dir, f"remediation_report_{ts}.html")
            with open(path, "w") as f:
                f.write(self.generate_html(tracker))
            saved["html"] = path
        return saved
