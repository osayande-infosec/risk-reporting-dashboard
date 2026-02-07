"""
Remediation Item Data Model
============================
Tracks remediation actions, SLA compliance, escalation chains,
and aging analysis for technology risk findings.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional


class RemediationPriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RemediationStatus(str, Enum):
    OPEN = "open"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    CLOSED = "closed"
    RISK_ACCEPTED = "risk_accepted"
    DEFERRED = "deferred"
    OVERDUE = "overdue"


class RemediationSource(str, Enum):
    INTERNAL_AUDIT = "internal_audit"
    EXTERNAL_AUDIT = "external_audit"
    PENETRATION_TEST = "penetration_test"
    VULNERABILITY_SCAN = "vulnerability_scan"
    INCIDENT = "incident"
    REGULATORY_EXAM = "regulatory_exam"
    VENDOR_ASSESSMENT = "vendor_assessment"
    RISK_ASSESSMENT = "risk_assessment"
    SELF_IDENTIFIED = "self_identified"


# ─── SLA definitions by priority ─────────────────────────────────────────

DEFAULT_SLA_DAYS: Dict[RemediationPriority, int] = {
    RemediationPriority.CRITICAL: 15,
    RemediationPriority.HIGH: 30,
    RemediationPriority.MEDIUM: 90,
    RemediationPriority.LOW: 180,
}


@dataclass
class EscalationRecord:
    """Record of an escalation event."""
    level: int               # 1, 2, 3 …
    escalated_to: str
    escalated_date: str
    reason: str


@dataclass
class StatusUpdate:
    """Timestamped status change."""
    date: str
    old_status: str
    new_status: str
    updated_by: str
    comment: str = ""


@dataclass
class RemediationItem:
    """
    A single remediation/finding requiring action and tracking.
    """
    item_id: str
    title: str
    description: str
    priority: RemediationPriority
    status: RemediationStatus = RemediationStatus.OPEN
    source: RemediationSource = RemediationSource.RISK_ASSESSMENT

    # Risk linkage
    risk_id: Optional[str] = None
    domain: str = ""

    # Ownership
    assigned_to: str = ""
    business_unit: str = ""
    escalation_contact: str = ""

    # Dates
    identified_date: str = field(default_factory=lambda: datetime.utcnow().strftime("%Y-%m-%d"))
    due_date: Optional[str] = None
    completed_date: Optional[str] = None

    # Tracking
    sla_days: int = 0
    escalation_history: List[EscalationRecord] = field(default_factory=list)
    status_history: List[StatusUpdate] = field(default_factory=list)

    # Notes
    remediation_plan: str = ""
    root_cause: str = ""
    notes: str = ""

    def __post_init__(self):
        if not self.due_date and not self.sla_days:
            self.sla_days = DEFAULT_SLA_DAYS.get(self.priority, 90)
        if not self.due_date:
            base = datetime.strptime(self.identified_date, "%Y-%m-%d")
            self.due_date = (base + timedelta(days=self.sla_days)).strftime("%Y-%m-%d")

    # ── Computed properties ───────────────────────────────────────────

    @property
    def is_overdue(self) -> bool:
        if self.status in (
            RemediationStatus.CLOSED,
            RemediationStatus.VERIFIED,
            RemediationStatus.RISK_ACCEPTED,
        ):
            return False
        if self.due_date:
            return datetime.strptime(self.due_date, "%Y-%m-%d") < datetime.utcnow()
        return False

    @property
    def days_open(self) -> int:
        start = datetime.strptime(self.identified_date, "%Y-%m-%d")
        end = (
            datetime.strptime(self.completed_date, "%Y-%m-%d")
            if self.completed_date
            else datetime.utcnow()
        )
        return (end - start).days

    @property
    def days_until_due(self) -> int:
        if not self.due_date:
            return 0
        due = datetime.strptime(self.due_date, "%Y-%m-%d")
        return (due - datetime.utcnow()).days

    @property
    def sla_status(self) -> str:
        """Return SLA adherence status."""
        if self.status in (RemediationStatus.CLOSED, RemediationStatus.VERIFIED):
            if self.completed_date and self.due_date:
                if datetime.strptime(self.completed_date, "%Y-%m-%d") <= datetime.strptime(self.due_date, "%Y-%m-%d"):
                    return "MET"
                return "BREACHED"
            return "MET"
        if self.is_overdue:
            return "BREACHED"
        if self.days_until_due <= 7:
            return "AT_RISK"
        return "ON_TRACK"

    @property
    def aging_bucket(self) -> str:
        """Classify by age for aging analysis."""
        days = self.days_open
        if days <= 30:
            return "0-30 days"
        elif days <= 60:
            return "31-60 days"
        elif days <= 90:
            return "61-90 days"
        elif days <= 180:
            return "91-180 days"
        return "180+ days"

    def update_status(self, new_status: RemediationStatus, updated_by: str, comment: str = ""):
        old = self.status.value
        self.status = new_status
        self.status_history.append(StatusUpdate(
            date=datetime.utcnow().strftime("%Y-%m-%d"),
            old_status=old,
            new_status=new_status.value,
            updated_by=updated_by,
            comment=comment,
        ))
        if new_status in (RemediationStatus.CLOSED, RemediationStatus.VERIFIED):
            self.completed_date = datetime.utcnow().strftime("%Y-%m-%d")

    def escalate(self, escalated_to: str, reason: str):
        level = len(self.escalation_history) + 1
        self.escalation_history.append(EscalationRecord(
            level=level,
            escalated_to=escalated_to,
            escalated_date=datetime.utcnow().strftime("%Y-%m-%d"),
            reason=reason,
        ))

    def to_dict(self) -> Dict:
        return {
            "item_id": self.item_id,
            "title": self.title,
            "priority": self.priority.value,
            "status": self.status.value,
            "source": self.source.value,
            "risk_id": self.risk_id,
            "domain": self.domain,
            "assigned_to": self.assigned_to,
            "business_unit": self.business_unit,
            "identified_date": self.identified_date,
            "due_date": self.due_date,
            "completed_date": self.completed_date,
            "days_open": self.days_open,
            "days_until_due": self.days_until_due,
            "is_overdue": self.is_overdue,
            "sla_status": self.sla_status,
            "aging_bucket": self.aging_bucket,
            "escalation_count": len(self.escalation_history),
        }


@dataclass
class RemediationTracker:
    """
    Aggregate tracker for all remediation items.
    """
    items: List[RemediationItem] = field(default_factory=list)

    def add(self, item: RemediationItem):
        self.items.append(item)

    def get_overdue(self) -> List[RemediationItem]:
        return [i for i in self.items if i.is_overdue]

    def get_by_priority(self, priority: RemediationPriority) -> List[RemediationItem]:
        return [i for i in self.items if i.priority == priority]

    def get_by_status(self, status: RemediationStatus) -> List[RemediationItem]:
        return [i for i in self.items if i.status == status]

    def get_open_items(self) -> List[RemediationItem]:
        closed_states = {
            RemediationStatus.CLOSED,
            RemediationStatus.VERIFIED,
            RemediationStatus.RISK_ACCEPTED,
        }
        return [i for i in self.items if i.status not in closed_states]

    def sla_compliance_rate(self) -> float:
        """Percentage of completed items that met SLA."""
        completed = [
            i for i in self.items
            if i.status in (RemediationStatus.CLOSED, RemediationStatus.VERIFIED)
        ]
        if not completed:
            return 100.0
        met = sum(1 for i in completed if i.sla_status == "MET")
        return (met / len(completed)) * 100

    def aging_distribution(self) -> Dict[str, int]:
        dist: Dict[str, int] = {}
        for i in self.get_open_items():
            bucket = i.aging_bucket
            dist[bucket] = dist.get(bucket, 0) + 1
        return dist

    def priority_distribution(self) -> Dict[str, int]:
        dist: Dict[str, int] = {}
        for i in self.get_open_items():
            key = i.priority.value
            dist[key] = dist.get(key, 0) + 1
        return dist

    def summary(self) -> Dict:
        open_items = self.get_open_items()
        return {
            "total_items": len(self.items),
            "open_items": len(open_items),
            "overdue_items": len(self.get_overdue()),
            "sla_compliance_rate": round(self.sla_compliance_rate(), 1),
            "priority_distribution": self.priority_distribution(),
            "aging_distribution": self.aging_distribution(),
        }
