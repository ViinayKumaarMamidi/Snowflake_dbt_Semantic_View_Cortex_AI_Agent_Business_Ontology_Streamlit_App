import streamlit as st

st.set_page_config(page_title="Airbnb Insights", page_icon=":material/home_work:", layout="wide")

page = st.navigation(
    [
        st.Page("app_pages/dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True,
                help="KPIs, sentiment, prices and top hosts from the Airbnb semantic view. Filter by room type."),
        st.Page("app_pages/agent_chat.py", title="Ask the Agent", icon=":material/smart_toy:",
                help="Ask questions in plain English. The Cortex Agent answers and shows the SQL it ran."),
        st.Page("app_pages/ontology.py", title="Business Ontology", icon=":material/account_tree:",
                help="Entities, relationships, metrics, glossary and business rules. Download the OWL file."),
    ],
    position="top",
)

st.title(page.title, anchor=False)
page.run()
