#!/usr/bin/env python3
"""🎧 聴き比べ用の短い試験音を、ピンした計算モジュールで作る（8 kHz・16 bit・モノラル）。

正弦波・メジャーコード・シード固定のノイズ・前後を無音で挟んだトーンの 4 種を、それぞれ
無加工と lowpass（800 Hz）/ highpass（2000 Hz）/ bandpass（440 Hz）で書き出す（RBJ の biquad）。
WAV と clips.json は --output（省略時は media/listen/）へ。WAV は git に入れない。

スペクトルは n_fft=256 の 1 枚（129 ビン）。x は Hz（k * rate / n_fft、0 からナイキストまで）。
y は窓付き DFT 振幅 |X[k]| の 20*log10（単位 dB）。-120 dB 未満（無音のビンを含む）は null。
NaN や inf は出さない（json.dumps(..., allow_nan=False) で書き出す）。

計算は vendor/sakanalytics.py に任せ、NumPy は使わない。_src/audio の作曲スタジオとは別物。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("portfolio_sakanalytics", _ROOT / "vendor" / "sakanalytics.py")
sak = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sak)

RATE = 8000
SAMPWIDTH = 2
SINE_HZ = 440.0
# 12-TET の A メジャー（A4・C♯5・E5）。根音を一番大きくする。
CHORD_HZ = (440.0, 440.0 * 2 ** (4 / 12), 440.0 * 2 ** (7 / 12))
CHORD_AMPS = (0.50, 0.25, 0.25)
NOISE_SEED = 20261130
NOISE_AMPLITUDE = 0.4
TONE_AMPLITUDE = 0.5
# 0.64 s = 5120 フレーム（正弦・コード・ノイズ）。パッド付きは 0.2 + 0.4 + 0.2 s = 0.8 s。
TONE_FRAMES = 5120
PAD_LEADING = 1600
PAD_TONE = 3200
PAD_TRAILING = 1600
# カットオフ（Hz）。ナイキストは 4000 Hz。lowpass / highpass の Q は 1/sqrt(2)、bandpass の Q は 1（計算側の既定）。
LOWPASS_CUTOFF = 800.0
HIGHPASS_CUTOFF = 2000.0
BANDPASS_CUTOFF = 440.0
FILTERS = (
    ("lowpass", LOWPASS_CUTOFF),
    ("highpass", HIGHPASS_CUTOFF),
    ("bandpass", BANDPASS_CUTOFF),
)
SOURCES = ("sine", "chord", "noise", "padded")
SPECTRUM_NFFT = 256  # 129 bins (DC through Nyquist)
SPECTRUM_X_UNIT = "Hz"
SPECTRUM_Y_UNIT = "dB"
SPECTRUM_Y_FLOOR = -120.0
DEFAULT_OUTPUT = Path("media/listen")
MANIFEST_NAME = "clips.json"


def _cosine(frames, freq, amplitude, rate=RATE):
    """Phase is cosine so the first frame is nonzero (a sine would start at 0 and look silent)."""
    return [amplitude * math.cos(2.0 * math.pi * freq * index / rate) for index in range(frames)]


def sine_samples(frames=TONE_FRAMES, freq=SINE_HZ, amplitude=TONE_AMPLITUDE):
    """One mono channel of a cosine tone. Returns channel × frame."""
    return [_cosine(frames, freq, amplitude)]


def chord_samples(frames=TONE_FRAMES):
    """A major triad; the root is the strongest partial. Returns channel × frame."""
    partials = [_cosine(frames, freq, amp) for freq, amp in zip(CHORD_HZ, CHORD_AMPS)]
    return [[sum(partial[index] for partial in partials) for index in range(frames)]]


def noise_samples(frames=TONE_FRAMES, seed=NOISE_SEED, amplitude=NOISE_AMPLITUDE):
    """Deterministic uniform noise in [-amplitude, amplitude]. Returns channel × frame."""
    rng = random.Random(seed)
    return [[rng.uniform(-amplitude, amplitude) for _ in range(frames)]]


def padded_samples():
    """Silence, a 440 Hz cosine, silence. Returns channel × frame."""
    tone = _cosine(PAD_TONE, SINE_HZ, TONE_AMPLITUDE)
    return [[0.0] * PAD_LEADING + tone + [0.0] * PAD_TRAILING]


def source_samples(name):
    if name == "sine":
        return sine_samples()
    if name == "chord":
        return chord_samples()
    if name == "noise":
        return noise_samples()
    if name == "padded":
        return padded_samples()
    raise ValueError("unknown source: " + name)


def _fit_pcm(samples):
    """Keep values inside [-1, 1] so write_wav accepts them. Louder peaks are normalized to 1."""
    peak = sak.peak_amplitude(samples)
    if peak > 1.0:
        return sak.normalize(samples, peak=1.0)
    return [channel[:] for channel in samples]


def _sounding_spans(nframes, silence):
    """Half-open frame ranges that are not in detect_silence's intervals."""
    spans = []
    cursor = 0
    for interval in silence:
        start, end = interval["start"], interval["end"]
        if start > cursor:
            spans.append({"start": cursor, "end": start})
        cursor = max(cursor, end)
    if cursor < nframes:
        spans.append({"start": cursor, "end": nframes})
    return spans


def _hann_periodic(length):
    return [0.5 - 0.5 * math.cos(2.0 * math.pi * index / length) for index in range(length)]


def spectrum_frequencies(rate=RATE, n_fft=SPECTRUM_NFFT):
    """Bin centre frequencies in Hz, DC through Nyquist inclusive (k * rate / n_fft)."""
    return [index * rate / n_fft for index in range(n_fft // 2 + 1)]


def _db_or_null(magnitude, floor=SPECTRUM_Y_FLOOR):
    if magnitude <= 0.0:
        return None
    value = 20.0 * math.log10(magnitude)
    if not math.isfinite(value) or value < floor:
        return None
    return value



def _spectrum_chunk(mono, *, rate, n_fft):
    """n_fft samples from the middle of the longest non-silent span (zero-padded if shorter)."""
    nframes = len(mono)
    silence = sak.detect_silence([mono], rate=rate, threshold=-40.0, min_duration=0)
    sounding = _sounding_spans(nframes, silence)
    if sounding:
        span = max(sounding, key=lambda item: item["end"] - item["start"])
        start, end = span["start"], span["end"]
    else:
        start, end = 0, nframes
    length = end - start
    if length >= n_fft:
        mid = start + (length - n_fft) // 2
        return mono[mid:mid + n_fft]
    return mono[start:end] + [0.0] * (n_fft - length)


def compact_spectrum(samples, *, rate=RATE, n_fft=SPECTRUM_NFFT):
    """One Hann-windowed n_fft spectrum of the loudest-sounding region.

    A 256-frame window is taken from the middle of the longest non-silent span
    (the whole clip if it is silent). A shorter span is zero-padded. y is
    ``20 * log10(|X[k]|)`` in dB, or ``None`` below SPECTRUM_Y_FLOOR (including
    a bin whose magnitude is 0).
    """
    mono = sak.mix_mono(samples)[0]
    chunk = _spectrum_chunk(mono, rate=rate, n_fft=n_fft)
    taper = _hann_periodic(n_fft)
    windowed = [value * weight for value, weight in zip(chunk, taper)]
    magnitudes = sak.magnitude_spectrum([windowed])[0]
    return [_db_or_null(magnitude) for magnitude in magnitudes]


def analyze(samples, *, rate=RATE):
    channels, nframes = samples, len(samples[0])
    peak = sak.peak_amplitude(channels)
    rms = sak.rms_amplitude(channels)
    return {
        "dominant_frequency_hz": sak.dominant_frequency(channels, rate=rate),
        "nframes": nframes,
        "peak_amplitude": peak,
        "peak_dbfs": sak.peak_dbfs(channels),
        "rms_amplitude": rms,
        "rms_dbfs": sak.rms_dbfs(channels),
        "silence": sak.detect_silence(channels, rate=rate),
        "spectrum_y": compact_spectrum(channels, rate=rate),
    }


def apply_filter(samples, name, cutoff, *, rate=RATE):
    if name == "lowpass":
        return sak.lowpass(samples, rate=rate, cutoff=cutoff)
    if name == "highpass":
        return sak.highpass(samples, rate=rate, cutoff=cutoff)
    if name == "bandpass":
        return sak.bandpass(samples, rate=rate, cutoff=cutoff)
    raise ValueError("unknown filter: " + name)


def _clip_id(source, filt):
    return source if filt == "none" else source + "-" + filt


def build_document(clips):
    """WAV-side metrics plus a shared spectrum x axis in Hz."""
    return {
        "channels": 1,
        "cutoffs_hz": {
            "bandpass": BANDPASS_CUTOFF,
            "highpass": HIGHPASS_CUTOFF,
            "lowpass": LOWPASS_CUTOFF,
        },
        "rate": RATE,
        "sampwidth": SAMPWIDTH,
        "spectrum": {
            "n_fft": SPECTRUM_NFFT,
            "x": spectrum_frequencies(),
            "x_unit": SPECTRUM_X_UNIT,
            "y_floor": SPECTRUM_Y_FLOOR,
            "y_unit": SPECTRUM_Y_UNIT,
        },
        "clips": clips,
    }


def render_json(document):
    return json.dumps(document, allow_nan=False, sort_keys=True, indent=2) + "\n"


def collect_clips():
    clips = []
    for source in SOURCES:
        raw = source_samples(source)
        variants = [("none", raw, None)]
        for name, cutoff in FILTERS:
            variants.append((name, _fit_pcm(apply_filter(raw, name, cutoff)), cutoff))
        for filt, frames, cutoff in variants:
            clip_id = _clip_id(source, filt)
            entry = {
                "filter": filt,
                "filter_cutoff_hz": cutoff,
                "id": clip_id,
                "source": source,
                "wav": clip_id + ".wav",
            }
            entry.update(analyze(frames))
            entry["_samples"] = frames
            clips.append(entry)
    return clips


def write_clips(output=DEFAULT_OUTPUT):
    """Write 16 WAV files and clips.json under ``output``. Return the JSON path."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    clips = collect_clips()
    public = []
    for entry in clips:
        samples = entry.pop("_samples")
        sak.write_wav(output / entry["wav"], samples, rate=RATE, sampwidth=SAMPWIDTH)
        public.append(entry)
    path = output / MANIFEST_NAME
    path.write_text(render_json(build_document(public)), encoding="utf-8")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="directory for the WAV files and clips.json (created if needed)",
    )
    args = parser.parse_args(argv)
    path = write_clips(args.output)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
