"""🧰 PySaiyanWeBoo's Canvas demos, each hosted as a 🧰 Tools panel: 🔺 Pyramid Sort Wave (#607), 🧱 Tetris-style board, and ✏️ Etch A Sketch (#685).

Each demo is its canonical owner's module (``pswlib.pyramid_sort_wave.pyramid_sort_wave_html``, PySaiyanWeBoo #552/#568,
replaying the sort traces of FFSS's ``pyramid_sort_wave_ffss.run_experiment`` vendored at ``vendor/`` (#684);
``pswlib.etch_sketch_ui.etch_sketch_html``, PySaiyanWeBoo #553); this site only places it on the one screen, with its
manuscript (``docs/site.md#<id>``) around it linking the owner repositories. No sorting, dial or powder logic is
duplicated here.
"""
import dataclasses
import html
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _say(demo, swaps):
    """🔤 The provider's fixed English, each found exactly once, in the manuscript's words; a changed provider fails loudly."""
    for before, after in swaps:
        if demo.count(before) != 1:
            raise ValueError(f"PySaiyanWeBoo changed its text {before!r}")
        demo = demo.replace(before, after)
    return demo


def _js(word, **slots):
    """🔤 A manuscript word inside the provider's JS template literal: its {slots} become ${...}; nothing else is code."""
    if any(c in word for c in "`$\\<"):
        raise ValueError(f"a word shown from JS has no ` $ \\ <: {word!r}")
    return word.format(**{name: "${" + code + "}" for name, code in slots.items()})


def _labels(ui, words, buttons):
    """🔤 Each provider button's fixed English label (its design attributes and text) as the manuscript's word."""
    return [(f"{ui.design_label_attrs(english)}>{english.split(' ', 1)[1]}</button>",
             f"{ui.design_label_attrs(words[name])}>{html.escape(words[name], quote=False)}</button>") for name, english in buttons]


def _panel(ui, app, make, regions=("head", "stage", "controls")):
    """🧰 The view of ``app``: its manuscript's title as the one h1, the provider's demo (``make(title, words)``), its noscript words;
    ``regions``: the demo's head, stage and controls in the order ``make`` leaves them (the default design keeps it)."""
    rich = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))
    manuscript = rich["read"](f"docs/site.md#{app}")
    title, words, _ = rich["app_words"](manuscript, app)
    panel_id = app + "-panel"
    design = rich["app_design"](ui, manuscript, app, list(regions),
                                movable=() if app == "etch-sketch" else ("controls",),
                                variables=("--ui-game-control-gap", "--ui-game-control-padding", "--ui-game-status-size"))
    body = (
        f'<main class="ui-page" id="{panel_id}"{design["root"]}><h1>{html.escape(title, quote=False)}</h1>'
        + design["chooser"]
        + make(title, words)
        + f'<noscript><p>{html.escape(words["noscript"], quote=False)}</p></noscript></main>'
    )
    page = ui.render_document(title=title, trusted_html=body + ui.chrome_rows_script({"settings": design["settings"]}),
                              css=ui.bundled_css() + design["css"])
    return ui.add_part(page, {"js": rich["document_design_js"](design, panel_id)})


def pyramid_panel(ui):
    """🧰 The 🔺 card's maker (project_pages.py card_parts): its #panel of the one screen."""
    from pswlib.pyramid_sort_wave import pyramid_sort_wave_html

    def make(title, words):
        # 🌊 FFSS sorts at build time (its defaults: 280 bars, seed 42, Bogo capped at 1000); the Canvas only replays them.
        ffss = runpy.run_path(str(ROOT / "vendor/pyramid_sort_wave_ffss.py"))   # 📦 vendor.lock.json pins it
        traces = [dataclasses.asdict(trace) for trace in ffss["run_experiment"]()]
        # 🔤 PSWB draws it in its own UI_FONT (Meiryo first, as the Pages font check asks); nothing restated here
        demo = pyramid_sort_wave_html(title=title, element_id="pyramid-sort-wave-demo", traces=traces, design=True)
        # 🔢 The view's h1 is its title; the module's algorithm name is a heading under it (#620: one h1 per view).
        heading = '<h1 class="psw-title" data-psw-title>'
        if demo.count(heading) != 1:
            raise ValueError("PySaiyanWeBoo's pyramid_sort_wave_html changed its algorithm heading")
        start = demo.index(heading)
        end = demo.index("</h1>", start)
        demo = demo[:start] + '<h2 class="psw-title" data-psw-title>' + demo[start + len(heading):end] + "</h2>" + demo[end + 5:]
        # 🔤 Japanese, emoji-first (#808): the static controls, then the replay's status lines in its script
        bars = traces[0]["bar_count"]
        say = lambda name, **slots: html.escape(words[name].format(**slots), quote=True)
        demo = _say(demo, (
            *_labels(ui, words, (("play", "▶️ Play / Restart"), ("next", "⏭️ Next"), ("wave", "🌊 Wave Sweep"))),
            ('<label class="psw-speed">Speed ', f'<label class="psw-speed">{say("speed")} '),
            ('aria-label="Algorithm"', f'aria-label="{say("algorithm")}"'),
            ('aria-label="Controls"', f'aria-label="{say("controls")}"'),
            (">0 operations</p>", f">{say('ops', n=0)}</p>"),
            (f"Shape: Pyramid · {bars} bars · shuffled start</p>", f"{say('status', n=bars)}</p>"),
            ("`${op.toLocaleString()} operations`", f"`{_js(words['ops'], n='op.toLocaleString()')}`"),
            ("`${trace.operations.toLocaleString()} operations`", f"`{_js(words['ops'], n='trace.operations.toLocaleString()')}`"),
            ("`Capped cleanly at ${trace.step_cap} — ${trace.name} never finished`",
             f"`{_js(words['capped'], n='trace.step_cap', name='trace.name')}`"),
            ('statusLabel.textContent = "Complete";', f"statusLabel.textContent = `{_js(words['done'])}`;"),
            ('statusLabel.textContent = "Sorted — running white wave sweep";', f"statusLabel.textContent = `{_js(words['sorted'])}`;"),
            ('statusLabel.textContent = "Completion wave sweep";', f"statusLabel.textContent = `{_js(words['sweep'])}`;"),
            ('opsLabel.textContent = "0 operations";', f"opsLabel.textContent = `{_js(words['ops'], n='0')}`;"),
            ("`Shape: Pyramid · ${N} bars · shuffled start`", f"`{_js(words['status'], n='N')}`"),
            # 🎛️ the controls sit under the algorithm's name, above the tall pyramid, so they show at 1280×937 too (#810)
            ("</style>", "#pyramid-sort-wave-demo .psw-controls{margin-block:0 16px}</style>"),
        ))
        start = demo.index('<section class="psw-controls"')
        end = demo.index("</section>", start) + len("</section>")
        controls, demo = demo[start:end], demo[:start] + demo[end:]
        stage = '<div class="psw-stage"'
        if demo.count(stage) != 1:
            raise ValueError("PySaiyanWeBoo's pyramid_sort_wave_html changed its stage")
        return demo.replace(stage, controls + stage, 1)

    return _panel(ui, "pyramid-sort-wave", make, ("head", "controls", "stage"))


def tetris_panel(ui):
    """🧰 The 🧱 card's maker: PSWB replays the FFSS tetris-board/v1 record vendored at vendor/."""
    import json
    from pswlib.tetris_board import tetris_board_html

    def make(title, words):
        # 🧱 FFSS records the frames; the Canvas only draws them and loops.
        trace = json.loads((ROOT / "vendor/tetris-board-trace.json").read_text(encoding="utf-8"))
        demo = tetris_board_html(title=title, element_id="tetris-board-demo", trace=trace, design=True)
        say = lambda name: html.escape(words[name], quote=True)
        return _say(demo, (
            # 🔢 the view's h1 is the title already: the board repeats no second one (#807)
            (f'<h1 class="tb-title" data-tb-title>{html.escape(title, quote=True)}</h1>', ""),
            *_labels(ui, words, (("play", "▶️ Play / Pause"), ("restart", "↩️ Restart"))),
            ('<label class="tb-speed">Speed ', f'<label class="tb-speed">{say("speed")} '),
            ('aria-label="Controls"', f'aria-label="{say("controls")}"'),
            # 🧱 the whole board and its controls fit above the fixed 🚪 footer (#810): the canvas keeps its 1:2 cells
            ("</style>", "#tetris-board-demo .tb-head:empty{display:none}#tetris-board-demo canvas{width:auto;max-width:100%;"
                         "max-height:max(256px,100dvh - 464px);margin-inline:auto}</style>"),
        ))

    return _panel(ui, "tetris-board", make)


def etch_panel(ui):
    """🧰 The ✏️ card's maker: PSWB's 2-dial Etch A Sketch (FFSS's backlash / clamp / shake model, live in the browser)."""
    from pswlib.etch_sketch_ui import etch_sketch_html

    def make(title, words):
        # 📐 multiples of 8; 🔤 PSWB's UI_FONT by default; 🌐 the manuscript's icons and words (PSWB escapes them)
        demo = etch_sketch_html(title=title, element_id="etch-sketch-demo", width=480, height=320, design=True,
                                words={name: words[name] for name in
                                       ("shake", "sensor", "dial_x", "dial_y", "horizontal", "vertical")})
        return _say(demo, (
            # 🔢 the view's h1 is the title already: the red frame repeats no second one (#807)
            (f"<strong>{html.escape(title, quote=True)}</strong>", ""),
            ('<button type="button" class="es-btn es-motion"',
             f'<button type="button" class="es-btn es-motion" title="{html.escape(words["sensor_hint"], quote=True)}"'),
            ("</style>", "#etch-sketch-demo .es-head{justify-content:flex-end}</style>"),
        ))

    return _panel(ui, "etch-sketch", make)
