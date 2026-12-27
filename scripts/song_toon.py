"""Song document as TOON: track order, names, voices, text, and appearance (a track's own fields over the song's; not MusicXML).

🎼 A song keeps its key and, for every note, a degree of that key: ``I``…``VII`` (``♭`` / ``♯`` before one for a note off the
scale), then octave marks (``'`` an octave up, ``,`` an octave down, repeatable), then its note value (♬ ♪ ♩ 🎵 🎶): ``I III V I'``,
``♭VII,♩``. A chord track keeps SSIS's chord spelling (``ii7``, ``I/III``, ``I on ♭III``); ``null`` is a rest. No note name
(``C4``) is kept: changing the key moves the song. An unpitched voice does not follow the key (``kit``, see :func:`note_plan`).
What was written with note names is turned into degrees once, where it is opened (:func:`degrees`, :func:`degree_text`).

⬆️ The octave marks belong in SSIS (SciSeqInfSuites ``ssislib/signal.py`` ``note_plan``): its degree pattern
``step = r"([♭b♯#]?)([IViv]+)"`` should read ``r"([♭b♯#]?)([IViv]+)('+|,+)?"`` and add ``12 * (count of ' − count of ,)`` to the
root. Until it does, :func:`note_plan` here hands SSIS such a note as the name SSIS itself gives its pitch; every pitch is SSIS's.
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
except ModuleNotFoundError:
    from ironlib.json_structure import dump_toon, parse_toon

    def _ssis():
        from ssislib import signal
        return signal

_ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII")
_VALUES = "[♬♪♩🎵🎶]*"                                            # a token's note value, as SSIS reads it
_NOTE = re.compile(r"([♭b♯#]?)([IViv]+)('+|,+)?(" + _VALUES + ")")   # a single note as a song keeps it


@functools.cache
def _root(degree: str, key: str) -> int:
    """MIDI number SSIS gives a degree of ``key`` (``♭III``): from middle C upward."""
    return _ssis().note_plan(degree, key=key)[0]["midi"]


def _name(midi: int, token: str) -> str:
    """SSIS's name of a MIDI number (``C#5``), for a token that asked for it."""
    if not 0 <= midi <= 127:
        raise ValueError(f"note outside MIDI 0..127: {token}")
    signal = _ssis()
    return signal.pitch(signal.note_frequency(midi))["note"]


@functools.cache
def degree_names(key: str) -> tuple[str, ...]:
    """The twelve semitones from ``key``'s own note up, each as a degree: the scale's seven, then ``♭`` of the degree above
    (``♭III``), then ``♯`` of the one below where no flat reaches (a minor key's ``♯VII``). SSIS says where each degree sounds."""
    names = [None] * 12
    for mark in ("", "♭", "♯"):
        for roman in _ROMAN:
            above = _root(mark + roman, key) - _root("I", key)
            if 0 <= above < 12 and names[above] is None:
                names[above] = mark + roman
    return tuple(names)


def _degree(midi: int, key: str, kit, token: str) -> str:
    """A MIDI number as a kept note: a degree of ``key`` with its octave marks, or the kit's sound on that number."""
    if kit:
        if midi not in kit:
            raise ValueError(f"no such sound in this kit: {token}")
        return _ROMAN[kit.index(midi) % 7] + "'" * (kit.index(midi) // 7)
    octaves, above = divmod(midi - _root("I", key), 12)
    return degree_names(key)[above] + ("'" * octaves if octaves > 0 else "," * -octaves)


def _midi(match, key: str) -> int:
    return _root(match[1] + match[2], key) + 12 * (len(match[3] or "") * (-1 if (match[3] or "").startswith(",") else 1))


def degree_text(text: str, key: str = "C", chords: bool = False, kit=None, shift: int = 0) -> str:
    """📥 A track's text with every note name turned into a degree of ``key`` (``C4 E♭4 G4`` in C → ``I ♭III V``; with ``chords``
    a chord name, ``Am7/C`` → ``VIm7/I``: the same chord, which outside C may sound an octave above where the name put it, as a
    degree sounds from the key's own note up and a chord takes no octave mark); what is already a degree, a rest, a part's
    ``name =`` and ``( … )*N`` stay as typed.
    ``kit`` as in :func:`note_plan`. ``shift`` moves the notes by that many semitones first (an older song's transposition)."""
    if not isinstance(text, str):
        raise ValueError("track text must be a string")
    if kit is not None and not kit:
        key = "C"
    signal = _ssis()

    def read(token):
        if chords:
            named = re.fullmatch(r"([A-G][#b♯♭]?)([^/]*?)(?:/([A-G][#b♯♭]?))?(" + _VALUES + ")", token)
            try:
                named and signal.note_plan(token, key=key, chords=True)
            except ValueError:
                named = None
            if shift % 12 and (named or re.match(r"[♭b♯#]?[IViv]", token)):
                raise ValueError(f"cannot move a chord track by {shift} semitones: change the key")
            if not named:
                return token
            degree = lambda name: degree_names(key)[(signal.note_number(name) - _root("I", key)) % 12]   # noqa: E731
            return degree(named[1]) + named[2] + ("/" + degree(named[3]) if named[3] else "") + named[4]
        pieces = [piece for piece in token.split(",") if piece]
        named = [re.fullmatch(r"([A-Ga-g][#b♯♭]?-?[0-9])(" + _VALUES + ")", piece) for piece in pieces]
        if any(named) and all(match or re.fullmatch("null" + _VALUES, piece) for match, piece in zip(named, pieces)):
            return " ".join(_degree(signal.note_number(match[1]) + shift, key, kit, token) + match[2] if match else piece
                            for match, piece in zip(named, pieces))   # note names (commas between them were separators)
        kept = _NOTE.fullmatch(token)
        if shift and kept and not kit:
            return _degree(_midi(kept, key) + shift, key, kit, token) + kept[4]
        if shift and not kit and not re.fullmatch(r"null" + _VALUES + r"|\*[0-9]+", token):
            raise ValueError(f"cannot move by {shift} semitones: {token}")
        return token

    lines = []
    for line in text.replace("\ufe0e", "").replace("\ufe0f", "").split("\n"):
        name, equals, body = line.partition("=") if "=" in line else ("", "", line)
        lines.append(name + equals + re.sub(r"[^\s()]+", lambda match: read(match[0]), body))
    return "\n".join(lines)


def note_plan(text, bpm=120, note_unit=8, key="C", transpose=0, chords=False, kit=None):
    """🎹 SSIS's ``note_plan`` of a track as a song keeps it (the same arguments and result), reading the octave marks SSIS does
    not read yet (module docstring) and refusing a note name: ``I'`` in C is C5, ``V,`` is G3.

    ``kit`` is None for a pitched voice. For an unpitched one the key changes nothing: ``kit`` is its sounds' MIDI numbers in
    order, and degree n is its n-th sound (``I`` the first, ``I'`` the eighth); an empty ``kit`` is one recording, whose
    degrees are read in C whatever the key (``I`` is the recording as it is)."""
    if kit is not None and not kit:
        key = "C"

    def sounding(token):
        match, wrong = _NOTE.fullmatch(token), ValueError(f"{'unsupported chord' if chords else 'invalid note'}: {token}")
        if token == "on" or re.fullmatch("null" + _VALUES, token):
            return token
        if kit:
            if not match or match[1] or match[2].upper() not in _ROMAN or (match[3] or "").startswith(","):
                raise wrong
            index = _ROMAN.index(match[2].upper()) + 7 * len(match[3] or "")
            if index >= len(kit):
                raise ValueError(f"no such sound in this kit (it has {len(kit)}): {token}")
            return _name(kit[index], token) + match[4]
        if not re.match(r"[♭b♯#]?[IViv]", token) or (not match and ("," in token or "'" in token)) or (match and match[3] and chords):
            raise wrong
        return _name(_midi(match, key), token) + match[4] if match and match[3] else token

    read = lambda part: " ".join(map(sounding, part.replace("\ufe0e", "").replace("\ufe0f", "").split()))   # noqa: E731
    if isinstance(text, list) and all(isinstance(part, str) for part in text):
        text = [read(part) for part in text]
    elif isinstance(text, str):
        text = read(text)
    return _ssis().note_plan(text, bpm, note_unit, key, transpose, chords)


def degrees(score: dict, kits=None) -> dict:
    """📥 The door every opened song comes through (a TOON original, a draft, MusicXML): each track's text in degrees
    (:func:`degree_text`) and its ``octave`` (−2…2). An older song's ``transpose`` (semitones) becomes that octave when it is
    whole octaves, and is otherwise written into the notes. ``kits`` names the unpitched voices: ``{voice: kit}``."""
    if not isinstance(score, dict) or not isinstance(score.get("key"), str) or not isinstance(score.get("tracks"), list):
        raise ValueError("song document must be a mapping with a key and tracks")
    tracks = []
    for row in score["tracks"]:
        if not isinstance(row, dict):
            raise ValueError("each track must be a mapping")
        track, moved = {name: value for name, value in row.items() if name != "transpose"}, row.get("transpose", 0)
        if type(moved) is not int or not -24 <= moved <= 24:
            raise ValueError("transpose must be an integer from -24 to 24")
        if moved and "octave" in row:
            raise ValueError("a track has an octave or an older transpose, not both")
        track.setdefault("octave", moved // 12 if moved % 12 == 0 else 0)
        track["text"] = degree_text(row.get("text") or "", score["key"], _yes(row.get("chords")), (kits or {}).get(row.get("voice")),
                                    moved if moved % 12 else 0)
        tracks.append(track)
    return {**score, "tracks": tracks}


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


def read_document(text: str, kits=None) -> dict:
    """A song TOON original, read: see :func:`read_song`."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty song document")
    return read_song(parse_toon(text), kits)


def read_song(payload, kits=None) -> dict:
    """``{key, bpm, order, lyrics, appearance, tracks: [{id, name, voice, octave, chords, loop, text, appearance, pad?}]}``:
    the song's and each track's ``appearance`` hold only the fields set (a track's over the song's over the defaults); ``text``
    is in degrees, whatever the document held (:func:`degrees`, with ``kits``); ``pad`` is the 🎛 virtual pad a track plays, when it has one
    (a recording registered on a pad stays in the browser that made it: the document keeps the pad's number, not the sound)."""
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
    rows = song.get("tracks")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 16:
        raise ValueError("provide 1..16 tracks")
    rows = degrees({"key": key, "tracks": rows}, kits)["tracks"]
    tracks = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each track must be a mapping")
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
        octave, pad = row["octave"], row.get("pad")
        if type(octave) is not int or not -2 <= octave <= 2:
            raise ValueError("octave must be an integer from -2 to 2")
        if pad is not None and (type(pad) is not int or not 0 <= pad <= 1023):
            raise ValueError("pad must be an integer from 0 to 1023")
        tracks.append({
            "id": track_id,
            "name": name,
            "voice": voice,
            "octave": octave,
            "chords": _yes(row.get("chords")),
            "loop": _yes(row.get("loop")),
            "text": row["text"],
            "appearance": _explicit(row.get("appearance")),
            **({} if pad is None else {"pad": pad}),
        })
    order = song.get("order", "")
    lyrics = song.get("lyrics", "")
    if not isinstance(order, str) or not isinstance(lyrics, str):
        raise ValueError("order and lyrics must be text")
    return {"key": key, "bpm": bpm, "order": order, "lyrics": lyrics, "appearance": _explicit(song.get("appearance")),
            "tracks": tracks}


def write_document(score: dict) -> str:
    """TOON text for a song dict (same shape as :func:`read_document` returns)."""
    if not isinstance(score, dict):
        raise ValueError("score must be a mapping")
    body = _normalize(read_song(score))
    text = dump_toon({"song": body})
    read_document(text)
    return text


def _normalize(score: dict) -> dict:
    """The original's shape: an appearance only where one is set, so a default song stays a plain table of tracks."""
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
            "octave": track["octave"],
            "chords": "yes" if track.get("chords") else "no",
            "loop": "yes" if track.get("loop") else "no",
            "text": track.get("text", ""),
        }
        if "pad" in track:
            row["pad"] = track["pad"]
        own = _explicit(track.get("appearance"))
        if own:
            row["appearance"] = own
        body["tracks"].append(row)
    return body
