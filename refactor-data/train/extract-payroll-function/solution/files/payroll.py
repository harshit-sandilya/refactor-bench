"""Payslip calculation for hourly and salaried staff."""

PERIODS_PER_YEAR = {"weekly": 52, "biweekly": 26, "monthly": 12}
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WEEKEND = ("sat", "sun")
TAX_BANDS = ((10000.0, 0.0), (40000.0, 0.12), (90000.0, 0.22), (None, 0.32))
SOCIAL_CAP = 150000.0
DAILY_LIMIT = 10
SICK_HOURS_CAP = 16.0
PENSION_PCT_CAP = 10.0
UNION_DUES = 12.5
ALLOWANCE_PER_WEEK = 80.0
SOCIAL_RATE = 0.062
MEDICARE_RATE = 0.0145
GARNISH_SHARE = 0.25


class HourTally:
    """Running hour and premium totals of one pay period."""

    def __init__(self) -> None:
        self.regular = 0.0
        self.overtime = 0.0
        self.premium = 0.0
        self.sick = 0.0


def _book_entry(tally: HourTally, entry: dict, day: str, rate: float) -> float:
    """Book one timesheet entry; return the hours it adds as normal work."""
    hours = float(entry["hours"])
    if hours < 0 or hours > 24:
        raise ValueError("bad hours on %s: %s" % (day, hours))
    entry_kind = entry.get("kind", "work")
    if entry_kind == "work":
        return hours
    if entry_kind == "holiday":
        tally.premium += hours * rate * 2.0
    elif entry_kind == "sick":
        tally.sick += hours
    else:
        raise ValueError("unknown entry kind: %s" % entry_kind)
    return 0.0


def _worked_on(day: str, entries: list, rate: float, tally: HourTally) -> float:
    """Return the work hours booked on ``day``."""
    worked = 0.0
    for entry in entries:
        if entry["day"] == day:
            worked += _book_entry(tally, entry, day, rate)
    return worked


def _split_day(tally: HourTally, day: str, worked: float) -> None:
    """Split one day's work hours into regular and overtime hours."""
    if day in WEEKEND:
        tally.overtime += worked
    elif worked > DAILY_LIMIT:
        tally.regular += DAILY_LIMIT
        tally.overtime += worked - DAILY_LIMIT
    else:
        tally.regular += worked


def _apply_period_cap(tally: HourTally, periods: int) -> None:
    """Move regular hours above 40 per week into overtime."""
    cap = 40 * 52 / periods
    if tally.regular > cap:
        tally.overtime += tally.regular - cap
        tally.regular = cap


def _hourly_gross(employee: dict, entries: list, periods: int) -> tuple:
    """Return ``(gross, hours tally)`` for an hourly employee."""
    rate = float(employee.get("rate", 0))
    if rate <= 0:
        raise ValueError("hourly employee needs a positive rate")
    tally = HourTally()
    for day in WEEKDAYS:
        _split_day(tally, day, _worked_on(day, entries, rate, tally))
    _apply_period_cap(tally, periods)
    paid_sick = min(tally.sick, SICK_HOURS_CAP)
    gross = (tally.regular * rate + tally.overtime * rate * 1.5
             + tally.premium + paid_sick * rate)
    return gross, tally


def _salaried_gross(employee: dict, entries: list, periods: int) -> float:
    """Return the period salary minus unpaid leave, never below zero."""
    salary = float(employee.get("salary", 0))
    if salary <= 0:
        raise ValueError("salaried employee needs a positive salary")
    leave_hours = 0.0
    for entry in entries:
        if entry.get("kind") == "leave":
            leave_hours += float(entry["hours"])
    gross = salary / periods - leave_hours * salary / 2080
    return max(gross, 0.0)


def _gross_pay(employee: dict, entries: list, periods: int) -> tuple:
    """Return ``(rounded gross, hours tally)`` for any employee type."""
    kind = employee.get("type", "hourly")
    if kind == "hourly":
        gross, tally = _hourly_gross(employee, entries, periods)
    elif kind == "salaried":
        gross, tally = _salaried_gross(employee, entries, periods), HourTally()
    else:
        raise ValueError("unknown employee type: %s" % kind)
    return round(gross, 2), tally


def _pretax(employee: dict, gross: float, periods: int) -> tuple:
    """Return ``(pension, union dues, taxable pay)``."""
    pension_pct = min(float(employee.get("pension_pct", 0)), PENSION_PCT_CAP)
    pension = round(gross * pension_pct / 100, 2)
    union_dues = UNION_DUES if employee.get("union") else 0.0
    if union_dues > gross - pension:
        union_dues = 0.0
    allowance = (employee.get("allowances", 0) * ALLOWANCE_PER_WEEK
                 * 52 / periods)
    taxable = gross - pension - union_dues - allowance
    return pension, union_dues, max(taxable, 0.0)


def _income_tax(taxable: float, periods: int) -> float:
    """Tax ``taxable`` pay over the annualised progressive bands."""
    annual = taxable * periods
    annual_tax = 0.0
    lower = 0.0
    for upper, band_rate in TAX_BANDS:
        if upper is None or annual <= upper:
            annual_tax += (annual - lower) * band_rate
            break
        annual_tax += (upper - lower) * band_rate
        lower = upper
    return round(annual_tax / periods, 2)


def _social(gross: float, ytd_gross: float) -> float:
    """Social contribution on the part of ``gross`` below the yearly cap."""
    if ytd_gross >= SOCIAL_CAP:
        base = 0.0
    elif ytd_gross + gross > SOCIAL_CAP:
        base = SOCIAL_CAP - ytd_gross
    else:
        base = gross
    return round(base * SOCIAL_RATE, 2)


def _garnishment(employee: dict, net: float) -> float:
    """Court-ordered garnishment, limited to a quarter of the net pay."""
    garnishment = float(employee.get("garnishment", 0))
    if garnishment > 0:
        garnishment = min(garnishment, round(net * GARNISH_SHARE, 2))
        if garnishment < 0:
            garnishment = 0.0
    return garnishment


def compute_payslip(
    employee: dict,
    entries: list,
    period: str = "weekly",
    ytd_gross: float = 0.0,
) -> dict:
    """Compute the payslip of one employee for one pay period.

    Args:
        employee: employee record (type, rate or salary, deductions).
        entries: timesheet entries with day, hours and optional kind.
        period: "weekly", "biweekly" or "monthly".
        ytd_gross: gross pay earned earlier this year.

    Returns:
        A dict with gross pay, every deduction and the net pay.

    Raises:
        ValueError: on an unknown period, employee type or bad entry.
    """
    if period not in PERIODS_PER_YEAR:
        raise ValueError("unknown pay period: %s" % period)
    periods = PERIODS_PER_YEAR[period]
    gross, hours = _gross_pay(employee, entries, periods)
    pension, union_dues, taxable = _pretax(employee, gross, periods)
    income_tax = _income_tax(taxable, periods)
    social = _social(gross, ytd_gross)
    medicare = round(gross * MEDICARE_RATE, 2)
    net = gross - pension - union_dues - income_tax - social - medicare
    garnishment = _garnishment(employee, net)
    return {
        "employee": employee.get("id"),
        "period": period,
        "regular_hours": round(hours.regular, 2),
        "overtime_hours": round(hours.overtime, 2),
        "gross": gross,
        "pension": pension,
        "union_dues": union_dues,
        "income_tax": income_tax,
        "social": social,
        "medicare": medicare,
        "garnishment": garnishment,
        "net": round(net - garnishment, 2),
    }
