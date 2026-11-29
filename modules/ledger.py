import pandas as pd
import streamlit as st

from database import (
    add_customer,
    get_customer_history,
    list_customers,
    record_ledger_transaction,
)
from modules.ui_components import page_heading
from utils.calculations import amount_to_paise, format_inr


def render(db_path) -> None:
    page_heading("Customer Ledger", "Manage credit balances and payments")
    customers = list_customers(db_path=db_path)
    total_outstanding = sum(max(0, customer["balance_paise"]) for customer in customers)
    customer_count = sum(1 for customer in customers if customer["balance_paise"] > 0)

    overview = st.columns(3)
    overview[0].metric("Total outstanding", format_inr(total_outstanding))
    overview[1].metric("Customers with credit", customer_count)
    overview[2].metric("Total customers", len(customers))

    add_tab, transaction_tab, history_tab = st.tabs(
        ["Customers", "Credit or payment", "Transaction history"]
    )
    with add_tab:
        with st.form("add_customer_form", clear_on_submit=True):
            name = st.text_input("Customer name")
            phone = st.text_input("Phone number")
            submitted = st.form_submit_button("Add customer", type="primary")
        if submitted:
            try:
                add_customer(name, phone, db_path)
                st.success(f"{name.strip()} added.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

        customer_search = st.text_input(
            "Search by customer name or phone", key="ledger_customer_search"
        )
        visible_customers = list_customers(
            search=customer_search, db_path=db_path
        )
        if visible_customers:
            st.markdown("### Customer overview")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Customer": customer["name"],
                            "Phone": customer["phone"] or "—",
                            "Outstanding": format_inr(max(0, customer["balance_paise"])),
                        }
                        for customer in visible_customers
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
        elif customer_search:
            st.info("No customers match that search.")
        else:
            st.info("No customers have been added.")

    if customers:
        customer_map = {customer["id"]: customer["name"] for customer in customers}
        balance_map = {customer["id"]: customer["balance_paise"] for customer in customers}
        with transaction_tab:
            with st.form("ledger_transaction_form", clear_on_submit=True):
                customer_id = st.selectbox(
                    "Customer",
                    list(customer_map),
                    format_func=lambda key: customer_map[key],
                )
                transaction_type = st.selectbox(
                    "Transaction", ["Credit given", "Payment received"]
                )
                amount = st.number_input("Amount (₹)", min_value=0.01, step=10.0)
                note = st.text_input("Note")
                submitted = st.form_submit_button("Save transaction", type="primary")
            if submitted:
                try:
                    kind = "CREDIT" if transaction_type == "Credit given" else "PAYMENT"
                    record_ledger_transaction(
                        customer_id,
                        kind,
                        amount_to_paise(amount),
                        note,
                        db_path,
                    )
                    st.success(f"{transaction_type} saved for {customer_map[customer_id]}.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

        with history_tab:
            selected_id = st.selectbox(
                "View customer",
                list(customer_map),
                format_func=lambda key: customer_map[key],
                key="ledger_history_customer",
            )
            st.metric(
                "Outstanding balance",
                format_inr(max(0, balance_map[selected_id])),
            )
            history = get_customer_history(selected_id, db_path)
            if history:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Date": row["created_at"].replace("T", " "),
                                "Type": "Credit" if row["transaction_type"] == "CREDIT" else "Payment",
                                "Amount": format_inr(row["amount_paise"]),
                                "Note": row["note"] or "—",
                            }
                            for row in history
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )
            else:
                st.caption("No ledger entries for this customer.")
    else:
        with transaction_tab:
            st.info("Add a customer before recording a transaction.")
        with history_tab:
            st.info("No customer history is available.")
