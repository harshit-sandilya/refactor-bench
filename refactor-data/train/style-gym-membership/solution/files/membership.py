"""Gym membership plans: sign-up, pricing quotes, freezes and upgrades."""

import enum
import json
import math
from datetime import date, timedelta
from typing import Dict, List, Optional, Union

BASE_FEE = 30
JOINING_FEE = 25
EXTRA_FEE = 8
MAX_FROZEN_DAYS = 60
PLAN_TABLE = {
    "basic": {"multiplier": 1.0, "classes": 0, "guest_passes": 0},
    "plus": {"multiplier": 1.5, "classes": 4, "guest_passes": 1},
    "elite": {"multiplier": 2.25, "classes": -1, "guest_passes": 4},
}


class MembershipError(ValueError):
    """Raised when a membership request is invalid."""


class Billing(enum.Enum):
    """Billing cycle; the value is the number of months per cycle."""

    MONTHLY = 1
    QUARTERLY = 3
    YEARLY = 12


class MemberCard:
    """A member's plan, billing cycle, add-ons and freeze balance."""

    def __init__(
        self,
        name: str,
        plan: str,
        start: date,
        billing: Billing = Billing.MONTHLY,
        extras: Optional[List[str]] = None,
    ) -> None:
        self.name = name
        self.plan = plan
        self.start = start
        self.billing = billing
        self.extras = list(extras or [])
        self.frozen_days = 0

    def monthly_fee(self) -> float:
        """Monthly price for the plan plus add-ons, in whole currency units.

        Add-ons cost a flat 8 each; yearly billing gets two months free.
        """
        multiplier = PLAN_TABLE[self.plan]["multiplier"]
        price = BASE_FEE * multiplier + EXTRA_FEE * len(self.extras)
        if self.billing is Billing.YEARLY:
            price = price * 10 / 12
        return round(price, 2)

    def expires_on(self) -> date:
        """Last day of the current cycle, pushed back by any frozen days."""
        months = self.billing.value
        return self.start + timedelta(days=30 * months + self.frozen_days)


def _normalise(text: str) -> str:
    return text.strip().lower()


def open_membership(
    name: str,
    plan: str,
    start: date,
    billing: str = "monthly",
    extras: Optional[List[str]] = None,
) -> MemberCard:
    """Validate input and create a membership card."""
    clean_name = " ".join(name.split())
    if not clean_name:
        raise MembershipError("member name is required")
    plan_key = _normalise(plan)
    if plan_key not in PLAN_TABLE:
        raise MembershipError(f"unknown plan {plan!r}")
    try:
        cycle = Billing[_normalise(billing).upper()]
    except KeyError as err:
        raise MembershipError(f"unknown billing cycle {billing!r}") from err
    clean_extras = sorted(set(map(_normalise, extras or [])))
    return MemberCard(clean_name, plan_key, start, cycle, clean_extras)


def quote(card: MemberCard) -> Dict[str, float]:
    """Price per month, per billing cycle and for the first payment."""
    fee = card.monthly_fee()
    months = card.billing.value
    total = fee * months
    first = total + JOINING_FEE
    return {
        "per_month": fee,
        "per_cycle": round(total, 2),
        "first_payment": round(first, 2),
    }


def freeze(card: MemberCard, days: int) -> date:
    """Pause a membership; frozen days extend the expiry date (max 60)."""
    if days <= 0:
        raise MembershipError("freeze length must be positive")
    if card.frozen_days + days > MAX_FROZEN_DAYS:
        raise MembershipError("cannot freeze for more than 60 days")
    card.frozen_days += days
    return card.expires_on()


def classes_remaining(card: MemberCard, attended: int) -> Union[int, float]:
    """Group classes left this month; infinity for unlimited plans."""
    allowance = PLAN_TABLE[card.plan]["classes"]
    if allowance < 0:
        return math.inf
    return max(allowance - attended, 0)


def days_left(card: MemberCard, today: date) -> int:
    """Whole days until the membership expires (never negative)."""
    return max((card.expires_on() - today).days, 0)


def upgrade_cost(card: MemberCard, new_plan: str, today: date) -> float:
    """Pro-rated charge for moving to *new_plan* for the rest of the cycle."""
    if new_plan not in PLAN_TABLE:
        raise MembershipError(f"unknown plan {new_plan!r}")
    current = PLAN_TABLE[card.plan]["multiplier"]
    target = PLAN_TABLE[new_plan]["multiplier"]
    if target <= current:
        return 0.0
    remaining_months = math.ceil(days_left(card, today) / 30)
    return round(BASE_FEE * (target - current) * remaining_months, 2)


def export_cards(cards: List[MemberCard]) -> str:
    """Serialise cards to a JSON list sorted by member name."""
    rows = [
        {
            "name": c.name,
            "plan": c.plan,
            "billing": c.billing.name.lower(),
            "expires": c.expires_on().isoformat(),
        }
        for c in cards
    ]
    return json.dumps(sorted(rows, key=lambda r: r["name"]), indent=None)


def expiring_soon(
    cards: List[MemberCard], today: date, within: int = 14
) -> List[str]:
    """Names of members whose card expires within *within* days."""
    soon = [
        c.name for c in cards if 0 <= (c.expires_on() - today).days <= within
    ]
    return sorted(soon)


def guest_passes(card: MemberCard) -> Optional[int]:
    """Monthly guest passes, or None for plans without any."""
    passes = PLAN_TABLE[card.plan]["guest_passes"]
    return passes or None


def plan_summary() -> Dict[str, float]:
    """Monthly base price of each plan, keyed by plan name."""
    return {
        name: round(BASE_FEE * info["multiplier"], 2)
        for name, info in PLAN_TABLE.items()
    }
