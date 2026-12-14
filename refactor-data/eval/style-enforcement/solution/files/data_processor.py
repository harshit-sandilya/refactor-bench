"""Utilities for loading, validating, summarising and exporting records.

Records are plain dictionaries, typically loaded from a JSON file.
"""

import json
import os
from typing import Any

Record = dict[str, Any]

MAX_ITEMS = 100


class DataProcessor:
    """Loads records from a JSON file and transforms the active ones.

    Attributes:
        file_path: Path of the JSON file to read.
        data: Parsed file contents, or ``None`` until ``read_data`` succeeds.
    """

    def __init__(self, file_path: str) -> None:
        self.file_path = file_path
        self.data: Any = None

    def read_data(self) -> bool:
        """Load ``self.data`` from ``self.file_path``.

        Returns:
            True if the file was read and parsed, False otherwise.
        """
        try:
            with open(self.file_path) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            return False
        return True

    def process_records(self, records: list[Record]) -> list[Record]:
        """Transform every active record.

        Args:
            records: Records to process. Only those with a truthy
                ``active`` field are kept.

        Returns:
            The transformed active records, in their original order.
        """
        result = []
        for record in records:
            if record.get("active", False):
                processed = self._transform(record)
                if processed:
                    result.append(processed)
        return result

    def _transform(self, item: Record) -> Record | None:
        """Double numeric fields and upper-case the rest, dropping private keys.

        Keys starting with an underscore are omitted from the result.
        """
        if not item:
            return None

        new_item = {}
        for key, value in item.items():
            if key.startswith("_"):
                continue
            if isinstance(value, (int, float)):
                new_item[key] = value * 2
            else:
                new_item[key] = str(value).upper()
        return new_item


def calculate_stats(data: list[Record]) -> dict[str, float]:
    """Calculate summary statistics over the ``value`` field of records.

    Only active records contribute to the total, but the mean is taken over all
    records.

    Args:
        data: Records with optional ``value`` and ``active`` fields.

    Returns:
        A dict with ``total``, ``count``, ``mean`` and ``above_mean_count``
        (the number of active records whose value exceeds the mean).
    """
    active = [item for item in data if item.get("active", False)]
    total = sum(item.get("value", 0) for item in active)
    count = len(data)
    mean_val = total / count if count > 0 else 0

    above_mean = [item for item in active if item.get("value", 0) > mean_val]

    return {
        "total": total,
        "count": count,
        "mean": mean_val,
        "above_mean_count": len(above_mean),
    }


def validate_data(data: Any) -> bool:
    """Check that ``data`` is a list of dicts that all have an ``id`` key.

    Args:
        data: Candidate record list.

    Returns:
        True if ``data`` is a list whose items are dicts containing ``id``.
    """
    if not isinstance(data, list):
        return False
    return all(isinstance(item, dict) and "id" in item for item in data)


class DataExporter:
    """Writes records to files inside an output directory.

    Attributes:
        output_dir: Directory that exported files are written to.
    """

    def __init__(self, output_dir: str) -> None:
        self.output_dir = output_dir

    def export_to_json(self, data: Any, filename: str) -> bool:
        """Write ``data`` as indented JSON to ``output_dir/filename``.

        Args:
            data: JSON-serialisable object to write.
            filename: Name of the file to create inside ``output_dir``.

        Returns:
            True once the file has been written.
        """
        output_path = os.path.join(self.output_dir, filename)
        with open(output_path, "w") as f:
            json.dump(data, f, indent=2)
        return True


def process_batch(items: list[Any], batch_size: int = 10) -> list[list[Record]]:
    """Split ``items`` into batches, keeping copies of the dict items only.

    Args:
        items: Items to batch.
        batch_size: Maximum number of input items per batch.

    Returns:
        One list per batch containing shallow copies of its dict items.
    """
    batches = []
    for start in range(0, len(items), batch_size):
        batch = items[start:start + batch_size]
        dicts = [item for item in batch if isinstance(item, dict)]
        batches.append([item.copy() for item in dicts])
    return batches


# Backwards-compatible aliases for the pre-PEP 8 public names.
dataProcessor = DataProcessor
CalculateStats = calculate_stats


if __name__ == "__main__":
    processor = DataProcessor("data.json")
    if processor.read_data():
        stats = calculate_stats(processor.data)
        print(
            f"Processed {stats['count']} items with mean {stats['mean']:.2f}"
        )
