import pandas as pd
import streamlit as st

from peoplecore import data, ui
from peoplecore.authz import has_grant
from peoplecore.money import format_inr

ws, actor = ui.page_context()

ui.page_header("Workforce overview", f"Good day, {actor.name.split()[0]}", f"Viewing as **{actor.role}**. All records are synthetic.")

cols = st.columns(4)
cols[0].metric("Headcount", data.HEADCOUNT, f"+{data.HEADCOUNT_DELTA}", help="Fixed demo figure; the directory holds 8 sample records.")
cols[1].metric("Present today", data.PRESENT_TODAY, f"+{data.PRESENT_DELTA_PCT}%")
cols[2].metric("Approvals you can act on", ws.pending_approvals(actor))
cols[3].metric("Payroll readiness", f"{ws.payroll_readiness()}%")

st.subheader("Needs attention")
leave_col, attendance_col, payroll_col = st.columns(3)

with leave_col:
    st.markdown("##### Leave")
    pending = [r for r in ws.visible_leave(actor) if r.status == "pending"]
    actionable = [r for r in pending if ws.leave_decision_block(actor, r) is None]
    shown = (actionable or pending or [None])[0]
    if shown is None:
        st.info("No pending leave requests in your scope.")
    else:
        ui.leave_request_card(ws, actor, shown, "ov")
        if len(pending) > 1:
            st.caption(f"{len(pending) - 1} more on the Leave page.")

with attendance_col:
    st.markdown("##### Attendance")
    exceptions = [x for x in ws.visible_exceptions(actor) if x.status == "open"]
    reviewable = [x for x in exceptions if ui.can(actor, "attendance:review", x.employee_id)]
    shown_exc = (reviewable or exceptions or [None])[0]
    if shown_exc is None:
        st.info("No open attendance exceptions in your scope.")
    else:
        with st.container(border=True):
            st.markdown(f"**{ws.name_of(shown_exc.employee_id)}** · {shown_exc.issue}")
            st.caption(f"{shown_exc.id} · {shown_exc.day:%d %b %Y} · {shown_exc.shift}")
            st.write(shown_exc.note)
            blocked = None if ui.can(actor, "attendance:review", shown_exc.employee_id) else f"The {actor.role} role can't review this employee's attendance."
            ui.action_button("Mark reviewed", f"ov-{shown_exc.id}-review", lambda e=shown_exc: ws.review_attendance(actor, e.id), f"Attendance exception {shown_exc.id} marked reviewed.", blocked=blocked, primary=True)
        if len(exceptions) > 1:
            st.caption(f"{len(exceptions) - 1} more on the Attendance page.")

with payroll_col:
    st.markdown("##### Payroll")
    with st.container(border=True):
        if has_grant(actor, "payroll:view"):
            run = ws.payroll_run(actor)
            preview = ws.preview_payslips(actor)
            st.markdown(f"**{'September 2024'}** · {len(preview)} sample employees")
            st.caption(f"Run status: {run.status if run else 'not opened'}")
            st.write(f"Gross: **{format_inr((run.total_gross if run else sum(p.gross for p in preview)), decimals=False)}**")
            blocked = None if has_grant(actor, "payroll:open_review") else "Your role can't open payroll review."
            if run is not None:
                blocked = "Review is already open."
            ui.action_button("Open payroll review", "ov-open-payroll", lambda: ws.open_payroll_review(actor), "Payroll review opened.", blocked=blocked, primary=True)
        else:
            st.markdown("**Payroll amounts are restricted**")
            st.caption("Only HR and Payroll specialists can see run totals. You can still view your own payslip on the Payroll page.")

chart_left, chart_right = st.columns(2)
with chart_left:
    st.subheader("Attendance trend")
    st.line_chart(pd.DataFrame({"Attendance %": data.ATTENDANCE_TREND}, index=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]))
with chart_right:
    st.subheader("Headcount by department")
    st.bar_chart(pd.DataFrame(data.DEPARTMENT_HEADCOUNT, columns=["Department", "Headcount"]).set_index("Department"))

st.subheader("Recent activity")
if has_grant(actor, "audit:read"):
    now = ws.clock()
    for event in ws.audit_events(actor)[:5]:
        st.markdown(f"- **{event.action}** · {event.target} · _{event.actor}, {ui.relative_time(event.at, now)}_")
else:
    st.caption("The audit trail is visible to HR officers only.")
