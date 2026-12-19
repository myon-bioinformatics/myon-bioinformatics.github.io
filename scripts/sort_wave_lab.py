"""🧰 PySaiyanWeBoo's Canvas demos, each hosted as a 🧰 Tools panel: 🔺 Pyramid Sort Wave (#607) and ✏️ Etch A Sketch (#685).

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


def _swap(demo, old, new):
    """🔁 One provider string replaced, or a loud error when the provider changed it (the page never drifts silently)."""
    if demo.count(old) != 1:
        raise ValueError(f"PySaiyanWeBoo's demo no longer holds {old!r} exactly once")
    return demo.replace(old, new)


def _panel(ui, app, make):
    """🧰 The view of ``app``: its manuscript's title as the one h1, the provider's demo (``make(title, words)``), its noscript words."""
    rich = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))
    title, words, _ = rich["app_words"](rich["read"](f"docs/site.md#{app}"), app)
    body = (
        f'<main class="ui-page"><h1>{html.escape(title, quote=False)}</h1>'
        + make(title, words)
        + f'<noscript><p>{html.escape(words["noscript"], quote=False)}</p></noscript></main>'
    )
    return ui.render_document(title=title, trusted_html=body, css=ui.bundled_css())


def pyramid_panel(ui):
    """🧰 The 🔺 card's maker (project_pages.py card_parts): its #panel of the one screen."""
    from pswlib.pyramid_sort_wave import pyramid_sort_wave_html

    def make(title, _words):
        # 🌊 FFSS sorts at build time (its defaults: 280 bars, seed 42, Bogo capped at 1000); the Canvas only replays them.
        ffss = runpy.run_path(str(ROOT / "vendor/pyramid_sort_wave_ffss.py"))   # 📦 vendor.lock.json pins it
        traces = [dataclasses.asdict(trace) for trace in ffss["run_experiment"]()]
        # 🔤 This site asks for Meiryo first on every page (the Pages font check);
        # the module's own stack is the one declaration restated here.
        demo = pyramid_sort_wave_html(title=title, element_id="pyramid-sort-wave-demo", traces=traces).replace(
            'font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif',
            "font-family:Meiryo,メイリオ,sans-serif")
        # 🔢 The view's h1 is its title; the module's algorithm name is a heading under it (#620: one h1 per view).
        heading = '<h1 class="psw-title" data-psw-title>'
        if demo.count(heading) != 1:
            raise ValueError("PySaiyanWeBoo's pyramid_sort_wave_html changed its algorithm heading")
        start = demo.index(heading)
        end = demo.index("</h1>", start)
        return demo[:start] + '<h2 class="psw-title" data-psw-title>' + demo[start + len(heading):end] + "</h2>" + demo[end + 5:]

    return _panel(ui, "pyramid-sort-wave", make)


def etch_panel(ui):
    """🧰 The ✏️ card's maker: PSWB's 2-dial Etch A Sketch (FFSS's backlash / clamp / shake model, live in the browser)."""
    from pswlib.etch_sketch_ui import etch_sketch_html

    def make(title, words):
        demo = etch_sketch_html(title=title, element_id="etch-sketch-demo", width=480, height=320)   # 📐 multiples of 8
        demo = _swap(demo, "font-family:system-ui,sans-serif", "font-family:Meiryo,メイリオ,sans-serif")   # 🔤 Meiryo first
        for english, name in ((">Shake<", "shake"), (">Sensor<", "sensor"), (">X<", "dial_x"), (">Y<", "dial_y")):
            demo = _swap(demo, english, f">{html.escape(words[name], quote=False)}<")   # 🌐 the manuscript's icons and words
        return demo

    return _panel(ui, "etch-sketch", make)
