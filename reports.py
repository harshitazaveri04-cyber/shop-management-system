from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from database import create_database_backup, get_sales_report_data
from modules.ui_components import page_heading
from utils.calculations import format_inr


def render(db_path) -> None:
    page_heading("Reports", "Review sales performance and export shop data")

    start_column, end_column = st.columns(2)
    end_date = date.today()
    start_date = start_column.date_input(
        "From",
        value=end_date - timedelta(days=29),
        max_value=end_date,
    )
    selected_end_date = end_column.date_input(
        "To",
        value=end_date,
        max_value=end_date,
    )
    try:
        report = get_sales_report_data(start_date, selected_end_date, db_path)
    except ValueError as exc:
        st.error(str(exc))
        return

    metrics = st.columns(3)
    metrics[0].metric("Sales", format_inr(report["total_paise"]))
    metrics[1].metric("Bills", f"{report['sale_count']:,}")
    metrics[2].metric("Average bill", format_inr(report["average_paise"]))

    chart_column, payment_column = st.columns([1.5, 1])
    with chart_column:
        st.subheader("Daily sales")
        if report["daily_sales"]:
            frame = pd.DataFrame(
                [
                    {"Date": row["period"], "Sales": row["total_paise"] / 100}
                    for row in report["daily_sales"]
                ]
            )
            chart = px.bar(
                frame,
                x="Date",
                y="Sales",
                labels={"Sales": "Sales (₹)"},
                color_discrete_sequence=["#174C3C"],
                template="plotly_white",
            )
            chart.update_layout(
                margin=dict(l=8, r=8, t=12, b=8),
                height=300,
                showlegend=False,
                xaxis_title=None,
                yaxis_title=None,
            )
            st.plotly_chart(chart, width="stretch")
        else:
            st.caption("No sales in this date range.")

    with payment_column:
        st.subheader("Payment methods")
        if report["payment_summary"]:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Method": row["payment_method"],
                            "Bills": row["sale_count"],
                            "Sales": format_inr(row["total_paise"]),
                        }
                        for row in report["payment_summary"]
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
        else:
            st.caption("No payment data in this date range.")

    st.subheader("Best-selling products")
    if report["best_sellers"]:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Product": row["product_name"],
                        "Quantity sold": f"{row['quantity']:g} {row['unit']}",
                        "Sales": format_inr(row["total_paise"]),
                    }
                    for row in report["best_sellers"]
                ]
            ),
            width="stretch",
            hide_index=True,
        )
    else:
        st.caption("Product sales will appear here after the first transaction.")

    st.subheader("Transactions")
    sales_frame = pd.DataFrame(
        [
            {
                "Transaction ID": row["transaction_id"],
                "Date": row["created_at"].replace("T", " "),
                "Customer": row["customer_name"] or "Walk-in",
                "Payment": row["payment_method"],
                "Items": row["items"] or "—",
                "Total (INR)": row["total_paise"] / 100,
            }
            for row in report["sales"]
        ],
        columns=[
            "Transaction ID",
            "Date",
            "Customer",
            "Payment",
            "Items",
            "Total (INR)",
        ],
    )
    st.dataframe(sales_frame, width="stretch", hide_index=True)
    st.download_button(
        "Download sales CSV",
        data=sales_frame.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"sales-{start_date.isoformat()}-to-{selected_end_date.isoformat()}.csv",
        mime="text/csv",
        disabled=sales_frame.empty,
    )

    st.divider()
    st.subheader("Database backup")
    st.caption("Download a consistent SQLite snapshot of your local shop data.")
    st.download_button(
        "Download database backup",
        data=lambda: create_database_backup(db_path),
        file_name=f"kadaimate-backup-{date.today().isoformat()}.sqlite",
        mime="application/vnd.sqlite3",
    )
