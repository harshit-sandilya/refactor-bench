"""Order intake for the web shop: validation, permissions and fulfilment."""

from typing import Any, Optional

MAX_ITEMS = 50
MAX_QUANTITY = 99
SUPPORTED_CURRENCIES = ("USD", "EUR", "GBP")
EU_COUNTRIES = ("DE", "FR", "NL", "IE", "ES", "IT")
FREE_SHIPPING_THRESHOLD = 100.0
_OWNER_ALLOWED_STATUSES = {
    "cancel": ("pending", "paid"),
    "edit": ("pending",),
}


class OrderError(Exception):
    """Raised when an order cannot be accepted or fulfilled."""


def validate_order(order: Optional[dict]) -> Optional[str]:
    """Checks an incoming order payload.

    Args:
        order: The raw order dict from the checkout API.

    Returns:
        None when the order is valid, otherwise a human-readable reason.
    """
    if order is None:
        return "order is empty"
    if not order.get("customer_id"):
        return "missing customer"
    items = order.get("items")
    if not items:
        return "order has no items"
    if len(items) > MAX_ITEMS:
        return "too many items"
    if order.get("currency") not in SUPPORTED_CURRENCIES:
        return "unsupported currency"
    return check_items(items) or check_address(
        order.get("shipping_address")
    )


def check_items(items: list[dict]) -> Optional[str]:
    """Returns the first per-item problem, or None if all items are valid."""
    for item in items:
        if not item.get("sku"):
            return "item missing sku"
        qty = item.get("quantity", 0)
        if qty <= 0 or qty > MAX_QUANTITY:
            return f"invalid quantity for {item['sku']}"
    return None


def check_address(address: Optional[dict]) -> Optional[str]:
    """Returns the shipping-address problem, or None if it is complete."""
    if not address:
        return "shipping address required"
    if not address.get("country"):
        return "country required"
    if not address.get("postcode"):
        return "postcode required"
    return None


def can_modify_order(user: Optional[dict], order: dict, action: str) -> bool:
    """Decides whether *user* may perform *action* on *order*.

    Admins may do anything. Owners may cancel pending or paid orders and
    edit pending ones. Support staff may cancel anything not yet shipped.

    Args:
        user: The acting user, or None for anonymous requests.
        order: The order being modified.
        action: Either "cancel" or "edit".

    Returns:
        True if the action is permitted.
    """
    if user is None or not user.get("active"):
        return False
    if user.get("role") == "admin":
        return True
    status = order.get("status")
    if order.get("customer_id") == user.get("id"):
        return status in _OWNER_ALLOWED_STATUSES.get(action, ())
    if user.get("role") == "support":
        return action == "cancel" and status != "shipped"
    return False


def shipping_cost(order: dict, subtotal: float) -> float:
    """Computes the shipping charge for a validated order.

    Args:
        order: A validated order dict.
        subtotal: The order subtotal in the order currency.

    Returns:
        The shipping charge.
    """
    country = order["shipping_address"]["country"]
    express = bool(order.get("express"))
    if country == "US":
        if subtotal >= FREE_SHIPPING_THRESHOLD:
            return 0.0
        return 25.0 if express else 7.5
    if country not in EU_COUNTRIES:
        return 40.0
    if express:
        return 30.0
    if subtotal >= FREE_SHIPPING_THRESHOLD * 2:
        return 0.0
    return 12.0


def process_order(
    order: dict, catalog: list[dict], inventory: dict[str, int]
) -> dict[str, Any]:
    """Validates, prices and reserves stock for an order.

    Stock is decremented in *inventory* item by item as lines are priced.

    Args:
        order: The raw order dict.
        catalog: Product records with "sku", "price" and optional "active".
        inventory: Mapping of SKU to units on hand, mutated in place.

    Returns:
        A dict with the priced lines, subtotal, shipping and total.

    Raises:
        OrderError: If the order is invalid or cannot be fulfilled.
    """
    error = validate_order(order)
    if error is not None:
        raise OrderError(error)
    products = {product["sku"]: product for product in catalog}
    lines = [
        reserve_line(item, products.get(item["sku"]), inventory)
        for item in order["items"]
    ]
    subtotal = round(sum(line["total"] for line in lines), 2)
    shipping = shipping_cost(order, subtotal)
    return {
        "lines": lines,
        "subtotal": subtotal,
        "shipping": shipping,
        "total": round(subtotal + shipping, 2),
    }


def reserve_line(
    item: dict, product: Optional[dict], inventory: dict[str, int]
) -> dict[str, Any]:
    """Prices one order item and decrements its stock.

    Args:
        item: An order item with "sku" and "quantity".
        product: The catalog record for the item's SKU, or None if unknown.
        inventory: Mapping of SKU to units on hand, mutated in place.

    Returns:
        The priced line with "sku", "quantity" and "total".

    Raises:
        OrderError: If the SKU is unknown, discontinued or out of stock.
    """
    sku = item["sku"]
    quantity = item["quantity"]
    if product is None:
        raise OrderError(f"unknown sku {sku}")
    if not product.get("active", True):
        raise OrderError(f"{sku} is discontinued")
    stock = inventory.get(sku, 0)
    if stock < quantity:
        raise OrderError(f"insufficient stock for {sku}")
    inventory[sku] = stock - quantity
    line_total = round(product["price"] * quantity, 2)
    return {"sku": sku, "quantity": quantity, "total": line_total}
