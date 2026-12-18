"""🎧 scripts/listen_lab.py: 試験音のサイズ・再現性・指標と、スペクトルの Hz / dB を確かめる。"""
from __future__ import annotations

import ast
import importlib.util
import json
import math
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from pysaiyanweboo import contrast_ratio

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
                wav = lab.signal.read_wav(self.out / clip["wav"])
                self.assertEqual(wav["rate"], lab.RATE)
                self.assertEqual(wav["sampwidth"], lab.SAMPWIDTH)
                self.assertEqual(len(wav["samples"]), 1)
                self.assertEqual(len(wav["samples"][0]), 5120)
                size = (self.out / clip["wav"]).stat().st_size
                self.assertEqual(size, header + 5120 * 2)
        for filt in ALL_FILTERS:
            clip = self.clips[lab._clip_id("padded", filt)]
            self.assertEqual(clip["nframes"], 6400)
            wav = lab.signal.read_wav(self.out / clip["wav"])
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
        once_files = sorted(path.relative_to(self.out).as_posix() for path in self.out.rglob("*") if path.is_file())
        self.assertEqual(once_files, sorted(path.relative_to(other).as_posix() for path in other.rglob("*") if path.is_file()))
        self.assertEqual(len(once_files), 16 + 1 + 32)   # WAV, clips.json and spectrum/ (light and dark)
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
        samples = lab.signal.read_wav(self.out / self.clips["sine"]["wav"])["samples"]
        peak = lab.signal.peak_amplitude(samples)
        rms = lab.signal.rms_amplitude(samples)
        self.assertAlmostEqual(peak, 0.5)
        self.assertEqual(self.clips["sine"]["peak_dbfs"], 20 * math.log10(self.clips["sine"]["peak_amplitude"]))
        self.assertEqual(self.clips["sine"]["rms_dbfs"], 20 * math.log10(self.clips["sine"]["rms_amplitude"]))
        self.assertAlmostEqual(self.clips["sine"]["peak_dbfs"], 20 * math.log10(peak))
        self.assertAlmostEqual(self.clips["sine"]["rms_dbfs"], 20 * math.log10(rms))
        from unittest.mock import patch
        silent = [[0.0] * 16]
        with patch.object(lab.signal, "amplitude_levels", wraps=lab.signal.amplitude_levels) as levels:
            analyzed = lab.analyze(silent)
        levels.assert_called_once_with(silent)
        self.assertEqual(analyzed["peak_amplitude"], 0.0)
        self.assertEqual(analyzed["rms_amplitude"], 0.0)
        self.assertIsNone(analyzed["peak_dbfs"])
        self.assertIsNone(analyzed["rms_dbfs"])

    def test_metrics_describe_the_published_pcm_not_the_source_floats(self):
        for clip in self.doc["clips"]:
            decoded = lab.signal.read_wav(self.out / clip["wav"])
            expected = lab.analyze(decoded["samples"], rate=decoded["rate"])
            self.assertEqual({name: clip[name] for name in expected}, expected, clip["id"])
        source_rms = lab.signal.rms_amplitude(lab.source_samples("sine"))
        self.assertNotEqual(self.clips["sine"]["rms_amplitude"], source_rms)
        decoded_chord = lab.signal.read_wav(self.out / self.clips["chord"]["wav"])["samples"]
        self.assertEqual(lab.source_samples("chord")[0][0], 1.0)
        self.assertEqual(decoded_chord[0][0], 32767 / 32768)

    def test_recorded_ssis_arguments_reproduce_wav_and_spectrum(self):
        processing, spectrum = self.doc["processing"], self.doc["spectrum"]
        self.assertEqual(processing["analysis_source"], "decoded_pcm_wav")
        self.assertEqual(processing["filtered_pcm_fit"], "ssislib.signal.fit_pcm")
        self.assertEqual(spectrum["window"], "periodic_hann")
        self.assertEqual(spectrum["normalization"], "unnormalized_dft")
        self.assertEqual(spectrum["segment"], "middle_of_longest_non_silent_span")
        replay = Path(self.tmpdir.name) / "replay.wav"
        for clip in self.doc["clips"]:
            parameters = self.doc["source_parameters"][clip["source"]]
            if "sample_wave" in parameters:
                values = lab.sample_wave(**parameters["sample_wave"])["values"]
                leading, trailing = parameters.get("padding_frames", (0, 0))
                samples = [[0.0] * leading + values + [0.0] * trailing]
            else:
                samples = [lab.signal.uniform_noise(**parameters["uniform_noise"])]
            if clip["filter"] != "none":
                samples = getattr(lab.signal, clip["filter"])(samples, rate=self.doc["rate"],
                              cutoff=clip["filter_cutoff_hz"], q=processing["filter_q"][clip["filter"]])
                samples = lab.signal.fit_pcm(samples)
            lab.signal.write_wav(replay, samples, rate=self.doc["rate"], sampwidth=self.doc["sampwidth"])
            self.assertEqual(replay.read_bytes(), (self.out / clip["wav"]).read_bytes(), clip["id"])
            decoded = lab.signal.read_wav(replay)
            self.assertEqual(clip["spectrum_y"], lab.signal.compact_spectrum(decoded["samples"],
                             rate=decoded["rate"], n_fft=spectrum["n_fft"], floor=spectrum["y_floor"],
                             threshold=spectrum["silence_threshold_dbfs"]), clip["id"])
            self.assertEqual(clip["silence"], lab.signal.detect_silence(decoded["samples"],
                             rate=decoded["rate"], **processing["silence"]), clip["id"])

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

    def test_pinned_ssis_provider_is_used(self):
        self.assertEqual(Path(lab.signal.__file__).resolve(), ROOT / 'vendor/ssislib/signal.py')
        self.assertEqual(lab.sample_wave.__module__, 'ssislib.wave')
        self.assertFalse(hasattr(lab, '_cosine'))
        expected = lab.sample_wave([{'frequency_hz': lab.SINE_HZ, 'amplitude': lab.TONE_AMPLITUDE, 'phase_rad': math.pi / 2}], sample_rate_hz=lab.RATE, samples=lab.TONE_FRAMES)
        self.assertEqual(lab.source_samples("sine"), [expected['values']])

    def test_stdlib_only_imports(self):
        tree = ast.parse((ROOT / "scripts" / "listen_lab.py").read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
        self.assertTrue(names <= set(sys.stdlib_module_names) | {"ssislib"})
        self.assertNotIn("numpy", names)
        self.assertNotIn("audioop", names)
        self.assertNotIn("sakanalytics", names)
        signal_tree = ast.parse((ROOT / "vendor" / "ssislib" / "signal.py").read_text(encoding="utf-8"))
        signal_names = set()
        for node in ast.walk(signal_tree):
            if isinstance(node, ast.Import):
                signal_names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                signal_names.add(node.module.split(".")[0])
        self.assertTrue(signal_names <= set(sys.stdlib_module_names))

    def test_fit_pcm_normalizes_only_when_needed(self):
        quiet = [[0.25, -0.5, 0.25]]
        fitted = lab.signal.fit_pcm(quiet)
        self.assertEqual(fitted, [[0.25, -0.5, 0.25]])
        self.assertIsNot(fitted[0], quiet[0])
        loud = [[0.5, 2.0, -2.0]]
        normalized = lab.signal.fit_pcm(loud)
        self.assertAlmostEqual(lab.signal.peak_amplitude(normalized), 1.0)
        self.assertLessEqual(max(abs(value) for value in normalized[0]), 1.0)

    def test_compact_spectrum_short_and_silent(self):
        short = [lab.source_samples("sine")[0][:64]]
        y = lab.signal.compact_spectrum(short, rate=lab.RATE, n_fft=lab.SPECTRUM_NFFT)
        self.assertEqual(len(y), 129)
        self.assertTrue(any(value is not None and value >= lab.SPECTRUM_Y_FLOOR for value in y))
        silent = [[0.0] * 512]
        silent_y = lab.signal.compact_spectrum(silent, rate=lab.RATE, n_fft=lab.SPECTRUM_NFFT)
        self.assertEqual(len(silent_y), 129)
        self.assertTrue(all(value is None for value in silent_y))

    def test_db_or_null_floor_and_nonfinite(self):
        def db_or_null(magnitude):
            return lab.signal.db_or_null(magnitude, lab.SPECTRUM_Y_FLOOR)
        self.assertIsNone(db_or_null(0.0))
        self.assertIsNone(db_or_null(-1.0))
        # 20*log10(1e-6) == -120, which is not strictly below the floor.
        self.assertEqual(db_or_null(1e-6), -120.0)
        self.assertIsNone(db_or_null(10 ** (-120.0 / 20.0 - 0.5)))
        self.assertEqual(db_or_null(1.0), 0.0)
        self.assertIsNone(db_or_null(float("inf")))
        self.assertIsNone(db_or_null(float("nan")))

    def test_sounding_spans(self):
        self.assertEqual(lab.signal.sounding_spans(10, []), [{"start": 0, "end": 10}])
        self.assertEqual(
            lab.signal.sounding_spans(10, [{"start": 0, "end": 3}, {"start": 8, "end": 10}]),
            [{"start": 3, "end": 8}],
        )
        self.assertEqual(lab.signal.sounding_spans(10, [{"start": 0, "end": 10}]), [])

    def test_unknown_source_and_filter(self):
        with self.assertRaises(ValueError):
            lab.source_samples("triangle")
        with self.assertRaises(ValueError):
            lab.apply_filter(lab.source_samples("sine"), "notch", 1000.0)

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
        self.assertEqual(lab.source_samples("chord")[0][0], 1.0)

    def test_noise_is_seeded_and_bipolar(self):
        import random
        rng = random.Random(20261130)
        expected = [rng.uniform(-0.4, 0.4) for _ in range(5120)]
        got = lab.source_samples("noise")[0]
        self.assertEqual(got, expected)
        self.assertLess(min(got), 0.0)
        self.assertGreater(max(got), 0.0)
        self.assertLessEqual(max(abs(value) for value in got), 0.4)

    def test_hann_periodic_matches_the_formula(self):
        window = lab.signal.hann_periodic(4)
        expected = [0.5 - 0.5 * math.cos(2.0 * math.pi * index / 4) for index in range(4)]
        self.assertEqual(window, expected)
        self.assertEqual(window[0], 0.0)
        self.assertEqual(lab.signal.hann_periodic(256)[0], 0.0)

    def test_fit_pcm_keeps_unit_peak(self):
        edge = [[1.0, -1.0, 0.25]]
        self.assertEqual(lab.signal.fit_pcm(edge), [[1.0, -1.0, 0.25]])
        under = [[0.75, -0.75]]
        self.assertEqual(lab.signal.fit_pcm(under), [[0.75, -0.75]])

    def test_spectrum_chunk_window_and_threshold(self):
        def ramp(n, start=0.25):
            return [start + index / 1000.0 for index in range(n)]

        # Longest sounding span of 300 unique frames starting at 10; mid = 10 + (300-256)//2 = 32.
        body = ramp(300)
        mono = [0.0] * 10 + body + [0.0] * 10
        self.assertEqual(lab.signal.spectrum_chunk(mono, rate=8000, n_fft=256), mono[32:288])
        self.assertEqual(lab.signal.spectrum_chunk(mono, rate=8000, n_fft=256), body[22:278])
        # An exact n_fft-length span is kept in full (>=, not strictly >).
        exact_body = ramp(256)
        exact = [0.0] * 8 + exact_body + [0.0] * 8
        self.assertEqual(lab.signal.spectrum_chunk(exact, rate=8000, n_fft=256), exact_body)
        # Pick duration, not start+end: a short late span must lose to a long early one.
        early_body = ramp(300)
        early = early_body + [0.0] * 100 + ramp(50, 0.6)
        self.assertEqual(lab.signal.spectrum_chunk(early, rate=8000, n_fft=256), early_body[22:278])
        # All-below-threshold but not identical: window starts at 0, not 1 (no padding).
        quiet = [0.0] + [0.001] * 255
        self.assertEqual(lab.signal.spectrum_chunk(quiet, rate=8000, n_fft=256), quiet)
        # Short span is zero-padded to n_fft.
        short = [0.5] * 64
        padded = lab.signal.spectrum_chunk(short, rate=8000, n_fft=256)
        self.assertEqual(padded, short + [0.0] * 192)
        # threshold=-40: a constant -60 dBFS prefix is ignored; the 0.5 tail is used.
        mixed = [0.001] * 256 + [0.5] * 256
        self.assertEqual(lab.signal.spectrum_chunk(mixed, rate=8000, n_fft=256), [0.5] * 256)
        # min_duration=0 keeps a 1-frame gap, so the longer right-hand span is chosen.
        split = [0.5] * 80 + [0.0] + [0.5] * 300
        self.assertEqual(lab.signal.spectrum_chunk(split, rate=8000, n_fft=256), split[81 + 22:81 + 22 + 256])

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


_COLOR_ATTR = re.compile(r'\b(fill|stroke)="([^"]+)"')
_NUMBER = re.compile(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')


def _svg_root(data):
    return ET.fromstring(data)


def _numbers_in(svg_root):
    """Every number written in an attribute of the SVG (coordinates, sizes, transforms, path data)."""
    for element in svg_root.iter():
        for name, value in element.attrib.items():
            if name in ("fill", "stroke", "font-family", "text-anchor", "dominant-baseline", "clip-path", "id", "xmlns"):
                continue
            yield name, value, [float(token) for token in _NUMBER.findall(value)]


class ListenPanelTests(unittest.TestCase):
    """🎧 The 🧰 Tools card: its #panel (no autoplay), and the spectra (contrast, finite numbers, null breaks the line)."""

    @classmethod
    def setUpClass(cls):
        import pysaiyanweboo as ui

        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmpdir.name) / "site"
        cls.manifest = lab.write_clips(cls.out)
        cls.doc = _load_json(cls.manifest)
        cls.parts = lab.listen_panel(ui)
        cls.page = cls.parts[lab.PANEL].decode("utf-8") if isinstance(cls.parts[lab.PANEL], bytes) else cls.parts[lab.PANEL]

    @classmethod
    def tearDownClass(cls):
        cls.tmpdir.cleanup()

    def test_what_the_panel_says_is_the_manuscripts(self):
        """📝 Labels, metrics, ▶ / ⏹ and the intro's abbreviations come from docs/site.md#listen's app: listen fence."""
        for source in lab.SOURCES:
            self.assertIn(lab.WORDS[source], self.page)
        self.assertIn('<abbr title="Low-Pass Filter（低域通過フィルタ）">LPF</abbr>', self.page)
        self.assertEqual(self.page.count("<abbr "), sum(term in lab.WORDS["intro"] for term in lab.ABBR))   # 🎼 the rest are the composer's
        self.assertIn(f"<h1>{lab.TITLE}</h1>", self.page)
        self.assertIn("words.play", lab.LISTEN_SCRIPT)
        self.assertIn("words.stop", lab.LISTEN_SCRIPT)

    def test_portal_has_the_listen_card(self):
        spec = importlib.util.spec_from_file_location("portfolio_front_page_listen", ROOT / "scripts" / "front_page.py")
        front = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(front)
        card = next(card for card in front.PORTAL if card["id"] == "listen")
        self.assertEqual(card["title"], "🎵 音楽スタジオ")
        self.assertIn(f'<h1>{card["title"]}</h1>', self.page)
        self.assertEqual(card["make"], "scripts/listen_lab.py:listen_panel")
        self.assertEqual(card["links"][0], ("開く →", "./tools/#listen"))
        self.assertLessEqual(len(card["text"]), 70)
        self.assertEqual(len(card["words"]["音楽スタジオ"]), 10)
        self.assertEqual(card["from"], ("SciSeqInfSuites", "DRAgoWing", "PySaiyanWeBoo"))

    def test_theme_colors_meet_contrast_floor(self):
        self.assertEqual(lab.MIN_CONTRAST, 4.5)
        self.assertEqual(set(lab.THEMES), {"light", "dark"})
        for colors in lab.THEMES.values():
            for role in ("ink", "line"):
                self.assertGreaterEqual(contrast_ratio(colors[role], colors["background"]), lab.MIN_CONTRAST)

    def test_every_spectrum_is_written_for_both_themes(self):
        names = sorted(path.relative_to(self.out).as_posix() for path in (self.out / lab.SPECTRUM_DIR).iterdir())
        expected = sorted(lab.spectrum_name(clip["id"], theme) for clip in self.doc["clips"] for theme in ("light", "dark"))
        self.assertEqual(names, expected)
        self.assertEqual(len(names), 32)

    def test_svg_text_and_lines_meet_the_contrast_floor(self):
        for theme, colors in lab.THEMES.items():
            for clip in self.doc["clips"]:
                root = _svg_root((self.out / lab.spectrum_name(clip["id"], theme)).read_bytes())
                background = root.find("{http://www.w3.org/2000/svg}rect").get("fill")
                self.assertEqual(background, colors["background"])
                seen = set()
                for element in root.iter():
                    tag = element.tag.rpartition("}")[2]
                    for attr in ("fill", "stroke"):
                        value = element.get(attr)
                        if value is None or value == "none" or (tag == "rect" and attr == "fill"):
                            continue
                        seen.add(value)
                        self.assertGreaterEqual(contrast_ratio(value, background), lab.MIN_CONTRAST, (theme, clip["id"], tag, value))
                    if tag == "rect" and element.get("fill") is not None:
                        self.assertEqual(element.get("fill"), background)   # 🎨 every filled box is the background
                self.assertEqual(seen, {colors["ink"], colors["line"]}, (theme, clip["id"]))
                self.assertTrue(root.findall(".//{http://www.w3.org/2000/svg}text"))
                self.assertTrue(root.findall(".//{http://www.w3.org/2000/svg}path"))

    def test_svg_numbers_are_finite(self):
        for path in sorted((self.out / lab.SPECTRUM_DIR).iterdir()):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text.lower(), r"\bnan\b|\binf(inity)?\b")
            count = 0
            for name, value, numbers in _numbers_in(_svg_root(text.encode("utf-8"))):
                for number in numbers:
                    self.assertTrue(math.isfinite(number), (path.name, name, value))
                    count += 1
            self.assertGreater(count, 100, path.name)

    def test_null_breaks_the_line(self):
        x = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
        y = [None, -1.0, -2.0, None, -3.0, None, -4.0, -5.0]
        self.assertEqual(lab._runs(x, y), [([1.0, 2.0], [-1.0, -2.0]), ([4.0], [-3.0]), ([6.0, 7.0], [-4.0, -5.0])])
        self.assertEqual(lab._runs(x, [None] * 8), [])
        self.assertEqual(lab._runs([0.0, 1.0], [-1.0, -2.0]), [([0.0, 1.0], [-1.0, -2.0])])
        spec = lab.spectrum_figure(x, y, theme="dark", title="gap")
        self.assertEqual([trace["mode"] for trace in spec["data"]], ["lines", "markers", "lines"])
        self.assertTrue(all(trace["connectgaps"] is False and trace["showlegend"] is False for trace in spec["data"]))
        self.assertEqual(json.loads(json.dumps(spec, allow_nan=False)), spec)
        root = _svg_root(lab.dw.figure_svg(spec))
        paths = root.findall(".//{http://www.w3.org/2000/svg}path")
        drawn = [p for p in paths if p.get("stroke") == lab.THEMES["dark"]["line"]]
        self.assertEqual(len(drawn), 2)
        self.assertTrue(all(p.get("d").count("M") == 1 and p.get("d").count("L") == 1 for p in drawn))
        dots = root.findall(".//{http://www.w3.org/2000/svg}circle")
        self.assertEqual(len(dots), 1)
        # all null: the axes alone, still finite
        empty = lab.dw.figure_svg(lab.spectrum_figure(x, [None] * 8, theme="light", title="empty"))
        root = _svg_root(empty)
        self.assertFalse([p for p in root.findall(".//{http://www.w3.org/2000/svg}path") if p.get("stroke") == lab.THEMES["light"]["line"]])
        for _name, _value, numbers in _numbers_in(root):
            self.assertTrue(all(math.isfinite(number) for number in numbers))

    def test_panel_brings_its_files(self):
        files = {key for key in self.parts if key != lab.PANEL}
        on_disk = {lab.SITE_FOLDER + path.relative_to(self.out).as_posix() for path in self.out.rglob("*") if path.is_file()}
        self.assertEqual(files, on_disk)
        self.assertEqual(len(files), 16 + 1 + 32)
        self.assertEqual(self.parts[lab.SITE_FOLDER + lab.MANIFEST_NAME], self.manifest.read_bytes())
        self.assertIs(lab.site_files(), lab.site_files())   # made once per process
        for src in re.findall(r'(?:src|srcset)="([^"]+)"', self.page):
            if src.startswith("../"):
                self.assertIn(src.removeprefix("../"), self.parts, src)

    def test_panel_plays_only_on_click(self):
        page = self.page
        self.assertNotIn("autoplay", page.lower())
        audios = re.findall(r"<audio\b[^>]*>", page)
        self.assertEqual(len(audios), 16)
        self.assertTrue(all('preload="none"' in tag and "controls" not in tag for tag in audios))
        buttons = re.findall(r'<button type="button" class="ui-button" data-play aria-pressed="false">▶ 再生</button>', page)
        self.assertEqual(len(buttons), 16)
        script = lab.LISTEN_SCRIPT
        self.assertIn(script, page)
        self.assertEqual(script.count(".play("), 1)
        self.assertEqual(page.count(".play("), 1)
        click = script.index("button.addEventListener('click'")
        self.assertLess(click, script.index(".play("))
        self.assertNotIn("autoplay", script)
        self.assertNotIn("<audio", page[page.index("</main>"):])

    def test_preview_is_closed_and_pauses_when_closed(self):
        page = self.page
        disclosure = '<details class="ui-panel listen-preview" data-listen-preview><summary>🎧 試聴する</summary>'
        self.assertEqual(page.count(disclosure), 1)
        start = page.index(disclosure)
        self.assertEqual(page[start:page.index("</details>", start)].count("<audio"), 16)
        self.assertIn("if (!preview.open) pauseClips();", lab.LISTEN_SCRIPT)

    def test_spectra_follow_the_site_theme_else_the_os(self):
        script = lab.LISTEN_SCRIPT
        self.assertEqual(lab.DARK_MEDIA, "(prefers-color-scheme: dark)")
        sources = re.findall(r"<source [^>]*>", self.page)
        self.assertEqual(len(sources), 16)
        self.assertTrue(all(f'media="{lab.DARK_MEDIA}"' in tag and "-dark.svg" in tag for tag in sources))   # no JavaScript: the OS
        self.assertIn("body.dataset.uiThemeChosen", script)                     # 🎨 bindTheme's mark of a pswb-theme choice
        self.assertIn("scheme === 'dark' ? 'all' : scheme === 'light' ? 'not all' : '" + lab.DARK_MEDIA + "'", script)
        self.assertIn("attributeFilter: ['data-ui-theme', 'data-ui-theme-chosen', 'style']", script)
        self.assertLess(script.index("followTheme();"), script.index("const clips"))

    def test_panel_reads_its_numbers_from_clips_json(self):
        for clip in self.doc["clips"]:
            start = self.page.index(f'data-clip="{clip["id"]}"')
            block = self.page[start:self.page.index("</article>", start)]
            self.assertIn(f'src="../media/listen/{clip["wav"]}"', block)
            self.assertIn(f"<dd>{lab.value_text(clip['dominant_frequency_hz'], 'Hz')}</dd>", block)
            self.assertIn(f"<dd>{lab.value_text(clip['peak_dbfs'], 'dBFS')}</dd>", block)
            self.assertIn(f"<dd>{lab.value_text(clip['rms_dbfs'], 'dBFS')}</dd>", block)
            self.assertIn(f"<dd>{lab.silence_text(clip['silence'], self.doc['rate'])}</dd>", block)
            for theme in ("light", "dark"):
                self.assertIn(f'../media/listen/{lab.spectrum_name(clip["id"], theme)}', block)
        for source, label in lab.SOURCE_LABELS.items():
            self.assertIn(f'<h3 id="listen-{source}">{label}</h3>', self.page)

    def test_a_silent_clip_reads_null(self):
        import pysaiyanweboo as ui

        clip = dict(self.doc["clips"][0], id="hush", wav="hush.wav", peak_dbfs=None, rms_dbfs=None, dominant_frequency_hz=None)
        page = lab.listen_document(ui, dict(self.doc, clips=[clip]))
        self.assertEqual(page.count("<dd>—（null）</dd>"), 3)
        self.assertNotIn("None", page)

    def test_number_silence_and_filter_text(self):
        self.assertEqual(lab.number_text(440.4296875), "440.4296875")
        self.assertEqual(lab.number_text(800.0), "800")
        self.assertEqual(lab.number_text(-9.029486673168376), "-9.029486673168376")
        self.assertEqual(lab.number_text(3), "3")
        self.assertEqual(lab.value_text(-6.020599913279624, "dBFS"), "-6.020599913279624 dBFS")
        self.assertEqual(lab.value_text(None, "dBFS"), "—（null）")
        self.assertEqual(lab.silence_text([], 8000), "なし")
        self.assertEqual(lab.silence_text([{"start": 0, "end": 1600}, {"start": 4809, "end": 6400}], 8000),
                         "0–1600 フレーム（0–0.2 s）、4809–6400 フレーム（0.601125–0.8 s）")
        self.assertEqual(lab.filter_text({"filter": "none", "filter_cutoff_hz": None}), "無加工")
        self.assertEqual(lab.filter_text({"filter": "lowpass", "filter_cutoff_hz": 800.0}), "LPF（800 Hz）")
        self.assertEqual(lab.filter_text({"filter": "bandpass", "filter_cutoff_hz": 440.0}), "BPF（440 Hz）")

    def test_piano_css_is_bundled(self):
        self.assertIn(".listen-piano{", self.page)
        self.assertIn(".listen-piano-white{", self.page)
        self.assertIn(".listen-piano-black{", self.page)
        self.assertIn("[data-note='D♭']{grid-column:2 / span 2}", self.page)
        self.assertIn(".listen-cochlea{", self.page)
        self.assertIn(".listen-xy{", self.page)


if __name__ == "__main__":
    unittest.main()
