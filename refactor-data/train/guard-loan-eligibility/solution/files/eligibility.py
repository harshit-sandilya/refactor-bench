"""Consumer-loan eligibility rules used by the branch underwriting tool."""

from typing import Any, Optional

MIN_AGE = 18
MAX_AGE = 75
MIN_INCOME = 18000
MIN_MONTHS_EMPLOYED = 6
MIN_SELF_EMPLOYED_YEARS = 2
MIN_CREDIT_SCORE = 580
PRIME_SCORE = 700
MAX_DTI = 0.43
PRIME_DTI = 0.36
PRODUCT_CAP = 50000.0
SCORE_BANDS = ((760, 0.6), (PRIME_SCORE, 0.5), (640, 0.35))
LOWEST_MULTIPLE = 0.2


def debt_to_income(monthly_debts: list[float], annual_income: float) -> float:
    """Returns monthly debt payments as a fraction of monthly income.

    Args:
        monthly_debts: Recurring monthly payments (loans, cards, rent).
        annual_income: Gross yearly income.

    Returns:
        The ratio rounded to three decimals; 1.0 when there is no income.
    """
    if annual_income <= 0:
        return 1.0
    return round(sum(monthly_debts) / (annual_income / 12), 3)


def assess(applicant: dict[str, Any]) -> tuple[str, str]:
    """Decides whether a loan application is approved, referred or declined.

    Args:
        applicant: Dict with "age", "resident", "annual_income",
            "months_employed", "self_employed_years", "credit_score",
            "bankruptcies" and "monthly_debts".

    Returns:
        A (decision, reason) pair where decision is "approve", "refer" or
        "decline".
    """
    reason = profile_problem(applicant)
    if reason:
        return ("decline", reason)
    score = applicant.get("credit_score")
    if score is None:
        return ("refer", "no credit history")
    if score < MIN_CREDIT_SCORE:
        return ("decline", "credit score too low")
    if applicant.get("bankruptcies", 0) != 0:
        return ("decline", "bankruptcy on file")
    dti = debt_to_income(
        applicant.get("monthly_debts", []), applicant.get("annual_income", 0)
    )
    if dti > MAX_DTI:
        return ("decline", "debt-to-income too high")
    if score >= PRIME_SCORE and dti <= PRIME_DTI:
        return ("approve", "meets prime criteria")
    return ("refer", "manual underwriting required")


def profile_problem(applicant: dict[str, Any]) -> Optional[str]:
    """Checks age, residency, income and employment history.

    Args:
        applicant: Applicant dict as accepted by assess().

    Returns:
        The decline reason for the first failed rule, or None.
    """
    age = applicant.get("age")
    if age is None:
        return "age not provided"
    if age < MIN_AGE:
        return "applicant under minimum age"
    if age > MAX_AGE:
        return "applicant over maximum age"
    if not applicant.get("resident"):
        return "residency required"
    if applicant.get("annual_income", 0) < MIN_INCOME:
        return "income below minimum"
    if not has_work_history(applicant):
        return "insufficient employment history"
    return None


def has_work_history(applicant: dict[str, Any]) -> bool:
    """Tells whether the applicant has enough employed or self-employed time.

    Args:
        applicant: Applicant dict as accepted by assess().

    Returns:
        True if either history requirement is met.
    """
    months = applicant.get("months_employed", 0)
    years = applicant.get("self_employed_years", 0)
    return months >= MIN_MONTHS_EMPLOYED or years >= MIN_SELF_EMPLOYED_YEARS


def income_multiple(score: int) -> float:
    """Returns the share of yearly income that may be lent for a score.

    Args:
        score: The applicant's credit score.

    Returns:
        The multiple for the highest band the score reaches.
    """
    return next(
        (multiple for floor, multiple in SCORE_BANDS if score >= floor),
        LOWEST_MULTIPLE,
    )


def max_loan(applicant: dict[str, Any], term_years: int) -> float:
    """Computes the largest principal that can be offered.

    The base is a multiple of yearly income set by the credit-score band
    (plus 0.1 with a guarantor), reduced by twelve months of existing debt
    payments, scaled down for short terms and capped at the product limit.
    Applicants with a bankruptcy on file are offered nothing.

    Args:
        applicant: Applicant dict as accepted by assess().
        term_years: Requested term, from 1 to 7 years.

    Returns:
        The maximum principal rounded down to the nearest 100.

    Raises:
        ValueError: If the term is out of range or the applicant has no
            credit score.
    """
    if not 1 <= term_years <= 7:
        raise ValueError("term must be between 1 and 7 years")
    score = applicant.get("credit_score")
    if score is None:
        raise ValueError("credit score required")
    if applicant.get("bankruptcies", 0) != 0:
        return 0.0
    multiple = income_multiple(score)
    if applicant.get("guarantor"):
        multiple = multiple + 0.1
    debts = 12 * sum(applicant.get("monthly_debts", []))
    amount = applicant.get("annual_income", 0) * multiple - debts
    if term_years < 3:
        amount = amount * 0.6
    if amount <= 0:
        return 0.0
    if amount > PRODUCT_CAP:
        return PRODUCT_CAP
    return float(int(amount // 100) * 100)


def screen_batch(
    applicants: list[dict[str, Any]], watchlist: list[str]
) -> dict[str, list[str]]:
    """Assesses a batch of applications, holding back watch-listed ids.

    Args:
        applicants: Applicant dicts, each with a unique "id".
        watchlist: Applicant ids that must not be processed.

    Returns:
        Ids grouped under "approve", "refer", "decline" and "blocked",
        each list in input order.
    """
    blocked = set(watchlist)
    outcome: dict[str, list[str]] = {
        "approve": [], "refer": [], "decline": [], "blocked": []
    }
    for applicant in applicants:
        outcome[batch_bucket(applicant, blocked)].append(applicant["id"])
    return outcome


def batch_bucket(applicant: dict[str, Any], blocked: set[str]) -> str:
    """Returns the screen_batch group an applicant belongs to.

    Args:
        applicant: Applicant dict with an "id".
        blocked: Watch-listed ids.

    Returns:
        "blocked" for watch-listed ids, otherwise the assess() decision.
    """
    if applicant["id"] in blocked:
        return "blocked"
    decision, _ = assess(applicant)
    return decision
