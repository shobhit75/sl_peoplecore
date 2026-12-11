import pandas as pd
import streamlit as st

from peoplecore import ui

ws, actor = ui.page_context()

ui.page_header("Evidence & retention", "Documents", "Sensitive identifiers are masked. You only see documents your role is allowed to open.")

documents = ws.visible_documents(actor)
if not documents:
    st.info("No documents in your scope.")
else:
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "ID": d.id,
                    "Employee": ws.name_of(d.employee_id),
                    "Document": d.kind,
                    "Uploaded": d.uploaded_on,
                    "Status": d.status,
                    "Expires": d.expires_on if d.expires_on else "—",
                }
                for d in documents
            ]
        ),
        hide_index=True,
    )
st.caption("Metadata only: this demo does not store or serve document files.")
