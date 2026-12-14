"""Behavioural tests for gradebook (read-only)."""

from gradebook import at_risk, class_report, honour_roll, subject_averages


def mark(student, subject, score, term="T1", class_id="7B", weight=None, status="graded"):
    m = {"student": student, "subject": subject, "score": score,
         "term": term, "class_id": class_id, "status": status}
    if weight is not None:
        m["weight"] = weight
    return m


MARKS = [
    mark("Ana", "Math", 92),
    mark("Ana", "History", "88", weight=2),
    mark("Ben ", "math", 71),
    mark("Ben", "History", 55, weight="3"),
    mark("Cleo", "Math", 99, term=" t1"),
    mark("Cleo", "Art", 95),
    mark("Dev", "Math", 40, class_id="7C"),
    mark("Dev", "Art", 65, class_id="7C"),
    mark("Ana", "Math", 101),                      # out of range
    mark("Ben", "Art", "n/a"),                     # unparseable
    mark("Cleo", "History", 10, status="Excused"),
    mark("Ben", "Math", 20, term="T2"),
    mark("Ben", "Art", 30, term="T2"),
    mark("Ana", "Math", 50, term="T2"),
    mark("Ana", "Art", 75, term="T2"),
    {"student": None, "subject": "Math", "score": 0, "term": "T1", "class_id": "7B"},
    {"student": "Eve", "subject": "Math", "term": "T1", "class_id": "7B"},
    mark("Fay", "Math", 80, weight=-1),
]


def test_class_report_table():
    assert class_report(MARKS, "7B", "t1") == (
        "Class 7B - T1\n"
        "Ana           89.3 B\n"
        "Ben           59.0 F\n"
        "Cleo          97.0 A\n"
    )


def test_class_report_other_class():
    assert class_report(MARKS, "7C", "T1") == (
        "Class 7C - T1\n"
        "Dev           52.5 F\n"
    )


def test_class_report_letters_c_and_d():
    marks = [mark("Gus", "Math", 75), mark("Hal", "Math", 61)]
    assert class_report(marks, "7B", "T1") == (
        "Class 7B - T1\nGus           75.0 C\nHal           61.0 D\n"
    )


def test_class_report_empty():
    assert class_report([], "7B", "T3") == "Class 7B - T3\n"


def test_class_report_ignores_withdrawn():
    marks = [mark("Ivy", "Math", 90), mark("Ivy", "Math", 0, status=" WITHDRAWN ")]
    assert class_report(marks, "7B", "T1") == "Class 7B - T1\nIvy           90.0 A\n"


def test_honour_roll_best_first():
    assert honour_roll(MARKS, "T1") == [("Cleo", 97.0, "A"), ("Ana", 89.3, "B")]


def test_honour_roll_custom_cutoff_spans_classes():
    assert honour_roll(MARKS, "T1", cutoff=50) == [
        ("Cleo", 97.0, "A"),
        ("Ana", 89.3, "B"),
        ("Ben", 59.0, "F"),
        ("Dev", 52.5, "F"),
    ]


def test_honour_roll_ties_by_name():
    marks = [mark("Zed", "Math", 90), mark("Amy", "Math", 90), mark("Kim", "Art", 70)]
    assert honour_roll(marks, "T1", cutoff=70) == [
        ("Amy", 90.0, "A"),
        ("Zed", 90.0, "A"),
        ("Kim", 70.0, "C"),
    ]


def test_honour_roll_includes_d_grades():
    assert honour_roll([mark("Lou", "Math", 64)], "T1", cutoff=60) == [("Lou", 64.0, "D")]


def test_honour_roll_none():
    assert honour_roll(MARKS, "T2") == []


def test_at_risk_lists_terms():
    assert at_risk(MARKS, "7B") == {"Ben": ["T1", "T2"]}


def test_at_risk_custom_threshold():
    assert at_risk(MARKS, "7B", threshold=90) == {
        "Ana": ["T1", "T2"],
        "Ben": ["T1", "T2"],
    }


def test_at_risk_terms_sorted():
    marks = [mark("Mo", "Math", 10, term="T3"), mark("Mo", "Math", 10, term="T1")]
    assert at_risk(marks, "7B") == {"Mo": ["T1", "T3"]}


def test_at_risk_other_class():
    assert at_risk(MARKS, "7C") == {"Dev": ["T1"]}


def test_subject_averages():
    assert subject_averages(MARKS, "T1") == {
        "math": 75.5,
        "history": 68.2,
        "art": 80.0,
    }


def test_subject_averages_term2():
    assert subject_averages(MARKS, " t2 ") == {"math": 35.0, "art": 52.5}


def test_subject_averages_empty():
    assert subject_averages([], "T1") == {}
