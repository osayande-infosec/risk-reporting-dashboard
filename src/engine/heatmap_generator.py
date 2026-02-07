"""
Risk Heatmap Generator
======================
Computes 5×5 risk heatmaps from the risk register data,
supporting both inherent and residual risk views, as well
as per-domain and per-category slices.
"""

from typing import Dict, List, Optional, Tuple

from src.models.risk_register import (
    RiskEntry,
    RiskRegister,
    RiskRating,
    RiskCategory,
    RiskDomain,
    RISK_MATRIX,
)


# ─── Heatmap Cell Structure ──────────────────────────────────────────────

LIKELIHOOD_LABELS = ["Rare", "Unlikely", "Possible", "Likely", "Almost Certain"]
IMPACT_LABELS = ["Negligible", "Minor", "Moderate", "Major", "Catastrophic"]

RATING_COLORS = {
    RiskRating.CRITICAL: "#c62828",   # Deep red
    RiskRating.HIGH: "#e65100",       # Orange
    RiskRating.MEDIUM: "#f9a825",     # Yellow-orange
    RiskRating.LOW: "#2e7d32",        # Green
    RiskRating.VERY_LOW: "#1565c0",   # Blue
}


class HeatmapCell:
    """A single cell in the 5×5 heatmap."""

    def __init__(self, likelihood: int, impact: int):
        self.likelihood = likelihood
        self.impact = impact
        self.rating = RISK_MATRIX.get((likelihood, impact), RiskRating.MEDIUM)
        self.color = RATING_COLORS.get(self.rating, "#999999")
        self.risks: List[Dict] = []   # [{risk_id, title}, …]

    @property
    def count(self) -> int:
        return len(self.risks)

    def add_risk(self, risk_id: str, title: str):
        self.risks.append({"risk_id": risk_id, "title": title})

    def to_dict(self) -> Dict:
        return {
            "likelihood": self.likelihood,
            "impact": self.impact,
            "rating": self.rating.value,
            "color": self.color,
            "count": self.count,
            "risks": self.risks,
        }


# ─── Heatmap Grid ────────────────────────────────────────────────────────

class HeatmapGrid:
    """5×5 risk heatmap grid."""

    def __init__(self, title: str = "Risk Heatmap"):
        self.title = title
        self.cells: Dict[Tuple[int, int], HeatmapCell] = {}
        for l in range(1, 6):
            for i in range(1, 6):
                self.cells[(l, i)] = HeatmapCell(l, i)

    def place_risk(self, risk: RiskEntry, use_residual: bool = True):
        """Place a risk entry onto the heatmap."""
        if use_residual:
            key = (risk.residual_likelihood.value, risk.residual_impact.value)
        else:
            key = (risk.inherent_likelihood.value, risk.inherent_impact.value)

        cell = self.cells.get(key)
        if cell:
            cell.add_risk(risk.risk_id, risk.title)

    def total_risks(self) -> int:
        return sum(c.count for c in self.cells.values())

    def to_dict(self) -> Dict:
        grid = []
        for l in range(5, 0, -1):       # Top-down (likelihood 5 at top)
            row = []
            for i in range(1, 6):
                row.append(self.cells[(l, i)].to_dict())
            grid.append(row)
        return {
            "title": self.title,
            "likelihood_labels": LIKELIHOOD_LABELS,
            "impact_labels": IMPACT_LABELS,
            "grid": grid,
            "total_risks": self.total_risks(),
        }


# ─── Heatmap Generator ───────────────────────────────────────────────────

class HeatmapGenerator:
    """
    Generates risk heatmaps from a risk register.
    """

    def generate_overall_heatmap(
        self,
        register: RiskRegister,
        use_residual: bool = True,
    ) -> HeatmapGrid:
        """Build a full heatmap from all risks in the register."""
        label = "Residual Risk Heatmap" if use_residual else "Inherent Risk Heatmap"
        grid = HeatmapGrid(title=label)
        for risk in register.risks:
            grid.place_risk(risk, use_residual=use_residual)
        return grid

    def generate_domain_heatmap(
        self,
        register: RiskRegister,
        domain: RiskDomain,
        use_residual: bool = True,
    ) -> HeatmapGrid:
        """Build a heatmap filtered to a single domain."""
        grid = HeatmapGrid(title=f"{domain.value.replace('_', ' ').title()} — Risk Heatmap")
        for risk in register.get_by_domain(domain):
            grid.place_risk(risk, use_residual=use_residual)
        return grid

    def generate_category_heatmap(
        self,
        register: RiskRegister,
        category: RiskCategory,
        use_residual: bool = True,
    ) -> HeatmapGrid:
        """Build a heatmap filtered to a risk category."""
        grid = HeatmapGrid(title=f"{category.value.title()} Risk Heatmap")
        for risk in register.get_by_category(category):
            grid.place_risk(risk, use_residual=use_residual)
        return grid

    def generate_comparison(
        self, register: RiskRegister
    ) -> Dict[str, HeatmapGrid]:
        """Return both inherent and residual heatmaps for side-by-side comparison."""
        return {
            "inherent": self.generate_overall_heatmap(register, use_residual=False),
            "residual": self.generate_overall_heatmap(register, use_residual=True),
        }

    def get_risk_zone_summary(self, grid: HeatmapGrid) -> Dict[str, int]:
        """Count risks per rating zone."""
        zones: Dict[str, int] = {}
        for cell in grid.cells.values():
            key = cell.rating.value
            zones[key] = zones.get(key, 0) + cell.count
        return zones
