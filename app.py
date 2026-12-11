"""PeopleCore (Streamlit edition) entry point.

Run with:  streamlit run app.py
"""

import streamlit as st

from peoplecore import ui

st.set_page_config(page_title="PeopleCore", page_icon=":material/groups:", layout="wide")

ui.render_sidebar()

navigation = st.navigation(
    {
        "Workspace": [
            st.Page("views/overview.py", title="Overview", icon=":material/dashboard:", default=True),
            st.Page("views/people.py", title="People", icon=":material/group:"),
            st.Page("views/attendance.py", title="Attendance", icon=":material/schedule:"),
            st.Page("views/leave.py", title="Leave", icon=":material/event_available:"),
            st.Page("views/payroll.py", title="Payroll", icon=":material/payments:"),
        ],
        "Insights": [
            st.Page("views/performance.py", title="Performance", icon=":material/trending_up:"),
            st.Page("views/documents.py", title="Documents", icon=":material/description:"),
            st.Page("views/audit.py", title="Audit log", icon=":material/history:"),
            st.Page("views/assistant.py", title="Assistant", icon=":material/auto_awesome:"),
        ],
    }
)
navigation.run()
