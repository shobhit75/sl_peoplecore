import streamlit as st

from peoplecore import assistant, ui

ws, actor = ui.page_context()

ui.page_header("Policy help", "PeopleCore assistant", "Safe mode · deterministic demo provider. Answers come only from sources your role may read.")

history = st.session_state.setdefault("assistant_history", [])

if not history:
    st.info("Ask about leave approval, attendance exceptions, performance reviews, or payslip access. HR and Payroll roles can also ask about payroll run rules.")

for message in history:
    with st.chat_message(message["role"]):
        st.write(message["text"])
        if message.get("sources"):
            st.caption("Sources: " + " · ".join(message["sources"]))

query = st.chat_input("Ask a PeopleCore policy question...")
if query and query.strip():
    answer = assistant.ask(query, actor.role)
    history.append({"role": "user", "text": query})
    history.append({"role": "assistant", "text": answer.text, "sources": list(answer.sources)})
    st.rerun()

st.caption("AI is assistive. Approvals and payroll actions work the same with it switched off.")
