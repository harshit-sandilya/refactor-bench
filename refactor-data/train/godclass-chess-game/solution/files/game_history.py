"""Record of played moves supporting undo and capture lists."""

from dataclasses import dataclass

from board import EMPTY, PIECE_VALUES, side_of


@dataclass(frozen=True)
class MoveRecord:
    """Everything needed to replay or take back one move."""

    src: tuple
    dst: tuple
    piece: str
    captured: str
    san: str


def _capture_order(piece):
    return -PIECE_VALUES[piece], piece


class MoveHistory:
    """Moves in the order they were played."""

    def __init__(self):
        self._records = []

    def push(self, record):
        """Append a played move."""
        self._records.append(record)

    def pop(self):
        """Remove and return the last move; IndexError when there is none."""
        if not self._records:
            raise IndexError("nothing to undo")
        return self._records.pop()

    def sans(self):
        """Return the notation of every move played."""
        return [record.san for record in self._records]

    def _captures(self):
        taken = {"white": [], "black": []}
        for record in self._records:
            if record.captured != EMPTY:
                taken[side_of(record.piece)].append(record.captured.lower())
        return taken

    def captured_by_side(self):
        """Return {side: captured piece letters, most valuable first}."""
        return {
            side: sorted(pieces, key=_capture_order)
            for side, pieces in self._captures().items()
        }
