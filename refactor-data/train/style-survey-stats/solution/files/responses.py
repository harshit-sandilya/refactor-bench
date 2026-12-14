"""Parsing helpers that turn raw survey CSV text into scored answers."""

import csv

LIKERT_MIN = 1
LIKERT_MAX = 5


class MalformedRowError(ValueError):
    """Raised when a survey row or score cell cannot be interpreted."""


class Answer:
    """One respondent's score for one question."""

    def __init__(self, respondent: str, question: str, value: int) -> None:
        self.respondent = respondent
        self.question = question
        self.value = value

    def __repr__(self) -> str:
        return f"Answer({self.respondent!r}, {self.question!r}, {self.value})"


def parse_score(raw: str) -> int:
    """Convert a raw Likert cell into an in-range integer score.

    Args:
        raw: Cell text such as ``" 4 "``.

    Returns:
        The parsed score.

    Raises:
        MalformedRowError: If the text is not an integer in range.
    """
    try:
        score = int(raw.strip())
    except ValueError as exc:
        raise MalformedRowError(f"not a number: {raw!r}") from exc
    if not LIKERT_MIN <= score <= LIKERT_MAX:
        raise MalformedRowError(f"score out of range: {score}")
    return score


def read_answers(text: str) -> list[Answer]:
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
            raise MalformedRowError(f"expected 3 columns, got {len(row)}")
        respondent, question, raw = (cell.strip() for cell in row)
        if not raw:
            continue
        answers.append(Answer(respondent, question, parse_score(raw)))
    return answers


def group_by_question(answers: list[Answer]) -> dict[str, list[int]]:
    """Map each question id to the scores it received, in input order."""
    grouped: dict[str, list[int]] = {}
    for answer in answers:
        grouped.setdefault(answer.question, []).append(answer.value)
    return grouped
