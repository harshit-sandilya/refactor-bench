"""Behavioural tests for eligibility.py (read-only).

Each decline / refer reason and each loan-size rule is pinned so the
nested conditionals can be flattened without changing any outcome.
"""

import pytest

from eligibility import assess, debt_to_income, max_loan, screen_batch


def applicant(**changes):
    base = {
        "id": "A1",
        "age": 41,
        "resident": True,
        "annual_income": 60000,
        "months_employed": 30,
        "credit_score": 730,
        "bankruptcies": 0,
        "monthly_debts": [600, 900],
    }
    base.update(changes)
    return base


def test_debt_to_income():
    assert debt_to_income([500, 500], 60000) == 0.2
    assert debt_to_income([], 30000) == 0.0
    assert debt_to_income([100], 0) == 1.0


def test_prime_applicant_is_approved():
    assert assess(applicant()) == ("approve", "meets prime criteria")


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"age": None}, ("decline", "age not provided")),
        ({"age": 17}, ("decline", "applicant under minimum age")),
        ({"age": 76}, ("decline", "applicant over maximum age")),
        ({"resident": False}, ("decline", "residency required")),
        ({"annual_income": 17999}, ("decline", "income below minimum")),
        (
            {"months_employed": 5, "self_employed_years": 1},
            ("decline", "insufficient employment history"),
        ),
        ({"credit_score": None}, ("refer", "no credit history")),
        ({"credit_score": 579}, ("decline", "credit score too low")),
        ({"bankruptcies": 1}, ("decline", "bankruptcy on file")),
        ({"monthly_debts": [2200]}, ("decline", "debt-to-income too high")),
        ({"credit_score": 699}, ("refer", "manual underwriting required")),
        ({"monthly_debts": [2000]}, ("refer", "manual underwriting required")),
    ],
)
def test_assess_outcomes(changes, expected):
    assert assess(applicant(**changes)) == expected


def test_self_employment_counts_as_history():
    person = applicant(months_employed=0, self_employed_years=2)
    assert assess(person) == ("approve", "meets prime criteria")


def test_missing_optional_fields_use_defaults():
    person = {"age": 30, "resident": True, "annual_income": 20000,
              "months_employed": 6, "credit_score": 700}
    assert assess(person) == ("approve", "meets prime criteria")
    assert assess({"age": 30, "resident": True}) == (
        "decline", "income below minimum")


def test_boundaries_are_inclusive():
    assert assess(applicant(age=18))[0] == "approve"
    assert assess(applicant(age=75))[0] == "approve"
    assert assess(applicant(credit_score=580))[0] == "refer"
    assert assess(applicant(monthly_debts=[1800]))[0] == "approve"
    assert assess(applicant(monthly_debts=[2150]))[0] == "refer"


@pytest.mark.parametrize(
    "score, expected",
    [(780, 18000.0), (720, 12000.0), (650, 3000.0), (600, 0.0)],
)
def test_max_loan_by_score_band(score, expected):
    assert max_loan(applicant(credit_score=score), 5) == expected


def test_max_loan_guarantor_short_term_and_rounding():
    assert max_loan(applicant(guarantor=True), 5) == 18000.0
    assert max_loan(applicant(), 2) == 7200.0
    assert max_loan(applicant(monthly_debts=[123]), 4) == 28500.0


def test_max_loan_cap_and_defaults():
    rich = applicant(annual_income=250000, credit_score=800)
    assert max_loan(rich, 7) == 50000.0
    assert max_loan({"credit_score": 650}, 3) == 0.0


def test_max_loan_bankruptcy_offers_nothing():
    assert max_loan(applicant(bankruptcies=2), 5) == 0.0


def test_max_loan_errors():
    with pytest.raises(ValueError, match="between 1 and 7"):
        max_loan(applicant(), 0)
    with pytest.raises(ValueError, match="between 1 and 7"):
        max_loan(applicant(), 8)
    with pytest.raises(ValueError, match="credit score required"):
        max_loan(applicant(credit_score=None), 1)


def test_screen_batch_groups_in_input_order():
    batch = [
        applicant(id="p1"),
        applicant(id="w1"),
        applicant(id="r1", credit_score=650),
        applicant(id="d1", age=16),
        applicant(id="p2"),
    ]
    assert screen_batch(batch, ["w1", "zz"]) == {
        "approve": ["p1", "p2"],
        "refer": ["r1"],
        "decline": ["d1"],
        "blocked": ["w1"],
    }


def test_screen_batch_empty():
    assert screen_batch([], []) == {
        "approve": [], "refer": [], "decline": [], "blocked": []}
