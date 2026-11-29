import re
import secrets
from decimal import Decimal, InvalidOperation

import streamlit as st

from database import create_sale, list_products
from modules.ui_components import page_heading
from utils.calculations import calculate_line_total_paise, format_inr


SALE_PATTERN = re.compile(
    r"^\s*sold\s+(\d+(?:[.,]\d+)?)\s*"
    r"(?:(kg|kgs|litre|litres|liter|liters|l|pieces|piece|pcs|packets|packet|pkt)\s+)?"
    r"(.+?)\s*[.!]?\s*$",
    re.IGNORECASE,
)
UNIT_ALIASES = {
    "kg": "kg", "kgs": "kg",
    "litre": "litre", "litres": "litre", "liter": "litre", "liters": "litre", "l": "litre",
    "pieces": "pieces", "piece": "pieces", "pcs": "pieces",
    "packets": "packets", "packet": "packets", "pkt": "packets",
}


def parse_sale_message(message: str) -> dict:
    match = SALE_PATTERN.match(message)
    if not match:
        raise ValueError('Try a message like "Sold 2 kg rice" or "Sold 3 soap".')
    try:
        quantity = Decimal(match.group(1).replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError("I could not read that quantity. Please try again.") from exc
    if not quantity.is_finite() or quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")
    product_name = match.group(3).strip(" .")
    if not product_name:
        raise ValueError("Please include the product name.")
    return {
        "quantity": float(quantity),
        "unit": UNIT_ALIASES.get(match.group(2).lower()) if match.group(2) else None,
        "product_query": product_name,
    }


def find_product(parsed: dict, products: list) -> dict:
    query = " ".join(parsed["product_query"].casefold().split())
    exact = [
        product for product in products
        if " ".join(product["name"].casefold().split()) == query
    ]
    matches = exact or [
        product for product in products
        if query in " ".join(product["name"].casefold().split())
        or " ".join(product["name"].casefold().split()) in query
    ]
    if not matches:
        raise ValueError(f"I couldn't find **{parsed['product_query']}** in active inventory.")
    if len(matches) > 1:
        options = ", ".join(product["name"] for product in matches)
        raise ValueError(f"More than one product matches. Please use its full name: {options}.")
    product = matches[0]
    if parsed["unit"] and parsed["unit"] != product["unit"]:
        raise ValueError(
            f"{product['name']} is stocked in {product['unit']}, not {parsed['unit']}."
        )
    if parsed["quantity"] > product["quantity"]:
        raise ValueError(
            f"Only {product['quantity']:g} {product['unit']} of {product['name']} are available."
        )
    return product


def _append_message(role: str, text: str) -> None:
    st.session_state.whatsapp_messages.append({"role": role, "text": text})


def render(db_path) -> None:
    page_heading("WhatsApp Assistant", "Simulated transaction chat")
    st.caption("Local simulation. No WhatsApp or Meta service is connected.")
    if "whatsapp_messages" not in st.session_state:
        st.session_state.whatsapp_messages = [
            {
                "role": "assistant",
                "text": "Vanakkam! Tell me what you sold, and I’ll check stock before asking you to confirm.",
            }
        ]
    if "whatsapp_pending_sale" not in st.session_state:
        st.session_state.whatsapp_pending_sale = None

    for message in st.session_state.whatsapp_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["text"])

    if st.session_state.whatsapp_pending_sale:
        pending = st.session_state.whatsapp_pending_sale
        product = pending["product"]
        total = pending["total_paise"]
        st.info(
            f"Confirm sale: {pending['quantity']:g} {product['unit']} of "
            f"{product['name']} for **{format_inr(total)}**?"
        )
        confirm_col, cancel_col = st.columns(2)
        if confirm_col.button("Confirm sale", type="primary"):
            try:
                transaction_id, duplicate = create_sale(
                    [{"product_id": product["id"], "quantity": pending["quantity"]}],
                    idempotency_key=pending["idempotency_key"],
                    db_path=db_path,
                )
                _append_message(
                    "assistant",
                    f"Sale recorded{ ' (already saved)' if duplicate else ''}! "
                    f"Transaction **{transaction_id}** · {format_inr(total)}. "
                    "Inventory has been updated.",
                )
                st.session_state.whatsapp_pending_sale = None
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        if cancel_col.button("Cancel"):
            _append_message("assistant", "Okay, I cancelled that sale. No stock was changed.")
            st.session_state.whatsapp_pending_sale = None
            st.rerun()

    message_text = st.chat_input(
        "Message your shop assistant…",
        disabled=st.session_state.whatsapp_pending_sale is not None,
    )
    if message_text:
        _append_message("user", message_text)
        try:
            parsed = parse_sale_message(message_text)
            product = find_product(parsed, list_products(db_path))
            total = calculate_line_total_paise(product["price_paise"], parsed["quantity"])
            st.session_state.whatsapp_pending_sale = {
                "product": dict(product),
                "quantity": parsed["quantity"],
                "total_paise": total,
                "idempotency_key": secrets.token_urlsafe(24),
            }
            _append_message(
                "assistant",
                f"I found **{product['name']}**. {parsed['quantity']:g} {product['unit']} "
                f"comes to **{format_inr(total)}**. Please confirm below.",
            )
        except ValueError as exc:
            _append_message("assistant", str(exc))
        st.rerun()
