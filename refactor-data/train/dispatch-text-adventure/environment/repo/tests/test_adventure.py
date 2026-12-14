"""Behavioural tests for the adventure command interpreter (read-only)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from adventure import Game, handle_command  # noqa: E402


def play(game, *lines):
    return [handle_command(game, line) for line in lines]


@pytest.fixture
def game():
    return Game()


def test_blank_input(game):
    assert handle_command(game, "   ") == "Say something."


def test_dark_cellar_until_lamp_lit(game):
    assert handle_command(game, "look") == "It is pitch dark."
    assert play(game, "light", "take lamp", "light") == [
        "You have nothing to light.", "Taken: lamp.", "The lamp glows.",
    ]
    assert handle_command(game, "L") == (
        "Damp Cellar. There is a closed crate. Exits: up."
    )


def test_open_container_and_look(game):
    play(game, "take lamp", "light")
    assert handle_command(game, "open crate") == "You open the crate."
    assert handle_command(game, "open crate") == "The crate is already open."
    assert handle_command(game, "open barrel") == "Nothing to open."
    assert handle_command(game, "look") == (
        "Damp Cellar. You see: rope, coin. The crate holds a rope. "
        "The crate holds a coin. Exits: up."
    )


def test_movement_and_shortcuts(game):
    assert handle_command(game, "go") == "Go where?"
    assert handle_command(game, "go west") == "You can't go west."
    assert handle_command(game, "u") == "You enter the Great Hall."
    assert handle_command(game, "look") == (
        "Great Hall. You see: key. Exits: down, east, north."
    )
    assert handle_command(game, "n") == "The way north is locked."
    assert handle_command(game, "e") == "You enter the Overgrown Garden."
    assert game.location == "garden"
    assert game.moves == 2


def test_garden_look_lists_closed_well(game):
    play(game, "u", "go east")
    assert handle_command(game, "look") == (
        "Overgrown Garden. There is a closed well. Exits: west."
    )


def test_take_and_drop(game):
    assert handle_command(game, "take") == "Take what?"
    assert handle_command(game, "get sword") == "There is no sword here."
    assert handle_command(game, "get lamp") == "Taken: lamp."
    assert handle_command(game, "drop") == "You don't have that."
    assert handle_command(game, "drop rope") == "You don't have rope."
    assert handle_command(game, "drop lamp") == "Dropped: lamp."
    assert game.rooms["cellar"]["items"] == ["lamp"]
    assert game.inventory == []


def test_inventory(game):
    assert handle_command(game, "inventory") == "You carry nothing."
    play(game, "take lamp", "open crate", "take coin")
    assert handle_command(game, "i") == "You carry: lamp, coin."


def test_unlock_and_win_crown(game):
    assert play(game, "go up", "unlock north") == [
        "You enter the Great Hall.", "You have no key.",
    ]
    assert play(game, "take key", "unlock east", "unlock north", "n") == [
        "Taken: key.", "Nothing is locked there.",
        "Unlocked the way north.", "You enter the Treasure Vault.",
    ]
    assert handle_command(game, "take crown") == "Taken: crown."
    assert handle_command(game, "score") == "Score: 65 in 4 moves."
    play(game, "s", "n")
    assert game.score == 65


def test_help_and_unknown(game):
    assert handle_command(game, "help").startswith("Commands: look, go <dir>")
    assert handle_command(game, "?") == handle_command(game, "help")
    assert handle_command(game, "dance wildly") == "I don't understand 'dance'."


def test_quit_ends_game(game):
    handle_command(game, "take lamp")
    assert handle_command(game, "q") == "Goodbye. Final score: 0."
    assert game.finished is True
    assert handle_command(game, "look") == "The game is over."
    assert handle_command(game, "quit") == "The game is over."


def test_case_and_whitespace_insensitive(game):
    assert handle_command(game, "  TAKE   Lamp ") == "Taken: lamp."


def test_custom_start_room():
    game = Game(start="vault")
    assert handle_command(game, "look") == (
        "Treasure Vault. You see: crown. Exits: south."
    )
    assert handle_command(game, "s") == "You enter the Great Hall."
