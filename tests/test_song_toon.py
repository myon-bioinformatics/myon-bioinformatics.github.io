"""Song TOON: the manuscript's song, round trips, and appearance written only where it is set."""

import pytest

from scripts.cli_support import rich_markdown as rm
from scripts.song_toon import read_document, read_song, write_document


def _manuscript_song():
    return read_song({"song": rm.app_data(rm.read("docs/site.md#listen-compose"), "listen-compose")["song"]})


def test_the_manuscript_song_is_rows_of_named_fields():
    song = _manuscript_song()
    assert [track["id"] for track in song["tracks"]] == ["melody", "chords", "rhythm", "sfx"]
    assert song["appearance"] == {} and all(track["appearance"] == {} for track in song["tracks"])
    text = write_document(song)
    assert "appearance" not in text and "transpose" not in text and "text:" not in text
    assert "      notes[4]{degree,octave,value}:\n        I,0,8\n        III,0,8\n        V,0,8\n        I,1,8\n" in text   # one note a row
    assert "      parts[2]:\n        - name: Aメロ\n          notes[4]{degree,octave,value}:\n            I,0,8\n" in text
    assert "      notes[4]{sound,value}:\n        1,4\n        3,4\n        2,4\n        3,4\n" in text                    # 🥁 a kit's n-th sound
    assert read_document(text) == song


def test_an_older_song_with_typed_text_opens_as_rows():
    """📥 Before rows a track kept a text of note names or degrees and a transposition in semitones: opened, it is rows of the song's key."""
    kits = {"drums": [36, 38, 42, 45, 46, 47, 49, 50, 56], "scratch": []}
    old = ('song:\n  key: G\n  bpm: 120\n  tracks[5]{id,name,voice,transpose,chords,loop,text}:\n'
           '    melody,M,piano,12,no,no,G4 B4 D5 F4♩\n    low,L,piano,-3,no,no,G4 I null (A4)*2\n'
           '    chords,C,guitar,0,yes,no,"A = G Em C/E D7\\nB = I V"\n    rhythm,R,drums,0,no,yes,C2♩ F♯2♩ D2♩\n    sfx,S,scratch,0,no,no,C4 E4\n')
    song = read_document(old, kits)
    said = lambda notes: [(row.get("degree", row.get("sound")), row.get("octave"), row["value"]) for row in notes]   # noqa: E731
    melody, low, chords, rhythm, sfx = song["tracks"]
    assert (melody["octave"], said(melody["notes"])) == (1, [("I", 0, 8), ("III", 0, 8), ("V", 0, 8), ("♭VII", -1, 4)])
    assert (low["octave"], said(low["notes"])) == (0, [("VI", -1, 8), ("VI", -1, 8), (None, 0, 8), ("VII", -1, 8), ("VII", -1, 8)])
    assert [(part["name"], said(part["notes"])) for part in chords["parts"]] == [
        ("A", [("I", 0, 8), ("VIm", -1, 8), ("IV", -1, 8), ("V7", -1, 8)]), ("B", [("I", 0, 8), ("V", 0, 8)])]
    assert [row["on"] for row in chords["parts"][0]["notes"]] == [None, None, "VI", None] and "on" not in chords["parts"][1]["notes"][0]   # C/E: IV on VI
    assert said(rhythm["notes"]) == [(1, None, 4), (3, None, 4), (2, None, 4)] and said(sfx["notes"]) == [("I", 0, 8), ("III", 0, 8)]
    assert all("transpose" not in track and "text" not in track for track in song["tracks"])
    text = write_document(song)
    assert "transpose" not in text and read_document(text, kits) == song == read_document(text)   # rows need no kit to be read again
    with pytest.raises(ValueError, match="no such sound in this kit: E2"):
        read_document('song:\n  key: C\n  bpm: 120\n  tracks[1]{id,name,voice,transpose,chords,loop,text}:\n    x,X,drums,0,no,no,E2\n', kits)
    with pytest.raises(ValueError, match="not both"):
        read_song({"key": "C", "bpm": 120, "tracks": [{"id": "a", "name": "a", "voice": "sine", "transpose": 12, "octave": 1}]})
    with pytest.raises(ValueError, match="notes or parts, not both"):
        read_song({"key": "C", "bpm": 120, "tracks": [{"id": "a", "name": "a", "voice": "sine", "notes": [], "parts": []}]})
    with pytest.raises(ValueError, match="own name"):
        read_song({"key": "C", "bpm": 120, "tracks": [{"id": "a", "name": "a", "voice": "sine", "parts": [{"name": "A", "notes": []}, {"name": "A", "notes": []}]}]})


def test_a_recording_track_keeps_its_pad_number():
    """🎙 The recording stays in the browser that made it: the original keeps which 🎛 pad the track plays."""
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "rec", "name": "🎙", "voice": "piano", "notes": [{"degree": "I", "octave": 0, "value": 8}], "pad": 1023},
                                                {"id": "plain", "name": "p", "voice": "sine", "notes": []}]}
    opened = read_document(write_document(score))
    assert opened["tracks"][0]["pad"] == 1023 and "pad" not in opened["tracks"][1]
    with pytest.raises(ValueError, match="pad"):
        write_document({**score, "tracks": [{**score["tracks"][0], "pad": 1024}]})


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
             "voice": "sine", "chords": value, "loop": value, "notes": []}]}
    opened = read_document(write_document(score))
    assert opened == read_song(score)
    assert opened["tracks"][0]["chords"] is expected
    assert opened["tracks"][0]["loop"] is expected


@pytest.mark.parametrize("field, value", [("transpose", "1"), ("transpose", 1.0), ("transpose", True), ("transpose", 25), ("transpose", -25),
                                          ("octave", "1"), ("octave", 1.0), ("octave", True), ("octave", 3), ("octave", -3)])
def test_writer_rejects_octave_and_older_transpose_values_reader_rejects(field, value):
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "sample", "name": "sample",
             "voice": "sine", field: value, "notes": []}]}
    with pytest.raises(ValueError, match=field):
        write_document(score)


def test_writer_rejects_unknown_boolean_instead_of_coercing():
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "sample", "name": "sample",
             "voice": "sine", "chords": "unexpected", "notes": []}]}
    with pytest.raises(ValueError, match="invalid boolean"):
        write_document(score)
