"""Character-class analysis and a rough entropy estimate for passwords."""

import math
import string

SYMBOLS = set(string.punctuation)
POOL_SIZES = {"lower": 26, "upper": 26, "digit": 10, "symbol": len(SYMBOLS)}
OTHER_POOL = 100


def char_classes(password: str) -> dict[str, int]:
    """Counts how many characters of each class a password contains.

    Args:
        password: The candidate password.

    Returns:
        A dict with counts for "lower", "upper", "digit", "symbol" and
        "other" (anything else, e.g. spaces or non-ASCII letters).
    """
    counts = dict.fromkeys(("lower", "upper", "digit", "symbol", "other"), 0)
    for ch in password:
        if ch in string.ascii_lowercase:
            counts["lower"] += 1
        elif ch in string.ascii_uppercase:
            counts["upper"] += 1
        elif ch in string.digits:
            counts["digit"] += 1
        elif ch in SYMBOLS:
            counts["symbol"] += 1
        else:
            counts["other"] += 1
    return counts


def longest_run(password: str) -> int:
    """Returns the length of the longest run of one repeated character.

    Args:
        password: The candidate password.

    Returns:
        0 for an empty password, otherwise the longest run length.
    """
    best = run = 0
    previous: str | None = None
    for ch in password:
        run = run + 1 if ch == previous else 1
        best = max(best, run)
        previous = ch
    return best


def has_sequence(password: str, length: int = 3) -> bool:
    """Detects ascending runs such as "abc" or "456".

    Args:
        password: The candidate password.
        length: How many consecutive code points count as a sequence.

    Returns:
        True if the password contains such an ascending run.
    """
    codes = [ord(ch) for ch in password.lower()]
    streak = 1
    for left, right in zip(codes, codes[1:]):
        streak = streak + 1 if right - left == 1 else 1
        if streak >= length:
            return True
    return False


def entropy_bits(password: str) -> float:
    """Estimates entropy as length times log2 of the character pool size.

    Args:
        password: The candidate password.

    Returns:
        The estimate in bits, rounded to one decimal place.
    """
    counts = char_classes(password)
    pool = sum(size for name, size in POOL_SIZES.items() if counts[name])
    if counts["other"]:
        pool += OTHER_POOL
    if not pool:
        return 0.0
    return round(len(password) * math.log2(pool), 1)


def rating(bits: float) -> str:
    """Maps an entropy estimate to a coarse label.

    Args:
        bits: Entropy in bits.

    Returns:
        "weak", "fair", "good" or "strong".
    """
    if bits < 28:
        return "weak"
    if bits < 50:
        return "fair"
    if bits < 75:
        return "good"
    return "strong"
