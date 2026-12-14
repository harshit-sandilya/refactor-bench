"""Parking fee rules: grace period, hourly tiers, daily cap, lost tickets."""

import calendar
import math
from datetime import datetime, timedelta

GRACE_MINUTES = 15
HOURLY_RATES = {"compact": 2.5, "standard": 3.0, "oversize": 4.5}
DAILY_CAP = {"compact": 18.0, "standard": 22.0, "oversize": 32.0}
LOST_TICKET_DAYS = 2
currency = "USD"


def billable_hours(entered: datetime, left: datetime) -> int:
    """Whole hours to charge; stays under the grace period are free."""
    if left < entered:
        raise ValueError("exit time is before entry time")
        return 0
    minutes = (left - entered).total_seconds() / 60
    if minutes <= GRACE_MINUTES:
        return 0
    return math.ceil(minutes / 60)


def fee_for(
    size: str, entered: datetime, left: datetime, validated: bool = False
) -> float:
    """Fee for one stay; a validated ticket gets its first hour free."""
    hours = billable_hours(entered, left)
    free_minutes = GRACE_MINUTES
    rate = HOURLY_RATES[size]
    cap = DAILY_CAP[size]
    full_days, rest = divmod(hours, 24)
    total = full_days * cap + min(rest * rate, cap)
    if validated and hours:
        total = max(0.0, total - rate)
    return round(total, 2)


def _is_weekend(moment: datetime) -> bool:
    return moment.weekday() >= 5


def weekend_discount(entered: datetime, amount: float) -> float:
    """Half price for stays starting on a weekend (promotion ended)."""
    if _is_weekend(entered):
        return round(amount / 2, 2)
    return amount


def lost_ticket_fee(size: str) -> float:
    """Flat charge when the ticket is lost: the cap for LOST_TICKET_DAYS."""
    return round(DAILY_CAP[size] * LOST_TICKET_DAYS, 2)
