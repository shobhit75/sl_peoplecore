import pandas as pd
import streamlit as st

from peoplecore import ui
from peoplecore.authz import has_grant

ws, actor = ui.page_context()

ui.page_header("Governance", "Audit log", "Every consequential change carries an actor, a target, and a timestamp.")

if not has_grant(actor, "audit:read"):
    st.warning("The audit log is visible to HR officers only.")
else:
    events = ws.audit_events(actor)
    actors = sorted({e.actor for e in events})
    chosen = st.multiselect("Actor", actors)
    shown = [e for e in events if not chosen or e.actor in chosen]
    now = ws.clock()
    st.caption(f"{len(shown)} of {len(events)} events this session (the first four are seeded).")
    st.dataframe(
        pd.DataFrame(
            [{"ID": e.id, "Actor": e.actor, "Action": e.action, "Target": e.target, "When": ui.relative_time(e.at, now), "Outcome": e.tone} for e in shown]
        ),
        hide_index=True,
    )
    with st.expander(f"Outbox events ({len(ws.outbox)})"):
        st.caption("Domain events recorded for downstream consumers. Event ids are deterministic, so a retried action cannot record the same event twice.")
        st.dataframe(
            pd.DataFrame([{"Event id": e.event_id, "Type": e.event_type, "Aggregate": f"{e.aggregate_type}:{e.aggregate_id}"} for e in ws.outbox]),
            hide_index=True,
        )
