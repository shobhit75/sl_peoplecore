"""Server-side (domain-layer) authorization.

Grants map an action to a scope:

* ``any``  - every employee record
* ``team`` - the actor and their direct reports
* ``self`` - the actor's own record only

Scoped grants need a resource (an employee id); without one they do not match.
"""

from __future__ import annotations

from dataclasses import dataclass

from .errors import PermissionDenied

HR = "HR officer"
MANAGER = "Manager"
PAYROLL = "Payroll specialist"
EMPLOYEE = "Employee"
ROLES: tuple[str, ...] = (HR, MANAGER, PAYROLL, EMPLOYEE)


@dataclass(frozen=True)
class Actor:
    id: str
    name: str
    role: str
    direct_report_ids: frozenset[str] = frozenset()


_GRANTS: dict[str, dict[str, str]] = {
    HR: {
        "leave:view": "any",
        "leave:approve": "any",
        "attendance:view": "any",
        "attendance:review": "any",
        "payroll:view": "any",
        "payroll:open_review": "any",
        "payslip:view": "any",
        "audit:read": "any",
        "documents:view": "any",
        "performance:view": "any",
        "assistant:ask": "any",
    },
    MANAGER: {
        "leave:view": "team",
        "leave:approve": "team",
        "attendance:view": "team",
        "attendance:review": "team",
        "payslip:view": "self",
        "documents:view": "self",
        "performance:view": "team",
        "assistant:ask": "any",
    },
    PAYROLL: {
        "leave:view": "self",
        "attendance:view": "self",
        "payroll:view": "any",
        "payroll:open_review": "any",
        "payroll:approve": "any",
        "payslip:view": "any",
        "documents:view": "self",
        "performance:view": "self",
        "assistant:ask": "any",
    },
    EMPLOYEE: {
        "leave:view": "self",
        "attendance:view": "self",
        "payslip:view": "self",
        "documents:view": "self",
        "performance:view": "self",
        "assistant:ask": "any",
    },
}


def has_grant(actor: Actor, action: str) -> bool:
    """True if the actor's role holds the action at any scope."""
    return action in _GRANTS.get(actor.role, {})


def can_access(actor: Actor, action: str, employee_id: str | None = None) -> bool:
    scope = _GRANTS.get(actor.role, {}).get(action)
    if scope is None:
        return False
    if scope == "any":
        return True
    if employee_id is None:
        return False
    if scope == "self":
        return employee_id == actor.id
    if scope == "team":
        return employee_id == actor.id or employee_id in actor.direct_report_ids
    return False


def require(actor: Actor, action: str, employee_id: str | None = None) -> None:
    if not can_access(actor, action, employee_id):
        raise PermissionDenied(f"The {actor.role} role is not allowed to perform {action} on this resource.")
