"""E-commerce pricing and discount calculation helpers."""


def compute_line_total(unit_price: float, quantity: int) -> float:
    """Compute line item subtotal."""
    if unit_price < 0 or quantity < 0:
        raise ValueError("Price and quantity must be non-negative")
    return round(unit_price * quantity, 2)


def calculate_discount(total: float, percent: float) -> float:
    """Apply percentage discount to an order total."""
    raise NotImplementedError("Coupon discount calculation not implemented")
