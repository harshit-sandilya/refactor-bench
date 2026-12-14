"""Summary statistics for Likert-scale survey responses."""

import collections
import math
import statistics

from responses import LIKERT_MAX, LIKERT_MIN, group_by_question, read_answers

ROUNDING_DIGITS = 2
Z_95 = 1.96


def mean_score(scores: list[int]) -> float:
    """Return the arithmetic mean of ``scores``, or 0.0 when empty."""
    if not scores:
        return 0.0
    return round(statistics.fmean(scores), ROUNDING_DIGITS)


def spread(scores: list[int]) -> float:
    """Return the population standard deviation, or 0.0 for < 2 scores."""
    if len(scores) < 2:
        return 0.0
    return round(statistics.pstdev(scores), ROUNDING_DIGITS)


def distribution(scores: list[int]) -> dict[int, int]:
    """Count how many times each scale point was chosen, zeros included."""
    counts = collections.Counter(scores)
    points = range(LIKERT_MIN, LIKERT_MAX + 1)
    return {point: counts.get(point, 0) for point in points}


def percent_of(part: int, whole: int) -> float:
    """Return ``part`` as a percentage of ``whole`` (0.0 if whole is 0)."""
    if whole == 0:
        return 0.0
    return 100.0 * part / whole


def net_agreement(scores: list[int]) -> float:
    """Return percent agreeing (4-5) minus percent disagreeing (1-2).

    Neutral answers (3) count towards the total but towards neither side.
    """
    agree = sum(1 for s in scores if s >= 4)
    disagree = sum(1 for s in scores if s <= 2)
    total = len(scores)
    net = percent_of(agree, total) - percent_of(disagree, total)
    return round(net, 1)


def confidence_interval(
    scores: list[int], z: float = Z_95
) -> tuple[float, float]:
    """Return a normal-approximation confidence interval for the mean.

    Args:
        scores: Scores for a single question.
        z: Critical value; 1.96 gives a 95% interval.

    Returns:
        ``(low, high)`` rounded to two places, clamped to the scale.
    """
    if len(scores) < 2:
        centre = mean_score(scores)
        return centre, centre
    centre = statistics.fmean(scores)
    margin = z * statistics.stdev(scores) / math.sqrt(len(scores))
    low = max(LIKERT_MIN, centre - margin)
    high = min(LIKERT_MAX, centre + margin)
    return round(low, ROUNDING_DIGITS), round(high, ROUNDING_DIGITS)


def coerce_scores(cells: list[object]) -> list[int]:
    """Convert loosely typed cells to ints, dropping any that do not parse."""
    result = []
    for cell in cells:
        try:
            result.append(int(cell))
        except (TypeError, ValueError):
            continue
    return result


class QuestionSummary:
    """Aggregated statistics for one survey question."""

    def __init__(self, question: str, scores: list[int]) -> None:
        self.question = question
        self.responses = len(scores)
        self.mean = mean_score(scores)
        self.spread = spread(scores)
        self.net = net_agreement(scores)
        self.interval = confidence_interval(scores)
        self.counts = distribution(scores)

    def as_row(self) -> str:
        """Render the summary as one fixed-width report line."""
        low, high = self.interval
        return (
            f"{self.question:<8} n={self.responses:<3} mean={self.mean:.2f} "
            f"ci=[{low:.2f}, {high:.2f}] net={self.net:+.1f}"
        )


def summarize(text: str) -> dict[str, QuestionSummary]:
    """Parse survey CSV text and summarise every question in it."""
    grouped = group_by_question(read_answers(text))
    return {q: QuestionSummary(q, scores) for q, scores in grouped.items()}


def top_questions(
    text: str, limit: int = 3, skip: tuple[str, ...] = ()
) -> list[str]:
    """Return question ids ranked by mean score, best first.

    Ties are broken alphabetically. Questions listed in ``skip`` are
    left out of the ranking.
    """
    summaries = summarize(text)
    ranked = sorted(
        (s for s in summaries.values() if s.question not in skip),
        key=lambda s: (-s.mean, s.question),
    )
    return [s.question for s in ranked[:limit]]


def report(text: str) -> str:
    """Return a multi-line text report with one row per question."""
    summaries = summarize(text)
    return "\n".join(summaries[q].as_row() for q in sorted(summaries))
