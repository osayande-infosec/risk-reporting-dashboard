"""
Risk Aggregator
===============
Aggregates risk data across domains, categories, and business units
to produce portfolio-level risk views for executive reporting.
"""

from typing import Dict, List, Tuple

from src.models.risk_register import (
    RiskCategory,
    RiskDomain,
    RiskEntry,
    RiskRating,
    RiskRegister,
)
from src.models.remediation import (
    RemediationItem,
    RemediationPriority,
    RemediationTracker,
)


class RiskAggregator:
    """
    Aggregates and cross-references risk register data for
    multi-dimensional executive reporting.
    """

    def __init__(self, register: RiskRegister, tracker: RemediationTracker):
        self.register = register
        self.tracker = tracker

    # ── Domain Aggregation ────────────────────────────────────────────────

    def domain_risk_summary(self) -> List[Dict]:
        """
        Produce a per-domain risk summary table.
        
        Returns:
            List of dicts, one per domain, sorted by residual risk score desc.
        """
        domain_data: Dict[str, Dict] = {}
        for risk in self.register.risks:
            key = risk.domain.value
            if key not in domain_data:
                domain_data[key] = {
                    "domain": key,
                    "total_risks": 0,
                    "critical": 0,
                    "high": 0,
                    "medium": 0,
                    "low": 0,
                    "avg_residual_score": 0.0,
                    "max_residual_score": 0,
                    "open_remediations": 0,
                    "overdue_remediations": 0,
                }
            d = domain_data[key]
            d["total_risks"] += 1
            rating = risk.residual_risk_rating.value
            if rating in d:
                d[rating] += 1
            d["avg_residual_score"] += risk.residual_risk_score
            d["max_residual_score"] = max(d["max_residual_score"], risk.residual_risk_score)

        # Compute averages
        for d in domain_data.values():
            if d["total_risks"]:
                d["avg_residual_score"] = round(
                    d["avg_residual_score"] / d["total_risks"], 1
                )

        # Fold in remediation data
        for item in self.tracker.get_open_items():
            if item.domain in domain_data:
                domain_data[item.domain]["open_remediations"] += 1
                if item.is_overdue:
                    domain_data[item.domain]["overdue_remediations"] += 1

        return sorted(
            domain_data.values(),
            key=lambda x: x["avg_residual_score"],
            reverse=True,
        )

    # ── Category Aggregation ──────────────────────────────────────────────

    def category_risk_summary(self) -> List[Dict]:
        """Aggregate risks by category (cyber, compliance, operational …)."""
        cat_data: Dict[str, Dict] = {}
        for risk in self.register.risks:
            key = risk.category.value
            if key not in cat_data:
                cat_data[key] = {
                    "category": key,
                    "total_risks": 0,
                    "critical_high": 0,
                    "avg_inherent": 0.0,
                    "avg_residual": 0.0,
                }
            c = cat_data[key]
            c["total_risks"] += 1
            if risk.residual_risk_rating in (RiskRating.CRITICAL, RiskRating.HIGH):
                c["critical_high"] += 1
            c["avg_inherent"] += risk.inherent_risk_score
            c["avg_residual"] += risk.residual_risk_score

        for c in cat_data.values():
            n = c["total_risks"] or 1
            c["avg_inherent"] = round(c["avg_inherent"] / n, 1)
            c["avg_residual"] = round(c["avg_residual"] / n, 1)

        return sorted(cat_data.values(), key=lambda x: x["critical_high"], reverse=True)

    # ── Business Unit Aggregation ─────────────────────────────────────────

    def business_unit_summary(self) -> List[Dict]:
        """Aggregate risks by business unit / owner."""
        bu_data: Dict[str, Dict] = {}
        for risk in self.register.risks:
            bu = risk.business_unit or "Unassigned"
            if bu not in bu_data:
                bu_data[bu] = {
                    "business_unit": bu,
                    "total_risks": 0,
                    "critical_high": 0,
                    "open_remediations": 0,
                    "overdue": 0,
                }
            bu_data[bu]["total_risks"] += 1
            if risk.residual_risk_rating in (RiskRating.CRITICAL, RiskRating.HIGH):
                bu_data[bu]["critical_high"] += 1

        for item in self.tracker.get_open_items():
            bu = item.business_unit or "Unassigned"
            if bu in bu_data:
                bu_data[bu]["open_remediations"] += 1
                if item.is_overdue:
                    bu_data[bu]["overdue"] += 1

        return sorted(bu_data.values(), key=lambda x: x["critical_high"], reverse=True)

    # ── Top Risks ─────────────────────────────────────────────────────────

    def top_risks(self, n: int = 10) -> List[Dict]:
        """Return the top N risks by residual risk score."""
        sorted_risks = sorted(
            self.register.risks,
            key=lambda r: r.residual_risk_score,
            reverse=True,
        )
        return [r.to_dict() for r in sorted_risks[:n]]

    # ── Risk Appetite Alignment ───────────────────────────────────────────

    def risk_appetite_analysis(
        self, appetite: Dict[str, int]
    ) -> Dict[str, Dict]:
        """
        Compare current risk levels against risk appetite limits.
        
        Args:
            appetite: Dict mapping RiskRating.value → max acceptable count.
                      E.g. {"critical": 0, "high": 5, "medium": 15}
        """
        dist = self.register.rating_distribution()
        result: Dict[str, Dict] = {}
        for rating_name, limit in appetite.items():
            actual = dist.get(rating_name, 0)
            result[rating_name] = {
                "limit": limit,
                "actual": actual,
                "within_appetite": actual <= limit,
                "excess": max(0, actual - limit),
            }
        return result

    # ── Portfolio Risk Score ──────────────────────────────────────────────

    def portfolio_risk_score(self) -> float:
        """
        Calculate a single portfolio-level risk score (0-100).
        
        Weighted average of residual risk scores normalized to 0-100.
        """
        if not self.register.risks:
            return 0.0

        # Normalize: max possible score is 25 (5×5)
        scores = [r.residual_risk_score / 25 * 100 for r in self.register.risks]
        return round(sum(scores) / len(scores), 1)

    def executive_snapshot(self) -> Dict:
        """One-call executive snapshot of the entire risk portfolio."""
        return {
            "portfolio_risk_score": self.portfolio_risk_score(),
            "total_risks": len(self.register.risks),
            "open_risks": len(self.register.get_open_risks()),
            "overdue_risks": len(self.register.get_overdue_risks()),
            "rating_distribution": self.register.rating_distribution(),
            "open_remediations": len(self.tracker.get_open_items()),
            "overdue_remediations": len(self.tracker.get_overdue()),
            "sla_compliance": round(self.tracker.sla_compliance_rate(), 1),
            "top_domains": self.domain_risk_summary()[:5],
            "top_risks": self.top_risks(5),
        }
