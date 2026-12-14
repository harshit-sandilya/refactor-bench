"""Movement rules per piece type (no check, castling or en passant)."""

from board import EMPTY


def _offsets(src, dst):
    return dst[0] - src[0], dst[1] - src[1]


def _path_clear(board, src, dst):
    """True when every square strictly between src and dst is empty."""
    d_row, d_col = _offsets(src, dst)
    step_row = (d_row > 0) - (d_row < 0)
    step_col = (d_col > 0) - (d_col < 0)
    row, col = src[0] + step_row, src[1] + step_col
    while (row, col) != dst:
        if board.get((row, col)) != EMPTY:
            return False
        row, col = row + step_row, col + step_col
    return True


def _pawn_double_step(board, src, d_row, forward, white):
    start_row = 6 if white else 1
    in_between = (src[0] + forward, src[1])
    on_start = src[0] == start_row
    return d_row == 2 * forward and on_start and board.get(in_between) == EMPTY


def _pawn(board, src, dst):
    white = board.get(src).isupper()
    forward = -1 if white else 1
    d_row, d_col = _offsets(src, dst)
    target_empty = board.get(dst) == EMPTY
    if d_col == 0:
        return target_empty and (
            d_row == forward or _pawn_double_step(board, src, d_row, forward, white)
        )
    return abs(d_col) == 1 and d_row == forward and not target_empty


def _knight(board, src, dst):
    d_row, d_col = _offsets(src, dst)
    return {abs(d_row), abs(d_col)} == {1, 2}


def _king(board, src, dst):
    d_row, d_col = _offsets(src, dst)
    return max(abs(d_row), abs(d_col)) == 1


def _straight(src, dst):
    d_row, d_col = _offsets(src, dst)
    return d_row == 0 or d_col == 0


def _diagonal(src, dst):
    d_row, d_col = _offsets(src, dst)
    return abs(d_row) == abs(d_col)


def _rook(board, src, dst):
    return _straight(src, dst) and _path_clear(board, src, dst)


def _bishop(board, src, dst):
    return _diagonal(src, dst) and _path_clear(board, src, dst)


def _queen(board, src, dst):
    lined_up = _straight(src, dst) or _diagonal(src, dst)
    return lined_up and _path_clear(board, src, dst)


_RULES = {
    "p": _pawn,
    "n": _knight,
    "b": _bishop,
    "r": _rook,
    "q": _queen,
    "k": _king,
}


def is_legal(board, src, dst):
    """True when the piece on src may move to (or capture on) dst."""
    piece = board.get(src)
    target = board.get(dst)
    if piece == EMPTY or src == dst:
        return False
    if target != EMPTY and target.isupper() == piece.isupper():
        return False
    return _RULES[piece.lower()](board, src, dst)
