"""Behavioural tests for the billing modules (pricing.py, invoices.py).

The suite pins the public API used by the rest of the service. It is
read-only: the agent may not modify this file.
"""

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from invoices import Invoice, LineItem, build_invoice, render_text  # noqa: E402
from pricing import (  # noqa: E402
    apply_coupon,
    line_price,
    round_money,
    tax_rate_for,
    volume_discount_rate,
)


# ── pricing ──────────────────────────────────────────────────────────────────


def test_round_money_half_up():
    assert round_money(Decimal("1.005")) == Decimal("1.01")
    assert round_money(Decimal("2.344")) == Decimal("2.34")


def test_tax_rate_known_region_case_insensitive():
    assert tax_rate_for(" us-ca ") == Decimal("0.0725")
    assert tax_rate_for("DE") == Decimal("0.19")


def test_tax_rate_unknown_region_is_zero():
    assert tax_rate_for("XX") == Decimal("0")


@pytest.mark.parametrize(
    "qty,expected",
    [(1, "0"), (9, "0"), (10, "0.05"), (49, "0.05"), (50, "0.10"), (100, "0.15"), (500, "0.15")],
)
def test_volume_discount_tiers(qty, expected):
    assert volume_discount_rate(qty) == Decimal(expected)


def test_apply_coupon_none_returns_subtotal():
    assert apply_coupon(Decimal("10.00"), None) == Decimal("10.00")
    assert apply_coupon(Decimal("10.00"), {}) == Decimal("10.00")


def test_apply_coupon_percent():
    assert apply_coupon(Decimal("80.00"), {"kind": "percent", "value": 25}) == Decimal("60.00")


def test_apply_coupon_fixed_never_negative():
    assert apply_coupon(Decimal("5.00"), {"kind": "fixed", "value": 3}) == Decimal("2.00")
    assert apply_coupon(Decimal("5.00"), {"kind": "fixed", "value": 30}) == Decimal("0")


def test_apply_coupon_unknown_kind_raises():
    with pytest.raises(ValueError):
        apply_coupon(Decimal("5.00"), {"kind": "bogus", "value": 1})


def test_line_price_applies_volume_discount():
    assert line_price(Decimal("2.00"), 5) == Decimal("10.00")
    assert line_price(Decimal("2.00"), 10) == Decimal("19.00")
    assert line_price(Decimal("1.00"), 100) == Decimal("85.00")


# ── invoices ─────────────────────────────────────────────────────────────────


def _rows():
    return [
        {"sku": "A-1", "desc": "Widget", "price": "2.50", "qty": 4},
        {"sku": "B-2", "desc": "Gadget", "price": "10", "qty": 10},
        {"sku": "A-1", "desc": "Widget", "price": "2.50", "qty": 2},
        {"sku": "C-3", "price": "99", "qty": 0},
    ]


def test_build_invoice_merges_repeated_skus_and_skips_zero_qty():
    inv = build_invoice("INV-1", "Acme", "US-CA", _rows())
    assert [i.sku for i in inv.items] == ["A-1", "B-2"]
    assert inv.items[0].quantity == 6
    assert inv.items[1].description == "Gadget"


def test_line_item_total():
    item = LineItem(sku="X", description="", unit_price=Decimal("3.00"), quantity=10)
    assert item.total == Decimal("28.50")


def test_invoice_subtotal_tax_total():
    inv = build_invoice("INV-2", "Acme", "US-CA", _rows())
    assert inv.subtotal() == Decimal("110.00")
    assert inv.tax() == Decimal("7.98")
    assert inv.grand_total() == Decimal("117.98")


def test_invoice_with_percent_coupon():
    inv = build_invoice("INV-3", "Acme", "DE", _rows(), coupon={"kind": "percent", "value": 10})
    assert inv.subtotal() == Decimal("99.00")
    assert inv.tax() == Decimal("18.81")


def test_invoice_untaxed_region():
    inv = build_invoice("INV-4", "Acme", "US-OR", _rows())
    assert inv.tax() == Decimal("0.00")
    assert inv.grand_total() == inv.subtotal()


def test_empty_invoice_totals_zero():
    inv = Invoice(number="INV-5", customer="Nobody", region="GB")
    assert inv.subtotal() == Decimal("0.00")
    assert inv.grand_total() == Decimal("0.00")


def test_render_text_layout():
    inv = build_invoice("INV-6", "Acme", "US-NY", _rows()[:2])
    text = render_text(inv)
    lines = text.splitlines()
    assert lines[0] == "Invoice INV-6 for Acme"
    assert lines[1] == "-" * len(lines[0])
    assert lines[2] == "4 x A-1  10.00"
    assert lines[3] == "10 x B-2  95.00"
    assert lines[-3:] == ["Subtotal: 105.00", "Tax: 4.20", "Total: 109.20"]
