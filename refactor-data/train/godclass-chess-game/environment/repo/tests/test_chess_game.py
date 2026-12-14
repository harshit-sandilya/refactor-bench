"""Behavioural tests for the ChessGame public API (read-only)."""

import pytest

from chess_game import ChessGame

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w"


def play(*moves):
    game = ChessGame()
    for mv in moves:
        game.move(mv)
    return game


def test_initial_position():
    game = ChessGame()
    assert game.fen() == START_FEN
    assert game.turn == "white"
    assert game.piece_at("e1") == "K"
    assert game.piece_at("d8") == "q"
    assert game.piece_at("e4") == "."
    assert game.material() == {"white": 39, "black": 39}


@pytest.mark.parametrize("square", ["e9", "i1", "e", ""])
def test_piece_at_rejects_bad_squares(square):
    with pytest.raises(ValueError, match="bad square"):
        ChessGame().piece_at(square)


def test_opening_moves_notation_and_fen():
    game = ChessGame()
    assert game.move("e2e4") == "e4"
    assert game.move("e7e5") == "e5"
    assert game.move("g1f3") == "Nf3"
    assert game.move(" B8C6 ") == "Nc6"
    assert game.move("f1b5") == "Bb5"
    assert game.fen() == "r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b"
    assert game.turn == "black"


def test_pawn_and_piece_captures():
    game = play("e2e4", "d7d5")
    assert game.move("e4d5") == "exd5"
    assert game.move("d8d5") == "Qxd5"
    assert game.history() == ["e4", "d5", "exd5", "Qxd5"]
    assert game.captured() == {"white": ["p"], "black": ["p"]}
    assert game.material() == {"white": 38, "black": 38}


def test_pgn():
    assert ChessGame().pgn() == ""
    assert play("e2e4").pgn() == "1. e4"
    assert play("e2e4", "e7e5", "g1f3").pgn() == "1. e4 e5 2. Nf3"


@pytest.mark.parametrize(
    "moves, bad, message",
    [
        ((), "e2e5", "illegal move"),
        ((), "e7e5", "not your turn"),
        ((), "e3e4", "no piece on e3"),
        ((), "e2", "bad move format"),
        ((), "z2e4", "bad move format"),
        ((), "e2e4q", "bad move format"),
        ((), "f1c4", "illegal move"),
        ((), "a1a3", "illegal move"),
        ((), "d1d2", "illegal move"),
        ((), "e1e3", "illegal move"),
        ((), "g1g3", "illegal move"),
        (("e2e4", "e7e5"), "e4e5", "illegal move"),
        (("g1f3", "e7e5"), "f3f3", "illegal move"),
    ],
)
def test_illegal_moves(moves, bad, message):
    game = play(*moves)
    before = game.fen()
    with pytest.raises(ValueError, match=message):
        game.move(bad)
    assert game.fen() == before


def test_pawn_double_step_blocked():
    game = play("g1f3", "a7a6", "f3g5", "a6a5", "g5e6")
    with pytest.raises(ValueError, match="illegal"):
        game.move("e7e5")
    assert game.legal_moves("e7") == []


def test_pawn_cannot_capture_straight_or_move_diagonally_empty():
    game = play("e2e4", "e7e5")
    assert game.legal_moves("e4") == []
    with pytest.raises(ValueError):
        game.move("e4d5")


def test_legal_moves_for_pieces():
    game = ChessGame()
    assert game.legal_moves("g1") == ["f3", "h3"]
    assert game.legal_moves("e2") == ["e3", "e4"]
    assert game.legal_moves("d1") == []
    assert game.legal_moves("e4") == []
    game = play("e2e4", "e7e5")
    assert game.legal_moves("d1") == ["e2", "f3", "g4", "h5"]
    assert game.legal_moves("e1") == ["e2"]
    assert game.legal_moves("f1") == ["a6", "b5", "c4", "d3", "e2"]
    assert game.legal_moves("e8") == ["e7"]


def test_rook_moves_along_open_file():
    game = play("a2a4", "h7h5", "a1a3", "h8h6")
    assert game.legal_moves("a3") == [
        "a1", "a2", "b3", "c3", "d3", "e3", "f3", "g3", "h3"
    ]
    assert game.move("a3h3") == "Rh3"
    assert game.move("h6h7") == "Rh7"


def test_undo_restores_board_turn_and_capture():
    game = play("e2e4", "d7d5", "e4d5")
    assert game.undo() == "exd5"
    assert game.turn == "white"
    assert game.piece_at("d5") == "p"
    assert game.piece_at("e4") == "P"
    assert game.history() == ["e4", "d5"]
    game.undo()
    game.undo()
    assert game.fen() == START_FEN
    with pytest.raises(IndexError):
        game.undo()


def promotion_game():
    return play("h2h4", "g7g5", "h4g5", "g8f6", "g5g6", "f6e4", "g6g7", "e4d6")


def test_promotion_defaults_to_queen():
    game = promotion_game()
    assert game.move("g7h8") == "gxh8=Q"
    assert game.piece_at("h8") == "Q"
    assert game.material() == {"white": 47, "black": 33}
    assert game.captured() == {"white": ["r", "p"], "black": []}


def test_underpromotion_and_undo():
    game = promotion_game()
    assert game.move("g7f8N") == "gxf8=N"
    assert game.piece_at("f8") == "N"
    game.undo()
    assert game.piece_at("g7") == "P"
    assert game.piece_at("f8") == "b"


def test_bad_promotion_piece():
    with pytest.raises(ValueError, match="bad promotion"):
        promotion_game().move("g7h8k")


def test_black_promotion_is_lowercase():
    game = play("a2a3", "b7b5", "a3a4", "b5a4", "b2b3", "a4b3", "h2h3", "b3c2", "h3h4")
    assert game.move("c2d1r") == "cxd1=R"
    assert game.piece_at("d1") == "r"
    assert game.captured() == {"white": [], "black": ["q", "p", "p", "p"]}
