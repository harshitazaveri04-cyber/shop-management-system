import streamlit as st


COLORS = {
    "primary": "#174C3C",
    "secondary": "#DCE9DF",
    "background": "#F7F8F6",
    "text": "#202923",
    "muted": "#78847C",
    "border": "#E6EAE6",
}


def apply_theme() -> None:
    st.markdown(
        """
        <style>
        :root {
            --primary: #174C3C;
            --secondary: #DCE9DF;
            --background: #F7F8F6;
            --text: #202923;
            --muted: #78847C;
            --border: #E6EAE6;
        }
        .stApp {
            background: var(--background);
            color: var(--text);
            font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }
        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1180px;
        }
        [data-testid="stSidebar"] {
            background: #FFFFFF;
            border-right: 1px solid var(--border);
        }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
            color: var(--muted);
        }
        [data-testid="stSidebar"] [role="radiogroup"] label {
            border-radius: 10px;
            padding: 8px 10px;
            margin-bottom: 4px;
        }
        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
            background: var(--secondary);
            color: var(--primary);
        }
        h1, h2, h3 {
            color: var(--text);
            letter-spacing: -0.025em;
        }
        h1 { font-size: 1.75rem; margin-bottom: 0.15rem; }
        h2 { font-size: 1.25rem; }
        h3 { font-size: 1.05rem; }
        [data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 18px;
            box-shadow: 0 5px 18px rgba(32, 41, 35, 0.035);
        }
        [data-testid="stMetric"] label {
            color: var(--muted);
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        [data-testid="stMetric"] [data-testid="stMetricValue"] {
            color: var(--text);
            font-size: 1.55rem;
        }
        div[data-testid="stForm"],
        .kadai-card,
        [data-testid="stExpander"] {
            background: #FFFFFF;
            border: 1px solid var(--border);
            border-radius: 14px;
            box-shadow: 0 5px 18px rgba(32, 41, 35, 0.035);
        }
        div[data-testid="stForm"] { padding: 20px; }
        .kadai-card { padding: 18px 20px; }
        div.stButton > button {
            border-radius: 9px;
            border: 1px solid var(--border);
            min-height: 42px;
            color: var(--text);
            background: #FFFFFF;
        }
        div.stButton > button[kind="primary"] {
            background: var(--primary);
            border-color: var(--primary);
            color: #FFFFFF;
        }
        div[data-testid="stTextInput"] input,
        div[data-testid="stNumberInput"] input,
        div[data-testid="stSelectbox"] > div,
        div[data-testid="stMultiSelect"] > div {
            border-radius: 9px;
        }
        [data-testid="stDataFrame"] {
            border: 1px solid var(--border);
            border-radius: 12px;
            overflow: hidden;
        }
        [data-testid="stAlert"] {
            border-radius: 12px;
            border: 1px solid var(--border);
        }
        [data-testid="stChatMessage"] {
            background: #FFFFFF;
            border: 1px solid var(--border);
            border-radius: 12px;
        }
        .kadai-page-heading {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            margin-bottom: 1rem;
        }
        .kadai-page-heading p {
            color: var(--muted);
            margin: 0;
        }
        .kadai-status {
            display: inline-block;
            border-radius: 999px;
            padding: 4px 9px;
            font-size: 0.78rem;
            font-weight: 700;
        }
        .kadai-status-good { background: #E6F1E9; color: #174C3C; }
        .kadai-status-warn { background: #FFF2DD; color: #8A5A12; }
        .kadai-status-danger { background: #FDEAEA; color: #9B3A3A; }
        @media (max-width: 700px) {
            .block-container { padding: 1rem; }
            [data-testid="stMetric"] { padding: 14px; }
            h1 { font-size: 1.45rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_heading(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="kadai-page-heading"><div><h1>{title}</h1>'
        f'<p>{subtitle}</p></div></div>',
        unsafe_allow_html=True,
    )


def metric_card(label: str, value: str) -> None:
    st.metric(label, value)
