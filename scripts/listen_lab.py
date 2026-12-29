#!/usr/bin/env python3
"""🎧 聴き比べ用の短い試験音を、ピンした計算モジュールで作る（8 kHz・16 bit・モノラル）。

正弦波・メジャーコード・シード固定のノイズ・前後を無音で挟んだトーンの 4 種を、それぞれ
無加工と lowpass（800 Hz）/ highpass（2000 Hz）/ bandpass（440 Hz）で書き出す（RBJ の biquad）。
WAV と clips.json は --output（省略時は media/listen/）へ。WAV は git に入れない。
指標とスペクトルは書き出した PCM WAV を再読して計算し、生成・分析条件も同じ clips.json に記録する。

スペクトルは n_fft=256 の 1 枚（129 ビン）。x は Hz（k * rate / n_fft、0 からナイキストまで）。
y は窓付き DFT 振幅 |X[k]| の 20*log10（単位 dB）。-120 dB 未満（無音のビンを含む）は null。
NaN や inf は出さない（json.dumps(..., allow_nan=False) で書き出す）。

スペクトルの静止画は vendor/dragowing/dragowing.py（DRAgoWing、vendor.lock.json でピン）の series_figure を
static_svg の SVG にして spectrum/<id>-light.svg と spectrum/<id>-dark.svg に書く（パネルはサイトのテーマ、なければ OS に合わせる）。文字・線と背景のコントラストは 4.5 以上。
null の y は線を切る（null をはさむ区間ごとに別の線にする）。🧰 Tools の 🎧 カード（listen_panel）はビルド時に同じものを作る。
🎵 本番では既存の作曲スタジオを先に表示し、その下に試聴欄を置く。
🎧 「試聴する」は同じ画面でプレイヤーを展開し、閉じると再生を停止する。

波形と信号処理は SSIS（vendor/ssislib）、NumPy は使わない。
"""
from __future__ import annotations

import argparse
import functools
import html
import json
import math
import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
# The lock-pinned SSIS package is the canonical provider.
sys.path.insert(0, str(_ROOT / "vendor"))
from ssislib import signal
from ssislib.wave import sample_wave
if str(_ROOT) not in sys.path:   # 📦 scripts/cli_support.py's loader, also when this file runs as a script
    sys.path.insert(0, str(_ROOT))
# 📝 What the page says is the manuscript's (docs/site.md#listen-compose, its app: listen-compose fence), read with the site's rich Markdown.
from scripts.cli_support import load_module, rich_markdown as _rm   # noqa: E402
# 🐉 DRAgoWing の図（series_figure → figure_svg / write_svg）。static_svg はその隣の dragolib/static_svg.py から読む。
dw = load_module("portfolio_dragowing", "vendor/dragowing/dragowing.py")
MANUSCRIPT = "docs/site.md#listen-compose"
TITLE, WORDS, ABBR = _rm.app_words(_rm.read(MANUSCRIPT), "listen-compose")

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
FILTER_Q = {"lowpass": 1 / math.sqrt(2), "highpass": 1 / math.sqrt(2), "bandpass": 1.0}
SOURCE_PARAMETERS = {
    "sine": {"sample_wave": {"components": [{"frequency_hz": SINE_HZ, "amplitude": TONE_AMPLITUDE, "phase_rad": math.pi / 2}],
                             "sample_rate_hz": RATE, "samples": TONE_FRAMES, "offset": 0.0}},
    "chord": {"sample_wave": {"components": [{"frequency_hz": freq, "amplitude": amp, "phase_rad": math.pi / 2}
                                             for freq, amp in zip(CHORD_HZ, CHORD_AMPS)],
                              "sample_rate_hz": RATE, "samples": TONE_FRAMES, "offset": 0.0}},
    "noise": {"uniform_noise": {"samples": TONE_FRAMES, "seed": NOISE_SEED, "amplitude": NOISE_AMPLITUDE}},
    "padded": {"sample_wave": {"components": [{"frequency_hz": SINE_HZ, "amplitude": TONE_AMPLITUDE, "phase_rad": math.pi / 2}],
                               "sample_rate_hz": RATE, "samples": PAD_TONE, "offset": 0.0},
               "padding_frames": [PAD_LEADING, PAD_TRAILING]},
}
SOURCES = tuple(SOURCE_PARAMETERS)
SILENCE_OPTIONS = {"threshold": -40.0, "min_duration": 0.1}
SPECTRUM_NFFT = 256  # 129 bins (DC through Nyquist)
SPECTRUM_X_UNIT = "Hz"
SPECTRUM_Y_UNIT = "dB"
SPECTRUM_Y_FLOOR = -120.0
SPECTRUM_THRESHOLD = -40.0
DEFAULT_OUTPUT = Path("media/listen")
MANIFEST_NAME = "clips.json"
SPECTRUM_DIR = "spectrum"
SVG_WIDTH = 480
SVG_HEIGHT = 320
SVG_FONT_SIZE = 15
# 🌗 ライトとダーク: サイト共通の auto テーマの2つ（PySaiyanWeBoo の auto_theme_tokens: light は github-like、dark は modern）。
# 背景・文字（ink）・線（line）は --ui-bg・--ui-fg・--ui-accent。この CLI は標準ライブラリだけで動くので値を書くが、
# 共通テーマと同じであることと WCAG のコントラスト比 4.5 以上はテストで確かめる。
# グリッドとゼロ線は描かない（背景に近い色の線を残さない）。
THEMES = {
    "light": {"background": "#ffffff", "ink": "#1f2328", "line": "#0969da"},
    "dark": {"background": "#0d1117", "ink": "#d1f7c4", "line": "#7ee787"},
}
MIN_CONTRAST = 4.5
SITE_FOLDER = "media/listen/"   # the site's copy, beside tools/ (the panel is built for tools/)
PANEL = "tools/#listen-compose"
SOURCE_LABELS = {name: WORDS[name] for name in SOURCES}
FILTER_LABELS = {name: WORDS[name] for name in ("none", *(name for name, _ in FILTERS))}


def source_samples(name):
    """Generate with the same SSIS arguments that clips.json records."""
    if name not in SOURCE_PARAMETERS:
        raise ValueError("unknown source: " + name)
    parameters = SOURCE_PARAMETERS[name]
    if "uniform_noise" in parameters:
        return [signal.uniform_noise(**parameters["uniform_noise"])]
    values = sample_wave(**parameters["sample_wave"])["values"]
    leading, trailing = parameters.get("padding_frames", (0, 0))
    return [[0.0] * leading + values + [0.0] * trailing]


def analyze(samples, *, rate=RATE):
    channels, nframes = samples, len(samples[0])
    return {
        "dominant_frequency_hz": signal.dominant_frequency(channels, rate=rate),
        "nframes": nframes,
        **signal.amplitude_levels(channels),
        "silence": signal.detect_silence(channels, rate=rate, **SILENCE_OPTIONS),
        "spectrum_y": signal.compact_spectrum(channels, rate=rate, n_fft=SPECTRUM_NFFT,
                                             floor=SPECTRUM_Y_FLOOR, threshold=SPECTRUM_THRESHOLD),
    }


def apply_filter(samples, name, cutoff, *, rate=RATE):
    if name == "lowpass":
        return signal.lowpass(samples, rate=rate, cutoff=cutoff, q=FILTER_Q[name])
    if name == "highpass":
        return signal.highpass(samples, rate=rate, cutoff=cutoff, q=FILTER_Q[name])
    if name == "bandpass":
        return signal.bandpass(samples, rate=rate, cutoff=cutoff, q=FILTER_Q[name])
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
        "source_parameters": SOURCE_PARAMETERS,
        "processing": {
            "analysis_source": "decoded_pcm_wav",
            "filtered_pcm_fit": "ssislib.signal.fit_pcm",
            "filter_q": FILTER_Q,
            "silence": SILENCE_OPTIONS,
        },
        "spectrum": {
            "n_fft": SPECTRUM_NFFT,
            "window": "periodic_hann",
            "normalization": "unnormalized_dft",
            "segment": "middle_of_longest_non_silent_span",
            "silence_threshold_dbfs": SPECTRUM_THRESHOLD,
            "x": signal.spectrum_frequencies(rate=RATE, n_fft=SPECTRUM_NFFT),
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
            variants.append((name, signal.fit_pcm(apply_filter(raw, name, cutoff)), cutoff))
        for filt, frames, cutoff in variants:
            clip_id = _clip_id(source, filt)
            entry = {
                "filter": filt,
                "filter_cutoff_hz": cutoff,
                "id": clip_id,
                "source": source,
                "wav": clip_id + ".wav",
            }
            entry["_samples"] = frames
            clips.append(entry)
    return clips


def _runs(x, y):
    """Split aligned x / y at every None in y: the stretches that are drawn, each as its own (x, y)."""
    runs, xs, ys = [], [], []
    for x_value, y_value in zip(x, y):
        if y_value is None:
            if ys:
                runs.append((xs, ys))
            xs, ys = [], []
            continue
        xs.append(x_value)
        ys.append(y_value)
    if ys:
        runs.append((xs, ys))
    return runs


def spectrum_figure(x, y, *, theme, title):
    """DRAgoWing's series_figure, coloured for ``theme``; a None in y breaks the line.

    static_svg joins the points on either side of a None, so each stretch between Nones is its own trace (same colour, no
    legend; a stretch of one point is a dot). With no point at all, the axes are still drawn from x alone (y is empty)."""
    colors = THEMES[theme]
    spec = dw.series_figure(x, y, name=title, title=title, x_title=WORDS["x_title"], y_title=WORDS["y_title"], mode="lines")
    trace = spec["data"][0]
    runs = _runs(trace["x"], trace["y"]) or [(list(trace["x"]), [])]
    spec["data"] = [dict(trace, x=xs, y=ys, mode="lines" if len(ys) != 1 else "markers", line={"color": colors["line"], "width": 2},
                         marker={"color": colors["line"], "size": 4}, showlegend=False) for xs, ys in runs]   # a lone point: a dot
    layout = spec["layout"]
    layout.update(width=SVG_WIDTH, height=SVG_HEIGHT, showlegend=False,
                  paper_bgcolor=colors["background"], plot_bgcolor=colors["background"],
                  margin={"l": 88, "r": 24, "t": 56, "b": 72})
    layout["font"] = dict(layout["font"], color=colors["ink"], size=SVG_FONT_SIZE)
    for axis in ("xaxis", "yaxis"):
        layout[axis].update(showgrid=False, zeroline=False)
    return spec


def spectrum_name(clip_id, theme):
    return f"{SPECTRUM_DIR}/{clip_id}-{theme}.svg"


def write_spectra(output, document):
    """Write every clip's spectrum for every theme with DRAgoWing's write_svg. Return the paths."""
    output = Path(output)
    x = document["spectrum"]["x"]
    paths = []
    for clip in document["clips"]:
        for theme in THEMES:
            path = output / spectrum_name(clip["id"], theme)
            dw.write_svg(spectrum_figure(x, clip["spectrum_y"], theme=theme, title=clip["id"]), path)
            paths.append(path)
    return paths


def write_clips(output=DEFAULT_OUTPUT):
    """Write 16 WAV files, clips.json and the spectra (spectrum/) under ``output``. Return the JSON path."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    clips = collect_clips()
    public = []
    for entry in clips:
        samples = entry.pop("_samples")
        wav_path = output / entry["wav"]
        signal.write_wav(wav_path, samples, rate=RATE, sampwidth=SAMPWIDTH)
        decoded = signal.read_wav(wav_path)
        entry.update(analyze(decoded["samples"], rate=decoded["rate"]))
        public.append(entry)
    document = build_document(public)
    path = output / MANIFEST_NAME
    path.write_text(render_json(document), encoding="utf-8")
    write_spectra(output, document)
    return path


# ── 🎧 The 🧰 Tools card's #panel (front_page.py PORTAL ``listen-compose``): built with the site, from the files above ──

def number_text(value):
    """A number as it is (no rounding): whole floats without ``.0``, others by repr."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return repr(value)


def value_text(value, unit):
    """A metric with its unit; ``null`` in clips.json (a silent clip's peak / rms) says so."""
    if value is None:
        return WORDS["missing"]
    return f"{number_text(value)} {unit}"


def silence_text(silence, rate):
    if not silence:
        return WORDS["no_silence"]
    return WORDS["and"].join(WORDS["span"].format_map({"start": item["start"], "end": item["end"], "from": number_text(item["start"] / rate),
                                                       "to": number_text(item["end"] / rate)}) for item in silence)


def filter_text(clip):
    label = FILTER_LABELS[clip["filter"]]
    if clip["filter_cutoff_hz"] is None:
        return label
    return f"{label}（{number_text(clip['filter_cutoff_hz'])} Hz）"


def clip_html(clip, rate, base):
    key = html.escape(clip["id"], quote=True)
    label = html.escape(filter_text(clip), quote=False)
    rows = ((WORDS["dominant"], value_text(clip["dominant_frequency_hz"], "Hz")),
            ("peak", value_text(clip["peak_dbfs"], "dBFS")),
            ("rms", value_text(clip["rms_dbfs"], "dBFS")),
            (WORDS["silence"], silence_text(clip["silence"], rate)))
    facts = "".join(f"<dt>{html.escape(name, quote=False)}</dt><dd>{html.escape(text, quote=False)}</dd>" for name, text in rows)
    dark, light = (html.escape(base + spectrum_name(clip["id"], theme), quote=True) for theme in ("dark", "light"))
    return (f'<article class="listen-clip" data-clip="{key}"><h4>{label}</h4>'
            f'<audio preload="none" src="{html.escape(base + clip["wav"], quote=True)}"></audio>'
            f'<button type="button" class="ui-button" data-play aria-pressed="false">{html.escape(WORDS["studio_play"], quote=False)}</button>'
            f'<dl>{facts}</dl>'
            f'<picture><source media="{DARK_MEDIA}" srcset="{dark}">'
            f'<img decoding="async" src="{light}" alt="{html.escape(WORDS["spectrum"].format_map({"id": clip["id"]}), quote=True)}" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" loading="lazy"></picture>'
            '</article>')


LISTEN_CSS = ("[data-song-track]{border:1px solid var(--ui-border);border-left:4px solid var(--studio-track-color,var(--ui-border));border-radius:8px}"
              ".ui-studio-track-appearance{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;margin:8px 0}"
              ".ui-studio-track-appearance label{display:flex;align-items:center;gap:8px;white-space:nowrap;max-width:100%}"
              ".ui-studio-track-appearance input[type=number]{width:8ch;min-width:0}"      # 📏 one-line labels fit a 320px screen
              ".ui-studio-track-appearance input[type=text]{width:16ch;min-width:0}"
              ".ui-studio-track-appearance :is(.ui-button,.ui-input,select){min-height:48px;box-sizing:border-box}"
              ".ui-studio-track-appearance input[type=color]{flex:none;inline-size:48px;block-size:48px;padding:0}"
              ".listen-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(var(--ui-music-clip-min,18rem),100%),1fr));gap:var(--ui-music-gap,1rem)}"
              "[data-song-tracks].listen-grid{grid-template-columns:repeat(auto-fit,minmax(min(var(--ui-music-track-min,18rem),100%),1fr))}"
              ".listen-clip img{max-width:100%;height:auto}.listen-clip dl{display:grid;grid-template-columns:auto 1fr;gap:0 .75rem}"
              ".listen-clip dd{margin:0}.listen-preview>summary{cursor:pointer;font-weight:600}"
              ".listen-piano{display:grid;grid-template-columns:repeat(14,minmax(0,1fr));grid-template-rows:3.2rem 2.3rem;gap:2px;width:100%;max-width:28rem;margin:.5rem 0;user-select:none}"
              ".listen-piano button{min-width:0;padding:.25rem .1rem;margin:0;display:flex;align-items:flex-end;justify-content:center;font-size:.75rem;line-height:1.1;border-radius:0 0 6px 6px;cursor:pointer}"
              ".listen-piano-white{grid-row:1 / span 2;z-index:1;background:#fff;color:#111;border:1px solid #888}"
              ".listen-piano-white:active,.listen-piano-white.is-active{background:#dbeafe}"
              ".listen-piano-black{grid-row:1;z-index:2;background:#1f2328;color:#fff;border:1px solid #111}"
              ".listen-piano-black:active,.listen-piano-black.is-active{background:#3b82f6}"
              ".listen-piano [data-note='C']{grid-column:1 / span 2}.listen-piano [data-note='D♭']{grid-column:2 / span 2}"
              ".listen-piano [data-note='D']{grid-column:3 / span 2}.listen-piano [data-note='E♭']{grid-column:4 / span 2}"
              ".listen-piano [data-note='E']{grid-column:5 / span 2}.listen-piano [data-note='F']{grid-column:7 / span 2}"
              ".listen-piano [data-note='G♭']{grid-column:8 / span 2}.listen-piano [data-note='G']{grid-column:9 / span 2}"
              ".listen-piano [data-note='A♭']{grid-column:10 / span 2}.listen-piano [data-note='A']{grid-column:11 / span 2}"
              ".listen-piano [data-note='B♭']{grid-column:12 / span 2}.listen-piano [data-note='B']{grid-column:13 / span 2}"
              # 🗂️ the composer's folds stand side by side (rich_markdown.fold_tabs_css); a label never breaks inside its own words,
              # and 🎛 the pad fields stand label-above-control and wrap as whole fields
              "#composition .ui-studio-row label{white-space:nowrap}#composition>h2{margin-block:0 8px}"
              # 🎚 a track keeps its voice's name readable; ↔️ on a phone the tracks, and everywhere the sounds to compare, go sideways
              "[data-song-tracks] legend{display:flex;align-items:center;gap:8px;max-inline-size:100%;box-sizing:border-box}[data-track-name]{inline-size:16ch}"
              "[data-song-tracks] [data-track-remove]{min-inline-size:40px;min-block-size:40px;padding:0}"
              "#song-sections:empty{display:none}[data-song-tracks] fieldset{margin:0;align-content:start}[data-song-tracks] label:has([data-track-voice]){flex:1 1 160px}[data-track-voice]{flex:1;min-inline-size:112px}"
              "@media(max-width:600px){[data-song-tracks].listen-grid{grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:calc(100% - 24px);overflow-x:auto;scroll-snap-type:x proximity;padding-block-end:8px}"
              "[data-song-track]{scroll-snap-align:start}}"
              ".listen-preview summary h3{margin:0;font:inherit}"
              ".listen-preview .listen-grid,[data-sfx-panel] .listen-grid{grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:min(288px,calc(100% - 24px));overflow-x:auto;padding-block-end:8px}"
              "[data-song-pads] label{flex:1 1 128px;flex-direction:column;align-items:stretch;gap:4px}[data-song-pads] label>.ui-input{flex:none}"
              ".listen-cochlea{width:100%;max-width:34rem;height:auto;display:block;border:1px solid #444;border-radius:8px;background:#0d1117;margin:.5rem 0}"
              ".listen-xy{width:100%;max-width:24rem;height:auto;display:block;border:1px solid #444;border-radius:8px;background:#0d1117;margin:.5rem 0;touch-action:none;cursor:crosshair}"
              "[data-song-tracks] fieldset,[data-song-tracks] label{min-inline-size:0}[data-song-tracks] .ui-input{max-inline-size:100%;box-sizing:border-box}"
              "[data-music-editor] textarea{field-sizing:content;max-height:16rem}"
              # 🎼 a track's notes as chips that wrap (the chosen one outlined), and the track notes go to
              ".listen-notes{display:flex;flex-wrap:wrap;gap:4px;align-items:center;max-block-size:16rem;overflow:auto;padding:4px 0}"
              ".listen-parts{display:inline-flex;gap:4px;align-items:center}[data-track-notes]{display:contents}"
              "[data-track-notes]:empty::before{content:attr(data-empty);opacity:.7}"
              ".listen-note{margin:0;padding:4px 8px;border:1px solid var(--ui-border);border-radius:8px;background:transparent;color:inherit;font:inherit;line-height:1.2;cursor:pointer}"
              ".listen-note[aria-pressed=true]{outline:2px solid var(--ui-accent);outline-offset:1px}"
              "[data-song-track][data-current]{box-shadow:inset 0 0 0 1px var(--studio-track-color,var(--ui-accent))}"
              "[data-track-parts] [data-part-name]{inline-size:6rem}[data-track-parts] .ui-button{padding-inline:8px}"
              "#song-bpm{min-inline-size:96px}"   # 🥁 three digits beside the spinner and the presets' arrow (#620)
              "[data-music-editor] input[type=checkbox]{accent-color:var(--ui-accent)}")
# ▶ only on a click: nothing plays by itself (no autoplay, preload="none"); one sound at a time, from its start.
# 🌗 The spectra follow the page they stand on, whoever chose its theme (the site's own default is dark on every device): a dark
# background shows the dark SVG, a light one the light SVG (WCAG luminance of the body's background, below 0.18 is dark). With a
# background that cannot be read, <source media> stays prefers-color-scheme (also what a page without JavaScript gets).
DARK_MEDIA = "(prefers-color-scheme: dark)"
LISTEN_SCRIPT = """const root = document.getElementById('listen-lab');
if (root && !root.dataset.bound) {
  root.dataset.bound = 'true';
  const words = JSON.parse(root.dataset.words);
  const chosenScheme = () => {
    const rgba = (getComputedStyle(document.body).backgroundColor.match(/[\\d.]+/g) || []).map(Number);
    if (rgba.length < 3 || rgba[3] === 0) return '';
    const [r, g, b] = rgba.slice(0, 3).map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.18 ? 'dark' : 'light';
  };
  const followTheme = () => {
    const scheme = chosenScheme();
    const media = scheme === 'dark' ? 'all' : scheme === 'light' ? 'not all' : '""" + DARK_MEDIA + """';
    for (const source of root.querySelectorAll('picture source')) if (source.media !== media) source.media = media;
    root.dataset.spectrumScheme = scheme || 'system';
  };
  followTheme();
  new MutationObserver(followTheme).observe(document.body, { attributes: true, attributeFilter: ['data-ui-theme', 'data-ui-theme-chosen', 'style'] });
  // Adaptive themes also change their computed background without a DOM mutation.
  matchMedia('""" + DARK_MEDIA + """').addEventListener('change', followTheme);
  const clips = [...root.querySelectorAll('[data-clip]')].map(clip => [clip.querySelector('audio'), clip.querySelector('[data-play]')]);
  for (const [audio, button] of clips) {
    const idle = () => { button.textContent = words.play; button.setAttribute('aria-pressed', 'false'); };
    audio.addEventListener('pause', idle);
    audio.addEventListener('ended', idle);
    audio.addEventListener('play', () => { button.textContent = words.stop; button.setAttribute('aria-pressed', 'true'); });
    button.addEventListener('click', () => {
      if (!audio.paused) { audio.pause(); return; }
      for (const [other] of clips) if (other !== audio) other.pause();
      audio.currentTime = 0;
      audio.play().catch(idle);
    });
  }
  const pauseClips = () => { for (const [audio] of clips) audio.pause(); };
  const preview = root.querySelector('[data-listen-preview]');
  for (const fold of [preview, ...preview.querySelectorAll('details')]) fold.addEventListener('toggle', () => { if (!fold.open) pauseClips(); });
  const view = root.closest('[data-ui-view]');
  if (view) new MutationObserver(() => {
    if (view.hidden) {
      pauseClips();
      preview.open = false;
      document.dispatchEvent(new Event('studio-audio-stop'));
    }
  }).observe(view, {attributes: true, attributeFilter: ['hidden']});
}
"""


def abbr_html(text):
    """The text, escaped, with the first use of each of the manuscript's ``abbr`` terms marked up with what it stands for."""
    return _rm.abbr_marked(text, ABBR)


def listen_document(ui, document, base="../" + SITE_FOLDER):
    """The panel: each source, its four versions with ▶ (a click plays it), what clips.json says of it and its spectrum."""
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import theme as psw_theme
    from pswlib import chrome as psw_chrome, page as psw_page
    manuscript = _rm.read(MANUSCRIPT)
    layout = _rm.app_layout(manuscript, "listen-compose", "workspace")["workspace"]
    if layout != ["composer", "listening"]:
        raise ValueError("The live composer and listening regions must retain their order")
    design = _rm.app_design(ui, manuscript, "listen-compose", layout, movable=(),
                            variables=("--ui-music-track-min", "--ui-music-clip-min", "--ui-music-gap"))
    config = html.escape(json.dumps(design["data"], ensure_ascii=False), quote=True)
    rate = document["rate"]
    sections = []
    for source in SOURCES:
        clips = "".join(clip_html(clip, rate, base) for clip in document["clips"] if clip["source"] == source)
        sections.append(f'<details name="listen-source"{"" if sections else " open"}><summary><h3 id="listen-{source}">'
                        f'{html.escape(SOURCE_LABELS[source], quote=False)}</h3></summary><div class="listen-grid">{clips}</div></details>')
    intro = f'<p>{abbr_html(WORDS["intro"].format_map({"rate": rate}))}</p>'
    said = html.escape(json.dumps({"play": WORDS["studio_play"], "stop": WORDS["studio_stop"]}, ensure_ascii=False), quote=True)
    text = lambda name: html.escape(WORDS[name], quote=False)
    body = (f'<main class="ui-page" id="listen-lab" data-words="{said}" data-music-design="{config}"{design["root"]}><h1>{html.escape(TITLE, quote=False)}</h1>'
            + design["chooser"] + '<div data-ui-design-workspace>'
            f'<details class="ui-panel listen-preview" data-listen-preview data-ui-design-region="listening" data-ui-design-live>'
            f'<summary{psw_theme.design_label_attrs(WORDS["open"])}>{text("open")}</summary>'
            f'{intro}<div class="fold-tabs">{"".join(sections)}</div><noscript><p>{text("noscript")}</p></noscript></details></div></main>')
    chrome = psw_chrome.chrome_rows_script({"settings": design["settings"]})
    return psw_page.render_document(title=TITLE, trusted_html=body + chrome + _psw_shared.module_script(LISTEN_SCRIPT),
                              css=psw_sources.bundled_css() + LISTEN_CSS + _rm.fold_tabs_css() + design["css"])


@functools.lru_cache(maxsize=1)
def site_files():
    """What write_clips writes, as ``{site path: bytes}`` under media/listen/ (made once per process)."""
    with tempfile.TemporaryDirectory() as tmp:
        write_clips(tmp)
        root = Path(tmp)
        return {SITE_FOLDER + path.relative_to(root).as_posix(): path.read_bytes()
                for path in sorted(root.rglob("*")) if path.is_file()}


def listen_panel(ui):
    """🧰 The 🎧 card's maker (project_pages.py card_parts): its #panel and the files it brings, built with the site."""
    files = site_files()
    document = json.loads(files[SITE_FOLDER + MANIFEST_NAME].decode("utf-8"))
    return {PANEL: listen_document(ui, document), **files}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="directory for the WAV files, clips.json and spectrum/ SVGs (created if needed)",
    )
    args = parser.parse_args(argv)
    path = write_clips(args.output)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
