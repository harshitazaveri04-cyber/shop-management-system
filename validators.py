import math
from decimal import Decimal, InvalidOperation


def validate_quantity(value, label: str = "Quantity", allow_zero: bool = False) -> float:
    try:
        quantity = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a valid number.")
    if not math.isfinite(quantity) or quantity < 0 or (quantity == 0 and not allow_zero):
        expectation = "zero or greater" if allow_zero else "greater than zero"
        raise ValueError(f"{label} must be {expectation}.")
    return quantity


def validate_money_paise(
    amount_paise: int, label: str = "Amount", allow_zero: bool = False
) -> int:
    try:
        amount = int(amount_paise)
        decimal_value = Decimal(str(amount_paise))
    except (TypeError, ValueError, InvalidOperation):
        raise ValueError(f"{label} must be a valid amount.")
    if not decimal_value.is_finite() or decimal_value != amount:
        raise ValueError(f"{label} must be a valid amount in paise.")
    if amount < 0 or (amount == 0 and not allow_zero):
        expectation = "zero or greater" if allow_zero else "greater than zero"
        raise ValueError(f"{label} must be {expectation}.")
    return amount
