import pandas as pd
import streamlit as st

from peoplecore import payroll as rules
from peoplecore import ui
from peoplecore.authz import has_grant
from peoplecore.money import format_inr

ws, actor = ui.page_context()

ui.page_header("Period close", "Payroll readiness", "A snapshot-first workflow: the same payslip can be reproduced after a rule changes.")


def slip_rows(payslips):
    return [
        {
            "Employee": ws.name_of(p.employee_id),
            "Basic": format_inr(p.basic),
            "Allowances": format_inr(p.allowances),
            "Adjustments (+)": format_inr(p.adjustments_earning),
            "Gross": format_inr(p.gross),
            "PF": format_inr(p.provident_fund),
            "Prof. tax": format_inr(p.professional_tax),
            "Adjustments (−)": format_inr(p.adjustments_deduction),
            "Net pay": format_inr(p.net),
        }
        for p in payslips
    ]


if has_grant(actor, "payroll:view"):
    run = ws.payroll_run(actor)
    payslips = list(run.payslips) if run else ws.preview_payslips(actor)

    cols = st.columns(4)
    cols[0].metric("Run status", run.status if run else "Draft preview")
    cols[1].metric("Gross", format_inr(sum(p.gross for p in payslips), decimals=False))
    cols[2].metric("Deductions", format_inr(sum(p.deductions for p in payslips), decimals=False))
    cols[3].metric("Net pay", format_inr(sum(p.net for p in payslips), decimals=False))
    st.caption("September 2024 · sample run over the 8 synthetic directory employees · illustrative demo rules, not statutory advice.")
    if run:
        st.caption(f"Snapshot SHA-256 `{run.input_sha256[:16]}…` · rule version `{run.rule_version}`")

    open_blocked = None if has_grant(actor, "payroll:open_review") else f"The {actor.role} role can't open payroll review."
    if run is not None:
        open_blocked = "Review is already open (opening it again is a safe no-op)."
    approve_blocked = None
    if not has_grant(actor, "payroll:approve"):
        approve_blocked = "Only Payroll specialists can approve a run."
    elif run is None:
        approve_blocked = "Open the review first."
    elif run.status == "approved":
        approve_blocked = "Already approved."
    left, right, _ = st.columns([1, 1, 3])
    with left:
        ui.action_button("Open review", "pay-open", lambda: ws.open_payroll_review(actor), "Payroll review opened and input snapshot recorded.", blocked=open_blocked, primary=True)
    with right:
        ui.action_button("Approve run", "pay-approve", lambda: ws.approve_payroll(actor), "Payroll run approved.", blocked=approve_blocked)

    st.subheader("Payslips")
    st.dataframe(pd.DataFrame(slip_rows(payslips)), hide_index=True)

    with st.expander("Rules used in this demo"):
        st.markdown(
            f"- Provident fund: {rules.PF_RATE_BPS / 100:.2f}% of basic, rounded half-up to the paisa.\n"
            f"- Professional tax: {format_inr(rules.PROFESSIONAL_TAX_PAISE, decimals=False)} flat when gross exceeds "
            f"{format_inr(rules.PROFESSIONAL_TAX_THRESHOLD_PAISE, decimals=False)}.\n"
            "- All amounts are integer paise; floats are never used.\n"
            "- Once a snapshot exists, changed inputs are rejected and must be corrected through an adjustment."
        )
elif has_grant(actor, "payslip:view"):
    st.info("Payroll run totals are restricted to HR and Payroll specialists. Your own payslip is below.")
    slip = ws.payslip_for(actor, actor.id)
    st.dataframe(pd.DataFrame(slip_rows([slip])), hide_index=True)
else:
    st.warning("Your role can't view payroll data.")
