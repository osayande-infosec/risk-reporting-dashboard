#!/usr/bin/env python3
"""
Technology Risk Reporting Dashboard
====================================
Main entry point — loads sample data, runs all engines, and generates
executive risk dashboards, remediation tracking reports, and governance
committee reports in Markdown and HTML.

Usage:
    python main.py
"""

import json
import os
import sys
from datetime import datetime

# ── Imports ───────────────────────────────────────────────────────────────

from src.models.risk_register import (
    RiskCategory,
    RiskDomain,
    RiskEntry,
    RiskRegister,
    RiskControl,
    RiskRating,
    RiskStatus,
    LikelihoodLevel,
    ImpactLevel,
    TreatmentStrategy,
)
from src.models.kri_metrics import KRIDashboard, KRIMetric, MetricDataPoint
from src.models.remediation import (
    RemediationItem,
    RemediationTracker,
    RemediationPriority,
    RemediationStatus,
    RemediationSource,
)
from src.engine.heatmap_generator import HeatmapGenerator
from src.engine.metrics_engine import MetricsEngine
from src.engine.aggregator import RiskAggregator
from src.visualization.heatmap_renderer import HeatmapRenderer
from src.visualization.trend_charts import sparkline, ascii_bar_chart
from src.reports.executive_dashboard import ExecutiveDashboard
from src.reports.remediation_report import RemediationReport
from src.reports.committee_report import CommitteeReport


# ── Configuration ─────────────────────────────────────────────────────────

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_DIR = os.path.join(BASE_DIR, "config")
OUTPUT_DIR = os.path.join(BASE_DIR, "reports_output")

ORGANIZATION = "CyberGuard NG"
REPORTING_PERIOD = datetime.utcnow().strftime("%Y-%m")


# ── Data Loaders ──────────────────────────────────────────────────────────

def load_config() -> dict:
    """Load dashboard configuration."""
    path = os.path.join(CONFIG_DIR, "dashboard_settings.json")
    with open(path, "r") as f:
        return json.load(f)


def load_risk_register() -> RiskRegister:
    """Load sample risks into a RiskRegister."""
    path = os.path.join(DATA_DIR, "sample_risk_register.json")
    with open(path, "r") as f:
        raw = json.load(f)

    register = RiskRegister(organization=ORGANIZATION)

    for r in raw:
        controls = [
            RiskControl(
                control_id=c["control_id"],
                name=c["name"],
                description="",
                effectiveness=c.get("effectiveness", 0.0),
            )
            for c in r.get("controls", [])
        ]

        entry = RiskEntry(
            risk_id=r["risk_id"],
            title=r["title"],
            description=r.get("description", ""),
            category=RiskCategory(r["category"]),
            domain=RiskDomain(r["domain"]),
            status=RiskStatus(r.get("status", "identified")),
            inherent_likelihood=LikelihoodLevel(r.get("inherent_likelihood", 3)),
            inherent_impact=ImpactLevel(r.get("inherent_impact", 3)),
            residual_likelihood=LikelihoodLevel(r.get("residual_likelihood", 3)),
            residual_impact=ImpactLevel(r.get("residual_impact", 3)),
            treatment_strategy=TreatmentStrategy(r.get("treatment_strategy", "mitigate")),
            treatment_plan=r.get("treatment_plan", ""),
            treatment_due_date=r.get("treatment_due_date"),
            risk_owner=r.get("risk_owner", ""),
            business_unit=r.get("business_unit", ""),
            controls=controls,
            tags=r.get("tags", []),
        )
        register.add_risk(entry)

    return register


def build_remediation_tracker(register: RiskRegister) -> RemediationTracker:
    """Create remediation items derived from the risk register."""
    tracker = RemediationTracker()
    source_map = {
        "access_management": RemediationSource.RISK_ASSESSMENT,
        "vulnerability_management": RemediationSource.VULNERABILITY_SCAN,
        "endpoint_security": RemediationSource.PENETRATION_TEST,
        "application_security": RemediationSource.PENETRATION_TEST,
        "vendor_management": RemediationSource.VENDOR_ASSESSMENT,
        "regulatory_compliance": RemediationSource.REGULATORY_EXAM,
    }

    for risk in register.risks:
        if risk.status in (RiskStatus.CLOSED, RiskStatus.ACCEPTED, RiskStatus.MITIGATED):
            continue

        priority = _map_risk_to_priority(risk.residual_risk_rating)
        source = source_map.get(risk.domain.value, RemediationSource.RISK_ASSESSMENT)

        item = RemediationItem(
            item_id=f"REM-{risk.risk_id.replace('RSK-', '')}",
            title=f"Remediate: {risk.title}",
            description=risk.treatment_plan,
            priority=priority,
            source=source,
            risk_id=risk.risk_id,
            domain=risk.domain.value,
            assigned_to=risk.risk_owner,
            business_unit=risk.business_unit,
            identified_date=risk.identified_date,
            due_date=risk.treatment_due_date,
        )
        tracker.add(item)

    return tracker


def _map_risk_to_priority(rating: RiskRating) -> RemediationPriority:
    """Map risk rating to remediation priority."""
    mapping = {
        RiskRating.CRITICAL: RemediationPriority.CRITICAL,
        RiskRating.HIGH: RemediationPriority.HIGH,
        RiskRating.MEDIUM: RemediationPriority.MEDIUM,
        RiskRating.LOW: RemediationPriority.LOW,
        RiskRating.VERY_LOW: RemediationPriority.LOW,
    }
    return mapping.get(rating, RemediationPriority.MEDIUM)


# ── Report Generation ─────────────────────────────────────────────────────

def generate_all_reports(
    register: RiskRegister,
    tracker: RemediationTracker,
    kri_dashboard: KRIDashboard,
    config: dict,
):
    """Generate all dashboard reports and write to output directory."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    appetite = config.get("risk_appetite", {
        "critical": 0, "high": 5, "medium": 15, "low": 50,
    })

    # ── Executive Dashboard ──────────────────────────────────

    print("\n[2/5] Generating Executive Dashboard ...")
    exec_dash = ExecutiveDashboard(output_dir=OUTPUT_DIR)
    md = exec_dash.generate_markdown(register, tracker, kri_dashboard)
    _write(os.path.join(OUTPUT_DIR, "executive_dashboard.md"), md)
    html = exec_dash.generate_html(register, tracker, kri_dashboard)
    _write(os.path.join(OUTPUT_DIR, "executive_dashboard.html"), html)

    # ── Remediation Report ───────────────────────────────────

    print("[3/5] Generating Remediation Report ...")
    rem_report = RemediationReport(output_dir=OUTPUT_DIR)
    md = rem_report.generate_markdown(tracker)
    _write(os.path.join(OUTPUT_DIR, "remediation_report.md"), md)
    html = rem_report.generate_html(tracker)
    _write(os.path.join(OUTPUT_DIR, "remediation_report.html"), html)

    # ── Committee Report ─────────────────────────────────────

    print("[4/5] Generating Governance Committee Report ...")
    committee = CommitteeReport(output_dir=OUTPUT_DIR)
    md = committee.generate_markdown(
        register, tracker, kri_dashboard,
        risk_appetite=appetite,
    )
    _write(os.path.join(OUTPUT_DIR, "committee_report.md"), md)

    # ── Heatmap (ASCII for terminal) ─────────────────────────

    print("[5/5] Rendering Heatmaps ...")
    heatmap_gen = HeatmapGenerator()
    residual_grid = heatmap_gen.generate_overall_heatmap(register, use_residual=True)
    inherent_grid = heatmap_gen.generate_overall_heatmap(register, use_residual=False)

    ascii_residual = HeatmapRenderer.render_ascii(residual_grid)
    ascii_inherent = HeatmapRenderer.render_ascii(inherent_grid)

    # HTML heatmap
    html_heatmap = HeatmapRenderer.render_comparison_html(inherent_grid, residual_grid)
    _write(os.path.join(OUTPUT_DIR, "risk_heatmap.html"), html_heatmap)


def _write(path: str, content: str):
    """Write content to file."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  -> {os.path.relpath(path, BASE_DIR)}")


# ── Console Summary ───────────────────────────────────────────────────────

def print_console_summary(
    register: RiskRegister,
    tracker: RemediationTracker,
    kri_dashboard: KRIDashboard,
):
    """Print a compact summary to the terminal."""
    aggregator = RiskAggregator(register, tracker)
    snapshot = aggregator.executive_snapshot()
    sep = "=" * 64

    print(f"\n{sep}")
    print(f"  TECHNOLOGY RISK EXECUTIVE SNAPSHOT — {ORGANIZATION}")
    print(f"  Reporting Period: {REPORTING_PERIOD}")
    print(sep)

    print(f"\n  Portfolio Risk Score:  {snapshot['portfolio_risk_score']} / 100")
    print(f"  Total Risks:          {snapshot['total_risks']}")
    print(f"  Open Risks:           {snapshot['open_risks']}")
    print(f"  Overdue Risks:        {snapshot['overdue_risks']}")

    # Rating distribution bar chart
    dist = snapshot["rating_distribution"]
    print("\n  Risk Rating Distribution:")
    for rating in ["critical", "high", "medium", "low", "very_low"]:
        count = dist.get(rating, 0)
        bar = "#" * count
        label = rating.upper().ljust(10)
        print(f"    {label} | {bar} ({count})")

    # Remediation summary
    rem = tracker.summary()
    print(f"\n  Remediation Status:")
    print(f"    Open Items:       {rem['open_items']}")
    print(f"    Overdue Items:    {rem['overdue_items']}")
    print(f"    SLA Compliance:   {rem['sla_compliance_rate']}%")

    # KRI health
    print(f"\n  KRI Dashboard Health: {kri_dashboard.overall_health().value.upper()}")
    breached = kri_dashboard.get_breached_metrics()
    if breached:
        print(f"  Breached KRIs ({len(breached)}):")
        for m in breached:
            print(f"    - {m.name}: {m.current_value}{m.unit} (target: {m.target_value})")
    else:
        print("  No breached KRIs.")

    # Top 5 risks
    print(f"\n  Top 5 Risks by Residual Score:")
    for i, rd in enumerate(snapshot["top_risks"][:5], 1):
        print(f"    {i}. [{rd['residual_risk_rating'].upper()}] {rd['title']} "
              f"(Score: {rd['residual_risk_score']})")

    # Heatmap
    heatmap_gen = HeatmapGenerator()
    grid = heatmap_gen.generate_overall_heatmap(register, use_residual=True)
    print(HeatmapRenderer.render_ascii(grid, use_color=True))

    print(f"\n{sep}")
    print(f"  Reports written to: {os.path.relpath(OUTPUT_DIR, BASE_DIR)}/")
    print(sep)


# ── Main ──────────────────────────────────────────────────────────────────

def main():
    print("=" * 64)
    print("  Technology Risk Reporting Dashboard")
    print(f"  {ORGANIZATION} — {REPORTING_PERIOD}")
    print("=" * 64)

    # 1. Load configuration
    config = load_config()

    # 2. Load risk register
    print("\n[1/5] Loading risk register ...")
    register = load_risk_register()
    print(f"  Loaded {len(register.risks)} risks across "
          f"{len(set(r.domain for r in register.risks))} domains")

    # 3. Build remediation tracker
    tracker = build_remediation_tracker(register)
    print(f"  Created {len(tracker.items)} remediation items")

    # 4. Build KRI dashboard
    engine = MetricsEngine(organization=ORGANIZATION)
    kri_dashboard = engine.build_standard_kri_dashboard(
        register, tracker, reporting_period=REPORTING_PERIOD,
    )
    print(f"  Computed {len(kri_dashboard.metrics)} KRI metrics")

    # 5. Generate reports
    generate_all_reports(register, tracker, kri_dashboard, config)

    # 6. Print console summary
    print_console_summary(register, tracker, kri_dashboard)

    print("\nDone.")


if __name__ == "__main__":
    main()
