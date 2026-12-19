"""Song document as TOON: track order, names, voices, text, and colors (not MusicXML)."""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_TRACK_COLORS = (
    "#2563eb", "#16a34a", "#ea580c", "#9333ea", "#0891b2", "#ca8a04",
    "#db2777", "#4f46e5", "#059669", "#dc2626", "#7c3aed", "#0d9488",
    "#c026d3", "#65a30d", "#e11d48", "#0284c7",
)
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _codec():
    package = _ROOT / "vendor/toon_format/__init__.py"
    module = sys.modules.get("toon_format")
    if module is not None:
        if Path(module.__file__).resolve() != package.resolve():
            raise RuntimeError("unexpected TOON provider")
        return module
    spec = importlib.util.spec_from_file_location(
        "toon_format", package, submodule_search_locations=[str(package.parent)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["toon_format"] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop("toon_format", None)
        raise
    return module


def default_color(index: int) -> str:
    return _TRACK_COLORS[index % len(_TRACK_COLORS)]


def _yes(value) -> bool:
    if isinstance(value, bool):
        return value
    if value in (None, "", "no", "false", "0"):
        return False
    if value in ("yes", "true", "1"):
        return True
    raise ValueError(f"invalid boolean: {value!r}")


def _color(value, *, index: int) -> str:
    if not isinstance(value, str) or not _HEX.fullmatch(value):
        return default_color(index)
    return value.lower()


def read_document(text: str) -> dict:
    """``{key, bpm, order?, lyrics?, tracks: [{id, name, voice, transpose, chords, loop, text, color}]}``."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty song document")
    payload = _codec().loads(text, strict=True)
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
            "color": _color(row.get("color", ""), index=index),
        })
    order = song.get("order", "")
    lyrics = song.get("lyrics", "")
    if not isinstance(order, str) or not isinstance(lyrics, str):
        raise ValueError("order and lyrics must be text")
    return {"key": key, "bpm": bpm, "order": order, "lyrics": lyrics, "tracks": tracks}


def write_document(score: dict) -> str:
    """TOON text for a song dict (same shape as :func:`read_document` returns)."""
    if not isinstance(score, dict):
        raise ValueError("score must be a mapping")
    body = _normalize(score)
    text = _codec().dumps({"song": body})
    read_document(text)
    return text


def _normalize(score: dict) -> dict:
    key, bpm, tracks = score["key"], score["bpm"], score["tracks"]
    body = {
        "key": key,
        "bpm": bpm,
        "order": score.get("order", ""),
        "lyrics": score.get("lyrics", ""),
        "tracks": [],
    }
    for index, track in enumerate(tracks):
        body["tracks"].append({
            "id": track["id"],
            "name": track["name"],
            "voice": track["voice"],
            "transpose": int(track.get("transpose", 0)),
            "chords": "yes" if track.get("chords") else "no",
            "loop": "yes" if track.get("loop") else "no",
            "text": track.get("text", ""),
            "color": _color(track.get("color", ""), index=index),
        })
    return body