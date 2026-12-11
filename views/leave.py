import pandas as pd
import streamlit as st

from peoplecore import ui

ws, actor = ui.page_context()

ui.page_header("Requests & balances", "Leave approvals", "Approvals check balance, overlaps, and approver scope. Nobody approves their own request.")

requests = ws.visible_leave(actor)
pending = [r for r in requests if r.status == "pending"]
decided = [r for r in requests if r.status != "pending"]

tab_pending, tab_decided, tab_balances = st.tabs([f"Pending ({len(pending)})", f"Decided ({len(decided)})", "Balances"])

with tab_pending:
    if not pending:
        st.info("No pending leave requests in your scope.")
    for request in sorted(pending, key=lambda r: r.starts_on):
        ui.leave_request_card(ws, actor, request, "lv", with_note=True)

with tab_decided:
    if not decided:
        st.info("Nothing decided yet.")
    else:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "ID": r.id,
                        "Employee": ws.name_of(r.employee_id),
                        "Type": r.leave_type,
                        "From": r.starts_on,
                        "To": r.ends_on,
                        "Days": r.days,
                        "Status": r.status,
                        "Decided by": ws.name_of(r.decided_by) if r.decided_by else "—",
                        "Note": r.decision_note or "—",
                    }
                    for r in sorted(decided, key=lambda r: r.starts_on)
                ]
            ),
            hide_index=True,
        )

with tab_balances:
    employee_ids = sorted({r.employee_id for r in requests} | {actor.id} | set(actor.direct_report_ids))
    rows = []
    for employee_id in employee_ids:
        if not ui.can(actor, "leave:view", employee_id):
            continue
        rows.append({"Employee": ws.name_of(employee_id), **ws.leave_balance(actor, employee_id)})
    st.caption("Days remaining by leave type, for employees in your scope.")
    st.dataframe(pd.DataFrame(rows), hide_index=True)
