"""Emoji signs: what an emoji stands for on a control, written once and read both ways.

``emoji-signs.toon`` is the vocabulary, written in TOON as ``name: emoji words``
under an area (``switch`` → ``warm: 🔥 先に温める``), with the same names under
``en`` for the English words. A sign's full name is ``area.name``
(``switch.warm``). Inside one area an emoji, a Japanese word and an English word
each belong to one sign, so a control is read back to its name from any of the
three; an emoji that appears in several areas is listed by ``shared``.

Emoji are few, so meanings collide. A sign may also have an icon of its own
under ``icons``: a small square of dots written on one line as its colours, then
its rows (``f97316 fde047|...1....|..11....|…``: ``.`` is empty, ``1`` the first
colour). ``icon`` gives it as a pixel grid (``ironmate-pixel-grid/1``, the dot
art PySaiyanWeBoo's ``pixel_grid_svg`` draws). Of the signs that share an emoji,
the first in the table keeps it (``keeper``): areas are written in priority
order, the virtual world's first, since it took its emoji first. The others
show their icon (``keeps_emoji`` says which), and ``confusable`` lists those
that have none to tell them apart by shape or colour.

This module validates that table and goes between the name, the emoji and the
words; which controls a page has, and how they are drawn, belong to whoever
draws them. TOON is read by the caller's decoder (``toon_format.decode``):
``table`` takes one, and the other functions work on the decoded document.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

__all__ = ["SCHEMA", "SOURCE", "LABELS", "GRID", "table", "validate", "sign", "show", "read", "name_of", "shared", "misused", "icon", "keeper", "keeps_emoji", "confusable"]

SCHEMA = "taxontoy-emoji-signs/1"
SOURCE = Path(__file__).with_name("emoji-signs.toon")
LABELS = ("emoji", "words", "both")
GRID = "ironmate-pixel-grid/1"   # the dot art an icon is given as: Ironmate's pixel grid, drawn by whoever draws
_NAME = re.compile(r"[a-z][a-z0-9-]*")
_ICON = re.compile(r"[0-9a-f]{6}(?: [0-9a-f]{6}){0,8}(?:\|[.1-9]{8,16}){8,16}")


def _fold(text):
    """One spelling per word: NFKC, one space between words, lower case."""
    return " ".join(unicodedata.normalize("NFKC", text).lower().split())


def _mark(text):
    """An emoji without its presentation selector, so ⚙ and ⚙️ are one sign."""
    return text.replace("\ufe0f", "")


def _split(value):
    """``🔥 先に温める`` as (emoji, words), or None when it is not one emoji and its words."""
    if not isinstance(value, str) or value != value.strip():
        return None
    emoji, _, words = value.partition(" ")
    if not words or words != words.strip() or any(mark.isalnum() for mark in emoji) \
            or not any(unicodedata.category(mark) in ("So", "Sm", "Po") for mark in emoji):
        return None
    return emoji, words


def _dots(value):
    """An icon's (colours, rows), or None when it is not colours and a square of 8 to 16 dots that uses every colour."""
    if not isinstance(value, str) or not _ICON.fullmatch(value):
        return None
    colours, *rows = value.split("|")
    colours, used = colours.split(" "), {mark for row in rows for mark in row} - {"."}
    if any(len(row) != len(rows) for row in rows) or used != {str(at + 1) for at in range(len(colours))}:
        return None
    return colours, rows


def validate(document):
    """The errors of an emoji-signs document, in reading order; an empty list means it is sound."""
    if not isinstance(document, dict) or not {"schema", "signs", "en"} <= set(document) <= {"schema", "signs", "en", "icons"} \
            or document.get("schema") != SCHEMA:
        return [f"the document has schema {SCHEMA!r}, signs and en (and icons)"]
    signs, english = document["signs"], document["en"]
    if not isinstance(signs, dict) or not signs or not isinstance(english, dict) or not isinstance(document.get("icons", {}), dict):
        return ["signs, en and icons are areas of names"]
    errors = []
    for area, names in signs.items():
        if not isinstance(area, str) or not _NAME.fullmatch(area) or not isinstance(names, dict) or not names:
            errors.append(f"signs.{area} is a lower-case area with at least one name")
            continue
        words = english.get(area)
        if not isinstance(words, dict) or list(words) != list(names):
            errors.append(f"en.{area} has the names of signs.{area}, in the same order")
            words = {}
        seen = {"emoji": {}, "word": {}, "en": {}}
        for name, value in names.items():
            where = f"signs.{area}.{name}"
            if not isinstance(name, str) or not _NAME.fullmatch(name):
                errors.append(f"{where} is a lower-case name")
            parts = _split(value)
            if parts is None:
                errors.append(f"{where} is one emoji, a space and its words")
                continue
            said = words.get(name)
            if words and (not isinstance(said, str) or not said or said != said.strip()):
                errors.append(f"en.{area}.{name} is the English words")
                said = None
            for kind, key in (("emoji", _mark(parts[0])), ("word", _fold(parts[1])), ("en", _fold(said) if said else None)):
                if key is None:
                    continue
                if key in seen[kind]:
                    errors.append(f"{where} repeats the {kind} of {area}.{seen[kind][key]}")   # one meaning per emoji and word in an area
                seen[kind].setdefault(key, name)
    for area in english:
        if area not in signs:
            errors.append(f"en.{area} has no signs.{area}")
    drawn = {}
    for area, names in document.get("icons", {}).items():
        if not isinstance(names, dict) or not names:
            errors.append(f"icons.{area} has at least one name")
            continue
        for name, value in names.items():
            where = f"icons.{area}.{name}"
            if not isinstance(signs.get(area), dict) or name not in signs[area]:
                errors.append(f"{where} has no signs.{area}.{name}")
            if _dots(value) is None:
                errors.append(f"{where} is its colours (rrggbb), then a square of 8 to 16 rows of . and 1-9 that uses each colour")
            elif value in drawn:
                errors.append(f"{where} repeats the icon of {drawn[value]}")          # an icon is one sign's
            drawn.setdefault(value, f"{area}.{name}")
    return errors


def table(decode):
    """The committed vocabulary, decoded by the caller's TOON decoder and validated."""
    document = decode(SOURCE.read_text(encoding="utf-8"))
    errors = validate(document)
    if errors:
        raise ValueError(f"{SOURCE.name}: " + "; ".join(errors))
    return document


def _all(document):
    for area, names in document["signs"].items():
        for name, value in names.items():
            emoji, word = _split(value)
            yield {"name": f"{area}.{name}", "area": area, "emoji": emoji, "word": word, "en": document["en"][area][name]}


def sign(name, document):
    """One sign by its full name: ``switch.warm`` → its area, emoji, Japanese word and English word."""
    area, _, short = name.partition(".") if isinstance(name, str) else ("", "", "")
    value = document["signs"].get(area, {}).get(short)
    if value is None:
        raise ValueError(f"no sign is named {name!r}")
    emoji, word = _split(value)
    return {"name": name, "area": area, "emoji": emoji, "word": word, "en": document["en"][area][short]}


def show(name, document, labels="emoji", lang="ja"):
    """What a control of this sign shows: its emoji, its words (``lang`` ``ja`` or ``en``) or both, emoji first."""
    if labels not in LABELS or lang not in ("ja", "en"):
        raise ValueError(f"labels is one of {LABELS} and lang is ja or en")
    found = sign(name, document)
    words = found["word" if lang == "ja" else "en"]
    return found["emoji"] if labels == "emoji" else words if labels == "words" else f"{found['emoji']} {words}"


def read(text, document, area=None):
    """The names a shown text stands for: an emoji, its words (Japanese or English), or both as ``show`` writes them.

    With ``area`` it is that area's signs only, where at most one matches; without it, every area's match in table order.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("a text to read is nonempty")
    if area is not None and area not in document["signs"]:
        raise ValueError(f"no area is named {area!r}")
    asked, parts, found = text.strip(), _split(text.strip()), []
    for entry in _all(document):
        if area is not None and entry["area"] != area:
            continue
        words = (_fold(entry["word"]), _fold(entry["en"]))
        if _mark(asked) == _mark(entry["emoji"]) or _fold(asked) in words \
                or parts is not None and _mark(parts[0]) == _mark(entry["emoji"]) and _fold(parts[1]) in words:
            found.append(entry["name"])
    return found


def name_of(text, document, area=None):
    """The one name of a shown text; text no sign has, or that several areas share, is refused (give the area)."""
    found = read(text, document, area)
    if len(found) != 1:
        raise ValueError(f"{text!r} is no sign" if not found else f"{text!r} is shared by {', '.join(found)}: name the area")
    return found[0]


def shared(document):
    """Emoji that stand for signs in more than one area: {emoji: [names]}, in table order. An empty dict means none is reused."""
    by = {}
    for entry in _all(document):
        by.setdefault(_mark(entry["emoji"]), (entry["emoji"], []))[1].append(entry["name"])
    return {emoji: names for emoji, names in by.values() if len(names) > 1}


def icon(name, document):
    """A sign's own icon as a pixel grid (``GRID``: width, height, colors ``#RRGGBBAA`` with 0 transparent, pixels), or None
    when it has none. The dots are the table's; drawing them (an SVG, a PNG) is the drawer's."""
    found = sign(name, document)
    dots = _dots(document.get("icons", {}).get(found["area"], {}).get(name.partition(".")[2]))
    if dots is None:
        return None
    colours, rows = dots
    return {"schema": GRID, "width": len(rows), "height": len(rows), "colors": ["#00000000", *(f"#{colour}ff" for colour in colours)],
            "pixels": [[0 if mark == "." else int(mark) for mark in row] for row in rows]}


def keeper(emoji, document):
    """The sign that keeps an emoji: the first in the table that has it (areas are in priority order, the virtual world's
    first). An emoji no sign has is refused."""
    names = read(emoji, document) if isinstance(emoji, str) and emoji.strip() and _split(emoji.strip() + " x") else []
    if not names:
        raise ValueError(f"{emoji!r} is no sign's emoji")
    return names[0]


def keeps_emoji(name, document):
    """Whether a sign shows its emoji as it is: it shares it with no one, or it is the emoji's keeper. The others show their icon."""
    return keeper(sign(name, document)["emoji"], document) == name


def confusable(document):
    """Signs that share an emoji and cannot be told apart: {emoji: [names that neither keep it nor have an icon]}, in table order.

    An emoji's keeper shows the emoji; every other sign that has it needs an icon of its own (``validate`` keeps each icon one
    sign's, so two icons differ in shape or colour). An empty dict means every shared emoji is settled.
    """
    left = {}
    for emoji, names in shared(document).items():
        bare = [name for name in names[1:] if icon(name, document) is None]
        if bare:
            left[emoji] = bare
    return left


def misused(shown, document, area=None):
    """Shown texts that reuse a sign's emoji for other words: [{"text", "emoji", "names"}], in the order given.

    ``shown`` is texts as controls show them (``🔥 熱波``). A text whose emoji is a sign's (in ``area``, or anywhere) but
    whose words are not that sign's is listed with the names the emoji belongs to; an emoji alone, a sign written out, and
    text whose emoji no sign has are not.
    """
    found = []
    for text in shown:
        parts = _split(text.strip()) if isinstance(text, str) else None
        if parts is None:
            continue
        names = read(parts[0], document, area)
        if names and not read(text, document, area):
            found.append({"text": text.strip(), "emoji": parts[0], "names": names})
    return found
