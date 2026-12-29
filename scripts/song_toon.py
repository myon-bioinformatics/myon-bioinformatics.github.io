"""Song document as TOON: track order, names, voices, notes, and appearance (a track's own fields over the song's; not MusicXML).

🎼 ``song`` is one TOON part for any manuscript (🎵 the music studio opens with one, and :func:`song_markdown` writes any of them as a
table, for a page and a terminal alike). It keeps its key and its notes as plain rows; no note name (``C4``) and no notation of our
own is kept. A single line of notes needs no track:

    song:
      title: ドミソド
      key: C                                  # what I is
      bpm: 120                                # quarter notes a minute
      notes[4]{degree,octave,note_value}:     # one note a row, in order
        I,4,4                                 # C4, a quarter note
        III,4,4
        null,null,8                           # a rest, an eighth
        I,5,8

A whole song has tracks, and a track its notes or its parts:

    song:
      key: C
      bpm: 120
      order: Aメロ サビ サビ
      tracks[2]:
        - id: chords
          name: コード
          voice: guitar
          chords: yes
          parts[2]:                           # its parts, by name: the song's ``order`` puts them in order
            - name: Aメロ
              notes[2]{degree,octave,note_value}:
                I,4,8
                vi,4,8
            - name: サビ
              notes[1]{degree,octave,note_value}:
                IV,4,8
        - id: rhythm
          name: リズム
          voice: drums
          notes[2]{sound,note_value}:         # drums: which one, whatever the key
            kick,4
            closed_hat,4

- ``degree``: a degree of the song's key, ``I``…``VII`` with ``♭`` before it for a note off the scale (one spelling a pitch:
  there is no ``♯``; a semitone up is the ``♭`` of the degree above); on a chord track
  any chord SSIS reads on a degree (``vi``, ``I7``, ``IVmaj7``); ``null`` is a rest.
- ``on``: a chord's bass, the degree it stands on (``I`` on ``III``: degree ``I``, on ``III``); a column only where a chord has one.
- ``octave``: the octave number everyone counts in (middle C is ``C4``), of the key's own note at or under the degree: in C,
  ``I,4`` is C4 and ``VII,4`` the B above it; in G, ``I,4`` is G4 and ``IV,4`` the C above it. A rest has none (``null``).
- ``note_value``: 1 2 4 8 16 (a whole … a sixteenth note); ``dots`` (1 or 2, a column only where a note has them) lengthens it as
  a dotted note. With ``chords`` a chord's tones sound one after another, each that long.
- ``sound``: a drum by name (``DRUMS``, General MIDI's percussion); ``null`` is a rest. A single recording (an effect) keeps degrees, read in C.
- ``octave_shift``: a track moved as a whole, −2…2 octaves.

Changing the key moves the song: the rows stay, what they sound follows the key (drums and a recording do not).
♭ One spelling a pitch, everywhere: keys are spelled on the flat side (``D♭``, ``G♭m``), a note off the scale is a ``♭`` degree, and
a note name shown or planned is a flat one (:func:`flat_name`). What arrives with a sharp (``♯IV``, ``F♯m``, ``C#4``) is folded at
the door: ``♯IV`` is ``♭V``; a major key's ``♯VII`` is ``I`` an octave up; a minor key's raised seventh is ``♭I`` an octave up.

What an older song wrote as text (``C4 E4``, ``I V vi``, ``サビ = …`` lines, ``( … )*2``) or MusicXML gives as note names is
turned into these rows once, where it is opened (:func:`degrees`); so are the first rows (``value``, an ``octave`` counted from 0, a
kit's n-th ``sound``). All pitch and chord arithmetic is SSIS's ``note_plan``:
:func:`note_plan` here writes the rows as SSIS's tokens and adds 12 per ``octave`` above 4 to SSIS's own result (SSIS's ``note_plan``
could take an octave per degree itself one day; nothing here waits for it).

♻️ The rows stand on their own: every function here takes and gives plain rows, keys and numbers (no page, no site words), so
another tool can keep, read and plan such songs: :func:`note_plan` / :func:`track_plan` (rows → a timed score),
:func:`row_token` (a row as SSIS reads it), :func:`row_label` (a row as a short label), :func:`midi_row` (a pitch → a row),
:func:`text_rows` (typed text → rows), :func:`degrees` (a whole older song → rows), :func:`read_document` / :func:`write_document`.
"""
from __future__ import annotations

import functools
import re

try:   # 📜 Ironmate's TOON reader and writer: the checkout's one copy (build, tests), or the one the Pyodide room mounts beside this
    from scripts.cli_support import load_module, toon
    dump_toon, parse_toon = toon.dump_toon, toon.parse_toon

    @functools.cache
    def _ssis():
        """🎹 SSIS's note arithmetic, as vendored (the file the room mounts as ``ssislib.signal``)."""
        return load_module("portfolio_ssis_signal", "vendor/ssislib/signal.py")

    @functools.cache
    def _queryu():
        """🧭 QueRyu's row ordering, as vendored (the file the room mounts as ``queryu``)."""
        return load_module("portfolio_queryu", "vendor/queryu.py")
except ModuleNotFoundError:
    from ironlib.json_structure import dump_toon, parse_toon

    def _ssis():
        from ssislib import signal
        return signal

    def _queryu():
        import queryu
        return queryu

_ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII")
_MARKS = {16: "♬", 8: "♪", 4: "♩", 2: "🎵", 1: "🎶"}          # a note value as SSIS's note mark
DRUMS = {"kick": 36, "snare": 38, "closed_hat": 42, "low_tom": 45, "open_hat": 46, "mid_tom": 47, "crash": 49, "high_tom": 50,
         "cowbell": 56}                                       # 🥁 a drum's name → its General MIDI percussion number
_DEGREE = re.compile(r"(♭?)((?:VII|VI|V|IV|III|II|I|vii|vi|v|iv|iii|ii|i)(?![IViv]))")                        # a degree as a song keeps it (SSIS reads a ♯ too; a song has none)
_FLAT = {"C#": "Db", "D#": "Eb", "F#": "Gb", "G#": "Ab", "A#": "Bb"}   # ♭ SSIS spells a pitch with a sharp; here it is the flat


def _explicit(raw):
    """🎨 PySaiyanWeBoo's checked appearance fields (the room mounts pswlib beside this; imported only when a song is read)."""
    from pswlib.element_appearance import explicit_appearance
    return explicit_appearance(raw)


def _yes(value) -> bool:
    if isinstance(value, bool):
        return value
    if value in (None, "", "no", "false", "0"):
        return False
    if value in ("yes", "true", "1"):
        return True
    raise ValueError(f"invalid boolean: {value!r}")


@functools.cache
def _root(degree: str, key: str) -> int:
    """MIDI number SSIS gives a degree of ``key`` (``♭III``): from middle C upward."""
    return _ssis().note_plan(degree, key=key)[0]["midi"]


def flat_name(midi: int, flat: str = "b") -> str:
    """♭ The one name of a MIDI number: SSIS's (``pitch``), its five sharps as flats. ``Db4`` for a machine (SSIS, Tone and
    MusicXML read ``b``); ``flat="♭"`` gives ``D♭4`` for a reader."""
    name = _ssis().pitch(_ssis().note_frequency(midi))["note"]
    return _FLAT.get(name[:2], name[:2]).replace("b", flat) + name[2:] if name[1:2] == "#" else name


def flat_key(key: str) -> str:
    """♭ A key name on the flat side, major or minor as it was: ``C♯`` → ``D♭``, ``F#m`` → ``G♭m``; SSIS says which note it names."""
    named = re.fullmatch(r"([A-Ga-g][#b♯♭]?)(m?)", key) if isinstance(key, str) else None
    if not named:
        raise ValueError(f"invalid key: {key}")
    return flat_name(60 + _ssis().note_number(named[1]), "♭")[:-1] + named[2]


@functools.cache
def degree_names(key: str) -> tuple[str, ...]:
    """The twelve semitones from ``key``'s own note up, each as its one degree: the scale's seven, and ``♭`` of the degree above
    for the rest (``♭III``). A minor key's raised seventh is ``♭I``, the flat of the next octave's ``I`` (:func:`midi_row` counts
    that octave). SSIS says where each degree sounds."""
    names = [None] * 12
    for mark in ("", "♭"):
        for roman in _ROMAN:
            above = (_root(mark + roman, key) - _root("I", key)) % 12
            if names[above] is None:
                names[above] = mark + roman
    return tuple(names)


def _placed(midi: int, key: str) -> tuple[str, int]:
    """A MIDI number as ``(degree, octave)`` of ``key``."""
    octave, above = divmod(midi - _root("I", key), 12)
    degree = degree_names(key)[above]
    return degree, 4 + octave + (_root(degree, key) + 12 * octave != midi)   # ♭I sits under the I of the octave above


def _flat(degree: str, key: str, semitones: int = 0) -> tuple[str, int]:
    """♭ A degree with any accidental (``♯IV``, ``bIII``, ``♭IV``), moved by ``semitones``, as its one spelling and the octaves
    that carries: (``♭V``, 0); in a major key ``♯VII`` is (``I``, 1) and ``♭IV`` (``III``, 0). Its case stays (a minor chord's)."""
    mark, roman = re.fullmatch(r"([♭b♯#]?)([IViv]+)", degree).groups()
    if not mark and not semitones:
        return degree, 0
    if roman.upper() not in _ROMAN:
        raise ValueError(f"invalid note: {degree}")
    name, octave = _placed(_root({"b": "♭", "#": "♯"}.get(mark, mark) + roman.upper(), key) + semitones, key)
    return (name if roman == roman.upper() else name.lower()), octave - 4


def midi_row(midi: int, key: str = "C", kit=None) -> dict | None:
    """🎹 A pitch (a MIDI number) as the row that keeps it: ``{degree, octave}`` of ``key``; for a drum kit (``kit``: its sounds'
    MIDI numbers) ``{sound}``, or None where the kit has no such sound; for a single recording (an empty ``kit``) its
    degree in C. The note value is the caller's to add."""
    if type(midi) is not int or not 0 <= midi <= 127:
        raise ValueError("midi must be an integer from 0 to 127")
    if kit:
        return next(({"sound": name} for name, number in DRUMS.items() if number == midi and midi in kit), None)
    return dict(zip(("degree", "octave"), _placed(midi, "C" if kit is not None else key)))


def row_token(row: dict, chords: bool = False, kit=None) -> str:
    """A row as the token SSIS's ``note_plan`` reads (``I♩``, ``I7/III♪``, ``null♪``; a kit's sound as that sound's note name),
    its ``octave`` left out: SSIS has no octave for a degree, so :func:`note_plan` adds it to SSIS's result."""
    row, signal = _note(row, chords, kit), _ssis()
    pitch = row.get("degree") if not kit else None if row["sound"] is None else flat_name(DRUMS[row["sound"]])
    return (pitch or "null") + ("/" + row["on"] if pitch and row.get("on") else "") + _MARKS[row["note_value"]] + "".join(
        _MARKS[row["note_value"] * 2 ** (dot + 1)] for dot in range(row["dots"]))


def _is_drums(notes) -> bool:
    """🥁 Whether rows say so themselves: a ``sound`` in place of a degree."""
    return any(isinstance(row, dict) and "sound" in row for row in notes)


def row_label(row: dict) -> str:
    """A row as a short label for a reader, whatever shows it: its degree (``I on III`` with a bass; ``🥁kick`` a drum; ``⏸`` a
    rest), its octave as a small number when it is not 4, its note value as a note mark and a ``·`` per dot: ``I₅♩``."""
    row = _note(row, True, tuple(DRUMS.values()) if _is_drums([row]) else None)
    name, octave = row["sound"] if "sound" in row else row["degree"], row.get("octave")
    small = str(octave).translate(str.maketrans("-0123456789", "₋₀₁₂₃₄₅₆₇₈₉")) if octave not in (None, 4) else ""
    return ("⏸" if name is None else ("🥁" if "sound" in row else "") + name + small + (" on " + row["on"] if row.get("on") else "")) \
        + _MARKS[row["note_value"]] + "·" * row["dots"]


def _note(row, chords: bool, kit) -> dict:
    """One row, checked: ``{degree, octave, note_value, dots}`` (and ``on`` where a chord has a bass), or ``{sound, note_value, dots}``
    for a kit. A chord that carries its bass in ``degree`` (``I/III``, as an earlier original wrote it) is split into the two fields."""
    if not isinstance(row, dict):
        raise ValueError("each note must be a row of named fields")
    if set(row) - {"degree", "octave", "on", "sound", "note_value", "dots"}:
        raise ValueError(f"a note has degree, octave and on, or sound, then note_value and dots: {', '.join(map(str, row))}")
    value, dots = row.get("note_value"), row.get("dots", 0)
    if type(value) is not int or value not in _MARKS:
        raise ValueError(f"note_value must be 1, 2, 4, 8 or 16: {value!r}")
    if type(dots) is not int or not 0 <= dots <= 2 or value * 2 ** dots > 16:
        raise ValueError(f"dots must be 0, 1 or 2, down to a sixteenth: {dots!r}")
    if kit:
        sound, sounds = row.get("sound"), [name for name, midi in DRUMS.items() if midi in kit]
        if "degree" in row or (sound is not None and sound not in sounds):
            raise ValueError(f"sound must be one of {', '.join(sounds)}, or null: {row.get('degree', sound)!r}")
        return {"sound": sound, "note_value": value, "dots": dots}
    degree, octave, bass = row.get("degree"), row.get("octave", 4), row.get("on")
    if chords and isinstance(degree, str) and "/" in degree and bass is None:
        degree, _, bass = degree.partition("/")
    if bass is not None and not (chords and isinstance(degree, str) and isinstance(bass, str) and _DEGREE.fullmatch(bass)):
        raise ValueError(f"on must be the degree a chord stands on (I to VII, ♭ before it): {bass!r}")
    if "sound" in row or (degree is not None and not (isinstance(degree, str) and _DEGREE.match(degree) and (chords or _DEGREE.fullmatch(degree))
                                                    and not re.search(r"[\s/]", degree))):
        raise ValueError(f"degree must be {'a chord on ' if chords else ''}I to VII (♭ before it) or null: {row.get('sound', degree)!r}")
    if degree is None:
        octave = None                                        # a rest has no pitch, whatever stands in its cell
    elif type(octave) is not int or not -1 <= octave <= 9:
        raise ValueError(f"octave must be a whole number from -1 to 9 (4: from middle C upward): {octave!r}")
    return {"degree": degree, "octave": octave, "note_value": value, "dots": dots, **({} if bass is None else {"on": bass})}


def note_plan(notes, bpm=120, key="C", transpose=0, chords=False, kit=None):
    """🎹 SSIS's ``note_plan`` of rows: ``notes`` is a list of rows, or a list of such lists (a song's parts in order, whose
    entries then carry ``part``); the result is SSIS's (``[{note, midi, start_us, duration_us}]``), 12 semitones added per
    ``octave`` above 4. ``transpose`` moves the whole track (a track's octave, as semitones).

    ``kit`` is None for a pitched voice. For an unpitched one the key changes nothing: ``kit`` is a drum kit's sounds as
    MIDI numbers (a row's ``sound`` names one), or empty for a single recording, whose degrees are read in C
    whatever the key (``I`` is the recording as it is)."""
    if kit is not None and not kit:
        key = "C"
    signal, parts = _ssis(), notes if notes and all(isinstance(part, list) for part in notes) else [notes]
    if not isinstance(notes, list) or type(transpose) is not int or not -24 <= transpose <= 24:
        raise ValueError("notes must be rows, and transpose an integer from -24 to 24")
    texts, shifts = [], []
    for part in parts:
        tokens = []
        for row in part:
            token, row = row_token(row, chords, kit), _note(row, chords, kit)
            sounds = row.get("degree") is not None or row.get("sound") is not None
            # 🎹 a chord sounds several tones: SSIS says how many, so each takes its row's octave
            count = len(signal.note_plan(token, key=key, chords=True)) if chords and sounds else 1
            shifts += [12 * (row["octave"] - 4) if sounds and "octave" in row else 0] * count
            tokens.append(token)
        texts.append(" ".join(tokens))
    plan = signal.note_plan(texts if parts is notes else texts[0], bpm, 8, key, 0, chords)
    for note, shift in zip(plan, shifts, strict=True):
        if note["midi"] is not None:
            note["midi"] += shift + transpose
            if not 0 <= note["midi"] <= 127:
                raise ValueError(f"note outside MIDI 0..127: {flat_name(max(0, min(127, note['midi'])))}")
        if note["note"] is not None:
            note["note"] = flat_name(note["midi"])
    return plan


def _parts(track: dict) -> list[dict]:
    """A track's parts: its ``parts`` (each ``{name, notes}``), or its ``notes`` as one part without a name."""
    if "parts" in track and "notes" in track:
        raise ValueError("a track has notes or parts, not both")
    parts = track.get("parts") if "parts" in track else [{"name": "", "notes": track.get("notes") or []}]
    if not isinstance(parts, list) or not parts or not all(isinstance(part, dict) and isinstance(part.get("notes") or [], list) for part in parts):
        raise ValueError("parts must be rows of a name and notes")
    names = [part.get("name") for part in parts]
    if "parts" in track and (not all(isinstance(name, str) and name and not re.search(r"[\s=()]", name) for name in names) or len(set(names)) < len(names)):
        raise ValueError("each part needs its own name, without spaces")
    return [{"name": part.get("name") or "", "notes": part.get("notes") or []} for part in parts]


def _played(track: dict, order: str = "", times: int = 1) -> list[dict]:
    """A track's parts as they are played: in the song's ``order`` (QueRyu), ``times`` over; a track without parts as it is."""
    parts = _parts(track)
    if "parts" in track:
        queryu = _queryu()
        rows = queryu.arrange_table([[part["name"], index] for index, part in enumerate(parts)], queryu.repeat_text(order).split(), header=False)
        parts = [parts[index] for _, index in rows]
        if not parts:
            raise ValueError("the song's order names none of this track's parts")
    return parts * times


def track_plan(track: dict, key="C", bpm=120, order="", kit=None, moved=True, times=1) -> dict:
    """🎼 One track, planned: ``{notes, sections, text}``. Its parts go in the song's ``order`` (QueRyu: names, ``( … )*N``
    repeats them), a track without parts plays its notes; ``times`` plays it that many times over (a looping track).
    ``moved`` adds the track's ``octave_shift``. ``sections`` is ``{labels, starts_us}`` for a track with parts, else None;
    ``text`` is the track's rows as TOON, for a format that keeps a text beside the notes (MusicXML)."""
    parts, chords = _parts(track), _yes(track.get("chords"))
    if type(times) is not int or not 1 <= times <= 64:
        raise ValueError("times must be 1 to 64")
    named, played = "parts" in track, _played(track, order, times)
    plan = note_plan([part["notes"] for part in played], bpm, key, 12 * track.get("octave_shift", 0) if moved else 0, chords, kit)
    starts = {note["part"]: note["start_us"] for note in reversed(plan)}
    kept = {"parts": [{"name": part["name"], "notes": _rows(part["notes"], chords, kit)} for part in parts]} if named \
        else {"notes": _rows(parts[0]["notes"], chords, kit)}
    return {"notes": plan, "text": dump_toon(kept),
            "sections": {"labels": [played[index]["name"] for index in sorted(starts)], "starts_us": [starts[index] for index in sorted(starts)]} if named else None}


def _rows(notes, chords: bool, kit) -> list[dict]:
    """Rows as an original keeps them: one table, ``dots`` a column only where a note has them, ``on`` only where a chord has a bass."""
    rows = [_note(row, chords, kit) for row in notes]
    dotted, based = any(row["dots"] for row in rows), any("on" in row for row in rows)
    return [{name: value for name, value in ({**row, "on": row.get("on")} if based and "degree" in row else row).items()
             if name != "dots" or dotted} for row in rows]


def text_rows(text: str, key: str = "C", chords: bool = False, kit=None, shift: int = 0) -> list[dict]:
    """📥 Typed tokens as rows: note names (``C4``), degrees (``♭III``), with ``chords`` chord names and chords on a degree
    (``Am7``, ``I7``, a bass as ``C/E``, ``I/III`` or ``I on III``), ``null``, each with SSIS's note marks (♬ ♪ ♩ 🎵 🎶, none: an
    eighth), separated by spaces or commas. A note name becomes its degree and octave in ``key``; for a ``kit`` (see
    :func:`note_plan`) its sound. ``shift`` moves everything by that many semitones first (an older song's transposition)."""
    signal, typed, tokens = _ssis(), [token for token in re.split(r"[\s,]+", text.replace("\ufe0e", "").replace("\ufe0f", "")) if token], []
    while typed:                                             # SSIS's "I on III" is "I/III"
        token = typed.pop(0)
        tokens.append(f"{tokens.pop()}/{typed.pop(0)}" if token == "on" and tokens and typed else token)
    marks, rows = {mark: 16 // value for value, mark in _MARKS.items()}, []

    def moved(match, semitones):                             # a degree's one spelling in the key, moved: (spelling, octave)
        if match is None:
            raise ValueError(f"{'unsupported chord' if chords else 'invalid note'}: {token}")
        return _flat(match[1] + match[2], key, semitones)

    for token in tokens:
        pitch, valued = re.fullmatch(r"(.*?)([♬♪♩🎵🎶]*)", token).groups()
        length = sum(marks[mark] for mark in valued) or 2    # in sixteenths; no mark was an eighth
        shapes = {16 // value * (2 - 0.5 ** dots): (value, dots) for value in _MARKS for dots in range(3) if value * 2 ** dots <= 16}
        if length not in shapes:
            raise ValueError(f"not a note value with dots: {token}")
        row = dict(zip(("note_value", "dots"), shapes[length]))
        head, slash, bass = pitch.partition("/")
        if pitch == "null":
            row = {"sound": None, **row} if kit else {"degree": None, "octave": None, **row}
        elif kit:
            named = re.fullmatch(r"[A-Ga-g][#b♯♭]?-?[0-9]", pitch)
            if not named or signal.note_number(pitch) + shift not in kit:
                raise ValueError(f"no such sound in this kit: {token}")
            row = midi_row(signal.note_number(pitch) + shift, key, kit) | row
        elif not chords and re.fullmatch(r"[A-Ga-g][#b♯♭]?-?[0-9]", pitch):
            row = dict(zip(("degree", "octave"), _placed(signal.note_number(pitch) + shift, key))) | row
        else:
            ending = r"(.*)"
            name = re.fullmatch(r"([A-G][#b♯♭]?)" + ending, head) if chords else None
            if name:                                         # a chord name on a key name: the same chord, on its degree
                signal.note_plan(pitch, key=key, chords=True)
                degree, octave = _placed(60 + signal.note_number(name[1]) + shift, key)
                tail = name[2]
            else:
                roman = re.fullmatch(r"([♭b♯#]?)([IViv]+)" + (ending if chords else ""), head)
                signal.note_plan(pitch, key=key, chords=chords)   # SSIS says whether it reads it
                (degree, octave), tail = moved(roman, shift), roman[3] if chords else ""
                octave += 4
            row = {"degree": degree + tail, "octave": octave, **row}
            if slash:                                        # the bass: a pitch class under the root, so no octave of its own
                low = re.fullmatch(r"[A-G][#b♯♭]?", bass)
                row["on"] = (degree_names(key)[(signal.note_number(bass) + shift - _root("I", key)) % 12] if low
                             else moved(re.fullmatch(r"([♭b♯#]?)([IViv]+)", bass), shift)[0])
        rows.append(row)
    return rows


def _named_row(row, kit):
    """📥 A row as the first rows were written (``value``; an ``octave`` counted from 0; a kit's n-th ``sound``) as today's columns
    say it. Any other row, today's among them, is left as it is."""
    if not isinstance(row, dict) or "value" not in row or "note_value" in row:
        return row
    row = {("note_value" if name == "value" else name): cell for name, cell in row.items()}
    sounds = [name for name, midi in DRUMS.items() if not kit or midi in kit]
    if type(row.get("sound")) is int and 1 <= row["sound"] <= len(sounds):
        row["sound"] = sounds[row["sound"] - 1]
    if "degree" in row and (row["degree"] is None or type(row.get("octave", 0)) is int):
        row["octave"] = None if row["degree"] is None else row.get("octave", 0) + 4
    return row


def _flat_rows(notes, key: str):
    """♭ Rows as they came (a ``♯`` degree, a bass inside ``degree``) with every degree in its one spelling; the rest is left to :func:`_note`."""
    rows = []
    for row in notes if isinstance(notes, list) else ():
        named = re.fullmatch(r"([♭b♯#]?[IViv]+)([^/]*)(?:/(.+))?", row["degree"]) if isinstance(row, dict) and isinstance(row.get("degree"), str) else None
        if named:
            degree, octave = _flat(named[1], key)
            row = {**row, "degree": degree + named[2], **({"on": named[3]} if named[3] and row.get("on") is None else {})}
            if octave and type(row.get("octave", 4)) is int:
                row["octave"] = row.get("octave", 4) + octave
            if isinstance(row.get("on"), str) and re.fullmatch(r"[♭b♯#]?[IViv]+", row["on"]):
                row["on"] = _flat(row["on"], key)[0]
        rows.append(row)
    return rows if isinstance(notes, list) else notes


def degrees(score: dict, kits=None) -> dict:
    """📥 The door every opened song comes through (a TOON original, a draft, MusicXML): each track's notes as rows (module
    docstring) and its ``octave_shift`` (−2…2; an older ``octave``). An older track's ``text`` (or MusicXML's ``notes`` of note names) is read once:
    ``name = …`` lines become parts, ``( … )*N`` is opened (QueRyu), a note name becomes its degree in the song's key, a kit's
    its sound. Its ``transpose`` (semitones) becomes the ``octave_shift`` when it is whole octaves and is otherwise written into the
    notes. ♭ The key and every degree come out in their one, flat spelling (``F♯m`` → ``G♭m``, ``♯IV`` → ``♭V``).
    ``kits`` names the unpitched voices: ``{voice: kit}`` (see :func:`note_plan`)."""
    if not isinstance(score, dict) or not isinstance(score.get("key"), str) or not isinstance(score.get("tracks"), list):
        raise ValueError("song document must be a mapping with a key and tracks")
    tracks, song_key = [], flat_key(score["key"])
    for row in score["tracks"]:
        if not isinstance(row, dict):
            raise ValueError("each track must be a mapping")
        track, moved = {("octave_shift" if name == "octave" else name): value for name, value in row.items() if name not in ("transpose", "text")}, row.get("transpose", 0)
        kit, chords = (kits or {}).get(row.get("voice")), _yes(row.get("chords"))
        key = "C" if kit is not None and not kit else song_key
        if type(moved) is not int or not -24 <= moved <= 24:
            raise ValueError("transpose must be an integer from -24 to 24")
        if moved and "octave_shift" in track or {"octave", "octave_shift"} <= set(row):
            raise ValueError("a track has one octave_shift, or an older octave or transpose, not both")
        track.setdefault("octave_shift", moved // 12 if moved % 12 == 0 else 0)
        shift, text, notes = moved if moved % 12 else 0, row.get("text"), row.get("notes")
        kept = None
        if isinstance(text, str) and re.match(r"(notes|parts)\b", text):   # MusicXML's text beside the notes: the rows, as TOON
            kept = parse_toon(text)
        if kept is not None:
            track.pop("notes", None)
            track |= kept
        elif isinstance(text, str) and text.strip():
            track.pop("notes", None)
            read = lambda body: text_rows(_queryu().repeat_text(body), key, chords, kit, shift)   # noqa: E731
            lines = [line for line in text.split("\n") if line.strip()]
            if any("=" in line for line in lines):
                named = [re.fullmatch(r"\s*([^\s=]+)\s*=\s*([^=]+)", line) for line in lines]
                if not all(named):
                    raise ValueError(f"an older track's parts are lines of name = notes: {text.strip()[:40]}")
                track["parts"] = [{"name": match[1], "notes": read(match[2])} for match in named]
            else:
                track["notes"] = read(text)
        elif isinstance(notes, list) and notes and all(isinstance(note, dict) and "note" in note for note in notes):   # MusicXML's notes
            track["notes"] = [part for note in notes for part in text_rows(note["note"] or "null", key, False, kit, shift)
                              if not part.update(note_value=note.get("value", 8))]
        elif text is not None and not isinstance(text, str):
            raise ValueError("track text must be a string")
        read_rows = lambda notes: _flat_rows([_named_row(note, kit) for note in notes] if isinstance(notes, list) else notes, key)   # noqa: E731
        if "notes" in track:
            track["notes"] = read_rows(track["notes"])
        if isinstance(track.get("parts"), list):
            track["parts"] = [{**part, "notes": read_rows(part.get("notes"))} if isinstance(part, dict) else part for part in track["parts"]]
        tracks.append(track)
    return {**score, "key": song_key, "tracks": tracks}


def read_document(text: str, kits=None) -> dict:
    """A song TOON original, read: see :func:`read_song`."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty song document")
    return read_song(parse_toon(text), kits)


def read_song(payload, kits=None) -> dict:
    """``{key, bpm, order, lyrics, appearance, tracks: [{id, name, voice, octave_shift, chords, loop, appearance, pad?}]}``, each
    track with its ``notes`` or its ``parts`` (module docstring), whatever the document held (:func:`degrees`, with ``kits``).
    The song's and each track's ``appearance`` hold only the fields set (a track's over the song's over the defaults); ``pad``
    is the 🎛 virtual pad whose 🎙 recording a track plays (the recording stays in the browser that made it: the document
    keeps the pad's number, not the sound)."""
    if not isinstance(payload, dict):
        raise ValueError("song document must be a mapping")
    song = payload.get("song", payload)
    if not isinstance(song, dict):
        raise ValueError("song block must be a mapping")
    key, bpm = song.get("key"), song.get("bpm")
    if not isinstance(key, str) or not key.strip():
        raise ValueError("key is required")
    if type(bpm) is not int or not 30 <= bpm <= 300:
        raise ValueError("bpm must be an integer from 30 to 300")
    key = flat_key(key)
    rows = song.get("tracks")
    if rows is None and ("notes" in song or "parts" in song):   # one line of notes, written without a track: its one track
        drums = _is_drums(note for part in _parts(song) for note in part["notes"])
        rows = [{"id": "notes", "name": song.get("title") or "🎼", "voice": song.get("voice") or ("drums" if drums else "piano"),
                 **{name: song[name] for name in ("chords", "notes", "parts") if name in song}}]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 16:
        raise ValueError("provide 1..16 tracks")
    rows = degrees({"key": key, "tracks": rows}, kits)["tracks"]
    tracks = []
    seen = set()
    for row in rows:
        track_id = row.get("id")
        if not isinstance(track_id, str) or not track_id.strip() or track_id in seen:
            raise ValueError("each track needs a unique id")
        seen.add(track_id)
        name = row.get("name")
        voice = row.get("voice")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("each track needs a name")
        if not isinstance(voice, str) or not voice.strip():
            raise ValueError("each track needs a voice")
        octave, pad, chords, kit = row["octave_shift"], row.get("pad"), _yes(row.get("chords")), (kits or {}).get(voice)
        if type(octave) is not int or not -2 <= octave <= 2:
            raise ValueError("octave_shift must be an integer from -2 to 2")
        if pad is not None and (type(pad) is not int or not 0 <= pad <= 1023):
            raise ValueError("pad must be an integer from 0 to 1023")
        parts = _parts(row)
        if sum(len(part["notes"]) for part in parts) > 256:
            raise ValueError("provide at most 256 notes a track")
        # a kit's rows say so themselves (``sound``), so a document reads the same without the page's list of kits
        read = lambda notes: _rows(notes, chords, kit or (tuple(DRUMS.values()) if _is_drums(notes) else kit))   # noqa: E731
        tracks.append({
            "id": track_id,
            "name": name,
            "voice": voice,
            "octave_shift": octave,
            "chords": chords,
            "loop": _yes(row.get("loop")),
            **({"parts": [{"name": part["name"], "notes": read(part["notes"])} for part in parts]} if "parts" in row
               else {"notes": read(parts[0]["notes"])}),
            "appearance": _explicit(row.get("appearance")),
            **({} if pad is None else {"pad": pad}),
        })
    order = song.get("order", "")
    lyrics = song.get("lyrics", "")
    if not isinstance(order, str) or not isinstance(lyrics, str):
        raise ValueError("order and lyrics must be text")
    return {"key": key, "bpm": bpm, "order": order, "lyrics": lyrics, "appearance": _explicit(song.get("appearance")),
            "tracks": tracks}


def write_document(score: dict, kits=None) -> str:
    """TOON text for a song dict (same shape as :func:`read_document` returns; ``kits`` as there: a recording's degrees are C's)."""
    if not isinstance(score, dict):
        raise ValueError("score must be a mapping")
    body = _normalize(read_song(score, kits))
    text = dump_toon({"song": body})
    read_document(text, kits)
    return text


def _seconds(us: int) -> str:
    return f"{us / 1_000_000:.3f}".rstrip("0").rstrip(".") + " s"


def song_markdown(value) -> str:
    """🎼 One ``song`` value as Markdown: a row a note, in the order it sounds, with what the rows leave to the key and the tempo worked
    out (the pitch by name and in hertz, when it starts and how long it lasts; SSIS's arithmetic through :func:`note_plan`). The
    HTML and the terminal are the caller's Markdown. A column nothing stands in is left out. A 🔁 track is written once."""
    said = {"title", "key", "bpm", "order", "lyrics", "appearance", "tracks", "voice", "chords", "notes", "parts"}
    if not isinstance(value, dict) or set(value) - said or "tracks" in value and {"voice", "chords", "notes", "parts"} & set(value):
        raise ValueError("🎼 song takes title, key and bpm, then notes or parts (with chords and voice), or order and tracks")
    song, lines = read_song(value), []
    key, bpm, single = song["key"], song["bpm"], "tracks" not in value
    for track in song["tracks"]:
        chords, start, order = track["chords"], 0, song["order"] or " ".join(part["name"] for part in _parts(track))   # no order: as written
        rows = [(part["name"], row) for part in _played(track, order) for row in part["notes"]]
        kit = tuple(DRUMS.values()) if _is_drums([row for _, row in rows]) else None
        plan = track_plan(track, key, bpm, order, kit)["notes"] if rows else []
        for part, row in rows:
            tones, start = plan[start:start + (count := len(note_plan([row], bpm, key, 0, chords, kit)))], start + count
            row = _note(row, chords, kit)
            name, heard = row.get("degree", row.get("sound")), [tone["midi"] for tone in tones if tone["midi"] is not None and not kit]
            length = ("付点", "複付点")[row["dots"] - 1] if row["dots"] else ""
            length += "全音符" if row["note_value"] == 1 else f"{row['note_value']}分音符"
            lines.append(("" if single else track["name"] + (" 🔁" if track["loop"] else ""), part,
                          "休符" if name is None else name + (f" on {row['on']}" if row.get("on") else ""),
                          " ".join(flat_name(midi, "♭") for midi in heard),
                          f"{_ssis().note_frequency(heard[0]):.2f}".rstrip("0").rstrip(".") + " Hz" if len(heard) == 1 else "",
                          length + (f" × {count}" if count > 1 else ""), _seconds(tones[0]["start_us"]),
                          _seconds(sum(tone["duration_us"] for tone in tones))))
    if not lines:
        raise ValueError("🎼 song has no notes")
    heads = ("トラック", "パート", "音", "高さ", "周波数", "長さ", "始まり", "鳴る時間")
    keep = [index for index in range(len(heads)) if any(line[index] for line in lines)]
    table = [heads, ("---",) * len(heads), *lines]
    cell = lambda text: text.replace("\\", "\\\\").replace("|", "\\|")   # noqa: E731
    return "\n\n".join([*([f"**{value['title']}**"] if value.get("title") else []),
                        f"キー {key}（octave 4 の I は {flat_name(_root('I', key), '♭')}）、♩ = {bpm}（1 拍 {_seconds(round(60_000_000 / bpm))}）",
                        "\n".join("| " + " | ".join(cell(line[index]) for index in keep) + " |" for line in table)]) + "\n"


def _normalize(score: dict) -> dict:
    """The original's shape: an appearance only where one is set, a pad only where a track has one."""
    body = {"key": score["key"], "bpm": score["bpm"], "order": score.get("order", ""), "lyrics": score.get("lyrics", "")}
    parent = _explicit(score.get("appearance"))
    if parent:
        body["appearance"] = parent
    body["tracks"] = []
    for track in score["tracks"]:
        row = {
            "id": track["id"],
            "name": track["name"],
            "voice": track["voice"],
            "octave_shift": track["octave_shift"],
            "chords": "yes" if track.get("chords") else "no",
            "loop": "yes" if track.get("loop") else "no",
        }
        if "pad" in track:
            row["pad"] = track["pad"]
        own = _explicit(track.get("appearance"))
        if own:
            row["appearance"] = own
        row |= {"parts": track["parts"]} if "parts" in track else {"notes": track["notes"]}
        body["tracks"].append(row)
    return body
