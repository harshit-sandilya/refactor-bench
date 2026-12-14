"""Payslip calculation for hourly and salaried staff."""

PERIODS_PER_YEAR = {"weekly": 52, "biweekly": 26, "monthly": 12}
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
TAX_BANDS = ((10000.0, 0.0), (40000.0, 0.12), (90000.0, 0.22), (None, 0.32))
SOCIAL_CAP = 150000.0


def compute_payslip(employee, entries, period="weekly", ytd_gross=0.0):
    """Compute the payslip of one employee for one pay period.

    Returns a dict with gross pay, every deduction and the net pay.
    """
    if period not in PERIODS_PER_YEAR:
        raise ValueError("unknown pay period: %s" % period)
    periods = PERIODS_PER_YEAR[period]
    kind = employee.get("type", "hourly")
    if kind not in ("hourly", "salaried"):
        raise ValueError("unknown employee type: %s" % kind)

    # --- gross pay -------------------------------------------------------
    regular_hours = 0.0
    overtime_hours = 0.0
    premium_pay = 0.0
    sick_hours = 0.0
    leave_hours = 0.0
    if kind == "hourly":
        rate = float(employee.get("rate", 0))
        if rate <= 0:
            raise ValueError("hourly employee needs a positive rate")
        for day in WEEKDAYS:
            worked = 0.0
            for entry in entries:
                if entry["day"] != day:
                    continue
                hours = float(entry["hours"])
                if hours < 0 or hours > 24:
                    raise ValueError("bad hours on %s: %s" % (day, hours))
                entry_kind = entry.get("kind", "work")
                if entry_kind == "work":
                    worked += hours
                elif entry_kind == "holiday":
                    premium_pay += hours * rate * 2.0
                elif entry_kind == "sick":
                    sick_hours += hours
                else:
                    raise ValueError("unknown entry kind: %s" % entry_kind)
            if day in ("sat", "sun"):
                overtime_hours += worked
            elif worked > 10:
                regular_hours += 10
                overtime_hours += worked - 10
            else:
                regular_hours += worked
        if regular_hours > 40 * 52 / periods:
            weekly_cap = 40 * 52 / periods
            overtime_hours += regular_hours - weekly_cap
            regular_hours = weekly_cap
        paid_sick = min(sick_hours, 16.0)
        gross = regular_hours * rate + overtime_hours * rate * 1.5 + premium_pay + paid_sick * rate
    else:
        salary = float(employee.get("salary", 0))
        if salary <= 0:
            raise ValueError("salaried employee needs a positive salary")
        for entry in entries:
            if entry.get("kind") == "leave":
                leave_hours += float(entry["hours"])
        gross = salary / periods - leave_hours * salary / 2080
        if gross < 0:
            gross = 0.0
    gross = round(gross, 2)

    # --- pre-tax deductions ----------------------------------------------
    pension_pct = float(employee.get("pension_pct", 0))
    if pension_pct > 10:
        pension_pct = 10.0
    pension = round(gross * pension_pct / 100, 2)
    union_dues = 12.5 if employee.get("union") else 0.0
    if union_dues > gross - pension:
        union_dues = 0.0
    allowance = employee.get("allowances", 0) * 80.0 * 52 / periods
    taxable = gross - pension - union_dues - allowance
    if taxable < 0:
        taxable = 0.0

    # --- income tax over annualised bands --------------------------------
    annual = taxable * periods
    annual_tax = 0.0
    lower = 0.0
    for upper, band_rate in TAX_BANDS:
        if upper is None or annual <= upper:
            annual_tax += (annual - lower) * band_rate
            break
        annual_tax += (upper - lower) * band_rate
        lower = upper
    income_tax = round(annual_tax / periods, 2)

    # --- social contributions --------------------------------------------
    if ytd_gross >= SOCIAL_CAP:
        social_base = 0.0
    elif ytd_gross + gross > SOCIAL_CAP:
        social_base = SOCIAL_CAP - ytd_gross
    else:
        social_base = gross
    social = round(social_base * 0.062, 2)
    medicare = round(gross * 0.0145, 2)

    # --- garnishment and net ---------------------------------------------
    net = gross - pension - union_dues - income_tax - social - medicare
    garnishment = float(employee.get("garnishment", 0))
    if garnishment > 0:
        garnishment = min(garnishment, round(net * 0.25, 2))
        if garnishment < 0:
            garnishment = 0.0
    net = round(net - garnishment, 2)

    return {
        "employee": employee.get("id"),
        "period": period,
        "regular_hours": round(regular_hours, 2),
        "overtime_hours": round(overtime_hours, 2),
        "gross": gross,
        "pension": pension,
        "union_dues": union_dues,
        "income_tax": income_tax,
        "social": social,
        "medicare": medicare,
        "garnishment": garnishment,
        "net": net,
    }
