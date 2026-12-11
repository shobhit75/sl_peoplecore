"""In-memory workspace: the single place state changes happen.

Every method that reads or changes sensitive data authorizes the actor first.
State lives only in this object (one per Streamlit session) and is demo-only:
nothing is persisted.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from . import data
from .authz import Actor, can_access, require
from .errors import Conflict, IdempotencyKeyReused, NotFound, PermissionDenied, ValidationError
from .models import (
    AttendanceException,
    AuditEvent,
    Document,
    Employee,
    LeaveRequest,
    OutboxEvent,
    PerformanceReview,
)
from .payroll import (
    RULE_VERSION,
    PayrollInput,
    PayrollRun,
    Payslip,
    calculate_payslip,
    snapshot_sha256,
)

PAYROLL_PERIOD_LABEL = "September 2024"
PAYROLL_PERIOD_START = date(2024, 9, 1)
PAYROLL_PERIOD_END = date(2024, 9, 30)
PAYROLL_RUN_ID = "PAY-2024-09"

_EVENT_NAMESPACE = uuid.UUID("6f1c1e0e-3b0e-4f5e-9d53-0a3c3f5b7e11")


class Workspace:
    def __init__(
        self,
        *,
        employees: list[Employee],
        leave_requests: list[LeaveRequest],
        balances: dict[str, dict[str, int]],
        exceptions: list[AttendanceException],
        payroll_adjustments: dict | None = None,
        documents: list[Document] | None = None,
        reviews: list[PerformanceReview] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.employees = {e.id: e for e in employees}
        self.leave_requests = {r.id: r for r in leave_requests}
        self.balances = {k: dict(v) for k, v in balances.items()}
        self.exceptions = {x.id: x for x in exceptions}
        self.payroll_adjustments = dict(payroll_adjustments or {})
        self.documents = list(documents or [])
        self.reviews = list(reviews or [])
        self.payroll_runs: dict[tuple[str, str], PayrollRun] = {}
        self.audit: list[AuditEvent] = []
        self.outbox: list[OutboxEvent] = []
        self._idempotency: dict[str, tuple[str, LeaveRequest]] = {}
        self._audit_seq = 3382

    # ------------------------------------------------------------------ setup
    @classmethod
    def seeded(cls, clock: Callable[[], datetime] | None = None) -> "Workspace":
        ws = cls(
            employees=list(data.EMPLOYEES),
            leave_requests=[replace(r) for r in data.LEAVE_REQUESTS],
            balances=data.LEAVE_BALANCES,
            exceptions=[replace(x) for x in data.ATTENDANCE_EXCEPTIONS],
            payroll_adjustments=data.PAYROLL_ADJUSTMENTS,
            documents=data.DOCUMENTS,
            reviews=data.PERFORMANCE_REVIEWS,
            clock=clock,
        )
        now = ws.clock()
        for number, actor, action, target, minutes_ago, tone in data.AUDIT_SEED:
            ws.audit.append(AuditEvent(f"AUD-{number}", actor, action, target, now - timedelta(minutes=minutes_ago), tone))
        return ws

    def actor_for(self, persona: str) -> Actor:
        employee_id = data.PERSONA_EMPLOYEE.get(persona)
        if employee_id is None:
            raise ValidationError(f"Unknown persona: {persona}")
        employee = self.employees[employee_id]
        reports = frozenset(e.id for e in self.employees.values() if e.manager_id == employee.id)
        return Actor(id=employee.id, name=employee.name, role=persona, direct_report_ids=reports)

    # --------------------------------------------------------------- internals
    def _record_audit(self, actor: Actor, action: str, target: str, tone: str = "neutral") -> None:
        self._audit_seq += 1
        self.audit.append(AuditEvent(f"AUD-{self._audit_seq}", actor.name, action, target, self.clock(), tone))

    def _emit(self, key: str, event_type: str, aggregate_type: str, aggregate_id: str, payload: dict) -> None:
        event_id = str(uuid.uuid5(_EVENT_NAMESPACE, key))
        if any(e.event_id == event_id for e in self.outbox):
            return  # same logical event: recording it twice would break consumers
        self.outbox.append(OutboxEvent(event_id, event_type, aggregate_type, aggregate_id, self.clock(), payload))

    def _employee(self, employee_id: str) -> Employee:
        try:
            return self.employees[employee_id]
        except KeyError:
            raise NotFound(f"Employee {employee_id} not found") from None

    def name_of(self, employee_id: str) -> str:
        return self._employee(employee_id).name

    # -------------------------------------------------------------- directory
    def directory(self) -> list[Employee]:
        """The people directory. Pay fields exist on the record but pages must
        never display them; pay is only exposed through payroll methods."""
        return sorted(self.employees.values(), key=lambda e: e.name)

    # ------------------------------------------------------------------ leave
    def visible_leave(self, actor: Actor) -> list[LeaveRequest]:
        return [r for r in self.leave_requests.values() if can_access(actor, "leave:view", r.employee_id)]

    def leave_balance(self, actor: Actor, employee_id: str) -> dict[str, int]:
        require(actor, "leave:view", employee_id)
        return dict(self.balances.get(employee_id, {}))

    def leave_decision_block(self, actor: Actor, request: LeaveRequest) -> str | None:
        """Why the actor cannot decide this request right now, or None if they can."""
        if request.status != "pending":
            return f"Already {request.status}."
        if request.employee_id == actor.id:
            return "You can't decide your own leave request."
        if not can_access(actor, "leave:approve", request.employee_id):
            return f"The {actor.role} role can't approve this employee's leave."
        return None

    def approve_leave(self, actor: Actor, request_id: str, *, idempotency_key: str | None = None, note: str = "") -> LeaveRequest:
        return self._decide_leave(actor, request_id, approve=True, idempotency_key=idempotency_key, note=note)

    def reject_leave(self, actor: Actor, request_id: str, *, idempotency_key: str | None = None, note: str = "") -> LeaveRequest:
        return self._decide_leave(actor, request_id, approve=False, idempotency_key=idempotency_key, note=note)

    def _decide_leave(self, actor: Actor, request_id: str, *, approve: bool, idempotency_key: str | None, note: str) -> LeaveRequest:
        request = self.leave_requests.get(request_id)
        if request is None:
            raise NotFound(f"Leave request {request_id} not found")
        # 1. authorization (before anything that could leak state)
        require(actor, "leave:approve", request.employee_id)
        if request.employee_id == actor.id:
            raise PermissionDenied("You can't decide your own leave request.")
        # 2. idempotent replay
        verb = "approve" if approve else "reject"
        fingerprint = hashlib.sha256(json.dumps([verb, request_id, actor.id, note]).encode()).hexdigest()
        if idempotency_key:
            existing = self._idempotency.get(idempotency_key)
            if existing:
                if existing[0] != fingerprint:
                    raise IdempotencyKeyReused("This idempotency key was already used for a different request.")
                return replace(existing[1])
        # 3. business rules
        if request.status != "pending":
            raise Conflict(f"Only pending leave can be decided; this request is already {request.status}.")
        if approve:
            balance = self.balances.get(request.employee_id, {}).get(request.leave_type, 0)
            if request.days > balance:
                raise Conflict(f"Insufficient {request.leave_type.lower()} balance: needs {request.days} day(s), {balance} remaining.")
            for other in self.leave_requests.values():
                if (
                    other.id != request.id
                    and other.employee_id == request.employee_id
                    and other.status == "approved"
                    and other.starts_on <= request.ends_on
                    and request.starts_on <= other.ends_on
                ):
                    raise Conflict(f"Overlaps approved leave {other.id} ({other.starts_on:%d %b}–{other.ends_on:%d %b}).")
        # 4. mutate + audit + outbox
        request.status = "approved" if approve else "rejected"
        request.decided_by = actor.id
        request.decided_at = self.clock()
        request.decision_note = note
        if approve:
            self.balances[request.employee_id][request.leave_type] -= request.days
        target = f"{self.name_of(request.employee_id)} · {request.starts_on:%d %b}–{request.ends_on:%d %b}"
        self._record_audit(actor, "Approved leave request" if approve else "Rejected leave request", target, "success" if approve else "warning")
        self._emit(
            f"leave-{request.status}:{request.id}",
            f"peoplecore.leave.{request.status}",
            "leave_request",
            request.id,
            {"request_id": request.id, "employee_id": request.employee_id, "decided_by": actor.id},
        )
        result = replace(request)
        if idempotency_key:
            self._idempotency[idempotency_key] = (fingerprint, result)
        return replace(result)

    # ------------------------------------------------------------- attendance
    def visible_exceptions(self, actor: Actor) -> list[AttendanceException]:
        return [x for x in self.exceptions.values() if can_access(actor, "attendance:view", x.employee_id)]

    def review_attendance(self, actor: Actor, exception_id: str) -> AttendanceException:
        exception = self.exceptions.get(exception_id)
        if exception is None:
            raise NotFound(f"Attendance exception {exception_id} not found")
        require(actor, "attendance:review", exception.employee_id)
        if exception.status != "open":
            raise Conflict("This attendance exception was already reviewed.")
        exception.status = "reviewed"
        exception.reviewed_by = actor.id
        exception.reviewed_at = self.clock()
        self._record_audit(actor, "Reviewed attendance exception", f"{self.name_of(exception.employee_id)} · {exception.day:%d %b}", "warning")
        self._emit(
            f"attendance-reviewed:{exception.id}",
            "peoplecore.attendance.reviewed",
            "attendance_exception",
            exception.id,
            {"exception_id": exception.id, "employee_id": exception.employee_id, "reviewed_by": actor.id},
        )
        return replace(exception)

    # ---------------------------------------------------------------- payroll
    def _payroll_inputs(self) -> list[PayrollInput]:
        return [
            PayrollInput(e.id, e.basic_paise, e.allowances_paise, tuple(self.payroll_adjustments.get(e.id, ())))
            for e in self.employees.values()
        ]

    def preview_payslips(self, actor: Actor) -> list[Payslip]:
        require(actor, "payroll:view")
        return [calculate_payslip(i) for i in sorted(self._payroll_inputs(), key=lambda x: x.employee_id)]

    def payroll_run(self, actor: Actor) -> PayrollRun | None:
        require(actor, "payroll:view")
        return self.payroll_runs.get((PAYROLL_PERIOD_LABEL, RULE_VERSION))

    def payslip_for(self, actor: Actor, employee_id: str) -> Payslip:
        require(actor, "payslip:view", employee_id)
        employee = self._employee(employee_id)
        run = self.payroll_runs.get((PAYROLL_PERIOD_LABEL, RULE_VERSION))
        if run is not None:
            return next(p for p in run.payslips if p.employee_id == employee.id)
        return calculate_payslip(
            PayrollInput(employee.id, employee.basic_paise, employee.allowances_paise, tuple(self.payroll_adjustments.get(employee.id, ())))
        )

    def payroll_readiness(self) -> int:
        run = self.payroll_runs.get((PAYROLL_PERIOD_LABEL, RULE_VERSION))
        return 100 if run is not None else 92

    def open_payroll_review(self, actor: Actor) -> PayrollRun:
        require(actor, "payroll:open_review")
        inputs = self._payroll_inputs()
        digest = snapshot_sha256(PAYROLL_PERIOD_LABEL, RULE_VERSION, inputs)
        key = (PAYROLL_PERIOD_LABEL, RULE_VERSION)
        existing = self.payroll_runs.get(key)
        if existing is not None:
            if existing.input_sha256 != digest:
                raise Conflict("Payroll inputs changed after the snapshot was taken. Correct this run with an adjustment instead of editing it.")
            return existing  # idempotent: opening review again is a no-op
        run = PayrollRun(
            id=PAYROLL_RUN_ID,
            period_label=PAYROLL_PERIOD_LABEL,
            period_start=PAYROLL_PERIOD_START,
            period_end=PAYROLL_PERIOD_END,
            rule_version=RULE_VERSION,
            status="review",
            input_sha256=digest,
            payslips=tuple(calculate_payslip(i) for i in sorted(inputs, key=lambda x: x.employee_id)),
        )
        self.payroll_runs[key] = run
        self._record_audit(actor, "Opened payroll review", f"{PAYROLL_PERIOD_LABEL} · {len(run.payslips)} sample employees")
        self._emit(f"payroll-review-opened:{run.id}:{digest}", "peoplecore.payroll.review_opened", "payroll_run", run.id, {"run_id": run.id, "input_sha256": digest})
        return run

    def approve_payroll(self, actor: Actor) -> PayrollRun:
        require(actor, "payroll:approve")
        key = (PAYROLL_PERIOD_LABEL, RULE_VERSION)
        run = self.payroll_runs.get(key)
        if run is None:
            raise Conflict("Open the payroll review before approving it.")
        if run.status == "approved":
            return run
        run = replace(run, status="approved")
        self.payroll_runs[key] = run
        self._record_audit(actor, "Approved payroll run", f"{run.period_label} · {run.id}", "success")
        self._emit(f"payroll-approved:{run.id}:{run.input_sha256}", "peoplecore.payroll.approved", "payroll_run", run.id, {"run_id": run.id, "approved_by": actor.id})
        return run

    # ---------------------------------------------------------- other modules
    def visible_documents(self, actor: Actor) -> list[Document]:
        return [d for d in self.documents if can_access(actor, "documents:view", d.employee_id)]

    def visible_reviews(self, actor: Actor) -> list[PerformanceReview]:
        return [r for r in self.reviews if can_access(actor, "performance:view", r.employee_id)]

    def audit_events(self, actor: Actor) -> list[AuditEvent]:
        require(actor, "audit:read")
        return sorted(self.audit, key=lambda e: e.at, reverse=True)

    # ----------------------------------------------------------------- metrics
    def pending_approvals(self, actor: Actor) -> int:
        return sum(1 for r in self.visible_leave(actor) if self.leave_decision_block(actor, r) is None)
