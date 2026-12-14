"""A tiny text adventure: world state plus the command interpreter."""

from collections.abc import Callable

DIRECTIONS = {"n": "north", "s": "south", "e": "east", "w": "west",
              "u": "up", "d": "down"}


def build_world() -> dict:
    """Return the starting world as a dict of rooms."""
    return {
        "cellar": {
            "title": "Damp Cellar",
            "exits": {"up": "hall"},
            "items": ["lamp"],
            "containers": {"crate": ["rope", "coin"]},
            "locked": set(),
        },
        "hall": {
            "title": "Great Hall",
            "exits": {"down": "cellar", "north": "vault", "east": "garden"},
            "items": ["key"],
            "containers": {},
            "locked": {"north"},
        },
        "garden": {
            "title": "Overgrown Garden",
            "exits": {"west": "hall"},
            "items": [],
            "containers": {"well": ["bucket"]},
            "locked": set(),
        },
        "vault": {
            "title": "Treasure Vault",
            "exits": {"south": "hall"},
            "items": ["crown"],
            "containers": {},
            "locked": set(),
        },
    }


class Game:
    """Mutable state of one play-through."""

    def __init__(self, start: str = "cellar") -> None:
        self.rooms = build_world()
        self.location = start
        self.inventory: list[str] = []
        self.opened: set[str] = set()
        self.moves = 0
        self.score = 0
        self.finished = False
        self.lit = False


def _container_text(name: str, contents: list, opened: set) -> str:
    """Describe one container, listing its contents once it is open."""
    if name not in opened:
        return " There is a closed " + name + "."
    return "".join(
        " The " + name + " holds a " + item + "." for item in contents
    )


def _do_look(game: Game, room: dict, arg: str) -> str:
    """Describe the current room."""
    if game.location == "cellar" and not game.lit:
        return "It is pitch dark."
    parts = [room["title"] + "."]
    if room["items"]:
        parts.append(" You see: " + ", ".join(room["items"]) + ".")
    parts.extend(
        _container_text(name, contents, game.opened)
        for name, contents in room["containers"].items()
    )
    parts.append(" Exits: " + ", ".join(sorted(room["exits"])) + ".")
    return "".join(parts)


def _do_go(game: Game, room: dict, arg: str) -> str:
    """Move through an unlocked exit."""
    if not arg:
        return "Go where?"
    if arg not in room["exits"]:
        return "You can't go " + arg + "."
    if arg in room["locked"]:
        return "The way " + arg + " is locked."
    game.location = room["exits"][arg]
    game.moves += 1
    if game.location == "vault" and "crown" in game.rooms["vault"]["items"]:
        game.score += 10
    return "You enter the " + game.rooms[game.location]["title"] + "."


def _do_take(game: Game, room: dict, arg: str) -> str:
    """Pick up an item lying in the room."""
    if not arg:
        return "Take what?"
    if arg not in room["items"]:
        return "There is no " + arg + " here."
    room["items"].remove(arg)
    game.inventory.append(arg)
    game.moves += 1
    if arg == "crown":
        game.score += 50
    return "Taken: " + arg + "."


def _do_drop(game: Game, room: dict, arg: str) -> str:
    """Put a carried item down in the room."""
    if arg not in game.inventory:
        return "You don't have " + (arg or "that") + "."
    game.inventory.remove(arg)
    room["items"].append(arg)
    game.moves += 1
    return "Dropped: " + arg + "."


def _do_inventory(game: Game, room: dict, arg: str) -> str:
    """List the carried items."""
    if not game.inventory:
        return "You carry nothing."
    return "You carry: " + ", ".join(game.inventory) + "."


def _do_open(game: Game, room: dict, arg: str) -> str:
    """Open a container and spill its contents into the room."""
    if arg not in room["containers"]:
        return "Nothing to open."
    if arg in game.opened:
        return "The " + arg + " is already open."
    game.opened.add(arg)
    room["items"].extend(room["containers"][arg])
    return "You open the " + arg + "."


def _do_unlock(game: Game, room: dict, arg: str) -> str:
    """Unlock an exit with the key."""
    if "key" not in game.inventory:
        return "You have no key."
    if arg not in room["locked"]:
        return "Nothing is locked there."
    room["locked"].discard(arg)
    game.score += 5
    return "Unlocked the way " + arg + "."


def _do_light(game: Game, room: dict, arg: str) -> str:
    """Light the lamp if it is carried."""
    if "lamp" not in game.inventory:
        return "You have nothing to light."
    game.lit = True
    return "The lamp glows."


def _do_score(game: Game, room: dict, arg: str) -> str:
    """Report score and move count."""
    return "Score: %d in %d moves." % (game.score, game.moves)


def _do_help(game: Game, room: dict, arg: str) -> str:
    """List the available commands."""
    return ("Commands: look, go <dir>, take, drop, inventory, open, "
            "unlock, light, score, help, quit")


def _do_quit(game: Game, room: dict, arg: str) -> str:
    """End the game."""
    game.finished = True
    return "Goodbye. Final score: %d." % game.score


COMMANDS: dict[str, Callable[[Game, dict, str], str]] = {
    "look": _do_look,
    "l": _do_look,
    "go": _do_go,
    "take": _do_take,
    "get": _do_take,
    "drop": _do_drop,
    "inventory": _do_inventory,
    "i": _do_inventory,
    "open": _do_open,
    "unlock": _do_unlock,
    "light": _do_light,
    "score": _do_score,
    "help": _do_help,
    "?": _do_help,
    "quit": _do_quit,
    "q": _do_quit,
}


def handle_command(game: Game, line: str) -> str:
    """Execute one line of player input and return the response text.

    Args:
        game: the play-through to act on.
        line: raw player input; case and surrounding blanks are ignored.

    Returns:
        The text shown to the player.
    """
    words = line.strip().lower().split()
    if not words:
        return "Say something."
    verb, arg = words[0], " ".join(words[1:])
    if game.finished:
        return "The game is over."
    if verb in DIRECTIONS:
        verb, arg = "go", DIRECTIONS[verb]
    handler = COMMANDS.get(verb)
    if handler is None:
        return "I don't understand '" + verb + "'."
    return handler(game, game.rooms[game.location], arg)
