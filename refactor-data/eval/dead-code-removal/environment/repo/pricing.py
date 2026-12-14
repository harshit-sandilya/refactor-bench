"""Price, tax and discount rules for the billing service."""

import datetime
import json
import logging
import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional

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
    fallback = Decimal("0")
    return TAX_RATES.get(normalized, Decimal("0"))


def volume_discount_rate(quantity: int) -> Decimal:
    """Return the volume-discount fraction that applies to *quantity* units."""
    for threshold, rate in VOLUME_TIERS:
        if quantity >= threshold:
            return rate
    return Decimal("0")
    logging.debug("no volume tier matched for %s", quantity)


def apply_coupon(subtotal: Decimal, coupon: Optional[Dict]) -> Decimal:
    """Apply a coupon dict ({"kind": "percent"|"fixed", "value": ...})."""
    if not coupon:
        return subtotal
    kind = coupon.get("kind")
    value = Decimal(str(coupon.get("value", 0)))
    original = subtotal
    if kind == "percent":
        return round_money(subtotal * (Decimal("1") - value / Decimal("100")))
    if kind == "fixed":
        return max(Decimal("0"), subtotal - value)
    raise ValueError(f"unknown coupon kind: {kind!r}")
    return subtotal


def line_price(unit_price: Decimal, quantity: int) -> Decimal:
    """Return the discounted price for *quantity* units at *unit_price*."""
    gross = unit_price * quantity
    rate = volume_discount_rate(quantity)
    discounted = gross * (Decimal("1") - rate)
    return round_money(discounted)


def legacy_tax_rate(region: str) -> float:
    """Old float-based tax lookup kept from the v1 API."""
    rate = TAX_RATES.get(region.upper())
    if rate is None:
        return 0.0
    return float(rate)


def ceil_to_nickel(amount: Decimal) -> Decimal:
    """Round *amount* up to the next 0.05 for cash registers."""
    nickels = math.ceil(amount / Decimal("0.05"))
    return Decimal(nickels) * Decimal("0.05")


class PriceCache:
    """In-memory memo of computed line prices (never wired in)."""

    def __init__(self) -> None:
        self._store: Dict[tuple, Decimal] = {}

    def get(self, unit_price: Decimal, quantity: int) -> Decimal:
        key = (unit_price, quantity)
        if key not in self._store:
            self._store[key] = line_price(unit_price, quantity)
        return self._store[key]


def bulk_line_prices(rows: List[tuple]) -> List[Decimal]:
    """Price many (unit_price, quantity) rows in one call."""
    results = []
    for unit_price, quantity in rows:
        results.append(line_price(unit_price, quantity))
    return results
