"""Median-distance outlier detection.

A value is an outlier when the (upper) median of its distances to every
other value exceeds a limit. The original computed and sorted the full
distance list for every value (O(n² log n)). Whether that median exceeds
the limit only depends on *how many* distances exceed it, which can be
counted with two bisections on the sorted values — O(n log n) overall.
"""

import bisect
from typing import Sequence


def _count_farther_than(
    sorted_values: Sequence[float], value: float, limit: float
) -> int:
    """Count elements farther than ``limit`` from ``value``.

    ``sorted_values`` must be ascending. Far elements below ``value`` form a
    prefix and far elements above it form a suffix; both boundaries are
    found by bisection.
    """
    split = bisect.bisect_left(sorted_values, value)
    far_below = bisect.bisect_left(
        sorted_values, True, 0, split, key=lambda other: not (value - other > limit)
    )
    far_above_start = bisect.bisect_left(
        sorted_values,
        True,
        split,
        len(sorted_values),
        key=lambda other: other - value > limit,
    )
    return far_below + len(sorted_values) - far_above_start


class MedianDistanceOutlierDetector:
    """Flags values whose median distance to all other values exceeds a limit."""

    def __init__(self, values: Sequence[float], limit: float) -> None:
        self._sorted = sorted(values)
        self._limit = limit
        # Each value is compared against the other ``len(values) - 1``.
        self._distance_count = len(values) - 1
        self._median_index = self._distance_count // 2

    def is_outlier(self, value: float) -> bool:
        """Return ``True`` if ``value``'s median distance exceeds the limit."""
        if self._distance_count == 0:
            # No other values: the median distance defaults to 0.
            return 0 > self._limit

        far = _count_farther_than(self._sorted, value, self._limit)
        if 0 > self._limit:
            far -= 1  # the value's zero distance to itself is not compared
        # Sorted distances d[0..m-1]: d[median] > limit  <=>  at least
        # ``m - median`` distances exceed the limit.
        return far >= self._distance_count - self._median_index
