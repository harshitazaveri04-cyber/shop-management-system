import pandas as pd
import streamlit as st

from database import list_low_stock_products
from modules.ui_components import page_heading


def render(db_path) -> None:
    page_heading("Stock Alerts", "Review reorder requirements for active products")
    low_stock = list_low_stock_products(db_path)
    if not low_stock:
        st.success("No reorder required. Every active product is above its minimum level.")
        return

    st.metric("Products requiring attention", len(low_stock))
    frame = pd.DataFrame(
        [
            {
                "Product": product["name"],
                "Category": product["category"],
                "Current stock": f"{product['quantity']:g} {product['unit']}",
                "Minimum": f"{product['minimum_stock']:g} {product['unit']}",
                "Suggested reorder": (
                    f"{max(product['minimum_stock'] * 2 - product['quantity'], 0):g} "
                    f"{product['unit']}"
                ),
                "Status": "Reorder now" if product["quantity"] == 0 else "Low stock",
            }
            for product in low_stock
        ]
    )
    st.dataframe(frame, width="stretch", hide_index=True)
