"""Configurable password policies and the checks that enforce them."""

import strength

DEFAULT_MIN_LENGTH = 12
DEFAULT_MAX_LENGTH = 128


class Violation:
    """One rule a password failed.

    Attributes:
        code: Short machine-readable identifier, e.g. "too_short".
        message: Human-readable explanation.
    """

    def __init__(self, code, message):
        self.code = code
        self.message = message

    def as_dict(self):
        """Returns the violation as a JSON-friendly dict."""
        return {"code": self.code, "message": self.message}

    def __eq__(self, other):
        return (
            isinstance(other, Violation)
            and (self.code, self.message) == (other.code, other.message)
        )

    def __repr__(self):
        return f"Violation({self.code!r})"


class PasswordPolicy:
    """A set of password requirements.

    Attributes:
        min_length: Minimum number of characters.
        max_length: Maximum number of characters.
        required_classes: Character classes that must each appear at least
            once ("lower", "upper", "digit", "symbol").
        max_run: Longest allowed run of one repeated character.
        forbid_sequences: Whether runs like "abcd" or "1234" are rejected.
        blocklist: Lower-cased passwords that are never allowed.
    """

    def __init__(
        self,
        min_length=DEFAULT_MIN_LENGTH,
        max_length=DEFAULT_MAX_LENGTH,
        required_classes=("lower", "upper", "digit"),
        max_run=3,
        forbid_sequences=True,
        blocklist=(),
    ):
        if min_length > max_length:
            raise ValueError("min_length cannot exceed max_length")
        self.min_length = min_length
        self.max_length = max_length
        self.required_classes = tuple(required_classes)
        self.max_run = max_run
        self.forbid_sequences = forbid_sequences
        self.blocklist = frozenset(word.lower() for word in blocklist)

    def check(self, password, username=None):
        """Runs every rule against *password*.

        Args:
            password: The candidate password.
            username: Optional account name the password must not contain.

        Returns:
            The violations found, in rule order; empty when it passes.
        """
        found = self._length_problems(password)
        counts = strength.char_classes(password)
        for name in self.required_classes:
            if not counts[name]:
                found.append(
                    Violation(f"needs_{name}", f"add a {name} character"))
        found.extend(self._pattern_problems(password))
        if username and username.lower() in password.lower():
            found.append(Violation("username", "do not include your username"))
        return found

    def _length_problems(self, password):
        found = []
        if len(password) < self.min_length:
            found.append(Violation(
                "too_short", f"use at least {self.min_length} characters"))
        if len(password) > self.max_length:
            found.append(Violation(
                "too_long", f"use at most {self.max_length} characters"))
        return found

    def _pattern_problems(self, password):
        found = []
        if strength.longest_run(password) > self.max_run:
            found.append(Violation("repeats", "too many repeated characters"))
        if self.forbid_sequences and strength.has_sequence(password, 4):
            found.append(Violation("sequence", "avoid runs like abcd or 1234"))
        if password.lower() in self.blocklist:
            found.append(Violation("common", "this password is too common"))
        return found

    def is_acceptable(self, password, username=None):
        """Returns True when *password* satisfies every rule."""
        return not self.check(password, username)


def policy_from_config(config):
    """Builds a policy from a plain configuration mapping.

    Unknown keys are ignored; missing keys fall back to the defaults.

    Args:
        config: Mapping such as ``{"min_length": 10, "require": "lud"}``
            where "require" lists class initials (l, u, d, s).

    Returns:
        The configured policy.
    """
    initials = {"l": "lower", "u": "upper", "d": "digit", "s": "symbol"}
    required = [initials[c] for c in config.get("require", "lud")]
    return PasswordPolicy(
        min_length=config.get("min_length", DEFAULT_MIN_LENGTH),
        max_length=config.get("max_length", DEFAULT_MAX_LENGTH),
        required_classes=required,
        max_run=config.get("max_run", 3),
        forbid_sequences=config.get("forbid_sequences", True),
        blocklist=config.get("blocklist", ()),
    )


def evaluate(policy, password, username=None):
    """Produces a full report for one password.

    Args:
        policy: The policy to enforce.
        password: The candidate password.
        username: Optional account name.

    Returns:
        A dict with "ok", "violations" (list of dicts), "bits" and "rating".
    """
    problems = policy.check(password, username)
    bits = strength.entropy_bits(password)
    return {
        "ok": not problems,
        "violations": [v.as_dict() for v in problems],
        "bits": bits,
        "rating": strength.rating(bits),
    }
