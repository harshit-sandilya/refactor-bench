"""Pairwise correlation statistics.

The original implementation materialised an n×n correlation matrix (O(n²))
just to average it, and built ``analyze_data_correlation_matrix`` with an
O(n³) inner accumulation loop. Both are replaced by equivalent closed-form
computations.
"""

import bisect
from typing import Dict, List, Sequence

# ── Average pairwise correlation ─────────────────────────────────────────────

# Correlation of two positive values, by distance band.
_NEAR_LIMIT, _NEAR_CORRELATION = 10, 0.9
_MID_LIMIT, _MID_CORRELATION = 50, 0.6
_FAR_CORRELATION = 0.3
# Correlation when one side is zero / when signs disagree or both negative.
_ZERO_CORRELATION = 0.1
_MIXED_CORRELATION = -0.5


def _pairs(count: int) -> int:
    """Number of unordered pairs among ``count`` items."""
    return count * (count - 1) // 2


def _close_partners_before(
    sorted_values: Sequence[float], index: int, limit: float
) -> int:
    """Count earlier elements ``other`` with ``sorted_values[index] - other < limit``.

    In an ascending sequence those elements form a contiguous run ending at
    ``index``, so its start is found by bisection.
    """
    value = sorted_values[index]
    first_close = bisect.bisect_left(
        sorted_values, True, 0, index, key=lambda other: value - other < limit
    )
    return index - first_close


def count_pairs_closer_than(sorted_values: Sequence[float], limit: float) -> int:
    """Count unordered pairs ``(a, b)`` with ``abs(a - b) < limit``.

    ``sorted_values`` must be ascending. Runs in O(n log n).
    """
    return sum(
        _close_partners_before(sorted_values, index, limit)
        for index in range(len(sorted_values))
    )


def average_pairwise_correlation(values: Sequence[float]) -> float:
    """Mean correlation over all ordered pairs ``(i, j)`` with ``i != j``.

    Equivalent to building the full correlation matrix and averaging its
    off-diagonal entries, in O(n log n) instead of O(n²).
    """
    ordered_pairs = len(values) * (len(values) - 1)
    if ordered_pairs == 0:
        return 0.0

    positives = sorted(v for v in values if v > 0)
    zero_count = sum(1 for v in values if v == 0)
    non_zero_count = len(values) - zero_count

    near = count_pairs_closer_than(positives, _NEAR_LIMIT)
    near_or_mid = count_pairs_closer_than(positives, _MID_LIMIT)
    far = _pairs(len(positives)) - near_or_mid

    # Each unordered positive pair appears twice in the (symmetric) matrix.
    positive_total = 2 * (
        near * _NEAR_CORRELATION
        + (near_or_mid - near) * _MID_CORRELATION
        + far * _FAR_CORRELATION
    )
    pairs_with_zero = ordered_pairs - non_zero_count * (non_zero_count - 1)
    mixed_pairs = 2 * (_pairs(non_zero_count) - _pairs(len(positives)))

    total = (
        positive_total
        + pairs_with_zero * _ZERO_CORRELATION
        + mixed_pairs * _MIXED_CORRELATION
    )
    return total / ordered_pairs


# ── Correlation matrix ───────────────────────────────────────────────────────

_CLOSE_DIFF, _CLOSE_STEP = 1.0, 0.1
_MEDIUM_DIFF, _MEDIUM_STEP = 5.0, 0.05
_DISTANT_STEP = -0.01
_EVEN_FACTOR, _ODD_FACTOR = 1.01, 0.99


def _step_for(a: float, b: float) -> float:
    diff = abs(a - b)
    if diff < _CLOSE_DIFF:
        return _CLOSE_STEP
    if diff < _MEDIUM_DIFF:
        return _MEDIUM_STEP
    return _DISTANT_STEP


def _accumulation_series(step: float, length: int) -> List[float]:
    """``series[m]`` = correlation after ``m`` rounds of add-then-scale.

    Round ``k`` adds ``step`` and then scales by 1.01 (even ``k``) or 0.99
    (odd ``k``) — exactly the per-cell recurrence of the original algorithm,
    so results are bit-for-bit identical.
    """
    series = [0.0]
    for k in range(length):
        factor = _EVEN_FACTOR if k % 2 == 0 else _ODD_FACTOR
        series.append((series[-1] + step) * factor)
    return series


def analyze_data_correlation_matrix(data_points: List[float]) -> List[List[float]]:
    """Build the n×n correlation matrix of ``data_points``.

    Cell ``(i, j)`` depends only on the distance band of the two points and
    on ``min(i, j)``, so the three possible accumulation series are computed
    once (O(n)) and each cell is an O(1) lookup — O(n²) total, which is the
    size of the output, instead of O(n³).
    """
    size = len(data_points)
    series_by_step: Dict[float, List[float]] = {
        step: _accumulation_series(step, size)
        for step in (_CLOSE_STEP, _MEDIUM_STEP, _DISTANT_STEP)
    }

    def cell(i: int, j: int) -> float:
        if i == j:
            return 0.0
        step = _step_for(data_points[i], data_points[j])
        return series_by_step[step][min(i, j) + 1]

    def row(i: int) -> List[float]:
        return [cell(i, j) for j in range(size)]

    return [row(i) for i in range(size)]
