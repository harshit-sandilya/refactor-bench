"""Order intake for the web shop: validation, permissions and fulfilment."""

from typing import Any, Optional

MAX_ITEMS = 50
MAX_QUANTITY = 99
SUPPORTED_CURRENCIES = ("USD", "EUR", "GBP")
EU_COUNTRIES = ("DE", "FR", "NL", "IE", "ES", "IT")
FREE_SHIPPING_THRESHOLD = 100.0


class OrderError(Exception):
    """Raised when an order cannot be accepted or fulfilled."""


def validate_order(order: Optional[dict]) -> Optional[str]:
    """Checks an incoming order payload.

    Args:
        order: The raw order dict from the checkout API.

    Returns:
        None when the order is valid, otherwise a human-readable reason.
    """
    if order is not None:
        if order.get("customer_id"):
            items = order.get("items")
            if items:
                if len(items) <= MAX_ITEMS:
                    if order.get("currency") in SUPPORTED_CURRENCIES:
                        for item in items:
                            if not item.get("sku"):
                                return "item missing sku"
                            else:
                                qty = item.get("quantity", 0)
                                if qty <= 0 or qty > MAX_QUANTITY:
                                    return f"invalid quantity for {item['sku']}"
                        address = order.get("shipping_address")
                        if address:
                            if address.get("country"):
                                if address.get("postcode"):
                                    return None
                                else:
                                    return "postcode required"
                            else:
                                return "country required"
                        else:
                            return "shipping address required"
                    else:
                        return "unsupported currency"
                else:
                    return "too many items"
            else:
                return "order has no items"
        else:
            return "missing customer"
    else:
        return "order is empty"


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
    if user is not None:
        if user.get("active"):
            if user.get("role") == "admin":
                return True
            else:
                if order.get("customer_id") == user.get("id"):
                    if action == "cancel":
                        if order.get("status") in ("pending", "paid"):
                            return True
                        else:
                            return False
                    else:
                        if action == "edit":
                            if order.get("status") == "pending":
                                return True
                            else:
                                return False
                        else:
                            return False
                else:
                    if user.get("role") == "support":
                        if action == "cancel":
                            if order.get("status") != "shipped":
                                return True
                            else:
                                return False
                        else:
                            return False
                    else:
                        return False
        else:
            return False
    else:
        return False


def shipping_cost(order, subtotal):
    # US: free over the threshold. EU: free over twice the threshold unless
    # express. Everywhere else: flat rate.
    country = order["shipping_address"]["country"]
    if country == "US":
        if subtotal >= FREE_SHIPPING_THRESHOLD:
            return 0.0
        else:
            if order.get("express"):
                return 25.0
            else:
                return 7.5
    else:
        if country in EU_COUNTRIES:
            if order.get("express"):
                return 30.0
            else:
                if subtotal >= FREE_SHIPPING_THRESHOLD * 2:
                    return 0.0
                else:
                    return 12.0
        else:
            return 40.0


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
    if error is None:
        lines = []
        total = 0.0
        for item in order["items"]:
            sku = item["sku"]
            product = None
            for candidate in catalog:
                if candidate["sku"] == sku:
                    product = candidate
            if product is not None:
                if product.get("active", True):
                    stock = inventory.get(sku, 0)
                    if stock >= item["quantity"]:
                        inventory[sku] = stock - item["quantity"]
                        line_total = round(product["price"] * item["quantity"], 2)
                        total += line_total
                        lines.append(
                            {"sku": sku, "quantity": item["quantity"], "total": line_total}
                        )
                    else:
                        raise OrderError(f"insufficient stock for {sku}")
                else:
                    raise OrderError(f"{sku} is discontinued")
            else:
                raise OrderError(f"unknown sku {sku}")
        subtotal = round(total, 2)
        shipping = shipping_cost(order, subtotal)
        return {
            "lines": lines,
            "subtotal": subtotal,
            "shipping": shipping,
            "total": round(subtotal + shipping, 2),
        }
    else:
        raise OrderError(error)
