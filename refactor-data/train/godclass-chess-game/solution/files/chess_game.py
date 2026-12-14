"""Simplified chess: piece movement, captures and promotion.

No check detection, castling or en passant. Moves are given in coordinate
form ("e2e4", promotion as "e7e8n"; a pawn reaching the last rank promotes
to a queen when no piece letter is given).
"""

from board import ALL_SQUARES, EMPTY, Board, parse_square, side_of, square_name
from game_history import MoveHistory, MoveRecord
from move_rules import is_legal
from notation import move_san, movetext, parse_move, promotion_choice

_OTHER_SIDE = {"white": "black", "black": "white"}


class ChessGame:
    """Game facade: board state, move validation, notation and history."""

    def __init__(self):
        self.board = Board()
        self.log = MoveHistory()
        self.turn = "white"

    def piece_at(self, square):
        """Return the piece letter on a named square ("." when empty)."""
        return self.board.get(parse_square(square))

    def _check_mover(self, piece, uci):
        if piece == EMPTY:
            raise ValueError("no piece on %s" % uci[:2])
        if side_of(piece) != self.turn:
            raise ValueError("not your turn")

    def move(self, text):
        """Play a coordinate move and return its algebraic notation."""
        uci, src, dst = parse_move(text)
        piece = self.board.get(src)
        self._check_mover(piece, uci)
        if not is_legal(self.board, src, dst):
            raise ValueError("illegal move %s" % uci)
        promotion = promotion_choice(piece, dst, uci)
        captured = self.board.get(dst)
        san = move_san(piece, uci, captured, promotion)
        if promotion:
            piece_after = promotion.upper() if piece.isupper() else promotion
        else:
            piece_after = piece
        self.board.put(dst, piece_after)
        self.board.put(src, EMPTY)
        self.log.push(MoveRecord(src, dst, piece, captured, san))
        self.turn = _OTHER_SIDE[self.turn]
        return san

    def undo(self):
        """Take back the last move and return its notation."""
        last = self.log.pop()
        self.board.put(last.src, last.piece)
        self.board.put(last.dst, last.captured)
        self.turn = _OTHER_SIDE[self.turn]
        return last.san

    def legal_moves(self, square):
        """Return the sorted names of squares the piece on square can reach."""
        src = parse_square(square)
        if self.board.get(src) == EMPTY:
            return []
        return sorted(
            square_name(dst) for dst in ALL_SQUARES if is_legal(self.board, src, dst)
        )

    def history(self):
        """Return the notation of every move played so far."""
        return self.log.sans()

    def pgn(self):
        """Return numbered movetext for the game so far."""
        return movetext(self.log.sans())

    def fen(self):
        """Return FEN piece placement plus side to move ("w"/"b")."""
        return self.board.placement() + " " + ("w" if self.turn == "white" else "b")

    def material(self):
        """Return material points per side."""
        return self.board.material()

    def captured(self):
        """Return {side: pieces that side captured, most valuable first}."""
        return self.log.captured_by_side()
