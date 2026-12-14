"""Playlists: ordered collections of tracks with summary helpers."""

import json
import random
from collections import OrderedDict

from tracks import Track, TrackError, canonical_genre, format_duration


class Playlist:
    """An ordered, named list of Track objects."""

    def __init__(self, name, tracks=None):
        self.name = name.strip()
        self.tracks = list(tracks or [])

    def add(self, track):
        """Append *track* and return the playlist for chaining."""
        self.tracks.append(track)
        return self

    def total_seconds(self):
        """Combined running time of every track."""
        return sum(t.seconds for t in self.tracks)

    def length_label(self):
        """Running time formatted as ``m:ss`` or ``h:mm:ss``."""
        return format_duration(self.total_seconds())

    def by_artist(self):
        """Map each artist to the titles of their tracks, in playlist order."""
        grouped = {}
        for track in self.tracks:
            grouped.setdefault(track.artist, []).append(track.title)
        return grouped

    def without_duplicates(self):
        """New playlist keeping the first occurrence of each (title, artist)."""
        seen = set()
        kept = []
        for track in self.tracks:
            key = (track.title.lower(), track.artist.lower())
            if key in seen:
                continue
            seen.add(key)
            kept.append(track)
        return Playlist(self.name, kept)

    def shuffled(self, seed):
        """Deterministically shuffled copy of the track list."""
        order = list(self.tracks)
        random.Random(seed).shuffle(order)
        return order

    def of_genre(self, genre):
        """Titles whose genre matches *genre* (aliases resolved)."""
        wanted = canonical_genre(genre)
        return [t.title for t in self.tracks if t.genre == wanted]

    def genre_breakdown(self):
        """Seconds per genre, largest first, ties broken by name."""
        totals = OrderedDict()
        for track in self.tracks:
            totals[track.genre] = totals.get(track.genre, 0) + track.seconds
        ranked = sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))
        return ranked

    def to_json(self):
        """Serialise the playlist to a JSON string with sorted keys."""
        payload = {
            "name": self.name,
            "tracks": [
                {
                    "title": t.title,
                    "artist": t.artist,
                    "seconds": t.seconds,
                    "genre": t.genre,
                }
                for t in self.tracks
            ],
        }
        return json.dumps(payload, sort_keys=True)


def from_json(text):
    """Rebuild a Playlist produced by :meth:`Playlist.to_json`."""
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TrackError("invalid playlist json") from exc
    tracks = [
        Track(item["title"], item["artist"], item["seconds"], item["genre"])
        for item in payload["tracks"]
    ]
    return Playlist(payload["name"], tracks)


def summary(playlist):
    """One-line description used by the CLI."""
    count = len(playlist.tracks)
    noun = "track" if count == 1 else "tracks"
    return f"{playlist.name}: {count} {noun}, {playlist.length_label()}"
