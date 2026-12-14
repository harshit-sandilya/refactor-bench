"""Parsing coordinate moves and writing short algebraic notation."""

from board import EMPTY, parse_square

PROMOTION_PIECES = "qrbn"


def parse_move(text):
    """Return (uci, src, dst) for text like "e2e4" or "e7e8n"."""
    uci = text.strip().lower()
    if len(uci) not in (4, 5):
        raise ValueError("bad move format")
    try:
        src, dst = parse_square(uci[0:2]), parse_square(uci[2:4])
    except ValueError:
        raise ValueError("bad move format") from None
    return uci, src, dst


def promotion_choice(piece, dst, uci):
    """Return the promotion letter for this move, or None when not promoting."""
    if piece.lower() == "p" and dst[0] in (0, 7):
        promotion = uci[4:] or "q"
        if promotion not in PROMOTION_PIECES:
            raise ValueError("bad promotion")
        return promotion
    if len(uci) == 5:
        raise ValueError("bad move format")
    return None


def move_san(piece, uci, captured, promotion):
    """Return short algebraic notation such as "Nf3", "exd5" or "e8=Q"."""
    is_pawn = piece.lower() == "p"
    text = "" if is_pawn else piece.upper()
    if captured != EMPTY:
        text += (uci[0] if is_pawn else "") + "x"
    text += uci[2:4]
    return text + ("=" + promotion.upper() if promotion else "")


def movetext(sans):
    """Return numbered movetext: "1. e4 e5 2. Nf3"."""
    return " ".join(
        "%d. %s" % (i // 2 + 1, " ".join(sans[i:i + 2]))
        for i in range(0, len(sans), 2)
    )
