#!/usr/bin/env python3
"""🎧 聴き比べ用の短い試験音を、ピンした計算モジュールで作る（8 kHz・16 bit・モノラル）。

正弦波・メジャーコード・シード固定のノイズ・前後を無音で挟んだトーンの 4 種を、それぞれ
無加工と lowpass（800 Hz）/ highpass（2000 Hz）/ bandpass（440 Hz）で書き出す（RBJ の biquad）。
WAV と clips.json は --output（省略時は media/listen/）へ。WAV は git に入れない。

スペクトルは n_fft=256 の 1 枚（129 ビン）。x は Hz（k * rate / n_fft、0 からナイキストまで）。
y は窓付き DFT 振幅 |X[k]| の 20*log10（単位 dB）。-120 dB 未満（無音のビンを含む）は null。
NaN や inf は出さない（json.dumps(..., allow_nan=False) で書き出す）。

スペクトルの静止画は vendor/dragowing/dragowing.py（DRAgoWing、vendor.lock.json でピン）の series_figure を
plotly_min の SVG にして spectrum/<id>-light.svg と spectrum/<id>-dark.svg に書く（パネルはサイトのテーマ、なければ OS に合わせる）。文字・線と背景のコントラストは 4.5 以上。
null の y は線を切る（null をはさむ区間ごとに別の線にする）。🧰 Tools の 🎧 カード（listen_panel）はビルド時に同じものを作る。
🎵 本番では既存の作曲スタジオを先に表示し、その下に試聴欄を置く。
🎧 「試聴する」は同じ画面でプレイヤーを展開し、閉じると再生を停止する。

計算は vendor/sakanalytics.py に任せ、NumPy は使わない。
"""
from __future__ import annotations

import argparse
import functools
import html
import importlib.util
import json
import math
import random
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("portfolio_sakanalytics", _ROOT / "vendor" / "sakanalytics.py")
sak = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sak)
# 🐉 DRAgoWing の図（series_figure → figure_svg / write_svg）。plotly_min はその隣の vendor/tools/stdlib_min/ から読む。
_DW_SPEC = importlib.util.spec_from_file_location("portfolio_dragowing", _ROOT / "vendor" / "dragowing" / "dragowing.py")
dw = importlib.util.module_from_spec(_DW_SPEC)
_DW_SPEC.loader.exec_module(dw)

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
SPECTRUM_DIR = "spectrum"
SVG_WIDTH = 480
SVG_HEIGHT = 320
SVG_FONT_SIZE = 15
# 🌗 ライトとダーク。文字（ink）と線（line）は背景に対して WCAG のコントラスト比 4.5 以上（テストで確かめる）。
# グリッドとゼロ線は描かない（背景に近い色の線を残さない）。
THEMES = {
    "light": {"background": "#ffffff", "ink": "#1f2328", "line": "#0550ae"},
    "dark": {"background": "#0d1117", "ink": "#e6edf3", "line": "#58a6ff"},
}
MIN_CONTRAST = 4.5
SITE_FOLDER = "media/listen/"   # the site's copy, beside tools/ (the panel is built for tools/)
PANEL = "tools/#listen"
SOURCE_LABELS = {
    "sine": "〰️ 正弦波（440 Hz）",
    "chord": "🎹 A メジャーコード",
    "noise": "🌫️ ノイズ（シード固定）",
    "padded": "🔇 前後が無音の 440 Hz",
}
FILTER_LABELS = {"none": "無加工", "lowpass": "LPF", "highpass": "HPF", "bandpass": "BPF"}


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


def _luminance(color):
    """WCAG 2 relative luminance of ``#rrggbb``."""
    channels = [int(color[index:index + 2], 16) / 255.0 for index in (1, 3, 5)]
    linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(first, second):
    """WCAG 2 contrast ratio of two ``#rrggbb`` colours (1 to 21)."""
    light, dark = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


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

    plotly_min joins the points on either side of a None, so each stretch between Nones is its own trace (same colour, no
    legend; a stretch of one point is a dot). With no point at all, the axes are still drawn from x alone (y is empty)."""
    colors = THEMES[theme]
    spec = dw.series_figure(x, y, name=title, title=title, x_title="周波数（Hz）", y_title="振幅（dB）", mode="lines")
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
        sak.write_wav(output / entry["wav"], samples, rate=RATE, sampwidth=SAMPWIDTH)
        public.append(entry)
    document = build_document(public)
    path = output / MANIFEST_NAME
    path.write_text(render_json(document), encoding="utf-8")
    write_spectra(output, document)
    return path


# ── 🎧 The 🧰 Tools card's #panel (front_page.py PORTAL ``listen``): built with the site, from the files above ──

def number_text(value):
    """A number as it is (no rounding): whole floats without ``.0``, others by repr."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return repr(value)


def value_text(value, unit):
    """A metric with its unit; ``null`` in clips.json (a silent clip's peak / rms) says so."""
    if value is None:
        return "—（null）"
    return f"{number_text(value)} {unit}"


def silence_text(silence, rate):
    if not silence:
        return "なし"
    return "、".join(f"{item['start']}–{item['end']} フレーム（{number_text(item['start'] / rate)}–{number_text(item['end'] / rate)} s）"
                    for item in silence)


def filter_text(clip):
    label = FILTER_LABELS[clip["filter"]]
    if clip["filter_cutoff_hz"] is None:
        return label
    return f"{label}（{number_text(clip['filter_cutoff_hz'])} Hz）"


def clip_html(clip, rate, base):
    key = html.escape(clip["id"], quote=True)
    label = html.escape(filter_text(clip), quote=False)
    rows = (("主周波数", value_text(clip["dominant_frequency_hz"], "Hz")),
            ("peak", value_text(clip["peak_dbfs"], "dBFS")),
            ("rms", value_text(clip["rms_dbfs"], "dBFS")),
            ("無音区間", silence_text(clip["silence"], rate)))
    facts = "".join(f"<dt>{name}</dt><dd>{html.escape(text, quote=False)}</dd>" for name, text in rows)
    dark, light = (html.escape(base + spectrum_name(clip["id"], theme), quote=True) for theme in ("dark", "light"))
    return (f'<article class="listen-clip" data-clip="{key}"><h4>{label}</h4>'
            f'<audio preload="none" src="{html.escape(base + clip["wav"], quote=True)}"></audio>'
            f'<button type="button" class="ui-button" data-play aria-pressed="false">▶ 再生</button>'
            f'<dl>{facts}</dl>'
            f'<picture><source media="{DARK_MEDIA}" srcset="{dark}">'
            f'<img src="{light}" alt="{key} のスペクトル（Hz と dB）" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" loading="lazy"></picture>'
            '</article>')


LISTEN_CSS = (".listen-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(18rem,100%),1fr));gap:1rem}"
              ".listen-clip img{max-width:100%;height:auto}.listen-clip dl{display:grid;grid-template-columns:auto 1fr;gap:0 .75rem}"
              ".listen-clip dd{margin:0}.listen-preview summary{cursor:pointer;font-weight:600}")
# ▶ only on a click: nothing plays by itself (no autoplay, preload="none"); one sound at a time, from its start.
# 🌗 The spectra follow the site's ⚙️ 🎨 (pswb-theme: bindTheme marks body data-ui-theme-chosen): a dark background shows the dark
# SVG, a light one the light SVG (WCAG luminance of the body's background, below 0.18 is dark). With no theme chosen, or a
# background that cannot be read, <source media> stays prefers-color-scheme (also what a page without JavaScript gets).
DARK_MEDIA = "(prefers-color-scheme: dark)"
LISTEN_SCRIPT = """const root = document.getElementById('listen-lab');
if (root && !root.dataset.bound) {
  root.dataset.bound = 'true';
  const chosenScheme = () => {
    const body = document.body;
    if (!body.dataset.uiThemeChosen) return '';
    const rgba = (getComputedStyle(body).backgroundColor.match(/[\\d.]+/g) || []).map(Number);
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
  const clips = [...root.querySelectorAll('[data-clip]')].map(clip => [clip.querySelector('audio'), clip.querySelector('[data-play]')]);
  for (const [audio, button] of clips) {
    const idle = () => { button.textContent = '▶ 再生'; button.setAttribute('aria-pressed', 'false'); };
    audio.addEventListener('pause', idle);
    audio.addEventListener('ended', idle);
    audio.addEventListener('play', () => { button.textContent = '⏹ 停止'; button.setAttribute('aria-pressed', 'true'); });
    button.addEventListener('click', () => {
      if (!audio.paused) { audio.pause(); return; }
      for (const [other] of clips) if (other !== audio) other.pause();
      audio.currentTime = 0;
      audio.play().catch(idle);
    });
  }
  const pauseClips = () => { for (const [audio] of clips) audio.pause(); };
  const preview = root.querySelector('[data-listen-preview]');
  preview.addEventListener('toggle', () => { if (!preview.open) pauseClips(); });
  const tools = root.closest('#browser-tools');
  const view = root.closest('[data-ui-view]');
  if (view) new MutationObserver(() => {
    if (view.hidden) {
      pauseClips();
      preview.open = false;
      document.dispatchEvent(new Event('studio-audio-stop'));
    }
  }).observe(view, {attributes: true, attributeFilter: ['hidden']});
  if (tools) {
    const studio = tools.querySelector('iframe');
    const music = document.getElementById('listen');
    const toolsTitle = studio.title;
    const door = document.querySelector('[data-door-select]');
    const entry = door && [...door.options].find(option => option.value.endsWith('#listen'));
    if (entry) entry.value = entry.value.replace(/#listen$/, '#composition');
    const route = () => {
      root.hidden = location.hash.slice(1).split('?')[0] !== 'composition';
      studio.title = root.hidden ? toolsTitle : music.dataset.title;
      if (root.hidden) {
        pauseClips();
        preview.open = false;
        if (location.hash === '#browser-tools' && studio.contentWindow.location.hash === '#composition') {
          studio.contentWindow.location.replace('about:srcdoc#');
        }
      } else {
        document.title = music.dataset.title;
        if (entry) door.value = entry.value;
      }
    };
    addEventListener('hashchange', route);
    route();
  }
}
"""


def listen_document(ui, document, base="../" + SITE_FOLDER):
    """The panel: each source, its four versions with ▶ (a click plays it), what clips.json says of it and its spectrum."""
    rate = document["rate"]
    sections = []
    for source in SOURCES:
        clips = "".join(clip_html(clip, rate, base) for clip in document["clips"] if clip["source"] == source)
        sections.append(f'<section aria-labelledby="listen-{source}"><h3 id="listen-{source}">'
                        f'{html.escape(SOURCE_LABELS[source], quote=False)}</h3><div class="listen-grid">{clips}</div></section>')
    intro = (f"<p>{rate} Hz・16 bit・モノラルの短い試験音を、無加工と LPF・HPF・BPF で聴き比べます。"
             "▶ を押したときだけ鳴ります。数値は clips.json（SakAnalytics で計算）のまま、スペクトルは DRAgoWing の図です。</p>")
    body = (f'<main class="ui-page" id="listen-lab"><h1>🎵 音楽工房</h1>'
            '<details class="ui-panel listen-preview" data-listen-preview><summary>🎧 試聴する</summary>'
            f'{intro}{"".join(sections)}<noscript><p>▶ の再生には JavaScript が必要です。</p></noscript></details></main>')
    return ui.render_document(title="🎵 音楽工房", trusted_html=body + ui.module_script(LISTEN_SCRIPT), css=ui.bundled_css() + LISTEN_CSS)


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
        help="directory for the WAV files and clips.json (created if needed)",
    )
    args = parser.parse_args(argv)
    path = write_clips(args.output)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
