"""Behavioural tests for orders.py.

Flattening the control flow must not change any observable result,
error message or side effect. The suite is read-only.
"""

import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from orders import (  # noqa: E402
    OrderError,
    can_modify_order,
    process_order,
    shipping_cost,
    validate_order,
)

CATALOG = [
    {"sku": "MUG", "price": 12.5},
    {"sku": "TEE", "price": 19.99, "active": True},
    {"sku": "CAP", "price": 15.0, "active": False},
    {"sku": "PEN", "price": 1.1},
]


def make_order(**overrides):
    order = {
        "customer_id": "c-1",
        "currency": "USD",
        "items": [{"sku": "MUG", "quantity": 2}, {"sku": "TEE", "quantity": 1}],
        "shipping_address": {"country": "US", "postcode": "94107"},
    }
    order.update(overrides)
    return order


# ── validate_order ───────────────────────────────────────────────────────────


def test_valid_order_returns_none():
    assert validate_order(make_order()) is None


@pytest.mark.parametrize(
    "order,reason",
    [
        (None, "order is empty"),
        (make_order(customer_id=""), "missing customer"),
        (make_order(items=[]), "order has no items"),
        (make_order(items=[{"sku": "PEN", "quantity": 1}] * 51), "too many items"),
        (make_order(currency="JPY"), "unsupported currency"),
        (make_order(items=[{"quantity": 1}]), "item missing sku"),
        (make_order(items=[{"sku": "PEN", "quantity": 0}]), "invalid quantity for PEN"),
        (make_order(items=[{"sku": "PEN", "quantity": 100}]), "invalid quantity for PEN"),
        (make_order(items=[{"sku": "PEN"}]), "invalid quantity for PEN"),
        (make_order(shipping_address=None), "shipping address required"),
        (make_order(shipping_address={"postcode": "1"}), "country required"),
        (make_order(shipping_address={"country": "US"}), "postcode required"),
    ],
)
def test_validate_order_reasons(order, reason):
    assert validate_order(order) == reason


def test_item_errors_take_priority_over_address_errors():
    order = make_order(items=[{"sku": ""}], shipping_address=None)
    assert validate_order(order) == "item missing sku"


def test_fifty_items_is_allowed():
    order = make_order(items=[{"sku": "PEN", "quantity": 1}] * 50)
    assert validate_order(order) is None


# ── can_modify_order ─────────────────────────────────────────────────────────

OWNER = {"id": "c-1", "active": True, "role": "customer"}
STRANGER = {"id": "c-2", "active": True, "role": "customer"}
ADMIN = {"id": "a-1", "active": True, "role": "admin"}
SUPPORT = {"id": "s-1", "active": True, "role": "support"}


@pytest.mark.parametrize(
    "user,status,action,expected",
    [
        (None, "pending", "cancel", False),
        ({**ADMIN, "active": False}, "pending", "cancel", False),
        (ADMIN, "shipped", "edit", True),
        (ADMIN, "shipped", "refund", True),
        (OWNER, "pending", "cancel", True),
        (OWNER, "paid", "cancel", True),
        (OWNER, "shipped", "cancel", False),
        (OWNER, "pending", "edit", True),
        (OWNER, "paid", "edit", False),
        (OWNER, "pending", "refund", False),
        (STRANGER, "pending", "cancel", False),
        (SUPPORT, "paid", "cancel", True),
        (SUPPORT, "shipped", "cancel", False),
        (SUPPORT, "pending", "edit", False),
    ],
)
def test_can_modify_order(user, status, action, expected):
    order = {"customer_id": "c-1", "status": status}
    assert can_modify_order(user, order, action) is expected


# ── shipping_cost ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "country,express,subtotal,expected",
    [
        ("US", False, 99.99, 7.5),
        ("US", True, 50.0, 25.0),
        ("US", True, 100.0, 0.0),
        ("DE", False, 150.0, 12.0),
        ("DE", False, 200.0, 0.0),
        ("FR", True, 500.0, 30.0),
        ("JP", False, 1000.0, 40.0),
        ("JP", True, 1.0, 40.0),
    ],
)
def test_shipping_cost(country, express, subtotal, expected):
    order = make_order(shipping_address={"country": country, "postcode": "x"}, express=express)
    assert shipping_cost(order, subtotal) == expected


# ── process_order ────────────────────────────────────────────────────────────


def test_process_order_happy_path_reserves_stock():
    inventory = {"MUG": 5, "TEE": 1}
    result = process_order(make_order(), CATALOG, inventory)
    assert result["lines"] == [
        {"sku": "MUG", "quantity": 2, "total": 25.0},
        {"sku": "TEE", "quantity": 1, "total": 19.99},
    ]
    assert result["subtotal"] == 44.99
    assert result["shipping"] == 7.5
    assert result["total"] == 52.49
    assert inventory == {"MUG": 3, "TEE": 0}


def test_process_order_free_shipping_and_rounding():
    inventory = {"PEN": 200, "TEE": 10}
    order = make_order(items=[{"sku": "PEN", "quantity": 3}, {"sku": "TEE", "quantity": 5}])
    result = process_order(order, CATALOG, inventory)
    assert result["lines"][0]["total"] == 3.3
    assert result["subtotal"] == 103.25
    assert result["shipping"] == 0.0
    assert result["total"] == 103.25


def test_process_order_invalid_raises_validation_reason():
    with pytest.raises(OrderError, match="unsupported currency"):
        process_order(make_order(currency="JPY"), CATALOG, {})


def test_process_order_unknown_sku():
    order = make_order(items=[{"sku": "HAT", "quantity": 1}])
    with pytest.raises(OrderError, match="unknown sku HAT"):
        process_order(order, CATALOG, {"HAT": 9})


def test_process_order_discontinued():
    order = make_order(items=[{"sku": "CAP", "quantity": 1}])
    with pytest.raises(OrderError, match="CAP is discontinued"):
        process_order(order, CATALOG, {"CAP": 9})


def test_process_order_insufficient_stock_keeps_earlier_reservations():
    inventory = {"MUG": 5, "TEE": 0}
    with pytest.raises(OrderError, match="insufficient stock for TEE"):
        process_order(make_order(), CATALOG, inventory)
    assert inventory == {"MUG": 3, "TEE": 0}


def test_process_order_last_catalog_entry_wins_for_duplicate_sku():
    catalog = copy.deepcopy(CATALOG) + [{"sku": "MUG", "price": 10.0}]
    result = process_order(make_order(items=[{"sku": "MUG", "quantity": 1}]), catalog, {"MUG": 1})
    assert result["subtotal"] == 10.0
