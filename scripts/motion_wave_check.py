"""Verify expected sound windows in a locally exported Motion video."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import subprocess
import tempfile


def _window_passed(verdict, *, frames, expected_hz):
    if expected_hz is not None:
        return verdict["ok"]
    # A low whole-window RMS can hide a brief click. SSIS already reports
    # half-open, sample-peak-based silence spans relative to this window.
    return verdict["silence_spans"] == [{"start": 0, "end": frames}]


def check(recording, windows):
    """Decode, then ask SSIS to judge pitch or silence, with no video re-encoding."""
    from ssislib.audio_probe import verify_audio_probe
    from ssislib.signal import read_wav

    end = max(w[1] for w in windows)
    demuxer = "mov" if recording.suffix == ".mp4" else "matroska"
    # MediaRecorder WebM may omit quiet audio packets and the container duration.
    # Use video timestamps to bound padding; never pass a window beyond the recording.
    packets = subprocess.run(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", demuxer, "-select_streams", "v:0",
         "-read_intervals", "%+61", "-show_entries", "packet=pts_time",
         "-of", "csv=p=0", str(recording.resolve())],
        check=True, timeout=20, capture_output=True, text=True,
    )
    timestamps = [float(row) for row in packets.stdout.splitlines() if row and row != "N/A"]
    if not timestamps or max(timestamps) - min(timestamps) < end:
        raise ValueError("Requested window extends beyond the recorded video")
    with tempfile.TemporaryDirectory(prefix="motion-wave-") as temp:
        wav = Path(temp) / "audio.wav"
        # Only inspect the known interval. Missing audio is an error, not a silent pass.
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file",
                        "-f", demuxer, "-i", str(recording.resolve()), "-map", "0:a:0", "-vn", "-ac", "1",
                        "-ar", "16000", "-c:a", "pcm_s16le", "-af", "aresample=async=1:first_pts=0,apad", "-t", str(end),
                        str(wav)], check=True, timeout=30, capture_output=True)
        observed = read_wav(wav)
    rate = observed["rate"]
    samples = observed["samples"][0]
    result = []
    for start, stop, hz in windows:
        lo, hi = round(start * rate), round(stop * rate)
        if hi > len(samples) or lo >= hi:
            raise ValueError("Requested window is not fully present in the decoded audio")
        verdict = verify_audio_probe(samples[lo:hi], rate=rate, expected_hz=hz)
        passed = _window_passed(verdict, frames=hi - lo, expected_hz=hz)
        result.append({**verdict, "ok": passed, "start_s": start, "stop_s": stop, "expected_hz": hz})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("--window", nargs=3, required=True, action="append",
                        metavar=("START", "STOP", "HZ_OR_silence"))
    args = parser.parse_args(argv)
    try:
        if args.recording.suffix not in (".webm", ".mp4") or not args.recording.is_file():
            raise ValueError("Provide a local .webm or .mp4")
        windows = [(float(a), float(b), None if c == "silence" else float(c))
                   for a, b, c in args.window]
        if len(windows) > 16 or any(not (0 <= a < b <= 60 and b - a >= 0.05)
                                    or (c is not None and not (math.isfinite(c) and 0 < c < 8000))
                                    for a, b, c in windows):
            raise ValueError("Use up to 16 windows of at least 50 ms within 0–60 s, below 8000 Hz")
        result = check(args.recording, windows)
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else exc.stderr
        parser.exit(2, f"motion-wave-check: media probe failed: {(detail or '').strip()}\n")
    except (OSError, ImportError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(2, f"motion-wave-check: {exc}\n")
    print(json.dumps(result, allow_nan=False))
    return 0 if all(row["ok"] for row in result) else 1


if __name__ == "__main__":
    raise SystemExit(main())
