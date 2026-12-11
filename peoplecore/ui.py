"""Streamlit glue shared by every page. The domain modules never import this."""

from __future__ import annotations

import os
from datetime import datetime
from functools import partial

import streamlit as st

from .authz import EMPLOYEE, ROLES, Actor, can_access
from .errors import DomainError
from .models import LeaveRequest
from .workspace import Workspace


# ------------------------------------------------------------------ session
def allowed_personas() -> tuple[str, ...]:
    """Personas this deployment lets the viewer switch between.

    Set ``PEOPLECORE_ALLOWED_PERSONAS`` (comma-separated) to restrict the demo,
    e.g. ``Employee`` for a public deployment. A value with no valid persona
    falls back to the least-privileged one, never to all of them.
    """
    raw = os.environ.get("PEOPLECORE_ALLOWED_PERSONAS", "")
    wanted = [p.strip() for p in raw.split(",") if p.strip()]
    if not wanted:
        return ROLES
    return tuple(r for r in ROLES if r in wanted) or (EMPLOYEE,)


def get_workspace() -> Workspace:
    if "workspace" not in st.session_state:
        st.session_state["workspace"] = Workspace.seeded()
    return st.session_state["workspace"]


def current_persona() -> str:
    allowed = allowed_personas()
    persona = st.session_state.get("persona")
    return persona if persona in allowed else allowed[0]


def page_context() -> tuple[Workspace, Actor]:
    ws = get_workspace()
    actor = ws.actor_for(current_persona())
    show_flash()
    return ws, actor


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("## PeopleCore")
        st.caption("Workforce OS · Streamlit edition")
        allowed = allowed_personas()
        if len(allowed) > 1:
            st.selectbox(
                "Demo persona",
                allowed,
                key="persona",
                help="Switches which demo employee you act as. Permissions are enforced in the domain layer for the chosen persona; this is not a login.",
            )
        else:
            st.session_state["persona"] = allowed[0]
            st.markdown(f"**Persona:** {allowed[0]}")
        st.caption("Synthetic data · demo workspace · nothing is saved")
        if st.button("Reset demo data", help="Discard this session's changes and reload the seed data."):
            for key in ("workspace", "assistant_history", "flash"):
                st.session_state.pop(key, None)
            st.rerun()


# ------------------------------------------------------------------ actions
def run(fn, success: str) -> None:
    """Button callback: run a domain action and leave a flash message for the next render."""
    try:
        fn()
        st.session_state["flash"] = ("success", success)
    except DomainError as exc:
        st.session_state["flash"] = ("error", f"{exc} ({exc.code})")


def show_flash() -> None:
    flash = st.session_state.pop("flash", None)
    if flash:
        kind, message = flash
        (st.success if kind == "success" else st.error)(message)


def action_button(label: str, key: str, fn, success: str, *, blocked: str | None = None, primary: bool = False) -> None:
    st.button(
        label,
        key=key,
        on_click=run,
        args=(fn, success),
        disabled=blocked is not None,
        help=blocked,
        type="primary" if primary else "secondary",
    )


# ------------------------------------------------------------------ widgets
def page_header(eyebrow: str, title: str, subtitle: str = "") -> None:
    st.caption(eyebrow.upper())
    st.title(title)
    if subtitle:
        st.write(subtitle)


def relative_time(then: datetime, now: datetime) -> str:
    minutes = int((now - then).total_seconds() // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes} min ago"
    if minutes < 1440:
        return f"{minutes // 60} hr ago"
    return f"{minutes // 1440} d ago"


def _decide(ws: Workspace, actor: Actor, request_id: str, approve: bool, note_key: str | None) -> None:
    note = st.session_state.get(note_key, "") if note_key else ""
    verb = "approve" if approve else "reject"
    decide = ws.approve_leave if approve else ws.reject_leave
    decide(actor, request_id, idempotency_key=f"ui-{request_id}-{verb}", note=note)


def leave_request_card(ws: Workspace, actor: Actor, request: LeaveRequest, key_prefix: str, *, with_note: bool = False) -> None:
    """A pending-leave card with approve / reject buttons that explain why they're disabled."""
    with st.container(border=True):
        st.markdown(f"**{ws.name_of(request.employee_id)}** · {request.leave_type}")
        balance = ws.leave_balance(actor, request.employee_id).get(request.leave_type, 0)
        st.caption(
            f"{request.id} · {request.starts_on:%d %b}–{request.ends_on:%d %b %Y} · "
            f"{request.days} day(s) · {balance} day(s) remaining"
        )
        st.write(f"Reason: {request.reason}")
        note_key = f"{key_prefix}-{request.id}-note"
        if with_note:
            st.text_input("Decision note (optional)", key=note_key)
        blocked = ws.leave_decision_block(actor, request)
        left, right, _ = st.columns([1, 1, 3])
        with left:
            action_button("Approve", f"{key_prefix}-{request.id}-approve", partial(_decide, ws, actor, request.id, True, note_key if with_note else None), f"Leave request {request.id} approved.", blocked=blocked, primary=True)
        with right:
            action_button("Reject", f"{key_prefix}-{request.id}-reject", partial(_decide, ws, actor, request.id, False, note_key if with_note else None), f"Leave request {request.id} rejected.", blocked=blocked)


def can(actor: Actor, action: str, employee_id: str | None = None) -> bool:
    return can_access(actor, action, employee_id)
