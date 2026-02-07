"""
Risk Register Data Model
========================
Central technology risk register tracking identified risks, their
assessment, ownership, and treatment decisions.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional


class RiskCategory(str, Enum):
    """Top-level risk category aligned to NIST CSF functions."""
    CYBERSECURITY = "cybersecurity"
    COMPLIANCE = "compliance"
    OPERATIONAL = "operational"
    STRATEGIC = "strategic"
    FINANCIAL = "financial"
    REPUTATIONAL = "reputational"
    THIRD_PARTY = "third_party"
    DATA_PRIVACY = "data_privacy"


class RiskDomain(str, Enum):
    """Specific technology risk domains."""
    ACCESS_MANAGEMENT = "access_management"
    DATA_PROTECTION = "data_protection"
    NETWORK_SECURITY = "network_security"
    ENDPOINT_SECURITY = "endpoint_security"
    APPLICATION_SECURITY = "application_security"
    CLOUD_SECURITY = "cloud_security"
    INCIDENT_RESPONSE = "incident_response"
    BUSINESS_CONTINUITY = "business_continuity"
    CHANGE_MANAGEMENT = "change_management"
    VULNERABILITY_MANAGEMENT = "vulnerability_management"
    VENDOR_MANAGEMENT = "vendor_management"
    REGULATORY_COMPLIANCE = "regulatory_compliance"
    IDENTITY_GOVERNANCE = "identity_governance"
    SECURITY_OPERATIONS = "security_operations"
    PHYSICAL_SECURITY = "physical_security"


class LikelihoodLevel(int, Enum):
    RARE = 1
    UNLIKELY = 2
    POSSIBLE = 3
    LIKELY = 4
    ALMOST_CERTAIN = 5


class ImpactLevel(int, Enum):
    NEGLIGIBLE = 1
    MINOR = 2
    MODERATE = 3
    MAJOR = 4
    CATASTROPHIC = 5


class RiskRating(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    VERY_LOW = "very_low"


class RiskStatus(str, Enum):
    IDENTIFIED = "identified"
    ASSESSED = "assessed"
    TREATMENT_PLANNED = "treatment_planned"
    TREATMENT_IN_PROGRESS = "treatment_in_progress"
    ACCEPTED = "accepted"
    MITIGATED = "mitigated"
    TRANSFERRED = "transferred"
    CLOSED = "closed"
    MONITORING = "monitoring"


class TreatmentStrategy(str, Enum):
    MITIGATE = "mitigate"
    ACCEPT = "accept"
    TRANSFER = "transfer"
    AVOID = "avoid"


# ─── 5×5 Risk Matrix ─────────────────────────────────────────────────────

RISK_MATRIX: Dict[tuple, RiskRating] = {
    (1, 1): RiskRating.VERY_LOW, (1, 2): RiskRating.VERY_LOW,
    (1, 3): RiskRating.LOW,      (1, 4): RiskRating.MEDIUM,    (1, 5): RiskRating.HIGH,
    (2, 1): RiskRating.VERY_LOW, (2, 2): RiskRating.LOW,
    (2, 3): RiskRating.MEDIUM,   (2, 4): RiskRating.MEDIUM,    (2, 5): RiskRating.HIGH,
    (3, 1): RiskRating.LOW,      (3, 2): RiskRating.MEDIUM,
    (3, 3): RiskRating.MEDIUM,   (3, 4): RiskRating.HIGH,      (3, 5): RiskRating.CRITICAL,
    (4, 1): RiskRating.LOW,      (4, 2): RiskRating.MEDIUM,
    (4, 3): RiskRating.HIGH,     (4, 4): RiskRating.HIGH,      (4, 5): RiskRating.CRITICAL,
    (5, 1): RiskRating.MEDIUM,   (5, 2): RiskRating.HIGH,
    (5, 3): RiskRating.HIGH,     (5, 4): RiskRating.CRITICAL,  (5, 5): RiskRating.CRITICAL,
}


def calculate_risk_rating(likelihood: int, impact: int) -> RiskRating:
    """Look up the qualitative risk rating from the 5×5 matrix."""
    return RISK_MATRIX.get((likelihood, impact), RiskRating.MEDIUM)


def risk_score(likelihood: int, impact: int) -> int:
    """Numeric risk score (1-25)."""
    return likelihood * impact


# ─── Data Models ──────────────────────────────────────────────────────────

@dataclass
class RiskControl:
    """A control that mitigates a risk."""
    control_id: str
    name: str
    description: str
    effectiveness: float = 0.0  # 0-100 %
    control_owner: str = ""
    last_tested: Optional[str] = None


@dataclass
class RiskEntry:
    """
    Single entry in the technology risk register.
    """
    risk_id: str
    title: str
    description: str
    category: RiskCategory
    domain: RiskDomain
    status: RiskStatus = RiskStatus.IDENTIFIED

    # Assessment
    inherent_likelihood: LikelihoodLevel = LikelihoodLevel.POSSIBLE
    inherent_impact: ImpactLevel = ImpactLevel.MODERATE
    residual_likelihood: LikelihoodLevel = LikelihoodLevel.POSSIBLE
    residual_impact: ImpactLevel = ImpactLevel.MODERATE

    # Treatment
    treatment_strategy: TreatmentStrategy = TreatmentStrategy.MITIGATE
    treatment_plan: str = ""
    treatment_due_date: Optional[str] = None

    # Ownership
    risk_owner: str = ""
    business_unit: str = ""

    # Controls
    controls: List[RiskControl] = field(default_factory=list)

    # Metadata
    identified_date: str = field(default_factory=lambda: datetime.utcnow().strftime("%Y-%m-%d"))
    last_review_date: Optional[str] = None
    next_review_date: Optional[str] = None
    notes: str = ""
    tags: List[str] = field(default_factory=list)

    # ── Computed properties ───────────────────────────────────────────

    @property
    def inherent_risk_score(self) -> int:
        return risk_score(self.inherent_likelihood.value, self.inherent_impact.value)

    @property
    def inherent_risk_rating(self) -> RiskRating:
        return calculate_risk_rating(self.inherent_likelihood.value, self.inherent_impact.value)

    @property
    def residual_risk_score(self) -> int:
        return risk_score(self.residual_likelihood.value, self.residual_impact.value)

    @property
    def residual_risk_rating(self) -> RiskRating:
        return calculate_risk_rating(self.residual_likelihood.value, self.residual_impact.value)

    @property
    def average_control_effectiveness(self) -> float:
        if not self.controls:
            return 0.0
        return sum(c.effectiveness for c in self.controls) / len(self.controls)

    def is_overdue(self) -> bool:
        if self.treatment_due_date:
            return datetime.strptime(self.treatment_due_date, "%Y-%m-%d") < datetime.utcnow()
        return False

    def to_dict(self) -> Dict:
        return {
            "risk_id": self.risk_id,
            "title": self.title,
            "category": self.category.value,
            "domain": self.domain.value,
            "status": self.status.value,
            "inherent_likelihood": self.inherent_likelihood.value,
            "inherent_impact": self.inherent_impact.value,
            "inherent_risk_score": self.inherent_risk_score,
            "inherent_risk_rating": self.inherent_risk_rating.value,
            "residual_likelihood": self.residual_likelihood.value,
            "residual_impact": self.residual_impact.value,
            "residual_risk_score": self.residual_risk_score,
            "residual_risk_rating": self.residual_risk_rating.value,
            "treatment_strategy": self.treatment_strategy.value,
            "risk_owner": self.risk_owner,
            "business_unit": self.business_unit,
            "control_effectiveness": self.average_control_effectiveness,
            "is_overdue": self.is_overdue(),
            "identified_date": self.identified_date,
            "tags": self.tags,
        }


@dataclass
class RiskRegister:
    """
    Complete technology risk register containing all identified risks.
    """
    organization: str
    risks: List[RiskEntry] = field(default_factory=list)
    last_updated: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def add_risk(self, entry: RiskEntry):
        self.risks.append(entry)
        self.last_updated = datetime.utcnow().isoformat()

    def get_by_rating(self, rating: RiskRating) -> List[RiskEntry]:
        return [r for r in self.risks if r.residual_risk_rating == rating]

    def get_by_category(self, category: RiskCategory) -> List[RiskEntry]:
        return [r for r in self.risks if r.category == category]

    def get_by_domain(self, domain: RiskDomain) -> List[RiskEntry]:
        return [r for r in self.risks if r.domain == domain]

    def get_overdue_risks(self) -> List[RiskEntry]:
        return [r for r in self.risks if r.is_overdue()]

    def get_open_risks(self) -> List[RiskEntry]:
        closed = {RiskStatus.CLOSED, RiskStatus.MITIGATED, RiskStatus.ACCEPTED}
        return [r for r in self.risks if r.status not in closed]

    def rating_distribution(self) -> Dict[str, int]:
        dist: Dict[str, int] = {}
        for r in self.risks:
            key = r.residual_risk_rating.value
            dist[key] = dist.get(key, 0) + 1
        return dist

    def domain_distribution(self) -> Dict[str, int]:
        dist: Dict[str, int] = {}
        for r in self.risks:
            key = r.domain.value
            dist[key] = dist.get(key, 0) + 1
        return dist

    def summary(self) -> Dict:
        open_risks = self.get_open_risks()
        return {
            "organization": self.organization,
            "total_risks": len(self.risks),
            "open_risks": len(open_risks),
            "overdue_risks": len(self.get_overdue_risks()),
            "critical": len(self.get_by_rating(RiskRating.CRITICAL)),
            "high": len(self.get_by_rating(RiskRating.HIGH)),
            "medium": len(self.get_by_rating(RiskRating.MEDIUM)),
            "low": len(self.get_by_rating(RiskRating.LOW)),
            "very_low": len(self.get_by_rating(RiskRating.VERY_LOW)),
            "rating_distribution": self.rating_distribution(),
            "domain_distribution": self.domain_distribution(),
            "last_updated": self.last_updated,
        }
