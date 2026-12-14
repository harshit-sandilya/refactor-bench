"""The 8×8 board, square naming and material counting."""

FILES = "abcdefgh"
RANKS = "12345678"
EMPTY = "."
PIECE_VALUES = {"p": 1, "n": 3, "b": 3, "r": 5, "q": 9, "k": 0}
_START_RANKS = (
    "rnbqkbnr",
    "pppppppp",
    "........",
    "........",
    "........",
    "........",
    "PPPPPPPP",
    "RNBQKBNR",
)
# (row, col) of every square; row 0 is rank 8, col 0 is the a-file.
ALL_SQUARES = tuple(divmod(index, 8) for index in range(64))


def parse_square(name):
    """Return (row, col) for a name such as "e4"; ValueError if malformed."""
    if len(name) != 2 or name[0] not in FILES or name[1] not in RANKS:
        raise ValueError("bad square %r" % name)
    return 8 - int(name[1]), FILES.index(name[0])


def square_name(square):
    """Return the algebraic name ("e4") of a (row, col) square."""
    row, col = square
    return FILES[col] + str(8 - row)


def side_of(piece):
    """Return "white" for upper-case pieces, "black" otherwise."""
    return "white" if piece.isupper() else "black"


def _rank_fen(cells):
    """Return the FEN text of one rank: pieces, empty runs as digits."""
    parts = []
    empty_run = 0
    for piece in cells:
        if piece == EMPTY:
            empty_run += 1
            continue
        if empty_run:
            parts.append(str(empty_run))
        parts.append(piece)
        empty_run = 0
    if empty_run:
        parts.append(str(empty_run))
    return "".join(parts)


class Board:
    """Piece letters on an 8×8 grid ("." = empty)."""

    def __init__(self):
        self.grid = [list(rank) for rank in _START_RANKS]

    def get(self, square):
        """Return the piece letter on a (row, col) square."""
        row, col = square
        return self.grid[row][col]

    def put(self, square, piece):
        """Place piece (or EMPTY) on a (row, col) square."""
        row, col = square
        self.grid[row][col] = piece

    def placement(self):
        """Return the piece-placement field of FEN."""
        return "/".join(_rank_fen(rank) for rank in self.grid)

    def material(self):
        """Return {"white": points, "black": points} for pieces on the board."""
        totals = {"white": 0, "black": 0}
        occupied = (self.get(square) for square in ALL_SQUARES)
        for piece in occupied:
            if piece != EMPTY:
                totals[side_of(piece)] += PIECE_VALUES[piece.lower()]
        return totals
