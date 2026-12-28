"""Song TOON: the manuscript's song, round trips, and appearance written only where it is set."""

import pytest

from scripts.cli_support import rich_markdown as rm
from scripts.song_toon import note_plan, parse_toon, read_document, read_song, song_markdown, track_plan, write_document


def _manuscript_song():
    return read_song({"song": rm.app_data(rm.read("docs/site.md#listen-compose"), "listen-compose")["song"]})


def test_the_manuscript_song_is_rows_of_named_fields():
    song = _manuscript_song()
    assert [track["id"] for track in song["tracks"]] == ["melody", "chords", "rhythm", "sfx"]
    assert song["appearance"] == {} and all(track["appearance"] == {} for track in song["tracks"])
    text = write_document(song)
    assert "appearance" not in text and "transpose" not in text and "text:" not in text
    assert "      notes[4]{degree,octave,note_value}:\n        I,4,8\n        III,4,8\n        V,4,8\n        I,5,8\n" in text   # one note a row
    assert "      parts[2]:\n        - name: Aメロ\n          notes[4]{degree,octave,note_value}:\n            I,4,8\n" in text
    assert "      notes[4]{sound,note_value}:\n        kick,4\n        closed_hat,4\n        snare,4\n        closed_hat,4\n" in text                    # 🥁 a drum by its name
    assert read_document(text) == song


def test_an_older_song_with_typed_text_opens_as_rows():
    """📥 Before rows a track kept a text of note names or degrees and a transposition in semitones: opened, it is rows of the song's key."""
    kits = {"drums": [36, 38, 42, 45, 46, 47, 49, 50, 56], "scratch": []}
    old = ('song:\n  key: G\n  bpm: 120\n  tracks[5]{id,name,voice,transpose,chords,loop,text}:\n'
           '    melody,M,piano,12,no,no,G4 B4 D5 F4♩\n    low,L,piano,-3,no,no,G4 I null (A4)*2\n'
           '    chords,C,guitar,0,yes,no,"A = G Em C/E D7\\nB = I V"\n    rhythm,R,drums,0,no,yes,C2♩ F♯2♩ D2♩\n    sfx,S,scratch,0,no,no,C4 E4\n')
    song = read_document(old, kits)
    said = lambda notes: [(row.get("degree", row.get("sound")), row.get("octave"), row["note_value"]) for row in notes]   # noqa: E731
    melody, low, chords, rhythm, sfx = song["tracks"]
    assert (melody["octave_shift"], said(melody["notes"])) == (1, [("I", 4, 8), ("III", 4, 8), ("V", 4, 8), ("♭VII", 3, 4)])
    assert (low["octave_shift"], said(low["notes"])) == (0, [("VI", 3, 8), ("VI", 3, 8), (None, None, 8), ("VII", 3, 8), ("VII", 3, 8)])
    assert [(part["name"], said(part["notes"])) for part in chords["parts"]] == [
        ("A", [("I", 4, 8), ("VIm", 3, 8), ("IV", 3, 8), ("V7", 3, 8)]), ("B", [("I", 4, 8), ("V", 4, 8)])]
    assert [row["on"] for row in chords["parts"][0]["notes"]] == [None, None, "VI", None] and "on" not in chords["parts"][1]["notes"][0]   # C/E: IV on VI
    assert said(rhythm["notes"]) == [("kick", None, 4), ("closed_hat", None, 4), ("snare", None, 4)] and said(sfx["notes"]) == [("I", 4, 8), ("III", 4, 8)]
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


def test_the_first_rows_open_as_todays_and_sound_the_same():
    """📥 The first tables said ``value`` for the note value, counted ``octave`` from where a degree sits and a drum by its place in the
    kit: an original, a draft or MusicXML that has them opens as today's columns, once, and is written only as those."""
    old = ('song:\n  key: G\n  bpm: 90\n  order: A\n  tracks[3]:\n'
           '    - id: m\n      name: m\n      voice: piano\n      octave: 1\n      notes[3]{degree,octave,value,dots}:\n        I,0,8,0\n        null,0,4,0\n        ♯IV,-1,4,1\n'
           '    - id: c\n      name: c\n      voice: guitar\n      chords: yes\n      parts[1]:\n        - name: A\n          notes[1]{degree,octave,value,on}:\n            I7,1,2,III\n'
           '    - id: r\n      name: r\n      voice: drums\n      notes[3]{sound,value}:\n        1,4\n        null,8\n        9,8\n')
    song = read_document(old)
    text = write_document(song)
    assert "notes[3]{degree,octave,note_value,dots}:\n        I,4,8,0\n        null,null,4,0\n        ♭V,3,4,1\n" in text and "octave_shift: 1\n" in text
    assert "notes[1]{degree,octave,note_value,on}:\n            I7,5,2,III\n" in text and "notes[3]{sound,note_value}:\n        kick,4\n        null,8\n        cowbell,8\n" in text
    assert ",value" not in text and read_document(text) == song
    melody, chords, _ = song["tracks"]
    assert [(note["note"], note["duration_us"]) for note in track_plan(melody, "G", 90)["notes"]] == [("G5", 333333), (None, 666667), ("Db5", 1000000)]
    assert [note["note"] for note in track_plan(chords, "G", 90, "A")["notes"]] == ["B4", "G5", "D6", "F6"]
    # a draft can hold both kinds of row (touched while Python was starting): each says which it is
    mixed = read_song({"key": "C", "bpm": 120, "tracks": [{"id": "a", "name": "a", "voice": "piano", "octave_shift": 0, "notes": [
        {"degree": "I", "octave": 1, "value": 8}, {"degree": "I", "octave": 5, "note_value": 8}]}]})["tracks"][0]["notes"]
    assert mixed[0] == mixed[1] == {"degree": "I", "octave": 5, "note_value": 8}
    with pytest.raises(ValueError, match="not both"):
        read_song({"key": "C", "bpm": 120, "tracks": [{"id": "a", "name": "a", "voice": "sine", "octave_shift": 0, "octave": 1}]})


def test_one_line_of_notes_needs_no_track():
    """🎼 In a manuscript ``song`` can hold its notes (or parts) itself; the studio opens the same text as one track."""
    text = 'song:\n  title: ドミ\n  key: D♭\n  bpm: 60\n  notes[2]{degree,octave,note_value}:\n    I,4,4\n    III,4,8\n'
    [track] = read_document(text)["tracks"]
    assert (track["name"], track["voice"], track["chords"], track["notes"]) == ("ドミ", "piano", False, [
        {"degree": "I", "octave": 4, "note_value": 4}, {"degree": "III", "octave": 4, "note_value": 8}])
    assert read_document(write_document(read_document(text))) == read_document(text)
    [beat] = read_document("song:\n  key: C\n  bpm: 120\n  notes[2]{sound,note_value}:\n    kick,4\n    null,4\n")["tracks"]
    assert (beat["voice"], beat["notes"][0]) == ("drums", {"sound": "kick", "note_value": 4})   # 🥁 opened in the studio, it plays on the kit
    table = song_markdown(parse_toon(text)["song"])
    assert "**ドミ**" in table and "キー D♭（octave 4 の I は D♭4）、♩ = 60（1 拍 1 s）" in table
    assert "| 音 | 高さ | 周波数 | 長さ | 始まり | 鳴る時間 |" in table
    assert "| I | D♭4 | 277.18 Hz | 4分音符 | 0 s | 1 s |\n| III | F4 | 349.23 Hz | 8分音符 | 1 s | 0.5 s |" in table


def test_a_songs_table_says_what_each_row_sounds():
    """🎼 Every row in the order it sounds, with the plan's own pitches and times: a chord's tones, its parts, a drum, a rest."""
    song = _manuscript_song()
    table = [[cell.strip() for cell in line.strip("|").split("|")] for line in song_markdown(
        {name: song[name] for name in ("key", "bpm", "order", "tracks")}).split("\n\n")[-1].strip().splitlines()]
    assert table[0] == ["トラック", "パート", "音", "高さ", "周波数", "長さ", "始まり", "鳴る時間"]
    chords = [row for row in table if row[0] == "🎹 コード"]
    assert [row[1] for row in chords] == ["Aメロ"] * 4 + ["サビ"] * 8 and chords[2] == ["🎹 コード", "Aメロ", "vi", "A4 C5 E5", "", "8分音符 × 3", "1.5 s", "0.75 s"]
    assert [row[2:4] for row in table if row[0] == "🥁 リズム 🔁"] == [["kick", ""], ["closed_hat", ""], ["snare", ""], ["closed_hat", ""]]
    heard = [note["note"].replace("b", "♭") for note in note_plan(song["tracks"][1]["parts"][0]["notes"], key=song["key"], chords=True)]
    assert " ".join(row[3] for row in chords[:4]).split() == heard
    parts = {"key": "Am", "bpm": 120, "parts": [{"name": "A", "notes": [{"degree": None, "note_value": 1}]}, {"name": "B", "notes": [{"degree": "♭I", "octave": 5, "note_value": 4, "dots": 1}]}]}
    assert "| A | 休符 |  |  | 全音符 | 0 s | 2 s |\n| B | ♭I | A♭5 | 830.61 Hz | 付点4分音符 | 2 s | 0.75 s |" in song_markdown(parts)   # no order: as written
    for wrong, said in (({"key": "C", "bpm": 120, "note": []}, "song takes"), ({"key": "C", "bpm": 120, "notes": []}, "no notes"),
                        ({"key": "C", "notes": [{"degree": "I", "note_value": 4}]}, "bpm must be"), ({"key": "C", "bpm": 120, "notes": [{"degree": "I"}]}, "note_value must be"),
                        ({"key": "C", "bpm": 120, "tracks": [], "notes": []}, "song takes")):
        with pytest.raises(ValueError, match=said):
            song_markdown(wrong)


def test_a_recording_track_keeps_its_pad_number():
    """🎙 The recording stays in the browser that made it: the original keeps which 🎛 pad the track plays."""
    score = {"key": "C", "bpm": 120, "tracks": [{"id": "rec", "name": "🎙", "voice": "piano", "notes": [{"degree": "I", "octave": 4, "note_value": 8}], "pad": 1023},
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
                                          ("octave_shift", "1"), ("octave_shift", 1.0), ("octave_shift", True), ("octave_shift", 3), ("octave_shift", -3)])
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
