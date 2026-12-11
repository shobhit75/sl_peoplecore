from datetime import date

import pytest

from peoplecore.errors import Conflict, IdempotencyKeyReused, NotFound, PermissionDenied
from peoplecore.models import LeaveRequest
from peoplecore.workspace import Workspace


@pytest.fixture
def ws():
    return Workspace.seeded()


def actor(ws, persona):
    return ws.actor_for(persona)


# ---------------------------------------------------------------- leave
def test_manager_approves_direct_report_and_balance_is_deducted(ws):
    maya = actor(ws, "Manager")
    before = ws.balances["EMP-1032"]["Earned leave"]
    result = ws.approve_leave(maya, "LV-2098", note="Enjoy")
    assert result.status == "approved" and result.decided_by == "EMP-0900"
    assert ws.balances["EMP-1032"]["Earned leave"] == before - 2
    assert ws.audit_events(actor(ws, "HR officer"))[0].action == "Approved leave request"


def test_manager_cannot_approve_outside_team(ws):
    with pytest.raises(PermissionDenied):
        ws.approve_leave(actor(ws, "Manager"), "LV-2101")  # Rohan reports to Nikhil


def test_employee_cannot_approve_anything(ws):
    with pytest.raises(PermissionDenied):
        ws.approve_leave(actor(ws, "Employee"), "LV-2098")


def test_nobody_approves_their_own_leave(ws):
    with pytest.raises(PermissionDenied):
        ws.approve_leave(actor(ws, "HR officer"), "LV-2098")  # HR persona is Priya
    block = ws.leave_decision_block(actor(ws, "HR officer"), ws.leave_requests["LV-2098"])
    assert block and "own" in block


def test_hr_can_approve_anyone_elses_leave(ws):
    assert ws.approve_leave(actor(ws, "HR officer"), "LV-2101").status == "approved"


def test_idempotent_retry_emits_one_event_and_one_deduction(ws):
    maya = actor(ws, "Manager")
    first = ws.approve_leave(maya, "LV-2098", idempotency_key="k1")
    second = ws.approve_leave(maya, "LV-2098", idempotency_key="k1")
    assert first.status == second.status == "approved"
    assert [e.event_type for e in ws.outbox] == ["peoplecore.leave.approved"]
    assert ws.balances["EMP-1032"]["Earned leave"] == 8
    assert sum(1 for e in ws.audit if e.action == "Approved leave request" and e.actor == "Maya Chen") == 2  # seed + this one


def test_reusing_a_key_with_a_different_request_is_rejected(ws):
    maya = actor(ws, "Manager")
    ws.approve_leave(maya, "LV-2098", idempotency_key="k1", note="a")
    with pytest.raises(IdempotencyKeyReused):
        ws.approve_leave(maya, "LV-2098", idempotency_key="k1", note="b")


def test_deciding_twice_without_a_key_is_a_conflict(ws):
    maya = actor(ws, "Manager")
    ws.approve_leave(maya, "LV-2098")
    with pytest.raises(Conflict):
        ws.approve_leave(maya, "LV-2098")


def test_insufficient_balance_blocks_approval(ws):
    ws.balances["EMP-1032"]["Earned leave"] = 1
    with pytest.raises(Conflict, match="Insufficient"):
        ws.approve_leave(actor(ws, "Manager"), "LV-2098")
    assert ws.leave_requests["LV-2098"].status == "pending"


def test_overlapping_approved_leave_blocks_approval(ws):
    ws.leave_requests["LV-X"] = LeaveRequest("LV-X", "EMP-1032", "Casual leave", date(2024, 9, 20), date(2024, 9, 22), "overlap", status="approved")
    with pytest.raises(Conflict, match="Overlaps"):
        ws.approve_leave(actor(ws, "Manager"), "LV-2098")


def test_reject_does_not_touch_balance(ws):
    before = ws.balances["EMP-1032"]["Earned leave"]
    assert ws.reject_leave(actor(ws, "Manager"), "LV-2098", note="Release freeze").status == "rejected"
    assert ws.balances["EMP-1032"]["Earned leave"] == before


def test_unknown_request_is_not_found(ws):
    with pytest.raises(NotFound):
        ws.approve_leave(actor(ws, "HR officer"), "LV-0000")


def test_visibility_is_scoped(ws):
    assert {r.employee_id for r in ws.visible_leave(actor(ws, "Employee"))} == {"EMP-1048"}
    assert {r.employee_id for r in ws.visible_leave(actor(ws, "Manager"))} <= {"EMP-0900", "EMP-1048", "EMP-1032", "EMP-0986"}
    assert len(ws.visible_leave(actor(ws, "HR officer"))) == len(ws.leave_requests)


# ----------------------------------------------------------- attendance
def test_manager_reviews_team_exception_only(ws):
    maya = actor(ws, "Manager")
    assert ws.review_attendance(maya, "ATT-4479").status == "reviewed"  # Aarav
    with pytest.raises(PermissionDenied):
        ws.review_attendance(maya, "ATT-4481")  # Rohan (Nikhil's team)
    with pytest.raises(Conflict):
        ws.review_attendance(maya, "ATT-4479")


# -------------------------------------------------------------- payroll
def test_payroll_access_by_role(ws):
    for persona in ("Manager", "Employee"):
        with pytest.raises(PermissionDenied):
            ws.preview_payslips(actor(ws, persona))
        with pytest.raises(PermissionDenied):
            ws.open_payroll_review(actor(ws, persona))
    assert len(ws.preview_payslips(actor(ws, "HR officer"))) == len(ws.employees)


def test_employee_sees_only_own_payslip(ws):
    aarav = actor(ws, "Employee")
    assert ws.payslip_for(aarav, "EMP-1048").employee_id == "EMP-1048"
    with pytest.raises(PermissionDenied):
        ws.payslip_for(aarav, "EMP-1032")


def test_only_payroll_specialist_approves_and_only_after_review(ws):
    rohan, hr = actor(ws, "Payroll specialist"), actor(ws, "HR officer")
    with pytest.raises(Conflict):
        ws.approve_payroll(rohan)
    ws.open_payroll_review(hr)
    with pytest.raises(PermissionDenied):
        ws.approve_payroll(hr)
    assert ws.approve_payroll(rohan).status == "approved"
    assert ws.approve_payroll(rohan).status == "approved"  # idempotent
    assert sum(1 for e in ws.audit if e.action == "Approved payroll run") == 1


def test_payroll_totals_add_up(ws):
    run = ws.open_payroll_review(actor(ws, "HR officer"))
    assert run.total_gross - run.total_deductions == run.total_net
    assert ws.payroll_readiness() == 100


# ---------------------------------------------------------------- audit
def test_audit_is_hr_only(ws):
    for persona in ("Manager", "Payroll specialist", "Employee"):
        with pytest.raises(PermissionDenied):
            ws.audit_events(actor(ws, persona))
    events = ws.audit_events(actor(ws, "HR officer"))
    assert events == sorted(events, key=lambda e: e.at, reverse=True)


def test_sessions_do_not_share_state():
    a, b = Workspace.seeded(), Workspace.seeded()
    a.approve_leave(a.actor_for("Manager"), "LV-2098")
    assert b.leave_requests["LV-2098"].status == "pending"
    assert b.balances["EMP-1032"]["Earned leave"] == 10


def test_documents_and_reviews_are_scoped(ws):
    assert {d.employee_id for d in ws.visible_documents(actor(ws, "Employee"))} == {"EMP-1048"}
    assert len(ws.visible_documents(actor(ws, "HR officer"))) == len(ws.documents)
    assert {r.employee_id for r in ws.visible_reviews(actor(ws, "Manager"))} == {"EMP-1048", "EMP-1032", "EMP-0986"}
