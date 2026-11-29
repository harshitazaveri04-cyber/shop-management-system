import secrets

import pandas as pd
import streamlit as st

from database import create_sale, list_customers, list_products, list_sales
from modules.ui_components import page_heading
from utils.calculations import calculate_line_total_paise, format_inr


def _ensure_idempotency_key() -> str:
    if "sale_idempotency_key" not in st.session_state:
        st.session_state.sale_idempotency_key = secrets.token_urlsafe(24)
    return st.session_state.sale_idempotency_key


def render(db_path) -> None:
    page_heading("Sales and Billing", "Create bills and update inventory")
    if st.session_state.pop("reset_sale_cart", False):
        st.session_state["sale_products"] = []
        for product_id in st.session_state.pop("sale_quantities_to_clear", []):
            st.session_state.pop(f"sale_quantity_{product_id}", None)
        st.session_state.sale_idempotency_key = secrets.token_urlsafe(24)
    if "sale_result" in st.session_state:
        st.success(st.session_state.pop("sale_result"))
    products = list_products(db_path)
    if not products:
        st.info("Add a product in Inventory before creating a sale.")
        return

    names = {p["id"]: p["name"] for p in products}
    selected_ids = st.multiselect(
        "Select products", list(names), format_func=lambda product_id: names[product_id],
        key="sale_products",
    )
    quantities = {}
    total_paise = 0
    for product_id in selected_ids:
        product = next(p for p in products if p["id"] == product_id)
        cols = st.columns([2, 1, 1])
        cols[0].write(f"**{product['name']}** · {format_inr(product['price_paise'])} / {product['unit']}")
        quantity = cols[1].number_input(
            f"Quantity ({product['unit']})",
            min_value=0.0,
            max_value=max(float(product["quantity"]), 0.0),
            value=min(1.0, float(product["quantity"])),
            step=1.0,
            key=f"sale_quantity_{product_id}",
        )
        quantities[product_id] = quantity
        if quantity > 0:
            line_total = calculate_line_total_paise(product["price_paise"], quantity)
            total_paise += line_total
            cols[2].write(f"**{format_inr(line_total)}**")
    st.divider()
    customer_choices = list_customers(db_path=db_path)
    customer_map = {None: "Walk-in customer"}
    customer_map.update({c["id"]: c["name"] for c in customer_choices})
    cols = st.columns(2)
    customer_id = cols[0].selectbox(
        "Customer", list(customer_map), format_func=lambda key: customer_map[key]
    )
    payment_method = cols[1].selectbox("Payment method", ["Cash", "UPI", "Credit"])
    st.metric("Bill total", format_inr(total_paise))
    if st.button("Record sale", type="primary", disabled=not selected_ids or total_paise <= 0):
        try:
            transaction_id, duplicate = create_sale(
                [
                    {"product_id": product_id, "quantity": quantity}
                    for product_id, quantity in quantities.items()
                    if quantity > 0
                ],
                payment_method=payment_method,
                customer_id=customer_id,
                idempotency_key=_ensure_idempotency_key(),
                db_path=db_path,
            )
            if duplicate:
                st.session_state.sale_result = (
                    f"Sale {transaction_id} was already recorded; no duplicate was created."
                )
            else:
                st.session_state.sale_result = (
                    f"Sale recorded · {transaction_id} · {format_inr(total_paise)}"
                )
            st.session_state.sale_quantities_to_clear = selected_ids
            st.session_state.reset_sale_cart = True
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    st.subheader("Recent bills")
    transactions = list_sales(15, db_path)
    if transactions:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Transaction ID": row["transaction_id"],
                        "Items": row["items"] or "—",
                        "Customer": row["customer_name"] or "Walk-in",
                        "Method": row["payment_method"],
                        "Total": format_inr(row["total_paise"]),
                        "Date": row["created_at"].replace("T", " "),
                    }
                    for row in transactions
                ]
            ),
            width="stretch",
            hide_index=True,
        )
