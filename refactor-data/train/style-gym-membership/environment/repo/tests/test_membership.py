"""Behavioural tests for membership.py (read-only)."""

import json
import math
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import membership as gym  # noqa: E402

JAN = date(2025, 1, 1)


def test_open_membership_normalises_input():
    card = gym.open_membership("  Rosa   Diaz ", " PLUS ", JAN, "Quarterly", ["Sauna", "locker", "sauna "])
    assert card.name == "Rosa Diaz"
    assert card.plan == "plus"
    assert card.billing.name == "QUARTERLY"
    assert card.extras == ["locker", "sauna"]
    assert card.frozen_days == 0


def test_open_membership_defaults():
    card = gym.open_membership("Al", "basic", JAN)
    assert card.billing.value == 1
    assert card.extras == []


def test_cards_do_not_share_extras():
    first = gym.open_membership("A", "basic", JAN)
    first.extras.append("towel")
    assert gym.open_membership("B", "basic", JAN).extras == []


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"name": "   ", "plan": "basic"}, "member name is required"),
        ({"name": "Al", "plan": "gold"}, "unknown plan 'gold'"),
        ({"name": "Al", "plan": "basic", "billing": "weekly"}, "unknown billing cycle 'weekly'"),
    ],
)
def test_open_membership_rejects(kwargs, message):
    with pytest.raises(ValueError, match=message):
        gym.open_membership(start=JAN, **kwargs)


def test_quote_monthly_basic():
    card = gym.open_membership("Al", "basic", JAN)
    assert gym.quote(card) == {"per_month": 30.0, "per_cycle": 30.0, "first_payment": 55.0}


def test_quote_quarterly_with_extras():
    card = gym.open_membership("Al", "plus", JAN, "quarterly", ["sauna", "towel"])
    assert gym.quote(card) == {"per_month": 61.0, "per_cycle": 183.0, "first_payment": 208.0}


def test_quote_yearly_discount():
    card = gym.open_membership("Al", "elite", JAN, "yearly")
    assert gym.quote(card) == {"per_month": 56.25, "per_cycle": 675.0, "first_payment": 700.0}


def test_freeze_extends_expiry():
    card = gym.open_membership("Al", "basic", JAN)
    assert gym.freeze(card, 10) == date(2025, 2, 10)
    assert gym.freeze(card, 50) == date(2025, 4, 1)


def test_freeze_limits():
    card = gym.open_membership("Al", "basic", JAN)
    with pytest.raises(ValueError, match="must be positive"):
        gym.freeze(card, 0)
    gym.freeze(card, 45)
    with pytest.raises(ValueError, match="more than 60 days"):
        gym.freeze(card, 16)
    assert card.frozen_days == 45


def test_classes_remaining():
    plus = gym.open_membership("Al", "plus", JAN)
    assert gym.classes_remaining(plus, 1) == 3
    assert gym.classes_remaining(plus, 9) == 0
    assert gym.classes_remaining(gym.open_membership("B", "elite", JAN), 50) == math.inf
    assert gym.classes_remaining(gym.open_membership("C", "basic", JAN), 0) == 0


def test_days_left():
    card = gym.open_membership("Al", "basic", JAN, "quarterly")
    assert gym.days_left(card, date(2025, 3, 1)) == 31
    assert gym.days_left(card, date(2026, 1, 1)) == 0


def test_upgrade_cost():
    card = gym.open_membership("Al", "basic", JAN, "quarterly")
    assert gym.upgrade_cost(card, "elite", date(2025, 2, 15)) == 75.0
    assert gym.upgrade_cost(card, "basic", date(2025, 2, 15)) == 0.0
    with pytest.raises(ValueError, match="unknown plan"):
        gym.upgrade_cost(card, "mega", JAN)


def test_export_cards_sorted_json():
    cards = [
        gym.open_membership("Zed", "plus", JAN, "yearly"),
        gym.open_membership("Amy", "basic", JAN),
    ]
    rows = json.loads(gym.export_cards(cards))
    assert rows == [
        {"name": "Amy", "plan": "basic", "billing": "monthly", "expires": "2025-01-31"},
        {"name": "Zed", "plan": "plus", "billing": "yearly", "expires": "2025-12-27"},
    ]


def test_expiring_soon():
    cards = [
        gym.open_membership("Zed", "basic", JAN),
        gym.open_membership("Amy", "basic", date(2025, 1, 8)),
        gym.open_membership("Bo", "basic", JAN, "yearly"),
    ]
    assert gym.expiring_soon(cards, date(2025, 1, 25)) == ["Amy", "Zed"]
    assert gym.expiring_soon(cards, date(2025, 1, 25), within=6) == ["Zed"]


def test_guest_passes():
    assert gym.guest_passes(gym.open_membership("A", "basic", JAN)) is None
    assert gym.guest_passes(gym.open_membership("A", "elite", JAN)) == 4


def test_plan_summary():
    assert gym.plan_summary() == {"basic": 30.0, "plus": 45.0, "elite": 67.5}
