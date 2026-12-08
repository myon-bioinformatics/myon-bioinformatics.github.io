"""🧬 The front page in a real browser: catalog, search and topics, display modes, colour themes, AI highlights, brand.

The page is built by scripts/front_page.py; its catalog rules and notations are checked without a browser in
tests/test_site.py. These tests drive Chromium (Python Playwright, the ``browser`` dependency group) against the staged
site, the source tree plus the generated files, exactly as Pages serves it.
"""

import base64
import functools
import importlib.util
import json
import re
import shutil
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect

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


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site():
    """The staged site on a local port: (directory, origin)."""
    spec = importlib.util.spec_from_file_location("project_pages", ROOT / "scripts/project_pages.py")
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    with tempfile.TemporaryDirectory(prefix="portfolio-front-", ignore_cleanup_errors=True) as temporary:
        directory = Path(temporary)
        pages.stage(directory)
        handler = functools.partial(_Quiet, directory=str(directory))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield directory, f"http://127.0.0.1:{server.server_port}"
            finally:
                server.shutdown()
                thread.join()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as playwright:
        chromium = playwright.chromium.launch(channel="chromium")      # a missing browser fails here: these tests never skip quietly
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
    page.set_input_files("#gif-files", [str(tmp_path / "red.png"), str(tmp_path / "blue.png")])
    page.check("#gif-names")
    page.click("#gif-make")
    expect(page.locator("#gif-status")).to_contain_text("✅ 2枚")
    assert page.locator("#gif-save").get_attribute("href").startswith("blob:")
    head = page.evaluate("async () => [...new Uint8Array(await (await fetch(document.getElementById('gif-preview').src)).arrayBuffer()).slice(0, 6)]")
    assert bytes(head) == b"GIF89a"
    assert all(url.startswith(page.url.split("/tools/")[0]) or url.startswith("blob:") for url in requests)   # nothing leaves the site


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_rich_markdown_preserves_source_and_native_figure_size(page, width, theme):
    """The published view renders all providers, preserves native graph text and copies the exact author source."""
    from xml.etree import ElementTree as ET

    source = (ROOT / "docs/rich-markdown.md").read_text(encoding="utf-8")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Only the host clipboard is replaced; PSWB's real copyText and the view's handler run.
    page.add_init_script("""window.richMarkdownCopies = [];
Object.defineProperty(navigator, 'clipboard', {value: {
  writeText: async text => { window.richMarkdownCopies.push(text); }
}});""")
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#rich-markdown")
    article = page.locator("#rich-markdown-document")
    expect(article).to_be_visible()
    expect(page).to_have_title("📝 リッチMarkdown")
    choose(page, COLOURS, theme)
    expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    for selector in ("table", ".ascii-artist-checklist", ".dragowing-figure img", ".ui-card", "math"):
        assert article.locator(selector).count(), selector
    for fence in ("ascii-figure", "dragowing-figure", "mathml"):
        assert not article.locator(f"code.language-{fence}").count(), fence
    images = article.locator(".dragowing-figure img")
    page.wait_for_function("""() => [...document.querySelectorAll('#rich-markdown-document .dragowing-figure img')]
      .every(img => img.complete && img.naturalWidth > 0)""")
    long_label = "申請状態ABC123長い日本語ラベル"
    found_label = False
    for image in images.all():
        geometry = image.evaluate("img => ({width: img.getBoundingClientRect().width, native: img.naturalWidth})")
        assert geometry["width"] == pytest.approx(geometry["native"], abs=1), geometry
        svg = ET.fromstring(base64.b64decode(image.get_attribute("src").partition(",")[2]))
        for node in svg.iter("{http://www.w3.org/2000/svg}text"):
            if "".join(node.itertext()) == long_label:
                found_label = True
                assert float(node.attrib["font-size"]) >= 12
    assert found_label
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    # Real composed cards: the math itself stays native and the host owns only layout.
    from btklib.platform_adapter import contains_box, layout_checkpoint

    grid = article.locator(".rich-markdown-math-grid")
    cards = grid.locator(":scope > .ui-card")
    assert cards.count() == 4
    assert cards.locator("h3").all_text_contents() == ["分数", "上下添字", "長い数式", "行列"]
    assert cards.locator("math").count() == 4
    assert article.locator("math").count() == 5  # retain the original cycle-count formula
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
    disclosure = page.locator("#rich-markdown details").filter(has=page.locator("#rich-markdown-source"))
    disclosure.locator("summary").click()
    assert page.locator("#rich-markdown-source").text_content() == source
    download = page.locator("#rich-markdown-download")
    assert download.get_attribute("download") is not None
    assert page.request.get(download.evaluate("a => a.href")).body() == source.encode("utf-8")
    page.locator("#rich-markdown-copy").click()
    expect(page.locator("#rich-markdown-status")).to_have_text("コピーしました。")
    assert page.evaluate("window.richMarkdownCopies") == [source]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert not errors
    evidence = ROOT / "test-results/rich-markdown"
    evidence.mkdir(parents=True, exist_ok=True)
    article.screenshot(path=str(evidence / f"{width}-{theme}.png"))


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
        expect(page.locator("#gif-files")).to_be_visible()
        cam.hold(900)
        page.go_back()
        page.locator("#weekly table").first.scroll_into_view_if_needed()
        counts = [int(text) for text in page.locator("#weekly table").first.locator("td.document-number").all_text_contents()]
        assert len(counts) == 7 and sum(counts) == int(re.search(r"PR は (\d+) 本", page.locator("#weekly").text_content())[1])   # a day a row
        page.wait_for_function("""(counts) => [...document.querySelector('#weekly table').querySelectorAll('td.document-number')].every((cell, at) => {
            const track = cell.querySelector('.skill-bar-track').getBoundingClientRect(), bar = cell.querySelector('.skill-bar-fill').getBoundingClientRect();
            return track.width >= 96 && Math.abs(bar.width / track.width - counts[at] / Math.max(...counts)) < 0.02; })""", arg=counts)
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0
        cam.hold(1200)
        gif = ui.encode_gif(cam.shots, width=392)
    finally:
        copy.unlink(missing_ok=True)
        shutil.rmtree(site[0] / "media/pages", ignore_errors=True)
    assert gif[:6] == b"GIF89a"
    target = ui.gif_targets(ROOT / "test-results" / "front-page", ["front-page-tools-sample-weekly-bars"], run_details=["timestamp"])
    target["front-page-tools-sample-weekly-bars"].write_bytes(gif)


def write_default_mode(site, mode):
    """Exercise the browser with another build-time default; site.xml parsing is checked in test_site.py."""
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
    assert set(page.locator(CARDS + " h3").all_text_contents()) == {repo["name"] for repo in ACTIVE}
    expect(page.locator("#projects-render-root .project-status")).to_have_count(0)
    names = {repo["name"] for repo in ACTIVE}
    sample = next(project for project in CURATED if project["name"] in names)
    card = page.locator(CARDS).filter(has=page.get_by_role("link", name=sample["name"], exact=True))
    expect(card).to_contain_text(sample["desc"])


def test_topic_and_search_combine_and_survive_mode_changes(page):
    page.goto("/")
    page.locator(".project-topic-controls summary").click()
    page.locator('#project-tags-filter button[data-tag="nvd"]').click()
    page.locator("#project-search-input").fill("NVD_NIST")
    for mode in MODES:
        choose(page, MODE, mode)
        expect(count(page)).to_have_text(ONE_OF)
        expect(page.locator("#projects-render-root")).to_contain_text("nvd_nist_known_vulns")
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
    expect(page.locator("#projects-render-root")).to_contain_text("nvd_nist_known_vulns")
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
    expect(filters.locator(CARDS + " h3")).to_contain_text("nvd_nist_known_vulns")
    filters.locator('#project-tags-filter button[data-tag="all"]').click()
    expect(count(filters)).to_have_text(SHOWING_ALL)
    expect(filters.locator(CARDS)).to_have_count(COUNT)


def test_search_filters_and_the_clear_button_restores(filters):
    clear = filters.locator("#project-search-clear")
    filters.locator("#project-search-input").fill("nvd_nist")
    expect(clear).to_be_visible()
    expect(count(filters)).to_have_text(ONE_OF)
    expect(filters.locator(CARDS)).to_have_count(1)
    expect(filters.locator(CARDS + " h3")).to_contain_text("nvd_nist_known_vulns")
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
    titles = filters.locator(CARDS + " h3")
    expect(titles).to_have_count(len(expected))
    assert sorted(titles.all_text_contents()) == expected


def test_copy_url_copies_and_says_so(filters):
    filters.context.grant_permissions(["clipboard-read", "clipboard-write"])
    button = filters.locator("#projects-render-root .project-copy").first
    button.click()
    expect(button).to_have_text("Copied!")
    expect(button).to_have_class(re.compile("copied"))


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


def test_every_tools_card_names_its_panel_and_nothing_lies_on_anything(site, browser):
    """🧰 Each card opened at 360 and 1280 px: 🏷 its panel's title and heading are the card's one name (PySaiyanWeBoo name_overlay)
    and 💥 no two parts of the panel lie on each other (PSWB overlay_frame → BrowserTestKit overlay_collisions; a framed panel is read in its frame).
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
        for card in front.PORTAL:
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
            bumped, marks = overlay_collisions(ui.overlay_frame(frame or page)["groups"])
            said += [f"{width}px {card['title']} {line}" for line in bumped]
            frames.append((page.screenshot(), f"{width}px {card['title']} · {'✅' if not bumped else '💥 ' + str(len(bumped))}", not bumped))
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

def test_cards_and_controls_use_the_pinned_shared_ui(page):
    page.goto("/")
    expect(page.locator(CARDS).first).to_be_visible()
    sheets = page.locator('link[rel="stylesheet"]')                    # 🎨 one shared sheet: tokens, base, components and modern
    expect(sheets).to_have_count(1)
    expect(sheets).to_have_attribute("href", "./tools/vendor/pswb/css/core.css")
    assert sheets.evaluate("link => !!link.sheet") is True
    expect(page.locator("body")).to_have_attribute("data-ui-theme", "modern")
    page.evaluate("document.body.style.setProperty('--ui-border', 'rgb(1, 2, 3)')")
    for selector in (CARDS, "#project-search-input", "#projects-render-root .project-copy"):
        expect(page.locator(selector).first).to_have_css("border-top-color", "rgb(1, 2, 3)")
    for mode in ("github-like", "xml-like", "json", "markdown", "modern"):
        choose(page, MODE, mode)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", mode if mode in ("modern", "github-like") else "plain")
    page.set_viewport_size({"width": 390, "height": 844})
    for selector in ("#project-search-input", "#projects-render-root .project-copy"):
        assert page.locator(selector).first.bounding_box()["height"] >= 44, selector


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
    page.wait_for_function("""(level) => { const bar = document.querySelector('.skill-bar-fill');
        return Math.abs(bar.getBoundingClientRect().width / bar.parentElement.getBoundingClientRect().width * 100 - level) < 1; }""", arg=first)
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
        expect(projects).to_contain_text("nvd_nist_known_vulns")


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


@pytest.mark.parametrize("path", ["/", "/tools/#html-import", "/tools/#chat"])   # 🧰 the screen's panels
def test_each_hosted_page_loads_and_draws(page, path):
    response = page.goto(path)
    assert response.status == 200
    page.wait_for_load_state("networkidle")
    assert len(page.screenshot(type="png")) > 1000


@pytest.mark.parametrize("path", ("index.html", "tools/index.html#chat"))
@pytest.mark.parametrize("prefix", ("", "/preview"))
def test_chat_report_link_reaches_the_integrated_view(page, site, monkeypatch, path, prefix):
    """Click Python's real reply link from each host, including deployment below a subpath."""
    from scripts import chat

    monkeypatch.setitem(chat._STATE, "test_report", None)
    monkeypatch.setitem(chat._STATE, "place", None)
    source = (site[0] / path.split("#")[0]).read_text(encoding="utf-8")
    config = json.loads(re.search(r'id="chat-config">(.*?)</script>', source)[1])
    answer = chat.reply_html("/test-results", index={}, place={"report": config["report"]})
    python = """export const loadPyodide = async () => ({
      FS: {mkdirTree(){}, writeFile(){}}, runPython(){return '3.report-test'},
      pyimport(){return {configure_url(){return '🔎 0 files'}, reply_html: {callKwargs(text, {place}){
        if (text !== '/test-results' || JSON.parse(place).report !== REPORT_TARGET)
          throw Error('the page did not pass its configured report target');
        return REPORT_ANSWER;
      }}}}
    });""".replace("REPORT_TARGET", json.dumps(config["report"])).replace("REPORT_ANSWER", json.dumps(answer))
    page.context.route("https://**", lambda route: route.abort())
    page.context.route(lambda url: url.startswith(config["runtime"]["pyodide"]), lambda route: route.fulfill(
        content_type="text/javascript", headers={"Access-Control-Allow-Origin": "*"}, body=python))
    if prefix:
        page.context.route("**/preview/**", lambda route: route.fulfill(response=page.request.get(
            route.request.url.replace(site[1] + prefix, site[1], 1))))
    page.goto(prefix + "/" + path)
    same_document = path.startswith("tools/")
    report_xml = '<testsuite><testcase name="KeptWithoutSharing"/></testsuite>'
    draft = "リンクを確認してから続ける未送信の質問"
    if same_document:
        page.locator("[data-report-input]").fill(report_xml)
        page.evaluate("globalThis.reportLinkDocument = document")
    drawer = page.locator('.ui-chrome [data-menu="chat"]')
    drawer.locator(":scope > summary").click()
    page.wait_for_function("document.documentElement.dataset.chatReady === 'true'")
    box = drawer.locator("[data-chat-input]")
    box.fill("/test-results")
    box.press("Enter")
    link = drawer.locator('[data-chat-who="bot"] a').filter(has_text="テスト結果")
    expect(link).to_have_attribute("href", config["report"])
    box.fill(draft)
    link.click()
    expect(page).to_have_url(site[1] + prefix + "/tools/index.html#report")
    page.wait_for_function("globalThis.uiViews?.current === 'chat'")
    if drawer.evaluate("node => node.open"):
        drawer.locator("[data-chat-shut]").click()
    expect(page.locator("#chat [data-report-input]")).to_be_visible()
    if same_document:
        assert page.evaluate("reportLinkDocument === document")
        expect(page.locator("[data-report-input]")).to_have_value(report_xml)
        expect(box).to_have_value(draft)


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_chat_report_view_preserves_explicit_bounded_sharing_and_drafts(page, site, width, theme):
    """Real PSWB report/chat UI and Worker handoff; only the Python runtime is a stand-in."""
    from scripts.cli_support import cli_args

    evaluate = cli_args.load_vendored(
        "portfolio_pythdragoras_conditions", ROOT / "vendor/pythdragoras_conditions.py"
    ).compare_conditions
    shell = (site[0] / "tools/index.html").read_text(encoding="utf-8")
    config = json.loads(re.search(r'id="chat-config">(.*?)</script>', shell)[1])
    runtime, models, sources, errors = config["runtime"], [], [], []
    python = """export const loadPyodide = async () => ({
      FS: {mkdirTree(){}, writeFile(){}}, runPython(){return '3.report-test'},
      pyimport(){return {configure_url(){return '🔎 0 files'}, attach_test_report(){return true},
        reply_html: {callKwargs(text){return '<p>'+(text === '/help' ? 'Help received' : 'Report summary received')+'</p>'}}}}
    });"""
    page.context.route("https://**", lambda route: route.abort())
    page.context.route(lambda url: url.startswith(runtime["pyodide"]), lambda route: route.fulfill(
        content_type="text/javascript", headers={"Access-Control-Allow-Origin": "*"}, body=python))
    page.context.on("request", lambda request: (
        models.append(request.url) if request.url.startswith((runtime["model"], runtime["wllama"]))
        or request.url.endswith("/nli-judge.js") else None,
        sources.append(request.url) if request.url.endswith("/tools/" + config["sources"]) else None,
    ))
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""
      globalThis.reportCalls = [];
      const post = Worker.prototype.postMessage;
      Worker.prototype.postMessage = function(message, ...rest) {
        if (Array.isArray(message) && ['attach_test_report', 'reply_html', 'ask_messages'].includes(message[1]))
          globalThis.reportCalls.push(structuredClone(message.slice(1)));
        return post.call(this, message, ...rest);
      };
    """)
    page.set_viewport_size({"width": width, "height": 848})
    page.goto("/tools/#chat")
    report = page.locator("#chat [data-ui-report]")
    expect(report).to_be_visible()
    expect(report).to_have_attribute("data-report_ready", "")
    choose(page, COLOURS, theme)
    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
    drawer = page.locator('.ui-chrome [data-menu="chat"]')
    box = drawer.locator("[data-chat-input]")
    current, previous = report.locator("[data-report-input]"), report.locator("[data-report-previous]")
    share, note = report.locator("[data-report-chat-share]"), page.locator("[data-report-chat-status]")
    facts = {"initial_drawer": drawer.evaluate("node => node.open"), "initial_sources": len(sources),
             "initial_width": page.evaluate("document.documentElement.scrollWidth")}
    names = [f"Failure{i:03}" for i in range(102)]
    report_xml = ('<?xml version="1.0"?><testsuite name="RAW_SUITE_SENTINEL" tests="103" failures="101" errors="1">'
                  + ''.join(f'<testcase classname="tests.share" name="{name}"><{kind} message="MESSAGE_SENTINEL">'
                            f'STACK_SENTINEL</{kind}></testcase>'
                            for i, name in enumerate(names) for kind in ["failure" if i < 101 else "error"])
                  + '<testcase name="Passed"/></testsuite>')
    previous_xml = ('<testsuite><testcase classname="tests.share" name="Failure000">'
                    '<failure message="PREVIOUS_SENTINEL"/></testcase></testsuite>')
    current.click()
    expect(current).to_be_focused()
    current.fill(report_xml)
    report.locator(".ui-report-more > summary").click()
    previous.click()
    expect(previous).to_be_focused()
    previous.fill(previous_xml)
    report.locator("[data-report-run]").click()
    expect(report).to_have_attribute("data-report-state", "failing")
    facts["read_shares"] = page.evaluate("reportCalls.length")
    facts["read_sources"] = len(sources)
    facts["read_width"] = page.evaluate("document.documentElement.scrollWidth")
    # The first runbook command must survive cold Worker startup; no earlier action opened the chat.
    page.locator('#chat .ui-step [data-chat-say="/help"]').click()
    expect(box).to_be_visible()
    page.wait_for_function("document.documentElement.dataset.chatReady === 'true'")
    expect(page.get_by_text("Help received", exact=True)).to_have_count(1)
    expect(drawer.locator("[data-chat-send]")).to_be_enabled()
    draft = "/ask 修正案を比較したい。\n未送信の下書きです。"
    box.click()
    expect(box).to_be_focused()
    box.fill(draft)
    drawer.locator("[data-chat-shut]").click()
    share.click()
    expect(page.get_by_text("Report summary received", exact=True)).to_have_count(1)
    expect(drawer.locator("[data-chat-send]")).to_be_enabled()
    payloads = page.evaluate("reportCalls.filter(call => call[0] === 'attach_test_report').map(call => JSON.parse(call[1][0]))")
    payload = payloads[0]
    facts.update({
        "first_share_count": len(payloads), "payload_keys": list(payload), "failure_count": payload["failure_count"],
        "counts": list(payload["counts"].items()),
        "failure_rows": [[i, *row] for i, row in enumerate(payload["failures"])],
        "unshared_text": [text for text in ("RAW_SUITE_SENTINEL", "MESSAGE_SENTINEL", "STACK_SENTINEL", "PREVIOUS_SENTINEL", *names[100:])
                          if text in json.dumps(payload)],
        "draft_after_share": box.input_value(),
    })
    drawer.locator("[data-chat-shut]").click()
    page.evaluate("globalThis.reportInputs = [...document.querySelectorAll('[data-report-input],[data-report-previous]')]; location.hash = 'gif'")
    expect(page.locator("#gif")).to_be_visible()
    page.evaluate("location.hash = 'chat'")
    expect(report).to_be_visible()
    facts.update({
        "current_after_return": current.input_value(), "previous_after_return": previous.input_value(),
        "draft_after_return": box.input_value(),
        "same_inputs": page.evaluate("reportInputs.every(node => node.isConnected && node === document.getElementById(node.id))"),
        "source_requests": len(sources),
    })
    # An empty draft gets an editable suggestion, never an automatic /ask or a model request.
    page.locator('#chat a[href="#tools-chat"]').click()
    box.fill("")
    drawer.locator("[data-chat-shut]").click()
    share.click()
    expect(page.get_by_text("Report summary received", exact=True)).to_have_count(2)
    suggestion = "/ask このテスト結果の不具合がわかる？"
    expect(box).to_have_value(suggestion)
    drawer.locator("[data-chat-shut]").click()
    malformed = "<testsuite><testcase>"
    current.fill(malformed)
    share.click()
    expect(note).to_contain_text("共有していません")
    calls = page.evaluate("reportCalls")
    facts.update({
        "shares_after_invalid": sum(call[0] == "attach_test_report" for call in calls),
        "commands": [[i, call[1][0]] for i, call in enumerate(call for call in calls if call[0] == "reply_html")],
        "model_questions": sum(call[0] == "ask_messages" for call in calls),
        "invalid_input": current.input_value(), "draft_after_invalid": box.input_value(),
        "model_requests": len(models), "page_errors": len(errors),
        "chat_panels": page.locator("#chat[data-ui-view]").count(),
        "report_panels": page.locator("#test-report[data-ui-view]").count(),
        "chat_instances": page.locator("[data-ui-chat]").count(),
    })
    expected = {
        "initial_drawer": False, "initial_sources": 0, "read_shares": 0, "read_sources": 0,
        "first_share_count": 1, "failure_count": 102,
        "draft_after_share": draft, "draft_after_return": draft,
        "current_after_return": report_xml, "previous_after_return": previous_xml, "same_inputs": True,
        "source_requests": 1, "shares_after_invalid": 2, "model_questions": 0,
        "invalid_input": malformed, "draft_after_invalid": suggestion,
        "model_requests": 0, "page_errors": 0, "chat_panels": 1, "report_panels": 0, "chat_instances": 1,
    }
    rules = {name: {"col": name, "op": "==", "value": value} for name, value in expected.items()}
    rules.update({name: {"col": name, "op": "set_equals", "value": value} for name, value in {
        "payload_keys": ["counts", "failures", "failure_count"], "unshared_text": [],
        "counts": [("passed", 1), ("failed", 101), ("skipped", 0), ("xfailed", 0), ("xpassed", 0), ("error", 1)],
        "failure_rows": [[i, "tests.share", name, "failure"] for i, name in enumerate(names[:100])],
        "commands": [[0, "/help"], [1, "/test-results"], [2, "/test-results"]],
    }.items()})
    rules.update({name: {"col": name, "op": "<=", "value": width} for name in ("initial_width", "read_width")})
    verdict = evaluate(facts, rules)
    assert verdict == dict.fromkeys(rules, True), (verdict, errors, models)


@pytest.mark.parametrize("width", (320, 1280))
@pytest.mark.parametrize("theme", ("github-like", "terminal"))
def test_emoji_round_trip_reuses_one_browser_receipt(page, site, width, theme):
    """One actual 🏠 ↔ 🏮 trail; named propositions and negative replays never navigate."""
    import copy
    import pysaiyanweboo as ui
    from btklib.route_trail import load_registry, resolve, validate_receipt, walk
    from scripts.cli_support import cli_args

    evaluate = cli_args.load_vendored(
        "portfolio_pythdragoras_conditions", ROOT / "vendor/pythdragoras_conditions.py"
    ).compare_conditions
    home, osaka = "/index.html#tools", "/tools/#osaka"
    destinations = ui.page_doors((site[0] / "index.html").read_text(encoding="utf-8"))
    pages = [{"id": "home", "emoji": "🏠", "route": home, "ready": {"selector": "#tools"}}]
    for entry in destinations:
        href = entry["href"]
        if not href.startswith("./tools/#"):
            continue
        ident = href.partition("#")[2]
        row = {"id": ident, "emoji": entry["emoji"], "route": href[1:]}
        if row["route"] == osaka:
            row["ready"] = {"selector": '[data-world-shell][data-world-route="osaka"]'}
        pages.append(row)
    registry = load_registry(json.dumps({"schema": "route-trail/1", "pages": pages}))
    visits = []
    page.set_viewport_size({"width": width, "height": 848})

    def navigate(tab, step):
        visits.append(step["index"])
        if step["index"] == 0:
            response = tab.goto(step["url"], wait_until="domcontentloaded", timeout=10000)
            assert response is not None and response.ok
            choose(tab, COLOURS, theme)
            tab.locator('.ui-chrome [data-menu="settings"] > summary').click()
        elif step["index"] == 1:
            tab.locator(f'.portal-card a[href=".{step["route"]}"]').click(timeout=10000)
        else:
            tab.locator('#tools-chrome a.ui-world-home').click(timeout=10000)
        expect(tab.locator("body")).to_have_attribute("data-ui-theme", theme)

    trail = "🏠 ↔ 🏮"
    plan = resolve(trail, registry, base=site[1], hash_routing=False)
    receipt = walk(page, trail, registry, base=site[1], hash_routing=False, navigate=navigate)
    expected = [site[1] + route for route in (home, osaka, home)]
    rules = {
        "success": {"col": "ok", "op": "==", "value": True},
        "round_trip": {"col": "positions", "op": "set_equals",
                       "value": list(enumerate(expected))},
        "verified": {"col": "verification", "op": "set_equals", "value": ["url+marker"]},
    }

    def propositions(evidence, execution_plan=plan):
        rows = validate_receipt(execution_plan, evidence)["steps"]
        return evaluate({
            "ok": evidence["ok"],
            "positions": [(i, row["observed_url"]) for i, row in enumerate(rows)],
            "verification": [row["verification"] for row in rows],
        }, rules)

    original = copy.deepcopy((plan, receipt))
    assert propositions(receipt) == dict.fromkeys(rules, True)
    first, middle, last = receipt["steps"]
    # Malformed receipts belong to BTK, not to the domain evaluator.
    for mutant in (
        {**receipt, "steps": [middle, first, last]},
        {**receipt, "steps": [first, middle, middle]},
        {**receipt, "steps": [first, last]},
        {**receipt, "steps": []},
        {**receipt, "steps": [first, {**middle, "verification": "url"}, last]},
        {**receipt, "completed": None},
        {**receipt, "ok": False},
        {**receipt, "steps": [first, {**middle, "id": "wrong"}, last]},
        {**receipt, "steps": [{**first, "index": False}, middle, last]},
    ):
        with pytest.raises(ValueError):
            propositions(mutant)

    # Structurally valid failure: the observed prefix is not a successful trip.
    failed = {**receipt, "ok": False, "completed": 1, "steps": [first],
              "error": {"phase": "ready", "message": "missing marker",
                        "index": 1, "route": plan[1]["route"]}}
    verdict = propositions(failed)
    assert verdict["success"] is False and verdict["round_trip"] is False

    # Even a consistent receipt and plan cannot replace the domain's marker requirement.
    weaker_plan = copy.deepcopy(plan)
    weaker_plan[1].pop("ready")
    weaker = copy.deepcopy(receipt)
    weaker["steps"][1].pop("ready")
    weaker["steps"][1]["verification"] = "url"
    assert propositions(weaker, weaker_plan) == {
        "success": True, "round_trip": True, "verified": False,
    }
    assert (plan, receipt) == original and visits == [0, 1, 2]
    evidence = ROOT / "test-results" / "route-trail"
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / f"{width}-{theme}.json").write_text(json.dumps({
        "width": width, "theme": theme, "plan": plan, "receipt": receipt, "navigations": visits,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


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
