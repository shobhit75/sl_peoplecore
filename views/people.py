import pandas as pd
import streamlit as st

from peoplecore import data, ui
from peoplecore.errors import PermissionDenied
from peoplecore.money import format_inr

ws, actor = ui.page_context()

ui.page_header("Directory", "People", "The people, teams, and lifecycle states behind the work.")

names = {e.id: e.name for e in ws.directory()}
frame = pd.DataFrame(
    [
        {
            "ID": e.id,
            "Name": e.name,
            "Department": e.department,
            "Title": e.title,
            "Manager": names.get(e.manager_id, "—") if e.manager_id else "—",
            "Location": e.location,
            "Status": e.status,
            "Joined": e.joined,
        }
        for e in ws.directory()
    ]
)

search = st.text_input("Search", placeholder="Name, team, title, location")
left, right = st.columns(2)
departments = left.multiselect("Department", sorted(frame["Department"].unique()))
statuses = right.multiselect("Status", sorted(frame["Status"].unique()))

view = frame
if search.strip():
    needle = search.strip().lower()
    mask = view.apply(lambda row: needle in " ".join(str(v) for v in row.values).lower(), axis=1)
    view = view[mask]
if departments:
    view = view[view["Department"].isin(departments)]
if statuses:
    view = view[view["Status"].isin(statuses)]

st.caption(f"{len(view)} of {len(frame)} sample employees · company headcount of {data.HEADCOUNT} is a fixed demo figure")
st.dataframe(view, hide_index=True)

st.subheader("Employee detail")
if view.empty:
    st.info("No employees match the current filters.")
else:
    choice = st.selectbox("Employee", view["ID"].tolist(), format_func=lambda i: f"{names[i]} ({i})")
    employee = ws.employees[choice]
    info, pay = st.columns(2)
    with info:
        st.markdown(f"**{employee.name}**")
        st.write(f"{employee.title} · {employee.department}")
        st.caption(f"{employee.location} · joined {employee.joined:%d %b %Y} · {employee.status}")
    with pay:
        st.markdown("**Pay**")
        try:
            slip = ws.payslip_for(actor, employee.id)
            st.write(f"Gross {format_inr(slip.gross)} · Net {format_inr(slip.net)}")
        except PermissionDenied:
            st.caption("Restricted for your role.")
