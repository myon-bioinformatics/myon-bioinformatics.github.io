"""Song TOON round-trip and validation."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_song_toon_round_trip():
    from scripts.song_toon import read_document, write_document

    score = {
        "key": "Am",
        "bpm": 96,
        "order": "A B",
        "lyrics": "memo",
        "tracks": [
            {"id": "a", "name": "Melody", "voice": "piano", "transpose": 0, "chords": False, "loop": False,
             "text": "C4♩ null♩", "appearance": {"color": "#2563eb", "font": "Meiryo", "size": 14}},
            {"id": "b", "name": "Bass", "voice": "bass", "transpose": -12, "chords": True, "loop": True,
             "text": "I V", "color": "#bad"},
        ],
    }
    text = write_document(score)
    opened = read_document(text)
    assert opened["key"] == "Am"
    assert opened["bpm"] == 96
    assert len(opened["tracks"]) == 2
    assert opened["tracks"][0]["appearance"]["color"] == "#2563eb"
    assert opened["tracks"][1]["appearance"]["color"] == "#16a34a"  # invalid legacy color → default for index 1


def test_song_toon_rejects_empty_tracks():
    from scripts.song_toon import read_document

    with pytest.raises(ValueError, match="1..16"):
        read_document('song:\n  key: C\n  bpm: 120\n  tracks[0]:\n')