import pandas as pd
import streamlit as st

from peoplecore import data, ui

ws, actor = ui.page_context()

ui.page_header("Time & presence", "Attendance control room", "Resolve exceptions and keep payable time explainable.")

cols = st.columns(3)
cols[0].metric("At work today", data.PRESENT_TODAY, "87.9% attendance rate")
visible = ws.visible_exceptions(actor)
cols[1].metric("Open exceptions in your scope", sum(1 for x in visible if x.status == "open"))
cols[2].metric("Reviewed in your scope", sum(1 for x in visible if x.status == "reviewed"))

st.subheader("Seven-day trend")
st.line_chart(pd.DataFrame({"Attendance %": data.ATTENDANCE_TREND}, index=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]))

st.subheader("Exceptions")
if not visible:
    st.info("No attendance exceptions in your scope.")
for exception in sorted(visible, key=lambda x: (x.status != "open", x.day)):
    with st.container(border=True):
        st.markdown(f"**{ws.name_of(exception.employee_id)}** · {exception.issue} · `{exception.status}`")
        st.caption(f"{exception.id} · {exception.day:%d %b %Y} · {exception.shift}")
        st.write(exception.note)
        if exception.status == "reviewed":
            st.caption(f"Reviewed by {ws.name_of(exception.reviewed_by)}.")
            continue
        blocked = None if ui.can(actor, "attendance:review", exception.employee_id) else f"The {actor.role} role can't review this employee's attendance."
        ui.action_button("Mark reviewed", f"att-{exception.id}", lambda e=exception: ws.review_attendance(actor, e.id), f"Attendance exception {exception.id} marked reviewed.", blocked=blocked, primary=True)
