"""Alerts and footnotes get their styles only in the rich Markdown screens whose documents have them; the editing page also always
carries the badge, tone and captioned-figure styles, since those can be typed into any document."""
import json
import re
from pathlib import Path

import markdown as md
import pysaiyanweboo as ui
import pytest

from scripts.cli_support import rich_markdown as RICH

ROOT = Path(__file__).resolve().parents[1]
ALERT = "> [!NOTE]\n> 注意の本文\n"
FOOTNOTE = "脚注つき[^1]\n\n[^1]: 補足の本文\n"
PAGE = "tools/#better-than-word"


SPAN_CSS = md.span_stylesheet()  # the looks of a word: badge, colors, weight, unit


def _drawn(source):
    return RICH.render_fragment(source, heading_ids=True)


def _page(monkeypatch, tmp_path, source):
    preset = tmp_path / "notation.md"
    preset.write_text(source, encoding="utf-8")
    monkeypatch.setattr(RICH, "SOURCE", str(preset))
    monkeypatch.setattr(RICH, "preset_entries", lambda: ((str(preset), "notation"),))
    return RICH.panel(ui)[PAGE]


def test_only_the_catalogue_draws_an_alert_and_no_document_a_footnote():
    """🗃️ 📝's section of 例の工房 shows every notation, alerts included, so its page carries their styles; no document of the 📚
    draws one, 📗 the handbook included, so none of them gets the CSS."""
    shown = _drawn(RICH.catalogue())
    assert RICH.ALERT_MARK in shown and RICH.FOOTNOTE_MARK not in shown   # a footnote's ids would clash on the site: source only
    assert md.alert_stylesheet() in RICH.notation_css(shown, md)
    for path, text in RICH.preset_documents().items():
        shown = _drawn(text)
        assert RICH.ALERT_MARK not in shown and RICH.FOOTNOTE_MARK not in shown, path
        marked = SPAN_CSS if RICH.SPAN_MARK in shown or RICH.HIGHLIGHT_MARK in shown else ""   # 📐 a document with a unit, or a colored word
        si = RICH.UNIT_SI_SWITCH_CSS if 'class="md-unit-si"' in shown else ""
        cards = md.cards_stylesheet() if 'class="markdown-cards' in shown else ""   # ▦ a document with card rows (📱 the screen samples)
        assert RICH.notation_css(shown, md) == cards + marked + si + (RICH.EQUATION_CSS if 'class="reviewed-equation"' in shown else ""), path


def test_nine_slice_uses_the_same_source_in_the_editor_build_export_and_terminal(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    monkeypatch.setattr(RICH, "_drawn", lambda: {})
    source = '''```toon
frame:
  image: /assets/trim.png
  slice: 8
  markdown: "**確認** 本文"
```
'''
    for shown in (_drawn(source), RICH.preview(source), RICH.preview(source, paged=True)):
        assert "border-image:url(/assets/trim.png) 8 round" in shown
        assert "<strong>確認</strong> 本文" in shown
    assert RICH.render_terminal(source, color=False).strip() == "確認 本文"
    assert RICH.opened_base64("note.md.b64", RICH.saved("markdown", source, None)["base64"]) == source
    refused = RICH.preview(source.replace("/assets/", "//external/"))
    assert "<pre>" in refused and "border-image" not in refused


def test_rich_disclosure_delegates_toon_in_build_preview_and_terminal(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    monkeypatch.setattr(RICH, "_drawn", lambda: {})
    source = md.details("数式の詳細", md.code_block("math:\n  frac[2]: x,2", "toon"))
    for shown in (RICH.render_fragment(source, build_time={}, heading_ids=True),
                  RICH.preview(source), RICH.preview(source, paged=True)):
        detail = shown.split("<details>", 1)[1].split("</details>", 1)[0]
        assert "<summary>数式の詳細</summary>" in detail
        assert "<math" in detail and "<mfrac>" in detail
        assert "language-toon" not in detail and "rich-fence-error" not in detail
    terminal = RICH.render_terminal(source, color=False)
    assert "数式の詳細" in terminal and "x" in terminal and "2" in terminal
    assert "frac[2]" not in terminal and "\x1b" not in terminal
    assert RICH.opened_base64("note.md.b64", RICH.saved("markdown", source, None)["base64"]) == source

    invalid = md.details("不正入力", md.code_block('unknown: "<script>alert(1)</script>"', "toon"))
    refused = RICH.preview(invalid)
    assert "rich-fence-error" in refused and "language-toon" in refused
    assert "<script>" not in refused and "&lt;script&gt;" in refused


def test_an_alert_brings_the_alert_styles_and_nothing_else():
    css = RICH.notation_css(_drawn(ALERT), md)
    assert css.startswith(md.alert_stylesheet()) and css.endswith(RICH.ALERT_THEME_CSS)
    assert ".footnotes" not in css and "sup.footnote-ref" not in css


def test_a_footnote_brings_the_footnote_styles_and_nothing_else():
    css = RICH.notation_css(_drawn(FOOTNOTE), md)
    assert css.startswith(".footnotes {") and css.endswith(RICH.FOOTNOTE_THEME_CSS)
    assert "sup.footnote-ref" in css and ".footnote-backref" in css
    assert ".markdown-alert" not in css and "table {" not in css and "blockquote {" not in css


def test_both_notations_bring_both_styles_once():
    css = RICH.notation_css(_drawn(ALERT + "\n" + FOOTNOTE), md)
    assert css.count(".markdown-alert-title {") == 1 and css.count(".footnotes {") == 1


def test_the_alert_follows_the_page_colors_and_wraps_at_any_width():
    assert "currentColor" in RICH.ALERT_THEME_CSS and "overflow-wrap:anywhere" in RICH.ALERT_THEME_CSS
    assert "var(--ui-border," in RICH.FOOTNOTE_THEME_CSS and "overflow-wrap:anywhere" in RICH.FOOTNOTE_THEME_CSS


@pytest.mark.parametrize("source, has_alert, has_footnote", [
    ("通常の本文だけ\n", False, False), (ALERT, True, False), (FOOTNOTE, False, True), (ALERT + "\n" + FOOTNOTE, True, True),
])
def test_the_screen_carries_the_styles_in_the_page_and_in_the_paged_export(monkeypatch, tmp_path, source, has_alert, has_footnote):
    page = _page(monkeypatch, tmp_path, source)
    config = re.search(r'<script type="application/json" id="rich-markdown-config">(.*?)</script>', page, re.S)[1]
    for text in (page, config):
        assert (".markdown-alert-title {" in text) is has_alert
        assert (RICH.FOOTNOTE_THEME_CSS in text) is has_footnote


BADGE = "[注意]{札 黄}\n"
TONE = "[低]{紫}\n"
FIGURE = "![図](f.png)\nFigure: 説明\n"
QUIET = "{漢字|かんじ} H~2~O x^2^ ++Ctrl++\n\n| a | b |\n|--:|:-:|\n| 1 | 2 |\nTable: 表\n\n*[HTML]: HyperText\n\nHTML\n"


@pytest.mark.parametrize("source", [BADGE, TONE, BADGE + TONE, "==確認==", BADGE + "==確認=="])
def test_a_badge_or_a_tone_brings_the_span_stylesheet_once_and_nothing_else(source):
    css = RICH.notation_css(_drawn(source), md)
    assert css == SPAN_CSS and ".markdown-alert" not in css and ".footnotes" not in css


def test_si_switch_rule_is_only_emitted_for_a_converted_unit_or_the_editor():
    shown = _drawn("時速 60 km/h と 36 km/h")
    assert shown.count('class="md-unit-si"') == 2
    css = RICH.notation_css(shown, md)
    assert css == SPAN_CSS + RICH.UNIT_SI_SWITCH_CSS
    for source in (BADGE, TONE, "水 5 kg", 'コードの `60 km/h`'):
        fragment = _drawn(source)
        assert 'class="md-unit-si"' not in fragment
        assert RICH.UNIT_SI_SWITCH_CSS not in RICH.notation_css(fragment, md)
    assert RICH.notation_css("", md, typed=True).count(RICH.UNIT_SI_SWITCH_CSS) == 1


def test_a_captioned_figure_brings_its_width_rule_and_only_then():
    shown = _drawn(FIGURE)
    assert RICH.FIGURE_MARK in shown
    assert RICH.notation_css(shown, md) == RICH.FIGURE_THEME_CSS and "max-width:100%" in RICH.FIGURE_THEME_CSS
    assert "overflow-wrap:anywhere" in RICH.FIGURE_THEME_CSS
    assert RICH.FIGURE_THEME_CSS.startswith("figure:has(>figcaption)>img{") and "}figure>figcaption{" in RICH.FIGURE_THEME_CSS
    for source in (QUIET, "![図](f.png)\n", "通常の本文\n"):
        assert RICH.notation_css(_drawn(source), md) == "", source


def test_every_notation_style_comes_together_in_a_fixed_order_and_each_once():
    css = RICH.notation_css(_drawn(BADGE + "\n" + FIGURE + "\n" + ALERT + "\n" + FOOTNOTE), md)
    assert css.count(SPAN_CSS) == 1 and css.count(RICH.FIGURE_THEME_CSS) == 1
    assert css.index(".markdown-alert-title {") < css.index(".footnotes {") < css.index(SPAN_CSS) < css.index(RICH.FIGURE_THEME_CSS)


@pytest.mark.parametrize("source", ["通常の本文だけ\n", BADGE, FIGURE, BADGE + "\n" + FIGURE])
def test_the_editing_page_always_carries_the_span_and_figure_styles_in_the_page_and_in_the_paged_export(monkeypatch, tmp_path, source):
    """A badge, a tone or a captioned figure typed in the room is drawn after the build, so these styles do not wait for the build to draw one."""
    page = _page(monkeypatch, tmp_path, source)
    config = json.loads(re.search(r'<script type="application/json" id="rich-markdown-config">(.*?)</script>', page, re.S)[1])
    for css in (re.sub(r"<script\b.*?</script>", "", page, flags=re.S), config["paged_css"]):
        assert css.count(SPAN_CSS) == 1 and ".md-tone-warning" in css
        assert css.count(RICH.FIGURE_THEME_CSS) == 1
        assert css.count(RICH.EQUATION_CSS) == 1
        assert css.count(RICH.UNIT_SI_SWITCH_CSS) == 1


def test_typed_styles_are_added_once_beside_the_alert_and_footnote_styles_that_wait_for_the_build():
    assert RICH.notation_css("", md, typed=True) == SPAN_CSS + RICH.UNIT_SI_SWITCH_CSS + RICH.FIGURE_THEME_CSS + RICH.EQUATION_CSS
    css = RICH.notation_css(_drawn(BADGE + "\n" + FIGURE + "\n" + ALERT), md, typed=True)
    assert css.count(SPAN_CSS) == 1 and css.count(RICH.FIGURE_THEME_CSS) == 1 and css.count(RICH.EQUATION_CSS) == 1 and ".markdown-alert-title {" in css
    assert ".footnotes {" not in css  # alerts and footnotes keep arriving only with a drawing that has them
    assert RICH.notation_css("", md) == ""  # a published page's own CSS still waits for its syntax


TYPED = (
    "# 入力した原稿\n\n"
    "| 項目 | 数値A | 数値B | 説明（とても長い列の見出しがここに入ります） |\n|:--|--:|:-:|:--|\n"
    "| 長い項目名 supercalifragilisticexpialidocious | 1234567890123 | 0.000123456 | 長い日本語の説明文がここに入ります。折り返しを確かめます。 |\n"
    "Table: 幅の広い表のキャプション（とても長いキャプションが折り返されるかを確かめる文章）\n\n"
    "[とても長い名前のバッジラベルが折り返されるかを確かめるための非常に長い文字列]{札 青} [短い]{緑} "
    "[VeryLongBadgeLabelWithoutAnySpacesToTestOverflowWrapAnywhereAtNarrowWidths]{札 赤} [低]{紫}\n\n"
    "{漢字|かんじ}と{長い長い長い長い語|ながいながいながいながいことば}を含む、とても長い日本語の一文がここに入って折り返されます。\n\n"
    "![幅の広い図](wide.svg)\nFigure: 幅1200pxの図の番号付きキャプション\n"
)
WIDE = b'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="200"><rect width="1200" height="200" fill="#9cf"/></svg>'
MEASURE = """() => { const de = document.documentElement, outside = [];
  const scrolls = element => { for (let up = element.parentElement; up; up = up.parentElement) {
    const overflow = getComputedStyle(up).overflowX; if (overflow === 'auto' || overflow === 'scroll') return true; } return false; };
  for (const element of document.querySelectorAll('#rich-markdown-document *')) {
    const box = element.getBoundingClientRect();
    if (box.width && !scrolls(element) && (box.right > de.clientWidth + 0.5 || box.left < -0.5)) outside.push(element.localName);
  }
  const badge = document.querySelector('#rich-markdown-document .md-badge'), figure = document.querySelector('#rich-markdown-document figure>img');
  return {scroll: de.scrollWidth, client: de.clientWidth, outside, figureLoaded: figure.naturalWidth, figureWidth: Math.round(figure.getBoundingClientRect().width),
          badgeBorder: getComputedStyle(badge).borderTopWidth, badgeRadius: getComputedStyle(badge).borderTopLeftRadius,
          captions: document.querySelectorAll('#rich-markdown-document figcaption, #rich-markdown-document caption').length}; }"""


@pytest.mark.parametrize("width", [320, 360])
def test_the_editing_page_styles_typed_notation_and_keeps_it_inside_the_screen_in_chromium(monkeypatch, tmp_path, width):
    """What the room draws for typed text (wide aligned table, long badges, ruby, a captioned image and table) is styled by the
    page's own CSS, though no preset draws a badge or a captioned figure, and does not push the page sideways (iframe srcdoc,
    documentElement.scrollWidth <= clientWidth, element rectangles; a local scroll box is allowed)."""
    sync_api = pytest.importorskip("playwright.sync_api")
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    monkeypatch.setattr(RICH, "_drawn", lambda: {})
    page = _page(monkeypatch, tmp_path, "通常の本文だけ\n")
    assert RICH.FIGURE_MARK not in page and 'class="md-badge' not in page  # nothing in the build drew either
    page = re.sub(r"<script\b.*?<\/script>", "", page, flags=re.S)
    typed = RICH.preview(TYPED)
    assert 'class="md-badge' in typed and RICH.FIGURE_MARK in typed and "<ruby>" in typed and "<caption>" in typed

    def shown(text):
        document = re.sub(r'(<article id="rich-markdown-document">).*?(</article>)', lambda m: m[1] + typed + m[2], text, count=1, flags=re.S)
        return document.replace("<head>", '<head><base href="http://typed.invalid/">', 1)

    with sync_api.sync_playwright() as playwright:
        from btklib import gif_recorder
        try:
            browser = gif_recorder.launch_chromium(playwright)
        except Exception as exc:  # noqa: BLE001 - no browser on this machine
            pytest.skip(f"Chromium is not installed: {exc}")
        context = browser.new_context(viewport={"width": 800, "height": 800})
        context.route("http://typed.invalid/**", lambda route: route.fulfill(status=200, content_type="image/svg+xml", body=WIDE))

        def measure(document):
            tab = context.new_page()
            tab.set_content('<!doctype html><iframe id="f" style="width:%dpx;height:900px;border:0"></iframe>' % width)
            tab.evaluate("html => { document.getElementById('f').srcdoc = html; }", document)
            frame = tab.wait_for_function("() => document.getElementById('f').contentDocument.readyState === 'complete' && document.getElementById('f').contentDocument.querySelector('figure>img')?.complete")
            inner = next(f for f in tab.frames if f != tab.main_frame)
            inner.evaluate("async () => { await document.fonts.ready; await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }")   # ⏳ its fonts and two frames, not a fixed pause
            result = inner.evaluate(MEASURE)
            tab.close()
            return result

        styled = measure(shown(page))
        bare = measure(shown(page.replace(RICH.FIGURE_THEME_CSS, "")))
        browser.close()
    assert styled["client"] == width and styled["figureLoaded"] == 1200 and styled["captions"] == 2
    assert styled["scroll"] <= styled["client"] and styled["outside"] == [], styled
    assert styled["figureWidth"] < width
    assert styled["badgeBorder"] != "0px" and styled["badgeRadius"] != "0px", styled  # the span stylesheet reached the typed badge
    assert bare["scroll"] > bare["client"] and "img" in bare["outside"], bare  # the same page without the figure rule does overflow: the check can fail


def _handbook_math():
    """📗 The handbook's formulas as written: 数式を添える down to the 🌳 one-tag-per-line section's own example."""
    text = RICH.preset_documents()[RICH.SOURCE]
    return text[text.index("\n### 数式を添える\n") + 1:text.index("\n## 🗃️ 図・グラフ")]


def test_the_handbook_writes_its_mathml_one_tag_per_line_and_every_fence_draws():
    """🌳 The handbook's mathml fences are written one tag per line (Ironmate's nested notation, read by PSWB's mathml fence);
    each draws native MathML, none stays code, and the terminal reads the same fences."""
    source = _handbook_math()
    fences = re.findall(r"^```mathml\n(.*?)^```", source, re.M | re.S)
    assert len(fences) == 6 and sum(not body.lstrip().startswith("<") for body in fences) == 5   # 数式を添える is a formula line; 長い数式 keeps raw tags
    shown = _drawn(source)
    maths = re.findall(r"<math\b.*?</math>", shown, re.S)
    assert len(maths) == 6 and "language-mathml" not in shown          # the markdown fence that shows the source is not drawn
    assert "<mfrac><mrow><mi>a</mi><mo>+</mo><mi>b</mi></mrow><mrow><mi>c</mi><mo>+</mo><mi>d</mi></mrow></mfrac>" in shown
    assert shown.count("<mtd><mn>") == 6 and shown.count("<mtr>") == 2
    assert "<msub><mi>β</mi><mn>1</mn></msub><mo>=</mo>" in shown
    assert "β₁ = E − V + C" in RICH.render_terminal(source, color=False)


def test_the_handbook_formulas_written_one_tag_per_line_lay_out_in_chromium():
    """🌳 In Chromium each formula written one tag per line has a box, a fraction's numerator stands above its denominator and
    the matrix is 2 × 3. The walk through the formulas goes to test-results/rich-markdown as
    nested-mathml-<UTC>.gif."""
    sync_api = pytest.importorskip("playwright.sync_api")
    from btklib import gif_recorder
    shown = _drawn(_handbook_math())
    with sync_api.sync_playwright() as playwright:
        try:
            browser = gif_recorder.launch_chromium(playwright)
        except Exception as exc:  # noqa: BLE001 - no browser on this machine
            pytest.skip(f"Chromium is not installed: {exc}")
        page = browser.new_page(viewport={"width": 480, "height": 360})
        page.set_content('<!doctype html><meta charset="utf-8"><body style="font:16px Meiryo,sans-serif;margin:16px">'
                         + shown + "</body>")
        boxes = page.evaluate("""() => [...document.querySelectorAll('math')].map(m => { const r = m.getBoundingClientRect();
            return {w: r.width, h: r.height}; })""")
        fraction = page.evaluate("""() => { const f = document.querySelector('mfrac');
            const [top, bottom] = [...f.children].map(c => c.getBoundingClientRect()); return top.bottom <= bottom.top + 1; }""")
        cells = page.evaluate("() => [...document.querySelectorAll('mtr')].map(r => r.querySelectorAll('mtd').length)")
        cam = gif_recorder.GifCamera(page)
        for index in range(len(boxes)):
            page.locator("math").nth(index).scroll_into_view_if_needed()
            page.locator("math").nth(index).evaluate("m => m.style.outline = '2px solid #2563eb'")
            cam.hold(400)
        browser.close()
    assert len(boxes) == 6 and all(box["w"] > 0 and box["h"] > 0 for box in boxes), boxes
    assert fraction and cells == [3, 3]
    target = gif_recorder.gif_targets(ROOT / "test-results/rich-markdown", ["nested-mathml"], run_details=["timestamp"])
    target["nested-mathml"].write_bytes(gif_recorder.encode_gif(cam.shots, width=480))


def test_native_toon_table_and_markdown_share_highlights_and_units():
    text = RICH.catalogue()
    match = re.search(r"^```toon\n(blocks\[1\]:\n  - type: table\n    headers\[2\]: 量,値\n.*?^)```$", text, re.M | re.S)
    assert match, "the catalogue carries a native TOON table example"
    source = "```toon\n" + match[1] + "```\n"
    rows = RICH._toon().parse_toon(match[1])["blocks"][0]["rows"]
    assert rows == [["[圧力]{青 太字}", "[101325 Pa]{黄 マーカー}"],
                    ["周波数", "==261.63 Hz=="], ["時間", "[0.5 s]{緑 マーカー}"]]
    markdown = "| 量 | 値 |\n|---|---|\n" + "".join("| " + " | ".join(row) + " |\n" for row in rows)
    for given in (source, markdown):
        shown = RICH.render_fragment(given, build_time={})
        assert "<table" in shown and "language-toon" not in shown
        assert '<span class="md-tone-info md-bold">圧力</span>' in shown
        assert '<span class="md-tone-warning md-marker">101325 <span class="md-unit">Pa</span>' in shown
        assert '<mark>261.63 <span class="md-unit">Hz</span>' in shown
        assert '<span class="md-tone-success md-marker">0.5 <span class="md-unit">s</span>' in shown
        assert RICH.notation_css(shown, md).count(SPAN_CSS) == 1
        plain = RICH.render_terminal(given, color=False, width=80)
        assert all(value in plain for value in ("101325 Pa", "261.63 Hz", "0.5 s"))
        assert "\x1b" not in plain and "{黄 マーカー}" not in plain
        colored = RICH.render_terminal(given, color=True, width=80)
        assert all("\x1b[1;38;5;30m" + unit in colored for unit in ("Pa", "Hz", "s"))
    assert RICH.notation_css(_drawn("`==確認==`"), md) == ""
    assert RICH.notation_css(_drawn("[文]{style=evil}"), md) == ""
    hostile = _drawn("[<img src=x onerror=x>]{黄 マーカー}")
    assert "<img" not in hostile and "&lt;img" in hostile


def test_uncached_toon_text_and_table_in_live_editor_are_safe_and_shared(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    monkeypatch.setattr(RICH, "_drawn", lambda: {})
    source = """```toon
blocks[2]:
  - type: text
    text: "[確認]{赤 太字}"
  - type: table
    headers[2]: 量,値
    rows[2]:
      - [2]: 圧力,"[101325 Pa]{黄 マーカー}"
      - [2]: 周波数,"==261.63 Hz=="
```
"""
    expected = RICH.render_fragment(source, build_time={}, heading_ids=True)
    live = RICH.preview(source)
    assert expected == live
    assert '<span class="md-tone-danger md-bold">確認</span>' in live
    assert '<span class="md-tone-warning md-marker">101325 <span class="md-unit">Pa</span>' in live
    assert '<mark>261.63 <span class="md-unit">Hz</span>' in live
    assert '<span class="md-tone-warning md-marker">123456 <span class="md-unit">Pa</span>' in RICH.preview(source.replace("101325", "123456"))
    assert '<mark>261.63 <span class="md-unit">Hz</span>' in RICH.preview(source, paged=True)
    hostile = RICH.preview(source.replace("[確認]{赤 太字}",
                           '<iframe src=x>[外部](https://example.invalid) ![画像](https://example.invalid/x.png)'))
    assert "&lt;iframe" in hostile and "<iframe" not in hostile
    # Links and image syntax in editable native prose are words, no operation or fetch.
    assert "外部" in hostile and "画像" in hostile and "example.invalid" not in hostile
    assert "<a " not in hostile and "<img" not in hostile
    for bad in ("search", "screen", "params", "image", "tool-screen"):
        refused = RICH.preview(source.replace("type: text", f"type: {bad}"))
        assert "本文（text）と表（table）のみ対応" in refused
        assert "rich-fence-error" in refused and "language-toon" in refused
        assert '<table' not in refused
