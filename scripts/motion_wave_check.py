"""Inspect local media tracks and verify expected sound windows using SSIS."""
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


# Constrain demuxers as well as protocols: a local playlist/concat script is
# not an ordinary media source. Select tracks from the actual container, not
# a filename extension; an attached cover image is not a video track.
_MEDIA_INPUT = ["-protocol_whitelist", "file", "-format_whitelist",
                "mov,matroska,webm,wav,mp3,flac,ogg,aac"]


def inspect_tracks(recording):
    """Return selected stream indices and the observed video packet span.

    Presence is container/packet evidence, not a decoded frame comparison.
    The existing window contract is bounded to the first 60 seconds.
    """
    recording = Path(recording)
    if not recording.is_file():
        raise ValueError("Provide a local media file")
    probe = subprocess.run(
        ["ffprobe", "-v", "error", *_MEDIA_INPUT, "-read_intervals", "%+61",
         "-show_entries", "stream=index,codec_type:stream_disposition=attached_pic:packet=stream_index,pts_time",
         "-of", "json", str(recording.resolve())],
        check=True, timeout=20, capture_output=True, text=True,
    )
    if probe.stderr.strip():
        raise ValueError(f"Media probe reported an error: {probe.stderr.strip()}")
    data = json.loads(probe.stdout)
    tracks = {"audio": None, "video": None}
    for stream in data.get("streams", []):
        kind = stream.get("codec_type")
        if kind not in tracks or tracks[kind] is not None:
            continue
        if kind == "video" and stream.get("disposition", {}).get("attached_pic"):
            continue
        tracks[kind] = stream["index"]
    if all(index is None for index in tracks.values()):
        raise ValueError("No audio or video stream")
    bounds = {index: None for index in tracks.values() if index is not None}
    for packet in data.get("packets", []):
        index = packet.get("stream_index")
        pts = packet.get("pts_time")
        if index in bounds and pts not in (None, "N/A"):
            time = float(pts)
            if math.isfinite(time):
                prior = bounds[index]
                bounds[index] = (time, time) if prior is None else (min(time, prior[0]), max(time, prior[1]))
    if any(observed is None for observed in bounds.values()):
        raise ValueError("Missing media packet timestamps in the observed interval")
    video = bounds.get(tracks["video"])
    return tracks, video[1] - video[0] if video is not None else None


def check(recording, windows, *, media=None):
    """Decode actual audio, then ask SSIS to judge pitch or silence."""
    tracks, video_span = inspect_tracks(recording) if media is None else media
    if tracks["audio"] is None:
        raise ValueError("Requested sound windows require an audio stream")
    end = max(w[1] for w in windows)
    # MediaRecorder WebM may omit quiet audio packets and container duration.
    # Retain video-bounded padding only for audiovisual recordings. An audio-
    # only file must actually decode enough samples, never pad its missing end.
    if video_span is not None and video_span < end:
        raise ValueError("Requested window extends beyond the recorded video")
    from ssislib.audio_probe import verify_audio_probe
    from ssislib.signal import read_wav

    audio_filter = "aresample=async=1:first_pts=0" + (",apad" if video_span is not None else "")
    with tempfile.TemporaryDirectory(prefix="motion-wave-") as temp:
        wav = Path(temp) / "audio.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", *_MEDIA_INPUT,
                        "-i", str(Path(recording).resolve()), "-map", f"0:{tracks['audio']}", "-vn", "-ac", "1",
                        "-ar", "16000", "-c:a", "pcm_s16le", "-af", audio_filter, "-t", str(end),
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
    parser.add_argument("--window", nargs=3, action="append", default=[],
                        metavar=("START", "STOP", "HZ_OR_silence"),
                        help="start and stop in seconds, then the expected pitch in Hz or silence")
    parser.add_argument("--expect-tracks", choices=("audio", "video", "audio-video"),
                        help="assert track presence without inventing a missing track")
    args = parser.parse_args(argv)
    try:
        if not args.window and args.expect_tracks is None:
            raise ValueError("Specify --window or --expect-tracks")
        windows = [(float(a), float(b), None if c == "silence" else float(c))
                   for a, b, c in args.window]
        if len(windows) > 16 or any(not (0 <= a < b <= 60 and b - a >= 0.05)
                                    or (c is not None and not (math.isfinite(c) and 0 < c < 8000))
                                    for a, b, c in windows):
            raise ValueError("Use up to 16 windows of at least 50 ms within 0–60 s, below 8000 Hz")
        media = inspect_tracks(args.recording)
        tracks, _ = media
        if windows and tracks["audio"] is None:
            raise ValueError("Requested sound windows require an audio stream")
        if args.expect_tracks is None:
            result = check(args.recording, windows, media=media)
            ok = all(row["ok"] for row in result)
        else:
            actual = "-".join(kind for kind, index in tracks.items() if index is not None)
            rows = check(args.recording, windows, media=media) if windows else []
            ok = actual == args.expect_tracks and all(row["ok"] for row in rows)
            result = {"ok": ok, "tracks": tracks, "expected_tracks": args.expect_tracks,
                      "observed_tracks": actual, "windows": rows}
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else exc.stderr
        parser.exit(2, f"motion-wave-check: media probe failed: {(detail or '').strip()}\n")
    except (OSError, ImportError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(2, f"motion-wave-check: {exc}\n")
    print(json.dumps(result, allow_nan=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
