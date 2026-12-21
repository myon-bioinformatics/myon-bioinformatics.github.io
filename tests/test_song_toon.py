"""Song TOON: the manuscript's song, round trips, and appearance written only where it is set."""
import runpy
from pathlib import Path

import pytest

from scripts.song_toon import read_document, read_song, write_document

ROOT = Path(__file__).resolve().parents[1]


def _manuscript_song():
    rm = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))
    return read_song({"song": rm["app_data"](rm["read"]("docs/site.md#listen-compose"), "listen-compose")["song"]})


def test_the_manuscript_song_is_a_plain_table_of_tracks():
    song = _manuscript_song()
    assert [track["id"] for track in song["tracks"]] == ["melody", "chords", "rhythm", "sfx"]
    assert song["appearance"] == {} and all(track["appearance"] == {} for track in song["tracks"])
    text = write_document(song)
    assert "appearance" not in text and "tracks[4]{id,name,voice,transpose,chords,loop,text}:" in text
    assert read_document(text) == song


def test_appearance_round_trips_only_where_set():
    song = _manuscript_song()
    song["appearance"] = {"font": "Yu Gothic"}
    song["tracks"][1]["appearance"] = {"color": "#AABBCC"}
    text = write_document(song)
    assert text.count("appearance:") == 2 and "size" not in text
    opened = read_document(text)
    assert opened["appearance"] == {"font": "Yu Gothic"}
    assert opened["tracks"][1]["appearance"] == {"color": "#aabbcc"} and opened["tracks"][0]["appearance"] == {}


def test_song_toon_refuses_what_it_cannot_keep():
    with pytest.raises(ValueError, match="1..16"):
        read_document('song:\n  key: C\n  bpm: 120\n  tracks[0]:\n')
    song = _manuscript_song()
    song["tracks"][0]["appearance"] = {"color": "#bad"}
    with pytest.raises(ValueError, match="color"):
        write_document(song)
