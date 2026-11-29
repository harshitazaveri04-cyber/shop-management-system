import pandas as pd
import streamlit as st

from database import add_product, deactivate_product, list_products, update_product
from modules.ui_components import page_heading
from utils.calculations import amount_to_paise, format_inr, paise_to_rupees


UNITS = ["kg", "litre", "pieces", "packets"]


def render(db_path) -> None:
    page_heading("Inventory", "Manage products, prices and reorder thresholds")
    products = [dict(product) for product in list_products(db_path)]

    catalogue_tab, add_tab = st.tabs(["Product catalogue", "Add product"])
    with catalogue_tab:
        search_column, category_column = st.columns([2, 1])
        search = search_column.text_input("Search products")
        categories = ["All categories"] + sorted({product["category"] for product in products})
        category_filter = category_column.selectbox("Category", categories)
        filtered = [
            product
            for product in products
            if (
                search.casefold() in product["name"].casefold()
                or search.casefold() in product["category"].casefold()
            )
            and (
                category_filter == "All categories"
                or product["category"] == category_filter
            )
        ]

        if filtered:
            frame = pd.DataFrame(
                [
                    {
                        "Product": product["name"],
                        "Category": product["category"],
                        "Available": f"{product['quantity']:g} {product['unit']}",
                        "Price": format_inr(product["price_paise"]),
                        "Minimum": f"{product['minimum_stock']:g} {product['unit']}",
                        "Status": "Reorder" if product["quantity"] <= product["minimum_stock"] else "In stock",
                    }
                    for product in filtered
                ]
            )
            st.dataframe(frame, width="stretch", hide_index=True)

            selected = st.selectbox(
                "Select product",
                filtered,
                format_func=lambda product: product["name"],
                key="inventory_selected_product",
            )
            edit_tab, remove_tab = st.tabs(["Edit", "Remove"])
            with edit_tab:
                unit_index = UNITS.index(selected["unit"]) if selected["unit"] in UNITS else 0
                with st.form(f"edit_product_{selected['id']}"):
                    name = st.text_input("Product name", value=selected["name"])
                    category = st.text_input("Category", value=selected["category"])
                    quantity_column, unit_column = st.columns(2)
                    quantity = quantity_column.number_input(
                        "Available quantity",
                        min_value=0.0,
                        value=float(selected["quantity"]),
                        step=1.0,
                    )
                    unit = unit_column.selectbox("Unit", UNITS, index=unit_index)
                    price_column, minimum_column = st.columns(2)
                    price = price_column.number_input(
                        "Selling price (₹)",
                        min_value=0.0,
                        value=paise_to_rupees(selected["price_paise"]),
                        step=1.0,
                    )
                    minimum = minimum_column.number_input(
                        "Minimum stock",
                        min_value=0.0,
                        value=float(selected["minimum_stock"]),
                        step=1.0,
                    )
                    save = st.form_submit_button("Save changes", type="primary")
                if save:
                    try:
                        update_product(
                            selected["id"],
                            name,
                            category,
                            quantity,
                            unit,
                            amount_to_paise(price),
                            minimum,
                            db_path,
                        )
                        st.success("Product details updated.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
            with remove_tab:
                st.warning("Removal hides the product while preserving historical sales.")
                confirmed = st.checkbox(
                    f"Confirm removal of {selected['name']}",
                    key=f"delete_confirm_{selected['id']}",
                )
                if st.button(
                    "Remove product",
                    disabled=not confirmed,
                    key=f"delete_product_{selected['id']}",
                ):
                    try:
                        deactivate_product(selected["id"], db_path)
                        st.success("Product removed from active inventory.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
        else:
            st.info("No products match the selected filters.")

    with add_tab:
        with st.form("add_product_form", clear_on_submit=True):
            name = st.text_input("Product name")
            category = st.text_input("Category")
            quantity_column, unit_column = st.columns(2)
            quantity = quantity_column.number_input(
                "Opening quantity", min_value=0.0, step=1.0
            )
            unit = unit_column.selectbox("Unit", UNITS)
            price_column, minimum_column = st.columns(2)
            price = price_column.number_input(
                "Selling price (₹)", min_value=0.0, step=1.0
            )
            minimum = minimum_column.number_input(
                "Minimum stock", min_value=0.0, step=1.0
            )
            submitted = st.form_submit_button("Add product", type="primary")
        if submitted:
            try:
                add_product(
                    name,
                    category,
                    quantity,
                    unit,
                    amount_to_paise(price),
                    minimum,
                    db_path,
                )
                st.success(f"{name.strip()} added to inventory.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
