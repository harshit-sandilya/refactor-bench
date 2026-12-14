"""Term grade reports for the school office.

Each mark is a dict like::

    {"student": "Ana", "class_id": "7B", "term": "T1", "subject": "math",
     "score": "88", "weight": 2, "status": "graded"}

Marks that are withdrawn/excused, lack a student or subject, or have a score
outside 0..100 are ignored everywhere.
"""

_SKIPPED_STATUSES = frozenset({"withdrawn", "excused"})
_LETTER_FLOORS = ((90, "A"), (80, "B"), (70, "C"), (60, "D"))


def _norm_term(term):
    return str(term).strip().upper()


def _letter(avg):
    for floor, letter in _LETTER_FLOORS:
        if avg >= floor:
            return letter
    return "F"


def _score_and_weight(mark):
    """Return (score, weight) for a gradable mark, or None to skip it."""
    if mark.get("student") is None or mark.get("subject") is None:
        return None
    if str(mark.get("status", "graded")).strip().lower() in _SKIPPED_STATUSES:
        return None
    try:
        score = float(mark["score"])
        weight = float(mark.get("weight") or 1)
    except (KeyError, TypeError, ValueError):
        return None
    if score < 0 or score > 100 or weight <= 0:
        return None
    return score, weight


def _in_scope(mark, term, class_id):
    if term is not None and _norm_term(mark.get("term", "")) != _norm_term(term):
        return False
    return class_id is None or mark.get("class_id") == class_id


def _weighted_averages(marks, key_fn, term=None, class_id=None):
    """Return {key_fn(mark): weighted average rounded to 0.1}, first-seen order."""
    sums = {}
    weights = {}
    for mark in marks:
        scored = _score_and_weight(mark) if _in_scope(mark, term, class_id) else None
        if scored is None:
            continue
        key = key_fn(mark)
        sums[key] = sums.get(key, 0.0) + scored[0] * scored[1]
        weights[key] = weights.get(key, 0.0) + scored[1]
    return {key: round(sums[key] / weights[key], 1) for key in sums}


def _student(mark):
    return mark["student"].strip()


def _student_term(mark):
    return _student(mark), _norm_term(mark.get("term", ""))


def _subject(mark):
    return mark["subject"].strip().lower()


def _group_terms(pairs):
    grouped = {}
    for name, term in pairs:
        grouped.setdefault(name, []).append(term)
    return grouped


def class_report(marks, class_id, term):
    """Return a text table of weighted averages and letters for one class/term."""
    averages = _weighted_averages(marks, _student, term=term, class_id=class_id)
    lines = ["Class %s - %s" % (class_id, _norm_term(term))]
    lines += [
        "%-12s %5.1f %s" % (name, averages[name], _letter(averages[name]))
        for name in sorted(averages)
    ]
    return "\n".join(lines) + "\n"


def honour_roll(marks, term, cutoff=85.0):
    """Return [(student, average, letter)] at or above cutoff, best first."""
    averages = _weighted_averages(marks, _student, term=term)
    roll = [
        (name, avg, _letter(avg)) for name, avg in averages.items() if avg >= cutoff
    ]
    return sorted(roll, key=lambda r: (-r[1], r[0]))


def at_risk(marks, class_id, threshold=60.0):
    """Return {student: [terms below threshold]} for one class, terms sorted."""
    averages = _weighted_averages(marks, _student_term, class_id=class_id)
    grouped = _group_terms(key for key, avg in averages.items() if avg < threshold)
    return {name: sorted(terms) for name, terms in grouped.items()}


def subject_averages(marks, term):
    """Return {subject: weighted average} for one term, rounded to 0.1."""
    return _weighted_averages(marks, _subject, term=term)
