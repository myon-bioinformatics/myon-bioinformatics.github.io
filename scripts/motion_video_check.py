"""Inspect Motion video windows using SSIS temporal waves and BTK image differences."""
import argparse
from bisect import bisect_right
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zlib

from btklib.image_backend import load_backend
from btklib.image_diff import compare
from ssislib.signal import integer_haar, inverse_integer_haar
from ssislib.waveform_compare import waveform_anomalies

SIDE = 16
STRIDE = SIDE * SIDE * 3
FORMAT = "motion-rgb24-area16-pts-us-haar/1"


def decode(path):
    """Keep presentation order and variable frame spacing, without a synthetic rate."""
    demux = {".webm": "matroska", ".mp4": "mov"}[path.suffix]
    args = ["-v", "error", "-protocol_whitelist", "file", "-f", demux, "-i", str(path.resolve())]
    probe = subprocess.check_output(
        ["ffprobe", *args, "-select_streams", "v:0", "-show_entries",
         "frame=best_effort_timestamp_time", "-of", "json"], timeout=30)
    pts = [int(Decimal(row["best_effort_timestamp_time"]) * 1000000)
           for row in json.loads(probe)["frames"]]
    if not 2 <= len(pts) <= 3600 or pts[-1] - pts[0] > 60000000:
        raise ValueError("Expected 2..3600 frames in at most 60 seconds")
    if any(b <= a for a, b in zip(pts, pts[1:])):
        raise ValueError("Video timestamps must increase")
    raw = subprocess.check_output(
        ["ffmpeg", *args, "-map", "0:v:0", "-vf", f"scale={SIDE}:{SIDE}:flags=area",
         "-fps_mode", "passthrough", "-frames:v", str(len(pts)+1),
         "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], timeout=30)
    if len(raw) != STRIDE * len(pts):
        raise ValueError("Timestamp/frame count mismatch")
    return pts, raw


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def restore(record, key):
    if record["key"] != key:
        raise ValueError("Wrong cache key")
    pts, waves = record["pts"], record["waves"]
    if (not 2 <= len(pts) <= 3600 or any(type(t) is not int for t in pts)
            or any(b <= a for a, b in zip(pts, pts[1:]))
            or len(waves) != STRIDE or any(len(w) != len(pts) for w in waves)):
        raise ValueError("Invalid video wave dimensions")
    raw = bytearray(STRIDE * len(pts))
    for i, wave in enumerate(waves):
        raw[i::STRIDE] = bytes(inverse_integer_haar(wave))
    if checksum(pts, raw) != record["checksum"]:
        raise ValueError("Wave cache failed reconstruction")
    return pts, bytes(raw)


def checksum(pts, raw):
    h = hashlib.sha256(json.dumps(pts).encode())
    h.update(raw)
    return h.hexdigest()


def snapshot(path, directory):
    key = [FORMAT, path.suffix, digest(path)]
    directory.mkdir(parents=True, exist_ok=True)
    file = directory / f"{key[-1]}{path.suffix}.area16-v1.json.gz"
    if file.is_file():
        try:
            with gzip.open(file, "rb") as f:
                record = json.loads(f.read(16 << 20))
            return (*restore(record, key), True)
        except (OSError, zlib.error, EOFError, ValueError, TypeError, KeyError, OverflowError):
            pass
    pts, raw = decode(path)
    if digest(path) != key[-1]:
        raise ValueError("Video changed during decoding")
    record = dict(key=key, pts=pts, checksum=checksum(pts, raw),
                  waves=[integer_haar(list(raw[i::STRIDE])) for i in range(STRIDE)])
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
        tmp.write(gzip.compress(json.dumps(record, separators=(",", ":")).encode(), mtime=0))
    Path(tmp.name).replace(file)
    return pts, raw, False


def inspect(pts, raw, start, stop, rgb, tolerance, box):
    # Include a frame already visible when the half-open window begins.
    if not pts[0] <= start < stop <= pts[-1]:
        raise ValueError("Window outside observed video PTS")
    x, y, w, h = box
    if min(x, y) < 0 or min(w, h) < 1 or x+w > SIDE or y+h > SIDE:
        raise ValueError("Invalid inspection region")
    if len(rgb) != 6 or len(bytes.fromhex(rgb)) != 3:
        raise ValueError("Expected six hex digits")
    image = load_backend().Image
    expected = image.new("RGBA", (w, h), (*bytes.fromhex(rgb), 255))
    stamps, deltas = [], []
    for i in range(bisect_right(pts, start)-1, len(pts)):
        if pts[i] >= stop:
            break
        pixels = raw[i*STRIDE:(i+1)*STRIDE]
        frame = image.frombytes("RGB", (SIDE, SIDE), pixels).convert("RGBA")
        result = compare(frame.crop((x, y, x+w, y+h)), expected, tolerance=tolerance)
        stamps.append(pts[i])
        deltas.append(result["max_delta"])
    anomalies = waveform_anomalies(deltas, tolerance=tolerance)
    return dict(start_us=start, stop_us=stop, rgb=rgb, samples=len(stamps),
                max_delta=max(deltas), ok=not anomalies["anomaly_detected"],
                failed_pts_us=[stamps[i] for i in anomalies["excursion_indices"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--window", nargs=3, action="append", required=True,
                        metavar=("START_US", "STOP_US", "RRGGBB"))
    parser.add_argument("--box", nargs=4, type=int, default=(7, 7, 2, 2))
    parser.add_argument("--tolerance", type=int, default=12)
    args = parser.parse_args()
    try:
        if not 0 <= args.tolerance <= 255 or args.video.suffix not in (".mp4", ".webm"):
            raise ValueError("Expected MP4/WebM and tolerance 0..255")
        pts, raw, hit = snapshot(args.video, args.cache)
        rows = [inspect(pts, raw, int(a), int(b), rgb, args.tolerance, args.box)
                for a, b, rgb in args.window]
        print(json.dumps(dict(cache_hit=hit, frames=len(pts), box=args.box,
                              tolerance=args.tolerance, windows=rows)))
        return int(any(not row["ok"] for row in rows))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
