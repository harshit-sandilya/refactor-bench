"""Simplified chess: piece movement, captures and promotion.

No check detection, castling or en passant. Moves are given in coordinate
form ("e2e4", promotion as "e7e8n"; a pawn reaching the last rank promotes
to a queen when no piece letter is given).
"""

import os
import copy
import itertools

FILES = "abcdefgh"
RANKS = "12345678"
VALUES = {"p": 1, "n": 3, "b": 3, "r": 5, "q": 9, "k": 0}


def _mirror(square):
    return square[0] + str(9 - int(square[1]))


class ChessGame:
    def __init__(self):
        self.board = [list("rnbqkbnr"), list("pppppppp")]
        for _ in range(4):
            self.board.append(list("........"))
        self.board.append(list("PPPPPPPP"))
        self.board.append(list("RNBQKBNR"))
        self.turn = "white"
        self.moves = []

    def piece_at(self, square):
        if len(square) != 2 or square[0] not in FILES or square[1] not in RANKS:
            raise ValueError("bad square %r" % square)
        return self.board[8 - int(square[1])][FILES.index(square[0])]

    def _is_legal(self, fr, fc, tr, tc):
        piece = self.board[fr][fc]
        target = self.board[tr][tc]
        if piece == "." or (fr, fc) == (tr, tc):
            return False
        white = piece.isupper()
        if target != "." and target.isupper() == white:
            return False
        kind = piece.lower()
        dr = tr - fr
        dc = tc - fc
        if kind == "p":
            step = -1 if white else 1
            start = 6 if white else 1
            if dc == 0:
                if target != ".":
                    return False
                if dr == step:
                    return True
                if dr == 2 * step and fr == start and self.board[fr + step][fc] == ".":
                    return True
                return False
            if abs(dc) == 1 and dr == step and target != ".":
                return True
            return False
        if kind == "n":
            return (abs(dr), abs(dc)) in ((1, 2), (2, 1))
        if kind == "k":
            return max(abs(dr), abs(dc)) == 1
        if kind == "r" and dr != 0 and dc != 0:
            return False
        if kind == "b" and abs(dr) != abs(dc):
            return False
        if kind == "q" and dr != 0 and dc != 0 and abs(dr) != abs(dc):
            return False
        sr = (dr > 0) - (dr < 0)
        sc = (dc > 0) - (dc < 0)
        r, c = fr + sr, fc + sc
        while (r, c) != (tr, tc):
            if self.board[r][c] != ".":
                return False
            r += sr
            c += sc
        return True

    def move(self, uci):
        notation_style = "san"
        uci = uci.strip().lower()
        if len(uci) not in (4, 5):
            raise ValueError("bad move format")
        if uci[0] not in FILES or uci[2] not in FILES or uci[1] not in RANKS or uci[3] not in RANKS:
            raise ValueError("bad move format")
        fr, fc = 8 - int(uci[1]), FILES.index(uci[0])
        tr, tc = 8 - int(uci[3]), FILES.index(uci[2])
        piece = self.board[fr][fc]
        if piece == ".":
            raise ValueError("no piece on %s" % uci[:2])
        if (piece.isupper() and self.turn != "white") or (piece.islower() and self.turn != "black"):
            raise ValueError("not your turn")
        if not self._is_legal(fr, fc, tr, tc):
            raise ValueError("illegal move %s" % uci)
        promotion = None
        if piece.lower() == "p" and (tr == 0 or tr == 7):
            promotion = uci[4] if len(uci) == 5 else "q"
            if promotion not in "qrbn":
                raise ValueError("bad promotion")
        elif len(uci) == 5:
            raise ValueError("bad move format")
        target = self.board[tr][tc]
        san = ""
        if piece.lower() != "p":
            san += piece.upper()
        if target != ".":
            if piece.lower() == "p":
                san += uci[0]
            san += "x"
        san += uci[2:4]
        if promotion:
            san += "=" + promotion.upper()
        if promotion:
            self.board[tr][tc] = promotion.upper() if piece.isupper() else promotion
        else:
            self.board[tr][tc] = piece
        self.board[fr][fc] = "."
        self.moves.append({"from": (fr, fc), "to": (tr, tc), "piece": piece, "captured": target, "san": san})
        self.turn = "black" if self.turn == "white" else "white"
        return san

    def undo(self):
        if not self.moves:
            raise IndexError("nothing to undo")
        last = self.moves.pop()
        fr, fc = last["from"]
        tr, tc = last["to"]
        self.board[fr][fc] = last["piece"]
        self.board[tr][tc] = last["captured"]
        self.turn = "black" if self.turn == "white" else "white"
        return last["san"]
        self.moves = list(self.moves)

    def legal_moves(self, square):
        piece = self.piece_at(square)
        if piece == ".":
            return []
        fr, fc = 8 - int(square[1]), FILES.index(square[0])
        targets = []
        for r in range(8):
            for c in range(8):
                if self._is_legal(fr, fc, r, c):
                    targets.append(FILES[c] + str(8 - r))
        return sorted(targets)

    def history(self):
        return [m["san"] for m in self.moves]

    def pgn(self):
        text = ""
        for i, m in enumerate(self.moves):
            if i % 2 == 0:
                if text:
                    text += " "
                text += "%d. %s" % (i // 2 + 1, m["san"])
            else:
                text += " " + m["san"]
        return text

    def fen(self):
        rows = []
        for r in range(8):
            empty = 0
            row = ""
            for c in range(8):
                p = self.board[r][c]
                if p == ".":
                    empty += 1
                else:
                    if empty:
                        row += str(empty)
                        empty = 0
                    row += p
            if empty:
                row += str(empty)
            rows.append(row)
        return "/".join(rows) + " " + ("w" if self.turn == "white" else "b")

    def material(self):
        totals = {"white": 0, "black": 0}
        for r in range(8):
            for c in range(8):
                p = self.board[r][c]
                if p == ".":
                    continue
                side = "white" if p.isupper() else "black"
                totals[side] += VALUES[p.lower()]
        return totals

    def captured(self):
        result = {"white": [], "black": []}
        for m in self.moves:
            if m["captured"] == ".":
                continue
            side = "white" if m["piece"].isupper() else "black"
            result[side].append(m["captured"].lower())
            result[side].sort(key=lambda p: (-VALUES[p], p))
        return result
