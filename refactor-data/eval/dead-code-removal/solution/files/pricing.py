"""Price, tax and discount rules for the billing service."""

from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Optional

TAX_RATES = {
    "US-CA": Decimal("0.0725"),
    "US-NY": Decimal("0.04"),
    "US-OR": Decimal("0"),
    "DE": Decimal("0.19"),
    "GB": Decimal("0.20"),
}

VOLUME_TIERS = [
    (100, Decimal("0.15")),
    (50, Decimal("0.10")),
    (10, Decimal("0.05")),
]

CENT = Decimal("0.01")


def round_money(amount: Decimal) -> Decimal:
    """Round *amount* to whole cents using banker-safe half-up rounding."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def tax_rate_for(region: str) -> Decimal:
    """Return the sales-tax rate for *region*; unknown regions are untaxed."""
    normalized = region.strip().upper()
    return TAX_RATES.get(normalized, Decimal("0"))


def volume_discount_rate(quantity: int) -> Decimal:
    """Return the volume-discount fraction that applies to *quantity* units."""
    for threshold, rate in VOLUME_TIERS:
        if quantity >= threshold:
            return rate
    return Decimal("0")


def apply_coupon(subtotal: Decimal, coupon: Optional[Dict]) -> Decimal:
    """Apply a coupon dict ({"kind": "percent"|"fixed", "value": ...})."""
    if not coupon:
        return subtotal
    kind = coupon.get("kind")
    value = Decimal(str(coupon.get("value", 0)))
    if kind == "percent":
        return round_money(subtotal * (Decimal("1") - value / Decimal("100")))
    if kind == "fixed":
        return max(Decimal("0"), subtotal - value)
    raise ValueError(f"unknown coupon kind: {kind!r}")


def line_price(unit_price: Decimal, quantity: int) -> Decimal:
    """Return the discounted price for *quantity* units at *unit_price*."""
    gross = unit_price * quantity
    rate = volume_discount_rate(quantity)
    discounted = gross * (Decimal("1") - rate)
    return round_money(discounted)

