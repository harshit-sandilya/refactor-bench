"""Human-readable text reports."""

import itertools
from typing import Any, Dict, Iterable, List, Tuple

Record = Dict[str, Any]

HIGH_VALUE_THRESHOLD = 50
_DETAIL_LINES = 3


def _record_lines(index: int, record: Record) -> List[str]:
    value = record["processed_value"]
    lines = [f"Item {index}: {value}\n"]
    if value > HIGH_VALUE_THRESHOLD:
        lines.append(f"  -> High value detected: {value}\n")
        lines.extend(
            f"    - Detail {number}\n" for number in range(1, _DETAIL_LINES + 1)
        )
    return lines


def value_report(indexed_records: Iterable[Tuple[int, Record]]) -> str:
    """Render one block per ``(index, record)`` pair, built with a single join."""
    return "".join(
        itertools.chain.from_iterable(
            _record_lines(index, record) for index, record in indexed_records
        )
    )
