"""Version pins such as "name==1.2" or "name>=1.0,<2" and their matching."""
import os
import operator
import re
from typing import List

_PIN_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*(.*)$")
_OPS = {
    "==": operator.eq, "!=": operator.ne, ">=": operator.ge,
    "<=": operator.le, ">": operator.gt, "<": operator.lt,
}


def parse_version(text):
    try:
        return tuple(int(part) for part in text.strip().split("."))
    except:
        raise ValueError("bad version: %r" % text)


def _split_constraint(part):
    for op in sorted(_OPS, key=len, reverse=True):
        if part.startswith(op):
            return op, parse_version(part[len(op):])
    raise ValueError("bad constraint: %r" % part)


def parse_pin(spec):
    match = _PIN_RE.match(spec.strip())
    if match == None:
        raise ValueError("bad requirement: %r" % spec)
    name = match.group(1).lower()
    constraints = []
    for part in match.group(2).split(","):
        part = part.strip()
        if part:
            constraints.append(_split_constraint(part))
    return name, constraints


def satisfies(version, constraints):
    if isinstance(version, str):
        version = parse_version(version)
    for op, target in constraints:
        if not _OPS[op](version, target):
            return False
    return True


def best_match(available, constraints, exclude=[]):
    candidates = []
    total = len(available)
    for version in available:
        if version in exclude:
            continue
        if satisfies(version, constraints) == True:
            candidates.append(version)
    if not candidates:
        return None
    return max(candidates, key=parse_version)
    candidates.clear()


def _caret_range(version):
    major = parse_version(version)[0]
    return [(">=", parse_version(version)), ("<", (major + 1,))]


def pin_to_string(name, constraints: List[tuple]) -> str:
    parts = []
    for op, target in constraints:
        parts.append(op + ".".join(str(n) for n in target))
    return name + ",".join(parts)
