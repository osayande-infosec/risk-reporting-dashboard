"""
Key Risk Indicator (KRI) & KPI Metrics Data Model
==================================================
Tracks organizational risk metrics, thresholds, and trend data
for governance committee dashboards.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional


class MetricCategory(str, Enum):
    SECURITY = "security"
    COMPLIANCE = "compliance"
    OPERATIONAL = "operational"
    FINANCIAL = "financial"
    VENDOR = "vendor"
    PRIVACY = "privacy"


class MetricStatus(str, Enum):
    GREEN = "green"       # Within target
    YELLOW = "yellow"     # Approaching threshold
    RED = "red"           # Breached threshold
    GREY = "grey"         # No data / not measured


class TrendDirection(str, Enum):
    IMPROVING = "improving"
    STABLE = "stable"
    DETERIORATING = "deteriorating"
    INSUFFICIENT_DATA = "insufficient_data"


@dataclass
class MetricThreshold:
    """Threshold definitions for a KRI."""
    green_max: float      # ≤ green_max → GREEN
    yellow_max: float     # ≤ yellow_max → YELLOW
    # > yellow_max → RED
    higher_is_better: bool = False  # If True, reverse the logic


@dataclass
class MetricDataPoint:
    """A single monthly data point for a metric."""
    period: str           # e.g. "2024-01", "2024-Q1"
    value: float
    notes: str = ""


@dataclass
class KRIMetric:
    """
    Key Risk Indicator metric with historical data and thresholds.
    """
    metric_id: str
    name: str
    description: str
    category: MetricCategory
    unit: str = "%"
    owner: str = ""

    # Current
    current_value: float = 0.0
    target_value: float = 0.0
    threshold: Optional[MetricThreshold] = None

    # Historical
    data_points: List[MetricDataPoint] = field(default_factory=list)

    # Metadata
    source_system: str = ""
    collection_frequency: str = "monthly"
    last_updated: str = field(default_factory=lambda: datetime.utcnow().strftime("%Y-%m-%d"))

    @property
    def status(self) -> MetricStatus:
        """Evaluate current status against thresholds."""
        if self.threshold is None:
            return MetricStatus.GREY

        t = self.threshold
        val = self.current_value

        if t.higher_is_better:
            if val >= t.green_max:
                return MetricStatus.GREEN
            elif val >= t.yellow_max:
                return MetricStatus.YELLOW
            else:
                return MetricStatus.RED
        else:
            if val <= t.green_max:
                return MetricStatus.GREEN
            elif val <= t.yellow_max:
                return MetricStatus.YELLOW
            else:
                return MetricStatus.RED

    @property
    def trend(self) -> TrendDirection:
        """Determine trend from last 3 data points."""
        if len(self.data_points) < 3:
            return TrendDirection.INSUFFICIENT_DATA

        recent = [dp.value for dp in self.data_points[-3:]]
        delta = recent[-1] - recent[0]

        improving_threshold = abs(recent[0]) * 0.05 if recent[0] != 0 else 1

        if self.threshold and self.threshold.higher_is_better:
            if delta > improving_threshold:
                return TrendDirection.IMPROVING
            elif delta < -improving_threshold:
                return TrendDirection.DETERIORATING
        else:
            if delta < -improving_threshold:
                return TrendDirection.IMPROVING
            elif delta > improving_threshold:
                return TrendDirection.DETERIORATING

        return TrendDirection.STABLE

    def to_dict(self) -> Dict:
        return {
            "metric_id": self.metric_id,
            "name": self.name,
            "category": self.category.value,
            "current_value": self.current_value,
            "target_value": self.target_value,
            "unit": self.unit,
            "status": self.status.value,
            "trend": self.trend.value,
            "owner": self.owner,
            "last_updated": self.last_updated,
        }


@dataclass
class KRIDashboard:
    """
    Collection of KRI metrics forming an executive dashboard.
    """
    dashboard_name: str
    organization: str
    reporting_period: str
    metrics: List[KRIMetric] = field(default_factory=list)

    def get_by_category(self, category: MetricCategory) -> List[KRIMetric]:
        return [m for m in self.metrics if m.category == category]

    def get_breached_metrics(self) -> List[KRIMetric]:
        return [m for m in self.metrics if m.status == MetricStatus.RED]

    def get_at_risk_metrics(self) -> List[KRIMetric]:
        return [m for m in self.metrics if m.status in (MetricStatus.RED, MetricStatus.YELLOW)]

    def overall_health(self) -> MetricStatus:
        """Compute dashboard-level health status."""
        if not self.metrics:
            return MetricStatus.GREY

        reds = sum(1 for m in self.metrics if m.status == MetricStatus.RED)
        yellows = sum(1 for m in self.metrics if m.status == MetricStatus.YELLOW)
        total = len(self.metrics)

        if reds / total > 0.2:
            return MetricStatus.RED
        elif (reds + yellows) / total > 0.3:
            return MetricStatus.YELLOW
        return MetricStatus.GREEN

    def status_distribution(self) -> Dict[str, int]:
        dist: Dict[str, int] = {}
        for m in self.metrics:
            key = m.status.value
            dist[key] = dist.get(key, 0) + 1
        return dist

    def summary(self) -> Dict:
        return {
            "dashboard_name": self.dashboard_name,
            "organization": self.organization,
            "reporting_period": self.reporting_period,
            "total_metrics": len(self.metrics),
            "overall_health": self.overall_health().value,
            "status_distribution": self.status_distribution(),
            "breached_count": len(self.get_breached_metrics()),
            "at_risk_count": len(self.get_at_risk_metrics()),
        }
