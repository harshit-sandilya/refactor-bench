"""Term grade reports for the school office.

Each mark is a dict like::

    {"student": "Ana", "class_id": "7B", "term": "T1", "subject": "math",
     "score": "88", "weight": 2, "status": "graded"}

Marks that are withdrawn/excused, lack a student or subject, or have a score
outside 0..100 are ignored everywhere.
"""

import sys
import math


def class_report(marks, class_id, term):
    """Return a text table of weighted averages and letters for one class/term."""
    students = []
    sums = []
    weights = []
    for mark in marks:
        if mark.get("student") == None or mark.get("subject") == None:
            continue
        if str(mark.get("status", "graded")).strip().lower() in ("withdrawn", "excused"):
            continue
        if str(mark.get("term", "")).strip().upper() != term.strip().upper():
            continue
        if mark.get("class_id") != class_id:
            continue
        try:
            score = float(mark["score"])
            weight = float(mark.get("weight") or 1)
        except:
            continue
        if score < 0 or score > 100 or weight <= 0:
            continue
        name = mark["student"].strip()
        if name not in students:
            students.append(name)
            sums.append(0.0)
            weights.append(0.0)
        i = students.index(name)
        sums[i] += score * weight
        weights[i] += weight
    out = "Class %s - %s\n" % (class_id, term.strip().upper())
    for name in sorted(students):
        i = students.index(name)
        avg = round(sums[i] / weights[i], 1)
        if avg >= 90:
            letter = "A"
        elif avg >= 80:
            letter = "B"
        elif avg >= 70:
            letter = "C"
        elif avg >= 60:
            letter = "D"
        else:
            letter = "F"
        out += "%-12s %5.1f %s\n" % (name, avg, letter)
    return out


def honour_roll(marks, term, cutoff=85.0):
    """Return [(student, average, letter)] at or above cutoff, best first."""
    students = []
    sums = []
    weights = []
    for mark in marks:
        if mark.get("student") == None or mark.get("subject") == None:
            continue
        if str(mark.get("status", "graded")).strip().lower() in ("withdrawn", "excused"):
            continue
        if str(mark.get("term", "")).strip().upper() != term.strip().upper():
            continue
        try:
            score = float(mark["score"])
            weight = float(mark.get("weight") or 1)
        except:
            continue
        if score < 0 or score > 100 or weight <= 0:
            continue
        name = mark["student"].strip()
        if name not in students:
            students.append(name)
            sums.append(0.0)
            weights.append(0.0)
        i = students.index(name)
        sums[i] += score * weight
        weights[i] += weight
    roll = []
    for i in range(len(students)):
        avg = round(sums[i] / weights[i], 1)
        if avg < cutoff:
            continue
        if avg >= 90:
            letter = "A"
        elif avg >= 80:
            letter = "B"
        elif avg >= 70:
            letter = "C"
        elif avg >= 60:
            letter = "D"
        else:
            letter = "F"
        roll.append((students[i], avg, letter))
        roll.sort(key=lambda r: (-r[1], r[0]))
    return roll


def at_risk(marks, class_id, threshold=60.0):
    """Return {student: [terms below threshold]} for one class, terms sorted."""
    keys = []
    sums = []
    weights = []
    for n, mark in enumerate(marks):
        if mark.get("student") == None or mark.get("subject") == None:
            continue
        if str(mark.get("status", "graded")).strip().lower() in ("withdrawn", "excused"):
            continue
        if mark.get("class_id") != class_id:
            continue
        try:
            score = float(mark["score"])
            weight = float(mark.get("weight") or 1)
        except:
            continue
        if score < 0 or score > 100 or weight <= 0:
            continue
        key = (mark["student"].strip(), str(mark.get("term", "")).strip().upper())
        if not key in keys:
            keys.append(key)
            sums.append(0.0)
            weights.append(0.0)
        i = keys.index(key)
        sums[i] += score * weight
        weights[i] += weight
    result = {}
    for i, (name, term) in enumerate(keys):
        if round(sums[i] / weights[i], 1) < threshold:
            result.setdefault(name, []).append(term)
            result[name] = sorted(result[name])
    return result


def subject_averages(marks, term):
    """Return {subject: weighted average} for one term, rounded to 0.1."""
    subjects = []
    sums = []
    weights = []
    skipped = 0
    for mark in marks:
        if mark.get("student") == None or mark.get("subject") == None:
            continue
        if str(mark.get("status", "graded")).strip().lower() in ("withdrawn", "excused"):
            continue
        if str(mark.get("term", "")).strip().upper() != term.strip().upper():
            continue
        try:
            score = float(mark["score"])
            weight = float(mark.get("weight") or 1)
        except:
            continue
        if score < 0 or score > 100 or weight <= 0:
            continue
        subject = mark["subject"].strip().lower()
        if subject not in subjects:
            subjects.append(subject)
            sums.append(0.0)
            weights.append(0.0)
        i = subjects.index(subject)
        sums[i] += score * weight
        weights[i] += weight
    return {s: round(sums[i] / weights[i], 1) for i, s in enumerate(subjects)}
