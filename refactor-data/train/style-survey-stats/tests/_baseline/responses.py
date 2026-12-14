"""Parsing helpers that turn raw survey CSV text into scored answers."""

import csv

LIKERT_MIN = 1
LIKERT_MAX = 5


class MalformedRow(ValueError):
    """Raised when a survey row or score cell cannot be interpreted."""


class answer:

    def __init__(self, respondent, question, value):
        self.respondent = respondent
        self.question = question
        self.value = value

    def __repr__(self):
        return f"Answer({self.respondent!r}, {self.question!r}, {self.value})"


def parse_score(raw):
    try:
        score = int(raw.strip())
    except ValueError as exc:
        raise MalformedRow(f"not a number: {raw!r}") from exc
    if not LIKERT_MIN <= score <= LIKERT_MAX:
        raise MalformedRow(f"score out of range: {score}")
    return score


def read_answers(text):
    """Parse ``respondent,question,score`` CSV text into answers.
    A leading header row, blank lines and rows with an empty score cell
    (a skipped question) are ignored.
    """
    answers = []
    for row in csv.reader(text.splitlines()):
        if not row or not any(cell.strip() for cell in row):
            continue
        if row[0].strip().lower() == "respondent":
            continue
        if len(row) != 3:
            raise MalformedRow(f"expected 3 columns, got {len(row)}")
        respondent, question, raw = (cell.strip() for cell in row)
        if not raw:
            continue
        answers.append(answer(respondent, question, parse_score(raw)))
    return answers


def group_by_question(answers):
    """Map each question id to the scores it received, in input order."""
    grouped = {}
    for a in answers:
        grouped.setdefault(a.question, []).append(a.value)
    return grouped
