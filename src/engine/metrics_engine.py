"""
Metrics Engine
==============
Computes KRI/KPI values, rolling averages, threshold evaluations,
and trend analysis for the executive dashboard.
"""

from typing import Dict, List, Optional
from datetime import datetime

from src.models.kri_metrics import (
    KRIDashboard,
    KRIMetric,
    MetricCategory,
    MetricDataPoint,
    MetricStatus,
    MetricThreshold,
    TrendDirection,
)
from src.models.risk_register import RiskRegister, RiskRating
from src.models.remediation import RemediationTracker, RemediationPriority


class MetricsEngine:
    """
    Computes and refreshes KRI metrics from live data sources
    (risk register, remediation tracker, etc.).
    """

    def __init__(self, organization: str = ""):
        self.organization = organization

    # ── Build Standard KRI Set ────────────────────────────────────────────

    def build_standard_kri_dashboard(
        self,
        register: RiskRegister,
        tracker: RemediationTracker,
        reporting_period: str = "",
    ) -> KRIDashboard:
        """
        Build a complete KRI dashboard from live data.
        
        Returns a KRIDashboard populated with metrics computed from
        the risk register and remediation tracker.
        """
        if not reporting_period:
            reporting_period = datetime.utcnow().strftime("%Y-%m")

        metrics: List[KRIMetric] = []

        # ── Security Metrics ─────────────────────────────────────
        metrics.append(self._kri_critical_high_risk_count(register))
        metrics.append(self._kri_open_risk_count(register))
        metrics.append(self._kri_overdue_remediation_count(tracker))
        metrics.append(self._kri_sla_compliance_rate(tracker))

        # ── Compliance Metrics ───────────────────────────────────
        metrics.append(self._kri_average_control_effectiveness(register))
        metrics.append(self._kri_risk_acceptance_rate(tracker))

        # ── Operational Metrics ──────────────────────────────────
        metrics.append(self._kri_mean_time_to_remediate(tracker))
        metrics.append(self._kri_aging_items_over_90(tracker))

        # ── Vendor Metrics (if applicable) ───────────────────────
        metrics.append(self._kri_vendor_risk_count(register))

        return KRIDashboard(
            dashboard_name="Technology Risk KRI Dashboard",
            organization=self.organization or register.organization,
            reporting_period=reporting_period,
            metrics=metrics,
        )

    # ── Individual KRI Computations ───────────────────────────────────────

    def _kri_critical_high_risk_count(self, register: RiskRegister) -> KRIMetric:
        crit = len(register.get_by_rating(RiskRating.CRITICAL))
        high = len(register.get_by_rating(RiskRating.HIGH))
        return KRIMetric(
            metric_id="KRI-SEC-001",
            name="Critical & High Risks",
            description="Number of open risks rated Critical or High",
            category=MetricCategory.SECURITY,
            unit="count",
            current_value=crit + high,
            target_value=0,
            threshold=MetricThreshold(green_max=3, yellow_max=8),
            owner="CISO",
        )

    def _kri_open_risk_count(self, register: RiskRegister) -> KRIMetric:
        return KRIMetric(
            metric_id="KRI-SEC-002",
            name="Total Open Risks",
            description="Total number of open / active risks in the register",
            category=MetricCategory.SECURITY,
            unit="count",
            current_value=len(register.get_open_risks()),
            target_value=10,
            threshold=MetricThreshold(green_max=15, yellow_max=30),
            owner="CISO",
        )

    def _kri_overdue_remediation_count(self, tracker: RemediationTracker) -> KRIMetric:
        return KRIMetric(
            metric_id="KRI-SEC-003",
            name="Overdue Remediation Items",
            description="Number of remediation items past their SLA due date",
            category=MetricCategory.SECURITY,
            unit="count",
            current_value=len(tracker.get_overdue()),
            target_value=0,
            threshold=MetricThreshold(green_max=2, yellow_max=5),
            owner="Risk Manager",
        )

    def _kri_sla_compliance_rate(self, tracker: RemediationTracker) -> KRIMetric:
        return KRIMetric(
            metric_id="KRI-OPS-001",
            name="SLA Compliance Rate",
            description="Percentage of completed remediations that met their SLA",
            category=MetricCategory.OPERATIONAL,
            unit="%",
            current_value=tracker.sla_compliance_rate(),
            target_value=95.0,
            threshold=MetricThreshold(green_max=90, yellow_max=75, higher_is_better=True),
            owner="Risk Manager",
        )

    def _kri_average_control_effectiveness(self, register: RiskRegister) -> KRIMetric:
        effs = [r.average_control_effectiveness for r in register.risks if r.controls]
        avg = sum(effs) / len(effs) if effs else 0
        return KRIMetric(
            metric_id="KRI-COMP-001",
            name="Average Control Effectiveness",
            description="Mean control effectiveness across all assessed risks",
            category=MetricCategory.COMPLIANCE,
            unit="%",
            current_value=round(avg, 1),
            target_value=85.0,
            threshold=MetricThreshold(green_max=80, yellow_max=60, higher_is_better=True),
            owner="Compliance Officer",
        )

    def _kri_risk_acceptance_rate(self, tracker: RemediationTracker) -> KRIMetric:
        from src.models.remediation import RemediationStatus
        total_closed = [
            i for i in tracker.items
            if i.status in (RemediationStatus.CLOSED, RemediationStatus.VERIFIED, RemediationStatus.RISK_ACCEPTED)
        ]
        accepted = [i for i in total_closed if i.status == RemediationStatus.RISK_ACCEPTED]
        rate = (len(accepted) / len(total_closed) * 100) if total_closed else 0
        return KRIMetric(
            metric_id="KRI-COMP-002",
            name="Risk Acceptance Rate",
            description="Percentage of findings closed via risk acceptance",
            category=MetricCategory.COMPLIANCE,
            unit="%",
            current_value=round(rate, 1),
            target_value=5.0,
            threshold=MetricThreshold(green_max=10, yellow_max=20),
            owner="Risk Committee",
        )

    def _kri_mean_time_to_remediate(self, tracker: RemediationTracker) -> KRIMetric:
        from src.models.remediation import RemediationStatus
        completed = [
            i for i in tracker.items
            if i.status in (RemediationStatus.CLOSED, RemediationStatus.VERIFIED)
            and i.completed_date
        ]
        if completed:
            avg_days = sum(i.days_open for i in completed) / len(completed)
        else:
            avg_days = 0
        return KRIMetric(
            metric_id="KRI-OPS-002",
            name="Mean Time to Remediate (days)",
            description="Average number of days to close a remediation item",
            category=MetricCategory.OPERATIONAL,
            unit="days",
            current_value=round(avg_days, 1),
            target_value=45,
            threshold=MetricThreshold(green_max=45, yellow_max=75),
            owner="Risk Manager",
        )

    def _kri_aging_items_over_90(self, tracker: RemediationTracker) -> KRIMetric:
        aging = tracker.aging_distribution()
        over_90 = aging.get("91-180 days", 0) + aging.get("180+ days", 0)
        return KRIMetric(
            metric_id="KRI-OPS-003",
            name="Aged Items (>90 days)",
            description="Number of open remediation items older than 90 days",
            category=MetricCategory.OPERATIONAL,
            unit="count",
            current_value=over_90,
            target_value=0,
            threshold=MetricThreshold(green_max=3, yellow_max=8),
            owner="Risk Manager",
        )

    def _kri_vendor_risk_count(self, register: RiskRegister) -> KRIMetric:
        from src.models.risk_register import RiskCategory as RC
        vendor_risks = register.get_by_category(RC.THIRD_PARTY)
        high_vendor = [
            r for r in vendor_risks
            if r.residual_risk_rating in (RiskRating.CRITICAL, RiskRating.HIGH)
        ]
        return KRIMetric(
            metric_id="KRI-VND-001",
            name="High Vendor Risks",
            description="Critical/High risks in Third-Party category",
            category=MetricCategory.VENDOR,
            unit="count",
            current_value=len(high_vendor),
            target_value=0,
            threshold=MetricThreshold(green_max=1, yellow_max=3),
            owner="Vendor Risk Manager",
        )

    # ── Utilities ─────────────────────────────────────────────────────────

    @staticmethod
    def evaluate_metric_health(metric: KRIMetric) -> str:
        """Return a human-readable health statement."""
        status = metric.status
        trend = metric.trend
        msg = f"{metric.name}: {metric.current_value}{metric.unit} — "
        if status == MetricStatus.GREEN:
            msg += "Within tolerance."
        elif status == MetricStatus.YELLOW:
            msg += "Approaching threshold — monitor closely."
        elif status == MetricStatus.RED:
            msg += "THRESHOLD BREACHED — action required."
        else:
            msg += "No data available."

        if trend == TrendDirection.DETERIORATING:
            msg += " Trend: DETERIORATING ↘"
        elif trend == TrendDirection.IMPROVING:
            msg += " Trend: IMPROVING ↗"
        else:
            msg += f" Trend: {trend.value}"
        return msg
