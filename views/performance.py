import pandas as pd
import streamlit as st

from peoplecore import ui

ws, actor = ui.page_context()

ui.page_header("Cycles & feedback", "Performance reviews", "Managers see their direct reports; employees see their own review.")

reviews = ws.visible_reviews(actor)
if not reviews:
    st.info("No reviews in your scope.")
else:
    frame = pd.DataFrame(
        [
            {
                "Employee": ws.name_of(r.employee_id),
                "Cycle": r.cycle,
                "Status": r.status,
                "Goals": f"{r.goals_done}/{r.goals_total}",
                "Progress": r.goals_done / r.goals_total if r.goals_total else 0.0,
                "Acknowledged": "Yes" if r.acknowledged else "No",
            }
            for r in reviews
        ]
    )
    cols = st.columns(3)
    cols[0].metric("Reviews in scope", len(frame))
    cols[1].metric("Awaiting acknowledgement", int((frame["Status"] == "Awaiting acknowledgement").sum()))
    cols[2].metric("Completed", int((frame["Status"] == "Completed").sum()))
    st.dataframe(
        frame,
        hide_index=True,
        column_config={"Progress": st.column_config.ProgressColumn("Progress", min_value=0.0, max_value=1.0, format="percent")},
    )
st.caption("Sample data only: review content is not stored in this demo.")
