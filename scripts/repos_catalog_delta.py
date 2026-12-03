"""Optional exact delta of the public repos API for consumers holding its previous Git revision.

TalkCompress owns the packet codec. Portfolio owns the catalog revision envelope
and publication decision. No network access or token estimates.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys
import zlib

CODEC_COMMIT = "32bd9cf4a80c2eb48e80c24ff8c8e5945ccd93cb"
CODEC_BLOBS = {
    "talkcompress.py": "d0d025997f0ac6c4d22e1059d3cf8348edd28e07",
    "RulePeerCodec/snapshot_delta.py": "6433d66659e249bfcd93d3713d90e6bd7d72c1a4",
}
CATALOG_PATH = "api/repos.json"
SCHEMA = "repos-catalog-delta/1"
_SHA = re.compile(r"[0-9a-f]{40}")
_REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def load_codec(root):
    """Validate the pinned two-file checkout and use only the public API."""
    root = root.resolve()
    for name, expected in CODEC_BLOBS.items():
        raw = (root / name).read_bytes()
        if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != expected:
            raise ValueError("TalkCompress source does not match the reviewed pin: " + name)
    # Ordinary module imports, not aliases or a direct internal-codec loader.
    # Refuse a previously loaded provider from a different checkout.
    modules = {"talkcompress": root / "talkcompress.py",
               "RulePeerCodec.snapshot_delta": root / "RulePeerCodec/snapshot_delta.py"}

    def check_origin(name, path):
        module = sys.modules.get(name)
        if module is not None:
            origin = getattr(module, "__file__", None)
            if origin is None or Path(origin).resolve() != path:
                raise ValueError("unexpected TalkCompress module origin: " + name)

    for name, path in modules.items():
        check_origin(name, path)
    sys.path.insert(0, str(root))
    try:
        provider = importlib.import_module("talkcompress")
        for name, path in modules.items():
            check_origin(name, path)
        return provider
    finally:
        sys.path.remove(str(root))


def _identity(repository, base_sha, target_sha):
    if (not _REPO.fullmatch(repository) or not _SHA.fullmatch(base_sha)
            or not _SHA.fullmatch(target_sha) or base_sha == target_sha):
        raise ValueError("repository and two distinct full commit SHAs required")
    return {"schema": SCHEMA, "repository": repository, "path": CATALOG_PATH,
            "base_commit": base_sha, "target_commit": target_sha,
            "codec_commit": CODEC_COMMIT}


def _wire(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate envelope key")
        result[key] = value
    return result


def restore_delta(before, envelope, *, repository, base_sha, target_sha, codec):
    """Verify caller-selected revisions, then delegate exact restoration."""
    identity = _identity(repository, base_sha, target_sha)
    if len(envelope) > codec.MAX_PACKET_BYTES + 4096:
        raise ValueError("catalog envelope exceeds limit")
    document = json.loads(envelope.decode("utf-8"), object_pairs_hook=_unique)
    if (type(document) is not dict or set(document) != set(identity) | {"packet"}
            or any(document[key] != value for key, value in identity.items())
            or type(document["packet"]) is not dict
            or document["packet"].get("kind") != "delta"):
        raise ValueError("catalog envelope identity mismatch")
    return codec.apply_update(before.decode("utf-8"),
                              _wire(document["packet"]).decode("utf-8")).encode("utf-8")


def prepare_delta(before, after, *, repository, base_sha, target_sha, codec):
    """Publish only if the complete envelope wins against raw AND zlib.

    zlib is a local comparison, not the actual GitHub artifact ZIP size.
    The full catalog remains authoritative; this requires the exact cached base.
    """
    identity = _identity(repository, base_sha, target_sha)
    report = {"status": "unchanged", "original_utf8_bytes": len(after),
              "envelope_utf8_bytes": None, "original_zlib_bytes": None,
              "envelope_zlib_bytes": None}
    if before == after:
        return report, None
    if max(len(before), len(after)) > codec.MAX_SNAPSHOT_BYTES:
        report["status"] = "over_limit"
        return report, None
    packet = json.loads(codec.make_update(before.decode("utf-8"), after.decode("utf-8")))
    envelope = _wire({**identity, "packet": packet})
    report.update(original_zlib_bytes=len(zlib.compress(after)),
                  envelope_utf8_bytes=len(envelope),
                  envelope_zlib_bytes=len(zlib.compress(envelope)))
    if (packet["kind"] != "delta" or len(envelope) >= len(after)
            or report["envelope_zlib_bytes"] >= report["original_zlib_bytes"]):
        report["status"] = "no_saving"
        return report, None
    if restore_delta(before, envelope, repository=repository, base_sha=base_sha,
                     target_sha=target_sha, codec=codec) != after:
        raise ValueError("catalog delta failed exact restoration")
    report["status"] = "verified_delta"
    return report, envelope


def _read(path, limit):
    with path.open("rb") as stream:
        return stream.read(limit + 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("encode", "decode"))
    parser.add_argument("--talkcompress-root", required=True, type=Path)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--target-sha", required=True)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.output.exists():
            raise FileExistsError("output already exists")
        codec = load_codec(args.talkcompress_root)
        before = _read(args.before, codec.MAX_SNAPSHOT_BYTES)
        identity = dict(repository=args.repository, base_sha=args.base_sha,
                        target_sha=args.target_sha, codec=codec)
        if args.mode == "encode":
            after = _read(args.input, codec.MAX_SNAPSHOT_BYTES)
            if max(len(before), len(after)) > codec.MAX_SNAPSHOT_BYTES:
                report, result = {"status": "over_limit",
                                  "original_utf8_bytes": args.input.stat().st_size}, None
            else:
                report, result = prepare_delta(before, after, **identity)
        else:
            result = restore_delta(before, _read(args.input, codec.MAX_PACKET_BYTES + 4096),
                                   **identity)
            report = {"status": "restored", "utf8_bytes": len(result)}
        if result is not None:
            with args.output.open("xb") as stream:
                stream.write(result)
        print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        parser.exit(2, f"catalog delta: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
