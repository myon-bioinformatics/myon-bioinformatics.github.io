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

@pytest.mark.parametrize("value, expected", [
    (False, False), (True, True), ("no", False), ("false", False), ("0", False),
    ("yes", True), ("true", True), ("1", True), (None, False), ("", False),
])
def test_writer_uses_the_same_boolean_contract_as_reader(value, expected):
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "sample", "name": "sample",
             "voice": "sine", "chords": value, "loop": value, "text": ""}]}
    opened = read_document(write_document(score))
    assert opened == read_song(score)
    assert opened["tracks"][0]["chords"] is expected
    assert opened["tracks"][0]["loop"] is expected


@pytest.mark.parametrize("value", ["1", 1.0, True, 25, -25])
def test_writer_rejects_transpose_values_reader_rejects(value):
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "sample", "name": "sample",
             "voice": "sine", "transpose": value, "text": ""}]}
    with pytest.raises(ValueError, match="transpose"):
        write_document(score)


def test_writer_rejects_unknown_boolean_instead_of_coercing():
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "sample", "name": "sample",
             "voice": "sine", "chords": "unexpected", "text": ""}]}
    with pytest.raises(ValueError, match="invalid boolean"):
        write_document(score)
