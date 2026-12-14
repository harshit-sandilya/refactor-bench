"""Trend pattern scoring over ordered triples of positive values.

For every index triple ``i < j < k`` whose values are all positive:

* +1.0 if consecutive values are close (``abs(a - b) < 5``), otherwise
* +0.5 if the triple is strictly monotonic (increasing or decreasing).

The original enumerated all triples (O(n³)). Here every element is treated
as the middle ``j`` of its triples, and the numbers of qualifying partners
on its left and right are counted with a Fenwick tree over value ranks.
That gives O(n log n) overall with bit-identical results (all partial
scores are exact multiples of 0.5).
"""

import bisect
import collections
import itertools
from dataclasses import dataclass
from typing import Callable, List, Sequence, Tuple

CLOSE_LIMIT = 5
_CLOSE_SCORE = 1.0
_MONOTONIC_SCORE = 0.5


class _FenwickCounter:
    """Prefix-count structure over ranks ``0 .. size - 1``."""

    def __init__(self, size: int) -> None:
        self._tree = [0] * (size + 1)

    def add(self, rank: int) -> None:
        """Record one occurrence of ``rank``."""
        index = rank + 1
        while index < len(self._tree):
            self._tree[index] += 1
            index += index & -index

    def count_below(self, rank: int) -> int:
        """Return how many recorded ranks are strictly below ``rank``."""
        total = 0
        index = rank
        while index > 0:
            total += self._tree[index]
            index -= index & -index
        return total


@dataclass(frozen=True)
class _RankBands:
    """Rank boundaries of the values that are close to a middle value.

    Ranks ``[close_lo, rank)`` are close and smaller, ``rank`` is equal and
    ``(rank, close_hi)`` are close and larger.
    """

    rank: int
    close_lo: int
    close_hi: int


@dataclass(frozen=True)
class _BandCounts:
    """How many partner values fall in each band around a middle value."""

    smaller: int
    larger: int
    equal: int
    close_smaller: int
    close_larger: int

    @property
    def close(self) -> int:
        return self.close_smaller + self.equal + self.close_larger

    def minus(self, other: "_BandCounts") -> "_BandCounts":
        return _BandCounts(
            self.smaller - other.smaller,
            self.larger - other.larger,
            self.equal - other.equal,
            self.close_smaller - other.close_smaller,
            self.close_larger - other.close_larger,
        )


# The middle element itself, to be excluded from its own partner counts.
_MIDDLE = _BandCounts(smaller=0, larger=0, equal=1, close_smaller=0, close_larger=0)


def _rank_bands(ranked: Sequence[float], value: float) -> _RankBands:
    rank = bisect.bisect_left(ranked, value)
    close_lo = bisect.bisect_left(
        ranked, True, 0, rank, key=lambda other: value - other < CLOSE_LIMIT
    )
    close_hi = bisect.bisect_left(
        ranked,
        True,
        rank + 1,
        len(ranked),
        key=lambda other: other - value >= CLOSE_LIMIT,
    )
    return _RankBands(rank, close_lo, close_hi)


def _band_counts(
    count_below: Callable[[int], int], total: int, bands: _RankBands
) -> _BandCounts:
    """Summarise a multiset of ranks (given by ``count_below``) per band."""
    below_rank = count_below(bands.rank)
    through_rank = count_below(bands.rank + 1)
    return _BandCounts(
        smaller=below_rank,
        larger=total - through_rank,
        equal=through_rank - below_rank,
        close_smaller=below_rank - count_below(bands.close_lo),
        close_larger=count_below(bands.close_hi) - through_rank,
    )


def _left_partner_counts(
    bands: Sequence[_RankBands], rank_count: int
) -> List[_BandCounts]:
    """Band counts of the elements preceding each position."""
    seen = _FenwickCounter(rank_count)
    counts = []
    for position, band in enumerate(bands):
        counts.append(_band_counts(seen.count_below, position, band))
        seen.add(band.rank)
    return counts


def _middle_contribution(left: _BandCounts, right: _BandCounts) -> Tuple[int, int]:
    """Return ``(close_triples, monotonic_but_not_close_triples)``."""
    close = left.close * right.close
    monotonic = left.larger * right.smaller + left.smaller * right.larger
    close_and_monotonic = (
        left.close_larger * right.close_smaller
        + left.close_smaller * right.close_larger
    )
    return close, monotonic - close_and_monotonic


def trend_pattern_score(values: Sequence[float]) -> float:
    """Score close / monotonic ordered triples of the positive ``values``."""
    positives = [value for value in values if value > 0]
    ranked = sorted(set(positives))
    bands = [_rank_bands(ranked, value) for value in positives]

    per_rank = collections.Counter(band.rank for band in bands)
    cumulative = list(
        itertools.accumulate((per_rank[r] for r in range(len(ranked))), initial=0)
    )

    def whole_counts(band: _RankBands) -> _BandCounts:
        return _band_counts(cumulative.__getitem__, len(positives), band)

    left_counts = _left_partner_counts(bands, len(ranked))
    contributions = [
        _middle_contribution(left, whole_counts(band).minus(left).minus(_MIDDLE))
        for band, left in zip(bands, left_counts, strict=True)
    ]
    close_total = sum(close for close, _ in contributions)
    monotonic_total = sum(monotonic for _, monotonic in contributions)
    return close_total * _CLOSE_SCORE + monotonic_total * _MONOTONIC_SCORE
