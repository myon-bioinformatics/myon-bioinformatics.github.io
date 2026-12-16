"""🧬 The front page in a real browser: catalog, search and topics, display modes, colour themes, AI highlights, brand.

The page is built by scripts/front_page.py; its catalog rules and notations are checked without a browser in
tests/test_site.py. These tests drive Chromium (Python Playwright, the ``browser`` dependency group) against the staged
site, the source tree plus the generated files, exactly as Pages serves it.
"""

import base64
import importlib.util
import json
import re
import shutil
import tempfile
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect
from btk import serve_static

ROOT = Path(__file__).resolve().parents[1]
MODES = ("modern", "github-like", "xml-like", "json", "markdown")
PROFILE = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
CURATED = json.loads((ROOT / "projects.json").read_text(encoding="utf-8"))
ACTIVE = [repo for repo in json.loads((ROOT / "api/repos.json").read_text(encoding="utf-8"))["repos"] if not repo.get("archived")]
# 🐙 every repository · 🌐 its Pages (api/repos.json)
LINKED = sorted({repo["url"] for repo in ACTIVE} | {repo["pages"] for repo in ACTIVE if repo.get("pages")})
COUNT = len(ACTIVE)                                     # only public, non-archived repositories are displayed
SHOWING_ALL = f"Showing all {COUNT} projects"
ONE_OF = f"Showing 1 of {COUNT} projects"
NO_MATCH = "No matching projects found."



@pytest.fixture(scope="module")
def site():
    """The staged site on a local port: (directory, origin)."""
    spec = importlib.util.spec_from_file_location("project_pages", ROOT / "scripts/project_pages.py")
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    with tempfile.TemporaryDirectory(prefix="portfolio-front-", ignore_cleanup_errors=True) as temporary:
        directory = Path(temporary)
        pages.stage(directory)
        with serve_static(directory) as origin:
            yield directory, origin


@pytest.fixture(scope="module")
def browser():
    import pysaiyanweboo as ui

    with sync_api.sync_playwright() as playwright:
        chromium = ui.launch_chromium(playwright)      # missing browsers still fail; PSWB_CHROME selects a local executable
        try:
            yield chromium
        finally:
            chromium.close()


def _png(width, height, rgb):
    """A solid-colour PNG (stdlib only) for the GIF tests."""
    import struct
    import zlib
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    rows = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


# ═══ 🎞 GIF工房 and 🎥 moving samples (PySaiyanWeBoo gif.js) ═══════════════════════════════════════════════════

def test_gif_workshop_turns_picked_images_into_one_gif(page, tmp_path):
    (tmp_path / "red.png").write_bytes(_png(64, 48, (229, 57, 53)))
    (tmp_path / "blue.png").write_bytes(_png(48, 64, (30, 136, 229)))
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.goto("/tools/#gif")
    page.wait_for_function("uiViews.current === 'gif' && document.querySelector('.ui-chrome[data-js]')")
    opens, saves = '.ui-chrome [data-menu="open"]', '.ui-chrome [data-menu="save"]'
    expect(page.locator("#gif-files")).to_be_hidden()                                           # 📂 the header takes the images, not the tool
    expect(page.locator("#gif-pointer-file")).to_be_hidden()
    page.click(opens + " > summary")
    assert page.locator(opens + " [data-chrome-io-row] label").all_text_contents() == ["🖼 画像", "👆 ポインタ画像"]
    with page.expect_file_chooser() as chooser:
        page.click(opens + ' [data-chrome-io-row] label:has-text("🖼 画像")')
    assert chooser.value.is_multiple()
    chooser.value.set_files([str(tmp_path / "red.png"), str(tmp_path / "blue.png")])
    page.check("#gif-names")
    page.click("#gif-make")
    expect(page.locator("#gif-status")).to_contain_text("✅ 2枚")
    assert page.locator("#gif-save").get_attribute("href").startswith("blob:")
    expect(page.locator("#gif-save")).to_be_hidden()                                            # 💾 and the header saves it, once there is one
    page.click(saves + " > summary")
    expect(page.locator(saves + " [data-chrome-io-row] a")).to_have_text(["🎞 GIF"])
    with page.expect_download() as download:
        page.click(saves + " [data-chrome-io-row] a")
    assert Path(download.value.path()).read_bytes()[:6] == b"GIF89a" and download.value.suggested_filename.endswith(".gif")
    head = page.evaluate("async () => [...new Uint8Array(await (await fetch(document.getElementById('gif-preview').src)).arrayBuffer()).slice(0, 6)]")
    assert bytes(head) == b"GIF89a"
    assert all(url.startswith(page.url.split("/tools/")[0]) or url.startswith("blob:") for url in requests)   # nothing leaves the site


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_guide_demo_gallery_scrolls_every_registered_demo_without_tabs(site, page, width, theme):
    from scripts import front_page
    import pysaiyanweboo as ui
    pins = [json.loads(line) for line in (ROOT / "docs/guide-demos.jsonl").read_text().splitlines()]
    projects = [{"name": repo["name"], "pages": repo["pages"]} for repo in ACTIVE if repo.get("pages")]
    rows = [
        {"repository": pin["repository"], "revision": pin["revision"],
         "label": f'{pin["repository"]} demo {i}', "file": f'media/guide-demos/{pin["repository"].lower()}/{i:02d}.gif'}
        for pin in pins for i in range(1, pin["count"] + 1)
    ]
    gallery = front_page.guide_demo_gallery(ui, projects, rows)
    preview = site[0] / "guide-demo-preview.html"
    gif = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
    page.route("**/media/guide-demos/**", lambda route: route.fulfill(body=gif, content_type="image/gif"))
    page.set_viewport_size({"width": width, "height": 800})
    try:
        preview.write_text(ui.render_document(title="GIF demos", theme=theme, trusted_html=gallery,
                                             css=ui.core_css(theme) + front_page.STYLE), encoding="utf-8")
        page.goto(site[1] + "/guide-demo-preview.html")
        scope = page.locator("#guide-demos")
        shelf = scope.locator("#guide-demo-cartridges")
        expect(shelf.locator("img")).to_have_count(len(rows))
        expect(scope.locator("[data-ui-tabs], .ui-tab-input")).to_have_count(0)
        assert shelf.locator("img").evaluate_all("images => images.map(img => img.alt)") == [row["label"] for row in rows]
        assert shelf.evaluate("el => el.scrollWidth > el.clientWidth")
        for pin in pins:
            last = shelf.locator(f'img[alt="{pin["repository"]} demo {pin["count"]}"]').locator("..")
            last.focus()
            expect(last).to_be_in_viewport()
            assert last.get_attribute("href") == next(p["pages"] for p in projects if p["name"] == pin["repository"])
        assert shelf.evaluate("el => el.scrollLeft > 0")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    finally:
        preview.unlink(missing_ok=True)


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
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
    article = page.locator("#rich-markdown-document")
    expect(article).to_be_visible()
    expect(page).to_have_title("📝 Better than Word")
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
    for selector in ("table", ".ascii-artist-checklist", ".dragowing-figure img", ".ui-card", "math"):
        assert article.locator(selector).count(), selector
    for fence in ("ascii-figure", "dragowing-figure", "mathml", "toon"):
        assert not article.locator(f"code.language-{fence}").count(), fence
    images = article.locator(".dragowing-figure img")
    page.wait_for_function("""() => [...document.querySelectorAll('#rich-markdown-document .dragowing-figure img')]
      .every(img => img.complete && img.naturalWidth > 0)""")
    long_label = "申請状態ABC123長い日本語ラベル"
    found_label = False
    illustrations = {}
    for image in images.all():
        geometry = image.evaluate("""img => ({width: img.getBoundingClientRect().width, native: img.naturalWidth,
          card: img.closest('.ui-montage .ui-card')?.getBoundingClientRect().width ?? null})""")
        if geometry["card"] is None:   # a figure on its own keeps its native size and scrolls sideways
            assert geometry["width"] == pytest.approx(geometry["native"], abs=1), geometry
        else:                          # 🗂 a figure in a montage shrinks to its card instead
            assert 0 < geometry["width"] <= min(geometry["native"], geometry["card"]) + 1, geometry
        svg = ET.fromstring(base64.b64decode(image.get_attribute("src").partition(",")[2]))
        for node in svg.iter("{http://www.w3.org/2000/svg}text"):
            if "".join(node.itertext()) == long_label:
                found_label = True
                assert float(node.attrib["font-size"]) >= 12
        texts = [node for node in svg.iter("{http://www.w3.org/2000/svg}text") if "".join(node.itertext()).strip()]
        labels = ["".join(node.itertext()) for node in texts]
        circles = list(svg.iter("{http://www.w3.org/2000/svg}circle"))
        paths = list(svg.iter("{http://www.w3.org/2000/svg}path"))
        if "OLNM：共通操作窓口" in labels:
            name = "hub"
            assert labels == ["OLNM：共通操作窓口"]  # no center label colliding with the spokes
            assert len(circles) == 31 and len(paths) == 30
        elif {"変更前", "変更後"}.issubset(labels):
            name = "correspondence"
            assert labels == ["A", "B", "B", "A", "変更前", "変更後"]
            assert [node.get("fill") for node in circles] == ["#16a34a", "#2563eb", "#2563eb", "#16a34a"]
            assert [edge.get("stroke") for edge in paths] == ["#16a34a", "#2563eb"]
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
    assert cards.locator("h3").all_text_contents() == ["分数", "上下添字", "長い数式", "行列"]
    assert cards.locator("math").count() == 4
    # 🎨🧮 Code and TeX are drawn at build time by Shiki and Temml through MAKIMONO when this build has them
    # (.test-deps/makimono/modules, ``pipelines/pages-browser-modules.toml``); otherwise both stay code blocks.
    summoned = (ROOT / ".test-deps/makimono/modules/shiki.mjs").is_file()
    assert article.locator("math").count() == 6 + summoned  # five MathML fences, a TOON fraction and optional TeX
    toon_math = article.locator("math").first.locator("mfrac")
    expect(toon_math.locator("mi")).to_have_text("x")
    expect(toon_math.locator("mn")).to_have_text("2")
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
    menu = '.ui-chrome [data-menu="clip"]'                                 # 📋 the side's clipboard copies the draft as it is now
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
    article.screenshot(path=str(evidence / f"{width}-{theme}.png"))


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_rich_markdown_presets_keep_blocks_and_styles_in_the_safe_preview(page, width, theme):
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
    notes = page.locator('#tools-chrome [data-chrome-choice="note"] option')
    expect(page.locator("#rich-markdown-document")).to_be_visible()
    expect(box).to_be_hidden()
    gathers = [path for path, _ in rich.preset_entries() if rich.GATHER.search((ROOT / path).read_text(encoding="utf-8"))]
    assert notes.evaluate_all("nodes => nodes.map(node => ['docs/' + node.value + '.md', node.textContent])") == [
        list(row) for row in rich.preset_entries() if row[0] not in gathers]
    assert not any(url.endswith("/rich-markdown/python.json") for url in requests)
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    frame = page.frame_locator("#rich-markdown-live")
    article = frame.locator("#rich-markdown-document")
    config = json.loads(page.locator("#rich-markdown-config").text_content())
    fragments = config["preset_fragments"] | {
        rich.SOURCE: page.locator("#rich-markdown-document").inner_html()}
    documents = rich.preset_documents()                              # 🧲 the handbook opens gathered
    for path, _ in rich.preset_entries():
        if path not in fragments:                                    # 🗂️ the whole site is drawn by the room: its own test
            continue
        source = documents[path]
        expected = page.evaluate("""html => {
            const template = document.createElement('template');
            template.innerHTML = html; return template.innerHTML;
        }""", fragments[path])
        open_document(page, path)
        expect(box).to_have_value(source)
        expect(article).to_have_js_property("innerHTML", expected, timeout=180000)
        expect(frame.locator("body")).to_have_attribute("data-ui-theme", theme)
        expect(article.locator(".ui-params")).to_have_count(0)
        expect(article.locator("code.language-pswb-blocks")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), path
        assert article.evaluate("e => e.ownerDocument.documentElement.scrollWidth <= e.ownerDocument.documentElement.clientWidth + 1"), path
        if path in tables:
            # The notes' conditions are fixed Markdown tables, not sliders.
            assert article.locator("table").count() >= 2, path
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


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_spring_launch_figures_keep_native_labels_and_local_scroll(page, site, spring_launch_fragment, width, theme):
    """Render real spring data through the existing rich Markdown panel in Chromium."""
    import html

    from btklib.platform_adapter import contains_box, layout_checkpoint
    from btklib.svg_text import observe_svg_text
    from tools import rich_markdown as rich

    markdown, fragment = spring_launch_fragment
    # The normal build's existing panel/CSS, with additional reviewed input
    # only in this test response. Nothing is published or added to the site.
    shell = (site[0] / "tools/index.html").read_text(encoding="utf-8")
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
    for figure, labels in zip(figures.all(), expected_labels):
        figure.scroll_into_view_if_needed()
        image = figure.locator("img")
        page.wait_for_function("img => img.complete && img.naturalWidth > 0",
                               arg=image.element_handle())
        geometry = figure.evaluate("""e => {
            const img = e.querySelector('img'), outer = e.getBoundingClientRect();
            e.scrollLeft = 0;
            const clipLeft = outer.left + e.clientLeft, clipRight = clipLeft + e.clientWidth;
            const left = img.getBoundingClientRect().left;
            const extent = e.scrollWidth - e.clientWidth;
            e.scrollLeft = extent;
            const moved = e.scrollLeft, right = img.getBoundingClientRect().right;
            e.scrollLeft = 0;
            return {outer:outer.toJSON(), native:img.naturalWidth, shown:img.getBoundingClientRect().width,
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
        # The embedded image has native dimensions in all four combinations.
        # Inspect its exact intrinsic SVG once, using BTK's SVG text and layout
        # observers rather than rebuilding the drawing or guessing text sizes.
        if width == 1280 and theme == "github-like":
            svg_page = page.context.new_page()
            try:
                svg_page.goto(image.get_attribute("src"))
                selectors = svg_page.locator("svg > text").evaluate_all(
                    "(elements, labels) => elements.flatMap((e,i) => labels.includes(e.textContent) ? ['svg > text:nth-of-type('+(i+1)+')'] : [])",
                    list(labels))
                assert len(selectors) == len(labels), selectors
                receipt = observe_svg_text(svg_page.locator(", ".join(selectors)),
                                           background_selector=":scope > rect:first-child",
                                           background_kind="svg_rect",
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
    section.screenshot(path=str(evidence / f"spring-launch-{width}-{theme}.png"))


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
    page.keyboard.press("Escape")
    expect(manual).not_to_be_visible()
    tip.click()
    expect(page.locator("#better-than-word-hint-1")).to_be_visible()
    page.keyboard.press("Escape")
    assert not errors, errors


@pytest.mark.parametrize("width", [320, 1280])
def test_paged_html_manual_steps_are_selectable_without_chat(page, width):
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    page.locator('.ui-chrome [data-menu="help"] > summary').click()
    guide = page.locator("#better-than-word-manual .aa-guide")
    steps = guide.get_by_role("radio")
    panels = guide.locator(":scope > section")
    expect(steps).to_have_count(3)
    expect(panels.nth(0)).to_be_visible()
    expect(panels.nth(1)).to_be_hidden()
    steps.nth(1).click()
    expect(panels.nth(1)).to_contain_text("HTML（---で改ページ）")
    expect(panels.nth(0)).to_be_hidden()
    boxes = panels.nth(1).locator(":scope > div").evaluate_all(
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
    figure, note = boxes
    if width == 320:
        assert note[1] >= figure[3]
    else:
        assert note[0] >= figure[2]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    steps.nth(1).press("ArrowRight")
    expect(steps.nth(2)).to_be_checked()
    expect(panels.nth(2)).to_contain_text("markdown-pages.html")
    expect(panels.nth(1)).to_be_hidden()
    page.emulate_media(media="print")
    for panel in panels.all():
        expect(panel).to_be_visible()


@pytest.mark.parametrize("tool", ["top", "home", *re.findall(r"^  ([a-z-]+),docs/[a-z-]+\.md,", (ROOT / "docs/intro.md").read_text(encoding="utf-8"), re.M)])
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
    if tool in ("slide-studio", "heatmap"):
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
    view = page.frame_locator(f"#{tool} iframe.ui-view-frame") if page.locator(f"#{tool} iframe.ui-view-frame").count() else page
    targets = view.locator(f"#{'home' if tool == 'top' else tool}-hint [data-ui-coach-target]").evaluate_all(
        "steps => steps.map(step => [step.dataset.uiCoachTarget, !!step.ownerDocument.querySelector(step.dataset.uiCoachTarget)])")
    assert targets and all(found for _, found in targets), targets
    assert not errors, errors


@pytest.mark.parametrize("width", (320, 1280))
def test_rich_markdown_headings_of_the_build_are_listed_by_the_side(page, width):
    """☰ The build's document carries no 目次 of its own: the side's ☰ lists its h2–h4 headings, and a row brings its heading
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
    them), ☰ lists its h2–h4 and leads to them, only same-document links work there, and what 💾 keeps is the Markdown typed."""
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
    expect(live).to_be_visible(timeout=180000)                     # 🐍 the room starts on the first keystroke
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
    page.click('.ui-chrome [data-menu="spots"] > summary')            # ☰ lists the typed h2–h4 too, read again as it opens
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
    expect(live).to_be_visible(timeout=180000)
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
    before = live.evaluate("f => [f.contentDocument.documentElement.scrollTop, f.contentDocument.body.scrollTop]")
    for probe in ("wrapper-link", "raw-link"):
        frame.locator("#" + probe).dispatch_event("click")
        assert live.evaluate("f => [f.contentDocument.documentElement.scrollTop, f.contentDocument.body.scrollTop]") == before
        assert live.evaluate("f => f.contentDocument.location.href") == "about:srcdoc"
    assert not errors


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
    layer = page.locator("#rich-markdown-layer")
    layer.select_option("paged")
    preview = live.locator("section.markdown-page")
    expect(preview).to_have_count(3)
    expect(preview.first.locator("pre code")).to_have_text("---")
    expect(preview.nth(1)).to_be_empty()
    expect(preview.last.locator(".dragowing-figure img")).to_be_visible()
    expect(source).to_have_value(manuscript)
    edited = manuscript + "\n---\n\n## 追記\n"
    source.fill(edited)
    expect(preview).to_have_count(4)
    expect(preview.last.locator("h2")).to_have_text("追記")
    layer.select_option("")
    expect(live.locator("hr")).to_have_count(3)
    expect(preview).to_have_count(0)
    expect(source).to_have_value(edited)

    exported = page.context.new_page()
    try:
        exported.set_viewport_size({"width": width, "height": 848})
        exported.goto(target.as_uri())
        sections = exported.locator("section.markdown-page")
        expect(sections).to_have_count(3)
        expect(sections.nth(0).locator("math mfrac")).to_be_visible()
        expect(sections.nth(0).locator("pre code")).to_have_text("---")
        expect(sections.nth(1)).to_be_empty()
        chart = sections.nth(2).locator(".dragowing-figure img")
        expect(chart).to_be_visible()
        assert chart.evaluate("img => img.naturalWidth") > 0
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
    source = "# 連結\n\n```toon\n" + rich._toon_codec().dumps({"gif-chain": args}) + "\n```\n"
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
    assert strip.locator("li span").all_text_contents() == [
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


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_pocket_axis_and_frames_are_visible_by_experiment(page, width, theme):
    from btklib.platform_adapter import horizontal_scroll_checkpoint

    page.set_viewport_size({"width": width, "height": 850})
    page.goto("/tools/#simulation")
    choose(page, COLOURS, theme)
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    pocket = page.locator("#simulation")
    groups = pocket.locator(".ffss-experiment")
    expect(groups).to_have_count(6)
    expect(pocket.locator("[data-ui-tabs]")).to_have_count(0)
    first = groups.first
    expect(first.locator(".ffss-view-label")).to_have_text(["モデル進行座標", "計算ステップ", "状態と移送"])
    for label in ("モデル進行座標", "計算ステップ", "状態と移送"):
        is_state = label == "状態と移送"
        view = first.locator(".ffss-state" if is_state else ".ffss-axis").filter(
            has=page.locator(".ffss-view-label").get_by_text(label, exact=True))
        expect(view).to_be_visible()
        strip = view.locator(".aa-term-frames" if is_state else ".dw-read").first
        strip.scroll_into_view_if_needed()
        receipt = horizontal_scroll_checkpoint(strip, require_scroll=True)
        assert receipt["ok"], receipt
        items = strip.locator("pre" if is_state else "li")
        if not is_state:
            expect(view).to_contain_text("薬の量（モデル量）")
            cursor = view.locator(".dw-cursor")
            start = cursor.evaluate("e => e.offsetLeft")
        strip.press("ArrowRight")
        expect(items.nth(1)).to_be_in_viewport(ratio=0.9)
        strip.press("ArrowLeft")
        expect(items.first).to_be_in_viewport(ratio=0.9)
        items.last.scroll_into_view_if_needed()
        expect(items.last).to_be_in_viewport()
        expect(items.last).to_contain_text("血液" if is_state else label + " 24")
        if not is_state:
            page.wait_for_function("([e, x]) => e.offsetLeft > x", arg=[cursor.element_handle(), start], timeout=3000)
    heat = groups.nth(2)
    expect(heat.locator(".ffss-axis .ffss-view-label")).to_have_text(["暖かい部屋の熱量", "モデル進行座標", "計算ステップ"])
    for label, value in (("暖かい部屋の熱量", "暖かい部屋の熱量 (kJ) 100"),
                         ("モデル進行座標", "モデル進行座標 24"), ("計算ステップ", "計算ステップ 24")):
        axis = heat.locator(".ffss-axis").filter(has=page.locator(".ffss-view-label").get_by_text(label, exact=True))
        expect(axis.locator(".dw-read li").last).to_contain_text(value)
    expect(heat.locator(".ffss-axis").first.locator(".dw-read li").last).to_contain_text("窓を閉める 0")
    # Navigate by experiment, not by the repeated headings for the plot axes.
    late_name = "🔌 コンデンサの放電と一次の緩和"
    late_heading = pocket.get_by_role("heading", level=2, name=late_name, exact=True)
    spots = page.locator('.ui-chrome [data-menu="spots"]')
    spots.locator("summary").click()
    rows = spots.locator("li[data-here] a[data-head]")
    expect(rows.filter(has_text="計算ステップ")).to_have_count(0)
    expect(rows.filter(has_text="状態と移送")).to_have_count(0)
    spots.get_by_role("link", name=late_name, exact=True).click()
    expect(late_heading).to_be_in_viewport()
    assert page.evaluate("uiViews.current") == "simulation"
    late = groups.last
    expect(late.locator(".ffss-axis").first).to_be_visible()
    expect(late.locator(".ffss-state")).to_be_visible()
    comparison = late.get_by_role("table").filter(has_text="計算ステップ")
    expect(comparison.get_by_role("cell", name="RC = 8", exact=True)).to_have_count(3)
    assert comparison.bounding_box()["y"] < late.locator(".ffss-state").bounding_box()["y"]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def test_rich_markdown_draws_an_edited_ffss_circuit_in_the_preview_and_the_paged_html(page, tmp_path):
    """🪄 An edited `ffss:` TOON block is computed by FFSS in the Pyodide room and drawn by DRAgoWing, in the live preview
    and in the 💾 paged HTML alike, with its 🖥️ terminal stepped by hand in both; the frames go to
    test-results/rich-markdown/rich-markdown-ffss-<UTC>.gif."""
    import pysaiyanweboo as ui

    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": 640, "height": 800})
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    note = (ROOT / "docs/first-order-relaxation.md").read_text(encoding="utf-8")
    fence = re.search(r"^```toon\nffss:\n.*?^```$", note, re.M | re.S).group(0)
    edited = fence.replace("RC = 8", "RC = 8（編集）").replace("t_end: 10", "t_end: 12")
    assert edited != fence
    manuscript = "# 放電の回路（編集）\n\n" + edited + "\n\n---\n\n## 次のページ\n"
    source = edit_manuscript(page)
    source.fill(manuscript)
    live = page.frame_locator("#rich-markdown-live")
    def expect_edited_circuit_tables(scope):
        # The same condition appears once in the summary and once per checkpoint.
        # Identify the tables by their headers, not by a positional/global cell.
        summary = scope.get_by_role("table").filter(has_text="総量の誤差（整数単位）")
        label = "RC = 8（編集）"
        expect(summary.get_by_role("cell", name=label, exact=True)).to_be_visible(timeout=180000)
        comparison = scope.get_by_role("table").filter(has_text="計算ステップ")
        rows = comparison.get_by_role("row").filter(has_text=label)
        expect(rows).to_have_count(3)
        expect(rows.locator("td:first-child")).to_have_text(["1", "2", "10"])

    expect_edited_circuit_tables(live)  # edited manuscript, not the build's cache
    chart = live.locator(".dragowing-figure img")
    expect(chart).to_have_count(1)
    assert chart.evaluate("img => img.complete && img.naturalWidth > 0")
    expect(live.locator("th", has_text="総量の誤差")).to_be_visible()
    expect(live.locator("th", has_text="最終観測値・残留電荷 (µC)")).to_be_visible()
    expect(live.locator(".dw-read li").last).to_contain_text("経過時間 (ms) 12000")
    expect(live.locator("code.language-toon")).to_have_count(0)
    frames = [(page.screenshot(), "✍️ 編集した ffss ブロック → プレビュー", True)]
    edited_case = live.locator("figure.aa-term", has_text="RC = 8（編集）")         # 🖥️ every tank and link, stepped by hand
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
        figure = sections.nth(0).locator(".dragowing-figure img")
        expect(figure).to_be_visible()
        assert figure.evaluate("img => img.naturalWidth") > 0
        expect_edited_circuit_tables(sections.nth(0))
        expect(sections.nth(0).locator("th", has_text="最終観測値・残留電荷 (µC)")).to_be_visible()
        expect(sections.nth(0).locator(".dw-read li").last).to_contain_text("経過時間 (ms) 12000")
        assert exported.locator("code.language-toon").count() == 0
        frames.append((exported.screenshot(), "💾 HTML（---で改ページ）にも同じ図", True))
        saved_case = sections.nth(0).locator("figure.aa-term", has_text="RC = 8（編集）")
        scroll_to_final_frame(saved_case)
        frames.append((exported.screenshot(), "🖥️ 💾 HTML でもスクリプトなしでコマ送り", True))
        encoder = page.context.new_page()
        encoder.set_content(ui.gif_recorder_document())
        encoder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 640, "height": 800, "caption": 32})
        encoder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption, "ok": ok,
                                                      "delay": 1200} for png, caption, ok in frames])
        gif = base64.b64decode(encoder.evaluate("() => rec.encodeBase64({})")["gif"])
        encoder.close()
    finally:
        exported.close()
    target = ui.gif_targets(ROOT / "test-results" / "better-than-word", ["rich-markdown-ffss"], run_details=["timestamp"])
    target["rich-markdown-ffss"].write_bytes(gif)
    # Fresh manuscript: exact updates, not time / unit-label substitution.
    turn = edited.replace("quantity: time\n    label: 経過時間\n    unit: ms\n    scale: 1000",
                          "quantity: step\n    label: 経過ターン\n    unit: ターン").replace("dt: 1", "dt: 0.5")
    assert turn != edited
    source.fill("# ターン制の回路\n\n" + turn)
    expect(live.locator(".dw-read li").last).to_contain_text("経過ターン (ターン) 24", timeout=180000)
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
    cam = ui.GifCamera(page)
    # The published sample is checked against the canonical source by test_site.
    # Require the same rendered components when editing and reopening that sample.
    article = page.locator("#rich-markdown-document")
    counts = {selector: article.locator(selector).count() for selector in (
        ".ascii-artist-checklist", ".dragowing-figure img", ".ascii-artist-grid",
        ".ascii-artist-card-diagram", ".ui-card", "math")}
    assert all(counts.values()), counts
    counts["math"] += 1
    counts["code.language-dragowing-figure"] = 1
    typed = (box.input_value() + "\n## 追記 **太字**\n\n<div id=\"trap\" onclick=\"parent.trapped = 1\">raw</div>\n\n"
             "[外へ](https://example.com/)\n\n```mathml\n<math><mi>z</mi></math>\n```\n\n```dragowing-figure\n{half typed\n```\n")
    box.fill(typed)
    expect(live).to_be_visible(timeout=180000)                    # 🐍 the room starts on the first keystroke
    frame = page.frame_locator("#rich-markdown-live")
    expect(frame.locator("h2", has_text="追記").locator("strong")).to_have_text("太字")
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
        "📽 PowerPoint", "📊 Excel"]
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
    target = ui.gif_targets(ROOT / "test-results" / "better-than-word", ["rich-markdown-document"], run_details=["timestamp"])
    target["rich-markdown-document"].write_bytes(ui.encode_gif(cam.shots, width=392))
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
    spec = importlib.util.spec_from_file_location("project_pages_samples", ROOT / "scripts/project_pages.py")
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    lines = pages.record_samples(tmp_path, {"Portfolio": site[1] + "/index.html", "Gone": site[1] + "/no-such-page/",
                                            "tools/gif": site[1] + "/tools/#gif", "tools/maps": site[1] + "/tools/#maps",
                                            "tools/new": site[1] + "/tools/not-published-yet/"},
                                 browser=browser, captions={"tools/gif": "🎞 GIF工房", "tools/new": "🆕 新しい道具"},
                                 stand_ins={"tools/new": pages.sample_stand_in("🆕 新しい道具")})
    gif = (tmp_path / "media/pages/portfolio.gif").read_bytes()
    assert gif[:6] == b"GIF89a" and lines[0].startswith("🎥 Portfolio: 2 frames")
    assert lines[1] == "⏸ Gone: RuntimeError: HTTP 404"                                   # an error page is not a sample
    assert (tmp_path / "media/pages/tools/gif.gif").read_bytes()[:6] == b"GIF89a" and lines[2].startswith("🎥 tools/gif: ")   # 🧰 a Tools card's page
    # 🧰 the next card lives on the same page under another #: it is opened afresh, not taken for a page that did not answer
    assert lines[3].startswith("🎥 tools/maps: "), lines[3]
    assert (tmp_path / "media/pages/tools/maps.gif").read_bytes() != (tmp_path / "media/pages/tools/gif.gif").read_bytes()
    assert re.fullmatch(r"⏸ tools/new: RuntimeError: HTTP 404 · 🖼 \d+ KiB", lines[4])     # 🖼 a Tools card is never left without a picture
    assert (tmp_path / "media/pages/tools/new.gif").read_bytes()[:6] == b"GIF89a" and not (tmp_path / "media/pages/gone.gif").exists()
    assert pages.recorded_samples(tmp_path) == {"portfolio", "tools/gif", "tools/maps", "tools/new"}
    # 🪐 a card of several pages: a frame per page, and 🙂 a world's first question is tapped away so the picture is the place
    places = {"tools/worlds": [site[1] + "/tools/#world", site[1] + "/tools/#tokyo", site[1] + "/tools/#paris"]}
    asked = pages.record_samples(tmp_path, places, browser=browser)
    question = (tmp_path / "media/pages/tools/worlds.gif").read_bytes()
    walked = pages.record_samples(tmp_path, places, browser=browser, taps={"tools/worlds": next(card["tap"] for card in pages._front_module().PORTAL if card["id"] == "worlds")})
    assert asked[0].startswith("🎥 tools/worlds: 3 frames") and walked[0].startswith("🎥 tools/worlds: 3 frames")
    assert (tmp_path / "media/pages/tools/worlds.gif").read_bytes() != question


def test_parallel_samples_keep_order_and_failure_isolation(site, tmp_path):
    spec = importlib.util.spec_from_file_location("project_pages_parallel_samples", ROOT / "scripts/project_pages.py")
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    urls = {"First": site[1] + "/index.html",
            "Missing": site[1] + "/no-such-page/",
            "tools/gif": site[1] + "/tools/#gif"}
    # Exercise the production path: each worker launches its own browser.
    lines = pages.record_samples(tmp_path, urls, workers=2)
    assert lines[0].startswith("🎥 First: ")
    assert lines[1] == "⏸ Missing: RuntimeError: HTTP 404"
    assert lines[2].startswith("🎥 tools/gif: ")
    assert (tmp_path / "media/pages/first.gif").read_bytes()[:6] == b"GIF89a"
    assert (tmp_path / "media/pages/tools/gif.gif").read_bytes()[:6] == b"GIF89a"
    assert not (tmp_path / "media/pages/missing.gif").exists()
    assert pages.recorded_samples(tmp_path) == {"first", "tools/gif"}


def test_a_tools_card_picture_opens_the_tool_and_the_weekly_note_draws_its_bars_with_a_gif(site, browser, page):
    """🎥 A 🧰 Tools card's moving sample is a link to the tool, and 🗓️ the weekly note (docs/weekly-view.md) draws its table's numbers
    as bars. Frames go to test-results/front-page/front-page-tools-sample-weekly-bars-<UTC>.gif."""
    spec = importlib.util.spec_from_file_location("project_pages_tools_samples", ROOT / "scripts/project_pages.py")
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    import pysaiyanweboo as ui
    copy = site[0] / "with-samples.html"
    try:
        lines = pages.record_samples(site[0], {"tools/gif": site[1] + "/tools/#gif"}, browser=browser, captions={"tools/gif": "🎞 GIF工房"})
        assert lines[0].startswith("🎥 tools/gif: ")
        copy.write_bytes(pages.render_front(ROOT, pages.recorded_samples(site[0]))["index.html"])   # the front page as the deploy builds it
        page.set_viewport_size({"width": 560, "height": 480})
        page.goto("/with-samples.html")
        picture = page.locator('.portal-card a.project-sample[href="./tools/#gif"] img')
        expect(page.locator(".portal-card a.project-sample")).to_have_count(1)                  # only what was recorded
        expect(page.locator(".portal-card", has=page.locator('a.project-sample[href="./tools/#gif"]')).locator("a")).to_have_count(1)   # one page: the picture, no words
        picture.scroll_into_view_if_needed()
        page.wait_for_function("img => img.complete && img.naturalWidth === 240 && img.naturalHeight === 456", arg=picture.element_handle())
        cam = ui.GifCamera(page)
        cam.hold(1200)
        picture.click()                                                                         # 🎥 the picture is the way in
        page.wait_for_url(site[1] + "/tools/#gif")
        expect(page.locator("#gif-make")).to_be_visible()                                       # its file input is the header's 📂 now
        cam.hold(900)
        page.go_back()
        page.locator("#weekly table").first.scroll_into_view_if_needed()
        counts = [int(text) for text in page.locator("#weekly table").first.locator("td.document-number").all_text_contents()]
        assert len(counts) == 7 and sum(counts) == int(re.search(r"PR は (\d+) 本", page.locator("#weekly").text_content())[1])   # a day a row
        page.wait_for_function("""(counts) => [...document.querySelector('#weekly table').querySelectorAll('td.document-number')].every((cell, at) => {
            const track = cell.querySelector('.skill-bar-track').getBoundingClientRect(), bar = cell.querySelector('.skill-bar-fill').getBoundingClientRect();
            return track.width >= 96 && track.height % 8 === 0 && Math.abs(bar.width / track.width - counts[at] / Math.max(...counts)) < 0.02; })""", arg=counts)
        # A reserved scrollbar gutter may leave a negative difference; only
        # positive overflow means content extends beyond the viewport.
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
        cam.hold(1200)
        gif = ui.encode_gif(cam.shots, width=392)
    finally:
        copy.unlink(missing_ok=True)
        shutil.rmtree(site[0] / "media/pages", ignore_errors=True)
    assert gif[:6] == b"GIF89a"
    target = ui.gif_targets(ROOT / "test-results" / "front-page", ["front-page-tools-sample-weekly-bars"], run_details=["timestamp"])
    target["front-page-tools-sample-weekly-bars"].write_bytes(gif)


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_weekly_tables_wrap_long_labels_without_horizontal_overflow(page, width, theme):
    """Real Markdown tables fit alongside their numeric bars, including a stable gutter."""
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
    tables = page.locator("#weekly table").evaluate_all("""tables => tables.map(table => {
        const box = table.getBoundingClientRect(), parent = table.parentElement.getBoundingClientRect();
        return {left:box.left, right:box.right, parentLeft:parent.left, parentRight:parent.right,
                labels:[...table.querySelectorAll('td:first-child')].map(cell => cell.textContent)};
    })""")
    assert tables and all(table["labels"] for table in tables)
    for table in tables:
        assert table["left"] >= table["parentLeft"] - 1, table
        assert table["right"] <= table["parentRight"] + 1, table
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

    # A real overflow remains detectable; the gutter correction must not mask it.
    page.evaluate("""() => {
        const wide = document.createElement('div'); wide.id = 'intentional-overflow';
        wide.style.cssText = 'width:10000px;height:1px'; document.body.append(wide);
    }""")
    assert page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
    page.locator("#intentional-overflow").evaluate("e => e.remove()")


def test_a_tool_page_is_its_manuscript_around_the_app_and_the_handbook_says_which_with_a_gif(page):
    """📗 A 🧰 tool's page is its manuscript (docs/tool-<id>.md): the prose above its ``app:`` fence stands above the working
    app and the prose below it under the app; 📗 書き方の手引き lists that manuscript beside the page it makes. Frames go to
    test-results/tools/tools-manuscript-around-app-and-handbook-<UTC>.gif."""
    import pysaiyanweboo as ui
    page.set_viewport_size({"width": 560, "height": 720})
    cam = ui.GifCamera(page)
    page.goto("/tools/#gif")
    above = page.locator('.tool-manuscript[data-manuscript="docs/tool-gif.md"][data-at="top"]')
    expect(above).to_contain_text("端末の中だけで作り")
    expect(page.locator("#gif-make")).to_be_visible()
    assert above.evaluate("(text) => !!(text.compareDocumentPosition(document.getElementById('gif-make')) & Node.DOCUMENT_POSITION_FOLLOWING)")
    cam.hold(1200)
    page.goto("/tools/#chat")
    words = page.locator('.tool-manuscript[data-manuscript="docs/tool-chat.md"]')
    expect(words).to_have_count(2)
    expect(words.nth(0)).to_have_attribute("data-at", "top")
    expect(words.nth(1)).to_have_attribute("data-at", "bottom")
    expect(words.nth(1)).to_contain_text("docs/chat.md")
    words.nth(1).scroll_into_view_if_needed()
    cam.hold(1200)
    page.goto("/tools/#handbook")
    expect(page.get_by_role("heading", name="🗺️ どこを直すと何が変わるか")).to_be_visible()
    row = page.locator("#handbook table tr", has=page.locator("td", has_text="🧰 道具：🎞 GIF工房"))
    expect(row).to_contain_text("docs/tool-gif.md")
    expect(row).to_contain_text("道具（app:）の上と下に文章")
    row.scroll_into_view_if_needed()
    cam.hold(1200)
    assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
    gif = ui.encode_gif(cam.shots, width=392)
    assert gif[:6] == b"GIF89a"
    target = ui.gif_targets(ROOT / "test-results" / "tools", ["tools-manuscript-around-app-and-handbook"], run_details=["timestamp"])
    target["tools-manuscript-around-app-and-handbook"].write_bytes(gif)


def test_better_than_word_opens_and_saves_the_same_formats_and_shows_its_layers_with_a_gif(page):
    """📝 Better than Word: 📂 and 💾 list the same formats in the same order (🧬 Base64 among them; 💾 adds PowerPoint and Excel),
    its own inputs are out of sight, its Base64 saved through 💾 opens back through 📂 as the same manuscript, and 🔍 中間データ by
    the tabs shows the page's layers in the page's place. 📗 書き方の手引き is the other tab of the same group. Frames go to
    test-results/tools/tools-better-than-word-formats-and-layers-<UTC>.gif."""
    import pysaiyanweboo as ui
    from tools import rich_markdown as rich
    page.set_viewport_size({"width": 640, "height": 800})
    opens, saves, errors = '.ui-chrome [data-menu="open"]', '.ui-chrome [data-menu="save"]', []
    page.on("pageerror", lambda error: errors.append(str(error)))
    source = "# 巻物\n\nheader gave this file, see [the guide](#guide).\n\n## guide\n"
    page.goto("/tools/#better-than-word")
    page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
    cam = ui.GifCamera(page)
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
    layer, view = page.locator("#rich-markdown-layer"), page.locator("#rich-markdown-layer-view")      # 🔍 by the tabs
    assert layer.locator("option").all_text_contents() == list(rich.LAYERS.values())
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
    page.goto("/tools/#handbook")                                                                       # 📗 the other tab of the group
    page.wait_for_function("uiViews.current === 'handbook'")
    cam.hold(700)
    assert errors == []
    gif = ui.encode_gif(cam.shots, width=392)
    assert gif[:6] == b"GIF89a"
    target = ui.gif_targets(ROOT / "test-results" / "tools", ["tools-better-than-word-formats-and-layers"], run_details=["timestamp"])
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
    cam = ui.GifCamera(page)
    menu = page.locator('#tools-chrome [data-menu="open"]')
    menu.locator("> summary").click()
    cam.hold(500)
    menu.locator('[data-chrome-action="site-pages"]').click()
    text = rich.preset_documents()["docs/site-pages.md"]
    expect(page.locator("#rich-markdown-source")).to_have_value(text, timeout=60000)
    live = page.frame_locator("#rich-markdown-live")
    expect(live.locator("h1").first).to_have_text("🗂️ サイトの全ページ", timeout=180000)
    cam.hold(700)
    page.locator("#rich-markdown-layer").select_option("paged")
    pages = len(re.findall(r"^# [^\n]+\n\n原稿：`", text, re.M))
    expect(live.locator("section.markdown-page")).to_have_count(pages + 1, timeout=180000)   # the note's own words, then each page
    expect(live.locator("section.markdown-page h1")).to_have_count(pages + 1)
    expect(live.locator(".rich-fence-error")).to_have_count(0)
    cam.hold(700)
    assert errors == []
    gif = ui.encode_gif(cam.shots, width=392)
    target = ui.gif_targets(ROOT / "test-results" / "tools", ["tools-site-pages"], run_details=["timestamp"])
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
    tab.route("https://api.github.com/**", lambda route: route.fulfill(status=503, body="{}"))
    try:
        yield tab
    finally:
        context.close()
        write_default_mode(site, "modern")


def open_front(page, site, config_mode="modern"):
    write_default_mode(site, config_mode)
    page.goto("/")
    page.wait_for_load_state("networkidle")
    return page.locator("body").get_attribute("data-view-mode")


MODE, COLOURS = '[data-chrome-choice="mode"]', "[data-ui-theme-switch]"   # ⚙️ 🎛️ the display mode, 🎨 the colours (the site chrome's)


def edit_manuscript(page):
    page.locator("#rich-markdown-workspace > details > summary").click()
    return page.locator("#rich-markdown-source")


def open_document(page, path):
    """📂 Open a shipped document as a visitor does: 📗 the handbook's row, or 📚 a note from the pull-down."""
    from tools import rich_markdown as rich
    menu = page.locator('#tools-chrome [data-menu="open"]')
    if not menu.evaluate("d => d.open"):
        menu.locator("> summary").click()
    if path == rich.SOURCE:
        menu.locator('[data-chrome-action="handbook"]').click()
    else:
        menu.locator('[data-chrome-choice="note"]').select_option(path[5:-3])


def choose(page, control, value):
    """Pick in ⚙️ as a visitor does: open it if it is shut, then choose."""
    menu = page.locator('.ui-chrome [data-menu="settings"]')
    if not menu.evaluate("d => d.open"):
        menu.locator("> summary").click()
    page.select_option(f".ui-chrome {control}", value)


def select_mode(page, mode):
    choose(page, MODE, mode)
    expect(page.locator("body")).to_have_attribute("data-view-mode", mode)


def count(page):
    return page.locator("#projects-count")


CARDS = "#projects-render-root .ui-card"


# ═══ 🧭 catalog: every active repository, in every display mode ═════════════════════════════════════════════════

def test_every_active_repository_is_reachable_in_every_display_mode(page):
    page.goto("/")
    for mode in MODES:
        choose(page, MODE, mode)
        expect(count(page)).to_have_text(SHOWING_ALL)
        urls = page.locator("#projects-render-root a").evaluate_all(
            "links => [...new Set(links.map(link => link.getAttribute('href')))].sort()")
        assert urls == LINKED, mode


def test_only_active_repositories_are_displayed_and_curated_descriptions_survive(page):
    page.goto("/")
    expect(page.locator(CARDS)).to_have_count(COUNT)
    from scripts import front_page
    labels = front_page.project_card_labels(front_page.manuscript(), ACTIVE)
    cards = page.locator(CARDS)
    expected = {repo["name"]: labels.get(repo["name"], repo["name"]) for repo in ACTIVE}
    assert cards.evaluate_all("nodes => Object.fromEntries(nodes.map(n => [n.dataset.project, n.querySelector('h3 a').textContent]))") == expected
    assert set(cards.locator("h3 a").evaluate_all("nodes => nodes.map(n => n.title)")) == set(expected)
    assert expected["SciSeqInfSuites"] == "SSIS"
    assert expected["PySaiyanWeBoo"] == "PSWB"
    assert expected["FluidFullSpeedSimulation"] == "FFSS"
    assert expected["DRAgoWing"] == "DRAW"
    assert expected["MAKIMONO"] == "makimono"
    assert expected["nvd_nist_known_vulns"] == "NVD"
    expect(page.locator("#projects-render-root .project-status")).to_have_count(0)
    names = {repo["name"] for repo in ACTIVE}
    sample = next(project for project in CURATED if project["name"] in names)
    card = page.locator(CARDS + f'[data-project={json.dumps(sample["name"])}]')
    expect(card).to_contain_text(sample["desc"])
    for query in ("DRAW", "DRAgoWing", "makimono", "nvd_nist_known_vulns"):
        name = {"DRAW": "DRAgoWing", "DRAgoWing": "DRAgoWing",
                "makimono": "MAKIMONO", "nvd_nist_known_vulns": "nvd_nist_known_vulns"}[query]
        page.locator("#project-search-input").fill(query)
        expect(page.locator(CARDS + f'[data-project={json.dumps(name)}]')).to_have_count(1)



@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("mode", ("modern", "github-like"))
def test_cartridge_shelves_keep_navigation_local(page, width, mode):
    page.set_viewport_size({"width": width, "height": 800})
    page.goto("/")
    select_mode(page, mode)
    projects = page.locator("#projects-cartridges")
    projects.scroll_into_view_if_needed()
    more = page.locator('.ui-chrome [data-menu="more"]')
    more.locator("> summary").click()
    jump = more.locator("[data-scroll-region]")
    expect(jump).to_be_visible()
    jump.click()
    expect(projects).to_be_focused()
    for selector in ("#projects-cartridges", "#tools-cartridges"):
        shelf = page.locator(selector)
        expect(shelf).to_have_attribute("data-ui-scroll", "row")
        assert shelf.evaluate("el => el.scrollWidth > el.clientWidth")
        expect(shelf.locator("[data-ui-tabs], .ui-tab-input")).to_have_count(0)
        first = shelf.locator("article a").first
        first.focus()
        expect(first).to_be_in_viewport()
        last = shelf.locator("article").last.locator("a").first
        last.focus()
        expect(last).to_be_in_viewport()
        assert shelf.evaluate("el => el.scrollLeft > 0")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1 && scrollX === 0")
    page.locator("#project-search-input").fill("NVD_NIST")
    expect(page.locator(CARDS)).to_have_count(1)
    expect(page.locator(CARDS)).to_have_attribute("data-project", "nvd_nist_known_vulns")
    assert page.locator("#projects-cartridges").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    page.locator("#project-search-input").fill("no-such-repository-xyz")
    expect(page.locator("#projects-cartridges")).to_be_hidden()
    expect(page.locator("#projects-render-root [data-empty]")).to_be_visible()
    page.locator("#project-search-input").fill("")
    expect(page.locator(CARDS)).to_have_count(COUNT)


def test_topic_and_search_combine_and_survive_mode_changes(page):
    page.goto("/")
    page.locator(".project-topic-controls summary").click()
    page.locator('#project-tags-filter button[data-tag="nvd"]').click()
    page.locator("#project-search-input").fill("NVD_NIST")
    for mode in MODES:
        choose(page, MODE, mode)
        expect(count(page)).to_have_text(ONE_OF)
        expect(page.locator('#projects-render-root [data-project="nvd_nist_known_vulns"]')).to_have_count(1)
    page.locator("#project-search-input").fill("no-such-project-term")
    expect(count(page)).to_have_text(NO_MATCH)


def test_search_typed_while_the_page_starts_is_respected(page):
    # Delay the existing shared module so input can arrive before the page script binds its controls.
    held = []
    page.route("**/tools/vendor/pswb/js/ui.js", lambda route: held.append(route))
    page.goto("/", wait_until="commit")
    page.locator("#project-search-input").fill("nvd_nist")
    expect(page.locator("#profile-render-root")).to_be_empty()
    assert held
    for route in held:
        route.continue_()
    expect(count(page)).to_have_text(ONE_OF)
    expect(page.locator('#projects-render-root [data-project="nvd_nist_known_vulns"]')).to_have_count(1)
    expect(page.locator("#project-search-clear")).to_be_visible()


def test_the_full_catalog_and_expanded_topics_fit_a_phone(page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto("/")
    page.locator(".project-topic-controls summary").click()
    for mode in MODES:
        choose(page, MODE, mode)
        expect(count(page)).to_have_text(SHOWING_ALL)
        assert page.evaluate("document.documentElement.scrollWidth") <= 390, mode


def test_the_shared_collection_filter_is_loaded_before_projects_render(page):
    page.goto("/")
    names = page.evaluate("""() => window.pswbCollections.filterItems([
        { name: 'Aoi', topics: ['python'], archived: false },
        { name: 'Legacy', topics: ['python'], archived: true },
        { name: 'Other', topics: ['javascript'], archived: false },
      ], { query: 'PYTHON', text: item => [item.name, ...(item.topics || [])],
           facets: { archived: false, topic: 'python' }, facetValues: { topic: item => item.topics } }).map(item => item.name)""")
    assert names == ["Aoi"]


# ═══ 🏷️ search and topic filter ════════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def filters(page):
    page.goto("/")
    page.wait_for_load_state("networkidle")
    page.locator(".project-topic-controls summary").click()
    return page


def test_search_input_topic_buttons_and_count_are_shown(filters):
    expect(filters.locator("#project-search-input")).to_be_visible()
    expect(filters.locator("#project-tags-filter")).to_be_visible()
    expect(count(filters)).to_have_text(SHOWING_ALL)
    expect(filters.locator(CARDS)).to_have_count(COUNT)


def test_a_topic_button_filters_and_all_restores(filters):
    button = filters.locator('#project-tags-filter button[data-tag="nvd"]')
    button.click()
    expect(button).to_have_class(re.compile("active"))
    expect(count(filters)).to_have_text(ONE_OF)
    expect(filters.locator(CARDS)).to_have_count(1)
    expect(filters.locator(CARDS + '[data-project="nvd_nist_known_vulns"] h3 a')).to_have_attribute("title", "nvd_nist_known_vulns")
    filters.locator('#project-tags-filter button[data-tag="all"]').click()
    expect(count(filters)).to_have_text(SHOWING_ALL)
    expect(filters.locator(CARDS)).to_have_count(COUNT)


def test_search_filters_and_the_clear_button_restores(filters):
    clear = filters.locator("#project-search-clear")
    filters.locator("#project-search-input").fill("nvd_nist")
    expect(clear).to_be_visible()
    expect(count(filters)).to_have_text(ONE_OF)
    expect(filters.locator(CARDS)).to_have_count(1)
    expect(filters.locator(CARDS + '[data-project="nvd_nist_known_vulns"] h3 a')).to_have_attribute("title", "nvd_nist_known_vulns")
    clear.click()
    expect(clear).to_be_hidden()
    expect(count(filters)).to_have_text(SHOWING_ALL)
    expect(filters.locator(CARDS)).to_have_count(COUNT)


def test_no_match_shows_the_empty_state(filters):
    filters.locator("#project-search-input").fill("nonexistentterm12345")
    expect(count(filters)).to_have_text(NO_MATCH)
    expect(filters.locator(".empty-projects-msg")).to_be_visible()
    expect(filters.locator(".empty-projects-msg")).to_have_text("No projects match your filter.")


def test_a_topic_tag_on_a_card_filters_projects(filters):
    badge = filters.locator(".project-topics .ui-tag[data-topic]").first
    topic = badge.get_attribute("data-topic")
    curated = {project["name"]: project.get("topics") or [] for project in CURATED}
    expected = sorted(repo["name"] for repo in ACTIVE if topic in [*(repo.get("topics") or []), *curated.get(repo["name"], [])])
    assert expected
    badge.click()
    # Rendering after the card click collapses the controls; inspect their state even when hidden.
    expect(filters.locator(f"#project-tags-filter button[data-tag={json.dumps(topic)}]")).to_have_attribute("aria-pressed", "true")
    expect(count(filters)).to_have_text(SHOWING_ALL if len(expected) == COUNT else f"Showing {len(expected)} of {COUNT} projects")
    cards = filters.locator(CARDS)
    expect(cards).to_have_count(len(expected))
    assert sorted(cards.evaluate_all("nodes => nodes.map(n => n.dataset.project)")) == expected


def test_copy_url_is_a_row_of_the_side_clipboard(filters):
    """📋 Each card's repository URL is copied from the side's clipboard, not from a button on the card; 🕘 keeps it."""
    filters.context.grant_permissions(["clipboard-read", "clipboard-write"])
    button = filters.locator("#projects-render-root .project-copy").first
    expect(button).to_be_hidden()
    name, url = button.get_attribute("data-chrome-copy"), button.get_attribute("data-copy")
    menu = '.ui-chrome [data-menu="clip"]'
    filters.locator(menu + " > summary").click()
    rows = filters.locator(menu + " [data-chrome-copy-row]")
    expect(rows).to_have_count(filters.locator("#projects-render-root .project-copy").count())
    row = rows.filter(has_text=re.compile("^📋 " + re.escape(name) + "$"))
    row.click()
    expect(filters.locator(menu + " [data-clip-held] a").first).to_have_attribute("title", url)
    assert filters.evaluate("navigator.clipboard.readText()") == url
    filters.locator("#project-search-input").fill(name)                  # a search draws the cards again: still no button on them
    expect(filters.locator("#projects-render-root .project-copy").first).to_be_hidden()

    # 🕘 stays in this browser: another page of the site and a reload still show it, 🧹 lets it go.
    held = menu + " [data-clip-held] a"
    again = filters.context.new_page()
    try:
        again.goto(filters.url)
        expect(again.locator(menu + " > summary")).to_be_visible()
        again.locator(menu + " > summary").click()
        expect(again.locator(held).first).to_have_attribute("title", url)
    finally:
        again.close()
    filters.reload()
    expect(filters.locator(menu + " > summary")).to_be_visible()
    filters.locator(menu + " > summary").click()
    expect(filters.locator(held).first).to_have_attribute("title", url)
    filters.locator(menu + " [data-clip-clear]").click()
    expect(filters.locator(held)).to_have_count(0)


def test_combined_search_and_topic_persist_through_every_display_mode(filters):
    nvd = filters.locator('#project-tags-filter button[data-tag="nvd"]')
    nvd.click()
    filters.locator("#project-search-input").fill("SCAPY")
    expect(count(filters)).to_have_text(NO_MATCH)
    for mode in MODES:
        choose(filters, MODE, mode)
        expect(count(filters)).to_have_text(NO_MATCH)
        filters.locator("#project-search-clear").click()
        expect(count(filters)).to_have_text(ONE_OF)
        expect(nvd).to_have_attribute("aria-pressed", "true")
        filters.locator("#project-search-input").fill("SCAPY")
    filters.locator('#project-tags-filter button[data-tag="all"]').click()
    expect(count(filters)).to_have_text(NO_MATCH)


# ═══ 🎨 shared UI and colour themes ════════════════════════════════════════════════════════════════════════════

def test_tools_chrome_overlay_through_resize_and_navigation(site, browser):
    """Keep measured layout and test expectations separate, including when evidence capture fails."""
    selectors = ['.ui-chrome [data-menu="spots"] > summary', '.ui-door-foot [data-door-select]']
    duration = 250                                            # ⏱ ms each sample watches the page
    folder = ROOT / "test-results" / "overlay"
    import pysaiyanweboo as ui
    from btklib.evidence_gif import clear_frame, layout_evidence

    folder.mkdir(parents=True, exist_ok=True)
    checks = []
    for width, height in ((608, 736), (600, 736), (360, 640), (848, 392)):
        cases = [("home", False), ("maps", False), ("gif", False)]
        if width == 848:
            cases.append(("gif", True))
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
        encoder.set_content(ui.gif_recorder_document())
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


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_music_keyboard_required_regions_and_pointer_targets(site, browser, width, theme):
    from scripts.publish_composition import OCTAVE

    with browser.new_context(viewport={"width": width, "height": 848}, base_url=site[1]) as context:
        page = context.new_page()
        page.goto("/tools/#listen")
        page.wait_for_selector("#door[data-door_ready]")
        menu = page.locator('.ui-chrome [data-menu="settings"]')
        if not menu.evaluate("d => d.open"):
            menu.locator("> summary").click()
        page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
        menu.locator("> summary").click()
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        piano, receipt = _music_keyboard_checkpoint(page)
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
    import pysaiyanweboo as ui
    from btklib.element_overlay import overlay_collisions
    from html import escape
    spec = importlib.util.spec_from_file_location("front_page", ROOT / "scripts/front_page.py")
    front = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(front)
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
            inner = frame.content() if frame else panel.inner_html()
            said += [f"{width}px {card['title']} {line}" for line in ui.name_overlay(card["title"], f"<title>{escape(title)}</title>{inner}")]
            surface = frame or page
            if card["id"] != "chat":
                expect(page.locator("#tools-chat-sheet")).to_be_hidden()
            if card["id"] == "listen":
                previous_scroll = surface.evaluate("scrollY")
                _, receipt = _music_keyboard_checkpoint(surface)
                groups = _without_checked_keyboard_group(ui.overlay_frame(surface)["groups"], receipt, surface.evaluate("scrollY"))
                surface.evaluate("top => scrollTo({top, behavior: 'instant'})", previous_scroll)
            else:
                groups = ui.overlay_frame(surface)["groups"]
            bumped, marks = overlay_collisions(groups)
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
    encoder.set_content(ui.gif_recorder_document())
    encoder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 640, "height": 800, "caption": 32})
    encoder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption, "ok": ok, "delay": 800}
                                                 for png, caption, ok in frames])
    gif = base64.b64decode(encoder.evaluate("() => rec.encodeBase64({})")["gif"])
    encoder.close()
    target = ui.gif_targets(ROOT / "test-results" / "overlay", ["tools-panels"], run_details=["timestamp"])
    target["tools-panels"].write_bytes(gif)
    assert said == [], "\n".join(said)

# 📶 Each level of every 🧰 page's manuscript (tools/rich_markdown.py GRADATION), switched without a reload between widths,
# languages and colours so that each width meets two languages and each language and width both colours (ar: right to left).
GRADED_VIEWS = ((320, "ja", "github-like"), (320, "ar", "terminal"), (768, "en", "github-like"),
                (768, "ja", "terminal"), (1280, "ar", "github-like"), (1280, "en", "terminal"))


@pytest.mark.parametrize("level", ("bare", "prose", "manual", "as-written", "everything"))
def test_every_tool_page_holds_at_each_level_of_its_manuscript_in_each_language_and_width(browser, tmp_path_factory, level):
    """📶 The site staged with every 🧰 page's manuscript cut to ``level`` (project_pages.py --stage DIR --gradation LEVEL): each
    page opened once, then each of GRADED_VIEWS chosen in place (⚙️ language and colours, the window's width, no reload). Each
    view passes the same checks as the shelf: 💥 no forbidden overlaps (PSWB overlay_frame → BTK overlay_collisions), 🏷 one name
    (in Japanese, the cards' language), no sideways scroll, the language and colours taken, ❓ and 💡 on the side exactly from the
    levels that hold them. Every view passed is a candidate: test-results/gradation/<level>.json lists each view and its verdict,
    and the frames, marked, are test-results/gradation/manuscript-<level>-<UTC>.gif."""
    import pysaiyanweboo as ui
    from btklib.element_overlay import overlay_collisions
    from html import escape
    from tools import rich_markdown as rich
    spec = importlib.util.spec_from_file_location("project_pages", ROOT / "scripts/project_pages.py")
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    front = pages._front_module()
    rank = rich.GRADATION.index(level)
    directory = tmp_path_factory.mktemp(f"gradation-{level}")
    pages.stage_gradation(directory, level)
    receipt = directory / "media/tools/receipt.json"
    made = json.loads(receipt.read_text(encoding="utf-8"))["made"] if receipt.is_file() else []
    cards = {card["id"]: card for card in front.portal_tools()}
    tools = [row["tool"] for row in front.manuscript(ROOT)["pages"]]
    said, frames, verdicts = [], [], []
    with serve_static(directory) as origin:
        context = browser.new_context(base_url=origin, viewport={"width": 1280, "height": 800})
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        for tool in tools:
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
                    inner = frame.content() if frame else panel.inner_html()
                    found += ui.name_overlay(card["title"], f"<title>{escape(page.title())}</title>{inner}")
                if tool == "listen":
                    previous_scroll = page.evaluate("scrollY")
                    _, keys = _music_keyboard_checkpoint(page)
                    groups = _without_checked_keyboard_group(ui.overlay_frame(page)["groups"], keys, page.evaluate("scrollY"))
                    page.evaluate("top => scrollTo({top, behavior: 'instant'})", previous_scroll)
                else:
                    groups = ui.overlay_frame(page)["groups"]
                found += overlay_collisions(groups)[0]
                said += [f"{view} {line}" for line in found]
                verdicts.append({"level": level, "tool": tool, "width": width, "lang": lang, "theme": theme,
                                 "standby": standby, "passed": not found, "found": found})
                frames.append((page.screenshot(), f"{view} · {'✅' if not found else '💥 ' + str(len(found))}", not found))
        context.close()
    said += [f"{level} page error: {error}" for error in errors]
    evidence = ROOT / "test-results" / "gradation"
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / f"{level}.json").write_text(json.dumps(verdicts, ensure_ascii=False, indent=1), encoding="utf-8")
    encoder = browser.new_page()
    encoder.set_content(ui.gif_recorder_document())
    encoder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 480, "height": 600, "caption": 32})
    encoder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption, "ok": ok, "delay": 600}
                                                 for png, caption, ok in frames])
    gif = base64.b64decode(encoder.evaluate("() => rec.encodeBase64({})")["gif"])
    encoder.close()
    target = ui.gif_targets(evidence, [f"manuscript-{level}"], run_details=["timestamp"])
    target[f"manuscript-{level}"].write_bytes(gif)
    assert said == [], "\n".join(said)


def test_cards_and_controls_use_the_pinned_shared_ui(page):
    page.goto("/")
    expect(page.locator(CARDS).first).to_be_visible()
    sheets = page.locator('link[rel="stylesheet"]')                    # 🎨 one shared sheet: tokens, base, components and modern
    expect(sheets).to_have_count(1)
    expect(sheets).to_have_attribute("href", "./tools/vendor/pswb/css/core.css")
    assert sheets.evaluate("link => !!link.sheet") is True
    expect(page.locator("body")).to_have_attribute("data-ui-theme", "modern")
    page.evaluate("document.body.style.setProperty('--ui-border', 'rgb(1, 2, 3)')")
    for selector in (CARDS, "#project-search-input", "#projects-render-root .project-pages"):
        expect(page.locator(selector).first).to_have_css("border-top-color", "rgb(1, 2, 3)")
    for mode in ("github-like", "xml-like", "json", "markdown", "modern"):
        choose(page, MODE, mode)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", mode if mode in ("modern", "github-like") else "plain")
    page.set_viewport_size({"width": 390, "height": 844})
    for selector in ("#project-search-input", "#projects-render-root .project-pages"):
        assert page.locator(selector).first.bounding_box()["height"] >= 44, selector


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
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
    page.goto("/tools/#listen")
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
                {name: "旋律", notes: [
                    {note: "C4", start_us: 0, duration_us: 500000},
                    {note: null, start_us: 500000, duration_us: 250000},
                    {note: "D4", start_us: 750000, duration_us: 250000}]},
                {name: "低音", notes: [{note: "C3", start_us: 0, duration_us: 1000000}]}
            ]
        }}));
    }""")
    timeline = page.locator("#song-timeline figure")
    expect(timeline).to_be_visible()
    active = timeline.locator('[aria-current="time"]')
    expect(active).to_have_text(["C4", "C3"])
    for elapsed, expected in [(600000, ["C3"]), (800000, ["D4", "C3"])]:
        page.evaluate("us => { window.testAudioTime = 0.05 + us / 1e6; }", elapsed)
        expect(timeline).to_have_attribute("data-position-us", str(elapsed))
        expect(active).to_have_text(expected)
    page.locator("#song-stop").click()
    expect(timeline).to_have_attribute("data-position-us", "0")
    expect(active).to_have_count(0)


def test_music_workshop_uses_shared_hints_and_keeps_its_examples(page):
    page.goto("/tools/#listen")
    lyrics = page.locator("#song-lyrics")
    expect(lyrics).to_have_attribute("placeholder", "歌詞をメモ（任意・再生には使いません）")
    expect(lyrics).to_have_value("")
    expect(page.locator("[data-track-text]").last).to_have_attribute("placeholder", "例：C4♩ null♩")
    expect(page.locator("#song-order")).to_have_value("Aメロ サビ サビ")
    expect(page.locator("[data-music-editor] a").first).to_have_attribute("title", re.compile("tonejs-instruments"))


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

    # Source prose and the authored weekly note are not translated UI labels.
    # Exempt only exact source strings; the language picker has explicit lang.
    curated = {row["name"] for row in CURATED if row.get("desc")}
    prose = [row.get("description") or row.get("readmeSummary") for row in ACTIVE
             if row["name"] not in curated]
    blueprobe = locale_providers[0]
    documents = [entry for kind, entry in front.site_layout(ROOT)[1]
                 if kind == "document" and entry["id"] == "weekly"]
    weekly = blueprobe["locale"].observe(front.documents_html(ROOT, documents))["findings"]
    allowed = tuple(sorted({r"^" + re.escape(value.strip()) + r"$"
                            for value in [label, *prose, *(item["text"] for item in weekly),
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

    cards = tree.css("#tools .portal-card")
    plain = blueprobe["HtmlTree"](front.portal_cards()).css(".portal-card")
    require(len(cards) == len(plain) == len(front.PORTAL), "missing or extra cards")
    for card, without_sample, source in zip(cards, plain, front.PORTAL):
        heading = next((node for node in card.iter() if node.tag == "h3"), None)
        require(heading is not None and heading.attributes.get("id") == source["id"], source["id"])
        english = translated(source["title"])
        expect_item("text", "h3", None, english)
        expect_item("attr", "img", "alt", f"🎥 {english}")
        links = [node for node in card.iter() if node.tag == "a"]
        sample = next((node for node in links if node.attributes.get("class") == "project-sample"), None)
        image = next((node for node in sample.iter() if node.tag == "img"), None) if sample else None
        require(sample is not None and sample.attributes.get("href") == source["links"][0][1]
                and image is not None and image.attributes.get("alt") == f"🎥 {source['title']}",
                f"sample link/alt: {source['id']}")
        written = source["links"] if len(source["links"]) > 1 else ()
        require([(node.text(), node.attributes.get("href")) for node in links if node is not sample] == list(written),
                f"sample links: {source['id']}")
        require([(node.text(), node.attributes.get("href")) for node in without_sample.iter() if node.tag == "a"]
                == list(source["links"]), f"plain links: {source['id']}")
        for label, href in source["links"]:
            text = translated(label)
            if (label, href) in written:
                expect_item("text", "a", None, text)
        if source["text"]:
            expect_item("text", "span", None, source["text_en"])
        if source.get("from") and not source.get("with"):
            expect_item("text", "span", None, "🧩 Sources: " + " · ".join(source["from"]))
    mapped = Counter()
    for node in tree.css("#tools .portal-card [data-texts]"):
        values = json.loads(node.attributes["data-texts"])
        require(bool(values.get("ja")) and bool(values.get("en")), "incomplete data-texts")
        if values.get("en"):
            mapped["text", "span", None, values["en"].strip()] += 1
    require(mapped == Counter({key: count for key, count in expected.items() if key[1] == "span"}),
            "rendered data-texts differ from card declarations")
    require(len(tree.css("#tools .project-sample img")) == len(front.PORTAL), "GIF alt scope not generated")
    gallery, title = tree.css_first("#guide-demos"), tree.css_first("#guide-demos-title")
    require(gallery is not None and title is not None and gallery.attributes.get("aria-labelledby") == "guide-demos-title",
            "gallery name must follow its translated heading")
    require(words.get("🎥 {0} の Pages", [""])[0] == "🎥 {0} Pages", "missing repository GIF format")
    expect_item("text", "h3", None, "🎞 GIF demo")
    expect_item("attr", "img", "alt", "🎥 BrowserTestKit Pages")
    findings.extend(blueprobe["locale"].filter_items([
        {"kind": kind, "tag": tag, "attr": attr, "text": text}
        for kind, tag, attr, text in expected
    ]))
    return findings, expected


@pytest.fixture(scope="module")
def locale_contract(locale_front, locale_providers):
    markup, front, words, _ = locale_front
    return _locale_static_contract(locale_providers[0], front, words, markup)


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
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
                expect(page.locator('#maps + .project-sample img')).to_have_attribute("alt", "🎥 📍 地図URL・座標ピン留め")
                choose(page, "[data-lang]", "en")
                expect(chrome.locator('option[value="ja"]')).to_have_text("日本語")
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
            expect(page.locator("#tools .portal-card")).to_have_count(len(front.PORTAL))
            expect(page.locator("#guide-demos")).to_have_accessible_name("🎞 GIF demo")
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
            )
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
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_portfolio_language_and_tool_io_follow_shared_chrome(page, width, theme):
    page.set_viewport_size({"width": width, "height": 900})
    page.emulate_media(color_scheme="dark" if theme == "terminal" else "light")
    page.goto("/")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    chrome = page.locator("#tools-chrome")
    header = chrome.locator(":scope > .ui-world-tools")
    settings = header.locator('[data-menu="settings"] > summary')
    expect(header.locator('[data-menu="favorites"]')).to_be_attached()
    settings.click()
    chrome.locator("[data-lang]").select_option("ja")
    expect(page.locator(".ui-door-card p")).to_contain_text("Pythonの標準ライブラリ")   # 🐦 who made the site, in the foot
    expect(page.locator("#projects h2")).to_contain_text("プロジェクト")

    page.goto("/tools/#listen")
    expect(page.locator("#tools-chrome [data-lang]")).to_have_value("ja")
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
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
    page.goto("/tools/#listen")
    editor = page.locator("#listen [data-music-editor]")
    editor.locator("[data-cochlea-panel] > summary").click()
    editor.locator("#song-octave").select_option("4")
    canvas = editor.locator("#song-cochlea-canvas")
    before = canvas.evaluate("el => el.toDataURL()")
    editor.locator("#song-cochlea-python").click()
    expect(editor.locator("#song-cochlea-status")).to_have_text(
        re.compile(r"^🐍 A4 \(440 Hz\) → 最大発火 ch\d+"), timeout=180000,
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
    expect(page.locator(CARDS)).to_have_count(COUNT)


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
    page.wait_for_load_state("networkidle")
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
    expect(page.locator("#projects-render-root")).to_have_attribute("data-renderer", "json")


def test_the_chosen_mode_is_stored_and_restored(page, site):
    open_front(page, site)
    choose(page, MODE, "json")
    assert page.evaluate("localStorage.getItem('site:view-mode')") == "json"
    assert page.evaluate("localStorage.getItem('site:view-mode-base')") == "modern"
    choose(page, MODE, "github-like")
    page.reload()
    page.wait_for_load_state("networkidle")
    expect(page.locator("body")).to_have_attribute("data-view-mode", "github-like")


def test_a_changed_config_overrides_a_stale_choice(page, site):
    open_front(page, site)
    choose(page, MODE, "xml-like")
    write_default_mode(site, "json")
    page.reload()
    page.wait_for_load_state("networkidle")
    expect(page.locator("body")).to_have_attribute("data-view-mode", "json")


def test_an_invalid_configured_mode_falls_back_to_modern(page, site):
    assert open_front(page, site, "totally-invalid") == "modern"


def test_modern_keeps_the_web_notation_with_a_terminal_look(page, site):
    open_front(page, site)
    expect(page.locator('#profile-render-root[data-renderer="web"] .ui-tabs')).to_be_visible()
    expect(page.locator("#profile .skill-bar-fill")).to_have_count(sum(len(group["items"]) for group in PROFILE["skills"]))   # 🗓️ the weekly note has bars too
    page.click('label[for="ui-tabs-profile-1"]')                    # 🗂️ Skills: the radio shows the panel, the CSS grows each bar to its level
    expect(page.locator(".skill-bar-fill").first).to_be_visible()
    first = PROFILE["skills"][0]["items"][0]["level"]
    page.wait_for_function("""(level) => { const bar = document.querySelector('.skill-bar-fill'), track = bar.parentElement.getBoundingClientRect();
        return track.height % 8 === 0 && Math.abs(bar.getBoundingClientRect().width / track.width * 100 - level) < 1; }""", arg=first)
    expect(page.locator(".timeline-item")).to_have_count(len(PROFILE["career"]))
    expect(page.locator('#projects-render-root[data-renderer="web"] .ui-card')).to_have_count(COUNT)
    style = page.evaluate("""() => { const body = getComputedStyle(document.body), card = getComputedStyle(document.querySelector('.card'));
        return { font: body.fontFamily, background: body.backgroundColor, radius: card.borderRadius }; }""")
    assert "monospace" in style["font"].lower() and style["radius"] == "0px"
    select_mode(page, "github-like")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") != style["background"]
    expect(page.locator("#profile-render-root")).to_have_attribute("data-renderer", "web")
    expect(page.locator(CARDS)).to_have_count(COUNT)


@pytest.mark.parametrize("width", [390, 1280])
def test_the_career_matches_the_profile_in_every_mode(page, site, width):
    page.set_viewport_size({"width": width, "height": 844})
    open_front(page, site)
    current = next(entry for entry in PROFILE["career"] if entry["year"] == "2026–")
    root = page.locator("#profile-render-root")
    for mode in ("modern", "xml-like", "json", "markdown", "github-like"):
        select_mode(page, mode)
        if mode in ("modern", "github-like"):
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


def test_each_notation_draws_the_profile_and_projects_its_own_way(page, site):
    profile, projects = page.locator("#profile-render-root"), page.locator("#projects-render-root")
    link = re.compile(r"github\.com/myon-bioinformatics")
    open_front(page, site, "xml-like")
    expect(profile).to_have_attribute("data-renderer", "xml")
    for tag in ("<Profile>", "<About>", "<Skills>", "<Career>"):
        expect(profile).to_contain_text(tag)
    expect(projects).to_contain_text("<Projects>")
    expect(projects.locator("a").first).to_have_attribute("href", link)
    select_mode(page, "json")
    expect(profile).to_have_attribute("data-renderer", "json")
    expect(profile).to_contain_text('"about":')
    expect(profile).to_contain_text('"skills":')
    expect(projects).to_contain_text('"name":')
    expect(projects.locator("a").first).to_have_attribute("href", link)
    select_mode(page, "markdown")
    expect(profile).to_have_attribute("data-renderer", "markdown")
    expect(profile).to_contain_text("### About")
    expect(profile).to_contain_text("### Skills")
    expect(profile.locator("ul").first).to_be_visible()
    expect(projects.locator("h3 a").first).to_have_attribute("href", link)
    for mode in MODES:                                          # and every mode carries the same data
        select_mode(page, mode)
        expect(profile).to_contain_text("Bioinformatics")
        expect(projects.locator('[data-project="nvd_nist_known_vulns"]')).to_have_count(1)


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
    duration = page.locator(".card").first.evaluate("node => getComputedStyle(node).transitionDuration")
    assert float(re.match(r"[\d.e+-]+", duration)[0]) <= 0.0001, duration


# ═══ 🤖 AI highlights: live GitHub data, or curated examples that say so ══════════════════════════════════════════

AI_SEARCH = "https://api.github.com/search/repositories?*"


def test_live_highlights_follow_every_mode_and_a_late_answer_keeps_the_current_one(page):
    held = []
    page.route(AI_SEARCH, lambda route: held.append(route))
    page.goto("/")
    expect(page.locator(CARDS)).to_have_count(COUNT)
    choose(page, MODE, "json")
    held[0].fulfill(json={"items": [{"full_name": f"demo/model{i}", "html_url": f"https://github.com/demo/model{i}",
                                     "description": "Safe AI example", "stargazers_count": 1001 + i, "language": "Python"} for i in range(4)]})
    expect(page.locator("#ai-highlights-status")).to_contain_text("public GitHub API")
    expect(page.locator("body")).to_have_attribute("data-view-mode", "json")
    root = page.locator("#ai-highlights-render-root")
    for mode, notation in (("xml-like", "xml"), ("json", "json"), ("markdown", "markdown"), ("github-like", "web"), ("modern", "web")):
        choose(page, MODE, mode)
        expect(root).to_have_attribute("data-renderer", notation)
        expect(root).to_contain_text("demo/model")
    page.locator("#ai-highlights-refresh").click()
    expect(root.locator(".card")).to_have_count(3)
    choose(page, MODE, "json")             # the filled JSON notation is real JSON
    shown = json.loads(root.text_content())
    assert len(shown) == 3 and all(item["name"].startswith("demo/model") and item["stars"] > 1000 for item in shown)


@pytest.mark.parametrize("failure", ["http", "network", "unsafe-url"])
def test_curated_examples_are_named_as_such_when_live_data_fails(page, failure):
    page.route(AI_SEARCH, lambda route: route.abort() if failure == "network" else route.fulfill(
        status=403 if failure == "http" else 200, json={"items": [{"full_name": "evil/code", "html_url": "javascript:alert(1)"}]}))
    page.goto("/")
    expect(page.locator("#ai-highlights-status")).to_contain_text("Curated examples")
    expect(page.locator("#ai-highlights-render-root .card")).to_have_count(3)
    expect(page.locator('#ai-highlights-render-root a[href^="javascript:"]')).to_have_count(0)


# ═══ 🖼️ brand and reachability ═════════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("width", [390, 1280])
def test_brand_icon_and_favicons_stay_intact_across_modes(page, width):
    page.set_viewport_size({"width": width, "height": 844})
    page.goto("/")
    for mode in MODES:
        select_mode(page, mode)
        avatar = page.get_by_role("button", name=re.compile(r"^(まばたき|Blink)$"))                    # 🌐 the face's word follows the language
        expect(avatar).to_be_visible()
        expect(avatar).to_have_attribute("data-gaze-bound", "")
        expect(page.locator(".ui-chrome .ui-gaze")).to_have_count(1)                     # 🫧 the shared header's, not the page's own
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


def test_brand_assets_resolve_when_the_page_is_served_below_a_subpath(page, site):
    def strip_prefix(route):
        url = route.request.url.replace(site[1] + "/preview", site[1], 1)
        route.fulfill(response=page.request.get(url))
    page.route("**/preview/**", strip_prefix)
    page.goto("/preview/index.html")
    brand = page.locator(".site-header .brand-icon")
    expect(brand).to_be_visible()
    expect(brand).to_have_js_property("naturalWidth", 170)
    for href in page.locator('link[rel="icon"]').evaluate_all("links => links.map(link => link.href)"):
        assert href.startswith(site[1] + "/preview/"), href


@pytest.mark.parametrize("path", ["/", "/tools/#better-than-word", "/tools/#chat"])   # 🧰 the screen's panels
def test_each_hosted_page_loads_and_draws(page, path):
    response = page.goto(path)
    assert response.status == 200
    page.wait_for_load_state("networkidle")
    assert len(page.screenshot(type="png")) > 1000


@pytest.fixture
def portfolio_trail(page, site, width, theme):
    """Bind the site's existing doors and controls to BTK once for each browser case."""
    import pysaiyanweboo as ui
    from btklib.route_trail import TrailExecutionError, load_registry, norm, resolve, walk
    from scripts.world_shell import SPACES

    home = "/index.html#tools"
    destinations = ui.page_doors((site[0] / "index.html").read_text(encoding="utf-8"))
    pages = [{"id": "home", "emoji": "🏠", "route": home, "ready": {"selector": "#tools"}}]
    for entry in destinations:
        href = entry["href"]
        if not href.startswith("./tools/#"):
            continue
        ident = href.partition("#")[2]
        row = {"id": ident, "emoji": entry["emoji"], "route": href[1:]}
        if ident in SPACES:
            assert norm(entry["emoji"]) == norm(SPACES[ident][1].partition(" ")[0]), entry
            row["ready"] = {"selector": f'[data-world-shell][data-world-route="{ident}"]'}
        pages.append(row)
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
            elif tab.url == site[1] + home:
                tab.locator(f'.portal-card a[href=".{step["route"]}"]').click(timeout=10000)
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


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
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

    spec = importlib.util.spec_from_file_location("project_pages", ROOT / "scripts/project_pages.py")
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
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
    expect(frame.locator("h1")).to_have_text("CSP probe", timeout=180000)
    policy = frame.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content")
    assert "default-src 'none'" in policy and "img-src 'self' data: blob:" in policy
    page.locator("#rich-markdown-conversion > summary").click()
    page.locator("#rich-markdown-html-source").fill(
        '<h1>変換</h1><p><strong>本文</strong></p>'
        f'<script>parent.trapped=1</script><img src="{remote}" alt="remote">'
    )
    page.locator("#rich-markdown-html-convert").click()
    expect(frame.locator("h1")).to_have_text("変換", timeout=180000)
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
