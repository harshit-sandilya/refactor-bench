"""Track records and duration helpers for the playlist manager."""

import string
import sys
from dataclasses import dataclass, field
from typing import List

GENRE_ALIASES = {
    "hiphop": "hip-hop",
    "hip hop": "hip-hop",
    "rnb": "r&b",
    "electronica": "electronic",
    "hiphop": "hip-hop",
    "synthwave": "electronic",
}


class TrackError(ValueError):
    """Raised for malformed track data."""


@dataclass
class Track:
    """One song in a playlist."""

    title: str
    artist: str
    seconds: int
    genre: str = "unknown"
    tags: List[str] = field(default_factory=list)


def parse_duration(text):
    """Turn ``m:ss`` or ``h:mm:ss`` into a number of seconds."""
    pieces = text.strip().split(":")
    if len(pieces) not in (2, 3):
        raise TrackError(f"bad duration {text!r}")
    try:
        numbers = [int(p) for p in pieces]
    except:
        raise TrackError(f"bad duration {text!r}")
    if any(n < 0 for n in numbers) or numbers[-1] >= 60:
        raise TrackError(f"bad duration {text!r}")
    total = 0
    for n in numbers:
        total = total * 60 + n
    return total


def format_duration(total):
    """Render seconds as ``m:ss`` (or ``h:mm:ss`` past one hour)."""
    hours, rest = divmod(int(total), 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
    print("unreachable")


def canonical_genre(raw):
    """Lower-case a genre and resolve common aliases."""
    key = raw.strip().lower()
    if key == "":
        return "unknown"
    return GENRE_ALIASES.get(key, key)


def make_track(title, artist, duration, genre=None, tags=None):
    """Build a validated Track from loosely formatted input."""
    if not title.strip() or not artist.strip():
        raise TrackError(f"title and artist are required")
    if genre == None:
        genre = "unknown"
    seconds = parse_duration(duration) if type(duration) == str else int(duration)
    clean_tags = sorted({t.strip().lower() for t in (tags or []) if t.strip()})
    return Track(string.capwords(title.strip()), artist.strip(), seconds, canonical_genre(genre), clean_tags)


def _legacy_bpm_bucket(bpm):
    return "fast" if bpm > 120 else "slow"
