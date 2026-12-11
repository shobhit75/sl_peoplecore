# PeopleCore · Streamlit edition

A Streamlit version of [PeopleCore](https://github.com/shobhit75/PeopleCore), an HRMS / workforce-management learning project: overview, people, attendance, leave, payroll, performance, documents, audit log, and a policy assistant.

Everything runs on **synthetic data held in memory**. Nothing is persisted, and no real people, pay, or integrations are involved.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
streamlit run app.py
```

Run the tests:

```bash
python -m pytest -q
```

## What it demonstrates

| Area | What's implemented |
|---|---|
| Authorization | Role- and scope-based grants (`any` / `team` / `self`) enforced in the domain layer, not just by hiding buttons. Managers act on their direct reports; employees see only their own records; managers never see team pay. |
| Leave | Approve / reject with balance check, overlap check, no self-approval, idempotent retries (a reused key with a different request is rejected), balance deduction, audit entry and outbox event. |
| Attendance | Exception review scoped to the employee's manager or HR. |
| Payroll | Integer-paise money (no floats), PF and professional tax with explicit half-up rounding, adjustments, a hashed input snapshot, idempotent "open review", conflict on changed inputs, and approval limited to Payroll specialists. |
| Audit | Every consequential action is recorded; the log is visible to HR only. |
| Assistant | A deterministic policy assistant that filters sources by role **before** ranking, so a role can't be answered from chunks it may not read. |

## How "login" works here

There is no authentication. The sidebar **Demo persona** picker chooses which sample employee you act as:

| Persona | Acts as | Notable scope |
|---|---|---|
| HR officer | Priya Nair | All leave, attendance, payroll, audit. Can't approve her own leave. |
| Manager | Maya Chen | Direct reports only: Aarav, Priya, Sana. |
| Payroll specialist | Rohan Kapoor | Payroll totals and approval. Own leave and attendance only. |
| Employee | Aarav Mehta | Own records and own payslip. |

Permissions are enforced per persona by `peoplecore/authz.py` and `peoplecore/workspace.py`, but switching persona is not a security boundary. For a shared deployment, restrict which personas a viewer can pick:

```bash
PEOPLECORE_ALLOWED_PERSONAS="Employee" streamlit run app.py
```

A value with no valid persona falls back to `Employee`, never to everything.

## Layout

```
app.py                 entry point and navigation
views/                 one script per page
peoplecore/            framework-free domain core (no Streamlit imports)
  authz.py             grants and scopes
  workspace.py         all state changes, with authorization, audit and outbox
  payroll.py, money.py exact payroll maths and snapshots
  assistant.py         role-filtered deterministic assistant
  data.py              synthetic seed data
  ui.py                Streamlit helpers shared by pages
tests/                 domain tests plus headless UI tests (Streamlit AppTest)
```

## Honest limits

- State is per browser session and lost on refresh or "Reset demo data".
- Payroll rules are illustrative, not statutory. Leave days are calendar days with no holiday calendar.
- Company headline numbers (headcount, attendance trend) are fixed demo figures; the directory has 8 sample employees.
- The assistant reads a small fixed corpus; no language model is connected.
- No database, background jobs, or real identity provider. Those are the next steps if this grows beyond a demo.
