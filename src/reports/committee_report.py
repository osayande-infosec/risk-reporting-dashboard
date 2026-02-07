"""
Governance Committee Report
===========================
Produces quarterly board-ready reports with risk appetite alignment,
year-over-year comparisons, and strategic recommendations.
"""

import os
from datetime import datetime
from typing import Dict, List, Optional

from src.models.risk_register import RiskRegister, RiskRating
from src.models.kri_metrics import KRIDashboard, MetricStatus
from src.models.remediation import RemediationTracker
from src.engine.aggregator import RiskAggregator
from src.engine.heatmap_generator import HeatmapGenerator
from src.visualization.heatmap_renderer import HeatmapRenderer


DEFAULT_RISK_APPETITE = {
    "critical": 0,
    "high": 5,
    "medium": 15,
    "low": 50,
}


class CommitteeReport:
    """Generates governance committee / board-level risk reports."""

    def __init__(self, output_dir: str = "reports_output"):
        self.output_dir = output_dir
        self.heatmap_gen = HeatmapGenerator()

    def generate_markdown(
        self,
        register: RiskRegister,
        tracker: RemediationTracker,
        kri_dashboard: KRIDashboard,
        risk_appetite: Optional[Dict[str, int]] = None,
        prior_period_data: Optional[Dict] = None,
    ) -> str:
        """Generate a governance committee report in Markdown."""
        appetite = risk_appetite or DEFAULT_RISK_APPETITE
        aggregator = RiskAggregator(register, tracker)
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

        lines = [
            "# Technology Risk Governance Committee Report",
            "",
            f"**Organization:** {register.organization}",
            f"**Reporting Period:** {kri_dashboard.reporting_period}",
            f"**Report Date:** {now}",
            "",
            "---",
            "",
            "## 1. Executive Summary",
            "",
            f"The organization currently maintains **{len(register.risks)}** risks "
            f"in the technology risk register. Of these, **{len(register.get_open_risks())}** "
            f"are open and actively managed.",
            "",
        ]

        snapshot = aggregator.executive_snapshot()
        score = snapshot["portfolio_risk_score"]
        if score < 30:
            posture = "**strong** with risk levels well within appetite."
        elif score < 50:
            posture = "**acceptable** but certain domains require attention."
        elif score < 70:
            posture = "**elevated** with multiple areas exceeding risk appetite."
        else:
            posture = "**critical** requiring immediate executive intervention."

        lines.append(f"Overall technology risk posture is {posture}")
        lines.append("")

        # Risk Appetite Alignment
        lines.append("## 2. Risk Appetite Alignment")
        lines.append("")
        appetite_result = aggregator.risk_appetite_analysis(appetite)
        lines.append("| Rating | Appetite Limit | Current Count | Status |")
        lines.append("|--------|----------------|---------------|--------|")
        for rating, data in appetite_result.items():
            status = "✅ Within" if data["within_appetite"] else f"❌ Exceeded by {data['excess']}"
            lines.append(
                f"| {rating.upper()} | {data['limit']} | {data['actual']} | {status} |"
            )
        lines.append("")

        # KRI Dashboard
        lines.append("## 3. Key Risk Indicators")
        lines.append("")
        breached = kri_dashboard.get_breached_metrics()
        if breached:
            lines.append(f"**⚠ {len(breached)} KRI(s) have breached their threshold:**\n")
            for m in breached:
                lines.append(f"- **{m.name}**: {m.current_value}{m.unit} (threshold breach)")
            lines.append("")

        lines.append("| KRI | Value | Target | Status |")
        lines.append("|-----|-------|--------|--------|")
        for m in kri_dashboard.metrics:
            icon = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(m.status.value, "⚪")
            lines.append(
                f"| {m.name} | {m.current_value}{m.unit} | {m.target_value}{m.unit} | {icon} |"
            )
        lines.append("")

        # Category breakdown
        lines.append("## 4. Risk Category Analysis")
        lines.append("")
        lines.append("| Category | Total | Critical/High | Avg Residual Score |")
        lines.append("|----------|-------|---------------|---------------------|")
        for c in aggregator.category_risk_summary():
            lines.append(
                f"| {c['category'].title()} | {c['total_risks']} "
                f"| {c['critical_high']} | {c['avg_residual']} |"
            )
        lines.append("")

        # Remediation Status
        rem_summary = tracker.summary()
        lines.append("## 5. Remediation Status")
        lines.append("")
        lines.append(f"| Metric | Value |")
        lines.append(f"|--------|-------|")
        lines.append(f"| Open Items | {rem_summary['open_items']} |")
        lines.append(f"| Overdue Items | {rem_summary['overdue_items']} |")
        lines.append(f"| SLA Compliance | {rem_summary['sla_compliance_rate']}% |")
        lines.append("")

        aging = rem_summary["aging_distribution"]
        if aging:
            lines.append("### Aging Analysis")
            lines.append("")
            lines.append("| Bucket | Count |")
            lines.append("|--------|-------|")
            for bucket, count in aging.items():
                lines.append(f"| {bucket} | {count} |")
            lines.append("")

        # YoY comparison
        if prior_period_data:
            lines.append("## 6. Period-over-Period Comparison")
            lines.append("")
            lines.append("| Metric | Prior Period | Current | Change |")
            lines.append("|--------|-------------|---------|--------|")
            for metric_name, prior_val in prior_period_data.items():
                current_val = snapshot.get(metric_name, 0)
                delta = current_val - prior_val if isinstance(current_val, (int, float)) else "N/A"
                direction = "↑" if isinstance(delta, (int, float)) and delta > 0 else "↓" if isinstance(delta, (int, float)) and delta < 0 else "→"
                lines.append(
                    f"| {metric_name.replace('_', ' ').title()} | {prior_val} | {current_val} | {direction} {delta} |"
                )
            lines.append("")

        # Recommendations
        lines.append("## 7. Recommendations for Committee Action")
        lines.append("")
        recs = self._generate_committee_recommendations(
            snapshot, appetite_result, breached, rem_summary
        )
        for i, rec in enumerate(recs, 1):
            lines.append(f"{i}. {rec}")
        lines.append("")

        # Appendix
        lines.append("## Appendix: Top 10 Risks")
        lines.append("")
        lines.append("| # | Risk ID | Title | Rating | Score | Owner |")
        lines.append("|---|---------|-------|--------|-------|-------|")
        for i, r in enumerate(snapshot["top_risks"][:10], 1):
            lines.append(
                f"| {i} | {r['risk_id']} | {r['title'][:40]} "
                f"| {r['residual_risk_rating'].upper()} | {r['residual_risk_score']} "
                f"| {r['risk_owner'][:25]} |"
            )
        lines.append("")

        lines.append("---")
        lines.append(f"*Prepared for the Risk Governance Committee — {now}*")

        return "\n".join(lines)

    # ── Recommendations Logic ─────────────────────────────────────────────

    @staticmethod
    def _generate_committee_recommendations(
        snapshot: Dict,
        appetite: Dict,
        breached_kris: List,
        rem_summary: Dict,
    ) -> List[str]:
        recs = []

        # Appetite breaches
        for rating, data in appetite.items():
            if not data["within_appetite"]:
                recs.append(
                    f"**{rating.upper()} risks exceed appetite** by {data['excess']}. "
                    f"Committee to review and approve additional treatments or adjust appetite."
                )

        # KRI breaches
        if breached_kris:
            recs.append(
                f"**{len(breached_kris)} KRI threshold breach(es)** detected. "
                f"Immediate review of contributing factors is recommended."
            )

        # Overdue remediations
        if rem_summary["overdue_items"] > 0:
            recs.append(
                f"**{rem_summary['overdue_items']} overdue remediation(s).** "
                f"Escalation to respective business unit leaders is recommended."
            )

        # SLA compliance
        if rem_summary["sla_compliance_rate"] < 80:
            recs.append(
                f"SLA compliance at **{rem_summary['sla_compliance_rate']}%** "
                f"(below 80% threshold). Process improvement review needed."
            )

        # Portfolio score
        if snapshot["portfolio_risk_score"] > 60:
            recs.append(
                "Portfolio risk score is elevated. Strategic risk reduction "
                "initiative should be prioritized."
            )

        if not recs:
            recs.append(
                "Risk posture is within acceptable limits. Continue standard "
                "monitoring and assessment cadence."
            )

        return recs

    # ── Save ──────────────────────────────────────────────────────────────

    def save(
        self,
        register: RiskRegister,
        tracker: RemediationTracker,
        kri_dashboard: KRIDashboard,
        risk_appetite: Optional[Dict[str, int]] = None,
    ) -> Dict[str, str]:
        os.makedirs(self.output_dir, exist_ok=True)
        ts = datetime.utcnow().strftime("%Y%m%d")
        saved = {}
        path = os.path.join(self.output_dir, f"committee_report_{ts}.md")
        with open(path, "w") as f:
            f.write(self.generate_markdown(register, tracker, kri_dashboard, risk_appetite))
        saved["markdown"] = path
        return saved
