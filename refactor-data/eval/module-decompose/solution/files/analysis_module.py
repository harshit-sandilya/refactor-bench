"""Data analysis API.

``DataAnalyzer`` and the module-level helpers are thin orchestration over
the focused building blocks in the ``data_analysis`` package; see that
package for the algorithms (all O(n log n) or better, except building the
n×n correlation matrix, which is bounded by its output size).
"""

from typing import Any, Dict, List, Optional

from data_analysis import correlation
from data_analysis import outliers
from data_analysis import patterns
from data_analysis import preprocessing
from data_analysis import reporting
from data_analysis import transforms
from data_analysis.correlation import analyze_data_correlation_matrix

Record = Dict[str, Any]

_CORRELATION_WEIGHT = 0.7
_PATTERN_WEIGHT = 0.3
_OUTLIER_DISTANCE_SCALE = 10
_MIN_OUTLIER_SAMPLE = 3


class DataAnalyzer:
    """Preprocesses a list of records and runs analyses over them."""

    analyze_data_correlation_matrix = staticmethod(analyze_data_correlation_matrix)

    def __init__(self, data: List[Record]):
        self.data = data
        self.preprocessed = False

    def _ensure_preprocessed(self) -> None:
        if not self.preprocessed:
            self.preprocess_data()

    def _processed_values(self) -> List[Any]:
        """``processed_value`` of each record, defaulting to 0 when absent."""
        return [record.get("processed_value", 0) for record in self.data]

    def preprocess_data(self) -> None:
        """Replace ``self.data`` with its preprocessed records."""
        preprocessed = map(preprocessing.preprocess_record, self.data)
        self.data = [record for record in preprocessed if record is not None]
        self.preprocessed = True

    def analyze_complexity(self) -> Dict[str, float]:
        """Combine average pairwise correlation and trend pattern score."""
        self._ensure_preprocessed()
        if not self.data:
            return {"complexity_score": 0.0}

        values = self._processed_values()
        avg_correlation = correlation.average_pairwise_correlation(values)
        pattern_score = patterns.trend_pattern_score(values)
        return {
            "complexity_score": (
                avg_correlation * _CORRELATION_WEIGHT + pattern_score * _PATTERN_WEIGHT
            ),
            "avg_correlation": avg_correlation,
            "pattern_score": pattern_score,
        }

    def find_outliers(self, threshold: float = 3.0) -> List[Record]:
        """Return records whose median distance to the others is too large."""
        self._ensure_preprocessed()
        if len(self.data) < _MIN_OUTLIER_SAMPLE:
            return []

        valued = [record for record in self.data if "processed_value" in record]
        if not valued:
            return []

        detector = outliers.MedianDistanceOutlierDetector(
            [record["processed_value"] for record in valued],
            limit=threshold * _OUTLIER_DISTANCE_SCALE,
        )
        return [
            record
            for record in valued
            if detector.is_outlier(record["processed_value"])
        ]

    def recursive_analysis(self, depth: int = 0, max_depth: int = 5) -> Dict[str, Any]:
        """Build the analysis tree from ``depth`` down to ``max_depth``.

        Both children of every node are identical, so the tree is built
        bottom-up in O(max_depth) with each level's subtree shared by its
        ``left`` and ``right`` keys (previously O(n · 2^max_depth)).
        """
        if depth >= max_depth:
            return {"depth": depth, "analysis": "max_depth_reached"}
        if not self.data:
            return {"depth": depth, "analysis": "no_data"}

        node: Dict[str, Any] = {"depth": max_depth, "analysis": "max_depth_reached"}
        for level in range(max_depth - 1, depth - 1, -1):
            node = {
                "depth": level,
                "left": node,
                "right": node,
                "data_count": len(self.data),
                "analysis": f"analyzed_{level}",
            }
        return node

    def string_concatenation_analysis(self) -> str:
        """Render a text report of every record with a processed value."""
        return reporting.value_report(
            (index, record)
            for index, record in enumerate(self.data)
            if "processed_value" in record
        )

    def complex_data_transformation(self) -> List[Record]:
        """Transform every record that has a processed value."""
        return [
            transforms.transform_record(record)
            for record in self.data
            if "processed_value" in record
        ]


def validate_and_normalize_data(data: List[Record]) -> Optional[List[Record]]:
    """Validate and normalise ``data``.

    Returns ``None`` when ``data`` is empty, when more than 30% of the
    records produced errors, or when no record survived validation.
    """
    if not data:
        return None

    results = [preprocessing.normalize_record(record) for record in data]
    error_count = sum(errors for _, errors in results)
    if error_count > len(data) * 0.3:
        return None

    normalized = [record for record, _ in results if record is not None]
    return normalized or None
