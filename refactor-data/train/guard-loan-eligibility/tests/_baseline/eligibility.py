"""Consumer-loan eligibility rules used by the branch underwriting tool."""

from typing import Any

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
    age = applicant.get("age")
    if age is not None:
        if age >= MIN_AGE:
            if age <= MAX_AGE:
                if applicant.get("resident"):
                    income = applicant.get("annual_income", 0)
                    if income >= MIN_INCOME:
                        if applicant.get("months_employed", 0) >= MIN_MONTHS_EMPLOYED or applicant.get("self_employed_years", 0) >= MIN_SELF_EMPLOYED_YEARS:
                            score = applicant.get("credit_score")
                            if score is not None:
                                if score >= MIN_CREDIT_SCORE:
                                    if applicant.get("bankruptcies", 0) == 0:
                                        dti = debt_to_income(applicant.get("monthly_debts", []), income)
                                        if dti <= MAX_DTI:
                                            if score >= PRIME_SCORE and dti <= PRIME_DTI:
                                                return ("approve", "meets prime criteria")
                                            else:
                                                return ("refer", "manual underwriting required")
                                        else:
                                            return ("decline", "debt-to-income too high")
                                    else:
                                        return ("decline", "bankruptcy on file")
                                else:
                                    return ("decline", "credit score too low")
                            else:
                                return ("refer", "no credit history")
                        else:
                            return ("decline", "insufficient employment history")
                    else:
                        return ("decline", "income below minimum")
                else:
                    return ("decline", "residency required")
            else:
                return ("decline", "applicant over maximum age")
        else:
            return ("decline", "applicant under minimum age")
    else:
        return ("decline", "age not provided")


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
    if 1 <= term_years <= 7:
        score = applicant.get("credit_score")
        if score is not None:
            if applicant.get("bankruptcies", 0) == 0:
                income = applicant.get("annual_income", 0)
                if score >= 760:
                    multiple = 0.6
                else:
                    if score >= PRIME_SCORE:
                        multiple = 0.5
                    else:
                        if score >= 640:
                            multiple = 0.35
                        else:
                            multiple = 0.2
                if applicant.get("guarantor"):
                    multiple = multiple + 0.1
                amount = income * multiple - 12 * sum(applicant.get("monthly_debts", []))
                if term_years < 3:
                    amount = amount * 0.6
                if amount > 0:
                    if amount > PRODUCT_CAP:
                        return PRODUCT_CAP
                    else:
                        return float(int(amount // 100) * 100)
                else:
                    return 0.0
            else:
                return 0.0
        else:
            raise ValueError("credit score required")
    else:
        raise ValueError("term must be between 1 and 7 years")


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
    outcome = {"approve": [], "refer": [], "decline": [], "blocked": []}
    for applicant in applicants:
        if applicant["id"] in watchlist:
            outcome["blocked"].append(applicant["id"])
        else:
            decision, _ = assess(applicant)
            outcome[decision].append(applicant["id"])
    return outcome
