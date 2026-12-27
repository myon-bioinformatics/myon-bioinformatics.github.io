"""Song TOON: the manuscript's song, round trips, and appearance written only where it is set."""

import pytest

from scripts.cli_support import rich_markdown as rm
from scripts.song_toon import read_document, read_song, write_document


def _manuscript_song():
    return read_song({"song": rm.app_data(rm.read("docs/site.md#listen-compose"), "listen-compose")["song"]})


def test_the_manuscript_song_is_a_plain_table_of_tracks():
    song = _manuscript_song()
    assert [track["id"] for track in song["tracks"]] == ["melody", "chords", "rhythm", "sfx"]
    assert song["appearance"] == {} and all(track["appearance"] == {} for track in song["tracks"])
    text = write_document(song)
    assert "appearance" not in text and "tracks[4]{id,name,voice,octave,chords,loop,text}:" in text
    assert "I III V I'" in text and "I♩ III♩ II♩ III♩" in text and "transpose" not in text
    assert read_document(text) == song


def test_an_older_song_with_note_names_opens_as_degrees():
    """📥 Before degrees a track kept note names and a transposition in semitones: opened, it is degrees of the song's key."""
    kits = {"drums": [36, 38, 42, 45, 46, 47, 49, 50, 56], "scratch": []}
    old = ('song:\n  key: G\n  bpm: 120\n  tracks[5]{id,name,voice,transpose,chords,loop,text}:\n'
           '    melody,M,piano,12,no,no,G4 B4 D5 F4♩\n    low,L,piano,-3,no,no,G4 I null (A4)*2\n'
           '    chords,C,guitar,0,yes,no,"A = G Em C/E D7\\nB = I V"\n    rhythm,R,drums,0,no,yes,C2♩ F♯2♩ D2♩\n    sfx,S,scratch,0,no,no,C4 E4\n')
    song = read_document(old, kits)
    assert [(track["octave"], track["text"]) for track in song["tracks"]] == [
        (1, "I III V ♭VII,♩"), (0, "VI, VI, null (VII,)*2"), (0, "A = I VIm IV/VI V7\nB = I V"), (0, "I♩ III♩ II♩"), (0, "I III")]
    assert all("transpose" not in track for track in song["tracks"])
    text = write_document(song)
    assert "transpose" not in text and read_document(text, kits) == song == read_document(text)   # degrees need no kit to be read again
    for row, said in (('x,X,guitar,2,yes,no,I V', "cannot move a chord track"), ('x,X,piano,2,no,no,I7', "cannot move by 2 semitones: I7"),
                      ('x,X,drums,0,no,no,E2', "no such sound in this kit: E2")):
        with pytest.raises(ValueError, match=said):
            read_document('song:\n  key: C\n  bpm: 120\n  tracks[1]{id,name,voice,transpose,chords,loop,text}:\n    ' + row + '\n', kits)
    with pytest.raises(ValueError, match="not both"):
        read_song({"key": "C", "bpm": 120, "tracks": [{"id": "a", "name": "a", "voice": "sine", "transpose": 12, "octave": 1}]})


def test_a_recording_track_keeps_its_pad_number():
    """🎙 The recording stays in the browser that made it: the original keeps which 🎛 pad the track plays."""
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "rec", "name": "🎙", "voice": "piano", "text": "I V", "pad": 1023},
                                                {"id": "plain", "name": "p", "voice": "sine", "text": "I"}]}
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
             "voice": "sine", "chords": value, "loop": value, "text": ""}]}
    opened = read_document(write_document(score))
    assert opened == read_song(score)
    assert opened["tracks"][0]["chords"] is expected
    assert opened["tracks"][0]["loop"] is expected


@pytest.mark.parametrize("field, value", [("transpose", "1"), ("transpose", 1.0), ("transpose", True), ("transpose", 25), ("transpose", -25),
                                          ("octave", "1"), ("octave", 1.0), ("octave", True), ("octave", 3), ("octave", -3)])
def test_writer_rejects_octave_and_older_transpose_values_reader_rejects(field, value):
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "sample", "name": "sample",
             "voice": "sine", field: value, "text": ""}]}
    with pytest.raises(ValueError, match=field):
        write_document(score)


def test_writer_rejects_unknown_boolean_instead_of_coercing():
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "sample", "name": "sample",
             "voice": "sine", "chords": "unexpected", "text": ""}]}
    with pytest.raises(ValueError, match="invalid boolean"):
        write_document(score)
