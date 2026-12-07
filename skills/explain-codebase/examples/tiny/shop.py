"""A tiny shop: the example codebase the example spec explains."""

from dataclasses import dataclass


@dataclass
class Order:
    items: dict[str, int]  # sku -> quantity
    email: str


PRICES = {"tea": 450, "mug": 1200}  # pence


def price(order: Order) -> int:
    """Total in pence. Unknown items are refused."""
    return sum(PRICES[sku] * qty for sku, qty in order.items.items())


def checkout(order: Order, gateway, store, mailer) -> str:
    """Charge the customer, keep a receipt, and email it."""
    total = price(order)
    if total == 0:
        raise ValueError("empty order")
    payment_id = gateway.charge(order.email, total)
    receipt = {"payment": payment_id, "total": total, "items": order.items}
    store.save("receipts", payment_id, receipt)
    mailer.send(order.email, f"Thanks! You paid £{total / 100:.2f}.")
    return payment_id
