"""Plain data records used by the workspace."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True)
class Employee:
    id: str
    name: str
    department: str
    title: str
    manager_id: str | None
    status: str  # "Active" | "On leave" | "Onboarding"
    location: str
    joined: date
    basic_paise: int
    allowances_paise: tuple[int, ...]

    @property
    def initials(self) -> str:
        return "".join(part[0] for part in self.name.split()[:2]).upper()


@dataclass
class LeaveRequest:
    id: str
    employee_id: str
    leave_type: str
    starts_on: date
    ends_on: date
    reason: str
    status: str = "pending"  # pending | approved | rejected
    decided_by: str | None = None
    decided_at: datetime | None = None
    decision_note: str = ""

    @property
    def days(self) -> int:
        """Calendar days, inclusive (the demo has no holiday calendar)."""
        return (self.ends_on - self.starts_on).days + 1


@dataclass
class AttendanceException:
    id: str
    employee_id: str
    day: date
    shift: str
    issue: str
    note: str
    status: str = "open"  # open | reviewed
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None


@dataclass(frozen=True)
class AuditEvent:
    id: str
    actor: str
    action: str
    target: str
    at: datetime
    tone: str = "neutral"  # neutral | success | warning


@dataclass(frozen=True)
class OutboxEvent:
    event_id: str
    event_type: str
    aggregate_type: str
    aggregate_id: str
    occurred_at: datetime
    payload: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Document:
    id: str
    employee_id: str
    kind: str
    uploaded_on: date
    status: str
    expires_on: date | None = None


@dataclass(frozen=True)
class PerformanceReview:
    employee_id: str
    cycle: str
    status: str
    goals_done: int
    goals_total: int
    acknowledged: bool
