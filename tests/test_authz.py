import pytest

from peoplecore.authz import EMPLOYEE, HR, MANAGER, PAYROLL, ROLES, Actor, can_access, has_grant, require
from peoplecore.errors import PermissionDenied

MANAGER_ACTOR = Actor("m1", "Mina", MANAGER, frozenset({"e1"}))
EMPLOYEE_ACTOR = Actor("e1", "Eli", EMPLOYEE)


def test_manager_scope_is_self_plus_direct_reports():
    assert can_access(MANAGER_ACTOR, "leave:approve", "e1")
    assert can_access(MANAGER_ACTOR, "leave:view", "m1")
    assert not can_access(MANAGER_ACTOR, "leave:approve", "e2")


def test_scoped_grants_need_a_resource():
    assert not can_access(MANAGER_ACTOR, "leave:approve")
    assert not can_access(EMPLOYEE_ACTOR, "leave:view")


def test_self_scope_only_matches_own_record():
    assert can_access(EMPLOYEE_ACTOR, "payslip:view", "e1")
    assert not can_access(EMPLOYEE_ACTOR, "payslip:view", "e2")


def test_managers_cannot_see_team_pay_or_audit():
    assert not can_access(MANAGER_ACTOR, "payslip:view", "e1")
    assert not has_grant(MANAGER_ACTOR, "payroll:view")
    assert not has_grant(MANAGER_ACTOR, "audit:read")


def test_unknown_role_and_unknown_action_are_denied():
    assert not can_access(Actor("x", "X", "Intern"), "assistant:ask")
    assert not can_access(Actor("x", "X", HR), "nonexistent:action")


def test_only_hr_and_payroll_open_payroll_and_only_payroll_approves():
    actors = {role: Actor("a", "A", role) for role in ROLES}
    assert has_grant(actors[HR], "payroll:open_review")
    assert has_grant(actors[PAYROLL], "payroll:open_review")
    assert not has_grant(actors[MANAGER], "payroll:open_review")
    assert not has_grant(actors[EMPLOYEE], "payroll:open_review")
    assert has_grant(actors[PAYROLL], "payroll:approve")
    assert not has_grant(actors[HR], "payroll:approve")


def test_require_raises_forbidden():
    with pytest.raises(PermissionDenied) as exc:
        require(EMPLOYEE_ACTOR, "audit:read")
    assert exc.value.code == "FORBIDDEN"
