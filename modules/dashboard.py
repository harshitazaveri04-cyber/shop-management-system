import pandas as pd
import plotly.express as px
import streamlit as st

from database import get_dashboard_data
from modules.ui_components import page_heading
from utils.calculations import format_inr


def render(db_path) -> None:
    data = get_dashboard_data(db_path)
    page_heading("Dashboard", "Today's shop performance and operational overview")

    columns = st.columns(4)
    columns[0].metric("Today's sales", format_inr(data["today_sales_paise"]))
    columns[1].metric("Monthly revenue", format_inr(data["month_sales_paise"]))
    columns[2].metric("Active products", f"{data['product_count']:,}")
    columns[3].metric("Customer credit", format_inr(data["outstanding_paise"]))

    chart_column, alert_column = st.columns([1.65, 1])
    with chart_column:
        st.markdown("### Sales overview")
        period = st.radio(
            "Chart period",
            ["Last 7 days", "Last 6 months"],
            horizontal=True,
            label_visibility="collapsed",
        )
        rows = data["daily_sales"] if period == "Last 7 days" else data["monthly_sales"]
        frame = pd.DataFrame(
            [{"Period": row["period"], "Sales": row["total_paise"] / 100} for row in rows]
        )
        if frame.empty:
            st.caption("Sales will appear here after the first transaction.")
        else:
            chart = px.bar(
                frame,
                x="Period",
                y="Sales",
                color_discrete_sequence=["#174C3C"],
                labels={"Sales": "Sales (₹)"},
                template="plotly_white",
            )
            chart.update_layout(
                margin=dict(l=8, r=8, t=12, b=8),
                height=310,
                showlegend=False,
                xaxis_title=None,
                yaxis_title=None,
                plot_bgcolor="#FFFFFF",
                paper_bgcolor="#FFFFFF",
            )
            chart.update_xaxes(showgrid=False)
            chart.update_yaxes(gridcolor="#EEF1EE")
            st.plotly_chart(chart, width="stretch")

    with alert_column:
        st.markdown("### Low-stock alerts")
        if data["low_stock"]:
            for product in data["low_stock"]:
                st.markdown(
                    '<div class="kadai-card" style="margin-bottom:8px">'
                    f'<strong>{product["name"]}</strong><br>'
                    f'<span style="color:#78847C">{product["quantity"]:g} {product["unit"]} left · '
                    f'Minimum {product["minimum_stock"]:g}</span></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.success("No items need attention.")
        st.metric("Items to reorder", data["low_stock_count"])

    st.markdown("### Recent transactions")
    if not data["recent_sales"]:
        st.caption("No sales recorded yet.")
    else:
        recent = pd.DataFrame(
            [
                {
                    "Transaction": row["transaction_id"],
                    "Items": row["items"] or "—",
                    "Customer": row["customer_name"] or "Walk-in",
                    "Payment": row["payment_method"],
                    "Total": format_inr(row["total_paise"]),
                    "Time": row["created_at"].replace("T", " "),
                }
                for row in data["recent_sales"]
            ]
        )
        st.dataframe(recent, width="stretch", hide_index=True)
