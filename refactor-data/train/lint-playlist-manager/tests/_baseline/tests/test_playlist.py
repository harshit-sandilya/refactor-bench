"""Behavioural tests for tracks.py and playlist.py (read-only)."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from playlist import Playlist, from_json, summary  # noqa: E402
from tracks import (  # noqa: E402
    Track,
    TrackError,
    canonical_genre,
    format_duration,
    make_track,
    parse_duration,
)


@pytest.fixture
def mix():
    pl = Playlist("  Road Trip ")
    pl.add(make_track("highway song", "The Movers", "3:30", "rock"))
    pl.add(make_track("night drive", "Neon Bay", "4:05", "Synthwave", ["Retro", " night "]))
    pl.add(make_track("Highway Song", "the movers", 210, "Rock"))
    pl.add(make_track("city lights", "Neon Bay", "1:02:00", "electronica"))
    return pl


@pytest.mark.parametrize("text,secs", [("3:30", 210), ("0:05", 5), ("1:02:03", 3723), (" 10:00 ", 600)])
def test_parse_duration(text, secs):
    assert parse_duration(text) == secs


@pytest.mark.parametrize("bad", ["330", "3:ab", "3:75", "1:2:3:4", "-1:30"])
def test_parse_duration_rejects(bad):
    with pytest.raises(TrackError, match="bad duration"):
        parse_duration(bad)


def test_format_duration():
    assert format_duration(5) == "0:05"
    assert format_duration(210) == "3:30"
    assert format_duration(3723) == "1:02:03"


def test_canonical_genre():
    assert canonical_genre(" HipHop ") == "hip-hop"
    assert canonical_genre("synthwave") == "electronic"
    assert canonical_genre("Jazz") == "jazz"
    assert canonical_genre("  ") == "unknown"


def test_make_track_normalises():
    t = make_track("  the long road ", " Ada ", "2:00", tags=["B", "a", " ", "b"])
    assert t == Track("The Long Road", "Ada", 120, "unknown", ["a", "b"])


def test_make_track_requires_title_and_artist():
    with pytest.raises(TrackError, match="title and artist are required"):
        make_track(" ", "Ada", 10)


def test_track_tags_not_shared():
    a = Track("A", "B", 1)
    a.tags.append("x")
    assert Track("C", "D", 2).tags == []


def test_playlist_name_and_chaining():
    pl = Playlist(" Gym ")
    assert pl.add(make_track("a", "b", 1)) is pl
    assert pl.name == "Gym"


def test_playlists_do_not_share_tracks():
    first = Playlist("one")
    first.add(make_track("a", "b", 1))
    assert Playlist("two").tracks == []


def test_total_and_label(mix):
    assert mix.total_seconds() == 210 + 245 + 210 + 3720
    assert mix.length_label() == "1:13:05"


def test_by_artist(mix):
    assert mix.by_artist() == {
        "The Movers": ["Highway Song"],
        "Neon Bay": ["Night Drive", "City Lights"],
        "the movers": ["Highway Song"],
    }


def test_without_duplicates(mix):
    deduped = mix.without_duplicates()
    assert [t.title for t in deduped.tracks] == ["Highway Song", "Night Drive", "City Lights"]
    assert deduped.name == "Road Trip"
    assert len(mix.tracks) == 4


def test_shuffled_is_deterministic(mix):
    first = [t.title for t in mix.shuffled(7)]
    assert first == [t.title for t in mix.shuffled(7)]
    assert sorted(first) == sorted(t.title for t in mix.tracks)
    assert [t.title for t in mix.tracks][0] == "Highway Song"


def test_of_genre(mix):
    assert mix.of_genre("ROCK") == ["Highway Song", "Highway Song"]
    assert mix.of_genre("electronica") == ["Night Drive", "City Lights"]
    assert mix.of_genre("polka") == []


def test_genre_breakdown(mix):
    assert mix.genre_breakdown() == [("electronic", 3965), ("rock", 420)]


def test_json_round_trip(mix):
    text = mix.to_json()
    assert json.loads(text)["tracks"][1] == {
        "artist": "Neon Bay", "genre": "electronic", "seconds": 245, "title": "Night Drive",
    }
    again = from_json(text)
    assert again.name == "Road Trip"
    assert [(t.title, t.seconds) for t in again.tracks] == [(t.title, t.seconds) for t in mix.tracks]


def test_from_json_rejects_garbage():
    with pytest.raises(TrackError, match="invalid playlist json"):
        from_json("{not json")


def test_summary(mix):
    assert summary(mix) == "Road Trip: 4 tracks, 1:13:05"
    single = Playlist("Solo").add(make_track("x", "y", 59))
    assert summary(single) == "Solo: 1 track, 0:59"
