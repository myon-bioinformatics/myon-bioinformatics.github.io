"""🔺 Pyramid Sort Wave public demo (#607): PySaiyanWeBoo's Canvas UI, hosted as a 🧰 Tools panel.

The sorting visualization itself is the canonical owner's module
(``pswlib.pyramid_sort_wave.pyramid_sort_wave_html``, PySaiyanWeBoo #552);
this site only places it on the one screen, with its manuscript
(``docs/site.md#pyramid-sort-wave``) around it linking the owner
repositories. No sorting logic is duplicated here.
"""
import html
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/site.md#pyramid-sort-wave"


def pyramid_panel(ui):
    """🧰 The 🔺 card's maker (project_pages.py card_parts): its #panel of the one screen."""
    from pswlib.pyramid_sort_wave import pyramid_sort_wave_html

    rich = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))
    title, words, _ = rich["app_words"](rich["read"](SOURCE), "pyramid-sort-wave")
    # 🔤 This site asks for Meiryo first on every page (the Pages font check);
    # the module's own stack is the one declaration restated here.
    demo = pyramid_sort_wave_html(title=title, element_id="pyramid-sort-wave-demo").replace(
        'font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif',
        "font-family:Meiryo,メイリオ,sans-serif")
    # 🔢 The view's h1 is its title below; the module's algorithm name is a heading under it (#620: one h1 per view).
    heading = '<h1 class="psw-title" data-psw-title>'
    if demo.count(heading) != 1:
        raise ValueError("PySaiyanWeBoo's pyramid_sort_wave_html changed its algorithm heading")
    start = demo.index(heading)
    end = demo.index("</h1>", start)
    demo = demo[:start] + '<h2 class="psw-title" data-psw-title>' + demo[start + len(heading):end] + "</h2>" + demo[end + 5:]
    body = (
        f'<main class="ui-page"><h1>{html.escape(title, quote=False)}</h1>'
        + demo
        + f'<noscript><p>{html.escape(words["noscript"], quote=False)}</p></noscript></main>'
    )
    return ui.render_document(title=title, trusted_html=body, css=ui.bundled_css())
