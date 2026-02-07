"""
Technology Risk Reporting Dashboard — Test Suite
=================================================
Unit tests covering models, engine computations, and report generation.
"""

import json
import os
import sys
import unittest
from datetime import datetime, timedelta

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models.risk_register import (
    RiskCategory,
    RiskDomain,
    RiskRating,
    RiskStatus,
    RiskEntry,
    RiskRegister,
    RiskControl,
    LikelihoodLevel,
    ImpactLevel,
    TreatmentStrategy,
    calculate_risk_rating,
    risk_score,
    RISK_MATRIX,
)
from src.models.kri_metrics import (
    KRIMetric,
    KRIDashboard,
    MetricCategory,
    MetricDataPoint,
    MetricStatus,
    MetricThreshold,
    TrendDirection,
)
from src.models.remediation import (
    RemediationItem,
    RemediationTracker,
    RemediationPriority,
    RemediationStatus,
    RemediationSource,
    DEFAULT_SLA_DAYS,
)
from src.engine.heatmap_generator import HeatmapGenerator, HeatmapCell, HeatmapGrid
from src.engine.metrics_engine import MetricsEngine
from src.engine.aggregator import RiskAggregator


# ═══════════════════════════════════════════════════════════════════════════
#  RISK REGISTER MODEL TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestRiskMatrix(unittest.TestCase):
    """Test the 5×5 risk matrix lookup."""

    def test_critical_rating_high_likelihood_high_impact(self):
        self.assertEqual(calculate_risk_rating(5, 5), RiskRating.CRITICAL)
        self.assertEqual(calculate_risk_rating(5, 4), RiskRating.CRITICAL)
        self.assertEqual(calculate_risk_rating(4, 5), RiskRating.CRITICAL)

    def test_high_rating(self):
        self.assertEqual(calculate_risk_rating(4, 4), RiskRating.HIGH)
        self.assertEqual(calculate_risk_rating(5, 2), RiskRating.HIGH)

    def test_medium_rating(self):
        self.assertEqual(calculate_risk_rating(3, 3), RiskRating.MEDIUM)

    def test_low_rating(self):
        self.assertEqual(calculate_risk_rating(2, 2), RiskRating.LOW)

    def test_very_low_rating(self):
        self.assertEqual(calculate_risk_rating(1, 1), RiskRating.VERY_LOW)
        self.assertEqual(calculate_risk_rating(1, 2), RiskRating.VERY_LOW)

    def test_risk_score_multiplication(self):
        self.assertEqual(risk_score(5, 5), 25)
        self.assertEqual(risk_score(3, 4), 12)
        self.assertEqual(risk_score(1, 1), 1)

    def test_matrix_coverage_all_25_cells(self):
        """Every cell in the 5×5 grid should be populated."""
        for l in range(1, 6):
            for i in range(1, 6):
                self.assertIn((l, i), RISK_MATRIX)


class TestRiskEntry(unittest.TestCase):
    """Test RiskEntry computed properties."""

    def setUp(self):
        self.entry = RiskEntry(
            risk_id="RSK-TEST-001",
            title="Test Risk",
            description="A test risk entry.",
            category=RiskCategory.CYBERSECURITY,
            domain=RiskDomain.ACCESS_MANAGEMENT,
            status=RiskStatus.TREATMENT_IN_PROGRESS,
            inherent_likelihood=LikelihoodLevel.LIKELY,
            inherent_impact=ImpactLevel.CATASTROPHIC,
            residual_likelihood=LikelihoodLevel.POSSIBLE,
            residual_impact=ImpactLevel.MAJOR,
            treatment_strategy=TreatmentStrategy.MITIGATE,
            risk_owner="Test Owner",
            business_unit="IT Security",
            controls=[
                RiskControl(control_id="CTL-1", name="MFA", description="Multi-factor auth", effectiveness=85.0),
                RiskControl(control_id="CTL-2", name="Access Reviews", description="Quarterly reviews", effectiveness=70.0),
            ],
        )

    def test_inherent_risk_score(self):
        # LIKELY(4) × CATASTROPHIC(5) = 20
        self.assertEqual(self.entry.inherent_risk_score, 20)

    def test_inherent_risk_rating(self):
        self.assertEqual(self.entry.inherent_risk_rating, RiskRating.CRITICAL)

    def test_residual_risk_score(self):
        # POSSIBLE(3) × MAJOR(4) = 12
        self.assertEqual(self.entry.residual_risk_score, 12)

    def test_residual_risk_rating(self):
        self.assertEqual(self.entry.residual_risk_rating, RiskRating.HIGH)

    def test_average_control_effectiveness(self):
        self.assertAlmostEqual(self.entry.average_control_effectiveness, 77.5)

    def test_no_controls_effectiveness_zero(self):
        entry = RiskEntry(
            risk_id="RSK-Z", title="No controls", description="",
            category=RiskCategory.OPERATIONAL, domain=RiskDomain.CHANGE_MANAGEMENT,
        )
        self.assertEqual(entry.average_control_effectiveness, 0.0)

    def test_is_overdue_true(self):
        past = (datetime.utcnow() - timedelta(days=10)).strftime("%Y-%m-%d")
        self.entry.treatment_due_date = past
        self.assertTrue(self.entry.is_overdue())

    def test_is_overdue_false(self):
        future = (datetime.utcnow() + timedelta(days=30)).strftime("%Y-%m-%d")
        self.entry.treatment_due_date = future
        self.assertFalse(self.entry.is_overdue())

    def test_to_dict_keys(self):
        d = self.entry.to_dict()
        expected_keys = {
            "risk_id", "title", "category", "domain", "status",
            "inherent_likelihood", "inherent_impact", "inherent_risk_score",
            "inherent_risk_rating", "residual_likelihood", "residual_impact",
            "residual_risk_score", "residual_risk_rating", "treatment_strategy",
            "risk_owner", "business_unit", "control_effectiveness",
            "is_overdue", "identified_date", "tags",
        }
        self.assertEqual(set(d.keys()), expected_keys)


class TestRiskRegister(unittest.TestCase):
    """Test RiskRegister aggregation."""

    def setUp(self):
        self.register = RiskRegister(organization="TestCo")
        self.register.add_risk(RiskEntry(
            risk_id="R1", title="R1", description="",
            category=RiskCategory.CYBERSECURITY,
            domain=RiskDomain.ACCESS_MANAGEMENT,
            residual_likelihood=LikelihoodLevel.LIKELY,
            residual_impact=ImpactLevel.CATASTROPHIC,
        ))
        self.register.add_risk(RiskEntry(
            risk_id="R2", title="R2", description="",
            category=RiskCategory.COMPLIANCE,
            domain=RiskDomain.REGULATORY_COMPLIANCE,
            status=RiskStatus.CLOSED,
            residual_likelihood=LikelihoodLevel.RARE,
            residual_impact=ImpactLevel.MINOR,
        ))
        self.register.add_risk(RiskEntry(
            risk_id="R3", title="R3", description="",
            category=RiskCategory.CYBERSECURITY,
            domain=RiskDomain.ENDPOINT_SECURITY,
            residual_likelihood=LikelihoodLevel.POSSIBLE,
            residual_impact=ImpactLevel.MAJOR,
        ))

    def test_total_risks(self):
        self.assertEqual(len(self.register.risks), 3)

    def test_get_by_rating(self):
        critical = self.register.get_by_rating(RiskRating.CRITICAL)
        self.assertEqual(len(critical), 1)
        self.assertEqual(critical[0].risk_id, "R1")

    def test_get_by_category(self):
        cyber = self.register.get_by_category(RiskCategory.CYBERSECURITY)
        self.assertEqual(len(cyber), 2)

    def test_get_open_risks_excludes_closed(self):
        open_risks = self.register.get_open_risks()
        self.assertEqual(len(open_risks), 2)
        self.assertNotIn("R2", [r.risk_id for r in open_risks])

    def test_rating_distribution(self):
        dist = self.register.rating_distribution()
        self.assertIn("critical", dist)

    def test_summary_keys(self):
        s = self.register.summary()
        self.assertIn("total_risks", s)
        self.assertIn("open_risks", s)
        self.assertIn("rating_distribution", s)


# ═══════════════════════════════════════════════════════════════════════════
#  KRI METRICS MODEL TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestKRIMetric(unittest.TestCase):
    """Test KRI metric status and trend computation."""

    def _make_metric(self, current, green_max=5, yellow_max=10, higher_is_better=False, data_points=None):
        return KRIMetric(
            metric_id="KRI-T-001",
            name="Test Metric",
            description="Test",
            category=MetricCategory.SECURITY,
            current_value=current,
            target_value=green_max,
            threshold=MetricThreshold(
                green_max=green_max,
                yellow_max=yellow_max,
                higher_is_better=higher_is_better,
            ),
            data_points=data_points or [],
        )

    def test_status_green_lower_is_better(self):
        m = self._make_metric(current=3)
        self.assertEqual(m.status, MetricStatus.GREEN)

    def test_status_yellow_lower_is_better(self):
        m = self._make_metric(current=8)
        self.assertEqual(m.status, MetricStatus.YELLOW)

    def test_status_red_lower_is_better(self):
        m = self._make_metric(current=15)
        self.assertEqual(m.status, MetricStatus.RED)

    def test_status_green_higher_is_better(self):
        m = self._make_metric(current=95, green_max=90, yellow_max=80, higher_is_better=True)
        self.assertEqual(m.status, MetricStatus.GREEN)

    def test_status_red_higher_is_better(self):
        m = self._make_metric(current=70, green_max=90, yellow_max=80, higher_is_better=True)
        self.assertEqual(m.status, MetricStatus.RED)

    def test_no_threshold_grey(self):
        m = KRIMetric(
            metric_id="KRI-X", name="X", description="",
            category=MetricCategory.OPERATIONAL,
            current_value=50, target_value=10,
        )
        self.assertEqual(m.status, MetricStatus.GREY)

    def test_trend_improving_lower_is_better(self):
        pts = [MetricDataPoint(period=f"2024-{i:02d}", value=v) for i, v in [(1, 10), (2, 8), (3, 5)]]
        m = self._make_metric(current=5, data_points=pts)
        self.assertEqual(m.trend, TrendDirection.IMPROVING)

    def test_trend_deteriorating_lower_is_better(self):
        pts = [MetricDataPoint(period=f"2024-{i:02d}", value=v) for i, v in [(1, 5), (2, 8), (3, 12)]]
        m = self._make_metric(current=12, data_points=pts)
        self.assertEqual(m.trend, TrendDirection.DETERIORATING)

    def test_trend_insufficient_data(self):
        pts = [MetricDataPoint(period="2024-01", value=5)]
        m = self._make_metric(current=5, data_points=pts)
        self.assertEqual(m.trend, TrendDirection.INSUFFICIENT_DATA)


class TestKRIDashboard(unittest.TestCase):
    """Test KRI dashboard aggregation."""

    def setUp(self):
        self.dashboard = KRIDashboard(
            dashboard_name="Test", organization="TestCo", reporting_period="2024-12",
        )
        # Add 5 metrics: 1 red, 1 yellow, 3 green
        for i, (val, g, y) in enumerate([
            (15, 5, 10),   # RED
            (8, 5, 10),    # YELLOW
            (3, 5, 10),    # GREEN
            (2, 5, 10),    # GREEN
            (1, 5, 10),    # GREEN
        ]):
            self.dashboard.metrics.append(KRIMetric(
                metric_id=f"KRI-{i}", name=f"M{i}", description="",
                category=MetricCategory.SECURITY,
                current_value=val, target_value=g,
                threshold=MetricThreshold(green_max=g, yellow_max=y),
            ))

    def test_overall_health_green(self):
        # 1/5 red = 20%, 2/5 red+yellow = 40% → YELLOW
        self.assertEqual(self.dashboard.overall_health(), MetricStatus.YELLOW)

    def test_breached_metrics(self):
        self.assertEqual(len(self.dashboard.get_breached_metrics()), 1)

    def test_at_risk_metrics(self):
        self.assertEqual(len(self.dashboard.get_at_risk_metrics()), 2)

    def test_status_distribution(self):
        dist = self.dashboard.status_distribution()
        self.assertEqual(dist.get("green", 0), 3)
        self.assertEqual(dist.get("red", 0), 1)


# ═══════════════════════════════════════════════════════════════════════════
#  REMEDIATION MODEL TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestRemediationItem(unittest.TestCase):
    """Test remediation item lifecycle."""

    def setUp(self):
        past_date = (datetime.utcnow() - timedelta(days=60)).strftime("%Y-%m-%d")
        self.item = RemediationItem(
            item_id="REM-001",
            title="Implement MFA",
            description="Deploy MFA for all admin accounts.",
            priority=RemediationPriority.HIGH,
            source=RemediationSource.PENETRATION_TEST,
            risk_id="RSK-001",
            assigned_to="Michael Torres",
            identified_date=past_date,
        )

    def test_sla_auto_set(self):
        """Due date should be auto-calculated from SLA."""
        self.assertIsNotNone(self.item.due_date)
        self.assertEqual(self.item.sla_days, DEFAULT_SLA_DAYS[RemediationPriority.HIGH])

    def test_days_open_positive(self):
        self.assertGreater(self.item.days_open, 0)

    def test_is_overdue_when_past_due(self):
        # HIGH SLA = 30 days, identified 60 days ago → overdue
        self.assertTrue(self.item.is_overdue)

    def test_update_status(self):
        self.item.update_status(RemediationStatus.IN_PROGRESS, "agent", "Starting work")
        self.assertEqual(self.item.status, RemediationStatus.IN_PROGRESS)
        self.assertEqual(len(self.item.status_history), 1)

    def test_close_sets_completed_date(self):
        self.item.update_status(RemediationStatus.CLOSED, "agent")
        self.assertIsNotNone(self.item.completed_date)

    def test_escalation(self):
        self.item.escalate("CISO", "Overdue by 30 days")
        self.assertEqual(len(self.item.escalation_history), 1)
        self.assertEqual(self.item.escalation_history[0].level, 1)

    def test_aging_bucket(self):
        # 60 days open → "31-60 days"
        self.assertEqual(self.item.aging_bucket, "31-60 days")

    def test_to_dict_keys(self):
        d = self.item.to_dict()
        self.assertIn("item_id", d)
        self.assertIn("sla_status", d)
        self.assertIn("aging_bucket", d)


class TestRemediationTracker(unittest.TestCase):
    """Test remediation tracker aggregation."""

    def setUp(self):
        self.tracker = RemediationTracker()
        base_date = (datetime.utcnow() - timedelta(days=40)).strftime("%Y-%m-%d")

        # Item 1: Open, HIGH, overdue
        self.tracker.add(RemediationItem(
            item_id="R1", title="Fix1", description="",
            priority=RemediationPriority.HIGH,
            identified_date=base_date,
        ))

        # Item 2: Closed on time
        closed_item = RemediationItem(
            item_id="R2", title="Fix2", description="",
            priority=RemediationPriority.MEDIUM,
            identified_date=base_date,
        )
        closed_item.update_status(RemediationStatus.CLOSED, "agent")
        self.tracker.add(closed_item)

        # Item 3: Open, LOW, not overdue
        self.tracker.add(RemediationItem(
            item_id="R3", title="Fix3", description="",
            priority=RemediationPriority.LOW,
            identified_date=datetime.utcnow().strftime("%Y-%m-%d"),
        ))

    def test_total_items(self):
        self.assertEqual(len(self.tracker.items), 3)

    def test_open_items_excludes_closed(self):
        self.assertEqual(len(self.tracker.get_open_items()), 2)

    def test_overdue_detection(self):
        overdue = self.tracker.get_overdue()
        self.assertGreater(len(overdue), 0)

    def test_priority_distribution(self):
        dist = self.tracker.priority_distribution()
        self.assertIn("high", dist)

    def test_sla_compliance_rate(self):
        rate = self.tracker.sla_compliance_rate()
        self.assertIsInstance(rate, float)
        self.assertGreaterEqual(rate, 0)
        self.assertLessEqual(rate, 100)


# ═══════════════════════════════════════════════════════════════════════════
#  ENGINE TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestHeatmapGenerator(unittest.TestCase):
    """Test heatmap grid generation."""

    def setUp(self):
        self.register = RiskRegister(organization="TestCo")
        self.register.add_risk(RiskEntry(
            risk_id="R1", title="High Risk", description="",
            category=RiskCategory.CYBERSECURITY,
            domain=RiskDomain.ACCESS_MANAGEMENT,
            residual_likelihood=LikelihoodLevel.LIKELY,
            residual_impact=ImpactLevel.CATASTROPHIC,
        ))
        self.register.add_risk(RiskEntry(
            risk_id="R2", title="Low Risk", description="",
            category=RiskCategory.OPERATIONAL,
            domain=RiskDomain.CHANGE_MANAGEMENT,
            residual_likelihood=LikelihoodLevel.RARE,
            residual_impact=ImpactLevel.NEGLIGIBLE,
        ))
        self.gen = HeatmapGenerator()

    def test_overall_heatmap_has_cells(self):
        grid = self.gen.generate_overall_heatmap(self.register, use_residual=True)
        self.assertIsInstance(grid, HeatmapGrid)
        self.assertEqual(len(grid.cells), 25)  # 5×5 grid

    def test_heatmap_populates_correct_cells(self):
        grid = self.gen.generate_overall_heatmap(self.register, use_residual=True)
        cell_4_5 = grid.cells[(4, 5)]  # LIKELY × CATASTROPHIC
        self.assertEqual(cell_4_5.count, 1)
        self.assertEqual(cell_4_5.risks[0]["risk_id"], "R1")

    def test_risk_zone_summary(self):
        grid = self.gen.generate_overall_heatmap(self.register, use_residual=True)
        summary = self.gen.get_risk_zone_summary(grid)
        self.assertIn("critical", summary)
        self.assertEqual(summary["critical"], 1)


class TestMetricsEngine(unittest.TestCase):
    """Test KRI dashboard generation from live data."""

    def setUp(self):
        self.register = RiskRegister(organization="TestCo")
        for i in range(5):
            self.register.add_risk(RiskEntry(
                risk_id=f"R{i}", title=f"Risk {i}", description="",
                category=RiskCategory.CYBERSECURITY,
                domain=RiskDomain.ACCESS_MANAGEMENT,
                residual_likelihood=LikelihoodLevel.LIKELY,
                residual_impact=ImpactLevel.MAJOR,
            ))
        self.tracker = RemediationTracker()
        self.engine = MetricsEngine(organization="TestCo")

    def test_build_standard_dashboard(self):
        dashboard = self.engine.build_standard_kri_dashboard(
            self.register, self.tracker, reporting_period="2024-12",
        )
        self.assertIsInstance(dashboard, KRIDashboard)
        self.assertGreater(len(dashboard.metrics), 0)

    def test_dashboard_has_organization(self):
        dashboard = self.engine.build_standard_kri_dashboard(
            self.register, self.tracker,
        )
        self.assertEqual(dashboard.organization, "TestCo")


class TestRiskAggregator(unittest.TestCase):
    """Test risk aggregation across dimensions."""

    def setUp(self):
        self.register = RiskRegister(organization="TestCo")
        self.register.add_risk(RiskEntry(
            risk_id="R1", title="AM Risk", description="",
            category=RiskCategory.CYBERSECURITY,
            domain=RiskDomain.ACCESS_MANAGEMENT,
            residual_likelihood=LikelihoodLevel.LIKELY,
            residual_impact=ImpactLevel.CATASTROPHIC,
            business_unit="IT Security",
        ))
        self.register.add_risk(RiskEntry(
            risk_id="R2", title="CM Risk", description="",
            category=RiskCategory.OPERATIONAL,
            domain=RiskDomain.CHANGE_MANAGEMENT,
            residual_likelihood=LikelihoodLevel.POSSIBLE,
            residual_impact=ImpactLevel.MODERATE,
            business_unit="IT Operations",
        ))
        self.tracker = RemediationTracker()
        self.aggregator = RiskAggregator(self.register, self.tracker)

    def test_domain_risk_summary(self):
        summary = self.aggregator.domain_risk_summary()
        self.assertIsInstance(summary, list)
        self.assertGreater(len(summary), 0)

    def test_category_risk_summary(self):
        summary = self.aggregator.category_risk_summary()
        categories = [s["category"] for s in summary]
        self.assertIn("cybersecurity", categories)

    def test_top_risks(self):
        top = self.aggregator.top_risks(n=5)
        self.assertEqual(top[0]["risk_id"], "R1")  # highest score first

    def test_portfolio_risk_score(self):
        score = self.aggregator.portfolio_risk_score()
        self.assertIsInstance(score, float)
        self.assertGreater(score, 0)

    def test_executive_snapshot(self):
        snap = self.aggregator.executive_snapshot()
        self.assertIn("portfolio_risk_score", snap)
        self.assertIn("top_risks", snap)
        self.assertIn("rating_distribution", snap)


# ═════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    unittest.main()
