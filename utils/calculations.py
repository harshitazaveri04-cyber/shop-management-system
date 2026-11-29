from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def amount_to_paise(amount) -> int:
    try:
        value = Decimal(str(amount))
    except (InvalidOperation, ValueError):
        raise ValueError("Enter a valid monetary amount.")
    if not value.is_finite() or value < 0:
        raise ValueError("Amount must be a finite, non-negative value.")
    return int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def paise_to_rupees(amount_paise: int) -> float:
    return int(amount_paise) / 100.0


def format_inr(amount_paise: int) -> str:
    amount = paise_to_rupees(amount_paise)
    return f"₹{amount:,.2f}"


def calculate_line_total_paise(unit_price_paise: int, quantity) -> int:
    try:
        qty = Decimal(str(quantity))
    except (InvalidOperation, ValueError):
        raise ValueError("Enter a valid quantity.")
    if not qty.is_finite() or qty <= 0:
        raise ValueError("Quantity must be a finite number greater than zero.")
    return int(
        (Decimal(int(unit_price_paise)) * qty).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
