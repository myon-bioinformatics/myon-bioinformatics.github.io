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


def _panel(ui, app, make):
    """🧰 The view of ``app``: its manuscript's title as the one h1, the provider's demo (``make(title, words)``), its noscript words."""
    rich = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))
    manuscript = rich["read"](f"docs/site.md#{app}")
    title, words, _ = rich["app_words"](manuscript, app)
    panel_id = app + "-panel"
    design = rich["app_design"](ui, manuscript, app, ["head", "stage", "controls"],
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

    def make(title, _words):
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
        return demo[:start] + '<h2 class="psw-title" data-psw-title>' + demo[start + len(heading):end] + "</h2>" + demo[end + 5:]

    return _panel(ui, "pyramid-sort-wave", make)


def tetris_panel(ui):
    """🧰 The 🧱 card's maker: PSWB replays the FFSS tetris-board/v1 record vendored at vendor/."""
    import json
    from pswlib.tetris_board import tetris_board_html

    def make(title, _words):
        # 🧱 FFSS records the frames; the Canvas only draws them and loops.
        trace = json.loads((ROOT / "vendor/tetris-board-trace.json").read_text(encoding="utf-8"))
        demo = tetris_board_html(title=title, element_id="tetris-board-demo", trace=trace, design=True)
        heading = '<h1 class="tb-title" data-tb-title>'
        if demo.count(heading) != 1:
            raise ValueError("PySaiyanWeBoo's tetris_board_html changed its board heading")
        start = demo.index(heading)
        end = demo.index("</h1>", start)
        return demo[:start] + '<h2 class="tb-title" data-tb-title>' + demo[start + len(heading):end] + "</h2>" + demo[end + 5:]

    return _panel(ui, "tetris-board", make)


def etch_panel(ui):
    """🧰 The ✏️ card's maker: PSWB's 2-dial Etch A Sketch (FFSS's backlash / clamp / shake model, live in the browser)."""
    from pswlib.etch_sketch_ui import etch_sketch_html

    def make(title, words):
        # 📐 multiples of 8; 🔤 PSWB's UI_FONT by default; 🌐 the manuscript's icons and words (PSWB escapes them)
        return etch_sketch_html(title=title, element_id="etch-sketch-demo", width=480, height=320, design=True,
                                words={name: words[name] for name in
                                       ("shake", "sensor", "dial_x", "dial_y", "horizontal", "vertical")})

    return _panel(ui, "etch-sketch", make)
