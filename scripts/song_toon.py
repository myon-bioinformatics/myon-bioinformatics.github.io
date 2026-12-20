"""Song document as TOON: track order, names, voices, text, and appearance (a track's own fields over the song's; not MusicXML)."""
from __future__ import annotations

import importlib.util
from pathlib import Path


def _beside(name, relative):
    """A module the Pyodide room mounts beside this one, or the checkout's copy loaded by path (the build, the tests)."""
    import importlib
    try:
        return importlib.import_module(name)
    except ImportError:
        spec = importlib.util.spec_from_file_location("portfolio_song_" + name.replace(".", "_"),
                                                      Path(__file__).resolve().parent / relative)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


_codec = _beside("ironlib.json_structure", "../vendor/ironlib/json_structure.py")   # Ironmate's TOON codec
dump_toon, parse_toon = _codec.dump_toon, _codec.parse_toon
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


def read_document(text: str) -> dict:
    """A song TOON original, read: see :func:`read_song`."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty song document")
    return read_song(parse_toon(text))


def read_song(payload) -> dict:
    """``{key, bpm, order, lyrics, appearance, tracks: [{id, name, voice, transpose, chords, loop, text, appearance}]}``:
    the song's and each track's ``appearance`` hold only the fields set (a track's over the song's over the defaults)."""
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
    tracks = []
    seen = set()
    for index, row in enumerate(rows):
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
        transpose = row.get("transpose", 0)
        if type(transpose) is not int or not -24 <= transpose <= 24:
            raise ValueError("transpose must be an integer from -24 to 24")
        text_value = row.get("text", "")
        if text_value is None:
            text_value = ""
        if not isinstance(text_value, str):
            raise ValueError("track text must be a string")
        tracks.append({
            "id": track_id,
            "name": name,
            "voice": voice,
            "transpose": transpose,
            "chords": _yes(row.get("chords")),
            "loop": _yes(row.get("loop")),
            "text": text_value,
            "appearance": _explicit(row.get("appearance")),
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
    body = _normalize(score)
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
            "transpose": int(track.get("transpose", 0)),
            "chords": "yes" if track.get("chords") else "no",
            "loop": "yes" if track.get("loop") else "no",
            "text": track.get("text", ""),
        }
        own = _explicit(track.get("appearance"))
        if own:
            row["appearance"] = own
        body["tracks"].append(row)
    return body
