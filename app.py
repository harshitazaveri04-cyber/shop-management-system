from pathlib import Path

import streamlit as st

from database import initialize_database
from modules import dashboard, inventory, ledger, reports, sales, stock_alerts, whatsapp_demo
from modules.ui_components import apply_theme


APP_DIR = Path(__file__).resolve().parent
DATABASE_PATH = APP_DIR / "data" / "kadaimate.db"

st.set_page_config(
    page_title="KadaiMate",
    page_icon="KM",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()

initialize_database(DATABASE_PATH)

with st.sidebar:
    st.markdown(
        '<div style="padding:8px 4px 12px">'
        '<div style="font-size:1.35rem;font-weight:800;color:#174C3C">KadaiMate</div>'
        '<div style="font-size:.82rem;color:#78847C;margin-top:3px">Shop management</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.divider()
    page = st.radio(
        "Main menu",
        [
            "Dashboard",
            "Inventory",
            "Sales and Billing",
            "Reports",
            "Customer Ledger",
            "Stock Alerts",
            "WhatsApp Assistant",
        ],
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("📍 Salem, Tamil Nadu")
    st.caption("Demo workspace · Data stored locally")

if page == "Dashboard":
    dashboard.render(DATABASE_PATH)
elif page == "Inventory":
    inventory.render(DATABASE_PATH)
elif page == "Sales and Billing":
    sales.render(DATABASE_PATH)
elif page == "Reports":
    reports.render(DATABASE_PATH)
elif page == "Customer Ledger":
    ledger.render(DATABASE_PATH)
elif page == "Stock Alerts":
    stock_alerts.render(DATABASE_PATH)
else:
    whatsapp_demo.render(DATABASE_PATH)
