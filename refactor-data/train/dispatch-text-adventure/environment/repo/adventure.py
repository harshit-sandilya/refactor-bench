"""A tiny text adventure: world state plus the command interpreter."""

DIRECTIONS = {"n": "north", "s": "south", "e": "east", "w": "west",
              "u": "up", "d": "down"}


def build_world():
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

    def __init__(self, start="cellar"):
        self.rooms = build_world()
        self.location = start
        self.inventory = []
        self.opened = set()
        self.moves = 0
        self.score = 0
        self.finished = False
        self.lit = False


def handle_command(game, line):
    """Execute one line of player input and return the response text."""
    words = line.strip().lower().split()
    if not words:
        return "Say something."
    verb = words[0]
    arg = " ".join(words[1:])
    if game.finished:
        return "The game is over."
    room = game.rooms[game.location]
    if verb in DIRECTIONS:
        arg = DIRECTIONS[verb]
        verb = "go"
    if verb == "look" or verb == "l":
        if game.location == "cellar" and not game.lit:
            return "It is pitch dark."
        text = room["title"] + "."
        if room["items"]:
            text += " You see: " + ", ".join(room["items"]) + "."
        for name, contents in room["containers"].items():
            if name in game.opened:
                for item in contents:
                    text += " The " + name + " holds a " + item + "."
            else:
                text += " There is a closed " + name + "."
        exits = ", ".join(sorted(room["exits"]))
        return text + " Exits: " + exits + "."
    elif verb == "go":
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
    elif verb == "take" or verb == "get":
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
    elif verb == "drop":
        if arg not in game.inventory:
            return "You don't have " + (arg or "that") + "."
        game.inventory.remove(arg)
        room["items"].append(arg)
        game.moves += 1
        return "Dropped: " + arg + "."
    elif verb == "inventory" or verb == "i":
        if not game.inventory:
            return "You carry nothing."
        return "You carry: " + ", ".join(game.inventory) + "."
    elif verb == "open":
        if arg not in room["containers"]:
            return "Nothing to open."
        if arg in game.opened:
            return "The " + arg + " is already open."
        game.opened.add(arg)
        room["items"].extend(room["containers"][arg])
        return "You open the " + arg + "."
    elif verb == "unlock":
        if "key" not in game.inventory:
            return "You have no key."
        if arg not in room["locked"]:
            return "Nothing is locked there."
        room["locked"].discard(arg)
        game.score += 5
        return "Unlocked the way " + arg + "."
    elif verb == "light":
        if "lamp" not in game.inventory:
            return "You have nothing to light."
        game.lit = True
        return "The lamp glows."
    elif verb == "score":
        return "Score: %d in %d moves." % (game.score, game.moves)
    elif verb == "help" or verb == "?":
        return ("Commands: look, go <dir>, take, drop, inventory, open, "
                "unlock, light, score, help, quit")
    elif verb == "quit" or verb == "q":
        game.finished = True
        return "Goodbye. Final score: %d." % game.score
    else:
        return "I don't understand '" + verb + "'."
