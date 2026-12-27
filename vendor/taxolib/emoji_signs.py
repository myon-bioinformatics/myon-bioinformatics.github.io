"""Emoji signs: what an emoji stands for on a control, written once and read both ways.

``emoji-signs.toon`` is the vocabulary, written in TOON as ``name: emoji words``
under an area (``switch`` → ``warm: 🔥 先に温める``), with the same names under
``en`` for the English words. A sign's full name is ``area.name``
(``switch.warm``). Inside one area an emoji, a Japanese word and an English word
each belong to one sign, so a control is read back to its name from any of the
three; an emoji that appears in several areas is listed by ``shared``. A sign
may have other words for the same thing after `` | `` (``run: ▶ 実行 | 再生``,
with as many under ``en``): the first is the word it shows, and any of them
reads back to it.

A title is not a control: 📋 before the name of a list says "this is a list",
whatever the list is called. ``kinds`` writes that broad meaning once per emoji
with the words that show it (``list: 📋 一覧 | 項目 | list``), and ``judge`` says
of any shown text whether it is a sign (``same``), one of its emoji's kind
(``kin``, with the word that showed it), another meaning (``other``) or no
sign's emoji at all (``none``). Nothing is an exception: a text is judged by a
relation that is written down, and ``edges`` gives those relations as a graph
(``narrower`` from a kind to its signs) for whoever walks it (OnTautoLogy's
``reach`` and ``why``).

Emoji are few, so meanings collide. A sign may also have an icon of its own
under ``icons``: an outline (``svg 24 2563eb M12 2…``: the size of its square view
box, its colour and SVG path data; ``credits`` says whose shapes they are and
under which licence), or a small square of dots written on one line as its colours, then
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

__all__ = ["SCHEMA", "SOURCE", "LABELS", "GRID", "table", "validate", "sign", "show", "read", "name_of", "shared", "misused", "icon", "PATH", "keeper", "keeps_emoji", "confusable",
           "VERDICTS", "kind_of", "judge", "edges", "tables"]

SCHEMA = "taxontoy-emoji-signs/1"
SOURCE = Path(__file__).with_name("emoji-signs.toon")
LABELS = ("emoji", "words", "both")
VERDICTS = ("same", "kin", "other", "none")   # what a shown text is to the table, from the closest relation to none
GRID = "ironmate-pixel-grid/1"   # the dot art an icon is given as: Ironmate's pixel grid, drawn by whoever draws
_NAME = re.compile(r"[a-z][a-z0-9-]*")
PATH = "taxontoy-icon-path/1"      # an icon given as one filled outline: a square view box, a fill and SVG path data
_PATH = re.compile(r"svg (\d{2}) ([0-9a-f]{6}) ([MmLlHhVvCcSsQqTtAaZz][0-9MmLlHhVvCcSsQqTtAaZz .,\-]*)")
_ICON = re.compile(r"[0-9a-f]{6}(?: [0-9a-f]{6}){0,8}(?:\|[.1-9]{8,16}){8,16}")


def _fold(text):
    """One spelling per word: NFKC, one space between words, lower case."""
    return " ".join(unicodedata.normalize("NFKC", text).lower().split())


def _mark(text):
    """An emoji without its presentation selector, so ⚙ and ⚙️ are one sign."""
    return text.replace("\ufe0f", "")


def _words(text):
    """``実行 | 再生`` as its words, the shown one first; None when one is empty or untrimmed."""
    words = text.split(" | ") if isinstance(text, str) else [""]
    return words if all(word and word == word.strip() and "|" not in word for word in words) else None


def _split(value):
    """``🔥 先に温める`` as (emoji, the word it shows), or None when it is not one emoji and its words."""
    if not isinstance(value, str) or value != value.strip():
        return None
    emoji, _, words = value.partition(" ")
    if _words(words) is None or any(mark.isalnum() for mark in emoji) \
            or not any(unicodedata.category(mark) in ("So", "Sm", "Po") for mark in emoji):
        return None
    return emoji, _words(words)[0]


def _said(value, english):
    """Every folded word a sign answers to: its Japanese words, then its English ones."""
    return [_fold(word) for word in _words(value.partition(" ")[2]) + _words(english)]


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
    if not isinstance(document, dict) or not {"schema", "signs", "en"} <= set(document) <= {"schema", "graph", "signs", "en", "icons", "kinds", "credits"} \
            or document.get("schema") != SCHEMA:
        return [f"the document has schema {SCHEMA!r}, signs and en (and icons, kinds, credits, graph)"]
    signs, english = document["signs"], document["en"]
    if not isinstance(signs, dict) or not signs or not isinstance(english, dict) or not isinstance(document.get("icons", {}), dict) \
            or not isinstance(document.get("kinds", {}), dict):
        return ["signs, en and icons are areas of names, and kinds are names"]
    errors, broad = [], {}
    credits = document.get("credits", {})
    if not isinstance(credits, dict) or any(not isinstance(text, str) or not text.strip() for text in credits.values()):
        errors.append("credits are names with whose work it is and under which licence")
    for name, value in document.get("kinds", {}).items():
        where = f"kinds.{name}"
        parts = _split(value)
        if not isinstance(name, str) or not _NAME.fullmatch(name) or parts is None:
            errors.append(f"{where} is a lower-case name with one emoji, a space and the words that show it")
            continue
        if _mark(parts[0]) in broad:
            errors.append(f"{where} repeats the emoji of kinds.{broad[_mark(parts[0])]}")     # an emoji has one broad meaning
        broad.setdefault(_mark(parts[0]), name)
        cues = [_fold(word) for word in _words(value.partition(" ")[2])]
        if len(set(cues)) != len(cues):
            errors.append(f"{where} repeats a word")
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
            if words and _words(said) is None:
                errors.append(f"en.{area}.{name} is the English words")
                said = None
            keys = [("emoji", _mark(parts[0])), *(("word", _fold(word)) for word in _words(value.partition(" ")[2])),
                    *(("en", _fold(word)) for word in (_words(said) if said else []))]
            for kind, key in dict.fromkeys(keys):
                if key in seen[kind] and seen[kind][key] != name:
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
            if _dots(value) is None and _outline(value) is None:
                errors.append(f"{where} is its colours (rrggbb), then a square of 8 to 16 rows of . and 1-9 that uses each colour, "
                              "or svg, a view box size, a colour and closed SVG path data")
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
            yield {"name": f"{area}.{name}", "area": area, "emoji": emoji, "word": word, "en": _words(document["en"][area][name])[0],
                   "said": _said(value, document["en"][area][name])}


def sign(name, document):
    """One sign by its full name: ``switch.warm`` → its area, emoji, Japanese word and English word."""
    area, _, short = name.partition(".") if isinstance(name, str) else ("", "", "")
    value = document["signs"].get(area, {}).get(short)
    if value is None:
        raise ValueError(f"no sign is named {name!r}")
    emoji, word = _split(value)
    return {"name": name, "area": area, "emoji": emoji, "word": word, "en": _words(document["en"][area][short])[0]}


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
    asked, found = text.strip(), []
    emoji, _, rest = asked.partition(" ")
    for entry in _all(document):
        if area is not None and entry["area"] != area:
            continue
        if _mark(asked) == _mark(entry["emoji"]) or _fold(asked) in entry["said"] \
                or rest and _mark(emoji) == _mark(entry["emoji"]) and _fold(rest) in entry["said"]:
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


def _outline(value):
    """An icon's (size, colour, path data), or None when it is not ``svg``, a view box size, a colour and SVG path data."""
    found = _PATH.fullmatch(value) if isinstance(value, str) else None
    return (int(found[1]), found[2], found[3]) if found and found[3].rstrip()[-1] in "Zz" else None


def icon(name, document):
    """A sign's own icon, or None when it has none: an outline (``PATH``: size of its square view box, fill ``#RRGGBB``, SVG
    path data ``d``) or a pixel grid (``GRID``: width, height, colors ``#RRGGBBAA`` with 0 transparent, pixels). The shape
    is the table's; drawing it (an SVG, a PNG) is the drawer's."""
    found = sign(name, document)
    value = document.get("icons", {}).get(found["area"], {}).get(name.partition(".")[2])
    outline = _outline(value)
    if outline:
        return {"schema": PATH, "size": outline[0], "fill": f"#{outline[1]}", "d": outline[2]}
    dots = _dots(value)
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


def kind_of(emoji, document):
    """The broad meaning of an emoji: {"name": ``kind.list``, "emoji", "word", "cues"}, or None when ``kinds`` has none for it."""
    if not isinstance(emoji, str) or not emoji.strip():
        raise ValueError("an emoji to look up is nonempty text")
    for name, value in document.get("kinds", {}).items():
        mark, word = _split(value)
        if _mark(mark) == _mark(emoji.strip()):
            return {"name": f"kind.{name}", "emoji": mark, "word": word, "cues": _words(value.partition(" ")[2])}
    return None


def judge(shown, document, area=None, said=""):
    """What a shown text is to the table: {"verdict", "names", "kind", "cue"}. Nothing is excepted; each verdict is a relation.

    ``same``: it is a sign (``names``: the sign, or the signs of several areas). ``kin``: its emoji has a broad meaning and
    one of that kind's words is in the text or in ``said`` (what the control is called): ``kind`` and ``cue`` say which.
    ``other``: the emoji is a sign's or a kind's and the words are neither: another meaning under one emoji. ``none``: no
    sign (of ``area`` when given) or kind has its emoji, or it shows none.
    """
    if not isinstance(shown, str) or not shown.strip() or not isinstance(said, str):
        raise ValueError("a text to judge is nonempty, and what it is called is text")
    text = shown.strip()
    emoji = text.split(" ", 1)[0]
    if any(mark.isalnum() for mark in emoji) or not any(unicodedata.category(mark) in ("So", "Sm", "Po") for mark in emoji):
        return {"verdict": "none", "names": [], "kind": None, "cue": None}
    whole = read(text, document, area)
    names = [name for name in whole if not said.strip() or name in read(said, document, area)] if text != emoji or said.strip() else whole
    if text == emoji and said.strip():
        names = [name for name in read(emoji, document, area) if name in read(said, document, area)]
    broad = kind_of(emoji, document)
    if names:
        return {"verdict": "same", "names": names, "kind": broad["name"] if broad else None, "cue": None}
    if broad:
        heard = _fold(text.partition(" ")[2] + " " + said)
        cue = next((word for word in broad["cues"] if _fold(word) in heard), None)
        if cue is not None:
            return {"verdict": "kin", "names": [], "kind": broad["name"], "cue": cue}
    known = read(emoji, document, area) or broad           # in one area, another area's emoji is nobody's
    return {"verdict": "other" if known else "none", "names": read(emoji, document, area), "kind": broad["name"] if broad else None, "cue": None}


def edges(document):
    """The table's relations as a graph: ``{"kind": "narrower", "source": kind, "target": sign}`` for every sign whose emoji
    has a broad meaning, in table order. The shape is OnTautoLogy's (``check``, ``reach``, ``why``); walking it is the walker's."""
    found = []
    for entry in _all(document):
        broad = kind_of(entry["emoji"], document)
        if broad:
            found.append({"kind": "narrower", "source": broad["name"], "target": entry["name"]})
    return found


def tables(document):
    """The vocabulary as plain rows, with the document's ``graph``: what ONTO's ``table_graph`` reads as a knowledge graph.

    ``signs``: name, area, emoji, word, en, ``also`` (its other words) and the ``kind`` its emoji has. ``kinds``: name, emoji, word
    and ``cues``. The line ``name: emoji words`` stays the one place a sign is written; these rows are only its reading."""
    signs, kinds = [], []
    for entry in _all(document):
        broad, short = kind_of(entry["emoji"], document), entry["name"].partition(".")[2]
        also = _words(document["signs"][entry["area"]][short].partition(" ")[2])[1:] + _words(document["en"][entry["area"]][short])[1:]
        signs.append({**{key: entry[key] for key in ("name", "area", "emoji", "word", "en")}, "also": also, "kind": broad["name"] if broad else ""})
    for value in document.get("kinds", {}).values():
        kinds.append(kind_of(_split(value)[0], document))
    return {"signs": signs, "kinds": kinds, "graph": document.get("graph")}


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
