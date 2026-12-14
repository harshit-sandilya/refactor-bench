"""Behavioural tests for the password policy checker (read-only)."""

import pytest

import policy
import strength


def codes(found):
    return [v.code for v in found]


def test_char_classes_counts_each_class():
    assert strength.char_classes("aB3$ é") == {
        "lower": 1, "upper": 1, "digit": 1, "symbol": 1, "other": 2,
    }


def test_longest_run():
    assert strength.longest_run("") == 0
    assert strength.longest_run("abbbcc") == 3


def test_has_sequence():
    assert strength.has_sequence("xxABCxx")
    assert not strength.has_sequence("abd")
    assert strength.has_sequence("9123x", length=3)
    assert not strength.has_sequence("1234", length=5)


def test_entropy_bits():
    assert strength.entropy_bits("") == 0.0
    assert strength.entropy_bits("abcd") == 18.8
    assert strength.entropy_bits("aB3$") == 26.2
    assert strength.entropy_bits("a b") == 20.9


def test_rating_thresholds():
    assert strength.rating(10) == "weak"
    assert strength.rating(28) == "fair"
    assert strength.rating(50) == "good"
    assert strength.rating(75) == "strong"


def test_violation_equality_and_repr():
    v = policy.Violation("x", "msg")
    assert v == policy.Violation("x", "msg")
    assert v != policy.Violation("x", "other")
    assert v != "x"
    assert repr(v) == "Violation('x')"
    assert v.as_dict() == {"code": "x", "message": "msg"}


def test_policy_rejects_inverted_lengths():
    with pytest.raises(ValueError):
        policy.PasswordPolicy(min_length=20, max_length=10)


def test_good_password_passes():
    p = policy.PasswordPolicy()
    assert p.check("Tulip-Harbor-73") == []
    assert p.is_acceptable("Tulip-Harbor-73")


def test_length_rules():
    p = policy.PasswordPolicy(min_length=4, max_length=6)
    assert codes(p.check("Ab1")) == ["too_short"]
    assert codes(p.check("Ab1xyzQ")) == ["too_long"]


def test_missing_classes_in_order():
    p = policy.PasswordPolicy(min_length=1, required_classes="lower upper".split())
    assert codes(p.check("PLANET")) == ["needs_lower"]
    assert codes(p.check("7777")) == ["needs_lower", "needs_upper", "repeats"]


def test_repeats_sequence_common_username():
    p = policy.PasswordPolicy(min_length=1, blocklist=["Summer2024x"])
    assert codes(p.check("Waaaay9")) == ["repeats"]
    assert codes(p.check("Wxyz9q")) == ["sequence"]
    assert codes(p.check("summer2024X")) == ["common"]
    assert codes(p.check("Kmartin7q", username="MARTIN")) == ["username"]
    assert p.check("Kmartin7q", username="") == []


def test_sequences_allowed_when_disabled():
    p = policy.PasswordPolicy(min_length=1, forbid_sequences=False)
    assert p.check("Wxyz9q") == []


def test_policy_from_config_defaults_and_overrides():
    p = policy.policy_from_config({})
    assert (p.min_length, p.max_length, p.max_run) == (12, 128, 3)
    assert p.required_classes == ("lower", "upper", "digit")
    q = policy.policy_from_config(
        {"min_length": 6, "require": "s", "blocklist": ["Qwerty"], "max_run": 1}
    )
    assert q.required_classes == ("symbol",)
    assert q.blocklist == frozenset({"qwerty"})
    assert codes(q.check("hello")) == ["too_short", "needs_symbol", "repeats"]


def test_evaluate_report():
    p = policy.PasswordPolicy(min_length=8)
    report = policy.evaluate(p, "short")
    assert report == {
        "ok": False,
        "violations": [
            {"code": "too_short", "message": "use at least 8 characters"},
            {"code": "needs_upper", "message": "add a upper character"},
            {"code": "needs_digit", "message": "add a digit character"},
        ],
        "bits": 23.5,
        "rating": "weak",
    }
    assert policy.evaluate(p, "Tulip-Harbor-73")["ok"] is True
