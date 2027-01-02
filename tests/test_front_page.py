"""🧬 The front page in a real browser: catalog, search and topics, display modes, colour themes, brand.

The page is built by scripts/front_page.py; its catalog rules and notations are checked without a browser in
tests/test_site.py. These tests drive Chromium (Python Playwright, the ``browser`` dependency group) against the staged
site, the source tree plus the generated files, exactly as Pages serves it.
"""

import base64
import urllib.parse
import json
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect
from btk import serve_static
from btklib import gif_recorder
from btklib.ui_contracts import capture_native_controls, compare_native_controls
from scripts.cli_support import load_module, rich_markdown

ROOT = Path(__file__).resolve().parents[1]
SITE_READ = rich_markdown.read   # 📄 a page of docs/site.md
PNG = __import__('runpy').run_path(str(ROOT / 'vendor/png.py'))           # 🖼 DRAgoWing's stdlib PNG module (encode)
PYODIDE_BOOT_TIMEOUT_MS = 180_000   # 🐍 Cold Pyodide boot only
WARM_PYODIDE_TIMEOUT_MS = 30_000    # ⚡ Already-warm Pyodide room, prebuilt preset, or JS view init
MODES = ("modern", "github-like", "xml-like", "json", "markdown")
FRONT_DATA = rich_markdown._toon().parse_toon((ROOT / "docs/front-profile-projects.toon").read_text(encoding="utf-8"))
PROFILE = FRONT_DATA["profile"]
CURATED = FRONT_DATA["projects"]
ACTIVE = [repo for repo in json.loads((ROOT / "api/repos.json").read_text(encoding="utf-8"))["repos"] if not repo.get("archived")]
# 🐙 every repository · 🌐 its Pages (api/repos.json)
COUNT = len(ACTIVE)                                     # only public, non-archived repositories are displayed



@pytest.fixture(scope="module")
def site():
    """The staged site on a local port: (directory, origin)."""
    pages = load_module("project_pages", "scripts/project_pages.py")
    with tempfile.TemporaryDirectory(prefix="portfolio-front-", ignore_cleanup_errors=True) as temporary:
        directory = pages.stage_once(Path(temporary))      # 🧵 in CI generated once per job; each round, the maps and the chat get a copy
        with serve_static(directory) as origin:
            yield directory, origin


@pytest.fixture(scope="module")
def browser():
    import pysaiyanweboo as ui

    with sync_api.sync_playwright() as playwright:
        chromium = gif_recorder.launch_chromium(playwright)      # missing browsers still fail; PSWB_CHROME selects a local executable
        try:
            yield chromium
        finally:
            chromium.close()


def _png(width, height, rgb):
    """A solid-colour PNG for the GIF tests, encoded by the vendored png.py (stdlib only; zlib's default level)."""
    return PNG["encode_png"](PNG["Image"].new("RGB", (width, height), tuple(rgb)), compress_level=-1)


# ═══ 🎬 動画・GIF工房 and 🎥 moving samples (PySaiyanWeBoo gif.js) ═══════════════════════════════════════════════════

def motion_tab(page, inside):
    """Open the shared artifact tab that owns an existing motion editor control."""
    panel = page.locator(inside).evaluate("el => el.closest('[data-video-page]').dataset.videoPage")
    tab = page.locator(f'#video-track-tabs [data-ui-artifact-tab="{panel}"]')
    expect(tab).to_be_visible()
    if tab.get_attribute("aria-current") != "page":
        tab.click()
    expect(page.locator('#video-track-tabs [aria-current="page"]')).to_have_count(1)
    expect(tab).to_have_attribute("aria-current", "page")
    expect(page.locator('[data-video-editor] [data-video-page]:not([inert]):not([hidden])')).to_have_count(1)
    expect(page.locator(f'[data-video-page="{panel}"]')).to_be_visible()


def test_gif_workshop_turns_picked_images_into_one_gif(page, tmp_path):
    (tmp_path / "red.png").write_bytes(_png(64, 48, (229, 57, 53)))
    (tmp_path / "blue.png").write_bytes(_png(48, 64, (30, 136, 229)))
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.goto("/tools/#motion")
    page.wait_for_function("uiViews.current === 'motion' && document.querySelector('.ui-chrome[data-js]')")
    opens, saves = '.ui-chrome [data-menu="open"]', '.ui-chrome [data-menu="save"]'
    expect(page.locator("#gif-files")).to_be_hidden()                                           # 📂 the header takes the images, not the tool
    expect(page.locator("#gif-pointer-file")).to_be_hidden()
    page.click(opens + " > summary")
    assert {"🖼 画像", "👆 ポインタ画像"} <= set(page.locator(opens + " [data-chrome-io-row] label").all_text_contents())   # 🎬 beside the timeline's own
    with page.expect_file_chooser() as chooser:
        page.click(opens + ' [data-chrome-io-row] label:has-text("🖼 画像")')
    assert chooser.value.is_multiple()
    chooser.value.set_files([str(tmp_path / "red.png"), str(tmp_path / "blue.png")])
    expect(page.locator("#gif-make")).to_be_visible()                                           # 🗂️ picking for the GIF opened its tab
    page.check("#gif-names")
    page.click("#gif-make")
    expect(page.locator("#gif-status")).to_contain_text("✅ 2枚")
    assert page.locator("#gif-save").get_attribute("href").startswith("blob:")
    expect(page.locator("#gif-save")).to_be_hidden()                                            # 💾 and the header saves it, once there is one
    page.click(saves + " > summary")
    expect(page.locator(saves + " [data-chrome-io-row] button")).to_contain_text(["🎞 GIF"])                 # 🎬 beside the timeline's WebM and plan
    with page.expect_download() as download:
        page.click(saves + ' [data-chrome-io-row] button:has-text("🎞 GIF")')
    assert Path(download.value.path()).read_bytes()[:6] == b"GIF89a" and download.value.suggested_filename.endswith(".gif")
    head = page.evaluate("async () => [...new Uint8Array(await (await fetch(document.getElementById('gif-preview').src)).arrayBuffer()).slice(0, 6)]")
    assert bytes(head) == b"GIF89a"
    assert all(url.startswith(page.url.split("/tools/")[0]) or url.startswith("blob:") for url in requests)   # nothing leaves the site


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "modern"))
def test_rich_markdown_editor_width_and_native_long_formula_scroll(page, width, theme):
    """The reading preset keeps a usable editor; native long math scrolls only inside its own block."""
    page.set_viewport_size({"width": width, "height": 937})
    page.goto("/tools/#better-than-word")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    every_section(page.locator("#rich-markdown-document"))
    editor = page.locator("#rich-markdown-source")
    page.locator("#rich-markdown-workspace details > summary").first.click()
    expect(editor).to_be_visible()
    source = editor.input_value()
    # Choose the whole design via the visible canonical control, not synthetic styling.
    choice = '[data-chrome-choice="better-than-word-design"]'
    for design in ("standard", "review", "cards"):
        choose(page, choice, design)
        page.locator('.ui-chrome [data-menu="settings"] > summary').click()
        expect(page.locator("#rich-markdown-panel")).to_have_attribute("data-ui-design", design)
        expect(editor).to_have_value(source)
        expect(editor).to_have_css("padding-left", "12px")
        if width == 1280:
            # Cards have their own intentional 12px card padding; the preview-
            # priority mode used to leave only about 260px for the manuscript.
            assert editor.bounding_box()["width"] >= 319
        else:
            assert editor.bounding_box()["width"] >= 260
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        # Native 32-term formula remains legible and horizontally scrollable.
        scroller = page.locator("#rich-markdown-document .rich-markdown-math-grid > .ui-card").nth(2).locator(".ui-math-scroll")
        result = scroller.evaluate("""e=>{const terms=[...e.querySelectorAll('msub')];
          e.scrollLeft=0; const first=terms[0].getBoundingClientRect(), box=e.getBoundingClientRect();
          e.scrollLeft=e.scrollWidth-e.clientWidth; const last=terms.at(-1).getBoundingClientRect();
          const ok=first.left>=box.left-1&&last.right<=box.right+1;
          const out=[ok,terms.length,Math.min(...terms.map(t=>parseFloat(getComputedStyle(t.firstElementChild).fontSize))),
            getComputedStyle(e).overflowX,e.scrollLeft];e.scrollLeft=0;return out;}""")
        assert result[0] and result[1] == 32 and result[2] >= 12 and result[3] == "auto" and result[4] > 1, result


@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])   # each width once, each theme once
def test_rich_markdown_preserves_source_and_native_figure_size(page, width, theme):
    """The published view renders all providers, preserves native graph text and copies the exact author source."""
    from xml.etree import ElementTree as ET
    from btklib.platform_adapter import contains_box, horizontal_scroll_checkpoint, layout_checkpoint

    from tools import rich_markdown as rich

    source = rich.preset_documents()[rich.SOURCE]
    evidence = ROOT / "test-results/rich-markdown"
    evidence.mkdir(parents=True, exist_ok=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Only the host clipboard is replaced; PSWB's shared header reads the live source.
    page.add_init_script("""window.richMarkdownCopies = [];
Object.defineProperty(navigator, 'clipboard', {value: {
  writeText: async text => { window.richMarkdownCopies.push(text); }
}});""")
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#better-than-word")
    article = every_section(page.locator("#rich-markdown-document"))
    expect(article).to_be_visible()
    expect(page).to_have_title("📝 文書生成工房")
    choose(page, COLOURS, theme)
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    workspace = page.locator("#rich-markdown-workspace")
    expect(page.locator("#rich-markdown-source")).to_be_hidden()
    assert abs(workspace.bounding_box()["width"] - page.locator("#rich-markdown-preview").bounding_box()["width"]) <= 1
    illustration = article.locator("img.rich-studio-image").first
    expect(illustration).to_have_js_property("naturalWidth", 400)
    assert illustration.bounding_box()["width"] <= workspace.bounding_box()["width"] + 1
    expect(page.locator("#slide-studio iframe")).to_have_count(0)
    workspace.locator("> details > summary").press("Enter")
    expect(page.locator("#rich-markdown-source")).to_be_visible()
    for selector in ("table", ".ascii-artist-checklist", ".dragowing-figure svg", ".ui-card", "math"):
        assert article.locator(selector).count(), selector
    for fence in ("ascii-figure", "dragowing-figure", "mathml", "toon"):
        assert not article.locator(f"code.language-{fence}").count(), fence
    images = article.locator(".dragowing-figure svg")
    long_label = "申請状態ABC123長い日本語ラベル"
    found_label = False
    illustrations = {}
    for image in images.all():
        geometry = image.evaluate("""svg => ({width: svg.getBoundingClientRect().width, native: svg.viewBox.baseVal.width,
          card: svg.closest('.ui-montage .ui-card')?.getBoundingClientRect().width ?? null,
          figure: svg.closest('figure').clientWidth})""")
        if geometry["card"] is None:
            parent = image.locator("..")
            toggle = parent.locator(":scope > .ui-figure-size > input")
            if parent.get_attribute("data-figure-display") == "fit":
                expect(toggle).not_to_be_checked()
                assert geometry["width"] == pytest.approx(min(geometry["native"], geometry["figure"]), abs=1), geometry
                assert parent.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
                geometry["fit_width"] = geometry["width"]
                toggle.check()  # the existing control restores the same readable native drawing
                geometry["width"] = image.bounding_box()["width"]
            assert geometry["width"] == pytest.approx(geometry["native"], abs=1), geometry
        else:                          # 🗂 a figure in a montage shrinks to its card instead
            assert 0 < geometry["width"] <= min(geometry["native"], geometry["card"]) + 1, geometry
        svg = ET.fromstring(image.evaluate("svg => new XMLSerializer().serializeToString(svg)"))
        for node in svg.iter("{http://www.w3.org/2000/svg}text"):
            if "".join(node.itertext()) == long_label:
                found_label = True
                assert float(node.attrib["font-size"]) >= 12
        texts = [node for node in svg.iter("{http://www.w3.org/2000/svg}text") if "".join(node.itertext()).strip()]
        labels = ["".join(node.itertext()) for node in texts]
        circles = list(svg.iter("{http://www.w3.org/2000/svg}circle"))
        paths = list(svg.iter("{http://www.w3.org/2000/svg}path"))
        if "1つの窓口からそれぞれの道具へ（模式）" in labels:
            name = "hub"
            assert labels == ["1つの窓口からそれぞれの道具へ（模式）"]  # no center label colliding with the spokes
            assert len(circles) == 9 and len(paths) == 8
        elif {"変更前", "変更後"}.issubset(labels):
            name = "correspondence"
            assert labels == ["A", "B", "B", "A", "変更前", "変更後"]
            assert [node.get("fill") for node in circles] == ["#16a34a", "#2563eb", "#2563eb", "#16a34a"]
            assert [edge.get("stroke") for edge in paths] == ["#159a46", "#2563eb"]   # 🌗 the line's readable shade on white
            assert all(edge.get("stroke-dasharray") for edge in paths)
        else:
            continue
        assert name not in illustrations
        assert all(float(node.attrib["font-size"]) >= 12 for node in texts)
        scroller = image.locator("..")
        scroller.scroll_into_view_if_needed()
        scroll = horizontal_scroll_checkpoint(scroller, require_scroll=width == 320)
        assert scroll["ok"], scroll
        illustrations[name] = {"image": geometry, "labels": labels, "nodes": len(circles),
                               "edges": [dict(edge.attrib) for edge in paths], "scroll": scroll}
        # Capture the actual image inside its existing scroller, including the
        # center at narrow widths, then restore the observed initial offset.
        offset = scroller.evaluate("e => e.scrollLeft")
        scroller.evaluate("e => e.scrollLeft = (e.scrollWidth - e.clientWidth) / 2")
        scroller.screenshot(path=str(evidence / f"{width}-{theme}-{name}.png"))
        scroller.evaluate("(e, offset) => e.scrollLeft = offset", offset)
    assert found_label
    assert set(illustrations) == {"hub", "correspondence"}
    (evidence / f"{width}-{theme}-graphs.json").write_text(
        json.dumps(illustrations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    # Real composed cards: the math itself stays native and the host owns only layout.

    # Existing BrowserTestKit geometry helpers; overlapping set outlines are intentional.
    relations = article.locator(".ascii-artist-set-relation")
    expect(relations).to_have_count(5)
    for item, relation in zip(relations.all(), ("equal", "proper_subset", "proper_superset", "overlap", "disjoint")):
        expect(item).to_have_attribute("data-set-relation", relation)
        expect(item.locator("svg text")).to_have_text(["A", "B"])
        expect(item.locator("[data-set-formula]")).to_be_visible()
        canvas = item.locator("svg").bounding_box()
        assert canvas and contains_box(item.bounding_box(), canvas)
        assert all(contains_box(canvas, mark.bounding_box()) for mark in item.locator("svg text").all())

    grid = article.locator(".rich-markdown-math-grid")
    cards = grid.locator(":scope > .ui-card")
    assert cards.count() == 4
    assert cards.locator("h4").all_text_contents() == ["分数", "上下添字", "長い数式", "行列"]
    assert cards.locator("math").count() == 4
    # 🎨🧮 Code and TeX are drawn at build time by Shiki and Temml through MAKIMONO when this build has them
    # (.test-deps/makimono/modules, ``pipelines/pages-browser-modules.toml``); otherwise both stay code blocks.
    summoned = (ROOT / ".test-deps/makimono/modules/shiki.mjs").is_file()
    assert article.locator("math").count() == 10 + summoned  # MathML fences, the TOON fraction, three formula lines, one in a sentence, optional TeX
    toon_math = article.locator(".ui-math-scroll math").nth(2).locator("mfrac")   # the `math:` tree, the third card of 式を1行で書く
    expect(toon_math.locator("mi")).to_have_text("x")
    expect(toon_math.locator("mn")).to_have_text("2")
    # 🧮 #809: the italic identifier stays a drawn glyph, not a missing-font box.
    glyph = toon_math.locator("mi").evaluate("""e => {
      const box = e.getBoundingClientRect();
      return {w: box.width, h: box.height, font: getComputedStyle(e).fontFamily, text: e.textContent};
    }""")
    assert glyph["text"] == "x" and glyph["w"] >= 6 and glyph["h"] >= 6, glyph
    for fence in ("latex", "python"):
        assert article.locator(f"code.language-{fence}").count() == (not summoned), fence
    if summoned:
        drawn = article.evaluate("""article => {
            const code = [...article.querySelectorAll('pre.shiki')].find(pre => pre.textContent.includes('def 閉路数'));
            const tex = article.querySelector('math.tml-display').closest('.ui-math-scroll');
            const word = [...code.querySelectorAll('span')].find(span => span.textContent === 'def');
            const [above, below] = [...tex.querySelector('mfrac').children].map(node => node.getBoundingClientRect());
            const fits = node => node.getBoundingClientRect().right <= innerWidth + 1;
            return {scheme: getComputedStyle(code).colorScheme, word: getComputedStyle(word).color,
                    text: code.textContent, scripts: code.querySelectorAll('script').length,
                    stacked: above.height > 0 && above.bottom <= below.top + 1, fits: fits(code) && fits(tex)};
        }""")
        # the keyword's colour is the theme's own: GitHub light #D73A49, GitHub dark #F97583 (CSS light-dark(), no JS)
        assert drawn["word"] == ("rgb(249, 117, 131)" if "dark" in drawn["scheme"].split()[:1] else "rgb(215, 58, 73)"), drawn
        assert "閉路数" in drawn["text"] and "</script>" in drawn["text"] and not drawn["scripts"]   # shown, not run
        assert drawn["stacked"] and drawn["fits"], drawn       # a drawn fraction; both blocks scroll inside the page
        assert not page.locator('script[src*="shiki"], script[src*="temml"]').count()
    page.evaluate("document.fonts.ready")
    columns = grid.evaluate("e => getComputedStyle(e).gridTemplateColumns.split(' ').length")
    assert columns == (1 if width == 320 else 2)
    boxes = [card.bounding_box() for card in cards.all()]
    for box in boxes:
        assert box and box["width"] > 0 and box["x"] >= -1
        assert box["x"] + box["width"] <= width + 1, box
    if width == 320:
        assert all(a["y"] + a["height"] <= b["y"] + 1 for a, b in zip(boxes, boxes[1:]))
    else:
        assert all(boxes[i]["x"] + boxes[i]["width"] <= boxes[i+1]["x"] + 1 for i in (0, 2))
        assert all(boxes[i]["y"] + boxes[i]["height"] <= boxes[i+2]["y"] + 1 for i in (0, 1))

    for index in (0, 1, 3):
        formula = cards.nth(index).locator("math")
        formula.scroll_into_view_if_needed()
        assert formula.evaluate("e => e.namespaceURI") == "http://www.w3.org/1998/Math/MathML"
        outer = formula.bounding_box()
        tokens = formula.locator("mi,mn,mo,mtext").evaluate_all(r"""elements => elements.map(e => {
            const r = e.getBoundingClientRect();
            return {text:e.textContent, font:parseFloat(getComputedStyle(e).fontSize),
                    script:!!e.closest('msub > :nth-child(2), msup > :nth-child(2)'),
                    box:{x:r.x,y:r.y,width:r.width,height:r.height}};
        })""")
        assert tokens
        for token in tokens:
            assert token["font"] >= (9 if token["script"] else 12), token
            assert contains_box(outer, token["box"], tolerance=1), token
    fraction = cards.nth(0).locator("mfrac")
    numerator, denominator = [node.bounding_box() for node in fraction.locator(":scope > *").all()]
    assert numerator["y"] + numerator["height"] <= denominator["y"] + 1
    for selector, sign in (("msub", 1), ("msup", -1)):
        base, script = [node.bounding_box() for node in cards.nth(1).locator(selector + " > *").all()]
        assert sign * ((script["y"] + script["height"]/2) - (base["y"] + base["height"]/2)) > 0

    matrix = cards.nth(3).locator("math")
    assert matrix.locator("mtd").all_text_contents() == list("123456")
    matrix.scroll_into_view_if_needed()
    selectors = [f"#rich-markdown-document .rich-markdown-math-grid mtr:nth-child({row}) > mtd:nth-child({col})"
                 for row in (1, 2) for col in (1, 2, 3)]
    matrix_layout = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
    assert matrix_layout["ok"], matrix_layout

    long_math = cards.nth(2).locator("math")
    long_math.scroll_into_view_if_needed()
    assert long_math.locator("msub > mn").all_text_contents() == [str(i) for i in range(1, 33)]
    scroller = cards.nth(2).locator(".ui-math-scroll")   # PSWB's render_market owns the local scroll around the math

    def scroll_observation():
        result = scroller.evaluate(r"""e => {
            const box = n => {const r = n.getBoundingClientRect();
                return {x:r.x,y:r.y,width:r.width,height:r.height};};
            e.scrollLeft = 0;
            const r = box(e), clip = {x:r.x+e.clientLeft,y:r.y+e.clientTop,
                width:e.clientWidth,height:e.clientHeight};
            const terms = [...e.querySelectorAll('msub')];
            const first = box(terms[0]), extent = e.scrollWidth-e.clientWidth;
            e.scrollLeft = extent;
            const last = box(terms.at(-1)), moved = e.scrollLeft;
            e.scrollLeft = 0;
            return {clip, first, last, extent, moved, overflow:getComputedStyle(e).overflowX,
                    documentWidth:document.documentElement.scrollWidth, viewport:document.documentElement.clientWidth,
                    documentX:window.scrollX, font:Math.min(...terms.map(t=>parseFloat(getComputedStyle(t.firstElementChild).fontSize)))};
        }""")
        result["ok"] = (result["font"] >= 12 and result["documentWidth"] <= result["viewport"] + 1
                        and result["documentX"] == 0 and result["extent"] > 1
                        and result["overflow"] in ("auto", "scroll") and result["moved"] > 1
                        and contains_box(result["clip"], result["first"], tolerance=1)
                        and contains_box(result["clip"], result["last"], tolerance=1))
        return result

    normal = scroll_observation()
    assert normal["ok"], normal
    # Even overflow:hidden can be moved by JS; reject the policy, not just scrollLeft.
    previous_style = scroller.get_attribute("style")
    scroller.evaluate("e => e.style.setProperty('overflow-x', 'hidden', 'important')")
    try:
        broken = scroll_observation()
        assert broken["overflow"] == "hidden" and not broken["ok"], broken
    finally:
        scroller.evaluate("(e, style) => style === null ? e.removeAttribute('style') : e.setAttribute('style', style)", previous_style)
    assert scroll_observation()["ok"]
    layout_evidence = ROOT / "test-results/rich-markdown"
    layout_evidence.mkdir(parents=True, exist_ok=True)
    (layout_evidence / f"{width}-{theme}-mathml.json").write_text(
        json.dumps({"columns": columns, "card_boxes": boxes, "matrix": matrix_layout,
                    "scroll": normal, "hidden_scroll": broken}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    grid.screenshot(path=str(layout_evidence / f"{width}-{theme}-mathml.png"))
    disclosure = page.locator("#better-than-word details").filter(has=page.locator("#rich-markdown-source"))
    expect(disclosure).to_have_attribute("open", "")
    assert page.locator("#rich-markdown-source").text_content() == source == page.locator("#rich-markdown-source").input_value()
    assert page.locator("#rich-markdown-live").is_hidden()        # nothing typed: the build's drawing, no frame, no room
    editor = disclosure.bounding_box()
    preview = page.locator("#rich-markdown-preview").bounding_box()
    conversion = page.locator("#rich-markdown-conversion").bounding_box()
    if width == 320:
        assert editor["y"] + editor["height"] <= preview["y"] + 1
    else:
        assert editor["x"] + editor["width"] <= preview["x"] + 1
    assert max(editor["y"] + editor["height"], preview["y"] + preview["height"]) <= conversion["y"] + 1
    box = page.locator("#rich-markdown-source")
    expect(box).to_have_value(source)
    # Keep this static-layout test independent of Worker startup; a different
    # existing test exercises actual editing and preview.
    edited = source + "\n\n## 追記 <raw>\n"
    box.evaluate("(el, text) => el.value = text", edited)
    disclosure.locator("summary").click()
    expect(box).to_be_hidden()
    expect(box).to_have_value(edited)
    menu = '.ui-chrome [data-menu="clip"]'                                 # 📋 the header's clipboard copies the draft as it is now
    page.locator(menu + " > summary").click()
    copy = page.locator(menu + " [data-chrome-copy-row]")
    expect(copy).to_have_text(["📋 Markdown 原稿"])
    copy.click()
    expect(page.locator(menu + " [data-clip-said]")).to_have_text("📋 ✅")
    assert page.evaluate("window.richMarkdownCopies") == [edited]
    page.locator(menu + " > summary").click()
    box.evaluate("(el, text) => el.value = text", source)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert not errors
    # The handbook is tens of thousands of pixels tall, so a whole-element
    # screenshot can stall the browser after the actual checks already passed.
    # Keep the real viewport evidence, alongside the individual graph and math captures above.
    article.locator("h1, h2").first.scroll_into_view_if_needed()
    page.screenshot(path=str(evidence / f"{width}-{theme}-viewport.png"), full_page=False)


@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])   # each width once, each theme once
def test_rich_markdown_presets_keep_blocks_and_styles_in_the_safe_preview(page, site, width, theme):
    """All authored presets keep their build rendering in the existing lightweight room."""
    from tools import rich_markdown as rich

    tables = {"docs/fluidized-filter.md", "docs/stacked-spring.md",
              "docs/bottleneck-queue.md", "docs/semicircular-rail.md"}
    requests, errors = [], []
    page.on("request", lambda request: requests.append(request.url))
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#better-than-word")
    box = page.locator("#rich-markdown-source")
    notes = page.locator('#rich-markdown-case option')                 # 📚 the native picker hosted in the sidebar
    expect(page.locator("#rich-markdown-document")).to_be_visible()
    expect(box).to_be_hidden()
    assert notes.evaluate_all("nodes => nodes.map(node => [node.value, node.textContent])") == [
        [rich.page_key(path), label] for path, label in rich.editable_preset_entries()]
    expect(page.locator("#rich-markdown-case")).to_have_value("handbook")
    assert not any(url.endswith("/rich-markdown/python.json") for url in requests)
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    frame = page.frame_locator("#rich-markdown-live")
    article = frame.locator("#rich-markdown-document")
    config = json.loads(page.locator("#rich-markdown-config").text_content())
    fragments = config["preset_fragments"] | {   # 🧺 a heavy document is its own file, fetched when it is chosen
        path: json.loads((site[0] / "tools" / address).read_text(encoding="utf-8"))["fragment"] for path, address in config["far"].items()
        if path not in rich.site_edits()} | {
        rich.SOURCE: page.locator("#rich-markdown-document").inner_html()}
    documents = rich.preset_documents()                              # 🧲 the handbook opens gathered
    for path, _ in rich.editable_preset_entries():
        if path not in fragments:                                    # 🗂️ the whole site is drawn by the room: its own test
            continue
        source = documents[path]
        expected = page.evaluate("""html => {
            const template = document.createElement('template');
            template.innerHTML = html; return template.innerHTML;
        }""", fragments[path])
        open_document(page, path)
        expect(box).to_have_value(source)
        expect(article).to_have_js_property("innerHTML", expected, timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(frame.locator("body")).to_have_attribute("data-ui-theme", theme)
        expect(article.locator(".ui-params")).to_have_count(0)
        expect(article.locator("code.language-pswb-blocks")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), path
        assert article.evaluate("e => e.ownerDocument.documentElement.scrollWidth <= e.ownerDocument.documentElement.clientWidth + 1"), path
        if path == "docs/chemistry-physics-formulas.md":
            expect(article.locator("math").first).to_be_visible()
            assert article.locator("[style*='line-through'], s, del").count() >= 1 or "line-through" in article.inner_html()
        if path in tables:
            # The notes' conditions are tables, not sliders. Results are stat tiles (a blocks fence), or, in the two notes
            # whose answers a ``calculation`` works out, rows of the one table that holds the conditions.
            tiled = path in ("docs/bottleneck-queue.md", "docs/fluidized-filter.md")
            assert article.locator("table").count() >= 1, path
            expect(article.locator(".ui-stats .ui-stat")).to_have_count(4 if tiled else 0)
            if tiled:
                expect(article.locator(".ui-stats .ui-stat").first).to_be_visible()
            expect(article.locator("table").first).to_be_visible()
            if path == "docs/fluidized-filter.md":
                evidence = ROOT / "test-results/rich-markdown"
                evidence.mkdir(parents=True, exist_ok=True)
                article.locator("table").first.screenshot(path=str(evidence / f"{width}-{theme}-preset-conditions.png"))
    # These are authored build fragments, not interactive Python evaluations.
    assert not any(url.endswith("/rich-markdown/python.json") or "/pyodide@" in url for url in requests)
    assert not any("/rich-markdown/" in url and url.endswith(".mjs") for url in requests)
    assert not errors, errors



@pytest.fixture(scope="module")
def spring_launch_fragment():
    """Generate two figures from reviewed solver sources, once for the browser matrix."""
    import os
    import sys

    from scripts.cli_support import cli_args

    providers = ROOT / ".test-deps/spring"
    if not providers.is_dir() and os.environ.get("GITHUB_ACTIONS") != "true":
        pytest.skip("verified spring providers not staged")
    ssis = providers / "SciSeqInfSuites"
    ffss = providers / "FluidFullSpeedSimulation"
    drawing = ROOT / "vendor/dragowing"
    for checkout in (ssis, ffss):
        identity = cli_args.run_command(
            cli_args.Command(["git", "-C", str(checkout), "rev-parse", "HEAD"]),
            cwd=ROOT, check=True, timeout=10, max_output_bytes=4096,
        ).stdout.strip()
        assert re.fullmatch(r"[0-9a-f]{40}", identity), identity
        print(f"{checkout.name} {identity}")
    # A fresh interpreter avoids mixing the portfolio's other vendored SSIS
    # modules with the reviewed spring reference. No installed scientific package.
    source = '''
from dragowing import figure_markdown
from fluidlib.spring_launch_verlet import simulate_spring_launch
from ssislib.spring_launch_reference import analytic_launch

analytic = analytic_launch(39.3, gravity=9.8)
numeric = simulate_spring_launch(39.3, gravity=9.8)
timing = figure_markdown(
    "stacked-bar", labels=["SSIS", "FFSS"],
    series=[
        {"name": "Acceleration", "values": [r["acceleration_time_s"] for r in (analytic, numeric)]},
        {"name": "Flight", "values": [r["flight_time_s"] for r in (analytic, numeric)]},
    ],
    title="Spring-launch phase times", value_suffix=" s",
)
x, y = zip(*numeric["trajectory"])
trajectory = figure_markdown(
    "series", x=list(x), y=list(y), title="Numerical flight",
    x_title="Range [m]", y_title="Height [m]",
)
print("# Spring launch\\n\\n" + timing + "\\n" + trajectory)
'''
    env = cli_args.build_env({"PYTHONPATH": os.pathsep.join(map(str, (ssis, ffss, drawing)))})
    markdown = cli_args.run_command(
        cli_args.Command([sys.executable, "-S", "-c", source]),
        cwd=providers, env=env, check=True, timeout=30, max_output_bytes=256 * 1024,
    ).stdout
    rich = cli_args.load_vendored("portfolio_test_spring_rich", ROOT / "tools/rich_markdown.py")
    fragment = rich.render_fragment(markdown, build_time={})
    assert fragment.count('class="dragowing-figure"') == 2
    assert "<script" not in fragment
    return markdown, fragment


@pytest.mark.parametrize("width, theme, device_scheme, expected_scheme", [
    (320, "modern", "light", "dark"), (1280, "github-like", "dark", "light"),
    (320, "terminal", "light", "light"), (1280, "terminal", "dark", "dark"),
])
def test_spring_launch_figures_keep_native_labels_and_local_scroll(page, site, spring_launch_fragment, width, theme, device_scheme, expected_scheme):
    """Render real spring data through the existing rich Markdown panel in Chromium."""
    import html

    from btklib.platform_adapter import contains_box, layout_checkpoint
    from btklib.svg_text import observe_svg_text
    from tools import rich_markdown as rich

    markdown, fragment = spring_launch_fragment
    # The normal build's existing panel/CSS, with additional reviewed input
    # only in this test response. Nothing is published or added to the site.
    pages = load_module("project_pages", "scripts/project_pages.py")
    shell = pages.whole_screen(site[0])                 # 🪶 the panel is fetched when opened: here it is put back into the screen
    anchor = '<article id="rich-markdown-document">'
    assert shell.count(anchor) == 1
    shell = shell.replace(anchor, anchor + '<section id="spring-launch-evidence">' + fragment + '</section>', 1)
    original = rich.preset_documents()[rich.SOURCE]
    assert html.escape(original) in shell
    shell = shell.replace(html.escape(original), html.escape(markdown + "\n" + original), 1)
    page.route(site[1] + "/tools/", lambda route: route.fulfill(
        status=200, content_type="text/html; charset=utf-8", body=shell))
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 848})
    page.emulate_media(color_scheme=device_scheme)   # fixed themes override the device; terminal follows it
    page.goto("/tools/#better-than-word")
    section = page.locator("#spring-launch-evidence")
    expect(section).to_be_visible()
    choose(page, COLOURS, theme)
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    figures = section.locator(".dragowing-figure")
    expect(figures).to_have_count(2)
    expected_labels = (("SSIS", "FFSS", "Acceleration", "Flight"),
                       ("Numerical flight", "Range [m]", "Height [m]"))
    for index, (figure, labels) in enumerate(zip(figures.all(), expected_labels)):
        figure.scroll_into_view_if_needed()
        image = figure.locator("svg")
        toggle = figure.locator(":scope > .ui-figure-size > input")
        if index == 0:  # Static comparison: fit defaults to full view, with the original native geometry available.
            expect(figure).to_have_attribute("data-figure-display", "fit")
            expect(toggle).not_to_be_checked()
            fitted = figure.evaluate("""e => {const svg=e.querySelector('svg');return {
                shown:svg.getBoundingClientRect().width, native:svg.viewBox.baseVal.width,
                capacity:e.clientWidth, extent:e.scrollWidth-e.clientWidth}}""")
            assert fitted["shown"] == pytest.approx(min(fitted["native"], fitted["capacity"]), abs=1), fitted
            assert fitted["extent"] <= 1, fitted
            toggle.check()
            expect(toggle).to_be_checked()
        else:  # Interactive flight replay: native dimensions and its existing scrub control remain authoritative.
            assert figure.get_attribute("data-figure-display") is None
            expect(toggle).to_have_count(0)
            expect(figure.get_by_role("list", name="Range [m]を動かす", exact=True)).to_have_count(1)
        geometry = figure.evaluate("""e => {
            const svg = e.querySelector('svg'), outer = e.getBoundingClientRect();
            e.scrollLeft = 0;
            const clipLeft = outer.left + e.clientLeft, clipRight = clipLeft + e.clientWidth;
            const left = svg.getBoundingClientRect().left;
            const extent = e.scrollWidth - e.clientWidth;
            e.scrollLeft = extent;
            const moved = e.scrollLeft, right = svg.getBoundingClientRect().right;
            e.scrollLeft = 0;
            return {outer:outer.toJSON(), native:svg.viewBox.baseVal.width, shown:svg.getBoundingClientRect().width,
                    extent, moved, left, right, clipLeft, clipRight, overflow:getComputedStyle(e).overflowX};
        }""")
        outer = geometry["outer"]
        assert contains_box({"x": 0, "y": outer["y"], "width": width, "height": outer["height"]},
                            outer, tolerance=1), geometry
        assert geometry["shown"] == pytest.approx(geometry["native"], abs=1), geometry
        assert geometry["overflow"] in ("auto", "scroll"), geometry
        assert geometry["left"] == pytest.approx(geometry["clipLeft"], abs=1), geometry
        if width == 320:
            assert geometry["extent"] > 1, geometry
        if geometry["extent"] > 1:
            assert geometry["moved"] == pytest.approx(geometry["extent"], abs=1), geometry
            assert geometry["right"] == pytest.approx(geometry["clipRight"], abs=2), geometry
        else:
            assert geometry["right"] <= geometry["clipRight"] + 1, geometry
        # The figure keeps its native dimensions at both widths. Read that SVG alone, using BTK's SVG text and layout
        # observers rather than rebuilding the drawing or guessing text sizes: on the page colour it stands on (the nearest
        # painted ancestor; a DRAgoWing figure is transparent), with the words' ink and the scheme it takes from the page.
        inherited = figure.evaluate("""e => {
            const style = getComputedStyle(e);
            for (let n = e; n; n = n.parentElement) {
                const c = getComputedStyle(n).backgroundColor;
                if (c && !/^rgba\\(.*,\\s*0\\)$/.test(c) && c !== 'transparent')
                    return {background: c, color: style.color, scheme: style.colorScheme};
            }
            return {background: 'rgb(255, 255, 255)', color: style.color, scheme: style.colorScheme};
        }""")
        assert inherited["scheme"] in (("dark",) if expected_scheme == "dark" else ("light", "normal")), inherited
        assert image.locator("text").first.evaluate("e => getComputedStyle(e).fill") == inherited["color"]
        svg_page = page.context.new_page()
        try:
            svg_page.set_content('<body style="margin:0;background:{background};color:{color};color-scheme:{scheme}">'.format_map(inherited)
                                 + image.evaluate("e => e.outerHTML"))
            selectors = svg_page.locator("svg > text").evaluate_all(
                "(elements, labels) => elements.flatMap((e,i) => labels.includes(e.textContent) ? ['svg > text:nth-of-type('+(i+1)+')'] : [])",
                list(labels))
            assert len(selectors) == len(labels), selectors
            receipt = observe_svg_text(svg_page.locator(", ".join(selectors)),
                                       background_selector="body",
                                       background_kind="css_ancestor",
                                       minimum_css_px=12, minimum_contrast=4.5)
            assert {item["label"] for item in receipt["items"]} == set(labels), receipt
            assert receipt["status"] == "pass", receipt
            layout = layout_checkpoint(svg_page, selectors, duration_ms=100, targets=[])
            assert layout["ok"], layout
        finally:
            svg_page.close()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1 && scrollX === 0")
    assert not errors, errors
    evidence = ROOT / "test-results/rich-markdown"
    evidence.mkdir(parents=True, exist_ok=True)
    # Keep the same evidence region; finish cosmetic transitions before Playwright waits for its stability.
    section.screenshot(path=str(evidence / f"spring-launch-{width}-{theme}.png"), animations="disabled")


def _in_view(page, id, frame=None):
    """Where the heading ``id`` stands in the page's own viewport, and whether it is what is on top there (nothing covers it)."""
    return page.evaluate("""([id, frame]) => {
      const host = frame ? document.querySelector(frame) : null, scope = host ? host.contentDocument : document;
      const element = scope.getElementById(id), shift = host ? host.getBoundingClientRect() : {left: 0, top: 0};
      const box = element.getBoundingClientRect(), top = box.top + shift.top, left = box.left + shift.left;
      const hit = document.elementFromPoint(left + Math.min(box.width, 8) / 2, top + Math.min(box.height, 8) / 2);
      return {top, bottom: top + box.height, height: innerHeight,
              onTop: host ? hit === host : element.contains(hit),
              hit: hit && [hit.tagName, String(hit.className), hit.getAttribute('alt') || '', hit.closest('[class]')?.className || '',
                           JSON.stringify(hit.getBoundingClientRect())], hash: location.hash, wide: document.documentElement.scrollWidth - innerWidth,
              motion: [getComputedStyle(document.documentElement).scrollBehavior, getComputedStyle(element).transitionDuration,
                       getComputedStyle(element).animationName]};
    }""", [id, frame])


@pytest.mark.parametrize("width", (320, 1280))
def test_better_than_word_says_its_help_from_the_side(page, width):
    """❓ 💡 The manuscript's ❓ and 💡 sections: the side's ❓ opens its manual and 💡 starts its hints, not ⋯, and the page's own
    openers are out of sight."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 800})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    ask, tip = (page.locator(f'.ui-chrome [data-menu="{kind}"] > summary') for kind in ("help", "hint"))
    expect(ask).to_be_visible()
    expect(tip).to_be_visible()
    expect(page.locator('.ui-chrome [data-menu="more"] [data-chrome-help-row]')).to_have_count(0)
    expect(page.locator('#better-than-word [data-chrome-help]').first).to_be_hidden()
    ask.click()
    manual = page.locator("#better-than-word-manual")
    expect(manual).to_be_visible()
    expect(manual.locator("table")).to_have_count(1)
    expect(manual.locator("table").get_by_role("columnheader", name="操作", exact=True)).to_be_visible()
    expect(manual.locator('a[href="#examples-better-than-word"]')).to_be_visible()   # 🗃️ what to try with it is on 例の工房
    page.keyboard.press("Escape")
    expect(manual).not_to_be_visible()
    tip.click()
    expect(page.locator("#better-than-word-hint-1")).to_be_visible()
    page.keyboard.press("Escape")
    assert not errors, errors


@pytest.mark.parametrize("width", [320, 1280])
def test_paged_html_manual_steps_are_ticked_off_without_chat(page, width):
    """☑ The three steps of saving a paged HTML are a real checklist in the manual: each box ticks and the count follows."""
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    page.locator('.ui-chrome [data-menu="help"] > summary').click()
    steps = page.locator("#better-than-word-manual .ui-checklist")
    boxes = steps.get_by_role("checkbox")
    expect(boxes).to_have_count(3)
    for index, words in enumerate(("---", "HTML（---で改ページ）", "markdown-pages.html")):
        expect(boxes.nth(index)).to_be_visible()
        expect(boxes.nth(index)).not_to_be_checked()
        expect(steps.locator("li").nth(index)).to_contain_text(words)
    steps.locator("li").nth(1).get_by_text("保存形式を選ぶ").click()
    expect(boxes.nth(1)).to_be_checked()
    boxes.nth(2).press("Space")
    expect(boxes.nth(2)).to_be_checked()
    expect(boxes.nth(0)).not_to_be_checked()
    assert steps.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    page.emulate_media(media="print")
    for index in range(3):
        expect(steps.locator("li").nth(index)).to_be_visible()


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("terminal", "github-like"))
def test_phone_mock_designs_show_attachment_progress_and_reply_context(page, width, theme):
    """The catalogue's design sketches are inert, with native frames navigation."""
    page.set_viewport_size({"width": width, "height": 848})
    article = every_kind(page, "ui-mock", "会話とアバター", "スマホの会話")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    expect(article).to_be_visible()
    later = article.locator(".aa-guide").filter(has=page.locator('figure[aria-label^="キーボード表示／ステータスバー"]'))
    # ▦ the later samples are cards of one row (:::cards): sent sideways, the page does not grow with them
    article.locator("details").evaluate_all("folds => folds.forEach(fold => { fold.open = true })")   # 📂 samples and their notation start folded
    deck = later.locator('xpath=ancestor::div[contains(@class, "markdown-cards")][starts-with(@aria-label, "見本") or starts-with(@aria-label, "ほかの書き方・見本")]')
    expect(deck).to_have_count(1)
    expect(deck).to_have_css("overflow-x", "auto")
    later.scroll_into_view_if_needed()
    expect(later).to_be_in_viewport()
    guide = article.locator(".aa-guide").filter(has=page.locator('figure[aria-label^="会話を表示／ステータスバー"]'))
    expect(guide).to_have_count(1)
    figures = guide.locator(".aa-mock")
    expect(figures.nth(0)).to_be_visible()
    expect(figures.nth(0).locator(".aa-mock-statusbar")).to_have_count(1)
    expect(figures.nth(0).locator(".aa-mock-appbar .aa-mock-avatar")).to_have_count(1)
    expect(figures.nth(0).locator(".aa-mock-bubble .aa-mock-reaction")).to_contain_text("❤️")
    expect(figures.nth(1)).to_be_hidden()
    guide.get_by_role("radio").nth(1).click()
    expect(figures.nth(0)).to_be_hidden()
    expect(figures.nth(1)).to_be_visible()
    expect(figures.nth(1)).to_contain_text("未送信の下書き")
    progress_guide = article.locator(".aa-guide").filter(has=page.locator('figure[aria-label^="キーボード表示／ステータスバー"]'))
    progress = progress_guide.locator(".aa-mock")
    expect(progress).to_have_count(2)
    expect(progress.nth(0)).to_be_visible()
    expect(progress.nth(1)).to_be_hidden()
    expect(progress.nth(0)).to_contain_text("ABC")
    expect(progress.nth(0)).not_to_contain_text("タスク")
    progress_guide.get_by_role("radio").nth(1).click()
    expect(progress.nth(0)).to_be_hidden()
    expect(progress.nth(1)).to_be_visible()
    expect(progress.nth(1)).to_contain_text("タスク")
    expect(progress.nth(1)).not_to_contain_text("ABC")
    for state in progress.all():
        expect(state).to_contain_text("資料を確認中")
        expect(state).to_contain_text("参照資料を整理して")
        expect(state).to_contain_text("…")
        expect(state).to_contain_text("■ 停止")
    chromes = article.locator(".aa-guide").filter(has=page.locator('figure[aria-label^="付箋／"]'))
    expect(chromes.locator(".aa-mock")).to_have_count(8)
    chromes.get_by_role("radio").nth(7).click()
    memo = article.locator('figure[aria-label^="観測メモ／"]')
    expect(memo.locator(".aa-mock-card")).to_contain_text("合成例・未検証")
    expect(memo.locator(".aa-mock-canvas")).to_contain_text("模式的な波形")
    expect(memo.locator(".aa-mock-fab")).to_contain_text("記録を追加")
    expect(memo.locator(".aa-mock-nav > span")).to_have_count(3)
    # 🎬 the video and its comments are real parts: the tab shows one, then the other, the reply on its own side
    video = article.locator(".ui-screen").filter(has_text="学習動画（架空）")
    expect(video.locator("progress")).to_be_visible()
    expect(video.locator(".ui-bubbles")).to_be_hidden()
    video.locator(".ui-tabs label").filter(has_text="コメント").click()
    expect(video.locator("progress")).to_be_hidden()
    expect(video.locator(".ui-bubbles > [data-ui-mine]")).to_contain_text("上のコメントへの返信")
    assert video.evaluate("e => e.getBoundingClientRect().width <= Math.min(innerWidth, e.parentElement.clientWidth) + 1")
    for figure in (figures.nth(1), progress.nth(1), memo):
        expect(figure).to_be_visible()
        expect(figure.locator("button,input,select,textarea,form,a,video,audio,img")).to_have_count(0)
        assert figure.evaluate("e => e.getBoundingClientRect().width <= Math.min(innerWidth, e.parentElement.clientWidth) + 1")

    # The additional design candidates use the same native guide controls;
    # the depicted composer, settings and navigation remain entirely inert.
    placement = article.locator(".aa-guide").filter(
        has=page.locator('figure[aria-label^="中央アバター型／ステータスバー"]'))
    expect(placement).to_have_count(1)
    layouts = placement.locator(".aa-mock")
    expect(layouts).to_have_count(3)
    for i, status in enumerate(("じっくり考えています", "作業中", "作業中")):
        placement.get_by_role("radio").nth(i).click()
        figure = layouts.nth(i)
        expect(figure).to_be_visible()
        expect(figure.locator(".aa-mock-chip")).to_contain_text(status)
        expect(figure).to_contain_text("未送信の下書き")
        expect(figure.locator(".aa-mock-nav")).to_have_count(int(i < 2))
        expect(figure.locator(".aa-mock-fab")).to_have_count(int(i < 2))
        for j in range(3):
            if j != i:
                expect(layouts.nth(j)).to_be_hidden()

    morph = article.locator(".aa-guide").filter(has=page.locator('figure[aria-label^="待機・球／画像"]'))
    expect(morph).to_have_count(1)
    avatars = morph.locator(".aa-mock")
    expect(avatars).to_have_count(4)
    geometry = []
    for i, lines in enumerate((0, 1, 2, 1)):
        morph.get_by_role("radio").nth(i).click()
        figure = avatars.nth(i)
        expect(figure).to_be_visible()
        image = figure.locator(".aa-mock-image svg")
        expect(image.locator("circle")).to_have_count(1)
        expect(image.locator("polyline")).to_have_count(lines)
        geometry.append((image.get_attribute("viewBox"), image.locator("circle").evaluate(
            "e => ['cx','cy','r'].map(k => e.getAttribute(k))")))
        for j in range(4):
            if j != i:
                expect(avatars.nth(j)).to_be_hidden()
    assert geometry == [geometry[0]] * 4
    avatar_picker = article.locator(".ui-tabs").filter(has=page.locator('.ui-gallery[aria-label="輪郭の候補"]'))
    outlines, palette = (avatar_picker.locator(f'.ui-gallery[aria-label="{name}の候補"]') for name in ("輪郭", "配色"))
    expect(outlines).to_be_visible()
    expect(outlines.locator("svg.ui-face")).to_have_count(9)
    expect(palette).to_be_hidden()
    avatar_picker.locator("label").filter(has_text="配色").click()
    expect(outlines).to_be_hidden()
    expect(palette).to_be_visible()
    expect(palette.locator("svg.ui-face")).to_have_count(6)
    assert avatar_picker.evaluate("e => e.getBoundingClientRect().width <= Math.min(innerWidth, e.parentElement.clientWidth) + 1")
    spheres = article.locator('img.rich-studio-image[alt*="顔のない球体"][alt*="輪つき球"]')
    expect(spheres).to_have_count(1)
    spheres.scroll_into_view_if_needed()
    expect(spheres).to_be_visible()
    for figure in (layouts.nth(2), avatars.nth(3)):
        expect(figure.locator("button,input,select,textarea,form,a,video,audio,img")).to_have_count(0)
        assert figure.evaluate("e => e.getBoundingClientRect().width <= Math.min(innerWidth, e.parentElement.clientWidth) + 1")


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("terminal", "github-like"))
def test_science_and_editor_designs_are_readable_and_their_real_parts_act(page, width, theme):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 848})
    article = every_kind(page, "科学・編集の画面")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    # 🎞️ before and after are two steps of one figure: a press shows the other
    guide = article.locator(".aa-frames").filter(has_text="輝度計算を1つにまとめる前と後（模式図）")
    expect(guide).to_have_count(1)
    steps = guide.locator("figure.ascii-artist-card-diagram")
    expect(steps).to_have_count(2)
    for i, phrase in enumerate(("輝度計算 [c]", "共通輝度波形")):
        guide.get_by_role("radio").nth(i).click()
        expect(steps.nth(i)).to_be_visible()
        expect(steps.nth(i)).to_contain_text(phrase)
        expect(steps.nth(i)).to_contain_text("多角度投影")
        expect(steps.nth(1 - i)).to_be_hidden()
    queue = article.locator("figure.ascii-artist-card-diagram").filter(has_text="流入・滞留・流出のモデル")
    # ▦ the later samples are cards of one row (:::cards): sent sideways, the page does not grow with them
    article.locator("details").evaluate_all("folds => folds.forEach(fold => { fold.open = true })")   # 📂 samples and their notation start folded
    deck = queue.locator('xpath=ancestor::div[contains(@class, "markdown-cards")][starts-with(@aria-label, "見本") or starts-with(@aria-label, "ほかの書き方・見本")]')
    expect(deck).to_have_count(1)
    expect(deck).to_have_css("overflow-x", "auto")
    queue.scroll_into_view_if_needed()
    expect(queue).to_be_in_viewport()
    expect(queue).to_have_count(1)
    expect(queue).to_be_visible()
    expect(queue).to_contain_text("28台")
    tanks = article.locator("img.rich-studio-image[alt*='供給槽'][alt*='回収槽']")
    expect(tanks).to_be_visible()
    expect(tanks).to_have_js_property("naturalWidth", 380)
    expect(article.locator(".ui-stats").filter(has_text="84台 = 56台 + 28台")).to_be_visible()
    # 🏷️ the chooser is a real filter: a field leaves its rows, and a row opens that document in the editor
    chooser = article.locator(".ui-filter").filter(has_text="分野から文書を選ぶ")
    expect(chooser.locator("li").filter(visible=True)).to_have_count(9)
    chooser.locator("label").filter(has_text="🔧 開発").click()
    expect(chooser.locator("li").filter(visible=True)).to_have_count(2)
    assert chooser.evaluate("e => e.getBoundingClientRect().width <= Math.min(innerWidth, e.parentElement.clientWidth) + 1")
    chooser.locator("li").filter(visible=True).filter(has_text="Git の合流と巻き戻し").locator("a").click()
    expect(page.locator("#rich-markdown-source")).to_have_value(re.compile("^# .*Git"))
    assert page.evaluate("uiViews.current") == "better-than-word" and not errors


@pytest.mark.parametrize("width", (320, 1280))
def test_the_handbook_s_strip_and_the_catalogue_s_finder_show_one_section_at_a_time(page, width):
    """🧭 📗 The bar stays at the top and leads to a heading that shows below it; 🗃️ the finder's rows run sideways, a tag narrows them and a
    row opens that kind alone, whose samples are fetched then; an address of a kind opens it too, and one that fails says so and is asked for again."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    article = page.locator("#rich-markdown-document")
    assert page.evaluate("document.documentElement.scrollHeight") < (2200 if width < 901 else 1400)   # 📏 what opens is one short section
    bar = article.locator('.ui-navbar[data-ui-look="sticky sections"]')
    shown = article.locator(".ui-nav-section[open] > :is(h2, h3, h4)").first
    clear = "([bar, name]) => { const top = document.getElementById(name).getBoundingClientRect().top; return top >= bar.getBoundingClientRect().bottom && top < innerHeight - 64; }"
    links = bar.locator("a")
    expect(links).to_have_count(rich_markdown.read(rich_markdown.SOURCE).split("```toon\n", 1)[1].split("\n```", 1)[0].count('"#'))
    for link in links.all():
        link.click()
        assert page.evaluate(clear, [bar.element_handle(), link.get_attribute("href")[1:]]), link.get_attribute("href")
        expect(bar).to_be_in_viewport()
        expect(article.locator(".ui-nav-section[open]")).to_have_count(1)               # 📖 only the section pressed shows, and its link is marked
        expect(shown).to_have_id(link.get_attribute("href")[1:])
        expect(link).to_have_css("border-block-end-width", "4px")
        assert article.evaluate("e => e.scrollHeight") < 10_000, link.get_attribute("href")
    links.filter(has_text="見本").click()
    article.locator('a[href="#examples-better-than-word"]:visible').click()
    page.wait_for_function("uiViews.current === 'examples' && !document.documentElement.dataset.uiViewLoading")
    fetched = []
    page.on("response", lambda got: fetched.append(got.url.rpartition("/")[2]) if "/views/examples-" in got.url else None)
    catalogue = page.locator("#examples-panel .ui-nav-sections .ui-nav-sections")
    finder = catalogue.locator(".ui-filter").first
    rows = finder.locator("li").filter(visible=True)
    expect(rows).to_have_count(58)
    assert finder.locator(".ui-list").evaluate("e => e.scrollWidth > e.clientWidth && e.clientHeight <= 416")
    finder.locator("label").filter(has_text="式と検証").click()
    expect(rows).to_have_count(4)
    assert fetched == []
    rows.filter(has_text="hypothesis").locator("a").click()
    opened = catalogue.locator(":scope > .ui-nav-section[open]")
    expect(opened.locator(":scope > summary")).to_have_text("🧪hypothesis")
    expect(opened.locator(".markdown-card")).to_have_count(10)                       # five samples, each beside its source
    expect(opened.locator("h3")).to_be_in_viewport()
    assert len(fetched) == 1 and catalogue.locator(":scope > .ui-nav-section").count() == catalogue.locator("template").count() + 2
    expect(catalogue.locator(":scope > .ui-navbar a").first).to_be_in_viewport()                # 🔎 stays at the strip's start
    expect(catalogue.locator(":scope > .ui-navbar a", has_text="hypothesis")).to_be_in_viewport()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    page.goto("/tools/#examples-sankey流れの分かれ方サンキー図")
    expect(opened.locator(":scope > summary")).to_have_text("🌊sankey")
    expect(opened.locator("figure.dragowing-figure").first).to_be_visible()
    page.context.set_offline(True)
    catalogue.locator(":scope > .ui-navbar a", has_text="waterfall").click()
    expect(opened.locator("[role=status]")).to_contain_text("読み込めませんでした")
    page.context.set_offline(False)
    catalogue.locator(":scope > .ui-navbar a").first.click()
    catalogue.locator(":scope > .ui-navbar a", has_text="waterfall").click()
    expect(opened.locator(".markdown-card")).to_have_count(10)
    expect(opened.locator("[role=status]")).to_have_count(0)
    example = opened.locator("[data-example-open]").first
    written = opened.locator("[data-example] code").first.text_content().removesuffix("\n")
    example.click()
    expect(page.locator("#rich-markdown-source")).to_have_value(f"```toon\n{written}\n```\n", timeout=60000)
    assert page.evaluate("uiViews.current") == "better-than-word" and not errors


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("terminal", "github-like"))
@pytest.mark.parametrize("tool,targets", (
    ("listen-compose", ["song-key", "song-keys-fold", "song-pads", "song-look", "song-lyrics-fold", "song-play"]),
    ("molecule", ["molecule-id", "molecule-measure", "molecule-links"]),
    ("judgment", ["search-text", "search-concept-extract", "search-evidence", "search-place", "search-accuracy", "search-toon-button"]),
))
def test_manual_parts_lead_to_the_real_fields(page, tool, targets, width, theme):
    """❓ The 音楽・分子・判断 manuals hold real parts: every row or card opens a field the reader can see, on the same view."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 848})
    page.goto(f"/tools/#{tool}")
    page.wait_for_function("tool => uiViews.current === tool && document.querySelector('.ui-chrome[data-js]')", arg=tool)
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="help"] > summary').click()
    manual = page.locator(f"#{tool}-manual")
    expect(manual).to_be_visible()
    expect(manual.locator(".aa-mock")).to_have_count(0)
    links = manual.locator("a.ui-gallery-card, a.ui-list-row")
    assert links.evaluate_all("links => links.map(a => a.getAttribute('href').slice(1))") == targets
    if tool == "judgment":                                     # ⚖️ searching (sent out) and judging (on the device) are two tabs
        tabs = manual.locator("label.ui-tab")
        expect(tabs).to_have_count(2)
        expect(links.nth(0)).to_be_visible()
        expect(links.nth(3)).to_be_hidden()
        tabs.nth(1).click()
        expect(links.nth(0)).to_be_hidden()
        expect(links.nth(3)).to_be_visible()
        expect(manual).to_contain_text("外部推論サーバーに送信しません")
        tabs.nth(0).click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    links.first.click()
    page.wait_for_function("hash => location.hash === hash", arg="#" + targets[0])
    if manual.is_visible():
        page.keyboard.press("Escape")
    expect(manual).not_to_be_visible()
    assert page.evaluate("uiViews.current") == tool
    expect(page.locator("#" + targets[0])).to_be_in_viewport()
    for target in targets:
        expect(page.locator(f"#{tool} #{target}")).to_be_visible()
    if tool == "listen-compose":   # 🗂️ a card that names a fold opens it and lands on what it holds
        fold = page.locator("#listen-compose #song-look")
        expect(fold).not_to_have_attribute("open", "")
        if not manual.is_visible():
            page.locator('.ui-chrome [data-menu="help"] > summary').click()
        links.nth(targets.index("song-look")).click()
        expect(fold).to_have_attribute("open", "")
        if manual.is_visible():
            page.keyboard.press("Escape")
        expect(fold.locator("[data-song-appearance-host] select").first).to_be_in_viewport()
    assert not errors, errors


@pytest.mark.parametrize("tool", ["top", "home", *re.findall(r"^  ([a-z-]+),(?!.*,\"\"$)", SITE_READ("docs/site.md").partition("\ntools[")[2].partition("\nnames[")[0], re.M)])
def test_every_tool_page_says_its_own_help_from_the_same_side(page, site, tool):
    """❓ 💡 The same side on the top, every 🧰 page and 🏠 (so the side keeps its place from one to the next), its contents the
    page's own: ❓ and 💡 show, ⋯ keeps no help rows, and each hint's place is on the page (its frame's, for a framed one)."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": 1280, "height": 800})
    if tool == "top":                                         # 🏠 the top says the same help as 🧰 Tools' 🏠
        page.goto("/")
        page.wait_for_function("document.querySelector('.ui-chrome[data-js]')")
    else:
        page.goto(f"/tools/#{tool}")
        page.wait_for_function("tool => uiViews.current === tool && document.querySelector('.ui-chrome[data-js]')", arg=tool)
    if tool in ("slide-studio", "simplex-cells"):
        receipt = site[0] / "media/tools/receipt.json"
        made = json.loads(receipt.read_text(encoding="utf-8"))["made"] if receipt.is_file() else []
        if tool not in made:
            # A partial build has a standby page without the tool's controls or coach targets.
            expect(page.locator(f"#{tool} main")).to_contain_text("この道具は、このビルドでは作っていない。")
            for kind in ("help", "hint"):
                expect(page.locator(f'.ui-chrome [data-menu="{kind}"] > summary')).to_be_hidden()
            assert not errors, errors
            return
    for kind in ("help", "hint"):
        expect(page.locator(f'.ui-chrome [data-menu="{kind}"] > summary')).to_be_visible()
    expect(page.locator('.ui-chrome [data-menu="more"] [data-chrome-help-row]')).to_have_count(0)
    if tool in {"unit-studio", "simulation", "pyramid-sort-wave"}:      # ⚙️ input mode for the calculator; display design for the other tools
        expect(page.locator(f'.ui-chrome [data-menu="settings"] [data-chrome-choice="{tool}-design"]')).to_have_attribute(
            "aria-label", "入力モード" if tool == "unit-studio" else "画面デザイン")
    view = page.frame_locator(f"#{tool} iframe.ui-view-frame") if page.locator(f"#{tool} iframe.ui-view-frame").count() else page
    if tool == "examples":   # 🪶 #1061: ▶ stands in the tools' sections, each fetched when opened; 📖 全部開く fetches every one
        page.locator("#examples-panel .ui-nav-every").first.check()
        expect(page.locator("#examples-panel .ui-nav-section:has(> h2) > template[data-src]")).to_have_count(0, timeout=30000)
    steps = view.locator(f"#{'home' if tool == 'top' else tool}-hint [data-ui-coach-target]")
    observe = "steps => steps.map(step => [step.dataset.uiCoachTarget, !!step.ownerDocument.querySelector(step.dataset.uiCoachTarget)])"
    targets = steps.evaluate_all(observe)
    if tool == "motion":
        # The shell is ready before the video module renders its shared artifact tabs.
        # Await the actual coach targets, then retain the same complete atomic observation.
        for selector, _ in targets:
            expect(view.locator(selector).first).to_be_attached()
        targets = steps.evaluate_all(observe)
    assert targets and all(found for _, found in targets), targets
    if tool in {"pdf-studio", "slide-studio", "simplex-cells", "model-studio", "maps", "worlds", "chat", "motion", "listen-compose", "molecule", "judgment"}:
        page.locator('.ui-chrome [data-menu="help"] > summary').click()
        manual = view.locator(f"#{tool}-manual")
        expect(manual).to_be_visible()
        expect(manual.locator(".aa-mock")).to_have_count(0)      # 🧱 real parts, no drawn control
        expect(manual.locator(".ui-list,.ui-gallery,.ui-accordion").first).to_be_visible()
        page.keyboard.press("Escape")
        expect(manual).not_to_be_visible()
    assert not errors, errors


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("terminal", "github-like"))
@pytest.mark.parametrize("tool,phrase", (("pdf-studio", "印刷では空欄"), ("slide-studio", "上のレイヤー"),
                                         ("simplex-cells", "塗っても値と式は変わらない"), ("model-studio", "mesh3d の JSON")))
def test_document_workshop_manual_rows_open_the_field_they_name(page, site, tool, phrase, width, theme):
    """❓ The parts of the 帳票・スライド・表・3D manuals work: each row or card shows its field on the same view, and 📄 slides fold."""
    receipt = site[0] / "media/tools/receipt.json"
    made = json.loads(receipt.read_text(encoding="utf-8"))["made"] if receipt.is_file() else []
    if tool in ("slide-studio", "simplex-cells") and tool not in made:
        pytest.skip("this build has no checkout of the tool")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 848})
    page.goto(f"/tools/#{tool}")
    page.wait_for_function("tool => uiViews.current === tool && document.querySelector('.ui-chrome[data-js]')", arg=tool)
    choose(page, COLOURS, theme)
    view = page.frame_locator(f"#{tool} iframe.ui-view-frame") if tool == "slide-studio" else page
    manual = view.locator(f"#{tool}-manual")
    opener = page.locator('.ui-chrome [data-menu="help"] > summary')
    opener.click()
    expect(manual).to_contain_text(phrase)
    expect(manual.locator(".aa-mock")).to_have_count(0)
    assert manual.evaluate("sheet => sheet.scrollWidth <= sheet.clientWidth + 1")
    if tool == "slide-studio":                                 # 📽️ the frame starts under the header: scroll the page to its foot
        page.locator("#slide-studio iframe.ui-view-frame").evaluate("frame => frame.scrollIntoView({block: 'end'})")
        slides = manual.locator(".ui-accordion > details")
        slides.nth(1).locator("summary").click()
        expect(slides.nth(0)).not_to_have_attribute("open", "")
        expect(slides.nth(1)).to_have_attribute("open", "")
    if tool == "pdf-studio":
        expect(page.locator("#pdf-studio-case")).to_have_value("library")
        expect(page.locator("#pdf-studio-panel > h1")).to_have_text("📄 申請・PDF工房")
        expect(page.frame_locator("#pdf-studio-preview").locator("h1").first).to_have_text("📚 文書ライブラリ")
        expect(page.locator("#pdf-studio-mode")).to_be_hidden()
        draft = page.locator('#pdf-studio-field-form input[name="applicantName"]')
        # Preserve casebook input through an explicit manual geometry action.
        draft.evaluate("input => { input.value = '架空の下書き'; input.dispatchEvent(new Event('input', {bubbles: true})); }")
    links = manual.locator("a.ui-gallery-card, a.ui-list-row")
    targets = links.evaluate_all("links => links.map(link => link.getAttribute('href'))")
    for i, target in enumerate(targets):
        if not manual.is_visible():
            opener.click()
        links.nth(i).click()
        page.wait_for_function("hash => location.hash === hash", arg=target)
        if manual.is_visible():
            page.keyboard.press("Escape")
        expect(manual).not_to_be_visible()
        expect(page.locator(target)).to_be_in_viewport()
        assert page.evaluate("uiViews.current") == tool
        if tool == "pdf-studio" and target == "#pdf-studio-mode":
            expect(page.locator("#pdf-studio-case")).to_have_value("geometry")
            expect(page.locator("#pdf-studio-mode")).to_be_visible()
    if tool == "pdf-studio":
        choose_library(page, "pdf-studio-case", "library")
        expect(page.locator("#pdf-studio-mode")).to_be_hidden()
        expect(draft).to_have_value("架空の下書き")
    assert not errors, errors


@pytest.mark.parametrize("width", (320, 1280))
def test_simplex_cells_opens_the_existing_editor_table_first(browser, page, site, width):
    receipt = site[0] / "media/tools/receipt.json"
    if not receipt.is_file() or "simplex-cells" not in json.loads(receipt.read_text())["made"]:
        pytest.skip("DRAgoWing checkout not staged")
    page.set_viewport_size({"width": width, "height": 800})
    page.goto("/tools/#simplex-cells")
    page.wait_for_function("uiViews.current === 'simplex-cells'")
    assert page.url.endswith("#simplex-cells")
    assert page.locator("section[data-ui-view]#heatmap").count() == 0
    table = page.locator("#simplex-cells #table-details")
    cells = table.locator("td[contenteditable]")
    matrix_input = {"name": "fixture.json", "mimeType": "application/json",
                    "buffer": b"[[0,1,2],[3,null,4]]"}
    expect(cells.first).to_be_visible()   # ⏳ the editor has drawn its own first table: from here it hears a chosen file
    page.locator("#simplex-cells #file").set_input_files(matrix_input)
    expect(cells.last).to_have_text("4")
    expect(cells.first).to_be_visible()
    fold = page.locator("#simplex-cells #heatmap-settings")   # 🗂️ データ入力と配色: folded until asked for, the figure drawn all the same
    expect(page.locator("#simplex-cells #palette")).to_be_hidden()
    assert table.bounding_box()["y"] < fold.bounding_box()["y"]
    figure = page.locator("#simplex-cells #view svg")
    expect(figure).to_be_visible()
    if width >= 800:   # 🧮 | 🌡️ side by side: the figure is beside the table, above the data controls
        shown, cells_box = figure.bounding_box(), table.bounding_box()
        assert shown["x"] >= cells_box["x"] + cells_box["width"] - 1, (shown, cells_box)
        assert shown["y"] < fold.bounding_box()["y"], (shown, cells_box)
    fold.locator(":scope > summary").click()
    expect(page.locator("#simplex-cells #palette")).to_be_visible()
    # DRAgoWing owns the visible wording; its existing IDs and option values still drive the same controls.
    expect(page.locator('#simplex-cells label[for="zmin"]')).to_have_text("色の下限（空欄は自動）")
    expect(page.locator('#simplex-cells label[for="zmax"]')).to_have_text("色の上限（空欄は自動）")
    expect(page.locator('#simplex-cells #palette option[value="viridis"]')).to_have_text("Viridis 風")
    actions = page.locator("#simplex-cells #heatmap-form .hm-actions:has(#draw-btn) > button").evaluate_all(
        "buttons => buttons.filter(b => b.offsetParent).map(b => Math.round(b.getBoundingClientRect().top))")
    if width >= 800:   # ⚙️ the four setting buttons share one row, none left alone on a second
        assert len(set(actions)) == 1, actions
    if page.locator("#simplex-cells #export-axes").is_checked():   # 🏷️ the figure's own legend is the only one
        expect(page.locator("#simplex-cells #legend")).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert page.locator("#simplex-cells [data-waiting]").count() == 0     # numbers alone are drawn at once
    cells.first.fill("=B1+C1")
    page.locator("#preview-heading").click()
    expect(cells.first).to_have_text("3", timeout=PYODIDE_BOOT_TIMEOUT_MS)                  # 🐍 the first formula starts the room (⏳ until then)
    assert "=B1+C1" in page.locator("#source").input_value()
    # The provider's computed CSV keeps its existing format, while the raw
    # expression remains in the input.
    csv = page.locator('#downloads a[download$=".csv"]')
    expect(csv).to_have_count(1)
    data = csv.evaluate("async a => (await fetch(a.href)).text()")
    assert "3,1,2" in data
    matrix = page.locator('#downloads a[download="matrix.toon"]')   # 📜 the screen's 💾 room answers ui-toon
    expect(matrix).to_have_count(1)
    expect(matrix).to_be_hidden()
    save = page.locator('.ui-chrome [data-menu="save"]')
    save.locator('summary').click()
    expect(save.get_by_role('button', name='🧮 CSV', exact=True)).to_be_visible()
    # The provider row must be the only Excel action and keep the formula-aware export.
    excel = save.get_by_role('button', name='📊 Excel', exact=True)
    expect(excel).to_have_count(1)
    expect(excel).to_be_visible()
    expect(save.locator('[data-chrome-io-row]').get_by_role('button', name='📊 Excel', exact=True)).to_be_visible()
    save.locator('summary').click()
    cells.nth(1).focus()                                  # 🎨 one cell painted, apart from the value palette
    page.locator("#simplex-cells #paint-cell").click()
    expect(cells.nth(1)).to_have_attribute("data-paint", "#FFCC00")
    expect(cells.first).to_have_text("3")
    assert page.locator('#downloads a[download$=".csv"]').evaluate("async a => (await fetch(a.href)).text()") == data
    # A whole design changes only layout and complete labels, not the live
    # contenteditable table, formula, painting, selection, or actual export.
    root = page.locator("#simplex-design-panel")
    settings = page.locator('.ui-chrome [data-menu="settings"]')
    chooser = settings.locator('[data-chrome-choice="simplex-cells-design"]')
    expect(root).to_have_attribute("data-ui-design", "standard")
    expect(root.locator("#simplex-cells-design-choice")).to_be_hidden()
    raw = page.locator("#source").input_value()
    page.evaluate("""() => {
        window.tableBeforeDesign = {table:document.querySelector('#data-table'),
          cell:document.querySelector('td[data-formula="=B1+C1"]'),
          figure:document.querySelector('#view'), source:document.querySelector('#source')};
    }""")
    for theme in ("github-like", "modern"):
        if not settings.evaluate("el=>el.open"):
            settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        for preset, label, gap in (("wide","行","8px"),("standard","➕ 行","16px")):
            chooser.select_option(preset)
            expect(root).to_have_attribute("data-ui-design", preset)
            expect(page.locator("#add-row")).to_have_text(label)
            assert root.locator("[data-simplex-workspace]").evaluate("el => getComputedStyle(el).gap") == gap
            assert page.evaluate("""() => {
              const before=window.tableBeforeDesign;
              return before.table===document.querySelector('#data-table') &&
                before.cell===document.querySelector('td[data-formula="=B1+C1"]') &&
                before.figure===document.querySelector('#view') && before.source===document.querySelector('#source');
            }""")
            assert page.locator("#source").input_value() == raw
            expect(cells.first).to_have_text("3")
            expect(cells.nth(1)).to_have_attribute("data-paint", "#FFCC00")
            assert csv.evaluate("async a => (await fetch(a.href)).text()") == data
            if preset == "wide":
                assert figure.bounding_box()["y"] >= table.bounding_box()["y"] + table.bounding_box()["height"] - 1
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        settings.locator(":scope > summary").click()
    # Paint a formula and a missing cell as well, then change only the rendered order.
    table.locator('td[data-formula="=B1+C1"]').focus()
    page.locator("#simplex-cells #paint-cell").click()
    missing = table.locator('td[title="B2"][data-missing]')
    missing.focus()
    page.locator("#simplex-cells #paint-cell").click()
    page.locator("#simplex-cells #transpose").check()
    page.locator("#simplex-cells #flip-y").check()
    reordered = csv.evaluate("async a => (await fetch(a.href)).text()")
    assert reordered != data
    save.locator('summary').click()
    matrix_save = save.get_by_role('button', name='行列 TOON（元の順序・数式付き）', exact=True)
    with page.expect_download(timeout=PYODIDE_BOOT_TIMEOUT_MS) as saved:   # 🐍 the room starts on this press and writes Ironmate's TOON
        matrix_save.click()
    assert saved.value.suggested_filename == 'matrix.toon'
    toon = saved.value.path().read_text(encoding='utf-8')
    assert '=B1+C1' in toon and 'colors[' in toon and '"#FFCC00"' in toon   # 🎨 Ironmate's `colors` beside z
    with browser.new_context(base_url=site[1], viewport={"width": width, "height": 800}) as fresh:
        reopened = fresh.new_page()
        reopened.goto("/tools/#simplex-cells")
        reopened.wait_for_function("uiViews.current === 'simplex-cells'")
        # A current hash names the view before its imported module binds input
        # events. Use the existing provider readiness marker before file input.
        expect(reopened.locator("#simplex-cells")).to_have_attribute("data-ui-view-ran", "", timeout=30000)
        reopened.locator("#simplex-cells #file").set_input_files({
            "name": saved.value.suggested_filename,
            "mimeType": "text/plain",
            "buffer": saved.value.path().read_bytes(),
        })
        reopened_table = reopened.locator("#simplex-cells #table-details")
        formula = reopened_table.locator('td[title^="A1 "][data-formula="=B1+C1"]')
        expect(formula).to_have_attribute("data-paint", "#FFCC00", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(formula).to_have_text("3", timeout=PYODIDE_BOOT_TIMEOUT_MS)          # 🐍 a new context: the formula waits for its own cold start
        expect(reopened_table.locator('td[title="B2"][data-missing]')).to_have_attribute("data-paint", "#FFCC00")
        reopened_csv = reopened.locator('#downloads a[download$=".csv"]')
        assert reopened_csv.evaluate("async a => (await fetch(a.href)).text()") == data
        reopened.locator("#simplex-cells #heatmap-settings > summary").click()
        reopened.locator("#simplex-cells #transpose").check()
        reopened.locator("#simplex-cells #flip-y").check()
        expect(formula).to_have_attribute("data-paint", "#FFCC00")
        expect(reopened_table.locator('td[title="B2"][data-missing]')).to_have_attribute("data-paint", "#FFCC00")
        assert reopened_csv.evaluate("async a => (await fetch(a.href)).text()") == reordered

    page.locator("#simplex-cells #transpose").uncheck()
    page.locator("#simplex-cells #flip-y").uncheck()
    cells.first.fill("=A1")
    page.locator("#preview-heading").click()
    expect(page.locator("#status")).to_contain_text("循環参照")
    expect(cells.first).to_be_visible()                                    # ✏️ the cells stay there to put right
    page.locator("#simplex-cells #file").set_input_files(matrix_input)
    expect(cells.first).to_have_text("0")
    # Provider's own data reset must not overwrite the design's one preference.
    settings.locator(":scope > summary").click()
    chooser.select_option("wide")
    expect(root).to_have_attribute("data-ui-design", "wide")
    settings.locator(":scope > summary").click()
    page.locator("#reset-draft").click()
    expect(root).to_have_attribute("data-ui-design", "wide")
    assert page.evaluate("localStorage.getItem('pswb-drafts:simplex-cells-design')") == "wide"
    assert page.evaluate("localStorage.getItem('dragowing-heatmap/2:simplex-cells-design')") is None
    page.reload()
    page.wait_for_function("uiViews.current === 'simplex-cells'")
    expect(root).to_have_attribute("data-ui-design", "wide")
    if not settings.evaluate("el=>el.open"):
        settings.locator(":scope > summary").click()
    chooser.select_option("standard")
    expect(root).to_have_attribute("data-ui-design", "standard")
    settings.locator(":scope > summary").click()


@pytest.mark.parametrize("width", (320, 1280))
def test_rich_markdown_headings_of_the_build_are_listed_by_the_side(page, width):
    """🗒️ The build's document carries no 目次 of its own: the side's 🗒️ lists its h2–h4 headings, and a row brings its heading
    into view without leaving the view."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 600})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    expect(page.locator("#rich-markdown-document .rich-markdown-contents")).to_have_count(0)
    headings = page.locator("#rich-markdown-document :is(h2, h3, h4)[id]").evaluate_all(
        "headings => headings.filter(h => h.dataset.part === undefined).map(heading => heading.id)")
    assert headings and len(set(headings)) == len(headings)
    spots = '.ui-chrome [data-menu="spots"]'
    page.locator(spots + " > summary").click()
    listed = page.locator(spots + " li[data-here] a[data-head]").evaluate_all("rows => rows.map(row => row.dataset.head)")
    assert [ident for ident in listed if ident in headings] == headings                 # every heading, in order
    for target in (headings[0], headings[len(headings) // 2], headings[-1]):
        if not page.locator(spots).evaluate("menu => menu.open"):
            page.locator(spots + " > summary").click()
        page.locator(f'{spots} li[data-here] a[data-head="{target}"]').click()
        page.wait_for_function("id => { const box = document.getElementById(id).getBoundingClientRect(); return box.top >= -1 && box.top < innerHeight }", arg=target)
        assert page.evaluate("uiViews.current") == "better-than-word" and page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 1, target
    assert not errors


@pytest.mark.parametrize("width", (320, 1280))
def test_rich_markdown_links_of_typed_text_scroll_inside_the_frame_only(page, width, tmp_path):
    """✍️ Typed text is drawn in the frame with no 目次 of its own: its headings carry ids (not the ones with no text to name
    them), 🗒️ lists its h2–h4 and leads to them, a # link that names nothing does nothing, and what 💾 keeps is the Markdown typed."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 600})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    filler = "\n\n".join(f"段落{number} " + "長い本文です。" * 20 for number in range(1, 9))
    typed = ("# 試す\n\n[→試す](#試す) [→途中](#途中) [→終わり](#終わり)\n\n"
             f"{filler}\n\n## 途中\n\n{filler}\n\n# !!!\n\n# !!!\n\n## 😀\n\n"
             f'<div id="trap" onclick="parent.trapped = 1">raw</div>\n\n### 終わり\n\n{filler}\n\n'
             "[何もしない](#) [どこにも](#none) [外へ](https://example.com/)\n")
    box, live = edit_manuscript(page), page.locator("#rich-markdown-live")
    box.fill(typed)
    expect(live).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)                     # 🐍 the room starts on the first keystroke
    frame = page.frame_locator("#rich-markdown-live")
    expect(frame.locator("h3", has_text="終わり")).to_be_visible()
    expect(frame.locator(".rich-markdown-contents")).to_have_count(0)
    expect(page.locator("#rich-markdown-document")).to_be_hidden()   # the build's document gives way to the typed one
    ids = frame.locator("#rich-markdown-document :is(h1, h2, h3, h4, h5, h6)[id]").evaluate_all("hs => hs.map(h => h.id)")
    assert ids == ["試す", "途中", "終わり"]                          # not # !!!, its -1, nor 😀: no empty or repeated id
    hrefs = ["#" + ident for ident in ids]
    for href in hrefs:
        frame.locator(f'a[href="{href}"]').click()
        seen = _in_view(page, href[1:], "#rich-markdown-live")
        assert -1 <= seen["top"] < seen["bottom"] <= seen["height"] and seen["onTop"], (href, seen)
        assert seen["hash"] == "#better-than-word" and seen["wide"] <= 1 and seen["motion"][1:] == ["0s", "none"], (href, seen)
        assert live.evaluate("f => f.contentDocument.location.href") == "about:srcdoc"
    page.evaluate("window.scrollTo(0, 0)")
    page.click('.ui-chrome [data-menu="spots"] > summary')            # 🗒️ lists the typed h2–h4 too, read again as it opens
    listed = page.locator('.ui-chrome .ui-world-spots li[data-here] a[data-frame-head]')
    expect(listed).to_have_count(2)
    assert listed.evaluate_all("as => as.map(a => [a.dataset.frameHead, a.textContent.trim()])") == [["途中", "途中"], ["終わり", "終わり"]]
    listed.last.click()
    expect(page.locator('.ui-chrome [data-menu="spots"]')).not_to_have_attribute("open", "")
    seen = _in_view(page, "終わり", "#rich-markdown-live")
    assert -1 <= seen["top"] < seen["bottom"] <= seen["height"] and seen["onTop"] and seen["hash"] == "#better-than-word", seen
    page.evaluate("window.scrollTo(0, 0)")
    before = page.evaluate("[scrollX, scrollY]")
    for label in ("何もしない", "どこにも"):                                # # alone and an id that is not there: no navigation and no scroll
        frame.locator("a", has_text=label).dispatch_event("click")      # (a real click would scroll the link into view itself)
        assert live.evaluate("f => f.contentDocument.location.href") == "about:srcdoc" and page.evaluate("location.hash") == "#better-than-word"
    assert page.evaluate("[window.trapped === undefined, [scrollX, scrollY]]") == [True, before]
    page.context.route("https://example.com/**", lambda route: route.fulfill(status=200, content_type="text/html", body="<title>outside</title>"))
    with page.context.expect_page() as outside:                    # an outside link still leaves in a tab of its own
        frame.locator("a", has_text="外へ").click()
    assert outside.value.url == "https://example.com/"
    outside.value.close()
    page.click('.ui-chrome [data-menu="save"] > summary')
    with page.expect_download(timeout=60000) as download:
        page.click('.ui-chrome [data-menu="save"] [data-chrome-action="markdown"]:visible')
    assert download.value.suggested_filename == "試す.md" and Path(download.value.path()).read_text(encoding="utf-8") == typed
    assert not errors


def _resolved(page, id, frame=None):
    """What ``getElementById`` finds first for ``id`` in the page, or in the frame: its tag, and whether it is a heading."""
    return page.evaluate("""([id, frame]) => {
      const scope = frame ? document.querySelector(frame).contentDocument : document, element = scope.getElementById(id);
      return element && [element.localName, /^h[1-6]$/.test(element.localName)];
    }""", [id, frame])


def test_a_search_and_page_links_act_in_the_page_and_in_the_frame(page):
    """🔍 🧰 The page parts 🗃️ shows are drawn in the page, and in the scriptless frame once ▶ has put them in the editor: at both the search
    opens the address its form names in a tab of its own, and a link to another page of this screen opens that page."""
    page.set_viewport_size({"width": 390, "height": 844})
    page.context.route("https://github.com/**", lambda route: route.fulfill(status=200, content_type="text/html", body="<title>search</title>"))
    frame = page.frame_locator("#rich-markdown-live")
    catalogue = every_kind(page, "blocks")
    for framed, article in ((False, catalogue.locator(".markdown-card").filter(has_text="🧭 進む")), (True, frame.locator("#rich-markdown-document"))):
        if framed:
            page.goto("/tools/#examples-better-than-word")
            page.wait_for_function("uiViews.current === 'examples'")
            catalogue.locator("[data-example]").filter(has_text="🧭 進む").locator("[data-example-open]").click()
            expect(article).to_contain_text("🧭 進む", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        article.locator(".ui-tabs label").filter(has_text="🧭 進む").click()
        search = article.locator("form.ui-search")
        expect(search).to_be_visible()
        box = search.locator("input[type=search]")
        for words, press in (("a b&c", lambda: search.get_by_role("button").click()), ("鍵", lambda: box.press("Enter"))):
            box.fill(words)
            with page.context.expect_page() as opened:
                press()
            assert opened.value.url == "https://github.com/search?" + urllib.parse.urlencode({"q": words, "type": "repositories"})
            opened.value.close()
        article.get_by_role("link", name="📄 申請・PDF工房").first.click()
        page.wait_for_function("uiViews.current === 'pdf-studio'")


@pytest.mark.parametrize("width", (320, 1280))
def test_rich_markdown_contents_never_land_on_an_element_that_is_not_the_heading(page, width):
    """The provider disambiguates headings from raw HTML and the enclosing view, including nested Markdown."""

    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 600})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    filler = "\n\n".join(f"段落{number} " + "長い本文です。" * 20 for number in range(1, 7))
    typed = ("[1](#試す) [2](#foo-1) [3](#rich-markdown-document-1) [4](#foo-2) [5](#途中)\n\n"
             f"# 試す\n\n{filler}\n\n<p id='foo'>RAW-P</p>\n\n# Foo\n\n{filler}\n\n# rich markdown document\n\n{filler}\n\n"
             f'<article markdown="1">\n\n## Foo\n\n{filler}\n\n</article>\n\n'
             "## 途中\n\n終わり\n")
    edit_manuscript(page).fill(typed)
    live = page.locator("#rich-markdown-live")
    expect(live).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
    frame = page.frame_locator("#rich-markdown-live")
    expect(frame.locator("h2", has_text="途中")).to_be_visible()
    expected = {"#試す": "h1", "#foo-1": "h1", "#rich-markdown-document-1": "h1", "#foo-2": "h2", "#途中": "h2"}
    ids = frame.locator("#rich-markdown-document :is(h1, h2, h3, h4, h5, h6)[id]").evaluate_all("hs => hs.map(h => h.id)")
    assert ["#" + ident for ident in ids] == list(expected)
    assert frame.locator("h1", has_text="Foo").get_attribute("id") == "foo-1"
    assert frame.locator("h1", has_text="rich markdown document").get_attribute("id") == "rich-markdown-document-1"
    assert frame.locator("article article h2", has_text="Foo").get_attribute("id") == "foo-2"
    assert live.evaluate("""f => {
      const ids = [...f.contentDocument.querySelectorAll('[id]')].map(e => e.id);
      return ids.length === new Set(ids).size;
    }""")
    assert _resolved(page, "foo", "#rich-markdown-live") == ["p", False]                  # the raw paragraph, not the heading
    assert _resolved(page, "rich-markdown-document", "#rich-markdown-live") == ["article", False]   # the frame's wrapper
    for href, tag in expected.items():
        frame.locator(f'a[href="{href}"]').click()
        seen = _in_view(page, href[1:], "#rich-markdown-live")
        assert -1 <= seen["top"] < seen["bottom"] <= seen["height"] and seen["onTop"], (href, seen)
        assert _resolved(page, href[1:], "#rich-markdown-live") == [tag, True]
        assert seen["wide"] <= 1 and page.evaluate("location.hash") == "#better-than-word"
    # a link in the document to an id that stands before it (the frame's wrapper, the raw paragraph): nothing moves
    frame.locator("#rich-markdown-document").evaluate("""article => article.insertAdjacentHTML('beforeend',
      '<p><a id="wrapper-link" href="#rich-markdown-document">枠</a> <a id="raw-link" href="#foo">生</a></p>')""")
    # Wait for the native frame ResizeObserver to commit the newly inserted paragraph.
    page.wait_for_function("""() => {
      const frame = document.querySelector('#rich-markdown-live');
      return parseFloat(frame.style.height) === Math.ceil(frame.contentDocument.body.getBoundingClientRect().height);
    }""")
    # A zero inner scroll can hide an erroneous jump of the outer page. Observe the
    # target's actual call as well, while retaining the original exact scroll check.
    live.evaluate("""f => {
      f.contentWindow.anchorJumps = [];
      for (const id of ['rich-markdown-document', 'foo']) {
        const el = f.contentDocument.getElementById(id), jump = el.scrollIntoView;
        el.scrollIntoView = function(...args) { f.contentWindow.anchorJumps.push(id); return jump.apply(this, args); };
      }
    }""")
    before = live.evaluate("f => [f.contentDocument.documentElement.scrollTop, f.contentDocument.body.scrollTop]")
    before_host = page.evaluate("[scrollX, scrollY]")
    for probe in ("wrapper-link", "raw-link"):
        frame.locator("#" + probe).dispatch_event("click")
        assert live.evaluate("f => f.contentWindow.anchorJumps") == []
        assert live.evaluate("f => [f.contentDocument.documentElement.scrollTop, f.contentDocument.body.scrollTop]") == before
        assert page.evaluate("[scrollX, scrollY]") == before_host
        assert live.evaluate("f => f.contentDocument.location.href") == "about:srcdoc"
    # Canonically rendered footnotes remain navigable in both directions, even though
    # neither destination is a heading. The page-1 link has its existing separate test.
    page.locator("#rich-markdown-source").fill("# 脚注\n\n本文[^n]\n\n[^n]: 注釈")
    expect(frame.locator("section.footnotes li#fn-n")).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
    live.evaluate("""f => {
      f.contentWindow.anchorJumps = [];
      for (const id of ['fn-n', 'fnref-n']) {
        const el = f.contentDocument.getElementById(id), jump = el.scrollIntoView;
        el.scrollIntoView = function(...args) { f.contentWindow.anchorJumps.push(id); return jump.apply(this, args); };
      }
    }""")
    frame.locator('sup.footnote-ref > a').dispatch_event("click")
    frame.locator('a.footnote-backref').dispatch_event("click")
    assert live.evaluate("f => f.contentWindow.anchorJumps") == ["fn-n", "fnref-n"]
    assert not errors


@contextmanager
def preserved_native_controls(scope, *, exclude=None, attributes=()):
    """Keep BTK's native-operation snapshot only for one layout-only transition sequence."""
    snapshot = capture_native_controls(scope, exclude=exclude, attributes=attributes)
    try:
        yield snapshot
    finally:
        snapshot.dispose()


def _assert_preserved_native_controls(snapshot):
    receipt = compare_native_controls(snapshot)
    assert receipt["ok"], receipt  # only field names/indices, never the controls' values


def fixed_document_design(page, tool, field, frame_selector, workspace_selector, movable, label_selector, labels):
    """A whole design preference must not detach the focused editor or live preview document."""
    root = page.locator(f'[data-ui-design-scope="{tool}"]')
    local = root.locator(f'#{tool}-design-choice')
    workspace = root.locator(workspace_selector)
    common = f'[data-chrome-choice="{tool}-design"]'
    expect(local).to_be_hidden()
    expect(root).to_have_attribute("data-ui-design", "standard")
    field.focus()
    field.press("Tab")
    page.evaluate("window.designTabTarget=document.activeElement")
    field.focus()
    selection = field.evaluate("""el=>{el.setSelectionRange(1,Math.min(3,el.value.length));
      window.documentDesignField=el;window.documentDesignBlur=0;
      el.addEventListener('blur',()=>window.documentDesignBlur++);return [el.selectionStart,el.selectionEnd]}""")
    page.evaluate("""selector=>{const frame=document.querySelector(selector);
      window.documentDesignFrame=frame;window.documentDesignFrameDoc=frame.contentDocument;}""", frame_selector)
    start = field.input_value()
    card_selector = ('#rich-markdown-workspace>details' if tool == "better-than-word"
                     else '#pdf-studio-field-form fieldset>label')
    card = root.locator(card_selector).first
    border0 = card.evaluate("el=>getComputedStyle(el).borderTopWidth")
    # The card design also styles the inspector and forms outside the editor/preview workspace.
    with preserved_native_controls(root, exclude="[data-ui-design-local]",
            attributes=("data-chrome-io", "data-chrome-copy", "data-pdf-text-reset")) as native:
        for design, text in (("review",labels[1]),("cards",labels[1]),("standard",labels[0])):
            # The native preference's input is the same provider operation the common header dispatches.
            local.evaluate("(el,v)=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}))}", design)
            expect(root).to_have_attribute("data-ui-design", design)
            expect(root.locator(label_selector)).to_have_text(text)
            expect(page.locator(common)).to_have_value(design)
            assert workspace.locator(":scope > [data-ui-design-region]").evaluate_all("es=>es.map(e=>e.dataset.uiDesignRegion)") == [movable,"preview"]
            assert field.evaluate("el=>[el.selectionStart,el.selectionEnd]") == selection
            assert field.evaluate("el=>el===window.documentDesignField && document.activeElement===el && window.documentDesignBlur===0")
            expect(field).to_have_value(start)
            assert page.evaluate("""selector=> {const frame=document.querySelector(selector);
              return frame===window.documentDesignFrame && frame.contentDocument===window.documentDesignFrameDoc;}""", frame_selector)
            if design in ("review","cards"):
                assert workspace.evaluate("el=>getComputedStyle(el).gap") == ("24px" if design == "review" else "16px")
                boxes = [pane.bounding_box() for pane in workspace.locator(":scope > [data-ui-design-region]").all()]
                if page.viewport_size["width"] >= 901:
                    assert boxes[1]["x"] >= boxes[0]["x"] + boxes[0]["width"] - 1
                    assert abs(boxes[1]["y"]-boxes[0]["y"]) <= 1
                elif tool == "pdf-studio":
                    assert boxes[0]["y"] >= boxes[1]["y"] + boxes[1]["height"] - 1
                else:
                    assert boxes[1]["y"] >= boxes[0]["y"] + boxes[0]["height"] - 1
            if design == "cards":
                assert card.evaluate("el=>[getComputedStyle(el).borderTopWidth,getComputedStyle(el).paddingTop]") == ["1px","12px"]
                if tool == "better-than-word":
                    inspector = root.locator('[data-studio-inspector="rich-markdown-inspector"]')
                    assert inspector.evaluate("el=>getComputedStyle(el).borderTopWidth") == "1px"
                    assert inspector.locator(".object-element-appearance").evaluate("el=>getComputedStyle(el).display") == "grid"
                else:
                    assert root.locator("#pdf-studio-field-form").evaluate("el=>getComputedStyle(el).display") == "grid"
            else:
                assert card.evaluate("el=>getComputedStyle(el).borderTopWidth") == border0
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            _assert_preserved_native_controls(native)
        # Switch while editing again and prove subsequent native Tab order is unchanged.
        local.evaluate("el=>{el.value='cards';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        expect(root).to_have_attribute("data-ui-design", "cards")
        _assert_preserved_native_controls(native)
        field.press("Tab")
        assert page.evaluate("document.activeElement===window.designTabTarget")
        # Test the actual visible common settings control as well, leaving standard selected.
        choose(page, common, "standard")
        expect(root).to_have_attribute("data-ui-design", "standard")
        page.locator('.ui-chrome [data-menu="settings"] > summary').click()
        expect(field).to_have_value(start)
        _assert_preserved_native_controls(native)


@pytest.mark.parametrize("width", [320, 1280])
def test_rich_markdown_exports_one_paged_html_without_changing_the_editor(page, width, tmp_path):
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    source = edit_manuscript(page)
    manuscript = """# 数式のページ

```toon
math:
  frac[2]: x,2
```

```text
---
```

---

---

## グラフのページ

```toon
"multi-series":
  title: 復元の完全性
  x_title: セクション番号
  series[2]:
    - name: 正常
      color: "#15803d"
      x[3]: 0,1,2
      y[3]: 1,2,3
    - name: 異常
      color: "#b91c1c"
      x[3]: 0,1,2
      y[3]: 3,2,1
```

[最初のページへ](#page-1)
"""
    live = page.frame_locator("#rich-markdown-live")
    menu = '.ui-chrome [data-menu="save"]'

    def save(text, name):
        source.fill(text)
        if not page.locator(menu).evaluate("d => d.open"):
            page.locator(menu + " > summary").click()
        with page.expect_download(timeout=60000) as event:
            page.locator(menu + ' [data-chrome-action="paged-html"]:visible').click()
        assert event.value.suggested_filename == "markdown-pages.html"
        target = tmp_path / name
        event.value.save_as(target)
        expect(source).to_have_value(text)
        return target

    target = save(manuscript, "pages.html")
    expect(live.locator("hr")).to_have_count(2, timeout=60000)
    expect(live.locator(".markdown-page")).to_have_count(0)
    page.locator('[data-studio-inspector="rich-markdown-inspector"]:not([open]) > summary').click()
    layer = page.locator("#rich-markdown-layer")
    layer.select_option("paged")
    preview = live.locator("section.markdown-page")
    expect(preview).to_have_count(3)
    nav = page.locator("#rich-markdown-page-nav")
    tabs = nav.locator("[data-ui-artifact-tab]")
    expect(tabs).to_have_count(3)
    expect(tabs.first).to_have_attribute("aria-current","page")
    tabs.nth(1).click()  # even a deliberate empty completed page is a real page
    expect(tabs.nth(1)).to_have_attribute("aria-current","page")
    pager = nav.locator("#rich-markdown-page-pager")
    pin = nav.locator("[data-ui-operation-pin]")
    pin.click()
    pager.locator('[data-ui-pager-part="next"]').click()
    expect(tabs.nth(2)).to_have_attribute("aria-current","page")
    pager.locator('[data-ui-pager-part="prev"]').click()
    expect(tabs.nth(1)).to_have_attribute("aria-current","page")
    pin.click()
    tabs.last.click()
    live.locator('a[href="#page-1"]').click()
    expect(tabs.first).to_have_attribute("aria-current", "page")
    # Selecting a completed page does not alter the authored full-document export.
    tabs.last.click()
    if not page.locator(menu).evaluate("d => d.open"):
        page.locator(menu + " > summary").click()
    with page.expect_download(timeout=60000) as selected_export:
        page.locator(menu + ' [data-chrome-action="paged-html"]:visible').click()
    assert Path(selected_export.value.path()).read_bytes() == target.read_bytes()
    expect(preview.first.locator("pre code")).to_have_text("---")
    expect(preview.nth(1)).to_be_empty()
    expect(preview.last.locator(".dragowing-figure svg")).to_be_visible()
    expect(source).to_have_value(manuscript)
    edited = manuscript + "\n---\n\n## 追記\n"
    source.fill(edited)
    expect(preview).to_have_count(4)
    expect(tabs).to_have_count(4)
    expect(preview.last.locator("h2")).to_have_text("追記")
    layer.select_option("")
    expect(nav).to_be_hidden()
    expect(live.locator("hr")).to_have_count(3)
    expect(preview).to_have_count(0)
    expect(source).to_have_value(edited)
    # Native unsaved edit, same document/frame/selection in both whole designs, then undo.
    source.focus()
    source.press("Control+End")
    suffix = "\n\n## デザイン確認\n"
    page.keyboard.insert_text(suffix)
    expect(source).to_have_value(edited + suffix)
    expect(live.locator("h2",has_text="デザイン確認")).to_have_count(1,timeout=60000)
    for theme in ("terminal","github-like"):
        choose(page,COLOURS,theme)
        page.locator('.ui-chrome [data-menu="settings"] > summary').click()
        fixed_document_design(page,"better-than-word",source,"#rich-markdown-live","#rich-markdown-workspace","editor",
                              '[data-ui-design-region="editor"] > summary',("✍️ Markdown 原稿を編集","Markdown 原稿を編集"))
    source.focus()
    source.press("Control+z")
    expect(source).to_have_value(edited)
    expect(live.locator("h2",has_text="デザイン確認")).to_have_count(0,timeout=60000)
    # Real export is independent of presentation preference.
    chosen = '[data-chrome-choice="better-than-word-design"]'
    choose(page,chosen,"review")
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    review_export = save(edited,"review-pages.html")
    choose(page,chosen,"cards")
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    cards_export = save(edited,"cards-pages.html")
    assert cards_export.read_bytes() == review_export.read_bytes()
    choose(page,chosen,"standard")
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    standard_export = save(edited,"standard-pages.html")
    assert review_export.read_bytes() == standard_export.read_bytes()
    assert b"data-ui-design" not in review_export.read_bytes()

    exported = page.context.new_page()
    try:
        exported.set_viewport_size({"width": width, "height": 848})
        exported.goto(target.as_uri())
        sections = exported.locator("section.markdown-page")
        expect(sections).to_have_count(3)
        expect(sections.nth(0).locator("math mfrac")).to_be_visible()
        expect(sections.nth(0).locator("pre code")).to_have_text("---")
        expect(sections.nth(1)).to_be_empty()
        expect(sections.nth(2).locator(".dragowing-figure svg")).to_be_visible()
        assert exported.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        sections.nth(2).get_by_role("link", name="最初のページへ").click()
        assert exported.evaluate("location.hash") == "#page-1"
        exported.emulate_media(media="print")
        assert sections.evaluate_all("nodes => nodes.map(n => getComputedStyle(n).breakBefore)") == ["auto", "page", "page"]
        if width == 1280:
            exported.pdf(path=tmp_path / "pages.pdf", prefer_css_page_size=True)
        exported.goto(save("# 1ページだけ", "single.html").as_uri())
        expect(exported.locator("section.markdown-page")).to_have_count(1)
    finally:
        exported.close()


@pytest.fixture
def document_library_page(request, browser):
    """Aoi's existing STUDIO_ORIGIN handoff can reuse its exact staged site."""
    import os

    origin = os.getenv("STUDIO_ORIGIN")
    if not origin:
        yield request.getfixturevalue("page")
        return
    with browser.new_context(base_url=origin, service_workers="block") as context:
        tab = context.new_page()
        tab.route("**/*", lambda route: route.continue_()
                  if route.request.url.startswith(origin.rstrip("/") + "/") or route.request.url.startswith("file:")
                  else route.abort())
        yield tab


@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])   # each width once, each theme once
def test_document_library_values_to_pdf(document_library_page, width, theme, tmp_path):
    """Aoi delegates this exact Portfolio/BTK acceptance test; no Worker or network needed."""
    page = document_library_page
    import subprocess
    from btk import check_pdf
    from tools import rich_markdown as rich

    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    expect(page.locator("#rich-markdown-fields")).to_have_count(0)
    expect(page.locator('#rich-markdown-case option[value="document-library"]')).to_have_count(0)
    source = rich.read(rich.DOCUMENT_LIBRARY)
    page.goto("/tools/#better-than-word?edit=document-library")
    page.wait_for_function("uiViews.current === 'pdf-studio'")
    expect(page.locator("#pdf-studio-original-edit")).to_have_attribute("open", "")
    page.goto("/tools/#pdf-studio")
    page.wait_for_function("uiViews.current === 'pdf-studio'")
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    fields = page.locator("#pdf-studio-fields")
    expect(fields).to_be_visible()
    expect(fields.locator("input")).to_have_count(17)
    expect(page.locator("#pdf-studio-source")).to_have_value(source)
    menu = page.locator('.ui-chrome [data-menu="save"]')

    def save_action(key):
        if not menu.evaluate("d => d.open"):
            menu.locator("> summary").click()
        menu.locator(f'[data-chrome-action="{key}"]:visible').click()

    # Missing required values must not silently produce a filled document.
    save_action("paged-html")
    expect(page.locator("#pdf-studio-status")).to_contain_text("免許状の区分")
    fields.locator('[name="licenseType"]').fill("DEMO-LIC")
    fields.locator('[data-ontology="urn:portfolio:document-field:applicantName"]').fill("架空 花子")
    fields.locator('[name="address"]').fill("架空市 TEST-ADDR")
    fields.locator('[name="contact"]').fill("A | B & <script>危険</script>")
    fields.locator('[data-ontology="urn:portfolio:document-field:catalogRecorder"]').fill("DEMO-REC")
    # An exact duplicate of another variable marker is literal, not recursively expanded.
    fields.locator('[name="catalogNote"]').fill("［applicantName］")
    fields.locator('[name="catalogNote"]').press("Tab")  # commit native change, not just input
    private_values = ("DEMO-LIC", "架空 花子", "TEST-ADDR", "DEMO-REC", "［applicantName］")
    saved_history = page.evaluate("localStorage.getItem('pswb-clip') || ''")
    assert all(text not in saved_history for text in private_values)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")

    # Leaving the document screen must park, not reset, the field form.
    page.evaluate("location.hash = 'maps'")
    page.wait_for_function("() => uiViews.current === 'maps' && !document.getElementById('pdf-studio').childNodes.length")
    page.evaluate("location.hash = 'pdf-studio'")
    expect(fields).to_be_visible()
    expect(page.locator("#pdf-studio-source")).to_have_value(source)
    expect(fields.locator('[name="applicantName"]')).to_have_value("架空 花子")
    expect(fields.locator('[name="catalogNote"]')).to_have_value("［applicantName］")

    with page.expect_download() as event:
        save_action("paged-html")
    target = tmp_path / "filled.html"
    event.value.save_as(target)
    expect(page.locator("#pdf-studio-source")).to_have_value(source)
    expect(fields.locator('[name="applicantName"]')).to_have_value("架空 花子")
    assert not any("/pyodide@" in url or url.endswith("/rich-markdown/python.json") for url in requests)
    pdf = tmp_path / "filled.pdf"
    exported = page.context.new_page()
    try:
        exported.goto(target.as_uri())
        sections = exported.locator("section.markdown-page")
        expect(sections).to_have_count(2)
        for name, value in (("licenseType", "DEMO-LIC"), ("applicantName", "架空 花子"),
                            ("address", "架空市 TEST-ADDR"), ("contact", "A | B & <script>危険</script>"),
                            ("catalogRecorder", "DEMO-REC"), ("catalogNote", "［applicantName］"),
                            ("subject", "")):
            expect(exported.locator(f'[data-document-field="{name}"]')).to_have_text(value)
        assert exported.locator("script").count() == 0
        expect(sections.last.locator("h2")).to_contain_text("文化財資料")
        exported.emulate_media(media="print")
        assert sections.evaluate_all("nodes => nodes.map(n => getComputedStyle(n).breakBefore)") == ["auto", "page"]
        exported.pdf(path=pdf, prefer_css_page_size=True)
    finally:
        exported.close()

    # The PDF path uses the same HTML, not a duplicate PDF renderer or parser.
    # BTK validates the complete Chromium artifact; use installed Poppler tools
    # for page-by-page text if available, without adding a runtime dependency.
    check_pdf(pdf.read_bytes())
    # Headless Chromium completes the same native print request. The OS's
    # Save-as-PDF dialog itself is deliberately not automated.
    save_action("pdf-print")
    expect(page.locator("#pdf-studio-status")).to_have_text("📄 印刷")
    expect(page.locator("#pdf-studio-source")).to_have_value(source)
    expect(fields.locator('[name="applicantName"]')).to_have_value("架空 花子")

    # Switching case previews does not clear the independently retained application values.
    choose_library(page, "pdf-studio-case", "geometry")
    expect(fields).to_be_hidden()
    choose_library(page, "pdf-studio-case", "library")
    expect(fields).to_be_visible()
    expect(fields.locator('[name="applicantName"]')).to_have_value("架空 花子")
    expect(fields.locator('[name="catalogNote"]')).to_have_value("［applicantName］")
    fields.locator('button[type="reset"]').click()
    for input_ in fields.locator("input").all():
        expect(input_).to_have_value("")
    save_action("paged-html")
    expect(page.locator("#pdf-studio-status")).to_contain_text("免許状の区分")
    fields.locator('[name="applicantName"]').fill("TEST-RESET")
    fields.locator('button[type="reset"]').click()
    expect(fields.locator('[name="applicantName"]')).to_have_value("")

    # The ordinary input history still works, across navigation and a reload.
    page.goto("/tools/#judgment")
    normal = page.locator("#search-text")
    normal.fill("PUBLIC-HISTORY-CONTROL")
    normal.press("Tab")
    history = page.locator('.ui-chrome [data-clip-held] [data-clip-copy]')
    expect(history.first).to_contain_text("PUBLIC-HISTORY-CONTROL")
    page.reload()
    expect(history.first).to_contain_text("PUBLIC-HISTORY-CONTROL")
    saved_history = page.evaluate("localStorage.getItem('pswb-clip') || ''")
    assert "PUBLIC-HISTORY-CONTROL" in saved_history
    assert all(text not in saved_history for text in private_values)

    if not shutil.which("pdfinfo") or not shutil.which("pdftotext"):
        pytest.skip("BTK PDF rendered; page count and text require existing Poppler executables")
    info = subprocess.check_output(["pdfinfo", str(pdf)], text=True, timeout=30)
    assert re.search(r"^Pages:\s+2\s*$", info, re.M), info
    texts = [subprocess.check_output(["pdftotext", "-f", str(n), "-l", str(n), "-layout", str(pdf), "-"],
                                     text=True, timeout=30) for n in range(1, 3)]
    for marker in ("DEMO-LIC", "架空花子", "TEST-ADDR", "危険"):
        assert marker in "".join(texts[0].split()), texts[0]
    assert "DEMO-REC" in texts[1] and "DEMO-LIC" not in texts[1]
    assert "DEMO-REC" not in texts[0]
    assert "［subject］" not in "".join(texts)




@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "modern"))
def test_search_shows_four_concepts_and_controls_above_the_door(page, width, theme):
    page.set_viewport_size({"width": width, "height": 937})
    page.goto("/tools/#judgment")
    page.wait_for_function("uiViews.current === 'judgment' && document.getElementById('judgment').hasAttribute('data-ui-view-ran')")
    choose(page, COLOURS, theme)
    menu = page.locator('.ui-chrome [data-menu="settings"]')
    if menu.evaluate("el=>el.open"):
        menu.locator("> summary").click()
    picture = page.locator("#search-image")
    expect(picture).to_be_hidden()
    assert picture.get_attribute("src") is None  # non-image material keeps the real crop target dormant
    page.locator("#search-text").fill("カメは同じ体重の他の爬虫類より平均寿命が長いのか")
    page.locator("#search-concept-extract").click()
    concepts = page.locator("#search-concepts")
    assert len(concepts.input_value().splitlines()) == 4
    # 💾 #808: the tool's own TOON ask starts the save room, which only writes its ⏳ 🐍; it never opens 💾 by itself
    expect(page.locator('.ui-chrome [data-menu="save"]')).not_to_have_attribute("open", "")
    assert concepts.evaluate("e=>e.scrollHeight<=e.clientHeight+1"), concepts.evaluate("e=>[e.scrollHeight,e.clientHeight]")
    pad = page.locator("#judgment main").evaluate("e => parseFloat(getComputedStyle(e).paddingBottom)")
    foot_h = page.locator(".ui-door-foot").evaluate("e => e.getBoundingClientRect().height")
    assert pad + 0.5 >= foot_h, (pad, foot_h)   # 🚪 #830: main clears the sticky foot
    for selector in ("#search-place", "#search-capture", "#search-accuracy", "#search-toon-button", "#search-cut > summary"):
        assert page.locator(selector).evaluate("""e=>{
          e.scrollIntoView({block:'end'});const r=e.getBoundingClientRect(), foot=document.querySelector('.ui-door-foot').getBoundingClientRect();
          return r.bottom<=foot.top+1 && e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        }"""), selector
    # 🧭 #808: 💾 left open on #judgment closes on the way to #motion, and lists #motion's own rows there (as #motion opened afresh)
    save = page.locator('.ui-chrome [data-menu="save"]')
    rows = """() => [...document.querySelectorAll('.ui-chrome [data-menu=save] .ui-world-rows :is(a,button)')]
        .filter(n => !n.closest('[hidden]')).map(n => n.textContent.trim())"""
    # the chrome bound (data-js: its ui-chrome-ready re-hosts the view in the same task) and not waiting on the view
    settled = """uiViews.current === 'motion' && document.querySelector('.ui-chrome[data-js]') && !document.querySelector('.ui-chrome').hasAttribute('data-ui-view-loading')
        && (document.getElementById('motion').hasAttribute('data-ui-view-ran') || !!document.querySelector('#motion iframe.ui-view-frame'))"""

    def motion_rows():   # the rows 💾 holds for the view, read without opening it
        page.wait_for_function(settled)
        return page.evaluate(rows)

    save.locator("> summary").click()
    expect(save).to_have_attribute("open", "")
    page.evaluate("location.hash = '#motion'")
    page.wait_for_function(settled)
    expect(save).not_to_have_attribute("open", "")
    routed = motion_rows()
    page.goto("/tools/#motion")
    assert routed == motion_rows(), routed


@pytest.mark.parametrize("width", (320, 1280))
def test_workshop_question_searches_only_user_selected_concepts(page, width):
    page.add_init_script(r"""
      window.evidenceTerms = [];
      window.copiedJudgmentMaterial = [];
      Object.defineProperty(navigator, 'clipboard', {configurable:true,value:{
        write: async items => { for (const item of items) window.copiedJudgmentMaterial.push(await (await item.getType('text/plain')).text()); },
        writeText: async text => { window.copiedJudgmentMaterial.push(text); }
      }});
      document.addEventListener('ui-workshop-evidence', event => {
        event.preventDefault(); event.stopImmediatePropagation();
        const {term, lang, resolve} = event.detail;
        window.evidenceTerms.push([term, lang]);
        const rows = [
          {term, tool:"fetch_wikipedia_article", status:"found", sources:[
            {title:term, url:"https://ja.wikipedia.org/wiki/"+encodeURIComponent(term),
             excerpt:"資料本文", kind:"article"}]},
          {term, tool:"search_wikidata", status:term === "成功" ? "empty" : "unavailable", sources:[]},
        ];
        if (term === "遅延") window.releaseEvidence = () => resolve(rows);
        else resolve(rows);
      }, true);
      document.addEventListener('ui-toon', event => {
        if (event.detail?.op !== 'dump' || !Object.hasOwn(event.detail.input ?? {}, 'entries')) return;
        event.preventDefault(); event.stopImmediatePropagation();
        const snapshot = JSON.stringify(event.detail.input);
        if (window.holdEvidenceToon && event.detail.input.research?.results.length === 2) {
          window.holdEvidenceToon = false;
          window.releaseEvidenceToon = () => event.detail.resolve(snapshot);
        } else event.detail.resolve(snapshot);
      }, true);
    """)
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#judgment")
    page.wait_for_function("uiViews.current === 'judgment'")
    draft, concepts = page.locator("#search-text"), page.locator("#search-concepts")
    candidate_view = page.locator("#search-concept-candidates")
    for question, expected, local_only in (
        ("カメは同じ体重の他の爬虫類より平均寿命が長いのか",
         ["カメ", "体重", "爬虫類", "平均寿命"], ["同じ", "他の"]),
        ("カメは野生と飼育下で平均寿命が違うのか",
         ["カメ", "野生", "飼育下", "平均寿命"], ["違う"]),
        ("イヌとネコで平均寿命はどう違う？",
         ["イヌ", "ネコ", "平均寿命"], []),
    ):
        draft.fill(question)
        page.locator("#search-concept-extract").click()
        selected = concepts.input_value().splitlines()
        assert all(term in selected for term in expected), selected
        assert len(selected) <= 4
        for term in local_only:
            expect(candidate_view).to_contain_text(term)
            expect(candidate_view.get_by_role("button", name=term)).to_have_attribute("aria-pressed", "false")
        for term in selected:
            expect(candidate_view.get_by_role("button", name=term)).to_have_attribute("aria-pressed", "true")
        assert page.evaluate("window.evidenceTerms") == []
    # Features are at most ten; explicit selected terms remain editable and
    # only those four or fewer are sent. The export preserves the whole question.
    long_question = "温度 圧力 湿度 酸素 二酸化炭素 水素 風速 風向 地磁気 電圧 電流 電力 照度"
    draft.fill(long_question)
    page.locator("#search-concept-extract").click()
    expect(candidate_view.get_by_role("button")).to_have_count(10)
    assert concepts.input_value().splitlines() == long_question.split()[:4]
    assert draft.input_value() == long_question and page.evaluate("window.evidenceTerms") == []
    concepts.fill("温度")
    page.locator("#search-evidence").click()
    page.wait_for_function("""() => { const raw=document.querySelector('#search-toon').textContent;
      return raw && JSON.parse(raw).research?.results.length === 2; }""")
    record = json.loads(page.locator("#search-toon").text_content())
    assert record["research"]["question"] == long_question
    assert record["research"]["candidates"] == long_question.split()[:10]
    assert record["research"]["terms"] == ["温度"]
    assert page.evaluate("window.evidenceTerms.splice(0)") == [["温度", "ja"]]
    for question in ("比較して詳しく教えてください。おすすめは何ですか？", "Monday January 1 2027 at 10:30 AM", "午前10時30分", "10:30 AM"):
        draft.fill(question)
        page.locator("#search-concept-extract").click()
        expect(candidate_view).to_be_hidden()
        expect(concepts).to_have_value("")
        assert page.evaluate("window.evidenceTerms") == []
    for question, terms in (("午前10時30分からの会議", ["会議"]), ("10:30 AM meeting", ["meeting"]),
                            ("午前勤務と午後勤務", ["午前勤務", "午後勤務"]), ("AM radio", ["AM", "radio"])):
        draft.fill(question)
        page.locator("#search-concept-extract").click()
        expect(concepts).to_have_value("\n".join(terms))
        expect(candidate_view.get_by_role("button")).to_have_count(len(terms))
        assert page.evaluate("window.evidenceTerms") == []
    draft.fill("C と R の違いは？")
    page.locator("#search-concept-extract").click()
    expect(concepts).to_have_value("C\nR")
    expect(candidate_view.get_by_role("button", name="C 選択", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(candidate_view.get_by_role("button", name="R 選択", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(candidate_view.get_by_role("button", name="違い")).to_have_attribute("aria-pressed", "false")
    assert page.evaluate("window.evidenceTerms") == []
    draft.fill("2027年1月1日 12時34分 ？🤔")
    page.locator("#search-concept-extract").click()
    expect(candidate_view).to_be_hidden()
    expect(page.locator("#search-evidence-status")).to_contain_text("特徴のキーワードが見つかりません")
    expect(concepts).to_have_value("")
    concepts.fill("2027年1月1日\nRFC 9110")
    page.locator("#search-concept-extract").click()
    expect(concepts).to_have_value("2027年1月1日\nRFC 9110")
    assert page.evaluate("window.evidenceTerms") == []
    page.locator("#search-evidence").click()
    page.wait_for_function("""() => { const raw=document.querySelector('#search-toon').textContent;
      return raw && JSON.parse(raw).research?.results.length === 4; }""")
    record = json.loads(page.locator("#search-toon").text_content())
    assert record["research"]["question"] == "2027年1月1日 12時34分 ？🤔"
    assert record["research"]["candidates"] == []
    assert record["research"]["terms"] == ["2027年1月1日", "RFC 9110"]
    assert page.evaluate("window.evidenceTerms.splice(0)") == [["2027年1月1日", "ja"], ["RFC 9110", "en"]]
    draft.fill("カメは同じ体重の他の爬虫類より平均寿命が長いのか")
    page.locator("#search-concept-extract").click()
    spare = candidate_view.get_by_role("button", name="同じ")
    expect(spare).to_have_attribute("aria-pressed", "false")
    spare.click()
    expect(page.locator("#search-evidence-status")).to_contain_text("1〜4件")
    candidate_view.get_by_role("button", name="カメ").click()
    spare.click()
    chosen = concepts.input_value().splitlines()
    assert "同じ" in chosen and "カメ" not in chosen and len(chosen) == 4
    expect(spare).to_have_attribute("aria-pressed", "true")
    draft.fill("なぜ亀は長生きするのか")
    page.locator("#search-concept-extract").click()
    assert "亀" in concepts.input_value() and "長生き" in concepts.input_value()
    assert page.evaluate("window.evidenceTerms") == []
    concepts.fill("亀\n長寿")
    page.locator("#search-evidence").click()
    expect(page.locator("#search-evidence-status")).to_contain_text("取得できない")
    expect(page.locator("#search-evidence-list a")).to_have_count(2)
    assert page.evaluate("window.evidenceTerms") == [["亀", "ja"], ["長寿", "ja"]]
    page.wait_for_function("""() => {
        const raw = document.querySelector('#search-toon').textContent;
        return raw && JSON.parse(raw).research?.results.length === 4;
    }""")
    record = json.loads(page.locator("#search-toon").text_content())
    assert record["entries"] == [] and record["research"]["question"] == "なぜ亀は長生きするのか"
    assert record["research"]["terms"] == ["亀", "長寿"]
    assert record["research"]["candidates"] == ["亀", "長生き"]
    assert record["research"]["complete"] is False
    bell = page.locator('#tools-chrome .ui-world-tools details[data-menu="tool"]').filter(has=page.locator('summary', has_text="🔔"))
    bell.locator("summary").click()
    overview = bell.locator("[data-notification-operations]")
    expect(overview).to_contain_text("⚠️ 多角的判断工房：根拠検索 · 2 / 2")
    bell.locator("summary").click()
    assert "平均" in record["research"]["perspectives"]
    assert record["research"]["results"][0]["sources"][0]["url"].startswith("https://ja.wikipedia.org/wiki/")
    draft.fill("カメは同じ体重の他の爬虫類より平均寿命が長いのか")
    page.locator("#search-concept-extract").click()
    concepts.fill("カメ\n平均寿命")
    page.locator("#search-evidence").click()
    expect(page.locator("#search-evidence-status")).to_contain_text("取得できない")
    page.wait_for_function("""() => {
        const raw = document.querySelector('#search-toon').textContent;
        const research = raw && JSON.parse(raw).research;
        return research?.terms.includes('平均寿命') && research.results.length === 4;
    }""")
    comparison = json.loads(page.locator("#search-toon").text_content())["research"]
    assert "爬虫類" in comparison["candidates"] and "体重" in comparison["candidates"]
    assert comparison["terms"] == ["カメ", "平均寿命"]
    assert page.evaluate("window.evidenceTerms") == [["亀", "ja"], ["長寿", "ja"], ["カメ", "ja"], ["平均寿命", "ja"]]
    # Changing terms during a slow lookup blocks subsequent calls and stale evidence.
    concepts.fill("遅延\n未実行")
    page.locator("#search-evidence").click()
    page.wait_for_function("typeof window.releaseEvidence === 'function'")
    # Switching complete designs with a real pending lookup must not restart or cancel that lookup.
    root = page.locator("#search-workshop")
    page.evaluate("""() => { window.searchDesignNodes = ["search-text", "search-concepts", "search-evidence-list", "search-image",
        "search-list", "search-lines", "search-toon"].map(id => document.getElementById(id)); }""")
    pending_terms = page.evaluate("window.evidenceTerms")
    for theme in ("github-like", "modern"):
        choose(page, COLOURS, theme)
        for preset, gap in (("compact", "8px"), ("standard", "12px")):
            choose(page, '[data-chrome-choice="judgment-design"]', preset)
            expect(root).to_have_attribute("data-ui-design", preset)
            assert root.locator("[data-ui-design-workspace]").evaluate("el => getComputedStyle(el).gap") == gap
            assert page.evaluate("""() => window.searchDesignNodes.every((node,i) => node === document.getElementById(
                ["search-text","search-concepts","search-evidence-list","search-image","search-list","search-lines","search-toon"][i]))""")
            assert concepts.input_value() == "遅延\n未実行" and page.locator("#search-evidence").is_disabled()
            assert page.evaluate("window.evidenceTerms") == pending_terms
            assert page.locator("#search-evidence").get_attribute("data-ui-operation-state") == "doing"
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    bell.locator("summary").click()
    expect(overview).to_contain_text("🔄 多角的判断工房：根拠検索 · 0 / 2")
    bell.locator("summary").click()
    draft.fill("別の質問")
    bell.locator("summary").click()
    expect(overview).to_contain_text("⏹️ 多角的判断工房：根拠検索 · 0 / 2")
    bell.locator("summary").click()
    page.evaluate("window.releaseEvidence()")
    page.evaluate("location.hash = '#simplex-cells'")
    page.wait_for_function("uiViews.current === 'simplex-cells'")
    bell.locator("summary").click()
    expect(overview).to_contain_text("⏹️ 多角的判断工房：根拠検索 · 0 / 2")
    bell.locator("summary").click()
    page.evaluate("location.hash = '#judgment'")
    page.wait_for_function("uiViews.current === 'judgment'")
    page.wait_for_function("""() => {
        const raw = document.querySelector('#search-toon').textContent;
        return raw && JSON.parse(raw).research === null;
    }""")
    expect(page.locator("#search-evidence-list a")).to_have_count(0)
    expect(candidate_view).to_be_hidden()
    assert page.evaluate("window.evidenceTerms") == [["亀", "ja"], ["長寿", "ja"], ["カメ", "ja"], ["平均寿命", "ja"], ["遅延", "ja"]]
    # Cancellation while the first result's TOON write is in flight must also
    # prevent a not-yet-dispatched second term, not just discard its result.
    concepts.fill("第一\n未送信")
    page.evaluate("window.holdEvidenceToon = true")
    page.locator("#search-evidence").click()
    page.wait_for_function("typeof window.releaseEvidenceToon === 'function'")
    sent = page.evaluate("window.evidenceTerms")
    assert sent[-1] == ["第一", "ja"]
    bell.locator("summary").click()
    expect(overview).to_contain_text("🔄 多角的判断工房：根拠検索 · 1 / 2")
    bell.locator("summary").click()
    draft.fill("別の質問")
    bell.locator("summary").click()
    expect(overview).to_contain_text("⏹️ 多角的判断工房：根拠検索 · 1 / 2")
    bell.locator("summary").click()
    page.evaluate("async () => { window.releaseEvidenceToon(); await new Promise(resolve => setTimeout(resolve, 0)); }")
    assert page.evaluate("window.evidenceTerms") == sent
    expect(page.locator("#search-evidence-list a")).to_have_count(0)
    page.wait_for_function("JSON.parse(document.querySelector('#search-toon').textContent).research === null")
    # The same operation replaces its previous terminal state, rather than accumulating history.
    concepts.fill("成功")
    page.locator("#search-evidence").click()
    page.wait_for_function("document.querySelector('#search-evidence').dataset.uiOperationState === 'done'")
    bell.locator("summary").click()
    expect(overview).to_contain_text("✅ 多角的判断工房：根拠検索 · 1 / 1")
    expect(overview.locator("li").filter(has_text="根拠検索")).to_have_count(1)
    expect(overview).not_to_contain_text("別の質問")
    bell.locator("summary").click()
    # A keyword cap must never truncate the material or its clipboard source.
    draft.fill(long_question)
    page.locator("#search-concept-extract").click()
    page.locator("#search-place").click()
    material = page.locator("#search-list li").first
    expect(material.locator("pre")).to_have_text(long_question)
    material.get_by_role("button", name="コピー").click()
    page.wait_for_function("window.copiedJudgmentMaterial.length === 1")
    assert page.evaluate("window.copiedJudgmentMaterial") == [long_question]
    page.wait_for_function("JSON.parse(document.querySelector('#search-toon').textContent).entries.length === 1")
    assert json.loads(page.locator("#search-toon").text_content())["entries"][0]["text"] == long_question


def test_judgment_canonical_navigation_agrees_with_the_selector(page):
    """⚖️ Direct and in-page canonical navigation agree with the selector."""
    page.goto("/tools/#judgment")
    page.wait_for_function("uiViews.current === 'judgment' && location.hash === '#judgment'")
    expect(page.locator("#judgment")).to_be_visible()
    expect(page.locator("#home")).to_be_hidden()
    assert page.locator("#door-select").input_value() == "../tools/#judgment"
    page.evaluate("location.hash = '#motion'")
    page.wait_for_function("uiViews.current === 'motion'")
    page.evaluate("location.hash = '#judgment'")
    page.wait_for_function("uiViews.current === 'judgment' && location.hash === '#judgment'")
    expect(page.locator("#judgment")).to_be_visible()
    expect(page.locator("#motion")).to_be_hidden()
    assert page.locator("#door-select").input_value() == "../tools/#judgment"
    assert page.title() == page.locator("#judgment").get_attribute("data-title")
    heads = page.evaluate("""() => [...document.querySelectorAll('h1,h2')].map(h => h.id || h.textContent.trim())""")
    assert heads[0] != "tools-chat-sheet-title" and "横断チャット" not in heads[0]
    assert page.locator("#tools-chat-sheet-title").evaluate("e => e.tagName") == "P"
    expect(page.locator("#tools-chat-sheet-title")).to_have_attribute("role", "heading")

@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("terminal", "github-like"))
@pytest.mark.parametrize("unknown", ("molecule-viewer", "search", "algorithm-visualizer"))
def test_unknown_tool_fragment_provides_list_link_without_breaking_known_routes(page, width, theme, unknown):
    """The staged Tools shell gives a readable return path for unknown or malformed fragments (#1060)."""
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(f"/tools/#{unknown}", wait_until="domcontentloaded")
    page.wait_for_function("globalThis.uiViews?.current === 'home'")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    notice = page.locator('[data-ui-view-not-found]')
    expect(notice).to_be_visible()
    expect(notice).to_contain_text('指定された画面が見つかりません')
    assert notice.get_attribute('role') == 'status'
    link = notice.get_by_role('link', name='一覧へ')
    expect(link).to_have_attribute('href', '#home')
    link.click()
    expect(notice).to_have_count(0)
    expect(page.locator('#home')).to_be_visible()
    assert page.evaluate('location.hash') == '#home'

    page.goto("/tools/#maps", wait_until="domcontentloaded")
    page.wait_for_function("uiViews.current === 'maps'")
    expect(notice).to_have_count(0)
    page.evaluate("location.hash = '%invalid'")
    expect(notice).to_be_visible()
    assert page.evaluate("uiViews.current") == 'maps'
    page.evaluate("location.hash = 'molecule'")
    page.wait_for_function("uiViews.current === 'molecule' && !document.documentElement.dataset.uiViewLoading")
    expect(notice).to_have_count(0)
    expect(page.locator('#molecule')).to_be_visible()
    expect(page.locator('#maps')).to_be_hidden()


@pytest.mark.parametrize("width", (320, 1280))
def test_judgment_workshop_keeps_text_html_images_and_pdf_locally(page, width):
    """⚖️ Text, HTML, images and PDF stay as cards; placing them loads no model, PDF reader or search page."""
    page.add_init_script(r"""
      window.captureStops = 0; window.copied = []; window.heard = [];
      window.failRich = false; window.failPlain = false; window.allowLegacy = true; window.legacyCopies = [];
      Object.defineProperty(navigator, 'deviceMemory', {value: 1});
      Object.defineProperty(navigator.mediaDevices, 'getDisplayMedia', {value: async () => ({
        getTracks: () => [{stop: () => window.captureStops++}],
      })});
      Object.defineProperty(HTMLMediaElement.prototype, 'srcObject', {set() { throw new Error('synthetic capture failure'); }});
      Object.defineProperty(Clipboard.prototype, 'write', {value: async items => {
        if (window.failRich) throw new Error('synthetic rich clipboard failure');
        for (const item of items) {
          const got = {};
          for (const type of item.types) { const blob = await item.getType(type); got[type] = type.startsWith('text/') ? await blob.text() : blob.size; }
          window.copied.push(got);
        }
      }});
      Object.defineProperty(Clipboard.prototype, 'writeText', {value: async text => {
        if (window.failPlain) throw new Error('synthetic plain clipboard failure');
        window.copied.push({'text/plain': text});
      }});
      document.execCommand = command => {
        window.legacyCopies.push({command, text: document.activeElement.value});
        return window.allowLegacy;
      };
      document.addEventListener('pswb-copied', event => window.heard.push(event.detail.text));
      document.addEventListener('ui-toon', event => {
        if (event.detail?.op !== 'dump' || !Object.hasOwn(event.detail.input ?? {}, 'entries')) return;
        event.preventDefault(); event.stopImmediatePropagation();
        event.detail.resolve(JSON.stringify(event.detail.input));
      }, true);
    """)
    page.set_viewport_size({"width": width, "height": 848})
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.goto("/tools/#judgment")
    page.wait_for_function("uiViews.current === 'judgment'")
    cards, toon = page.locator("#search-list > li"), page.locator("#search-toon")
    record = lambda: json.loads(toon.text_content())
    page.locator("#search-text").fill("置いた本文")
    page.locator("#search-place").click()
    expect(cards).to_have_count(1)
    expect(cards.first.locator("pre")).to_have_text("置いた本文")
    expect(cards.first.locator("[data-read]")).to_have_text("未判定")
    page.locator("#search-file").set_input_files({
        "name": "note.html", "mimeType": "text/html",
        "buffer": "<h1>見出し</h1><p>本文</p><script>window.hacked = 1</script>".encode(),
    })
    expect(cards).to_have_count(2)
    expect(cards.first.locator("pre")).to_contain_text("見出し")
    expect(cards.first.locator("pre")).to_contain_text("本文")
    assert page.evaluate("window.hacked") is None
    for name, size in (("one.png", (13, 17)), ("two.png", (23, 29))):
        page.locator("#search-file").set_input_files({"name": name, "mimeType": "image/png", "buffer": _png(*size, (1, 2, 3))})
        page.wait_for_function("name => JSON.parse(document.querySelector('#search-toon').textContent || '{}').entries?.[0]?.name === name && JSON.parse(document.querySelector('#search-toon').textContent).entries[0].width", arg=name)
        entry = record()["entries"][0]
        assert {key: entry[key] for key in ("kind", "name", "width", "height", "crop")} == {
            "kind": "image", "name": name, "width": size[0], "height": size[1], "crop": None}
        assert entry["time"].endswith("Z")
        expect(page.locator("#search-accuracy")).to_be_enabled()
    expect(cards).to_have_count(4)
    page.locator("#search-file").set_input_files({"name": "result.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4\n%%EOF\n"})
    expect(cards).to_have_count(5)
    expect(cards.first.locator('object[type="application/pdf"]')).to_have_count(1)
    page.wait_for_function("JSON.parse(document.querySelector('#search-toon').textContent).entries.length === 5")
    pdf = record()["entries"][0]
    assert (pdf["kind"], pdf["name"], pdf["width"]) == ("pdf", "result.pdf", None)
    cards.nth(1).get_by_role("button", name="コピー").click()
    expect(page.locator("#search-status")).to_contain_text("コピーしました")
    copied = page.evaluate("window.copied")[-1]
    assert copied["text/plain"] == "two.png" and copied["image/png"] > 0
    assert 'src="data:image/png;base64,' in copied["text/html"]
    assert page.evaluate("window.heard") == ["two.png"]
    # Rich copies preserve their formats. On a denied API, the normal PSWB
    # text copy (including its native fallback) records exactly one event.
    page.evaluate("window.failRich = true")
    cards.nth(4).get_by_role("button", name="コピー").click()
    page.wait_for_function("window.heard.length === 2")
    assert page.evaluate("window.copied.at(-1)") == {"text/plain": "置いた本文"}
    assert page.evaluate("window.heard") == ["two.png", "置いた本文"]
    existing_readonly = page.locator("textarea[readonly]").count()
    page.evaluate("window.failPlain = true")
    cards.nth(4).get_by_role("button", name="コピー").click()
    page.wait_for_function("window.heard.length === 3")
    assert page.evaluate("window.legacyCopies") == [{"command": "copy", "text": "置いた本文"}]
    assert page.evaluate("window.heard") == ["two.png", "置いた本文", "置いた本文"]
    expect(page.locator("textarea[readonly]")).to_have_count(existing_readonly)
    page.evaluate("window.allowLegacy = false")
    cards.nth(4).get_by_role("button", name="コピー").click()
    expect(page.locator("#search-status")).to_contain_text("synthetic plain clipboard failure")
    assert page.evaluate("window.heard.length") == 3
    expect(page.locator("textarea[readonly]")).to_have_count(existing_readonly)
    cards.first.get_by_role("button", name="消す").click()
    expect(cards).to_have_count(4)
    page.wait_for_function("JSON.parse(document.querySelector('#search-toon').textContent).entries.length === 4")
    assert [entry["name"] for entry in record()["entries"]] == ["two.png", "one.png", "note.html", "テキスト"]
    assert record()["source_index"] == 0
    page.locator("#search-accuracy").click()
    expect(page.locator("#search-status")).to_contain_text("4 GiB未満")
    expect(page.locator("#search-accuracy")).to_be_enabled()
    page.locator("#search-capture").click()
    expect(page.locator("#search-status")).to_contain_text("synthetic capture failure")
    assert page.evaluate("window.captureStops") == 1
    expect(cards).to_have_count(4)
    assert not any("Qwen3VL" in url or "@wllama/wllama" in url or "pdfjs-dist" in url or "google.com" in url for url in requests)


@pytest.mark.parametrize("width, judge_mode", [(320, "complete"), (1280, "missing"), (320, "partial")])   # each outcome once, both widths
def test_search_workshop_keeps_transcript_when_judgment_is_incomplete(page, width, judge_mode):
    """Exercise the real UI, replacing only model boundaries; never download weights."""
    page.add_init_script(r"""
      Object.defineProperty(navigator, 'deviceMemory', {value: 8});
      Object.defineProperty(performance, 'memory', {configurable: true, value: {jsHeapSizeLimit: 8 * 2 ** 30}});
      Object.defineProperty(navigator.mediaDevices, 'getDisplayMedia', {value: undefined});
      window.readerReleases = 0;
      document.addEventListener('ui-toon', event => {
        if (event.detail?.op !== 'dump' || !Object.hasOwn(event.detail.input ?? {}, 'entries')) return;
        event.preventDefault(); event.stopImmediatePropagation();
        event.detail.resolve(JSON.stringify(event.detail.input));
      }, true);
    """)
    page.route("https://huggingface.co/**", lambda route: route.abort())
    cors = {"Access-Control-Allow-Origin": "*"}
    page.route("**/wllama@4.0.0/esm/index.js", lambda route: route.fulfill(
        content_type="text/javascript", headers=cors, body=r"""
          export class Wllama {
            async loadModelFromUrl() {}
            async createChatCompletion() { return {choices:[{message:{content:"本文\n飾り"}}]}; }
            async exit() { window.readerReleases++; }
          }
        """))
    page.route("**/wllama@4.0.0/esm/wasm-from-cdn.js", lambda route: route.fulfill(
        content_type="text/javascript", headers=cors, body="export default {};"))
    if judge_mode == "missing":
        page.route("**/nli-judge.js", lambda route: route.fulfill(status=503, body=""))
    else:
        page.route("**/nli-judge.js", lambda route: route.fulfill(
            content_type="text/javascript", body=f"""
              export const createNliJudge = () => ({{
                close() {{}},
                async score(text) {{
                  if (window.readerReleases !== 1) throw new Error('reader still loaded');
                  if (text === '本文') return {{keep:0.8, drop:0.2}};
                  if ({str(judge_mode == "partial").lower()}) throw new Error('judge offline');
                  return {{keep:0.2, drop:0.8}};
                }},
              }});
            """))
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#judgment")
    page.wait_for_function("uiViews.current === 'judgment'")
    cards = page.locator("#search-list > li")
    expect(page.locator("#search-capture")).to_be_hidden()   # 📱 no screen capture on this device: no button that can only fail
    for size in ((17, 13), (13, 17)):
        page.locator("#search-file").set_input_files({"name": "sample.png", "mimeType": "image/png", "buffer": _png(*size, (1, 2, 3))})
        page.wait_for_function("width => {const value = JSON.parse(document.querySelector('#search-toon').textContent || '{}'); return value.entries?.[0]?.name === 'sample.png' && value.entries[0].width === width;}", arg=size[0])
    expect(cards).to_have_count(2)
    # Same filename; select the older card without changing entry order.
    cards.nth(1).locator("img").click()
    page.wait_for_function("JSON.parse(document.querySelector('#search-toon').textContent || '{}').source_index === 1")
    expect(page.locator("#search-accuracy")).to_be_enabled()
    page.locator("#search-accuracy").click()
    expect(page.locator("#search-status")).to_have_text(
        "行を判定しました。" if judge_mode == "complete" else "行は出しました。判定は未完了です。")
    expect(page.locator("#search-accuracy")).to_be_enabled()
    expect(page.locator("#search-lines li")).to_have_count(2)
    record = json.loads(page.locator("#search-toon").text_content())
    assert record["markdown"] == "本文\n飾り"
    assert record["source_index"] == 1
    assert [entry["width"] for entry in record["entries"]] == [13, 17]
    expected = [
        {"text": "本文", "mark": "keep", "keep": 0.8, "drop": 0.2},
        {"text": "飾り", "mark": "drop", "keep": 0.2, "drop": 0.8},
    ]
    if judge_mode != "complete":
        expected[1].update(mark="keep", keep=None, drop=None)
    if judge_mode == "missing":
        expected[0].update(keep=None, drop=None)
    assert record["lines"] == expected
    assert page.evaluate("window.readerReleases") == 1
    page.locator("#search-lines li").nth(1).get_by_role("button", name="取り消し", exact=True).click()
    expect(page.locator("#search-lines li").nth(1)).to_have_attribute("data-mark", "strike")
    expected[1]["mark"] = "strike"
    page.wait_for_function("expected => JSON.parse(document.querySelector('#search-toon').textContent).lines[1].mark === expected", arg="strike")
    assert json.loads(page.locator("#search-toon").text_content())["lines"] == expected
    # Choosing the other card clears the current transcript, but keeps its source association.
    cards.first.locator("img").click()
    expect(page.locator("#search-lines li")).to_have_count(0)
    page.wait_for_function("""() => {
        const value = JSON.parse(document.querySelector('#search-toon').textContent || '{}');
        return value.markdown === '' && value.lines?.length === 0 && value.reader === null;
    }""")
    current = json.loads(page.locator("#search-toon").text_content())
    assert [entry["width"] for entry in current["entries"]] == [13, 17]
    assert current["source_index"] == 0
    assert page.locator("#search-image").get_attribute("src") == cards.first.locator("img").get_attribute("src")
    # Removing the selected card reassigns the first remaining card; removing all clears the pointer.
    cards.first.get_by_role("button", name="消す").click()
    page.wait_for_function("JSON.parse(document.querySelector('#search-toon').textContent || '{}').entries?.length === 1")
    assert json.loads(page.locator("#search-toon").text_content())["source_index"] == 0
    cards.first.get_by_role("button", name="消す").click()
    page.wait_for_function("JSON.parse(document.querySelector('#search-toon').textContent || '{}').entries?.length === 0")
    assert json.loads(page.locator("#search-toon").text_content())["source_index"] is None


@pytest.mark.parametrize("width, mode", [(320, "complete"), (1280, "cancel"), (320, "partial")])   # each outcome once, both widths
def test_judgment_workshop_gives_each_pdf_page_text_layer_and_image_to_the_reader(page, width, mode):
    """Every PDF page is prepared the same way: the text layer and the page image both reach the reader."""
    page.add_init_script(r"""
      Object.defineProperty(navigator, 'deviceMemory', {value: 8});
      Object.defineProperty(performance, 'memory', {configurable: true, value: {jsHeapSizeLimit: 8 * 2 ** 30}});
      window.readerCalls = []; window.readerReleases = 0; window.judgeCalls = 0;
      window.pdfPages = []; window.pdfDestroy = 0; window.pdfCancel = 0; window.modelLoads = 0;
      document.addEventListener('ui-toon', event => {
        if (event.detail?.op !== 'dump' || !Object.hasOwn(event.detail.input ?? {}, 'entries')) return;
        event.preventDefault(); event.stopImmediatePropagation();
        event.detail.resolve(JSON.stringify(event.detail.input));
      }, true);
    """)
    page.add_init_script(f"window.holdPdf = {str(mode == 'cancel').lower()}; window.failPdfRead = {str(mode == 'partial').lower()}")
    cors = {"Access-Control-Allow-Origin": "*"}
    page.route("**/pdfjs-dist@6.5.438/build/pdf.min.mjs", lambda route: route.fulfill(
        content_type="text/javascript", headers=cors, body=r"""
          export const GlobalWorkerOptions = {workerSrc: ""};
          export function getDocument() {
            return {async destroy() { window.pdfDestroy++; }, promise: Promise.resolve({
              numPages: window.failPdfRead ? 3 : 2,
              async getPage(number) {
                window.pdfPages.push(number);
                return {
                  async getTextContent() { return {items: number === 1 ? [{str: "層の文字", hasEOL: true}] : []}; },
                  getViewport() { return {width: 24, height: 16}; },
                  render() {
                    const promise = window.holdPdf && number === 1
                      ? new Promise(resolve => { window.releasePdfRender = resolve; }) : Promise.resolve();
                    return {promise, cancel() { window.pdfCancel++; }};
                  },
                };
              },
            })};
          }
        """))
    page.route("**/wllama@4.0.0/esm/index.js", lambda route: route.fulfill(
        content_type="text/javascript", headers=cors, body=r"""
          export class Wllama {
            async loadModelFromUrl() { window.modelLoads++; }
            async createChatCompletion(request) {
              const parts = request.messages[0].content;
              window.readerCalls.push({
                image: parts.some(part => part.type === "image" && part.data && part.data.byteLength > 0),
                text: parts.find(part => part.type === "text")?.text || "",
              });
              if (window.failPdfRead && window.readerCalls.length === 2) throw new Error("synthetic OCR failure");
              return {choices: [{message: {content: "頁" + window.readerCalls.length}}]};
            }
            async exit() { window.readerReleases++; }
          }
        """))
    page.route("**/wllama@4.0.0/esm/wasm-from-cdn.js", lambda route: route.fulfill(
        content_type="text/javascript", headers=cors, body="export default {};"))
    page.route("**/nli-judge.js", lambda route: route.fulfill(
        content_type="text/javascript", body="""
          export const createNliJudge = () => ({close() {}, async score() { window.judgeCalls++; return {keep: 0.9, drop: 0.1}; }});
        """))
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#judgment")
    page.wait_for_function("uiViews.current === 'judgment'")
    page.locator("#search-file").set_input_files({"name": "pages.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4\n%%EOF\n"})
    expect(page.locator("#search-list > li")).to_have_count(1)
    page.locator("#search-accuracy").click()
    if mode == "cancel":
        page.wait_for_function("typeof window.releasePdfRender === 'function'")
        page.locator("#search-text").fill("新しい資料")
        page.locator("#search-place").click()
        expect(page.locator("#search-list > li")).to_have_count(2)
        page.evaluate("window.releasePdfRender()")
        page.wait_for_function("window.pdfDestroy === 1")
        page.locator("#search-accuracy").click()
        expect(page.locator("#search-status")).to_have_text("行を判定しました。")
        expect(page.locator("#search-list > li").first.locator("[data-read]")).to_have_text("読み取り済み")
        expect(page.locator("#search-list > li").nth(1).locator("[data-read]")).to_have_text("未判定")
        record = json.loads(page.locator("#search-toon").text_content())
        assert record["markdown"] == "新しい資料" and record["prepared"] == []
        assert record["source_index"] == 0
        assert page.evaluate("[window.pdfPages, window.pdfCancel, window.pdfDestroy, window.modelLoads, window.readerCalls]") == [[1], 1, 1, 0, []]
        return
    if mode == "partial":
        expect(page.locator("#search-status")).to_contain_text("synthetic OCR failure")
        expect(page.locator("#search-list > li [data-read]")).to_have_text("失敗")
        expect(page.locator("#search-accuracy")).to_be_enabled()
        record = json.loads(page.locator("#search-toon").text_content())
        assert record["markdown"] == "頁1"
        assert record["source_index"] == 0
        assert [row["read"] for row in record["prepared"]] == [True, False, None]
        assert record["lines"] == [{"text": "頁1", "mark": "keep", "keep": None, "drop": None}]
        assert page.evaluate("[window.readerReleases, window.judgeCalls, window.readerCalls.length]") == [1, 0, 2]
        return
    expect(page.locator("#search-status")).to_have_text("行を判定しました。")
    assert page.evaluate("[window.pdfPages, window.pdfCancel, window.pdfDestroy, window.modelLoads]") == [[1, 2], 0, 1, 1]
    calls = page.evaluate("window.readerCalls")
    assert len(calls) == 2 and all(call["image"] for call in calls)
    assert "文字レイヤー:\n層の文字" in calls[0]["text"]
    assert calls[1]["text"].endswith("文字レイヤー:\n")
    record = json.loads(page.locator("#search-toon").text_content())
    assert record["markdown"] == "頁1\n頁2"
    assert record["source_index"] == 0
    assert [row["read"] for row in record["prepared"]] == [True, True]
    assert [(page["page"], page["textLayer"], page["image"]) for page in record["prepared"]] == [
        (1, "層の文字", True), (2, "", True)]



@pytest.mark.parametrize("width", (320, 1280))
def test_pdf_studio_local_original_review_recovers_missing_horizontal_text(page, width, tmp_path):
    """Real UI/HTML/print and fixed gate; PDF.js extraction fixture, not live OCR or original PDF."""
    from btk import check_pdf
    from tools import rich_markdown as rich
    import hashlib
    import runpy

    fixture = b"%PDF-1.4 synthetic local text test\n%%EOF\n"
    doc = rich.pdf_form_documents()[0]
    doc["source_sha256"] = hashlib.sha256(fixture).hexdigest()
    row = doc["pages"][0]["geometry"]["texts"][0]
    row["text"] = "HEADER A"
    doc["pages"][0]["geometry"]["texts"] = [row]
    replacement = rich.pdf_geometry_case(doc)

    def review_fixture(route):
        response = route.fetch()
        original = response.text()
        pattern = r'(<script type="application/json" id="pdf-studio-config">)(.*?)</script>'
        def replace(match):
            cfg = json.loads(match.group(2))
            cfg["geometries"][0] = replacement
            safe = json.dumps(cfg, ensure_ascii=False).replace("<", r"\u003c")
            return match.group(1) + safe + "</script>"
        updated, count = re.subn(pattern, replace, original, flags=re.S)
        assert count == 1
        route.fulfill(response=response, body=updated)

    page.route("**/tools/views/pdf-studio.html", review_fixture)
    page.add_init_script("window.localPdfReads=0;window.localPdfDestroys=0")
    page.route("**/pdfjs-dist@6.5.438/build/pdf.min.mjs", lambda route: route.fulfill(
        content_type="text/javascript", headers={"Access-Control-Allow-Origin": "*"}, body=r"""
        export const GlobalWorkerOptions={workerSrc:""};
        export const Util={transform:(a,b)=>[a[0]*b[0]+a[2]*b[1],a[1]*b[0]+a[3]*b[1],a[0]*b[2]+a[2]*b[3],
          a[1]*b[2]+a[3]*b[3],a[0]*b[4]+a[2]*b[5]+a[4],a[1]*b[4]+a[3]*b[5]+a[5]]};
        export function getDocument({data}) {
          if(!(data instanceof Uint8Array))throw Error("only private byte input");
          window.localPdfReads++;
          return {destroy:async()=>{window.localPdfDestroys++;},promise:Promise.resolve({numPages:2,async getPage(n){
            return {getViewport:()=>({width:595.32,height:842.04,transform:[1,0,0,-1,0,842.04]}),
              async getTextContent(){return {items:[{str:n===1?"HEADER A":"MISSING NOTE <&>",
                transform:[12,0,0,12,20,750],width:105}]};}};
          }})};
        }
        """))
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#pdf-studio")
    page.wait_for_function("uiViews.current === 'pdf-studio' && document.querySelector('.ui-chrome[data-js]')")
    gate = runpy.run_path(str(ROOT / "vendor/aoi_pdf_text_coverage.py"))["audit_text_coverage"]
    def fixture_call(op, value):
        if op == "pdf-coverage":
            return gate(value["expected"], value["observed"])
        if op == "parse":
            return rich._toon().parse_toon(value)
        if op == "dump":
            return rich._toon().dump_toon(value).removesuffix("\n")
        raise ValueError(op)
    page.expose_function("pdfReviewFixture", fixture_call)
    page.evaluate("""document.addEventListener("ui-toon",event=>{
      if(!["parse","dump","pdf-coverage"].includes(event.detail?.op))return;
      event.preventDefault();event.stopImmediatePropagation();
      const {op,input,resolve,reject}=event.detail;window.pdfReviewFixture(op,input).then(resolve,reject);
    },true)""")
    expect(page.locator("#pdf-studio-review")).to_be_hidden()
    choose_library(page, "pdf-studio-case", "geometry")
    review = page.locator("#pdf-studio-review")
    review.locator("summary").click()
    expect(review.locator("#pdf-review-source")).to_have_attribute("href", doc["href"])
    expect(review.locator("#pdf-review-summary")).to_contain_text("2頁：登録文字 0件")
    upload = review.locator("#pdf-review-file")
    badge = review.locator("#pdf-review-status")
    upload.set_input_files({"name":"wrong.pdf","mimeType":"application/pdf","buffer":b"%PDF-1.4 wrong"})
    expect(badge).to_contain_text("SHA256と一致しません")
    assert page.evaluate("window.localPdfReads") == 0
    upload.set_input_files({"name":"blank.pdf","mimeType":"application/pdf","buffer":fixture})
    expect(review.locator("#pdf-review-controls")).to_be_visible()
    page.wait_for_function("window.localPdfDestroys === 1")
    expect(review.locator("#pdf-review-region")).to_have_value("p1-r1")
    expect(review.locator("#pdf-review-output")).to_have_value(row["id"])
    review.locator("#pdf-review-original-checked").check()
    review.locator("#pdf-review-output-checked").check()
    review.locator("#pdf-review-page").select_option("2")
    expect(review.locator("#pdf-review-region")).to_have_value("p2-r1")
    expect(review.locator("#pdf-review-text")).to_have_value("MISSING NOTE <&>")
    review.locator("#pdf-review-original-checked").check()
    review.locator("#pdf-review-output-checked").check()
    review.locator("#pdf-review-check").click()
    expect(badge).to_contain_text("1/2件")
    expect(badge).to_contain_text("未完")
    review.locator("#pdf-review-add").click()
    expect(badge).to_contain_text("ロックを解除")
    frame = page.frame_locator("#pdf-studio-preview")
    expect(frame.locator("#page-2 [data-pdf-text-id]")).to_have_count(0)
    editor=page.locator("#pdf-studio-text")
    editor.locator("summary").click()
    page.locator("#pdf-studio-text-unlock").check()
    review.locator("#pdf-review-kind").select_option("instruction")
    review.locator("#pdf-review-add").click()
    expect(frame.locator('#page-2 [data-pdf-text-id="p2-t1000"]')).to_have_text("MISSING NOTE <&>")
    expect(frame.locator('#page-2 svg g[data-pdf-text] script')).to_have_count(0)
    expect(page.locator('[data-pdf-value-case="geometry"] input[name="applicantName"]')).to_have_value("")
    # Each output edit invalidates the previous output verification.
    expect(review.locator("#pdf-review-original-checked")).not_to_be_checked()
    expect(review.locator("#pdf-review-output-checked")).not_to_be_checked()
    for number in ("1","2"):
        review.locator("#pdf-review-page").select_option(number)
        review.locator("#pdf-review-original-checked").check()
        review.locator("#pdf-review-output-checked").check()
    review.locator("#pdf-review-check").click()
    expect(badge).to_contain_text("2/2件")
    expect(badge).to_contain_text("実PDFの印刷・提出可否は未確認")
    assert "MISSING NOTE" not in page.evaluate("localStorage.getItem('pswb-clip') || ''")

    menu=page.locator('.ui-chrome [data-menu="save"]')
    def save(key):
        if not menu.evaluate("d=>d.open"):
            menu.locator("> summary").click()
        menu.locator(f'[data-chrome-action="{key}"]:visible').click()
    with page.expect_download() as event:
        save("geometry-toon")
    saved=tmp_path/"supplement.toon"
    event.value.save_as(saved)
    restored=rich._toon().parse_toon(saved.read_text(encoding="utf-8"))
    assert restored["source_sha256"]==doc["source_sha256"]
    assert restored["pages"][1]["geometry"]["texts"][0]["text"]=="MISSING NOTE <&>"
    with page.expect_download() as event:
        save("paged-html")
    target=tmp_path/"reviewed.html";event.value.save_as(target)
    printed=page.context.new_page()
    try:
        printed.goto(target.as_uri());printed.emulate_media(media="print")
        expect(printed.locator(".markdown-page")).to_have_count(2)
        expect(printed.locator('#page-2 [data-pdf-text-id="p2-t1000"]')).to_have_text("MISSING NOTE <&>")
        expect(printed.locator("input,button,nav")).to_have_count(0)
        pdf=tmp_path/"reviewed.pdf";printed.pdf(path=pdf,prefer_css_page_size=True)
        check_pdf(pdf.read_bytes())
        if shutil.which("pdftotext"):
            text=subprocess.check_output(["pdftotext","-f","2","-l","2",str(pdf),"-"],text=True,timeout=30)
            assert "MISSINGNOTE<&>" in "".join(text.split())
    finally:
        printed.close()
    # Raster/manual candidates need a confirmed text and human-specified coordinates, never fabricated positions.
    review.locator("#pdf-review-text").fill("RASTER NOTICE")
    review.locator("#pdf-review-manual").click()
    expect(review.locator("#pdf-review-region")).to_have_value("p2-r2")
    expect(review.locator("#pdf-review-position")).to_be_visible()
    review.locator("#pdf-review-add").click()
    expect(badge).to_contain_text("位置を指定")
    expect(frame.locator("#page-2 [data-pdf-text-id]")).to_have_count(1)
    for field,value in zip(review.locator("#pdf-review-position input").all(), ("20","140","12","100")):
        field.fill(value)
    review.locator("#pdf-review-add").click()
    expect(frame.locator('#page-2 [data-pdf-text-id="p2-t1001"]')).to_have_text("RASTER NOTICE")
    expect(review.locator("#pdf-review-original-checked")).not_to_be_checked()
    review.locator("#pdf-review-remove").click()
    expect(frame.locator("#page-2 [data-pdf-text-id]")).to_have_count(1)
    review.locator("#pdf-review-region").select_option("p2-r1")
    review.locator("#pdf-review-remove").click()
    expect(frame.locator("#page-2 [data-pdf-text-id]")).to_have_count(0)
    page.locator("#pdf-studio-text-file").set_input_files(saved)
    expect(page.locator("#pdf-studio-status")).to_have_text("📂 文字の修正を読み込みました")
    expect(frame.locator('#page-2 [data-pdf-text-id="p2-t1000"]')).to_have_text("MISSING NOTE <&>")
    expect(review.locator("#pdf-review-controls")).to_be_hidden()  # no imported claim of verification
    restored["pages"][1]["geometry"]["texts"][0]["x"]=-1
    bad=tmp_path/"bad.toon";bad.write_text(rich._toon().dump_toon(restored),encoding="utf-8")
    page.locator("#pdf-studio-text-file").set_input_files(bad)
    expect(page.locator("#pdf-studio-status")).to_contain_text("文字データが一致しません")
    expect(frame.locator('#page-2 [data-pdf-text-id="p2-t1000"]')).to_have_text("MISSING NOTE <&>")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


@pytest.mark.parametrize("width", (320, 1280))
def test_pdf_studio_geometry_remains_selectable_and_exports_same_coordinates(page, width, tmp_path):
    from btk import check_pdf
    from tools import rich_markdown as rich

    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#pdf-studio")
    page.wait_for_function("uiViews.current === 'pdf-studio' && document.querySelector('.ui-chrome[data-js]')")
    picker = page.locator("#pdf-studio-case")
    expect(picker).to_have_value("library")
    expect(picker.locator("option")).to_contain_text(["文書事例集・記入フォーム", "教員免許様式（東京都）", "鑑定申請書（東京都）", "登録申請書（東京都）", "再交付申請書（東京都）", "住所変更届出書（東京都）", "内容変更事項届出書（東京都）", "所有者変更届出書（東京都）"])
    choose_library(page, "pdf-studio-case", "geometry")
    expect(picker).to_have_value("geometry")
    # 📄 #842: the repeated Tokyo lead left the studio panel; the limit is said once above the app, its details in the ❓ manual
    expect(page.locator("#pdf-studio-panel .ui-studio-lead").filter(has_text="他県では書式が異なります。")).to_have_count(0)
    expect(page.locator('.tool-manuscript[data-at="top"]:visible article')).to_contain_text("学習用の見本で、提出には使えません。")
    expect(page.locator('.tool-manuscript[data-at="bottom"]:visible .ui-accordion')).to_have_count(0)   # ❓ the notes on the forms are the manual's
    expect(page.locator("#pdf-studio-manual .ui-accordion > details")).to_contain_text(
        ["この工房の様式は東京都版の複製です。", "回転した文字", "東京都教育委員会の PDF"])
    expect(page.locator("#pdf-studio-source")).to_have_value(re.compile("東京都版の複製で、他県では書式が異なります。"))
    expect(page.locator("#pdf-studio-fields")).to_be_hidden()
    frame = page.frame_locator("#pdf-studio-preview")
    expect(frame.locator(".markdown-page")).to_have_count(2)
    expect(frame.locator("#page-1 svg rect")).to_have_count(113)
    expect(frame.locator("#page-1 svg line")).to_have_count(1)
    expect(frame.locator("#page-2 .pdf-geometry-page-note")).to_have_text("2 / 2 頁")
    expect(frame.locator("#page-2 svg g[data-pdf-overlay] rect")).to_have_count(2)
    expect(frame.locator("#page-2 svg g[data-pdf-overlay] path")).to_have_count(2)
    expect(frame.locator("#page-1 svg text[data-pdf-text-id]")).to_have_count(66)
    expect(frame.locator("#page-2 svg text")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    menu = page.locator('.ui-chrome [data-menu="save"]')
    def save(key):
        if not menu.evaluate("d => d.open"):
            menu.locator("> summary").click()
        menu.locator(f'[data-chrome-action="{key}"]:visible').click()

    cases = rich.pdf_form_cases()
    # Exercise the real browser editor with a mocked UI-TOON host delegating to the real locked Python codec.
    # This does not claim a browser Pyodide runtime startup or OCR inference.
    page.expose_function("pdfToonFixture", lambda op, value: rich._toon().parse_toon(value)
                         if op == "parse" else rich._toon().dump_toon(value).removesuffix("\n"))
    page.evaluate("""document.addEventListener("ui-toon",event=>{
      event.preventDefault();event.stopImmediatePropagation();
      const {op,input,resolve,reject}=event.detail;
      const run=()=>window.pdfToonFixture(op,input).then(resolve,reject);
      if(window.pdfHoldParse && op==="parse"){
        window.pdfHoldParse=false;window.pdfResumeImport=()=>{window.pdfResumeImport=null;run();};
      }else run();
    },true)""")
    editor = page.locator("#pdf-studio-text")
    editor.locator("summary").click()
    expect(page.locator("#pdf-studio-text-value")).to_be_disabled()
    expect(page.locator("#pdf-studio-text-choice")).to_be_disabled()
    toc = page.locator("#pdf-studio-page-toc [data-ui-artifact-tab]")
    expect(toc).to_have_count(2)
    toc.nth(1).evaluate("el=>el.scrollIntoView({block:'center'})")   # clear of the fixed 🚪 footer: the click itself scrolls nothing
    held = page.evaluate("[scrollX, scrollY]"), toc.nth(1).evaluate("el=>el.getBoundingClientRect().top")
    toc.nth(1).click()
    assert frame.locator("#page-2").evaluate("el=>el.getBoundingClientRect().top < innerHeight")
    # 📄 #808 #832: the page button moves the preview's own frame, not the screen around it
    assert (page.evaluate("[scrollX, scrollY]"), toc.nth(1).evaluate("el=>el.getBoundingClientRect().top")) == held
    preview_box = page.locator("#pdf-studio-preview").bounding_box()
    page2_top = frame.locator("#page-2").evaluate("el=>el.getBoundingClientRect().top")
    iframe_y = page.evaluate("document.querySelector('#pdf-studio-preview').contentWindow.scrollY")
    assert iframe_y > 0 or (preview_box and 0 <= page2_top < preview_box["height"])
    fill = page.locator('[data-pdf-value-case="geometry"] input[name="applicantName"]')
    expect(fill).to_have_value("")
    expect(fill).to_have_attribute("placeholder", "氏名・読み")
    # 📏 #808 #810: a URN on two lines moves no box: the boxes of one row share one top
    spread = fill.locator("xpath=ancestor::form").evaluate("""form=>{const rows=new Map();
      for(const box of form.querySelectorAll(':scope>label>input')){const row=Math.round(box.closest('label').getBoundingClientRect().top);
        rows.set(row,[...(rows.get(row)||[]),box.getBoundingClientRect().top])}
      return [...rows.values()].filter(tops=>tops.length>1).map(tops=>Math.max(...tops)-Math.min(...tops))}""")
    assert max(spread, default=0) <= 1, spread
    # 📄 #842: the visible labels carry no variable name or URN any more (it stays on data-ontology), so no URN can wrap
    page.set_viewport_size({"width": 920, "height": 848})
    labels = fill.locator("xpath=ancestor::form").evaluate("""form=>[...form.querySelectorAll(':scope>label')].map(label=>({
      smalls: label.querySelectorAll('small').length, text: label.innerText,
      ontology: label.querySelector('input').getAttribute('data-ontology') || ''}))""")
    assert labels and all(row["smalls"] == 0 and "urn:" not in row["text"] for row in labels), labels
    assert all(row["ontology"].startswith("urn:portfolio:document-field:") for row in labels), labels
    page.set_viewport_size({"width": width, "height": 848})
    expect(frame.locator('[data-pdf-field-name="applicantName"]')).to_have_count(2)
    fill.fill("PDF-VALUE-NAME")
    expect(frame.locator('[data-pdf-field-name="applicantName"]')).to_have_text(["PDF-VALUE-NAME"]*2)
    page.locator("#pdf-studio-view-frames").check()
    expect(frame.locator("[data-pdf-text],[data-pdf-values]")).to_have_count(0)
    with page.expect_download() as event:
        save("geometry-toon")
    working = rich._toon().parse_toon(Path(event.value.path()).read_text(encoding="utf-8"))
    assert working["fields"][0]["value"] == "PDF-VALUE-NAME"  # editable source, not the frames-only projection
    page.locator("#pdf-studio-text-visible").check()
    expect(fill).to_have_value("PDF-VALUE-NAME")
    expect(frame.locator('[data-pdf-field-name="applicantName"]')).to_have_text(["PDF-VALUE-NAME"]*2)
    page.locator("#pdf-studio-text-unlock").check()
    choice = page.locator("#pdf-studio-text-choice")
    value = page.locator("#pdf-studio-text-value")
    # Closed guide must have no visible or geometrically laid-out controls (even with native details behavior).
    assert page.locator("#procedure-guide-fold").evaluate("d => !d.open && [...d.querySelectorAll('input,select')].every(el => el.getClientRects().length === 0)")
    # Long native-select options may inflate its intrinsic width even when a short row is selected.
    # Retain full option text, but both controls must fit the open editor at the mobile viewport.
    def assert_page_fits():
        observed = page.evaluate("""() => {
          const root = document.documentElement, panel = document.querySelector('#pdf-studio-panel');
          return {viewport: innerWidth, scrollWidth: root.scrollWidth,
                  overflowing: [...panel.querySelectorAll('select,input,iframe,details')]
                    .filter(el => el.getClientRects().length && el.getBoundingClientRect().right > innerWidth + 1)
                    .map(el => ({id: el.id, width: el.getBoundingClientRect().width,
                                right: el.getBoundingClientRect().right}))};
        }""")
        assert observed["scrollWidth"] <= observed["viewport"] + 1 and not observed["overflowing"], observed
    assert_page_fits()
    original = rich._toon().parse_toon(cases[0]["toon"])
    rows = original["pages"][0]["geometry"]["texts"]
    first, second = rows[:2]
    page2_svg = frame.locator("#page-2 svg").evaluate("node => node.outerHTML")
    def edit(row, text):
        choice.select_option(row["id"])
        value.fill(text)
        expect(frame.locator(f'[data-pdf-text-id="{row["id"]}"]')).to_have_text(text)
    def reset(row):
        choice.select_option(row["id"])
        editor.locator("[data-pdf-text-reset]").click()
        expect(value).to_have_value("")
        expect(value).to_have_attribute("placeholder",row["text"])
        expect(frame.locator(f'[data-pdf-text-id="{row["id"]}"]')).to_have_text(row["text"])
    from copy import deepcopy
    changed = deepcopy(original)
    changed["fields"][0]["value"] = "PDF-VALUE-NAME"
    choice.select_option(first["id"])
    expect(value).to_have_value("")
    expect(value).to_have_attribute("placeholder",first["text"])
    expect(frame.locator(f'[data-pdf-text-id="{first["id"]}"]')).to_have_text(first["text"])
    edit(first, "TEMP")
    edit(first, "")
    expect(value).to_have_attribute("placeholder","（空文字に修正済み）")
    reset(first)
    edit(first, "<b>修正</b>")
    edit(second, "EDIT-B")
    value.press("Tab")  # commit the label's native change event
    stored = page.evaluate("localStorage.getItem('pswb-clip') || ''")
    assert all(text not in stored for text in ("PDF-VALUE-NAME", "<b>修正</b>", "EDIT-B"))
    for row, text in zip(changed["pages"][0]["geometry"]["texts"][:2], ("<b>修正</b>", "EDIT-B")):
        row.update(text=text, source="edited")
    assert frame.locator("#page-2 svg").evaluate("node => node.outerHTML") == page2_svg
    with page.expect_download() as event:
        save("geometry-toon")
    edited = rich._toon().parse_toon(Path(event.value.path()).read_text(encoding="utf-8"))
    assert edited == changed
    edited_path = tmp_path / "edited.toon"
    edited_path.write_text(rich._toon().dump_toon(edited).removesuffix("\n"), encoding="utf-8")
    reset(second)
    expect(frame.locator(f'[data-pdf-text-id="{first["id"]}"]')).to_have_text("<b>修正</b>")
    with page.expect_download() as event:
        save("geometry-toon")
    reset_saved = rich._toon().parse_toon(Path(event.value.path()).read_text(encoding="utf-8"))
    changed["pages"][0]["geometry"]["texts"][1] = deepcopy(second)
    assert reset_saved == changed
    reset_path = tmp_path / "one-edit.toon"
    reset_path.write_text(rich._toon().dump_toon(reset_saved).removesuffix("\n"), encoding="utf-8")
    with page.expect_download() as event:
        save("paged-html")
    html = Path(event.value.path()).read_text(encoding="utf-8")
    assert "&lt;b&gt;修正&lt;/b&gt;" in html and "EDIT-B" not in html
    reset(first)
    page.locator("#pdf-studio-text-file").set_input_files(reset_path)
    expect(page.locator("#pdf-studio-status")).to_have_text("📂 文字の修正を読み込みました")
    expect(frame.locator(f'[data-pdf-text-id="{first["id"]}"]')).to_have_text("<b>修正</b>")
    expect(frame.locator(f'[data-pdf-text-id="{second["id"]}"]')).to_have_text(second["text"])
    expect(fill).to_have_value("PDF-VALUE-NAME")
    expect(value).to_be_disabled()
    upload = page.locator("#pdf-studio-text-file")
    badge = page.locator("#pdf-studio-status")
    def start_slow_import():
        page.evaluate("window.pdfHoldParse=true")
        upload.set_input_files(reset_path)
        page.wait_for_function("typeof window.pdfResumeImport === 'function'")
    def reject_stale_import():
        page.evaluate("window.pdfResumeImport()")
        expect(badge).to_contain_text("置き換えませんでした")
    # Same-form typing and away/back selection each protect newer work even
    # though the parse finishes with the same selected library ID.
    start_slow_import()
    fill.fill("TYPED-DURING-LOAD")
    reject_stale_import()
    expect(fill).to_have_value("TYPED-DURING-LOAD")
    expect(frame.locator('[data-pdf-field-name="applicantName"]')).to_have_text(["TYPED-DURING-LOAD"]*2)
    start_slow_import()
    page.locator("#pdf-studio-text-unlock").check()
    edit(first, "NEW-LABEL-DURING-LOAD")
    reject_stale_import()
    expect(frame.locator(f'[data-pdf-text-id="{first["id"]}"]')).to_have_text("NEW-LABEL-DURING-LOAD")
    start_slow_import()
    choose_library(page, "pdf-studio-case", "jusho")
    choose_library(page, "pdf-studio-case", "geometry")
    reject_stale_import()
    expect(fill).to_have_value("TYPED-DURING-LOAD")
    expect(frame.locator(f'[data-pdf-text-id="{first["id"]}"]')).to_have_text("NEW-LABEL-DURING-LOAD")
    # Explicit re-open works, and does not force a frames-only preview back to form mode.
    page.locator("#pdf-studio-view-frames").check()
    upload.set_input_files(reset_path)
    expect(badge).to_have_text("📂 文字の修正を読み込みました")
    expect(page.locator("#pdf-studio-view-frames")).to_be_checked()
    expect(frame.locator("[data-pdf-text],[data-pdf-values]")).to_have_count(0)
    page.locator("#pdf-studio-text-visible").check()
    expect(fill).to_have_value("PDF-VALUE-NAME")
    expect(frame.locator(f'[data-pdf-text-id="{first["id"]}"]')).to_have_text("<b>修正</b>")
    expect(value).to_be_disabled()
    page.locator("#pdf-studio-text-unlock").check()
    edited["pages"][0]["geometry"]["page"]["width"] += 1
    edited_path.write_text(rich._toon().dump_toon(edited).removesuffix("\n"), encoding="utf-8")
    page.locator("#pdf-studio-text-file").set_input_files(edited_path)
    expect(page.locator("#pdf-studio-status")).to_contain_text("原本の座標または頁が一致しません")
    expect(frame.locator(f'[data-pdf-text-id="{first["id"]}"]')).to_have_text("<b>修正</b>")
    expect(frame.locator(f'[data-pdf-text-id="{second["id"]}"]')).to_have_text(second["text"])
    # A text-enabled print receipt, separate from the text-free frame geometry evidence.
    reset(first)
    edit(second, "PDF-EDIT-SECOND")
    with page.expect_download() as event:
        save("paged-html")
    edited_html = tmp_path / "geometry-edited.html"
    event.value.save_as(edited_html)
    printed = page.context.new_page()
    try:
        printed.goto(edited_html.as_uri())
        printed.emulate_media(media="print")
        expect(printed.locator(".markdown-page")).to_have_count(2)
        expect(printed.locator("#pdf-studio-page-toc, input, button, nav")).to_have_count(0)
        expect(printed.locator('[data-pdf-field-name="applicantName"]')).to_have_text(["PDF-VALUE-NAME"]*2)
        expect(printed.locator('[data-pdf-field-name="address"]')).to_have_text("")
        expect(printed.locator(f'[data-pdf-text-id="{second["id"]}"]')).to_have_text("PDF-EDIT-SECOND")
        assert printed.locator("#page-2 svg").evaluate("node => node.outerHTML") == page2_svg
        receipt = ROOT / "test-results" / "pdf-studio" / f"geometry-edited-{width}.pdf"
        receipt.parent.mkdir(parents=True, exist_ok=True)
        printed.pdf(path=receipt, prefer_css_page_size=True)
        check_pdf(receipt.read_bytes())
        if shutil.which("pdfinfo") and shutil.which("pdftotext"):
            import subprocess
            assert re.search(r"^Pages:\s+2\s*$", subprocess.check_output(["pdfinfo", str(receipt)], text=True), re.M)
            texts = [subprocess.check_output(["pdftotext", "-f", str(n), "-l", str(n), str(receipt), "-"],
                                             text=True, timeout=30) for n in (1, 2)]
            assert "PDF-EDIT-SECOND" in "".join(texts[0].split())
            assert "".join(texts[0].split()).count("PDF-VALUE-NAME") == 2
            assert "値を入力" not in texts[0]
            assert not texts[1].strip()
    finally:
        printed.close()
    reset(second)
    fill.fill("")
    page.locator("#pdf-studio-view-frames").check()
    expect(frame.locator("svg text")).to_have_count(0)
    from playwright.sync_api import Error
    evidence = ROOT / "test-results" / "pdf-studio"
    evidence.mkdir(parents=True, exist_ok=True)
    for case in cases:
        choose_library(page, "pdf-studio-case", case["id"])
        doc = rich._toon().parse_toon(case["toon"])
        pages = doc["pages"]
        expect(frame.locator(".markdown-page")).to_have_count(len(pages))
        expect(toc).to_have_count(len(pages))
        for entry in pages:
            section = frame.locator(f'#page-{entry["number"]}')
            geo = entry["geometry"]
            expect(section.locator("svg > rect")).to_have_count(len(geo["rects"]))
            expect(section.locator("svg g[data-pdf-overlay] > *")).to_have_count(len(geo.get("overlays", [])))
            expect(section.locator("svg line")).to_have_count(len(geo["strokes"]))
            expect(section.locator("svg text")).to_have_count(0)
        assert_page_fits()
        with page.expect_download() as event:
            save("geometry-toon")
        assert rich._toon().parse_toon(Path(event.value.path()).read_text(encoding="utf-8")) == doc
        with page.expect_download() as event:
            save("paged-html")
        html_path = tmp_path / (case["id"] + ".html")
        event.value.save_as(html_path)
        assert html_path.read_bytes().startswith(b"<!doctype html>")
        exported = page.context.new_page()
        try:
            exported.goto(html_path.as_uri())
            expect(exported.locator(".markdown-page")).to_have_count(len(pages))
            exported.emulate_media(media="print")
            for entry in pages:
                section = exported.locator(f'#page-{entry["number"]}')
                bounds = section.locator("svg").bounding_box()
                origin = section.bounding_box()
                dimensions = entry["geometry"]["page"]
                assert bounds is not None and origin is not None
                assert bounds["x"] - origin["x"] == pytest.approx(0)
                assert bounds["y"] - origin["y"] == pytest.approx(0)
                assert bounds["width"] * 0.75 == pytest.approx(dimensions["width"] / 100, abs=0.02)
                assert bounds["height"] * 0.75 == pytest.approx(dimensions["height"] / 100, abs=0.02)
                expect(section.locator(".pdf-geometry-page-note")).to_be_hidden()
            target = tmp_path / (case["id"] + ".pdf")
            exported.pdf(path=target, prefer_css_page_size=True)
            check_pdf(target.read_bytes())
            shutil.copyfile(target, evidence / f'{case["id"]}-{width}.pdf')
            if shutil.which("pdfinfo"):
                import subprocess
                assert re.search(rf"^Pages:\s+{len(pages)}\s*$", subprocess.check_output(["pdfinfo", str(target)], text=True), re.M)
            else:
                # Chromium's native page-range contract checks the exact count without a new PDF parser.
                check_pdf(exported.pdf(page_ranges=str(len(pages)), prefer_css_page_size=True))
                with pytest.raises(Error, match="Page range exceeds page count"):
                    exported.pdf(page_ranges=str(len(pages) + 1), prefer_css_page_size=True)
        finally:
            exported.close()
        page.locator("#pdf-studio-text-visible").check()
        field = page.locator(f'[data-pdf-value-case="{case["id"]}"] input[name="applicantName"]')
        expect(field).to_have_value("")
        expect(frame.locator("svg [data-pdf-text-id]")).to_have_count(len(case["texts"]))
        field.fill("PDF-FIELD-TEST")
        cells = frame.locator('[data-pdf-field-name="applicantName"]')
        expect(cells.first).to_have_text("PDF-FIELD-TEST")
        with page.expect_download() as event:
            save("paged-html")
        event.value.save_as(html_path)
        exported = page.context.new_page()
        try:
            exported.goto(html_path.as_uri())
            exported.emulate_media(media="print")
            expect(exported.locator("[data-pdf-field-name=applicantName]").first).to_have_text("PDF-FIELD-TEST")
            expect(exported.locator("[data-pdf-field-name=address]")).to_have_text("")
            expect(exported.locator("nav, input, button")).to_have_count(0)
            target = evidence / f'{case["id"]}-form-{width}.pdf'
            check_pdf(exported.pdf(path=target, prefer_css_page_size=True))
            if shutil.which("pdfinfo"):
                import subprocess
                assert re.search(rf"^Pages:\s+{len(pages)}\s*$", subprocess.check_output(["pdfinfo", str(target)], text=True), re.M)
            if shutil.which("pdftotext"):
                import subprocess
                printed_text = subprocess.check_output(["pdftotext", str(target), "-"], text=True, timeout=30)
                assert "PDF-FIELD-TEST" in "".join(printed_text.split())
                assert "値を入力" not in printed_text
        finally:
            exported.close()
        field.fill("")
        page.locator("#pdf-studio-view-frames").check()
    choose_library(page, "pdf-studio-case", "geometry")
    expect(frame.locator(".markdown-page")).to_have_count(2)
    save("pdf-print")
    expect(page.locator("#pdf-studio-status")).to_have_text("📄 印刷")


@pytest.mark.parametrize("width", (320, 390))
@pytest.mark.parametrize("theme", ("terminal", "github-like"))
def test_pdf_studio_default_casebook_controls_are_reachable(page, width, theme, tmp_path):
    """Page navigation is host UI, not part of the fixed-width print geometry."""
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#pdf-studio")
    page.wait_for_function("uiViews.current === 'pdf-studio' && document.querySelector('.ui-chrome[data-js]')")
    choose(page, COLOURS, theme)
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
    settings = page.locator('.ui-chrome [data-menu="settings"]')
    if settings.evaluate("d => d.open"):
        settings.locator("> summary").click()
    expect(page.locator("#pdf-studio-case")).to_have_value("library")
    frame = page.frame_locator("#pdf-studio-preview")
    expect(frame.locator(".markdown-page")).to_have_count(2)
    nav = page.locator("#pdf-studio-page-toc")
    buttons = nav.locator("[data-ui-artifact-tab]")
    expect(buttons).to_have_count(2)
    # Before any locator click/scrollIntoView can pan the list, measure its clipping.
    # Move vertically only to clear the fixed footer, keeping the original x positions.
    initial = nav.evaluate("""nav => {
      const list=nav.querySelector('[data-ui-artifact-rail]'), rect=e=>{const r=e.getBoundingClientRect();
        return {left:r.left,right:r.right,top:r.top,bottom:r.bottom}};
      return {hostX:scrollX, listX:list.scrollLeft, client:list.clientWidth, scroll:list.scrollWidth,
        viewport:innerWidth, list:rect(list), buttons:[...list.querySelectorAll('button')].map(b=>({
          name:b.textContent, page:b.dataset.uiArtifactTab, ...rect(b)}))};
    }""")
    assert initial["hostX"] == 0 and initial["listX"] == 0, initial
    assert [button["page"] for button in initial["buttons"]] == ["page-1", "page-2"]
    # Give the controls the same vertical space as a visitor scrolling down; do not pan.
    nav.evaluate("""nav => window.scrollTo({left:scrollX,
      top:scrollY+nav.getBoundingClientRect().top-(innerHeight-nav.clientHeight)/2,behavior:'instant'})""")
    assert nav.evaluate("nav => nav.querySelector('[data-ui-artifact-rail]').scrollLeft") == initial["listX"]
    page.screenshot(path=tmp_path / f"pdf-controls-before-{width}-{theme}.png")
    assert initial["scroll"] <= initial["client"] + 1, initial
    for button in initial["buttons"]:
        assert button["left"] >= max(0, initial["list"]["left"]) - 1, initial
        assert button["right"] <= min(initial["viewport"], initial["list"]["right"]) + 1, initial
    # The locked BTK owns the geometry/hit observation and receipt validation.
    from btklib.platform_adapter import (
        evaluate_layout_checkpoint, layout_checkpoint, temporary_style,
    )
    from btklib.interaction import press_point

    selectors = [f'#pdf-studio-page-toc button[data-ui-artifact-tab="page-{n}"]' for n in (1, 2)]
    baseline = layout_checkpoint(page, selectors)
    assert evaluate_layout_checkpoint(baseline)["ok"], baseline
    # Negative control: the box remains visible but the second button cannot be hit.
    with temporary_style(buttons.nth(1), {"pointer-events": "none"}, priority="important"):
        negative = layout_checkpoint(page, selectors, reference=baseline["final_boxes"])
        verdict = evaluate_layout_checkpoint(negative)
        assert verdict["complete"] and verdict["failed"] == ["occluded:" + selectors[1]], negative
    restored = layout_checkpoint(page, selectors, reference=baseline["final_boxes"])
    assert evaluate_layout_checkpoint(restored)["ok"], restored
    points = {box["selector"]: press_point(box, page.viewport_size) for box in restored["final_boxes"]}
    before = page.evaluate("""[scrollX, scrollY, document.querySelector('#pdf-studio-page-rail').scrollLeft,
      document.querySelector('#pdf-studio-preview').contentWindow.scrollY]""")
    page.mouse.click(points[selectors[1]]["x"], points[selectors[1]]["y"])
    page.wait_for_function("""target => document.getElementById('pdf-studio-preview').contentWindow.scrollY > target""",
                           arg=before[3])
    after = page.evaluate("""[scrollX, scrollY, document.querySelector('#pdf-studio-page-rail').scrollLeft,
      document.querySelector('#pdf-studio-preview').contentWindow.scrollY]""")
    assert after[:3] == before[:3], (before, after)
    assert frame.locator("#page-2").evaluate("el => el.getBoundingClientRect().top < innerHeight")
    # Both centre points must activate their corresponding preview page, without panning the host.
    page.mouse.click(points[selectors[0]]["x"], points[selectors[0]]["y"])
    page.wait_for_function("""target => document.getElementById('pdf-studio-preview').contentWindow.scrollY < target""",
                           arg=after[3])
    assert page.evaluate("""[scrollX, scrollY, document.querySelector('#pdf-studio-page-rail').scrollLeft]""") == before[:3]
    expect(buttons.nth(0)).to_have_attribute("aria-current", "page")
    pager = nav.locator("#pdf-studio-page-pager")
    expect(pager.locator("output")).to_have_text("1/2")
    pin = nav.locator("[data-ui-operation-pin]")
    pin.click()
    expect(nav.locator("[data-ui-operation-bar]")).to_have_attribute("popover", "manual")
    pager.locator('[data-ui-pager-part="next"]').click()
    expect(buttons.nth(1)).to_have_attribute("aria-current","page")
    expect(pager.locator("output")).to_have_text("2/2")
    pager.locator('[data-ui-pager-part="prev"]').click()
    expect(buttons.nth(0)).to_have_attribute("aria-current","page")
    expect(pager.locator("output")).to_have_text("1/2")
    pin.click()
    page.evaluate("""()=>{const doc=document.getElementById('pdf-studio-preview').contentDocument;
      doc.defaultView.scrollTo(0,doc.scrollingElement.scrollHeight);}""")
    expect(buttons.nth(1)).to_have_attribute("aria-current","page")
    expect(pager.locator("output")).to_have_text("2/2")


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("terminal", "github-like"))
def test_pdf_studio_fills_and_prints_the_shared_casebook(page, width, theme, tmp_path):
    """The separate view uses the same source, literal fields, page CSS and BTK PDF check."""
    from btk import check_pdf
    from tools import rich_markdown as rich

    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#pdf-studio")
    page.wait_for_function("uiViews.current === 'pdf-studio' && document.querySelector('.ui-chrome[data-js]')")
    choose(page, COLOURS, theme)
    panel = page.locator("#pdf-studio-panel")
    # Direct entry opens the authored casebook, without asking the visitor to make a selection.
    expect(panel.locator("#pdf-studio-case")).to_have_value("library")
    library_menu = page.locator('.ui-world-side > details[data-menu="tool"]').filter(has=page.locator('summary', has_text="📚"))
    if not library_menu.evaluate("d => d.open"):
        library_menu.locator("> summary").click()
    expect(library_menu.locator('[data-library-source="pdf-studio-case"] input:checked')).to_have_value("library")
    library_menu.locator("> summary").click()
    fields = panel.locator("#pdf-studio-field-form")
    expect(fields).to_be_visible()
    expect(fields.locator("input")).to_have_count(len(rich.document_fields()))
    assert fields.locator("input").evaluate_all("inputs => inputs.every(input => input.value === '')")
    expect(panel.locator("#pdf-studio-mode")).to_be_hidden()
    expect(panel.locator("#pdf-studio-text")).to_be_hidden()
    expect(panel.locator("#pdf-studio-source")).to_have_value(rich.read(rich.DOCUMENT_LIBRARY))
    frame = page.frame_locator("#pdf-studio-preview")
    expect(frame.locator(".markdown-page")).to_have_count(2)
    expect(frame.locator('[data-document-field="licenseType"]')).to_have_text("")
    panes = panel.locator("#pdf-studio-workspace > div")
    expect(panes).to_have_count(2)
    form_box, preview_box = [pane.bounding_box() for pane in panes.all()]
    if width <= 900:
        assert form_box["y"] >= preview_box["y"] + preview_box["height"] - 1
        assert preview_box["y"] < page.viewport_size["height"], "preview must be reachable in the first mobile view"
    else:                                                      # 📝 | 📑 side by side
        assert preview_box["x"] >= form_box["x"] + form_box["width"] - 1 and abs(preview_box["y"] - form_box["y"]) <= 1
    # 📏 the preview is a window of one height that scrolls inside; the fields' cards are sent sideways, not stacked
    assert panel.locator("#pdf-studio-preview").bounding_box()["height"] <= (480 if width <= 900 else 640)
    assert panel.locator("#pdf-studio-preview").evaluate("f => f.contentDocument.documentElement.scrollHeight > f.clientHeight")
    assert fields.locator(".field-groups").evaluate("el => el.scrollWidth > el.clientWidth")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    menu = page.locator('.ui-chrome [data-menu="save"]')

    def save(key):
        if not menu.evaluate("d => d.open"):
            menu.locator("> summary").click()
        menu.locator(f'[data-chrome-action="{key}"]:visible').click()

    save("paged-html")
    expect(panel.locator("#pdf-studio-status")).to_contain_text("免許状の区分")
    values = {"licenseType": "DEMO-PDF", "applicantName": "架空 花子", "address": "TEST-ADDR",
              "contact": "<script>literal</script>", "catalogRecorder": "DEMO-REC"}
    for name, value in values.items():
        fields.locator(f'[name="{name}"]').fill(value)
    preview = page.frame_locator("#pdf-studio-preview")
    expect(preview.locator('[data-document-field="licenseType"]')).to_have_text("DEMO-PDF")
    expect(preview.locator('[data-document-field="contact"]')).to_have_text("<script>literal</script>")
    expect(preview.locator("script")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    name_field = fields.locator('[name="applicantName"]')
    name_field.focus()
    name_field.press("End")
    page.keyboard.insert_text("試")
    expect(preview.locator('[data-document-field="applicantName"]')).to_have_text("架空 花子試")
    fixed_document_design(page,"pdf-studio",name_field,"#pdf-studio-preview","#pdf-studio-workspace","form",
                          '[data-ui-design-region="preview"] > h2',("📑 改ページプレビュー","改ページプレビュー"))
    expect(fields).to_have_attribute("data-chrome-private","")
    name_field.focus()
    name_field.press("Control+z")
    expect(name_field).to_have_value("架空 花子")
    expect(preview.locator('[data-document-field="applicantName"]')).to_have_text("架空 花子")
    choose(page,'[data-chrome-choice="pdf-studio-design"]',"review")
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    with page.expect_download() as review_event:
        save("paged-html")
    review_bytes = Path(review_event.value.path()).read_bytes()
    assert b"data-ui-design" not in review_bytes and b"data-chrome-private" not in review_bytes
    choose(page,'[data-chrome-choice="pdf-studio-design"]',"cards")
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    with page.expect_download() as cards_event:
        save("paged-html")
    assert Path(cards_event.value.path()).read_bytes() == review_bytes
    choose(page,'[data-chrome-choice="pdf-studio-design"]',"standard")
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    page.evaluate("location.hash = 'better-than-word'")
    page.wait_for_function("uiViews.current === 'better-than-word' && !document.getElementById('pdf-studio').childNodes.length")
    assert page.evaluate("getComputedStyle(document.documentElement).scrollbarGutter") == "auto"
    page.evaluate("location.hash = 'pdf-studio'")
    expect(fields.locator('[name="licenseType"]')).to_have_value("DEMO-PDF")
    expect(preview.locator('[data-document-field="licenseType"]')).to_have_text("DEMO-PDF")
    with page.expect_download() as event:
        save("markdown")
    assert Path(event.value.path()).read_text(encoding="utf-8") == rich.read(rich.DOCUMENT_LIBRARY)
    with page.expect_download() as event:
        save("paged-html")
    html_path = tmp_path / "downloaded.html"
    event.value.save_as(html_path)
    assert html_path.read_bytes() == review_bytes
    assert html_path.read_bytes().startswith(b"<!doctype html>")
    exported = page.context.new_page()
    try:
        exported.goto(html_path.as_uri())
        expect(exported.locator("section.markdown-page")).to_have_count(2)
        expect(exported.locator('[data-document-field="licenseType"]')).to_have_text("DEMO-PDF")
        expect(exported.locator("script")).to_have_count(0)
        target = tmp_path / "pdf-studio.pdf"
        exported.pdf(path=target, prefer_css_page_size=True)
        check_pdf(target.read_bytes())
        # These values are synthetic test data, not the user\'s document.
        evidence = ROOT / "test-results" / "pdf-studio"
        evidence.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(target, evidence / f"casebook-{theme}-{width}.pdf")
    finally:
        exported.close()
    save("pdf-print")
    expect(panel.locator("#pdf-studio-status")).to_have_text("📄 印刷")
    expect(fields.locator('[name="licenseType"]')).to_have_value("DEMO-PDF")
    fields.locator('button[type="reset"]').click()
    expect(preview.locator('[data-document-field="licenseType"]')).to_have_text("")


def test_link_chain_round_trip_in_render_market(page):
    """Exercise the existing flow + front checkouts and the actual vendored viewer."""
    from io import BytesIO
    import math
    import runpy

    import ascii_artist as aa
    from btklib.platform_adapter import horizontal_scroll_checkpoint
    from PIL import Image
    from pswlib import render_market as market
    from tools import rich_markdown as rich

    deps = ROOT / ".test-deps"
    ffss = deps / "flow/FluidFullSpeedSimulation"
    if not ffss.is_dir():
        pytest.skip("front-only lane without the flow checkout")
    chain = runpy.run_path(str(ffss / "fluidlib/link_chain.py"))
    judge = runpy.run_path(str(deps / "pythdragoras/pythlib/conditions.py"))["compare_conditions"]
    path = chain["snake_wave_path"](steps=20)[:15]
    path += [path[-1]] * 2 + path[-2::-1]
    run = chain["simulate_link_chain"](path, n_links=6, link_length=0.8, max_bend_deg=35)
    frames = run["frames"]
    assert frames[14]["nodes"] == frames[15]["nodes"] == frames[16]["nodes"]
    assert [f["nodes"][0] for f in frames] == list(map(list, path))
    assert [f["step"] for f in frames] == list(range(len(path)))
    lengths, bends = [], []
    for frame in frames:
        nodes = frame["nodes"]
        assert len(nodes) == 6
        lengths.extend(math.dist(a, b) for a, b in zip(nodes, nodes[1:]))
        for a, b, c in zip(nodes, nodes[1:], nodes[2:]):
            u, v = complex(*b) - complex(*a), complex(*c) - complex(*b)
            turn = u.conjugate() * v
            bends.append(abs(math.degrees(math.atan2(turn.imag, turn.real))))
    axes = {k: {"type": "continuous", "label": label, "unit": "cm"}
            for k, label in (("x", "横位置"), ("y", "高さ"))}
    args = dict(frames=frames, axes=axes, width=200, height=120, delay_cs=11)
    dw = rich._dragowing()
    assert dw.FIGURE_KINDS["gif-chain"] is dw.gif_chain_figure
    source = "# 連結\n\n" + rich.toon_fence("gif-chain", args)
    shown = rich.render_fragment(source, build_time={})
    page.set_viewport_size({"width": 320, "height": 840})
    page.set_content("<style>" + market.fragment_css(shown, ascii_artist=aa) + "</style>" + shown)
    image = page.locator("figure.dragowing-figure img")
    assert image.evaluate("e => e.complete && e.naturalWidth === 200 && e.naturalHeight === 120")
    raw = base64.b64decode(image.get_attribute("src").split(",", 1)[1], validate=True)
    with Image.open(BytesIO(raw)) as gif:
        saved = json.loads(gif.info["comment"])
        assert saved["args"]["axes"] == axes and saved["args"]["frames"] == frames
        restored = dw.figure_fence_spec(gif.info["comment"].decode())
        assert dw.figure_gif(restored) == raw
        # The head marker is white. Independently check its position on every
        # decoded image, so reversing only the raster frames also fails.
        xs, ys = zip(*(pt for f in frames for pt in f["nodes"]))
        scale = min((gif.width - 40) / (max(xs) - min(xs)), (gif.height - 40) / (max(ys) - min(ys)))
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        delays, pixels = [], []
        assert gif.n_frames == len(path)
        for i, (x, y) in enumerate(path):
            gif.seek(i)
            delays.append(gif.info["duration"])
            rgb = gif.convert("RGB")
            head = (round(gif.width / 2 + (x - cx) * scale), round(gif.height / 2 - (y - cy) * scale))
            assert rgb.getpixel(head) == (255, 255, 255)
            pixels.append(rgb.tobytes())
        assert pixels[14] == pixels[15] == pixels[16]
        assert pixels[13] != pixels[14] != pixels[17]
    page.locator("summary").press("Enter")
    strip = page.locator(".dw-read")
    receipt = horizontal_scroll_checkpoint(strip, require_scroll=True)
    assert receipt["ok"], receipt
    strip.press("ArrowRight")
    expect(strip.locator("li").nth(1)).to_be_in_viewport(ratio=0.9)
    strip.locator("li").last.scroll_into_view_if_needed()
    expect(strip.locator("li").last).to_be_in_viewport()
    headers = [f"step {i} · {i * 110} ms" for i in range(len(path))]
    assert strip.locator("li b").all_text_contents() == headers
    # The unit in the header is its own nested span; coordinate values are
    # the direct children emitted by DRAW. Both contracts remain observable.
    assert strip.locator("li > b .md-unit").all_text_contents() == ["ms"] * len(path)
    assert strip.locator("li > span").all_text_contents() == [
        f"#{n}　{x}, {y}" for f in frames for n, (x, y) in enumerate(f["nodes"])]
    caption = page.locator("figcaption").inner_text()
    for width in (24, 80):
        plain = rich.render_terminal(source, width=width, color=False)
        ansi = rich.render_terminal(source, width=width, color=True)
        assert "\x1b[" in ansi and re.sub(r"\x1b\[[0-9;]*m", "", ansi) == plain
        assert max(map(aa.display_width, plain.splitlines())) <= width
        for term in ("横位置 (cm)", "高さ (cm)", "再生間隔 110 ms"):
            assert term in plain and term in caption
        assert [line for line in plain.splitlines() if line.startswith("step ")] == headers
        if width == 80:
            rows = re.findall(r"│ #(\d+)\s*│ ([^│]+)│ ([^│]+)│", plain)
        else:
            rows = re.findall(r"(?m)^#(\d+)\nx:\s+(\S+)\ny:\s+(\S+)$", plain)
        assert [(int(n), float(x), float(y)) for n, x, y in rows] == [
            (n, x, y) for f in frames for n, (x, y) in enumerate(f["nodes"])]
    facts = {"pose": restored["layout"]["meta"]["gif"]["frames"], "delays": delays,
             "error": max(abs(v - 0.8) for v in lengths), "bend": max(bends)}
    conditions = {
        "ordered": {"col": "pose", "op": "sequence_equals", "value": [f["nodes"] for f in frames]},
        "timing": {"col": "delays", "op": "sequence_equals", "value": [110] * len(path)},
        "length": {"col": "error", "op": "<=", "value": 1e-12},
        "angle": {"col": "bend", "op": "<=", "value": 35 + 1e-10},
    }
    assert all(v is True for v in judge(facts, conditions).values())
    assert judge(dict(facts, pose=facts["pose"][::-1]), conditions)["ordered"] is False
    assert judge(dict(facts, delays=delays[:-1]), conditions)["timing"] is False


def test_a_simulation_notes_pager_opens_the_neighbour_in_place(page):
    """🔗 前へ／次へ between notes: inside 🪄 the press switches the note where it stands, a modified press and a link out of the library leave as links."""
    page.set_viewport_size({"width": 390, "height": 844})
    page.context.route("https://github.com/**", lambda route: route.fulfill(status=200, content_type="text/html", body="<title>file</title>"))
    page.goto("/tools/#simulation")
    page.wait_for_function("uiViews.current === 'simulation'")
    pocket = page.locator("#simulation")
    picker, shown = pocket.locator("#simulation-case"), pocket.locator("[data-library-case]:visible")
    choose_library(page, "simulation-case", "heat-pump")
    expect(picker).to_have_value("heat-pump")
    for way, key in (("next", "ac-transmission"), ("prev", "heat-pump"), ("prev", "pendulum-wall")):
        shown.locator(f"nav.ui-series a[rel={way}]").click()
        expect(picker).to_have_value(key)
        expect(shown).to_have_count(1)
        expect(shown).to_have_attribute("data-library-case", key)
        expect(shown).to_be_in_viewport()
        expect(pocket.locator("[data-pick-experiment][aria-pressed=true]")).to_have_attribute("data-pick-experiment", key)
        assert page.evaluate("location.hash") == "#simulation" and page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    with page.context.expect_page() as opened:
        shown.locator("nav.ui-series a[rel=next]").click(modifiers=["Control"])
    assert opened.value.url.endswith("/blob/main/docs/heat-pump.md")
    expect(picker).to_have_value("pendulum-wall")


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_simulation_estimate_anchors_open_the_existing_library_case(page, width, theme):
    """Direct links open the one simulation workshop, not another app or a second selection state."""
    from scripts import pocket_lab as lab

    page.set_viewport_size({"width": width, "height": 900})
    # This host test covers the 39 route/selection contracts rather than allocating 39 full Plotly canvases.
    # The existing Pages browser suite independently renders/recalculates using the real Plotly and Python room.
    page.route("**/tools/vendor/plotly.js", lambda route: route.abort())
    assert page.goto("/tools/#simulation-magsafe").ok
    page.wait_for_function("uiViews.current === 'simulation'")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    pocket = page.locator("#simulation")
    picker, nav = pocket.locator("#simulation-case"), pocket.locator("[data-pocket-navigation]")
    shown = pocket.locator("[data-library-of='simulation-case']:visible")
    topics = lab.topics()
    categories = {row["case"]: row["category"] for row in rich_markdown.app_data(SITE_READ(lab.SOURCE), lab.TOOL)["library"]}

    def selected(case):
        expect(picker).to_have_value(case)
        expect(shown).to_have_count(1)
        expect(shown).to_have_attribute("id", f"simulation-{case}")
        expect(shown).to_have_attribute("data-library-case", case)
        expect(nav.locator("[data-pick-category][aria-pressed=true]")).to_have_attribute("data-pick-category", categories[case])
        expect(nav.locator("[data-pick-experiment][aria-pressed=true]")).to_have_attribute("data-pick-experiment", case)
        expect(shown.locator("[data-calculation] [data-result]")).to_be_attached()
        expect(shown.locator("h2")).to_be_in_viewport()
        assert page.evaluate("uiViews.current === 'simulation' && document.documentElement.scrollWidth <= innerWidth + 1")
        expect(page.locator("[data-ui-view-not-found]")).to_have_count(0)
        assert page.url.endswith(f"#simulation-{case}")

    selected("magsafe")
    assert pocket.locator("#simulation-magsafe input[type=number][data-param=r]").input_value() == "8"
    expect(pocket.locator("#simulation-magsafe [data-reset]")).to_be_visible()
    for topic in topics:
        case = topic["id"]
        page.evaluate("key => location.hash = 'simulation-' + key", case)
        selected(case)
    # History navigation and the original Ising anchor still use the same view/picker.
    page.evaluate("location.hash = 'simulation-magsafe'")
    selected("magsafe")
    page.evaluate("location.hash = 'simulation-central-force'")
    selected("central-force")
    page.go_back()
    selected("magsafe")
    page.go_forward()
    selected("central-force")
    page.evaluate("location.hash = 'home'")
    page.wait_for_function("uiViews.current === 'home'")
    page.go_back()
    selected("central-force")
    page.evaluate("location.hash = 'simulation-ising-replay'")
    expect(picker).to_have_value("ising-chain")
    expect(pocket.locator("#simulation-ising-replay")).to_be_visible()
    expect(shown).to_have_count(1)
    assert page.evaluate("uiViews.current === 'simulation'")


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_simulation_selection_shares_the_actual_card_not_conditions(page, width, theme):
    """The existing library selection and share menu use only a real registered card address, without another history entry."""
    # Stub only the host clipboard (the share URL sanitizer and UI are real).
    page.add_init_script("""window.copiedLinks=[];
Object.defineProperty(navigator,'clipboard',{value:{writeText: async text=>window.copiedLinks.push(text)}});""")
    page.set_viewport_size({"width": width, "height": 900})
    page.route("**/tools/vendor/plotly.js", lambda route: route.abort())
    page.goto("/tools/?synthetic_private=discard#home")
    page.wait_for_function("uiViews.current === 'home'")
    page.locator('#home a[href="#simulation"]').click()
    page.wait_for_function("uiViews.current === 'simulation'")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    picker = page.locator("#simulation-case")
    expect(picker).to_have_value("heat")
    assert page.url.endswith("#simulation")  # default opening does not rewrite the route
    page.evaluate("history.replaceState({marker:'existing'},'')")
    initial = page.evaluate("history.length")
    choose_library(page, "simulation-case", "magsafe")
    expect(picker).to_have_value("magsafe")
    assert page.url.endswith("?synthetic_private=discard#simulation-magsafe")
    assert page.evaluate("history.length") == initial and page.evaluate("history.state") == {"marker": "existing"}
    radius = page.locator('#simulation-magsafe input[type=number][data-param=r]')
    radius.fill("17")
    more = page.locator('#tools-chrome [data-menu="more"]')
    more.locator(":scope > summary").click()
    more.locator('[data-share-link]').click()
    expect(more.locator('[data-share-said]')).to_contain_text('✅')
    link = page.evaluate("copiedLinks.at(-1)")
    assert link == page.url.split('?', 1)[0] + '#simulation-magsafe'
    more.locator(":scope > summary").click()
    page.go_back()
    page.wait_for_function("uiViews.current === 'home'")
    page.go_forward()
    expect(picker).to_have_value("magsafe")
    assert page.url.endswith("#simulation-magsafe") and page.evaluate("history.length") == initial
    # Another real selection changes the same history slot, not the previous card's stale link.
    choose_library(page, "simulation-case", "central-force")
    expect(picker).to_have_value("central-force")
    assert page.url.endswith("#simulation-central-force") and page.evaluate("history.length") == initial
    # An actual DOM id is insufficient until the owning view has declared it as a route.
    page.locator('[data-library-of="simulation-case"][data-library-case="heat-pump"]').evaluate(
        "card=>card.id='not-registered-by-view'")
    choose_library(page, "simulation-case", "heat-pump")
    expect(picker).to_have_value("heat-pump")
    assert page.url.endswith("#simulation") and page.evaluate("history.length") == initial
    # An unrelated heading and an unknown fragment aren't selected cards; leave them alone.
    page.evaluate("location.hash='simulation-design-panel'")
    choose_library(page, "simulation-case", "magsafe")
    expect(picker).to_have_value("magsafe")
    assert page.url.endswith("#simulation-design-panel")
    page.evaluate("location.hash='unregistered-example-route'")
    expect(page.locator('[data-ui-view-not-found]')).to_be_visible()
    choose_library(page, "simulation-case", "central-force")
    expect(picker).to_have_value("central-force")
    assert page.url.endswith("#unregistered-example-route")
    # A fresh browser has no sender-side input or storage, even after sharing.
    fresh = page.context.browser.new_context(viewport={"width": width, "height": 900})
    try:
        opened = fresh.new_page()
        opened.route("**/tools/vendor/plotly.js", lambda route: route.abort())
        opened.goto(link)
        expect(opened.locator("#simulation-case")).to_have_value("magsafe")
        expect(opened.locator('#simulation-magsafe input[type=number][data-param=r]')).to_have_value("8")
    finally:
        fresh.close()
    # A separate nonparticipating library has no registered selectable root anchor.
    page.goto("/tools/#molecule")
    select = page.locator("#molecule-case")
    expect(select).to_be_attached()
    options = select.locator("option").evaluate_all("all=>all.map(el=>el.value)")
    other = next(key for key in options if key and key != select.input_value())
    choose_library(page, "molecule-case", other)
    expect(select).to_have_value(other)
    assert page.url.endswith("#molecule")


@pytest.mark.parametrize("width, theme", ((320, "terminal"), (1280, "github-like")))
def test_the_workshop_shows_one_topic_at_a_time_with_its_calculation(page, width, theme):
    """🪄 One picker, one topic: a field's button, a topic's button, the quiz and the notes all move it, and each topic already shows its
    calculation. (This stage holds the host, not Pages' Plotly: the figures and the page's Python are
    test_the_workshop_draws_and_recalculates_in_the_page's, on the Pages artifact.)"""
    from collections import Counter
    page.set_viewport_size({"width": width, "height": 850})
    page.goto("/tools/#simulation")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    pocket = page.locator("#simulation")
    picker, nav, shown = pocket.locator("#simulation-case"), pocket.locator("[data-pocket-navigation]"), pocket.locator("[data-library-of='simulation-case']:visible")
    authored = [row["case"] for row in rich_markdown.app_data(SITE_READ("docs/site.md#simulation"), "simulation")["library"]]
    assert Counter(picker.locator("option").evaluate_all("options => options.map(option => option.value)")) == Counter(authored)
    expect(picker).to_have_value("heat")
    pressed = lambda kind: nav.locator(f"[data-pick-{kind}][aria-pressed=true]")
    for category, first in (("chemistry", "titration"), ("health", "oral-dose"), ("earth", "forest"), ("systems", "queue"), ("study", "dilution")):
        nav.locator(f"[data-pick-category='{category}']").click()
        expect(picker).to_have_value(first)
        expect(shown).to_have_count(1)
        expect(shown).to_have_attribute("data-library-case", first)
        expect(pressed("category")).to_have_attribute("data-pick-category", category)
        expect(pressed("experiment")).to_have_attribute("data-pick-experiment", first)
        expect(shown.locator(".pocket-values tbody tr[data-result]")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), first
    # ↔️ the topics of a field run sideways in their own box: the page does not grow with them
    row = nav.locator("[data-experiment-group='study']")
    assert row.evaluate("el => el.scrollWidth > el.clientWidth && getComputedStyle(el).overflowX === 'auto'")
    assert len(set(row.locator("button").evaluate_all("all => all.map(el => Math.round(el.getBoundingClientRect().top))"))) == 1
    # 🎚️ a slider and its number are one quantity
    dilution = pocket.locator("[data-sim='dilution']")
    dilution.locator("input[type=range][data-param=V2]").fill("100")
    expect(dilution.locator("input[type=number][data-param=V2]")).to_have_value("100")
    # 📝 the generated FFSS pack is the actual quiz; 🪄 on a question opens its topic with the question's own numbers
    nav.locator("[data-pick-experiment='pharmacist-exam-quiz']").click()
    cards = shown.locator("[data-ui-quiz] .ui-quiz-card")
    expect(cards).to_have_count(3)
    for at, answer in enumerate((lambda card: card.locator("[data-quiz-number]").fill("2"), lambda card: card.locator("fieldset input[type=radio]").nth(2).check(),
                                 lambda card: card.locator("[data-quiz-text]").fill("Henderson–Hasselbalch"))):
        answer(cards.nth(at))
        cards.nth(at).locator("[data-quiz-submit]").click()
        expect(cards.nth(at).locator("[data-quiz-feedback]")).to_have_text("正解")
        if at == 1:
            cards.nth(at).locator("[data-quiz-open-case]").click()
            expect(picker).to_have_value("oral-dose")
            expect(shown.locator("input[type=number][data-param=T]")).to_have_value("8")
            nav.locator("[data-pick-category='study']").click()
            nav.locator("[data-pick-experiment='pharmacist-exam-quiz']").click()
        cards.nth(at).locator("[data-quiz-submit]").click()
    expect(shown.locator("[data-quiz-score]")).to_have_text("3 / 3 正解")
    # 📖 a note opens in the same place, its circuit's views in one strip
    choose_library(page, "simulation-case", "first-order-relaxation")
    expect(pressed("category")).to_have_attribute("data-pick-category", "systems")
    expect(shown).to_have_count(1)
    expect(shown.locator(".ffss-axis .ffss-view-label")).to_have_text(["経過時間", "計算ステップ"])
    expect(shown.locator(".ffss-state")).to_be_visible()
    # 🎨 a design moves the same controls: a number half typed stays while editing. Reload keeps the design and the URL's
    # actual topic, not the edited numerical condition.
    nav.locator("[data-pick-category='health']").click()
    dose, field = pocket.locator("[data-sim='oral-dose']"), pocket.locator("[data-sim='oral-dose'] input[type=number][data-param=D]")
    main, regions = pocket.locator("main[data-ui-design]"), dose.locator("[data-ui-design-workspace] > [data-ui-design-region]")
    previous_dose = field.input_value()
    field.fill("120")
    # Finish the user's pending native edit first: blur commits the second history entry.
    # The following receipt is layout-only; all 28 native controls, including history, remain in its strict inventory.
    undo_two = dose.locator('[data-chrome-history="undo-2"]')
    expect(undo_two).to_be_disabled()
    field.blur()
    expect(undo_two).to_be_enabled()
    expect(field).to_have_value("120")
    expect(dose.locator('input[type=range][data-param=D]')).to_have_value("120")
    field.evaluate("e=>{window.layoutInputEvents=0;for(const type of ['input','change'])e.addEventListener(type,()=>layoutInputEvents++)}")
    with preserved_native_controls(dose, attributes=("data-param", "data-reset", "data-csv", "data-chrome-io")) as native:
        for design, order in (("textual", ["observation", "conditions"]), ("compact", ["conditions", "observation"]), ("iconic", ["conditions", "observation"])):
            choose(page, '[data-chrome-choice="simulation-design"]', design)
            page.locator('.ui-chrome [data-menu="settings"] > summary').click()
            expect(main).to_have_attribute("data-ui-design", design)
            assert regions.evaluate_all("all => all.map(el => el.dataset.uiDesignRegion)") == order
            _assert_preserved_native_controls(native)
            expect(field).to_have_value("120")
            first, second = regions.nth(0).bounding_box(), regions.nth(1).bounding_box()
            if width == 1280:   # ↔️ on a wide screen every design has the conditions beside the picture, in its own order
                assert second["x"] >= first["x"] + first["width"] - 1 and abs(second["y"] - first["y"]) < 2
            else:
                assert second["y"] >= first["y"] + first["height"] - 1
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), design
    assert page.evaluate("layoutInputEvents") == 0
    # Pure layout did not insert a history step: one native undo reaches the actual preceding value.
    history = page.locator('.ui-chrome [data-menu="more"]')
    history.locator('summary').click()
    history.locator('[data-chrome-history-act="undo"]').click()
    expect(field).to_have_value(previous_dose)
    history.locator('[data-chrome-history-act="redo"]').click()
    expect(field).to_have_value("120")
    history.locator('summary').click()
    choose(page, '[data-chrome-choice="simulation-design"]', "textual")
    page.reload()
    expect(pocket.locator('main[data-ui-design="textual"]')).to_be_visible()
    expect(picker).to_have_value("oral-dose")
    expect(field).to_have_value("100")  # only the topic link persists, never half-typed conditions
    assert page.url.endswith("#simulation-oral-dose")


def _assert_figure_strip(page, strip, count):
    """↔️ One strip of ``count`` figures: a labelled tab stop that moves sideways in its own box, each figure kept at a
    readable width with its image at its own size, while the document itself never scrolls sideways."""
    strip.scroll_into_view_if_needed()
    expect(strip).to_have_attribute("tabindex", "0")
    expect(strip).to_have_accessible_name(re.compile(f"図 {count} 枚"))
    items = strip.locator(":scope > li")
    expect(items).to_have_count(count)
    shape = strip.evaluate("""s => {
        const boxes = [...s.children].map(li => li.getBoundingClientRect());
        return {overflow: getComputedStyle(s).overflowX, width: s.clientWidth, extent: s.scrollWidth - s.clientWidth,
                rows: new Set(boxes.map(b => Math.round(b.top))).size, widths: boxes.map(b => b.width),
                images: [...s.querySelectorAll('img')].filter(i => i.getClientRects().length)
                    .map(i => [i.naturalWidth, i.getBoundingClientRect().width])};
    }""")
    assert shape["overflow"] in ("auto", "scroll") and shape["rows"] == 1 and shape["extent"] > 1, shape
    assert all(w >= min(shape["width"] - 40, 712) for w in shape["widths"]), shape     # 📐 never squashed
    assert all(shown == pytest.approx(native, abs=1) for native, shown in shape["images"] if native), shape
    strip.focus()
    expect(strip).to_be_focused()
    start = strip.evaluate("s => s.scrollLeft")
    page.keyboard.press("ArrowRight")
    page.wait_for_function("([s, x]) => s.scrollLeft > x", arg=[strip.element_handle(), start], timeout=5000)
    items.last.scroll_into_view_if_needed()
    expect(items.last).to_be_in_viewport(ratio=0.5)
    assert page.evaluate("(d => d.scrollWidth <= d.clientWidth + 1 && scrollX === 0)(document.documentElement)")


@pytest.mark.parametrize("width, height", ((1280, 937), (390, 844)))
def test_figures_that_follow_one_another_scroll_sideways_in_one_strip(page, width, height):
    """↔️ (#809) Charts that come one after another on a tool page are one horizontal strip, not a tall column: each FFSS
    experiment's axis views, the Daniell cell's figures and 🪞's checklists. A terminal that steps sideways by itself
    stays out of a strip, and only the strip moves: the page never scrolls sideways at a desktop or a phone width."""
    page.set_viewport_size({"width": width, "height": height})
    page.goto("/tools/#simulation")
    pocket = page.locator("#simulation")
    for case, counts in (("nephron-filtration", (2,)), ("daniell-cell", (3, 3))):
        choose_library(page, "simulation-case", case)
        shown = pocket.locator(f"[data-library-case='{case}']")
        expect(shown).to_be_visible()
        strips = shown.locator(".ui-shelf-row")
        expect(strips).to_have_count(len(counts))
        for at, count in enumerate(counts):
            _assert_figure_strip(page, strips.nth(at), count)
    expect(pocket.locator("[data-library-case='nephron-filtration'] .ffss-axis")).to_have_count(2)
    expect(pocket.locator("[data-library-case='nephron-filtration'] .ffss-state .ui-shelf-row")).to_have_count(0)
    page.goto("/tools/#honesty")
    strip = page.locator("#honesty .markdown-cards")                                    # 🔎 the score and its three checklists, one card each
    expect(strip).to_have_count(1)
    expect(strip.locator(".markdown-card")).to_have_count(4)
    expect(strip.locator(".markdown-card > figure.ascii-artist-checklist")).to_have_count(3)
    assert strip.evaluate("s => new Set([...s.children].map(c => Math.round(c.getBoundingClientRect().top))).size === 1 && s.scrollWidth > s.clientWidth")
    expect(page.locator("#honesty .ui-nav-section[open] > h2")).to_have_text(re.compile("^🔎 点検"))     # 🧭 and the only section that shows
    page.locator("#honesty .ui-navbar a", has_text="サブページ").click()
    expect(page.locator("#honesty .ui-nav-section[open] > h2")).to_have_text("🪞 サブページ")
    expect(strip).to_be_hidden()
    page.locator("#honesty .ui-nav-every").check()
    expect(strip).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def test_rich_markdown_draws_an_edited_ffss_circuit_in_the_preview_and_the_paged_html(page, tmp_path):
    """🪄 An edited `ffss:` TOON block is computed by FFSS in the Pyodide room and drawn by DRAgoWing, in the live preview
    and in the 💾 paged HTML alike, with its 🖥️ terminal stepped by hand in both; the frames go to
    test-results/rich-markdown/rich-markdown-ffss-<UTC>.gif."""
    from pswlib import gif as psw_gif
    import pysaiyanweboo as ui

    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": 640, "height": 800})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    note = (ROOT / "docs/first-order-relaxation.md").read_text(encoding="utf-8")
    fence = re.search(r"^```toon\nffss:\n.*?^```$", note, re.M | re.S).group(0)
    edited = fence.replace("RC = 8 s", "RC = 8 s（編集）").replace("t_end: 10", "t_end: 12")
    assert edited != fence
    manuscript = "# 放電の回路（編集）\n\n" + edited + "\n\n---\n\n## 次のページ\n"
    source = edit_manuscript(page)
    source.fill(manuscript)
    live = page.frame_locator("#rich-markdown-live")
    def expect_edited_circuit_tables(scope):
        # The same condition appears once in the summary and once per checkpoint.
        # Identify the tables by their headers, not by a positional/global cell.
        summary = scope.get_by_role("table").filter(has_text="総量の誤差（整数単位）")
        label = "RC = 8 s（編集）"
        expect(summary.get_by_role("cell", name=label, exact=True)).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
        comparison = scope.get_by_role("table").filter(has_text="計算ステップ")
        rows = comparison.get_by_role("row").filter(has_text=label)
        expect(rows).to_have_count(3)
        expect(rows.locator("td:first-child")).to_have_text(["1", "2", "10"])

    expect_edited_circuit_tables(live)  # edited manuscript, not the build's cache
    chart = live.locator(".dragowing-figure svg")
    expect(chart).to_have_count(1)
    expect(chart).to_be_visible()
    expect(live.locator("th", has_text="総量の誤差")).to_be_visible()
    expect(live.locator("th", has_text="最終観測値・残留電荷 (µC)")).to_be_visible()
    expect(live.locator(".dw-read li").last).to_contain_text("経過時間 (ms) 12000")
    expect(live.locator("code.language-toon")).to_have_count(0)
    frames = [(page.screenshot(), "✍️ 編集した ffss ブロック → プレビュー", True)]
    edited_case = live.locator("figure.aa-term", has_text="RC = 8 s（編集）")         # 🖥️ every tank and link, stepped by hand
    def scroll_to_final_frame(case):
        strip = case.locator(".aa-term-frames")
        expect(strip).to_have_attribute("tabindex", "0")
        expect(case.locator('input[type="radio"]')).to_have_count(0)
        first = strip.locator('pre[aria-label="⏱️ 0 ms"]')
        final = strip.locator('pre[aria-label="⏱️ 12000 ms"]')
        expect(first).to_have_count(1)
        expect(final).to_have_count(1)
        strip.scroll_into_view_if_needed()
        expect(first).to_be_in_viewport()
        assert strip.evaluate("e => e.scrollWidth > e.clientWidth && e.scrollLeft === 0")
        final.scroll_into_view_if_needed()
        expect(final).to_be_in_viewport()
        assert strip.evaluate("e => e.scrollLeft > 0")
        expect(final).to_contain_text("コンデンサ → 大地")
        return final

    scroll_to_final_frame(edited_case)
    frames.append((page.screenshot(), "🖥️ ターミナルを ⏱️ 12000 ms までコマ送り", True))
    menu = '.ui-chrome [data-menu="save"]'
    page.locator(menu + " > summary").click()
    with page.expect_download(timeout=60000) as event:
        page.locator(menu + ' [data-chrome-action="paged-html"]:visible').click()
    target = tmp_path / "ffss-pages.html"
    event.value.save_as(target)
    expect(source).to_have_value(manuscript)
    exported = page.context.new_page()
    try:
        exported.set_viewport_size({"width": 640, "height": 800})
        exported.goto(target.as_uri())
        sections = exported.locator("section.markdown-page")
        expect(sections).to_have_count(2)
        expect(sections.nth(0).locator(".dragowing-figure svg")).to_be_visible()
        expect_edited_circuit_tables(sections.nth(0))
        expect(sections.nth(0).locator("th", has_text="最終観測値・残留電荷 (µC)")).to_be_visible()
        expect(sections.nth(0).locator(".dw-read li").last).to_contain_text("経過時間 (ms) 12000")
        assert exported.locator("code.language-toon").count() == 0
        frames.append((exported.screenshot(), "💾 HTML（---で改ページ）にも同じ図", True))
        saved_case = sections.nth(0).locator("figure.aa-term", has_text="RC = 8 s（編集）")
        scroll_to_final_frame(saved_case)
        frames.append((exported.screenshot(), "🖥️ 💾 HTML でもスクリプトなしでコマ送り", True))
        encoder = page.context.new_page()
        encoder.set_content(psw_gif.gif_recorder_document())
        encoder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 640, "height": 800, "caption": 32})
        encoder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption, "ok": ok,
                                                      "delay": 1200} for png, caption, ok in frames])
        gif = base64.b64decode(encoder.evaluate("() => rec.encodeBase64({})")["gif"])
        encoder.close()
    finally:
        exported.close()
    target = gif_recorder.gif_targets(ROOT / "test-results" / "better-than-word", ["rich-markdown-ffss"], run_details=["timestamp"])
    target["rich-markdown-ffss"].write_bytes(gif)
    # Fresh manuscript: exact updates, not time / unit-label substitution.
    turn = edited.replace("quantity: time\n    label: 経過時間\n    unit: ms\n    scale: 1000",
                          "quantity: step\n    label: 経過ターン\n    unit: ターン").replace("dt: 1", "dt: 0.5")
    assert turn != edited
    source.fill("# ターン制の回路\n\n" + turn)
    expect(live.locator(".dw-read li").last).to_contain_text("経過ターン (ターン) 24", timeout=WARM_PYODIDE_TIMEOUT_MS)
    end_frame = live.locator("figure.aa-term").last.locator('pre[aria-label="🔢 経過ターン 24 ターン"]')
    expect(end_frame).to_have_count(1)
    expect(end_frame).to_contain_text("ポテンシャル")
    assert not errors, errors


def test_rich_markdown_is_typed_kept_as_office_files_and_a_word_file_opens_again(page, tmp_path):
    """✍️ 💾 📂 In Chromium with a real Pyodide room (jsDelivr): what is typed is drawn again in a frame that runs nothing (the
    build's figures, math and cards with it); the header's 💾 keeps the Markdown itself and Ironmate's Word, PowerPoint and Excel
    files; the Word file opens again as the Markdown that was typed. Frames go to
    test-results/rich-markdown/rich-markdown-document-<UTC>.gif."""
    import io
    import zipfile
    import pysaiyanweboo as ui

    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": 392, "height": 848})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    box, live, said = edit_manuscript(page), page.locator("#rich-markdown-live"), page.locator("#rich-markdown-status")
    cam = gif_recorder.GifCamera(page)
    # The published sample is checked against the canonical source by test_site.
    # Require the same rendered components when editing and reopening that sample.
    article = page.locator("#rich-markdown-document")
    counts = {selector: article.locator(selector).count() for selector in (
        ".ascii-artist-checklist", ".dragowing-figure svg", ".ascii-artist-grid",
        ".ascii-artist-card-diagram", ".ui-card", "math")}
    assert all(counts.values()), counts
    counts["math"] += 1
    counts["code.language-dragowing-figure"] = 1
    addition = ("\n## 追記 **太字**\n\n<div id=\"trap\" onclick=\"parent.trapped = 1\">raw</div>\n\n"
             "[外へ](https://example.com/)\n\n```mathml\n<math><mi>z</mi></math>\n```\n\n```dragowing-figure\n{half typed\n```\n")
    typed = box.input_value() + addition
    # Append using the actual editor instead of replacing its entire large manuscript.
    # This keeps the same full preview/export coverage without a growing fill payload.
    box.press("Control+End")
    page.keyboard.insert_text(addition)
    assert box.input_value() == typed
    expect(live).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)                    # 🐍 the room starts on the first keystroke
    frame = page.frame_locator("#rich-markdown-live")
    expect(frame.locator("h2", has_text="追記").locator("strong")).to_have_text("太字")
    expect(frame.locator(".ui-nav-section[open] > summary")).to_have_text("📏決まり")   # 📖 the words typed at the end show: their section opened
    expect(page.locator("#rich-markdown-document")).to_be_hidden()
    for selector, count in counts.items():
        assert frame.locator(selector).count() == count, selector          # the build's drawings again, new math, a refused figure as its words
    frame.locator("#trap").click()                                # typed HTML is shown and runs nothing
    assert page.evaluate("[window.trapped === undefined, document.documentElement.scrollWidth <= innerWidth + 1]") == [True, True]
    assert live.evaluate("f => [f.contentDocument.body.dataset.uiTheme, getComputedStyle(f.contentDocument.body).backgroundColor, f.getBoundingClientRect().height > 800]") == [
        *page.evaluate("[document.body.dataset.uiTheme, getComputedStyle(document.body).backgroundColor]"), True]   # the screen's theme, as tall as what it shows
    page.context.route("https://example.com/**", lambda route: route.fulfill(status=200, content_type="text/html", body="<title>outside</title>"))
    with page.context.expect_page() as outside:                   # a link leaves in a tab of its own; the frame stays what it shows
        frame.locator("a", has_text="外へ").click()
    assert outside.value.url == "https://example.com/" and live.evaluate("f => f.contentDocument.location.href") == "about:srcdoc"
    outside.value.close()
    cam.hold(700)
    menu, opens, kept = '.ui-chrome [data-menu="save"]', '.ui-chrome [data-menu="open"]', {}
    page.click(menu + " > summary")
    assert page.locator(f"{menu} [data-chrome-action]:visible").evaluate_all("rows => rows.map(row => row.textContent.trim())") == [
        "📝 Markdown", "📄 Word", "🌐 HTML（---で改ページ）", "📃 TXT（原稿）",
        "🧮 CSV（最初の表）", "🧾 JSON（最初のJSONコード）", "🧬 Base64（原稿）",
        "📽 PowerPoint", "📊 Excel", "📄 PDF（印刷）", "📜 現在の原稿TOON",
        "📜 公開版サイト全原稿TOON（編集中の内容を含まない）"]
    assert page.locator(f'{menu} [data-save="markdown"]').is_hidden()          # the header's own 📝 gives way to this view's
    cam.hold(500)
    def save_action(key):
        if not page.evaluate("document.querySelector('.ui-chrome [data-menu=save]').open"):
            page.click(menu + " > summary")
        page.click(f'{menu} [data-chrome-action="{key}"]:visible')

    def saved_bytes(key, name):
        try:
            with page.expect_download(timeout=60000) as download:
                save_action(key)
        except sync_api.TimeoutError:
            pytest.fail(f"{key}: no download; status={said.text_content()!r}; page errors={errors!r}")
        assert download.value.suggested_filename == name and said.text_content() == "💾 " + name
        return Path(download.value.path()).read_bytes()

    for key, ext in (("markdown", "md"), ("docx", "docx"), ("xlsx", "xlsx")):
        name = f"📗 書き方の手引き.{ext}"
        kept[key] = saved_bytes(key, name)
    assert kept["markdown"].decode("utf-8") == typed
    # The growing showcase is not a bounded slide deck. Keep its complete
    # preview, Markdown, Word and Excel checks; test PPTX with bounded content
    # and the separate explicit oversized input below.
    deck = "# 📝 Better than Word\n\n## PPTX の検査 **太字**\n\n| 名称 | 値 |\n| --- | --- |\n| 標本 | 42 |\n\n```python\nprint(42)\n```\n"
    box.fill(deck)
    expect(frame.locator("h2", has_text="PPTX の検査")).to_be_visible(timeout=60000)
    kept["pptx"] = saved_bytes("pptx", "📝 Better than Word.pptx")
    with zipfile.ZipFile(io.BytesIO(kept["pptx"])) as package:
        slides = "".join(package.read(path).decode("utf-8") for path in package.namelist()
                         if re.fullmatch(r"ppt/slides/slide\d+\.xml", path))
        assert all(word in slides for word in ("PPTX の検査", "標本", "42", "print(42)"))

    unexpectedly_downloaded = []
    def on_download(download):
        unexpectedly_downloaded.append(download)

    oversized = "# Oversized\n\n" + "\n\n".join(f"## Slide {index}\n\nText." for index in range(61))
    box.fill(oversized)
    expect(frame.locator("h2", has_text="Slide 60")).to_be_visible(timeout=60000)
    page.on("download", on_download)
    save_action("pptx")
    expect(said).to_contain_text("PPTX export supports at most 60 slides", timeout=60000)
    page.remove_listener("download", on_download)
    assert not unexpectedly_downloaded
    assert box.input_value() == oversized
    for key, part in (("docx", "word/document.xml"), ("pptx", "ppt/presentation.xml"), ("xlsx", "xl/workbook.xml")):
        with zipfile.ZipFile(io.BytesIO(kept[key])) as package:
            assert package.testzip() is None and part in package.namelist(), key
    with zipfile.ZipFile(io.BytesIO(kept["docx"])) as package:    # Word's own emphasis, and a fence as the Markdown that was typed
        document = package.read("word/document.xml").decode("utf-8")
        assert "<w:b/>" in document and "<w:vanish/>" in document and "dragowing-figure" in document and "追記" in document
    word = tmp_path / "typed.docx"
    word.write_bytes(kept["docx"])
    box.fill("x")
    page.click(opens + " > summary")
    with page.expect_file_chooser() as chooser:
        page.locator(opens + " [data-chrome-io-row] label").filter(has_text="📄 Word").click()
    chooser.value.set_files(str(word))
    expect(said).to_have_text("📂 typed.docx", timeout=60000)
    back = box.input_value()
    for line in ("# 📗 書き方の手引き", "## 追記 **太字**", '<div id="trap" onclick="parent.trapped = 1">raw</div>', "[外へ](https://example.com/)",
                 "```mathml\n<math><mi>z</mi></math>\n```", "```dragowing-figure\n{half typed\n```", ":::details 表示に対応していない場所では？"):
        assert line in back, line
    assert sum(back.count(mark) for mark in ("```ascii-figure", "```dragowing-figure", "```mathml", "```latex", "```python", "```toon")) == \
        sum(typed.count(mark) for mark in ("```ascii-figure", "```dragowing-figure", "```mathml", "```latex", "```python", "```toon"))
    every_section(frame)                                          # 📖 a file just opened shows one section, as any document does
    expect(frame.locator("h2", has_text="追記")).to_be_visible()    # and it is drawn as it was
    for selector, count in counts.items():
        assert frame.locator(selector).count() == count, selector
    # Hold just this input's debounced preview until the real Pyodide room rejects the bad Word file.
    # Run the same callback afterward and wait for its rendered result; it must not erase the warning.
    pending = back + "\n\n## 読み込み中の下書き\n"
    page.evaluate("""markdown => {
      const box = document.getElementById('rich-markdown-source'), timeout = window.setTimeout;
      try {
        window.setTimeout = callback => { window.releaseMarkdownPreview = callback; };
        box.value = markdown;
        box.dispatchEvent(new Event('input', {bubbles: true}));
      } finally { window.setTimeout = timeout; }
    }""", pending)
    word.write_bytes(b"not a word file")                          # ⚠️ what is not a Word file says so and changes nothing
    page.click(opens + " > summary")
    with page.expect_file_chooser() as chooser:
        page.locator(opens + " [data-chrome-io-row] label").filter(has_text="📄 Word").click()
    chooser.value.set_files(str(word))
    expect(said).to_have_text("⚠️ ValueError: not a Word file (.docx)")
    page.evaluate("() => window.releaseMarkdownPreview()")
    expect(frame.locator("h2", has_text="読み込み中の下書き")).to_be_visible()
    expect(said).to_have_text("⚠️ ValueError: not a Word file (.docx)")
    assert box.input_value() == pending and not errors
    cam.hold(700)
    target = gif_recorder.gif_targets(ROOT / "test-results" / "better-than-word", ["rich-markdown-document"], run_details=["timestamp"])
    target["rich-markdown-document"].write_bytes(gif_recorder.encode_gif(cam.shots, width=392))
    # The real editing test already owns a live room. Reuse it for the negative
    # uncached-block case instead of booting Python in every preset matrix cell.
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    # An unseen edit is source, not a stale cached form or an executable fragment.
    edited = ('```pswb-blocks\n[{"type":"params","metrics":[{"id":"edited-value","label":"edited <img src=x>",'
              '"value":"uncached"}]}]\n```\n')
    box.fill(edited)
    expect(frame.locator("code.language-pswb-blocks")).to_contain_text("edited <img src=x>", timeout=60000)
    expect(frame.locator(".ui-params, img")).to_have_count(0)
    assert not any("/rich-markdown/" in url and url.endswith(".mjs") for url in requests)
    assert not errors, errors


def test_moving_sample_is_recorded_for_a_pages_url(site, browser, tmp_path):
    pages = load_module("project_pages_samples", "scripts/project_pages.py")
    lines = pages.record_samples(tmp_path, {"tools/chat": site[1] + "/tools/#chat",
                                            "Portfolio": site[1] + "/index.html", "Gone": site[1] + "/no-such-page/",
                                            "tools/motion": site[1] + "/tools/#motion", "tools/maps": site[1] + "/tools/#maps",
                                            "tools/new": site[1] + "/tools/not-published-yet/",
                                            "tools/documents": site[1] + "/tools/#better-than-word"},
                                 browser=browser, captions={"tools/motion": "🎬 動画・GIF工房", "tools/new": "🆕 新しい道具"},
                                 stand_ins={name: pages.sample_stand_in(name) for name in ("tools/new", "tools/chat")})
    # Chat opens its own dock immediately; a theme click can time out in the
    # mobile view. A genuine recording (not a light stand-in) is required even
    # when it is the first Tools card in a fresh context.
    assert lines[0].startswith("🎥 tools/chat: "), lines[0]
    lines = lines[1:]
    gif = (tmp_path / "media/pages/portfolio.gif").read_bytes()
    assert gif[:6] == b"GIF89a" and lines[0].startswith("🎥 Portfolio: 2 frames")
    assert lines[1] == "⏸ Gone: RuntimeError: HTTP 404"                                   # an error page is not a sample
    assert (tmp_path / "media/pages/tools/motion.gif").read_bytes()[:6] == b"GIF89a" and lines[2].startswith("🎥 tools/motion: ")   # 🧰 a Tools card's page
    # 🧰 the next card lives on the same page under another #: it is opened afresh, not taken for a page that did not answer
    assert lines[3].startswith("🎥 tools/maps: "), lines[3]
    assert (tmp_path / "media/pages/tools/maps.gif").read_bytes() != (tmp_path / "media/pages/tools/motion.gif").read_bytes()
    assert re.fullmatch(r"⏸ tools/new: RuntimeError: HTTP 404 · 🖼 \d+ KiB", lines[4])     # 🖼 a Tools card is never left without a picture
    assert (tmp_path / "media/pages/tools/new.gif").read_bytes()[:6] == b"GIF89a" and not (tmp_path / "media/pages/gone.gif").exists()
    assert lines[5].startswith("🎥 tools/documents: "), lines[5]
    # Inspect the actual encoded first frame, not the desired CSS or a theme flag.
    # The old Modern-theme document preview measured about 36/255 on Pages.
    from PIL import Image, ImageStat
    for name in ("tools/chat", "tools/documents"):
        with Image.open(tmp_path / f"media/pages/{name}.gif") as preview:
            assert ImageStat.Stat(preview.convert("L")).mean[0] > 128, name
    # The same-origin repository card comes after the chat: its original
    # dark theme must still be recorded in a separate context.
    with Image.open(tmp_path / "media/pages/portfolio.gif") as preview:
        assert ImageStat.Stat(preview.convert("L")).mean[0] < 128
    assert pages.recorded_samples(tmp_path) == {"portfolio", "tools/chat", "tools/motion", "tools/maps", "tools/new", "tools/documents"}
    # 🪐 a card of several pages: a frame per page, and 🙂 a world's first question is tapped away so the picture is the place
    places = {"tools/worlds": [site[1] + "/tools/#world", site[1] + "/tools/#tokyo", site[1] + "/tools/#paris"]}
    asked = pages.record_samples(tmp_path, places, browser=browser)
    question = (tmp_path / "media/pages/tools/worlds.gif").read_bytes()
    walked = pages.record_samples(tmp_path, places, browser=browser, taps={"tools/worlds": next(card["tap"] for card in pages._front_module().PORTAL if card["id"] == "worlds")})
    assert asked[0].startswith("🎥 tools/worlds: 3 frames") and walked[0].startswith("🎥 tools/worlds: 3 frames")
    assert (tmp_path / "media/pages/tools/worlds.gif").read_bytes() != question


def test_parallel_samples_keep_order_and_failure_isolation(site, tmp_path):
    pages = load_module("project_pages_parallel_samples", "scripts/project_pages.py")
    urls = {"First": site[1] + "/index.html",
            "Missing": site[1] + "/no-such-page/",
            "tools/motion": site[1] + "/tools/#motion"}
    # Exercise the production path: each worker launches its own browser.
    lines = pages.record_samples(tmp_path, urls, workers=2)
    assert lines[0].startswith("🎥 First: ")
    assert lines[1] == "⏸ Missing: RuntimeError: HTTP 404"
    assert lines[2].startswith("🎥 tools/motion: ")
    assert (tmp_path / "media/pages/first.gif").read_bytes()[:6] == b"GIF89a"
    assert (tmp_path / "media/pages/tools/motion.gif").read_bytes()[:6] == b"GIF89a"
    assert not (tmp_path / "media/pages/missing.gif").exists()
    assert pages.recorded_samples(tmp_path) == {"first", "tools/motion"}


def test_a_tools_console_shows_its_moving_sample_and_opens_the_tool_with_a_gif(site, browser, page):
    """🎮 A 🧰 Tools console's screen plays the tool's moving sample, and pressing the console opens the tool. Frames go to
    test-results/front-page/front-page-tools-console-sample-<UTC>.gif."""
    pages = load_module("project_pages_tools_samples", "scripts/project_pages.py")
    import pysaiyanweboo as ui
    copy = site[0] / "with-samples.html"
    try:
        lines = pages.record_samples(site[0], {"tools/motion": site[1] + "/tools/#motion"}, browser=browser, captions={"tools/motion": "🎬 動画・GIF工房"})
        assert lines[0].startswith("🎥 tools/motion: ")
        copy.write_bytes(pages.render_front(ROOT, pages.recorded_samples(site[0]))["index.html"])   # the front page as the deploy builds it
        page.set_viewport_size({"width": 560, "height": 480})
        page.goto("/with-samples.html")
        console = page.locator('#tools a.ui-console[href="./tools/#motion"]')
        picture = console.locator(".ui-console-screen img")
        expect(page.locator("#tools .ui-console-screen img")).to_have_count(1)                   # only what was recorded
        expect(console.locator(".ui-console-name")).to_have_text(re.compile(r"^(動画・GIF工房|Video & GIF studio)$"))   # 🌐 in the browser's language
        console.scroll_into_view_if_needed()
        page.wait_for_function("img => img.complete && img.naturalWidth === 240 && img.naturalHeight === 456", arg=picture.element_handle())
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
        cam = gif_recorder.GifCamera(page)
        cam.hold(1200)
        console.click()                                                                         # 🎮 the console is the way in
        page.wait_for_url(site[1] + "/tools/#motion")
        expect(page.locator("#motion-script")).to_be_visible()                                  # 📝 the fold it opens with
        cam.hold(1200)
        gif = gif_recorder.encode_gif(cam.shots, width=392)
    finally:
        copy.unlink(missing_ok=True)
        shutil.rmtree(site[0] / "media/pages", ignore_errors=True)
    assert gif[:6] == b"GIF89a"
    target = gif_recorder.gif_targets(ROOT / "test-results" / "front-page", ["front-page-tools-console-sample"], run_details=["timestamp"])
    target["front-page-tools-console-sample"].write_bytes(gif)


def test_a_tool_page_is_its_manuscript_around_the_app_and_the_handbook_says_which_with_a_gif(page):
    """📗 A 🧰 tool's page is its manuscript (docs/tool-<id>.md): the prose above its ``app:`` fence stands above the working
    app and the prose below it under the app; 📗 書き方の手引き lists that manuscript beside the page it makes. Frames go to
    test-results/tools/tools-manuscript-around-app-and-handbook-<UTC>.gif."""
    import pysaiyanweboo as ui
    page.set_viewport_size({"width": 560, "height": 720})
    cam = gif_recorder.GifCamera(page)
    page.goto("/tools/#motion")
    above = page.locator('.tool-manuscript[data-manuscript="docs/site.md#motion"][data-at="top"]')
    expect(above).to_contain_text("端末内だけで")
    motion_tab(page, "#gif-make")
    expect(page.locator("#gif-make")).to_be_visible()
    assert above.evaluate("(text) => !!(text.compareDocumentPosition(document.getElementById('gif-make')) & Node.DOCUMENT_POSITION_FOLLOWING)")
    cam.hold(1200)
    page.goto("/tools/#chat")
    words = page.locator('.tool-manuscript[data-manuscript="docs/site.md#chat"]')
    expect(words).to_have_count(1)                                      # no prose below its app: no empty section there
    expect(words).to_have_attribute("data-at", "top")
    expect(words).to_contain_text("質問を送ると")
    record = page.locator("#chat [data-chat-record]")                   # 🧾 the examples to try and record are a closed fold: the chat comes first
    expect(record).not_to_have_attribute("open", "")
    record.evaluate("fold => { fold.open = true; }")                    # (the open chat covers it on this narrow window)
    row = page.locator("#chat .ui-steps.ui-shelf-row:visible").first     # ↔️ the examples go sideways, not down
    assert row.evaluate("(row) => row.scrollWidth > row.clientWidth && getComputedStyle(row).display === 'flex'")
    words.scroll_into_view_if_needed()
    cam.hold(1200)
    from tools import rich_markdown as rich
    page.goto("/tools/#better-than-word")
    open_document(page, "docs/agent-terms-glossary.md")
    expect(page.locator("#rich-markdown-source")).to_have_value(rich.preset_documents()["docs/agent-terms-glossary.md"])
    open_document(page, rich.SOURCE)
    expect(page.locator("#rich-markdown-source")).to_have_value(rich.preset_documents()[rich.SOURCE])
    frame = page.frame_locator("#rich-markdown-live")
    frame.locator('.ui-navbar[data-ui-look="sticky sections"] a', has_text="直す所").click()       # 📖 its section opens in the frame too
    expect(frame.get_by_role("heading", name="🗺️ どこを直すと何が変わるか")).to_be_visible()
    row = frame.locator("table tr").filter(has_text="🧰 道具：🎬 動画・GIF工房")
    expect(row).to_contain_text("docs/site.md#motion")
    expect(row).to_contain_text("道具（app:）の上と下に文章")
    row.scroll_into_view_if_needed()
    cam.hold(1200)
    assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
    gif = gif_recorder.encode_gif(cam.shots, width=392)
    assert gif[:6] == b"GIF89a"
    target = gif_recorder.gif_targets(ROOT / "test-results" / "tools", ["tools-manuscript-around-app-and-handbook"], run_details=["timestamp"])
    target["tools-manuscript-around-app-and-handbook"].write_bytes(gif)


def test_motion_draws_its_manuscript_into_speech_clips_and_a_gif_with_a_gif(page):
    """🎬 動画・GIF工房: 📝 the page's own Markdown＋TOON manuscript → 🎨 → each heading a 🗣️ line (``|ms`` its length), each
    DRAgoWing figure (⬛ for a scene of words alone) a 🎞 clip of that length and a frame of the 🎞 GIF, which ▶ つくる makes with
    the headings as captions. Frames go to test-results/tools/tools-motion-manuscript-to-gif-<UTC>.gif."""
    import pysaiyanweboo as ui
    page.set_viewport_size({"width": 640, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("/tools/#motion")
    page.wait_for_function("uiViews.current === 'motion' && document.querySelector('.ui-chrome[data-js]')")
    cam = gif_recorder.GifCamera(page)
    page.locator("#motion-script").scroll_into_view_if_needed()
    cam.hold(800)
    page.click("#motion-draw")
    expect(page.locator("#video-clips li")).to_have_count(3)
    script = page.locator("#motion-script")
    picker = page.locator("#motion-case")
    original = script.input_value()
    expect(picker).to_have_value("0")
    draft = "# Disposable draft|1000"
    script.fill(draft)
    expect(picker).to_have_value("")  # no selected example, even with only one option
    page.once("dialog", lambda dialog: dialog.dismiss())
    choose_library(page, "motion-case", "0")
    expect(script).to_have_value(draft)
    expect(picker).to_have_value("")
    page.once("dialog", lambda dialog: dialog.accept())
    choose_library(page, "motion-case", "0")
    expect(script).to_have_value(original)
    expect(picker).to_have_value("0")
    expect(page.locator("#motion-draw")).to_be_enabled()
    expect(page.locator("#video-clips li")).to_have_count(3)
    captions = ["🎬 動画・GIF工房", "📊 道具の数", "📈 コマが増える"]
    expect(page.locator("#video-speech")).to_have_value("\n".join(f"{caption}|{ms}" for caption, ms in zip(captions, (1500, 2500, 2500))))
    assert [hold.input_value() for hold in page.locator("#video-clips input").all()] == ["1500", "2500", "2500"]
    expect(page.locator("#video-caption")).to_have_text(captions[0])
    expect(page.locator("#video-frame")).to_be_visible()
    expect(page.locator("#video-idle")).to_be_hidden()
    page.locator("#video-stage").scroll_into_view_if_needed()
    cam.hold(800)
    assert page.eval_on_selector("#gif-files", "input => [...input.files].map(file => file.name)") == captions
    assert page.is_checked("#gif-names")                                                         # 🏷 the headings under the frames
    choose(page,'[data-chrome-choice="motion-design"]',"editing")
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    expect(page.locator('[data-ui-design-scope="motion"]')).to_have_attribute("data-ui-design","editing")
    assert page.eval_on_selector("#gif-files", "input => [...input.files].map(file => file.name)") == captions
    assert [hold.input_value() for hold in page.locator("#video-clips input").all()] == ["1500","2500","2500"]
    expect(script).to_be_visible()                                                               # 🗂️ 🎨 keeps the manuscript in sight
    motion_tab(page, "#gif-make")
    page.locator("#gif-make").scroll_into_view_if_needed()
    page.click("#gif-make")
    expect(page.locator("#gif-status")).to_contain_text("✅ 3")
    expect(page.locator("#gif-preview")).to_be_visible()
    page.locator("#gif-preview").scroll_into_view_if_needed()
    cam.hold(1200)
    assert errors == []
    gif = gif_recorder.encode_gif(cam.shots, width=392)
    assert gif[:6] == b"GIF89a"
    target = gif_recorder.gif_targets(ROOT / "test-results" / "tools", ["tools-motion-manuscript-to-gif"], run_details=["timestamp"])
    target["tools-motion-manuscript-to-gif"].write_bytes(gif)

def test_each_tool_page_s_pencil_opens_its_own_manuscript_with_a_gif(page):
    """The original pencil now opens the local explanation editor, without importing the generic editor or touching app data."""
    from tools import rich_markdown as rich
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: requests.append(request.url))
    cam = gif_recorder.GifCamera(page)
    for tool, input_id, width, theme in (("listen-compose", "#song-octave", 320, "terminal"),
                                        ("motion", "#motion-script", 1280, "github-like")):
        page.goto("about:blank")
        page.set_viewport_size({"width": width, "height": 800})
        requests.clear()
        page.goto(f"/tools/#{tool}")
        pencil = page.locator(f'#{tool} .manuscript-edit a[data-local-manuscript]')
        expect(pencil).to_be_visible()
        choose(page, COLOURS, theme)
        page.locator('.ui-chrome [data-menu="settings"] > summary').click()
        assert not any("/rich-markdown/local-manuscript.mjs" in url or f"/rich-markdown/{tool}.json" in url for url in requests)
        assert not any(url.endswith("/docs/site.toon") for url in requests)
        initial = page.locator(input_id).input_value()
        cam.hold(300)
        pencil.click()
        dialog = page.locator(".local-manuscript-dialog")
        box = dialog.locator("#local-manuscript-source")
        expect(dialog).to_be_visible()
        assert dialog.bounding_box()["width"] <= width
        expect(box).to_have_value(rich.read(f"docs/site.md#{tool}"), timeout=60000)
        assert page.evaluate("uiViews.current") == tool
        assert page.locator("#rich-markdown-panel").count() == 0
        assert not any("/rich-markdown/python.json" in url for url in requests)
        text = "# Local draft\n\nTOON manuscript preview only.\n"
        box.fill(text)
        dialog.get_by_role("button", name="プレビュー", exact=True).click()
        expect(dialog.frame_locator("iframe").locator("h1")).to_have_text("Local draft", timeout=60000)
        assert dialog.locator("iframe").get_attribute("sandbox") == ""
        with page.expect_download() as download:
            dialog.get_by_role("button", name="Markdownを保存", exact=True).click()
        assert Path(download.value.path()).read_text() == text
        assert download.value.suggested_filename == tool + "-manuscript.md"
        cam.hold(600)
        dialog.get_by_role("button", name="閉じる", exact=True).click()
        expect(dialog).to_be_hidden()
        assert page.locator(input_id).input_value() == initial
        pencil.click()
        expect(box).to_have_value(text)
        assert not any(url.endswith("/docs/site.toon") for url in requests)
        dialog.get_by_role("button", name="閉じる", exact=True).click()
    # A saved old pencil link still leads to the owner. It must not load the
    # generic editor's duplicate source or replace the private current draft.
    page.goto("about:blank")
    page.goto("/tools/#better-than-word?edit=motion")
    page.wait_for_function("uiViews.current === 'motion'")
    expect(page.locator("#local-manuscript-source")).to_have_value(rich.read("docs/site.md#motion"), timeout=60000)
    assert errors == []
    gif = gif_recorder.encode_gif(cam.shots, width=392)
    assert gif[:6] == b"GIF89a"
    target = gif_recorder.gif_targets(ROOT / "test-results" / "tools", ["tools-pencil-opens-its-manuscript"], run_details=["timestamp"])
    target["tools-pencil-opens-its-manuscript"].write_bytes(gif)


@pytest.mark.parametrize(("scenario", "attempt"), (
    ("cold-examples", 1), ("cold-worlds", 1),
    ("cold-worlds", 2), ("cold-examples", 2),
    ("cold-examples", 3), ("cold-worlds", 3),
    ("warm-examples", 1), ("nested-example", 1),
))
def test_workshop_startup_trace(page, capsys, record_property, scenario, attempt):
    """#1061: separate shell transfer, route transfer, visibility and a working user action.

    Each parameter gets the existing fresh visitor/context. The staged server isolates
    browser work; these times are observations, never a threshold or real-network claim.
    """
    page.set_viewport_size({"width": 390, "height": 800})
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    # ⏱️ every main-thread task over 50 ms from the document's start: a gap where the page cannot answer
    page.add_init_script("new PerformanceObserver(list => (globalThis.longTasks ??= []).push(...list.getEntries()"
                         ".map(task => [task.startTime, task.duration]))).observe({type: 'longtask'})")
    marks = {}
    now = lambda: page.evaluate("performance.now()")
    if scenario == "warm-examples":
        page.goto("/tools/#home", wait_until="domcontentloaded")
        page.wait_for_function("uiViews.current === 'home' && !document.documentElement.dataset.uiViewLoading")
        marks["start"] = now()
        page.goto("/tools/#examples")
    else:
        anchor = ("worlds" if scenario == "cold-worlds" else
                  "examples--markdown-の記法" if scenario == "nested-example" else "examples")
        page.goto("/tools/#" + anchor, wait_until="commit")
        marks["start"] = 0
    if scenario == "cold-worlds":
        shell = page.locator('[data-world-shell][data-world-route="world"]')
        expect(shell).to_be_visible(timeout=30000)
        marks["route_visible"] = now()
        picker = page.locator("#overworld-map .ui-world-pick-grid [data-emoji]").first
        expect(picker).to_be_visible(timeout=30000)
        marks["first_control_visible"] = now()
        picker.click()
        expect(page.locator("#overworld-map .ui-world-pick")).to_be_hidden()
        marks["first_action"] = now()
        # Pause is inside a deliberately closed settings menu; use the primary
        # visible world lift instead and verify the actual selected floor.
        lift = page.locator("#overworld-map .ui-world-goto")
        expect(lift).to_be_visible(timeout=30000)
        expect(lift).to_have_value("meadow")
        lift.select_option("forest")
        expect(page.locator("#overworld-floor-forest")).to_be_checked()
        expect(lift).to_have_value("forest")
        marks["post_gate_action"] = now()
        route = "#world-design-panel"
        wanted = ["/tools/views/worlds.html"]
    else:
        # Navigation at commit precedes module initialization on cold routes.
        page.wait_for_function("typeof uiViews !== 'undefined' && uiViews.current === 'examples' && !document.documentElement.dataset.uiViewLoading", timeout=30000)
        expect(page.locator("#examples-panel h1")).to_be_visible(timeout=30000)
        marks["route_visible"] = now()
        if scenario == "nested-example":
            section = page.locator('details.ui-nav-section:has(> h3[id="examples--markdown-の記法"])')
            expect(section.locator(":scope > template[data-src]")).to_have_count(0, timeout=30000)
            wanted = ["/tools/views/examples.html", "/tools/views/examples-2.html"]
        else:
            menu = page.locator('#examples-panel a[href="#examples-unit-studio"]').first
            expect(menu).to_be_visible(timeout=30000)
            marks["first_control_visible"] = now()
            menu.click()
            section = page.locator("details.ui-nav-section:has(> h2#examples-unit-studio)")
            wanted = ["/tools/views/examples.html", "/tools/views/examples-unit-studio.html"]   # 🪶 its section, fetched when opened
        example = section.locator("[data-example]:has([data-example-copy])").filter(visible=True).first
        button = example.locator("[data-example-copy]")
        expect(button).to_be_visible(timeout=30000)
        marks.setdefault("first_control_visible", now())
        marks["copy_control_visible"] = now()
        written = example.locator("code").first.text_content().removesuffix("\n")
        assert written
        button.click()
        expect(button).to_have_text("✅")
        assert written in page.evaluate("navigator.clipboard.readText()")
        marks["first_action"] = now()
        route = "#examples-panel"

    trace = page.evaluate("""selector => {
      const root = document.querySelector(selector);
      const visible = [...root.querySelectorAll('button,a[href],input,select,textarea,[tabindex]')].filter(e =>
        !e.disabled && e.getClientRects().length && getComputedStyle(e).visibility === 'visible' &&
        !e.closest('[hidden],[inert]')).length;
      const entry = e => ({path:new URL(e.name).pathname,start:e.startTime,
        responseStart:e.responseStart,end:e.responseEnd,transfer:e.transferSize,decoded:e.decodedBodySize});
      return {navigation:entry(performance.getEntriesByType('navigation')[0]),
        resources:performance.getEntriesByType('resource').map(entry),layoutVisibleCandidates:visible,
        routeElements:root.querySelectorAll('*').length,longTasks:globalThis.longTasks ?? []};
    }""", route)
    matching = [e for e in trace["resources"] if e["path"] in wanted]
    assert set(e["path"] for e in matching) == set(wanted), matching
    assert all(e["end"] >= e["responseStart"] >= e["start"] >= 0 for e in matching), matching
    assert marks["first_action"] >= marks["route_visible"] >= marks["start"]
    trace["resources"] = matching
    trace.update(scenario=scenario, attempt=attempt, viewport=[390, 800], marks=marks,
                 browser=page.context.browser.version, scope="staged-local; layout visible candidates are not proven operable")
    receipt = json.dumps(trace, sort_keys=True, ensure_ascii=False)
    record_property("workshop_startup_trace", receipt)
    with capsys.disabled():
        print("WORKSHOP_STARTUP_TRACE " + receipt, flush=True)


def test_the_examples_page_shows_one_tool_at_a_time_and_each_example_opens_in_its_tool_with_a_gif(page):
    """🗃️ 例の工房: the 🗃️ beside a tool's ✏️ opens that tool's section alone, 📋 copies an example, and ▶ puts it into the field its tool
    takes it in: a line (📐), a manuscript (🧊) and the chat's own field, which is beside the view (💬, nothing is sent). Frames go to
    test-results/tools/tools-examples-open-in-their-tools-<UTC>.gif."""
    page.set_viewport_size({"width": 390, "height": 800})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    cam = gif_recorder.GifCamera(page)
    page.goto("/tools/#unit-studio")
    page.locator("#unit-studio .manuscript-edit a[href='#examples-unit-studio']").click()
    page.wait_for_function("uiViews.current === 'examples'")
    expect(page.locator("#examples-unit-studio")).to_be_in_viewport()
    for tool, field, begins in (("unit-studio", "#unit-studio-expr", ""), ("model-studio", "#model-source", "type: mesh3d"), ("chat", "#tools-chat-input", "/help")):
        page.goto(f"/tools/#examples-{tool}")
        page.wait_for_function("uiViews.current === 'examples'")
        example = page.locator(f"details:has(#examples-{tool}) [data-example]:has([data-example-open])").filter(visible=True).first   # (one that is not in a closed fold)
        expect(example).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), tool
        written = example.locator("code").text_content().removesuffix("\n")
        assert written.startswith(begins)
        cam.hold(800)
        example.locator("[data-example-open]").click()
        expect(page.locator(field)).to_have_value(written, timeout=60000)
        assert page.evaluate("uiViews.current") == tool
        cam.hold(1200)
        if tool == "unit-studio":   # 🔁 the next example takes the last one's place without a question (an unexpected dialog would be dismissed)
            page.goto("/tools/#examples-unit-studio")
            page.wait_for_function("uiViews.current === 'examples'")
            after = page.locator("details:has(#examples-unit-studio) [data-example]:has([data-example-open])").nth(1)
            following = after.locator("code").text_content()
            after.locator("[data-example-open]").click()
            expect(page.locator(field)).to_have_value(following, timeout=60000)
    assert errors == []
    gif = gif_recorder.encode_gif(cam.shots, width=392)
    assert gif[:6] == b"GIF89a"
    target = gif_recorder.gif_targets(ROOT / "test-results" / "tools", ["tools-examples-open-in-their-tools"], run_details=["timestamp"])
    target["tools-examples-open-in-their-tools"].write_bytes(gif)

def test_examples_do_not_replace_a_typed_expression_without_confirmation(page):
    page.goto("/tools/#unit-studio")
    page.wait_for_function("uiViews.current === 'unit-studio'")
    field = page.locator("#unit-studio-expr")
    field.fill("123 W")
    page.goto("/tools/#examples-unit-studio")
    page.wait_for_function("uiViews.current === 'examples'")
    example = page.locator("details:has(#examples-unit-studio) [data-example]:has([data-example-open])").first
    dialogs = []
    def decline(dialog):
        dialogs.append(dialog.message)
        dialog.dismiss()
    page.on("dialog", decline)
    try:
        with page.expect_event("dialog", timeout=15000):
            example.locator("[data-example-open]").click()
        page.wait_for_function("uiViews.current === 'unit-studio'")
        assert len(dialogs) == 1 and "置き換" in dialogs[0]
        expect(field).to_have_value("123 W")
    finally:
        page.remove_listener("dialog", decline)



def _open_project_example(page, tool, field, marker, approve):
    page.goto(f"/tools/#examples-{tool}")
    page.wait_for_function("uiViews.current === 'examples'")
    config = json.loads(page.locator("#examples-config").text_content())
    targets = [f'[data-example="{i}"]' for i, item in enumerate(config["sets"]) if item.get("into") == field]
    assert targets
    example = page.locator(",".join(targets)).filter(has_text=marker).filter(has=page.locator("[data-example-open]")).first
    example.evaluate("(e)=>{for(let d=e.closest('details');d;d=d.parentElement.closest('details'))d.open=true;}")
    page.evaluate("""(field)=>{window.exampleChanges = 0;
        if(window.exampleListener) document.removeEventListener('change', window.exampleListener, true);
        window.exampleListener = e=>{if(e.target.matches(field))window.exampleChanges++;};
        document.addEventListener('change', window.exampleListener, true);
    }""", field)
    dialogs = []
    def respond(dialog):
        dialogs.append(dialog.message)
        dialog.accept() if approve else dialog.dismiss()
    page.on("dialog", respond)
    try:
        with page.expect_event("dialog", timeout=15000):
            example.locator("[data-example-open]").click()
        page.wait_for_function(f"uiViews.current === {json.dumps(tool)}")
        assert len(dialogs) == 1 and "置き換" in dialogs[0]
        if approve:
            page.wait_for_function("window.exampleChanges >= 1")
        assert page.evaluate("window.exampleChanges") == int(approve)
    finally:
        page.remove_listener("dialog", respond)


def test_motion_example_confirms_before_replacing_tracks(page):
    page.goto("/tools/#motion")
    page.wait_for_function("uiViews.current === 'motion'")
    expect(page.locator("#motion")).to_have_attribute("data-ui-view-ran", "", timeout=WARM_PYODIDE_TIMEOUT_MS)
    plan = {"schema": "portfolio-video-plan/1",
            "speech": [{"text": "temporary speech", "duration_us": 1000000}],
            "text_tracks": [{"id": "display-1", "text": "temporary caption|1000"},
                            {"id": "narration-2", "text": "temporary narration|1200"}]}
    page.locator("#video-open-plan").set_input_files(
        {"name": "temporary.json", "mimeType": "application/json", "buffer": json.dumps(plan).encode()})
    speech = page.locator("#video-speech")
    tracks = page.locator("[data-video-track^=display-] textarea,[data-video-track^=narration-] textarea")
    expect(speech).to_have_value("temporary speech|1000")
    expect(tracks).to_have_count(2)
    old = tracks.evaluate_all("(entries)=>entries.map(e=>e.value)")
    _open_project_example(page, "motion", "#video-open-plan", "右へ曲がります", False)
    expect(speech).to_have_value("temporary speech|1000")
    assert tracks.evaluate_all("(entries)=>entries.map(e=>e.value)") == old
    _open_project_example(page, "motion", "#video-open-plan", "右へ曲がります", True)
    expect(speech).to_have_value("右へ曲がります|1600")
    expect(tracks).to_have_count(1)
    expect(tracks.first).to_have_value("→ 右|1600")


def test_motion_plan_selected_before_deferred_module_is_consumed_once(page):
    # Deliberately hold the actual module: the deferred view can expose its native
    # file picker before its script binds. An already-selected File must not be lost.
    held = []
    page.expose_function("motionPlanModuleHeld", lambda: bool(held))
    page.route("**/tools/motion/studio.mjs", lambda route: held.append(route))
    page.goto("/tools/#motion", wait_until="domcontentloaded")
    page.wait_for_function("uiViews.current === 'motion'")
    # A route callback is delivered asynchronously even after the view is visible.
    # Wait for the actual held request, not for an arbitrary delay or a ready view.
    page.wait_for_function("() => window.motionPlanModuleHeld()")
    plan = {"schema": "portfolio-video-plan/1",
            "speech": [{"text": "early speech", "duration_us": 1000000}],
            "text_tracks": [{"id": "display-1", "text": "early caption|1000"},
                            {"id": "narration-2", "text": "early narration|1200"}]}
    try:
        assert held and not page.locator("#motion").evaluate("e=>e.hasAttribute('data-ui-view-ran')")
        page.locator("#video-open-plan").set_input_files(
            {"name": "early.json", "mimeType": "application/json", "buffer": json.dumps(plan).encode()})
        assert page.locator("#video-open-plan").evaluate("e=>e.files.length") == 1
    finally:
        for route in held:
            route.continue_()
        page.unroute("**/tools/motion/studio.mjs")
    expect(page.locator("#motion")).to_have_attribute("data-ui-view-ran", "", timeout=WARM_PYODIDE_TIMEOUT_MS)
    expect(page.locator("#video-speech")).to_have_value("early speech|1000")
    tracks = page.locator("[data-video-track^=display-] textarea,[data-video-track^=narration-] textarea")
    expect(tracks).to_have_count(2)
    restored = {"display-1": "early caption|1000", "narration-2": "early narration|1200"}
    assert dict(tracks.evaluate_all("(entries)=>entries.map(e=>[e.closest('[data-video-track]').dataset.videoTrack,e.value])")) == restored
    assert page.locator("#video-open-plan").evaluate("e=>e.files.length") == 0
    page.evaluate("location.hash='home'")
    page.wait_for_function("uiViews.current==='home'")
    page.evaluate("location.hash='motion'")
    page.wait_for_function("uiViews.current==='motion'")
    expect(page.locator("#video-speech")).to_have_value("early speech|1000")
    expect(tracks).to_have_count(2)
    assert dict(tracks.evaluate_all("(entries)=>entries.map(e=>[e.closest('[data-video-track]').dataset.videoTrack,e.value])")) == restored


@pytest.mark.parametrize(("field", "marker"), [
    ("#song-open-toon", "長調の音階"),
    ("#song-open", "score-partwise"),
])
def test_music_example_confirms_before_replacing_saved_score(page, field, marker):
    draft = {"key": "C", "bpm": 147, "order": "", "lyrics": "temporary draft",
             "tracks": [{"id": "track-1", "name": "temporary one", "voice": "piano", "notes": []},
                        {"id": "track-2", "name": "temporary two", "voice": "piano", "notes": []}]}
    page.add_init_script("if (!localStorage.getItem('portfolio-song')) localStorage.setItem('portfolio-song',"
                         + json.dumps(json.dumps(draft)) + ")")
    page.goto("/tools/#listen-compose")
    page.wait_for_function("uiViews.current === 'listen-compose'")
    expect(page.locator("#song-bpm")).to_have_value("147")
    page.locator("#song-bpm").fill("149")
    page.wait_for_function("JSON.parse(localStorage.getItem('portfolio-song')).bpm === 149")
    old = page.evaluate("localStorage.getItem('portfolio-song')")
    _open_project_example(page, "listen-compose", field, marker, False)
    assert page.evaluate("localStorage.getItem('portfolio-song')") == old
    page.reload()
    expect(page.locator("#song-bpm")).to_have_value("149")
    assert page.evaluate("localStorage.getItem('portfolio-song')") == old
    _open_project_example(page, "listen-compose", field, marker, True)
    # The existing importer has been invoked exactly once; wait for its real saved-score replacement, not playback.
    page.wait_for_function("(old)=>localStorage.getItem('portfolio-song')!==old", arg=old, timeout=PYODIDE_BOOT_TIMEOUT_MS)
    expect(page.locator("#song-status")).to_contain_text("song.", timeout=15000)
    assert page.evaluate("window.exampleChanges") == 1


def test_better_than_word_opens_and_saves_the_same_formats_and_shows_its_layers_with_a_gif(page):
    """📝 Better than Word: 📂 and 💾 list the same formats in the same order (🧬 Base64 among them; 💾 adds PowerPoint and Excel),
    its own inputs are out of sight, its Base64 saved through 💾 opens back through 📂 as the same manuscript, and 🔍 中間データ by
    the tabs shows the page's layers in the page's place. 📗 書き方の手引き opens through the document library. Frames go to
    test-results/tools/tools-better-than-word-formats-and-layers-<UTC>.gif."""
    import pysaiyanweboo as ui
    from tools import rich_markdown as rich
    page.set_viewport_size({"width": 640, "height": 800})
    opens, saves, errors = '.ui-chrome [data-menu="open"]', '.ui-chrome [data-menu="save"]', []
    page.on("pageerror", lambda error: errors.append(str(error)))
    source = "# 巻物\n\nheader gave this file, see [the guide](#guide).\n\n## guide\n"
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    cam = gif_recorder.GifCamera(page)
    for key in rich.INPUT_FORMATS:                                                                    # 📂 the header's to take
        expect(page.locator(f"#rich-markdown-{key}")).to_be_hidden()
    page.click(opens + " > summary")
    assert page.locator(opens + " [data-chrome-io-row] label").all_text_contents() == [
        f'{name}（{"/".join(formats)}）' for name, formats in rich.INPUT_FORMATS.values()]
    cam.hold(500)
    with page.expect_file_chooser() as chooser:
        page.locator(opens + " [data-chrome-io-row] label").filter(has_text="📝 Markdown").click()
    chooser.value.set_files({"name": "mine.md", "mimeType": "text/markdown", "buffer": source.encode("utf-8")})
    expect(page.locator("#rich-markdown-source")).to_have_value(source, timeout=60000)
    page.click(saves + " > summary")                                                                    # 💾 the same formats, in the same order
    assert page.locator(saves + " [data-chrome-action]:visible").all_text_contents() == list(rich.SAVES.values())
    assert [label.split("（")[0] for label in rich.SAVES.values()][:7] == [name for name, _ in rich.INPUT_FORMATS.values()][:7]
    cam.hold(500)
    with page.expect_download(timeout=60000) as download:
        if not page.evaluate("document.querySelector('.ui-chrome [data-menu=save]').open"):
            page.click(saves + " > summary")
        page.click(saves + ' [data-chrome-action="base64"]')
    assert download.value.suggested_filename == "巻物.md.b64"
    coded = Path(download.value.path()).read_bytes()
    assert base64.b64decode(coded).decode("utf-8") == source and max(map(len, coded.splitlines())) <= 76
    edit_manuscript(page).fill("# 別の原稿\n")
    page.click(opens + " > summary")
    with page.expect_file_chooser() as chooser:
        page.locator(opens + " [data-chrome-io-row] label").filter(has_text="🧬 Base64").click()
    chooser.value.set_files({"name": "巻物.md.b64", "mimeType": "text/plain", "buffer": coded})
    expect(page.locator("#rich-markdown-source")).to_have_value(source, timeout=60000)              # 🧬 back as the same manuscript
    cam.hold(500)
    page.locator('[data-studio-inspector="rich-markdown-inspector"]:not([open]) > summary').click()
    layer, view = page.locator("#rich-markdown-layer"), page.locator("#rich-markdown-layer-view")      # 🔍 by the tabs
    layers = rich.app_data(rich.read("docs/site.md#better-than-word"), "better-than-word")["layers"]
    assert layer.locator("option").all_text_contents() == [row["label"] for row in layers]
    assert layer.locator("option").evaluate_all("options=>options.map(option=>option.value)") == [row["id"] for row in layers]
    expect(layer).to_have_value("")  # ordinary preview is still the default
    expect(view).to_be_hidden()
    layer.select_option("outline")
    expect(view).to_be_visible()
    expect(view).to_contain_text("#guide", timeout=60000)
    cam.hold(700)
    layer.select_option("base64")
    expect(view).to_contain_text("SHA-256", timeout=60000)
    cam.hold(700)
    layer.select_option("")
    expect(view).to_be_hidden()
    page.once("dialog", lambda dialog: dialog.accept())
    open_document(page, rich.SOURCE)                                                                   # 📗 the same document library
    expect(page.locator("#rich-markdown-source")).to_have_value(rich.preset_documents()[rich.SOURCE])
    assert page.evaluate("uiViews.current") == "better-than-word"
    expect(page.locator('[data-ui-nav="handbook"], section[data-ui-view][id="handbook"]')).to_have_count(0)
    cam.hold(700)
    assert errors == []
    gif = gif_recorder.encode_gif(cam.shots, width=392)
    assert gif[:6] == b"GIF89a"
    target = gif_recorder.gif_targets(ROOT / "test-results" / "tools", ["tools-better-than-word-formats-and-layers"], run_details=["timestamp"])
    target["tools-better-than-word-formats-and-layers"].write_bytes(gif)


def test_every_page_of_the_site_opens_as_one_paged_manuscript_with_a_gif(page):
    """🗂️ 📂's row opens the whole site as one manuscript, a page each: the room draws it (it is not shipped drawn), 🔍
    改ページプレビュー shows 🏠 the front page and each 🧰 page as its own page. Frames go to
    test-results/tools/tools-site-pages-<UTC>.gif."""
    import pysaiyanweboo as ui
    from tools import rich_markdown as rich
    page.set_viewport_size({"width": 640, "height": 800})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    cam = gif_recorder.GifCamera(page)
    choose_library(page, "rich-markdown-case", "site-pages")
    cam.hold(500)
    text = rich.preset_documents()["docs/site-pages.md"]
    expect(page.locator("#rich-markdown-source")).to_have_value(text, timeout=60000)
    live = page.frame_locator("#rich-markdown-live")
    expect(live.locator("h1").first).to_have_text("🗂️ サイトの全ページ", timeout=PYODIDE_BOOT_TIMEOUT_MS)
    cam.hold(700)
    page.locator('[data-studio-inspector="rich-markdown-inspector"]:not([open]) > summary').click()
    page.locator("#rich-markdown-layer").select_option("paged")
    pages = len(re.findall(r"^# [^\n]+\n\n原稿：`", text, re.M))
    breaks = len(re.findall(r"^---$", SITE_READ("docs/site.md"), re.M))   # 🏠 the front page is three pages itself
    expect(live.locator("section.markdown-page")).to_have_count(pages + 1 + breaks, timeout=30000)   # the note's own words, then each page
    expect(live.locator("section.markdown-page h1")).to_have_count(pages + 1)
    expect(live.locator(".rich-fence-error")).to_have_count(0)
    cam.hold(700)
    assert errors == []
    gif = gif_recorder.encode_gif(cam.shots, width=392)
    target = gif_recorder.gif_targets(ROOT / "test-results" / "tools", ["tools-site-pages"], run_details=["timestamp"])
    target["tools-site-pages"].write_bytes(gif)


def write_default_mode(site, mode):
    """Exercise the browser with another build-time default; the 🗺️ Page rows are checked in test_site.py."""
    path = site[0] / "index.html"
    def replace(match):
        data = json.loads(match[2])
        data["defaultViewMode"] = mode
        return match[1] + json.dumps(data, ensure_ascii=False).replace("<", "\\u003c") + match[3]
    page, changed = re.subn(r'(<script type="application/json" id="page-data">)(.*?)(</script>)',
                            replace, path.read_text(encoding="utf-8"), count=1, flags=re.S)
    assert changed == 1
    path.write_text(page, encoding="utf-8")


@pytest.fixture
def page(site, browser):
    """A fresh visitor (empty localStorage) with the default config; third-party hosts are answered locally."""
    write_default_mode(site, "modern")
    context = browser.new_context(base_url=site[1])
    tab = context.new_page()
    tab.route("https://img.shields.io/**", lambda route: route.fulfill(
        status=200, content_type="image/svg+xml", path=str(ROOT / "tests/fixtures/github-stars.svg")))
    try:
        yield tab
    finally:
        context.close()
        write_default_mode(site, "modern")


def front_ready(page):
    """⏳ The front page's script ran: the display mode is applied, the profile is mounted in its notation and ⚙️ is bound.
    A condition on the page itself instead of networkidle, which waits out 500 ms of quiet on every visit (#1053)."""
    page.wait_for_function("document.body.dataset.viewMode && document.getElementById('profile-render-root').dataset.renderer"
                           " && document.querySelector('.ui-chrome[data-js]')")


def open_front(page, site, config_mode="modern"):
    write_default_mode(site, config_mode)
    page.goto("/")
    front_ready(page)
    return page.locator("body").get_attribute("data-view-mode")


MODE, COLOURS = '[data-chrome-choice="mode"]', "[data-ui-theme-switch]"   # ⚙️ 🎛️ the display mode, 🎨 the colours (the site chrome's)


def every_section(article):
    """📖 The handbook shows one section at a time: 全部開く shows them all, as a reader of the whole does."""
    article.locator(".ui-nav-every").check()
    return article


def every_kind(page, *kinds):
    """🗃️ Open these kinds of 📝's examples from their strip, each fetched as it opens, then keep them all open: what they hold together."""
    page.goto("/tools/#examples-better-than-word")
    page.wait_for_function("uiViews.current === 'examples' && !document.documentElement.dataset.uiViewLoading")
    catalogue = page.locator("#examples-panel .ui-nav-sections .ui-nav-sections")
    for kind in kinds:
        catalogue.locator(":scope > .ui-navbar a").filter(has=page.get_by_text(kind, exact=True)).click()
        section = catalogue.locator(":scope > .ui-nav-section[open]")
        expect(section.locator(":scope > summary")).to_contain_text(kind)
        expect(section.locator(":scope > .markdown-cards")).to_be_visible()
    catalogue.locator(":scope > .ui-nav-section").evaluate_all(
        "all => { for (const one of all) one.removeAttribute('name'); for (const one of all) one.open = !one.querySelector(':scope > template') }")
    return catalogue


def edit_manuscript(page):
    page.locator("#rich-markdown-workspace > details > summary").click()
    return page.locator("#rich-markdown-source")


def choose_library(page, source_id, value):
    """Pick from 📚 in the current view's sidebar, not the hidden native select."""
    menu = page.locator('.ui-world-side > details[data-menu="tool"]').filter(has=page.locator('summary', has_text="📚"))
    expect(menu).to_be_visible()
    if not menu.evaluate("d => d.open"):
        menu.locator("> summary").click()
    menu.locator(f'[data-library-source="{source_id}"] input[value="{value}"]').click()   # 📚 one press on its row, no pull-down (a kept draft leaves it unchecked)


def open_document(page, path):
    """📚 Open a shipped document as a visitor does: from the sidebar."""
    from tools import rich_markdown as rich
    choose_library(page, "rich-markdown-case", rich.page_key(path))


def choose(page, control, value):
    """Pick in ⚙️ as a visitor does: open it if it is shut, then choose."""
    menu = page.locator('.ui-chrome [data-menu="settings"]')
    if not menu.evaluate("d => d.open"):
        menu.locator("> summary").click()
    page.select_option(f".ui-chrome {control}", value)


def select_mode(page, mode):
    choose(page, MODE, mode)
    expect(page.locator("body")).to_have_attribute("data-view-mode", mode)


@pytest.mark.parametrize("width", (320,1280))
@pytest.mark.parametrize("theme", ("github-like","modern"))
def test_video_preview_and_tracks_share_a_responsive_workspace(page, width, theme):
    page.set_viewport_size({"width": width, "height": 800})
    page.goto("/tools/#motion")
    choose(page, COLOURS, theme)
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
    menu = page.locator('.ui-chrome [data-menu="settings"]')
    if menu.evaluate("d => d.open"):
        menu.locator("> summary").click()
    preview = page.locator("[data-video-preview]").bounding_box()
    tracks = page.locator("[data-video-tracks]").bounding_box()
    assert preview and tracks
    if width == 1280:
        assert tracks["x"] >= preview["x"] + preview["width"] - 1
    else:
        assert tracks["y"] >= preview["y"] + preview["height"] - 1
    assert page.locator("#video-play").bounding_box()["y"] < page.locator("#video-stage").bounding_box()["y"]
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    timeline = page.locator("#video-timeline [data-ui-media-timeline]")
    expect(timeline).to_be_visible()
    expect(timeline).to_have_attribute("data-duration-us", "12000000")
    expect(timeline).to_have_attribute("data-position-us", "0")
    expect(timeline.locator('[data-track="speech"] [data-clip]')).to_have_count(3)
    expect(page.locator("#video-caption")).to_have_text("画面右上の共有ボタンを押します")
    expect(page.locator("#video-caption")).to_be_visible()
    # A caption is not an image: explain why the visual is absent without
    # generating one, and keep both the speech preview and help inside the stage.
    expect(page.locator("#video-frame")).to_be_hidden()
    expect(page.locator("#video-canvas")).to_be_hidden()
    expect(page.locator("#video-idle")).to_be_visible()
    expect(page.locator("#video-idle")).to_contain_text("🎨 コマにする")
    def assert_preview_contains_text():
        stage = page.locator("#video-stage").bounding_box()
        assert stage
        for selector in ("#video-caption", "#video-idle"):
            box = page.locator(selector).bounding_box()
            if box:
                assert box["x"] >= stage["x"] - 1
                assert box["y"] >= stage["y"] - 1
                assert box["x"] + box["width"] <= stage["x"] + stage["width"] + 1
                assert box["y"] + box["height"] <= stage["y"] + stage["height"] + 1
    assert_preview_contains_text()
    expect(page.locator('[data-motion-script] code')).to_have_text(["---", "|1500"])
    assert page.locator("#video-timeline").bounding_box()["y"] < page.locator("#video-stage").bounding_box()["y"]
    motion_tab(page, "#video-speech")
    page.locator("#video-speech").fill("")
    expect(page.locator("#video-idle")).to_be_visible()
    expect(page.locator("#video-idle")).to_contain_text("🎨 コマにする")
    expect(page.locator("#video-caption")).to_be_hidden()
    assert_preview_contains_text()
    page.locator("#video-speech").fill("hello|1200\nworld|1200")
    expect(timeline).to_have_attribute("data-duration-us", "2400000")
    expect(page.locator("#video-caption")).to_have_text("hello")
    expect(page.locator("#video-caption")).to_be_visible()
    expect(page.locator("#video-idle")).to_be_visible()
    assert_preview_contains_text()
    root = page.locator('[data-ui-design-scope="motion"]')
    local = root.locator("#motion-design-choice")
    workspace = root.locator("[data-video-workspace]")
    speech = root.locator("#video-speech")
    expect(local).to_be_hidden()
    expect(root).to_have_attribute("data-ui-design","standard")
    speech.focus()
    speech.press("Tab")
    page.evaluate("window.motionTab=document.activeElement")
    speech.focus()
    speech.press("Control+End")
    original = speech.input_value()
    page.keyboard.insert_text(" ")
    expect(speech).to_have_value(original+" ")
    expect(timeline).to_have_attribute("data-duration-us","2400000")
    selection = speech.evaluate("""el=>{el.setSelectionRange(1,3); window.motionBlur=0;
      el.addEventListener('blur',()=>window.motionBlur++);return [el.selectionStart,el.selectionEnd];}""")
    page.evaluate("""()=>{window.motionNodes=Object.fromEntries(['video-speech','motion-script','video-stage','video-canvas','video-frame','video-timeline','gif-files'].map(id=>[id,document.getElementById(id)]));}""")
    for design, label, gap in (("editing","再生","16px"),("standard","▶ 再生","12px")):
        local.evaluate("(el,v)=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}))}", design)
        expect(root).to_have_attribute("data-ui-design",design)
        expect(root.locator("#video-play")).to_have_text(label)
        expect(root.locator("#video-play")).to_have_attribute("aria-label","▶ 再生")
        expect(page.locator('[data-chrome-choice="motion-design"]')).to_have_value(design)
        assert workspace.locator(":scope > [data-ui-design-region]").evaluate_all("es=>es.map(e=>e.dataset.uiDesignRegion)") == ["preview","tracks"]
        assert workspace.evaluate("el=>getComputedStyle(el).gap") == gap
        assert speech.evaluate("el=>[el.selectionStart,el.selectionEnd]") == selection
        assert speech.evaluate("el=>document.activeElement===el && window.motionBlur===0")
        assert page.evaluate("Object.entries(window.motionNodes).every(([id,node])=>node===document.getElementById(id))")
        expect(speech).to_have_value(original+" ")
        expect(timeline).to_have_attribute("data-position-us","0")
        if design == "editing" and width >= 901:
            assert root.locator("[data-video-tracks]").bounding_box()["width"] > root.locator("[data-video-preview]").bounding_box()["width"] * 1.4
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    speech.press("Control+z")
    expect(speech).to_have_value(original)
    local.evaluate("el=>{el.value='editing';el.dispatchEvent(new Event('input',{bubbles:true}))}")
    speech.press("Tab")
    assert page.evaluate("document.activeElement===window.motionTab")
    local.evaluate("el=>{el.value='standard';el.dispatchEvent(new Event('input',{bubbles:true}))}")
    page.locator("#video-play").click()
    page.wait_for_function("Number(document.querySelector('#video-timeline [data-ui-media-timeline]').dataset.positionUs) > 0")
    said = timeline.get_attribute("data-duration-us")   # 🗣️ "hello" takes longer to say than its 1200 ms, so its line lasts longer
    assert int(said) > 2_400_000
    expect(timeline.locator('[data-track="speech"] [data-clip="speech-1"]')).to_have_attribute("aria-current", "time", timeout=5000)
    expect(page.locator("#video-caption")).to_have_text("world")
    expect(timeline).to_have_attribute("data-position-us", said, timeout=5000)
    lines = timeline.locator('[data-track="speech"] [data-clip]')
    cuts = lines.evaluate_all("es=>es.map(e=>({...e.dataset}))")
    assert [cut["clip"] for cut in cuts] == ["speech-0", "speech-1"]
    current = timeline.locator("[aria-current=time]").evaluate_all("es=>es.map(e=>e.dataset.clip)")
    choose(page,'[data-chrome-choice="motion-design"]',"editing")
    menu.locator("> summary").click()
    expect(root).to_have_attribute("data-ui-design","editing")
    expect(timeline).to_have_attribute("data-position-us",said)
    expect(timeline).to_have_attribute("data-duration-us",said)
    assert timeline.locator("[aria-current=time]").evaluate_all("es=>es.map(e=>e.dataset.clip)") == current
    assert [cut["startUs"] for cut in lines.evaluate_all("es=>es.map(e=>({...e.dataset}))")] == [cut["startUs"] for cut in cuts]
    assert page.evaluate("Object.entries(window.motionNodes).every(([id,node])=>node===document.getElementById(id))")
    page.locator("#video-stop").click()
    expect(page.locator("#video-status")).to_have_text("停止しました。")
    expect(timeline).to_have_attribute("data-position-us", "0")
    page.locator("#video-speech").fill("")
    expect(timeline).to_have_count(0)
    expect(page.locator("#video-caption")).to_be_hidden()


CONSOLES = "#projects a.ui-console"


# ═══ 🎮 the front page: profile, then two shelves of consoles ═══════════════════════════════════════════════════

def test_every_active_repository_is_a_console_in_every_display_mode(page):
    """🚀 Each public, non-archived repository is one console, named as on GitHub or by its short name (📦 ``project_labels``),
    that opens its Pages (else GitHub)."""
    page.goto("/")
    expected = sorted(repo.get("pages") or repo["url"] for repo in ACTIVE)
    for mode in MODES:
        choose(page, MODE, mode)
        expect(page.locator(CONSOLES)).to_have_count(COUNT)
        assert sorted(page.locator(CONSOLES).evaluate_all("links => links.map(link => link.getAttribute('href'))")) == expected, mode
    from scripts import front_page
    labels = front_page.project_card_labels(front_page.manuscript(), ACTIVE)
    assert set(page.locator(CONSOLES + " .ui-console-name").all_text_contents()) == {labels.get(repo["name"], repo["name"]) for repo in ACTIVE}
    assert labels["SciSeqInfSuites"] == "SSIS" and labels["PySaiyanWeBoo"] == "PSWB" and labels["FluidFullSpeedSimulation"] == "FFSS"
    assert (labels["DRAgoWing"], labels["MAKIMONO"], labels["nvd_nist_known_vulns"]) == ("DRAW", "makimono", "NVD")
    names = [labels.get(repo["name"], repo["name"]) for repo in ACTIVE]
    assert len(set(names)) == len(ACTIVE)
    assert all(len(name) <= 8 or name in {"BlueProbe", "Portfolio"} for name in names)
    expect(page.locator(".project-status")).to_have_count(0)
    expect(page.locator("#project-search-input, #weekly")).to_have_count(2)
    expect(page.locator("#ai-highlights")).to_have_count(0)


@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])   # each width once, each theme once
def test_the_shelves_swipe_sideways_on_a_phone_and_the_page_stays_short_with_a_gif(page, theme, width):
    """🎮 On a phone each shelf is one row swiped sideways that stops on a console, the page itself never scrolls sideways, and the
    three pages (profile, 🚀, 🧰) stay a few screens tall. Frames go to test-results/front-page/front-page-console-shelves-<theme>-<UTC>.gif."""
    import pysaiyanweboo as ui
    page.set_viewport_size({"width": width, "height": 844})
    page.goto("/")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    cam = gif_recorder.GifCamera(page)
    for key in ("projects", "tools"):
        row = page.locator(f"#{key}-shelf .ui-shelf-row")
        row.scroll_into_view_if_needed()
        cam.hold(600)
        assert row.evaluate("r => r.scrollWidth > r.clientWidth + 8"), key            # more consoles than fit: a row to swipe
        box = row.bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.wheel(300, 0)
        page.wait_for_function("""r => r.scrollLeft > 0 && [...r.children].some(li =>
            Math.abs(li.getBoundingClientRect().left - r.getBoundingClientRect().left) < 2)""", arg=row.element_handle())
        cam.hold(800)
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0, key
    assert page.evaluate("document.documentElement.scrollHeight") < 844 * 6                    # 📏 not one long page
    gif = gif_recorder.encode_gif(cam.shots, width=390)
    assert gif[:6] == b"GIF89a"
    name = f"front-page-console-shelves-{theme}-{width}"
    target = gif_recorder.gif_targets(ROOT / "test-results" / "front-page", [name], run_details=["timestamp"])
    target[name].write_bytes(gif)


@pytest.mark.parametrize("width", (320, 1280))
def test_console_filters_preserve_aliases_canonical_names_and_optional_information(page, width):
    page.set_viewport_size({"width": width, "height": 844})
    page.goto("/")
    page.locator("#project-filters > summary").click()
    search = page.locator("#project-search-input")
    for query, canonical in (("DRAW", "DRAgoWing"), ("DRAgoWing", "DRAgoWing"),
                             ("makimono", "MAKIMONO"), ("nvd_nist_known_vulns", "nvd_nist_known_vulns")):
        search.fill(query)
        target = page.locator(f'#projects-shelf li[data-project="{canonical}"]')
        expect(target).to_be_visible()
        expected = next(repo.get("pages") or repo["url"] for repo in ACTIVE if repo["name"] == canonical)
        expect(target.locator("a")).to_have_attribute("href", expected)
        # Description and topic matches may legitimately include other repositories.
    search.fill("no-such-repository-987654321")
    expect(page.locator("#projects-shelf li:visible")).to_have_count(0)
    search.fill("")
    expect(page.locator("#projects-shelf li:visible")).to_have_count(COUNT)
    topic = page.locator("#project-topic-filter")
    value = topic.locator("option").nth(1).get_attribute("value")
    topic.select_option(value)
    assert 0 < page.locator("#projects-shelf li:visible").count() <= COUNT
    topic.select_option("")
    expect(page.locator("#projects-shelf li:visible")).to_have_count(COUNT)
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")
    expect(page.locator("#repository-details, #guide-demos, #weekly")).to_have_count(3)


# ═══ 🎨 shared UI and colour themes ════════════════════════════════════════════════════════════════════════════

def test_tools_chrome_overlay_through_resize_and_navigation(site, browser):
    """Keep measured layout and test expectations separate, including when evidence capture fails."""
    from pswlib import gif as psw_gif
    selectors = ['.ui-chrome [data-menu="spots"] > summary', '.ui-door-foot [data-door-select]']
    duration = 250                                            # ⏱ ms each sample watches the page
    folder = ROOT / "test-results" / "overlay"
    import pysaiyanweboo as ui
    from btklib.evidence_gif import clear_frame, layout_evidence

    folder.mkdir(parents=True, exist_ok=True)
    checks = []
    for width, height in ((608, 736), (600, 736), (360, 640), (848, 392)):
        cases = [("home", False), ("maps", False), ("motion", False)]
        if width == 848:
            cases.append(("motion", True))
        checks.extend({"viewport": [width, height], "route": route, "injected_ms": 100 if inject else 0,
                       "expected_failure": "occluded:" + selectors[0] if inject else None,
                       "status": "not_run", "assertion_ok": False, "layout": None, "capture": "not_run"}
                      for route, inject in cases)
    gif = folder / "tools-chrome-resize.gif"
    receipt = folder / "tools-chrome-resize.json"
    report = {"schema": "portfolio-chrome-layout/1", "ok": False, "checks": checks, "evidence_errors": [],
              "gif": {"file": gif.name, "status": "not_written"}}
    gif.unlink(missing_ok=True)                               # a failed encode must not leave an older successful GIF
    receipt.write_text(json.dumps(report, indent=2), encoding="utf-8")
    context = encoder = None
    recorder_ready = False
    failure = None
    describe = lambda exc: f"{type(exc).__name__}: {exc}".splitlines()[0][:300]
    try:
        context = browser.new_context(base_url=site[1])
        page = context.new_page()
        encoder = context.new_page()
        encoder.set_content(psw_gif.gif_recorder_document())
        encoder.evaluate("window.rec = new UiGif.Recorder({width: 848, height: 736, caption: 24}); void 0")
        recorder_ready = True
        page.bring_to_front()                                 # 🎞 a page behind the encoder gets throttled frames
        door = page.locator(selectors[1])
        for row in checks:
            width, height = row["viewport"]
            route, inject = row["route"], bool(row["injected_ms"])
            row["status"] = "running"
            case_error = None
            note = "navigation"
            try:
                if route == "home":
                    reference = None
                    page.set_viewport_size({"width": width, "height": height})
                    page.goto("/tools/#home")
                elif not inject:
                    door.select_option(value=f"../tools/#{route}")
                expect(page.locator(f"section[data-ui-view][id='{route}']")).to_be_visible()
                page.wait_for_selector("#door[data-door_ready]")
                page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
                clear_frame(page)
                if inject:
                    page.evaluate("""selector => {
                      const native = window.requestAnimationFrame;
                      const pulse = window.__portfolioLayoutPulse = {requested: null, started: null, finished: null};
                      let frames = 0, timer, mask;
                      const restore = () => {
                        if (window.requestAnimationFrame === wrapped) window.requestAnimationFrame = native;
                      };
                      const wrapped = callback => {
                        pulse.requested ??= performance.now();
                        return native.call(window, now => {
                          if (++frames === 3) {
                            restore();
                            const target = document.querySelector(selector), r = target.getBoundingClientRect();
                            mask = document.createElement('div');
                            mask.id = 'test-partial-cover';
                            Object.assign(mask.style, {position:'fixed', left:r.x+'px', top:r.y+'px',
                              width:r.width*.30+'px', height:r.height+'px', zIndex:'2147483647'});
                            document.body.append(mask);
                            pulse.started = performance.now();
                            pulse.centre_reachable = target.contains(document.elementFromPoint(r.x+r.width/2, r.y+r.height/2));
                            timer = setTimeout(() => { mask.remove(); pulse.finished = performance.now(); }, 100);
                          }
                          callback(now);
                        });
                      };
                      window.requestAnimationFrame = wrapped;
                      window.__portfolioLayoutPulseCleanup = () => { restore(); clearTimeout(timer); mask?.remove(); };
                    }""", selectors[0])
                result, note = layout_evidence(page, selectors, duration_ms=max(350, duration) if inject else duration,
                                               reference=reference)
                row["layout"] = result
                if inject:
                    pulse = row["pulse"] = page.evaluate("() => window.__portfolioLayoutPulse")
                    assert not result["ok"] and result["failed"] == [row["expected_failure"]], "expected 100ms partial occlusion was not the sole failure"
                    event, = result["events"]
                    assert 1 < event["frame"] <= event["last_frame"] < result["frames"], "cover must start and recover during observation"
                    blocked = event["occlusions"][0]["blocked"]
                    assert len(blocked) == 2 and all(p["blocker"] == "#test-partial-cover" for p in blocked)
                    assert pulse["centre_reachable"] and pulse["finished"] is not None, "the partial cover must recover"
                    assert 90 <= pulse["finished"] - pulse["started"], "cover duration was shorter than 100ms"
                    assert 0 < pulse["started"] - pulse["requested"] < pulse["finished"] - pulse["requested"] <= result["elapsed_ms"]
                    note = "expected negative · " + note
                else:
                    assert result["ok"], (width, height, route, result["events"])
                    if reference is None:
                        reference = result["boxes"]
                row.update(status="pass", assertion_ok=True)
            except Exception as exc:
                case_error = exc
                row.update(status="fail", error=describe(exc))
                note = "check failed · " + describe(exc)
                raise
            finally:
                try:
                    if inject:
                        page.evaluate("() => window.__portfolioLayoutPulseCleanup?.()")
                    encoder.evaluate("item => rec.add([item])", {
                        "png": base64.b64encode(page.screenshot()).decode("ascii"),
                        "caption": f"{width}×{height} · {route} · {note}",
                        "ok": row["assertion_ok"] and row["layout"]["ok"], "delay": 400,
                    })
                    row["capture"] = "saved"
                except Exception as exc:
                    row.update(status="fail", capture="failed", capture_error=describe(exc))
                    report["evidence_errors"].append({"stage": "capture", "viewport": row["viewport"], "route": route,
                                                       "error": describe(exc)})
                    if case_error is None:
                        raise
    except Exception as exc:
        failure = exc
    finally:
        if recorder_ready:
            try:
                encoded = encoder.evaluate("() => rec.encodeBase64()")
                gif.write_bytes(base64.b64decode(encoded["gif"]))
                report["gif"]["status"] = "saved"
            except Exception as exc:
                report["gif"].update(status="failed", error=describe(exc))
                report["evidence_errors"].append({"stage": "encode", "error": describe(exc)})
                if failure is None:
                    failure = exc
        if context is not None:
            try:
                context.close()
            except Exception as exc:
                report["evidence_errors"].append({"stage": "close", "error": describe(exc)})
                if failure is None:
                    failure = exc
        report["ok"] = failure is None and all(row["assertion_ok"] for row in checks)
        report["error"] = describe(failure) if failure is not None else None
        try:
            receipt.write_text(json.dumps(report, indent=2), encoding="utf-8")
        except Exception as exc:
            if failure is None:
                failure = exc
            else:
                failure.add_note("Saving layout JSON also failed: " + describe(exc))
    if failure is not None:
        raise failure


@pytest.mark.parametrize("problem", [None, "missed_negative", "navigation", "capture", "encode"])
def test_tools_chrome_evidence_preserves_failures(tmp_path, monkeypatch, problem):
    """Faults in the test or recorder must not turn incomplete/missed-negative evidence green."""
    import sys
    from types import SimpleNamespace

    frames = []
    observations = []
    navigation_error = RuntimeError("navigation stopped before inspection")
    closed = []

    class Page:
        def locator(self, selector):
            return SimpleNamespace(select_option=lambda **_: None)

        def goto(self, url):
            if problem == "navigation":
                raise navigation_error

        def set_viewport_size(self, size): pass
        def wait_for_selector(self, selector): pass
        def bring_to_front(self): pass

        def evaluate(self, expression, arg=None):
            if expression == "() => window.__portfolioLayoutPulse":
                return {"requested": 0, "started": 32, "finished": 132, "centre_reachable": True}

        def screenshot(self):
            if problem == "navigation":
                raise OSError("screenshot also failed")
            return b"png"

    class Encoder:
        def set_content(self, html): pass

        def evaluate(self, expression, arg=None):
            if "rec.add" in expression:
                if problem == "capture":
                    raise OSError("recorder rejected frame")
                frames.append(arg)
            elif "encodeBase64" in expression:
                if problem in ("navigation", "encode"):
                    raise OSError("GIF encoding also failed")
                return {"gif": base64.b64encode(b"GIF89a").decode("ascii")}

    def inspect(page, selectors, **options):
        result = {"ok": True, "failed": [], "events": [], "boxes": [], "frames": 24, "elapsed_ms": 350}
        observations.append(result)
        if len(observations) == 13 and problem != "missed_negative":
            result.update(ok=False, failed=["occluded:" + selectors[0]], events=[{
                "frame": 3, "last_frame": 9,
                "occlusions": [{"blocked": [{"blocker": "#test-partial-cover"}] * 2}],
            }])
        return result, "layout: pass" if result["ok"] else "layout history: occluded"

    pages = iter((Page(), Encoder()))
    context = SimpleNamespace(new_page=lambda: next(pages), close=lambda: closed.append(True))
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    monkeypatch.setattr(sys.modules[__name__], "expect", lambda _: SimpleNamespace(to_be_visible=lambda: None))
    monkeypatch.setitem(sys.modules, "pysaiyanweboo", SimpleNamespace(gif_recorder_document=lambda: "recorder"))
    monkeypatch.setitem(sys.modules, "btklib.evidence_gif", SimpleNamespace(layout_evidence=inspect, clear_frame=lambda _: None))
    folder = tmp_path / "test-results" / "overlay"
    folder.mkdir(parents=True)
    (folder / "tools-chrome-resize.gif").write_bytes(b"old successful evidence")
    fake_browser = SimpleNamespace(new_context=lambda **_: context)
    if problem is None:
        test_tools_chrome_overlay_through_resize_and_navigation((None, "http://example.invalid"), fake_browser)
    else:
        error_type = AssertionError if problem == "missed_negative" else RuntimeError if problem == "navigation" else OSError
        with pytest.raises(error_type) as raised:
            test_tools_chrome_overlay_through_resize_and_navigation((None, "http://example.invalid"), fake_browser)
        if problem == "navigation":
            assert raised.value is navigation_error          # screenshot/encode failures do not replace the original exception
    report = json.loads((folder / "tools-chrome-resize.json").read_text(encoding="utf-8"))
    assert report["ok"] is (problem is None) and len(report["checks"]) == 13 and closed == [True]
    if problem in (None, "missed_negative"):
        last = report["checks"][-1]
        assert last["layout"]["ok"] is (problem == "missed_negative")
        assert last["assertion_ok"] is (problem is None)
        assert frames[-1]["ok"] is False
        assert ("check failed" if problem else "expected negative") in frames[-1]["caption"]
    if problem in ("navigation", "capture"):
        first, *unrun = report["checks"]
        assert first["status"] == "fail" and first["capture"] == "failed"
        assert all(row["status"] == "not_run" and row["layout"] is None for row in unrun)
        if problem == "navigation":
            assert first["layout"] is None
        else:
            assert first["layout"]["ok"]
    if problem in ("navigation", "encode"):
        assert report["gif"]["status"] == "failed" and not (folder / "tools-chrome-resize.gif").exists()
        assert any(error["stage"] == "encode" for error in report["evidence_errors"])


def _music_keyboard_checkpoint(surface):
    """The composer's own declared octave, not display labels, identifies the controls."""
    from scripts.publish_composition import OCTAVE
    from btklib.platform_adapter import layout_checkpoint, evaluate_layout_checkpoint

    # ⏳ The composer lays itself out when its module runs and again when the voices' receipt has come (each track's voice menu appears).
    expect(surface.locator("#song-audio")).to_be_visible()
    surface.wait_for_function("performance.getEntriesByType('resource').some(e => e.name.endsWith('/tone-studio.build.json') && e.responseEnd)")
    surface.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    surface.locator("#song-keys-fold").evaluate("fold => { fold.open = true; }")   # 🗂️ the keypad is folded until ✍️ 入力 or its summary opens it
    piano = surface.locator("#song-keys > .listen-piano")
    expect(piano).to_have_count(1)
    expect(piano).to_be_visible()
    assert piano.locator(":scope > *").evaluate_all("keys => keys.map(key => key.dataset.note)") == OCTAVE
    piano.evaluate("el => el.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'})")
    selectors = [f'#song-keys > .listen-piano > button[data-note="{note}"]' for note in OCTAVE]
    allowed = [(a, b) for i, (a, b) in enumerate(zip(selectors, selectors[1:]))
               if ("♭" in OCTAVE[i]) != ("♭" in OCTAVE[i + 1])]
    # White keys span both CSS grid rows; the lower row is not covered by black keys.
    regions = {selector: [0, .65, 1, .35] for note, selector in zip(OCTAVE, selectors) if "♭" not in note}
    receipt = layout_checkpoint(surface, selectors, hit_regions=regions)
    verdict = evaluate_layout_checkpoint(receipt, allow_overlap=allowed)
    # Report unwaived reasons first: pytest truncates a receipt with ten expected overlaps.
    # Preserve the actual occlusion/geometry witnesses instead of diagnosing by a truncated repr.
    if not verdict["ok"]:
        unexpected = [event for event in receipt["events"] if event["reason"] in verdict["failed"]]
        pytest.fail(json.dumps({"viewport": surface.evaluate("({width: innerWidth, height: innerHeight, scrollY, theme: document.body.dataset.uiTheme})"),
                                "complete": verdict["complete"], "failed": verdict["failed"], "events": unexpected},
                               ensure_ascii=False, indent=2), pytrace=False)
    assert len(verdict["accepted"]) == len(allowed) == 10, verdict
    return piano, receipt


def _without_checked_keyboard_group(groups, receipt, scroll_y):
    # PSWB observes page-space sibling boxes, BTK observes viewport-space selector boxes.
    # Replace only the single fully identified sibling group, never findings by label.
    expected = sorted((b["x"], b["y"] + scroll_y, b["width"], b["height"], False)
                      for b in receipt["final_boxes"])
    matched = [i for i, group in enumerate(groups)
               if sorted(tuple(box) for _, box in group) == expected]
    assert len(matched) == 1, "keyboard group must match exactly one observed sibling group"
    return [group for i, group in enumerate(groups) if i != matched[0]]


@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])   # each width once, each theme once
def test_music_keyboard_required_regions_and_pointer_targets(site, browser, width, theme):
    from scripts.publish_composition import OCTAVE

    with browser.new_context(viewport={"width": width, "height": 848}, base_url=site[1]) as context:
        page = context.new_page()
        page.goto("/tools/#listen-compose")
        page.wait_for_selector("#door[data-door_ready]")
        menu = page.locator('.ui-chrome [data-menu="settings"]')
        if not menu.evaluate("d => d.open"):
            menu.locator("> summary").click()
        page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
        menu.locator("> summary").click()
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        piano, receipt = _music_keyboard_checkpoint(page)
        # Reuse the real keyboard receipt; permissive overlap must not waive
        # missing native evidence even when the duration marker is removed.
        from itertools import combinations
        from btklib.platform_adapter import evaluate_layout_checkpoint

        original = json.dumps(receipt, sort_keys=True)
        fields = ("occlusions", "shifts", "unmatched")
        assert "duration_ms" in receipt
        assert all(field in receipt for field in fields)
        for count in range(1, len(fields) + 1):
            for removed in combinations(fields, count):
                altered = {key: value for key, value in receipt.items()
                           if key not in (*removed, "duration_ms")}
                altered["events"] = [
                    {key: value for key, value in event.items() if key not in removed}
                    for event in receipt["events"]
                ]
                with pytest.raises(ValueError, match=f"inconsistent layout checkpoint {removed[0]} evidence"):
                    evaluate_layout_checkpoint(altered, allow_overlap=True)
        # A permissive overlap policy cannot waive an incomplete sampling window.
        for field in ("duration_ms", "elapsed_ms", "sampled_ms",
                      "first_frame_ms", "max_frame_gap_ms"):
            assert field in receipt
            altered = {key: value for key, value in receipt.items() if key != field}
            with pytest.raises(ValueError, match="inconsistent layout checkpoint sampling window"):
                evaluate_layout_checkpoint(altered, allow_overlap=True)
        with pytest.raises(ValueError, match="inconsistent layout checkpoint sampling window"):
            evaluate_layout_checkpoint({**receipt, "sampled_ms": 0}, allow_overlap=True)
        assert json.dumps(receipt, sort_keys=True) == original
        # Real pointer actions must go to the intended key, exactly once.
        piano.evaluate("""el => { window.keyboardHits = []; el.addEventListener('click', e =>
            window.keyboardHits.push(e.target.closest('button')?.dataset.note), true); }""")
        for note, box in zip(OCTAVE, receipt["final_boxes"]):
            selector = box["selector"]
            region = receipt.get("hit_regions", {}).get(selector, [0, 0, 1, 1])
            x, y, w, h = region
            page.locator(selector).click(position={"x": int(box["width"] * (x + w / 2)),
                                                  "y": int(box["height"] * (y + h / 2))})
        assert page.evaluate("window.keyboardHits") == OCTAVE


def test_every_tools_card_names_its_panel_and_nothing_lies_on_anything(site, browser):
    """🧰 Each card opened at 360 and 1280 px: 🏷 its panel's title and heading are the card's one name (PySaiyanWeBoo name_overlay)
    and 💥 no forbidden overlaps (PSWB overlay_frame → BTK overlay_collisions; the keyboard uses BTK's declared hit regions and pairs).
    Frames, marked, go to test-results/overlay/tools-panels-<UTC>.gif."""
    from pswlib import gif as psw_gif
    from pswlib import guide as psw_guide
    import pysaiyanweboo as ui
    from btklib.element_overlay import overlay_collisions
    from html import escape
    front = load_module("front_page", "scripts/front_page.py")
    said, frames = [], []
    for width, height in ((360, 640), (1280, 800)):
        context = browser.new_context(base_url=site[1], viewport={"width": width, "height": height})
        page = context.new_page()
        for card in front.portal_tools():                                    # 🧰 every tool, also one a card holds
            page.goto(f"/tools/#{card['id']}")
            panel = page.locator(f"section[data-ui-view][id='{card['id']}']")
            expect(panel).to_be_visible()
            page.wait_for_selector("#door[data-door_ready]")
            framed = panel.locator("iframe")
            frame = framed.first.element_handle().content_frame() if framed.count() else None
            if frame:
                frame.wait_for_load_state()
            title = page.title()
            # PDF's iframe is the document being edited, not a framed workshop.
            pdf_preview = card["id"] == "pdf-studio" and not panel.locator("iframe.ui-view-frame").count()
            inner = frame.content() if frame and not pdf_preview else panel.inner_html()
            said += [f"{width}px {card['title']} {line}" for line in psw_guide.name_overlay(card["title"], f"<title>{escape(title)}</title>{inner}")]
            surface = frame or page
            if card["id"] != "chat":
                expect(page.locator("#tools-chat-sheet")).to_be_hidden()
            if card["id"] == "listen-compose":
                previous_scroll = surface.evaluate("scrollY")
                _, receipt = _music_keyboard_checkpoint(surface)
                groups = _without_checked_keyboard_group(psw_guide.overlay_frame(surface)["groups"], receipt, surface.evaluate("scrollY"))
                surface.evaluate("top => scrollTo({top, behavior: 'instant'})", previous_scroll)
            else:
                groups = psw_guide.overlay_frame(surface)["groups"]
            bumped, marks = overlay_collisions(groups)
            # Keep the existing preview collision check, and additionally
            # observe the actual PDF workshop surface when its preview is embedded.
            if pdf_preview and frame:
                outside, _ = overlay_collisions(psw_guide.overlay_frame(page)["groups"])
                bumped += [f"PDF workshop: {line}" for line in outside]
            said += [f"{width}px {card['title']} {line}" for line in bumped]
            frames.append((page.screenshot(), f"{width}px {card['title']} · {'✅' if not bumped else '💥 ' + str(len(bumped))}", not bumped))
            if card["id"] == "chat":
                # The shared chat intentionally remains open on hash navigation.
                # Finish this card's interaction before observing unrelated controls.
                sheet = page.locator("#tools-chat-sheet")
                expect(sheet).to_be_visible()
                sheet.locator(".ui-sheet-close").click()
                expect(sheet).to_be_hidden()
        context.close()
    encoder = browser.new_page()
    encoder.set_content(psw_gif.gif_recorder_document())
    encoder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 640, "height": 800, "caption": 32})
    encoder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption, "ok": ok, "delay": 800}
                                                 for png, caption, ok in frames])
    gif = base64.b64decode(encoder.evaluate("() => rec.encodeBase64({})")["gif"])
    encoder.close()
    target = gif_recorder.gif_targets(ROOT / "test-results" / "overlay", ["tools-panels"], run_details=["timestamp"])
    target["tools-panels"].write_bytes(gif)
    assert said == [], "\n".join(said)

# 📶 Each level of every 🧰 page's manuscript (tools/rich_markdown.py GRADATION), switched without a reload between widths,
# languages and colours so that each width meets two languages and each language and width both colours (ar: right to left).
GRADED_VIEWS = ((320, "ja", "github-like"), (768, "ar", "terminal"), (1280, "en", "github-like"))   # each width and language once, both themes


@pytest.mark.parametrize("level", ("bare", "prose", "manual", "as-written", "everything"))
def test_every_tool_page_holds_at_each_level_of_its_manuscript_in_each_language_and_width(browser, tmp_path_factory, level):
    """📶 The site staged with every 🧰 page's manuscript cut to ``level`` (project_pages.py --stage DIR --gradation LEVEL): each
    page opened once, then each of GRADED_VIEWS chosen in place (⚙️ language and colours, the window's width, no reload). Each
    view passes the same checks as the shelf: 💥 no forbidden overlaps (PSWB overlay_frame → BTK overlay_collisions), 🏷 one name
    (in Japanese, the cards' language), no sideways scroll, the language and colours taken, ❓ and 💡 on the side exactly from the
    levels that hold them. Every view passed is a candidate: test-results/gradation/<level>.json lists each view and its verdict,
    and the frames, marked, are test-results/gradation/manuscript-<level>-<UTC>.gif."""
    from pswlib import gif as psw_gif
    from pswlib import guide as psw_guide
    import pysaiyanweboo as ui
    from btklib.element_overlay import overlay_collisions
    from html import escape
    from tools import rich_markdown as rich
    pages = load_module("project_pages", "scripts/project_pages.py")
    front = pages._front_module()
    rank = rich.GRADATION.index(level)
    from time import monotonic
    started = monotonic()
    def progress(phase):
        if level == "everything":
            print(f"gradation {level}: {phase} ({monotonic() - started:.1f}s)", flush=True)
    directory = tmp_path_factory.mktemp(f"gradation-{level}")
    progress("staging")
    pages.stage_gradation(directory, level)
    progress("stage ready")
    # Expanded grade views are derived test projections, never authored site archives.
    assert not (directory / "docs/site.toon").exists()
    document = (directory / "tools/views/better-than-word.html").read_text(encoding="utf-8")
    assert 'data-chrome-action="site-toon"' not in document
    receipt = directory / "media/tools/receipt.json"
    made = json.loads(receipt.read_text(encoding="utf-8"))["made"] if receipt.is_file() else []
    cards = {card["id"]: card for card in front.portal_tools()}
    tools = [row["id"] for row in front.manuscript(ROOT)["tools"] if row["from"]]
    said, frames, verdicts = [], [], []
    with serve_static(directory) as origin:
        context = browser.new_context(base_url=origin, viewport={"width": 1280, "height": 800})
        errors = []
        def capture_page():
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            return page
        # The everything manuscript deliberately repeats the full handbook in
        # every view. Bound that layout capture to one tool document at a time:
        # keep the shared browser context/settings, but not all previous huge
        # hidden views. The four other levels and navigation tests still switch
        # tools within one page, and all three width/language/theme selections
        # for each tool happen within its same page.
        page = None if level == "everything" else capture_page()
        for tool in tools:
            if page is None:
                page = capture_page()
            progress(f"tool {tool}")
            card = cards[tool]
            standby = "build" in card and tool not in made          # 🧰 a tool this build did not make shows ⏸, no manuscript
            page.set_viewport_size({"width": 1280, "height": 800})
            page.goto(f"/tools/#{tool}")
            page.wait_for_function("tool => uiViews.current === tool && document.querySelector('.ui-chrome[data-js]')", arg=tool)
            page.wait_for_selector("#door[data-door_ready]")
            for width, lang, theme in GRADED_VIEWS:
                page.set_viewport_size({"width": width, "height": 800})
                if tool == "chat" and page.locator("#tools-chat-sheet").is_visible():
                    page.locator("#tools-chat-sheet .ui-sheet-close").click()    # 💬 the shared chat stays open on #chat and covers ⚙️: seen in the first view, shut for the rest
                choose(page, "[data-lang]", lang)
                choose(page, COLOURS, theme)
                page.locator('.ui-chrome [data-menu="settings"] > summary').click()
                expect(page.locator('.ui-chrome [data-menu="settings"]')).not_to_have_attribute("open", "")
                expect(page.locator(".ui-chrome [data-lang]")).to_have_value(lang)    # 🌐 ⚙️ moves the chrome; <html lang> stays the manuscript's own
                expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
                view = f"{level} {card['title']} {width}px {lang} {theme}"
                found = []
                for kind, holds in (("help", rank >= 2), ("hint", rank >= 3)):
                    shown = page.locator(f'.ui-chrome [data-menu="{kind}"] > summary').is_visible()
                    if shown != (holds and not standby):
                        found.append(f"{'❓' if kind == 'help' else '💡'} {'shown' if shown else 'missing'}")
                if not page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"):
                    found.append(f"↔️ scrolls sideways: {page.evaluate('document.documentElement.scrollWidth')}px")
                if lang == "ja":
                    panel = page.locator(f"section[data-ui-view][id='{tool}']")
                    framed = panel.locator("iframe")                          # 🏷 as the cards' own check reads it: a framed tool's page, else the panel
                    frame = framed.first.element_handle().content_frame() if framed.count() else None
                    pdf_preview = tool == "pdf-studio" and not panel.locator("iframe.ui-view-frame").count()
                    inner = frame.content() if frame and not pdf_preview else panel.inner_html()
                    found += psw_guide.name_overlay(card["title"], f"<title>{escape(page.title())}</title>{inner}")
                if tool == "listen-compose":
                    previous_scroll = page.evaluate("scrollY")
                    _, keys = _music_keyboard_checkpoint(page)
                    groups = _without_checked_keyboard_group(psw_guide.overlay_frame(page)["groups"], keys, page.evaluate("scrollY"))
                    page.evaluate("top => scrollTo({top, behavior: 'instant'})", previous_scroll)
                else:
                    groups = psw_guide.overlay_frame(page)["groups"]
                found += overlay_collisions(groups)[0]
                said += [f"{view} {line}" for line in found]
                verdicts.append({"level": level, "tool": tool, "width": width, "lang": lang, "theme": theme,
                                 "standby": standby, "passed": not found, "found": found})
                frames.append((page.screenshot(), f"{view} · {'✅' if not found else '💥 ' + str(len(found))}", not found))
            if level == "everything":
                progress(f"capture {tool}: {page.evaluate('document.getElementsByTagName("*").length')} DOM elements")
                page.close()
                page = None
        context.close()
    assert len(verdicts) == len(tools) * len(GRADED_VIEWS) == len(frames)
    progress(f"views ready: {len(verdicts)}")
    said += [f"{level} page error: {error}" for error in errors]
    evidence = ROOT / "test-results" / "gradation"
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / f"{level}.json").write_text(json.dumps(verdicts, ensure_ascii=False, indent=1), encoding="utf-8")
    progress(f"encoding {len(frames)} frames")
    encoder = browser.new_page()
    encoder.set_content(psw_gif.gif_recorder_document())
    encoder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 480, "height": 600, "caption": 32})
    encoder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption, "ok": ok, "delay": 600}
                                                 for png, caption, ok in frames])
    gif = base64.b64decode(encoder.evaluate("() => rec.encodeBase64({})")["gif"])
    encoder.close()
    progress("GIF encoded")
    target = gif_recorder.gif_targets(evidence, [f"manuscript-{level}"], run_details=["timestamp"])
    target[f"manuscript-{level}"].write_bytes(gif)
    assert said == [], "\n".join(said)


def test_cards_and_controls_use_the_pinned_shared_ui(page):
    page.goto("/")
    expect(page.locator(CONSOLES).first).to_be_visible()
    sheets = page.locator('link[rel="stylesheet"]')                    # 🎨 shared core sheet + shared chrome/door/skip sheet (#853)
    expect(sheets).to_have_count(2)
    expect(sheets.nth(0)).to_have_attribute("href", "./tools/vendor/pswb/css/core.css")
    expect(sheets.nth(1)).to_have_attribute("href", "./assets/site-chrome.css")
    assert sheets.evaluate_all("links => links.every(link => !!link.sheet)") is True
    expect(page.locator("body")).to_have_attribute("data-ui-theme", "modern")
    page.evaluate("document.body.style.setProperty('--ui-accent', 'rgb(1, 2, 3)')")
    page.locator(CONSOLES).first.focus()                               # 🎮 a console's ring is the shared accent
    expect(page.locator(CONSOLES).first).to_have_css("border-top-color", "rgb(1, 2, 3)")
    for mode in ("github-like", "xml-like", "json", "markdown", "modern"):
        choose(page, MODE, mode)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", mode if mode in ("modern", "github-like") else "plain")
    page.set_viewport_size({"width": 390, "height": 844})
    for selector in (CONSOLES, "#tools a.ui-console"):
        box = page.locator(selector).first.bounding_box()
        assert box["height"] >= 44 and box["width"] >= 44, selector


@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])   # each width once, each theme once
def test_music_timeline_uses_one_observed_time_for_all_tracks(page, width, theme):
    """Use the actual staged player and timeline with deterministic audio observations."""
    page.set_viewport_size({"width": width, "height": 848})
    page.route("**/tools/vendor/tone-studio.min.js", lambda route: route.fulfill(
        content_type="text/javascript", body="""
        export const start = async () => {};
        export const now = () => 0;
        export const getContext = () => ({rawContext: {get currentTime() {return window.testAudioTime;}}});
        export class Synth {
            toDestination() {return this;}
            triggerAttackRelease() {}
            dispose() {}
        }
        """))
    page.goto("/tools/#listen-compose")
    expect(page.locator("#song-audio")).to_be_visible()
    menu = page.locator('.ui-chrome [data-menu="settings"]')
    if not menu.evaluate("d => d.open"):
        menu.locator("> summary").click()
    page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
    menu.locator("> summary").click()
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
    page.evaluate("""() => {
        window.testAudioTime = 0;
        document.dispatchEvent(new CustomEvent("studio-audio-play", {detail: {
            report: () => {}, tracks: [
                {id: "melody", name: "旋律", appearance: {font: "serif", size: 28}, notes: [
                    {note: "C4", start_us: 0, duration_us: 500000},
                    {note: null, start_us: 500000, duration_us: 250000},
                    {note: "D4", start_us: 750000, duration_us: 250000}]},
                {id: "bass", name: "低音", appearance: {font: "serif", size: 28}, notes: [{note: "C3", start_us: 0, duration_us: 1000000}]}
            ]
        }}));
    }""")
    timeline = page.locator("#song-timeline figure")
    expect(timeline).to_be_visible()
    active = timeline.locator('[aria-current="time"]')
    expect(active).to_have_text(["C4", "C3"])
    # 🔤 an unset bold leaves the current clip free to take the stylesheet's 700
    assert active.evaluate_all("els => els.map(e => [getComputedStyle(e).fontWeight, getComputedStyle(e).fontSize])") == [["700", "28px"], ["700", "28px"]]
    idle = timeline.locator('.ui-media-track[data-track="melody"] .ui-media-clip:not([aria-current="time"])')
    assert idle.evaluate_all("els => els.map(e => getComputedStyle(e).fontWeight)") == ["400"]
    for elapsed, expected in [(600000, ["C3"]), (800000, ["D4", "C3"])]:
        page.evaluate("us => { window.testAudioTime = 0.05 + us / 1e6; }", elapsed)
        expect(timeline).to_have_attribute("data-position-us", str(elapsed))
        expect(active).to_have_text(expected)
    page.locator("#song-stop").click()
    expect(timeline).to_have_attribute("data-position-us", "0")
    expect(active).to_have_count(0)



@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])
def test_music_silent_arrangement_preview_uses_score_time_without_playing(page, width, theme):
    """The real Pyodide planner, TOON draft and shared timeline; no audio playback."""
    page.set_viewport_size({"width": width, "height": 848})
    draft = {"key": "C", "bpm": 120, "order": "A B A", "lyrics": "",
             "tracks": [{"id": "preview-one", "name": "検査", "voice": "sine", "octave_shift": 0,
                         "parts": [{"name": "A", "notes": [{"degree": "I", "octave": 4, "note_value": 4}]},
                                   {"name": "B", "notes": [{"degree": None, "note_value": 8}]}]}]}
    page.add_init_script("localStorage.setItem('portfolio-song'," + json.dumps(json.dumps(draft)) + ");"
                         "window.previewPlayRequests=0; document.addEventListener('studio-audio-play',()=>window.previewPlayRequests++);")
    page.goto("/tools/#listen-compose")
    page.wait_for_function("uiViews.current === 'listen-compose'")
    menu = page.locator('.ui-chrome [data-menu="settings"]')
    if not menu.evaluate("d => d.open"):
        menu.locator("> summary").click()
    page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
    menu.locator("> summary").click()
    expect(page.locator("#song-order")).to_have_value("A B A")
    button = page.locator("#song-preview")
    expect(button).to_be_enabled(timeout=WARM_PYODIDE_TIMEOUT_MS)
    button.click()
    timeline = page.locator("#song-timeline figure")
    expect(timeline).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
    expect(timeline).to_have_attribute("data-duration-us", "1250000")
    expect(page.locator("#song-sections li")).to_have_text(["A", "B", "A"])
    expect(timeline.locator('[aria-current="time"]')).to_have_count(0)
    assert page.evaluate("window.previewPlayRequests") == 0
    assert page.locator("#song-order").input_value() == "A B A"
    assert page.locator("#song-bpm").input_value() == "120"
    page.locator("#song-order").fill("B A")
    button.click()
    expect(timeline).to_have_attribute("data-duration-us", "750000", timeout=30000)
    expect(page.locator("#song-sections li")).to_have_text(["B", "A"])
    assert page.evaluate("window.previewPlayRequests") == 0


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_music_one_key_routes_to_selected_tracks(page, width, theme):
    """Real UI and isolated pitch parameters, with oscillators prevented from sounding."""
    page.set_viewport_size({"width": width, "height": 848})
    # Exercise both loaded metadata and the real built-in-wave fallback when
    # the optional receipt is unavailable. No instrument asset is acquired.
    voices = {name: {"icon": "", "instrument": "Synth", "options": {}}
              for name in ("sine", "triangle", "square", "sawtooth", "guitar", "piano", "organ", "flute")}
    if theme == "github-like":
        page.route("**/tools/vendor/tone-studio.build.json", lambda route: route.fulfill(json={"voices": voices}))
    else:
        page.route("**/tools/vendor/tone-studio.build.json", lambda route: route.abort())
    draft = {"key": "C", "bpm": 120, "order": "", "lyrics": "",
             "tracks": [{"id": name, "name": name, "voice": voice, "octave_shift": shift, "notes": []}
                        for name, voice, shift in (("route-a", "sine", 0), ("route-b", "triangle", 1),
                                                   ("route-c", "square", -1))]}
    page.add_init_script("localStorage.setItem('portfolio-song'," + json.dumps(json.dumps(draft)) + ");" + """
      window.routePitches=[];
      const proto = (window.AudioContext || window.webkitAudioContext).prototype;
      const create = proto.createOscillator;
      proto.createOscillator = function() {
        const osc = create.call(this), set = osc.frequency.setValueAtTime.bind(osc.frequency);
        osc.frequency.setValueAtTime = (hz, time) => {window.routePitches.push([osc.type,hz]);return set(hz,time);};
        osc.start = () => {}; osc.stop = () => {};
        return osc;
      };
      """)
    page.goto("/tools/#listen-compose")
    page.wait_for_function("uiViews.current === 'listen-compose'")
    menu = page.locator('.ui-chrome [data-menu="settings"]')
    if not menu.evaluate("d => d.open"):
        menu.locator("> summary").click()
    page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
    menu.locator("> summary").click()
    a, b, c = (page.locator(f'[data-track-id="{name}"]') for name in ("route-a", "route-b", "route-c"))
    expect(a).to_be_visible(timeout=WARM_PYODIDE_TIMEOUT_MS)
    for track, voice in ((a, "sine"), (b, "triangle"), (c, "square")):
        field = track.locator("[data-track-voice]")
        expect(field).to_have_attribute("data-track-voice", voice)
        if theme == "github-like":
            expect(field).to_have_value(voice)
        else:
            expect(field).to_have_value("")
        assert field.evaluate("el => el.value || el.dataset.trackVoice") == voice
    tabs = page.locator("#song-track-tabs")
    expect(tabs.locator("[data-ui-artifact-tab]")).to_have_count(3)
    a.locator("[data-track-input]").check()
    b.locator("[data-track-input]").check()
    tabs.locator('[data-ui-artifact-tab="route-c"]').click()
    expect(c).to_have_attribute("data-current","")
    expect(tabs.locator('[data-ui-artifact-tab="route-c"]')).to_have_attribute("aria-current","page")
    expect(a.locator("[data-track-input]")).to_be_checked()
    expect(b.locator("[data-track-input]")).to_be_checked()
    c.locator("[data-track-name]").focus()
    page.locator("#song-key-stamp").check()
    key = page.locator('#song-keys [data-note="C"]')
    key.click()
    for track, count in ((a, 1), (b, 1), (c, 0)):
        expect(track.locator("[data-note-index]")).to_have_count(count)
    page.keyboard.press("Digit1")
    for track, count in ((a, 2), (b, 2), (c, 0)):
        expect(track.locator("[data-note-index]")).to_have_count(count)
    pitches = page.evaluate("window.routePitches")
    assert len(pitches) == 4, pitches
    assert [item[0] for item in pitches] == ["sine", "triangle"] * 2
    for index, midi in enumerate((60, 72, 60, 72)):
        assert pitches[index][1] == pytest.approx(440 * 2 ** ((midi-69)/12))
    a.locator("[data-track-input]").uncheck()
    b.locator("[data-track-input]").uncheck()
    tabs.locator('[data-ui-artifact-tab="route-a"]').press("End")
    expect(tabs.locator('[data-ui-artifact-tab="route-c"]')).to_have_attribute("aria-current","page")
    c.locator("[data-track-name]").focus()
    key.click()
    expect(c.locator("[data-note-index]")).to_have_count(1)
    expect(a.locator("[data-note-index]")).to_have_count(2)
    expect(b.locator("[data-note-index]")).to_have_count(2)
    assert page.evaluate("window.routePitches.at(-1)[0]") == "square"


def test_music_pad_preview_does_not_use_the_last_focused_tracks_sample(page):
    """Use the staged player and real WebAudio node creation; no microphone or acoustic claim."""
    import io
    import wave

    voices = {name: {"icon": "", "instrument": "Synth", "options": {}}
              for name in ("sine", "triangle", "square", "sawtooth", "guitar", "piano", "organ", "flute")}
    page.route("**/tools/vendor/tone-studio.build.json",
               lambda route: route.fulfill(json={"voices": voices}))
    page.add_init_script("""(() => {
        window.padAuditionNodes = [];
        const ctx = (window.AudioContext || window.webkitAudioContext).prototype;
        for (const method of ["createBufferSource", "createOscillator"]) {
            const original = ctx[method];
            ctx[method] = function (...args) {
                window.padAuditionNodes.push(method);
                return original.apply(this, args);
            };
        }
    })()""")
    page.goto("/tools/#listen-compose")
    pads = page.locator("#song-pad")
    expect(pads.locator("option")).to_have_count(1024)
    expect(pads).to_be_hidden()   # 🗂️ 🎛 仮想パッド is a fold: filled while closed, used once opened
    # Seed one real, decodable WAV in the existing storage contract.
    wav = io.BytesIO()
    with wave.open(wav, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(8000)
        out.writeframes(bytes(1600))
    page.evaluate("""async bytes => {
        const db = await new Promise((resolve, reject) => {
            const request = indexedDB.open("portfolio-song-pads", 1);
            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });
        await new Promise((resolve, reject) => {
            const tx = db.transaction("samples", "readwrite");
            tx.objectStore("samples").put({wav: new Uint8Array(bytes).buffer, baseMidi: 60}, 0);
            tx.oncomplete = resolve;
            tx.onerror = () => reject(tx.error);
        });
        db.close();
    }""", list(wav.getvalue()))
    page.reload()
    expect(pads.locator("option")).to_have_count(1024)
    expect(pads.locator("option[value='0']")).to_contain_text("録音")
    page.locator("#song-pads > summary").click()
    pads.select_option("0")
    page.locator("#song-pad-assign").click()
    first = page.locator("[data-song-track]").first
    expect(first).to_have_attribute("data-track-pad", "0")
    first.locator("[data-track-name]").focus()
    # A registered pad still plays its own stored buffer.
    page.evaluate("window.padAuditionNodes.length = 0")
    page.locator("#song-pad-preview").click()
    assert page.evaluate("window.padAuditionNodes") == ["createBufferSource"]
    # An unregistered wave pad must not inherit that track's recording.
    pads.select_option("1")
    page.evaluate("window.padAuditionNodes.length = 0")
    page.locator("#song-pad-preview").click()
    assert page.evaluate("window.padAuditionNodes") == ["createOscillator"]
    expect(first).to_have_attribute("data-track-pad", "0")


@pytest.fixture(scope="module")
def locale_providers():
    """Use the locked BTK and staged specialist sources, not local classifiers."""
    import runpy
    from btklib.lang_leak import observe_locale_items

    deps = ROOT / ".test-deps"
    paths = (deps / "blueprobe/blueprobe.py", deps / "pythdragoras/pythlib/locale_propositions.py")
    for path in paths:
        assert path.is_file(), f"locale observation provider not staged: {path}"
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.syspath_prepend(str(deps / "pythdragoras"))
        blueprobe, pyth = (runpy.run_path(str(path)) for path in paths)
        yield blueprobe, observe_locale_items, pyth["evaluate_locale_propositions"]


@pytest.fixture(scope="module")
def locale_front(locale_providers):
    """Render the real front page including GIF branches normally absent in local staging."""
    from scripts import project_pages as pages

    front = pages._front_module()
    samples = frozenset({*(f"tools/{card['id']}" for card in front.PORTAL), "browsertestkit"})
    pin = next(row for row in map(json.loads, (ROOT / "docs/guide-demos.jsonl").read_text(encoding="utf-8").splitlines())
               if row["repository"] == "BrowserTestKit")
    label = pin["stored"][0]["label"]
    demos = [{"repository": pin["repository"], "revision": pin["revision"], "label": label,
              "file": "media/guide-demos/browsertestkit/01.gif"}]
    snapshot = pages._front_snapshot(ROOT, samples, demos)
    markup = pages.render_front(ROOT, samples, snapshot=snapshot)["index.html"].decode("utf-8")

    # Repository names and topics are GitHub's, not translated UI labels.
    # Exempt only exact source strings; the language picker has explicit lang.
    written = front.manuscript(ROOT)
    catalog = front.project_catalog(json.loads((ROOT / "api/repos.json").read_text(encoding="utf-8")), written["projects"])
    allowed = tuple(sorted({r"^" + re.escape(value.strip()) + r"$"
                            for value in [label, *(console.get(key, "") for console in front.project_consoles(
                                                       catalog, labels=front.project_card_labels(written, catalog))
                                                   for key in ("title", "text")),
                                          *(f"{door['emoji']} {door['label']}" for door in snapshot[1]      # 🚪 a merged PR's row: its title as GitHub has it
                                            if re.match(r"#\d+ ", door["label"]))]
                            if value and value.strip()}))
    return markup, front, pages.tools_words(), allowed


def _locale_static_contract(blueprobe, front, words, markup):
    """Check declared English values before observing the translated live page."""
    from collections import Counter

    tree = blueprobe["HtmlTree"](markup)
    expected, findings = Counter(), []

    def require(condition, detail):
        if not condition:
            findings.append({"kind": "contract", "detail": detail})

    def expect_item(kind, tag, attr, text):
        require(bool(text.strip()), f"blank English {tag}/{attr}")
        expected[kind, tag, attr, text.strip()] += 1

    def translated(label):
        if label == "開く →":
            require(words.get("開く", [""])[0] == "Open", "missing Open dictionary entry")
            return "Open →"
        mark, _, name = label.removesuffix(" →").partition(" ")
        row = words.get(name)
        # These two world names are authored in English; PSWB need not translate them.
        # Keep exact expected link text and counts in the live DOM contract.
        if row is None and name in ("Reverse London", "Fake Paris"):
            return label
        require(bool(row and row[0]), f"missing dictionary entry: {name}")
        result = f"{mark} {row[0]}" if row else label.removesuffix(" →")
        return result + (" →" if label.endswith(" →") else "")

    consoles = tree.css("#tools a.ui-console")
    shelf = front.tool_consoles(frozenset(f"tools/{card['id']}" for card in front.PORTAL))
    require(len(consoles) == len(shelf), "missing or extra consoles")
    for node, source in zip(consoles, shelf):
        require(node.attributes.get("href") == source["href"], f"console link: {source['href']}")
        name = next((child for child in node.iter() if child.attributes.get("class") == "ui-console-name"), None)
        require(name is not None and name.text().strip() == source["title"], f"console name: {source['href']}")
        row = words.get(source["title"])
        # These two world names are authored in English; PSWB need not translate them.
        if row is None and source["title"] in ("Reverse London", "Fake Paris"):
            expect_item("text", "strong", None, source["title"])
            continue
        require(bool(row and row[0]), f"missing dictionary entry: {source['title']}")
        expect_item("text", "strong", None, row[0] if row else source["title"])
    require(all(image.attributes.get("alt") == "" for image in tree.css("#tools .ui-console-screen img")), "a screen's picture is decoration")
    require(not tree.css("#guide-demos [data-ui-tabs]") and not tree.css("#tools .portal-card"), "the old cards and nested GIF tabs are gone")
    findings.extend(blueprobe["locale"].filter_items([
        {"kind": kind, "tag": tag, "attr": attr, "text": text}
        for kind, tag, attr, text in expected
    ]))
    return findings, expected


@pytest.fixture(scope="module")
def locale_contract(locale_front, locale_providers):
    markup, front, words, _ = locale_front
    return _locale_static_contract(locale_providers[0], front, words, markup)


@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])   # each width once, each theme once
def test_front_page_english_locale_cross_repo(request, site, locale_front, locale_providers, locale_contract, width, theme):
    """Static first; one BTK collection per completed state, classified by BlueProbe."""
    from collections import Counter

    blueprobe, observe, evaluate = locale_providers
    markup, front, _, allowed = locale_front
    findings, expected = locale_contract
    states = ("settings", "spots", "favorites", "more", "reload")
    targets = [{"id": "source", "kind": "static", "route": "/", "scope": "English declarations"}]
    targets += [{"id": state, "kind": "browser", "route": "/", "action": state,
                 "viewport": [width, 800], "theme": theme} for state in states]
    errors, page, tools_spot = {}, None, None

    def run_browser(prop):
        nonlocal page, tools_spot
        state = prop["target_id"]
        if errors:
            errors[state] = "previous state not observed; transition unavailable"
            return None
        try:
            if state == "settings":
                page = request.getfixturevalue("page")
                page.route(site[1] + "/", lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=markup))
                gif = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
                page.route("**/media/pages/**/*.gif", lambda route: route.fulfill(body=gif, content_type="image/gif"))
                page.route("**/media/guide-demos/**", lambda route: route.fulfill(body=gif, content_type="image/gif"))
                page.set_viewport_size({"width": width, "height": 800})
                page.emulate_media(color_scheme="dark" if theme == "terminal" else "light")
                page.goto("/")
                chrome = page.locator("#tools-chrome")
                expect(chrome).to_have_attribute("data-js", "")
                choose(page, COLOURS, theme)
                choose(page, "[data-lang]", "ja")
                expect(page.locator("html")).to_have_attribute("lang", "ja")
                expect(page.locator(".ui-door-card p")).to_contain_text("Pythonの標準ライブラリ")   # 🐦 who made the site, in the foot
                expect(page.locator("#intro")).to_have_count(0)
                expect(page.locator('#tools a.ui-console[href="./tools/#maps"] .ui-console-name')).to_have_text("地図・座標生成工房")
                expect(page.locator('#project-topic-filter option[value=""]')).to_have_text("すべて")
                choose(page, "[data-lang]", "en")
                expect(chrome.locator('option[value="ja"]')).to_have_text("日本語")
                expect(page.locator('#project-topic-filter option[value=""]')).to_have_text("All")
                demo = page.locator("#guide-demos li").filter(has=page.locator('a[href="./media/guide-demos/browsertestkit/01.gif"]'))
                expect(demo.locator("a")).to_have_text("BrowserTestKit · GIF 1")
                # The source caption is retained verbatim and explicitly in its source language.
                pin = next(row for row in map(json.loads, (ROOT / "docs/guide-demos.jsonl").read_text(encoding="utf-8").splitlines())
                           if row["repository"] == "BrowserTestKit")
                expect(demo.locator('p[lang="ja"]')).to_have_text(pin["stored"][0]["label"])
            elif state == "spots":
                settings = page.locator('.ui-chrome [data-menu="settings"]')
                settings.locator(":scope > summary").click()
                expect(settings).not_to_have_attribute("open", "")
                page.locator('.ui-chrome [data-menu="spots"] > summary').click()
                heading_id = page.locator("#tools > h2").get_attribute("id")
                assert heading_id
                tools_spot = page.locator(f'.ui-world-spots [data-head="{heading_id}"]')
                expect(tools_spot).to_be_visible()
            elif state == "favorites":
                tools_spot.locator("..").locator(".ui-world-star").click()
                page.locator('.ui-chrome [data-menu="favorites"] > summary').click()
                expect(page.locator(".ui-world-favs a").filter(has_text="Tools")).to_be_visible()
            elif state == "more":
                page.locator('.ui-chrome [data-menu="more"] > summary').click()
                expect(page.locator('.ui-chrome [data-menu="more"] .ui-world-panel')).to_be_visible()
            else:
                page.reload()
            expect(page.locator("#tools-chrome [data-lang]")).to_have_value("en")
            expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
            expect(page.locator(".ui-door-card p")).to_contain_text("standard-library Python")
            expect(page.locator("#tools a.ui-console")).to_have_count(len(front.tool_consoles()))
            items = observe(page, target_lang="en")
        except (sync_api.Error, AssertionError, ValueError) as error:
            errors[state] = str(error)
            return None
        actual = Counter((item["kind"], item["tag"], item["attr"], item["text"]) for item in items)
        required = expected
        if state == "settings":
            # PSWB owns spell translations; also require the options to be observed,
            # rather than letting absent/hidden options satisfy the leak classifier.
            required = expected + Counter(
                ("text", "option", None, label) for label in (
                    "Hiragana", "Hiragana + Katakana",
                    "Hiragana + Katakana + Latin letters", "All (+ Kanji)",
                )
            ) + Counter({("text", "label", None, "📝 Manuscripts and inputs"): 1})
        return [*blueprobe["locale"].filter_items(items, allow_patterns=allowed),
                *({"kind": "missing_expected", "item": list(key), "count": count}
                  for key, count in (required - actual).items())]

    report = evaluate(targets, run_static=lambda _: findings, run_browser=run_browser)
    assert not findings, json.dumps(findings, ensure_ascii=False, indent=2)
    assert report["verdict"] == "Supported", json.dumps({"report": report, "browser_errors": errors}, ensure_ascii=False, indent=2)
    assert report["steps_run"] == len(targets)


def test_locale_negative_and_unobserved_are_distinct(browser, locale_providers):
    blueprobe, observe, evaluate = locale_providers
    html = ('<html lang="en"><body><a>未翻訳</a><img alt="未翻訳画像">'
            '<span lang="ja">日本語</span><p hidden>非表示</p><code>日本語例</code></body></html>')
    static = blueprobe["locale"].observe(html)["findings"]
    tab = browser.new_page()
    try:
        tab.set_content(html)
        live = blueprobe["locale"].filter_items(observe(tab))
        assert {(item["kind"], item["attr"], item["text"]) for item in live} == {
            ("text", None, "未翻訳"), ("attr", "alt", "未翻訳画像")}
        assert live == static
        tab.set_content('<html lang="ja"><body><span lang="ja">日本語</span></body></html>')
        wrong = blueprobe["locale"].filter_items(observe(tab), allow_patterns=(r"^日本語$",))
        assert [item["kind"] for item in wrong] == ["document_lang"]
        targets = [{"id": "s", "kind": "static", "route": "/"},
                   {"id": "b", "kind": "browser", "route": "/", "action": "en"}]

        def must_not_run(_):
            pytest.fail("static counterexample should short-circuit browser")

        rejected = evaluate(targets, run_static=lambda _: static, run_browser=must_not_run)
        assert rejected["verdict"] == "Rejected" and rejected["steps_run"] == 1
        assert rejected["propositions"][1]["skipped"] is True
        unknown = evaluate(targets, run_static=lambda _: [], run_browser=lambda _: None)
        assert unknown["verdict"] == "Inconclusive" and unknown["propositions"][1]["findings"] is None
        tab.set_content('<html lang="en"><body><span lang="ja">日本語</span><p hidden>非表示</p></body></html>')
        clean = blueprobe["locale"].filter_items(observe(tab))
        assert clean == []
        assert evaluate(targets, run_static=lambda _: [], run_browser=lambda _: clean)["verdict"] == "Supported"
    finally:
        tab.close()


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_library_sidebar_follows_the_visible_view_and_keeps_native_choice(page, width, theme):
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#home")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    menu = page.locator('.ui-world-side > details[data-menu="tool"]').filter(has=page.locator('summary', has_text="📚"))
    spots = page.locator('.ui-chrome [data-menu="spots"] > summary')
    # 📚 remains visibly unavailable, not an unexplained gap. The inert
    # indicator must not move adjacent operations as the library becomes usable.
    relative_slots = """el => {
      const side = el.closest(".ui-world-side"), origin = side.getBoundingClientRect();
      const relative = node => {
        const r = node.getBoundingClientRect();
        return [r.x-origin.x, r.y-origin.y, r.width, r.height];
      };
      const library = [...side.querySelectorAll("details[data-menu=tool]")].find(
        node => node.querySelector("summary").textContent === "📚");
      return {spots: relative(el), library: relative(library.querySelector("summary"))};
    }"""
    summary = menu.locator('summary')

    def unavailable():
        expect(menu).to_be_visible()
        expect(summary).to_have_attribute('aria-disabled', 'true')
        assert menu.evaluate("el=>el.inert && !el.open")
        expect(menu.locator('[data-library-source]')).to_have_count(0)
        assert 0 < summary.evaluate("el=>Number(getComputedStyle(el).opacity)") < 1
        assert summary.get_attribute('title') in ('この画面にライブラリはありません', 'No library on this page')

    unavailable()
    box = spots.evaluate(relative_slots)
    assert box["spots"][2:] == box["library"][2:]
    assert all(size >= 40 for size in box["library"][2:])
    for view, source, choice in (("pdf-studio", "pdf-studio-case", "library"),
                                 ("simulation", "simulation-case", "oral-dose"),
                                 ("pdf-studio", "pdf-studio-case", "geometry")):
        page.evaluate("id => { location.hash=id }", view)
        expect(page.locator(f"#{view}")).to_be_visible()
        expect(page.locator(f"#{source}")).to_be_hidden()
        choose_library(page, source, choice)
        expect(page.locator(f"#{source}")).to_have_value(choice)
        expect(menu.locator("[data-library-source]")).to_have_count(1)
        # 📚 a list, not a second pull-down: every choice is a row, the one shown is checked
        expect(menu.locator("select")).to_have_count(0)
        expect(menu.locator("[data-library-source] input:checked")).to_have_value(choice)
        assert menu.locator("[data-library-source] input[type=radio]").count() == page.locator(f"#{source} option:not([value=''])").count()
        assert not menu.evaluate("el=>el.inert")
        assert summary.get_attribute('aria-disabled') is None
        assert summary.evaluate("el=>getComputedStyle(el).opacity") == '1'
        assert spots.evaluate(relative_slots) == box
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    page.evaluate("location.hash='home'")
    unavailable()
    assert spots.evaluate(relative_slots) == box
    expect(page.locator('.ui-world-tools [data-menu="clip"]')).to_be_visible()
    expect(page.locator('[data-menu="clip"]')).to_have_count(1)


def test_no_page_column_runs_under_the_side_bar(page):
    """📏 The side bar stands on the page from 961px: the front page's and each tool's column ends before it, in one line with the
    manuscript above, and is centred again where that leaves room; a view as wide as the window ends there too."""
    columns = """() => { const side = document.querySelector('.ui-chrome > .ui-world-side').getBoundingClientRect().left;
      return [...document.querySelectorAll('.ui-page,.tool-manuscript,.container,[data-ui-view]>:is(main,iframe)')].filter(node => node.getClientRects().length).map(node => {
        const box = node.getBoundingClientRect(), room = (node.closest('[data-ui-view]') || document.body).getBoundingClientRect();   // the front page keeps a scrollbar's room, an open 💬 its panel's
        return {is: node.id || node.className, column: node.matches('.ui-page,.tool-manuscript,.container'), over: Math.max(0, box.right - side), off: Math.abs(box.left - room.left - (room.right - box.right))} }) }"""
    said = []
    for address in ("/", "/tools/#home"):
        page.goto(address)
        page.wait_for_selector(".ui-chrome[data-js]")
        views = page.evaluate("[...document.querySelectorAll('section[data-ui-view]')].map(view => view.id)") or [""]
        for view in views:
            if view:
                page.evaluate("id => { location.hash = id }", view)
                page.wait_for_function("id => uiViews.current === id", arg=view, timeout=60_000)
            for width in (968, 1000, 1104, 1280, 1400):
                page.set_viewport_size({"width": width, "height": 800})
                found = page.evaluate(columns)
                said += [(address, view, width, box) for box in found if box["over"] > 0 or width == 1400 and box["column"] and box["off"] > 1]
                if not page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"):
                    said.append((address, view, width, "↔️"))
    assert not said, said


@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])   # each width once, each theme once
def test_portfolio_language_and_tool_io_follow_shared_chrome(page, width, theme):
    page.set_viewport_size({"width": width, "height": 900})
    page.emulate_media(color_scheme="dark" if theme == "terminal" else "light")
    page.goto("/")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    chrome = page.locator("#tools-chrome")
    header = chrome.locator(":scope > .ui-world-tools")
    settings = header.locator('[data-menu="settings"] > summary')
    expect(header.locator('[data-menu="clip"] > summary')).to_be_visible()
    expect(chrome.locator('[data-menu="clip"]')).to_have_count(1)
    expect(chrome.locator('.ui-world-side [data-menu="clip"]')).to_have_count(0)
    expect(header.locator('[data-menu="favorites"]')).to_be_attached()
    settings.click()
    chrome.locator("[data-lang]").select_option("ja")
    expect(page.locator(".ui-door-card p")).to_contain_text("Pythonの標準ライブラリ")   # 🐦 who made the site, in the foot
    expect(page.locator("#projects h2")).to_contain_text("リポジトリ")
    # The notification uses the same head-slot menu and touch target as other chrome tools.
    bell = header.locator('details[data-menu="tool"]').filter(has=page.locator('summary', has_text="🔔"))
    expect(bell.locator("summary")).to_be_visible()
    expect(bell.locator("summary")).to_have_attribute("aria-label", "通知")
    expect(page.locator(".ui-search-bell")).to_have_count(0)
    bell.locator("summary").click()
    row = bell.locator('a[href^="./tools/#"]').first
    if row.count():
        expect(row).to_be_visible()
        assert row.inner_text().startswith(("⏳", "🔄", "✅"))
        target = row.get_attribute("href").split("#", 1)[1]
        row.click()
        page.wait_for_url(f"**/tools/#{target}")
    else:
        expect(bell.locator(".ui-world-panel")).to_contain_text("通知はありません")

    page.goto("/tools/#listen-compose")
    bell = header.locator('details[data-menu="tool"]').filter(has=page.locator('summary', has_text="🔔"))
    expect(bell.locator("summary")).to_be_visible()
    bell.locator("summary").click()
    row = bell.locator('a[href^="#"]').first
    if row.count():
        expect(row).to_be_visible()
        target = row.get_attribute("href")
        row.click()
        page.wait_for_url(f"**/tools/{target}")
        page.evaluate("window.location.hash = '#listen-compose'")
        page.wait_for_function("uiViews.current === 'listen-compose'")
    else:
        expect(bell.locator(".ui-world-panel")).to_contain_text("通知はありません")
    expect(page.locator("#tools-chrome [data-lang]")).to_have_value("ja")
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
    page.locator("#song-lyrics-fold > summary").click()   # 🗂️ 📝 歌詞メモ is a fold
    lyrics = page.get_by_label("歌詞メモ", exact=True)
    lyrics.fill("この文字列は翻訳しない")
    rail = chrome.locator(":scope > .ui-world-side")
    opener = rail.locator('[data-menu="open"] > summary')
    saver = rail.locator('[data-menu="save"] > summary')
    expect(opener).to_be_visible()
    expect(saver).to_be_visible()
    assert header.locator('[data-menu="open"], [data-menu="save"]').count() == 0

    settings.click()
    chrome.locator("[data-lang]").select_option("en")
    expect(page.get_by_label("Lyrics notes", exact=True)).to_have_value("この文字列は翻訳しない")
    expect(page.locator("#song-lyrics")).to_have_attribute("placeholder", "Optional lyrics notes (not used in playback)")
    settings.click()
    opener.click()
    expect(rail.locator('[data-menu="open"] [data-chrome-io-row]').filter(has_text="Import MusicXML")).to_be_visible()
    saver.click()
    expect(rail.locator('[data-menu="save"] [data-chrome-io-row]').filter(has_text="Export MusicXML")).to_be_visible()
    sharing = rail.locator('[data-menu="more"]')                           # 📤 inside ⋯
    sharing.locator("summary").click()
    expect(sharing.locator("[data-share-quote]")).to_be_visible()
    expect(sharing.locator("[data-share-x]")).to_have_attribute("href", re.compile(r"^https://x\.com/intent/tweet\?"))
    expect(rail.locator('[data-menu="save"] [data-chrome-io-row]').filter(has_text="Export MusicXML")).to_be_hidden()
    expect(rail.locator('[data-menu="save"] [data-share-quote]')).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
    page.evaluate("location.hash = 'maps'")
    expect(chrome.locator("[data-chrome-io-row]").filter(has_text="MusicXML")).to_have_count(0)

    page.goto("/")
    expect(chrome.locator("[data-lang]")).to_have_value("en")
    expect(page.locator(".ui-door-card p")).to_contain_text("standard-library Python")
    page.locator(".ui-door-card-open").click()                             # 🐦 opens over the page: the words, then the links
    expect(page.locator(".ui-door-card")).to_be_visible()
    expect(page.locator(".ui-door-card a").first).to_have_attribute("target", "_blank")
    page.keyboard.press("Escape")
    expect(page.locator(".ui-door-card")).to_be_hidden()


def test_music_workshop_runs_python_cochlea_for_demo_tone_without_microphone(page):
    page.set_viewport_size({"width": 320, "height": 800})
    page.add_init_script("""Object.defineProperty(navigator.mediaDevices, "getUserMedia", {
      value: () => { throw new Error("The demo must not open the microphone"); }
    })""")
    page.goto("/tools/#listen-compose")
    editor = page.locator("#listen-compose [data-music-editor]")
    editor.locator("[data-cochlea-panel] > summary").click()
    editor.locator("#song-keys-fold > summary").click()   # 🗂️ 🎹 the keypad (its octave is the demo tone's) is a fold
    editor.locator("#song-octave").select_option("4")
    canvas = editor.locator("#song-cochlea-canvas")
    before = canvas.evaluate("el => el.toDataURL()")
    editor.locator("#song-cochlea-python").click()
    expect(editor.locator("#song-cochlea-status")).to_have_text(
        re.compile(r"^🐍 A4 \(440 Hz\) → 最大発火 ch\d+"), timeout=PYODIDE_BOOT_TIMEOUT_MS,
    )
    assert canvas.evaluate("el => el.toDataURL()") != before


def test_a_colour_theme_recolours_every_display_mode_and_is_remembered(page, site):
    open_front(page, site)
    background = lambda: page.evaluate("getComputedStyle(document.body).backgroundColor")
    seen = {background()}
    for theme in ("purple", "green", "terminal"):
        choose(page, COLOURS, theme)
        for mode in MODES:
            select_mode(page, mode)
            expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        seen.add(background())
    assert len(seen) == 4                                   # the mode's own colours, then three different palettes
    page.reload()
    expect(page.locator("body")).to_have_attribute("data-ui-theme", "terminal")
    choose(page, COLOURS, "")                 # back to the display mode's own colours
    select_mode(page, "github-like")
    expect(page.locator("body")).to_have_attribute("data-ui-theme", "github-like")
    expect(page.locator(CONSOLES)).to_have_count(COUNT)


def test_the_colours_picked_here_are_the_tools_screens_and_back(page, site):
    """🎨 is one choice for the site: picked on the front page, tools/ opens in it, and "this page's own" picked there is each page's
    own look again (here, the display mode's)."""
    open_front(page, site)
    choose(page, COLOURS, "green")
    page.goto("/tools/")
    page.wait_for_selector(".ui-chrome[data-js]")
    expect(page.locator("body")).to_have_attribute("data-ui-theme", "green")
    choose(page, COLOURS, "")
    page.goto("/")
    front_ready(page)
    expect(page.locator("body")).to_have_attribute("data-ui-theme", "modern")
    assert page.evaluate("Object.keys(localStorage).filter(k => /theme|color/.test(k))") == []


# ═══ 👁️ display modes ══════════════════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("config_mode", MODES)
def test_the_configured_default_mode_is_applied_on_a_first_visit(page, site, config_mode):
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    assert open_front(page, site, config_mode) == config_mode
    assert not any(url.endswith(("/site.config.json", "/site.xml")) for url in requests)


def test_the_dropdown_changes_mode_and_notation_at_once(page, site):
    open_front(page, site)
    expect(page.locator("#profile-render-root")).to_have_attribute("data-renderer", "web")
    select_mode(page, "markdown")
    expect(page.locator("#profile-render-root")).to_have_attribute("data-renderer", "markdown")
    select_mode(page, "json")
    expect(page.locator("#profile-render-root")).to_have_attribute("data-renderer", "json")
    expect(page.locator(CONSOLES)).to_have_count(COUNT)                 # 🎮 the shelves are the same in every mode


def test_the_chosen_mode_is_stored_and_restored(page, site):
    open_front(page, site)
    choose(page, MODE, "json")
    assert page.evaluate("localStorage.getItem('site:view-mode')") == "json"
    assert page.evaluate("localStorage.getItem('site:view-mode-base')") == "modern"
    choose(page, MODE, "github-like")
    page.reload()
    front_ready(page)
    expect(page.locator("body")).to_have_attribute("data-view-mode", "github-like")


def test_a_changed_config_overrides_a_stale_choice(page, site):
    open_front(page, site)
    choose(page, MODE, "xml-like")
    write_default_mode(site, "json")
    page.reload()
    front_ready(page)
    expect(page.locator("body")).to_have_attribute("data-view-mode", "json")


def test_an_invalid_configured_mode_falls_back_to_modern(page, site):
    assert open_front(page, site, "totally-invalid") == "modern"


def test_modern_keeps_the_web_notation_with_a_terminal_look(page, site):
    open_front(page, site)
    expect(page.locator('#profile-render-root[data-renderer="web"] .ui-tabs')).to_be_visible()
    expect(page.locator("#profile .skill-bar-fill")).to_have_count(sum(len(group["items"]) for group in PROFILE["skills"]))
    page.click('label[for="ui-tabs-profile-1"]')                    # 🗂️ Skills: the radio shows the panel, the CSS grows each bar to its level
    expect(page.locator(".skill-bar-fill").first).to_be_visible()
    first = PROFILE["skills"][0]["items"][0]["level"]
    page.wait_for_function("""(level) => { const bar = document.querySelector('.skill-bar-fill'), track = bar.parentElement.getBoundingClientRect();
        return track.height % 8 === 0 && Math.abs(bar.getBoundingClientRect().width / track.width * 100 - level) < 1; }""", arg=first)
    expect(page.locator(".timeline-item")).to_have_count(len(PROFILE["career"]))
    expect(page.locator(CONSOLES)).to_have_count(COUNT)
    style = page.evaluate("() => { const body = getComputedStyle(document.body); return { font: body.fontFamily, background: body.backgroundColor }; }")
    assert style["font"].lower().startswith("meiryo")                  # 🔤 one site-wide text face (PSWB UI_FONT): the terminal look is colour, not a font
    for mode in ("xml-like", "json", "markdown", "github-like"):
        select_mode(page, mode)
        assert page.evaluate("getComputedStyle(document.body).fontFamily").lower().startswith("meiryo")
    for mode in ("xml-like", "json"):                                    # ⌨️ only the source lines of a notation stay monospace
        select_mode(page, mode)
        assert "monospace" in page.evaluate("getComputedStyle(document.querySelector('.notation-root')).fontFamily").lower()
    select_mode(page, "modern")
    select_mode(page, "github-like")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") != style["background"]
    expect(page.locator("#profile-render-root")).to_have_attribute("data-renderer", "web")
    expect(page.locator(CONSOLES)).to_have_count(COUNT)


@pytest.mark.parametrize("width", [390, 1280])
def test_the_career_matches_the_profile_in_every_mode(page, site, width):
    page.set_viewport_size({"width": width, "height": 844})
    open_front(page, site)
    current = next(entry for entry in PROFILE["career"] if entry["year"] == "2026–")
    root = page.locator("#profile-render-root")
    for mode in ("modern", "xml-like", "json", "markdown", "github-like"):
        select_mode(page, mode)
        if mode in ("modern", "github-like"):
            settings = page.locator('.ui-chrome [data-menu="settings"]')
            if settings.evaluate("d => d.open"):
                settings.locator("> summary").click()                     # ⚙️ shut, as a visitor does: on a phone it lies over the tabs
            root.locator("label.ui-tab", has_text="Career").click()        # 🗂️ the label checks its radio (modern's CSS adds brackets around it)
            items = root.locator(".timeline-item")
            expect(items).to_have_count(len(PROFILE["career"]))
            expect(items.locator(".tl-year")).to_have_text([entry["year"] for entry in PROFILE["career"]])
            expect(items.locator(".tl-body strong")).to_have_text([entry["title"] for entry in PROFILE["career"]])
            item = items.filter(has=page.locator(".tl-year", has_text=current["year"]))
            expect(item.locator(".tl-year")).to_be_visible()
            expect(item.locator(".tl-body strong")).to_be_visible()
        elif mode == "xml-like":
            expect(root.locator(".xml-tag").filter(has_text=re.compile(r"^<Entry year="))).to_have_count(len(PROFILE["career"]))
        elif mode == "markdown":
            expect(root.locator('h3:has-text("### Career") + ul > li')).to_have_count(len(PROFILE["career"]))
        else:
            assert json.loads(root.text_content())["career"] == PROFILE["career"]
        expect(root).to_contain_text(current["year"])
        expect(root).to_contain_text(current["title"])


def test_each_notation_draws_the_profile_its_own_way(page, site):
    profile = page.locator("#profile-render-root")
    open_front(page, site, "xml-like")
    expect(profile).to_have_attribute("data-renderer", "xml")
    for tag in ("<Profile>", "<About>", "<Skills>", "<Career>"):
        expect(profile).to_contain_text(tag)
    select_mode(page, "json")
    expect(profile).to_have_attribute("data-renderer", "json")
    expect(profile).to_contain_text('"about":')
    expect(profile).to_contain_text('"skills":')
    select_mode(page, "markdown")
    expect(profile).to_have_attribute("data-renderer", "markdown")
    expect(profile).to_contain_text("### About")
    expect(profile).to_contain_text("### Skills")
    expect(profile.locator("ul").first).to_be_visible()
    for mode in MODES:                                          # and every mode carries the same data
        select_mode(page, mode)
        expect(profile).to_contain_text("Bioinformatics")
        expect(page.locator('#projects-shelf li[data-project="nvd_nist_known_vulns"] .ui-console-name')).to_have_text("NVD")
        expect(page.locator("#projects-shelf .ui-console-text")).to_have_count(0)
        expect(page.locator('#repository-details a[href="https://github.com/myon-bioinformatics/nvd_nist_known_vulns"]')).to_have_text("nvd_nist_known_vulns")


def test_notation_colours_come_from_css_variables(page, site):
    open_front(page, site, "xml-like")
    names = ("--syntax-xml", "--syntax-json-punctuation", "--syntax-markdown-marker")
    values = page.evaluate("names => names.map(name => getComputedStyle(document.documentElement).getPropertyValue(name).trim())", list(names))
    assert all(values), dict(zip(names, values))
    colour = lambda selector: page.locator(selector).first.evaluate("node => getComputedStyle(node).color")
    assert colour(".xml-tag")
    select_mode(page, "json")
    assert colour(".json-punctuation")
    select_mode(page, "markdown")
    assert colour(".md-heading")


def test_reduced_motion_stops_card_movement(page, site):
    page.emulate_media(reduced_motion="reduce")
    open_front(page, site)
    duration = page.locator(CONSOLES).first.evaluate("node => getComputedStyle(node).transitionDuration")
    assert float(re.match(r"[\d.e+-]+", duration)[0]) <= 0.0001, duration


# ═══ 🖼️ brand and reachability ═════════════════════════════════════════════════════════════════════════════════

def test_left_home_identity_follows_context_and_returns_to_saved_face(page):
    """The one left link changes representative glyph with the active workshop; the saved face is not overwritten."""
    page.set_viewport_size({"width": 392, "height": 848})
    page.goto("/")
    home = page.locator(".ui-chrome>a.ui-world-home")
    expect(home).to_have_count(1)
    expect(home).to_have_attribute("href", "./index.html#tools")
    expect(page.locator(".ui-chrome .ui-gaze, .ui-chrome [data-chrome-face-style]")).to_have_count(0)
    face = home.locator("[data-header-face]")
    glyph = home.locator("[data-header-glyph]")
    icon = home.locator("img.ui-world-favicon")
    expect(icon).to_be_visible()
    key = "pswb-header-face:myon-portfolio"
    saved = {"blocks": [{"type": "face", "expression": "wink", "mouth": "wavy", "style": "solid", "wear": ["hat", "headphones", "tear"], "colors": {"head": "#fde68a"}}]}
    page.evaluate("([key,saved])=>localStorage.setItem(key,JSON.stringify(saved))", [key, saved])
    page.reload()
    expect(face.locator(".ui-face-shadow")).to_be_visible()
    canonical = face.inner_html()
    page.goto("/tools/#maps")
    expect(glyph).to_have_text("📍")
    expect(face).to_be_hidden()
    expect(icon).to_be_hidden()
    for name, symbol in (("model-studio", "🧊"), ("listen-compose", "🎵")):
        page.evaluate("name=>location.hash=name", name)
        expect(glyph).to_have_text(symbol)
        assert page.evaluate("key=>JSON.parse(localStorage.getItem(key))", key) == saved
    page.evaluate("location.hash='round-face-studio'")
    expect(face).to_be_visible()
    assert face.inner_html() == canonical
    home.click()
    page.wait_for_url("**/index.html#tools")
    expect(face).to_be_visible()
    assert face.inner_html() == canonical
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")


@pytest.mark.parametrize("width", [390, 1280])
def test_brand_icon_and_favicons_stay_intact_across_modes(page, width):
    page.set_viewport_size({"width": width, "height": 844})
    page.goto("/")
    for mode in MODES:
        select_mode(page, mode)
        identity = page.locator(".ui-chrome>a.ui-world-home")
        expect(identity).to_be_visible()
        expect(identity).to_have_count(1)
        expect(identity).to_have_attribute("href", "./index.html#tools")
        expect(page.locator(".ui-chrome .ui-gaze")).to_have_count(0)
        expect(page.locator(".site-header .ui-gaze")).to_have_count(0)
        brand = page.locator(".site-header .brand-icon")
        expect(brand).to_be_visible()
        assert brand.evaluate("image => [image.complete, image.naturalWidth, image.naturalHeight]") == [True, 170, 170]
        expect(page.locator(".site-header h1")).to_have_text("myon-bioinformatics")
        header, heading = page.locator(".site-header .container").bounding_box(), page.locator(".site-header h1").bounding_box()
        assert heading["x"] + heading["width"] <= header["x"] + header["width"], mode
    icons = page.locator('link[rel="icon"]').evaluate_all("links => links.map(link => link.getAttribute('href'))")
    assert icons == ["./favicon.ico", "./assets/brand/favicon-32x32.png", "./assets/brand/favicon-16x16.png"]
    for href in icons:
        response = page.request.get(href)
        assert response.status == 200 and len(response.body()) > 100, href
    (ROOT / "test-results").mkdir(exist_ok=True)
    page.screenshot(path=str(ROOT / "test-results" / f"brand-{width}.png"))


@pytest.mark.parametrize("path", ["/", "/tools/#better-than-word", "/tools/#chat"])   # 🧰 the screen's panels
def test_each_hosted_page_loads_and_draws(page, path):
    response = page.goto(path)
    assert response.status == 200
    page.wait_for_selector(".ui-chrome[data-js]", state="attached")   # ⏳ the chrome's script ran, and a 🧰 panel is the one shown
    if "#" in path:
        page.wait_for_function("view => window.uiViews?.current === view && !document.documentElement.dataset.uiViewLoading",
                               arg=path.partition("#")[2])
    assert len(page.screenshot(type="png")) > 1000


@pytest.fixture
def portfolio_trail(page, site, width, theme):
    """Bind the site's existing doors and controls to BTK once for each browser case."""
    import pysaiyanweboo as ui
    from pswlib.doors import page_doors
    from btklib.route_trail import TrailExecutionError, load_registry, resolve, walk
    from scripts.world_shell import SPACES

    home = "/index.html#tools"
    destinations = page_doors((site[0] / "index.html").read_text(encoding="utf-8"))
    pages = [{"id": "home", "emoji": "🏠", "route": home, "ready": {"selector": "#tools"}}]
    for entry in destinations:
        href = entry["href"]
        if not href.startswith("./tools/#"):
            continue
        ident = href.partition("#")[2]
        row = {"id": ident, "emoji": entry["emoji"], "route": href[1:]}
        assert ident not in SPACES, entry  # internal world routes are not top-level doors
        if ident == "worlds":
            row["ready"] = {"selector": '[data-world-shell][data-world-route="world"]'}
        pages.append(row)
    assert sum(row["id"] == "worlds" for row in pages) == 1
    for ident, (_, label) in SPACES.items():
        pages.append({"id": ident, "emoji": label.partition(" ")[0], "route": f"/tools/#{ident}",
                      "ready": {"selector": f'[data-world-shell][data-world-route="{ident}"]'}})
    registry = load_registry(json.dumps({"schema": "route-trail/1", "pages": pages}))
    page.set_viewport_size({"width": width, "height": 848})

    def run(trail):
        visits = []

        def navigate(tab, step):
            visits.append(step["index"])
            if step["index"] == 0:
                response = tab.goto(step["url"], wait_until="domcontentloaded", timeout=10000)
                assert response is not None and response.ok
                choose(tab, COLOURS, theme)
                tab.locator('.ui-chrome [data-menu="settings"] > summary').click()
            elif step["id"] == "home":
                tab.locator('#tools-chrome a.ui-world-home').click(timeout=10000)
            elif step["id"] in SPACES:
                # Enter through the one parent card, then use the real world lift.
                if tab.url == site[1] + home:
                    tab.locator('#tools a.ui-console[href="./tools/#worlds"]').click(timeout=10000)
                    expect(tab.locator('[data-world-shell][data-world-route="world"]')).to_be_visible()
                elif not tab.locator('[data-world-shell]').is_visible():
                    tab.locator('.ui-door-foot [data-door-select]').select_option(value="../tools/#worlds")
                    expect(tab.locator('[data-world-shell][data-world-route="world"]')).to_be_visible()
                route = step["id"]
                lift = tab.locator('[data-world-space]:not([hidden]) .ui-world-goto')
                option = lift.locator(f'option[value="{route}"], option[value="#{route}"], option[value^="#{route}:"]').first
                if tab.locator('[data-world-shell]').get_attribute("data-world-route") != route:
                    lift.select_option(option.get_attribute("value"), timeout=10000)
                expect(tab.locator('[data-world-shell]')).to_have_attribute("data-world-route", route)
            elif tab.url == site[1] + home:
                tab.locator(f'#tools a.ui-console[href=".{step["route"]}"]').click(timeout=10000)
            else:
                tab.locator("#door[data-door_ready]").wait_for(state="attached", timeout=10000)
                tab.locator('.ui-door-foot [data-door-select]').select_option(
                    value=f'..{step["route"]}', timeout=10000)
            expect(tab.locator("body")).to_have_attribute("data-ui-theme", theme)

        plan = resolve(trail, registry, base=site[1], hash_routing=False)
        try:
            receipt = walk(page, trail, registry, base=site[1], hash_routing=False, navigate=navigate)
        except TrailExecutionError as exc:
            receipt = exc.receipt
        return plan, receipt, visits

    return run


def _route_propositions(plan, receipt, rules):
    """BTK binds symbols to observed URLs and markers before PythDRagoras evaluates claims."""
    from btklib.route_trail import validate_receipt
    from scripts.cli_support import cli_args

    rows = validate_receipt(plan, receipt)["steps"]
    evaluate = cli_args.load_vendored(
        "portfolio_pythdragoras_conditions", ROOT / "vendor/pythdragoras_conditions.py"
    ).compare_conditions
    return evaluate({
        "ok": receipt["ok"],
        "emojis": [row["emoji"] for row in rows],
        "verification": [row["verification"] for row in rows],
    }, rules)


def _assert_route_replays(plan, receipt):
    """Reuse a single observation to distinguish invalid evidence from false propositions."""
    import copy

    # These regression probes do not constrain the names of a scenario's propositions.
    expected = [step["emoji"] for step in plan]
    rules = {
        "success": {"col": "ok", "op": "==", "value": True},
        "planned_order": {"col": "emojis", "op": "sequence_equals", "value": expected},
        "verified": {"col": "verification", "op": "set_equals", "value": ["url+marker"]},
    }
    # A valid receipt must also fail an independently declared, reordered journey.
    assert _route_propositions(plan, receipt, {"wrong_order": {
        "col": "emojis", "op": "sequence_equals", "value": [expected[1], expected[0], *expected[2:]],
    }}) == {"wrong_order": False}
    rows = receipt["steps"]
    first, middle = rows[:2]
    # Malformed receipts belong to BTK, not to the domain evaluator.
    for mutant in (
        {**receipt, "steps": [middle, first, *rows[2:]]},
        {**receipt, "steps": [*rows[:-1], rows[-2]]},
        {**receipt, "steps": [first, *rows[2:]]},
        {**receipt, "steps": []},
        {**receipt, "steps": [first, {**middle, "verification": "url"}, *rows[2:]]},
        {**receipt, "completed": None},
        {**receipt, "ok": False},
        {**receipt, "steps": [first, {**middle, "id": "wrong"}, *rows[2:]]},
        {**receipt, "steps": [{**first, "index": False}, *rows[1:]]},
    ):
        with pytest.raises(ValueError):
            _route_propositions(plan, mutant, rules)

    # Structurally valid failure: the observed prefix is not a successful trip.
    failed = {**receipt, "ok": False, "completed": 1, "steps": [first],
              "error": {"phase": "ready", "message": "",
                        "index": 1, "route": plan[1]["route"]}}
    verdict = _route_propositions(plan, failed, rules)
    assert verdict == {"success": False, "planned_order": False, "verified": True}

    # Even a consistent receipt and plan cannot replace the domain's marker requirement.
    weaker_plan = copy.deepcopy(plan)
    weaker_plan[1].pop("ready")
    weaker = copy.deepcopy(receipt)
    weaker["steps"][1].pop("ready")
    weaker["steps"][1]["verification"] = "url"
    assert _route_propositions(weaker_plan, weaker, rules) == {
        **dict.fromkeys(rules, True), "verified": False,
    }


@pytest.mark.parametrize("width, theme", [(320, "terminal"), (1280, "github-like")])   # each width once, each theme once
@pytest.mark.parametrize("trail,rules", [
    pytest.param("🏠 ↔ 🏮", {
        "success": {"col": "ok", "op": "==", "value": True},
        "arrival": {"col": "emojis", "op": "covers_nonempty", "value": ["🏮"]},
        "round_trip": {"col": "emojis", "op": "sequence_equals", "value": ["🏠", "🏮", "🏠"]},
        "verified": {"col": "verification", "op": "set_equals", "value": ["url+marker"]},
    }, id="osaka"),
    pytest.param("🏠 → 🏮 → 🏯 → 🏫 → 🏠", {
        "tour_completed": {"col": "ok", "op": "==", "value": True},
        "cities_and_school": {"col": "emojis", "op": "covers_nonempty", "value": ["🏮", "🏯", "🏫"]},
        "tour_order": {"col": "emojis", "op": "sequence_equals", "value": ["🏠", "🏮", "🏯", "🏫", "🏠"]},
        "all_screens": {"col": "verification", "op": "set_equals", "value": ["url+marker"]},
    }, id="osaka-nagoya-school"),
])
def test_emoji_routes_reuse_one_browser_receipt(portfolio_trail, trail, rules, width, theme):
    """Declare a route and its propositions; evaluate and replay the same browser receipt."""
    import copy

    plan, receipt, visits = portfolio_trail(trail)
    original = copy.deepcopy((plan, receipt, rules))
    verdict = _route_propositions(plan, receipt, rules)
    evidence = ROOT / "test-results" / "route-trail"
    evidence.mkdir(parents=True, exist_ok=True)
    name = "-".join(step["id"] for step in plan)
    (evidence / f"{name}-{width}-{theme}.json").write_text(json.dumps({
        "trail": trail, "width": width, "theme": theme,
        "plan": plan, "receipt": receipt, "navigations": visits,
        "propositions": rules, "verdict": verdict,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert verdict == dict.fromkeys(rules, True), receipt.get("error")
    _assert_route_replays(plan, receipt)
    assert (plan, receipt, rules) == original and visits == list(range(len(plan)))


def test_keyboard_shortcut_reaches_current_content(browser, tmp_path):
    """Tab past the shared chrome without leaving the active route or loading another tool."""
    import pysaiyanweboo as ui

    pages = load_module("project_pages", "scripts/project_pages.py")
    sample = b'<html><head><title>Editor</title></head><body><main><button>Edit</button></main></body></html>'
    front = tmp_path / 'index.html'
    front.write_bytes(pages.render_front()['index.html'])
    tools = tmp_path / 'tools.html'
    app = sample.replace(b'<head>', b'<head><meta http-equiv="Content-Security-Policy" content="default-src \'self\'">')   # 🔒 framed
    tools.write_bytes(pages.render_shell(ui, {'tools/#maps': (sample, None),
                                             'tools/slide-studio/index.html': (app, 'Ironmate')}))
    page = browser.new_page()
    try:
        for url, target in [(front.as_uri(), 'main'), (tools.as_uri() + '#maps', '#maps'),
                            (tools.as_uri() + '#slide-studio', '#slide-studio iframe')]:
            page.goto('about:blank')
            page.goto(url)
            skip = page.locator('.ui-skip-content')
            expect(skip).to_be_visible()
            if target == 'main':
                page.keyboard.press('Tab')
            else:
                # A deep link starts sequential navigation at its fragment.
                skip.focus()
            expect(skip).to_be_focused()
            page.keyboard.press('Enter')
            expect(page.locator(target)).to_be_focused()
            expect(page).to_have_url(url)
            if target == '#maps':
                expect(page.locator('#slide-studio > template')).to_have_count(1)
                page.keyboard.press('Tab')
                expect(page.get_by_role('button', name='Edit')).to_be_focused()
            elif target.endswith('iframe'):
                page.keyboard.press('Tab')
                expect(page.frame_locator(target).get_by_role('button', name='Edit')).to_be_focused()
    finally:
        page.close()



@pytest.mark.parametrize("width", [320, 1280])
def test_rich_markdown_round_trips_supplied_latex_without_changing_the_manuscript(page, width):
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#better-than-word")
    exchange = page.locator("#rich-markdown-exchange")
    if not (ROOT / ".test-deps/makimono/modules/temml.mjs").is_file():
        expect(exchange).to_have_count(0)
        pytest.skip("the deployment Temml bundle was not staged")
    edit_manuscript(page).fill("# Keep this document")
    exchange.locator("summary").click()
    tex, xml = exchange.locator("#rich-markdown-exchange-tex"), exchange.locator("#rich-markdown-exchange-mathml")
    formula = r"\frac{x_1}{2}"
    previous_manuscript = page.locator("#rich-markdown-source").input_value()
    tex.fill(formula)
    exchange.get_by_role("button", name="LaTeX → MathML", exact=True).click()
    expect(xml).to_have_value(re.compile(r'<annotation encoding="application/x-tex">'), timeout=60000)
    annotated = xml.input_value()
    tex.clear()
    exchange.get_by_role("button", name="MathML → LaTeX", exact=True).click()
    expect(tex).to_have_value(formula, timeout=60000)
    xml.fill('<math><mi>z</mi></math>')
    exchange.get_by_role("button", name="MathML → LaTeX", exact=True).click()
    expect(exchange.get_by_role("status")).to_contain_text("注釈がない", timeout=60000)
    expect(tex).to_have_value(formula)
    xml.fill(annotated.replace("<mi>x</mi>", '<mi style="color:red">x</mi>'))
    exchange.get_by_role("button", name="MathML → LaTeX", exact=True).click()
    expect(exchange.get_by_role("status")).to_contain_text("unsupported nested MathML attributes", timeout=60000)
    expect(tex).to_have_value(formula)
    expect(page.locator("#rich-markdown-source")).to_have_value(previous_manuscript)


def test_rich_markdown_html_conversion_and_text_file_open(page):
    page.set_viewport_size({"width": 1280, "height": 848})
    remote = "https://example.com/portfolio-csp-probe.png"
    routed = []

    def image_response(route):
        routed.append(route.request.url)
        route.fulfill(status=200, content_type="image/png", body=_png(1, 1, (1, 2, 3)))

    # Positive control: the same image is reachable in a scriptless sandbox
    # without the preview's CSP. Route fulfillment never contacts the network.
    page.route(remote, image_response)
    page.goto("/tools/#better-than-word")
    page.evaluate("""remote => {
        const control = document.createElement('iframe');
        control.id = 'csp-control';
        control.setAttribute('sandbox', 'allow-same-origin');
        control.srcdoc = '<img alt="control" src="' + remote + '">';
        document.body.append(control);
    }""", remote)
    control = page.frame_locator("#csp-control").locator("img")
    expect(control).to_have_js_property("naturalWidth", 1, timeout=60000)
    assert routed == [remote], routed
    page.locator("#csp-control").evaluate("node => node.remove()")
    routed.clear()
    edit_manuscript(page).fill("# CSP probe")
    frame = page.frame_locator("#rich-markdown-live")
    expect(frame.locator("h1")).to_have_text("CSP probe", timeout=PYODIDE_BOOT_TIMEOUT_MS)
    policy = frame.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content")
    assert "default-src 'none'" in policy and "img-src 'self' data: blob:" in policy
    page.locator("#rich-markdown-conversion > summary").click()
    page.locator("#rich-markdown-html-source").fill(
        '<h1>変換</h1><p><strong>本文</strong></p>'
        f'<script>parent.trapped=1</script><img src="{remote}" alt="remote">'
    )
    page.locator("#rich-markdown-html-convert").click()
    expect(frame.locator("h1")).to_have_text("変換", timeout=30000)
    expect(frame.locator("strong")).to_have_text("本文")
    expect(frame.locator('img[alt="remote"]')).to_have_attribute("src", remote)
    image = frame.locator('img[alt="remote"]')
    expect(image).to_have_js_property("complete", True, timeout=60000)
    assert image.evaluate("img => img.naturalWidth") == 0
    assert not routed, routed  # no dispatch, even though the identical control loaded
    assert page.evaluate("window.trapped === undefined")
    page.locator("#rich-markdown-file-csv").set_input_files(
        {"name": "table.csv", "mimeType": "text/csv", "buffer": "名前,値\n東京,2\n".encode()}
    )
    expect(frame.locator("table td").first).to_have_text("東京", timeout=60000)
    page.locator("#rich-markdown-file-data").set_input_files(
        {"name": "formula.toon", "mimeType": "text/plain", "buffer": b"math:\n  frac[2]: x,7"}
    )
    expect(frame.locator("mfrac mn")).to_have_text("7", timeout=60000)
    page.locator("#rich-markdown-file-code").set_input_files(
        {"name": "formula.mathml", "mimeType": "application/mathml+xml",
         "buffer": b'<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>z</mi></math>'}
    )
    expect(frame.locator("math mi")).to_have_text("z", timeout=60000)
    page.locator("#rich-markdown-file-data").set_input_files(
        {"name": "sample.graphml", "mimeType": "application/xml",
         "buffer": b'<graphml xmlns="http://graphml.graphdrawing.org/xmlns"/>'}
    )
    expect(frame.locator("article")).to_contain_text("スキーマ未検証", timeout=60000)
    expect(frame.locator("article")).to_contain_text("graphml")
    expect(frame.locator("graphml")).to_have_count(0)
    page.locator("#rich-markdown-file").set_input_files(
        {"name": "test.exe", "mimeType": "application/octet-stream", "buffer": b"not a document"}
    )
    expect(page.locator("#rich-markdown-status")).to_contain_text("未対応", timeout=60000)
    expect(frame.locator("article")).to_contain_text("graphml")



def test_front_english_help_and_chat_controls_and_empty_filter(page):
    """🌐 🈳 #834: on the English top page the ❓ manual, 💡 hints and 💬 controls read in English (日本語 brings the Japanese
    back), and a search with no match says so and offers to clear the filters."""
    page.set_viewport_size({"width": 1280, "height": 937})
    page.goto("/")
    expect(page.locator("html")).to_have_attribute("lang", "en")
    manual = page.locator("#home-manual")
    expect(manual).to_contain_text("How to use the top page")
    expect(manual).to_have_attribute("lang", "en")
    expect(page.locator("#home-hint-1")).to_contain_text("Lists the page contents")
    design = page.locator("#chat-design-choice")
    expect(design.locator("option")).to_have_text(["Standard (icons)", "Reading (text labels)",
                                                    "Investigation (evidence and verdict cards)"])
    expect(page.locator("#tools-chat-input")).to_have_attribute("placeholder", "Ask a question, or type /help for commands")
    page.locator("#tools-chrome [data-menu=settings] > summary").click()
    page.locator("select[data-lang]").select_option("ja")
    expect(page.locator("html")).to_have_attribute("lang", "ja")
    expect(manual).to_contain_text("トップと 🧰 Tools の 🏠 の使い方です。")
    expect(manual).to_have_attribute("lang", "ja")
    expect(design.locator("option").first).to_have_text("標準（アイコン）")
    page.locator("select[data-lang]").select_option("en")
    expect(design.locator("option").first).to_have_text("Standard (icons)")
    page.keyboard.press("Escape")

    page.locator("#project-filters > summary").click()
    empty = page.locator("#projects-empty")
    expect(empty).to_be_hidden()
    shelf = page.locator("#projects-shelf .ui-shelf-row")
    page.locator("#project-topic-filter").select_option("baseball")
    shelf.evaluate("e => e.scrollLeft = 300")
    page.locator("#project-topic-filter").select_option("")
    assert shelf.evaluate("e => e.scrollLeft") == 0
    page.locator("#project-search-input").fill("no-such-repository-987654321")
    expect(empty).to_be_visible()
    expect(empty).to_contain_text("No repositories match this search or topic.")
    expect(page.locator("#projects-shelf li:visible")).to_have_count(0)
    page.locator("#projects-clear").click()
    expect(empty).to_be_hidden()
    expect(page.locator("#project-search-input")).to_have_value("")
    expect(page.locator("#projects-shelf li:visible")).to_have_count(COUNT)


def test_front_table_labels_return_to_japanese_when_language_is_ja(page):
    """♿ #866: 🌐 で日本語に戻すと、英語にした設定の aria-label も日本語に戻る。"""
    page.goto("/")
    page.wait_for_selector(".ui-chrome[data-js]")
    expected = {
        '[data-chrome-switch="si"]': ("Value in SI base units", "SI 基本単位での値"),
        '[data-chrome-switch="warm"]': ("Warm up ahead", "先に温める"),
    }
    expect(page.locator('.object-part-colors[data-object-part-scope="tools-face"]')).to_have_count(0)
    for selector, (english, _japanese) in expected.items():
        expect(page.locator(selector).first).to_have_attribute("aria-label", english)
    page.locator('#tools-chrome [data-menu="settings"] > summary').click()
    specimen = page.locator("[data-ui-font-sample]")
    expect(specimen).to_have_attribute("lang", "ja")
    expect(specimen).to_have_text("あいう ABC 123")
    page.locator("#tools-chrome [data-lang]").select_option("ja")
    expect(specimen).to_have_attribute("lang", "ja")
    expect(specimen).to_have_text("あいう ABC 123")
    for selector, (_english, japanese) in expected.items():
        expect(page.locator(selector).first).to_have_attribute("aria-label", japanese)
