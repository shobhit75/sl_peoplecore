"""Render every page headlessly with Streamlit's AppTest."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit.testing.v1")
from streamlit.testing.v1 import AppTest  # noqa: E402

from peoplecore.authz import EMPLOYEE, HR, MANAGER, PAYROLL, ROLES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["overview", "people", "attendance", "leave", "payroll", "performance", "documents", "audit", "assistant"]


def page(name: str, persona: str) -> AppTest:
    at = AppTest.from_file(str(ROOT / "views" / f"{name}.py"), default_timeout=30)
    at.session_state["persona"] = persona
    return at.run()


@pytest.mark.parametrize("persona", ROLES)
@pytest.mark.parametrize("name", PAGES)
def test_page_renders_without_errors(name, persona):
    at = page(name, persona)
    assert not at.exception, [e.value for e in at.exception]


def test_full_app_with_navigation_renders():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not at.exception, [e.value for e in at.exception]


def test_manager_can_approve_a_direct_reports_leave_from_overview():
    at = page("overview", MANAGER)
    at.button(key="ov-LV-2098-approve").click().run()
    assert not at.exception
    workspace = at.session_state["workspace"]
    assert workspace.leave_requests["LV-2098"].status == "approved"
    assert any("LV-2098" in s.value and "approved" in s.value for s in at.success)


def test_hr_cannot_approve_their_own_leave_button_is_disabled():
    at = page("leave", HR)
    assert at.button(key="lv-LV-2098-approve").disabled is True
    assert at.button(key="lv-LV-2101-approve").disabled is False


def test_employee_sees_no_approval_or_payroll_controls():
    overview = page("overview", EMPLOYEE)
    assert not any(b.key and b.key.endswith("-approve") for b in overview.button)
    payroll = page("payroll", EMPLOYEE)
    assert not any(b.key in ("pay-open", "pay-approve") for b in payroll.button)
    assert len(payroll.dataframe) == 1  # own payslip only


def test_audit_page_is_hr_only():
    assert page("audit", HR).warning == []
    for persona in (MANAGER, PAYROLL, EMPLOYEE):
        assert page("audit", persona).warning, persona


def test_payroll_specialist_can_open_then_approve():
    at = page("payroll", PAYROLL)
    at.button(key="pay-open").click().run()
    assert at.session_state["workspace"].payroll_runs
    at.button(key="pay-approve").click().run()
    run = next(iter(at.session_state["workspace"].payroll_runs.values()))
    assert run.status == "approved"


def test_restricting_personas_by_environment(monkeypatch):
    from peoplecore import ui

    monkeypatch.setenv("PEOPLECORE_ALLOWED_PERSONAS", "Employee")
    assert ui.allowed_personas() == (EMPLOYEE,)
    monkeypatch.setenv("PEOPLECORE_ALLOWED_PERSONAS", "nonsense")
    assert ui.allowed_personas() == (EMPLOYEE,)  # invalid config never widens access
    monkeypatch.setenv("PEOPLECORE_ALLOWED_PERSONAS", "Manager, HR officer")
    assert ui.allowed_personas() == (HR, MANAGER)
    monkeypatch.delenv("PEOPLECORE_ALLOWED_PERSONAS")
    assert ui.allowed_personas() == ROLES


def test_persona_outside_the_allowed_set_is_ignored(monkeypatch):
    monkeypatch.setenv("PEOPLECORE_ALLOWED_PERSONAS", "Employee")
    at = page("payroll", HR)  # session asks for HR, deployment only allows Employee
    assert not any(b.key in ("pay-open", "pay-approve") for b in at.button)
