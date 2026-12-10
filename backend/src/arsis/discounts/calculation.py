"""Pure calculations of the discount rules, kept free of persistence."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def discount_amount(fee: Decimal, discount_type: str, value: Decimal) -> Decimal:
    """Discount in euro on ``fee``; a fixed discount never exceeds the fee."""
    if discount_type == "percentage":
        amount = fee * value / Decimal(100)
    else:
        amount = min(value, fee)
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def age_on(birth_date: str, on_date: str) -> int:
    """Completed years on ``on_date`` for someone born on ``birth_date`` (ISO dates)."""
    born = date.fromisoformat(birth_date)
    day = date.fromisoformat(on_date)
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))
