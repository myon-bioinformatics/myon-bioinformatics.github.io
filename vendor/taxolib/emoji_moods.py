"""Emoji faces classified by the feelings and the scenes they suit.

``emoji-moods.toon`` is the vocabulary, written in TOON: each face lists feeling
words (悲しい) and scene words (ファンサ), a word in kanji with its kana reading
(an empty reading for a word already in kana). A word may belong to several
faces. This module validates that table and finds the faces of a word; how a
face is drawn belongs to whoever draws it, not here.

TOON is read by the caller's decoder (``toon_format.decode``): this module has
no codec of its own, so ``table`` takes one, and ``validate``, ``lookup`` and
``emoji_for`` work on the decoded document.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

__all__ = ["SCHEMA", "KINDS", "SOURCE", "table", "validate", "lookup", "emoji_for"]

SCHEMA = "taxontoy-emoji-moods/1"
KINDS = ("feelings", "scenes")
SOURCE = Path(__file__).with_name("emoji-moods.toon")
_MATCHES = ("exact", "reading", "stem", "partial")


def _fold(text):
    """One spelling per word: NFKC, no spaces, lower case, katakana as hiragana."""
    text = "".join(unicodedata.normalize("NFKC", text).lower().split())
    return "".join(chr(ord(mark) - 0x60) if "ァ" <= mark <= "ヶ" else mark for mark in text)


def _stem(text):
    """A word without its trailing hiragana (悲しい and 悲しみ share 悲), or "" when nothing else is left."""
    stem = text.rstrip("".join(map(chr, range(0x3041, 0x3097))))
    return stem if stem != text else ""


def validate(document):
    """The errors of an emoji-moods document, in reading order; an empty list means it is sound."""
    errors = []
    if not isinstance(document, dict) or set(document) - {"graph"} != {"schema", "faces"} or document.get("schema") != SCHEMA:
        return [f"the document has schema {SCHEMA!r} and faces (and graph, which says what its columns are to a knowledge graph)"]
    if not isinstance(document["faces"], list) or not document["faces"]:
        return ["faces is a list of at least one face"]
    seen = set()
    for at, face in enumerate(document["faces"]):
        where = f"faces[{at}]"
        if not isinstance(face, dict) or set(face) != {"emoji", *KINDS}:
            errors.append(f"{where} has emoji, feelings and scenes")
            continue
        emoji = face["emoji"]
        if not isinstance(emoji, str) or not emoji or emoji != emoji.strip() \
                or not any(unicodedata.category(mark) == "So" for mark in emoji):
            errors.append(f"{where}.emoji is one emoji")
        elif emoji in seen:
            errors.append(f"{where}.emoji repeats {emoji}")
        seen.add(emoji if isinstance(emoji, str) else None)
        words = set()
        for kind in KINDS:
            if not isinstance(face[kind], list):
                errors.append(f"{where}.{kind} is a list")
                continue
            for index, entry in enumerate(face[kind]):
                spot = f"{where}.{kind}[{index}]"
                if not isinstance(entry, dict) or set(entry) != {"word", "kana"} \
                        or not all(isinstance(value, str) and value == value.strip() and " " not in value for value in entry.values()) \
                        or not entry["word"]:
                    errors.append(f"{spot} has a word and its kana reading (empty for a word in kana)")
                    continue
                if not all("ぁ" <= mark <= "ゖ" or mark == "ー" for mark in entry["kana"]):
                    errors.append(f"{spot}.kana is hiragana")
                if _fold(entry["word"]) in words:
                    errors.append(f"{spot} repeats {entry['word']} on one face")
                words.add(_fold(entry["word"]))
        if not words:
            errors.append(f"{where} has at least one word")
    return errors


def table(decode):
    """The committed vocabulary, decoded by the caller's TOON decoder and validated."""
    document = decode(SOURCE.read_text(encoding="utf-8"))
    errors = validate(document)
    if errors:
        raise ValueError(f"{SOURCE.name}: " + "; ".join(errors))
    return document


def lookup(word, document):
    """The faces a feeling or scene word suits, best match first, each face once.

    A match is ``exact`` (the same word), ``reading`` (the same kana reading:
    かなしい finds 悲しい), ``stem`` (the same word but for its trailing hiragana:
    悲しみ finds 悲しい) or ``partial`` (one contains the other, two characters or
    more). Faces with an equal match keep the table's order. An emoji given as
    the word finds its own face.
    """
    if not isinstance(word, str) or not word.strip():
        raise ValueError("a word to look up is nonempty text")
    asked, found = _fold(word), {}
    for order, face in enumerate(document["faces"]):
        if word.strip() == face["emoji"]:
            found[face["emoji"]] = (0, order, {"emoji": face["emoji"], "word": face["emoji"], "kind": "emoji", "match": "exact"})
            continue
        for kind in KINDS:
            for entry in face[kind]:
                surface, kana = _fold(entry["word"]), entry["kana"]
                rank = (0 if asked == surface else
                        1 if asked == (kana or surface) or kana and _fold(word) == kana else
                        2 if _stem(asked) and _stem(asked) == _stem(surface) else
                        3 if len(asked) >= 2 and len(surface) >= 2 and (asked in surface or surface in asked
                                                                      or kana and len(kana) >= 2 and (asked in kana or kana in asked)) else None)
                if rank is not None and (face["emoji"] not in found or rank < found[face["emoji"]][0]):
                    found[face["emoji"]] = (rank, order, {"emoji": face["emoji"], "word": entry["word"],
                                                          "kind": kind[:-1], "match": _MATCHES[rank]})
    return [hit for _, _, hit in sorted(found.values(), key=lambda item: item[:2])]


def emoji_for(word, document):
    """The best face of a word; a word no face is tied to is refused."""
    hits = lookup(word, document)
    if not hits:
        raise ValueError(f"no face is tied to {word!r}")
    return hits[0]["emoji"]
