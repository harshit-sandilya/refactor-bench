"""Version pins such as "name==1.2" or "name>=1.0,<2" and their matching."""

import re
from collections.abc import Iterable

_PIN_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*(.*)$")
_OPS = {
    "==": tuple.__eq__, "!=": tuple.__ne__, ">=": tuple.__ge__,
    "<=": tuple.__le__, ">": tuple.__gt__, "<": tuple.__lt__,
}


def parse_version(text: str) -> tuple[int, ...]:
    """Parse a dotted version string such as "1.10.2" into an int tuple.

    Raises:
        ValueError: if a component is not an integer.
    """
    try:
        return tuple(int(part) for part in text.strip().split("."))
    except ValueError as exc:
        raise ValueError("bad version: %r" % text) from exc


def _split_constraint(part: str) -> tuple:
    """Split one constraint such as ">=1.2" into operator and version."""
    for op in sorted(_OPS, key=len, reverse=True):
        if part.startswith(op):
            return op, parse_version(part[len(op):])
    raise ValueError("bad constraint: %r" % part)


def parse_pin(spec: str) -> tuple[str, list[tuple]]:
    """Parse a requirement into its lower-cased name and constraints.

    Raises:
        ValueError: on a malformed requirement, constraint or version.
    """
    match = _PIN_RE.match(spec.strip())
    if match is None:
        raise ValueError("bad requirement: %r" % spec)
    name = match.group(1).lower()
    constraints = []
    for part in match.group(2).split(","):
        part = part.strip()
        if part:
            constraints.append(_split_constraint(part))
    return name, constraints


def satisfies(version: str | tuple, constraints: list[tuple]) -> bool:
    """Return True if ``version`` meets every constraint."""
    if isinstance(version, str):
        version = parse_version(version)
    for op, target in constraints:
        if not _OPS[op](version, target):
            return False
    return True


def best_match(
    available: list[str],
    constraints: list[tuple],
    exclude: Iterable[str] = (),
) -> str | None:
    """Return the highest available version meeting ``constraints``."""
    excluded = set(exclude)
    candidates = [
        version for version in available
        if version not in excluded and satisfies(version, constraints)
    ]
    if not candidates:
        return None
    return max(candidates, key=parse_version)


def pin_to_string(name: str, constraints: list[tuple]) -> str:
    """Render ``name`` and its constraints back into requirement syntax."""
    parts = [
        op + ".".join(str(n) for n in target) for op, target in constraints
    ]
    return name + ",".join(parts)
