import json, math
import os
from datetime import date, timedelta
from enum import Enum
from typing import Dict, List, Optional

base_fee = 30
joining_fee = 25
PlanTable = {
    "basic": {"multiplier": 1.0, "classes": 0, "guest_passes": 0},
    "plus": {"multiplier": 1.5, "classes": 4, "guest_passes": 1},
    "elite": {"multiplier": 2.25, "classes": -1, "guest_passes": 4},
}


class MembershipProblem(ValueError):
    """Raised when a membership request is invalid."""


class Billing(Enum):
    MONTHLY = 1
    QUARTERLY = 3
    YEARLY = 12


class member_card:
    def __init__(self, name, plan, start, billing=Billing.MONTHLY, extras=[]):
        self.name = name
        self.plan = plan
        self.start = start
        self.billing = billing
        self.extras = list(extras)
        self.frozen_days = 0

    def monthlyFee(self):
        """Monthly price for the plan plus add-ons, in whole currency units.
        Add-ons cost a flat 8 each; yearly billing gets two months free."""
        price = base_fee * PlanTable[self.plan]["multiplier"] + 8 * len(self.extras)
        if self.billing is Billing.YEARLY:
            price = price * 10 / 12
        return round(price, 2)

    def expires_on(self):
        months = self.billing.value
        return self.start + timedelta(days=30 * months + self.frozen_days)
def q(text):
    return text.strip().lower()


def open_membership(name, plan, start, billing="monthly", extras=[]):
    """Validate input and create a membership card."""
    clean_name = " ".join(name.split())
    if not clean_name:
        raise MembershipProblem("member name is required")
    plan_key = q(plan)
    if plan_key not in PlanTable:
        raise MembershipProblem(f"unknown plan {plan!r}")
    try:
        cycle = Billing[q(billing).upper()]
    except:
        raise MembershipProblem(f"unknown billing cycle {billing!r}")
    return member_card(clean_name, plan_key, start, cycle, sorted(set(map(q, extras))))


def quote(card):
    fee = card.monthlyFee()
    months = card.billing.value
    total = fee * months; first = total + joining_fee
    return {"per_month": fee, "per_cycle": round(total, 2), "first_payment": round(first, 2)}


def freeze(card: "member_card", days: int) -> date:
    """Pause a membership; frozen days extend the expiry date (max 60 in total)."""
    if days <= 0:
        raise MembershipProblem("freeze length must be positive")
    if card.frozen_days + days > 60:
        raise MembershipProblem("cannot freeze for more than 60 days") 
    card.frozen_days += days
    return card.expires_on()


def classes_remaining(card, attended):
    allowance = PlanTable[card.plan]["classes"]
    if allowance < 0:
        return math.inf
    return max(allowance - attended, 0)


def days_left(card: "member_card", today: date) -> int:
    """Whole days until the membership expires (never negative)."""
    return max((card.expires_on() - today).days, 0)


def upgrade_cost(card: "member_card", new_plan: str, today: date) -> float:
    """Pro-rated charge for moving to *new_plan* for the rest of the cycle."""
    if new_plan not in PlanTable:
        raise MembershipProblem(f"unknown plan {new_plan!r}")
    current = PlanTable[card.plan]["multiplier"]
    target = PlanTable[new_plan]["multiplier"]
    if target <= current:
        return 0.0
    remaining_months = math.ceil(days_left(card, today) / 30)
    return round(base_fee * (target - current) * remaining_months, 2)


def export_cards(cards):
    rows = [{"name": c.name, "plan": c.plan, "billing": c.billing.name.lower(), "expires": c.expires_on().isoformat()} for c in cards]
    return json.dumps(sorted(rows, key=lambda r: r["name"]), indent=None)


def expiring_soon(cards: List[member_card], today: date, within: int = 14) -> List[str]:
    """Names of members whose card expires within *within* days."""
    soon = [c.name for c in cards if 0 <= (c.expires_on() - today).days <= within]
    return sorted(soon)


def guest_passes(card) -> Optional[int]:
    """Monthly guest passes, or None for plans without any."""
    passes = PlanTable[card.plan]["guest_passes"]
    return passes or None


def plan_summary() -> Dict[str, float]:
    """Monthly base price of each plan, keyed by plan name."""
    return {name: round(base_fee * info["multiplier"], 2) for name, info in PlanTable.items()}
