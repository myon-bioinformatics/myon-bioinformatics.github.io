"""🎧 scripts/listen_lab.py: 試験音のサイズ・再現性・指標と、スペクトルの Hz / dB を確かめる。"""
from __future__ import annotations

import ast
import importlib.util
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("portfolio_listen_lab", ROOT / "scripts" / "listen_lab.py")
lab = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(lab)

NYQUIST = lab.RATE / 2.0
PADDED_FRAMES = lab.PAD_LEADING + lab.PAD_TONE + lab.PAD_TRAILING
TONE_IDS = ("sine", "chord", "noise")
ALL_FILTERS = ("none", "lowpass", "highpass", "bandpass")


def _load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write(directory):
    return lab.write_clips(directory)


class ListenLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmpdir.name) / "once"
        cls.manifest = _write(cls.out)
        cls.doc = _load_json(cls.manifest)
        cls.clips = {clip["id"]: clip for clip in cls.doc["clips"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmpdir.cleanup()

    def test_sixteen_clips_and_wav_names(self):
        expected = []
        for source in lab.SOURCES:
            for filt in ALL_FILTERS:
                expected.append(source if filt == "none" else source + "-" + filt)
        self.assertEqual([clip["id"] for clip in self.doc["clips"]], expected)
        self.assertEqual(len(self.clips), 16)
        for clip in self.doc["clips"]:
            self.assertEqual(clip["wav"], clip["id"] + ".wav")
            self.assertTrue((self.out / clip["wav"]).is_file())

    def test_frame_counts_and_wav_sizes(self):
        header = 44
        for source in TONE_IDS:
            for filt in ALL_FILTERS:
                clip = self.clips[lab._clip_id(source, filt)]
                self.assertEqual(clip["nframes"], 5120)
                wav = lab.sak.read_wav(self.out / clip["wav"])
                self.assertEqual(wav["rate"], lab.RATE)
                self.assertEqual(wav["sampwidth"], lab.SAMPWIDTH)
                self.assertEqual(len(wav["samples"]), 1)
                self.assertEqual(len(wav["samples"][0]), 5120)
                size = (self.out / clip["wav"]).stat().st_size
                self.assertEqual(size, header + 5120 * 2)
        for filt in ALL_FILTERS:
            clip = self.clips[lab._clip_id("padded", filt)]
            self.assertEqual(clip["nframes"], 6400)
            wav = lab.sak.read_wav(self.out / clip["wav"])
            self.assertEqual(len(wav["samples"][0]), PADDED_FRAMES)
            self.assertEqual((self.out / clip["wav"]).stat().st_size, header + PADDED_FRAMES * lab.SAMPWIDTH)

    def test_document_cutoffs_and_format(self):
        self.assertEqual(self.doc["rate"], 8000)
        self.assertEqual(self.doc["sampwidth"], 2)
        self.assertEqual(self.doc["channels"], 1)
        self.assertEqual(self.doc["cutoffs_hz"], {"lowpass": 800.0, "highpass": 2000.0, "bandpass": 440.0})
        self.assertEqual(self.clips["sine-lowpass"]["filter_cutoff_hz"], 800.0)
        self.assertEqual(self.clips["sine-highpass"]["filter_cutoff_hz"], 2000.0)
        self.assertEqual(self.clips["sine-bandpass"]["filter_cutoff_hz"], 440.0)
        self.assertIsNone(self.clips["sine"]["filter_cutoff_hz"])

    def test_determinism_byte_for_byte(self):
        other = Path(self.tmpdir.name) / "repeat"
        _write(other)
        once_files = sorted(path.name for path in self.out.iterdir())
        self.assertEqual(once_files, sorted(path.name for path in other.iterdir()))
        for name in once_files:
            self.assertEqual((self.out / name).read_bytes(), (other / name).read_bytes(), name)

    def test_allow_nan_false_serialization(self):
        raw = self.manifest.read_text(encoding="utf-8")
        self.assertNotIn("NaN", raw)
        self.assertNotIn("Infinity", raw)
        self.assertNotIn("-Infinity", raw)
        payload = lab.render_json(self.doc)
        self.assertEqual(payload, raw)
        json.dumps(self.doc, allow_nan=False, sort_keys=True, indent=2)
        json.loads(payload)
        with self.assertRaises(ValueError):
            lab.render_json({"value": float("nan")})
        with self.assertRaises(ValueError):
            lab.render_json({"value": float("inf")})

    def test_json_is_sorted_and_indented(self):
        raw = self.manifest.read_text(encoding="utf-8")
        self.assertTrue(raw.startswith('{\n  "channels": 1,\n'))
        self.assertLess(raw.index('"channels"'), raw.index('"clips"'))
        self.assertLess(raw.index('"clips"'), raw.index('"cutoffs_hz"'))
        self.assertLess(raw.index('"rate"'), raw.index('"sampwidth"'))
        self.assertLess(raw.index('"sampwidth"'), raw.index('"spectrum"'))
        self.assertIn('\n    "x_unit": "Hz",\n', raw)
        self.assertIn('\n    "y_unit": "dB"\n', raw)

    def test_sine_and_chord_dominant_frequency(self):
        sine = self.clips["sine"]["dominant_frequency_hz"]
        chord = self.clips["chord"]["dominant_frequency_hz"]
        # 5120 frames are zero-padded to 8192; bin width is 8000/8192 ≈ 0.977 Hz.
        self.assertIsNotNone(sine)
        self.assertAlmostEqual(sine, 440.0, delta=2.0)
        self.assertIsNotNone(chord)
        self.assertAlmostEqual(chord, 440.0, delta=2.0)

    def test_filter_attenuation_direction(self):
        raw = self.clips["sine"]["rms_amplitude"]
        low = self.clips["sine-lowpass"]["rms_amplitude"]
        high = self.clips["sine-highpass"]["rms_amplitude"]
        band = self.clips["sine-bandpass"]["rms_amplitude"]
        self.assertGreater(raw, 0)
        # 440 Hz は 800 Hz の lowpass と 440 Hz の bandpass を通り、2000 Hz の highpass で落ちる。
        self.assertGreater(low, high * 4)
        self.assertGreater(band, high * 4)
        self.assertLess(high, raw * 0.2)
        self.assertGreater(low, raw * 0.4)
        self.assertGreater(band, raw * 0.2)

    def test_dbfs_math(self):
        samples = lab.sine_samples()
        peak = lab.sak.peak_amplitude(samples)
        rms = lab.sak.rms_amplitude(samples)
        self.assertAlmostEqual(peak, 0.5)
        self.assertEqual(self.clips["sine"]["peak_dbfs"], 20 * math.log10(self.clips["sine"]["peak_amplitude"]))
        self.assertEqual(self.clips["sine"]["rms_dbfs"], 20 * math.log10(self.clips["sine"]["rms_amplitude"]))
        self.assertAlmostEqual(self.clips["sine"]["peak_dbfs"], 20 * math.log10(peak))
        self.assertAlmostEqual(self.clips["sine"]["rms_dbfs"], 20 * math.log10(rms))
        silent = [[0.0] * 16]
        self.assertEqual(lab.sak.peak_amplitude(silent), 0.0)
        self.assertEqual(lab.sak.rms_amplitude(silent), 0.0)
        self.assertIsNone(lab.sak.peak_dbfs(silent))
        self.assertIsNone(lab.sak.rms_dbfs(silent))

    def test_padded_silence_edges(self):
        clip = self.clips["padded"]
        self.assertEqual(
            clip["silence"],
            [{"start": 0, "end": lab.PAD_LEADING}, {"start": lab.PAD_LEADING + lab.PAD_TONE, "end": PADDED_FRAMES}],
        )
        self.assertEqual(clip["nframes"], 6400)
        # The tone itself is 440 Hz, same as the plain sine.
        self.assertAlmostEqual(clip["dominant_frequency_hz"], 440.0, delta=2.0)

    def test_spectrum_units_and_x_axis(self):
        spec = self.doc["spectrum"]
        self.assertEqual(spec["x_unit"], "Hz")
        self.assertEqual(spec["y_unit"], "dB")
        self.assertEqual(spec["y_floor"], -120.0)
        self.assertEqual(spec["n_fft"], 256)
        x = spec["x"]
        self.assertEqual(len(x), 129)
        self.assertEqual(x[0], 0.0)
        self.assertEqual(x[-1], NYQUIST)
        self.assertEqual(x[-1], 4000.0)
        for index, freq in enumerate(x):
            self.assertEqual(freq, index * lab.RATE / lab.SPECTRUM_NFFT)
        self.assertEqual(x, sorted(x))
        self.assertTrue(all(x[index] < x[index + 1] for index in range(len(x) - 1)))

    def test_spectrum_y_is_finite_or_null_and_in_range(self):
        floor = self.doc["spectrum"]["y_floor"]
        for clip in self.doc["clips"]:
            y = clip["spectrum_y"]
            self.assertEqual(len(y), 129, clip["id"])
            for value in y:
                if value is None:
                    continue
                self.assertIsInstance(value, float)
                self.assertTrue(math.isfinite(value), (clip["id"], value))
                self.assertGreaterEqual(value, floor)
        # The sine's energy sits near 440 Hz (bin 14 = 437.5 Hz).
        freqs = self.doc["spectrum"]["x"]
        sine_y = self.clips["sine"]["spectrum_y"]
        peak_bin = max((index for index, value in enumerate(sine_y) if value is not None), key=lambda i: sine_y[i])
        self.assertAlmostEqual(freqs[peak_bin], 440.0, delta=8000 / 256)

    def test_stdlib_only_imports(self):
        tree = ast.parse((ROOT / "scripts" / "listen_lab.py").read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
        self.assertTrue(names <= set(sys.stdlib_module_names))
        self.assertNotIn("numpy", names)
        self.assertNotIn("audioop", names)
        self.assertNotIn("sakanalytics", names)
        sak_tree = ast.parse((ROOT / "vendor" / "sakanalytics.py").read_text(encoding="utf-8"))
        sak_names = set()
        for node in ast.walk(sak_tree):
            if isinstance(node, ast.Import):
                sak_names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                sak_names.add(node.module.split(".")[0])
        self.assertTrue(sak_names <= set(sys.stdlib_module_names))

    def test_fit_pcm_normalizes_only_when_needed(self):
        quiet = [[0.25, -0.5, 0.25]]
        fitted = lab._fit_pcm(quiet)
        self.assertEqual(fitted, [[0.25, -0.5, 0.25]])
        self.assertIsNot(fitted[0], quiet[0])
        loud = [[0.5, 2.0, -2.0]]
        normalized = lab._fit_pcm(loud)
        self.assertAlmostEqual(lab.sak.peak_amplitude(normalized), 1.0)
        self.assertLessEqual(max(abs(value) for value in normalized[0]), 1.0)

    def test_compact_spectrum_short_and_silent(self):
        short = lab.sine_samples(frames=64)
        y = lab.compact_spectrum(short)
        self.assertEqual(len(y), 129)
        self.assertTrue(any(value is not None and value >= lab.SPECTRUM_Y_FLOOR for value in y))
        silent = [[0.0] * 512]
        silent_y = lab.compact_spectrum(silent)
        self.assertEqual(len(silent_y), 129)
        self.assertTrue(all(value is None for value in silent_y))

    def test_db_or_null_floor_and_nonfinite(self):
        self.assertIsNone(lab._db_or_null(0.0))
        self.assertIsNone(lab._db_or_null(-1.0))
        # 20*log10(1e-6) == -120, which is not strictly below the floor.
        self.assertEqual(lab._db_or_null(1e-6), -120.0)
        self.assertIsNone(lab._db_or_null(10 ** (-120.0 / 20.0 - 0.5)))
        self.assertEqual(lab._db_or_null(1.0), 0.0)
        self.assertIsNone(lab._db_or_null(float("inf")))
        self.assertIsNone(lab._db_or_null(float("nan")))

    def test_sounding_spans(self):
        self.assertEqual(lab._sounding_spans(10, []), [{"start": 0, "end": 10}])
        self.assertEqual(
            lab._sounding_spans(10, [{"start": 0, "end": 3}, {"start": 8, "end": 10}]),
            [{"start": 3, "end": 8}],
        )
        self.assertEqual(lab._sounding_spans(10, [{"start": 0, "end": 10}]), [])

    def test_unknown_source_and_filter(self):
        with self.assertRaises(ValueError):
            lab.source_samples("triangle")
        with self.assertRaises(ValueError):
            lab.apply_filter(lab.sine_samples(), "notch", 1000.0)

    def test_cli_writes_default_layout(self):
        target = Path(self.tmpdir.name) / "cli"
        self.assertEqual(lab.main(["--output", str(target)]), 0)
        self.assertTrue((target / "clips.json").is_file())
        self.assertEqual((target / "clips.json").read_bytes(), self.manifest.read_bytes())

    def test_cli_default_output_and_main_module(self):
        import os
        import subprocess
        work = Path(self.tmpdir.name) / "cwd"
        work.mkdir()
        # Default --output is media/listen, resolved against the process cwd.
        previous = os.getcwd()
        try:
            os.chdir(work)
            self.assertEqual(lab.main([]), 0)
        finally:
            os.chdir(previous)
        written = work / "media" / "listen" / "clips.json"
        self.assertTrue(written.is_file())
        self.assertEqual(written.read_bytes(), self.manifest.read_bytes())
        done = subprocess.run(
            [sys.executable, "-S", str(ROOT / "scripts" / "listen_lab.py"), "--output", str(work / "via-main")],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertIn("clips.json", done.stdout)
        self.assertEqual((work / "via-main" / "clips.json").read_bytes(), self.manifest.read_bytes())

    def test_spec_constants(self):
        self.assertEqual(lab.RATE, 8000)
        self.assertEqual(lab.SAMPWIDTH, 2)
        self.assertEqual(lab.SINE_HZ, 440.0)
        self.assertEqual(lab.CHORD_HZ, (440.0, 440.0 * 2 ** (4 / 12), 440.0 * 2 ** (7 / 12)))
        self.assertEqual(lab.CHORD_AMPS, (0.50, 0.25, 0.25))
        self.assertEqual(lab.NOISE_SEED, 20261130)
        self.assertEqual(lab.NOISE_AMPLITUDE, 0.4)
        self.assertEqual(lab.TONE_AMPLITUDE, 0.5)
        self.assertEqual(lab.TONE_FRAMES, 5120)
        self.assertEqual(lab.PAD_LEADING, 1600)
        self.assertEqual(lab.PAD_TONE, 3200)
        self.assertEqual(lab.PAD_TRAILING, 1600)
        self.assertEqual(lab.LOWPASS_CUTOFF, 800.0)
        self.assertEqual(lab.HIGHPASS_CUTOFF, 2000.0)
        self.assertEqual(lab.BANDPASS_CUTOFF, 440.0)
        self.assertEqual(lab.SPECTRUM_NFFT, 256)
        self.assertEqual(lab.SPECTRUM_Y_FLOOR, -120.0)
        self.assertEqual(lab.SPECTRUM_X_UNIT, "Hz")
        self.assertEqual(lab.SPECTRUM_Y_UNIT, "dB")
        # Cosines start at 1, so the chord's first frame is the sum of the amplitudes.
        self.assertEqual(lab.chord_samples()[0][0], 1.0)

    def test_noise_is_seeded_and_bipolar(self):
        import random
        rng = random.Random(20261130)
        expected = [rng.uniform(-0.4, 0.4) for _ in range(5120)]
        got = lab.noise_samples()[0]
        self.assertEqual(got, expected)
        self.assertLess(min(got), 0.0)
        self.assertGreater(max(got), 0.0)
        self.assertLessEqual(max(abs(value) for value in got), 0.4)

    def test_hann_periodic_matches_the_formula(self):
        window = lab._hann_periodic(4)
        expected = [0.5 - 0.5 * math.cos(2.0 * math.pi * index / 4) for index in range(4)]
        self.assertEqual(window, expected)
        self.assertEqual(window[0], 0.0)
        self.assertEqual(lab._hann_periodic(256)[0], 0.0)

    def test_fit_pcm_keeps_unit_peak(self):
        edge = [[1.0, -1.0, 0.25]]
        self.assertEqual(lab._fit_pcm(edge), [[1.0, -1.0, 0.25]])
        under = [[0.75, -0.75]]
        self.assertEqual(lab._fit_pcm(under), [[0.75, -0.75]])

    def test_spectrum_chunk_window_and_threshold(self):
        def ramp(n, start=0.25):
            return [start + index / 1000.0 for index in range(n)]

        # Longest sounding span of 300 unique frames starting at 10; mid = 10 + (300-256)//2 = 32.
        body = ramp(300)
        mono = [0.0] * 10 + body + [0.0] * 10
        self.assertEqual(lab._spectrum_chunk(mono, rate=8000, n_fft=256), mono[32:288])
        self.assertEqual(lab._spectrum_chunk(mono, rate=8000, n_fft=256), body[22:278])
        # An exact n_fft-length span is kept in full (>=, not strictly >).
        exact_body = ramp(256)
        exact = [0.0] * 8 + exact_body + [0.0] * 8
        self.assertEqual(lab._spectrum_chunk(exact, rate=8000, n_fft=256), exact_body)
        # Pick duration, not start+end: a short late span must lose to a long early one.
        early_body = ramp(300)
        early = early_body + [0.0] * 100 + ramp(50, 0.6)
        self.assertEqual(lab._spectrum_chunk(early, rate=8000, n_fft=256), early_body[22:278])
        # All-below-threshold but not identical: window starts at 0, not 1 (no padding).
        quiet = [0.0] + [0.001] * 255
        self.assertEqual(lab._spectrum_chunk(quiet, rate=8000, n_fft=256), quiet)
        # Short span is zero-padded to n_fft.
        short = [0.5] * 64
        padded = lab._spectrum_chunk(short, rate=8000, n_fft=256)
        self.assertEqual(padded, short + [0.0] * 192)
        # threshold=-40: a constant -60 dBFS prefix is ignored; the 0.5 tail is used.
        mixed = [0.001] * 256 + [0.5] * 256
        self.assertEqual(lab._spectrum_chunk(mixed, rate=8000, n_fft=256), [0.5] * 256)
        # min_duration=0 keeps a 1-frame gap, so the longer right-hand span is chosen.
        split = [0.5] * 80 + [0.0] + [0.5] * 300
        self.assertEqual(lab._spectrum_chunk(split, rate=8000, n_fft=256), split[81 + 22:81 + 22 + 256])

    def test_write_clips_creates_nested_and_is_idempotent(self):
        nested = Path(self.tmpdir.name) / "a" / "b" / "c"
        first = lab.write_clips(nested)
        self.assertTrue(first.is_file())
        second = lab.write_clips(nested)
        self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_script_help_and_description(self):
        text = (ROOT / "scripts" / "listen_lab.py").read_text(encoding="utf-8")
        doc = ast.get_docstring(ast.parse(text))
        self.assertTrue(doc and doc.split("\n", 1)[0].startswith("🎧"))
        self.assertIn("argparse", text)
        self.assertIn("800 Hz", doc)
        self.assertIn("2000 Hz", doc)
        self.assertIn("440 Hz", doc)
        self.assertIn("-120", doc)
        self.assertIn("Hz", doc)


if __name__ == "__main__":
    unittest.main()
