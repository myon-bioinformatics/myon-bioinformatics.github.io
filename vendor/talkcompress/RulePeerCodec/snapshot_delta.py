"""Exact UTF-8 snapshot updates, with verified base and target hashes.

This is a transport codec, not RDF reasoning, JSON Patch, or an RDF graph diff.
Copy unchanged slices of the previous text and replace only changed spans.
Offsets are Unicode codepoints. A full packet needs no previous snapshot.
"""
from __future__ import annotations

import argparse
from difflib import SequenceMatcher
from pathlib import Path
import hashlib
import json

MAX_SNAPSHOT_BYTES = 256 * 1024
MAX_EDITS = 256
MAX_LINES = 4096
MAX_REPLAY_PACKETS = 128
MAX_PACKET_BYTES = 6 * MAX_SNAPSHOT_BYTES + 65536


def packet_json(value):
    """Canonical compact JSON envelope text for exact transport codecs."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def snapshot_bytes(text):
    if type(text) is not str:
        raise TypeError("snapshot must be text")
    raw = text.encode("utf-8")
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("snapshot exceeds byte limit")
    return raw


def _digest(text):
    return hashlib.sha256(snapshot_bytes(text)).hexdigest()


def _edit(base, target, offset=0):
    """Trim the unchanged prefix and suffix of one replacement."""
    if base == target:
        return []
    start = 0
    common = min(len(base), len(target))
    while start < common and base[start] == target[start]:
        start += 1
    tail = 0
    while tail < common - start and base[-tail - 1] == target[-tail - 1]:
        tail += 1
    return [[offset + start, offset + len(base) - tail,
             target[start:len(target) - tail]]]


def _line_edits(base, target):
    before, after = base.splitlines(keepends=True), target.splitlines(keepends=True)
    if max(len(before), len(after)) > MAX_LINES:
        return None
    offsets = [0]
    for line in before:
        offsets.append(offsets[-1] + len(line))
    edits = []
    for tag, i, j, k, l in SequenceMatcher(None, before, after).get_opcodes():
        if tag != "equal":
            edits.extend(_edit("".join(before[i:j]), "".join(after[k:l]), offsets[i]))
            if len(edits) > MAX_EDITS:
                return None
    return edits


def update_candidates(base, target):
    """Full, one-splice, and (bounded) line-diff packets, in stable order."""
    target_sha = _digest(target)
    yield "full", packet_json({"v": 1, "kind": "full", "sha256": target_sha, "text": target})
    if base is None:
        return
    base_sha = _digest(base)
    seen = set()
    for name, edits in (("splice", _edit(base, target)),
                        ("lines", _line_edits(base, target))):
        if edits is None:
            continue
        wire = packet_json({"v": 1, "kind": "delta", "base_sha256": base_sha,
                      "sha256": target_sha, "edits": edits})
        if wire not in seen:
            seen.add(wire)
            yield name, wire


def _cost(count, text):
    value = count(text)
    if type(value) is not int or value < 0:
        raise ValueError("count must return a nonnegative integer")
    return value


def make_update(base, target, *, count=lambda text: len(text.encode("utf-8"))):
    """Return the cheapest exact packet; an equal cost favors a full snapshot."""
    # The candidates are already in preference order; min keeps the first tie.
    _, wire = min(update_candidates(base, target), key=lambda pair: _cost(count, pair[1]))
    if apply_update(base, wire) != target:
        raise ValueError("snapshot roundtrip mismatch")
    return wire


def unique_packet_keys(pairs):
    """Reject duplicate envelope fields; original payload JSON is opaque text."""
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate packet key")
        value[key] = item
    return value


def apply_update(base, wire):
    """Validate the entire packet and restore without mutating caller state."""
    if type(wire) is not str or len(wire.encode("utf-8")) > MAX_PACKET_BYTES:
        raise ValueError("snapshot packet exceeds wire limit or is not text")
    try:
        packet = json.loads(wire, object_pairs_hook=unique_packet_keys)
    except RecursionError as exc:
        raise ValueError("snapshot packet nesting exceeds limit") from exc
    if type(packet) is not dict or type(packet.get("v")) is not int or packet["v"] != 1:
        raise ValueError("unknown snapshot packet version")
    kind = packet.get("kind")
    if kind == "full" and set(packet) == {"v", "kind", "sha256", "text"}:
        restored = packet["text"]
    elif kind == "delta" and set(packet) == {"v", "kind", "base_sha256", "sha256", "edits"}:
        if base is None or _digest(base) != packet["base_sha256"]:
            raise ValueError("snapshot base hash mismatch; request full snapshot")
        edits = packet["edits"]
        if type(edits) is not list or len(edits) > MAX_EDITS:
            raise ValueError("invalid snapshot edits")
        parts = []
        size = 0
        cursor = 0

        def append(text):
            nonlocal size
            size += len(text.encode("utf-8"))
            if size > MAX_SNAPSHOT_BYTES:
                raise ValueError("restored snapshot exceeds byte limit")
            parts.append(text)

        previous_start = -1
        for edit in edits:
            if type(edit) is not list or len(edit) != 3:
                raise ValueError("invalid snapshot edit")
            start, end, replacement = edit
            if (type(start) is not int or type(end) is not int or type(replacement) is not str
                    or not cursor <= start <= end <= len(base) or start <= previous_start
                    or base[start:end] == replacement):
                raise ValueError("invalid or overlapping snapshot edit")
            append(base[cursor:start])
            append(replacement)
            previous_start, cursor = start, end
        append(base[cursor:])
        restored = "".join(parts)
    else:
        raise ValueError("unknown snapshot packet fields or kind")
    if _digest(restored) != packet["sha256"]:
        raise ValueError("snapshot target hash mismatch")
    return restored



def replay_updates(packets, expected_sha256, *, base=None):
    """Restore a bounded ordered history against caller-trusted target digests.

    Reuse apply_update for every packet, even before a later full checkpoint.
    Expected digests are independent of the packet stream. The caller owns
    run identity, ordering manifest, checkpoint selection and persistence.
    Return only the verified last snapshot; never return a partial result.
    """
    if (not isinstance(expected_sha256, (tuple, list))
            or not 1 <= len(expected_sha256) <= MAX_REPLAY_PACKETS):
        raise ValueError("expected 1..128 history digests")
    expected = tuple(expected_sha256)
    if any(type(value) is not str or len(value) != 64
           or any(c not in "0123456789abcdef" for c in value)
           for value in expected):
        raise ValueError("invalid expected history digest")
    if isinstance(packets, (str, bytes)):
        raise TypeError("history packets must be an iterable of packet texts")
    stream = iter(packets)
    restored = base
    for index, digest in enumerate(expected):
        try:
            wire = next(stream)
        except StopIteration as exc:
            raise ValueError(f"missing history packet at index {index}") from exc
        restored = apply_update(restored, wire)
        if _digest(restored) != digest:
            raise ValueError(f"history target hash mismatch at index {index}")
    sentinel = object()
    if next(stream, sentinel) is not sentinel:
        raise ValueError("unexpected extra history packet")
    return restored


def _utf8_bytes(text):
    return len(text.encode("utf-8"))


def read_utf8(path, limit):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("input exceeds byte limit")
    return raw.decode("utf-8")


def run_cli(args, parser):
    """Read and write verified packets using the same codec as the Python API."""
    try:
        base = read_utf8(args.base, MAX_SNAPSHOT_BYTES) if args.base else None
        tokenizer_source = packet_tokens = selection_unit = None
        if args.mode == "encode":
            incoming = read_utf8(args.input, MAX_SNAPSHOT_BYTES)
            counter = _utf8_bytes
            if args.tokenizer != "none":
                # Byte-only mode is independent of optional real tokenizers.
                try:
                    from talklib import tokenizer
                except ImportError as exc:
                    raise ValueError("exact token mode requires the full TalkCompress checkout") from exc
                counter, unavailable = tokenizer.load_counter(args.tokenizer, exact_wire=True)
                if counter is None:
                    raise ValueError("requested tokenizer unavailable: " + str(unavailable))
            wire = make_update(base, incoming, count=counter)
            restored = apply_update(base, wire)
            output = wire
            selection_unit = "utf8_bytes" if args.tokenizer == "none" else "tokens"
            if selection_unit == "tokens":
                tokenizer_source = tokenizer.tokenizer_provenance(args.tokenizer)
                packet_tokens = counter(wire)
        else:
            if args.tokenizer != "none":
                raise ValueError("decoder does not use a tokenizer")
            wire = read_utf8(args.input, MAX_PACKET_BYTES)
            restored = apply_update(base, wire)
            output = restored
        packet = json.loads(wire)
        # Validate all data before opening an exclusive output. No text-mode
        # newline conversion, no overwrite of the base, packet or target.
        with args.output.open("xb") as stream:
            stream.write(output.encode("utf-8"))
        print(json.dumps({
            "schema": "talkcompress-snapshot-result/1", "mode": args.mode,
            "kind": packet["kind"], "base_sha256": packet.get("base_sha256"),
            "sha256": packet["sha256"], "packet_utf8_bytes": len(wire.encode("utf-8")),
            "restored_utf8_bytes": len(restored.encode("utf-8")),
            "selection_unit": selection_unit,
            "tokenizer": args.tokenizer if tokenizer_source is not None else None,
            "tokenizer_source": tokenizer_source, "packet_tokenizer_tokens": packet_tokens,
            "roundtrip_verified": True,
        }, sort_keys=True))
    except (OSError, ValueError, TypeError, UnicodeError) as exc:
        parser.exit(2, f"{parser.prog}: error: {exc}\n")
    return 0


def add_cli_arguments(parser, *, tokenizers=None):
    """One parser definition shared by the repository entry and research CLI."""
    parser.add_argument("--mode", choices=("encode", "decode"), required=True)
    parser.add_argument("--base", type=Path, help="previous snapshot; omit for a full packet")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tokenizer", choices=tokenizers, default="none",
                        help="encode only: select by exact tokens rather than UTF-8 bytes")
    return parser


def main(argv=None):
    parser = add_cli_arguments(argparse.ArgumentParser(description=__doc__))
    return run_cli(parser.parse_args(argv), parser)


if __name__ == "__main__":
    raise SystemExit(main())
