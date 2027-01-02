"""Chromium smoke for the PSWB editor and Ironmate Office model as the one screen's framed panel (tools/#slide-studio), the 🎵 music
studio's composer beside it (tools/#listen-compose) and the ⚛️ molecule viewer (tools/#molecule)."""
import base64
import hashlib
import importlib.metadata
import importlib.util
import io
import json
import math
import os
import random
import re
import runpy
import struct
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit
import zipfile
from xml.etree import ElementTree

import pytest
from playwright.sync_api import TimeoutError as sync_api_timeout
from playwright.sync_api import expect, sync_playwright
from btk import serve_static
from btklib import gif_recorder
from btklib.workspace_ops import check_workspace_ops

SITE_READ = __import__("runpy").run_path(str(Path(__file__).resolve().parents[1] / "tools/rich_markdown.py"))["read"]   # 📄 a page of docs/site.md
PNG = __import__("runpy").run_path(str(Path(__file__).resolve().parents[1] / "vendor/png.py"))   # 🖼 DRAgoWing's stdlib PNG module (encode)
PYODIDE_BOOT_TIMEOUT_MS = 180_000   # 🐍 Cold Pyodide / worker boot only
WARM_PYODIDE_TIMEOUT_MS = 30_000    # ⚡ Already-warm worker, local asset, or non-Pyodide async render


def workspace_record(page):
    """Read the actual persisted workshop state, not a parallel model."""
    return json.loads(page.evaluate("localStorage.getItem('pswb-drafts:myon-portable-model-desk')"))


def workspace_shape(row):
    return hashlib.sha256(json.dumps(row["shape"], sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def workspace_object(events, row):
    events.append(dict(type="object", id=row["id"], shape=workspace_shape(row)))


def workspace_op(events, row, via, action):
    if action in ("stash", "recall"):
        assert row["stowed"] == (action == "stash")
    events.append(dict(type="op", id=row["id"], via=via, action=action, shape=workspace_shape(row)))


def workspace_checkpoint(events, record, kind):
    rows = record["objects"]
    events.append(dict(type=kind, objects={row["id"]: workspace_shape(row) for row in rows},
                       stashed=[row["id"] for row in rows if row["stowed"]]))


def turn_dial(page, panel, symbol, part=None, cdp=None, cam=None, observe_stopper=False):
    """☎️ A hole of the shared rotary dial turned about the middle, to just past its stopper (or ``part`` of the way), and let go: the mouse, or a finger through ``cdp``."""
    from pswlib.rotary_dial import rotary_travel
    travel = rotary_travel(symbol, panel.get_attribute("data-dial"))
    degrees = travel + 8 if part is None else travel * part
    panel.locator(".ui-rotary-dial-plate").scroll_into_view_if_needed()
    page.wait_for_timeout(400)                                                     # the plate has sprung back
    if observe_stopper:
        panel.locator(".ui-rotary-dial-plate").evaluate("""el => {
            // The canonical rotary control toggles a boolean HTML attribute: presence, not 'true'.
            const ready = () => el.hasAttribute('data-rotary-ready');
            if (ready()) throw new Error('rotary stopper still set before gesture');
            el._testReachedStopper = false;
            el._testStopperObserver = new MutationObserver(records => {
                if (ready() || records.some(r => r.oldValue !== null)) el._testReachedStopper = true;
            });
            el._testStopperObserver.observe(el, {attributes: true, attributeOldValue: true,
                attributeFilter: ['data-rotary-ready']});
        }""")
    plate, hole = panel.locator(".ui-rotary-dial-plate").bounding_box(), panel.locator(f'[data-rotary-hole="{symbol}"]').bounding_box()
    cx, cy = plate["x"] + plate["width"] / 2, plate["y"] + plate["height"] / 2
    dx, dy = hole["x"] + hole["width"] / 2 - cx, hole["y"] + hole["height"] / 2 - cy
    for n in range(17):
        a = math.radians(degrees * n / 16)
        x, y = cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)
        if cdp:
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove" if n else "touchStart", "touchPoints": [{"x": x, "y": y, "id": 0}]})
        else:
            page.mouse.move(x, y)
            if n == 0:
                page.mouse.down()
        if cam and n % 2 == 0:
            cam.snap()
    if cdp:
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    else:
        page.mouse.up()
    if cam:
        cam.hold(300)
    if observe_stopper:
        return panel.locator(".ui-rotary-dial-plate").evaluate("""el => {
            const answer = el._testReachedStopper;
            el._testStopperObserver.disconnect();
            delete el._testStopperObserver;
            delete el._testReachedStopper;
            return answer;
        }""")


def choose_library(page, source_id, value):
    menu = page.locator('.ui-world-side > details[data-menu="tool"]').filter(has=page.locator('summary', has_text="📚"))
    expect(menu).to_be_visible()
    if not menu.evaluate("d => d.open"):
        menu.locator("> summary").click()
    menu.locator(f'[data-library-source="{source_id}"] input[value="{value}"]').click()   # 📚 one press on its row, no pull-down (a kept draft leaves it unchecked)


def open_document(page, path):
    """📚 Open a shipped document from its sidebar."""
    choose_library(page, "rich-markdown-case", path.partition('#')[2] or Path(path).stem)


def scroll_strip(strip, step):
    """🎚️ Scroll a DRAgoWing strip to its ``step``-th card and wait until its scroll position and its CSS scroll-timeline
    cursor stay put for two frames in a row (snap and the timeline update a frame later): a condition, not a fixed pause.
    The frames are counted on the page itself, since the preview's sandbox runs no script of its own (no rAF inside it)."""
    read = "s => s.scrollLeft + ' ' + s.closest('.dw-scrub').querySelector('.dw-cursor').getBoundingClientRect().left"
    strip.evaluate("(s, n) => { s.scrollLeft = n * s.clientWidth }", step)
    last, same = strip.evaluate(read), 0
    for _ in range(600):
        if same >= 2:
            break
        strip.page.evaluate("() => new Promise(r => requestAnimationFrame(r))")
        now = strip.evaluate(read)
        same, last = (same + 1 if now == last else 0), now
    assert same >= 2, f"the strip's scroll and cursor never settled at {last}"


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


def saved_plan(page, *, timeout=PYODIDE_BOOT_TIMEOUT_MS):
    """🧾 The plan the 🎬 workshop saves: TOON, or JSON where the Python room cannot start. Its lengths stay as written."""
    from scripts.cli_support import toon as structure
    save = page.locator('.ui-chrome [data-menu="save"]')
    if save.get_attribute("open") is None:
        save.locator(":scope > summary").click()
    with page.expect_download(timeout=timeout) as saved:
        save.locator("[data-chrome-io-row] :is(button, a)").filter(
            has_text=page.locator("#video-save-plan").get_attribute("data-chrome-io")).click()
    kept = saved.value.path().read_bytes()
    return json.loads(kept) if saved.value.suggested_filename.endswith(".json") else structure.parse_toon(kept)


def open_song(page, texts, name="notes.toon", said=None):
    """🎼 A track of the 🎵 composer has no text to type into: its notes come from the keypad, or from a song that is opened.
    This opens one as an older TOON original, each track's notes as the text songs used to keep (degrees, note names, chord
    names, ``name = …`` parts, ``( … )*N``), with the editor's own key, tempo, order, voices, octaves and switches; song_toon
    turns the text into rows (a degree of that key, an octave and a note value each) at the door. ``said`` is what the status
    then says (the file's name; a refusal's words when the text cannot be read)."""
    editor = page.locator("#listen-compose [data-music-editor]")
    song = editor.evaluate("""root => ({key: root.querySelector('#song-key').value, bpm: Number(root.querySelector('#song-bpm').value),
        order: root.querySelector('#song-order').value, lyrics: root.querySelector('#song-lyrics').value,
        tracks: [...root.querySelectorAll('[data-song-track]')].map(box => ({id: box.dataset.trackId, name: box.querySelector('[data-track-name]').value,
            voice: box.querySelector('[data-track-voice]').value || box.querySelector('[data-track-voice]').dataset.trackVoice,
            octave: Number(box.querySelector('[data-track-octave]').value), chords: box.querySelector('[data-track-chords]').checked,
            loop: box.querySelector('[data-track-loop]').checked}))})""")
    told = lambda value: json.dumps(value, ensure_ascii=False)   # noqa: E731  (a TOON string in quotes is JSON's)
    lines = ["song:", f"  key: {told(song['key'])}", f"  bpm: {song['bpm']}", f"  order: {told(song['order'])}", f"  lyrics: {told(song['lyrics'])}",
             f"  tracks[{len(song['tracks'])}]:"]
    for track, text in zip(song["tracks"], texts, strict=True):
        lines += [f"    - id: {told(track['id'])}", f"      name: {told(track['name'])}", f"      voice: {told(track['voice'])}", f"      octave: {track['octave']}",
                  f"      chords: {'yes' if track['chords'] else 'no'}", f"      loop: {'yes' if track['loop'] else 'no'}", f"      text: {told(text)}"]
    editor.locator("#song-open-toon").set_input_files({"name": name, "mimeType": "text/plain", "buffer": ("\n".join(lines) + "\n").encode()})
    expect(editor.locator("#song-status")).to_contain_text(said or name, timeout=PYODIDE_BOOT_TIMEOUT_MS)   # 🐍 opening may boot Pyodide


def chips(track):
    """🎼 A track's notes as the page shows them: one chip a note (its degree, its octave as a small number when not 4, its note value)."""
    return track.locator("[data-note-index]").evaluate_all("chips => chips.map(chip => chip.textContent)")


def heard(track):
    """👀 What each chip sounds in the song's key (its title): shown, never kept."""
    return track.locator("[data-note-index]").evaluate_all("chips => chips.map(chip => chip.title)")


@pytest.fixture(scope="module")
def studio_origin(tmp_path_factory):
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("project_pages", root / "scripts/project_pages.py")
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    site = tmp_path_factory.mktemp("portfolio-studios")
    ironmate = root / ".test-deps/Ironmate"
    sha = subprocess.check_output(["git", "-C", str(ironmate), "rev-parse", "HEAD"], text=True).strip()
    repository = "myon-bioinformatics/Ironmate"
    receipt = pages.collect_tools(site, {repository: ironmate}, {repository: sha})   # 🧰 the tools first: the screen takes them in
    assert receipt["made"] == ["slide-studio"] and not receipt["failed"], receipt
    pages.copy_source(site)  # public static assets (including the shared home favicon) are served just as in stage()
    pages.build(site)
    assert sorted(file.relative_to(site).as_posix() for file in site.rglob("*.html") if file.parent != site / "tools/views") == [
        "404.html", "index.html", "tools/index.html",
    ]  # Published HTML remains two pages and 🧭 the error page (🗑 no /tools/slide-studio/, phone/ or pc/); hosted Ironmate documents live in views.
    # 🪶 tools/views/ holds the heavy views' markup, fetched when each is opened: pieces of the screen, not pages.
    assert not (site / "tools/ironmate").exists() and not list((site / "tools").glob("*-studio/index.html"))
    with serve_static(site) as origin:
        yield origin


@pytest.fixture(scope="module")
def playwright():
    with sync_playwright() as running:                                               # one Playwright for the file: Chromium and the engines below
        yield running


@pytest.fixture(scope="module")
def browser(playwright):
    browser = playwright.chromium.launch(channel="chromium")
    yield browser
    browser.close()


@pytest.fixture(scope="module")
def staged_chromium(playwright):
    # Match the existing staged-page launch options, not the channel-based studio fixture.
    with playwright.chromium.launch(executable_path=os.environ.get("STUDIO_CHROME")) as launched:
        yield launched
        assert not launched.contexts, "a staged browser context leaked"


@pytest.fixture(scope="module")
def molecule_chromium(playwright):
    # The software GPU flags are a distinct launch contract.
    with playwright.chromium.launch(executable_path=os.environ.get("STUDIO_CHROME"),
                                    args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]) as launched:
        yield launched
        assert not launched.contexts, "a molecule browser context leaked"


def _page(browser, origin, *, mobile=False):
    context = browser.new_context(
        viewport={"width": 390, "height": 844} if mobile else {"width": 1200, "height": 900},
        is_mobile=mobile, has_touch=mobile,
    )
    page = context.new_page()
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
    return page


def _fixture_png():
    """🖼️ 19×13, nine red columns then ten blue, encoded by the vendored png.py (zlib's default level: 81 bytes)."""
    pixels = (b"\xff\x00\x00" * 9 + b"\x00\x00\xff" * 10) * 13
    return PNG["encode_png"](PNG["Image"].frombytes("RGB", (19, 13), pixels), compress_level=-1)


def _rgba_png(width, height, rgba=(255, 0, 0, 255), *, level=-1):
    """🖼️ An RGBA PNG written here, not by a browser: one row repeated, its pixels taking the colours in turn (alpha included)."""
    pixels = bytes(rgba[i % len(rgba)] for i in range(width * 4)) * height
    return PNG["encode_png"](PNG["Image"].frombytes("RGBA", (width, height), pixels), compress_level=level)


def _studio(page, origin, name):
    """🖼️ The one screen opened at a studio's #panel, and the studio's own document (its frame)."""
    assert page.goto(f"{origin}/tools/#{name}").ok
    page.wait_for_function(f"() => document.querySelector('#{name} iframe')?.dataset.ready")
    return page.locator(f"#{name} iframe").element_handle().content_frame()


def _download(page, locator):
    with page.expect_download() as pending:
        locator.click()
    return pending.value.path().read_bytes()


def _studio_action(page, menu, action):
    drawer = page.locator(f'.ui-chrome [data-menu="{menu}"]')
    if drawer.get_attribute("open") is None:
        drawer.locator(":scope > summary").click()
    return drawer.locator(f'[data-chrome-native][data-chrome-action="{action}"]')


def _history_action(page, key):
    drawer = page.locator('.ui-chrome [data-menu="more"]')
    if drawer.get_attribute("open") is None:
        drawer.locator(":scope > summary").click()
    return drawer.locator(f'[data-chrome-history-act="{key}"]')


def _model_history(page, key):
    _history_action(page, key).click()
    drawer = page.locator('.ui-chrome [data-menu="more"]')
    if drawer.get_attribute("open") is not None:
        drawer.locator(":scope > summary").click()


def _imported(page, action, file, *, chooser_trace=None):
    row = _studio_action(page, "open", action)
    with page.expect_file_chooser() as chosen:
        row.click()
    chooser = chosen.value
    if chooser_trace is not None:
        chooser_trace.update(chooser.element.evaluate("""el => ({
            id: el.id, action: el.dataset.uiFile || "", accept: el.accept,
            inToolbar: !!el.closest("#slides-toolbar"),
            inFrame: el.ownerDocument.defaultView !== el.ownerDocument.defaultView.top
        })"""))
    chooser.set_files(file)


def test_studio_toon_in_the_manuscript_preview_and_offline_html(request, tmp_path):
    """The draft 🗃️ 例の工房 gives, a PNG, and a refused image. Only the editor needs Pyodide."""
    # In the Pages lane inspect the actual staged artifact, not a second local build.
    staged_origin = os.environ.get("STUDIO_ORIGIN")
    browser = request.getfixturevalue("staged_chromium" if staged_origin else "browser")
    studio_origin = staged_origin or request.getfixturevalue("studio_origin")
    manual = SITE_READ("docs/site.md#examples")
    expected_example = manual.split("### 📽️ 画像とスライド\n")[1].split("````markdown\n")[1].split("\n````")[0]
    png = "data:image/png;base64," + base64.b64encode(_rgba_png(320, 180, level=0)).decode()
    assert len(png) > 256 * 1024
    image = '''```toon
scene:
  width: 320
  height: 180
  layers[1]{id,kind,x,y,w,h,src}:
    photo,image,0,0,320,180,"SOURCE"
```'''
    outside = "https://example.invalid/photo.png"
    slide = image.replace("scene:", "slides[1]:").replace("\n  ", "\n    ").replace("    width:", "  - width:")
    matrix = """```toon
matrix:
  x[2]: A,B
  y[2]: 甲,乙
  z[2]:
    - [2]: 1,null
    - [2]: -2,0
```"""
    with browser.new_context(permissions=["clipboard-read", "clipboard-write"]) as context:
        page = context.new_page()
        requests = []
        page.on("request", lambda request: requests.append(request.url))
        assert page.goto(studio_origin + "/tools/#examples").ok
        expect(page.locator("#examples")).to_have_attribute("data-ui-view-ran", "", timeout=30000)
        page.locator("#examples nav a").filter(has_text="画像とスライド").click()
        section = page.locator('#examples details.ui-nav-section:has(> h3:text-is("📽️ 画像とスライド"))')
        copy = section.locator("[data-example-copy]")
        expect(copy).to_have_count(1, timeout=30000)
        page.evaluate("navigator.clipboard.writeText('TOON COPY SENTINEL')")
        copy.click()
        expect(copy).to_have_text("✅")
        example = page.evaluate("navigator.clipboard.readText()")
        assert example == expected_example
        assert example.count("\n---\n") == 1 and example.count("```toon\n") == 2
        # A literal app example belongs to the catalogue, not the running tool.
        page.locator('#examples nav a[href="#examples-maps"]').click()
        maps = page.locator("#examples details.ui-nav-section:has(> h2#examples-maps)")
        maps.locator("summary").filter(has_text="ページの表に足す").click()
        literal = maps.locator("pre code").filter(has_text="app: maps")
        expect(literal.first).to_be_visible()
        assert "places[" in literal.first.text_content()
        expect(page.locator("#maps")).to_be_hidden()
        expect(page.locator("#maps")).not_to_have_attribute("data-ui-view-ran", "")
        assert page.evaluate("uiViews.current") == "examples"
        assert not any("coordinate-route.js" in url for url in requests)
        page.close()
        # Use the clipboard result, rather than the checkout literal, as the actual draft.
        draft = "\n\n".join([image.replace("SOURCE", outside), example, matrix, slide.replace("SOURCE", png), "## 末尾"])
        page = context.new_page()
        page.on("request", lambda request: requests.append(request.url))
        assert page.goto(studio_origin + "/tools/#better-than-word").ok
        page.locator("#rich-markdown-workspace > details > summary").click()
        source = page.locator("#rich-markdown-source")
        expect(source).to_be_visible()
        expect(page.locator("#slide-studio iframe")).to_have_count(0)
        source.fill(draft)
        live = page.frame_locator("#rich-markdown-live")
        images = live.locator("img.rich-studio-image")
        expect(images).to_have_count(4, timeout=120000)
        expect(live.locator("figure.dragowing-figure svg")).to_have_count(1)
        expect(live.locator(".rich-fence-error")).to_contain_text("PNG")
        expect(live.locator("pre code")).to_contain_text(outside)
        expect(live.locator("h2")).to_have_text("末尾")
        expect(page.locator("#slide-studio")).to_be_hidden()
        assert page.evaluate("uiViews.current") == "better-than-word" and outside not in requests
        menu = page.locator('.ui-chrome [data-menu="save"]')
        menu.locator("> summary").click()
        coded = _download(page, menu.locator('[data-chrome-action="base64"]:visible'))
        assert base64.b64decode(coded) == draft.encode()
        source.fill("# 別の原稿")
        page.locator("#rich-markdown-file-base64").set_input_files(
            {"name": "draft.md.b64", "mimeType": "text/plain", "buffer": coded})
        expect(page.locator("#rich-markdown-status")).to_contain_text("draft.md.b64", timeout=60000)
        assert source.input_value() == draft
        page.locator('[data-studio-inspector="rich-markdown-inspector"]:not([open]) > summary').click()
        page.locator("#rich-markdown-layer").select_option("paged")
        expect(live.locator("section.markdown-page")).to_have_count(2, timeout=60000)
        wrong_size = draft.replace("width: 320", "width: 300", 3)
        source.fill(wrong_size)
        expect(live.locator("#page-2 .rich-fence-error")).to_contain_text("同じ幅・高さ", timeout=60000)
        expect(live.locator("#page-2 img.rich-studio-image")).to_have_count(1)
        fixed = draft.replace(outside, png).replace("変更後", "修正後")
        source.fill(fixed)
        expect(images).to_have_count(5, timeout=60000)
        expect(live.locator(".rich-fence-error")).to_have_count(0)
        expect(live.locator("#page-1 img.rich-studio-image")).to_have_count(2)
        expect(live.locator("#page-2 img.rich-studio-image")).to_have_count(3)
        urls = images.evaluate_all("imgs => imgs.map(i => i.src)")
        assert all(url.startswith("data:image/svg+xml") for url in urls)
        svg = [ElementTree.fromstring(base64.b64decode(url.split(",", 1)[1])) for url in urls]
        assert svg[0].find(".//{*}image").attrib["href"].startswith("data:image/png;base64,")
        assert ["".join(root.itertext()) for root in svg[1:4]] == ["観測記録", "変更前", "修正後"]
        for width in (320, 1280):
            page.set_viewport_size({"width": width, "height": 848})
            for theme in ("github-like", "terminal"):
                menu = page.locator('.ui-chrome [data-menu="settings"]')
                if not menu.evaluate("d => d.open"):
                    menu.locator("> summary").click()
                page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
                menu.locator("> summary").click()
                expect(live.locator("body")).to_have_attribute("data-ui-theme", theme)
                assert images.evaluate_all("imgs => imgs.every(i => i.naturalWidth === 320 && i.width <= i.parentElement.clientWidth)")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        menu = page.locator('.ui-chrome [data-menu="save"]')
        menu.locator("> summary").click()
        target = tmp_path / "pages.html"
        target.write_bytes(_download(page, menu.locator('[data-chrome-action="paged-html"]:visible')))
        expect(source).to_have_value(fixed)
        expect(page.locator("#slide-studio iframe")).to_have_count(0)      # 📽️ the room drew them: the slide editor was never loaded
        exported = context.new_page()
        exported.goto(target.as_uri())
        expect(exported.locator("script, iframe")).to_have_count(0)
        assert exported.locator(".markdown-page img.rich-studio-image").evaluate_all("imgs => imgs.map(i => i.src)") == urls
        assert exported.locator("img.rich-studio-image").evaluate_all("imgs => imgs.every(i => i.naturalWidth === 320)")
        drawing = "svg => svg.outerHTML"
        assert exported.locator("figure.dragowing-figure svg").evaluate(drawing) == live.locator("figure.dragowing-figure svg").evaluate(drawing)


@pytest.mark.parametrize("mobile", [False, True], ids=["desktop", "touch-390"])
def test_unified_studio_imports_an_image_and_undoes_it(browser, studio_origin, mobile):
    page = _page(browser, studio_origin, mobile=mobile)
    try:
        studio = _studio(page, studio_origin, "slide-studio")
        expect(studio.locator("#slides-toolbar-import")).to_be_hidden()
        expect(studio.locator("#slides-toolbar-export")).to_be_hidden()
        _imported(page, "image", {"name": "fixture.png", "mimeType": "image/png", "buffer": _fixture_png()})
        studio.wait_for_function("""() => IronmateSlideStudio.deck.slides[0].layers.some(
            layer => layer.kind === 'image' && layer.src.startsWith('data:image/png'))""")
        png = _download(page, _studio_action(page, "save", "png"))
        assert png[:8].hex() == "89504e470d0a1a0a"
        _history_action(page, 'undo').click()
        studio.wait_for_function("() => IronmateSlideStudio.deck.slides[0].layers.length === 0")
    finally:
        page.context.close()



@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_shared_history_travels_real_slide_and_holds_only_in_ram(browser, studio_origin, width, scheme):
    page = _page(browser, studio_origin, mobile=width == 320)
    page.set_viewport_size({"width": width, "height": 900})
    page.emulate_media(color_scheme=scheme)
    try:
        studio = _studio(page, studio_origin, "slide-studio")
        studio.wait_for_function("() => !!window.IronmateSlideStudio")
        count = lambda: studio.evaluate("IronmateSlideStudio.deck.slides[IronmateSlideStudio.active].layers.length")
        initial = count()
        for key in ("undo", "undo-2", "redo", "redo-2", "restore"):
            expect(_history_action(page, key)).to_be_disabled()
        expect(_history_action(page, "hold")).to_be_enabled()
        page.locator('[data-menu="more"] > summary').click()
        studio.evaluate('IronmateSlideStudio.act("rect")')
        assert count() == initial + 1
        expect(_history_action(page, "undo")).to_be_enabled()
        expect(_history_action(page, "undo-2")).to_be_disabled()
        one = studio.evaluate("IronmateSlideStudio.deck")
        studio.evaluate('IronmateSlideStudio.act("undo-2")')
        assert studio.evaluate("IronmateSlideStudio.deck") == one
        _history_action(page, "undo").click()
        assert count() == initial
        expect(_history_action(page, "redo-2")).to_be_disabled()
        studio.evaluate('IronmateSlideStudio.act("redo-2")')
        assert count() == initial
        _history_action(page, "redo").click()
        assert studio.evaluate("IronmateSlideStudio.deck") == one
        page.locator('[data-menu="more"] > summary').click()
        studio.evaluate('IronmateSlideStudio.act("rect")')
        held = studio.evaluate("IronmateSlideStudio.deck")
        before_storage = studio.evaluate("JSON.stringify({...localStorage})")
        expect(_history_action(page, "undo-2")).to_be_enabled()
        _history_action(page, "hold").click()
        assert studio.evaluate("JSON.stringify({...localStorage})") == before_storage
        expect(_history_action(page, "restore")).to_be_enabled()
        page.locator('[data-menu="more"] > summary').click()
        studio.evaluate('IronmateSlideStudio.act("rect")')
        third = studio.evaluate("IronmateSlideStudio.deck")
        _history_action(page, "undo-2").click()
        assert count() == initial + 1
        _history_action(page, "redo-2").click()
        assert studio.evaluate("IronmateSlideStudio.deck") == third
        _history_action(page, "restore").click()
        assert studio.evaluate("IronmateSlideStudio.deck") == held
        _history_action(page, "undo").click()
        assert studio.evaluate("IronmateSlideStudio.deck") == third
        _history_action(page, "redo").click()
        assert studio.evaluate("IronmateSlideStudio.deck") == held
        page.locator('[data-menu="more"] > summary').click()
        studio.locator('[data-act="text"]').click()
        sentinel = "synthetic-history-private-checkpoint"
        page.keyboard.type(sentinel)
        expect(studio.locator("#slides-edit")).to_be_focused()
        # Invoking the common menu while inline editing must retain the accepted text.
        old_url = page.url
        _history_action(page, "hold").click()
        assert page.url == old_url
        checkpoint = studio.evaluate("IronmateSlideStudio.deck")
        assert sentinel in json.dumps(checkpoint)
        page.locator('[data-menu="more"] > summary').click()
        studio.locator('[data-act="edit"]').click()
        studio.locator("#slides-edit").fill("changed after hold")
        studio.locator("#slides-edit").press("Tab")
        current = _download(page, _studio_action(page, "save", "toon"))
        assert sentinel.encode() not in current
        _history_action(page, "restore").click()
        assert studio.evaluate("IronmateSlideStudio.deck") == checkpoint
        page.evaluate("location.hash='examples'")
        page.wait_for_selector('#examples', state='visible')
        for key in ("undo", "undo-2", "redo", "redo-2", "hold", "restore"):
            expect(_history_action(page, key)).to_be_disabled()
    finally:
        page.context.close()


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_workbench_design_switch_preserves_live_deck_and_native_io(browser, studio_origin, width, scheme):
    """Image and slide actions use one routed editor and the same model after each whole design."""
    page = _page(browser, studio_origin, mobile=width == 320)
    page.set_viewport_size({"width": width, "height": 900})
    page.emulate_media(color_scheme=scheme)
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)[:240]) if len(page_errors) < 8 else None)
    try:
        studio = _studio(page, studio_origin, "slide-studio")
        studio.wait_for_function("() => !!window.IronmateSlideStudio")
        choice = studio.locator("#workbench-design")
        expect(choice).to_be_visible()
        expect(studio.locator("#pixel-library")).to_be_hidden()
        expect(page.locator('[data-library-source="pixel-library"]')).to_have_count(1)
        expect(page.locator('[data-library-source="workbench-design"]')).to_have_count(0)
        choice.select_option("standard")
        if width > 960:                                  # 📚 #808: the dock's library opens over the slide, not over ↩️ ↪️ beside it
            library = page.locator('.ui-world-side > details[data-menu="tool"]').filter(has=page.locator("summary", has_text="📚"))
            library.locator("> summary").click()
            panel = library.locator("> .ui-world-panel")
            expect(panel).to_be_visible()
            for act in ("undo-2", "undo", "redo", "redo-2", "hold", "restore"):
                expect(studio.locator(f'[data-act="{act}"]')).to_be_hidden()  # one hosted control, not two
            library.locator("> summary").click()
            expect(panel).to_be_hidden()
            expect(_history_action(page, "hold")).to_be_enabled()
            expect(_history_action(page, "restore")).to_be_disabled()
            page.locator('[data-menu="more"] > summary').click()
        # Capture the actual synthetic file change before the native toolbar clears its input.
        # Only metadata is recorded; never log the fixture bytes or the rendered image.
        studio.evaluate("""() => {
            window.workbenchFixtureChanges = [];
            document.addEventListener("change", e => {
                const el = e.target;
                if (el.tagName !== "INPUT" || el.type !== "file" || window.workbenchFixtureChanges.length >= 4) return;
                window.workbenchFixtureChanges.push({
                    id: el.id, action: el.dataset.uiFile || "",
                    files: [...(el.files || [])].slice(0, 2).map(f => ({name: f.name, type: f.type, size: f.size,
                                                                         sameRealmBlob: f instanceof Blob}))
                });
            }, true);
        }""")
        chooser_trace = {}
        try:
            _imported(page, "image", {"name": "fixture.png", "mimeType": "image/png", "buffer": _fixture_png()},
                      chooser_trace=chooser_trace)
            studio.wait_for_function("""() => IronmateSlideStudio.deck.slides[0].layers.some(
                layer => layer.kind === 'image' && layer.src.startsWith('data:image/png'))""")
        except sync_api_timeout as error:
            # Keep the existing wait and native chooser. Expose why the actual route did not
            # produce the expected PNG rather than retrying or hiding an import failure.
            try:
                state = studio.evaluate("""() => {
                    const status = document.getElementById("slides-status"), model = window.IronmateSlideStudio;
                    return {
                        changes: window.workbenchFixtureChanges,
                        readyState: document.readyState,
                        status: status ? {error: status.dataset.error, code: status.dataset.code,
                            text: status.textContent.slice(0, 160)} : null,
                        active: model?.active, selected: model?.selected,
                        layers: model?.deck.slides.slice(0, 4).map(s => ({
                            count: s.layers.length,
                            kinds: s.layers.slice(0, 8).map(l => ({
                                kind: l.kind, png: l.kind === "image" && l.src?.startsWith("data:image/png")
                            }))
                        }))
                    };
                }""")
            except Exception as inspection_error:
                state = {"inspection_error": str(inspection_error)[:240]}
            raise AssertionError(f"Native PNG import did not settle: chooser={chooser_trace!r}, "
                                 f"frame={state!r}, page_errors={page_errors!r}") from error
        assert chooser_trace["action"] == "image" and chooser_trace["inToolbar"] and chooser_trace["inFrame"]
        imported = studio.evaluate("window.workbenchFixtureChanges.at(-1)")
        assert imported["action"] == "image" and len(imported["files"]) == 1
        assert {k: imported["files"][0][k] for k in ("name", "type", "size")} == {
            "name": "fixture.png", "type": "image/png", "size": 81,
        }
        assert len(_fixture_png()) == 81
        status = studio.locator("#slides-status")
        expect(status).to_have_attribute("data-error", "false")
        assert "text is not iterable" not in status.inner_text()
        studio.locator('[data-act="text"]').click()
        page.keyboard.type("Design fixture")
        studio.wait_for_function("""() => IronmateSlideStudio.deck.slides[0].layers.some(
            layer => layer.kind === 'text' && layer.text === 'Design fixture')""")
        before = studio.evaluate("IronmateSlideStudio.deck")
        active, selected = studio.evaluate("[IronmateSlideStudio.active, IronmateSlideStudio.selected]")
        studio.evaluate("""() => { window.designNodes = ["slides-stage", "slides-grid", "slides-edit", "grid"].map(id => document.getElementById(id)); }""")
        for preset, labels, gap, first in (
            ("compact", "words", "8px", "status"), ("cards", "words", "16px", "library"),
            ("standard", "words", "16px", "library"),
        ):
            choice.select_option(preset)
            expect(studio.locator("body")).to_have_attribute("data-ui-design", preset)
            expect(studio.locator("body")).to_have_attribute("data-ui-labels", labels)
            assert studio.evaluate("""() => getComputedStyle(document.querySelector(".slides-deck")).gap""") == gap
            assert studio.evaluate("""() => document.querySelector("[data-ui-design-workspace]").firstElementChild.dataset.uiDesignRegion""") == first
            assert studio.evaluate("""() => window.designNodes.every((node, i) => node && node === document.getElementById(["slides-stage", "slides-grid", "slides-edit", "grid"][i]))""")
            assert studio.evaluate("IronmateSlideStudio.deck") == before
            assert studio.evaluate("[IronmateSlideStudio.active, IronmateSlideStudio.selected]") == [active, selected]
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
            assert studio.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            if preset == "cards":
                deck = studio.locator(".slides-deck").bounding_box()
                stage = studio.locator("#slides-stage").bounding_box()
                assert deck and stage
                if width == 1280:
                    assert abs(deck["width"] - 400) <= 1
                    assert deck["x"] >= stage["x"] + stage["width"] - 1
                else:
                    assert deck["y"] >= stage["y"] + stage["height"] - 1
                    assert deck["width"] <= width + 1
                assert studio.evaluate("""() => {
                    const groups = [...document.querySelectorAll("#slides-toolbar [data-ui-group]")]
                        .filter(row => !row.hidden && row.getClientRects().length);
                    return groups.length > 0 && groups.every(row =>
                        getComputedStyle(row).borderTopStyle === "solid" && row.scrollWidth <= row.clientWidth + 1);
                }""")
                studio.locator('[data-act="grid"]').click()
                expect(studio.locator("#slides-grid")).to_be_visible()
                studio.locator('[data-act="grid"]').click()
                expect(studio.locator("#slides-grid")).to_be_hidden()
                assert studio.evaluate("IronmateSlideStudio.deck") == before
        studio.locator('[data-act="grid"]').click()
        expect(studio.locator("#slides-grid")).to_be_visible()
        studio.locator('[data-act="grid"]').click()
        expect(studio.locator("#slides-grid")).to_be_hidden()
        assert studio.evaluate("IronmateSlideStudio.deck") == before
        for preset in ("compact", "cards"):
            choice.select_option(preset)
            assert _download(page, _studio_action(page, "save", "png"))[:8].hex() == "89504e470d0a1a0a"
            saved = _download(page, _studio_action(page, "save", "toon"))  # offline JSON fallback is the real native save action
            assert json.loads(saved) == before
        _history_action(page, 'undo').click()
        studio.wait_for_function("deck => JSON.stringify(IronmateSlideStudio.deck) !== JSON.stringify(deck)", arg=before)
        _imported(page, "open", {"name": "fixture.json", "mimeType": "application/json", "buffer": saved})
        studio.wait_for_function("""() => IronmateSlideStudio.deck.slides[0].layers.some(
            layer => layer.kind === 'text' && layer.text === 'Design fixture')""")
        assert studio.evaluate("IronmateSlideStudio.deck") == before
        expect(choice).to_have_value("cards")
        assert not any("text is not iterable" in error for error in page_errors), page_errors
    finally:
        page.context.close()


@pytest.mark.parametrize("mobile", [False, True], ids=["desktop", "touch-390"])
def test_studio_csp_admits_the_tools_chrome(browser, studio_origin, mobile):
    """🧰 A studio allows neither inline scripts nor inline styles but by their hashes (❓ 💡 its manuscript's help), and keeps that
    CSP whole in its frame: the screen's chrome and
    🚪 Door-to-Door are outside it, so the board's clock runs and its buttons are drawn (🗒️: 48px at the edge of a desktop, 40px in a
    phone's header), and the studio reports no CSP refusal."""
    page = _page(browser, studio_origin, mobile=mobile)
    try:
        blocked = []
        page.on("console", lambda message: blocked.append(message.text) if "Content Security Policy" in message.text else None)
        studio = _studio(page, studio_origin, "slide-studio")
        policy = studio.evaluate("document.querySelector('meta[http-equiv=Content-Security-Policy]').content")
        scripts = re.search(r"script-src ([^;]*);", policy)[1].split()       # ❓ 💡 the manuscript's help: only by their hashes
        assert scripts[:3] == ["'self'", "https://myon-bioinformatics.github.io", "'wasm-unsafe-eval'"] and all(s.startswith("'sha256-") for s in scripts[3:]), scripts
        # Japanese handwriting compiles local WASM, never arbitrary JS or external workers/fetch.
        assert "'unsafe-eval'" not in scripts and "'unsafe-inline'" not in scripts
        assert re.search(r"(?:^|; )worker-src ([^;]+);", policy)[1].split() == ["'self'"]
        assert re.search(r"(?:^|; )connect-src ([^;]+);", policy)[1].split() == ["'self'"]
        expect(page.locator(".ui-chrome [data-clock]")).to_have_text(re.compile(r"^\d\d:\d\d:\d\d$"))
        box = page.locator('.ui-chrome [data-menu="spots"] > summary').bounding_box()
        assert (box["width"], box["height"]) == ((40, 40) if mobile else (48, 48)), box
        assert page.evaluate("getComputedStyle(document.querySelector('.ui-chrome .ui-board-run')).animationDuration") != "24s"   # set by the script
        page.locator('.ui-chrome [data-menu="spots"] > summary').click()
        expect(page.locator(".ui-chrome .ui-world-spots a[aria-current=page]")).to_have_text(re.compile("^📍"))   # 🗒️ this page, then its sections
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0
        door = page.locator(".ui-door-foot [data-door-select]")                 # 🚪 Door-to-Door's sheet and module are listed too
        assert door.is_visible() and door.bounding_box()["height"] == 40 and door.input_value() == "../tools/#slide-studio"
        assert blocked == [], blocked
    finally:
        page.context.close()


@pytest.mark.parametrize("mobile", [False, True], ids=["desktop", "touch-390"])
def test_the_one_slide_editor_opens_a_deck_and_exports_pptx(browser, studio_origin, mobile):
    """📽️ /tools/slide-studio/ is Ironmate's one slide editor, phone-first and the same page on a PC."""
    from io import BytesIO

    page = _page(browser, studio_origin, mobile=mobile)
    try:
        studio = _studio(page, studio_origin, "slide-studio")
        studio.wait_for_function("() => !!window.IronmateSlideStudio")
        assert studio.locator('[data-testid="portfolio-back"]').count() == 0
        expect(page.locator(".ui-chrome a.ui-world-home")).to_have_count(1)
        studio.locator('[data-act="text"]').click()
        page.keyboard.type("Portfolio fixture")
        # 📜 📤 TOON with the Python runtime out of reach (this page reaches only the site): the same deck is kept as JSON
        with page.expect_download(timeout=30000) as pending:
            _studio_action(page, "save", "toon").click()
        assert pending.value.suggested_filename == "ironmate-slides.json"
        assert json.loads(pending.value.path().read_bytes())["slides"][0]["layers"][0]["text"] == "Portfolio fixture"
        # … and with it in reach, the screen's 💾 room answers the editor's ui-toon ask with Ironmate's dump_toon (a .toon original)
        studio.locator("#workbench-design").select_option("compact")
        runtime = page.evaluate("JSON.parse(document.querySelector('#save-config').textContent).pyodide")
        page.route(runtime + "**", lambda route: route.continue_())                    # the last route registered is tried first
        with page.expect_download(timeout=PYODIDE_BOOT_TIMEOUT_MS) as pending:
            _studio_action(page, "save", "toon").click()
        assert pending.value.suggested_filename == "ironmate-slides.toon"
        from scripts.cli_support import toon as structure
        deck = structure.parse_toon(pending.value.path().read_bytes())
        assert deck["schema"] == "ironmate-slide-deck/1" and deck["slides"][0]["layers"][0]["text"] == "Portfolio fixture"
        deck["slides"][0]["layers"][0]["text"] = "Imported fixture title"
        _imported(page, "open", {"name": "fixture.toon", "mimeType": "text/plain", "buffer": structure.dump_toon(deck).encode()})
        studio.wait_for_function("() => IronmateSlideStudio.deck.slides[0].layers[0].text === 'Imported fixture title'", timeout=60000)
        deck["slides"][0]["layers"][0]["text"] = "Imported JSON title"                # 📥 JSON still opens
        _imported(page, "open", {"name": "fixture.json", "mimeType": "application/json", "buffer": json.dumps(deck).encode()})
        studio.wait_for_function("() => IronmateSlideStudio.deck.slides[0].layers[0].text === 'Imported JSON title'")
        deck["slides"][0]["layers"][0]["text"] = "Imported fixture title"
        _imported(page, "open", {"name": "fixture.json", "mimeType": "application/json", "buffer": json.dumps(deck).encode()})
        studio.wait_for_function("() => IronmateSlideStudio.deck.slides[0].layers[0].text === 'Imported fixture title'")
        pptx = _download(page, _studio_action(page, "save", "pptx"))
        with zipfile.ZipFile(BytesIO(pptx)) as office:
            xml = ElementTree.fromstring(office.read("ppt/slides/slide1.xml"))
            text = [node.text for node in xml.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}t")]
            assert "Imported fixture title" in text
    finally:
        page.context.close()


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["modern", "github-like"])
def test_slide_tabs_share_the_deck_and_history(browser, studio_origin, width, theme):
    """The published iframe uses PSWB's tabs, the actual Ironmate deck, and one history."""
    page = _page(browser, studio_origin, mobile=width == 320)
    page.set_viewport_size({"width": width, "height": 900})
    try:
        studio = _studio(page, studio_origin, "slide-studio")
        studio.wait_for_function("() => !!window.IronmateSlideStudio")
        page.click('.ui-chrome [data-menu="settings"] > summary')
        page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
        expect(studio.locator("body")).to_have_attribute("data-ui-theme", theme)
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        if settings.get_attribute("open") is not None:
            settings.locator("summary").first.click()

        slide_tabs = studio.locator("[data-ui-artifact-tab]")
        add = studio.locator("#slides-tab-add")
        def act(name, value=None):
            return studio.evaluate("([n,v]) => v === null ? IronmateSlideStudio.act(n) : IronmateSlideStudio.act(n,v)", [name, value])
        def order():
            return studio.evaluate("IronmateSlideStudio.deck.slides.map(s => s.layers.map(l => l.text))")
        def active():
            return studio.evaluate("IronmateSlideStudio.active")

        act("emoji", "A")
        for title in ("B", "C"):
            add.click()
            act("emoji", title)
        assert order() == [["A"], ["B"], ["C"]] and active() == 2
        expect(slide_tabs.nth(2)).to_have_attribute("aria-current", "page")
        studio.locator('[data-act="slide-up"]').click()
        assert order() == [["A"], ["C"], ["B"]] and active() == 1
        act("undo")
        assert order() == [["A"], ["B"], ["C"]] and active() == 2
        act("redo")
        assert order() == [["A"], ["C"], ["B"]] and active() == 1

        studio.locator("#slides-tab-list").click()
        expect(studio.locator("#slides-pages")).to_be_visible()
        studio.locator("#slides-pages button").last.click()
        expect(studio.locator("#slides-pages")).to_be_hidden()
        assert active() == 2
        slide_tabs.nth(2).press("ArrowRight")  # wraps once, focus stays on the chosen tab
        assert active() == 0
        expect(slide_tabs.nth(0)).to_be_focused()
        pager = studio.locator("#slides-pager")
        pin = pager.locator("xpath=..").locator("[data-ui-operation-pin]")
        pin.click()
        pager.locator('[data-ui-pager-part="next"]').click()
        assert active() == 1
        expect(slide_tabs.nth(1)).to_have_attribute("aria-current", "page")
        pager.locator('[data-ui-pager-part="prev"]').click()
        assert active() == 0
        pin.click()
        if width == 1280:
            slide_tabs.nth(0).drag_to(slide_tabs.nth(2))
            assert order() == [["C"], ["B"], ["A"]] and active() == 2
            act("undo")
            assert order() == [["A"], ["C"], ["B"]]
        else:
            # Real Chromium touch input over the blank upper part of the frame's stage.
            stage = studio.locator("#slides-stage")
            stage.scroll_into_view_if_needed()
            box = stage.bounding_box()
            x, y = box["x"] + .82 * box["width"], box["y"] + .1 * box["height"]
            session = page.context.new_cdp_session(page)
            session.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
            session.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x - 64, "y": y}]})
            session.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            session.detach()
            studio.wait_for_function("IronmateSlideStudio.active === 1")
        act("slide-copy")
        assert len(order()) == 4
        studio.locator("[data-ui-artifact-close]:visible").click()
        assert len(order()) == 3
        expected, index = order(), active()
        # The existing original/export and reload must retain the reordered deck.
        with page.expect_download() as pending:
            act("toon")
        saved = json.loads(pending.value.path().read_bytes())
        assert [[l["text"] for l in s["layers"]] for s in saved["slides"]] == expected
        page.reload()
        page.wait_for_function("() => document.querySelector('#slide-studio iframe')?.dataset.ready")
        studio = page.locator("#slide-studio iframe").element_handle().content_frame()
        studio.wait_for_function("() => !!window.IronmateSlideStudio")
        assert order() == expected and active() == index
        for _ in range(17):
            act("slide-add")
        expect(studio.locator("#slides-tab-add")).to_be_disabled()
        assert len(order()) == 20
        assert studio.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        if width == 320:
            assert studio.locator("#slides-tabs").evaluate("el => el.scrollWidth > el.clientWidth")
    finally:
        page.context.close()


@pytest.mark.parametrize("mobile", [False, True], ids=["desktop", "touch-390"])
def test_slide_editor_alternate_toon_layout_preserves_native_actions(browser, tmp_path, monkeypatch, mobile):
    """Rebuild the existing workbench with a changed manuscript order; no additional public route."""
    from scripts import publish_slide_studio as publisher

    root = Path(__file__).resolve().parents[1]
    source = SITE_READ("docs/site.md#slide-studio")
    source = re.sub(r"\ndesign\[[^\n]*\n(?:[ ]+[^\n]*\n)+(?=```)", "\n", source, count=1)
    assert publisher.slide_app(source)[1] is None
    changed = source.replace("page[2]: canvas,deck", "page[2]: deck,canvas").replace(
        "deck[7]: library,editor,pager,status,toolbar,paste,pixel", "deck[7]: toolbar,library,editor,pager,status,paste,pixel")
    assert source != changed
    output = tmp_path / "studio"
    publisher.publish(root / ".test-deps/Ironmate", output, manuscript=changed)
    with serve_static(output) as origin:
        page = _page(browser, origin, mobile=mobile)
        try:
            assert page.goto(origin + "/").ok
            page.wait_for_function("() => !!window.IronmateSlideStudio")
            assert page.evaluate("""() => !!(document.querySelector('.slides-deck').compareDocumentPosition(document.getElementById('slides-stage')) & Node.DOCUMENT_POSITION_FOLLOWING)
                && !!(document.querySelector('#slides-toolbar').compareDocumentPosition(document.getElementById('pixel-library')) & Node.DOCUMENT_POSITION_FOLLOWING)""")
            page.locator('[data-act="text"]').click()
            slide_index, text_id = page.evaluate("() => [IronmateSlideStudio.active, IronmateSlideStudio.selected]")
            assert isinstance(slide_index, int) and isinstance(text_id, str) and text_id
            page.keyboard.type("TOON arranged fixture")
            page.locator('[data-act="grid"]').click()
            expect(page.locator("#slides-grid")).to_be_visible()
            expect(page.locator("#slides-grid #slides-stage")).to_have_count(1)
            page.locator('[data-act="grid"]').click()
            expect(page.locator("#slides-grid")).to_be_hidden()
            expect(page.locator("#slides-stage + #slides-grid")).to_have_count(1)
            with page.expect_download() as pending:
                page.evaluate("() => IronmateSlideStudio.act('toon')")  # standalone: JSON fallback from the same native action
            download = pending.value
            assert download.suggested_filename == "ironmate-slides.json"
            deck = json.loads(download.path().read_bytes())
            layers = [layer for layer in deck["slides"][slide_index]["layers"] if layer["id"] == text_id]
            assert len(layers) == 1 and layers[0]["kind"] == "text" and layers[0]["text"] == "TOON arranged fixture"
        finally:
            page.context.close()


@pytest.mark.parametrize("mobile", [False, True], ids=["desktop", "touch-390"])
def test_pixel_art_in_unified_editor_exports_svg_and_undoes(browser, studio_origin, mobile):
    """A pixel grid is placed in the shared editor, exported and undone via Portfolio on both layouts."""
    page = _page(browser, studio_origin, mobile=mobile)
    try:
        studio = _studio(page, studio_origin, "slide-studio")
        picker = studio.locator("#pixel-library")
        expect(picker).to_be_hidden()
        choose_library(page, "pixel-library", "triangle")  # opening the library entry also opens the pixel editor
        studio.wait_for_function("() => !!window.IronmateWorkbench?.grid")
        expect(studio.locator("#mask")).to_have_value("triangle")
        assert studio.locator("#pixel-editor").evaluate("el => el.open")
        triangle = studio.locator("#grid").evaluate("el => el.toDataURL()")
        choose_library(page, "pixel-library", "diamond")
        expect(studio.locator("#mask")).to_have_value("diamond")
        assert studio.locator("#grid").evaluate("el => el.toDataURL()") != triangle
        studio.locator("#generate").click()  # the existing manual control remains usable
        # Native save/reopen preserves procedural_mask, but the reopened
        # work must be protected when the host's shared library chooses a shape.
        grid = studio.evaluate("IronmateWorkbench.grid")
        with page.expect_download(timeout=30000) as pending:                          # 📜 the Python room is out of reach here: the same grid as JSON
            studio.locator("#grid-toon").click()
        assert pending.value.suggested_filename == "ironmate-grid.json"
        data = pending.value.path().read_bytes()
        assert json.loads(data) == grid
        assert grid["resampling"] == "procedural_mask"
        studio.locator("#grid-file").set_input_files({
            "name": "ironmate-grid.json", "mimeType": "application/json", "buffer": data,
        })
        expect(studio.locator("#pixel-status")).to_have_text("グリッドを読み込みました。")
        assert studio.evaluate("IronmateWorkbench.grid") == grid
        decisions, dialogs = [False, True], []

        def answer(dialog):
            dialogs.append(dialog.type)
            if decisions and decisions.pop(0):
                dialog.accept()
            else:
                dialog.dismiss()

        page.on("dialog", answer)
        choose_library(page, "pixel-library", "triangle")
        assert dialogs == ["confirm"]
        assert studio.evaluate("IronmateWorkbench.grid") == grid
        expect(picker).to_have_value("diamond")
        choose_library(page, "pixel-library", "triangle")
        studio.wait_for_function("() => IronmateWorkbench.grid.mask === 'triangle'")
        assert dialogs == ["confirm", "confirm"] and not decisions
        studio.locator("#undo-grid").click()
        studio.wait_for_function("() => IronmateWorkbench.grid.mask === 'diamond'")
        assert studio.evaluate("IronmateWorkbench.grid") == grid
        assert studio.evaluate("IronmateWorkbench.edited")
        page.remove_listener("dialog", answer)
        before = studio.evaluate("IronmateSlideStudio.deck.slides[IronmateSlideStudio.active].layers.length")
        studio.locator("#place-grid").click()
        studio.wait_for_function(
            """n => IronmateSlideStudio.deck.slides[IronmateSlideStudio.active].layers.length === n + 1""", arg=before
        )
        art = studio.evaluate("IronmateSlideStudio.deck.slides[IronmateSlideStudio.active].layers.at(-1)")
        assert art["kind"] == "image" and art["sampling"] == "pixelated"
        svg = _download(page, _studio_action(page, "save", "svg"))
        assert b"<svg" in svg[:1024]
        _history_action(page, 'undo').click()
        studio.wait_for_function(
            """n => IronmateSlideStudio.deck.slides[IronmateSlideStudio.active].layers.length === n""", arg=before
        )
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    finally:
        page.context.close()


@pytest.mark.parametrize("mobile", [False, True], ids=["desktop", "touch-390"])
@pytest.mark.parametrize("route", ["home", "slide-studio/"])
def test_studio_has_one_tools_destination(browser, studio_origin, mobile, route):
    page = _page(browser, studio_origin, mobile=mobile)
    try:
        if route == "home":
            assert page.goto(studio_origin + "/tools/#home").ok
        else:
            _studio(page, studio_origin, route.removesuffix("/"))
        target = studio_origin + "/index.html#tools"
        links = page.locator("a[href]").evaluate_all(  # Include hidden anchors, not only visible ones.
            "(anchors, target) => anchors.filter(a => a.href === target).length", target
        )
        assert links == 1
        home = page.locator(".ui-chrome a.ui-world-home")
        expect(home).to_be_visible()
        icon = home.locator("img.ui-world-favicon")
        expect(home).to_have_count(1)
        expect(page.locator(".ui-chrome .ui-gaze")).to_have_count(0)
        if route == "home":
            expect(icon).to_be_visible()
            page.wait_for_function("() => document.querySelector('img.ui-world-favicon')?.naturalWidth === 32")
            assert icon.evaluate("e => [e.width, e.height]") == [32, 32]
        else:
            expect(icon).to_be_hidden()
            expect(home.locator("[data-header-glyph]")).to_have_text("📽️")
        expect(icon).to_have_attribute("alt", "")
        assert home.get_attribute("aria-label")
        home.click()
        page.wait_for_url(target)
    finally:
        page.context.close()


def _stub_device_reader(page):
    # Only the device audio boundary is stubbed; the deployed PSWB reader, DOM,
    # sentence traversal, navigation, operation bar and highlights stay real.
    page.add_init_script(r"""
    const state=window.voiceFixture={spoken:[],stops:0,paused:false,active:null};
    const synth=new EventTarget(),voice={voiceURI:'fixture-ja',name:'Device Japanese',lang:'ja-JP',localService:true};
    synth.getVoices=()=>[voice];
    Object.defineProperty(synth,'paused',{get:()=>state.paused});
    synth.speak=utter=>{
      if(!utter.voice?.localService)throw Error('not a device voice');
      if(!utter.text)return;
      state.spoken.push(utter.text);state.active=utter;queueMicrotask(()=>utter.onstart?.());
    };
    synth.cancel=()=>{state.stops++;state.active=null;state.paused=false};
    synth.pause=()=>{state.paused=true};synth.resume=()=>{state.paused=false};
    Object.defineProperty(window,'speechSynthesis',{value:synth,configurable:true});
    Object.defineProperty(window,'SpeechSynthesisUtterance',{value:class{constructor(text){this.text=text}},configurable:true});
    """)


@pytest.mark.skipif("chromium" not in os.environ.get("STUDIO_BROWSERS", "chromium").split(","), reason="Uses the existing staged Chromium fixture")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_read_aloud_slide_reads_only_the_canonical_framed_manuscript(staged_chromium, request, width, theme):
    """The actual slide frame reads its visible author introduction, never the user's deck."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 900}, has_touch=width < 500) as context:
        page = context.new_page()
        _stub_device_reader(page)
        studio = _studio(page, origin, "slide-studio")
        studio.wait_for_function("() => !!window.IronmateSlideStudio")
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator("[data-ui-read-voice]").select_option("fixture-ja")
        settings.locator(":scope > summary").click()
        source = studio.locator(".tool-manuscript[data-at=top]>article[data-ui-read-source]")
        intro = "文字・図形・画像を置いてスライドを作り、PowerPoint や PNG などに書き出せます。"
        expect(source).to_have_count(1)
        expect(source).to_have_text(intro)
        expect(studio.locator("[data-ui-read-source]")).to_have_count(1)
        # A real, authored deck canary must remain untouched and never spoken.
        studio.evaluate("IronmateSlideStudio.act('emoji','VOICE TEST PRIVATE DECK')")
        deck = studio.evaluate("JSON.stringify(IronmateSlideStudio.deck)")
        assert "VOICE TEST PRIVATE DECK" in deck
        panel = page.locator("[data-ui-read]")
        start = page.locator("[data-ui-read-start]")
        start.click()
        expect(panel).to_have_attribute("data-state", "reading")
        mark = source.locator("[data-ui-reading]")
        expect(mark).to_have_text(intro)
        page.wait_for_function("voiceFixture.spoken.length>0")
        assert page.evaluate("voiceFixture.spoken") == [intro]
        assert studio.evaluate("JSON.stringify(IronmateSlideStudio.deck)") == deck
        assert mark.evaluate("el=>getComputedStyle(el).outlineStyle") == "solid"
        assert not page.evaluate("CSS.highlights.has('pswb-read-sentence')")
        assert studio.evaluate("[...CSS.highlights.get('pswb-read-sentence')].map(r=>r.toString()).join('')") == intro
        panel.locator("[data-read=stop]").click()
        expect(panel).to_have_attribute("data-state", "off")
        expect(mark).to_have_count(0)
        assert not studio.evaluate("CSS.highlights.has('pswb-read-sentence')")
        page.evaluate("""() => {
            const frame=document.querySelector('#slide-studio iframe');
            window.heldReadDocument=frame.contentDocument;
            window.heldReadRegistry=frame.contentWindow.CSS.highlights;
        }""")
        start.click()
        expect(mark).to_have_text(intro)
        page.wait_for_function("heldReadRegistry.has('pswb-read-sentence')")
        page.evaluate("location.hash='molecule'")
        page.wait_for_function("""() => window.uiViews?.current==='molecule' &&
            document.querySelector('[data-ui-read]').dataset.state==='off' &&
            !heldReadRegistry.has('pswb-read-sentence') && !heldReadDocument.querySelector('[data-ui-reading]')""")


@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_long_workshop_intro_discloses_one_source(staged_chromium, request, width, theme):
    """The actual face panel keeps three topics, the explicit caveat, full source and one real reader."""
    from pswlib.assets import asset_text
    from pswlib.chrome import READ_ALOUD_JS
    from scripts.cli_support import rich_markdown as rich

    def function(source, name, end):
        first = source.index("export function " + name)
        return source[first:source.index(end, first)].replace("export function", "function", 1)

    reader = function(READ_ALOUD_JS, "readAloudBlocks", "// One preference")
    exporter = function(asset_text("chrome.js"), "pageMarkdown", "/** Native field hints")
    read = "(el)=>{" + reader + ";return readAloudBlocks(el).map(row=>row.text)}"
    export = "(el)=>{" + exporter + ";return pageMarkdown(el)}"
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 900}, has_touch=width < 500) as context:
        page = context.new_page()
        _stub_device_reader(page)
        assert page.goto(origin + "/tools/#round-face-studio").ok
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator("[data-ui-read-voice]").select_option("fixture-ja")
        settings.locator(":scope > summary").click()
        article = page.locator("#round-face-studio-panel .tool-manuscript[data-at=top]>article")
        para = article.locator(".app-intro-topics>p")
        toggle = article.locator("details>summary")
        expect(toggle).to_be_visible()
        before_markup = article.evaluate("el=>el.innerHTML")
        full = para.text_content()
        sentences = re.findall(r".*?。", full)
        assert len(sentences) == 7
        assert article.evaluate(read) == [sentences[i] for i in (0, 1, 3, 5)]
        export_compact = article.evaluate(export)
        face = page.locator("#round-face-studio-panel [data-face-preview]")
        compact_height, compact_face = article.bounding_box()["height"], face.bounding_box()["y"]
        # Compare the same real app with the former, unmodified original paragraph.
        source = rich.read("docs/site.md#round-face-studio").partition("\n")[2]
        source = source[:rich._app_fences(source, "round-face-studio")[0].start()].strip()
        original = rich.render_fragment(source, build_time={}).strip()
        article.evaluate("(el,html)=>el.innerHTML=html", original)
        old_height, old_face = article.bounding_box()["height"], face.bounding_box()["y"]
        assert article.evaluate(export) == export_compact
        if width < 500:
            assert compact_height < old_height and compact_face < old_face
        article.evaluate("(el,html)=>el.innerHTML=html", before_markup)
        if width < 500:
            toggle.tap()
        else:
            toggle.focus()
            page.keyboard.press("Enter")
        expect(article.locator("details")).to_have_attribute("open", "")
        assert para.inner_text() == full and article.evaluate(read) == sentences
        assert article.evaluate(export) == export_compact
        para.evaluate("el=>el.setAttribute('data-ui-reading','')")
        toggle.click()
        assert para.inner_text() == full
        expect(toggle.locator(".app-intro-wait")).to_be_visible()
        expect(toggle.locator(".app-intro-more")).to_be_hidden()
        para.evaluate("el=>el.removeAttribute('data-ui-reading')")
        expect(toggle.locator(".app-intro-wait")).to_be_hidden()
        expect(toggle.locator(".app-intro-more")).to_be_visible()
        assert article.evaluate(read) == [sentences[i] for i in (0, 1, 3, 5)]
        assert article.evaluate(export) == export_compact
        assert para.evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        page.emulate_media(media="print")
        assert para.evaluate("el=>[...el.children].every(n=>getComputedStyle(n).display!=='none')")
        assert toggle.evaluate("el=>getComputedStyle(el.parentElement).display==='none'")
        page.emulate_media(media="screen")
        # Start from a genuinely expanded description. Advance to the originally
        # omitted third sentence without synthesizing or altering the source DOM.
        toggle.click()
        panel = page.locator("[data-ui-read]")
        page.locator("[data-ui-read-start]").click()
        expect(panel).to_have_attribute("data-state", "reading")
        page.wait_for_function("voiceFixture.spoken.length>0")
        def move(action):
            count = page.evaluate("voiceFixture.spoken.length")
            panel.locator("[data-read=" + action + "]").click()
            page.wait_for_function("n=>voiceFixture.spoken.length>n", arg=count)
            return page.evaluate("voiceFixture.spoken.at(-1)")
        for _ in range(30):
            if page.evaluate("voiceFixture.spoken.at(-1)") == sentences[2]:
                break
            move("next")
        else:
            pytest.fail("the original third sentence was not reached by the real reader")
        supports_ranges = page.evaluate("typeof Highlight==='function' && !!globalThis.CSS?.highlights")
        def check_active(sentence):
            expect(para).to_have_attribute("data-ui-reading", "")
            assert page.evaluate("voiceFixture.spoken.at(-1)") == sentence
            if supports_ranges:
                ranges = page.evaluate("""() => {
                    const h=globalThis.CSS?.highlights?.get('pswb-read-sentence');
                    return h?[...h].map(r=>({text:r.toString(),visible:[...r.getClientRects()].some(b=>b.width&&b.height)})):[]
                }""")
                assert "".join(r["text"] for r in ranges) == sentence
                assert all(r["visible"] for r in ranges)
        check_active(sentences[2])
        stops, spoken = page.evaluate("[voiceFixture.stops,voiceFixture.spoken.length]")
        toggle.focus()
        page.keyboard.press("Enter")
        expect(article.locator("details")).not_to_have_attribute("open", "")
        expect(toggle.locator(".app-intro-wait")).to_be_visible()
        assert para.inner_text() == full and article.evaluate(export) == export_compact
        assert page.evaluate("[voiceFixture.stops,voiceFixture.spoken.length]") == [stops, spoken]
        check_active(sentences[2])
        assert move("next") == sentences[3]
        check_active(sentences[3])
        expect(toggle.locator(".app-intro-wait")).to_be_visible()
        assert move("back") == sentences[2]
        check_active(sentences[2])
        assert para.inner_text() == full
        panel.locator("[data-read=stop]").click()
        expect(panel).to_have_attribute("data-state", "off")
        expect(para).not_to_have_attribute("data-ui-reading", "")
        expect(toggle.locator(".app-intro-wait")).to_be_hidden()
        expect(toggle.locator(".app-intro-more")).to_be_visible()
        assert article.evaluate(read) == [sentences[i] for i in (0, 1, 3, 5)]
        assert article.evaluate(export) == export_compact
        if supports_ranges:
            assert page.evaluate("!CSS.highlights.has('pswb-read-sentence')")



@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the pinned staged DRAgoWing table route")
@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_table_artifact_tabs_keep_selected_data_views_and_conflict(engine, playwright, width, theme):
    """The provider's native table deck travels through the existing Portfolio shell, not another data model."""
    origin = os.environ["STUDIO_ORIGIN"]
    own = {"channel": "chromium"} if engine == "chromium" else {}
    if engine == "chromium" and os.environ.get("STUDIO_CHROME"):
        own = {"executable_path": os.environ["STUDIO_CHROME"]}
    key = "dragowing-heatmap/2:tables"
    with getattr(playwright, engine).launch(**own) as browser:
        with browser.new_context(viewport={"width": width, "height": 900}, has_touch=width < 500, accept_downloads=True) as context:
            visits = 0
            def open_table(own_context=context):
                nonlocal visits
                visits += 1
                page = own_context.new_page()
                # Distinct navigation URLs isolate the storage test from HTTP
                # cache revalidation while keeping the same origin and hash.
                response = page.goto(f"{origin}/tools/?table-regression-visit={visits}#simplex-cells")
                assert response is not None and response.ok, f"Table navigation HTTP {response.status if response else 'no response'}"
                assert page.evaluate("location.origin") == origin and page.evaluate("location.hash") == "#simplex-cells"
                panel = page.locator("#simplex-cells")
                expect(panel).to_have_attribute("data-ui-view-ran", "", timeout=30000)
                # A restored raw-only tab deliberately hides the heatmap, but
                # the one renderer must still have produced its SVG and data.
                expect(panel.locator("#view svg")).to_have_count(1, timeout=30000)
                assert page.evaluate("document.querySelector('#table-pages-draft').pswbBackupDraft.key") == key
                assert page.evaluate("localStorage.getItem('pswb-drafts:tables')") is None
                return page, panel
            def tab(panel, n):
                return panel.locator(f'[data-ui-artifact-tab="table-{n}"]')
            def csv(panel):
                return panel.locator('a[download="heatmap.csv"]').evaluate("async a => (await fetch(a.href)).text()")
            def put(panel, value):
                panel.locator("#source").evaluate("""(source, value) => {
                    source.value = JSON.stringify([[value]]);
                    source.dispatchEvent(new Event("input", {bubbles:true}));
                    source.closest("main").querySelector("#heatmap-form").requestSubmit();
                }""", value)
            def saved(page):
                return page.evaluate("key=>JSON.parse(localStorage.getItem(key))", key)
            def unfold_backup(page):
                menu = page.locator('.ui-chrome [data-menu="settings"]')
                if not menu.evaluate("el=>el.open"):
                    menu.locator(":scope > summary").click()
                spell = menu.locator(".ui-chrome-spell")
                if not spell.evaluate("el=>el.open"):
                    spell.locator(":scope > summary").click()
                return spell
            a, panel = open_table()
            settings = a.locator('.ui-chrome [data-menu="settings"]')
            settings.locator(":scope > summary").click()
            settings.locator("[data-ui-theme-switch]").select_option(theme)
            settings.locator(":scope > summary").click()
            expect(a.locator("body")).to_have_attribute("data-ui-theme", theme)
            original = panel.locator("#source").input_value()
            assert "=A1*3" in original and "=SUM(A1:B2)" in original
            expect(panel.locator("#view svg")).to_be_visible()
            first_csv = csv(panel)
            assert "6" in first_csv and "17" in first_csv
            panel.locator("#table-page-view").select_option("raw")
            expect(panel.locator("#table-details")).to_be_visible()
            expect(panel.locator(".hm-view-scroll")).to_be_hidden()
            panel.locator("[data-ui-artifact-add]").click()
            expect(tab(panel, 2)).to_have_attribute("aria-current", "page")
            put(panel, 22)
            panel.locator("#table-page-view").select_option("heatmap")
            expect(panel.locator("#table-details")).to_be_hidden()
            expect(panel.locator(".hm-view-scroll")).to_be_visible()
            second_csv = csv(panel)
            assert "22" in second_csv and second_csv != first_csv
            tab(panel, 2).press("ArrowLeft")
            expect(tab(panel, 1)).to_have_attribute("aria-current", "page")
            assert panel.locator("#source").input_value() == original and csv(panel) == first_csv
            assert panel.locator("#table-page-view").input_value() == "raw"
            assert a.evaluate("key=>document.dispatchEvent(new CustomEvent('pswb-before-backup',{cancelable:true,detail:{keys:[key]}}))", key)
            # The actual site backup includes the one canonical table key and
            # restores both sources/views in an independent browser context.
            spell = unfold_backup(a)
            with a.expect_download() as downloaded:
                spell.locator('[data-spell="file"]').click()
            backup = downloaded.value.path().read_bytes()
            backup_state = json.loads(backup)["state"]["📜"]
            assert json.loads(backup_state[key]) == saved(a)
            assert "pswb-drafts:tables" not in backup_state
            with browser.new_context(viewport={"width":width,"height":900}) as restored_context:
                restored, restored_panel = open_table(restored_context)
                target = unfold_backup(restored)
                target.locator("[data-spell-file]").set_input_files({"name":"tables.json","mimeType":"application/json","buffer":backup})
                expect(target.locator("[data-spell-said]")).to_contain_text("→ 🔮")
                with restored.expect_navigation():
                    target.locator('[data-spell="cast"]').click()
                expect(tab(restored_panel,2)).to_be_visible(timeout=30000)
                assert saved(restored) == saved(a)
                assert restored_panel.locator("#table-page-view").input_value() == "raw"
                tab(restored_panel,2).click()
                assert restored_panel.locator("#table-page-view").input_value() == "heatmap"
                assert csv(restored_panel) == second_csv
            b, stale = open_table()
            assert saved(b) == saved(a) and stale.locator("#table-page-view").input_value() == "raw"
            put(panel, 111)
            keep = saved(a)
            tab(stale, 2).click()
            put(stale, 222)
            expect(stale.locator("#table-pages-warning")).to_be_visible()
            assert "別の画面" in stale.locator("#table-pages-warning").inner_text()
            assert "222" in csv(stale) and saved(b) == keep
            assert b.evaluate("()=>document.dispatchEvent(new CustomEvent('pswb-before-backup',{cancelable:true,detail:{keys:['pswb-drafts:other']}}))")
            assert not b.evaluate("key=>document.dispatchEvent(new CustomEvent('pswb-before-backup',{cancelable:true,detail:{keys:[key]}}))", key)
            stale_spell = unfold_backup(b)
            stale_downloads = []
            b.on("download", lambda download: stale_downloads.append(download))
            stale_spell.locator('[data-spell="file"]').click()
            expect(stale_spell.locator("[data-spell-said]")).to_contain_text("⚠️")
            assert not stale_downloads and saved(b) == keep
            c, final = open_table()
            assert saved(c) == keep and "111" in csv(final)
            tab(final, 2).click()
            assert "22" in csv(final) and "222" not in csv(final)
            assert final.locator("#table-page-view").input_value() == "heatmap"
            assert a.evaluate("document.documentElement.scrollWidth <= innerWidth")

@pytest.mark.parametrize("width,mobile", [(320, True), (320, False), (1280, False)])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_workshop_draws_compact_chrome_and_late_view_language(staged_chromium, request, width, mobile, theme):
    """Actual host controls fit, and a cold joined view inherits the existing locale on its first frame."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 844},
                                     is_mobile=mobile, has_touch=mobile, reduced_motion="reduce") as context:
        context.add_init_script("""window.chosenLocaleFrames=[];window.firstRealHeader=null;
            const visible=e=>!!e?.getClientRects().length&&getComputedStyle(e).visibility==='visible';
            const watch=()=>{const chrome=document.querySelector('#tools-chrome'),home=chrome?.querySelector('.ui-world-home');
                if(visible(home)){firstRealHeader={lang:chrome.lang,theme:document.body.dataset.uiTheme};return}
                requestAnimationFrame(watch)};requestAnimationFrame(watch);
            document.addEventListener('ui-chrome-view',e=>{const {name,root}=e.detail||{};
                requestAnimationFrame(()=>{const heading=root?.querySelector?.('h1')?.textContent;
                    if(heading)chosenLocaleFrames.push({name,heading,
                      close:root.querySelector('.ui-sheet-close')?.getAttribute('aria-label'),
                      lang:document.querySelector('#tools-chrome [data-lang]')?.value,
                      visible:root.getClientRects().length>0&&!root.hidden});});});""")
        # Force the actual race: the first cold view must not paint before the shared locale is bound,
        # even if the browser's existing chrome module response is slower than the joined view.
        delay_chrome = False
        delayed = False
        pending = []
        def serve(route):
            nonlocal delayed
            url = route.request.url
            if not url.startswith((origin + "/", "data:", "blob:")):
                return route.abort()
            if delay_chrome and url == origin + "/assets/site-chat-chrome.js":
                delayed = True
                pending.append(route)   # deliberately hold the actual deployed common module
                return
            return route.continue_()
        # No camera, reader, or external asset is needed to verify the host chrome.
        context.route("**/*", serve)
        page = context.new_page()
        assert page.goto(origin + "/").ok
        chrome = page.locator("#tools-chrome")
        expect(chrome).to_have_attribute("data-js", "")
        tools = chrome.locator(":scope > .ui-world-tools")
        settings = tools.locator('[data-menu="settings"]')
        summary = settings.locator(":scope > summary")
        summary.click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        summary.click()
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)

        def assert_controls():
            controls = tools.locator(":scope > button, :scope > details > summary")
            expect(controls).to_have_count(6)
            boxes = [control.bounding_box() for control in controls.all()]
            assert all(box and box["width"] >= 40 and box["height"] >= 40 for box in boxes), boxes
            home = chrome.locator(":scope > .ui-world-home")
            expect(home).to_be_visible()
            box = home.bounding_box()
            assert box["width"] >= 44 and box["height"] >= 44
            assert box["x"] + box["width"] <= boxes[0]["x"]
            head = chrome.bounding_box()
            assert all(row["x"] >= head["x"] and row["x"] + row["width"] <= head["x"] + head["width"]
                       for row in boxes)
            # The mobile viewport gives the full 320px. A classic desktop scrollbar reserves
            # 15px in a 320px viewport: safely wrap, never reduce 40px/44px hit targets.
            if head["width"] >= 320:
                assert max(row["y"] for row in boxes) - min(row["y"] for row in boxes) <= 1, boxes
                assert all(a["x"] + a["width"] <= b["x"] for a, b in zip(boxes, boxes[1:]))
            for j,a in enumerate(boxes):
                for b in boxes[j+1:]:
                    assert (a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"] or
                            a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"]), boxes
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            expect(tools.locator("[data-ui-read-start]")).to_have_attribute("aria-pressed", "false")
            expect(page.locator("[data-ui-read]")).to_be_hidden()

        assert_controls()
        summary.click()
        settings.locator("[data-lang]").select_option("ar")
        summary.press("Enter")
        expect(settings).not_to_have_attribute("open", "")
        expect(settings.locator("[data-lang]")).to_have_value("ar")
        assert page.evaluate("JSON.parse(localStorage.getItem('ui-chrome:tools-chrome')).lang") == "ar"
        delay_chrome = True
        with page.expect_request(origin + "/assets/site-chat-chrome.js"):
            page.locator('a.ui-console[href="./tools/#model-studio"]').click(no_wait_after=True)
        page.wait_for_url(origin + "/tools/#model-studio", wait_until="commit")
        placeholder = chrome.locator("[data-ui-chrome-placeholder]")
        try:
            expect(placeholder).to_be_visible()
            expect(placeholder.locator("progress")).to_be_visible()
            expect(placeholder.locator("a")).to_have_attribute("href", "../index.html#tools")
            expect(chrome.locator(".ui-world-home")).to_be_hidden()
            expect(page.locator("#home main")).to_be_visible()
            page.wait_for_function("performance.getEntriesByType('paint').some(x=>x.name==='first-contentful-paint')")
            assert page.evaluate("firstRealHeader") is None
            assert delayed and len(pending) == 1
            page.wait_for_timeout(500 if width == 320 else 1000)  # controlled slow response, never an assertion wait
            assert page.evaluate("firstRealHeader") is None
        finally:
            for route in pending:
                route.continue_()
            pending.clear()
        page.wait_for_function("window.uiViews?.current === 'model-studio'")
        page.wait_for_function("firstRealHeader !== null")
        assert page.evaluate("firstRealHeader") == {"lang": "ar", "theme": theme}
        expect(placeholder).to_be_hidden()
        assert placeholder.locator("a").get_attribute("href") is None
        page.wait_for_function("chosenLocaleFrames.some(x=>x.name==='model-studio')")
        first = page.evaluate("chosenLocaleFrames.find(x=>x.name==='model-studio')")
        page.wait_for_load_state("domcontentloaded")  # shared response already released; the first frame was captured
        assert first["visible"] and "استوديو" in first["heading"] and first["close"] == "إغلاق" and first["lang"] == "ar", first
        assert_controls()
        draft = page.locator("#model-source")
        authored = "3D工房\n保存\n閉じる"
        draft.fill(authored)
        summary.click()
        settings.locator("[data-lang]").select_option("ja")
        summary.click()
        expect(page.locator("#model-studio h1")).to_contain_text("3D工房")
        expect(draft).to_have_value(authored)

    if not mobile and theme == "github-like":
        # A failed common module must not strand the existing route or native home.
        with staged_chromium.new_context(viewport={"width": width, "height": 844}) as context:
            context.route("**/*", lambda route: route.abort() if not route.request.url.startswith((origin + "/", "data:", "blob:"))
                          or route.request.url == origin + "/assets/site-chat-chrome.js" else route.continue_())
            page = context.new_page()
            assert page.goto(origin + "/tools/#model-studio").ok
            chrome = page.locator("#tools-chrome")
            expect(chrome.locator("[data-ui-chrome-placeholder]")).to_be_hidden()
            expect(chrome.locator(".ui-world-home")).to_be_visible()
            expect(chrome.locator(".ui-world-home")).to_have_attribute("href", "../index.html#tools")
            assert not page.locator("html").evaluate("e=>e.hasAttribute('data-ui-chrome-startup')")
            page.wait_for_function("window.uiViews?.current === 'model-studio'")
            expect(page.locator("#model-studio h1")).to_be_visible()
        with staged_chromium.new_context(java_script_enabled=False, viewport={"width": width, "height": 844}) as context:
            context.route("**/*", lambda route: route.continue_() if route.request.url.startswith((origin + "/", "data:", "blob:")) else route.abort())
            page = context.new_page()
            for path in ("/", "/tools/"):
                assert page.goto(origin + path).ok
                chrome = page.locator("#tools-chrome")
                expect(chrome.locator("[data-ui-chrome-placeholder]")).to_be_hidden()
                expect(chrome.locator(".ui-world-home")).to_be_visible()
                assert not page.locator("html").evaluate("e=>e.hasAttribute('data-ui-chrome-startup')")


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_workshop_draws_round_face_header_preference(staged_chromium, request, width, theme):
    """The actual TOON host accepts the face; the provider owns header persistence, fallback and reset."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        base = origin + "/tools/"
        assert page.goto(base + "#round-face-studio").ok
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator(":scope > summary").click()
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        home = page.locator(".ui-chrome a.ui-world-home")
        icon = home.locator("img.ui-world-favicon")
        face = home.locator("svg[data-header-face]")
        editor = page.locator("#round-face-studio-panel [data-face-preference='myon-portfolio']")
        color = editor.locator("[data-face-color=head]")
        toon = editor.locator("[data-face-toon]")
        assert home.get_attribute("aria-label")
        expect(home).to_have_attribute("href", "../index.html#tools")
        expect(icon).to_be_visible()
        expect(face).to_be_hidden()
        expect(color).to_be_visible()
        for key in ("expression", "eyes", "mouth", "cheeks"):
            field = editor.locator(f"[data-face-edit={key}]")
            expect(field.locator('option[value=""]')).to_have_text("(default)")
            expect(field).to_have_value("")
        expect(toon).to_have_value("blocks[1]{type}:\n  face\n")
        color.fill("#1565c0")
        expect(face).to_be_visible(timeout=180000)
        expect(face.locator('[fill="#1565c0"]')).to_have_count(1)
        expect(icon).to_be_hidden()
        expect(toon).to_have_value(re.compile("#1565c0"), timeout=180000)
        preview = editor.locator("[data-face-preview] svg")
        style = editor.locator("[data-face-edit=style]")
        assert face.inner_html() == preview.inner_html()
        for picked in ("solid", "kaomoji", "flat"):
            style.select_option(picked)
            if picked == "solid":
                expect(face.locator(".ui-face-shadow")).to_have_count(1, timeout=180000)
                expect(face.locator(".ui-face-light")).to_have_count(1)
                expect(face.locator(".ui-face-shine")).to_have_count(1)
            elif picked == "kaomoji":
                expect(face.locator("text.ui-face-kaomoji")).to_have_count(1, timeout=180000)
            else:
                expect(face.locator(".ui-face-shadow, text.ui-face-kaomoji")).to_have_count(0, timeout=180000)
                expect(face.locator('[fill="#1565c0"]')).to_have_count(1, timeout=180000)
            assert face.inner_html() == preview.inner_html()
        # Verify Solid selected by a style-only edit survives route changes and reload.
        style.select_option("solid")
        expect(face.locator(".ui-face-shadow")).to_have_count(1, timeout=180000)
        expect(face.locator(".ui-face-light")).to_have_count(1)
        expect(face.locator(".ui-face-shine")).to_have_count(1)
        assert face.inner_html() == preview.inner_html()
        label = editor.locator("[data-face-edit=label]")
        label.fill("local-example-label")
        expect(toon).to_have_value(re.compile("local-example-label"), timeout=180000)
        # Common native history controls adopt accepted appearances only; private
        # manuscript fields remain live, not part of history or the generic clipboard cache.
        more = page.locator('.ui-chrome [data-menu="more"]')
        def history_action(action):
            if not more.evaluate("e=>e.open"):
                more.locator(":scope > summary").click()
            control = more.locator(f'[data-chrome-history-act="{action}"]')
            expect(control).to_be_enabled(timeout=180000)
            control.click()
            expect(editor.locator("[data-face-copy]")).to_be_enabled(timeout=180000)
        expect(editor.locator('[data-face-history] [data-chrome-history]')).to_have_count(6)
        size = editor.locator("[data-face-edit=size]")
        size.fill("123")
        expect(toon).to_have_value(re.compile("123"), timeout=180000)
        color.fill("#abcdef")
        expect(face.locator('[fill="#ABCDEF"], [fill="#abcdef"]')).to_have_count(1, timeout=180000)
        history_action("hold")
        for picked in ("#123456", "#456789"):
            color.fill(picked)
            expect(face.locator(f'[fill="{picked.upper()}"], [fill="{picked}"]')).to_have_count(1, timeout=180000)
        history_action("undo-2")
        expect(face.locator('[fill="#ABCDEF"], [fill="#abcdef"]')).to_have_count(1, timeout=180000)
        history_action("redo-2")
        expect(face.locator('[fill="#456789"]')).to_have_count(1, timeout=180000)
        history_action("undo")
        expect(face.locator('[fill="#123456"]')).to_have_count(1, timeout=180000)
        history_action("redo")
        expect(face.locator('[fill="#456789"]')).to_have_count(1, timeout=180000)
        history_action("restore")
        expect(face.locator('[fill="#ABCDEF"], [fill="#abcdef"]')).to_have_count(1, timeout=180000)
        expect(label).to_have_value("local-example-label")
        expect(size).to_have_value("123")
        expect(toon).to_have_value(re.compile("local-example-label"))
        expect(toon).to_have_value(re.compile("123"))
        assert "local-example-label" not in page.evaluate("JSON.stringify(localStorage)")
        color.fill("#1565c0")
        expect(face.locator('[fill="#1565C0"], [fill="#1565c0"]')).to_have_count(1, timeout=180000)
        stored = page.evaluate("localStorage.getItem('pswb-header-face:myon-portfolio')")
        assert stored and "#1565c0" in stored and "local-example-label" not in stored
        assert "<svg" not in stored and "<script" not in stored
        toon.fill("not_a_face: true")
        expect(editor.locator("[data-face-error]")).to_contain_text("TOONを読めません", timeout=180000)
        expect(more.locator('[data-chrome-history-act="undo"]')).to_be_disabled()
        expect(more.locator('[data-chrome-history-act="restore"]')).to_be_disabled()
        expect(face.locator('[fill="#1565c0"]')).to_have_count(1)
        assert page.evaluate("localStorage.getItem('pswb-header-face:myon-portfolio')") == stored
        page.evaluate("location.hash = '#maps'")
        expect(home.locator("[data-header-glyph]")).to_have_text("📍")
        expect(face).to_be_hidden()
        assert page.evaluate("localStorage.getItem('pswb-header-face:myon-portfolio')") == stored
        page.evaluate("location.hash = '#home'")
        page.wait_for_function("uiViews.current === 'home'")
        page.reload()
        expect(face).to_be_visible()
        expect(face.locator('[fill="#1565c0"]')).to_have_count(1)
        expect(face.locator(".ui-face-shadow")).to_have_count(1)
        expect(face.locator(".ui-face-light")).to_have_count(1)
        expect(face.locator(".ui-face-shine")).to_have_count(1)
        expect(icon).to_be_hidden()
        home.click()
        page.wait_for_url(origin + "/index.html#tools")
        # Force the existing save/TOON host's import to arrive later than the fast view.
        # The persisted header preference must still be accepted by the actual host on the first ask.
        delayed = []
        def delay_room(route):
            delayed.append(route.request.url)
            time.sleep(1)
            route.continue_()
        page.route("**/vendor/pswb/js/async-task.js", delay_room)
        page.add_init_script("""(() => {
          window.faceRestoreAsks=[]; const dispatch=EventTarget.prototype.dispatchEvent;
          EventTarget.prototype.dispatchEvent=function(event) {
            const result=dispatch.call(this,event);
            if(event.type==='ui-toon' && event.detail?.op==='dump' && event.detail?.input?.blocks?.[0]?.type==='face')
              faceRestoreAsks.push({claimed:!result&&event.defaultPrevented});
            return result;
          };
        })();""")
        assert page.goto(base + "#round-face-studio").ok
        expect(face).to_be_visible()
        expect(color).to_have_value("#1565c0", timeout=180000)
        assert delayed and page.evaluate("faceRestoreAsks.length>0 && faceRestoreAsks.every(ask=>ask.claimed)")
        page.unroute("**/vendor/pswb/js/async-task.js", delay_room)
        expect(style).to_have_value("solid", timeout=180000)
        expect(face.locator(".ui-face-shadow")).to_have_count(1)
        assert face.inner_html() == preview.inner_html()
        expect(label).to_have_value("")
        expect(more.locator('[data-chrome-history-act="undo"]')).to_be_disabled()
        expect(more.locator('[data-chrome-history-act="restore"]')).to_be_disabled()
        editor.locator("[data-face-preference-reset]").click()
        expect(icon).to_be_visible()
        expect(face).to_be_hidden()
        assert page.evaluate("localStorage.getItem('pswb-header-face:myon-portfolio')") is None
        page.reload()
        expect(icon).to_be_visible()
        expect(face).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_common_gear_font_and_face_workshop_link(staged_chromium, request, width, theme):
    """Actual front and tool screens share the reader's gear font; the face editor link is the existing route."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        assert page.goto(origin + "/").ok
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        chooser = settings.locator("[data-ui-font-switch]")
        expect(chooser).to_have_value("")
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        body = page.locator("body")
        original = body.evaluate("e=>getComputedStyle(e).fontFamily")
        assert "Meiryo" in original
        chooser.select_option("mincho")
        assert "Noto Serif" in body.evaluate("e=>getComputedStyle(e).fontFamily")
        expect(settings.locator("[data-ui-font-sample]")).to_be_visible()
        face_link = settings.locator('a[href$="tools/#round-face-studio"]')
        expect(face_link).to_be_visible()
        face_link.click()
        expect(page).to_have_url(origin + "/tools/#round-face-studio")
        expect(page.locator("html")).to_have_attribute("data-ui-font", "mincho")
        expect(body).to_have_attribute("data-ui-theme", theme)
        assert "Noto Serif" in body.evaluate("e=>getComputedStyle(e).fontFamily")
        settings.locator(":scope > summary").click()
        expect(chooser).to_have_value("mincho")
        chooser.select_option("gothic")
        assert "Noto Sans" in body.evaluate("e=>getComputedStyle(e).fontFamily")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-ui-font", "gothic")
        settings.locator(":scope > summary").click()
        expect(chooser).to_have_value("gothic")
        chooser.select_option("")
        assert "Meiryo" in body.evaluate("e=>getComputedStyle(e).fontFamily")
        assert page.evaluate("localStorage.getItem('pswb-ui-font')") is None
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_common_gear_table_spacing_on_actual_document_and_simulation(staged_chromium, request, width, theme):
    """Three shared choices control native tables in actual document and calculation routes, not the values or output."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    base = origin + "/tools/"
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        assert page.goto(base+"#単位つきの計算を表にする").ok
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        picker = settings.locator("[data-ui-table-spacing-switch]")
        expect(picker).to_have_value("narrow")
        table = page.locator('#better-than-word [data-ui-scroll="table"] > table:not([class]):visible').first
        expect(table).to_contain_text("体積")
        def dimensions(t):
            return t.evaluate("""e=>{const c=e.querySelector('td'),f=parseFloat(getComputedStyle(e).fontSize),cf=parseFloat(getComputedStyle(c).fontSize);return [parseFloat(getComputedStyle(e).marginBlockStart)/f,parseFloat(getComputedStyle(c).paddingInlineStart)/cf]}""")
        values = table.inner_text()
        narrow = dimensions(table)
        picker.select_option("normal"); normal=dimensions(table)
        picker.select_option("wide"); wide=dimensions(table)
        assert all(a<b<c for a,b,c in zip(narrow,normal,wide)), (narrow,normal,wide)
        assert table.inner_text()==values
        assert narrow[0] == 0
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        # The second screenshot is a distinct original card; the same choice follows its existing route.
        settings.locator(":scope > summary").click()
        page.goto(base+"#音符を表にする")
        tone=page.locator('#better-than-word [data-ui-scroll="table"] > table:not([class]):visible').first
        expect(tone).to_contain_text("周波数")
        assert dimensions(tone)==wide
        page.goto(base+"#simulation")
        case=page.locator('#simulation [data-pick-experiment="stacked-spring"]')
        case.click()
        calc=page.locator('#simulation [data-ui-scroll="table"] > table:not([class]):visible').first
        expect(calc).to_contain_text("ばね定数")
        same=calc.inner_text()
        assert dimensions(calc)==wide
        settings.locator(":scope > summary").click()
        expect(picker).to_have_value("wide")
        picker.select_option("narrow")
        assert dimensions(calc)==narrow
        assert calc.inner_text()==same
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        # The DRAW figure's geometry and narrow publication default belong to its
        # native rendering, not the reader's separate live table preference.
        settings.locator(":scope > summary").click()
        page.goto(base+"#関係を図で読む")
        drawing = page.locator('#better-than-word figure.dragowing-figure:visible').first
        expect(drawing).to_have_attribute("data-figure-spacing", "narrow")
        svg=drawing.locator("svg").first
        expect(svg).to_be_visible()
        geometry=svg.get_attribute("viewBox")
        assert geometry and len(geometry.split())==4
        settings.locator(":scope > summary").click()
        picker.select_option("wide")
        expect(drawing).to_have_attribute("data-figure-spacing", "narrow")
        assert svg.get_attribute("viewBox")==geometry
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")



@pytest.mark.parametrize("mobile", [False, True], ids=["desktop", "touch-390"])
def test_heatmap_scene_opens_in_unified_editor_and_no_browser_tools_panel_remains(browser, studio_origin, mobile):
    page = _page(browser, studio_origin, mobile=mobile)
    try:
        studio = _studio(page, studio_origin, "slide-studio")
        assert page.locator("#browser-tools").count() == 0                 # 🎵 the music studio took that page's place
        scene = {"schema": "ironmate-image-studio/1", "width": 640, "height": 480, "background": "#FFFFFF", "layers": [
            {"id": "heat", "kind": "heatmap", "name": "heat", "x": 40, "y": 40, "w": 560, "h": 400,
             "rotation": 0, "opacity": 1, "z": [[1, 2], [3, 4]], "xlabels": ["a", "b"], "ylabels": ["c", "d"],
             "low": 1, "high": 4, "levels": 0, "labels": True},
        ]}
        _imported(page, "open", {"name": "scene.json", "mimeType": "application/json",
                                 "buffer": json.dumps(scene).encode()})
        studio.wait_for_function("""() => {
            const slide = IronmateSlideStudio.deck.slides[0];
            return slide.width === 640 && slide.height === 480 && slide.layers[0]?.kind === 'heatmap';
        }""")
        assert page.locator("#image-studio").count() == 0
    finally:
        page.context.close()


@pytest.mark.parametrize("width", [320, 1280])
def test_the_screens_header_carries_the_studio_switch_and_colours(browser, studio_origin, width):
    """One native design selector; the frame's actual palette follows the common theme controls."""
    page = _page(browser, studio_origin, mobile=width == 320)
    page.set_viewport_size({"width": width, "height": 900})
    try:
        studio = _studio(page, studio_origin, "slide-studio")
        rows = page.locator('.ui-chrome [data-chrome-hosted] [data-chrome-action="labels"]')
        expect(rows).to_have_count(0)
        own = studio.evaluate("document.body.dataset.uiTheme")
        palette = "()=>[getComputedStyle(document.body).backgroundColor,getComputedStyle(document.body).color]"
        # 🎨 #808 #809: before ⚙️ picks a colour, the frame already wears the screen's palette (no light page under a dark screen)
        assert own == page.evaluate("document.body.dataset.uiTheme") and studio.evaluate(palette) == page.evaluate(palette)
        if width == 1280:   # 🖼 #809: the slide keeps a gutter from the frame's left edge, and nothing scrolls sideways
            assert studio.locator("#slides-stage").evaluate("el => el.getBoundingClientRect().left") >= 16
            assert studio.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
            for wide in (968, 1000, 1104, 1280):   # 📏 the frame, its tools and its scrollbar end before the side bar
                page.set_viewport_size({"width": wide, "height": 900})
                side = page.locator(".ui-chrome > .ui-world-side").bounding_box()["x"]
                frame = page.locator("#slide-studio iframe").bounding_box()
                assert frame["x"] == 0 and frame["x"] + frame["width"] <= side, (wide, frame, side)
                assert studio.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"), wide
        choice = studio.locator("#workbench-design")
        expect(choice).to_be_visible()
        choice.select_option("compact")
        expect(studio.locator("body")).to_have_attribute("data-ui-labels", "words")
        choice.select_option("standard")
        expect(studio.locator("body")).to_have_attribute("data-ui-labels", "words")
        assert studio.locator('[data-act="text"]').get_attribute("data-ui-word") == "文字"
        assert "文字" in studio.locator('[data-act="text"]').evaluate("el => getComputedStyle(el, '::after').content")
        page.click('.ui-chrome [data-menu="settings"] > summary')
        for theme in ("purple", "github-like", "modern"):
            page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
            expect(studio.locator("body")).to_have_attribute("data-ui-theme", theme)
            assert studio.evaluate(palette) == page.evaluate(palette)
            expect(studio.locator("#slides-stage")).to_have_css("background-color", "rgb(255, 255, 255)")
        page.select_option(".ui-chrome [data-ui-theme-switch]", "")
        assert studio.evaluate("document.body.dataset.uiTheme") == own
        page.evaluate("location.hash = 'home'")
        expect(rows).to_have_count(0)
    finally:
        page.context.close()


_PIXELS = [255, 0, 0, 255, 0, 255, 0, 128, 0, 0, 0, 0]   # red, half-alpha green, transparent
# 📋 A Clipboard API double the page is given: readText / read / getType fail with the DOMException a config names, or hand back
# the items it lists (a format may claim to be over 32 MiB); clipboardCalls counts every call.
_CLIPBOARD_DOUBLE = """config => {
  window.clipboardCalls = { read: 0, readText: 0, getType: 0, arrayBuffer: 0 };
  const fail = name => { throw new DOMException("injected clipboard failure", name); };
  const clipboard = {};
  if (!config.noText) clipboard.readText = async () => {
    clipboardCalls.readText++; if (config.textError) fail(config.textError); return config.text || "";
  };
  if (!config.noRead) clipboard.read = async () => {
    clipboardCalls.read++; if (config.readError) fail(config.readError);
    return (config.items || []).map(item => ({
      types: item.formats.map(f => f.type),
      getType: async type => {
        clipboardCalls.getType++;
        const format = item.formats.find(f => f.type === type);
        if (format.error) fail(format.error);
        const blob = new Blob([Uint8Array.from(atob(format.base64 || ""), c => c.charCodeAt(0))], { type });
        if (format.oversized) Object.defineProperty(blob, "size", { value: 32 * 1024 * 1024 + 1 });
        const read = blob.arrayBuffer.bind(blob);
        blob.arrayBuffer = () => { clipboardCalls.arrayBuffer++; return read(); };
        return blob;
      },
    }));
  };
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: config.absent ? undefined : clipboard });
}"""
_LAST_PICTURE = """async () => {
  const layer = IronmateSlideStudio.deck.slides[IronmateSlideStudio.active].layers.at(-1);
  const img = new Image(); img.src = layer.src; await img.decode();
  const cv = document.createElement("canvas"); cv.width = img.width; cv.height = img.height;
  const ctx = cv.getContext("2d"); ctx.drawImage(img, 0, 0);
  return { width: img.width, height: img.height, pixels: [...ctx.getImageData(0, 0, cv.width, cv.height).data] };
}"""
_DROP = """({types, image}) => {
  const transfer = new DataTransfer();
  const bytes = Uint8Array.from(atob(image), c => c.charCodeAt(0));
  for (const type of types) transfer.items.add(new File([bytes], "drop.png", {type}));
  const event = new Event("drop", {bubbles: true, cancelable: true});
  Object.defineProperty(event, "dataTransfer", {value: transfer});
  document.querySelector("#slides-stage").dispatchEvent(event);
  if (!event.defaultPrevented) throw Error("file drop was not handled");
}"""


@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
def test_the_slide_editor_takes_the_clipboard_files_and_pictures(engine, playwright, request, tmp_path):
    """📋 The hosted slide editor's ways in (📥 クリップボード, a dropped file, 📥 画像 / カメラ): each either imports the picture,
    pixel for pixel, or keeps the deck as it was and says why (data-error, data-code) or opens the manual paste. The Clipboard API is
    a double (above) over the real UI and codecs; Chromium also writes and reads the real one. No phone, OS picker or camera.
    On Pages (pages.yml) STUDIO_ORIGIN is the staged site and STUDIO_BROWSERS adds Firefox and WebKit; otherwise this file's site.
    Evidence (a screenshot and a JSON of the checks per engine) goes to STUDIO_CLIPBOARD_EVIDENCE."""
    assert engine in {"chromium", "firefox", "webkit"}, engine
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    output = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or tmp_path)
    output.mkdir(parents=True, exist_ok=True)
    image = base64.b64encode(_rgba_png(3, 1, _PIXELS)).decode()
    green = base64.b64encode(_rgba_png(1, 1, (0, 255, 0, 255))).decode()
    uri = "data:image/png;base64," + image

    def binary(data=image, kind="image/png"):
        return {"formats": [{"type": kind, "base64": data}]}

    own = {"channel": "chromium"} if engine == "chromium" else {}
    if engine == "chromium" and os.environ.get("STUDIO_CHROME"):
        own = {"executable_path": os.environ["STUDIO_CHROME"]}
    browser = getattr(playwright, engine).launch(**own)
    try:
        host = browser.new_page()
        host.set_default_timeout(10000)
        errors, remote, checks = [], [], []
        host.on("pageerror", lambda error: errors.append(error.message))
        host.on("dialog", lambda dialog: dialog.accept())
        page = _studio(host, origin, "slide-studio")
        here = urlsplit(origin)[:2]
        host.on("request", lambda sent: remote.append(sent.url) if sent.frame == page
                and not re.match(r"(blob|data):", sent.url) and urlsplit(sent.url)[:2] != here else None)
        page.wait_for_function("() => !!window.IronmateSlideStudio")

        def layers():
            return page.evaluate("() => IronmateSlideStudio.deck.slides[IronmateSlideStudio.active].layers.length")

        def failed():
            state = page.evaluate("() => ({...document.querySelector('#slides-status').dataset})")
            # The optional design adds exactly two layout markers, not clipboard result fields.
            # Validate the entire pair before removing it; a partial or wrong marker still fails.
            if "uiDesignRegion" in state or "uiDesignMovable" in state:
                assert state.pop("uiDesignRegion") == "status"
                assert state.pop("uiDesignMovable") == ""
            return state  # {error, code}; every other unexpected field still fails the exact assertions.

        def snapshot():
            return page.evaluate("() => JSON.stringify(IronmateSlideStudio.deck)")

        def reset():
            page.evaluate("() => IronmateSlideStudio.act('new')")                 # 🆕 one blank page, the status cleared
            assert layers() == 0

        def scenario(name, config, code=None, expected=_PIXELS):
            reset()
            before = snapshot()
            page.evaluate(_CLIPBOARD_DOUBLE, config)
            page.evaluate("() => IronmateSlideStudio.act('clipboard')")           # 📥 クリップボード, awaited
            dialog = page.locator("#slides-paste")
            if code == "paste-dialog":
                assert dialog.is_visible(), name + " opens the manual paste"
                assert page.locator("#slides-paste-text").evaluate("el => el === document.activeElement"), name
                assert snapshot() == before, name + " keeps the deck"
                assert failed() == {"error": "false", "code": ""}, name
                dialog.get_by_role("button", name="キャンセル").click()
                assert not dialog.is_visible(), name
                assert snapshot() == before, name + " cancel keeps the deck"
            elif code:
                assert failed() == {"error": "true", "code": code}, name
                assert snapshot() == before, name + " keeps the deck"
            else:
                assert failed()["code"] == "", name
                assert layers() == 1, name
                if expected:
                    assert page.evaluate(_LAST_PICTURE)["pixels"] == expected, name
            checks.append(name)
            return page.evaluate("() => clipboardCalls")

        calls = scenario("ordinary-text-and-PNG", {"text": "これは普通のメモです", "items": [binary()]})
        assert (calls["read"], calls["readText"]) == (1, 1)
        scenario("base64-of-nonimage-and-PNG", {"text": base64.b64encode(b"ordinary text").decode(), "items": [binary()]})
        assert scenario("image-Base64-wins-over-binary", {"text": uri, "items": [binary(green)]})["read"] == 0
        scenario("raw-image-Base64", {"text": image, "noRead": True})
        scenario("BOM-case-parameters-and-wrapping", {"text": "﻿ DATA:IMAGE/PNG;charset=utf-8;BASE64,\n" + image + "\n"})
        calls = scenario("invalid-image-data-URI-does-not-import-stale-PNG", {"text": "data:image/png;base64,!!!", "items": [binary()]},
                         "clipboard-invalid-image")
        assert calls["read"] == 0
        for name, text in (("truncated-raw-PNG-signature", "iVBORw0KGg"), ("truncated-PNG-URI-payload", "data:image/png;base64,iVBORw0KGg")):
            calls = scenario(name + "-does-not-import-stale-PNG", {"text": text, "items": [binary(green)]}, "clipboard-invalid-image")
            assert calls["read"] == 0, name
        assert scenario("near-magic-note-falls-back-to-binary", {"text": "iVBORw0KG ordinary note", "items": [binary()]})["read"] == 1
        scenario("invalid-image-URI-header", {"text": "data:image/png,abc", "items": [binary()]}, "clipboard-invalid-image")
        scenario("MIME-mismatch-text", {"text": uri.replace("image/png", "image/jpeg"), "items": [binary()]}, "clipboard-invalid-image")
        scenario("unsupported-image-URI", {"text": "data:image/gif;base64,R0lGODlh", "items": [binary()]}, "clipboard-invalid-image")
        scenario("recognized-raw-image-with-invalid-padding", {"text": image + "=", "items": [binary()]}, "clipboard-invalid-image")
        scenario("undecodable-image-text", {"text": "data:image/png;base64," + base64.b64encode(bytes.fromhex("89504e470d0a1a0a000000000000")).decode(),
                                            "items": [binary()]}, "clipboard-invalid-image")
        scenario("text-denied-image-readable", {"textError": "NotAllowedError", "items": [binary()]})
        scenario("text-failed-image-readable", {"textError": "UnknownError", "items": [binary()]})
        scenario("text-unsupported-image-readable", {"textError": "NotSupportedError", "items": [binary()]})
        scenario("binary-only-API", {"noText": True, "items": [binary()]})
        scenario("both-APIs-denied", {"textError": "NotAllowedError", "readError": "NotAllowedError"}, "paste-dialog")
        scenario("normal-text-image-denied", {"text": "memo", "readError": "NotAllowedError"}, "paste-dialog")
        scenario("security-error", {"noText": True, "readError": "SecurityError"}, "paste-dialog")
        scenario("API-absent", {"absent": True}, "paste-dialog")
        scenario("read-methods-absent", {"noText": True, "noRead": True}, "paste-dialog")
        scenario("API-NotSupportedError", {"noText": True, "readError": "NotSupportedError"}, "paste-dialog")
        scenario("API-other-failure", {"noText": True, "readError": "UnknownError"}, "paste-dialog")
        scenario("text-only-no-image", {"text": "memo", "noRead": True}, "clipboard-no-image")
        assert scenario("empty-clipboard", {}, "paste-dialog")["readText"] == 1, "readText is not asked twice"
        scenario("nonimage-items", {"items": [{"formats": [{"type": "text/html"}]}]}, "paste-dialog")

        reset()                                                                     # ✍️ the manual paste
        page.evaluate("() => Object.defineProperty(navigator, 'clipboard', {configurable: true, value: undefined})")
        page.evaluate("() => IronmateSlideStudio.act('clipboard')")
        paste = page.locator("#slides-paste")
        assert paste.evaluate("""async dialog => {                                  // a close event comes later, after it may be open again
            const closed = new Promise(resolve => dialog.addEventListener("close", resolve, { once: true }));
            dialog.close(); dialog.showModal();
            const draft = dialog.querySelector("textarea"); draft.value = "new paste draft";
            await closed;
            return draft.value === "new paste draft";
        }"""), "a queued close event must not clear the reopened dialog"
        markdown = "# 東京 🧪\n\n本文\n\n ---\n\n---\n\n## 2枚目"                      # split_slides keeps an empty middle page
        paste.locator("textarea").fill("data:text/markdown;charset=utf-8;base64," + base64.b64encode(markdown.encode()).decode())
        paste.get_by_role("button", name="読み込む").click()
        try:
            paste.wait_for(state="hidden")
        except Exception as cause:
            diagnostic = page.evaluate("""() => ({app: document.querySelector("#slides-status").textContent,
                dialog: document.querySelector("#slides-paste-status").textContent,
                textareaLength: document.querySelector("#slides-paste-text").value.length,
                pages: IronmateSlideStudio.deck.slides.length, focused: document.activeElement?.id})""")
            raise AssertionError(f"the manual Markdown paste did not finish: {diagnostic} {errors}") from cause
        assert page.evaluate("() => IronmateSlideStudio.deck.slides.map(slide => slide.layers[0]?.text || '')") == ["東京 🧪", "", "2枚目"]
        checks.append("manual-clipboard-Markdown-empty-middle-slide")

        scenario("later-item-after-getType-denial", {"items": [{"formats": [{"type": "image/png", "error": "NotAllowedError"}]}, binary()]})
        scenario("later-format-after-corrupt-image", {"items": [{"formats": [{"type": "image/jpeg", "base64": image}, {"type": "image/png", "base64": image}]}]})
        scenario("binary-MIME-mismatch", {"items": [binary(image, "image/jpeg")]}, "clipboard-invalid-image")
        calls = scenario("binary-over-32MiB-before-arrayBuffer", {"items": [{"formats": [{"type": "image/png", "base64": image, "oversized": True}]}]},
                         "clipboard-invalid-image")
        assert calls["arrayBuffer"] == 0
        limit = bytearray(32 * 1024 * 1024)                                         # the real decoded-byte ceiling: 32 MiB and +1
        raw = base64.b64decode(image)
        limit[:len(raw)] = raw
        at_limit = base64.b64encode(limit).decode()
        scenario("binary-exactly-32MiB", {"items": [binary(at_limit)]})
        scenario("raw-Base64-exactly-32MiB", {"text": at_limit})
        over = base64.b64encode(bytes(limit) + b"\0").decode()
        scenario("raw-Base64-over-32MiB", {"text": over, "items": [binary()]}, "clipboard-invalid-image")
        scenario("URI-Base64-over-32MiB", {"text": "data:image/png;base64," + over}, "clipboard-invalid-image")

        reset()                                                                     # 🫳 a dropped file
        page.evaluate(_DROP, {"types": ["image/png"], "image": image})
        page.wait_for_function("() => IronmateSlideStudio.deck.slides[0].layers.length === 1")
        assert page.evaluate(_LAST_PICTURE) == {"width": 3, "height": 1, "pixels": _PIXELS}
        checks.append("drop-file-RGBA-dimensions")
        before = snapshot()
        page.evaluate(_DROP, {"types": ["image/jpeg"], "image": image})              # PNG bytes said to be JPEG
        page.wait_for_function("() => document.querySelector('#slides-status').dataset.error === 'true'")
        assert snapshot() == before
        reset()
        page.evaluate(_DROP, {"types": ["image/png", "image/png"], "image": image})  # two files: the first comes in
        page.wait_for_function("() => IronmateSlideStudio.deck.slides[0].layers.length === 1")
        checks.append("drop-rejects-wrong-MIME-and-takes-the-first-file")

        for act, check in (("image", "image"), ("camera", "camera-image")):         # 📥 画像 / カメラ: the same strict import
            chooser = f'#slides-toolbar [data-ui-file="{act}"]'
            reset()
            page.locator(chooser).set_input_files({"name": "rgba.png", "mimeType": "image/png", "buffer": raw})
            page.wait_for_function("() => IronmateSlideStudio.deck.slides[0].layers.length === 1")
            assert page.evaluate(_LAST_PICTURE) == {"width": 3, "height": 1, "pixels": _PIXELS}
            checks.append(check + "-file-input-RGBA-dimensions")
            before = snapshot()
            page.evaluate("""chooser => { const input = document.querySelector(chooser);
                Object.defineProperty(input, "files", { configurable: true, value: [] }); input.dispatchEvent(new Event("change")); }""", chooser)
            assert snapshot() == before
            checks.append(check + "-cancel-keeps-deck")
            page.evaluate("chooser => delete document.querySelector(chooser).files", chooser)

        for kind in ("image/jpeg", "image/webp"):                                   # the browser's own encoders and decoders
            encoded = page.evaluate("""kind => { const cv = document.createElement("canvas"); cv.width = 3; cv.height = 2;
                const ctx = cv.getContext("2d"); ctx.fillStyle = "#20a060"; ctx.fillRect(0, 0, 3, 2); return cv.toDataURL(kind); }""", kind)
            assert encoded.startswith(f"data:{kind};base64,"), "the browser encodes " + kind
            scenario(kind + "-binary", {"items": [binary(encoded.split(",")[1], kind)]}, None, None)
            result = page.evaluate(_LAST_PICTURE)
            assert (result["width"], result["height"]) == (3, 2), kind

        def sides():                                                                # 🖼️ never refused for its size: fitted to 4 MP / 1920
            return page.evaluate("""async () => { const img = new Image();
                img.src = IronmateSlideStudio.deck.slides[0].layers.at(-1).src; await img.decode(); return [img.width, img.height]; }""")
        scenario("1920-long-side-accepted-without-resize", {"items": [binary(base64.b64encode(_rgba_png(1920, 1080)).decode())]}, None, None)
        assert sides() == [1920, 1080]
        scenario("over-4MP-shrunk-to-1920", {"items": [binary(base64.b64encode(_rgba_png(4096, 3072)).decode())]}, None, None)
        width, height = sides()
        assert width == 1920 and abs(width / height - 4 / 3) < 0.01, (width, height)

        native = "not exercised"                                                    # 📋 the real clipboard: Chromium only
        if engine == "chromium":
            reset()
            page.evaluate("() => delete navigator.clipboard")
            host.context.grant_permissions(["clipboard-read", "clipboard-write"])
            page.evaluate("""async ({image}) => {
                const bytes = Uint8Array.from(atob(image), c => c.charCodeAt(0));
                await navigator.clipboard.write([new ClipboardItem({
                    "text/plain": new Blob(["ordinary memo"], { type: "text/plain" }),
                    "image/png": new Blob([bytes], { type: "image/png" }) })]); }""", {"image": image})
            # Hosted slide I/O now belongs to the shared header; its duplicate iframe toolbar is hidden.
            page.evaluate("""() => document.addEventListener('ui-chrome-action', event => {
                if (event.detail?.key === 'clipboard') document.documentElement.dataset.nativeClipboardDelivery =
                    JSON.stringify({focused: document.hasFocus(), active: navigator.userActivation?.isActive});
            }, {capture: true})""")
            _studio_action(host, "open", "clipboard").click()
            native_state = """() => ({layers: IronmateSlideStudio.deck.slides[0].layers.length,
                error: document.querySelector('#slides-status').dataset.error,
                fallback: document.querySelector('#slides-paste').open,
                delivery: document.documentElement.dataset.nativeClipboardDelivery ?? null,
                focused: document.hasFocus()})"""
            try:
                page.wait_for_function(f"""() => {{ const s = ({native_state})(); return s.layers === 1
                    || s.error === 'true' || s.fallback; }}""")
            except sync_api_timeout as cause:
                raise AssertionError(f"Native clipboard action never settled: {page.evaluate(native_state)}") from cause
            native_result = page.evaluate(native_state)
            assert native_result["delivery"] and native_result["layers"] == 1, native_result
            assert native_result["error"] == "false" and not native_result["fallback"], native_result
            assert page.evaluate(_LAST_PICTURE)["pixels"] == _PIXELS
            checks.append("native-Chromium-mixed-text-PNG")
            native = "ClipboardItem write + button read, mixed text/plain and image/png"

        assert errors == [] and remote == [], (errors, remote)
        host.screenshot(path=str(output / f"{engine}.png"))
        (output / f"{engine}.json").write_text(json.dumps({
            "engine": engine, "version": browser.version, "playwright": importlib.metadata.version("playwright"),
            "hosting": "Portfolio /tools/#slide-studio", "clipboardMatrix": "injected API boundary, real UI/codec",
            "nativeClipboard": native, "checks": checks, "pageErrors": errors, "externalRequests": remote,
            "physicalAndroidIOS": "not tested",
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    finally:
        browser.close()


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's voice.mjs")
@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
def test_the_page_is_read_aloud_by_the_scrolls_voice(engine, playwright):
    """🔊 On the same three engines (WebKit as Playwright's iPhone 13), the ルビ among 🗃️'s notations: no voice is fetched before the press; one tap reads
    with kome-tts, 📍 from the heading brought to the screen, and it goes on by itself when each text ends; a pronunciation opens mame-tts; ⏹ stops."""
    origin = os.environ["STUDIO_ORIGIN"]
    options = {"viewport": {"width": 390, "height": 848}, "has_touch": True}
    if engine == "webkit":
        options = {key: value for key, value in playwright.devices["iPhone 13"].items() if key != "default_browser_type"}
    browser = getattr(playwright, engine).launch(**({"channel": "chromium"} if engine == "chromium" and not os.environ.get("STUDIO_CHROME") else
                                                    {"executable_path": os.environ["STUDIO_CHROME"]} if engine == "chromium" else {}))
    try:
        page = browser.new_page(**options)
        page.set_default_timeout(60000)
        errors, voices = [], []
        page.on("pageerror", lambda error: errors.append(error.message))
        page.on("request", lambda sent: voices.append(urlsplit(sent.url).path.partition("/tools/vendor/")[2])
                if re.search("/tools/vendor/(voice|kome-tts|mame-tts)", sent.url) else None)
        if engine == "firefox":   # CI has no sound output and Firefox then refuses to play: a clock stands in for the sound
            page.add_init_script("""let clock; HTMLMediaElement.prototype.play = function () { clearTimeout(clock);
              clock = setTimeout(() => this.onended?.(), 1600); this.onplaying?.(); return Promise.resolve() };
              HTMLMediaElement.prototype.pause = () => clearTimeout(clock)""")
        page.goto(origin + "/tools/#examples--markdown-の記法")                                  # 📖 the section it stands in: a closed one is not read
        heading = page.locator("[id='examples--markdown-の記法']")
        heading.wait_for(state="visible")
        page.locator("#examples-panel ruby").first.wait_for(state="attached")
        page.locator(".ui-chrome[data-js] [data-ui-read][data-js]").wait_for(state="attached")
        gear = page.locator('.ui-chrome [data-menu="settings"] > summary')
        gear.tap()
        choice = page.locator("[data-ui-read-voice]")
        expect(choice).to_be_visible()
        expect(choice).to_have_value("")  # the registered local Japanese voice remains the default
        gear.tap()  # opening settings never starts the reader or fetches its voice
        assert page.locator("[data-ui-read]").get_attribute("data-state") == "off"
        assert voices == []
        panel, reading = page.locator("[data-ui-read]"), page.locator("[data-ui-reading]")
        expect(panel).to_have_attribute("data-ui-read-cache", "../tools/vendor/pswb/js/sfx.js")
        assert panel.evaluate("(e)=>new URL(e.dataset.uiReadCache,document.baseURI).origin===location.origin")
        page.locator("[data-ui-read-start]").tap()
        expect(panel).to_have_attribute("data-state", "reading", timeout=30000)
        panel.locator("[data-read=play]").tap()                                                   # ⏸, go to the heading and 📍 read from there
        for _ in range(40):                                                                      # figures above it still take their places: bring it to the top until it stays
            if page.evaluate("e => { const top = e.getBoundingClientRect().top; scrollBy(0, top - 72); return Math.abs(top - 72) < 2 }", heading.element_handle()):
                break
            page.wait_for_timeout(250)
        panel.locator("[data-read=here]").tap()
        page.wait_for_function("e => e.hasAttribute('data-ui-reading')", arg=heading.element_handle())
        assert "voice.mjs" in voices and "kome-tts/kome.wasm" in voices, voices
        first = panel.locator("[data-read-at]").text_content()
        expect(panel.locator("[data-read-at]")).not_to_have_text(first, timeout=30000)           # a text ended and the next one began: it sounds
        word = page.locator("#examples-panel ruby", has_text="quinoa").first
        for _ in range(120):                                                                     # (the notations before it are read first)
            if word.evaluate("e => !!e.closest('[data-ui-reading]')"):
                break
            before = panel.locator("[data-read-at]").text_content()
            panel.locator("[data-read=next]").tap()
            expect(panel.locator("[data-read-at]")).not_to_have_text(before, timeout=30000)
        assert word.evaluate("e => !!e.closest('[data-ui-reading]')")
        expect(panel).to_have_attribute("data-state", "reading", timeout=30000)
        assert any(name.startswith("mame-tts/") for name in voices), voices
        panel.locator("[data-read=stop]").tap()
        expect(reading).to_have_count(0)
        assert panel.locator("[data-read-said]").text_content() == "" and errors == []
        assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
    finally:
        browser.close()


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's qr.mjs")
@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
def test_the_restore_spell_code_carries_the_site_to_another_browser(engine, playwright, tmp_path):
    """🔳 On the same three engines (WebKit as Playwright's iPhone 13) and the real QR code: what one browser keeps — settings, a random
    adventure, pins, drafts, a song — is shown as one code and read in an empty one from a photo of the screen, from a tilted, noisy
    camera and from its address; nothing changes before 🔮, and then every value is the same. A damaged code and another site's are refused, the
    fullest code still reads, and no request leaves the page while it reads. (No real camera or phone is behind this.)"""
    origin, rng = os.environ["STUDIO_ORIGIN"], random.Random()
    options = {"viewport": {"width": 390, "height": 848}, "has_touch": True}
    if engine == "webkit":
        options = {key: value for key, value in playwright.devices["iPhone 13"].items() if key != "default_browser_type"}
    browser = getattr(playwright, engine).launch(**({"channel": "chromium"} if engine == "chromium" and not os.environ.get("STUDIO_CHROME") else
                                                    {"executable_path": os.environ["STUDIO_CHROME"]} if engine == "chromium" else {}))
    root = '.ui-chrome [data-menu="settings"] '
    stored = "() => Object.fromEntries(Object.keys(localStorage).map(key => [key, localStorage.getItem(key)]))"
    told = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))   # noqa: E731
    said_in = {"ui-chrome:tools-chrome": '{"lang":"ja"}'}
    kept = {**said_in, "pswb-theme": "green", "portfolio-world:favorites/1": '{"stars":["village-spot-inn"]}',
            "portfolio-map-pins/1": told([{"lat": round(rng.uniform(26, 43), 6), "lon": round(rng.uniform(127, 143), 6), "label": f"📍 {n}"} for n in range(rng.randint(2, 6))]),
            "ui-world-rpg:overworld-map": told({"world": "overworld", "data": {"exp": rng.randrange(9999), "gold": rng.randrange(9999), "note": "🍠やくそう"}}),
            "pswb-drafts:portfolio-song-octave": str(rng.randint(2, 6)), "dragowing-heatmap/2:source": f"{rng.randrange(99)},=A1*2",
            "portfolio-song": told({"key": "C", "bpm": rng.randint(60, 180), "tracks": []})}
    errors, sent = [], []

    def visit(path, state):
        context = browser.new_context(**options)
        context.add_init_script("if (!sessionStorage.filled) {sessionStorage.filled = 1;for (const [key, value] of Object.entries(" + told(state) + ")) localStorage.setItem(key, value)}")
        page = context.new_page()
        page.set_default_timeout(30000)
        page.on("pageerror", lambda error: errors.append(error.message))
        page.on("request", lambda request: sent.append(request.url))
        page.goto(origin + path)
        page.wait_for_selector(".ui-chrome[data-js]")
        return page

    def unfold(page):
        page.locator(root + "> summary").click()
        page.locator(root + ".ui-chrome-spell > summary").click()

    def cast(page):
        with page.expect_navigation():
            page.locator(root + '[data-spell="cast"]').click()
        page.wait_for_selector(".ui-chrome[data-js]")
        now = page.evaluate(stored)
        lives = ("ui-world", "ui-chrome")                                                                 # the page itself adds to these two once it runs
        assert {key: now.get(key) for key in kept if not key.startswith(lives)} == {key: value for key, value in kept.items() if not key.startswith(lives)}
        assert "pswb-face-style" not in now and "pswb-face" not in now

    try:
        source = visit("/", {**kept, "pswb-face-style": "solid", "pswb-face": '{"head":"#7c3aed"}', "pswb-clip": '["copied"]', "another-project": "stays home"})
        unfold(source)
        assert not [url for url in sent if "spell.mjs" in url or "qr.mjs" in url]                       # loaded at the press
        source.locator(root + '[data-spell="qr"]').click()
        view = source.locator(root + "[data-spell-dialog]")
        expect(view.locator("svg")).to_be_visible()
        expect(view.locator("[data-spell-note]")).to_contain_text("保存した中身が入っています")
        expect(view.locator("[data-spell-note]")).not_to_contain_text("コピー履歴")
        photo = view.locator("svg").screenshot()
        (tmp_path / f"spell-{engine}.png").write_bytes(photo)
        shown = view.bounding_box()
        assert shown["x"] >= 0 and shown["x"] + shown["width"] <= source.evaluate("innerWidth") + 1

        # 🖼️ the photo, in a browser that keeps something of its own
        target = visit("/", {**said_in, "pswb-theme": "red", "another-project": "mine"})
        unfold(target)
        before = target.evaluate(stored)
        said, reads = target.locator(root + "[data-spell-said]"), target.locator(root + "[data-spell-file]")
        reads.set_input_files({"name": "spell.png", "mimeType": "image/png", "buffer": photo})
        expect(said).to_contain_text(f"🔎 🎨 設定 · 🌍 ワールド · 📍 地図のピン · 🎼 曲 · 📝 下書き · {len(kept)} → 🔮")
        assert target.evaluate(stored) == before
        address = target.locator(root + "[data-spell-text]").input_value()
        cast(target)
        assert target.evaluate(stored)["another-project"] == "mine" and "pswb-clip" not in target.evaluate(stored)

        # 🔨 a code with its middle covered, another site's, and the fullest one there is, drawn and read by the same module
        page = visit("/", {**said_in, "pswb-theme": "red"})
        unfold(page)
        before, said, reads = page.evaluate(stored), page.locator(root + "[data-spell-said]"), page.locator(root + "[data-spell-file]")
        pictures = page.evaluate("""async ([address, digits]) => {
          const {drawQR, readQR} = await import('/tools/spell.mjs');
          const draw = async (svg, side, cover) => {const image = new Image(), canvas = document.createElement('canvas');canvas.width = canvas.height = side;
            image.width = image.height = side;image.src = URL.createObjectURL(new Blob([svg.replace('<svg ', `<svg width="${side}" height="${side}" `)], {type: 'image/svg+xml'}));await image.decode();
            const ctx = canvas.getContext('2d');ctx.drawImage(image, 0, 0, side, side);if (cover) {ctx.fillStyle = '#888';ctx.fillRect(side * .3, side * .3, side * .4, side * .4)}return canvas};
          const here = address + '#spell=', code = n => drawQR([[here, 'Byte'], ['7'.repeat(n), 'Numeric']]);
          let low = 1, high = 8000;while (high - low > 1) {const middle = (low + high) >> 1;if (code(middle)) low = middle;else high = middle}
          const full = await draw(code(low), 1200), read = readQR(full.getContext('2d').getImageData(0, 0, 1200, 1200));
          return {broken: (await draw(drawQR([[here, 'Byte'], [digits, 'Numeric']]), 900, true)).toDataURL().split(',')[1],
            other: (await draw(drawQR([['https://example.com/', 'Byte']]), 400)).toDataURL().split(',')[1], side: Number(code(low).match(/viewBox="0 0 (\\d+)/)[1]), most: low, same: read === here + '7'.repeat(low)}}""",
            [origin + "/", address])
        assert pictures["side"] == 177 + 8 and pictures["most"] > 6900 and pictures["same"], {k: pictures[k] for k in ("side", "most", "same")}
        for name, answer in (("broken", "⚠️"), ("other", "⚠️ じゅもんが ちがいます")):
            reads.set_input_files({"name": name + ".png", "mimeType": "image/png", "buffer": base64.b64decode(pictures[name])})
            expect(said).to_contain_text(answer)
            assert page.evaluate(stored) == before

        # 📱 the address a camera app opens
        landed = visit("/#spell=" + address, {})
        expect(landed.locator(root + "[data-spell-said]")).to_contain_text("→ 🔮")
        assert landed.url == origin + "/" and "pswb-theme" not in landed.evaluate(stored)
        cast(landed)

        # 📷 the camera: the code small, turned and noisy in a 1280 × 720 frame
        # The QR settings are global across tool routes. Use a static view:
        # the home route independently warms the chat's Pyodide worker on idle.
        # No request is excluded from the camera privacy assertion below.
        seer = visit("/tools/#examples", {})
        seer.wait_for_function("uiViews.current === 'examples'")
        assert seer.evaluate("document.documentElement.dataset.chatReady !== 'true'")
        unfold(seer)
        seer.evaluate("""([picture, turn, side, noise]) => {const canvas = document.createElement('canvas'), image = new Image(), ctx = canvas.getContext('2d');canvas.width = 1280;canvas.height = 720;
          window.rawScanFrames = []; const getPixels = CanvasRenderingContext2D.prototype.getImageData;
          CanvasRenderingContext2D.prototype.getImageData = function(...args) {const pixels = getPixels.apply(this, args), output = this.canvas;
            if (output !== canvas && !output.isConnected && output.width === canvas.width && output.height === canvas.height)
              queueMicrotask(() => rawScanFrames.push([output.width, output.height, output.isConnected])); return pixels};
          image.onload = () => setInterval(() => {ctx.setTransform(1, 0, 0, 1, 0, 0);ctx.fillStyle = '#b9b4a8';ctx.fillRect(0, 0, 1280, 720);ctx.translate(640, 360);ctx.rotate(turn);ctx.drawImage(image, -side / 2, -side / 2, side, side);
            ctx.setTransform(1, 0, 0, 1, 0, 0);for (let n = 0; n < 1500; n++) {ctx.fillStyle = `rgb(0 0 0 / ${Math.random() * noise})`;ctx.fillRect(Math.random() * 1280, Math.random() * 720, 3, 3)}}, 60);
          image.src = 'data:image/png;base64,' + picture;
          Object.defineProperty(navigator, 'mediaDevices', {configurable: true, value: {getUserMedia: async () => window.stream = canvas.captureStream(15)}})}""",
                      [base64.b64encode(photo).decode(), rng.uniform(-.2, .2), rng.uniform(480, 600), rng.uniform(.05, .3)])
        sent.clear()
        seer.locator(root + '[data-spell="camera"]').click()
        expect(seer.locator(root + "[data-spell-said]")).to_contain_text("→ 🔮", timeout=30000)
        assert seer.evaluate("stream.getTracks().every(track => track.readyState === 'ended')")
        seer.wait_for_function("rawScanFrames.length > 0")
        assert all(frame == [0, 0, False] for frame in seer.evaluate("rawScanFrames"))
        assert [url for url in sent if not url.startswith((origin + "/", "blob:", "data:"))] == []
        cast(seer)
        assert errors == []
    finally:
        browser.close()


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged QR assets")
@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
def test_restore_spell_code_explicit_decimal_v2_and_legacy_qr(engine, playwright):
    """Actual shared QR generator/reader: opt-in v2, legacy default, preview before cast, strict malformed envelope refusal."""
    origin = os.environ["STUDIO_ORIGIN"]
    options = {"viewport": {"width": 390, "height": 848}, "has_touch": True}
    if engine == "webkit":
        options = {key: value for key, value in playwright.devices["iPhone 13"].items() if key != "default_browser_type"}
    browser = getattr(playwright, engine).launch(**({"channel": "chromium"} if engine == "chromium" and not os.environ.get("STUDIO_CHROME") else
                                                    {"executable_path": os.environ["STUDIO_CHROME"]} if engine == "chromium" else {}))
    root = '.ui-chrome [data-menu="settings"] '
    stored = "() => Object.fromEntries(Object.entries(localStorage))"
    lang = {"ui-chrome:tools-chrome": '{"lang":"ja"}'}
    kept = {**lang, "pswb-theme": "green", "portfolio-map-pins/1": '[{"lat":35.5,"lon":139.5,"label":"日本語"}]'}
    mine = {**lang, "pswb-theme": "red", "another-project": "mine"}
    contexts = []
    try:
        def visit(state, path="/"):
            ctx = browser.new_context(**options)
            contexts.append(ctx)
            ctx.add_init_script("if(!sessionStorage.seeded){sessionStorage.seeded=1;for(const[k,v]of Object.entries(" +
                                json.dumps(state, ensure_ascii=False) + "))localStorage.setItem(k,v)}")
            page = ctx.new_page()
            page.set_default_timeout(30000)
            page.goto(origin + path)
            page.wait_for_selector(".ui-chrome[data-js]")
            return page

        def unfold(page):
            page.locator(root + "> summary").click()
            page.locator(root + ".ui-chrome-spell > summary").click()

        def read_photo(photo, expected):
            target = visit(mine)
            unfold(target)
            before = target.evaluate(stored)
            box = target.locator(root + "[data-spell-text]")
            target.locator(root + "[data-spell-file]").set_input_files(
                {"name": "spell.png", "mimeType": "image/png", "buffer": photo})
            expect(box).to_have_value(expected)
            expect(target.locator(root + "[data-spell-said]")).to_contain_text("→ 🔮")
            assert target.evaluate(stored) == before
            code = box.input_value()
            with target.expect_navigation():
                target.locator(root + '[data-spell="cast"]').click()
            target.wait_for_selector(".ui-chrome[data-js]")
            now = target.evaluate(stored)
            assert all(now[key] == value for key, value in kept.items() if key != "ui-chrome:tools-chrome")
            assert now["another-project"] == "mine" and "pswb-clip" not in now
            return code

        source = visit({**kept, "pswb-clip": '["private"]'})
        unfold(source)
        kinds = source.locator(root + "[data-spell-kinds]")
        expect(kinds).to_have_value("64")
        source.locator(root + '[data-spell="qr"]').click()
        dialog = source.locator(root + "[data-spell-dialog]")
        expect(dialog.locator("svg")).to_be_visible()
        legacy = read_photo(dialog.locator("svg").screenshot(), re.compile(r"^[0-9]+$"))
        source.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        kinds.select_option("decimal-v2")
        source.locator(root + '[data-spell="write"]').click()
        box = source.locator(root + "[data-spell-text]")
        expect(box).to_have_value(re.compile(r"^v2:[1-9][0-9]*:[0-9]+$"))
        envelope = box.input_value()
        assert envelope.split(":")[2][:-1] == legacy
        assert int(envelope.split(":")[1]) == len(envelope.split(":")[2])
        source.locator(root + '[data-spell="qr"]').click()
        expect(dialog.locator("svg")).to_be_visible()
        read_photo(dialog.locator("svg").screenshot(), envelope)

        # The same v2 QR address is recognized without preselecting v2 on the receiving browser.
        address = visit(mine, "/#spell=" + envelope)
        expect(address.locator(root + "[data-spell-text]")).to_have_value(envelope)
        assert address.evaluate(stored)["pswb-theme"] == "red"
        assert "portfolio-map-pins/1" not in address.evaluate(stored)
        with address.expect_navigation():
            address.locator(root + '[data-spell="cast"]').click()
        address.wait_for_selector(".ui-chrome[data-js]")
        assert address.evaluate(stored)["portfolio-map-pins/1"] == kept["portfolio-map-pins/1"]

        at = envelope.rfind(":") + 1
        corrupt = envelope[:at] + str((int(envelope[at]) + 1) % 10) + envelope[at + 1:]
        for malformed in (corrupt, envelope[:-1], envelope.replace("v2:", "v2:0", 1)):
            invalid = visit(mine, "/#spell=" + malformed)
            expect(invalid.locator(root + "[data-spell-said]")).to_contain_text("⚠️ じゅもんが ちがいます")
            assert invalid.evaluate(stored)["pswb-theme"] == "red"
            assert "portfolio-map-pins/1" not in invalid.evaluate(stored)
            assert invalid.url == origin + "/"
    finally:
        browser.close()

@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged QR assets")
@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
def test_restore_spell_code_flushes_live_song_and_opt_in_input(engine, playwright):
    """With the QR module pre-warmed, an edit and immediate export must include it, and private text needs explicit selection."""
    origin = os.environ["STUDIO_ORIGIN"]
    browser = getattr(playwright, engine).launch(**({"channel": "chromium"} if engine == "chromium" and not os.environ.get("STUDIO_CHROME") else
                                                    {"executable_path": os.environ["STUDIO_CHROME"]} if engine == "chromium" else {}))
    root = '.ui-chrome [data-menu="settings"] '
    try:
        context = browser.new_context(viewport={"width": 390, "height": 848}, accept_downloads=True)
        draft = {"key": "C", "bpm": 120, "order": "", "lyrics": "", "tracks": [{"id": "backup-a", "name": "a", "voice": "sine", "notes": []}]}
        context.add_init_script("if (!sessionStorage.seeded){sessionStorage.seeded=1;localStorage.setItem('portfolio-song'," + json.dumps(json.dumps(draft)) + ")}")
        source = context.new_page()
        source.goto(origin + "/tools/#listen-compose")
        expect(source.locator('[data-track-id="backup-a"]')).to_be_visible(timeout=60000)
        source.locator(root + "> summary").click()
        source.locator(root + ".ui-chrome-spell > summary").click()
        source.evaluate("async()=>{await import('/tools/spell.mjs')}")
        # The user's edit and export take place in one browser task, before the 300 ms debounce.
        source.evaluate("""root=>{
          const box=document.querySelector('[data-track-id="backup-a"]'),name=box.querySelector('[data-track-name]');
          name.value='QR即時保存';name.dispatchEvent(new Event('input',{bubbles:true}));
          box.querySelector('[data-track-input]').click();
          document.querySelector(root+'[data-spell="qr"]').click();
        }""",root)
        view=source.locator(root+"[data-spell-dialog]");expect(view.locator("svg")).to_be_visible(timeout=30000)
        photo=view.locator("svg").screenshot()
        stored=source.evaluate("JSON.parse(localStorage.getItem('portfolio-song'))")
        assert stored["tracks"][0]["name"]=="QR即時保存" and stored["tracks"][0]["input_target"] is True
        target=browser.new_context(viewport={"width":390,"height":848}).new_page()
        target.goto(origin+"/tools/#listen-compose")
        target.wait_for_selector(".ui-chrome[data-js]")
        target.locator(root+"> summary").click()
        target.locator(root+".ui-chrome-spell > summary").click()
        target.locator(root+"[data-spell-file]").set_input_files({"name":"qr.png","mimeType":"image/png","buffer":photo})
        expect(target.locator(root+"[data-spell-said]")).to_contain_text("→ 🔮")
        with target.expect_navigation():
            target.locator(root+'[data-spell="cast"]').click()
        track=target.locator('[data-track-id="backup-a"]')
        expect(track.locator("[data-track-name]")).to_have_value("QR即時保存",timeout=60000)
        expect(track.locator("[data-track-input]")).to_be_checked()
        source.keyboard.press("Escape")
        # JSON uses the same pre-export flush, not a second payload.
        with source.expect_download() as download:
            source.evaluate("""root=>{
              const field=document.querySelector('[data-track-id="backup-a"] [data-track-name]');
              field.value='JSON即時保存';field.dispatchEvent(new Event('input',{bubbles:true}));
              document.querySelector(root+'[data-spell="file"]').click();
            }""",root)
        state=json.loads(download.value.path().read_text(encoding="utf-8"))["state"]["📜"]
        assert json.loads(state["portfolio-song"])["tracks"][0]["name"]=="JSON即時保存"
        assert "pswb-drafts:myon-portable-unit-expression" not in state
        # An explicit private input group, never administrative/PDF fields or another site's keys.
        source.goto(origin+"/tools/#unit-studio")
        field=source.locator("#unit-studio-expr");expect(field).to_be_visible(timeout=60000)
        field.fill("2 + 3")
        if not source.locator(root.strip()).evaluate("node => node.open"):
            source.locator(root+"> summary").click()
        if not source.locator(root+".ui-chrome-spell").evaluate("node => node.open"):
            source.locator(root+".ui-chrome-spell > summary").click()
        group=source.locator(root+'[data-spell-group][value="📝 原稿・入力"]')
        expect(group).not_to_be_checked()
        group.check()
        with source.expect_download() as download:
            source.locator(root+'[data-spell="file"]').click()
        state=json.loads(download.value.path().read_text(encoding="utf-8"))["state"]["📜"]
        assert state["pswb-drafts:myon-portable-unit-expression"]=="2 + 3"
        assert not any("pdf-studio" in key and "field" in key for key in state)
        # A maximum-size single QR must not silently drop an opted-in group.
        oversized = random.Random(823).randbytes(12000).hex()
        field.fill(oversized)
        source.locator(root+'[data-spell="qr"]').click()
        expect(source.locator(root+"[data-spell-said]")).to_contain_text("原稿・入力", timeout=60000)
        expect(source.locator(root+"[data-spell-said]")).to_contain_text("→ 💾")
        if source.locator(root+"[data-spell-dialog]").evaluate("node => node.open"):
            source.keyboard.press("Escape")
        with source.expect_download() as download:
            source.locator(root+'[data-spell="file"]').click()
        state=json.loads(download.value.path().read_text(encoding="utf-8"))["state"]["📜"]
        assert state["pswb-drafts:myon-portable-unit-expression"]==oversized
    finally:
        browser.close()


@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_text_art_box_cells_are_aligned_and_all_styles_reachable(engine, playwright, request, width, theme):
    """The shipped Examples cards, including a no-newline box, keep their border cells in every row."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    browser = getattr(playwright, engine).launch()
    try:
        page = browser.new_page(viewport={"width": width, "height": 800},
                                has_touch=width == 320, is_mobile=width == 320 and engine != "firefox")
        assert page.goto(origin + "/tools/#examples").ok
        page.wait_for_function("uiViews.current === 'examples'")
        link = page.locator('#examples a[href^="#examples-text-art"]').first
        href = link.get_attribute("href")
        assert href
        page.goto(origin + "/tools/" + href)
        section = page.locator('#examples details:has(h3[id^="examples-text-art"])').last
        panel = section.locator("figure.ascii-artist-panel").filter(has=page.locator("figcaption", has_text="box の style"))
        expect(panel).to_be_visible(timeout=60000)
        page.locator("[data-ui-theme-switch]").first.evaluate(
            "(select, theme) => { select.value = theme; select.dispatchEvent(new Event('change')); }", theme)
        figures = panel.locator("figure.aa-text-art")
        expect(figures).to_have_count(4)
        expect(figures.locator("figcaption")).to_have_text(
            ["single（細い線）", "double（二重線）", "ascii（半角の記号）", "heavy（太い線）"])
        def check(pre):
            pre.scroll_into_view_if_needed()
            result = pre.evaluate(r"""box => {
              // Direct spans use the generator's cells; newline text nodes still separate the rows.
              const rows = [[]];
              for (const child of box.childNodes) {
                if (child.nodeType === Node.TEXT_NODE) {
                  for (const c of child.textContent) if (c === '\n') rows.push([]);
                } else if (child.tagName === 'SPAN') rows.at(-1).push(child);
              }
              const endpoint = (span, last) => {
                const node = span.firstChild, range = document.createRange();
                const i = last ? node.length - 1 : 0;
                range.setStart(node, i); range.setEnd(node, i + 1);
                const r = range.getBoundingClientRect();
                return last ? r.right : r.left;
              };
              const ends = rows.map(row => row.length
                ? [endpoint(row[0], false), endpoint(row.at(-1), true), row[0].getBoundingClientRect().top]
                : null);
              const spread = axis => Math.max(...axis) - Math.min(...axis);
              const card = box.closest('.markdown-card').getBoundingClientRect(), r = box.getBoundingClientRect();
              return {rows: ends.length, complete: ends.every(Boolean),
                left: ends.every(Boolean) ? spread(ends.map(x => x[0])) : null,
                right: ends.every(Boolean) ? spread(ends.map(x => x[1])) : null,
                pitch: ends.every(Boolean) ? ends.slice(1).map((x, i) => x[2] - ends[i][2]) : [],
                lineHeight: parseFloat(getComputedStyle(box).lineHeight),
                visible: Math.min(r.bottom, card.bottom, innerHeight) > Math.max(r.top, card.top, 0)
                  && Math.min(r.right, card.right, innerWidth) > Math.max(r.left, card.left, 0)};
            }""")
            assert result["complete"] and result["visible"], result
            # Range edges measure the actual terminal glyphs; span row pitch is a
            # separate assertion so surrounding fallback text cannot push a border down.
            assert result["left"] <= 1 and result["right"] <= 1, result
            assert all(abs(p - result["lineHeight"]) <= 1 for p in result["pitch"]), result
            return result
        for index in range(4):
            assert check(figures.nth(index).locator("pre"))["rows"] == 4
        one_line = section.locator("figure.aa-text-art pre").filter(has_text="本日は休館です")
        assert check(one_line)["rows"] == 3
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    finally:
        browser.close()


@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_named_graph_styles_are_visible_in_examples(engine, playwright, request, width, theme):
    """The TOON example draws its named node colours and two edge styles in the existing SVG."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    browser = getattr(playwright, engine).launch()
    try:
        page = browser.new_page(viewport={"width": width, "height": 800},
                                has_touch=width == 320, is_mobile=width == 320 and engine != "firefox")
        assert page.goto(origin + "/tools/#examples").ok
        page.wait_for_function("uiViews.current === 'examples'")
        href = page.locator('#examples a[href^="#examples-graph"]').first.get_attribute("href")
        assert href
        page.goto(origin + "/tools/" + href)
        section = page.locator('#examples details:has(h3[id^="examples-graph"])').last
        figure = section.locator('figure.dragowing-figure svg[aria-label="原稿から公開へ（名前付きスタイル）"]')
        expect(figure).to_be_visible(timeout=60000)
        page.locator("[data-ui-theme-switch]").first.evaluate(
            "(select, theme) => { select.value = theme; select.dispatchEvent(new Event('change')); }", theme)
        figure.scroll_into_view_if_needed()
        expect(figure.locator("text")).to_have_text(
            ["原稿から公開へ（名前付きスタイル）", "原稿", "確認", "公開", "進む・完了", "再確認"])
        assert figure.locator('circle[fill="#2563eb"]').count() == 2
        assert figure.locator('circle[fill="#16a34a"]').count() == 2  # a node and its legend
        assert figure.locator('path[stroke-width="3"]:not([stroke-dasharray])').count() == 4  # two edges and arrows
        assert figure.locator('path[stroke-width="2"][stroke-dasharray="6,6"]').count() == 2
        result = figure.evaluate("""svg => {
          const circles = Array.from(svg.querySelectorAll("circle"), n => getComputedStyle(n).fill);
          const dashed = Array.from(svg.querySelectorAll("path[stroke-dasharray]"), n => getComputedStyle(n).strokeDasharray);
          const r = svg.getBoundingClientRect();
          return {circles, dashed, visible: r.width > 0 && r.height > 0 &&
            Math.min(r.right, innerWidth) > Math.max(r.left, 0) &&
            Math.min(r.bottom, innerHeight) > Math.max(r.top, 0)};
        }""")
        assert result["visible"], result
        assert result["circles"] == ["rgb(37, 99, 235)"] * 2 + ["rgb(22, 163, 74)"] * 2, result
        assert all(value != "none" for value in result["dashed"]), result
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    finally:
        browser.close()


@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
def test_a_site_that_takes_the_clipboard_draws_its_figures_in_the_pages_colours(engine, playwright, request):
    """🌗 On the same three engines: with a light device on the site's dark default, then on a light theme, a handbook figure's
    words are the page's text colour and a line dark paper would hide takes the shade written for the side it is on (WebKit
    gave a figure in an <img> the device's side). The plot area clips by its corners there too."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    own = {"channel": "chromium"} if engine == "chromium" else {}
    if engine == "chromium" and os.environ.get("STUDIO_CHROME"):
        own = {"executable_path": os.environ["STUDIO_CHROME"]}
    browser = getattr(playwright, engine).launch(**own)
    try:
        page = browser.new_page(color_scheme="light", viewport={"width": 390, "height": 848})
        page.goto(origin + "/tools/#better-than-word")
        page.locator("#rich-markdown-document figure.dragowing-figure svg").first.wait_for(state="attached", timeout=60000)
        page.locator(".ui-chrome[data-js]").first.wait_for(state="attached", timeout=60000)
        for theme, device, side in (("", "light", 1), ("github-like", "dark", 0), ("modern", "light", 1),
                                    ("terminal", "light", 0), ("terminal", "dark", 1)):
            page.emulate_media(color_scheme=device)
            page.locator("[data-ui-theme-switch]").first.evaluate(
                "(select, theme) => { select.value = theme; select.dispatchEvent(new Event('change')); }", theme)
            seen = page.evaluate("""side => {
              const pen = document.createElement('canvas').getContext('2d');
              const plain = color => { pen.fillStyle = '#000'; pen.fillStyle = color; return pen.fillStyle; };
              const said = {words: 0, lines: 0, clips: 0, wrong: []};
              for (const svg of document.querySelectorAll('#rich-markdown-document figure.dragowing-figure svg')) {
                const ink = plain(getComputedStyle(svg.parentElement).color);
                for (const word of svg.querySelectorAll('text[fill="currentColor"]')) {
                  const shown = plain(getComputedStyle(word).fill); said.words += 1;
                  if (shown !== ink) said.wrong.push([word.textContent, shown, ink]);
                }
                for (const line of svg.querySelectorAll('[style^="stroke:light-dark(#"]')) {
                  const want = line.getAttribute('style').match(/#[0-9a-f]{6}/g)[side], shown = plain(getComputedStyle(line).stroke); said.lines += 1;
                  if (want && shown !== want) said.wrong.push(['line', shown, want]);
                }
                for (const area of svg.querySelectorAll('g[style*="clip-path"]')) {
                  said.clips += 1;
                  if (!getComputedStyle(area).clipPath.startsWith('polygon(')) said.wrong.push(['clip', getComputedStyle(area).clipPath]);
                }
              }
              said.wrong = said.wrong.slice(0, 8);
              return said; }""", side)
            assert seen["words"] > 50 and seen["lines"] and seen["clips"] and not seen["wrong"], (engine, theme, seen)
    finally:
        browser.close()


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with the licensed Tone.js build")
@pytest.mark.parametrize("width,entry", [(320, "listen-compose"), (390, "composition"), (1200, "listen-compose")])
def test_tone_composer_and_listening_share_one_scrollable_view(staged_chromium, width, entry):
    origin = os.environ.get("STUDIO_ORIGIN")
    assert not staged_chromium.contexts, "previous test retained a context"
    with staged_chromium.new_context(viewport={"width": width, "height": 800}) as context:
        page = context.new_page()
        tone_requests = []
        page.on("request", lambda request: tone_requests.append(request.url)
                if request.url.endswith("/tone-studio.min.js") else None)
        page.goto(f"{origin}/tools/#{entry}")
        editor = page.locator("#listen-compose [data-music-editor]")
        melody, tracks = editor.locator("#song-play"), editor.locator("[data-song-track]")
        expect(editor.locator("[data-song-track] textarea")).to_have_count(0)   # 🎼 notes are chips drawn from rows: no text to type
        expect(editor.locator("#song-key")).to_be_in_viewport()
        bpm, order = editor.locator("#song-bpm"), editor.locator("#song-order")
        expect(bpm).to_have_attribute("enterkeyhint", "next")
        expect(order).to_have_attribute("enterkeyhint", "done")
        bpm.fill("137")
        bpm.press("Tab")
        expect(order).to_be_focused()
        expect(bpm).to_have_value("137")
        order.press("Shift+Tab")
        expect(bpm).to_be_focused()
        bpm.fill("120")
        expect(tracks).to_have_count(4)                              # 🎵 🎶 🥁 💿
        track_grid = editor.locator('[data-song-tracks]')
        expect(track_grid.locator(':scope > [data-song-track]')).to_have_count(4)
        boxes = [track_grid.locator('[data-song-track]').nth(i).bounding_box() for i in range(4)]
        if width >= 1200:
            assert abs(boxes[0]['y'] - boxes[1]['y']) < 2
            assert boxes[1]['x'] >= boxes[0]['x'] + boxes[0]['width'] - 1
        else:
            # ↔️ on a phone the tracks stand side by side and scroll sideways, the next one's edge in sight
            assert all(abs(box['y'] - boxes[0]['y']) < 2 for box in boxes), boxes
            assert boxes[0]['x'] + boxes[0]['width'] < boxes[1]['x'] < width, boxes
            assert track_grid.evaluate("el => el.scrollWidth > el.clientWidth")
            assert all(track_grid.locator('[data-track-voice]').nth(i).evaluate("el => el.getBoundingClientRect().width >= 96") for i in range(4))
        assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")

        editor.locator("#song-lyrics-fold > summary").click()   # 🗂️ 📝 歌詞メモ is a fold
        lyrics = editor.get_by_label("歌詞メモ", exact=True)
        lyrics.fill("")
        expect(lyrics).to_have_attribute("placeholder", "歌詞をメモ（任意・再生には使いません）")
        expect(lyrics).to_have_value("")
        assert lyrics.evaluate("el => el.matches(':placeholder-shown')")
        expect(page.locator("iframe:visible")).to_have_count(0)
        assert not tone_requests
        # The complete mock selection is a presentation preference, not another song/editor/player.
        root = page.locator('[data-ui-design-scope="listen-compose"]')
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        choice = settings.locator('[data-chrome-choice="listen-compose-design"]')
        expect(root).to_have_attribute("data-ui-design", "standard")
        expect(root.locator("#listen-compose-design-choice")).to_be_hidden()
        page.evaluate("""() => {
          window.musicFixedNodes = [...document.querySelectorAll(
            '#composition,[data-listen-preview],#song-timeline,[data-track-id],#song-lyrics,#song-sample-rec,#song-cochlea-canvas,#song-open-toon,[data-listen-preview] audio')];
        }""")
        lyrics.fill("編集確認")
        lyrics.focus()
        lyrics.press("End")
        lyrics.press("Space")
        lyrics.press("Shift+ArrowLeft")
        selection = lyrics.evaluate("el=>[el.selectionStart,el.selectionEnd]")
        lyrics.evaluate("el=>{window.musicBlur=0;el.addEventListener('blur',()=>window.musicBlur++)}")
        for design in ("editing", "standard"):
            root.locator("#listen-compose-design-choice").evaluate("(el,v)=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}))}", design)
            expect(root).to_have_attribute("data-ui-design", design)
            expect(lyrics).to_be_focused()
            expect(lyrics).to_have_value("編集確認 ")
            assert lyrics.evaluate("el=>[el.selectionStart,el.selectionEnd]") == selection
            assert page.evaluate("window.musicBlur") == 0
        lyrics.press("Control+z")
        expect(lyrics).to_have_value("編集確認")
        lyrics.fill("")
        for theme in ("github-like", "modern"):
            if not settings.evaluate("el=>el.open"):
                settings.locator(":scope > summary").click()
            settings.locator("[data-ui-theme-switch]").select_option(theme)
            standard_gap = page.evaluate("getComputedStyle(document.documentElement).fontSize")
            for design, gap, label in (("standard", standard_gap, "▶ 再生"), ("editing", "24px", "再生")):
                choice.select_option(design)
                expect(root).to_have_attribute("data-ui-design", design)
                expect(melody).to_have_text(label)
                expect(melody).to_have_attribute("aria-label", "▶ 再生")
                assert track_grid.evaluate("el=>getComputedStyle(el).columnGap") == gap
                assert root.locator("[data-ui-design-workspace] > [data-ui-design-region]").evaluate_all("els=>els.map(e=>e.dataset.uiDesignRegion)") == ["composer","listening"]
                assert page.evaluate("""() => {
                    const current = [...document.querySelectorAll(
                      '#composition,[data-listen-preview],#song-timeline,[data-track-id],#song-lyrics,#song-sample-rec,#song-cochlea-canvas,#song-open-toon,[data-listen-preview] audio')];
                    return current.length === window.musicFixedNodes.length && current.every((el,i)=>el===window.musicFixedNodes[i]);
                }""")
                expect(bpm).to_have_value("120")
                bpm.focus()
                bpm.press("Tab")
                expect(order).to_be_focused()
                assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
        if settings.evaluate("el=>el.open"):
            settings.locator(":scope > summary").click()
        # Continue the existing playback/stop test in the alternate presentation.
        open_song(page, ("A4 C5 E5", "", "", ""))                    # one track sounds; an empty one is silent
        assert chips(tracks.first) == ["VI♪", "I₅♪", "III₅♪"]     # 📥 note names come in as degrees of the key (C)
        editor.locator("#song-loop").check()
        melody.click()
        expect(editor.locator("#song-status")).to_have_text("3音を再生します。", timeout=WARM_PYODIDE_TIMEOUT_MS)   # ⚡ Pyodide already booted by open_song
        transport=editor.locator("#song-audio [data-ui-operation-bar]")
        expect(transport).to_have_attribute("popover","manual")
        assert transport.locator("#song-play,#song-stop,#song-loop").count()==3
        assert transport.locator("#song-preview,#song-save,#song-save-toon").count()==0
        editor.locator("#song-stop").click()
        expect(editor.locator("#song-status")).to_have_text("停止しました。")
        expect(transport).not_to_have_attribute("popover","manual")
        editor.locator("#song-loop").uncheck()
        assert len(tone_requests) == 1

        open_song(page, ("H4", "", "", ""), said="開けません: invalid note: H4")   # what cannot be read is refused at the door, and the song stays
        assert chips(tracks.first) == ["VI♪", "I₅♪", "III₅♪"]
        summary = page.locator("[data-listen-preview] > summary")
        summary.click()
        page.locator("[data-listen-preview] details > summary").last.click()   # 🗂️ one source at a time, side by side as buttons
        last_clip = page.locator("[data-clip] [data-play]").last
        expect(editor.locator("#song-keys-fold")).to_have_js_property("open", False)   # 🗂️ 🎹 the keypad is folded until notes are entered
        editor.locator("#song-key-stamp").check()                                       # ✍️ 入力 opens it
        expect(editor.locator("#song-keys-fold")).to_have_js_property("open", True)
        for control in (last_clip, summary, page.locator('#tools-chrome .ui-world-side [data-menu="save"] > summary'), editor.locator('#song-keys [data-token="vii"]'), melody):
            control.evaluate("el => el.scrollIntoView({block: 'center'})")
            control.click(trial=True)
            assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
        page.evaluate("location.hash = 'slide-studio'")
        expect(editor).to_be_hidden()
        page.evaluate("location.hash = 'listen-compose'")
        expect(melody).to_be_visible()
        expect(last_clip).to_be_hidden()
        page.reload()
        expect(tracks.first.locator("[data-note-index]")).to_have_text(["VI♪", "I₅♪", "III₅♪"])
        expect(tracks.nth(2).locator("[data-note-index]")).to_have_count(0)   # the draft keeps every track


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with the licensed Tone.js build")
def test_tone_composer_number_row_plays_the_song_key_scale(staged_chromium):
    """⌨️ On from the start, the number row plays the song key's scale (1 is the key's own note, 8 9 an octave up, 0 a rest) and,
    while ✍️ 入力 is on, adds it as a degree (I…VII, never a note name) to the track last touched; ⌫ takes the chosen chip or
    the last; ⇧ makes a degree ♭, ⇧ ← → moves the key round the circle of fifths and ◀ ▶ by a semitone (the kept rows stay,
    what they sound moves) and ⇧ ↑ ↓ the octave. Ctrl / Alt with a digit stay the browser's. Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/music-studio)
    as music-number-keys-<UTC>.gif."""
    import pysaiyanweboo as ui

    origin = os.environ.get("STUDIO_ORIGIN")
    assert not staged_chromium.contexts, "previous test retained a context"
    with staged_chromium.new_context(viewport={"width": 1200, "height": 800}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#listen-compose")
        editor = page.locator("#listen-compose [data-music-editor]")
        tracks, status = editor.locator("[data-song-track]"), editor.locator("#song-status")
        first = tracks.first
        expect(editor.locator("#song-play")).to_be_enabled()
        expect(editor.locator("#song-pc-keys")).to_be_checked()                      # ⌨️ on from the start
        editor.locator("#song-key").select_option("C")
        open_song(page, ("", "", "", ""))
        first.locator("[data-track-name]").click()                                 # the track last touched takes the notes
        editor.locator("h2").first.click()                                         # and the keys go to the page, not a field
        expect(first).to_have_attribute("data-current", "")
        page.keyboard.press("1")                                                   # ✍️ off to start with: the key sounds, nothing is added
        assert chips(first) == []
        expect(editor.locator("#song-keys-fold")).to_have_js_property("open", False)
        editor.locator("#song-key-stamp").check()                                  # ✍️ 入力: the keypad opens and the keys add notes
        expect(editor.locator("#song-keys-fold")).to_have_js_property("open", True)
        editor.locator("#song-octave").select_option("4")
        editor.locator("#song-unit").select_option("♪")
        editor.locator("h2").first.click()
        editor.locator("#song-keys").evaluate("el => el.scrollIntoView({block: 'center'})")
        cam = gif_recorder.GifCamera(page)
        cam.hold(300)

        def keys(*names):
            for name in names:
                page.keyboard.press(name)
                cam.hold(160)

        scale = ["I♪", "II♪", "III♪", "IV♪", "V♪", "VI♪", "VII♪", "I₅♪"]
        keys(*"12345678")
        assert chips(first) == scale                                               # 🎼 degrees of the key, never note names
        expect(status).to_have_text("🎵 8 → I 5（C5）")
        assert heard(first) == ["C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5"]
        keys("0", "Shift+3", "Shift+7")
        assert chips(first) == scale + ["⏸♪", "♭III♪", "♭VII♪"]
        keys("Shift+ArrowRight")                                                   # ⭕ C → G: the song moves, its rows stay
        expect(editor.locator("#song-key")).to_have_value("G")
        assert chips(first) == scale + ["⏸♪", "♭III♪", "♭VII♪"]
        assert heard(first) == ["G4", "A4", "B4", "C5", "D5", "E5", "G♭5", "G5", "⏸ 休符", "B♭4", "F5"]   # ♭ one spelling a pitch, in a sharp key too
        keys("1", "3", "9")
        assert chips(first)[-3:] == ["I♪", "III♪", "II₅♪"] and heard(first)[-3:] == ["G4", "B4", "A5"]
        expect(status).to_have_text("🎵 9 → II 5（A5）")
        first.locator("[data-note-index]").nth(1).click()                          # a chip tapped is chosen: ⌫ takes that one
        expect(first.locator("[data-note-index]").nth(1)).to_have_attribute("aria-pressed", "true")
        editor.locator("h2").first.click()
        keys("Backspace")
        assert chips(first)[:3] == ["I♪", "III♪", "IV♪"] and len(chips(first)) == 13
        keys("Backspace")                                                          # none chosen: the last one
        assert chips(first)[-2:] == ["I♪", "III♪"]
        keys("Shift+ArrowLeft", "Shift+ArrowLeft", "Shift+ArrowUp")                # ⭕ G → C → F, 🎚 4 → 5
        expect(editor.locator("#song-key")).to_have_value("F")
        expect(editor.locator("#song-octave")).to_have_value("5")
        expect(status).to_have_text("🎚 オクターブ 5")
        open_song(page, ("", "", "", ""))
        first.locator("[data-track-name]").click()
        editor.locator("h2").first.click()
        keys("1", "4")
        assert (chips(first), heard(first)) == (["I₅♪", "IV₅♪"], ["F5", "B♭5"])   # 🎚 octave 5: one above where a degree sits
        editor.locator("#song-key").select_option("Am")                            # a minor key: its natural minor scale
        editor.locator("#song-octave").select_option("4")
        editor.locator("h2").first.click()
        keys("1", "3", "Numpad5")
        assert (chips(first), heard(first)) == (["I₅♪", "IV₅♪", "I♪", "III♪", "V♪"], ["A5", "D6", "A4", "C5", "E5"])
        keys("Shift+ArrowRight", "Shift+ArrowLeft")                                # ⭕ minors go round their own group
        expect(editor.locator("#song-key")).to_have_value("Am")
        editor.locator("#song-key-up").click()                                     # 🎚 a semitone up is the key's neighbour of its kind: Am → B♭m
        expect(editor.locator("#song-key")).to_have_value("B♭m")
        expect(status).to_have_text("⭕ キー B♭m")
        assert (chips(first)[-3:], heard(first)[-3:]) == (["I♪", "III♪", "V♪"], ["B♭4", "D♭5", "F5"])   # the rows stay, the sound follows
        editor.locator("#song-key-down").click()
        expect(editor.locator("#song-key")).to_have_value("Am")
        for chord in ("Control+1", "Alt+2"):                                       # 🚫 the browser's: tabs and the like
            page.keyboard.press(chord)
        assert len(chips(first)) == 5
        name = tracks.nth(1).locator("[data-part-name]")                           # typing in a field stays typing
        name.focus()
        page.keyboard.type("12")
        expect(name).to_have_value("12")
        assert len(chips(first)) == 5
        name.fill("")
        editor.locator("#song-pc-keys").uncheck()                                  # ⌨️ off: the number row is the page's again
        first.locator("[data-track-name]").click()
        editor.locator("h2").first.click()
        keys("1")
        assert len(chips(first)) == 5
        editor.locator("#song-pc-keys").check()
        cam.hold(600)
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/music-studio")
        target = gif_recorder.gif_targets(folder, ["music-number-keys"], run_details=["timestamp"])
        target["music-number-keys"].write_bytes(gif_recorder.encode_gif(cam.shots, width=600))
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with PySaiyanWeBoo's sfx.js")
def test_tone_composer_sound_effects_play_edit_and_export_wav(staged_chromium):
    """💥 The manuscript's ``sfx`` cards (PySaiyanWeBoo's sfx.js) in the composer: nothing sounds before ▶, whose press starts the
    audio; ■ releases it and ▶ starts again; 💾 renders the card's edited values offline into a 16-bit stereo PCM WAV, read back
    with SSIS (a sine edited to 500 Hz is 500 Hz). Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/music-studio) as
    music-sfx-<UTC>.gif."""
    import pysaiyanweboo as ui

    spec = importlib.util.spec_from_file_location("portfolio_sfx_ssis", Path(__file__).resolve().parents[1] / "vendor/ssislib/signal.py")
    ssis = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ssis)
    music = importlib.util.spec_from_file_location("portfolio_sfx_music", Path(__file__).resolve().parents[1] / "scripts/publish_composition.py")
    declared = importlib.util.module_from_spec(music)
    music.loader.exec_module(declared)
    origin = os.environ.get("STUDIO_ORIGIN")
    assert not staged_chromium.contexts, "previous test retained a context"
    with staged_chromium.new_context(viewport={"width": 1200, "height": 800}, accept_downloads=True) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#listen-compose")
        editor = page.locator("#listen-compose [data-music-editor]")
        expect(editor.locator("#song-play")).to_be_enabled()
        panel = editor.locator("[data-sfx-panel]")
        expect(panel.locator("[data-sfx-effect]")).to_have_count(len(declared.SFX))
        expect(panel.locator("[data-sfx-status]").first).to_have_text("")              # 🔇 nothing before a press
        panel.locator("> summary").click()
        blip = panel.locator("#song-sfx-blip")
        play, stop, status = blip.locator("[data-sfx-play]"), blip.locator("[data-sfx-stop]"), blip.locator("[data-sfx-status]")
        blip.evaluate("el => el.scrollIntoView({block: 'center'})")
        cam = gif_recorder.GifCamera(page)
        cam.hold(300)
        for _ in range(3):                                                         # ▶ the press starts the context
            play.click()
            cam.hold(200)
            if status.text_content() == "running":
                break
        expect(status).to_have_text("running")
        stop.click()
        expect(status).to_have_text("stopped")                                     # ■ released
        play.click()
        expect(status).not_to_have_text("stopped")                                 # ▶ again, a new context
        blip.locator('[name="type"]').select_option("sine")                        # 🎛 the values 💾 renders
        for name, value in (("f", "500"), ("dur", "0.5"), ("wet", "0"), ("vol", "0.3")):
            blip.locator(f'[name="{name}"]').fill(value)
        cam.hold(300)
        with page.expect_download() as info:
            blip.locator("[data-sfx-wav]").click()
        download = info.value
        assert download.suggested_filename == "blip.wav"
        expect(status).to_have_text("💾 blip.wav")
        cam.hold(400)
        wav = ssis.read_wav(download.path())
        assert (wav["rate"], wav["sampwidth"], wav["channels"]) == (44100, 2, 2)
        assert len(wav["samples"][0]) == 3 * 44100                                 # the sound and its tail
        head = [channel[:16384] for channel in wav["samples"]]
        assert ssis.peak_amplitude(head) > 0.05
        assert abs(ssis.dominant_frequency(head, rate=44100) - 500) < 10
        stop.click()
        expect(status).to_have_text("stopped")
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/music-studio")
        target = gif_recorder.gif_targets(folder, ["music-sfx"], run_details=["timestamp"])
        target["music-sfx"].write_bytes(gif_recorder.encode_gif(cam.shots, width=600))
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [320, 1280])
def test_model_studio_edits_and_round_trips_a_mesh(molecule_chromium, width):
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 800}, accept_downloads=True) as context:
        page = context.new_page()
        errors, modules = [], []
        # Other tools on this page may preload Pyodide. Block it to prove JSON works without it.
        runtime_pattern = "**/pyodide*"
        page.route(runtime_pattern, lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: modules.append(request.url) if request.url.endswith("/vendor/plotly.js") else None)
        # 📜 what the editor asks of the screen's one TOON room (the header's own "probe" starts nothing)
        page.add_init_script("""window.toonAsks = [];
            document.addEventListener("ui-toon", event => { if (event.detail.op !== "probe") toonAsks.push(event.detail.op); });""")
        toon_asks = lambda: page.evaluate("toonAsks")
        page.goto(f"{origin}/tools/#home")
        page.wait_for_function("uiViews.current === 'home'")
        assert not modules
        page.evaluate("location.hash='model-studio'")
        status, source = page.locator("#model-status"), page.locator("#model-source")
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        assert len(modules) == 1
        assert page.locator("#model-view").evaluate("el => el.data[0].type") == "mesh3d"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        sample = json.loads(source.input_value())
        picker = page.locator("#model-case")
        expect(picker).to_have_value("json")
        # The two haircut examples reuse the actual library editor and Plotly
        # without starting the Python room, at both established viewport widths.
        specimens = []
        for case in ("hair-original", "hair-cut"):
            choose_library(page, "model-case", case)
            expect(status).to_have_text("✅ 描画しました。")
            expect(picker).to_have_value(case)
            expect(page.locator("#model-format")).to_have_text("JSON")
            data = json.loads(source.input_value())
            assert page.locator("#model-view").evaluate(
                "el => Object.fromEntries(['type','x','y','z','i','j','k'].map(k => [k, el.data[0][k]]))") == data
            assert len(data["x"]) == 178 and len(data["i"]) == 256
            specimens.append(data)
        assert max(specimens[1]["z"]) == 1.1 < max(specimens[0]["z"])
        assert all(specimens[0][key] == specimens[1][key] for key in "ijk")
        assert not toon_asks() and len(modules) == 1
        choose_library(page, "model-case", "json")
        expect(status).to_have_text("✅ 描画しました。")
        expect(picker).to_have_value("json")
        assert json.loads(source.input_value()) == sample
        mesh = {**sample, "z": [0, 0, 0, 0, 2.5]}
        source.fill(json.dumps(mesh))
        expect(picker).to_have_value("")  # a dirty mesh is no longer the selected example
        # The same real Plotly node and mesh editor are retained in all complete designs.
        root = page.locator('[data-ui-design-scope="model-studio"]')
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        choose_design = settings.locator('[data-chrome-choice="model-design"]')
        workspace = root.locator('[data-model-workspace]')
        expect(root).to_have_attribute("data-ui-design", "standard")
        expect(root.locator("#model-design-choice")).to_be_hidden()
        source_card = workspace.locator('[data-ui-design-region="source"]')
        original_border = source_card.evaluate("el=>getComputedStyle(el).borderTopWidth")
        page.evaluate("""() => { const view=document.querySelector('#model-view');
          window.modelBeforeDesign={view,source:document.querySelector('#model-source'),canvas:view.querySelector('canvas'),
            data:view.data}; }""")
        for theme in ("github-like", "modern"):
            if not settings.evaluate("el=>el.open"):
                settings.locator("> summary").click()
            settings.locator("[data-ui-theme-switch]").select_option(theme)
            for design, order, label, gap in (
                ("editing", ["preview","source"], "プレビュー更新", "24px"),
                ("inspection", ["preview","source"], "プレビュー更新", "16px"),
                ("standard", ["preview","source"], "▶️ プレビュー更新", "16px"),
            ):
                choose_design.select_option(design)
                expect(root).to_have_attribute("data-ui-design", design)
                expect(root.locator("#model-design-choice")).to_have_value(design)
                expect(root.locator("#model-apply")).to_have_text(label)
                expect(root.locator("#model-apply")).to_have_attribute("aria-label", "▶️ プレビュー更新")
                assert workspace.locator(":scope > [data-ui-design-region]").evaluate_all("es=>es.map(e=>e.dataset.uiDesignRegion)") == order
                assert workspace.evaluate("el=>getComputedStyle(el).gap") == gap
                if width == 1280 and design == "editing":
                    boxes = [pane.bounding_box() for pane in workspace.locator(":scope > [data-ui-design-region]").all()]
                    assert boxes[1]["width"] > boxes[0]["width"] * 1.4
                if design == "inspection":
                    boxes = [pane.bounding_box() for pane in workspace.locator(":scope > [data-ui-design-region]").all()]
                    assert source_card.evaluate("el=>[getComputedStyle(el).borderTopWidth,getComputedStyle(el).paddingTop]") == ["1px", "12px"]
                    assert source_card.locator(".ui-studio-row").evaluate("el=>getComputedStyle(el).borderTopWidth") == "1px"
                    expect(root.locator("#model-apply")).to_be_visible()
                    assert root.locator("#model-apply").bounding_box()["height"] >= 44
                    if width == 1280:
                        assert boxes[0]["width"] > boxes[1]["width"] * 1.4
                        assert abs(boxes[0]["y"]-boxes[1]["y"]) < 2
                    else:
                        assert boxes[1]["y"] >= boxes[0]["y"] + boxes[0]["height"] - 1
                else:
                    assert source_card.evaluate("el=>getComputedStyle(el).borderTopWidth") == original_border
                assert page.evaluate("""() => {const old=window.modelBeforeDesign, view=document.querySelector('#model-view');
                    return old.view===view && old.source===document.querySelector('#model-source')
                        && old.canvas===view.querySelector('canvas') && old.data===view.data;}""")
                expect(source).to_have_value(json.dumps(mesh))
                assert page.locator("#model-view").evaluate("el => el.data[0].z") == sample["z"]
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        if settings.evaluate("el=>el.open"):
            settings.locator("> summary").click()
        source.focus()
        source.press("Tab")
        page.evaluate("window.modelDesignTab=document.activeElement")
        source.focus()
        source.press("End")
        before = source.input_value()
        page.keyboard.insert_text(" ")
        expect(source).to_have_value(before + " ")
        selection = source.evaluate("""el=>{ el.setSelectionRange(1,3);window.modelBlur=0;
          el.addEventListener('blur',()=>window.modelBlur++);return [el.selectionStart,el.selectionEnd]; }""")
        # Change the provider's native preference without moving focus away from this editor.
        for design in ("editing","inspection","standard"):
            root.locator("#model-design-choice").evaluate("(el,v)=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}))}", design)
            expect(root).to_have_attribute("data-ui-design", design)
            assert source.evaluate("el=>[el.selectionStart,el.selectionEnd]") == selection
            assert source.evaluate("el=>document.activeElement===el && window.modelBlur===0")
        source.press("Control+z")
        expect(source).to_have_value(before)
        root.locator("#model-design-choice").evaluate("el=>{el.value='editing';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        expect(root).to_have_attribute("data-ui-design", "editing")
        source.press("Tab")
        assert page.evaluate("document.activeElement===window.modelDesignTab")
        source.focus()
        root.locator("#model-design-choice").evaluate("el=>{el.value='inspection';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        expect(root).to_have_attribute("data-ui-design", "inspection")
        source.press("Tab")
        assert page.evaluate("document.activeElement===window.modelDesignTab")
        # Keep the original editing-design JSON save check as well.
        root.locator("#model-design-choice").evaluate("el=>{el.value='editing';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        page.once("dialog", lambda dialog: dialog.dismiss())
        choose_library(page, "model-case", "json")
        expect(source).to_have_value(json.dumps(mesh))
        expect(picker).to_have_value("")
        page.once("dialog", lambda dialog: dialog.accept())
        choose_library(page, "model-case", "json")
        expect(status).to_have_text("✅ 描画しました。")
        assert json.loads(source.input_value()) == sample
        expect(picker).to_have_value("json")
        source.fill(json.dumps(mesh))
        page.locator("#model-apply").click()
        expect(status).to_have_text("✅ 描画しました。")
        assert page.locator("#model-view").evaluate("el => el.data[0].z") == mesh["z"]
        save = page.locator('#tools-chrome [data-menu="save"]')
        save.locator("> summary").click()
        with page.expect_download() as download:   # 💾 without the Python room the mesh is still kept, as JSON
            save.locator('[data-chrome-io-row]').get_by_role("button", name="💾 メッシュ TOON").click()
        assert download.value.suggested_filename == "mesh3d.json"
        assert json.loads(Path(download.value.path()).read_bytes()) == mesh
        # The unchanged native JSON save ran under the alternate design; now return to standard.
        root.locator("#model-design-choice").evaluate("el=>{el.value='standard';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        expect(root).to_have_attribute("data-ui-design", "standard")
        for bad in ({**mesh, "i": [99] * len(mesh["i"])}, {**mesh, "x": [1]}, {**mesh, "k": mesh["i"]}):
            source.fill(json.dumps(bad))
            page.locator("#model-apply").click()
            expect(status).to_contain_text("面の番号に誤りがあります")
            expect(page.locator("#model-save")).to_be_hidden()
        # Use the observation-card design for native JSON import and the following real TOON round trip.
        root.locator("#model-design-choice").evaluate("el=>{el.value='inspection';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        expect(root).to_have_attribute("data-ui-design", "inspection")
        page.locator("#model-file").set_input_files(files=[{"name": "mesh.json", "mimeType": "application/json",
                                                            "buffer": json.dumps(mesh).encode()}])
        expect(status).to_have_text("✅ 描画しました。")
        assert json.loads(source.input_value()) == mesh
        expect(picker).to_have_value("")
        page.once("dialog", lambda dialog: dialog.accept())
        choose_library(page, "model-case", "json")
        expect(status).to_have_text("✅ 描画しました。")
        assert json.loads(source.input_value()) == sample
        page.unroute(runtime_pattern)
        page.evaluate("toonAsks.length = 0")
        toon = "\n".join(f"{key}[{len(value)}]: " + ",".join(map(str, value))
                         if isinstance(value, list) else f"{key}: {value}"
                         for key, value in mesh.items())
        source.fill(toon)
        page.locator("#model-apply").click()
        expect(status).to_have_text("✅ 描画しました。", timeout=60000)
        expect(page.locator("#model-format")).to_have_text("TOON")
        expect(page.locator('label[for="model-source"] > #model-format')).to_have_count(1)   # 🏷 #810: the format sits by the box it names
        assert toon_asks() == ["parse"]
        assert page.locator("#model-view").evaluate(
            "el => Object.fromEntries(['type','x','y','z','i','j','k'].map(k => [k, el.data[0][k]]))") == mesh
        save.locator("> summary").click()
        with page.expect_download() as download:   # 📜 a TOON original, written by Ironmate's dump_toon in the same room
            save.locator('[data-chrome-io-row]').get_by_role("button", name="💾 メッシュ TOON").click()
        assert download.value.suggested_filename == "mesh3d.toon"
        from scripts.cli_support import toon as structure
        assert structure.parse_toon(Path(download.value.path()).read_bytes()) == mesh
        assert toon_asks() == ["parse", "dump"]
        for bad, message in (("type: mesh3d\nx[3]: 0,1", "面の番号に誤りがあります"),
                             ("type: mesh3d\n" + " " * (256 * 1024), "256 KiB")):
            source.fill(bad)
            page.locator("#model-apply").click()
            expect(status).to_contain_text(message)
            expect(page.locator("#model-save")).to_be_hidden()
        page.locator("#model-file").set_input_files(files=[{"name": "mesh.toon", "mimeType": "text/plain",
                                                            "buffer": toon.encode()}])
        expect(status).to_have_text("✅ 描画しました。")
        assert source.input_value() == toon
        page.locator("#model-inspect").click()
        metrics = page.locator("#model-metrics")
        expect(metrics).to_be_visible(timeout=60000)
        expect(status).to_have_text("✅ 実寸と造形適性を確認しました。")
        expect(metrics).to_contain_text("2 × 2 × 2.5 mm")
        expect(metrics).to_contain_text("可")
        if not save.evaluate("el => el.open"):
            save.locator("> summary").click()
        with page.expect_download() as download:
            save.locator('[data-chrome-io-row]').get_by_role("button", name="💾 GLB (AR用)").click()
        assert download.value.suggested_filename == "mesh3d.glb"
        assert Path(download.value.path()).read_bytes().startswith(b"glTF")
        if not save.evaluate("el => el.open"):
            save.locator("> summary").click()
        with page.expect_download() as download:
            save.locator('[data-chrome-io-row]').get_by_role("button", name="💾 STL (3Dプリント用)").click()
        assert download.value.suggested_filename == "mesh3d.stl"
        assert len(Path(download.value.path()).read_bytes()) == 84 + 50 * len(mesh["i"])
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert len(modules) == 1 and not errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [320, 1280])
def test_model_studio_spatial_workspace_drag_stow_recall_and_rotary_dial(molecule_chromium, width):
    """Spatial workspace: drag keeps local shape intact, stow preserves object, '戻ってきて' restores it, rotary dial commits on stopper release."""
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 848}, accept_downloads=True) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        status = page.locator("#model-status")
        source = page.locator("#model-source")
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        original_source = source.input_value()

        # Drag object on the SVG floor pad and confirm local shape is untouched.
        stage = page.locator("#model-stage")
        stage.scroll_into_view_if_needed()
        stage_box = stage.bounding_box()
        assert stage_box and stage_box["width"] >= 200
        cx, cy = stage_box["x"] + stage_box["width"] / 2, stage_box["y"] + stage_box["height"] / 2
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(cx + stage_box["width"] * 0.15, cy - stage_box["height"] * 0.1, steps=6)
        page.wait_for_function(f"() => ({WAS_JS})(document.querySelector('#model-view')).length === 1")   # 👻 and the 3D view follows the pad
        expect(stage.locator(".ui-model-was")).to_have_count(1)
        page.mouse.up()
        expect(status).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
        expect(stage.locator(".ui-model-was")).to_have_count(0)
        page.wait_for_function(f"() => ({WAS_JS})(document.querySelector('#model-view')).length === 0")
        assert source.input_value() == original_source
        moved_pose = page.locator("#model-pose-summary").inner_text()
        assert "(0, 0, 0)" not in moved_pose

        # Drag beyond the floor border into the stow rim (preserves object & pre-drag pose).
        stage.scroll_into_view_if_needed()
        stage_box = stage.bounding_box()
        cx, cy = stage_box["x"] + stage_box["width"] / 2, stage_box["y"] + stage_box["height"] / 2
        page.mouse.move(cx + stage_box["width"] * 0.15, cy - stage_box["height"] * 0.1)
        page.mouse.down()
        page.mouse.move(stage_box["x"] + stage_box["width"] * 0.94, cy, steps=8)
        page.mouse.up()
        expect(status).to_contain_text("退避しました")
        expect(page.locator("#model-stowed")).to_be_visible()
        expect(page.locator("#model-view")).to_have_attribute("data-state", "stowed")

        # Voice-precursor text command recalls the preserved object back onto the floor.
        page.locator("#model-cmd").fill("戻ってきて")
        page.locator("#model-cmd-run").click()
        expect(status).to_have_text("✅ 退避した物体をすべて呼び戻しました。")
        expect(page.locator("#model-stowed")).to_be_hidden()
        assert page.locator("#model-pose-summary").inner_text() == moved_pose

        # Duplicate and align evenly via command, then undo.
        page.locator("#model-add-obj").click()
        expect(page.locator("[data-model-obj]")).to_have_count(2)
        page.locator("#model-cmd").fill("並べて 4")
        page.locator("#model-cmd-run").click()
        expect(status).to_have_text("✅ 有効な物体を等間隔に並べました。")
        _model_history(page, "undo")
        expect(status).to_have_text("↩️ 1つ前の操作に戻しました。")

        # ☎️ With a plain solid selected the shared dial's digits are its angle.
        page.locator("#model-rotary-panel > summary").click()
        dial = page.locator('#model-rotary-panel [data-dial="1234567890"]')
        turn_dial(page, dial, "4")
        expect(dial.locator("[data-rotary-value]")).to_have_value("4")
        page.locator("#model-rotary-apply").click()
        expect(page.locator("#model-yaw-out")).to_have_text("4°")
        # Reload preserves the plain-solid rotary dial value alongside the workspace.
        page.reload()
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        page.locator("#model-rotary-panel > summary").click()
        expect(page.locator('#model-rotary-panel [data-dial="1234567890"] [data-rotary-value]')).to_have_value("4")

        # Save workspace as TOON (or JSON fallback) and confirm zero overflow / errors.
        save = page.locator('#tools-chrome [data-menu="save"]')
        save_summary = save.locator("> summary")
        save_summary.scroll_into_view_if_needed()
        save_summary.click()
        with page.expect_download() as download:
            save.locator('[data-chrome-io-row]').get_by_role("button", name="💾 作業空間 TOON").click()
        assert download.value.suggested_filename in ("model-workspace.toon", "model-workspace.json")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert not errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with exact QR module and Plotly")
@pytest.mark.parametrize("width", [320, 1280])
def test_model_studio_paired_marker_live_recognition_and_privacy(molecule_chromium, width):
    """Actual paired QR decoder and camera session: observe live recognition, then stop, wrong token, route departure and denial."""
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 848}, accept_downloads=True) as context:
        page = context.new_page()
        errors, requested = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script(r"""(() => {
          const fixture = window.markerFixture = {asks:0, stopped:0, deny:false, rows:null, x:.5, y:.5};
          let canvas, ctx;
          fixture.events=[];fixture.liveHistory=[];fixture.generation=0;
          function paint(){
            if(!ctx)return;
            ctx.fillStyle="#fff";ctx.fillRect(0,0,640,480);
            if (!fixture.rows) return;
            const rows=fixture.rows, scale=4;
            const left=Math.round(fixture.x*640-rows.length*scale/2),top=Math.round(fixture.y*480-rows.length*scale/2);
            ctx.fillStyle="#000";
            rows.forEach((row,y)=>[...row].forEach((on,x)=>{if(on==="1")ctx.fillRect(left+x*scale,top+y*scale,scale,scale);}));
          }
          fixture.paint=paint;
          const native=crypto.getRandomValues.bind(crypto);
          crypto.getRandomValues=function(bytes){
            if(fixture.nextToken && bytes instanceof Uint8Array && bytes.length===16) {
              fixture.nextToken=false;
              const tokenByte=17+fixture.generation++;
              bytes.fill(tokenByte);fixture.pairedHex=tokenByte.toString(16).padStart(2,"0").repeat(16);
              return bytes;
            }
            return native(bytes);
          };
          Object.defineProperty(navigator.mediaDevices,"getUserMedia",{configurable:true,value:async options=>{
            fixture.asks++;fixture.options=options;
            if(fixture.deny)throw new DOMException("synthetic denial","NotAllowedError");
            const mine=document.createElement("canvas");mine.width=640;mine.height=480;
            canvas=mine;ctx=mine.getContext("2d");paint();
            const stream=mine.captureStream(30),timer=setInterval(()=>{if(canvas===mine)paint();},30);
            fixture.events.push({session:fixture.asks,state:"capture",t:performance.now()});
            for(const track of stream.getTracks()){
              const session=fixture.asks,stop=track.stop.bind(track);
              track.stop=()=>{
                fixture.stopped++;fixture.events.push({session,state:"stop",t:performance.now()});
                clearInterval(timer);if(canvas===mine){canvas=null;ctx=null;}stop();
              };
            }
            return stream;
          }});
        })()""")
        page.goto(f"{origin}/tools/#model-studio")
        status = page.locator("#model-status")
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        source, pose = page.locator("#model-source"), page.locator("#model-pose-summary")
        original, initial_pose = source.input_value(), pose.inner_text()
        marker = page.locator("#model-marker")
        result = page.locator("#model-marker-status")
        expect(marker).not_to_have_attribute("open", "")
        assert page.evaluate("markerFixture.asks") == 0
        marker.locator("summary").click()
        page.on("request", lambda request: requested.append(request.url))

        def generate():
            page.evaluate("markerFixture.nextToken=true")
            with page.expect_download() as download:
                page.locator("#model-marker-make").click()
            assert download.value.suggested_filename == "local-marker.svg"
            content = Path(download.value.path()).read_text(encoding="utf-8")
            assert "<svg" in content
            expect(result).to_contain_text("まだカメラは起動していません")
            assert page.evaluate("!JSON.stringify(localStorage).includes('local-marker:')")
            page.evaluate(r"""async () => {
              const {qrMatrix}=await import("/tools/vendor/qr.mjs");
              markerFixture.rows=qrMatrix([["local-marker:"+markerFixture.pairedHex,"Byte"]]);
              markerFixture.x=markerFixture.y=.5;markerFixture.paint();
            }""")

        def start(after_first=""):
            session=page.evaluate("markerFixture.asks + 1")
            page.evaluate(r"""mode => {
              const f=markerFixture,dot=document.querySelector('#model-marker-point');
              const observer=new MutationObserver(records=>{
                if(!records.some(r=>r.attributeName==='cx')||dot.getAttribute('visibility')!=='visible')return;
                const status=document.querySelector('#model-marker-status').textContent;
                f.liveHistory.push({session:f.asks,status,audio:f.options.audio,t:performance.now(),x:Number(dot.getAttribute('cx')),y:Number(dot.getAttribute('cy'))});
                observer.disconnect();
                if(mode==='wrong'){f.rows=f.wrongRows;f.paint();}
                else if(mode==='route')location.hash='#unit-studio';
                else if(mode==='stop')document.querySelector('#model-marker-stop').click();
              });
              observer.observe(dot,{attributes:true,attributeFilter:['cx']});
              f.stopLiveObservation=()=>observer.disconnect();
            }""",after_first)
            page.locator("#model-marker-start").click()
            try:
                page.wait_for_function("n=>markerFixture.liveHistory.some(row=>row.session===n)",arg=session,timeout=10000)
            except Exception:
                print("Actual camera lifecycle samples:",page.evaluate("({events:markerFixture.events,live:markerFixture.liveHistory})"))
                raise
            finally:
                page.evaluate("markerFixture.stopLiveObservation()")
            accepted=page.evaluate("n=>markerFixture.liveHistory.find(row=>row.session===n)",session)
            assert "留めてから払って" in accepted["status"] and accepted["audio"] is False
            assert abs(accepted["x"]) < .25 and abs(accepted["y"]) < .25

        generate()
        assert page.evaluate("markerFixture.asks") == 0
        start("stop")
        expect(result).to_contain_text("カメラとマーカーを停止しました")
        expect(page.locator("#model-stowed")).to_be_hidden()
        assert page.evaluate("markerFixture.stopped") == 1
        assert source.input_value()==original and pose.inner_text()==initial_pose

        # Wrong paired token cancels after a valid sample, never stows a second object.
        generate()
        page.evaluate(r"""async () => {
          const {qrMatrix}=await import("/tools/vendor/qr.mjs");
          markerFixture.wrongRows=qrMatrix([["local-marker:"+"22".repeat(16),"Byte"]]);
        }""")
        start("wrong")
        expect(result).to_contain_text("見失ったため停止",timeout=5000)
        expect(page.locator("#model-stowed")).to_be_hidden()
        assert page.evaluate("markerFixture.stopped") == 2
        generate()
        start("route")
        expect(page).to_have_url(re.compile(r"#unit-studio$"))
        page.wait_for_function("markerFixture.stopped===3")
        page.evaluate("location.hash='#model-studio'")
        expect(marker).to_be_visible()
        expect(page.locator("#model-stowed")).to_be_hidden()
        if not marker.evaluate("el=>el.open"):
            marker.locator("summary").click()
        generate()
        page.evaluate("markerFixture.deny=true")
        page.locator("#model-marker-start").click()
        expect(result).to_contain_text("利用できません",timeout=10000)
        expect(page.locator("#model-stowed")).to_be_hidden()
        assert page.evaluate("[markerFixture.asks,markerFixture.stopped]")==[4,3]
        assert page.evaluate("document.querySelectorAll('#model-marker video,#model-marker canvas').length")==0
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert page.evaluate("!JSON.stringify(localStorage).includes('local-marker:')")
        assert not [url for url in requested if urlsplit(url).scheme in ("http","https") and not url.startswith(origin+"/")]
        assert not errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with canonical tracker and model workspace")
@pytest.mark.parametrize("width", [320, 1280])
def test_model_studio_replays_recorded_marker_samples(molecule_chromium, width):
    """Replay a real accepted synthetic-camera point series, not a live camera or a real-time performance claim.

    The test replaces only the marker camera input adapter; the actual page's canonical trackedHand,
    selected-target hit/active predicates, completion callback, and workspace stow/recall remain in use.
    """
    origin = os.environ["STUDIO_ORIGIN"]
    # From a successful diagnostic run of the actual staged QR scanner (relative ms).
    recorded = [[0,.5,.5],[251.1,.5,.5],[350.1,.5,.5],[438.8,.6296875,.5],[524.2,.840625,.5]]
    adapter = """export function markerCamera({point,active,changed}) {
      let state="idle";
      return {get state(){return state}, async start(){
        state="live";changed(state);
        for(const [timestamp,x,y] of globalThis.markerReplay){
          if(state!=="live"||!active())break;
          point(timestamp,x===null?null:{x,y});
        }
        return state==="live";
      }, stop(){if(state!=="idle"){state="idle";changed(state)}},dispose(){this.stop()}};
    }
    export const handCamera = markerCamera;   // the page takes both; this one is never pressed here
    export async function localHandDetector() { throw Error("Recorded marker replay must not start hand detection"); }
    """
    with molecule_chromium.new_context(viewport={"width":width,"height":848},accept_downloads=True) as context:
        page=context.new_page()
        errors,requests=[],[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.on("request",lambda req:requests.append(req.url))
        page.add_init_script("""window.markerCameraRequests=0;Object.defineProperty(navigator.mediaDevices,'getUserMedia',{configurable:true,value:async()=>{markerCameraRequests++;throw Error('recorded replay does not use a camera')}})""")
        # Only this explicitly named recorded replay test supplies prerecorded positions.
        page.route("**/marker-camera.js",lambda route:route.fulfill(status=200,content_type="application/javascript",body=adapter))
        assert page.goto(f"{origin}/tools/#model-studio").ok
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。",timeout=30000)
        source,pose=page.locator("#model-source"),page.locator("#model-pose-summary")
        original,initial=source.input_value(),pose.inner_text()
        marker=page.locator("#model-marker");marker.locator("summary").click()
        result=page.locator("#model-marker-status")
        def run(samples,wanted):
            page.evaluate("samples=>{window.markerReplay=samples}",samples)
            with page.expect_download() as download:
                page.locator("#model-marker-make").click()
            assert download.value.suggested_filename=="local-marker.svg"
            page.locator("#model-marker-start").click()
            expect(result).to_contain_text(wanted)
        run(recorded,"払って退避しました")
        expect(page.locator("#model-stowed")).to_be_visible()
        page.locator("#model-recall").click()
        expect(page.locator("#model-stowed")).to_be_hidden()
        assert source.input_value()==original and pose.inner_text()==initial
        # Gap >300 ms, slow sweep >600 ms, and a lost sample all refuse the same operation.
        for samples in (
            [[0,.5,.5],[301,.5,.5],[410,.84,.5]],
            [[0,.5,.5],[100,.5,.5],[300,.55,.5],[500,.60,.5],[701,.65,.5]],
            [[0,.5,.5],[100,.5,.5],[180,None,None]],
        ):
            run(samples,"見失ったため停止")
            expect(page.locator("#model-stowed")).to_be_hidden()
            assert source.input_value()==original and pose.inner_text()==initial
        assert page.evaluate("markerCameraRequests")==0
        assert page.locator("#model-marker video,#model-marker canvas").count()==0
        assert not errors

@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_model_studio_common_domain_history_and_ram_hold(molecule_chromium, width, theme):
    """The top header controls the existing scene stack, not a second input history or a card/clock."""
    with molecule_chromium.new_context(viewport={"width": width, "height": 900}, has_touch=width <= 390,
                                      is_mobile=width <= 390, color_scheme=theme) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/pyodide*", lambda route: route.abort())
        page.goto(f"{os.environ['STUDIO_ORIGIN']}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        initial = workspace_record(page)
        drawer = page.locator('.ui-chrome [data-menu="more"]')
        def shut():
            if drawer.get_attribute("open") is not None:
                drawer.locator(":scope > summary").click()
        def add():
            shut()
            page.locator("#model-add-obj").click()
            return workspace_record(page)
        for key in ("undo", "undo-2", "redo", "redo-2", "restore"):
            expect(_history_action(page, key)).to_be_disabled()
        expect(_history_action(page, "hold")).to_be_enabled()
        expect(page.locator("#model-undo")).to_be_hidden()
        one = add()
        assert len(one["objects"]) == len(initial["objects"]) + 1
        expect(_history_action(page, "undo-2")).to_be_disabled()
        # Even direct dispatch on the disabled menu action cannot partly undo an operation.
        page.locator('[data-chrome-history-act="undo-2"]').dispatch_event("click")
        assert workspace_record(page) == one
        _history_action(page, "undo").click()
        assert workspace_record(page) == initial
        expect(_history_action(page, "redo-2")).to_be_disabled()
        _history_action(page, "redo").click()
        assert workspace_record(page) == one
        two = add()
        expect(_history_action(page, "undo-2")).to_be_enabled()
        saved_storage = page.evaluate("JSON.stringify({...localStorage})")
        _history_action(page, "hold").click()
        assert page.evaluate("JSON.stringify({...localStorage})") == saved_storage
        expect(_history_action(page, "restore")).to_be_enabled()
        three = add()
        _history_action(page, "undo-2").click()
        assert workspace_record(page) == one
        _history_action(page, "redo-2").click()
        assert workspace_record(page) == three
        _history_action(page, "restore").click()
        assert workspace_record(page) == two
        _history_action(page, "undo").click()
        assert workspace_record(page) == three
        _history_action(page, "redo").click()
        assert workspace_record(page) == two
        # Only the current workspace record persists; hold/stack must not gain a storage entry.
        assert set(page.evaluate("Object.keys(localStorage)")) == set(json.loads(saved_storage))
        shut()
        page.evaluate("location.hash = 'unit-studio'")
        expect(page.locator("#model-source")).to_be_hidden(timeout=10000)
        page.evaluate("location.hash = 'model-studio'")
        expect(page.locator("#model-stage")).to_be_visible(timeout=30000)
        expect(_history_action(page, "restore")).to_be_disabled()
        assert workspace_record(page) == two
        assert not errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_solids_are_held_thrown_called_back_and_kept(molecule_chromium, width):
    """✋ The same workspace under a finger (390, real touch events) and a mouse (1280): held, turned and resized in the 3D view, thrown away, called back
    with words, undone, reloaded and carried in a file, while the shape in the editor never changes. Empty space still turns the view.
    Where a solid is on the screen is worked out here from Plotly's camera, the other way round from the page's own ray.
    Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-hand-<width>-<UTC>.gif."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch, accept_downloads=True) as context:
        page = context.new_page()
        errors = []
        page.route("**/pyodide*", lambda route: route.abort())   # 🐍 nothing here needs Python: its file is JSON then
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        status, view, source, away = (page.locator("#model-" + name) for name in ("status", "view", "source", "stowed"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        shape = source.input_value()
        events = [dict(type="viewport", width=page.viewport_size["width"])]
        workspace_object(events, workspace_record(page)["objects"][0])
        cdp = context.new_cdp_session(page) if touch else None

        def solids():
            page.wait_for_timeout(120)   # the drawing follows the words by a moment
            return view.evaluate("el => el.data.filter(d => d.type === 'mesh3d').map(d => [Array.from(d.x), Array.from(d.y), Array.from(d.z)])")

        def middle(at):
            return [round(sum(axis) / len(axis), 3) for axis in solids()[at]]

        def seen(at=0):
            """The pixel where a solid's middle is drawn, from the matrices of the live WebGL scene."""
            view.scroll_into_view_if_needed()
            page.wait_for_timeout(150)
            camera = view.evaluate("""el => { const s = el._fullLayout.scene._scene, c = s.glplot.cameraParams, b = s.container.getBoundingClientRect();
                return {m: [c.model, c.view, c.projection].map(m => Array.from(m)), scale: Array.from(s.dataScale), box: [b.x, b.y, b.width, b.height]}; }""")
            point = [value * scale for value, scale in zip(middle(at), camera["scale"])] + [1]
            for matrix in camera["m"]:
                point = [sum(matrix[col * 4 + row] * point[col] for col in range(4)) for row in range(4)]
            x, y, w, h = camera["box"]
            return x + (point[0] / point[3] + 1) / 2 * w, y + (1 - point[1] / point[3]) / 2 * h

        def fingers(kind, *points):
            cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": n} for n, (x, y) in enumerate(points)]})

        def drag(start, by, still=True, look=None):
            """One press, eight steps and a release; ``still`` rests before letting go, so it is a placing and not a throw."""
            path = [(start[0] + by[0] * n / 8, start[1] + by[1] * n / 8) for n in range(9)]
            if touch:
                fingers("touchStart", path[0])
            else:
                page.mouse.move(*path[0])
                page.mouse.down()
            for point in path[1:]:
                fingers("touchMove", point) if touch else page.mouse.move(*point)
                cam.snap()
            if still:
                page.wait_for_timeout(200)
            held = look() if look else None
            fingers("touchEnd") if touch else page.mouse.up()
            return held

        def tell(text):
            page.locator("#model-cmd").fill(text)
            page.locator("#model-cmd-run").click()

        cam = gif_recorder.GifCamera(page)
        first, start = middle(0), seen()
        cam.snap()
        # ✋ carried: while it is held its middle stays by the finger, and only its place changes
        # Observe only the canonical history controls, not normal mesh repaint or menu DOM.
        page.evaluate("""() => {
          window.historyDisabledRecords=[];
          window.historyDisabledObserver=new MutationObserver(records=>historyDisabledRecords.push(...records.map(r=>[r.target.id,r.oldValue])));
          for(const button of document.querySelectorAll('#model-actions [data-chrome-history]'))historyDisabledObserver.observe(button,{attributes:true,attributeOldValue:true,attributeFilter:['disabled']});
        }""")
        def checked_hold():
            position, ghost = seen(), view.evaluate(WAS_JS)
            assert len(ghost) == 1  # the actual object, not merely a pinch marker, is held
            expect(page.locator("#model-hold")).to_be_disabled()
            expect(page.locator('[data-chrome-history-act="hold"]')).to_be_disabled()
            page.locator("#model-hold").dispatch_event("click")
            expect(page.locator("#model-restore")).to_be_disabled()
            records=page.evaluate("""() => {historyDisabledObserver.disconnect();return historyDisabledRecords;}""")
            assert ["model-hold", None] in records and all(old is None for _,old in records),records
            return position, ghost
        near, was = drag(start, (56, 32), look=checked_hold)
        assert len(was) == 1 and was[0] == pytest.approx(first, abs=.01) and view.evaluate(WAS_JS) == []   # 👻 where it was, for as long as it is held
        assert math.dist(near, (start[0] + 56, start[1] + 32)) < 24, (start, near)
        expect(page.locator("#model-view + #model-status")).to_have_text("✅ 移動しました（原形の座標はそのまま）。")   # said beside the solid
        placed = middle(0)
        assert placed != first and placed[2] == first[2] and source.input_value() == shape
        workspace_op(events, workspace_record(page)["objects"][0], "hand", "move")
        _model_history(page, "undo")
        expect(status).to_have_text("↩️ 1つ前の操作に戻しました。")
        assert middle(0) == first
        events.append(dict(type="undo", via="tap"))
        _model_history(page, "redo")
        expect(status).to_have_text("↪️ やり直しました。")
        assert middle(0) == placed
        events.append(dict(type="redo", via="tap"))
        # 👀 empty space is still the view's: the camera turns, the solid stays
        view.scroll_into_view_if_needed()   # the buttons just pressed stand well below it
        box = view.bounding_box()
        eye = "el => Object.values(el._fullLayout.scene._scene.getCamera().eye)"
        before = view.evaluate(eye)
        drag((box["x"] + 12, box["y"] + box["height"] - 12), (72, 0))
        assert math.dist(before, view.evaluate(eye)) > .05 and middle(0) == placed
        # 🔄 two fingers, or the wheel and the right button: size and direction
        def size():
            return max(solids()[0][2]) - min(solids()[0][2])
        tall, (x, y) = size(), seen()
        if touch:
            fingers("touchStart", (x - 20, y))
            fingers("touchStart", (x - 20, y), (x + 20, y))
            for n in range(1, 9):
                fingers("touchMove", (x - 20 - 2 * n, y), (x + 20 + 2 * n, y))
            page.wait_for_timeout(200)
            fingers("touchEnd")
        else:
            page.mouse.move(x, y)
            for _ in range(4):
                page.mouse.wheel(0, -100)
            page.wait_for_timeout(600)
        assert size() > tall * 1.3 and source.input_value() == shape
        scaled=workspace_record(page)["objects"][0]
        workspace_op(events, scaled, "hand", "scale")
        cam.hold(200)
        # Rotate directly without changing the local shape (two fingers / Shift-wheel).
        x, y = seen()
        if touch:
            fingers("touchStart", (x - 20, y))
            fingers("touchStart", (x - 20, y), (x + 20, y))
            for n in range(1, 9):
                angle = math.radians(40*n/8)
                dx, dy = 20*math.cos(angle), 20*math.sin(angle)
                fingers("touchMove", (x-dx, y-dy), (x+dx, y+dy))
            page.wait_for_timeout(200)
            fingers("touchEnd")
        else:
            page.mouse.move(x, y)
            page.keyboard.down("Shift")
            try:
                for _ in range(4):
                    page.mouse.wheel(0, -100)
                page.wait_for_timeout(600)
            finally:
                page.keyboard.up("Shift")
        turned=workspace_record(page)["objects"][0]
        assert turned["pose"]["rotation"] != scaled["pose"]["rotation"]
        assert source.input_value() == shape
        workspace_op(events, turned, "hand", "rotate")
        # 💬 words and hands move the one state
        tell("ｘ＝１ ｙ＝０")
        expect(status).to_contain_text("移動しました")
        absolute = middle(0)
        assert absolute[:2] == [1, 0]
        before_relative = workspace_record(page)["objects"][0]
        workspace_op(events, before_relative, "text", "move")
        tell("右に1")
        page.wait_for_timeout(200)
        after_relative = workspace_record(page)["objects"][0]
        assert after_relative["id"] == before_relative["id"]
        # Screen-right depends on the camera; one horizontal unit must move
        # both the persisted pose and the rendered solid from the last command.
        delta = tuple(b - a for a, b in zip(before_relative["pose"]["position"],
                                            after_relative["pose"]["position"], strict=True))
        assert delta in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))
        assert middle(0) == [round(v + d, 3) for v, d in zip(absolute, delta, strict=True)]
        workspace_op(events, after_relative, "text", "move")
        tell("回転 0 0 15")
        expect(status).to_have_text("✅ 回転しました（原形の座標はそのまま）。")
        rotated=workspace_record(page)["objects"][0]
        assert rotated["pose"]["rotation"] == [0, 0, 15]
        workspace_op(events, rotated, "text", "rotate")
        tell("ほげ")
        expect(status).to_contain_text("🤔")
        here = middle(0)
        # 📤 thrown over the edge it is kept, not deleted; 📣 the words bring back the same solid
        x, y = seen()
        drag((x, y), (box["x"] - 8 - x, 0), still=False)
        expect(status).to_contain_text("退避しました（削除せず保持）")
        expect(away.locator("button")).to_have_text(["🧲 物体 1"])
        expect(view).to_have_attribute("data-state", "stowed")
        workspace_op(events, workspace_record(page)["objects"][0], "hand", "stash")
        assert source.input_value() == shape
        cam.hold(300)
        tell("戻ってきて")
        expect(status).to_have_text("✅ 退避した物体をすべて呼び戻しました。")
        expect(away).to_be_hidden()
        view.locator("canvas").first.wait_for(state="attached")
        assert middle(0) == here
        workspace_op(events, workspace_record(page)["objects"][0], "text", "recall")
        cam.hold(300)
        # ♻️ a second one, put away; the page opened again has the same desk
        page.locator("#model-add-obj").click()
        page.wait_for_function("document.querySelector('#model-view').data.filter(d => d.type === 'mesh3d').length === 2")
        workspace_object(events, workspace_record(page)["objects"][1])
        tell("間隔3で並べて")
        expect(status).to_have_text("✅ 有効な物体を等間隔に並べました。")
        for row in workspace_record(page)["objects"]:
            workspace_op(events, row, "text", "align")
        cam.hold(300)
        tell("物体 2をしまって")
        expect(away.locator("button")).to_have_text(["🧲 物体 2"])
        page.wait_for_function("document.querySelector('#model-view').data.filter(d => d.type === 'mesh3d').length === 1")
        desk = solids()
        workspace_op(events, workspace_record(page)["objects"][1], "text", "stash")
        page.reload()
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        expect(away.locator("button")).to_have_text(["🧲 物体 2"])
        assert solids() == desk and source.input_value() == shape
        workspace_checkpoint(events, workspace_record(page), "reload")
        # 💾 the whole desk in one file, and back
        save = page.locator('#tools-chrome [data-menu="save"]')
        save.locator("> summary").click()
        with page.expect_download() as download:
            save.locator("[data-chrome-io-row]").get_by_role("button", name="💾 作業空間 TOON").click()
        kept = Path(download.value.path()).read_bytes()
        assert download.value.suggested_filename == "model-workspace.json" and [row["stowed"] for row in json.loads(kept)["objects"]] == [False, True]
        workspace_checkpoint(events, json.loads(kept), "save")
        if save.evaluate("el => el.open"):
            save.locator("> summary").click()
        tell("物体 1を元の形に戻して")
        expect(status).to_contain_text("原点・初期倍率")
        page.wait_for_timeout(200)
        assert solids() != desk
        reset=workspace_record(page)["objects"][0]
        assert reset["pose"] == {"position":[0,0,0],"rotation":[0,0,0],"scale":1}
        workspace_op(events, reset, "text", "reset")
        page.locator("#model-file").set_input_files(files=[{"name": "model-workspace.json", "mimeType": "application/json", "buffer": kept}])
        expect(status).to_have_text("✅ 作業空間を読み込みました。")
        assert solids() == desk
        reopened=workspace_record(page)
        assert reopened["objects"] == json.loads(kept)["objects"]
        workspace_checkpoint(events, reopened, "reload")
        # Both recall paths work on the exact saved/stowed object after reopening.
        tell("戻ってきて")
        expect(status).to_have_text("✅ 退避した物体をすべて呼び戻しました。")
        recalled=workspace_record(page)["objects"][1]
        assert recalled["pose"] == reopened["objects"][1]["pose"]
        workspace_op(events, recalled, "text", "recall")
        tell("物体 2をしまって")
        expect(away.locator("button")).to_have_text(["🧲 物体 2"])
        workspace_op(events, workspace_record(page)["objects"][1], "text", "stash")
        page.locator("#model-file").set_input_files(files=[{"name":"model-workspace.json","mimeType":"application/json","buffer":kept}])
        expect(status).to_have_text("✅ 作業空間を読み込みました。")
        workspace_checkpoint(events, workspace_record(page), "reload")
        away.locator("button").click()
        expect(status).to_have_text("✅ 退避した物体を元の位置・形状で呼び戻しました。")
        recalled=workspace_record(page)["objects"][1]
        assert recalled["pose"] == reopened["objects"][1]["pose"]
        workspace_op(events, recalled, "tap", "recall")
        assert not check_workspace_ops(events, require=("viewport", "object", "move", "rotate", "scale", "reset", "undo", "redo", "stash", "recall", "save", "reload")), events
        page.wait_for_function("document.querySelector('#model-view').data.filter(d => d.type === 'mesh3d').length === 2")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        cam.hold(300)
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-hand-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
        assert not errors, errors


# 📍 The pixel where a drawn solid stands: its middle, at a share of its height, through the live scene's own matrices. 💨 And one quick stroke over a surface.
SEEN_JS = """(el, [n, up]) => { const s = el._fullLayout.scene._scene, c = s.glplot.cameraParams, b = s.container.getBoundingClientRect(), d = el.data[n], mean = a => a.reduce((x, y) => x + y) / a.length;
    const [low, high] = [Math.min(...d.z), Math.max(...d.z)]; let p = [mean(d.x), mean(d.y), low + (high - low) * up].map((n, a) => n * s.dataScale[a]).concat(1);
    for (const m of [c.model, c.view, c.projection]) p = [0, 1, 2, 3].map(r => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r] * p[3]);
    return [b.x + (p[0] / p[3] + 1) / 2 * b.width, b.y + (1 - p[1] / p[3]) / 2 * b.height]; }"""
FLICK_JS = """(el, [x, y, dx, dy, ms, kind]) => { const at = n => ({bubbles: true, cancelable: true, pointerId: 7, pointerType: kind, isPrimary: true, button: 0, clientX: x + dx * n / 4, clientY: y + dy * n / 4});
    const wait = ms => { const end = performance.now() + ms; while (performance.now() < end); };
    el.dispatchEvent(new PointerEvent("pointerdown", at(0)));
    for (let n = 1; n <= 4; n++) { wait(ms); el.dispatchEvent(new PointerEvent("pointermove", at(n))); }
    wait(ms / 2); el.dispatchEvent(new PointerEvent("pointerup", at(4))); }"""


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("theme", ["github-like", "terminal"])
def test_model_studio_a_room_is_rearranged(molecule_chromium, width, theme):
    """🏠 The same desk with walls and furniture: a finger (390, real touches) or a mouse (1280, where motion is reduced) pushes a piece against a wall, flicks another across
    the floor, and without dragging two taps or the arrow keys place and exchange; squares are kept, ↩️ goes back, a reload and a file have the same room.
    Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-room-kit-<width>-<UTC>.gif."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width < 500
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch, reduced_motion="no-preference" if touch else "reduce") as context:
        page = context.new_page()
        errors = []
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        status, view, stage, pose = (page.locator("#model-" + name) for name in ("status", "view", "stage", "pose-summary"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        settings.locator("> summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator("> summary").click()
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        before = workspace_record(page)
        cam, cdp = gif_recorder.GifCamera(page), context.new_cdp_session(page) if touch else None

        def pieces():
            return {row["label"].split(" ", 1)[1]: row for row in workspace_record(page)["objects"]}

        def place(name):
            return pieces()[name]["pose"]["position"]

        def boxes():
            """What is drawn, as boxes of the floor, from the 3D view's own data."""
            page.wait_for_timeout(200)
            return view.evaluate("""el => el.data.filter(d => d.type === "mesh3d").map(d => [d.x, d.y, d.z].map(a => [a.reduce((x, y) => Math.min(x, y)), a.reduce((x, y) => Math.max(x, y))]))""")

        def tidy():
            drawn, half = boxes(), 2.8
            assert all(-half - .002 <= low and high <= half + .002 for box in drawn for low, high in box[:2])
            return [(a, b) for n, a in enumerate(drawn) for b in drawn[n + 1:] if all(p[0] < q[1] - .002 and q[0] < p[1] - .002 for p, q in zip(a, b))]

        def on_pad(x, y):
            stage.scroll_into_view_if_needed()
            box = stage.bounding_box()
            return box["x"] + (x * 2.5 + 10) / 20 * box["width"], box["y"] + (10 - y * 2.5) / 20 * box["height"]

        def press(path):
            kinds = ["touchStart", *["touchMove"] * (len(path) - 1)]
            for kind, (x, y) in zip(kinds, path):
                if touch:
                    cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": 0}]})
                else:
                    page.mouse.move(x, y)
                    if kind == "touchStart":
                        page.mouse.down()
                cam.snap()
            page.wait_for_timeout(200)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}) if touch else page.mouse.up()

        def line(start, end, steps=8):
            return [tuple(a + (b - a) * n / steps for a, b in zip(start, end)) for n in range(steps + 1)]

        def tap(at):
            page.touchscreen.tap(*at) if touch else page.mouse.click(*at)

        page.locator("#model-furnish").click()
        expect(status).to_contain_text("家具を並べました")
        assert len(pieces()) == 8 and workspace_record(page)["room"] == {"half": 2.8, "unit": "m"} and page.locator("#model-unit").input_value() == "m"
        expect(stage.locator("[data-model-obj]")).to_have_count(8)
        page.wait_for_function("document.querySelector('#model-view').data.filter(d => d.type === 'mesh3d').length === 8")
        assert tidy() == [] and len(set(view.evaluate("el => el.data.filter(d => d.type === 'mesh3d').map(d => d.color)"))) == 8
        cam.hold(300)
        # 🧱 pushed at the wall on the pad: it stands against it and is not put away
        press(line(on_pad(*place("座卓")[:2]), on_pad(2.7, -1.6)))
        expect(status).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
        x, y, z = place("座卓")
        assert (x, z) == (pytest.approx(2.8 - .45, abs=.002), 0) and y == pytest.approx(-1.6, abs=.05)
        tidy()
        _model_history(page, "undo")
        assert place("座卓") == [-.2, -1.2, 0]
        def flick_table():
            # 💨 flicked away from the viewer in the 3D view
            view.scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            x, y = view.evaluate(SEEN_JS, [5, 1])
            # A flick lasts less than one drawing of this software-rendered view, so it is made in one go; its speed comes from the events' own times.
            view.evaluate(FLICK_JS, [x, y, 0, -40, 8, "touch" if touch else "mouse"])
        flick_table()
        expect(status).to_have_text("💨 滑って止まりました。")
        cam.hold(600)
        page.wait_for_timeout(1200)   # it has come to rest
        assert place("座卓")[1] > -.6 and tidy() == []
        _model_history(page, "undo")
        assert place("座卓") == [-.2, -1.2, 0]   # one flick, one step back
        # Grid fit only at rest; toggling it must keep every room shape ID and transform unchanged.
        before_grid = workspace_record(page)
        page.locator("#model-grid").click()
        expect(page.locator("#model-grid")).to_have_attribute("aria-pressed", "true")
        assert workspace_record(page) == {**before_grid, "grid": True}
        flick_table()
        expect(status).to_have_text("💨 滑って止まりました。")
        page.wait_for_timeout(1200)
        assert place("座卓")[1] > -.6 and tidy() == []
        _model_history(page, "undo")
        assert place("座卓") == [-.2, -1.2, 0]
        expect(page.locator("#model-grid")).to_have_attribute("aria-pressed", "true")
        page.locator("#model-grid").click()
        assert workspace_record(page) == before_grid
        # 👆 two taps and no dragging: another object changes places, an empty spot takes it
        tap(on_pad(*place("ベッド")[:2]))
        expect(pose).to_contain_text("ベッド")
        here, bed, sofa = page.locator("#model-here"), place("ベッド"), place("ソファ")
        before_swap = workspace_record(page)
        here.click()
        expect(here).to_have_attribute("aria-pressed", "true")
        tap(on_pad(sofa[0], sofa[1]))  # the bed cannot fit at the sofa's exact location
        expect(status).to_contain_text("壁やほかの家具と重なるため置けません")
        expect(here).to_have_attribute("aria-pressed", "false")
        assert workspace_record(page) == before_swap and place("ベッド") == bed and place("ソファ") == sofa
        tap(on_pad(*place("机")[:2]))
        desk, chair_place = place("机"), place("椅子")
        here.click()
        tap(on_pad(*chair_place[:2]))
        expect(status).to_have_text("🔀 2つの場所を入れ替えました。")
        assert place("机") == chair_place and place("椅子") == desk and tidy() == []
        cam.hold(300)
        _model_history(page, "undo")
        assert place("机") == desk and place("椅子") == chair_place
        tap(on_pad(*place("椅子")[:2]))
        here.click()
        tap(on_pad(.4, .3))
        expect(status).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
        assert place("椅子")[:2] == [pytest.approx(.4, abs=.05), pytest.approx(.3, abs=.05)]
        # 🧩 squares, and ⌨️ one square at a time with the piece still in focus
        free_record = workspace_record(page)
        page.locator("#model-grid").click()
        assert workspace_record(page) == {**free_record, "grid": True}
        expect(page.locator("#model-grid")).to_have_attribute("aria-pressed", "true")
        press(line(on_pad(*place("椅子")[:2]), on_pad(1.33, .47)))
        assert place("椅子")[:2] == [1.4, .4]
        assert [(row["id"], row["shape"]) for row in workspace_record(page)["objects"]] == [(row["id"], row["shape"]) for row in free_record["objects"]]
        chair = stage.locator(f"[data-model-obj='{pieces()['椅子']['id']}']")
        chair.focus()
        page.keyboard.press("ArrowLeft")
        page.keyboard.press("ArrowUp")
        assert place("椅子")[:2] == [1.2, .6]
        expect(chair).to_be_focused()
        # 💬 and the words do the same
        page.locator("#model-cmd").fill("机と椅子を入れ替えて")
        page.locator("#model-cmd-run").click()
        expect(status).to_have_text("🔀 2つの場所を入れ替えました。")
        assert place("机")[:2] == [1.2, .6]
        kept = workspace_record(page)
        assert kept["selected"] == pieces()["椅子"]["id"]
        # After swapping, the chair is already at the former desk location;
        # moving it to the *new* desk location is the actual collision case.
        occupied_x, occupied_y = place("机")[:2]
        for command in ("倍率10", f"x={occupied_x} y={occupied_y}"):
            page.locator("#model-cmd").fill(command)
            page.locator("#model-cmd-run").click()
            expect(status).to_contain_text("壁やほかの家具と重なるため置けません")
            assert workspace_record(page) == kept
        invalid_room = json.loads(json.dumps(kept))
        invalid_room["objects"][0]["pose"]["position"] = [99, 99, 0]
        page.locator("#model-file").set_input_files(files=[{"name":"model-workspace.json","mimeType":"application/json","buffer":json.dumps(invalid_room).encode()}])
        expect(status).to_contain_text("部屋の配置原稿が不正です")
        assert workspace_record(page) == kept
        page.locator("#model-file").set_input_files(files=[{"name":"model-workspace.json","mimeType":"application/json","buffer":json.dumps(kept).encode()}])
        expect(status).to_have_text("✅ 作業空間を読み込みました。")
        assert workspace_record(page) == kept
        # A mixed room cannot use the kitchen contact exception without a pan.
        # Reuse the existing file and command paths, not a separate room state.
        mixed = json.loads(json.dumps(kept))
        selected = next(row for row in mixed["objects"] if row["id"] == kept["selected"])
        selected.update(kind="food", heat=0)
        selected["paint"] = "#abcdef"
        page.locator("#model-file").set_input_files(files=[{"name":"model-workspace.json","mimeType":"application/json","buffer":json.dumps(mixed).encode()}])
        expect(status).to_have_text("✅ 作業空間を読み込みました。")
        assert workspace_record(page) == mixed
        page.locator("#model-cmd").fill(f"x={occupied_x} y={occupied_y}")
        page.locator("#model-cmd-run").click()
        expect(status).to_contain_text("壁やほかの家具と重なるため置けません")
        assert workspace_record(page) == mixed
        mixed_clean = json.loads(json.dumps(mixed))
        selected["pose"]["position"] = [occupied_x, occupied_y, selected["pose"]["position"][2]]
        page.locator("#model-file").set_input_files(files=[{"name":"model-workspace.json","mimeType":"application/json","buffer":json.dumps(mixed).encode()}])
        expect(status).to_contain_text("部屋の配置原稿が不正です")
        assert workspace_record(page) == mixed_clean
        page.locator("#model-file").set_input_files(files=[{"name":"model-workspace.json","mimeType":"application/json","buffer":json.dumps(kept).encode()}])
        expect(status).to_have_text("✅ 作業空間を読み込みました。")
        assert workspace_record(page) == kept
        page.reload()
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        assert workspace_record(page) == kept and page.locator("#model-unit").input_value() == "m"
        expect(page.locator("#model-grid")).to_have_attribute("aria-pressed", "true")
        # ↩️ out of the room again: the desk that was there
        page.evaluate("localStorage.removeItem('pswb-drafts:myon-portable-model-desk')")
        page.reload()
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        page.locator("#model-cmd").fill("模様替え")
        page.locator("#model-cmd-run").click()
        expect(status).to_contain_text("家具を並べました")
        _model_history(page, "undo")
        expect(stage.locator("[data-model-obj]")).to_have_count(1)
        assert workspace_record(page)["objects"][0]["pose"] == before["objects"][0]["pose"] and page.locator("#model-unit").input_value() == "mm"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-room-kit-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
        assert not errors, errors


def _model_swap_fixture(large=False):
    def shape(hx):
        return dict(type="mesh3d",x=[-hx,hx,hx,-hx,-hx,hx,hx,-hx],y=[-.25,-.25,.25,.25,-.25,-.25,.25,.25],z=[0,0,0,0,1,1,1,1],
          i=[0,0,4,4,0,0,1,1,2,2,3,3],j=[1,2,5,6,1,5,2,6,3,7,0,4],k=[2,3,6,7,5,4,6,5,7,6,4,7])
    return dict(schema="model-workspace/1",selected="obj-1",room=dict(half=3,unit="m"),
      objects=[dict(id=f"obj-{n}",label=f"Piece {n}",shape=shape(hx),pose=dict(position=[x,0,0],rotation=[0,0,0],scale=1),stowed=False)
               for n,x,hx in [(1,-2,1 if large else .25),(2,2.5,.25)]])


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with Plotly")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_drop_swap_repaints_after_rejected_partner(molecule_chromium, width):
    """Valid drag exchange and refused drop share one committed floor and 3D state."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width":width,"height":844}, has_touch=touch, is_mobile=touch, reduced_motion="reduce") as context:
        page = context.new_page()
        errors = []
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        status, view, stage = (page.locator("#model-"+name) for name in ("status","view","stage"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        cdp = context.new_cdp_session(page) if touch else None

        def load(record):
            page.locator("#model-file").set_input_files(files=[{"name":"model-workspace.json","mimeType":"application/json","buffer":json.dumps(record).encode()}])
            expect(status).to_have_text("✅ 作業空間を読み込みました。")
            assert workspace_record(page)==record
        def on_pad(x):
            stage.scroll_into_view_if_needed()
            box=stage.bounding_box()
            return box["x"]+(x*7/3+10)/20*box["width"],box["y"]+box["height"]/2
        def drag(kind,point=None):
            if touch:
                cdp.send("Input.dispatchTouchEvent",{"type":kind,"touchPoints":[] if point is None else [{"x":point[0],"y":point[1],"id":0}]})
            elif kind=="touchEnd": page.mouse.up()
            else:
                page.mouse.move(*point)
                if kind=="touchStart": page.mouse.down()
        def stage_x():
            return float(stage.locator("[data-model-obj='obj-1'] text").get_attribute("x"))
        def drawn_at(x):
            page.wait_for_function("""x=>{const d=document.querySelector('#model-view').data?.filter(d=>d.type==='mesh3d')[0];return !!d&&Math.abs((Math.min(...d.x)+Math.max(...d.x))/2-x)<.03;}""",arg=x)

        before=_model_swap_fixture(False)
        load(before)
        start=on_pad(-2)
        held_box=stage.bounding_box()
        drag("touchStart",start)
        for x in (-1.5,-1,0,.9,1.8,2.5):
            drag("touchMove",on_pad(x))
            page.wait_for_timeout(70)
        page.wait_for_timeout(200)
        assert stage.bounding_box()==held_box   # one or two feedback lines must not move the floor under the held finger
        drag("touchEnd")
        expect(status).to_have_text("🔀 2つの場所を入れ替えました。")
        got=workspace_record(page)
        assert got["objects"][0]["pose"]["position"]==[2.5,0,0] and got["objects"][1]["pose"]["position"]==[-2,0,0]
        assert [(p["shape"],p["pose"]["rotation"],p["pose"]["scale"]) for p in got["objects"]]==[(p["shape"],p["pose"]["rotation"],p["pose"]["scale"]) for p in before["objects"]]
        drawn_at(2.5)
        _model_history(page, "undo")
        assert workspace_record(page)==before
        drawn_at(-2)

        # An unavoidable reflow (for example, a font wraps while held) must not lose the
        # captured floor origin at release. Keep the pointer at the original partner position.
        drag("touchStart",on_pad(-2))
        for x in (-1.5,-1,0,.9,1.8,2.5):
            drag("touchMove",on_pad(x))
            page.wait_for_timeout(70)
        page.wait_for_timeout(200)
        old_box=stage.bounding_box()
        page.evaluate("""() => {document.documentElement.style.overflowAnchor='none';
          const status=document.querySelector('#model-status');status.style.minHeight=(status.getBoundingClientRect().height+26)+'px'}""")
        page.wait_for_function("y=>document.querySelector('#model-stage').getBoundingClientRect().top>=y+25",arg=old_box["y"])
        drag("touchEnd")
        expect(status).to_have_text("🔀 2つの場所を入れ替えました。")
        assert workspace_record(page)==got
        page.evaluate("""() => {document.documentElement.style.removeProperty('overflow-anchor');
          document.querySelector('#model-status').style.removeProperty('min-height')}""")
        _model_history(page, "undo")
        assert workspace_record(page)==before
        drawn_at(-2)

        # A fast release exactly over the partner does the same swap, not an extra slide.
        ax,ay=on_pad(-2)
        bx,by=on_pad(2.5)
        stage.evaluate(FLICK_JS,[ax,ay,bx-ax,by-ay,8,"touch" if touch else "mouse"])
        expect(status).to_have_text("🔀 2つの場所を入れ替えました。")
        assert workspace_record(page)==got
        _model_history(page, "undo")
        assert workspace_record(page)==before
        drawn_at(-2)

        before=_model_swap_fixture(True)
        load(before)
        drawn_at(-2)
        original=stage_x()
        drag("touchStart",on_pad(-2))
        drag("touchMove",on_pad(-1))
        page.wait_for_timeout(200)
        assert abs(stage_x()-original)>.5
        drawn_at(-1)
        drag("touchMove",on_pad(2.5))
        page.wait_for_timeout(200)
        drag("touchEnd")
        expect(status).to_contain_text("壁やほかの家具と重なるため置けません")
        assert workspace_record(page)==before
        assert stage_x()==pytest.approx(original,abs=.02)
        drawn_at(-2)
        # Import itself records one step; refusal must not add another.
        _model_history(page, "undo")
        assert workspace_record(page)==_model_swap_fixture(False)
        _model_history(page, "redo")
        assert workspace_record(page)==before
        page.reload()
        expect(status).to_have_text("✅ 描画しました。",timeout=30000)
        assert workspace_record(page)==before
        drawn_at(-2)
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with Plotly")
@pytest.mark.skipif("webkit" not in os.environ.get("STUDIO_BROWSERS", "chromium").split(","), reason="Requires the existing Pages WebKit lane")
@pytest.mark.parametrize("width", [320, 390, 1280])
def test_model_studio_pad_coordinates_webkit(playwright, width, tmp_path):
    """Screen-origin correction through the real PSWB bindHand and common history.
    Desktop uses WebKit mouse input. Mobile dispatches synthetic PointerEvents through
    the same listeners (no Chromium CDP); neither is a physical Safari touch test.
    The reflow and scroll are deliberately controlled, not evidence of native anchoring.
    """
    touch = width < 900
    viewport = {"width": width, "height": 844}
    origin = os.environ["STUDIO_ORIGIN"]
    checks = []
    with playwright.webkit.launch() as browser:
        with browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch, reduced_motion="reduce") as context:
            page = context.new_page()
            errors = []
            page.route("**/pyodide*", lambda route: route.abort())
            page.on("pageerror", lambda error: errors.append(str(error)))
            # Record what reaches the real DOM path before PSWB's capture listener.
            # In particular, use the actual native pointer ID for a simulated cancel.
            page.add_init_script("""(() => {
              window.__padPointerEvidence=[];
              for(const type of ['pointerdown','pointermove','pointerup','pointercancel'])
                document.addEventListener(type, e => {
                  if(e.composedPath().some(node=>node.id==='model-stage'))
                    window.__padPointerEvidence.push({type:e.type,id:e.pointerId,pointerType:e.pointerType,
                      x:e.clientX,y:e.clientY,trusted:e.isTrusted});
                },true);
            })();""")
            assert page.goto(f"{origin}/tools/#model-studio").ok
            status = page.locator("#model-status")
            stage = page.locator("#model-stage")
            cam = gif_recorder.GifCamera(page) if os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") else None
            expect(status).to_have_text("✅ 描画しました。", timeout=30000)
            before = _model_swap_fixture()
            page.locator("#model-file").set_input_files(files=[{"name": "model-workspace.json", "mimeType": "application/json", "buffer": json.dumps(before).encode()}])
            expect(status).to_have_text("✅ 作業空間を読み込みました。")
            assert workspace_record(page) == before

            # The existing fixture is symmetric in y; read the actual rendered pad,
            # not a second copy of the production correction formula.
            label = stage.locator("[data-model-obj='obj-1'] text")
            def center():
                return [float(label.get_attribute(axis)) for axis in ("x", "y")]

            def drawn_at(x, y=0, *, ghost=False):
                page.wait_for_function("""([x,y,ghost]) => {
                  const data=document.querySelector('#model-view').data;
                  const d=data?.find(d=>d.type==='mesh3d' && d.name==='Piece 1');
                  return !!d && Math.abs((Math.min(...d.x)+Math.max(...d.x))/2-x)<.06 &&
                    Math.abs((Math.min(...d.y)+Math.max(...d.y))/2-y)<.06 &&
                    data.some(d=>d.name==='👻')===ghost;
                }""", arg=[x,y,ghost])

            def geometry():
                return stage.evaluate("""el => {
                  const r=el.getBoundingClientRect(), v=window.visualViewport;
                  return {left:r.left, top:r.top, width:r.width, height:r.height,
                          statusHeight:document.querySelector('#model-status').getBoundingClientRect().height,
                          scroll:window.scrollY, docTop:r.top+window.scrollY,
                          viewportWidth:innerWidth, viewportHeight:innerHeight,
                          visualViewport:v ? {offsetTop:v.offsetTop, offsetLeft:v.offsetLeft,
                            height:v.height, width:v.width, scale:v.scale} : null};
                }""")

            def start_box():
                stage.evaluate("el => el.scrollIntoView({block:'center', behavior:'instant'})")
                page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                box = geometry()
                assert box["width"] >= 180 and box["height"] >= 180, box
                assert abs(box["viewportWidth"] - page.viewport_size["width"]) <= 1, box
                return box

            # Reuse the existing test's room-to-pad scale (7/3), and always
            # use the box at grab, never the current rect, for the client's path.
            def point(box, x, y=0):
                return (box["left"] + (x * 7/3 + 10) / 20 * box["width"],
                        box["top"] + (10 - y * 7/3) / 20 * box["height"])

            pointer_id = None
            def input_at(kind, xy):
                nonlocal pointer_id
                count = page.evaluate("window.__padPointerEvidence.length")
                synthetic = touch or kind == "pointercancel"
                if synthetic:
                    stage.dispatch_event(kind, {"bubbles": True, "cancelable": True,
                        "pointerId": 7 if touch else pointer_id, "pointerType": "touch" if touch else "mouse",
                        "isPrimary": True, "button": 0,
                        "buttons": 1 if kind in ("pointerdown", "pointermove") else 0,
                        "clientX": xy[0], "clientY": xy[1]})
                elif kind == "pointerup":
                    page.mouse.up()
                else:
                    page.mouse.move(*xy)
                    if kind == "pointerdown":
                        page.mouse.down()
                events = page.evaluate("n=>window.__padPointerEvidence.slice(n)", count)
                matching = [e for e in events if e["type"] == kind]
                assert matching, (kind, xy, events)
                report = matching[-1]
                if kind == "pointerdown":
                    pointer_id = report["id"]
                assert report["id"] == pointer_id and report["trusted"] == (not synthetic), report
                assert report["pointerType"] == ("touch" if touch else "mouse"), report
                assert [report["x"], report["y"]] == pytest.approx(xy, abs=1), report

            def move(box, x, y=0):
                input_at("pointermove", point(box, x, y))
                expect(stage).to_have_attribute("data-dragging", "true")
                expect(stage.locator(".ui-model-was")).to_have_count(1)
                now = center()
                # Native/synthetic event coordinates can be quantized by the
                # engine; exact fractional correction is checked in test_site.
                assert now[0] == pytest.approx(x * 7/3, abs=.16), now
                assert now[1] == pytest.approx(-y * 7/3, abs=.16), now
                assert workspace_record(page) == before   # not yet committed
                return now

            def reflow(box, padding, scroll):
                # Use the same notification region as the existing Chromium
                # reflow regression. In the WebKit artifact padding on the
                # stage wrapper did not reliably propagate into its document
                # position. Require real layout movement before scrolling.
                previous = geometry()
                height = box["statusHeight"] + padding
                doc_top = previous["docTop"] + height - previous["statusHeight"]
                status.evaluate("""(el, height) => {
                  document.documentElement.style.overflowAnchor='none';
                  document.documentElement.style.scrollBehavior='auto';
                  el.style.minHeight=height+'px';
                }""", height)
                page.wait_for_function("""([height, top]) => {
                  const status=document.querySelector('#model-status').getBoundingClientRect();
                  const stage=document.querySelector('#model-stage').getBoundingClientRect();
                  return Math.abs(status.height-height)<=.15 && Math.abs(stage.top+scrollY-top)<=.15;
                }""", arg=[height, doc_top], timeout=5000)
                page.evaluate("s => window.scrollTo(0,s)", scroll)
                page.wait_for_function("s => Math.abs(window.scrollY-s)<=.15", arg=scroll, timeout=5000)
                page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                got = geometry()
                assert got["docTop"] == pytest.approx(doc_top, abs=.15), got
                assert got["left"] == pytest.approx(box["left"], abs=.01), got
                assert [got["width"], got["height"]] == pytest.approx([box["width"], box["height"]], abs=.01), got
                return got

            def reset_layout():
                status.evaluate("""el => {
                  el.style.removeProperty('min-height');
                  document.documentElement.style.removeProperty('overflow-anchor');
                  document.documentElement.style.removeProperty('scroll-behavior');
                }""")

            box = start_box()
            input_at("pointerdown", point(box, -2))
            expect(stage).to_have_attribute("data-dragging", "true")
            move(box, -1.5)
            if cam: cam.snap()

            # First fully compensate integer growth; then reproduce #1215's
            # fractional 25.59375px line with only 25px of scroll compensation.
            # Neither is an assertion about automatic scroll anchoring.
            complete = reflow(box, 24, box["scroll"] + 24)
            assert complete["docTop"] - box["docTop"] == pytest.approx(24, abs=.15), complete
            assert complete["top"] - box["top"] == pytest.approx(0, abs=.15), complete
            checks.append({"case": "fully-compensated", "start": box, "end": complete,
                           "center": move(box, -1.2, .1)})
            compensated = reflow(box, 25.59375, box["scroll"] + 25)
            assert compensated["docTop"] - box["docTop"] == pytest.approx(25.59375, abs=.15), compensated
            assert compensated["top"] - box["top"] == pytest.approx(.59375, abs=.15), compensated
            checks.append({"case": "fractional-residual", "start": box, "end": compensated,
                           "center": move(box, -.8, .2)})
            drawn_at(-.8, .2, ghost=True)

            scrolled = reflow(box, 25.59375, compensated["scroll"] + 12)
            assert scrolled["docTop"] == pytest.approx(compensated["docTop"], abs=.15)
            assert scrolled["top"] < compensated["top"] - 10
            checks.append({"case": "scroll-only", "end": scrolled, "center": move(box, -.4, -.2)})

            # An additional line grows without a matching scroll.
            # Rects must prove the perturbation happened.
            partial = reflow(box, 51.1875, compensated["scroll"])
            assert partial["docTop"] - box["docTop"] == pytest.approx(51.1875, abs=1)
            assert partial["top"] - box["top"] > 20
            checks.append({"case": "partial", "end": partial, "center": move(box, 0)})
            if cam: cam.snap()

            # The line can also disappear while held; measure the actual shrink.
            shrunk = reflow(box, 25.59375, compensated["scroll"])
            assert partial["docTop"] - shrunk["docTop"] == pytest.approx(25.59375, abs=1)
            assert partial["top"] - shrunk["top"] > 20
            checks.append({"case": "shrink", "end": shrunk, "center": move(box, .4)})

            # Explicit layout viewport height change (not mobile Safari UI
            # chrome). Keep the pad dimensions fixed: changes of its own
            # size are not covered by the screen-origin-only contract.
            page.set_viewport_size({"width": width, "height": 900})
            resized = geometry()
            assert resized["viewportHeight"] != box["viewportHeight"]
            assert [resized["left"], resized["width"], resized["height"]] == pytest.approx(
                [box["left"], box["width"], box["height"]], abs=.01), resized
            checks.append({"case": "viewport-height", "end": resized, "center": move(box, .9)})
            move(box, 1.8)
            # Release AFTER another change, without a pointermove. Only the
            # held ray closure can still resolve the original partner.
            input_at("pointermove", point(box, 2.5))
            release = reflow(box, 76.78125, resized["scroll"])
            assert release["top"] - resized["top"] > 20
            input_at("pointerup", point(box, 2.5))
            expect(stage).not_to_have_attribute("data-dragging", "true")
            expect(stage.locator(".ui-model-was")).to_have_count(0)
            expect(status).to_have_text("🔀 2つの場所を入れ替えました。")
            swapped = workspace_record(page)
            expected = json.loads(json.dumps(before))
            expected["objects"][0]["pose"]["position"] = [2.5, 0, 0]
            expected["objects"][1]["pose"]["position"] = [-2, 0, 0]
            assert swapped == expected
            drawn_at(2.5)
            checks.append({"case": "release", "end": release, "record": swapped})
            reset_layout()
            page.set_viewport_size(viewport)
            _model_history(page, "undo")
            assert workspace_record(page) == before
            assert center() == pytest.approx([-14/3, 0], abs=.002)
            drawn_at(-2)

            # A new grab after Undo, followed by a cancellation during
            # uncompensated layout change. Cancel must not consume redo.
            box = start_box()
            input_at("pointerdown", point(box, -2))
            move(box, -1)
            unanchored = reflow(box, 25.59375, box["scroll"])
            assert unanchored["top"] - box["top"] > 20
            moved = move(box, -.5, .25)
            drawn_at(-.5, .25, ghost=True)
            input_at("pointercancel", point(box, -.5, .25))
            input_at("pointerup", point(box, -.5, .25))  # late release after cancel
            expect(stage).not_to_have_attribute("data-dragging", "true")
            expect(stage.locator(".ui-model-was")).to_have_count(0)
            assert center() == pytest.approx([-14/3, 0], abs=.002)
            drawn_at(-2)
            assert workspace_record(page) == before
            expect(stage).to_have_attribute("data-stow-armed", "false")
            if cam: cam.snap()
            checks.append({"case": "cancel", "end": unanchored, "heldCenter": moved, "record": before})
            reset_layout()
            _model_history(page, "redo")
            assert workspace_record(page) == swapped
            _model_history(page, "undo")
            assert workspace_record(page) == before

            # A changed width between gestures must start from a fresh origin.
            old_width = geometry()["viewportWidth"]
            page.set_viewport_size({"width": 390 if width == 320 else 320 if touch else 1100, "height": 844})
            box = start_box()
            assert box["viewportWidth"] != old_width, box
            checks.append({"case": "new-hold-after-width-change", "start": box})
            input_at("pointerdown", point(box, -2))
            for x in (-1.5, -.8, 0, .9, 1.8):
                move(box, x)
            input_at("pointermove", point(box, 2.5))
            input_at("pointerup", point(box, 2.5))
            expect(status).to_have_text("🔀 2つの場所を入れ替えました。")
            assert workspace_record(page) == swapped
            _model_history(page, "undo")
            assert workspace_record(page) == before
            expect(stage).not_to_have_attribute("data-dragging", "true")
            drawn_at(-2)

            # Ordinary release onto empty floor, not just a swap. Let the
            # provider's 100ms velocity window expire to avoid a flick.
            box = start_box()
            input_at("pointerdown", point(box, -2))
            move(box, -1.6, .15)
            shifted = reflow(box, 25.59375, box["scroll"])
            assert shifted["top"] - box["top"] > 20
            move(box, -1.2, .5)
            page.wait_for_timeout(130)
            input_at("pointerup", point(box, -1.2, .5))
            expect(status).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
            released = workspace_record(page)
            position = released["objects"][0]["pose"]["position"]
            assert position == pytest.approx([-1.2, .5, 0], abs=.06), released
            unchanged = json.loads(json.dumps(before))
            unchanged["objects"][0]["pose"]["position"] = position
            assert released == unchanged
            expect(stage).not_to_have_attribute("data-dragging", "true")
            expect(stage.locator(".ui-model-was")).to_have_count(0)
            drawn_at(*position[:2])
            reset_layout()
            _model_history(page, "undo")
            assert workspace_record(page) == before
            checks.append({"case": "ordinary-drop-and-undo", "end": shifted, "record": released,
                           "undo": workspace_record(page)})
            pointer_events = page.evaluate("window.__padPointerEvidence")
            page.reload()
            expect(status).to_have_text("✅ 描画しました。", timeout=30000)
            assert workspace_record(page) == before
            drawn_at(-2)
            assert not errors, errors
            output = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or tmp_path)
            output.mkdir(parents=True, exist_ok=True)
            if cam:
                # BTK GIF uses one canvas size; resized steps are in the JSON.
                name = f"model-pad-webkit-{width}"
                gif_recorder.gif_targets(output, [name], run_details=["timestamp"])[name].write_bytes(
                    gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
            (output / f"model-pad-webkit-{width}.json").write_text(json.dumps({
                "engine": "playwright-webkit", "version": browser.version, "width": width,
                "input": "synthetic-touch-pointer" if touch else "mouse-with-synthetic-cancel",
                "nativeScrollAnchoring": "not tested", "physicalSafari": "not tested", "checks": checks,
                "pointerEvents": pointer_events,
            }, ensure_ascii=False, indent=2), encoding="utf-8")
        assert not browser.contexts, "a model WebKit context leaked"


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with Plotly")
@pytest.mark.skipif("webkit" not in os.environ.get("STUDIO_BROWSERS", "chromium").split(","), reason="Requires the existing Pages WebKit lane")
@pytest.mark.parametrize("width", [320, 1280])
def test_model_studio_pad_coordinates_webkit_restore_drafts(playwright, width):
    """A committed shape and a separate unfinished source draft survive reload independently."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width < 900
    desk, draft = "pswb-drafts:myon-portable-model-desk", "pswb-drafts:myon-portable-model"
    with playwright.webkit.launch() as browser:
        with browser.new_context(viewport={"width": width, "height": 844}, has_touch=touch,
                                 is_mobile=touch, reduced_motion="reduce") as context:
            page = context.new_page()
            page.route("**/pyodide*", lambda route: route.abort())
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            assert page.goto(f"{origin}/tools/#model-studio").ok
            status = page.locator("#model-status")
            source = page.locator("#model-source")
            apply = page.locator("#model-apply")
            expect(status).to_have_text("✅ 描画しました。", timeout=30000)
            default = workspace_record(page)
            before = _model_swap_fixture()
            assert default != before
            page.locator("#model-file").set_input_files(files=[{"name": "model-workspace.json", "mimeType": "application/json", "buffer": json.dumps(before).encode()}])
            expect(status).to_have_text("✅ 作業空間を読み込みました。")
            assert workspace_record(page) == before

            def drawn_width(expected):
                page.wait_for_function("""width => {
                  const trace=document.querySelector('#model-view').data?.find(d=>d.type==='mesh3d' && d.name==='Piece 1');
                  return !!trace&&Math.abs(Math.max(...trace.x)-Math.min(...trace.x)-width)<.001;
                }""", arg=expected)

            # The separate text draft may legally be absent (or its write was not yet bound).
            # The authored default must never overwrite the committed custom shape.
            page.evaluate("key => localStorage.removeItem(key)", draft)
            page.reload()
            expect(status).to_have_text("✅ 描画しました。", timeout=30000)
            assert workspace_record(page) == before
            assert json.loads(source.input_value()) == before["objects"][0]["shape"]
            assert json.loads(page.evaluate("key => localStorage.getItem(key)", draft)) == before["objects"][0]["shape"]
            drawn_width(.5)

            # A malformed user draft remains verbatim pending; even the explicit rejected
            # draw must not change the workspace or hide the actual previous geometry.
            source.fill("{")
            page.reload()
            expect(status).to_have_text("▶️ プレビュー更新を押すと反映します。", timeout=30000)
            assert source.input_value() == "{" and workspace_record(page) == before
            drawn_width(.5)
            apply.click()
            expect(status).to_have_text("頂点の数値か、面の番号に誤りがあります。書き方は ❓ にあります。")
            assert source.input_value() == "{" and workspace_record(page) == before
            drawn_width(.5)

            # A valid different draft is also pending rather than an automatic update.
            replacement = _model_swap_fixture(True)["objects"][0]["shape"]
            text = json.dumps(replacement, ensure_ascii=False)
            source.fill(text)
            page.reload()
            expect(status).to_have_text("▶️ プレビュー更新を押すと反映します。", timeout=30000)
            assert source.input_value() == text and workspace_record(page) == before
            assert page.evaluate("key => localStorage.getItem(key)", draft) == text
            drawn_width(.5)
            apply.click()
            expect(status).to_have_text("✅ 描画しました。", timeout=30000)
            edited = json.loads(json.dumps(before))
            edited["objects"][0]["shape"] = replacement
            assert workspace_record(page) == edited
            drawn_width(2)
            _model_history(page, "undo")
            assert workspace_record(page) == before
            drawn_width(.5)
            page.reload()
            expect(status).to_have_text("✅ 描画しました。", timeout=30000)
            assert workspace_record(page) == before
            drawn_width(.5)

            # Invalid committed data still takes the existing fresh-workspace path.
            page.evaluate("([desk,draft]) => {localStorage.setItem(desk,'{}');localStorage.removeItem(draft)}", [desk, draft])
            page.reload()
            expect(status).to_have_text("✅ 描画しました。", timeout=30000)
            assert workspace_record(page) == default
            assert not errors, errors
        assert not browser.contexts


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_food_is_cooked_in_the_pan(molecule_chromium, width):
    """🍳 The same desk with a pan: food put in it with a finger (390) or a mouse (1280) changes colour only while the fire, off until pressed, is on; the spoon going round
    turns what is in the pan; the written dish comes out and the fire goes out; another view puts it out too.
    Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-kitchen-<width>-<UTC>.gif."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch) as context:
        page = context.new_page()
        errors = []
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        status, view, stage, fire, cooked = (page.locator("#model-" + name) for name in ("status", "view", "stage", "fire", "cook"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        expect(page.locator("#model-kitchen")).to_be_hidden()
        cam, cdp = gif_recorder.GifCamera(page), context.new_cdp_session(page) if touch else None
        page.locator("#model-kitchen-set").click()
        expect(status).to_contain_text("本物の火や刃物は使いません")
        expect(cooked).to_have_text("🍳 フライパンは空です。")
        page.wait_for_function("document.querySelector('#model-view').data.filter(d => d.type === 'mesh3d').length === 14")   # eleven things, and the pouch's track and slider
        page.wait_for_timeout(500)
        expect(fire).to_have_attribute("aria-pressed", "false")

        def pieces():
            return {row["label"].split(" ", 1)[1]: row for row in workspace_record(page)["objects"]}

        def carry(*spots):
            stage.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'instant'})")   # clear of the bar at the foot of the page
            page.wait_for_timeout(200)
            box = stage.bounding_box()
            path = [(box["x"] + (x * 14 + 10) / 20 * box["width"], box["y"] + (10 - y * 14) / 20 * box["height"]) for x, y in spots]   # half a metre to the wall
            for n, (x, y) in enumerate(path):
                if touch:
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchMove" if n else "touchStart", "touchPoints": [{"x": x, "y": y, "id": 0}]})
                else:
                    page.mouse.move(x, y)
                    if not n:
                        page.mouse.down()
                cam.snap()
            page.wait_for_timeout(150)
            assert stage.bounding_box() == box   # 📏 what the lines above the pad say has not moved it under the finger
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}) if touch else page.mouse.up()

        def into_pan(name):
            x, y, _ = pieces()[name]["pose"]["position"]
            carry((x, y), (x / 2, y / 2), (.02, 0), (.05, .08))

        into_pan("トマト")
        expect(cooked).to_contain_text("🍅 トマト 生")
        into_pan("卵")
        expect(cooked).to_contain_text("🥚 卵 生")
        assert all(row["heat"] == 0 for row in pieces().values() if row.get("kind") == "food")
        colours = "el => el.data.filter(d => d.type === 'mesh3d').map(d => d.color)"
        cold = view.evaluate(colours)
        fire.click()
        expect(fire).to_have_text("🔥 火を消す")
        # 🥄 the spoon goes round in the pan, and what is in it with the spoon
        before = pieces()["卵"]["pose"]["position"]   # the tomato, first in, lies in the middle
        x, y, _ = pieces()["木べら"]["pose"]["position"]
        carry((x, y), (.2, .1), *[(.05 + .07 * math.cos(math.radians(a)), .1 + .07 * math.sin(math.radians(a))) for a in range(0, 361, 30)])
        assert math.dist(before, pieces()["卵"]["pose"]["position"]) > .01
        page.locator("#model-stir").click()
        expect(cooked).to_have_text("🍽️ 🍳 トマトと卵の炒めもののできあがり（塩なし）", timeout=30000)
        expect(fire).to_have_attribute("aria-pressed", "false")
        food = pieces()
        assert 10 <= food["トマト"]["heat"] < 25 and food["玉ねぎ"]["heat"] == 0 and food["きのこ"]["heat"] == 0
        page.wait_for_timeout(300)
        warm = view.evaluate(colours)
        assert [a == b for a, b in zip(cold, warm)][:4] == [True, True, False, False] and len(warm) == 15   # and the yolk of the egg
        cam.hold(600)
        kept = workspace_record(page)
        page.wait_for_timeout(1200)
        assert workspace_record(page) == kept   # with the fire out nothing goes on
        fire.click()
        expect(fire).to_have_attribute("aria-pressed", "true")
        assert page.evaluate("""()=>{const f=document.querySelector("#model-fire");document.dispatchEvent(new CustomEvent("ui-view-loading",{detail:{name:"home"}}));return f.getAttribute("aria-pressed")==="false"}""")
        frozen=workspace_record(page);page.wait_for_timeout(600);assert workspace_record(page)==frozen
        fire.click();expect(fire).to_have_attribute("aria-pressed","true")
        page.evaluate("location.hash = 'home'")
        page.wait_for_timeout(900)
        page.evaluate("location.hash = 'model-studio'")
        expect(fire).to_have_attribute("aria-pressed", "false")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-kitchen-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
        assert not errors, errors


# 🧂 One unbroken gesture on the pad, in its own shares: down on the first place, to the second, and there to and fro a few times before it is let go.
# The in-browser synthetic recording has a defined cadence. Rendering a real 3D frame can
# delay delivery; it must not silently turn a recorded 60 ms sample into a >300 ms camera gap.
SHAKE_EXPECTED = {"times": [0, 30, 60, 90, 120, *range(180, 901, 60), 1050], "gapHits": 0}
SHAKE_JS = """async (el, [[x0, y0], [x1, y1], kind]) => { const box = el.getBoundingClientRect(), start = performance.now(), times = []; let elapsed = 0;
    const fire = (type, x, y) => { const event = new PointerEvent(type, {bubbles: true, cancelable: true, pointerId: 7, pointerType: kind, isPrimary: true, button: 0, clientX: box.x + x * box.width, clientY: box.y + y * box.height});
      Object.defineProperty(event, "timeStamp", {value: start + elapsed}); el.dispatchEvent(event); times.push(Math.round(event.timeStamp - start)); };
    const wait = ms => { elapsed += ms; const end = performance.now() + ms; while (performance.now() < end); };
    fire("pointerdown", x0, y0);
    for (const part of [.25, .5, .75, 1]) { wait(30); fire("pointermove", x0 + (x1 - x0) * part, y0 + (y1 - y0) * part); }
    for (let n = 1; n <= 13; n++) { wait(60); fire("pointermove", x1 + .1 * [0, .5, 1, .5][n % 4], y1); }
    wait(150); fire("pointerup", x1, y1);
    // A deliberately gapped recording must still cancel in the actual canonical detector.
    const {shakeMotion} = await import("/tools/vendor/pswb/js/hand.js"), slow = shakeMotion(), size = Math.min(box.width, box.height); let gapHits = 0;
    const sample = (x, y, time) => { if (slow.sample({x: x * box.width / size, y: y * box.height / size}, time)) gapHits++; };
    sample(x1, y1, 0); sample(x1 + .1, y1, 60);
    for (let n = 1; n <= 13; n++) sample(x1 + .1 * [0, .5, 1, .5][n % 4], y1, 60 + n * 361);
    return {times, gapHits}; }"""


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [320, 390, 1280])
def test_model_studio_the_food_is_seasoned_and_kept(molecule_chromium, width):
    """🧂 The kitchen's hands: a shaker held over the pan and shaken (and, before the camera, the thumb on the middle finger shaken) salts what is in it, one hold one step back; the oil runs
    when its bottle is over the pan; the knob sets the fire; the pouch's zip is pulled shut along its track, then what is in it goes with it and nothing gets in. A reload has it all.
    The detector's answers are made up here. Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-season-<width>-<UTC>.gif."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width < 900
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch) as context:
        page = context.new_page()
        errors = []
        page.route("**/pyodide*", lambda route: route.abort())
        page.route("**/vendor/hand-landmarker/vision_bundle.mjs", lambda route: route.fulfill(content_type="text/javascript", body=FINDER_JS))
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script(f"({AIR_JS})()")
        page.goto(f"{origin}/tools/#model-studio")
        status, view, stage, fire, cooked, flame, zipper = (page.locator("#model-" + name) for name in ("status", "view", "stage", "fire", "cook", "flame", "zip"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        cam, cdp = gif_recorder.GifCamera(page), context.new_cdp_session(page) if touch else None
        page.locator("#model-kitchen-set").click()
        page.wait_for_function("document.querySelector('#model-view').data.filter(d => d.type === 'mesh3d').length === 14")
        page.wait_for_timeout(500)
        pieces = lambda: {row["label"].split(" ", 1)[1]: row for row in workspace_record(page)["objects"]}
        place = lambda name: pieces()[name]["pose"]["position"][:2]
        share = lambda x, y: ((x * 14 + 10) / 20, (10 - y * 14) / 20)   # half a metre to the wall

        def steady():
            stage.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'instant'})")
            page.wait_for_timeout(200)
            return stage.bounding_box()

        def carry(*spots):
            box = steady()
            for n, (x, y) in enumerate((box["x"] + a * box["width"], box["y"] + b * box["height"]) for a, b in (share(*spot) for spot in spots)):
                if touch:
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchMove" if n else "touchStart", "touchPoints": [{"x": x, "y": y, "id": 0}]})
                else:
                    page.mouse.move(x, y)
                    if not n:
                        page.mouse.down()
                cam.snap()
            page.wait_for_timeout(150)
            assert stage.bounding_box() == box   # the two-line status reserve keeps the pad fixed under the hand
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}) if touch else page.mouse.up()

        pan = (.05, .1)
        carry(place("トマト"), (-.1, -.1), (-.09, -.04), (-.02, .03), (.05, .08))   # past the pan's corner, where a refusal takes the place of the greeting above the pad
        expect(cooked).to_contain_text("🍅 トマト 生")
        # 🫗 over the pan it runs; let go there, the bottle stands where it stood
        before = pieces()
        carry(place("油さし"), (-.1, .3), (.02, .15), pan)
        expect(page.locator("#model-view + #model-status")).to_contain_text("🫗 油を")   # the longer it is held there, the more
        oiled = pieces()["フライパン"]["oil"]
        assert oiled in (1, 2, 3) and pieces()["油さし"] == before["油さし"]
        expect(page.locator("#model-oil")).to_have_attribute("aria-pressed", "true")
        # 🧂 by the shaker: one hold, however many pinches, is one step
        steady()
        assert stage.evaluate(SHAKE_JS, [share(*place("塩入れ")), share(pan[0] - .05, pan[1]), "touch" if touch else "mouse"]) == SHAKE_EXPECTED
        expect(cooked).to_contain_text("🧂")
        pinches = pieces()["トマト"]["salt"]
        assert pinches >= 2 and "salt" not in pieces()["卵"] and pieces()["塩入れ"] == before["塩入れ"]
        page.wait_for_function("document.querySelector('#model-view').data.some(d => d.name === '🧂')")
        cam.hold(400)
        _model_history(page, "undo")
        assert "salt" not in pieces()["トマト"] and pieces()["フライパン"]["oil"] == oiled
        page.locator("#model-salt").click()
        assert pieces()["トマト"]["salt"] == 1
        # 🎚️ the knob, the word and the button are one fire
        turn = lambda level: flame.evaluate("(el, level) => { el.value = level; el.dispatchEvent(new Event('input', {bubbles: true})); }", level)
        expect(page.locator("#model-flame-out")).to_have_text("消")
        turn("3")
        expect(fire).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#model-flame-out")).to_have_text("強火")
        assert pieces()["フライパン"]["flame"] == 3
        page.locator("#model-cmd").fill("弱火にして")
        page.locator("#model-cmd").press("Enter")
        expect(page.locator("#model-flame-out")).to_have_text("弱火")
        page.wait_for_function("JSON.parse(localStorage.getItem('pswb-drafts:myon-portable-model-desk')).objects.some(o => o.label.endsWith('トマト') && o.heat > 0)")
        turn("0")
        expect(fire).to_have_attribute("aria-pressed", "false")
        assert pieces()["トマト"]["heat"] > 0
        # 🤐 an onion is laid in the pouch, the slider pulled from end to end; then what is in it goes with it, and nothing gets in
        carry(place("玉ねぎ"), (-.15, -.1), (-.3, .1), (-.35, .18))
        carry((-.45, .32), (-.38, .32), (-.3, .32), (-.22, .32), (-.17, .32))
        expect(page.locator("#model-view + #model-status")).to_have_text("🤐 チャックを閉めました。中の物は袋ごと動きます。")
        expect(zipper).to_have_text("👐 チャックを開ける")
        shut = pieces()
        assert shut["保存袋"]["zip"] == 1 and shut["保存袋"]["pose"] == before["保存袋"]["pose"]
        x, y = place("玉ねぎ")
        carry((x, y), (x, y - .15), (x, y - .3))
        moved = pieces()
        step = [round(moved["保存袋"]["pose"]["position"][a] - shut["保存袋"]["pose"]["position"][a], 3) for a in (0, 1)]
        assert step[1] < -.2 and [round(moved["玉ねぎ"]["pose"]["position"][a] - shut["玉ねぎ"]["pose"]["position"][a], 3) for a in (0, 1)] == pytest.approx(step, abs=.002)
        where = moved["保存袋"]["pose"]["position"]
        carry(place("きのこ"), (.05, -.2), (where[0] + .1, where[1]), (where[0] + .08, where[1]))
        expect(status).to_contain_text("チャックが閉まっているので")
        assert pieces()["きのこ"] == moved["きのこ"]
        zipper.click()
        assert pieces()["保存袋"]["zip"] == 0
        _model_history(page, "undo")
        assert pieces()["保存袋"]["zip"] == 1
        # 👌 before the camera: shaken over the pan it salts, and it never takes hold of anything
        press, dot = page.locator("#model-air-press"), page.locator("#model-air-dot")
        press.click()
        expect(press).to_have_text("🔴 手を見ています（押すと止まる）", timeout=30000)
        view.scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        at = view.evaluate("""el => { const s = el._fullLayout.scene._scene, c = s.glplot.cameraParams; let p = [.05, .1, .015].map((n, a) => n * s.dataScale[a]).concat(1);
            for (const m of [c.model, c.view, c.projection]) p = [0, 1, 2, 3].map(r => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r] * p[3]);
            return [(p[0] / p[3] + 1) / 2, (1 - p[1] / p[3]) / 2]; }""")
        still = pieces()
        page.evaluate("""([x, y]) => { const middle = (x - .5) * .7 + .5, from = performance.now();   // to and fro, a swing in a third of a second
            Object.defineProperty(window, "palm", {configurable: true, get: () => [{x: middle - .025 + .07 * Math.sin((performance.now() - from) * Math.PI / 330), y: (y - .5) * .7 + .5, side: "Left", sign: true}]}); }""", at)
        expect(dot).to_have_attribute("data-pinch", "")
        page.wait_for_function("JSON.parse(localStorage.getItem('pswb-drafts:myon-portable-model-desk')).objects.some(o => o.salt >= 3)", timeout=20000)
        cam.hold(300)
        page.evaluate("Object.defineProperty(window, 'palm', {configurable: true, writable: true, value: []})")
        expect(dot).to_be_hidden()
        salted = pieces()
        assert [name for name in salted if salted[name] != still[name]] == ["トマト"] and {**salted["トマト"], "salt": 1} == still["トマト"]
        press.click()
        expect(press).to_have_attribute("aria-pressed", "false")
        _model_history(page, "undo")
        assert pieces() == still
        page.reload()
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        assert pieces() == still
        expect(fire).to_have_attribute("aria-pressed", "false")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-season-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_fried_rice_from_the_oil_to_the_salt(molecule_chromium, width):
    """🍚 One dish by hand: the bottle held longer gives more oil, the egg breaks into the bowl, the spoon going round beats it, the bowl empties into the pan, and the pan shaken by
    its handle throws what is in it up; each hold is one step for ↩️ and what was used is back in its place. Then the same dish by 👉 and words alone. A reload has it all.
    Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-fried-rice-<width>-<UTC>.gif."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch) as context:
        page = context.new_page()
        errors = []
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        status, stage, cooked, ahead = (page.locator("#model-" + name) for name in ("status", "stage", "cook", "next"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        cam, cdp = gif_recorder.GifCamera(page), context.new_cdp_session(page) if touch else None
        page.locator("#model-kitchen-set").click()
        page.wait_for_function("document.querySelector('#model-view').data.filter(d => d.type === 'mesh3d').length === 14")
        page.wait_for_timeout(500)
        pieces = lambda: {row["label"].split(" ", 1)[1]: row for row in workspace_record(page)["objects"]}
        place = lambda name: pieces()[name]["pose"]["position"][:2]
        share = lambda x, y: ((x * 14 + 10) / 20, (10 - y * 14) / 20)   # half a metre to the wall
        turn = lambda knob, level: page.locator("#model-" + knob).evaluate("(el, level) => { el.value = level; el.dispatchEvent(new Event('input', {bubbles: true})); }", level)

        def carry(*spots, stay=150):
            stage.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'instant'})")
            page.wait_for_timeout(200)
            box = stage.bounding_box()
            for n, (x, y) in enumerate((box["x"] + a * box["width"], box["y"] + b * box["height"]) for a, b in (share(*spot) for spot in spots)):
                if touch:
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchMove" if n else "touchStart", "touchPoints": [{"x": x, "y": y, "id": 0}]})
                else:
                    page.mouse.move(x, y)
                    if not n:
                        page.mouse.down()
                if n % 4 < 2:
                    cam.snap()
            page.wait_for_timeout(stay)
            assert stage.bounding_box() == box   # what the lines above it say has not moved it under the hand
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}) if touch else page.mouse.up()

        pan, before = (.05, .1), pieces()
        expect(ahead).to_have_text("👉 🫗 油をひく")
        carry(place("油さし"), (-.1, .3), (.02, .15), pan, stay=1300)
        assert pieces()["フライパン"]["oil"] >= 2 and pieces()["油さし"] == before["油さし"]
        _model_history(page, "undo")
        assert "oil" not in pieces()["フライパン"]   # however long it ran, one step
        turn("oil-level", "2")
        expect(page.locator("#model-oil-level-out")).to_have_text("ほどよい")
        # 🥚 into the bowl, and the spoon three times round
        expect(ahead).to_have_text("👉 🥢 卵を割って溶く")
        bowl = place("ボウル")
        carry(place("卵"), (.1, -.1), (.25, .1), (.32, .25), (.34, .29))
        expect(status).to_contain_text("🥚 卵を割りました。")
        assert pieces()["卵"]["beat"] == .1 and pieces()["卵"]["shape"] == before["卵"]["shape"]
        carry(place("木べら"), (.36, .1), *[(bowl[0] + .045 * math.cos(math.radians(a)), bowl[1] + .045 * math.sin(math.radians(a))) for a in range(0, 1261, 45)])
        expect(status).not_to_contain_text("回してください")
        assert pieces()["卵"]["beat"] == 1
        _model_history(page, "undo")
        assert pieces()["卵"]["beat"] == .1 and pieces()["木べら"] == before["木べら"]
        page.locator("#model-beat").click()
        assert pieces()["卵"]["beat"] == 1
        # 🥣 tipped over the pan it is empty, and stands where it stood
        page.locator("#model-fire").click()
        turn("flame", "1")
        carry(place("ボウル"), (.28, .25), (.15, .15), pan)
        assert pieces()["ボウル"] == before["ボウル"] and math.dist(place("卵"), pan) < .1
        expect(cooked).to_contain_text("🥚 卵")
        expect(ahead).to_have_text("👉 🍚 ご飯を入れる")
        carry(place("ご飯"), (.2, -.1), (.1, 0), (.07, .06))
        expect(ahead).to_have_text("👉 🍳 あおる")
        # 🍳 by the handle, to and fro
        stood = pieces()
        stage.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'instant'})")
        assert stage.evaluate(SHAKE_JS, [share(.05, .33), share(.04, .3), "touch" if touch else "mouse"]) == SHAKE_EXPECTED
        shaken = pieces()
        assert min(shaken[name]["toss"] for name in ("卵", "ご飯")) >= 3 and shaken["フライパン"] == stood["フライパン"] and "toss" not in shaken["トマト"]
        cam.hold(300)
        _model_history(page, "undo")
        assert "toss" not in pieces()["ご飯"]
        _model_history(page, "redo")
        assert pieces()["ご飯"]["toss"] == shaken["ご飯"]["toss"]
        high = page.evaluate("""async () => { const plot = document.querySelector("#model-view"), top = () => Math.max(...(plot.data.find(d => d.name === "🍚 ご飯")?.z ?? [0])); let most = 0;
            document.querySelector("#model-toss").click();
            for (const end = performance.now() + 2000; performance.now() < end;) { most = Math.max(most, top()); await new Promise(next => setTimeout(next, 10)); }
            return [most, top()]; }""")
        assert high[0] > high[1] + .02   # up, and down again
        expect(ahead).to_have_text("👉 🧂 塩をふる")
        page.locator("#model-cmd").fill("次")
        page.locator("#model-cmd").press("Enter")
        assert {pieces()[name].get("salt") for name in ("卵", "ご飯")} == {1}
        turn("flame", "3")
        expect(cooked).to_have_text("🍽️ 🍚 チャーハンのできあがり（ちょうどよい塩加減）", timeout=30000)
        expect(page.locator("#model-fire")).to_have_attribute("aria-pressed", "false")
        expect(ahead).to_have_text("👉 🍽️ 皿に盛る")
        cam.hold(600)
        kept = pieces()
        page.reload()
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        assert pieces() == kept
        # 👉 alone: no dragging at all
        page.locator("#model-kitchen-set").click()
        seen = []
        for _ in range(12):
            if ahead.is_disabled():
                break
            seen.append(ahead.inner_text())
            ahead.click()
        assert seen == ["👉 🫗 油をひく", "👉 🥢 卵を割って溶く", "👉 🔥 火をつける", "👉 🥚 卵を入れる", "👉 🍚 ご飯を入れる", *["👉 🍳 あおる"] * 3, "👉 🧂 塩をふる"]
        turn("flame", "3")
        expect(cooked).to_have_text("🍽️ 🍚 チャーハンのできあがり（ちょうどよい塩加減）", timeout=30000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-fried-rice-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_the_places_lead_to_each_other(molecule_chromium, width):
    """🚪 From the bench's own solid to the room, the kitchen, the table and the gym by 👉 and by hand (a finger at 390, a mouse at 1280): the pan is tipped out over the plate, the plate
    carried home and set on other furniture, where it goes with it, and eaten with a touch. Each place is as it was left, also after a reload, and ↩️ goes back through the doors.
    Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-places-<width>-<UTC>.gif."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch) as context:
        page = context.new_page()
        errors = []
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        status, stage, ahead, bench = (page.locator("#model-" + name) for name in ("status", "stage", "next", "bench"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        cam, cdp = gif_recorder.GifCamera(page), context.new_cdp_session(page) if touch else None
        named = lambda name: next(row for row in workspace_record(page)["objects"] if row["label"].split(" ", 1)[1] == name)
        place = lambda name: named(name)["pose"]["position"]
        signs = lambda: {row["label"]: row["pose"] for row in workspace_record(page)["objects"]}

        def say(text):
            page.locator("#model-cmd").fill(text)
            page.locator("#model-cmd").press("Enter")

        def carry(half, *spots, tap=False):
            stage.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'instant'})")
            page.wait_for_timeout(200)
            box = stage.bounding_box()
            at = [(box["x"] + (x / half * 7 + 10) / 20 * box["width"], box["y"] + (10 - y / half * 7) / 20 * box["height"]) for x, y in spots]
            for n, (x, y) in enumerate(at):
                if touch:
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchMove" if n else "touchStart", "touchPoints": [{"x": x, "y": y, "id": 0}]})
                else:
                    page.mouse.move(x, y)
                    if not n:
                        page.mouse.down()
                cam.snap()
            page.wait_for_timeout(50 if tap else 200)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}) if touch else page.mouse.up()
            page.wait_for_timeout(100)

        own = workspace_record(page)
        expect(ahead).to_have_text("👉 🏠 この立体を部屋に飾る")
        expect(bench).to_be_hidden()
        ahead.click()
        expect(status).to_contain_text("🧺 持ってきました")
        home = signs()
        assert len(home) == 9 and home["物体 1"]["position"][2] == pytest.approx(.38)   # on the low table
        expect(ahead).to_have_text("👉 🍳 料理をする")
        bench.click()
        expect(status).to_contain_text("前に離れた時のまま")
        assert workspace_record(page)["objects"] == own["objects"]
        page.locator("#model-furnish").click()
        assert signs() == home
        ahead.click()
        expect(status).to_contain_text("🍳 👉 の順に料理します")
        for words in ("油を多めに", "卵を溶いて", "卵を入れて", "ご飯を入れて", *["フライパンを振って"] * 3, "塩をふって", "強火にして"):
            say(words)
        expect(page.locator("#model-cook")).to_contain_text("🍚 チャーハンのできあがり", timeout=30000)
        expect(ahead).to_have_text("👉 🍽️ 皿に盛る")
        # 🍳 tipped out over the plate, the pan is empty and back on the stove
        stove, plate = named("フライパン")["pose"], place("お皿")
        carry(.5, (.05, .1), (.03, -.1), (.01, -.3), plate[:2])
        meal = named("お皿")
        assert (meal["meal"], meal["left"]) == ("🍚 チャーハン", 3) and named("フライパン")["pose"] == stove and "oil" not in named("フライパン")
        assert named("ご飯")["heat"] == 0 and math.dist(place("ご飯"), (.3, -.28, 0)) < .05
        expect(page.locator("#model-cook")).to_have_text("🍳 フライパンは空です。")
        cam.hold(400)
        _model_history(page, "undo")
        assert "meal" not in named("お皿") and named("ご飯")["toss"] >= 3
        _model_history(page, "redo")
        expect(ahead).to_have_text("👉 🧺 食卓へ運ぶ")
        ahead.click()
        expect(status).to_contain_text("🧺 持ってきました")
        assert place("お皿")[2] == pytest.approx(.38) and {name: pose for name, pose in signs().items() if name != "🍽️ お皿"} == home
        page.wait_for_function("document.querySelector('#model-view').data.some(d => d.name === '🍽️')")
        # 🪑 over the sofa's back nothing holds it, on the desk it stands, and the desk takes it along
        was = place("お皿")
        carry(2.8, was[:2], (was[0], -1.8), (-.2, -2.3))
        expect(status).to_contain_text("そこには乗りません")
        assert place("お皿") == was
        desk = place("机")
        carry(2.8, was[:2], (.2, .5), (.9, 2), (desk[0] - .35, desk[1]))
        expect(status).to_contain_text("🪑 上に置きました")
        up = place("お皿")
        assert up[2] == pytest.approx(.72) and up[0] == pytest.approx(desk[0] - .35, abs=.1)
        say("机を左に0.5")
        assert place("お皿")[0] == pytest.approx(up[0] - .5, abs=.002) and place("お皿")[2] == up[2]
        # 😋 a touch is a bite
        carry(2.8, place("お皿")[:2], tap=True)
        assert named("お皿")["left"] == 2
        ahead.click()
        say("料理を食べる")
        expect(status).to_contain_text("ごちそうさまでした")
        assert "meal" not in named("お皿")
        expect(ahead).to_have_text("👉 🥊 腹ごなしに打つ")
        ahead.click()
        expect(page.locator("#model-gym")).to_be_visible()
        page.locator("#model-punch").click()
        ahead.click()
        expect(status).to_contain_text("前に離れた時のまま")
        expect(ahead).to_have_text("👉 🧽 お皿を台所へ")
        kept = workspace_record(page)
        page.reload()
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        assert workspace_record(page) == kept
        # 🧺 what is selected goes through any door, when it is small enough
        ahead.click()
        assert "meal" not in named("お皿") and len(signs()) == 12
        page.locator("#model-along").click()
        page.locator("#model-furnish").click()
        expect(page.locator("#model-along")).to_have_attribute("aria-pressed", "false")
        assert "🍽️ お皿" in signs()
        _model_history(page, "undo")
        assert len(signs()) == 12 and page.locator("#model-kitchen").is_visible()
        page.locator("#model-kitchen-set").click()   # the place that is shown is furnished anew
        expect(status).to_contain_text("🍳 👉 の順に料理します")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-places-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width, motion", [(390, "no-preference"), (1280, "reduce")])
def test_model_studio_a_bag_is_struck(molecule_chromium, width, motion):
    """🥊 A hanging bag: a quick stroke (a finger at 390, a mouse at 1280) is a blow, a quicker one a stronger one, and it swings in the 3D view and comes back to where it
    hangs; the desk itself does not change. Where motion is reduced only the number is shown. A button strikes too, and a round counts and ends.
    Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-bag-<width>-<UTC>.gif."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch, reduced_motion=motion) as context:
        page = context.new_page()
        errors = []
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        status, view, blows, timed = (page.locator("#model-" + name) for name in ("status", "view", "blows", "round"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        expect(page.locator("#model-gym")).to_be_hidden()
        page.locator("#model-gym-set").click()
        expect(status).to_contain_text("周りに人や物がないか")
        kept = workspace_record(page)
        cam = gif_recorder.GifCamera(page)
        # the widest the bag's foot has been from where it hangs, over every drawing
        page.wait_for_function("document.querySelector('#model-view').data[0].color !== undefined && document.querySelector('#model-view').data.filter(d => d.type === 'mesh3d').length === 1")
        foot = "el => { const d = el.data[0], n = d.z.reduce((low, z, at) => z < d.z[low] ? at : low, 0); return [d.x[n], d.y[n], d.z[n]]; }"
        home = view.evaluate(foot)

        def strike(ms):
            view.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'instant'})")
            page.wait_for_timeout(200)
            x, y = view.evaluate(SEEN_JS, [0, .4])
            view.evaluate(FLICK_JS, [x, y, 48, 0, ms, "touch" if touch else "mouse"])
            text = blows.inner_text()
            assert "強さ" in text, text
            return int(text.split("強さ")[1])

        weak = strike(20)
        far = 0
        for _ in range(12):
            far = max(far, math.dist(home, view.evaluate(foot)))
            cam.snap()
            page.wait_for_timeout(60)
        assert (far > .05) == (motion == "no-preference"), far
        assert workspace_record(page) == kept   # only drawn
        strong = strike(5)
        assert 0 < weak < strong <= 100
        cam.hold(400)
        if motion == "no-preference":
            page.wait_for_function("home => { const d = document.querySelector('#model-view').data[0]; return Math.max(...d.x) < .2 && Math.max(...d.y) < .2 && Math.min(...d.x) > -.2; }", arg=home, timeout=20000)
        timed.click()
        expect(timed).to_have_attribute("aria-pressed", "true")
        expect(blows).to_contain_text("のこり")
        for n in range(1, 4):
            page.locator("#model-punch").click()
            expect(blows).to_contain_text(f"{n}回")
            page.wait_for_timeout(200)
        timed.click()
        expect(blows).to_have_text("🏁 3回　合計 180　最大 60")
        assert workspace_record(page) == kept
        timed.click();page.locator("#model-punch").click()
        assert page.evaluate("""()=>{const round=document.querySelector("#model-round");document.dispatchEvent(new CustomEvent("ui-view-loading",{detail:{name:"home"}}));return round.getAttribute("aria-pressed")==="false"}""")
        expect(blows).to_have_text("")
        page.wait_for_timeout(500);expect(blows).to_have_text("");assert workspace_record(page)==kept
        # The synthetic loading signal above deliberately tests cancellation, but has no corresponding
        # ready signal. A real view exit and return is what reactivates the common history controls.
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current==='home'")
        expect(_history_action(page, "undo")).to_be_disabled()
        page.evaluate("location.hash='model-studio'")
        page.wait_for_function("uiViews.current==='model-studio'")
        expect(blows).to_have_text("")
        assert workspace_record(page)==kept
        _model_history(page, "undo")
        expect(page.locator("#model-gym")).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-bag-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_tools_are_dialled_and_remember(molecule_chromium, width):
    """☎️ The phone and the safe are solids that carry the shared rotary dial: a hole turned to the stopper and let go enters its symbol in the object
    (a finger at 390, a mouse at 1280; the 0 travels 270°), let go early it enters nothing, and ↩️, a reload and the other tool keep each its own.
    Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-dial-<width>-<UTC>.gif."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch) as context:
        page = context.new_page()
        errors, asked = [], []
        events = [dict(type="viewport", width=page.viewport_size["width"])]
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        status, pose = page.locator("#model-status"), page.locator("#model-pose-summary")
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        page.on("request", lambda request: asked.append(request.url))
        cdp, cam = context.new_cdp_session(page) if touch else None, gif_recorder.GifCamera(page)
        phone, safe = page.locator('#model-rotary-panel [data-dial="1234567890"]'), page.locator('#model-rotary-panel [data-dial="ABCDEF"]')
        page.locator("#model-workspace-box [data-tool='0']").click()
        expect(phone).to_be_visible()
        expect(safe).to_be_hidden()
        for symbol, shown in (("1", "1"), ("0", "10")):
            before = phone.locator("[data-rotary-value]").input_value()
            reached = turn_dial(page, phone, symbol, cdp=cdp, cam=cam, observe_stopper=True)
            expect(pose).to_contain_text(f"☎️ 黒電話「{shown}」")
            value = phone.locator("[data-rotary-value]").input_value()
            assert value == shown and reached
            events.append(dict(type="dial", symbol=symbol, at_stopper=reached, committed=value != before))
        before = phone.locator("[data-rotary-value]").input_value()
        reached = turn_dial(page, phone, "5", part=.5, cdp=cdp, cam=cam, observe_stopper=True)
        expect(pose).to_contain_text("☎️ 黒電話「10」")
        value = phone.locator("[data-rotary-value]").input_value()
        assert value == before and not reached
        events.append(dict(type="dial", symbol="5", at_stopper=reached, committed=value != before))
        _model_history(page, "undo")
        expect(pose).to_contain_text("☎️ 黒電話「1」")
        expect(phone.locator("[data-rotary-value]")).to_have_value("1")
        phone.locator("[data-rotary-value]").fill("119")                           # ⌨️ the exact way in changes the same object
        expect(pose).to_contain_text("☎️ 黒電話「119」")
        phone.locator("[data-rotary-backspace]").click()
        expect(pose).to_contain_text("☎️ 黒電話「11」")
        page.locator("#model-cmd").fill("金庫")
        page.locator("#model-cmd-run").click()
        expect(safe).to_be_visible()
        expect(phone).to_be_hidden()
        before = safe.locator("[data-rotary-value]").input_value()
        reached = turn_dial(page, safe, "C", cdp=cdp, cam=cam, observe_stopper=True)
        expect(pose).to_contain_text("🔐 金庫「C」")
        value = safe.locator("[data-rotary-value]").input_value()
        assert value == "C" and reached
        events.append(dict(type="dial", symbol="C", at_stopper=reached, committed=value != before))
        assert not check_workspace_ops(events, require=("viewport", "dial")), events
        page.reload()
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        expect(pose).to_contain_text("🔐 金庫「C」")
        expect(safe.locator("[data-rotary-value]")).to_have_value("C")
        page.locator("#model-stage [data-model-obj='obj-2']").focus()
        page.keyboard.press("Enter")
        expect(pose).to_contain_text("☎️ 黒電話「11」")
        expect(phone.locator("[data-rotary-value]")).to_have_value("11")
        assert page.locator("#model-view").evaluate("el => el.data.filter(d => d.type === 'mesh3d').length") == 3
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert all(url.startswith((origin, "blob:", "data:")) or "pyodide" in url for url in asked), asked   # nothing is dialled
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-dial-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the actual 3D view and camera adapter")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_virtual_bell_held_touch_mouse_and_camera(molecule_chromium, width):
    """Actual 3D view and canonical hand adapters; stub only the audio output boundary and camera detector input."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width":width,"height":844},has_touch=touch,is_mobile=touch) as context:
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.route("**/pyodide*",lambda route:route.abort())
        page.route("**/vendor/hand-landmarker/vision_bundle.mjs",lambda route:route.fulfill(content_type="text/javascript",body=FINDER_JS))
        page.add_init_script(f"({AIR_JS})()")
        page.goto(f"{origin}/tools/#model-studio")
        view,status,bell_sound,bell_status=(page.locator("#model-"+name) for name in ("view","status","bell-sound","bell-status"))
        expect(status).to_have_text("✅ 描画しました。",timeout=30000)
        # Leave Sfx scheduling to its existing tests. Observe only consumer calls, independent of a runner's sound device.
        page.evaluate("""async()=>{const {Sfx}=await import('./vendor/pswb/js/sfx.js');
          window.bellTest={ready:0,tones:[],disposed:0};
          Sfx.prototype.ready=async function(){this.bellTestOn=true;bellTest.ready++;return true};
          Object.defineProperty(Sfx.prototype,'live',{configurable:true,get(){return !!this.bellTestOn}});
          Sfx.prototype.tone=function(opts){if(this.bellTestOn)bellTest.tones.push(opts)};
          Sfx.prototype.dispose=async function(){if(this.bellTestOn)bellTest.disposed++;this.bellTestOn=false};
        }""")
        page.locator('#model-workspace-box [data-tool="2"]').click()
        expect(status).to_contain_text("鈴を置きました")
        assert page.evaluate("bellTest.ready")==0 and page.evaluate("air.asked.length")==0
        bell=next(o for o in workspace_record(page)["objects"] if o.get("kind")=="bell");shape=bell["shape"]
        cdp=context.new_cdp_session(page)
        def seen():
            view.scroll_into_view_if_needed()
            page.wait_for_timeout(150)
            return view.evaluate("""el=>{const s=el._fullLayout.scene._scene,c=s.glplot.cameraParams,b=s.container.getBoundingClientRect(),d=el.data.filter(d=>d.type==='mesh3d')[1],mean=a=>a.reduce((x,y)=>x+y,0)/a.length;let q=[mean(d.x),mean(d.y),mean(d.z)].map((v,i)=>v*s.dataScale[i]).concat(1);for(const m of [c.model,c.view,c.projection])q=[0,1,2,3].map(r=>m[r]*q[0]+m[4+r]*q[1]+m[8+r]*q[2]+m[12+r]*q[3]);return [b.x+(q[0]/q[3]+1)*b.width/2,b.y+(1-q[1]/q[3])*b.height/2,Math.min(b.width,b.height)]}""")
        def act(kind,x=None,y=None,stamp=None):
            if stamp is not None:
                if touch:
                    cdp.send("Input.dispatchTouchEvent",{"type":{"down":"touchStart","move":"touchMove","up":"touchEnd"}[kind],"touchPoints":[] if kind=="up" else [{"x":x,"y":y,"id":0}],"timestamp":stamp})
                else:
                    if kind=="down":
                        cdp.send("Input.dispatchMouseEvent",{"type":"mouseMoved","x":x,"y":y,"button":"none","buttons":0,"timestamp":stamp-.001})
                    cdp.send("Input.dispatchMouseEvent",{"type":{"down":"mousePressed","move":"mouseMoved","up":"mouseReleased"}[kind],
                        "x":x,"y":y,"button":"none" if kind=="move" else "left","buttons":0 if kind=="up" else 1,"clickCount":1,"timestamp":stamp})
            elif touch:
                cdp.send("Input.dispatchTouchEvent",{"type":{"down":"touchStart","move":"touchMove","up":"touchEnd","cancel":"touchCancel"}[kind],"touchPoints":[] if kind in ("up","cancel") else [{"x":x,"y":y,"id":0}]})
            elif kind=="down":
                page.mouse.move(x,y);page.mouse.down()
            elif kind=="move":page.mouse.move(x,y)
            elif kind=="up":page.mouse.up()
            else:
                page.evaluate("document.querySelector('#model-view').dispatchEvent(new PointerEvent('pointercancel',{bubbles:true}))");page.mouse.up()
        def shake():
            x,y,size=seen();bounds=view.bounding_box();a=.12*size*(-1 if x>bounds['x']+bounds['width']/2 else 1)
            # Real trusted input with explicit sampling time: runner scheduling pauses are
            # not hand-motion pauses. Keep the authored motion and detector thresholds fixed.
            view.evaluate("""el=>{el._bellPointerTrace=[];if(!el._bellPointerObserve){el._bellPointerObserve=e=>{
                if(e.isTrusted&&(e.type!=='pointermove'||e.buttons))el._bellPointerTrace.push([e.type,e.timeStamp,e.pointerType]);
            };for(const type of ['pointerdown','pointermove','pointerup'])el.addEventListener(type,el._bellPointerObserve,true);}}""")
            stamp=time.time()
            act("down",x,y,stamp)
            for n,dx in enumerate((a/3,a*2/3,a,a*2/3,a/3,0),1):
                act("move",x+dx,y,stamp+n*.024);page.wait_for_timeout(24)
            page.wait_for_timeout(180);act("up",x,y,stamp+.324)
            trace=view.evaluate("el=>el._bellPointerTrace")
            assert [row[0] for row in trace]==["pointerdown"]+["pointermove"]*6+["pointerup"],trace
            assert all(row[2]==("touch" if touch else "mouse") for row in trace),trace
            assert all(abs(row[1]-trace[0][1]-delta)<=1 for row,delta in zip(trace,(0,24,48,72,96,120,144,324),strict=True)),trace
        shake()
        assert page.evaluate("bellTest.tones.length")==0
        bell_sound.click();expect(bell_sound).to_have_attribute("aria-pressed","true")
        assert page.evaluate("bellTest.ready")==1
        # A small noisy excursion and a later cancelled one-way move do not sound.
        x,y,size=seen();act("down",x,y)
        for dx in (2,-2,2,-2,0):act("move",x+dx,y);page.wait_for_timeout(20)
        act("up");assert page.evaluate("bellTest.tones.length")==0
        x,y,size=seen();bounds=view.bounding_box();direction=-1 if x>bounds["x"]+bounds["width"]/2 else 1;act("down",x,y);act("move",x+direction*.12*size,y);act("cancel")
        assert page.evaluate("bellTest.tones.length")==0
        shake();expect(bell_status).to_have_text("🔔 鳴りました。")
        assert page.evaluate("bellTest.tones.length")==3
        assert page.evaluate("bellTest.tones.map(x=>[x.f,x.dur,x.vol])")==[[710,.52,.08],[1180,.36,.055],[1775,.23,.03]]
        # Same actual boundHand, now driven by the existing synthetic camera fixture.
        press=page.locator("#model-air-press")
        press.click();expect(press).to_have_text("🔴 手を見ています（押すと止まる）",timeout=30000)
        expect(press).to_have_attribute("aria-pressed","true")
        assert page.evaluate("air.asked.length")==1
        x,y,size=seen();bounds=view.bounding_box();start=((x-bounds["x"])/bounds["width"],(y-bounds["y"])/bounds["height"])
        goal=(start[0]+(-1 if start[0]>.5 else 1)*.14*size/bounds["width"],start[1])
        def palm(at,shut):
            page.evaluate("hands=>{palm=hands}",[{"x":(at[0]-.5)*.7+.5,"y":(at[1]-.5)*.7+.5,"side":"Left","shut":shut}])
            count=page.evaluate("finder.times.length")
            page.wait_for_function("n=>finder.times.length>=n+3",arg=count)
        palm(start,False);palm(start,True)
        expect(page.locator("#model-bell-ring")).to_be_disabled()
        palm(goal,True);palm(start,True)
        assert page.evaluate("bellTest.tones.length")==6
        palm(goal,False);assert page.evaluate("bellTest.tones.length")==6
        # Loss during a new held one-way excursion cancels; nothing rings on loss.
        palm(start,False);palm(start,True);palm(goal,True)
        expect(page.locator("#model-bell-ring")).to_be_disabled()
        page.evaluate("palm=[]");page.wait_for_timeout(600)
        assert page.evaluate("bellTest.tones.length")==6
        expect(page.locator("#model-bell-ring")).to_be_enabled()
        press.click();expect(press).to_have_attribute("aria-pressed","false")
        assert page.evaluate("air.tracks.every(t=>t.readyState==='ended')")
        bell_sound.click();expect(bell_sound).to_have_attribute("aria-pressed","false")
        shake();assert page.evaluate("bellTest.tones.length")==6
        assert page.evaluate("bellTest.disposed")==1
        saved=next(o for o in workspace_record(page)["objects"] if o["id"]==bell["id"])
        assert saved["shape"]==shape and saved["kind"]=="bell"
        assert not any(k in saved for k in ("audio","bellArmed","motion","ringCount"))
        # View exit stops even an armed session, and reopening retains only the tool/shape.
        bell_sound.click();expect(bell_sound).to_have_attribute("aria-pressed","true")
        page.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))")
        expect(bell_sound).to_have_attribute("aria-pressed","false");assert page.evaluate("bellTest.disposed")==2
        page.evaluate("delete document.hidden")
        bell_sound.click();expect(bell_sound).to_have_attribute("aria-pressed","true")
        page.evaluate("location.hash='molecule'");page.wait_for_function("bellTest.disposed===3")
        page.evaluate("location.hash='model-studio'");expect(bell_sound).to_have_attribute("aria-pressed","false")
        page.reload();expect(status).to_have_text("✅ 描画しました。",timeout=30000)
        expect(bell_sound).to_have_attribute("aria-pressed","false")
        restored=next(o for o in workspace_record(page)["objects"] if o["id"]==bell["id"])
        assert restored["shape"]==shape and restored["kind"]=="bell"
        assert not errors,errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the actual 3D view")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_virtual_bell_rings_once_without_gesture(molecule_chromium, width):
    """Native keyboard and tap/click alternative. No camera, drag, held object, or new audio clock."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch) as context:
        page = context.new_page()
        errors, camera_requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: camera_requests.append(request.url) if "hand-landmarker" in request.url else None)
        page.route("**/pyodide*", lambda route: route.abort())
        page.add_init_script(f"({AIR_JS})()")
        page.goto(f"{origin}/tools/#model-studio")
        status = page.locator("#model-status")
        sound, ring, out = (page.locator("#model-" + name) for name in ("bell-sound", "bell-ring", "bell-status"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        page.evaluate("""async()=>{const {Sfx}=await import('./vendor/pswb/js/sfx.js');
          window.bellTest={ready:0,tones:[],disposed:0,unavailable:false};
          Sfx.prototype.ready=async function(){this.bellTestOn=true;bellTest.ready++;return true};
          Object.defineProperty(Sfx.prototype,'live',{configurable:true,get(){return !!this.bellTestOn&&!bellTest.unavailable}});
          Sfx.prototype.tone=function(opts){if(this.bellTestOn&&!bellTest.unavailable)bellTest.tones.push(opts)};
          Sfx.prototype.dispose=async function(){if(this.bellTestOn)bellTest.disposed++;this.bellTestOn=false};
        }""")
        expect(ring).to_have_text("🔔 鈴を一度鳴らす")
        expect(ring).to_be_disabled()
        def force_ring():
            ring.evaluate("el=>el.dispatchEvent(new MouseEvent('click',{bubbles:true}))")
        def counts(tones, ready):
            assert page.evaluate("[bellTest.tones.length,bellTest.ready,air.asked.length]") == [tones,ready,0]
            assert not camera_requests
        force_ring(); counts(0,0)
        # Explicit enable alone cannot ring, including when no bell exists.
        sound.focus(); page.keyboard.press("Enter")
        expect(sound).to_have_attribute("aria-pressed", "true")
        expect(out).to_have_text("音をオンにしました。🔔 バーチャル鈴を置くと鳴らせます。")
        expect(ring).to_be_disabled(); force_ring(); counts(0,1)
        sound.focus(); page.keyboard.press("Space")
        expect(sound).to_have_attribute("aria-pressed", "false")
        page.locator('#model-workspace-box [data-tool="2"]').click()
        expect(status).to_contain_text("鈴を置きました")
        expect(ring).to_be_disabled(); force_ring(); counts(0,1)
        sound.focus(); page.keyboard.press("Enter")
        expect(sound).to_have_attribute("aria-pressed", "true")
        expect(out).to_have_text("音をオンにしました。")
        expect(ring).to_be_enabled()
        original = workspace_record(page)
        page.locator("#model-stow").click()
        expect(ring).to_be_disabled()
        expect(out).to_have_text("音をオンにしました。🔔 バーチャル鈴を置くと鳴らせます。")
        page.locator("#model-recall").click()
        expect(ring).to_be_enabled()
        expect(out).to_have_text("音をオンにしました。")
        ring.focus(); expect(ring).to_be_focused()
        page.keyboard.press("Enter"); counts(3,2)
        expect(out).to_have_text("🔔 鳴りました。")
        page.keyboard.press("Space"); counts(6,2)
        (ring.tap if touch else ring.click)(); counts(9,2)
        assert workspace_record(page) == original
        assert page.evaluate("bellTest.tones.map(x=>[x.f,x.dur,x.vol])") == [[710,.52,.08],[1180,.36,.055],[1775,.23,.03]] * 3
        # Parking the only bell disables the manual ring, even though sound remains armed.
        page.locator("#model-stow").click()
        expect(ring).to_be_disabled(); force_ring(); counts(9,2)
        page.locator("#model-recall").click()
        expect(ring).to_be_enabled(); assert workspace_record(page)["objects"] == original["objects"]
        # A lost sound context cannot issue a later tone or silently rearm.
        page.evaluate("bellTest.unavailable=true")
        force_ring(); expect(ring).to_be_disabled(); counts(9,2)
        page.evaluate("bellTest.unavailable=false")
        sound.click(); expect(sound).to_have_attribute("aria-pressed","false")
        sound.click(); expect(ring).to_be_enabled(); counts(9,3)
        page.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))")
        expect(ring).to_be_disabled(); force_ring(); counts(9,3)
        page.evaluate("delete document.hidden")
        expect(ring).to_be_disabled()
        sound.click(); expect(ring).to_be_enabled(); counts(9,4)
        page.evaluate("location.hash='molecule'")
        page.wait_for_function("uiViews.current==='molecule'")
        page.evaluate("location.hash='model-studio'")
        page.wait_for_function("uiViews.current==='model-studio'")
        expect(ring).to_be_disabled()
        force_ring(); counts(9,4)
        # The room is the same workspace: adding/arming a bell does not change furniture, walls, or grid.
        page.locator("#model-furnish").click()
        expect(status).to_contain_text("家具を並べました")
        room = workspace_record(page)
        assert room["room"] == {"half":2.8,"unit":"m"} and len(room["objects"]) == 8
        assert all("paint" in obj and "kind" not in obj for obj in room["objects"])
        page.locator("#model-grid").click()
        expect(page.locator("#model-grid")).to_have_attribute("aria-pressed","true")
        page.locator('#model-workspace-box [data-tool="2"]').click()
        expect(status).to_contain_text("鈴を置きました")
        with_bell = workspace_record(page)
        bell = with_bell["objects"][-1]
        assert bell["kind"] == "bell" and bell["pose"]["scale"] == .1
        assert with_bell["room"] == room["room"] and with_bell["grid"] is True
        assert with_bell["objects"][:-1] == room["objects"]
        expect(ring).to_be_disabled()
        sound.click(); expect(ring).to_be_enabled()
        (ring.tap if touch else ring.click)(); counts(12,5)
        assert workspace_record(page) == with_bell
        page.locator("#model-add-obj").click()
        copied = workspace_record(page)
        assert copied["objects"][-1]["kind"] == "bell" and copied["objects"][-1]["shape"] == bell["shape"]
        assert copied["room"] == room["room"] and copied["grid"] is True
        assert copied["objects"][:8] == room["objects"]
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the actual 3D view")
def test_model_studio_virtual_bell_audio_unavailable_is_safe(molecule_chromium):
    origin=os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width":390,"height":844}) as context:
        page=context.new_page()
        page.add_init_script("Object.defineProperty(window,'AudioContext',{value:undefined,configurable:true});Object.defineProperty(window,'webkitAudioContext',{value:undefined,configurable:true});")
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.route("**/pyodide*",lambda route:route.abort())
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。",timeout=30000)
        page.locator('#model-workspace-box [data-tool="2"]').click()
        page.locator("#model-bell-sound").click()
        expect(page.locator("#model-bell-sound")).to_have_attribute("aria-pressed","false")
        expect(page.locator("#model-bell-status")).to_have_text("音声出力を開始できませんでした。")
        expect(page.locator("#model-bell-ring")).to_be_disabled()
        page.locator('#model-workspace-box [data-tool="2"]').click()
        assert any(o.get("kind")=="bell" for o in workspace_record(page)["objects"])
        assert not errors,errors

ROOM_JS = """({viewer}) => {
    // The viewer is the system's: where the test has one, its link is caught at the press and what it holds is kept.
    const supports = DOMTokenList.prototype.supports;
    DOMTokenList.prototype.supports = function (token) { return token === "ar" ? viewer : supports.call(this, token); };
    window.opened = [];
    document.addEventListener("click", event => {
        const link = event.target.closest?.('a[rel="ar"]');
        if (!link || !viewer || event.defaultPrevented) return;
        event.preventDefault();
        opened.push(fetch(link.href).then(async got => ({type: got.headers.get("content-type"), name: link.download, only: link.children.length === 1 && link.firstElementChild.tagName === "IMG" && link.childNodes.length === 1,
            bytes: Array.from(new Uint8Array(await got.arrayBuffer()))})));
    });
    document.addEventListener("ui-toon", event => {   // the exporter itself answers, outside the page: no Python room has to start here
        if (event.detail.op !== "mesh-export") return;
        event.preventDefault(); event.stopImmediatePropagation();
        writeMesh(event.detail.input).then(event.detail.resolve, event.detail.reject);
    }, true);
}"""


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with actual model view")
@pytest.mark.parametrize("width,theme", [(width, theme) for width in (320, 390, 1280) for theme in ("github-like", "terminal")])
def test_model_studio_primary_work_area_and_shared_panels(molecule_chromium, width, theme):
    """The same live model and floor precede optional input, with no hidden or duplicated operation."""
    origin = os.environ["STUDIO_ORIGIN"]
    height = 640 if width == 320 else 844 if width == 390 else 848
    with molecule_chromium.new_context(viewport={"width": width, "height": height}, has_touch=width < 500) as context:
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: requests.append(request.url))
        page.route("**/pyodide*", lambda route: route.abort())
        page.goto(f"{origin}/tools/#model-studio")
        root = page.locator("#model-design-panel")
        view, floor, editor = (page.locator("#model-" + name) for name in ("view", "stage", "source"))
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator(":scope > summary").click()
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        page.evaluate("window.scrollTo(0,0)")
        expect(root).to_have_attribute("data-ui-design", "standard")
        ids = ["view", "stage", "actions", "source", "board", "interaction-title", "voice", "air", "room"]
        for name in ids:
            expect(root.locator("#model-" + name)).to_have_count(1)
        assert root.evaluate("""(el,ids)=>ids.every((key,i)=>!i ||
          (el.querySelector('#model-'+ids[i-1]).compareDocumentPosition(el.querySelector('#model-'+key)) & Node.DOCUMENT_POSITION_FOLLOWING))""", ids)
        plot, pad = view.bounding_box(), floor.bounding_box()
        assert plot and pad and plot["height"] >= 240 and pad["width"] >= 240
        assert 0 <= pad["y"] - (plot["y"] + plot["height"]) <= 112, (plot,pad)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        if width < 500:
            # On a shorter 320x640 phone the common header need not shrink the
            # usable 3D surface: explicit scroll must expose the whole model.
            view.scroll_into_view_if_needed()
            plot = view.bounding_box()
            footer = page.locator(".ui-door-foot").bounding_box()
            assert plot and footer and plot["y"] >= 0 and plot["y"] + plot["height"] <= footer["y"] + 2, (plot,footer)
        else:
            source_box = root.locator('[data-ui-design-region="source"]').bounding_box()
            assert plot["width"] > source_box["width"] * 1.2
        assert root.locator("#model-workspace-box.ui-panel").count() == 1
        assert root.locator('[data-ui-design-region="source"].ui-panel').count() == 1
        assert root.locator("#model-workspace-box .ui-model-ws-actions .ui-button:visible").evaluate_all(
            "es=>es.every(el=>el.getBoundingClientRect().height>=44)")
        expect(root.locator("#model-air small").first).to_contain_text("保存・送信しません")
        expect(root.locator("#model-air-press")).to_have_attribute("aria-pressed", "false")
        assert not any("hand-landmarker" in url for url in requests)
        # The shared workshop contents menu, not a second navigation widget.
        spots = page.locator('#tools-chrome [data-menu="spots"]')
        spots.locator(":scope > summary").click()
        for heading in ("model-workspace-title", "model-editor-title", "model-board-title", "model-interaction-title"):
            expect(spots.locator(f'a[data-head="{heading}"]')).to_have_count(1)
        spots.locator('a[data-head="model-interaction-title"]').click()
        page.wait_for_function("uiViews.current==='model-studio'")
        assert root.locator("#model-interaction-title").evaluate("el=>el.getBoundingClientRect().top<innerHeight")
        assert not any("hand-landmarker" in url for url in requests)
        before = workspace_record(page)
        page.evaluate("""() => {const view=document.querySelector('#model-view');
          window.modelPrimaryNodes=[view,document.querySelector('#model-stage'),document.querySelector('#model-source')]}""")
        page.locator("#model-furnish").click()
        expect(page.locator("#model-status")).to_contain_text("家具を並べました")
        assert len(workspace_record(page)["objects"]) == 8
        _model_history(page, "undo")
        assert workspace_record(page) == before
        _model_history(page, "redo")
        assert len(workspace_record(page)["objects"]) == 8
        assert page.evaluate("""() => {const view=document.querySelector('#model-view');
          return !!view.querySelector('canvas')&&[view,document.querySelector('#model-stage'),document.querySelector('#model-source')]
            .every((node,i)=>node===window.modelPrimaryNodes[i])}""")
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width, viewer", [(390, True), (1280, False)])
def test_model_studio_places_the_floor_in_the_room(molecule_chromium, width, viewer):
    """🕶️ The objects on the floor leave as one USDZ, where they stand: into the AR viewer where the browser has one (stood in for here), else as a file.
    What is put away stays behind, no camera is asked for, and the workspace is as it was."""
    write = runpy.run_path(str(Path(__file__).resolve().parents[1] / "vendor/aoi_mesh3d.py"))["mesh3d_export_payload"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=viewer, is_mobile=viewer, accept_downloads=True) as context:
        page = context.new_page()
        errors, asked = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/pyodide*", lambda route: route.abort())
        page.expose_function("writeMesh", lambda ask: asked.append(ask) or write(ask["mesh"], ask["format"], ask["unit"], ask["ground"], ask["name"], ask["fit"]))
        page.add_init_script(f"({ROOM_JS})({json.dumps({'viewer': viewer})})")
        page.add_init_script("window.cameras = 0; if (navigator.mediaDevices) navigator.mediaDevices.getUserMedia = async () => { cameras++; throw Error('camera'); };")
        page.goto(f"{os.environ['STUDIO_ORIGIN']}/tools/#model-studio")
        status, press, link = page.locator("#model-status"), page.locator("#model-room"), page.locator("#model-room-link")
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        expect(press).to_have_text("🕶️ 部屋に置く" if viewer else "💾 部屋に置くファイル（USDZ）")
        expect(link).to_be_hidden()
        mask=page.locator("#model-room-mask")
        if viewer:
            expect(mask).to_have_attribute("aria-pressed", "true")
            press.click();expect(status).to_contain_text("仮想表示")
            assert not asked and page.evaluate("opened.length===0")
        else:expect(mask).to_be_hidden()

        def tell(text):
            page.locator("#model-cmd").fill(text)
            page.locator("#model-cmd-run").click()

        def room():
            """The package that left, and the box of each object in it, in metres."""
            if viewer:
                before = page.evaluate("opened.length")
                expect(mask).to_have_attribute("aria-pressed", "true")
                mask.click();expect(mask).to_have_attribute("aria-pressed", "false")
                press.click()
                page.wait_for_function("count => opened.length > count", arg=before)
                got = page.evaluate("opened.at(-1)")
                assert (got["type"], got["name"], got["only"]) == ("model/vnd.usdz+zip", "workspace.usdz", True)
                expect(status).to_contain_text("✅ できました。")
                expect(link).to_be_visible()
                expect(mask).to_have_attribute("aria-pressed", "true")
                link.click();assert page.evaluate("opened.length") == before + 1
                expect(status).to_contain_text("仮想表示")
                raw = bytes(got["bytes"])
            else:
                with page.expect_download() as saved:
                    press.click()
                assert saved.value.suggested_filename == "workspace.usdz"
                expect(status).to_have_text("✅ 出ている物を1つのファイル（USDZ）にしました。")
                raw = Path(saved.value.path()).read_bytes()
            layer = zipfile.ZipFile(io.BytesIO(raw)).read("workspace.usda").decode()
            return [[float(value) for value in re.findall(r"-?\d[\d.e-]*", row)] for row in re.findall(r"extent = \[(.*)\]", layer)]

        tell("複製")
        tell("右に3")
        expect(status).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
        before = workspace_record(page)
        two = room()
        assert len(two) == 2 and workspace_record(page) == before
        assert all(abs(box[1]) < 1e-6 for box in two)   # on the floor
        assert max(max(b[axis + 3] for b in two) - min(b[axis] for b in two) for axis in range(3)) == pytest.approx(0.4, abs=1e-4)
        page.locator("#model-room-size").select_option("0")
        if viewer:
            expect(link).to_be_hidden()   # the one made before no longer fits
        page.locator("#model-unit").select_option("cm")
        real = room()
        assert [round(box[axis + 3] - box[axis], 5) for box in real for axis in range(3)] == [0.02, 0.015, 0.02] * 2
        tell("しまって")
        expect(status).to_contain_text("✅ 退避しました")
        expect(link).to_be_hidden()
        assert len(room()) == 1
        tell("全部しまって")
        press.click()
        expect(status).to_have_text("表示中の物体がありません。")
        assert len(asked) == 3 and page.evaluate("cameras") == 0
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert not errors, errors


# 🕶️ A stand-in for the system's AR: a phone held over a table. The page's own code, Three.js and WebGL run as they are; only the device is made up, and no camera exists.
AR_JS = """() => {
    const look = (from, to) => {   // a pose at ``from`` whose -Z points to ``to``
        const unit = v => v.map(n => n / Math.hypot(...v)), cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
        const z = unit(from.map((n, a) => n - to[a])), x = unit(cross([0, 1, 0], z)), y = cross(z, x);
        return new Float32Array([...x, 0, ...y, 0, ...z, 0, ...from, 1]);
    };
    const table = [0, .7, -.8], flat = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, ...table, 1]), fingers = {};
    const at = matrix => ({transform: {matrix}}), near = .1, far = 1000, f = 1 / Math.tan(.5);
    window.ar = {asked: [], cameras: 0, fail: false, delay: false, releaseRequest: null, eye: look([0, 1.4, 0], table), table, session: null,
        stand(from) { this.eye = look(from, table); },
        press(name, to) { const source = fingers[name] = {targetRayMode: "screen", handedness: "none", profiles: [], targetRaySpace: {matrix: null}}; this.point(name, to); this.tell("selectstart", source); },
        point(name, to) { fingers[name].targetRaySpace.matrix = look([...this.eye.slice(12, 15)], to); },
        release(name) { this.tell("select", fingers[name]); this.tell("selectend", fingers[name]); delete fingers[name]; },
        lose(name) { this.session.dispatchEvent(Object.assign(new Event("inputsourceschange"), {added: [], removed: [fingers[name]]})); delete fingers[name]; },
        tell(kind, inputSource) { this.session.dispatchEvent(Object.assign(new Event(kind), {frame, inputSource})); }};
    const frame = {getViewerPose: () => ({...at(ar.eye), views: [{eye: "none", ...at(ar.eye), projectionMatrix: new Float32Array([f * innerHeight / innerWidth, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0])}]}),
        getPose: space => at(space.matrix), getHitTestResults: () => [{getPose: () => at(flat)}]};
    const begin = async (mode, options) => {
        ar.asked.push([mode, options.optionalFeatures, Object.keys(options).sort()]);
        if(ar.fail)throw Error("synthetic AR refusal");
        if(ar.delay)await new Promise(resolve=>ar.releaseRequest=resolve);
        const box = options.domOverlay.root;
        box.style.cssText = "position:fixed;inset:0;z-index:2147483647;pointer-events:none"; for (const part of box.children) part.style.pointerEvents = "auto";
        new MutationObserver(() => { for (const part of box.children) part.style.pointerEvents = "auto"; }).observe(box, {childList: true});
        return ar.session = Object.assign(new EventTarget(), {enabledFeatures: options.optionalFeatures, environmentBlendMode: "alpha-blend", visibilityState: "visible", renderState: {}, inputSources: [],
            updateRenderState(state) { Object.assign(this.renderState, state); }, requestReferenceSpace: async kind => ({kind}), requestHitTestSource: async () => ({}),
            requestAnimationFrame: run => requestAnimationFrame(time => run(time, frame)), cancelAnimationFrame: id => cancelAnimationFrame(id),
            async end() { this.ended=true; box.style.cssText = ""; document.querySelector("#ar-canvas")?.remove(); this.dispatchEvent(new Event("end")); }});
    };
    Object.defineProperty(navigator, "xr", {configurable: true, value: {isSessionSupported: async mode => mode === "immersive-ar", requestSession: begin}});
    window.XRWebGLBinding = undefined;
    WebGL2RenderingContext.prototype.makeXRCompatible = async () => {};
    window.XRWebGLLayer = class {   // what the device would show: the page's own drawing, over nothing
        constructor(session, gl) { Object.assign(this, {framebuffer: null, framebufferWidth: innerWidth, framebufferHeight: innerHeight}); gl.canvas.id = "ar-canvas";
            gl.canvas.style.cssText = "position:fixed;inset:0;z-index:2147483646;background:#8a9a8c;pointer-events:none"; document.body.append(gl.canvas); }
        getViewport() { return {x: 0, y: 0, width: this.framebufferWidth, height: this.framebufferHeight}; }
    };
    if (navigator.mediaDevices) navigator.mediaDevices.getUserMedia = async () => { ar.cameras++; throw Error("camera"); };
}"""


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM and Three.js")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_objects_are_held_in_the_room(molecule_chromium, width):
    """🕶️ The workspace on a table in front of the viewer (a made-up AR device): placed with a tap, held, resized, put away past the edge and called back with the
    page's own buttons, a lost finger puts it back, and what was done is there on the page afterwards. Three.js comes with the press; no camera is asked for.
    Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-room-<width>-<UTC>.gif."""
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=width == 390, is_mobile=width == 390) as context:
        page = context.new_page()
        errors, modules = [], []
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: modules.append(request.url) if request.url.endswith("/vendor/three.mjs") else None)
        page.add_init_script(f"({AR_JS})()")
        page.goto(f"{os.environ['STUDIO_ORIGIN']}/tools/#model-studio")
        status, over, press = page.locator("#model-status"), page.locator("#model-room-over"), page.locator("#model-room")
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        expect(press).to_have_text("🕶️ 部屋に置く")
        expect(page.locator("#model-room-note")).to_contain_text("そのままつかんで動かします")
        shape = page.locator("#model-source").input_value()
        assert not modules
        mask=page.locator("#model-room-mask")
        expect(mask).to_have_attribute("aria-pressed", "true")
        press.click();expect(status).to_contain_text("仮想表示")
        assert page.evaluate("ar.asked.length===0 && ar.cameras===0") and not modules
        mask.evaluate("e=>e.click()");expect(mask).to_have_attribute("aria-pressed", "true")
        mask.click();expect(mask).to_have_attribute("aria-pressed", "false")
        press.evaluate("e=>e.click()");assert page.evaluate("ar.asked.length===0")
        cam = gif_recorder.GifCamera(page)

        def pose(n=0):
            return workspace_record(page)["objects"][n]["pose"]

        def frames():
            page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(done))))")
            cam.snap()

        def slide(name, start, end):
            """A finger on the glass over ``start``, moved in steps until it is over ``end`` (points of the room)."""
            page.evaluate("([name, at]) => ar.press(name, at)", [name, start])
            for n in range(1, 7):
                page.evaluate("([name, at]) => ar.point(name, at)", [name, [a + (b - a) * n / 6 for a, b in zip(start, end)]])
                frames()

        def release(name):
            page.evaluate("name => ar.release(name)", name)
            frames()

        press.click()
        expect(status).to_have_text("📍 端末をゆっくり動かし、床や机に白い輪が出たら、画面を軽く押してください。", timeout=30000)
        assert len(modules) == 1
        assert page.evaluate("ar.asked") == [["immersive-ar", ["hit-test", "dom-overlay"], ["domOverlay", "optionalFeatures"]]]   # no camera-access, nothing else
        expect(over.locator("#model-status")).to_be_visible()
        expect(over.locator("#model-room-mask")).to_have_accessible_name("マスクOFF（端末ARの周囲表示を許可）")
        expect(over.locator("#model-room-mask")).to_have_text("マスクOFF")
        assert page.evaluate("""() => {
          const ids=["model-room-again","model-room-leave","model-room-mask"], items=ids.map(id=>document.getElementById(id));
          const row=items[0].parentElement, r=row.getBoundingClientRect();
          return items.every(item=>{const b=item.getBoundingClientRect();return item.parentElement===row && b.left>=r.left && b.right<=r.right && b.height>=44;});
        }""")
        expect(over.locator("#model-voice")).to_be_attached()
        expect(over.locator("#model-undo")).to_be_visible()
        expect(over.locator("#model-redo")).to_be_visible()
        expect(over.locator("#model-hold")).to_be_hidden()
        expect(page.locator('[data-chrome-history-act="hold"]')).to_be_disabled()
        frames()
        page.evaluate("ar.press('tap', ar.table)")
        release("tap")
        expect(status).to_contain_text("✅ 置きました。")
        assert pose() == {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": 1}   # placing it is not moving it

        # 40 cm for 2 units: 20 cm along the table is one unit to the right, 10 cm away is half a unit back
        body = [0, .76, -.68]

        def left_behind():
            """The picture where only the solid's first place is: its left part, seen from where the viewer stands."""
            # Sample the upper-left visible part of the original pyramid, not
            # the lower part obscured by the bottom room controls on a phone.
            ahead, over_by = [-.12, -.54, -.68], math.hypot(.7, .8)   # from the eye at 1.4 m, which looks at the table
            deep, up = (-ahead[1] * .7 - ahead[2] * .8) / over_by, (ahead[1] * .8 - ahead[2] * .7) / over_by
            x, y = width / 2 + ahead[0] / deep * 422 / math.tan(.5), 422 - up / deep * 422 / math.tan(.5)
            # Test the actual visible Three.js projection, not a changing
            # opaque DOM overlay message covering the known pixel.
            assert page.evaluate("""([x,y]) => {
              const over=document.querySelector("#model-room-over");
              return [-4,0,4].every(dx=>[-4,0,4].every(dy=>!over.contains(document.elementFromPoint(x+dx,y+dy))));
            }""", [x, y]), "the projected object sample is occluded by AR controls"
            return page.screenshot(clip=dict(x=x - 4, y=y - 4, width=8, height=8))

        slide("one", body, [.2, .76, -.78])
        was = left_behind()
        release("one")
        bare = left_behind()
        assert bare != was   # 👻 faint while it is held, and gone with the finger
        expect(status).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
        moved = pose()
        assert moved["position"] == pytest.approx([1, .5, 0], abs=.12) and moved["scale"] == 1
        over.locator("#model-undo").click()
        assert pose()["position"] == [0, 0, 0]
        over.locator("#model-redo").click()
        assert pose() == moved
        frames()
        assert left_behind() == bare

        # ✌️ two fingers that part make it larger; one step back for both
        there = [.2, .76, -.78]
        page.evaluate("at => ar.press('one', at)", there)
        page.evaluate("at => ar.press('two', at)", [.3, .76, -.78])
        for n in range(1, 5):
            page.evaluate("([a, b]) => { ar.point('one', a); ar.point('two', b); }", [[.2 - .025 * n, .76, -.78], [.3 + .025 * n, .76, -.78]])
            frames()
        release("one")
        release("two")
        assert pose()["scale"] == pytest.approx(3, abs=.35) and pose()["position"] == moved["position"]
        over.locator("#model-undo").click()
        assert pose() == moved

        # 🫥 a finger that is lost puts it back; past the edge of the floor it is put away and comes back where it stood
        slide("one", there, [.1, .76, -.7])
        page.evaluate("ar.lose('one')")
        frames()
        assert pose() == moved
        slide("one", there, [.75, .76, -.78])
        expect(status).to_have_text("📤 ここで放すと退避します。")
        release("one")
        expect(status).to_contain_text("✅ 退避しました")
        assert workspace_record(page)["objects"][0]["stowed"] is True
        over.locator("#model-recall").click()
        expect(status).to_contain_text("呼び戻しました")
        assert pose() == moved

        # 💬 right is the viewer's right, wherever they stand around the table
        def tell(text):
            page.evaluate("text => { const box = document.querySelector('#model-cmd'); box.value = text; box.form.requestSubmit(); }", text)
            frames()
        tell("右に1")
        assert pose()["position"] == pytest.approx([moved["position"][0] + 1, *moved["position"][1:]], abs=.002)
        page.evaluate("ar.stand([.8, 1.4, -.8])")
        frames()
        tell("右に1")
        assert pose()["position"] == pytest.approx([moved["position"][0] + 1, moved["position"][1] + 1, 0], abs=.002)
        cam.hold(300)

        # 🚪 another place on the same spot of the table, as wide as the first, and its things are held there; then back to the bench
        solid = workspace_record(page)["objects"]
        over.locator("#model-furnish").click()
        expect(status).to_contain_text("🏠 家具を並べました")
        frames()
        home = workspace_record(page)["objects"]
        assert len(home) == 8
        page.evaluate("ar.stand([0, 1.4, 0])")
        frames()
        sofa = next(n for n, row in enumerate(home) if "ソファ" in row["label"])
        metres = .4 / 5.47   # the furniture reaches from wall to wall
        x, y, _ = home[sofa]["pose"]["position"]
        slide("one", [x * metres, .76 + .2 * metres, -.68 - y * metres], [x * metres + .1, .76 + .2 * metres, -.68 - y * metres])
        release("one")
        assert pose(sofa)["position"][0] > x + .5
        over.locator("#model-bench").click()
        frames()
        assert workspace_record(page)["objects"] == solid
        cam.hold(300)

        kept = workspace_record(page)
        over.locator("#model-room-leave").click()
        expect(status).to_have_text("✅ 部屋から戻りました。動かした結果はそのままです。")
        expect(over).to_be_hidden()
        assert page.locator("#model-view + #model-status, #model-voice, #model-workspace-box #model-actions").count() == 3   # all back in their places
        assert workspace_record(page) == kept and page.locator("#model-source").input_value() == shape
        page.wait_for_function("x => Math.abs(document.querySelector('#model-view').data[0].x[4] - x) < .01", arg=kept["objects"][0]["pose"]["position"][0])   # the page draws it where it was left
        expect(mask).to_have_attribute("aria-pressed", "true")
        mask.click()
        press.click()   # and once more: nothing was used up
        expect(status).to_contain_text("📍 端末をゆっくり動かし", timeout=30000)
        mask.click()  # mask ON ends the OS session instead of pretending to obscure it
        expect(over).to_be_hidden()
        expect(mask).to_have_attribute("aria-pressed", "true")
        # A rejected OS request returns to the default virtual state.
        page.evaluate("ar.fail=true")
        mask.click();press.click()
        expect(mask).to_have_attribute("aria-pressed", "true")
        expect(over).to_be_hidden()
        page.evaluate("ar.fail=false;ar.delay=true;window.beforeDelayed=ar.session")
        mask.click();press.click()
        page.wait_for_function("typeof ar.releaseRequest==='function'")
        mask.click();expect(mask).to_have_attribute("aria-pressed", "true")
        page.evaluate("ar.releaseRequest();ar.delay=false")
        page.wait_for_function("ar.session!==beforeDelayed && ar.session?.ended===true")
        expect(over).to_be_hidden()
        # Route departure ends a currently authorized session and preserves the workspace.
        mask.click();press.click();expect(over).to_be_visible(timeout=30000)
        page.evaluate("location.hash='home'")
        page.wait_for_function("ar.session?.ended===true && uiViews.current==='home'")
        page.evaluate("location.hash='model-studio'")
        page.wait_for_function("uiViews.current==='model-studio'")
        expect(mask).to_have_attribute("aria-pressed", "true")
        assert workspace_record(page)==kept
        assert page.evaluate("ar.cameras") == 0 and not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-room-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))


# ✋ A camera that films a canvas the test paints: real frames and tracks, no device. ``air.show`` puts a picture where the test wants it.
AIR_JS = """() => {
    const scene = document.createElement("canvas"); scene.width = 640; scene.height = 480;
    window.air = {asked: [], tracks: [], shown: null, show(picture, x, y, size) { this.shown = [picture, x, y, size]; }};
    Object.defineProperty(navigator, "mediaDevices", {configurable: true, value: {getUserMedia: async asked => {
        air.asked.push(asked);
        const pen = scene.getContext("2d"), paint = () => { pen.fillStyle = "#dfe6e0"; pen.fillRect(0, 0, 640, 480); if (air.shown) pen.drawImage(...air.shown, air.shown[3]); requestAnimationFrame(paint); };
        paint();
        const stream = scene.captureStream(30);
        for(const track of stream.getVideoTracks()){const actual=track.getSettings.bind(track),facing=Object.hasOwn(air,"reportedFacing")?air.reportedFacing:asked.video?.facingMode?.exact??asked.video?.facingMode?.ideal;Object.defineProperty(track,"getSettings",{value:()=>({...actual(),facingMode:facing??undefined}),configurable:true});}
        air.tracks.push(...stream.getTracks()); return stream;
    }}});
}"""
# The detector's own shape, with the hands the test holds up (one is the left): their 21 points, mirrored as a camera that faces the person sees them.
FINDER_JS = """export const HandLandmarker = {async createFromOptions(files, options) {
    const here = window.finder = {files, options, times: [], closed: 0, detached: true};
    (window.finders ??= []).push(here);
    if(window.deferHandDetector)await new Promise(resolve=>window.finishHandDetector=resolve);
    return {close(){here.closed++;},detectForVideo(picture, at) {
    here.times.push(at); here.detached &&= picture.hidden && !picture.isConnected;
    const hands = [window.palm ?? []].flat();
    return {handedness: hands.map(({side = "Left"}) => [{categoryName: side, score: .97}]), landmarks: hands.map(({x, y, shut, sign}) => {
        const put = (dx, dy) => ({x: 1 - x + dx * .075, y: y + dy * .1, z: 0}), points = Array.from({length: 21}, () => put(0, .8));
        points[0] = put(0, 1.6); points[9] = put(0, .6); points[5] = put(-.3, .6); points[17] = put(.3, .6); points[4] = put(shut ? -.08 : -.4, 0); points[8] = put(shut ? .08 : .4, 0);
        if (sign) points[12] = put(-.3, 0);   // 👌 the thumb on the middle finger, the index finger off it
        return points;
    })};
}}; }};"""
def _assert_mask_default(page, prefix, *, live=False):
    mask = page.locator(f"#{prefix}-air-mask")
    expect(mask).to_have_attribute("aria-pressed", "true")
    expect(mask).to_be_enabled() if live else expect(mask).to_be_disabled()
    expect(page.locator(f"#{prefix}-air-preview")).to_be_hidden()
    expect(page.locator(f"#{prefix}-air-preview video")).to_have_count(0)


def _reveal_hand_preview(page, prefix):
    _assert_mask_default(page, prefix, live=True)
    mask = page.locator(f"#{prefix}-air-mask")
    requests = page.evaluate("air.asked.length")
    # Native click only. An untrusted script must not reveal a camera frame.
    mask.evaluate("e=>e.click()")
    _assert_mask_default(page, prefix, live=True)
    mask.click()
    expect(mask).to_have_attribute("aria-pressed", "false")
    picture = page.locator(f"#{prefix}-air-preview video")
    expect(picture).to_be_visible()
    assert picture.evaluate("e=>e.srcObject.getVideoTracks()[0]===air.tracks.at(-1)")
    page.evaluate("window.maskedCameraPreview=document.querySelector('[id$=air-preview] video')")
    assert page.evaluate("air.asked.length") == requests
    before=page.evaluate("finder.times.length")
    page.wait_for_function("n=>finder.times.length>n",arg=before)
    assert page.evaluate("finder.detached")


# 👻 How many faint solids the 3D view draws, and where the middle of the faint one is.
WAS_JS = "el => el.data.filter(d => d.type === 'mesh3d' && d.opacity < 1).map(d => [d.x, d.y, d.z].map(a => a.reduce((x, y) => x + y) / a.length))"


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_a_bare_hand_holds_and_throws(molecule_chromium, width):
    """✋ Off until pressed; then a pinched hand before the camera takes the solid under the mark, carries it and lets go, throws it out of the frame, and a hand that
    is gone puts it back; a second hand that closes too makes it larger and turns it, and where it was stays faintly in sight. The same workspace, so ↩️ works. Pressing again stops the camera; no picture is on the page. The detector's answers are made up here
    (the real one is in the next test). Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/model-studio) as model-air-<width>-<UTC>.gif."""
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=width == 390, is_mobile=width == 390) as context:
        page = context.new_page()
        # This detector returns authored synthetic landmarks. Control their
        # sampling time here; the following real detector test keeps wall time.
        page.clock.install()
        errors, asked = [], []
        page.route("**/pyodide*", lambda route: route.abort())
        page.route("**/vendor/hand-landmarker/vision_bundle.mjs", lambda route: route.fulfill(content_type="text/javascript", body=FINDER_JS))
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: asked.append(request.url) if "hand-landmarker" in request.url else None)
        page.add_init_script(f"({AIR_JS})()")
        page.goto(f"{origin}/tools/#model-studio")
        status, view, press, dot, out = (page.locator("#model-" + name) for name in ("status", "view", "air-press", "air-dot", "air-out"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        expect(press).to_have_text("✋ 手をかざして動かす")
        expect(page.locator("#model-air > small")).to_contain_text("保存・送信しません")
        assert not asked and page.evaluate("air.asked.length") == 0
        press.click()
        expect(press).to_have_text("🔴 手を見ています（押すと止まる）", timeout=30000)
        expect(press).to_have_attribute("aria-pressed", "true")
        expect(out).to_contain_text("親指と人差し指をつまむ")
        camera = page.evaluate("air.asked[0]")
        assert page.evaluate("air.asked.length") == 1 and camera["audio"] is False and camera["video"]["facingMode"] == {"exact": "user"}
        assert all(url.startswith(origin) for url in page.evaluate("[...Object.values(finder.files), finder.options.baseOptions.modelAssetPath]"))
        expect(dot).to_be_hidden()
        page.clock.pause_at(page.evaluate("Date.now()/1000") + .1)
        controlled = True

        def wait(ms):
            if controlled:
                page.clock.run_for(ms)
            page.wait_for_timeout(ms)  # actual asynchronous Plotly paint, clock paused

        def solid():
            """Where the solid's middle is drawn, as a share of the view."""
            wait(200)
            return view.evaluate("""el => { const s = el._fullLayout.scene._scene, c = s.glplot.cameraParams, d = el.data.find(d => d.type === "mesh3d"), mean = a => a.reduce((x, y) => x + y) / a.length;
                let p = [mean(d.x), mean(d.y), mean(d.z)].map((n, a) => n * s.dataScale[a]).concat(1);
                for (const m of [c.model, c.view, c.projection]) p = [0, 1, 2, 3].map(r => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r] * p[3]);
                return [(p[0] / p[3] + 1) / 2, (1 - p[1] / p[3]) / 2]; }""")

        cam = gif_recorder.GifCamera(page)

        def hand(at, shut=False, other=None, other_shut=False):
            """The hand, with the mark at ``at`` of the view (the picture's middle 70% covers it), for a few samples; ``other`` is the right hand's place."""
            place = lambda at, shut, side: dict(x=(at[0] - .5) * .7 + .5, y=(at[1] - .5) * .7 + .5, shut=shut, side=side)
            page.evaluate("hands => { palm = hands; }", [*([place(at, shut, "Left")] if at is not None else []), *([place(other, other_shut, "Right")] if other is not None else [])])
            count = page.evaluate("finder.times.length")
            def samples():
                if controlled:
                    page.clock.run_for(4 * 33)
                    times = page.evaluate("n=>finder.times.slice(n)", count)
                    assert len(times) == 4 and all(abs(t-s-33)<=1 for s,t in zip(times,times[1:])), times
                else:
                    page.wait_for_function("count => finder.times.length >= count + 4", arg=count)
            samples()
            # Screenshot capture can stall a software GPU for >300 ms.
            # That is a genuine lost-hand interval, intentionally cancelled by
            # the provider. Keep the same actual input samples and capture the
            # open/released states instead of pausing a continuous held motion.
            if not shut and not other_shut:
                cam.snap()
                count = page.evaluate("finder.times.length")
                samples()

        def gesture_evidence():
            return page.evaluate("""() => {const ts=finder.times.slice(-120),gaps=ts.slice(1).map((t,i)=>Math.round(t-ts[i]));
              return {maxGap:Math.max(...gaps),longGaps:gaps.filter(t=>t>100),gaps,
                floorGhosts:document.querySelectorAll('#model-stage .ui-model-was').length,
                plotGhosts:document.querySelector('#model-view').data.filter(d=>d.type==='mesh3d'&&d.opacity<1).length,
                status:document.querySelector('#model-status').textContent};}""")

        def carry(start, end):
            hand(start)
            hand(start, True)
            for n in range(1, 7):
                hand([a + (b - a) * n / 6 for a, b in zip(start, end)], True)

        view.scroll_into_view_if_needed()
        start = solid()
        pose = lambda: workspace_record(page)["objects"][0]
        first = pose()
        hand(start)
        expect(dot).to_be_visible()
        box, mark = view.bounding_box(), dot.bounding_box()
        assert math.dist((mark["x"] + mark["width"] / 2, mark["y"] + mark["height"] / 2), (box["x"] + start[0] * box["width"], box["y"] + start[1] * box["height"])) < 4
        goal = [start[0] + .18, start[1] + .06]
        carry(start, goal)
        expect(dot).to_have_attribute("data-holding", "")
        wait(200)
        was = view.evaluate(WAS_JS)
        assert len(was) == 1 and page.locator("#model-stage .ui-model-was").count() == 1, gesture_evidence()   # 👻
        hand(goal)
        expect(status).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
        wait(200)
        assert view.evaluate(WAS_JS) == [] and page.locator("#model-stage .ui-model-was").count() == 0
        moved = pose()
        assert moved["pose"]["position"] != first["pose"]["position"] and moved["shape"] == first["shape"]
        assert math.dist(solid(), goal) < .08
        page.evaluate("document.querySelector('#model-undo').click()")
        assert pose()["pose"] == first["pose"]
        page.evaluate("document.querySelector('#model-redo').click()")
        assert pose()["pose"] == moved["pose"]

        # 🙌 the other hand closes too: twice as far apart is twice the size, and round is a turn; one step back for both
        here, second = solid(), page.locator("#model-air-dot-2")
        box = view.bounding_box()
        aside = lambda dx, dy=0: [here[0] + dx, here[1] + dy * box["width"] / box["height"]]
        hand(here, other=aside(-.3))
        expect(second).to_be_visible()
        hand(here, True, aside(-.3))
        hand(here, True, aside(-.3), True)
        expect(second).to_have_attribute("data-holding", "")
        for n in range(1, 7):
            hand(here, True, aside(-.3 - .05 * n), True)
        wait(200)
        assert pose()["pose"] == moved["pose"]   # kept only when it is let go
        assert len(view.evaluate(WAS_JS)) == 1, gesture_evidence()
        hand(here, True, aside(-.6))
        hand(here, False, aside(-.6))
        expect(second).not_to_have_attribute("data-holding", "")
        grown = pose()["pose"]
        assert grown["scale"] == pytest.approx(2, abs=.05) and grown["position"] == moved["pose"]["position"] and grown["rotation"] == pytest.approx([0, 0, 0], abs=1)
        page.evaluate("document.querySelector('#model-undo').click()")
        assert pose()["pose"] == moved["pose"]
        hand(here)
        wait(600)   # down, and up again at another place
        hand(here, other=aside(-.3))
        hand(here, True, aside(-.3))
        hand(here, True, aside(-.3), True)
        for n in range(1, 7):   # a sixth of a turn, clockwise on the screen
            hand(here, True, aside(-.3 * math.cos(math.radians(10 * n)), -.3 * math.sin(math.radians(10 * n))), True)
        hand(here, True, aside(-.15, -.26))
        hand(here, False, aside(-.15, -.26))
        turned = pose()["pose"]
        assert turned["scale"] == pytest.approx(1, abs=.05) and turned["rotation"] == pytest.approx([0, 0, -60], abs=3)
        page.evaluate("document.querySelector('#model-undo').click()")
        assert pose()["pose"] == moved["pose"]

        # A sole, nearby foreign open hand must not release the held object.
        here = solid()
        foreign = [here[0] - .12, here[1]]
        carry(here, foreign)
        expect(dot).to_have_attribute("data-holding", "")
        hand(None, other=foreign)
        expect(dot).to_be_hidden()
        expect(second).to_be_visible()
        wait(600)
        assert pose()["pose"] == moved["pose"] and pose()["shape"] == moved["shape"]
        assert math.dist(solid(), here) < .02
        assert view.evaluate(WAS_JS) == [] and page.locator("#model-stage .ui-model-was").count() == 0
        page.evaluate("palm = null")
        wait(400)

        # 🫥 gone while it holds: after a moment the solid is where it was
        carry(here, [here[0] - .2, here[1]])
        wait(200)
        assert len(view.evaluate(WAS_JS)) == 1 and page.locator("#model-stage .ui-model-was").count() == 1, gesture_evidence()
        page.evaluate("palm = null")
        wait(4 * 33)
        expect(dot).to_be_hidden()
        wait(600)
        assert pose()["pose"] == moved["pose"] and math.dist(solid(), here) < .02

        # A genuine sampling gap while the same hand remains closed must also
        # cancel. The synthetic timeline advances once by >300 ms, deliberately
        # unlike the normal four exact 33 ms samples above.
        carry(here, [here[0] - .16, here[1]])
        wait(200)
        assert len(view.evaluate(WAS_JS)) == 1 and page.locator("#model-stage .ui-model-was").count() == 1, gesture_evidence()
        last = page.evaluate("finder.times.at(-1)")
        page.clock.fast_forward(301)
        assert page.evaluate("finder.times.at(-1)") - last > 300
        expect(dot).to_be_hidden()
        wait(200)
        assert pose()["pose"] == moved["pose"] and view.evaluate(WAS_JS) == []
        assert page.locator("#model-stage .ui-model-was").count() == 0
        hand(here)
        # 📤 let go outside the view: kept aside
        carry(here, [1.12, here[1]])
        expect(status).to_have_text("📤 ここで放すと退避します。")
        hand([1.12, here[1]])
        expect(status).to_contain_text("✅ 退避しました")
        assert pose()["stowed"] is True and pose()["pose"] == moved["pose"]

        assert page.evaluate("document.querySelectorAll('video').length") == 0   # the picture is nowhere on the page
        press.click()
        expect(press).to_have_text("✋ 手をかざして動かす")
        expect(dot).to_be_hidden()
        assert page.evaluate("air.tracks.every(track => track.readyState === 'ended')")
        page.clock.resume(); controlled = False
        # 🎚️ the reader's own fit: a hand has further to go while it is looked at, and the camera on the back, which is no mirror, is another press
        page.evaluate("palm = null")
        press.click()
        expect(press).to_have_text("🔴 手を見ています（押すと止まる）")
        reach, side = page.locator("#model-air-reach"), page.locator("#model-air-side")
        reach.evaluate("el => { el.value = 1; el.dispatchEvent(new Event('input', {bubbles: true})); }")
        hand([.9, .5])
        box, mark = view.bounding_box(), dot.bounding_box()
        assert mark["x"] + mark["width"] / 2 - box["x"] == pytest.approx((.4 * .7 + .5) * box["width"], abs=4)
        side.evaluate("el => { el.value = 'environment'; el.dispatchEvent(new Event('input', {bubbles: true})); }")
        expect(press).to_have_attribute("aria-pressed", "false")
        assert page.evaluate("air.tracks.every(track => track.readyState === 'ended')") and page.evaluate("air.asked.length") == 2
        press.click()   # again, and away from the studio: it stops by itself
        expect(press).to_have_text("🔴 手を見ています（押すと止まる）")
        assert page.evaluate("air.asked.at(-1).video.facingMode") == {"exact": "environment"}
        hand([.9, .5])
        mark = page.locator(".ui-model-air-dot:not([hidden])").bounding_box()
        assert mark["x"] + mark["width"] / 2 - box["x"] == pytest.approx((.5 - .4 * .7) * box["width"], abs=4)
        page.evaluate("location.hash = 'home'")
        page.wait_for_function("air.tracks.length === 3 && air.tracks.every(track => track.readyState === 'ended') && finders.length===3 && finders.every(one=>one.closed===1)")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1") and not errors, errors
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-air-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_explicit_camera_side_never_falls_back(molecule_chromium, width):
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width":width,"height":844}, has_touch=width==390, is_mobile=width==390) as context:
        page=context.new_page()
        page.add_init_script(f"({AIR_JS})()")
        page.route("**/vendor/hand-landmarker/vision_bundle.mjs", lambda route: route.fulfill(content_type="text/javascript", body=FINDER_JS))
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。",timeout=30000)
        press,side,dot,out,view=(page.locator("#model-"+key) for key in ("air-press","air-side","air-dot","air-out","view"))
        _assert_mask_default(page, "model")
        page.locator("#model-air-tune summary").click()
        side.select_option("environment")
        page.locator("#model-air-reach").evaluate("el=>{el.value=1;el.dispatchEvent(new Event('input',{bubbles:true}));}")
        page.locator("#model-air-steady").evaluate("el=>{el.value=.9;el.dispatchEvent(new Event('input',{bubbles:true}));}")
        page.evaluate("""()=>{const mark=document.querySelector('#model-air-dot'),view=document.querySelector('#model-view');window.firstMark=null;new MutationObserver(()=>{if(!mark.hidden&&firstMark===null){const b=view.getBoundingClientRect(),m=mark.getBoundingClientRect();firstMark=(m.x+m.width/2-b.x)/b.width;}}).observe(mark,{attributes:true,attributeFilter:['hidden']});}""")
        for reported in ("user",None):
            page.evaluate("value=>{air.reportedFacing=value}",reported)
            before=page.evaluate("air.asked.length")
            press.click()
            page.wait_for_function("n=>air.asked.length===n+1 && air.tracks.at(-1)?.readyState==='ended'",arg=before)
            expect(press).to_have_attribute("aria-pressed","false")
            expect(out).not_to_have_text("")
            assert page.evaluate("finder.times.length===0 && finder.closed===1")
            assert page.evaluate("air.asked.at(-1).video.facingMode") == {"exact":"environment"}
            expect(dot).to_be_hidden()
            assert page.evaluate("document.querySelectorAll('video').length")==0
        # A late detector returns after a cancelled side selection and must not ask permission.
        page.evaluate("delete air.reportedFacing;deferHandDetector=true")
        press.click();page.wait_for_function("typeof finishHandDetector==='function'")
        before=page.evaluate("air.asked.length")
        side.select_option("user")
        expect(press).to_have_attribute("aria-pressed","false")
        page.evaluate("window.cancelledFinder=finder;deferHandDetector=false;finishHandDetector()")
        page.wait_for_function("cancelledFinder.closed===1")
        assert page.evaluate("air.asked.length")==before
        # First front point then a close rear-side point: the old smoothed point must not carry over.
        page.evaluate("firstMark=null;palm=[{x:.475,y:.5,shut:false,side:'Left'}]")
        press.click()
        expect(press).to_have_attribute("aria-pressed","true")
        expect(dot).to_be_visible(timeout=30000)
        page.wait_for_function("firstMark!==null")
        assert page.evaluate("firstMark")==pytest.approx(.475,abs=.006)
        _reveal_hand_preview(page, "model")
        side.select_option("environment")
        _assert_mask_default(page, "model")
        assert page.evaluate("maskedCameraPreview.srcObject===null&&!maskedCameraPreview.isConnected")
        expect(press).to_have_attribute("aria-pressed","false")
        assert page.evaluate("air.tracks.every(t=>t.readyState==='ended')")
        page.evaluate("firstMark=null;palm=[{x:.50,y:.5,shut:false,side:'Left'}]")
        press.click()
        expect(dot).to_be_visible(timeout=30000)
        page.wait_for_function("firstMark!==null")
        assert page.evaluate("firstMark")==pytest.approx(.50,abs=.006)
        assert page.evaluate("air.asked.at(-1).video.facingMode")=={"exact":"environment"}
        _reveal_hand_preview(page, "model")
        page.evaluate("location.hash='home'")
        page.wait_for_function("air.tracks.every(t=>t.readyState==='ended')&&finders.every(f=>f.closed===1)")
        assert page.evaluate("maskedCameraPreview.srcObject===null&&!maskedCameraPreview.isConnected")
        assert not errors,errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with the hand detector")
def test_model_studio_the_real_detector_follows_a_hand_and_calls_nobody(molecule_chromium):
    """✋ The delivered detector itself, on a filmed picture of a hand (MediaPipe's own test picture, pinned by the hash its repository declares): the mark goes where the
    hand goes, and from the press to the stop every request stays on this site."""
    import urllib.request
    picture = urllib.request.urlopen("https://storage.googleapis.com/mediapipe-assets/pointing_up.jpg", timeout=60).read()
    assert hashlib.sha256(picture).hexdigest() == "ecf8ca2611d08fa25948a4fc10710af9120e88243a54da6356bacea17ff3e36e"
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": 1280, "height": 844}) as context:
        page = context.new_page()
        errors, asked = [], []
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script(f"({AIR_JS})()")
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        page.evaluate("async data => { window.filmed = new Image(); filmed.src = data; await filmed.decode(); }", "data:image/jpeg;base64," + base64.b64encode(picture).decode())
        page.on("request", lambda request: asked.append(request.url))
        press, dot = page.locator("#model-air-press"), page.locator(".ui-model-air-dot:not([hidden])")   # the mark of whichever hand the detector says it is
        press.click()
        expect(press).to_have_text("🔴 手を見ています（押すと止まる）", timeout=90000)
        expect(dot).to_have_count(0, timeout=30000)   # a blank frame before the first fixture position
        places = []
        for x in (40, 240):   # the hand on the left of the picture, then on the right
            page.evaluate("x => air.show(filmed, x, 60, 360)", x)
            # The detector can hide or move either mark on every frame. Count
            # and rectangle must come from the same DOM observation; on the
            # second input, also reject the previous position and smoothing
            # intermediates until the existing mirror assertion is satisfied.
            sample = page.wait_for_function("""before => {
                const marks = document.querySelectorAll(".ui-model-air-dot:not([hidden])");
                if (marks.length !== 1) return false;
                const rect = marks[0].getBoundingClientRect();
                if (getComputedStyle(marks[0]).visibility !== "visible" ||
                    !(rect.width > 0 && rect.height > 0) || !Number.isFinite(rect.x)) return false;
                return (before === null || before - rect.x > 100) ? {x: rect.x} : false;
            }""", arg=places[0] if places else None, timeout=30000)
            places.append(sample.json_value()["x"])
        assert places[0] - places[1] > 100   # seen as in a mirror
        page.evaluate("air.shown = null")
        expect(dot).to_have_count(0, timeout=30000)
        press.click()
        expect(press).to_have_text("✋ 手をかざして動かす")
        assert any(url.endswith("/hand_landmarker.task") for url in asked)
        assert all(url.startswith((origin, "blob:", "data:")) for url in asked), asked
        assert not errors, errors


# 🎙️ A stand-in for the browser's recogniser: no microphone is opened, and the test says what was "heard".
HEARD_JS = """({device}) => {
  const made = window.recognisers = [];
  class Recogniser {
    constructor() { made.push(this); }
    start() { this.started = true; setTimeout(() => this.onstart?.()); }
    abort() { this.aborted = true; }
  }
  if (device) { Recogniser.room = "available"; Recogniser.available = async () => (window.askedWhere = true, Recogniser.room); Recogniser.install = async () => false; }
  Object.defineProperty(window, "SpeechRecognition", {value: device ? Recogniser : undefined, configurable: true});
  Object.defineProperty(window, "webkitSpeechRecognition", {value: device === null ? undefined : Recogniser, configurable: true});
  window.speak = (texts, final = true, at = made.at(-1)) => {
    const part = texts.map(transcript => ({transcript})); part.isFinal = final;
    at.onresult({results: [part]}); if (final) at.onend();
  };
}"""


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width, device", [(390, False), (1280, True)])
def test_model_studio_voice_is_pressed_on_heard_at_once_and_stopped(molecule_chromium, width, device):
    """🎙️ Off until its button is pressed, which names where the sound goes; a settled sentence moves the solid with no send button, a mishearing goes back by ↩️ or
    「違う」, talk moves nothing, and OFF, the words for it or another view close the microphone. The recogniser is a stand-in: 390 like a browser that cannot
    promise the device (prefixed, no available()), 1280 like one that can. Frames go to $STUDIO_CLIPBOARD_EVIDENCE as model-voice-<width>-<UTC>.gif."""
    origin, touch = os.environ["STUDIO_ORIGIN"], width == 390
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch) as context:
        page = context.new_page()
        errors, asked = [], []
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script(f"({HEARD_JS})({json.dumps({'device': device})})")
        page.goto(f"{origin}/tools/#model-studio")
        status, pose, heard, note = (page.locator("#model-" + name) for name in ("status", "pose-summary", "heard", "voice-note"))
        expect(status).to_have_text("✅ 描画しました。", timeout=30000)
        page.on("request", lambda request: asked.append(request.url))
        cam = gif_recorder.GifCamera(page)
        inside, outside = page.locator("[data-voice=device]"), page.locator("[data-voice=outside]")
        ear = inside if device else outside
        expect(outside).to_have_text("🌐 声で動かす（提供元へ送って聞く）")
        expect(outside).to_be_visible()
        expect(inside).to_be_visible(visible=device)
        expect(note).to_contain_text("提供元")
        assert page.evaluate("[recognisers.length, window.askedWhere ?? null]") == [0, None]   # nothing listens, or is even asked, before the press

        def speak(*texts, final=True):
            count = page.evaluate("recognisers.length")
            page.evaluate("([texts, final]) => speak(texts, final)", [list(texts), final])
            if final and ear.get_attribute("aria-pressed") == "true":
                page.wait_for_function("count => recognisers.length === count + 1", arg=count)   # the next sentence is awaited
            cam.hold(300)

        ear.scroll_into_view_if_needed()
        cam.snap()
        ear.click()
        expect(ear).to_have_text("🔴 聞いています（押すと止まる）")
        expect(ear).to_have_attribute("aria-pressed", "true")
        expect(outside if device else inside).to_be_hidden()
        assert page.evaluate("[recognisers.length, recognisers[0].processLocally ?? null, recognisers[0].lang]") == [1, True if device else None, "ja-JP"]
        cam.hold(300)
        # 💬 while it is said it is only shown; settled, it is done
        still = pose.inner_text()
        speak("右に", final=False)
        expect(heard).to_have_text("🎙️「右に」")
        assert pose.inner_text() == still
        speak("右に一。", "右に市")
        expect(status).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
        expect(page.locator("#model-cmd")).to_have_value("")
        moved = pose.inner_text()
        assert moved != still
        speak("しまって")
        expect(status).to_contain_text("退避しました（削除せず保持）")
        # A recogniser disconnect may preserve dictation, but is not a final command.
        stashed = workspace_record(page)
        count = page.evaluate("recognisers.length")
        speak("戻ってきて", final=False)
        page.evaluate("recognisers.at(-1).onend()")
        page.wait_for_function("count => recognisers.length === count + 1", arg=count)
        assert workspace_record(page) == stashed
        expect(status).to_contain_text("退避しました（削除せず保持）")
        speak("戻って北", "戻ってきて")                                             # the likeliest wording that means something here
        expect(status).to_contain_text("呼び戻しました")
        assert pose.inner_text() == moved
        # ↩️ a mishearing goes back by hand or by voice
        speak("2倍")
        expect(pose).to_contain_text("2×")
        _model_history(page, "undo")
        assert pose.inner_text() == moved
        speak("左に5")
        assert pose.inner_text() != moved
        speak("違う。")
        expect(status).to_have_text("↩️ 1つ前の操作に戻しました。")
        assert pose.inner_text() == moved
        # 🗣️ talk is not a command
        speak("昨日は駅の右にある店へ寄ってから家に戻ってきて夕飯を作りました")
        expect(heard).to_contain_text("🤔")
        speak("そうですね")
        expect(heard).to_have_text("🤔「そうですね」は動かし方の言葉にありません。")
        assert pose.inner_text() == moved
        # 👁️ the sign that it listens, which is also the way out, stays in sight beside the solid and beside the box below it
        for part, block in (("#model-view", "center"), ("#model-view", "end"), ("#model-cmd", "center")):   # "end": above the page's own foot
            page.locator(part).evaluate("(el, block) => el.scrollIntoView({block, behavior: 'instant'})", block)
            page.wait_for_timeout(200)
            expect(ear).to_be_in_viewport(ratio=1)
            assert ear.evaluate("el => { const b = el.getBoundingClientRect(); return el.contains(document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2)); }"), (part, block)
        # ✋ the hand finishes first, then what was said is done in the same listening session
        stage = page.locator("#model-stage")
        cdp = context.new_cdp_session(page) if touch else None

        def hold_object():
            stage.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'instant'})")
            box = stage.locator("[data-model-obj]").first.bounding_box()
            x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            if touch:
                cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y, "id": 0}]})
            else:
                page.mouse.move(x, y)
                page.mouse.down()
            expect(stage).to_have_attribute("data-dragging", "true")

        def release_object():
            if touch:
                cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            else:
                page.mouse.up()
            expect(stage).not_to_have_attribute("data-dragging", "true")

        hold_object()
        speak("半分に")
        assert pose.inner_text() == moved
        release_object()
        expect(pose).to_contain_text("0.5×")
        # OFF -> ON invalidates a command still waiting for the hand; a new genuine final is still accepted.
        half = pose.inner_text()
        hold_object()
        speak("2倍")
        assert pose.inner_text() == half
        # Activate the same button without releasing the held mouse/finger.
        ear.evaluate("el => el.click()")
        expect(ear).to_have_attribute("aria-pressed", "false")
        ear.evaluate("el => el.click()")
        expect(ear).to_have_text("🔴 聞いています（押すと止まる）")
        release_object()
        page.wait_for_timeout(400)
        assert pose.inner_text() == half
        speak("右に5")
        expect(status).to_contain_text("移動しました")
        assert pose.inner_text() != half
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        # ⏹️ OFF by the button: what comes later is not heard
        now = pose.inner_text()
        active_count, count = page.evaluate("[recognisers.filter(one => !one.aborted && one.started).length, recognisers.length]")
        ear.click()
        expect(ear).to_have_attribute("aria-pressed", "false")
        assert page.evaluate("recognisers.at(-1).aborted")
        page.evaluate("speak(['しまって'])")
        page.wait_for_timeout(400)
        assert pose.inner_text() == now
        assert page.evaluate("[recognisers.filter(one => !one.aborted && one.started).length, recognisers.length]") == [active_count - 1, count]
        # 📴 by the words for it, and by leaving for another tool
        ear.click()
        expect(ear).to_have_text("🔴 聞いています（押すと止まる）")
        speak("マイクを止めて")
        expect(ear).to_have_attribute("aria-pressed", "false")
        ear.click()
        expect(ear).to_have_text("🔴 聞いています（押すと止まる）")
        page.evaluate("location.hash = '#unit-studio'")
        page.wait_for_function("recognisers.at(-1).aborted")
        page.evaluate("location.hash = '#model-studio'")
        expect(ear).to_have_attribute("aria-pressed", "false")
        # 🚫 a refused microphone is said, and the text box still works
        ear.click()
        page.wait_for_function("recognisers.at(-1).started")
        page.evaluate("recognisers.at(-1).onerror({error: 'not-allowed'})")
        expect(heard).to_contain_text("マイクが許可されていません")
        page.locator("#model-cmd").fill("元の形に")
        page.locator("#model-cmd-run").click()
        expect(status).to_contain_text("原点・初期倍率")
        # 🔒 when the device turns out not to have it, nothing is sent: that is said, and the other button waits for its own press
        if device:
            page.evaluate("SpeechRecognition.room = 'unavailable'")
            count = page.evaluate("recognisers.length")
            ear.click()
            expect(heard).to_contain_text("声は送っていません")
            expect(inside).to_be_hidden()
            expect(outside).to_have_attribute("aria-pressed", "false")
            assert page.evaluate("recognisers.length") == count
        assert not [url for url in asked if not url.startswith((origin, "blob:", "data:")) and "pyodide" not in url], asked
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/model-studio")
        name = f"model-voice-{width}"
        gif_recorder.gif_targets(folder, [name], run_details=["timestamp"])[name].write_bytes(gif_recorder.encode_gif(cam.shots, width=600 if width > 600 else 390))
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_without_speech_recognition_keeps_hands_and_words(molecule_chromium, width):
    """🙅 A browser with no recogniser gets one line instead of the buttons; the pad and the text box are as before."""
    touch = width == 390
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=touch, is_mobile=touch) as context:
        page = context.new_page()
        page.route("**/pyodide*", lambda route: route.abort())
        page.add_init_script(f"({HEARD_JS})({{device: null}})")
        page.add_init_script("Object.defineProperty(navigator, 'xr', {value: undefined, configurable: true})")
        page.goto(f"{os.environ['STUDIO_ORIGIN']}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        expect(page.locator("#model-voice-note")).to_have_text("🎙️ このブラウザは声に対応していません。手と文字で動かせます。")
        expect(page.locator("[data-voice]:visible")).to_have_count(0)
        available = page.evaluate("({webxr: !!navigator.xr, speech: !!(window.SpeechRecognition || window.webkitSpeechRecognition)})")
        assert available == {"webxr": False, "speech": False}
        events = [dict(type="viewport", width=page.viewport_size["width"]), dict(type="capability", **available)]
        original = workspace_record(page)["objects"][0]
        workspace_object(events, original)
        stage = page.locator("#model-stage")
        stage.scroll_into_view_if_needed()
        box = stage.bounding_box()
        x, y = box["x"] + box["width"]/2, box["y"] + box["height"]/2
        if touch:
            cdp = context.new_cdp_session(page)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
            for n in range(1, 7):
                cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + box["width"]*.15*n/6, "y": y}]})
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        else:
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + box["width"]*.15, y, steps=6)
            page.mouse.up()
        expect(page.locator("#model-status")).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
        moved = workspace_record(page)["objects"][0]
        assert moved["pose"] != original["pose"]
        workspace_op(events, moved, "hand", "move")
        page.locator("#model-cmd").fill("右に1")
        page.locator("#model-cmd-run").click()
        expect(page.locator("#model-status")).to_have_text("✅ 移動しました（原形の座標はそのまま）。")
        changed = workspace_record(page)["objects"][0]
        assert changed["pose"] != moved["pose"]
        workspace_op(events, changed, "text", "move")
        assert not check_workspace_ops(events, require=("viewport", "capability", "object", "move")), events


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with Plotly ESM")
@pytest.mark.parametrize("failure", ["webgl", "module"])
@pytest.mark.parametrize("width", [320, 1280])
def test_model_studio_says_it_cannot_draw_without_webgl(molecule_chromium, failure, width):
    """🧊 #627: in a browser without WebGL the studio says it cannot draw (and still keeps 💾), never "描画しました" over Plotly's notice."""
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 800}, accept_downloads=True) as context:
        page = context.new_page()
        errors, modules = [], []
        page.route("**/pyodide*", lambda route: route.abort())
        if failure == "webgl":
            page.add_init_script("""{const get = HTMLCanvasElement.prototype.getContext;
                HTMLCanvasElement.prototype.getContext = function (kind, ...rest) { return /webgl/.test(kind) ? null : get.call(this, kind, ...rest); };}""")
        else:
            page.route("**/vendor/plotly.js", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: modules.append(request.url) if request.url.endswith("/vendor/plotly.js") else None)
        page.goto(f"{origin}/tools/#model-studio")
        status = page.locator("#model-status")
        # Preserve #1268's specific warning and make the existing actionable fallback explicit.
        guidance = "編集と 💾 保存は続けられます。"
        warning = "このブラウザでは立体を表示できません（WebGL が必要です）。別のブラウザや端末でお試しください。"
        expected = f"{warning} {guidance}" if failure == "webgl" else guidance
        expect(status).to_have_text(expected, timeout=30000)
        assert page.locator("#model-save").evaluate("el => el.hidden") is False
        view = page.locator("#model-view")
        expect(view).to_have_attribute("data-state", "unavailable")
        expect(view).to_contain_text("WebGL が必要です" if failure == "webgl" else "描画の部品を読み込めませんでした")
        assert view.inner_text() != status.inner_text()
        expect(view).to_have_attribute("aria-label", view.inner_text())
        assert page.locator("#model-view").bounding_box()["height"] >= 240
        # Even with WebGL or Plotly missing, the accepted edited mesh remains downloadable.
        source = page.locator("#model-source")
        edited = json.loads(source.input_value())
        edited["z"][-1] += 0.25
        source.fill(json.dumps(edited))
        page.locator("#model-apply").click()
        expect(status).to_have_text(expected, timeout=30000)
        expect(view).to_have_attribute("data-state", "unavailable")
        save = page.locator('#tools-chrome [data-menu="save"]')
        save.locator(":scope > summary").click()
        with page.expect_download(timeout=30000) as download:
            save.locator('[data-chrome-io-row]').get_by_role("button", name="💾 メッシュ TOON").click()
        assert download.value.suggested_filename == "mesh3d.json"
        assert json.loads(Path(download.value.path()).read_bytes()) == edited
        assert bool(modules) == (failure == "module") and not errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's modules")
@pytest.mark.parametrize("width", [320, 1280])
def test_workshop_draws_with_scoped_common_input_history(molecule_chromium, width):
    """The public simulation numbers reuse the header's real history, never a second calculator or persistent store."""
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 800}, has_touch=width == 320) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#simulation")
        card = page.locator('[data-sim="heat"]')
        field = card.locator('input[type=number][data-param="T0"]')
        slider = card.locator('input[type=range][data-param="T0"]')
        menu = page.locator('.ui-chrome [data-menu="more"]')
        control = lambda key: _history_action(page, key)
        speaker = page.locator('[data-ui-read-start]')
        expect(speaker).to_have_attribute('aria-pressed','false')
        expect(speaker.locator('svg[data-ui-chrome-icon="volume"]')).to_have_attribute('stroke','currentColor')
        expect(speaker.locator('svg[data-ui-chrome-icon="volume"]')).to_have_attribute('aria-hidden','true')
        hit=speaker.bounding_box();assert hit and hit['width']>=39 and hit['height']>=39
        initial = field.input_value()
        expect(control('hold')).to_be_enabled(timeout=30000)
        expect(control('undo')).to_be_disabled()
        expect(card.locator('[data-pocket-history]')).to_be_hidden()
        expect(card.locator('input[type=range][data-ui-history-input]')).to_have_count(0)
        pin = menu.locator('[data-chrome-operation-panel] [data-ui-operation-pin]')
        pin.click()
        expect(pin).to_have_attribute('aria-pressed', 'true')
        for value in ('150', '180'):
            field.fill(value); field.blur()
            expect(slider).to_have_value(value)
        expect(control('undo-2')).to_be_enabled()
        control('hold').click()
        slider.press('ArrowRight')
        expect(field).to_have_value('190')
        expect(control('undo')).to_be_enabled()
        before = page.evaluate('JSON.stringify(localStorage)')
        control('undo-2').click()
        expect(field).to_have_value('150'); expect(slider).to_have_value('150')
        control('redo-2').click()
        expect(field).to_have_value('190'); expect(slider).to_have_value('190')
        control('restore').click()
        expect(field).to_have_value('180'); expect(slider).to_have_value('180')
        page.wait_for_function("() => document.querySelector('[data-sim=heat] [data-figure]')?.data?.[0]?.zmax === 180", timeout=90000)
        assert page.evaluate('JSON.stringify(localStorage)') == before
        card.locator('[data-reset]').click()
        expect(field).to_have_value(initial)
        control('undo').click()
        expect(field).to_have_value('180'); expect(slider).to_have_value('180')
        control('redo').click()
        expect(field).to_have_value(initial)
        choose_library(page, 'simulation-case', 'central-force')
        expect(control('hold')).to_be_enabled()
        expect(control('undo')).to_be_disabled(); expect(control('restore')).to_be_disabled()
        choose_library(page, 'simulation-case', 'heat')
        expect(field).to_have_value(initial)
        page.evaluate("location.hash='home'")
        expect(pin).to_have_attribute('aria-pressed', 'false')
        expect(control('hold')).to_be_disabled(); expect(control('restore')).to_be_disabled()
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's modules")
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("delivery", ["delayed", "failure", "warm"])
def test_workshop_draws_quiz_preset_without_waiting_for_history(molecule_chromium, width, delivery):
    """Optional history never delays an authored preset or overwrites a newer native edit."""
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 800}, accept_downloads=True) as context:
        page = context.new_page()
        pending, errors = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        route_pattern = "**/vendor/pswb/js/input.js"
        if delivery != "warm":
            page.route(route_pattern, lambda route: pending.append(route))
        page.goto(f"{origin}/tools/#simulation", wait_until="domcontentloaded")
        card = page.locator('[data-sim="oral-dose"]')
        number = card.locator('input[type=number][data-param="T"]')
        slider = card.locator('input[type=range][data-param="T"]')
        control = lambda key: _history_action(page, key)
        if delivery == "warm":
            choose_library(page, "simulation-case", "oral-dose")
            expect(control("hold")).to_be_enabled(timeout=30000)
            number.fill("7"); number.blur()
        else:
            expect(page.locator('[data-sim="heat"] input[type=number][data-param="T0"]')).to_be_visible()
        choose_library(page, "simulation-case", "pharmacist-exam-quiz")
        questions = page.locator('[data-library-case="pharmacist-exam-quiz"] .ui-quiz-card')
        first = questions.first
        first.locator("[data-quiz-number]").fill("2")
        first.locator("[data-quiz-submit]").click()
        expect(first.locator("[data-quiz-feedback]")).to_have_text("正解")
        first.locator("[data-quiz-submit]").click()
        question = questions.nth(1)
        question.locator("fieldset input[type=radio]").nth(2).check()
        question.locator("[data-quiz-submit]").click()
        expect(question.locator("[data-quiz-feedback]")).to_have_text("正解")
        button = page.locator('[data-quiz-open-case="oral-dose"]').first
        assert json.loads(button.get_attribute("data-quiz-open-params"))["T"] == 8
        page.evaluate("""() => {
            window.quizScrolls=0;
            const original=Element.prototype.scrollIntoView;
            Element.prototype.scrollIntoView=function(...args) {
                if(this.matches('[data-library-of][data-library-case="oral-dose"]')) window.quizScrolls++;
                return original.apply(this,args);
            };
        }""")
        button.click()
        expect(page.locator("#simulation-case")).to_have_value("oral-dose")
        immediate = number.input_value()
        scrolls = page.evaluate("window.quizScrolls")
        if delivery != "warm":
            assert len(pending)==1
            number.fill("7"); number.blur()
            expect(slider).to_have_value("7")
            held=pending.pop()
            if delivery == "failure":
                held.abort()
            else:
                held.continue_()
            page.unroute(route_pattern)
            if delivery == "delayed":
                expect(control("hold")).to_be_enabled(timeout=30000)
            page.wait_for_function("""() => document.querySelector('[data-sim="oral-dose"]').pocket?.shown?.T === 7""", timeout=90000)
            expect(number).to_have_value("7"); expect(slider).to_have_value("7")
            assert page.evaluate("window.quizScrolls") == scrolls
        else:
            expect(control("undo")).to_be_enabled()
            control("undo").click()
            expect(number).to_have_value("7"); expect(slider).to_have_value("7")
            control("redo").click()
            expect(number).to_have_value("8"); expect(slider).to_have_value("8")
            page.wait_for_function("""() => document.querySelector('[data-sim="oral-dose"]').pocket?.shown?.T === 8""", timeout=90000)
            with page.expect_download(timeout=60000) as downloaded:
                card.locator("[data-csv]").evaluate("el=>el.click()")
            assert downloaded.value.suggested_filename == "oral-dose.csv"
            table = Path(downloaded.value.path()).read_text(encoding="utf-8-sig")
            assert len(table.splitlines()) == 242 and '血中濃度 (mg/L)' in table.splitlines()[0]
        assert immediate == "8" and scrolls == 1, (immediate, scrolls)
        card.locator("[data-reset]").click()
        expect(number).to_have_value("6"); expect(slider).to_have_value("6")
        if delivery != "failure":
            control("undo").click()
            expect(number).to_have_value("8" if delivery == "warm" else "7")
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's modules")
@pytest.mark.parametrize("width", [320, 1280])
def test_the_workshop_draws_and_recalculates_in_the_page(molecule_chromium, width):
    """🪄 tools/#simulation: the build's answers are drawn by MAKIMONO's Plotly with no Python; a moved condition is answered by the page's own
    Python room, the last figure staying dotted under the new one; 🎞️ time is Plotly's slider, 💾 the header saves the lines and the map."""
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 800}, accept_downloads=True) as context:
        page = context.new_page()
        errors, asked = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: asked.append(request.url.rpartition("/")[2]))
        page.goto(f"{origin}/tools/#simulation")
        heat = page.locator('[data-sim="heat"]')
        view = heat.locator("[data-figure]").first
        expect(heat.locator("[data-figure].js-plotly-plot")).to_have_count(3, timeout=30000)
        nav = heat.locator("[data-pocket-figure-nav]")
        tabs = nav.locator("[data-ui-artifact-tab]")
        expect(tabs).to_have_count(3)
        expect(tabs.first).to_have_attribute("aria-current", "page")
        plots = heat.locator("[data-figure]")
        before = plots.evaluate_all("views => views.map(v => JSON.stringify(v.data))")
        for theme in ("terminal", "github-like"):
            page.evaluate("t=>document.body.dataset.uiTheme=t", theme)
            tabs.last.click()
            expect(tabs.last).to_have_attribute("aria-current", "page")
            assert heat.locator(".pocket-observation .ui-shelf-row").evaluate("e=>e.scrollLeft") > 0
            pager = nav.locator("[data-ui-pager]")
            pin = nav.locator("[data-ui-operation-pin]")
            pin.click()
            pager.locator('[data-ui-pager-part="prev"]').click()
            expect(tabs.nth(1)).to_have_attribute("aria-current", "page")
            pager.locator('[data-ui-pager-part="next"]').click()
            expect(tabs.last).to_have_attribute("aria-current", "page")
            pin.click()
            tabs.first.click()
        assert plots.evaluate_all("views => views.map(v => JSON.stringify(v.data))") == before
        assert "plotly.js" in asked and "heat.json" in asked and "pyodide.mjs" not in asked
        trace = lambda: view.evaluate("g => ({peak: Math.max(...g.data[0].z.flat()), min: g.data[0].zmin, max: g.data[0].zmax})")
        first = trace()
        assert first["min"] == 0 and first["max"] == 100 and 0 < first["peak"] < 1        # 🌡️ 120 s: nearly cold, on the same scale
        view.evaluate("async g => { const {method, args} = g.layout.sliders[0].steps[0]; await (await import('./vendor/plotly.js')).default[method](g, ...args); }")
        page.wait_for_function("() => Math.max(...document.querySelector('[data-sim=heat] [data-figure]').data[0].z.flat()) === 100")

        def answered(card, name, value):
            card.locator(f"input[type=number][data-param='{name}']").fill(value)
            expect(card.locator("[role=status]")).to_contain_text("✅", timeout=90000)
        field = heat.locator("input[type=number][data-param='T0']")
        field.fill("180")
        expect(nav).to_be_hidden()
        answered(heat, "T0", "200")
        expect(nav).to_be_visible()
        expect(tabs).to_have_count(3)
        page.wait_for_function("() => document.querySelector('[data-sim=heat] [data-figure]').data[0].zmax === 200")
        assert "pyodide.mjs" in asked and "python.json" in asked
        lines = heat.locator("[data-figure]").nth(1)
        assert lines.evaluate("g => g.data.map(one => one.line.dash)") == ["dot", "dot", "solid", "solid"]
        assert lines.evaluate("g => Math.max(...g.data[2].y)") == 200 and "はじめの温度" in heat.inner_text()

        choose_library(page, "simulation-case", "central-force")
        central = page.locator('[data-sim="central-force"]')
        central_plots = central.locator("[data-figure].js-plotly-plot")
        expect(central_plots).to_have_count(4, timeout=30000)
        central_tabs = central.locator("[data-pocket-figure-nav] [data-ui-artifact-tab]")
        expect(central_tabs).to_have_count(4)
        central_tabs.nth(2).click()
        expect(central_tabs.nth(2)).to_have_attribute("aria-current", "page")
        orbit = central_plots.nth(2)
        initial = orbit.evaluate("g=>g.data.map(t=>[t.x,t.y])")
        assert len(initial) == 2 and all(x[0] == 1 and y[0] == 0 for x, y in initial)
        assert orbit.evaluate("g=>g.layout.yaxis.scaleanchor === 'x' && g.layout.yaxis.scaleratio === 1")
        assert central_plots.nth(1).evaluate("g=>g.data[0].y[0] === 0 && g.layout.yaxis.title.text.includes('µm')")
        central_tabs.last.click()
        expect(central_tabs.last).to_have_attribute("aria-current", "page")
        potential = central_plots.last
        initial_energy = potential.evaluate("g=>g.data.map(t=>[t.x,t.y])")
        assert len(initial_energy) == 3 and initial_energy[2][0] == [1] and initial_energy[2][1] == [pytest.approx(-.375)]
        assert potential.evaluate("g=>g.data[2].mode==='markers' && g.data[1].y.every(v=>v===-.375)")
        answered(central, "n", "2")
        page.wait_for_function("()=>document.querySelectorAll('[data-sim=central-force] [data-figure]')[2]?.data?.length===4")
        page.wait_for_function("()=>document.querySelectorAll('[data-sim=central-force] [data-figure]')[3]?.data?.length===6")
        assert potential.evaluate("g=>g.data.slice(0,3).map(t=>[t.x,t.y])") == initial_energy
        markers = potential.evaluate("g=>g.data[5]")
        assert markers["mode"] == "markers" and markers["x"] == pytest.approx([1/7, 1]) and markers["y"] == pytest.approx([-.875, -.875])
        central_tabs.nth(2).click()
        assert orbit.evaluate("g=>g.data.map(t=>t.line.dash)") == ["dot", "dot", "solid", "solid"]
        assert orbit.evaluate("g=>g.data.slice(0,2).map(t=>[t.x,t.y])") == initial
        assert orbit.evaluate("g=>g.data.slice(2).every(t=>t.x[0]===1 && t.y[0]===0)")
        assert orbit.evaluate("g=>g.data[2].x.at(-1)!==g.data[0].x.at(-1)")
        expect(central_tabs).to_have_count(4)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")

        choose_library(page, "simulation-case", "dilution")
        dilution = page.locator('[data-sim="dilution"]')
        expect(dilution.locator("[data-figure].js-plotly-plot")).to_have_count(1)
        expect(dilution.locator("[data-pocket-figure-nav]")).to_have_count(0)
        answered(dilution, "V2", "50")
        expect(dilution.locator("[data-result]")).to_contain_text("50 mg ÷ 50 mL")
        expect(dilution.locator("[data-result] strong")).to_have_text("1")
        assert dilution.locator("[data-figure]").evaluate("g => g.data.at(-1).x[0]") == 50   # 📍

        def saved(row):
            menu = page.locator('#tools-chrome [data-menu="save"]')
            if not menu.evaluate("el => el.open"):
                menu.locator(":scope > summary").click()
            with page.expect_download(timeout=60000) as got:
                menu.get_by_role("button", name=row, exact=True).click()
            return got.value.suggested_filename, Path(got.value.path()).read_bytes()
        name, table = saved("💾 CSV")
        assert name == "dilution.csv" and table.decode("utf-8-sig").splitlines()[0] == '"うすめたあとの量 (mL)","できる濃度 (mg/mL)"'
        choose_library(page, "simulation-case", "forest")
        expect(page.locator('[data-sim="forest"] [data-figure].js-plotly-plot')).to_have_count(2)
        name, gif = saved("💾 GIF")
        assert name == "forest.gif" and gif.startswith(b"GIF89a") and len(gif) > 10_000

        choose_library(page, "simulation-case", "orbit")
        expect(page.locator('[data-sim="orbit"] .gl-container').first).to_be_attached(timeout=30000)
        # 🆔 drawn, the screen still has no id twice: 🌌 the 3D plot keeps no Plotly id="scene" (#620)
        assert page.evaluate("(ids => ids.filter((id, i) => ids.indexOf(id) !== i))([...document.querySelectorAll('[id]')].map(el => el.id))") == []
        assert page.locator("#scene").count() == 0
        ising = page.locator("#simulation-ising-replay")
        expect(ising).to_be_hidden()
        choose_library(page, "simulation-case", "ising-chain")
        expect(ising.locator(".markdown-card")).to_have_count(32)
        expect(ising.locator(".markdown-card").last).to_contain_text("試行 32")
        expect(ising.locator('a[href="#pyramid-math-replay"]')).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's modules")
@pytest.mark.parametrize("width", [320, 1280])
def test_workshop_draws_magsafe_controlled_pose(molecule_chromium, width):
    """The shared hand changes only the existing TOON model inputs on release."""
    _magsafe_controlled_pose(molecule_chromium, width, cdp_touch=width == 320)


def _magsafe_controlled_pose(browser, width, *, cdp_touch, check_scroll=False):
    import math
    origin = os.environ["STUDIO_ORIGIN"]
    with browser.new_context(viewport={"width": width, "height": 844}, has_touch=width < 1000) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(f"{origin}/tools/#simulation-magsafe").ok
        card = page.locator('[data-sim="magsafe"]')
        pose = card.locator("[data-magsafe-pose]")
        moving = pose.locator("[data-magsafe-movable]")
        field = card.locator('input[type=number][data-param="r"]')
        angle = card.locator('input[type=number][data-param="θ"]')
        plots = card.locator("[data-figure].js-plotly-plot")
        expect(plots).to_have_count(2, timeout=60000)
        expect(pose).to_be_visible()
        expect(field).to_have_value("8")
        expect(angle).to_have_value("20")
        expect(moving).to_have_attribute("transform", "translate(8 0) rotate(-20)")
        if check_scroll:
            # WebKit has no CDP touch-drag API. Use a real wheel outside the pose and native mouse/Shift inside it.
            heading = card.locator("h2")
            heading.scroll_into_view_if_needed()
            box = heading.bounding_box()
            page.mouse.move(box["x"] + box["width"]/2, box["y"] + box["height"]/2)
            y, room = page.evaluate("() => [scrollY, document.documentElement.scrollHeight - innerHeight]")
            assert room > 0
            page.mouse.wheel(0, 160 if y < room-20 else -160)
            page.wait_for_function("y => Math.abs(scrollY-y)>1", arg=y, timeout=5000)
            expect(field).to_have_value("8")
            expect(angle).to_have_value("20")
        pose.scroll_into_view_if_needed()
        point = lambda x, y: pose.evaluate(
            "(e,p)=>{const q=new DOMPoint(...p).matrixTransform(e.getScreenCTM());return {x:q.x,y:q.y}}", [x,y])
        start, end = point(8, 0), point(0, 0)
        if check_scroll and width < 1000:
            # A real WebKit touch tap (not multi-touch or physical iPhone) must leave the model unchanged.
            page.touchscreen.tap(start["x"], start["y"])
            expect(field).to_have_value("8")
            expect(angle).to_have_value("20")
            start, end = point(8, 0), point(0, 0)
        scroll_before = page.evaluate("scrollY")
        if cdp_touch:
            touch = context.new_cdp_session(page)
            event = lambda kind, *points: touch.send("Input.dispatchTouchEvent", {"type":kind,"touchPoints":list(points)})
            event("touchStart", start)
            event("touchMove", end)
        else:
            page.mouse.move(start["x"], start["y"])
            page.mouse.down()
            page.mouse.move(end["x"], end["y"], steps=4)
        expect(moving).to_have_attribute("transform", "translate(0 0) rotate(-20)")
        expect(field).to_have_value("8")
        if check_scroll:
            assert abs(page.evaluate("scrollY") - scroll_before) <= 1
        if cdp_touch:
            event("touchEnd")
        else:
            page.mouse.up()
        expect(field).to_have_value("0")
        expect(card.locator("[role=status]")).to_contain_text("✅", timeout=150000)
        page.wait_for_function("document.querySelector('[data-sim=magsafe] [data-figure]').data.at(-1).x[0] === 0")
        expected = plots.evaluate_all("gs=>gs.map(g=>({x:g.data.at(-1).x[0],y:g.data.at(-1).y[0],dash:g.data[0].line.dash}))")
        assert [one["x"] for one in expected] == [0,0]
        assert [one["dash"] for one in expected] == ["dot","dot"]
        assert expected[0]["y"] == pytest.approx(-10 - 4 * math.exp(-.8**2), abs=.001)
        assert expected[1]["y"] == 0
        # A cancelled drag, including a route change while held, never commits.
        start, end = point(0,0), point(-8,0)
        if cdp_touch:
            event("touchStart", start)
            event("touchMove", end)
            expect(moving).to_have_attribute("transform", "translate(-8 0) rotate(-20)")
            event("touchCancel")
        else:
            page.mouse.move(start["x"],start["y"])
            page.mouse.down()
            page.mouse.move(end["x"],end["y"], steps=4)
            expect(moving).to_have_attribute("transform", "translate(-8 0) rotate(-20)")
            pose.evaluate("e=>e.dispatchEvent(new PointerEvent('pointercancel',{bubbles:true}))")
            page.mouse.up()
        expect(moving).to_have_attribute("transform", "translate(0 0) rotate(-20)")
        expect(field).to_have_value("0")
        center = point(0,0)
        if cdp_touch:
            right = {"x":center["x"]+30,"y":center["y"]}
            turned = {"x":center["x"]+30*math.cos(math.radians(20)),"y":center["y"]+30*math.sin(math.radians(20))}
            event("touchStart", {**center,"id":1})
            event("touchStart", {**center,"id":1}, {**right,"id":2})
            event("touchMove", {**center,"id":1}, {**turned,"id":2})
        else:
            page.keyboard.down("Shift")
            page.mouse.move(center["x"],center["y"])
            page.mouse.down()
            page.mouse.move(center["x"]+40,center["y"],steps=5)
        expect(moving).to_have_attribute("transform", "translate(0 0) rotate(0)")
        expect(angle).to_have_value("20")
        if cdp_touch:
            event("touchEnd")
        else:
            page.mouse.up()
            page.keyboard.up("Shift")
        expect(angle).to_have_value("0")
        expect(card.locator("[role=status]")).to_contain_text("✅",timeout=150000)
        page.wait_for_function("document.querySelector('[data-sim=magsafe] [data-figure]').data.at(-1).y[0] === -14")
        # A route change also invalidates any active gesture.
        start,end=point(0,0),point(8,0)
        if cdp_touch:
            event("touchStart",start)
            event("touchMove",end)
        else:
            page.mouse.move(start["x"],start["y"])
            page.mouse.down()
            page.mouse.move(end["x"],end["y"],steps=4)
        expect(moving).to_have_attribute("transform", "translate(8 0) rotate(0)")
        retained_field = field.element_handle()
        page.evaluate("location.hash='#rotation-studio'")
        expect(card).not_to_be_visible()
        if cdp_touch:
            event("touchEnd")
        else:
            page.mouse.up()
        assert retained_field.evaluate("e=>e.value") == "0"
        retained_field.dispose()
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's modules")
@pytest.mark.parametrize("width", [320, 390, 1280])
def test_magsafe_deep_link_renders_both_observations(molecule_chromium, width):
    """Actual published conditions and plot viewport contract (#1103); no claim of hardware capture."""
    _magsafe_deep_link(molecule_chromium, width)


def _magsafe_deep_link(browser, width):
    import math
    origin = os.environ["STUDIO_ORIGIN"]
    with browser.new_context(viewport={"width": width, "height": 844}, has_touch=width < 1000) as context:
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: requests.append(request.url))
        assert page.goto(f"{origin}/tools/#simulation-magsafe").ok
        card = page.locator('[data-sim="magsafe"]')
        expect(card).to_be_visible()
        expect(page.locator("#simulation-case")).to_have_value("magsafe")
        plots = card.locator("[data-figure].js-plotly-plot")
        expect(plots).to_have_count(2, timeout=60000)
        assert "MagSafe" in card.locator("h2").inner_text()
        assert card.locator("[data-calculation] [data-result]").count() == 1
        assert card.locator("[data-calculation] tbody tr").count() == 4
        trace_values = plots.evaluate_all("gs => gs.map(g => ({n:g.data.map(t=>t.x.length),x:g.data[1].x[0],y:g.data[1].y[0]}))")
        assert [one["n"] for one in trace_values] == [[61, 1], [61, 1]]
        assert [one["x"] for one in trace_values] == [8, 8]
        assert trace_values[0]["y"] == pytest.approx(-10 * math.exp(-1) - 4 * math.exp(-(.8 ** 2)), abs=.001)
        assert trace_values[1]["y"] == pytest.approx(-2 * 10 * 8 / 64 * math.exp(-1), abs=.001)
        assert not any("pyodide.mjs" in url for url in requests)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        if width == 320:
            strip = card.locator("ul.ui-shelf-row").first
            receipt = strip.evaluate("""async e => {
                e.scrollLeft = e.scrollWidth;
                await new Promise(resolve => setTimeout(resolve, 500));
                return {end:e.scrollLeft, available:e.scrollWidth-e.clientWidth};
            }""")
            assert receipt["available"] > 0 and abs(receipt["end"] - receipt["available"]) <= 2, receipt
            card.locator('input[type=number][data-param="r"]').fill("0")
            expect(card.locator("[role=status]")).to_contain_text("✅", timeout=150000)
            assert any("pyodide.mjs" in url for url in requests)
            changed = plots.evaluate_all("gs => gs.map(g => ({dash:g.data[0].line.dash,x:g.data.at(-1).x[0],y:g.data.at(-1).y[0]}))")
            assert [one["dash"] for one in changed] == ["dot", "dot"]
            assert [one["x"] for one in changed] == [0, 0]
            assert changed[0]["y"] == pytest.approx(-10 - 4 * math.exp(-(.8 ** 2)), abs=.001)
            assert changed[1]["y"] == 0
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's modules")
@pytest.mark.skipif("webkit" not in os.environ.get("STUDIO_BROWSERS", "chromium").split(","), reason="Requires the existing Pages WebKit lane")
@pytest.mark.parametrize("width", [320, 390, 1280])
def test_magsafe_webkit(playwright, width):
    """WebKit layout and real pointer/touch-tap simulation; neither CDP nor physical iPhone evidence."""
    with playwright.webkit.launch() as browser:
        _magsafe_deep_link(browser, width)
        if width != 390:
            _magsafe_controlled_pose(browser, width, cdp_touch=False, check_scroll=True)
        assert not browser.contexts, "a MagSafe WebKit context leaked"


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's modules")
@pytest.mark.parametrize("width", [320, 1280])
def test_workshop_draws_dome_continuous_ring_tension(molecule_chromium, width):
    """The existing dome's two charts remain; its exact-source SSIS scalar updates in Pyodide."""
    import math
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=width < 1000) as context:
        page = context.new_page()
        errors, asked = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: asked.append(request.url.rpartition("/")[2]))
        assert page.goto(f"{origin}/tools/#simulation-brunelleschi-dome").ok
        card = page.locator('[data-sim="brunelleschi-dome"]')
        expect(card).to_be_visible()
        expect(page.locator("#simulation-case")).to_have_value("brunelleschi-dome")
        plots = card.locator("[data-figure].js-plotly-plot")
        expect(plots).to_have_count(2, timeout=60000)
        ring = card.get_by_role("row").filter(has_text="連続リング張力（膜理論）")
        expect(ring).to_have_count(1)
        expect(ring.locator(".md-unit")).to_have_text("kN")
        field = card.locator('input[type=number][data-param="φ"]')
        for angle in (0, 60):
            field.fill(str(angle))
            page.wait_for_function(
                """angle => document.querySelector('[data-sim="brunelleschi-dome"]').pocket?.shown?.["φ"] === angle""",
                arg=angle, timeout=150000)
            expect(card.locator("[role=status]")).to_contain_text("✅", timeout=150000)
            phi = math.radians(angle)
            expected = 8*21**2*math.sin(phi)*math.cos(phi)/(1+math.cos(phi))
            assert float(ring.locator("strong").inner_text().replace(",", "")) == pytest.approx(expected, abs=.5)
            expect(plots).to_have_count(2)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert "pyodide.mjs" in asked and "python.json" in asked
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's modules")
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_workshop_draws_serial_transfer_equal_and_near_rates(molecule_chromium, width, scheme):
    """Actual Python-room recomputation and DRAW/Plotly traces, not merely the generated build JSON."""
    import math
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 850}, color_scheme=scheme) as context:
        page = context.new_page()
        errors, asked = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: asked.append(request.url.rpartition("/")[2]))
        page.goto(f"{origin}/tools/#simulation")
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator("> summary").click()
        theme = "github-like" if scheme == "light" else "terminal"
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        settings.locator("> summary").click()

        def change(card, name, value):
            card.locator(f"input[type=number][data-param='{name}']").fill(str(value))
            page.wait_for_function(
                """({topic, name, value}) => document.querySelector('[data-sim="' + topic + '"]').pocket?.shown?.[name] === value""",
                arg={"topic": card.get_attribute("data-sim"), "name": name, "value": value}, timeout=90000)
            expect(card.locator("[role=status]")).to_contain_text("✅", timeout=90000)

        for topic, field, setup_field, setup_value, equal, t_label, peak_text, expected in (
                ("decay-chain", "T_B", "T_A", 6, 6.0, "娘が最も多い時刻（式・全時間）", "36.79", "8.656"),
                ("oral-dose", "k_a", "T", 1, math.log(2), "最高濃度の時刻（式・全時間）", "0.9197", "1.443")):
            choose_library(page, "simulation-case", topic)
            card = page.locator(f'[data-sim="{topic}"]')
            expect(card.locator("[data-figure].js-plotly-plot")).to_have_count(1 if topic == "decay-chain" else 2, timeout=30000)
            change(card, setup_field, setup_value)
            # Exact equality followed by one representable step on both sides.
            for value in (equal, math.nextafter(equal, 0.), math.nextafter(equal, math.inf)):
                if float(card.locator(f"input[type=number][data-param='{field}']").input_value()) != value:
                    change(card, field, value)
                expect(card.get_by_role("row").filter(has_text=t_label).locator("strong")).to_have_text(expected)
                expect(card.locator("[data-result] strong")).to_have_text(peak_text)
                assert "—" not in card.locator(".pocket-check").inner_text()
                traces = card.locator("[data-figure]").first.evaluate(
                    """g => g.data.filter(one => one.line.dash !== 'dot').map(one => ({
                    count: one.x.length, finite: one.y.every(Number.isFinite), peak: Math.max(...one.y)}))""")
                assert traces and all(t["count"] == 241 and t["finite"] for t in traces)
                peak = traces[1 if topic == "decay-chain" else 0]["peak"]
                assert peak == pytest.approx(float(peak_text), rel=.02)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert "pyodide.mjs" in asked and "python.json" in asked
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
def test_switching_tools_again_adds_nothing_to_the_screen(molecule_chromium, request):
    """♻️ tools/#maps … #pyramid-sort-wave three times (#689, PSWB views.js #593): a joined view leaves the document once its scripts ran
    and comes back as it was left, so every tour counts the same inline <script> at every stop, and the third the same <style>, <canvas>
    and <img> as the second (the first may still meet a library's one-time sheet in <head>, such as Plotly's), no other view's canvas or picture stays in the document, no id is twice on the screen but a world's own (no Plotly
    id="scene" either), and nothing throws: the tools that look up their own nodes later find them while another view shows.
    🏠 leaves the document too, so every stop holds one <main> (#743). A stop is counted once the view says its scripts ran
    (PSWB views.js data-ui-view-ran), not while its last module is still loading (#worlds 21→22 on the first tour, #743). 📚 What a
    library writes into <head> once (Plotly's plotly.js-style-global and its MapLibre sheet, ~83 KB, when #simulation first loads it)
    is one-time and bounded: after the first tour every stop holds the same <head> sheets, each once.
    🧾 The counts go to the log (and $STUDIO_CLIPBOARD_EVIDENCE/tools-switching.json)."""
    origin = os.environ["STUDIO_ORIGIN"]
    count = """name => { const ids = [...document.querySelectorAll('[id]')].map(n => n.id), view = document.getElementById(name);
      const others = [...document.querySelectorAll('[data-ui-view]')].filter(v => v !== view && !v.querySelector('iframe'));
      return {script: document.querySelectorAll('script:not([src])').length, style: document.querySelectorAll('style').length,
        main: document.querySelectorAll('main').length, named: [...document.head.querySelectorAll('style[id]')].map(s => s.id),
        canvas: document.querySelectorAll('canvas').length, img: document.querySelectorAll('img').length,
        left: others.reduce((n, v) => n + v.querySelectorAll('canvas,img').length, 0),
        twice: [...new Set(ids.filter((id, i) => ids.indexOf(id) !== i))].sort(),
        sheets: [...document.head.querySelectorAll('style')].map(s => s.id || s.dataset.ui || s.textContent.slice(0, 32))}; }"""
    with molecule_chromium.new_context(viewport={"width": 1280, "height": 800}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#home")
        names = page.evaluate("[...document.querySelectorAll('[data-ui-view]')].map(v => v.id)")
        tour = names[names.index("maps"):names.index("pyramid-sort-wave") + 1]
        rounds = []
        for _ in range(3):
            stops = {}
            for name in tour:
                page.evaluate("name => { location.hash = name }", name)
                page.wait_for_function("name => uiViews.current === name && !document.getElementById(name).hidden", arg=name)
                page.wait_for_function("name => document.getElementById(name).hasAttribute('data-ui-view-ran')", arg=name, timeout=30000)   # ▶️ its scripts ran
                # 💤 the views left behind are out of the document (a framed one back to its <template>, one with a frame stays)
                page.wait_for_function("""([name, tour]) => tour.map(id => document.getElementById(id)).every(v => v.id === name || v.hidden &&
                    (v.querySelector('iframe') || [...v.children].every(c => c.localName === 'template')))""", arg=[name, tour], timeout=30000)
                if name == "worlds":
                    # 🪐 Wait for the joined view's script queue, not a race against its first visit.
                    # The provider marker is not success: the counts and page errors are still checked below.
                    expect(page.locator("#worlds")).to_have_attribute("data-ui-view-ran", "", timeout=30000)
                else:
                    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                stops[name] = page.evaluate(count, name)
            rounds.append(stops)
        first, second, third = rounds
        lines = [f"{name}: " + " ".join(f"{key}={first[name][key]}→{second[name][key]}→{third[name][key]}" for key in ("script", "style", "canvas", "img", "left", "main"))
                 + f" twice={len(third[name]['twice'])}" for name in tour]
        request.config.pluginmanager.get_plugin("terminalreporter").write_line("\n♻️ /tools/ switching (1st→2nd→3rd tour)\n" + "\n".join(lines))
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "tools-switching.json").write_text(json.dumps(rounds, ensure_ascii=False, indent=1), encoding="utf-8")
        world = set(first["worlds"]["twice"])                                        # 🪐 the world's own repeated spot ids (its content)
        for name in tour:
            assert first[name]["script"] == second[name]["script"] == third[name]["script"], (name, first[name], third[name])
            assert {key: third[name][key] for key in ("style", "canvas", "img", "sheets")} == \
                {key: second[name][key] for key in ("style", "canvas", "img", "sheets")}, (name, second[name], third[name])
            assert first[name]["style"] - len(first[name]["sheets"]) == second[name]["style"] - len(second[name]["sheets"]), (name, first[name], second[name])   # only <head> met a sheet once
            assert third[name]["left"] == 0, (name, third[name])
            assert first[name]["main"] == second[name]["main"] == third[name]["main"] == 1, (name, first[name], third[name])   # 🏠's <main> left too
            # 📚 the library sheets in <head>: written once in the first tour, then the same at every stop, none twice
            assert second[name]["sheets"] == third[name]["sheets"] == first[tour[-1]]["sheets"], (name, first[tour[-1]]["sheets"], third[name]["sheets"])
            assert len(set(third[name]["named"])) == len(third[name]["named"]), (name, third[name]["named"])
            assert "scene" not in third[name]["twice"] and set(third[name]["twice"]) <= (world if name == "worlds" else set()), (name, third[name]["twice"])
        assert not errors, errors



@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width,theme", [(320, "modern"), (320, "github-like"), (1280, "modern"), (1280, "github-like")])
def test_virtual_toys_group_uses_existing_quiz_and_preserves_old_routes(staged_chromium, width, theme):
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": width, "height": 848}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#home")
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        settings.locator(":scope > summary").click()
        entry = page.locator('#home a[href="#etch-sketch"]')
        expect(entry).to_contain_text("バーチャル玩具")
        entry.click()
        expect(page.locator("#etch-sketch-demo")).to_be_visible()
        group = page.locator('[data-ui-view-group="etch-sketch"]')
        expect(group).to_be_visible()
        group.locator('[data-ui-nav="pixel-toy"]').click()
        view = page.locator('#pixel-toy')
        expect(view).to_have_attribute("data-ui-view-ran", "", timeout=30000)
        random_puzzle = view.locator("#pixel-toy-random")
        expect(random_puzzle).to_have_attribute("data-random-mounted", "", timeout=30000)
        expect(view.locator("[data-quiz-mounted]")).to_have_count(5)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        external = []
        page.on("request", lambda request: external.append(request.url) if not request.url.startswith(origin + "/") else None)

        # The random drawing is stable during play and retry. Infer the answer
        # independently from the rendered rectangles, not data-quiz-answer.
        def visible_shape(svg):
            return svg.evaluate("""el => [...el.querySelectorAll("rect")].map(r=>[r.getAttribute("x"),r.getAttribute("y")].join(":")).sort().join(",")""")

        def drawn_puzzle():
            target = visible_shape(random_puzzle.locator("[data-random-target] svg"))
            choices = [visible_shape(random_puzzle.locator(f'svg[data-pixel-toy-choice="{letter}"]')) for letter in "ABC"]
            assert len(set(choices)) == 3 and choices.count(target) == 1
            return target, choices

        first_target, first_choices = drawn_puzzle()
        answer = first_choices.index(first_target)
        quiz = random_puzzle.locator("[data-ui-quiz]")
        card = quiz.locator(".ui-quiz-card")
        wrong = (answer + 1) % 3
        card.locator(f'svg[data-pixel-toy-choice="{chr(65 + wrong)}"]').click()
        card.locator("[data-quiz-submit]").click()
        expect(card).to_have_attribute("data-quiz-state", "wrong")
        card.locator("[data-quiz-submit]").click()
        quiz.locator("[data-quiz-retry]").click()
        assert drawn_puzzle() == (first_target, first_choices)
        card.locator(f'svg[data-pixel-toy-choice="{chr(65 + answer)}"]').click()
        card.locator("[data-quiz-submit]").click()
        expect(card).to_have_attribute("data-quiz-state", "correct")
        random_puzzle.locator("[data-random-new]").click()
        new_target, new_choices = drawn_puzzle()
        assert new_target != first_target
        expect(card.locator("input:checked")).to_have_count(0)
        expect(card.locator("[data-quiz-feedback]")).to_be_hidden()

        for key, answer in (("shape", 1), ("palette", 2), ("pattern", 0), ("picture", 2)):
            puzzle = view.locator(f"#pixel-toy-{key}")
            expect(puzzle.locator("svg[data-pixel-toy-choice]")).to_have_count(3)
            quiz = puzzle.locator("[data-ui-quiz]")
            card = quiz.locator(".ui-quiz-card")
            wrong = (answer + 1) % 3
            quiz.locator("[data-quiz-hint]").click()
            expect(quiz.locator('[data-quiz-hint-text="1"]')).to_be_visible()
            card.locator(f'svg[data-pixel-toy-choice="{chr(65 + wrong)}"]').click()
            expect(card.locator(f'input[value="{wrong}"]')).to_be_checked()
            card.locator("[data-quiz-submit]").click()
            expect(card).to_have_attribute("data-quiz-state", "wrong")
            card.locator("[data-quiz-submit]").click()
            expect(quiz.locator("[data-quiz-summary]")).to_be_visible()
            quiz.locator("[data-quiz-retry]").click()
            card.locator(f'svg[data-pixel-toy-choice="{chr(65 + answer)}"]').click()
            expect(card.locator(f'input[value="{answer}"]')).to_be_checked()
            card.locator("[data-quiz-submit]").click()
            expect(card).to_have_attribute("data-quiz-state", "correct")
            expect(card.locator("[data-quiz-feedback]")).to_have_text("正解")
        assert not external, external  # The toy needs no remote resources during play.
        group.locator('[data-ui-nav="tetris-board"]').click()
        expect(page.locator("#tetris-board-demo")).to_be_visible()
        group.locator('[data-ui-nav="etch-sketch"]').click()
        expect(page.locator("#etch-sketch-demo")).to_be_visible()
        group.locator('[data-ui-nav="pixel-toy"]').click()
        expect(random_puzzle).to_be_visible()
        assert drawn_puzzle() == (new_target, new_choices)
        assert not errors, errors

@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width,theme", [
    (390, "modern"), (320, "terminal"), (320, "github-like"),
    (1280, "terminal"), (1280, "github-like"),
])
def test_switching_tools_audits_all_workshops(molecule_chromium, request, width, theme):
    """#442: one pass over every current workshop, with BTK's active-view audit.

    The provider's existing data-ui-view-ran and frame-ready markers are
    readiness, not proof of visual correctness. Preserve the old three-tour
    DOM-growth test. Candidate counts (e.g. literal code examples or intended
    local scrolling) are evidence, not an invented universal failure rule.
    """
    from btklib.platform_adapter import contains_box, layout_checkpoint, view_audit_checkpoint

    origin = os.environ["STUDIO_ORIGIN"]
    folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results")
    folder.mkdir(parents=True, exist_ok=True)
    receipt = folder / f"workshop-runtime-audit-{width}-{theme}.json"
    rows = []
    with molecule_chromium.new_context(viewport={"width": width, "height": 848}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#home")
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        settings.locator(":scope > summary").click()
        names = page.locator("body > section[data-ui-view]").evaluate_all("nodes=>nodes.map(n=>n.id).filter(id=>id!=='home')")
        from scripts.front_page import PORTAL, portal_tools
        assert len(names) == len(set(names)) and set(names) == {tool["id"] for tool in portal_tools()}, names
        home_links = page.locator("#home a[href^='#']").evaluate_all("nodes=>nodes.map(n=>n.getAttribute('href'))")
        expected_links = [card["links"][0][1].rsplit("#", 1)[-1] for card in PORTAL]
        assert home_links == ["#" + name for name in expected_links], home_links
        assert len(expected_links) == len(set(expected_links)) and set(expected_links) <= set(names), expected_links
        for name in names:
            row = {"view": name, "width": width, "theme": theme, "ok": False}
            start_errors = len(errors)
            rows.append(row)
            try:
                page.evaluate("name => {location.hash=name}", name)
                page.wait_for_function(
                    "name => uiViews.current === name && !document.getElementById(name).hidden",
                    arg=name, timeout=30000)
                view = page.locator(f"body > section[data-ui-view][id='{name}']")
                expect(view).to_have_attribute("data-ui-view-ran", "", timeout=30000)
                frame = view.locator("iframe.ui-view-frame")
                row["frames"] = frame.count()
                if row["frames"]:
                    expect(frame).to_have_count(1)
                    expect(frame).to_have_attribute("data-ready", "1", timeout=30000)
                    row["frame_ready"] = True
                # The view marker means its script ran, not that the asynchronous
                # Plotly mesh render finished. Observe the same real ready state
                # as the dedicated model test before sampling animation frames.
                if name == "model-studio":
                    expect(view.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
                    expect(view.locator("#model-apply")).to_be_enabled(timeout=30000)
                    assert view.locator("#model-view").evaluate("el => el.data[0].type") == "mesh3d"
                    row["model_render_ready"] = True
                observation = view_audit_checkpoint(page, "body > section[data-ui-view]", name,
                    ready_attribute="data-ui-view-ran", scroll_selectors=[".ui-math-scroll", "[data-ui-design-region]"])
                row["observation"] = observation
                assert observation["ok"] and observation["observed"], observation
                assert not observation["horizontal_overflow"], observation
                if name == "round-face-studio":
                    editor = view.locator(".ui-face-editor")
                    toon = editor.locator("[data-face-toon]")
                    expect(toon).to_be_visible()
                    editor_box, toon_box = editor.bounding_box(), toon.bounding_box()
                    assert editor_box and toon_box and contains_box(editor_box, toon_box), (editor_box, toon_box)
                    row["round_face_toon_geometry"] = {"editor": editor_box, "toon": toon_box}
                # The outer probe cannot traverse the hosted document. Check the
                # actual slide SVG inside its already-ready frame, with the same
                # provider and no separate navigation. HTML img and SVG image
                # are different element types; the injected pair below exercises
                # only BTK's HTML image counters, not SVG image decoding.
                if name == "slide-studio":
                    expect(frame).to_have_count(1)
                    child = frame.element_handle().content_frame()
                    assert child is not None
                    stage = child.locator("#slides-stage")
                    svg = stage.locator("svg")
                    expect(stage).to_be_visible()
                    expect(svg).to_have_count(1)
                    expect(svg).to_be_visible()
                    stage_box, svg_box = stage.bounding_box(), svg.bounding_box()
                    assert stage_box and svg_box and contains_box(stage_box, svg_box), (stage_box, svg_box)
                    geometry = stage.evaluate("el=>({client:el.clientWidth, scroll:el.scrollWidth, svg_images:el.querySelectorAll('svg image').length})")
                    row["slide_stage_geometry"] = {"stage": stage_box, "svg": svg_box, **geometry}
                    assert geometry["scroll"] <= geometry["client"] + 1, geometry
                    before = view_audit_checkpoint(child, "#slides-stage", "slides-stage")
                    row["slide_frame_observation"] = before
                    assert before["ok"] and before["observed"] and not before["horizontal_overflow"], before
                    assert before["images"]["broken"] == 0, before
                    # Test-only local DOM witnesses: a decoded one-pixel image
                    # and invalid PNG bytes. No network request or saved edit.
                    child.evaluate("""() => {
                        const stage = document.getElementById('slides-stage');
                        for (const [id, src] of [
                          ['btk-slide-probe-loaded', 'data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20width%3D%221%22%20height%3D%221%22%2F%3E'],
                          ['btk-slide-probe-broken', 'data:image/png;base64,AA==']
                        ]) {
                            if (document.getElementById(id)) throw new Error('duplicate audit witness');
                            const im = document.createElement('img');
                            im.id = id; im.width = 1; im.height = 1; im.alt = '';
                            stage.append(im); im.src = src;
                        }
                    }""")
                    try:
                        child.wait_for_function("""() => ['btk-slide-probe-loaded','btk-slide-probe-broken']
                            .every(id => document.getElementById(id)?.complete)""")
                        injected = view_audit_checkpoint(child, "#slides-stage", "slides-stage")
                        outer = view_audit_checkpoint(page, "body > section[data-ui-view]", name,
                            ready_attribute="data-ui-view-ran")
                        row["slide_frame_witness"] = injected["images"]
                        assert injected["images"]["loaded"] == before["images"]["loaded"] + 1, injected
                        assert injected["images"]["broken"] == before["images"]["broken"] + 1, injected
                        assert outer["images"] == observation["images"], outer
                    finally:
                        child.evaluate("""() => ['btk-slide-probe-loaded','btk-slide-probe-broken']
                            .forEach(id => document.getElementById(id)?.remove())""")
                    restored = view_audit_checkpoint(child, "#slides-stage", "slides-stage")
                    assert restored["images"] == before["images"], restored
                # Common design setting: real open panel and actual control bounds.
                # A workshop without this option is explicitly not applicable.
                selector = '#tools-chrome [data-menu="settings"] select[data-chrome-choice$="-design"]'
                control = page.locator(selector)
                row["design_control_count"] = control.count()
                if row["design_control_count"]:
                    expect(control).to_have_count(1)
                    if not settings.evaluate("el=>el.open"):
                        settings.locator(":scope > summary").click()
                    expect(control).to_be_visible()
                    control.scroll_into_view_if_needed()
                    panel = settings.locator(":scope > .ui-world-panel")
                    assert contains_box(panel.bounding_box(), control.bounding_box()), (name, panel.bounding_box(), control.bounding_box())
                    row["design_layout"] = layout_checkpoint(page, [selector], duration_ms=48)
                    assert row["design_layout"]["ok"], row["design_layout"]
                    settings.locator(":scope > summary").click()
                row["page_error_count"] = len(errors) - start_errors
                assert row["page_error_count"] == 0
                row["ok"] = True
            except Exception as error:
                row["error"] = f"{type(error).__name__}: {str(error).splitlines()[0][:300]}"
            finally:
                receipt.write_text(json.dumps({"schema": "portfolio-workshop-audit/1", "complete": len(rows) == len(names),
                    "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        request.config.pluginmanager.get_plugin("terminalreporter").write_line(
            f"workshop audit {width}/{theme}: {sum(r['ok'] for r in rows)}/{len(names)}")
        assert all(row["ok"] for row in rows), [(r["view"], r.get("error")) for r in rows if not r["ok"]]


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
def test_switching_tools_takes_better_than_word_out_and_brings_its_preview_back(staged_chromium):
    """♻️ #763: 📝 #better-than-word held ~3,674 elements (1.46 MiB) in the document while #maps showed, because its preview
    frame kept the view in (PSWB views.js keeps a view with a nested frame, which would reload). The frame says
    data-ui-reloads, so the view leaves with it, and when the view comes back the frame is built again with the same
    document; the manuscript is kept. 📏 Its appearance row and controls stand 48px (8px steps)."""
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": 1280, "height": 936}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(error.stack or str(error)))
        assert page.goto(origin + "/tools/#better-than-word").ok
        expect(page.locator("#better-than-word")).to_have_attribute("data-ui-view-ran", "", timeout=30000)
        page.locator('[data-studio-inspector="rich-markdown-inspector"] > summary').click()
        heights = page.evaluate("""() => ['rich-markdown-element', 'rich-markdown-appearance-font', 'rich-markdown-appearance-size',
            'rich-markdown-appearance-color', 'rich-markdown-reset-appearance', 'rich-markdown-appearance-add', 'rich-markdown-layer']
            .map(id => [id, Math.round(document.getElementById(id).getBoundingClientRect().height)])""")
        assert all(height == 48 for _, height in heights), heights
        choose_library(page, "rich-markdown-case", "agent-terms-glossary")  # 📚 a shipped note with one article, shown in the live frame
        live = page.locator("#rich-markdown-live")
        expect(live).to_be_visible(timeout=60000)
        shown = page.frame_locator("#rich-markdown-live").locator("article")
        expect(shown).not_to_be_empty(timeout=60000)
        before, source = shown.inner_html(), page.locator("#rich-markdown-source").input_value()
        page.evaluate("location.hash = 'maps'")
        page.wait_for_function("uiViews.current === 'maps' && !document.getElementById('maps').hidden")
        page.wait_for_function("() => !document.getElementById('better-than-word').childNodes.length")   # 🧹 out, its frame with it
        assert page.evaluate("() => [document.getElementById('rich-markdown-live'), document.getElementById('rich-markdown-source')]") == [None, None]
        page.evaluate("location.hash = 'better-than-word'")
        page.wait_for_function("uiViews.current === 'better-than-word'")
        expect(live).to_be_visible()
        expect(shown).to_have_count(1, timeout=30000)                               # ↩️ built again, one article
        page.wait_for_function("html => document.getElementById('rich-markdown-live').contentDocument?.querySelector('article')?.innerHTML === html", arg=before, timeout=30000)
        assert page.locator("#rich-markdown-source").input_value() == source

        # Edit and leave in one browser turn, before the queued preview runs.
        # A detached status node must still be writable when that work completes.
        draft = "## Pending preview after a tool switch\n"
        expect(page.locator("#rich-markdown-status")).to_have_text("")
        page.evaluate("""draft => {
            const box = document.getElementById('rich-markdown-source');
            const status = document.getElementById('rich-markdown-status');
            status.textContent = 'queued preview';
            window.richPreviewFinishedWhileAway = false;
            const watch = new MutationObserver(() => {
                if (!box.isConnected && status.textContent === '') {
                    window.richPreviewFinishedWhileAway = true;
                    watch.disconnect();
                }
            });
            watch.observe(status, {childList: true, subtree: true, characterData: true});
            box.value = draft;
            box.dispatchEvent(new Event('input', {bubbles: true}));
            location.hash = 'maps';
        }""", draft)
        page.wait_for_function("() => !document.getElementById('better-than-word').childNodes.length")
        page.wait_for_function("window.richPreviewFinishedWhileAway === true", timeout=60000)
        page.evaluate("location.hash = 'better-than-word'")
        expect(page.locator("#rich-markdown-source")).to_have_value(draft)
        expect(shown.locator("h2")).to_have_text("Pending preview after a tool switch", timeout=60000)
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
def test_switching_tools_parked_map_initializes_once_after_module_arrives(staged_chromium):
    """A delayed module must bind only to its own reattached view, once."""
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": 1280, "height": 936}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(error.stack or str(error)))
        assert page.goto(origin + "/tools/#better-than-word").ok
        expect(page.locator("#better-than-word")).to_have_attribute("data-ui-view-ran", "", timeout=30000)
        page.locator('[data-studio-inspector="rich-markdown-inspector"] > summary').click()
        heights = page.evaluate("""() => ['rich-markdown-element', 'rich-markdown-appearance-font', 'rich-markdown-appearance-size',
            'rich-markdown-appearance-color', 'rich-markdown-reset-appearance', 'rich-markdown-appearance-add', 'rich-markdown-layer']
            .map(id => [id, Math.round(document.getElementById(id).getBoundingClientRect().height)])""")
        assert all(height == 48 for _, height in heights), heights
        choose_library(page, "rich-markdown-case", "agent-terms-glossary")  # 📚 a shipped note with one article, shown in the live frame
        live = page.locator("#rich-markdown-live")
        expect(live).to_be_visible(timeout=60000)
        shown = page.frame_locator("#rich-markdown-live").locator("article")
        expect(shown).not_to_be_empty(timeout=60000)
        before, source = shown.inner_html(), page.locator("#rich-markdown-source").input_value()
        # The maps module may arrive only after the real PSWB view timeout
        # parks its nodes. Hold its actual response, leave, then release while
        # the map root is absent. The old null-root design call throws here.
        pending = []
        route_pattern = "**/vendor/pswb/js/coordinate-route.js"
        page.route(route_pattern, lambda route: pending.append(route))
        with page.expect_request(route_pattern):
            page.evaluate("location.hash = 'maps'")
        page.wait_for_function("uiViews.current === 'maps' && !document.getElementById('maps').hidden")
        page.wait_for_function("() => !document.getElementById('better-than-word').childNodes.length")   # 🧹 out, its frame with it
        assert page.evaluate("() => [document.getElementById('rich-markdown-live'), document.getElementById('rich-markdown-source')]") == [None, None]
        assert len(pending) == 1
        page.evaluate("window.parkedMap = document.getElementById('map-design-panel'); location.hash = 'better-than-word'")
        page.wait_for_function("uiViews.current === 'better-than-word' && !document.getElementById('map-design-panel')", timeout=30000)
        pending.pop().continue_()
        page.unroute(route_pattern)
        page.evaluate("""async () => {
            await import('./vendor/pswb/js/coordinate-route.js');
            await import('./vendor/pswb/js/records.js');
        }""")
        assert not errors, errors
        expect(live).to_be_visible()
        expect(shown).to_have_count(1, timeout=30000)                               # ↩️ built again, one article
        page.wait_for_function("html => document.getElementById('rich-markdown-live').contentDocument?.querySelector('article')?.innerHTML === html", arg=before, timeout=30000)
        assert page.locator("#rich-markdown-source").input_value() == source

        # Revisit the same parked map (its scripts are not replayed): the
        # deferred setup must bind the actual coordinates and design controls.
        page.evaluate("location.hash = 'maps'")
        page.wait_for_function("uiViews.current === 'maps' && window.parkedMap === document.getElementById('map-design-panel')")
        expect(page.locator("#map-reference [data-route-result]")).to_be_visible()
        expect(page.locator("#map-reference [data-route-summary]")).to_contain_text("1.84 km / 南西 205.6°")
        page.locator("#map-reference [data-route-swap]").click()
        expect(page.locator("#map-reference [data-route-summary]")).to_contain_text("A: 新橋駅")
        page.locator("#map-reference [data-route-swap]").click()
        expect(page.locator("#map-reference [data-route-summary]")).to_contain_text("A: 東京駅")
        legacy = page.locator("#map-legacy")
        expect(page.locator("#map")).to_be_hidden()
        legacy.locator(":scope > summary").click()
        expect(page.locator("#map")).to_be_visible()
        legacy.locator(":scope > summary").click()
        expect(page.locator("#map")).to_be_hidden()
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        if not settings.evaluate("d=>d.open"):
            settings.locator("> summary").click()
        page.locator('[data-chrome-choice="maps-design"]').select_option("reading")
        expect(page.locator("#map-design-panel")).to_have_attribute("data-ui-design", "reading")
        if settings.evaluate("d=>d.open"):
            settings.locator("> summary").click()
        page.evaluate("location.hash = 'better-than-word'")
        page.wait_for_function("uiViews.current === 'better-than-word' && !document.getElementById('map-design-panel')")
        expect(shown).to_have_count(1, timeout=30000)
        page.wait_for_function("html => document.getElementById('rich-markdown-live').contentDocument?.querySelector('article')?.innerHTML === html", arg=before, timeout=30000)
        assert page.locator("#rich-markdown-source").input_value() == source

        page.evaluate("location.hash = 'maps'")
        page.wait_for_function("uiViews.current === 'maps' && window.parkedMap === document.getElementById('map-design-panel')")
        expect(page.locator("#map-design-panel")).to_have_attribute("data-ui-design", "reading")
        page.locator("#map-reference [data-route-swap]").click()
        expect(page.locator("#map-reference [data-route-summary]")).to_contain_text("A: 新橋駅")  # only one swap handler
        assert not errors, errors

@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_canvas_demo_designs_preserve_live_state(staged_chromium, request, width, scheme):
    """Each authored preset moves only safe existing controls: FFSS replay and Etch ink stay live."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    for app in ("pyramid-sort-wave", "tetris-board", "etch-sketch"):
        with staged_chromium.new_context(viewport={"width": width, "height": 900},
                                        color_scheme=scheme, reduced_motion="reduce") as context:
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"{origin}/tools/#{app}")
            root = page.locator(f'[data-ui-design-scope="{app}"]')
            demo = root.locator(f"#{app}-demo")
            canvas = demo.locator("canvas")
            workspace = demo.locator("[data-ui-design-workspace]")
            settings = page.locator('.ui-chrome [data-menu="settings"]')
            choice = settings.locator(f'[data-chrome-choice="{app}-design"]')
            expect(canvas).to_be_visible()
            expect(root).to_have_attribute("data-ui-design", "standard")
            expect(root.locator(f"#{app}-design-choice")).to_be_hidden()
            assert root.locator("h1, h2, strong").evaluate_all("es => es.map(e => e.textContent)").count(
                root.locator("h1").first.inner_text()) == 1                       # 🔢 one title per view (#807)
            if app == "tetris-board" and width >= 800:                           # 🧱 all of it above the 🚪 footer (#810)
                assert demo.evaluate("el => el.getBoundingClientRect().bottom") <= page.locator(
                    "footer.ui-door-foot").evaluate("el => el.getBoundingClientRect().top")
            if app == "pyramid-sort-wave" and width >= 800:                      # 🎛️ the controls show without scrolling (#810)
                assert demo.locator(".psw-controls").evaluate("el => el.getBoundingClientRect().bottom") <= page.locator(
                    "footer.ui-door-foot").evaluate("el => el.getBoundingClientRect().top")
            if app == "etch-sketch":                                             # 🎨 🫨 📳 in PSWB's red, not a greyed-out look
                assert demo.locator(".es-btn").evaluate_all("es => es.map(e => getComputedStyle(e).backgroundColor)") == [
                    "rgb(127, 29, 29)"] * 2
            if app == "pyramid-sort-wave":
                control = demo.locator("[data-psw-speed]")
                control.evaluate("el=>{el.value=64;el.dispatchEvent(new Event('input',{bubbles:true}))}")
                algorithm = demo.locator("[data-psw-algo]")
                bogo = algorithm.locator("option", has_text="Bogo Sort").get_attribute("value")
                algorithm.select_option(bogo)
                expect(demo.locator("[data-psw-status]")).to_have_text(re.compile("回で打ち切り"), timeout=30000)
                state = demo.locator("[data-psw-ops]")
                expected_ops = demo.locator("[data-psw-traces]").evaluate('el=>JSON.parse(el.textContent).find(t=>t.name==="Bogo Sort").operations')
                assert int(re.sub(r"[^0-9]", "", state.inner_text())) == expected_ops
                checked_control = control
            elif app == "tetris-board":
                control = demo.locator("[data-tb-speed]")
                control.evaluate("el=>{el.value=16;el.dispatchEvent(new Event('input',{bubbles:true}))}")
                state = demo.locator("[data-tb-read]")
                before = state.inner_text()
                demo.locator("[data-tb-play]").click()
                expect(state).not_to_have_text(before, timeout=10000)
                demo.locator("[data-tb-play]").click()
                checked_control = control
            else:
                checked_control = demo.locator(".es-motion")
                demo.focus()
                for _ in range(8):
                    page.keyboard.press("ArrowRight")
                state = demo.locator('[data-axis="x"]')
                expect(state).to_have_attribute("style", re.compile("--angle"))
            canvas.evaluate("el=>{window.demoDesignCanvas=el;window.demoDesignPixels=el.toDataURL()}")
            checked_control.evaluate("el=>{window.demoDesignControl=el;window.demoDesignValue=el.value}")
            before = state.get_attribute("style") if app == "etch-sketch" else state.inner_text()
            for preset in ("compact", "standard"):
                if not settings.evaluate("el=>el.open"):
                    settings.locator("> summary").click()
                choice.select_option(preset)
                expect(root).to_have_attribute("data-ui-design", preset)
                expect(root.locator(f"#{app}-design-choice")).to_have_value(preset)
                order = (["head", "controls", "stage"] if app == "pyramid-sort-wave" or preset == "compact" and app != "etch-sketch"
                         else ["head", "stage", "controls"])
                assert workspace.locator(":scope > [data-ui-design-region]").evaluate_all(
                    "es=>es.map(e=>e.dataset.uiDesignRegion)") == order
                assert canvas.evaluate("el=>el===window.demoDesignCanvas && el.toDataURL()===window.demoDesignPixels")
                assert checked_control.evaluate("el=>el===window.demoDesignControl && el.value===window.demoDesignValue")
                assert (state.get_attribute("style") if app == "etch-sketch" else state.inner_text()) == before
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            if settings.evaluate("el=>el.open"):
                settings.locator("> summary").click()
            if app == "pyramid-sort-wave":
                expect(algorithm).to_have_value(bogo)
                # Native graph disclosure and existing Markdown cards: the sort remains mounted.
                graph = root.locator("#pyramid-graph-replay")
                cards = graph.locator(".markdown-card")
                assert not graph.evaluate("el => el.open")
                graph.locator("> summary").click()
                expect(cards).to_have_count(11)
                expect(graph.locator(".markdown-cards")).to_have_css("overflow-x", "auto")
                cards.first.scroll_into_view_if_needed()
                expect(cards.first).to_be_in_viewport()
                expect(cards.first).to_contain_text("初期状態")
                cards.nth(9).scroll_into_view_if_needed()
                expect(cards.nth(9)).to_be_in_viewport()
                expect(cards.nth(9)).to_contain_text("古いキュー項目")
                cards.last.scroll_into_view_if_needed()
                expect(cards.last).to_be_in_viewport()
                expect(cards.last).to_contain_text("G: 4")
                expect(cards.last).to_contain_text("Z: —")
                cards.first.scroll_into_view_if_needed()
                expect(cards.first).to_be_in_viewport()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                graph.locator("> summary").click()
                math = root.locator("#pyramid-math-replay")
                assert not math.evaluate("el=>el.open")
                math.locator("> summary").click()
                expect(math.locator(".markdown-card")).to_have_count(77)
                expect(math.locator(".markdown-card").last).to_contain_text("32.")
                expect(math.locator('a[href="#simulation-ising-replay"]')).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                math.locator("> summary").click()
                expect(canvas).to_be_visible()
                assert canvas.evaluate("el=>el===window.demoDesignCanvas")
                expect(algorithm).to_have_value(bogo)
                demo.locator("[data-psw-next]").click()
                expect(algorithm).to_have_value(str(int(bogo) + 1))
                algorithm.select_option(index=algorithm.locator("option").count() - 1)
                demo.locator("[data-psw-next]").click()
                expect(algorithm).to_have_value("0")
                expect(control).to_have_value("64")
            elif app == "tetris-board":
                demo.locator("[data-tb-restart]").click()
                expect(control).to_have_value("16")
            else:
                demo.locator(".es-shake").click()
                assert canvas.evaluate("el=>el.toDataURL()!==window.demoDesignPixels")
            assert not errors, errors


@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_standard_sort_replay(engine, playwright, request, width, scheme):
    """Same public entry and neutral chart for all methods, including bounded Bogo; no decorative wave."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    own = {"channel": "chromium"} if engine == "chromium" else {}
    if engine == "chromium" and os.environ.get("STUDIO_CHROME"):
        own = {"executable_path": os.environ["STUDIO_CHROME"]}
    with getattr(playwright, engine).launch(**own) as browser:
        with browser.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme,
                                 reduced_motion="reduce") as context:
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            assert page.goto(origin + "/tools/#pyramid-sort-wave").ok
            demo = page.locator("#pyramid-sort-wave-demo")
            canvas = demo.locator("canvas")
            expect(canvas).to_be_visible()
            assert canvas.get_attribute("width") == "420" and canvas.get_attribute("height") == "240"
            expect(demo.locator("[data-psw-wave]")).to_have_count(0)
            options = demo.locator("[data-psw-algo]")
            expect(options.locator("option")).to_have_count(18)
            traces = json.loads(demo.locator("[data-psw-traces]").text_content())
            assert [trace["name"] for trace in traces] == [
                "Pancake Sort", "Tim Sort", "Odd-Even Sort", "Merge Sort", "Patience Sort", "Comb Sort",
                "PDQ Sort", "Selection Sort", "Bogo Sort", "Bubble Sort", "Insertion Sort", "Heap Sort",
                "Quick Sort", "Shell Sort", "Counting Sort", "Radix Sort", "Cocktail Sort", "Gnome Sort",
            ]
            start = traces[0]["checkpoints"][0][1]
            assert len(start) == 48 and start != sorted(start)
            for trace in traces:
                assert trace["checkpoints"][0][1] == start
                assert all(sorted(order) == sorted(start) for _, order in trace["checkpoints"])
            demo.locator("[data-psw-speed]").evaluate("el=>{el.value=64;el.dispatchEvent(new Event('input'))}")
            for name in ("Bubble Sort", "Heap Sort", "Radix Sort", "Bogo Sort"):
                i = next(i for i, trace in enumerate(traces) if trace["name"] == name)
                options.select_option(index=i)
                end = traces[i]
                expect(demo.locator("[data-psw-title]")).to_have_text(name)
                expect(demo.locator("[data-psw-status]")).to_contain_text(
                    "回で打ち切り" if end["status"] == "capped" else "完了", timeout=30000)
                assert int(re.sub(r"[^0-9]", "", demo.locator("[data-psw-ops]").inner_text())) == end["operations"]
                # The final chart uses actual pixels, not merely a metadata claim.
                assert canvas.evaluate("""el=>{
                    const pixels=el.getContext('2d').getImageData(0,0,el.width,el.height).data;
                    let bright=0;
                    for(let i=0;i<pixels.length;i+=4){
                      const r=pixels[i],g=pixels[i+1],b=pixels[i+2];
                      if(Math.max(r,g,b)-Math.min(r,g,b)>32) return false;
                      if(r>=120&&g>=120&&b>=120) bright++;
                    }
                    return bright>100;
                }""")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            assert not errors, errors


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_algorithm_workshop_draws_weighted_graph_replays(staged_chromium, request, width, scheme):
    """The existing Pages Chromium workshop_draws selector runs the actual graph cards before merge."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 900},
                                    color_scheme=scheme, reduced_motion="reduce") as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#pyramid-sort-wave")
        root = page.locator('[data-ui-design-scope="pyramid-sort-wave"]')
        demo = root.locator("#pyramid-sort-wave-demo")
        canvas = demo.locator("canvas")
        expect(canvas).to_be_visible()
        canvas.evaluate("el=>window.graphReplayCanvas=el")
        algorithm = demo.locator("[data-psw-algo]")
        control = demo.locator("[data-psw-speed]")
        selected, speed = algorithm.input_value(), control.input_value()
        for name, count, final_ja, final_en in (
            ("graph", 11, "終点 G の最短距離：4.0", "Shortest distance to G: 4.0"),
            ("bfs", 10, "訪問順：S → A → B → G", "Visited: S → A → B → G"),
            ("dfs", 7, "訪問順：S → A → G → B", "Visited: S → A → G → B"),
            ("astar", 10, "最短経路：S → B → G · 距離 4.0", "Shortest path: S → B → G · distance 4.0"),
            ("forest", 6, "最小全域森の合計重み：4.0 · 成分数 2",
             "Minimum spanning forest weight: 4.0 · components 2"),
        ):
            replay = root.locator(f"#pyramid-{name}-replay")
            assert not replay.evaluate("el=>el.open")
            replay.locator("> summary").click()
            frames = replay.locator(".markdown-card")
            expect(frames).to_have_count(count)
            expect(replay.locator(".markdown-cards")).to_have_css("overflow-x", "auto")
            frames.first.scroll_into_view_if_needed()
            expect(frames.first).to_be_in_viewport()
            expect(frames.first).to_contain_text("初期状態")
            frames.last.scroll_into_view_if_needed()
            expect(frames.last).to_be_in_viewport()
            receipt = replay.locator("[data-onto-trace]").text_content()
            expect(replay).to_contain_text(final_ja)
            # Existing PSWB language switch in the shared settings, not a new control.
            lang = page.locator(".ui-chrome select[data-lang]")
            lang.evaluate("s=>{s.value='en';s.dispatchEvent(new Event('change',{bubbles:true}))}")
            expect(replay).to_contain_text(final_en)
            expect(frames.first).to_contain_text("Initial state")
            lang.evaluate("s=>{s.value='ja';s.dispatchEvent(new Event('change',{bubbles:true}))}")
            expect(replay).to_contain_text(final_ja)
            assert replay.locator("[data-onto-trace]").text_content() == receipt
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            replay.locator("> summary").click()
        # QueRyu's actual temporary-database trace uses the same existing cards and language switch.
        tasks = root.locator("#pyramid-tasks-replay")
        expect(tasks.locator("> summary")).to_contain_text("作業の順番")
        tasks.locator("> summary").click()
        frames = tasks.locator(".markdown-card")
        expect(frames).to_have_count(17)
        expect(tasks.locator(".markdown-cards")).to_have_css("overflow-x", "auto")
        frames.first.scroll_into_view_if_needed()
        expect(frames.first).to_be_in_viewport()
        expect(frames.first).to_contain_text("作業登録後")
        blocked_frames = frames.filter(has_text="前提が未達のため取得可能な作業なし")
        expect(blocked_frames).to_have_count(2)
        blocked = blocked_frames.first
        blocked.scroll_into_view_if_needed()
        expect(blocked.locator("tr").filter(has_text="publish")).to_contain_text("review:failed")
        frames.last.scroll_into_view_if_needed()
        expect(frames.last).to_be_in_viewport()
        expect(frames.last.locator("tr").filter(has_text="followup")).to_contain_text("optional:cancelled")
        expect(tasks).to_contain_text("取得順：audit → prepare → preview → review → review → publish")
        receipt = tasks.locator("[data-queryu-trace]").text_content()
        assert json.loads(receipt)["result"]["counts"]["succeeded"] == 5
        assert json.loads(receipt)["result"]["counts"]["pending"] == 1
        lang.evaluate("s=>{s.value='en';s.dispatchEvent(new Event('change',{bubbles:true}))}")
        expect(tasks).to_contain_text("Claim order: audit → prepare → preview → review → review → publish")
        expect(frames.first).to_contain_text("Tasks enqueued")
        lang.evaluate("s=>{s.value='ja';s.dispatchEvent(new Event('change',{bubbles:true}))}")
        assert tasks.locator("[data-queryu-trace]").text_content() == receipt
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        tasks.locator("> summary").click()
        assert canvas.evaluate("el=>el===window.graphReplayCanvas")
        expect(algorithm).to_have_value(selected)
        expect(control).to_have_value(speed)
        assert not errors, errors


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_rotation_replay_uses_actual_samples_and_local_object_art(staged_chromium, request, width, scheme):
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 850}, color_scheme=scheme) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#rotation-studio")
        demo = page.locator("#rotation-studio-demo")
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator("> summary").click()
        theme = "github-like" if scheme == "light" else "terminal"
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        settings.locator("> summary").click()
        assert demo.locator(".rotor-controls").evaluate("e=>e.getBoundingClientRect().top") < demo.locator(".rotor-stage").evaluate("e=>e.getBoundingClientRect().top")
        art = demo.locator("[data-rotor-art]")
        play = demo.locator("[data-rotor-play]")
        expect(demo).to_have_attribute("data-rotor-sample", "0")
        expect(demo.locator('[data-rotor-shape] option[value="ball"]')).to_have_text("球（鉄球・中実球の仮定）")
        assert art.evaluate("a=>a.getAnimations()[0].effect.getKeyframes().length") == 61
        assert art.evaluate("a=>a.getAnimations()[0].playState") == "paused"
        expect(demo.locator('[data-rotor-value=energy]')).to_have_text("0.0018")
        play.click()
        page.wait_for_function("document.querySelector('[data-rotor-art]').getAnimations()[0].currentTime>80")
        play.click()
        expect(play).to_have_attribute("aria-pressed", "false")
        before = art.evaluate("a=>a.getAnimations()[0].currentTime")
        page.wait_for_timeout(100)
        assert art.evaluate("a=>a.getAnimations()[0].currentTime") == before
        demo.locator("[data-rotor-shape]").select_option("spinner")
        expect(demo.locator("[data-rotor-spinner]")).to_be_visible()
        expect(demo.locator("[data-rotor-ball]")).to_be_hidden()
        demo.locator("[data-rotor-drag]").select_option("fast")
        demo.locator("[data-rotor-step]").evaluate("e=>{e.value=60;e.dispatchEvent(new Event('input',{bubbles:true}))}")
        expect(demo.locator('[data-rotor-value=time]')).to_have_text("3")
        assert float(demo.locator('[data-rotor-value=loss]').inner_text()) > .00388
        demo.locator("[data-rotor-restart]").click()
        expect(demo).to_have_attribute("data-rotor-sample", "0")
        appearance = demo.locator("[data-rotor-appearance]")
        assert not appearance.evaluate("d=>d.open")
        appearance.locator("> summary").click()
        demo.locator("[data-rotor-custom]").fill("<猫>")
        expect(demo.locator("[data-rotor-shape]")).to_have_value("custom")
        expect(demo.locator("[data-rotor-text]")).to_have_text("<猫>")
        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+X9Z0AAAAASUVORK5CYII=")
        demo.locator("[data-rotor-file]").set_input_files({"name":"sample.png","mimeType":"image/png","buffer":png})
        expect(demo.locator("[data-rotor-image]")).to_be_visible()
        assert demo.locator("[data-rotor-image]").evaluate("e=>e.naturalWidth") == 1
        assert demo.locator("[data-rotor-image]").get_attribute("src").startswith("blob:")
        demo.locator("[data-rotor-custom]").fill("★")
        expect(demo.locator("[data-rotor-image]")).to_be_hidden()
        demo.locator("[data-rotor-drag]").select_option("near")
        demo.locator("[data-rotor-step]").evaluate("e=>{e.value=20;e.dispatchEvent(new Event('input',{bubbles:true}))}")
        ordinary = demo.locator("dl dd").all_text_contents()
        frames = art.evaluate("a=>a.getAnimations()[0].effect.getKeyframes()")
        demo.locator("[data-rotor-shape]").select_option("golden")
        demo.locator("[data-rotor-step]").evaluate("e=>{e.value=20;e.dispatchEvent(new Event('input',{bubbles:true}))}")
        expect(demo.locator("[data-rotor-golden]")).to_be_visible()
        expect(demo.locator("[data-rotor-golden-note]")).to_contain_text("黄金比")
        assert demo.locator("dl dd").all_text_contents() == ordinary
        assert art.evaluate("a=>a.getAnimations()[0].effect.getKeyframes()") == frames
        assert float(demo.locator('[data-rotor-value=loss]').inner_text()) > 0
        demo.locator("[data-rotor-drag]").select_option("ideal")
        demo.locator("[data-rotor-step]").evaluate("e=>{e.value=20;e.dispatchEvent(new Event('input',{bubbles:true}))}")
        expect(demo.locator('[data-rotor-value=loss]')).to_have_text("0")
        comparison = page.locator("#rotation-comparisons")
        comparison.locator("> summary").click()
        assert comparison.locator("svg").count() >= 6
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        cyclic = page.locator("#rotation-cyclotomic")
        cyclic.locator("> summary").click()
        assert cyclic.locator("figure.dragowing-figure").count() == 2
        expect(cyclic).to_contain_text("作用素の位数")
        expect(cyclic).to_contain_text("1e-12")
        expect(cyclic).to_contain_text("実次元は d の2倍")
        expect(cyclic).not_to_contain_text("172800 s")
        cyclic.locator("details > summary").click()
        expect(cyclic).to_contain_text("閉形式の固有値 [eV]")
        expect(cyclic).to_contain_text("Bloch 時間発展模型値 [s⁻¹]")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        tables = cyclic.locator('[data-ui-scroll="table"]')
        assert tables.count() == 4
        for table in tables.all():
            assert table.evaluate("""e=>{
                const start=e.scrollLeft;e.scrollLeft=e.scrollWidth;
                const reachable=Math.abs(e.scrollWidth-e.clientWidth-e.scrollLeft)<=2;
                e.scrollLeft=start;return reachable;
            }""")
        def readable(charts):
            for chart in charts.all():
                assert chart.is_visible()
                assert chart.evaluate("""s=>{
                    const q=s.getBoundingClientRect(),scale=q.width/s.viewBox.baseVal.width;
                    const labels=[...s.querySelectorAll('text')].filter(t=>t.textContent).map(t=>{
                        const r=t.getBoundingClientRect();
                        return {x:r.left-q.left,y:r.top-q.top,right:r.right-q.left,bottom:r.bottom-q.top,
                                font:parseFloat(getComputedStyle(t).fontSize)*scale};
                    });
                    return labels.every((a,i)=>a.font>=12&&a.x>=-1&&a.y>=-1&&a.right<=q.width+1&&a.bottom<=q.height+1&&
                        labels.slice(i+1).every(b=>Math.min(a.right,b.right)-Math.max(a.x,b.x)<=1||
                            Math.min(a.bottom,b.bottom)-Math.max(a.y,b.y)<=1));
                }""")
        pick = cyclic.locator("#rotation-cyclic-order")
        case = cyclic.locator("[data-cyclic-case]")
        expect(pick).to_be_enabled()
        assert [int(v) for v in pick.locator("option").evaluate_all("es=>es.map(e=>e.value)")] == list(range(1,17))
        expect(case).to_have_attribute("data-order","6")
        readable(cyclic.locator("figure.dragowing-figure svg"))
        asset_url = "**/rotation-studio/cyclotomic-cases.json?*"
        page.route(asset_url,lambda route:route.abort())
        pick.select_option("1")
        expect(cyclic.locator("[role=status]")).to_contain_text("前の図を保持")
        expect(case).to_have_attribute("data-order","6")
        expect(pick).to_have_value("6")
        page.unroute(asset_url)
        # Two choices before the shared async response resolves; only the latest may draw.
        pick.evaluate("""e=>{for(const value of ['5','16']){e.value=value;e.dispatchEvent(new Event('change',{bubbles:true}))}}""")
        expect(case).to_have_attribute("data-order","16")
        for n in (1,2,3,4,5,7,8,9,10,11,12,13,14,15,16,6):
            pick.select_option(str(n))
            expect(case).to_have_attribute("data-order",str(n))
            assert case.locator("figure.dragowing-figure").count() == 1
            expect(case.locator("svg")).to_have_attribute("aria-label",f"C{n}")
            expect(case).to_contain_text("単位元")
            expect(case).to_contain_text("一周後")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            readable(case.locator("figure.dragowing-figure svg"))
        # Warm both routes first: a joined-view switch may emit only ui-chrome-view.
        # Hold a native mid-clip sample at 1% speed so natural completion cannot
        # satisfy the navigation-pause assertion.
        demo.locator("[data-rotor-file]").set_input_files({"name":"sample.png","mimeType":"image/png","buffer":png})
        expect(demo.locator("[data-rotor-image]")).to_be_visible()
        image_url = demo.locator("[data-rotor-image]").get_attribute("src")
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current === 'home'")
        page.evaluate("location.hash='rotation-studio'")
        expect(demo).to_be_visible()
        play.click()
        art.evaluate("""a=>{
            const native=a.getAnimations()[0];window.__rotorReplay=native;
            native.playbackRate=0.01;native.currentTime=1000;
        }""")
        assert page.evaluate("window.__rotorReplay.playState") == "running"
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current === 'home'")
        page.wait_for_function("window.__rotorReplay.playState === 'paused'")
        assert page.evaluate("window.__rotorReplay.currentTime") == 1000
        page.evaluate("location.hash='rotation-studio'")
        expect(demo).to_be_visible()
        expect(play).to_have_attribute("aria-pressed", "false")
        expect(demo).to_have_attribute("data-rotor-sample", "20")
        expect(demo.locator("[data-rotor-shape]")).to_have_value("custom")
        expect(demo.locator("[data-rotor-image]")).to_have_attribute("src",image_url)
        assert art.evaluate("a=>a.getAnimations()[0] === window.__rotorReplay")
        play.click()
        assert page.evaluate("window.__rotorReplay.playState") == "running"
        play.click()
        assert not errors, errors


@pytest.mark.parametrize("width", [320, 1280])
def test_etch_sketch_dials_draw_clamp_at_the_wall_and_shakes_recoat(staged_chromium, request, width):
    """✏️ tools/#etch-sketch (#685): PSWB's two dials carve ink through the powder (⌨️ → for ↔️, the 🖱️ wheel on ↕️), the pen stops
    at the canvas wall, and each 🫨 brings the powder back until no ink is left; 📳 asks no permission where the browser needs none,
    and the page does not scroll sideways. Frames go to $STUDIO_CLIPBOARD_EVIDENCE (or test-results/etch-sketch) as
    etch-sketch-<width>-<UTC>.gif."""
    import pysaiyanweboo as ui

    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 800}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#etch-sketch")
        demo = page.locator("#etch-sketch-demo")
        canvas, dial_x, dial_y = demo.locator(".es-canvas"), demo.locator('[data-axis="x"]'), demo.locator('[data-axis="y"]')
        expect(canvas).to_be_visible()
        ink = ("c => { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let ink = 0;"
               " for (let i = 0; i < d.length; i += 4) ink += Math.max(0, 170 - d[i]); return ink; }")   # 🖍️ powder is ≥ 178
        edge = "c => Math.min(...c.getContext('2d').getImageData(c.width - 3, c.height / 2 - 2, 3, 4).data.filter((_, i) => i % 4 === 0))"
        assert canvas.evaluate(ink) == 0
        demo.evaluate("el => el.scrollIntoView({block: 'center'})")
        cam = gif_recorder.GifCamera(page, crop="#etch-sketch-demo")
        cam.hold(300)
        demo.focus()
        for _ in range(8):
            page.keyboard.press("ArrowRight")
            cam.hold(60)
        drawn = canvas.evaluate(ink)
        assert drawn > 0 and "--angle" in (dial_x.get_attribute("style") or "")
        for _ in range(60):                                                          # 🧱 far past the right wall
            page.keyboard.press("ArrowRight")
        assert canvas.evaluate(edge) < 100                                           # the pen sits at the wall, inside the canvas
        cam.hold(200)
        dial_y.hover()
        for _ in range(6):
            page.mouse.wheel(0, 100)
            cam.hold(80)
        expect(dial_y).to_have_attribute("style", re.compile("--angle"))
        before = canvas.evaluate(ink)
        assert before > drawn
        demo.locator(".es-motion").click()                                           # 📳 Chromium asks nothing: no error, nothing drawn
        assert canvas.evaluate(ink) == before
        left = before
        for _ in range(12):
            demo.locator(".es-shake").click()
            cam.hold(120)
            now = canvas.evaluate(ink)
            assert now < left or now == 0, (left, now)                               # 🫨 each shake recoats some powder
            left = now
        assert left == 0                                                             # until the drawing is gone
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/etch-sketch")
        target = gif_recorder.gif_targets(folder, [f"etch-sketch-{width}"], run_details=["timestamp"])
        target[f"etch-sketch-{width}"].write_bytes(gif_recorder.encode_gif(cam.shots, width=min(width, 600)))
        assert not errors, errors


@pytest.mark.parametrize("width", [320, 1280])
def test_molecule_fetch_names_its_rcsb_original_even_when_3d_cannot_draw(staged_chromium, request, width):
    """⚛️ #808: ⬇️ RCSB 1CRN fills 📖 元のファイル with the RCSB PDB ID and its official links as soon as the file arrives, also where 3D
    cannot start (no WebGL here), instead of staying まだ開いていません. RCSB is answered by a route: the test reaches no network."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    cif = b"data_1CRN\n#\nloop_\n_atom_site.group_PDB\n_atom_site.id\n_atom_site.type_symbol\nATOM 1 N\n"
    with staged_chromium.new_context(viewport={"width": width, "height": 937}) as context:
        page = context.new_page()
        errors, fetched = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script("""{const get = HTMLCanvasElement.prototype.getContext;
            HTMLCanvasElement.prototype.getContext = function (kind, ...rest) { return /webgl/.test(kind) ? null : get.call(this, kind, ...rest); };}""")
        page.route("https://files.rcsb.org/**", lambda route: (fetched.append(route.request.url),
                                                               route.fulfill(status=200, content_type="text/plain", body=cif)))
        page.goto(f"{origin}/tools/#molecule")
        source = page.locator("#molecule-official-source")
        expect(source).to_contain_text("まだ開いていません")
        page.locator("#molecule-id").fill("1crn")
        page.locator("#molecule-fetch").click()
        expect(source).to_contain_text("RCSB PDB ID 1CRN")
        expect(page.locator("#molecule-official-links a")).to_have_count(2)
        expect(page.locator("#molecule-status")).to_contain_text("⚠️")              # 🧊 3D still says it could not start
        view = page.locator("#molecule-view")
        expect(view).to_have_attribute("data-state", "unavailable")
        expect(view).to_contain_text("WebGL")                                      # 🧊 #832: the view itself names the failure
        muted = page.evaluate("""() => { const probe = document.createElement('p'); probe.className = 'ui-muted';
          document.body.append(probe); const color = getComputedStyle(probe).color; probe.remove(); return color; }""")
        assert page.locator("#molecule-status").evaluate("el=>getComputedStyle(el).color") != muted
        assert view.evaluate("el=>getComputedStyle(el).color") != muted
        assert fetched == ["https://files.rcsb.org/download/1CRN.cif"] and not errors, (fetched, errors)


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's 3dmol.mjs")
@pytest.mark.parametrize("width", [320, 1280])
def test_molecule_viewer_reports_no_webgl_without_raw_exception(molecule_chromium, width):
    """A failed viewer initialization must not leak the provider's raw TypeError."""
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 800}) as context:
        page = context.new_page()
        page.add_init_script("""{const get = HTMLCanvasElement.prototype.getContext;
            HTMLCanvasElement.prototype.getContext = function (kind, ...rest) { return /webgl/.test(kind) ? null : get.call(this, kind, ...rest); };}""")
        modules = []
        page.on("request", lambda request: modules.append(request.url) if request.url.endswith("/vendor/3dmol.mjs") else None)
        page.goto(f"{origin}/tools/#molecule")
        view = page.locator("#molecule-view")
        expect(view).to_have_attribute("data-state", "idle")
        expect(view).to_contain_text("PDB ID")
        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme)
            heights = page.locator("#molecule-id, #molecule-fetch, #molecule-style").evaluate_all(
                "nodes => nodes.map(n => n.getBoundingClientRect().height)")
            assert heights == [48, 48, 48], heights
        page.locator("#molecule-file").set_input_files(files=[
            {"name": "atom.xyz", "mimeType": "text/plain", "buffer": b"1\natom\nC 0 0 0\n"}])
        status = page.locator("#molecule-status")
        expect(status).to_contain_text(re.compile(r"3D 表示を開始できません|3D rendering could not start"), timeout=30000)
        assert "TypeError" not in status.inner_text()
        assert "clearDepth" not in status.inner_text()
        expect(page.locator("#molecule-measure")).to_be_disabled()
        assert view.bounding_box()["height"] >= 280
        expect(view).to_have_attribute("data-state", "unavailable")
        expect(view).to_contain_text(re.compile(r"3D 表示を開始できません|3D rendering could not start"))
        assert "⚠️" in view.inner_text() and not modules
        muted = page.evaluate("""() => { const probe = document.createElement('p'); probe.className = 'ui-muted';
          document.body.append(probe); const color = getComputedStyle(probe).color; probe.remove(); return color; }""")
        assert status.evaluate("el=>getComputedStyle(el).color") != muted
        assert view.evaluate("el=>getComputedStyle(el).color") != muted


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's 3dmol.mjs")
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_molecule_keeps_latest_early_file_without_loading_after_route_exit(molecule_chromium, width, theme):
    """Real staged 3Dmol: choose while the shared tabs import is pending, then release it."""
    origin = os.environ["STUDIO_ORIGIN"]
    pattern = "**/vendor/pswb/js/artifact-tabs.js"

    def xyz(count):
        return (f"{count}\nSynthetic molecule\n" + "\n".join(f"C {i} 0 0" for i in range(count)) + "\n").encode()

    for away in (False, True):
        with molecule_chromium.new_context(viewport={"width": width, "height": 844},
                                            has_touch=width < 500, is_mobile=width < 500, color_scheme=theme) as context:
            page = context.new_page()
            pending, errors, requested = [], [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: requested.append(request.url))
            page.route(pattern, lambda route: pending.append(route))
            with page.expect_request(pattern):
                page.goto(f"{origin}/tools/#molecule", wait_until="domcontentloaded")
            file, view = page.locator("#molecule-file"), page.locator("#molecule-view")
            expect(file).to_be_attached()
            assert len(pending) == 1
            page.evaluate("""() => {
                window.moleculeAtomWrites=[]; window.earlyView=document.getElementById('molecule-view');
                new MutationObserver(ms=>moleculeAtomWrites.push(...ms.map(m=>m.target.dataset.atoms)))
                    .observe(earlyView,{attributes:true,attributeFilter:['data-atoms']});
            }""")
            def select(name, count):
                file.set_input_files({"name": name, "mimeType": "chemical/x-xyz", "buffer": xyz(count)})
            select("first.xyz", 2)
            select("latest.xyz", 3)
            assert file.evaluate("el=>el.files[0].name") == "latest.xyz"
            expect(view).to_have_attribute("data-state", "idle")
            assert not any(url.endswith("/vendor/3dmol.mjs") for url in requested)
            if away:
                page.evaluate("location.hash='unit-studio'")
                page.wait_for_function("uiViews.current==='unit-studio' && !document.getElementById('molecule-view')")
            pending.pop().continue_()
            page.unroute(pattern)
            expect(page.locator("#molecule")).to_have_attribute("data-ui-view-ran", "")
            if away:
                assert not any(url.endswith("/vendor/3dmol.mjs") for url in requested)
                assert page.evaluate("earlyView.dataset.atoms===undefined && moleculeAtomWrites.length===0")
                page.evaluate("location.hash='molecule'")
                page.wait_for_function("uiViews.current==='molecule' && !!document.getElementById('molecule-view')")
                assert file.evaluate("el=>el.files.length") == 0
                select("reselected.xyz", 3)
            expect(view).to_have_attribute("data-atoms", "3")
            expect(page.locator("#molecule-air-press")).to_be_enabled()
            assert page.evaluate("moleculeAtomWrites") == ["3"]
            if not away:
                # A newer choice must also win while the previous File.text() is pending.
                page.evaluate("""() => {
                    const read = File.prototype.text;
                    File.prototype.text = function () {
                        if (this.name !== 'slow.xyz') return read.call(this);
                        return new Promise(resolve => window.releaseMoleculeRead = () => {
                            const finished = read.call(this); finished.then(resolve); return finished;
                        });
                    };
                }""")
                select("slow.xyz", 2)
                page.wait_for_function("typeof releaseMoleculeRead==='function'")
                select("newer.xyz", 4)
                expect(view).to_have_attribute("data-atoms", "4")
                page.evaluate("async ()=>{await releaseMoleculeRead(); await new Promise(requestAnimationFrame)}")
                assert page.evaluate("moleculeAtomWrites") == ["3", "4"]
            assert not any("hand-landmarker" in url for url in requested) and not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's 3dmol.mjs")
@pytest.mark.parametrize("width", [390, 1280])
def test_molecule_camera_turns_view_without_changing_model(molecule_chromium, width):
    """Real 3Dmol and camera session; only the camera stream and detector answers are synthetic."""
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 844}, has_touch=width < 500, is_mobile=width < 500) as context:
        page = context.new_page()
        page.add_init_script(f"({AIR_JS})()")
        page.route("**/vendor/hand-landmarker/vision_bundle.mjs", lambda route: route.fulfill(content_type="text/javascript", body=FINDER_JS))
        errors, requested = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: requested.append(request.url))
        page.goto(f"{origin}/tools/#molecule")
        press, view = page.locator("#molecule-air-press"), page.locator("#molecule-view")
        expect(press).to_be_disabled()
        _assert_mask_default(page, "molecule")
        assert not page.evaluate("air.asked.length") and not any("hand-landmarker" in url for url in requested)
        xyz = b"3\nSynthetic asymmetric molecule\nC 0 0 0\nN 1.25 0 0\nO 0 1.32 0\n"
        page.locator("#molecule-file").set_input_files({"name":"sample.xyz","mimeType":"chemical/x-xyz","buffer":xyz})
        expect(view).to_have_attribute("data-atoms","3")
        expect(press).to_be_enabled()
        assert not any("hand-landmarker" in url for url in requested)
        # Observe the actual viewer instance using its pinned public prototype.
        page.evaluate("""async origin => {
          const {GLViewer}=await import(origin+"/tools/vendor/3dmol.mjs"), rotate=GLViewer.prototype.rotate;
          GLViewer.prototype.rotate=function(...args){window.actualMolecule=this;return rotate.apply(this,args);};
        }""", origin)
        view.focus(); page.keyboard.press("ArrowRight")
        snapshot=lambda:page.evaluate("actualMolecule.getView()")
        model=lambda:page.evaluate("actualMolecule.getModel().selectedAtoms({}).map(a=>[a.elem,a.x,a.y,a.z,a.bonds,a.bondOrder])")
        before=snapshot(); atoms=model(); requested.clear()

        # A pending detector must close on OFF even before camera permission is requested.
        page.evaluate("window.deferHandDetector=true")
        press.click(); page.wait_for_function("typeof finishHandDetector==='function'")
        assert not page.evaluate("air.asked.length")
        press.click(); page.evaluate("deferHandDetector=false;finishHandDetector()")
        page.wait_for_function("finders[0].closed===1")
        assert not page.evaluate("air.asked.length")
        expect(press).to_have_attribute("aria-pressed","false")

        press.click()
        expect(page.locator("#molecule-air-out")).to_contain_text("つま")
        assert page.evaluate("finders.length===2 && finder.options.numHands===2 && air.asked.length===1")
        assert page.evaluate("document.querySelectorAll('video').length===0")
        _reveal_hand_preview(page, "molecule")
        page.locator("#molecule-air-mask").click()
        _assert_mask_default(page, "molecule", live=True)
        assert page.evaluate("maskedCameraPreview.srcObject===null&&!maskedCameraPreview.isConnected&&air.tracks.at(-1).readyState==='live'")
        assert all(url.startswith(origin) for url in page.evaluate("[...Object.values(finder.files),finder.options.baseOptions.modelAssetPath]"))
        def hands(*values):
            items=[dict(x=x,y=y,shut=shut,side=side) for x,y,shut,side in values]
            page.evaluate("hands=>window.palm=hands",items)
            before=page.evaluate("finder.times.length")
            page.wait_for_function("n=>finder.times.length>=n+4",arg=before)
        left=lambda x,y,shut=False:(x,y,shut,"Left")
        right=lambda x,y,shut=False:(x,y,shut,"Right")
        hands(left(.40,.40)); hands(left(.40,.40,True))
        for x in (.43,.46,.49,.52):hands(left(x,.44,True))
        assert snapshot()!=before
        hands(left(.52,.44)); committed=snapshot()
        assert model()==atoms

        # Move the already-open hand continuously to the next grip; a large teleport is intentionally loss.
        for x,y in ((.48,.42),(.44,.40),(.40,.38),(.38,.36)):hands(left(x,y))
        hands(left(.38,.36),right(.67,.36));hands(left(.38,.36,True),right(.67,.36))
        hands(left(.38,.36,True),right(.67,.36,True))
        for x,y in ((.70,.37),(.73,.39),(.76,.41),(.79,.43)):hands(left(.38,.36,True),right(x,y,True))
        assert snapshot()[3]!=committed[3] and snapshot()[4:]!=committed[4:]
        hands(left(.38,.36),right(.79,.43)); committed=snapshot()
        assert model()==atoms

        # Foreign-only open result during a hold cancels, never commits an old view change.
        hands(left(.40,.40));hands(left(.40,.40,True));hands(left(.46,.43,True))
        assert snapshot()!=committed
        hands(right(.46,.43))
        page.wait_for_timeout(600)
        assert snapshot()==pytest.approx(committed) and model()==atoms

        # Touch/mouse retains 3Dmol's native input and ends the camera mode.
        page.evaluate("window.palm=[]")
        view.scroll_into_view_if_needed(); box=view.bounding_box(); x,y=box["x"]+box["width"]*.5,box["y"]+box["height"]*.5
        if width<500:
            cdp=context.new_cdp_session(page)
            cdp.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y}]})
            cdp.send("Input.dispatchTouchEvent",{"type":"touchMove","touchPoints":[{"x":x+45,"y":y+20}]})
            cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
        else:
            page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+45,y+20,steps=5);page.mouse.up()
        expect(press).to_have_attribute("aria-pressed","false")
        page.wait_for_function("finders[1].closed===1 && air.tracks.every(t=>t.readyState==='ended')")
        assert snapshot()!=committed and model()==atoms
        press.click();expect(page.locator("#molecule-air-out")).to_contain_text("つま")
        assert all(url.startswith(origin) or url.startswith("data:") or url.startswith("blob:") for url in requested)
        _reveal_hand_preview(page, "molecule")
        page.evaluate("location.hash='#home'")
        page.wait_for_function("finders[2].closed===1 && air.tracks.every(t=>t.readyState==='ended')")
        assert page.evaluate("maskedCameraPreview.srcObject===null&&!maskedCameraPreview.isConnected")
        assert not errors,errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's 3dmol.mjs")
@pytest.mark.parametrize("width", [320, 1280])
def test_molecule_viewer_loads_3dmol_on_demand_and_turns_the_atoms(molecule_chromium, width):
    """⚛️ tools/#molecule: no 3Dmol until a structure is opened; then MAKIMONO's delivered 3dmol.mjs draws exactly its atoms, and
    📏 runs SSIS's geometry in MAKIMONO's Pyodide room (Pyodide from its CDN) and shows DRAgoWing's figures for exactly its contact."""
    origin = os.environ.get("STUDIO_ORIGIN")
    assert not molecule_chromium.contexts, "previous test retained a context"
    with molecule_chromium.new_context(viewport={"width": width, "height": 800}) as context:
        page = context.new_page()
        errors, modules = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: modules.append(request.url) if request.url.endswith("/vendor/3dmol.mjs") else None)
        page.goto(f"{origin}/tools/#molecule")
        status = page.locator("#molecule-status")
        expect(status).to_be_visible()
        assert not modules                                                   # 🪶 the screen does not carry 3Dmol
        expect(page.locator("#molecule-measure")).to_be_disabled()
        report_tabs = page.locator("#molecule-report-tabs")
        source_tab = report_tabs.locator('[data-ui-artifact-tab="source"]')
        measure_tab = report_tabs.locator('[data-ui-artifact-tab="measure"]')
        source_panel = page.locator('[data-molecule-report-panel="source"]')
        measure_panel = page.locator('[data-molecule-report-panel="measure"]')
        expect(report_tabs).to_be_hidden()
        page.locator("#molecule-file").set_input_files(files=[{"name": "note.txt", "mimeType": "text/plain", "buffer": b"x"}])
        expect(status).to_contain_text("⚠️ 未対応の形式")
        page.locator("#molecule-id").fill("ABC!")
        page.locator("#molecule-fetch").click()
        expect(status).to_contain_text("⚠️ PDB ID")
        assert not modules
        pdb = (b"ATOM      1  NZ  LYS A   1       0.000   1.250   2.500  1.00  0.00           N  \n"   # ⚡ a salt-bridge pair (3.00 Å)
               b"ATOM      2  OD1 ASP B   2       3.000   1.250   2.500  1.00  0.00           O  \n"   # and, in the same 3.0–3.1 Å bin,
               b"ATOM      3  CB  ALA A   3       0.000   4.300   2.500  1.00  0.00           C  \n" 
               b"SSBOND  1 CYS A    1    CYS B    2\nEND\n")   # a plain contact (3.05 Å)
        page.locator("#molecule-file").set_input_files(files=[{"name": "salt.pdb", "mimeType": "chemical/x-pdb", "buffer": pdb}])
        expect(status).to_have_text("⚛️ salt.pdb · 3 原子 · 🧬 2 鎖")
        expect(source_tab).to_have_attribute("aria-current", "page")
        expect(source_panel).to_be_visible()
        expect(measure_panel).to_be_hidden()
        # Selecting an unmeasured report exposes its readiness hint, not a new calculation.
        measure_tab.click()
        expect(measure_tab).to_have_attribute("aria-current", "page")
        expect(measure_panel).to_be_visible()
        expect(page.locator("#molecule-measured")).to_contain_text("📏 で原子どうしの距離")
        expect(page.locator("#molecule-figures svg")).to_have_count(0)
        expect(page.locator("#molecule-measure")).to_be_enabled()
        source_tab.click()
        expect(source_tab).to_have_attribute("aria-current", "page")
        # Local files are not attributed to RCSB; official sources never require opening details.
        expect(page.locator("#molecule-official-source")).to_contain_text("端末から開いたファイル: salt.pdb")
        expect(page.locator("#molecule-official-links a")).to_have_count(0)
        expect(page.locator("#molecule-color")).to_have_value("element")
        expect(page.locator("#molecule-element-total")).to_contain_text("3 原子")
        elements = page.locator("#molecule-elements li")
        expect(elements).to_have_count(3)
        assert elements.evaluate_all("rows => Object.fromEntries(rows.map(row => [row.dataset.element, Number(row.dataset.count)]))") == {"C": 1, "N": 1, "O": 1}
        assert elements.evaluate_all("rows => rows.map(row => row.querySelector('.molecule-swatch').style.backgroundColor)") == ["rgb(144, 144, 144)", "rgb(48, 80, 248)", "rgb(255, 13, 13)"]
        expect(elements.first).to_contain_text("33.33%")
        assert page.locator("#molecule-element-bar").locator("span").count() == 3
        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme)
            assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
            assert elements.evaluate_all("rows => rows.every(row => row.getBoundingClientRect().width > 0 && row.scrollWidth <= row.clientWidth)")
        view = page.locator("#molecule-view").bounding_box()
        summary = page.locator("[data-molecule-summary]").bounding_box()
        assert view and summary
        if width == 1280:
            assert summary["x"] >= view["x"] + view["width"] - 1
        else:
            assert summary["y"] >= view["y"] + view["height"] - 1
        canvas = page.locator("#molecule-view canvas")
        expect(canvas).to_be_visible()
        box = canvas.bounding_box()
        assert box and 0 < box["width"] <= width and box["height"] > 0
        for value in ("stick", "sphere", "line"):
            page.locator("#molecule-style").select_option(value)
        page.locator("#molecule-color").select_option("element")
        page.locator("#molecule-spin").click()
        expect(page.locator("#molecule-spin")).to_have_attribute("aria-pressed", "true")
        # The same live viewer, canvas and atom selection remain in both whole designs.
        root = page.locator('#molecule-panel')
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        chooser = settings.locator('[data-chrome-choice="molecule-design"]')
        expect(root).to_have_attribute("data-ui-design", "standard")
        expect(root.locator("#molecule-design-choice")).to_be_hidden()
        canvas.evaluate("canvas => { window.moleculeBeforeDesign = canvas }")
        for theme in ("github-like", "modern"):
            if not settings.evaluate("el=>el.open"):
                settings.locator(":scope > summary").click()
            settings.locator("[data-ui-theme-switch]").select_option(theme)
            for design, caption in (("study", "計測"), ("standard", "📏 計測")):
                chooser.select_option(design)
                expect(root).to_have_attribute("data-ui-design", design)
                expect(page.locator("#molecule-measure")).to_have_text(caption)
                assert canvas.evaluate("el=>el === window.moleculeBeforeDesign")
                expect(status).to_have_text("⚛️ salt.pdb · 3 原子 · 🧬 2 鎖")
                expect(page.locator("#molecule-style")).to_have_value("line")
                expect(page.locator("#molecule-color")).to_have_value("element")
                expect(page.locator("#molecule-spin")).to_have_attribute("aria-pressed", "true")
                expect(elements).to_have_count(3)
                if design == "study":
                    assert page.locator("[data-molecule-summary]").bounding_box()["y"] >= page.locator("#molecule-view").bounding_box()["y"] + page.locator("#molecule-view").bounding_box()["height"] - 1
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            settings.locator(":scope > summary").click()
        # PSWB adopts this control into the active tool's side rail.
        expect(page.locator("#molecule-png")).to_be_hidden()
        save = page.locator('#tools-chrome > .ui-world-side [data-menu="save"]')
        save.locator(":scope > summary").click()
        png = save.locator("[data-chrome-io-row]").get_by_role("button", name="📷 PNG")
        with page.expect_download() as download:
            png.click()
        assert download.value.suggested_filename == "molecule.png"
        assert Path(download.value.path()).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        expect(page.locator("#molecule-spin")).to_have_attribute("aria-pressed", "true")
        # Stop the verified rotation before the independent geometry/selection checks.
        page.locator("#molecule-spin").click()
        expect(page.locator("#molecule-spin")).to_have_attribute("aria-pressed", "false")
        deposited_details = page.locator("#molecule-deposited")
        deposited = page.locator("#molecule-deposited-list li")
        expect(deposited_details).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(deposited_details).not_to_have_attribute("open", "")
        expect(page.locator("#molecule-deposited-count")).to_have_text("登録された接続の記録（全文） · 1 件")
        expect(deposited).to_have_count(1)
        expect(deposited.first).to_be_hidden()
        deposited_details.locator("summary").evaluate("el => el.scrollIntoView({block: 'center'})")
        deposited_details.locator("summary").click()
        expect(deposited.first).to_be_visible()
        expect(deposited.first).to_contain_text("SSBOND")
        expect(deposited.first).to_contain_text("CYS B    2")
        # Input-declared SSBOND is never relabeled as verified chemistry.
        expect(page.locator("#molecule-official-source")).to_contain_text("PDB の公式登録かは未確認")
        # A deposited _struct_conn also gets a one-line summary in the candidate
        # line's shape (registered, not 未確定), an evidence link, and the full fields.
        cif = (b"data_demo\nloop_\n_atom_site.group_PDB\n_atom_site.id\n_atom_site.type_symbol\n"
               b"_atom_site.label_atom_id\n_atom_site.label_comp_id\n_atom_site.label_asym_id\n"
               b"_atom_site.label_seq_id\n_atom_site.Cartn_x\n_atom_site.Cartn_y\n_atom_site.Cartn_z\n"
               b"ATOM 1 S SG CYS A 1 0 0 0\nATOM 2 S SG CYS B 2 2.004 0 0\n#\n"
               b"loop_\n_struct_conn.id\n_struct_conn.conn_type_id\n"
               b"_struct_conn.ptnr1_label_asym_id\n_struct_conn.ptnr1_label_comp_id\n"
               b"_struct_conn.ptnr1_label_seq_id\n_struct_conn.ptnr1_label_atom_id\n"
               b"_struct_conn.ptnr2_label_asym_id\n_struct_conn.ptnr2_label_comp_id\n"
               b"_struct_conn.ptnr2_label_seq_id\n_struct_conn.ptnr2_label_atom_id\n"
               b"_struct_conn.pdbx_dist_value\n"
               b"disulf1 disulf A CYS 1 SG B CYS 2 SG 2.004\n#\n")
        page.locator("#molecule-file").set_input_files(files=[
            {"name": "disulf.cif", "mimeType": "chemical/x-mmcif", "buffer": cif}])
        expect(status).to_contain_text("disulf.cif")
        expect(page.locator("#molecule-deposited-count")).to_have_text(
            "登録された接続の記録（全文） · 1 件", timeout=WARM_PYODIDE_TIMEOUT_MS)
        deposited_details.locator("summary").click()
        summary = page.locator(".molecule-deposited-summary")
        expect(summary).to_have_count(1)
        expect(summary).to_contain_text("CYS1")
        expect(summary).to_contain_text("CYS2")
        expect(summary).to_contain_text("2.004 Å ｜ 🟡 S–S（登録）")
        evidence = deposited.first.locator("a")
        expect(evidence).to_contain_text("📖 参照先")
        expect(evidence).to_have_attribute(
            "href", "https://mmcif.wwpdb.org/dictionaries/mmcif_pdbx_v50.dic/Categories/struct_conn.html")
        expect(deposited.first).to_contain_text("_struct_conn.ptnr1_label_atom_id")
        page.locator("#molecule-file").set_input_files(files=[
            {"name": "salt.pdb", "mimeType": "chemical/x-pdb", "buffer": pdb}])
        expect(status).to_contain_text("salt.pdb")
        expect(page.locator("#molecule-deposited-count")).to_have_text(
            "登録された接続の記録（全文） · 1 件", timeout=WARM_PYODIDE_TIMEOUT_MS)
        measured = page.locator("#molecule-measured")
        page.evaluate("""() => {
          window.moleculeInvocations = [];
          window.moleculeLimits = [];
          window.moleculeOptions = [];
          const post = Worker.prototype.postMessage;
          Worker.prototype.postMessage = function(message, ...args) {
            if (message[1] === 'invoke_json' && message[2][0] === 'ssislib.structure_tools') {
              window.moleculeInvocations.push(message[2][1]);
              if (['geometry', 'structure_analysis'].includes(message[2][1])) {
                const options = JSON.parse(message[2][2]).kwargs;
                window.moleculeLimits.push(options.top);
                window.moleculeOptions.push(options);
              }
            }
            return post.call(this, message, ...args);
          };
        }""")
        page.locator("#molecule-measure").click()
        expect(measure_tab).to_have_attribute("aria-current", "page")
        expect(source_panel).to_be_hidden()
        expect(measure_panel).to_be_visible()
        expect(measured).to_contain_text("📏 2 接触（≤ 4 Å）", timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert page.evaluate("window.moleculeInvocations") == ["structure_analysis"]
        assert page.evaluate("window.moleculeOptions[0].include_connections") is None
        expect(page.locator("#molecule-source-elements")).to_contain_text("元のファイル · 3 原子")
        expect(page.locator("#molecule-source-elements")).to_contain_text("C 1（33.33%）")
        expect(measured).to_contain_text("🤝 A–B 1 · 🔗 1 本")
        view, links = page.locator("#molecule-view"), page.locator("#molecule-links")
        expect(view).to_have_attribute("data-links", "1")                  # 🔗 SSIS's candidate, dashed in 3Dmol
        expect(links).to_have_attribute("aria-pressed", "true")
        relations = page.locator("#molecule-relationships")
        rows = page.locator("#molecule-candidate-list li, #molecule-other-contact-list li")
        expect(relations).to_be_visible()
        expect(page.locator("#molecule-candidate-list li")).to_have_count(1)
        expect(page.locator("#molecule-candidate-list li").first).to_contain_text("3 Å")
        expect(page.locator("#molecule-candidate-list li").first).to_contain_text("未確定")
        expect(page.locator("#molecule-other-contact-list li")).to_have_count(0)
        relations.locator("summary").evaluate("el => el.scrollIntoView({block: 'center'})")
        relations.locator("summary").click()
        expect(rows).to_have_count(1)
        for value in ("A鎖 LYS1", "N NZ", "B鎖 ASP2", "O OD1", "(0, 1.25, 2.5) Å", "(3, 1.25, 2.5) Å", "｜ 3 Å", "塩橋"):
            expect(rows.first).to_contain_text(value)
        assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
        links.evaluate("el => el.scrollIntoView({block: 'center'})")
        links.click()
        expect(view).to_have_attribute("data-links", "0")
        links.click()
        expect(view).to_have_attribute("data-links", "1")
        picked = page.locator("#molecule-picked")
        bar = page.locator('#molecule-figures svg:first-child rect.point[data-point="30"]')   # 🎯 the 3.0–3.1 Å bar
        salt = page.locator('#molecule-figures rect.point[aria-label="⚡ 塩橋"]')               # 🏷️ the ⚡ kind

        def press(each):                                             # 🚪 clear of the fixed Door footer, then click
            each.evaluate("el => el.scrollIntoView({block: 'center'})")
            each.click()
        press(bar)
        expect(picked).to_have_text("🎯 3–3.1 Å · 2 接触 · ⚛️ 3 原子")
        expect(view).to_have_attribute("data-glow", "3")
        expect(bar).to_have_attribute("aria-pressed", "true")
        # Report tabs are one projection of the same viewer/results; no source analysis or camera is repeated.
        calls_before_tabs = page.evaluate("window.moleculeInvocations.slice()")
        source_tab.click()
        expect(source_tab).to_have_attribute("aria-current", "page")
        expect(source_panel).to_be_visible()
        expect(measure_panel).to_be_hidden()
        expect(page.locator("#molecule-source-elements")).to_contain_text("元のファイル · 3 原子")
        expect(view).to_have_attribute("data-glow", "3")
        assert canvas.evaluate("el => el === window.moleculeBeforeDesign")
        source_tab.focus()
        source_tab.press("End")
        expect(measure_tab).to_have_attribute("aria-current", "page")
        expect(measure_tab).to_be_focused()
        expect(measure_panel).to_be_visible()
        expect(bar).to_have_attribute("aria-pressed", "true")
        assert page.evaluate("window.moleculeInvocations") == calls_before_tabs
        page.emulate_media(media="print")
        expect(source_panel).to_be_visible()
        expect(measure_panel).to_be_visible()
        expect(report_tabs).to_be_hidden()
        page.emulate_media(media="screen")
        expect(source_panel).to_be_hidden()
        expect(measure_panel).to_be_visible()
        expect(rows).to_have_count(2)
        expect(rows.nth(1)).to_contain_text("C CB")
        expect(page.locator("#molecule-other-contact-list li")).to_have_count(1)
        expect(page.locator("#molecule-candidate-list li")).to_have_count(1)
        press(salt)                                                                          # 📏 × 🏷️: both
        expect(picked).to_have_text("🎯 3–3.1 Å · ⚡ 塩橋 · 1 接触 · ⚛️ 2 原子")
        expect(view).to_have_attribute("data-glow", "2")
        expect(salt).to_have_attribute("aria-pressed", "true")
        expect(rows).to_have_count(1)
        expect(rows.first).to_contain_text("塩橋")
        expect(page.locator("#molecule-other-contact-list li")).to_have_count(0)
        expect(page.locator("#molecule-candidate-list li")).to_have_count(1)
        press(bar)                                                                           # 🏷️ alone
        expect(picked).to_have_text("🎯 ⚡ 塩橋 · 1 接触 · ⚛️ 2 原子")
        press(salt)                                                                          # neither: off
        expect(view).to_have_attribute("data-glow", "0")
        expect(picked).to_have_text("")
        expect(rows).to_have_count(1)
        bar.focus()
        page.keyboard.press("Enter")                                                         # ⌨️ the same with a key
        expect(view).to_have_attribute("data-glow", "3")
        invocations = page.evaluate("window.moleculeInvocations")
        assert invocations[0] == "structure_analysis" and invocations[1:]
        assert set(invocations[1:]) == {"geometry"}
        assert page.evaluate("window.moleculeLimits") == [300] * len(invocations)
        assert page.evaluate("window.moleculeOptions.slice(1).every(row => row.include_connections === undefined)")
        figures = page.locator("#molecule-figures svg")
        expect(figures).to_have_count(2)                                    # 📏 the distances · 🏷️ the candidate kinds
        assert "📏 原子間の距離" in figures.nth(0).inner_html() and "⚡ 塩橋" in figures.nth(1).inner_html()
        assert "#db6d28" in figures.nth(1).inner_html()                    # the ⚡ bar has the ⚡ line's colour
        assert all(figures.nth(i).bounding_box()["width"] <= width for i in range(2))
        # Delayed selection and measurement replies both belong to their original source.
        for operation in ("selection", "measurement"):
            page.evaluate("""() => {
              window.moleculeOldReply = false;
              delete window.releaseMoleculeRequest;
              const post = Worker.prototype.postMessage;
              Worker.prototype.postMessage = function(message, ...args) {
                if (message[1] !== 'invoke_json' || message[2][0] !== 'ssislib.structure_tools') return post.call(this, message, ...args);
                Worker.prototype.postMessage = post;
                const worker = this;
                worker.addEventListener('message', function observe(event) {
                  if (event.data[0] !== message[0]) return;
                  worker.removeEventListener('message', observe);
                  window.moleculeOldReply = true;
                });
                window.releaseMoleculeRequest = () => post.call(worker, message, ...args);
              };
            }""")
            if operation == "selection":
                press(salt)
            else:
                page.locator("#molecule-measure").click()
            page.wait_for_function("typeof window.releaseMoleculeRequest === 'function'")
            name = f"replacement-{operation}.pdb"
            page.locator("#molecule-file").set_input_files(files=[{"name": name, "mimeType": "chemical/x-pdb", "buffer": pdb}])
            expect(status).to_contain_text(name)
            expect(source_tab).to_have_attribute("aria-current", "page")
            expect(measure_panel).to_be_hidden()
            page.evaluate("window.releaseMoleculeRequest()")
            page.wait_for_function("window.moleculeOldReply === true")
            expect(page.locator("#molecule-measure")).to_be_enabled()
            expect(measured).to_contain_text("📏 で原子どうしの距離")
            expect(figures).to_have_count(0)
            expect(relations).to_be_hidden()
            expect(rows).to_have_count(0)
            expect(links).to_be_disabled()
            expect(view).to_have_attribute("data-glow", "0")
            expect(page.locator("#molecule-source-elements")).to_have_text("")
            page.locator("#molecule-measure").click()
            expect(measured).to_contain_text("🤝 A–B 1 · 🔗 1 本")
            expect(figures).to_have_count(2)
        # Fault the real Pyodide worker while an explicit SSIS request is pending.
        page.locator("#molecule-file").set_input_files(files=[
            {"name": "recover.pdb", "mimeType": "chemical/x-pdb", "buffer": pdb},
        ])
        expect(status).to_contain_text("recover.pdb")
        expect(page.locator("#molecule-deposited-count")).to_have_text("登録された接続の記録（全文） · 1 件")
        expect(figures).to_have_count(0)
        assert len(page.workers) == 1
        failed_worker = page.workers[0]
        page.evaluate("""() => {
          const post = Worker.prototype.postMessage;
          window.moleculeRecoveryCalls = [];
          Worker.prototype.postMessage = function(message, ...args) {
            if (message[1] === 'invoke_json' && message[2][0] === 'ssislib.structure_tools'
                && message[2][1] === 'structure_analysis') {
              window.moleculeRecoveryCalls.push(this);
              if (window.moleculeRecoveryCalls.length === 1) return;
            }
            return post.call(this, message, ...args);
          };
        }""")
        measure = page.locator("#molecule-measure")
        measure.click()
        page.wait_for_function("window.moleculeRecoveryCalls.length === 1")
        expect(measure).to_be_disabled()
        fault = "EXPECTED_MOLECULE_WORKER_FAULT"
        failed_worker.evaluate("(message) => { setTimeout(() => { throw Error(message); }, 100); }", fault)
        expect(measured).to_contain_text(fault, timeout=30000)
        expect(measure).to_be_enabled()
        expect(figures).to_have_count(0)
        assert page.evaluate("window.moleculeRecoveryCalls.length === 1")
        assert failed_worker not in page.workers
        measure.click()
        expect(measured).to_contain_text("📏 2 接触（≤ 4 Å）", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(figures).to_have_count(2)
        expect(page.locator("#molecule-source-elements")).to_contain_text("元のファイル · 3 原子")
        assert page.evaluate("""window.moleculeRecoveryCalls.length === 2 &&
                               window.moleculeRecoveryCalls[0] !== window.moleculeRecoveryCalls[1]""")
        assert len(page.workers) == 1 and failed_worker not in page.workers
        errors[:] = [error for error in errors if fault not in error]

        page.locator("#molecule-file").set_input_files(files=[{"name": "two.xyz", "mimeType": "text/plain",
                                                               "buffer": b"2\nCO\nC 0 0 0\nO 1.13 0 0\n"}])
        expect(status).to_have_text("⚛️ two.xyz · 2 原子 · 🧬 1 鎖")
        expect(page.locator("#molecule-source-elements")).to_have_text("")
        expect(page.locator("#molecule-deposited")).to_be_hidden()
        expect(relations).to_be_hidden()
        expect(rows).to_have_count(0)
        expect(elements).to_have_count(2)
        expect(page.locator("#molecule-element-total")).to_contain_text("2 原子")
        assert elements.evaluate_all("rows => Object.fromEntries(rows.map(row => [row.dataset.element, Number(row.dataset.count)]))") == {"C": 1, "O": 1}
        expect(elements.first).to_contain_text("50.00%")
        expect(page.locator("#molecule-measure")).to_be_disabled()          # 📏 SSIS reads PDB / mmCIF only
        expect(figures).to_have_count(0)
        expect(links).to_be_disabled()
        expect(view).to_have_attribute("data-links", "0")
        expect(view).to_have_attribute("data-glow", "0")
        assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")

        # The display's first model is not SSIS's original all-model, all-altloc source.
        multi = (b"MODEL        1\n"
               b"ATOM      1  NZ  LYS A   1       0.000   1.250   2.500  1.00  0.00           N  \n"   # ⚡ a salt-bridge pair (3.00 Å)
               b"ATOM      2  OD1 ASP B   2       3.000   1.250   2.500  1.00  0.00           O  \n"   # and, in the same 3.0–3.1 Å bin,
               b"ATOM      3  CB  ALA A   3       0.000   4.300   2.500  1.00  0.00           C  \n"   # a plain contact (3.05 Å)
               b"ATOM      4  CB BALA A   3     100.000   4.300   2.500  0.50  0.00           C  \n"
               b"ENDMDL\nMODEL        2\n"
               b"HETATM    5 ZN    ZN C   1       0.000   1.250   2.500  1.00  0.00          ZN  \nENDMDL\nEND\n")
        page.locator("#molecule-file").set_input_files(files=[{"name": "alt-model.pdb", "mimeType": "chemical/x-pdb", "buffer": multi}])
        expect(status).to_have_text("⚛️ alt-model.pdb · 3 原子 · 🧬 2 鎖")
        expect(page.locator("#molecule-element-total")).to_contain_text("表示モデル · 3 原子")
        page.locator("#molecule-measure").click()
        expect(page.locator("#molecule-source-elements")).to_contain_text("元のファイル · 5 原子", timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(page.locator("#molecule-source-elements")).to_contain_text("C 2（40.00%）")
        expect(page.locator("#molecule-source-elements")).to_contain_text("Zn 1（20.00%）")
        expect(page.locator("#molecule-element-total")).to_contain_text("表示モデル · 3 原子")
        # Use a synthetic RNA/ion fixture: exercise only the existing renderer and
        # Worker calls, not a consumer-side chemistry implementation.
        rna = (b"HETATM    1   MG  MG A   1       0.000   0.000   0.000  1.00  0.00          MG  \n"
               b"ATOM      2  OP1   G A   2       2.200   0.000   0.000  1.00  0.00           O  \n"
               b"ATOM      3   N6   A A   3      10.000   0.000   0.000  1.00  0.00           N  \n"
               b"ATOM      4   O4   U A   4      12.900   0.000   0.000  1.00  0.00           O  \n"
               b"ATOM      5   N1   G A   5      20.000   0.000   0.000  1.00  0.00           N  \n"
               b"ATOM      6   O2   U A   6      22.900   0.000   0.000  1.00  0.00           O  \n"
               b"END\n")
        page.locator("#molecule-file").set_input_files(files=[{"name": "rna-interactions.pdb", "mimeType": "chemical/x-pdb", "buffer": rna}])
        expect(status).to_contain_text("rna-interactions.pdb")
        page.locator("#molecule-measure").click()
        expect(measured).to_contain_text("📏 3 接触（≤ 4 Å）", timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(view).to_have_attribute("data-links", "3")
        expect(page.locator("#molecule-candidate-list li")).to_have_count(3)
        expect(page.locator("#molecule-other-contact-list li")).to_have_count(0)
        expect(page.locator("#molecule-deposited-count")).to_have_text("登録された接続の記録（全文） · 0 件")
        expect(figures).to_have_count(2)
        for key, title, color in (
                ("phosphate-contact-candidate", "⚡ リン酸基", "#0e7490"),
                ("ionic-contact-candidate", "⚡ イオン性", "#c2410c"),
                ("metal-coordination-candidate", "🧲 金属配位", "#6d28d9"),
                ("rna-wc-edge-candidate", "🧬 WC型接触", "#2563eb"),
                ("rna-wobble-edge-candidate", "🧬 G–U型接触", "#be185d"),
        ):
            mark = page.locator(f'#molecule-figures rect.point[aria-label="{title}"]')
            expect(mark).to_have_count(1)
            assert color in figures.nth(1).inner_html()
            press(mark)
            expect(picked).to_have_text(f"🎯 {title} · 1 接触 · ⚛️ 2 原子")
            expect(view).to_have_attribute("data-glow", "2")
            expect(page.locator("#molecule-candidate-list li")).to_have_count(1)
            expect(page.locator("#molecule-candidate-list li").first).to_contain_text(title)
            expect(page.locator("#molecule-candidate-list li").first).to_contain_text("未確定")
            assert page.evaluate("window.moleculeOptions.at(-1).labels") == [key]
            press(mark)
            expect(picked).to_have_text("")
        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme)
            assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
            assert all(figures.nth(i).bounding_box()["width"] <= width for i in range(2))
        assert len(modules) == 1 and not errors, (modules, errors)


def test_tone_composer_preserves_note_gates_rests_and_audio_clock():
    """Both music entries use the shared player without shortening an already prepared note again."""
    from concurrent.futures import ThreadPoolExecutor

    origin = os.environ.get("STUDIO_ORIGIN")
    if not origin:
        pytest.skip("Requires the staged Pages artifact with the licensed Tone.js build")
    from btklib.browser_parity import compare_pages

    def exercise(page, url):
        page.goto(url)
        editor = page.locator("#listen-compose [data-music-editor]")
        expect(editor.locator("#song-play")).to_be_enabled()
        page.evaluate("""async () => {
          const tone = await import('/tools/vendor/tone-studio.min.js');
          const observed = window.audioTiming = {calls: [], positions: [], reports: [], samples: []};
          const trigger = tone.Synth.prototype.triggerAttackRelease;
          tone.Synth.prototype.triggerAttackRelease = function(note, duration, time, ...rest) {
            observed.calls.push({note, duration, time});
            return trigger.call(this, note, duration, time, ...rest);
          };
          const connect = tone.Synth.prototype.toDestination;
          tone.Synth.prototype.toDestination = function(...args) {
            const voice = connect.apply(this, args);
            observed.clock = tone.getContext().rawContext;
            observed.tap = observed.clock.createAnalyser();
            observed.tap.fftSize = 2048;
            const mute = observed.clock.createGain();
            mute.gain.value = 0;
            voice.connect(observed.tap);
            observed.tap.connect(mute);
            mute.connect(observed.clock.destination);
            return voice;
          };
        }""")
        track, voice = editor.locator("[data-song-track]"), editor.locator("[data-track-voice]")
        play, status, download = editor.locator("#song-play"), editor.locator("#song-status"), None

        def only(index, typed, sound="sine", said=None):
            """One track sounds: its voice and its notes (opened as an older song's text: open_song); the other tracks are emptied."""
            voice.nth(index).select_option(sound)
            open_song(page, [typed if other == index else "" for other in range(4)], said=said)

        expect(voice.first).to_be_visible()
        assert voice.evaluate_all("nodes => nodes.map(n => n.dataset.trackVoice)") == ["piano", "guitar", "drums", "scratch"]   # 🎛 each track starts on its own voice
        only(0, "A4 C5")
        editor.locator("#song-bpm").fill("120")
        play.click()
        expect(status).to_have_text("2音を再生します。", timeout=PYODIDE_BOOT_TIMEOUT_MS)   # 🐍 the first press may boot Pyodide
        melody = page.evaluate("audioTiming.calls")
        assert [call["duration"] for call in melody] == [0.25, 0.25]
        assert melody[1]["time"] - melody[0]["time"] == pytest.approx(0.25)
        timeline = editor.locator("[data-ui-media-timeline]")
        expect(timeline).to_have_attribute("data-duration-us", "500000")
        assert timeline.locator("[data-track=melody] .ui-media-clip").evaluate_all(
            "nodes => nodes.map(n => [n.textContent, n.dataset.startUs, n.dataset.durationUs])") == [
                ["A4", "0", "250000"], ["C5", "250000", "250000"]]
        assert timeline.locator("[data-track=melody] .ui-media-lane").evaluate("el => getComputedStyle(el).position") == "relative"
        editor.locator("#song-stop").click()
        expect(timeline).to_have_attribute("data-position-us", "0")

        # 🎛 MAKIMONO's registered voices (the receipt's list) on every track, each starting on its own: 🎸 guitar plays the
        # same notes on its Sampler of the OSS recordings beside the module (loaded before the first note), and sounds.
        offered = voice.first.locator("option").evaluate_all("nodes => nodes.map(n => [n.value, n.textContent])")
        assert offered[:5] == [["sine", "〰️ sine"], ["triangle", "🔺 triangle"], ["square", "🟥 square"],
                               ["sawtooth", "🪚 sawtooth"], ["guitar", "🎸 guitar"]]
        assert all(entry in offered for entry in (["piano", "🎹 piano"], ["drums", "🥁 drums"], ["scratch", "💿 scratch"],
                                                  ["dog", "🐕 dog"], ["rooster", "🐓 rooster"])) and len(offered) >= 28
        assert voice.evaluate_all("nodes => nodes.map(n => n.dataset.trackVoice)") == ["sine", "guitar", "drums", "scratch"]   # the opened song's voices (only() put sine on the first)
        page.evaluate("""async () => {
          const tone = await import('/tools/vendor/tone-studio.min.js'), o = audioTiming;
          o.plucks = [];
          const trigger = tone.Sampler.prototype.triggerAttackRelease;
          tone.Sampler.prototype.triggerAttackRelease = function(note, duration, time, ...rest) {
            o.plucks.push({note, duration});
            return trigger.call(this, note, duration, time, ...rest);
          };
          const connect = tone.Sampler.prototype.toDestination;
          tone.Sampler.prototype.toDestination = function(...args) {
            const voice = connect.apply(this, args), clock = tone.getContext().rawContext;
            o.pluck = clock.createAnalyser();
            const mute = clock.createGain();
            mute.gain.value = 0;
            voice.connect(o.pluck);
            o.pluck.connect(mute);
            mute.connect(clock.destination);
            return voice;
          };
        }""")
        sounds = """() => {
          const signal = new Float32Array(audioTiming.pluck.fftSize);
          audioTiming.pluck.getFloatTimeDomainData(signal);
          return signal.some(sample => Math.abs(sample) > 0.001);
        }"""
        recordings = lambda folder: sorted({url.rsplit("/", 1)[1] for url in page.evaluate(   # noqa: E731
            "performance.getEntriesByType('resource').map(e => e.name)") if f"/vendor/{folder}/" in url})   # each file once, however often it played
        voice.first.select_option("guitar")
        play.click()
        expect(status).to_have_text("2音を再生します。")
        assert page.evaluate("audioTiming.plucks") == [{"note": "A4", "duration": 0.25}, {"note": "C5", "duration": 0.25}]
        page.wait_for_function(sounds, timeout=3000)
        editor.locator("#song-stop").click()
        assert recordings("guitar-acoustic") == sorted(
            f"{note}4.mp3" for note in ("C", "Cs", "D", "Ds", "E", "F", "Fs", "G", "Gs", "A", "As", "B"))   # 🎹 one octave

        # 🥁 💿 Tracks play together, each on its voice: the drum kit and an effect are Samplers of CC0 / CC BY recordings
        # (FLAC and WAV decode, and sound); the melody's rest is time that passes.
        voice.first.select_option("sine")
        open_song(page, ("A4♩ null♩ C5♩", "", "C2 F♯2 D2", "null🎵 C4♩"))   # (an older song's F♯2: sharps come in, flats go out)
        # 🥁 a kit keeps which of its sounds (kick, closed hat, snare), 💿 a single recording its degrees read in C: neither follows the key
        assert [chips(track.nth(index)) for index in (0, 2, 3)] == [["VI♩", "⏸♩", "I₅♩"], ["🥁kick♪", "🥁closed_hat♪", "🥁snare♪"], ["⏸🎵", "I♩"]]
        editor.locator("#song-key").select_option("A")
        assert heard(track.nth(0)) == ["G♭5", "⏸ 休符", "A5"] and heard(track.nth(3)) == ["⏸ 休符", "C4"]
        assert heard(track.nth(2)) == ["🥁 キットの音 kick: bass_hard", "🥁 キットの音 closed_hat: cymbal_closed", "🥁 キットの音 snare: snare_hard"]
        expect(editor.locator("[data-track-octave]").nth(2)).to_be_disabled()   # 🥁 a kit has no octaves
        editor.locator("#song-key").select_option("C")
        loops = editor.locator("[data-track-loop]")
        assert [loops.nth(index).is_checked() for index in range(4)] == [False, False, True, False]   # 🔁 the rhythm loops to start with
        page.evaluate("audioTiming.calls = []; audioTiming.plucks = []")
        play.click()
        # 🔁 the rhythm (three eighths) goes round twice, to the end of the longest track that does not loop (1.5 s)
        expect(status).to_have_text("9音を再生します。")
        assert [pluck["note"] for pluck in page.evaluate("audioTiming.plucks")] == ["C2", "Gb2", "D2"] * 2 + ["C4"]
        assert timeline.locator("[data-track=rhythm] .ui-media-clip").count() == 6   # 🔁 three eighths, looped twice
        editor.locator("#song-stop").click()
        loops.nth(2).uncheck()
        page.evaluate("audioTiming.calls = []; audioTiming.plucks = []")
        play.click()
        expect(status).to_have_text("6音を再生します。")
        together = page.evaluate("audioTiming.calls")
        assert [(call["note"], call["duration"]) for call in together] == [("A4", 0.5), ("C5", 0.5)]
        assert together[1]["time"] - together[0]["time"] == pytest.approx(1.0)
        assert page.evaluate("audioTiming.plucks") == [{"note": "C2", "duration": 0.25}, {"note": "Gb2", "duration": 0.25},
                                                       {"note": "D2", "duration": 0.25}, {"note": "C4", "duration": 0.5}]
        page.wait_for_function(sounds, timeout=3000)
        assert timeline.locator("[data-track]").evaluate_all("nodes => nodes.map(n => [n.dataset.track, n.querySelectorAll('.ui-media-clip').length])") == [
            ["melody", 2], ["rhythm", 3], ["sfx", 1]]
        expect(timeline).to_have_attribute("data-duration-us", "1500000")
        editor.locator("#song-stop").click()
        assert len(recordings("sonic-pi")) == 10 and "vinyl_scratch.flac" in recordings("sonic-pi")   # the kit's nine drums, the scratch
        voice.nth(3).select_option("dog")
        play.click()
        expect(status).to_have_text("6音を再生します。")
        editor.locator("#song-stop").click()
        assert recordings("esc-10") == ["5-231762-A-0.wav"]
        voice.nth(3).select_option("scratch")

        # 🎹 The keypad (✍️ 入力 on: it opens): a key (in the chosen octave) as the degree it is in the key, a degree or a rest,
        # with the chosen note value, goes to the end of the track last touched; ⌫ takes that track's last note off (or the
        # chip that is chosen). The song's key is any of the twelve (B♭'s I starts on B♭4).
        only(0, "")
        editor.locator("#song-key-stamp").check()
        expect(editor.locator("#song-keys-fold")).to_have_js_property("open", True)
        stamp = lambda name: editor.locator(f'#song-keys [data-note="{name}"], #song-keys [data-token="{name}"]').click()   # noqa: E731
        erase = editor.locator("#song-keys button:not([data-note]):not([data-token])")
        editor.locator("#song-octave").select_option("4")
        editor.locator("#song-unit").select_option("♪")
        track.first.locator("[data-track-name]").click()
        for name in ("C", "E♭", "G", "B♭"):
            stamp(name)
        erase.click()
        assert chips(track.first) == ["I♪", "♭III♪", "V♪"]
        editor.locator("#song-octave").select_option("5")
        editor.locator("#song-unit").select_option("♩")
        for name in ("D", "null", "vi"):
            stamp(name)
        assert chips(track.first) == ["I♪", "♭III♪", "V♪", "II₅♩", "⏸♩", "VI₅♩"]   # a degree button on a single-note track: upper case, in the chosen octave
        assert heard(track.first) == ["C4", "E♭4", "G4", "D5", "⏸ 休符", "A5"]
        track.nth(1).locator("[data-track-name]").click()       # 🎹 the chord track, a part named A: a degree button keeps its case, with the chosen ending
        part = track.nth(1).locator("[data-part-name]")
        part.fill("A")
        part.blur()
        editor.locator("#song-octave").select_option("4")
        editor.locator("#song-unit").select_option("♪")
        stamp("I")
        editor.locator("#song-ending").select_option("7")
        stamp("vi")
        editor.locator("#song-ending").select_option("")
        editor.locator("#song-on").select_option("III")         # 🎹 a bass the chord stands on: its own field, shown as "I on III"
        stamp("I")
        editor.locator("#song-on").select_option("")
        assert (chips(track.nth(1)), heard(track.nth(1))) == (["I♪", "vi7♪", "I on III♪"], ["C", "Am7", "C/E"])
        track.nth(1).locator("[data-note-index]").first.click()  # ⌫ takes the chosen chip, then the last
        erase.click()
        assert chips(track.nth(1)) == ["vi7♪", "I on III♪"]
        erase.click()
        erase.click()
        erase.click()
        assert chips(track.nth(1)) == [] and part.input_value() == "A"
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("5音を再生します。")
        assert [(call["note"], call["duration"]) for call in page.evaluate("audioTiming.calls")] == [
            ("C4", 0.25), ("Eb4", 0.25), ("G4", 0.25), ("D5", 0.5), ("A5", 0.5)]
        editor.locator("#song-stop").click()
        # ⭕ the keys go round the circle of fifths, then the relative minors
        assert editor.locator("#song-key option").all_text_contents() == (
            "C G D A E B G♭ D♭ A♭ E♭ B♭ F Am Em Bm G♭m D♭m A♭m E♭m B♭m Fm Cm Gm Dm").split()
        # 🎹 numbered chords as the Flutter studio read them: endings, ♭ degrees, a bass after "on" (it sounds first, under the root)
        only(1, "A = I on ♭III, IV, ii, v")
        expect(editor.locator("[data-track-chords]").nth(1)).to_be_checked()
        editor.locator("#song-order").fill("A")
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("13音を再生します。")
        assert [call["note"] for call in page.evaluate("audioTiming.calls")] == [
            "Eb3", "C4", "E4", "G4", "F4", "A4", "C5", "D4", "F4", "A4", "G4", "Bb4", "D5"]
        editor.locator("#song-stop").click()
        open_song(page, ("", "A = I7 Vm C/E", "", ""))            # 📥 a chord name comes in as its degree in the key of that moment (C): I/III
        assert chips(track.nth(1)) == ["I7♪", "Vm♪", "I on III♪"]   # the bass in its own field
        editor.locator("#song-key").select_option("Am")          # a minor key: its own scale (I is A; the bass III is C)
        assert heard(track.nth(1)) == ["A7", "Em", "A/C"]
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("11音を再生します。")
        assert [call["note"] for call in page.evaluate("audioTiming.calls")] == [
            "A4", "Db5", "E5", "G5", "E5", "G5", "B5", "C4", "A4", "Db5", "E5"]
        editor.locator("#song-stop").click()
        open_song(page, ("", "A = I", "", ""))
        editor.locator("#song-key").select_option("B♭")
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("3音を再生します。")
        assert [call["note"] for call in page.evaluate("audioTiming.calls")] == ["Bb4", "D5", "F5"]
        editor.locator("#song-stop").click()
        # 🎚 a track moves by whole octaves; the other tracks stay. A note name comes in as its degree and octave (C4 in B♭: II, an octave down)
        editor.locator("[data-track-octave]").nth(1).fill("1")
        voice.first.select_option("sine")
        open_song(page, ("C4", "A = I", "", ""))
        assert chips(track.first) == ["II₃♪"]
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("4音を再生します。")
        assert [call["note"] for call in page.evaluate("audioTiming.calls")] == ["C4", "Bb5", "D6", "F6"]
        editor.locator("#song-stop").click()
        # 🎚 a semitone up moves the key (B♭ → B) and the whole song with it; the rows stay
        editor.locator("#song-key-up").click()
        expect(editor.locator("#song-key")).to_have_value("B")
        assert chips(track.first) == ["II₃♪"] and heard(track.first) == ["D♭4"]
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("4音を再生します。")
        assert [call["note"] for call in page.evaluate("audioTiming.calls")] == ["Db4", "B5", "Eb6", "Gb6"]
        editor.locator("#song-stop").click()
        editor.locator("#song-key-down").click()
        expect(editor.locator("#song-key")).to_have_value("B♭")

        # 💾 📂 The song as MusicXML (Ironmate, in the room): a part per track, its notes as they sound in this key and its
        # rows as TOON beside them; it opens as it was.
        save_menu = page.locator('#tools-chrome .ui-world-side [data-menu="save"]')
        def save_musicxml():
            save_menu.locator(":scope > summary").click()
            save_menu.locator("[data-chrome-io-row] button").filter(has_text="MusicXML").click()

        editor.locator("#song-lyrics-fold > summary").click()   # 🗂️ 📝 歌詞メモ is a fold
        editor.locator("#song-lyrics").fill("歌わせないメモ")
        with page.expect_download() as saved:
            save_musicxml()
        expect(status).to_have_text("💾 song.musicxml")
        download = saved.value.path()
        score = Path(download).read_text(encoding="utf-8")
        assert saved.value.suggested_filename == "song.musicxml" and score.count("<part id=") == 4
        assert "<fifths>-2</fifths>" in score and "<transpose><chromatic>12</chromatic></transpose>" in score
        assert '<miscellaneous-field name="text">parts[1]:' in score and "  - name: A\n    notes[1]{degree,octave,note_value}:\n      I,4,8" in score
        assert '<miscellaneous-field name="chords">yes</miscellaneous-field>' in score and "notes[1]{degree,octave,note_value}:\n  II,3,8" in score
        assert "<instrument-name>drums</instrument-name>" in score and "<step>B</step><alter>-1</alter><octave>4</octave>" in score   # I in B♭ (B♭4, written flat), before the track's octave
        assert "<step>C</step><octave>4</octave>" in score
        assert '<miscellaneous-field name="loop">yes</miscellaneous-field>' not in score
        editor.locator("[data-track-octave]").nth(1).fill("0")
        editor.locator("[data-track-chords]").nth(1).uncheck()
        editor.locator("[data-track-loop]").nth(1).check()
        editor.locator("#song-key").select_option("C")
        editor.locator("#song-order").fill("?")
        voice.nth(1).select_option("tuba")
        editor.locator("#song-lyrics").fill("")
        open_song(page, ("", "", "", ""))
        open_menu = page.locator('#tools-chrome .ui-world-side [data-menu="open"]')
        open_menu.locator(":scope > summary").click()
        with page.expect_file_chooser() as opened:
            open_menu.locator("[data-chrome-io-row] label").filter(has_text="MusicXML").click()
        opened.value.set_files(download)
        expect(status).to_have_text(f"📂 {Path(download).name}（4 / 4 トラック）")
        expect(editor.locator("#song-lyrics")).to_have_value("歌わせないメモ")
        assert [chips(track.nth(index)) for index in range(4)] == [["II₃♪"], ["I♪"], [], []] and track.nth(1).locator("[data-part-name]").input_value() == "A"
        assert (editor.locator("#song-key").input_value(), editor.locator("#song-order").input_value(), voice.nth(1).input_value()) == ("B♭", "A", "sine")
        assert editor.locator("[data-track-octave]").nth(1).input_value() == "1" and editor.locator("[data-track-chords]").nth(1).is_checked()
        assert not editor.locator("[data-track-loop]").nth(1).is_checked()                     # as it was saved: not looping
        # 🔁 a looping track is written out to the song's end, and opens looping
        voice.nth(2).select_option("drums")
        open_song(page, ("C4", "A = I", "C2♩", ""))            # 🥁 the kit's first sound
        editor.locator("[data-track-loop]").nth(2).check()
        with page.expect_download() as looped:
            save_musicxml()
        expect(status).to_have_text("💾 song.musicxml")
        looping = Path(looped.value.path()).read_text(encoding="utf-8")
        assert looping.count('<miscellaneous-field name="loop">yes</miscellaneous-field>') == 1
        assert looping.split('<part id="P3">')[1].split("</part>")[0].count("<step>C</step><octave>2</octave>") == 2   # the chord track is three eighths long: C2♩ twice reaches its end
        editor.locator("[data-track-loop]").nth(2).uncheck()
        editor.locator("#song-open").set_input_files(looped.value.path())
        expect(status).to_contain_text("（4 / 4 トラック）")
        assert editor.locator("[data-track-loop]").nth(2).is_checked() and chips(track.nth(2)) == ["🥁kick♩"]
        editor.locator("[data-track-loop]").nth(2).uncheck()
        editor.locator("#song-open").set_input_files({"name": "broken.musicxml", "mimeType": "text/xml", "buffer": b"<score-partwise>"})
        expect(status).to_contain_text("開けません: invalid XML")
        editor.locator("[data-track-octave]").nth(1).fill("0")
        editor.locator("#song-key").select_option("C")
        only(0, "A4 C5")

        # 🔁 "( … )*N" repeats what it holds: in a plain track, in a part's tokens and in the song's order (QueRyu opens it)
        only(0, "(A4 C5)*2 E5")
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("5音を再生します。")
        assert [call["note"] for call in page.evaluate("audioTiming.calls")] == ["A4", "C5", "A4", "C5", "E5"]
        editor.locator("#song-stop").click()
        only(1, "A = (I)*2\nB = V")
        editor.locator("#song-order").fill("(A B)*2")
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("18音を再生します。")
        assert [call["note"] for call in page.evaluate("audioTiming.calls")] == ["C4", "E4", "G4", "C4", "E4", "G4", "G4", "B4", "D5"] * 2
        assert editor.locator("#song-sections li").all_text_contents() == ["A", "B", "A", "B"]
        editor.locator("#song-stop").click()
        only(0, "(A4 C5", said="開けません: 「( … )*回数」の形で入力してください")   # refused at the door; the song stays
        # 🔁 the whole song again when it ends, until it is stopped
        only(0, "A4")
        editor.locator("#song-bpm").fill("300")
        editor.locator("#song-loop").check()
        page.evaluate("audioTiming.calls = []")
        play.click()
        page.wait_for_function("audioTiming.calls.length >= 3", timeout=10000)
        editor.locator("#song-stop").click()
        expect(status).to_have_text("停止しました。")
        rounds = page.evaluate("audioTiming.calls.length")
        page.wait_for_timeout(600)
        assert page.evaluate("audioTiming.calls.length") == rounds and {call["note"] for call in page.evaluate("audioTiming.calls")} == {"A4"}
        editor.locator("#song-loop").uncheck()
        editor.locator("#song-bpm").fill("120")
        only(0, "A4 C5")

        # Non-integral BPM uses the provider's exact integer plan, not a seconds round trip.
        editor.locator("#song-bpm").fill("137")
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("2音を再生します。")
        expect(timeline).to_have_attribute("data-duration-us", "437956")
        assert timeline.locator("[data-track=melody] .ui-media-clip").nth(1).get_attribute("data-start-us") == "218978"
        assert [call["duration"] for call in page.evaluate("audioTiming.calls")] == pytest.approx([0.218978] * 2)
        editor.locator("#song-stop").click()
        editor.locator("#song-bpm").fill("120")
        page.evaluate("audioTiming.calls = []")
        only(1, "A = I\nB = V")
        editor.locator("#song-order").fill("B A B")
        play.click()
        expect(status).to_have_text("9音を再生します。")
        arrangement = page.evaluate("audioTiming.calls")
        assert [call["duration"] for call in arrangement] == pytest.approx([0.25] * 9)
        assert [call["time"] - arrangement[0]["time"] for call in arrangement] == pytest.approx(
            [index * 0.25 for index in range(9)])
        sections = timeline.locator("[data-track=sections] .ui-media-clip")
        assert sections.evaluate_all("nodes => nodes.map(n => [n.textContent, n.dataset.startUs])") == [
            ["B", "0"], ["A", "750000"], ["B", "1500000"]]
        expect(timeline).to_have_attribute("data-duration-us", "2250000")
        editor.locator("#song-stop").click()
        expect(editor.locator("#song-sections [aria-current]")).to_have_count(0)
        expect(timeline).to_have_attribute("data-position-us", "0")

        # A new audition takes the current BPM and order; no stale clip or position survives.
        editor.locator("#song-bpm").fill("90")
        editor.locator("#song-order").fill("A B A")
        page.evaluate("audioTiming.calls = []")
        page.evaluate("""() => {
          const host = document.getElementById('song-timeline');
          window.timelinePositions = [];
          const observer = new MutationObserver(records => {
            for (const r of records) if (r.target.matches('[data-ui-media-timeline]'))
              window.timelinePositions.push(Number(r.target.dataset.positionUs));
          });
          observer.observe(host, {subtree:true, attributes:true, attributeFilter:['data-position-us']});
        }""")
        play.click()
        expect(status).to_have_text("9音を再生します。")
        expect(timeline).to_have_attribute("data-duration-us", "3000000")
        assert sections.evaluate_all("nodes => nodes.map(n => [n.textContent, n.dataset.startUs])") == [
            ["A", "0"], ["B", "1000000"], ["A", "2000000"]]
        assert timeline.locator("[data-track=chords] .ui-media-clip").nth(1).get_attribute("data-start-us") == "333333"
        assert timeline.locator("[data-track=chords] .ui-media-clip").nth(1).get_attribute("data-duration-us") == "333334"   # ends at 666667, where the next starts
        calls = page.evaluate("audioTiming.calls")
        assert [c["duration"] for c in calls] == pytest.approx([0.333333, 0.333334, 0.333333] * 3)
        assert calls[1]["time"] - calls[0]["time"] == pytest.approx(0.333333)
        page.wait_for_function("timelinePositions.some(p => p > 0)")
        editor.locator("#song-stop").click()
        expect(timeline).to_have_attribute("data-position-us", "0")
        expect(editor.locator("#song-sections [aria-current]")).to_have_count(0)

        # 256 BPM has an exact half-microsecond boundary; the provider rounds the absolute start.
        editor.locator("#song-bpm").fill("256")
        page.evaluate("audioTiming.calls = []")
        play.click()
        expect(status).to_have_text("9音を再生します。")
        expect(timeline).to_have_attribute("data-duration-us", "1054688")
        assert sections.evaluate_all("nodes => nodes.map(n => [n.textContent, n.dataset.startUs])") == [
            ["A", "0"], ["B", "351563"], ["A", "703125"]]
        assert [call["duration"] for call in page.evaluate("audioTiming.calls")] == pytest.approx([0.117188, 0.117187] * 4 + [0.117188])   # each ends where the next starts
        editor.locator("#song-stop").click()
        expect(timeline).to_have_attribute("data-position-us", "0")

        # Rests are unoccupied timeline intervals, not note tokens. The 1.5 s gap also
        # leaves room for Tone's release envelope before checking actual silence.
        notes = [{"note": "A4", "start_us": 250000, "duration_us": 250000},
                 {"note": 523.251, "start_us": 2000000, "duration_us": 212500}]
        page.evaluate("""notes => {
          const o = audioTiming;
          o.calls = []; o.positions = []; o.reports = []; o.samples = [];
          document.dispatchEvent(new CustomEvent('studio-audio-play', {detail: {
            tracks: [{name: "音符", notes}],
            report: text => o.reports.push({text, time: o.clock.currentTime}),
            position: positionUs => {
              const elapsed = positionUs === null ? null : positionUs / 1e6;
              o.positions.push({positionUs, elapsed, time: o.clock.currentTime});
              if (elapsed === null) return;
              const signal = new Float32Array(o.tap.fftSize);
              o.tap.getFloatTimeDomainData(signal);
              o.samples.push({elapsed, rms: Math.sqrt(signal.reduce((sum, x) => sum + x*x, 0) / signal.length)});
            },
          }}));
        }""", notes)
        page.wait_for_function("audioTiming.reports.some(x => x.text === '試聴が終わりました。')", timeout=6000)
        expect(timeline).to_have_attribute("data-duration-us", "2212500")
        expect(timeline).to_have_attribute("data-position-us", "0")
        assert timeline.locator("[data-track=track-0] .ui-media-clip").evaluate_all(
            "nodes => nodes.map(n => [n.dataset.startUs, n.dataset.durationUs])") == [
                ["250000", "250000"], ["2000000", "212500"]]
        expect(timeline.locator("[data-track=sections]")).to_have_count(0)
        # Let another two paint frames run: completion must remain a single notification.
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        observed = page.evaluate("""() => {
          const {calls, positions, reports, samples} = audioTiming;
          return {calls, positions, reports, samples};
        }""")
        assert [call["note"] for call in observed["calls"]] == ["A4", 523.251]
        assert [call["duration"] for call in observed["calls"]] == pytest.approx([0.25, 0.2125])
        start = observed["calls"][0]["time"] - notes[0]["start_us"] / 1e6
        assert [call["time"] - start for call in observed["calls"]] == pytest.approx([0.25, 2])
        positions = observed["positions"]
        assert positions and positions[-1]["elapsed"] is None
        assert sum(position["elapsed"] is None for position in positions) == 1
        assert all(type(position["positionUs"]) is int for position in positions[:-1])
        elapsed = [position["elapsed"] for position in positions[:-1]]
        assert elapsed == sorted(elapsed)
        assert all(0 <= value < 2.2125 for value in elapsed)
        assert any(0 <= value < 0.2 for value in elapsed)  # leading rest keeps timeline zero
        assert any(0.6 <= value < 1.9 for value in elapsed)  # cursor advances through the gap
        assert all(abs(position["time"] - start - position["elapsed"]) < 0.025 for position in positions[:-1])
        ended = [report for report in observed["reports"] if report["text"] == "試聴が終わりました。"]
        assert len(ended) == 1 and 2.2125 <= ended[0]["time"] - start < 2.7125
        sounding = [sample["rms"] for sample in observed["samples"] if 0.35 <= sample["elapsed"] < 0.47]
        silent = [sample["rms"] for sample in observed["samples"] if 1.65 <= sample["elapsed"] < 1.9]
        assert sounding and max(sounding) > 0.001, observed["samples"]
        assert silent and max(silent) < 0.0001, observed["samples"]
        # Compare stable contract values between the two entries, not frame count or
        # wall-clock timestamps, which legitimately depend on browser scheduling.
        return {"melody_durations": [call["duration"] for call in melody],
                "arrangement_durations": [round(call["duration"], 6) for call in arrangement],
                "notes": [call["note"] for call in observed["calls"]],
                "durations": [round(call["duration"], 6) for call in observed["calls"]],
                "starts": [round(call["time"] - start, 6) for call in observed["calls"]],
                "end_notifications": len(ended), "cleared": positions[-1]["elapsed"] is None}

    # BTK owns its Playwright runtime; the file's other tests keep a module-scoped
    # runtime alive, so run the comparison on its own thread instead of nesting loops.
    with ThreadPoolExecutor(max_workers=1) as comparison:
        reference, candidate = comparison.submit(
            compare_pages, f"{origin}/tools/#listen-compose", f"{origin}/tools/#composition", exercise).result()
    for observation in (reference, candidate):
        assert not observation.page_errors
        assert [url for url in observation.requests if url.endswith("/tone-studio.min.js")] == [
            f"{origin}/tools/vendor/tone-studio.min.js"]


def test_world_styles_leave_the_mobile_chat_sheet_inside_the_viewport(staged_chromium, request):
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    assert not staged_chromium.contexts, "previous test retained a context"
    with staged_chromium.new_context(viewport={"width": 320, "height": 800}) as context:
        page = context.new_page()
        page.goto(origin + "/tools/#worlds")
        expect(page.locator("#worlds")).to_be_visible()
        page.evaluate("location.hash = 'chat'")
        sheet = page.locator("#tools-chat-sheet")
        expect(sheet).to_be_visible()
        box = sheet.bounding_box()
        assert 0 <= box["x"] and box["x"] + box["width"] <= 320
        assert page.evaluate("document.documentElement.scrollWidth === 320")
        sheet.locator(".ui-sheet-close").click()
        expect(sheet).to_be_hidden()


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged MAKIMONO modules")
@pytest.mark.parametrize("width", [320, 1280])
def test_rich_markdown_live_esm_appearance(staged_chromium, width):
    with staged_chromium.new_context(viewport={"width": width, "height": 848}) as context:
        page = context.new_page()
        page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#better-than-word")
        source = page.locator("#rich-markdown-source")
        page.locator("#rich-markdown-workspace details > summary").first.click()
        source.fill("# Original text")
        inspector = page.locator('[data-studio-inspector="rich-markdown-inspector"]')
        expect(inspector).not_to_have_attribute("open", "")
        inspector.locator("> summary").click()
        inspector.get_by_role("button", name="文書ブロックを追加").click()
        live = page.frame_locator("#rich-markdown-live")
        first = live.locator('[data-document-block="block-1"]')
        expect(first).to_contain_text("ここに本文を書く", timeout=90_000)
        inspector.get_by_role("button", name="文書ブロックを追加").click()
        target = inspector.locator("#rich-markdown-element")
        expect(target.locator("option")).to_have_count(2, timeout=90_000)
        target.select_option("block-2")
        font = inspector.get_by_label("フォント")
        font.select_option("Yu Mincho")
        second = live.locator('[data-document-block="block-2"]')
        expect(second).to_have_css("font-family", '"Yu Mincho", Meiryo, sans-serif', timeout=90_000)
        expect(first).not_to_have_css("font-family", '"Yu Mincho", Meiryo, sans-serif')
        assert source.input_value().startswith("# Original text")
        inspector.get_by_role("button", name="見た目をリセット").click()
        expect(second).not_to_have_css("font-family", '"Yu Mincho", Meiryo, sans-serif', timeout=90_000)
        inspector.locator("#rich-markdown-layer").select_option("blocks")
        expect(page.locator("#rich-markdown-layer-view")).to_contain_text("document-block", timeout=90_000)
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged MAKIMONO modules")
def test_rich_markdown_live_esm_matches_build_and_loads_only_on_edit(staged_chromium, tmp_path):
    import hashlib
    import time

    evidence = {"edit_seconds_including_debounce": {}, "assets": {}}
    timings = evidence["edit_seconds_including_debounce"]

    origin = os.environ["STUDIO_ORIGIN"]
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("rich_markdown_parity", root / "tools/rich_markdown.py")
    rich = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rich)
    owners = rich.summoned()
    assert "latex" in owners and "python" in owners
    tex = r"\frac{123}{456}"
    code = 'print("編集 </script> & <img src=x onerror=parent.trapped=1>")'
    expected_tex = owners["latex"](tex)
    expected_code = owners["python"](code)
    with staged_chromium.new_context(viewport={"width": 320, "height": 848}) as context:
        page = context.new_page()
        requests = []
        errors = []
        page.on("request", lambda req: requests.append(req.url))
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(origin + "/tools/#better-than-word").ok
        page.locator("#rich-markdown-workspace > details > summary").click()
        box = page.locator("#rich-markdown-source")
        expect(box).to_be_visible()
        # 📖 every section, and the preview keeps it while typed. Pressed beside the open manuscript on purpose: scroll-driven
        # figures in the closed sections once kept Chromium too busy here to take a click (PySaiyanWeBoo #828 stills them).
        page.locator("#rich-markdown-document .ui-nav-every").check()
        handbook = rich.preset_documents()[rich.SOURCE]                                # 📗 every Markdown and Python source it shows is colored
        colored = len(re.findall(r"^(`{3,})(?:markdown|python)[ \t]*$", handbook, re.M))
        assert colored >= 3                                                           # ❓💡, a tool page, Python, and 🧰 the notations
        expect(page.locator("#rich-markdown-document pre.shiki")).to_have_count(colored)
        def modules():
            return [url for url in requests if "/rich-markdown/" in url and url.endswith(".mjs")]
        assert modules() == []
        frame = page.frame_locator("#rich-markdown-live")
        original = box.input_value()
        # Append a heading as a real edit. Replacing the entire 100k-character handbook through fill()
        # spends most of the browser action on reinserting unchanged text, before the app can render.
        suffix = "\n## unchanged\n"
        box.press("Control+End")
        assert box.evaluate("el => el.selectionStart === el.value.length && el.selectionEnd === el.value.length")
        page.keyboard.insert_text(suffix)
        assert box.input_value() == original + suffix
        expect(frame.locator("h2", has_text="unchanged")).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
        assert modules() == []
        started = time.perf_counter()
        math_source = "\x60\x60\x60latex\n" + tex + "\n\x60\x60\x60\n"
        box.fill(math_source)
        expect(frame.locator("mfrac mn", has_text="123")).to_be_visible(timeout=60000)
        timings["cold_temml"] = time.perf_counter() - started
        assert sorted(url.rsplit("/", 1)[1] for url in modules()) == ["temml-bridge.mjs", "temml.mjs"]
        def normalized(selector, html):
            return frame.locator(selector).evaluate(
                """(node, source) => { const t = node.ownerDocument.createElement('template');
                    t.innerHTML = source; return node.isEqualNode(t.content.firstElementChild); }""", html)
        assert normalized(".ui-math-scroll", expected_tex)
        started = time.perf_counter()
        code_source = "\x60\x60\x60python\n" + code + "\n\x60\x60\x60\n"
        invalid = "\x60\x60\x60latex\n\\frac{\n\x60\x60\x60\n\x60\x60\x60unknown\n<script>parent.trapped=1</script>\n\x60\x60\x60\n"
        unsafe_tex = "\x60\x60\x60latex\n\\href{javascript:alert(1)}{untrusted}\n\x60\x60\x60\n"
        box.fill(math_source + "\n" + code_source + "\n" + invalid + "\n" + unsafe_tex)
        expect(frame.locator("pre.shiki")).to_be_visible(timeout=60000)
        timings["cold_shiki"] = time.perf_counter() - started
        assert normalized("pre.shiki", expected_code)
        assert frame.locator(".ui-math-scroll").first.evaluate("(node, source) => { const t = node.ownerDocument.createElement('template'); t.innerHTML = source; return node.isEqualNode(t.content.firstElementChild); }", expected_tex)
        assert frame.locator("code.language-latex").count() >= 1
        assert frame.locator('[href^="javascript:"], [src^="javascript:"]').count() == 0
        assert frame.locator("code.language-unknown").count() == 1
        assert frame.locator("script, img").count() == 0
        assert page.evaluate("window.trapped === undefined")
        assert page.locator("#rich-markdown-live").get_attribute("sandbox") == "allow-same-origin"
        assert sorted(url.rsplit("/", 1)[1] for url in modules()) == ["shiki.mjs", "temml-bridge.mjs", "temml.mjs"]
        started = time.perf_counter()
        box.fill(math_source.replace("123", "789") + "\n" + code_source)
        expect(frame.locator("mfrac mn", has_text="789")).to_be_visible(timeout=60000)
        timings["warm"] = time.perf_counter() - started
        assert len(modules()) == 3
        for width in (320, 1280):
            page.set_viewport_size({"width": width, "height": 848})
            for theme in ("github-like", "terminal"):
                manuscript = box.input_value()
                shown = frame.locator("#rich-markdown-document").inner_html()
                loaded = modules()
                menu = page.locator('.ui-chrome [data-menu="settings"]')
                if not menu.evaluate("d => d.open"):
                    menu.locator("> summary").click()
                page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
                menu.locator("> summary").click()
                # Theme-only changes must reach the existing preview without re-rendering it.
                expect(frame.locator("body")).to_have_attribute("data-ui-theme", theme)
                assert box.input_value() == manuscript
                assert frame.locator("#rich-markdown-document").inner_html() == shown
                assert modules() == loaded
                heading = f"{width}-{theme}"
                box.fill(math_source + "\n" + code_source + "\n## " + heading + "\n")
                expect(frame.locator("h2", has_text=heading)).to_be_visible(timeout=60000)
                assert frame.locator("body").get_attribute("data-ui-theme") == theme
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                fraction = frame.locator("mfrac")
                above, below = [node.bounding_box() for node in fraction.locator(":scope > *").all()]
                assert above["y"] + above["height"] <= below["y"] + 1
                assert normalized("pre.shiki", expected_code)
                assert normalized(".ui-math-scroll", expected_tex)
                # Edit the provider-owned examples: avoid reusing the build's drawn cache.
                source = SITE_READ("docs/site.md#handbook")
                examples = source.split("\n### 区間ごとの変化を比べる\n", 1)[1].split("\n### 表で比べ、カードで補足する\n", 1)[0]
                examples = "### 区間ごとの変化を比べる\n" + examples
                examples = examples.replace("区間ごとの構造（模式）", "区間ごとの構造（編集）").replace("正常な再生成と連続MISS", "正常な再生成と連続MISS（編集）").replace("キャッシュ検査の流れ（模式）", "キャッシュ検査の流れ（編集）")
                examples = examples.replace("復元の完全性（模式）", "復元の完全性（編集）").replace("ワークフローの部分再実行（模式）", "ワークフローの部分再実行（編集）")
                for name in ("RCC-5の集合関係", "概念束", "分類体系の変遷", "3つの専門体系"):
                    examples = examples.replace(name + "（模式）", name + "（編集）")
                box.fill(examples + "\n## figures-" + heading + "\n")
                expect(frame.locator("h2", has_text="figures-" + heading)).to_be_visible(timeout=60000)
                cells = frame.locator("[data-grid-cell-label]")
                expect(cells).to_have_count(12)
                assert cells.all_text_contents() == ["MISS", "HIT", "MISS", "HIT", "MISS", "HIT", "HIT", "MISS", "MISS", "MISS", "HIT", "HIT"]
                image = frame.locator("figure.dragowing-figure svg")
                expect(image).to_have_count(7)
                svgs = image.evaluate_all("nodes => nodes.map(svg => new XMLSerializer().serializeToString(svg))")
                assert all(label in svgs[0] for label in ("区間1", "区間2", "区間3", "stroke-dasharray"))
                for svg, title in zip(svgs[1:6], ("反射率と半値", "温度と波長スペクトル", "スリット数と回折強度",
                                                 "開閉条件と正規化包絡", "共振と半電力幅"), strict=True):
                    assert title in svg
                wave_svg = svgs[-1]
                from xml.etree import ElementTree as ET
                signal = ET.fromstring(wave_svg)
                ns = "{http://www.w3.org/2000/svg}"
                assert "復元の完全性（編集）" in wave_svg
                assert sum(p.get("stroke") == "#b91c1c" for p in signal.iter(ns + "path")) == 2
                assert sum(r.get("fill") == "#dc2626" for r in signal.iter(ns + "rect")) == 2
                diagrams = frame.locator(".ascii-artist-card-diagram")
                expect(diagrams).to_have_count(5)
                for label in ("入力・変更確認", "Python検査", "JS検査", "関連テスト再実行", "検証済み結果復元", "検証結果の統合"):
                    expect(diagrams.nth(1)).to_contain_text(label)
                expect(diagrams.first.locator("[data-diagram-route-label]")).to_have_count(2)
                assert diagrams.first.locator("[data-diagram-route-label]").all_text_contents() == ["保存済み", "未保存"]
                relations = frame.locator(".ascii-artist-set-relation")
                expect(relations).to_have_count(5)
                for item, relation, formula in zip(relations.all(),
                        ("equal", "proper_subset", "proper_superset", "overlap", "disjoint"),
                        ("A = B", "A ⊊ B", "A ⊋ B", "A ∩ B ≠ ∅; A ⊄ B; B ⊄ A", "A ∩ B = ∅")):
                    expect(item).to_have_attribute("data-set-relation", relation)
                    expect(item.locator("[data-set-formula]")).to_have_text(formula)
                    expect(item.locator("svg text")).to_have_text(["A", "B"])
                for index, labels in ((2, ("楽器全体", "弦楽器", "電子楽器", "エレキギター")),
                                      (3, ("分類A1", "分類A2", "分類BC", "分割", "統合")),
                                      (4, ("つながり — 12分類", "かたち — 8分類", "分類 — 10分類"))):
                    for label in labels:
                        expect(diagrams.nth(index)).to_contain_text(label)
                assert frame.locator("code.language-ascii-figure").count() == 0
                toon_examples = source.split("\n### Markdown と TOON で書く\n", 1)[1].split("\n### 手順と状態を並べる\n", 1)[0]
                kinds = SITE_READ("docs/site.md#examples")   # 🗃️ the chart and the diagram are 例の工房's
                toon_examples += "".join("\n```toon\n" + next(body for body in re.findall(r"^```toon\n(.*?)^```$", kinds, re.M | re.S)
                                                             if body.startswith(kind) and "（TOON）" in body) + "```\n" for kind in ("multi-series:", "diagram:"))
                toon_examples = toon_examples.replace("frac[2]: x,2", "frac[2]: x,3").replace("（TOON）", "（TOON編集）")
                box.fill(toon_examples + "\n## toon-" + heading + "\n")
                expect(frame.locator("h2", has_text="toon-" + heading)).to_be_visible(timeout=60000)
                expect(frame.locator("mfrac > mn", has_text=re.compile(r"^3$")).first).to_be_visible()   # the edited `math:` tree, after the one-line formulas
                expect(frame.locator("figure.dragowing-figure svg")).to_have_count(1)
                expect(frame.locator(".ascii-artist-card-diagram")).to_have_count(1)
                expect(frame.locator(".ascii-artist-card-diagram")).to_contain_text("検証済み結果復元")
                assert frame.locator("code.language-toon").count() == 0
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                assert len(modules()) == 3
        menu.locator("> summary").click()
        page.select_option(".ui-chrome [data-ui-theme-switch]", "")
        menu.locator("> summary").click()
        expect(frame.locator("body")).to_have_attribute(
            "data-ui-theme", page.locator("body").get_attribute("data-ui-theme"))
        # An incomplete fence is not delegated by the Markdown parser.
        box.fill("\x60\x60\x60latex\n\\frac{99}{88}")
        expect(frame.locator("code.language-latex")).to_be_visible(timeout=60000)
        assert frame.locator("math").count() == 0
        assert len(modules()) == 3
        evidence["resource_timing"] = page.evaluate("""() => performance.getEntriesByType('resource')
            .filter(e => e.name.includes('/rich-markdown/') && e.name.endsWith('.mjs'))
            .map(e => ({name: e.name.split('/').pop(), transfer_bytes: e.transferSize,
                        encoded_body_bytes: e.encodedBodySize, duration_ms: e.duration}))""")
        for name in ("temml.mjs", "shiki.mjs", "temml-bridge.mjs"):
            response = context.request.get(origin + "/tools/rich-markdown/" + name)
            assert response.ok
            data = response.body()
            evidence["assets"][name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            if name != "temml-bridge.mjs":
                provider = name.removesuffix(".mjs")
                receipt = context.request.get(origin + "/tools/rich-markdown/" + provider + ".build.json")
                assert receipt.ok
                manifest = receipt.json()["module" if provider == "temml" else "bundle"]
                assert evidence["assets"][name]["sha256"] == manifest["sha256"]
                evidence["assets"][name]["gzip_bytes"] = manifest["gzip_bytes"]
        # Preset selection must not silently replace a draft, even while a file is loading.
        preset = page.locator("#rich-markdown-case")   # 📚 at the top of the page, as the visitor finds it
        draft = "## unsaved preset draft\n"
        box.fill(draft)
        page.once("dialog", lambda dialog: dialog.dismiss())
        open_document(page, "docs/agent-terms-glossary.md")
        expect(box).to_have_value(draft)
        expect(preset).to_have_value("")   # ✏️ the draft came from no document of the library
        page.evaluate("""() => {
            const original = File.prototype.arrayBuffer;
            File.prototype.arrayBuffer = function () {
                return this.name === 'delayed.md'
                    ? new Promise(resolve => { window.releaseRichImport = () => original.call(this).then(resolve); })
                    : original.call(this);
            };
        }""")
        page.locator("#rich-markdown-file").set_input_files({
            "name": "delayed.md", "mimeType": "text/markdown", "buffer": b"## delayed old file\n",
        })
        page.wait_for_function("typeof window.releaseRichImport === 'function'")
        page.once("dialog", lambda dialog: dialog.accept())
        open_document(page, "docs/site.md#handbook")
        expect(box).to_have_value(original)
        page.evaluate("window.releaseRichImport()")
        frame.locator(".ui-nav-every").check(timeout=60000)
        expect(frame.locator("h3", has_text="区間ごとの変化を比べる")).to_be_visible(timeout=60000)
        expect(box).to_have_value(original)
        page.locator("#rich-markdown-file").set_input_files({
            "name": "fresh.md", "mimeType": "text/markdown", "buffer": b"## fresh file\n",
        })
        expect(frame.locator("h2", has_text="fresh file")).to_be_visible(timeout=60000)
        expect(box).to_have_value("## fresh file\n")
        assert not errors, errors
        evidence["status"] = "pass"
        output = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or tmp_path)
        output.mkdir(parents=True, exist_ok=True)
        (output / "rich-markdown-live-esm.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width, height", [(1200, 900), (390, 844)])
def test_rich_markdown_line_chart_time_moves_by_scrolling_its_strip(staged_chromium, tmp_path, width, height):
    """🎚️ The published 📝 room shows the nephron note's line charts with their scroll strips: scrolling one moves the
    cursor and the dots along x, with no button or script of the page's own."""
    with staged_chromium.new_context(viewport={"width": width, "height": height}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#better-than-word").ok
        page.locator("#rich-markdown-workspace details > summary").first.click()
        page.locator("#rich-markdown-source").fill((Path(__file__).resolve().parents[1] / "docs/nephron-filtration.md").read_text(encoding="utf-8"))
        frame = page.frame_locator("#rich-markdown-live")
        strip = frame.locator(".dw-read").first
        expect(strip).to_be_visible(timeout=60000)
        assert frame.locator(".dw-read").count() == 2
        assert frame.locator(".dw-scrub button, .dw-scrub input").count() == 0
        output = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or tmp_path)
        output.mkdir(parents=True, exist_ok=True)
        last = strip.locator("li").count() - 1
        assert last >= 2
        steps = (0, last // 2, last)
        seen = []
        for step in steps:
            scroll_strip(strip, step)
            seen.append(strip.evaluate("""s => {
              const figure = s.closest('.dw-scrub'), plot = figure.querySelector('.dw-plot').getBoundingClientRect();
              const x = e => e.getBoundingClientRect().left + e.getBoundingClientRect().width / 2 - plot.left;
              return {index: Math.round(s.scrollLeft / s.clientWidth), cursor: x(figure.querySelector('.dw-cursor')),
                      dots: [...figure.querySelectorAll('.dw-dot')].map(x)} }"""))
            strip.screenshot(path=str(output / f"nephron-scroll-strip-{width}w-step{step}.png"))
        assert [s["index"] for s in seen] == list(steps), seen
        cursors = [s["cursor"] for s in seen]
        assert cursors[0] < cursors[1] < cursors[2], seen
        assert all(abs(dot - s["cursor"]) <= 1.5 for s in seen for dot in s["dots"]), seen
        assert not errors, errors

@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width,height", [(320, 848), (1280, 900)])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_spectral_readouts_are_local_and_independent(staged_chromium, width, height, scheme):
    """Use the published scriptless preview and canonical BTK scroll observation."""
    from btklib.platform_adapter import horizontal_scroll_checkpoint

    with staged_chromium.new_context(viewport={"width": width, "height": height}, color_scheme=scheme) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#better-than-word").ok
        open_document(page, "docs/site.md#handbook")
        frame = page.frame_locator("#rich-markdown-live")
        frame.locator(".ui-nav-every").check(timeout=60000)
        first = frame.locator('.dw-read[aria-label="離隔 (FSR比)を動かす"]')
        second = frame.locator('.dw-read[aria-label="波長 (µm)を動かす"]')
        expect(first).to_be_visible(timeout=60000)
        expect(second).to_be_visible(timeout=60000)
        assert page.locator("#rich-markdown-live").get_attribute("sandbox") == "allow-same-origin"

        def inspect(strip, step):
            strip.scroll_into_view_if_needed()
            scroll_strip(strip, step)
            return strip.evaluate("""e => {
                const f = e.closest('.dw-scrub'), p = f.querySelector('.dw-plot').getBoundingClientRect();
                const x = el => { const r = el.getBoundingClientRect(); return r.left + r.width/2 - p.left; };
                const i = Math.round(e.scrollLeft/e.clientWidth), card = e.children[i];
                return {index:i, text:card.innerText, cursor:x(f.querySelector('.dw-cursor')),
                    dots:[...f.querySelectorAll('.dw-dot')].map(x),
                    cardWidth:card.clientWidth, cardScrollWidth:card.scrollWidth, cardHeight:card.clientHeight,
                    container:getComputedStyle(f).containerType};
            }""")

        for strip in (first, second):
            strip.scroll_into_view_if_needed()
            receipt = horizontal_scroll_checkpoint(strip, require_scroll=True)
            assert receipt["ok"], receipt
        initial = inspect(first, 10)
        assert initial["index"] == 10 and "離隔 (FSR比) 0" in initial["text"]
        selected = inspect(first, 13)
        assert selected["index"] == 13 and "離隔 (FSR比) 0.05" in selected["text"]
        assert initial["cursor"] < selected["cursor"]
        other = inspect(second, 3)
        assert other["index"] == 3 and "波長 (µm) 0.5" in other["text"]
        assert first.evaluate("e => Math.round(e.scrollLeft/e.clientWidth)") == 13
        for observation in (initial, selected, other):
            assert observation["container"] == "inline-size"
            assert observation["cardHeight"] > 0
            assert observation["cardScrollWidth"] <= observation["cardWidth"] + 1
            assert observation["dots"] and all(abs(dot - observation["cursor"]) <= 1.5 for dot in observation["dots"])
        assert not errors, errors



@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Archify viewer")
@pytest.mark.parametrize("width", [320, 1280])
def test_video_archify_uses_local_viewer_and_restores_timeline(staged_chromium, width):
    with staged_chromium.new_context(viewport={"width": width, "height": 800}) as context:
        page = context.new_page()
        modules = []
        page.on("request", lambda request: modules.append(request.url)
                if request.url.endswith("/vendor/archify-viewer.mjs") else None)
        page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        speech = page.locator("#video-speech")
        motion_tab(page, "#video-speech")
        speech.fill("水位を比較する|1200")
        assert not modules
        diagram = {"schema_version": 1, "diagram_type": "tree", "meta": {"title": "FFSS"},
                   "nodes": [{"id": "root", "label": "FFSS"}, {"id": "child", "label": "水槽", "parent": "root"}]}
        page.locator("#video-open-plan").set_input_files(
            {"name": "diagram.json", "mimeType": "application/json", "buffer": json.dumps(diagram).encode()})
        doc = page.frame_locator("#video-document iframe")
        toggle = doc.locator("[data-tree-toggle]").first
        toggle.click()
        expect(toggle).to_have_attribute("aria-expanded", "false")
        page.locator("#video-story").click()
        expect(doc.locator("html")).to_have_attribute("data-story-ready", "true")
        seek = doc.locator(".timeline")
        expect(seek).to_be_visible()
        assert seek.evaluate("el => el.clientWidth >= 100 && document.documentElement.scrollWidth <= innerWidth + 1")
        assert len(modules) == 1
        page.locator("#video-return").click()
        expect(page.locator("#video-document iframe")).to_have_count(0)
        expect(speech).to_have_value("水位を比較する|1200")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("control", ["song-cochlea-mic", "song-sample-rec"])
def test_tone_composer_capture_releases_media_on_tool_switch(staged_chromium, control):
    """Hold a synthetic media request, leave the workshop, then return and start normally."""
    with staged_chromium.new_context() as context:
        page = context.new_page()
        page.add_init_script("""(() => {
          const Audio = window.AudioContext;
          const createSource = Audio.prototype.createMediaStreamSource;
          const Recorder = window.MediaRecorder;
          const probe = window.captureProbe = {requests: [], sources: 0, recordings: 0};
          Audio.prototype.createMediaStreamSource = function (stream) {
            ++probe.sources;
            return createSource.call(this, stream);
          };
          window.MediaRecorder = class extends Recorder {
            start(...args) { ++probe.recordings; return super.start(...args); }
          };
          Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {value: () => {
            const audio = new Audio();
            const destination = audio.createMediaStreamDestination();
            const oscillator = audio.createOscillator();
            oscillator.connect(destination);
            oscillator.start();
            const track = destination.stream.getAudioTracks()[0];
            const stop = track.stop.bind(track);
            track.stop = () => { stop(); audio.close(); };
            return new Promise(resolve => {
              probe.requests.push({track, ready: () => resolve(destination.stream)});
            });
          }});
        })()""")
        page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#listen-compose")
        button = page.locator("#listen-compose #" + control)

        def go(route):
            page.evaluate("route => { location.hash = route; }", route)
            page.wait_for_function("route => uiViews.current === route", arg=route)

        def start():
            button.evaluate("""el => {
              for (let p = el.parentElement; p; p = p.parentElement)
                if (p instanceof HTMLDetailsElement) p.open = true;
            }""")
            button.click()

        start()
        page.wait_for_function("captureProbe.requests.length === 1")
        go("motion")
        page.evaluate("captureProbe.requests[0].ready()")
        page.wait_for_function("captureProbe.requests[0].track.readyState === 'ended'", timeout=5000)
        assert page.evaluate("[captureProbe.sources, captureProbe.recordings]") == [0, 0]

        go("listen-compose")
        start()
        page.wait_for_function("captureProbe.requests.length === 2")
        page.evaluate("captureProbe.requests[1].ready()")
        expect(button).to_have_attribute("aria-pressed", "true")
        assert page.evaluate("[captureProbe.sources, captureProbe.recordings]") == (
            [1, 0] if control == "song-cochlea-mic" else [0, 1]
        )
        go("motion")
        page.wait_for_function("captureProbe.requests[1].track.readyState === 'ended'", timeout=5000)
        go("listen-compose")
        expect(button).to_have_attribute("aria-pressed", "false")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
def test_tone_composer_hears_a_high_recording_and_keeps_both_channels(staged_chromium):
    """🎙 A synthetic C6 (left and right at different levels) is named by SSIS in the page's Python, and the pad keeps it in stereo."""
    with staged_chromium.new_context() as context:
        page = context.new_page()
        page.add_init_script("""Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {value: async () => {
          const audio = new AudioContext(), to = audio.createMediaStreamDestination(), merger = audio.createChannelMerger(2);
          await audio.resume();
          merger.connect(to);
          for (const [harmonic, level] of [[1, .4], [2, .2], [3, .1]]) for (const side of [0, 1]) {
            const tone = audio.createOscillator(), gain = audio.createGain();
            tone.frequency.value = 1046.502 * harmonic;
            gain.gain.value = side ? level / 2 : level;
            tone.connect(gain).connect(merger, 0, side);
            tone.start();
          }
          return to.stream;
        }})""")
        page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#listen-compose")
        home = page.locator("#listen-compose")
        opened = "el => { for (let p = el.parentElement; p; p = p.parentElement) if (p instanceof HTMLDetailsElement) p.open = true; }"
        home.locator("#song-sample-rec").evaluate(opened)
        home.locator("#song-sample-rec").click()
        expect(home.locator("#song-sample-status")).to_contain_text("C6", timeout=90000)
        home.locator("#song-pad-register").evaluate(opened)
        expect(home.locator("#song-pad option").nth(1)).to_be_attached()
        home.locator("#song-pad").select_option(index=1)
        home.locator("#song-pad-register").click()
        expect(home.locator("#song-pad-status")).to_contain_text("録音を登録しました")
        kept = page.evaluate("""() => new Promise((resolve, reject) => {
          const open = indexedDB.open("portfolio-song-pads", 1);
          open.onerror = () => reject(open.error);
          open.onsuccess = () => {
            const all = open.result.transaction("samples").objectStore("samples").getAll();
            all.onsuccess = () => resolve(all.result.map(row => {
              const wav = new DataView(row.wav), peak = [0, 0];
              for (let at = 44; at + 3 < wav.byteLength; at += 4) for (const side of [0, 1]) peak[side] = Math.max(peak[side], Math.abs(wav.getInt16(at + 2 * side, true)));
              return {baseMidi: row.baseMidi, channels: wav.getUint16(22, true), share: peak[1] / peak[0]};
            }));
          };
        })""")
        assert [(row["baseMidi"], row["channels"]) for row in kept] == [(84, 2)]
        assert 0.4 < kept[0]["share"] < 0.6


@pytest.mark.parametrize("width", [320, 1280])
def test_tone_composer_adds_and_selects_tracks_in_shared_rail(staged_chromium, request, width):
    """🎹 One rail selects and adds tracks without changing explicit input routing or starting audio."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width":width,"height":800}, has_touch=width<500, is_mobile=width<500) as context:
        page=context.new_page()
        requests=[]
        page.route("**/pyodide*", lambda route: route.abort())
        page.on("request", lambda req: requests.append(req.url) if req.url.endswith("/tone-studio.min.js") else None)
        page.add_init_script("""localStorage.setItem("portfolio-song",JSON.stringify({key:"C",bpm:120,order:"",tracks:Array.from({length:14},(_,i)=>({
          id:"track-"+(i+1),name:"Track "+(i+1),voice:"piano",notes:[],octave_shift:0,solo:false,mute:false,input_target:false
        }))}));""")
        page.goto(f"{origin}/tools/#listen-compose")
        editor=page.locator("#listen-compose [data-music-editor]")
        tracks=editor.locator("[data-song-track]")
        rail=editor.locator("[data-ui-artifact-tabs]").filter(has=page.locator("#song-track-tabs"))
        add=rail.locator("#song-track-add[data-ui-artifact-add]")
        expect(editor.locator("#song-track-add")).to_have_count(1)
        expect(add).to_be_enabled()
        expect(tracks).to_have_count(14)
        def tab(n): return rail.locator(f"[data-ui-artifact-tab='track-{n}']")
        def box(n): return editor.locator(f"[data-track-id='track-{n}']")
        expect(tab(1)).to_have_attribute("aria-current","page")
        expect(editor.locator("#song-keys-fold")).to_have_js_property("open",False)
        add.click()
        expect(tracks).to_have_count(15)
        expect(tab(15)).to_have_attribute("aria-current","page")
        expect(box(15)).to_have_attribute("data-current","")
        editor.locator("#song-key-stamp").check()
        expect(editor.locator("#song-keys-fold")).to_have_js_property("open",True)
        editor.locator('#song-keys [data-token="I"]').click()
        expect(box(15).locator("[data-note-index]")).to_have_text(["I♪"])
        expect(box(1).locator("[data-note-index]")).to_have_count(0)
        # Explicit targets remain checked when tabs switch or the next track is added.
        box(1).locator("[data-track-input]").check()
        box(15).locator("[data-track-input]").check()
        box(15).locator("[data-track-solo]").check()
        box(1).locator("[data-track-mute]").check()
        add.click()
        expect(tracks).to_have_count(16)
        expect(add).to_be_disabled()
        expect(tab(16)).to_have_attribute("aria-current","page")
        expect(box(1).locator("[data-track-input]")).to_be_checked()
        expect(box(15).locator("[data-track-input]")).to_be_checked()
        expect(box(1).locator("[data-track-mute]")).to_be_checked()
        expect(box(15).locator("[data-track-solo]")).to_be_checked()
        expect(box(16).locator("[data-track-input]")).not_to_be_checked()
        editor.locator('#song-keys [data-token="vii"]').click()
        expect(box(1).locator("[data-note-index]")).to_have_text(["VII♪"])
        expect(box(15).locator("[data-note-index]")).to_have_text(["I♪","VII♪"])
        expect(box(16).locator("[data-note-index]")).to_have_count(0)
        box(1).locator("[data-track-input]").uncheck()
        box(15).locator("[data-track-input]").uncheck()
        tab(16).click()
        tab(16).press("ArrowLeft")
        expect(tab(15)).to_be_focused()
        expect(tab(15)).to_have_attribute("aria-current","page")
        page.keyboard.press("0")
        expect(box(15).locator("[data-note-index]")).to_have_text(["I♪","VII♪","⏸♪"])
        expect(box(16).locator("[data-note-index]")).to_have_count(0)
        box(16).locator("[data-track-remove]").click()
        expect(add).to_be_enabled()
        add.click()
        expect(rail.locator("[data-ui-artifact-tab='track-17']")).to_have_attribute("aria-current","page")
        expect(tracks).to_have_count(16)
        assert not requests, requests
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")


def test_tone_composer_toon_keeps_track_ids_and_colors(staged_chromium, request):
    """Download and reopen through the wasm room, not the checkout-only Python path."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": 1280, "height": 800}) as context:
        page = context.new_page()
        page.goto(f"{origin}/tools/#listen-compose")
        editor = page.locator("#listen-compose [data-music-editor]")
        add = editor.locator("#song-track-add")
        tracks = editor.locator("[data-song-track]")
        expect(tracks).to_have_count(4)
        add.click()
        add.click()
        track6 = editor.locator('[data-track-id="track-6"]')
        expect(track6).to_have_count(1)
        appearance = editor.locator("[data-song-appearance-host]")
        editor.locator("#song-look > summary").click()   # 🗂️ 🎨 トラックの見た目 is a fold
        appearance.locator("select").first.select_option("track-6")
        appearance.locator('input[type="color"]').fill("#aa0000")
        editor.locator("#song-key-stamp").check()                # ✍️ a note into the new track: D in C is II
        track6.locator("[data-track-name]").click()
        editor.locator('#song-keys [data-note="D"]').click()
        editor.locator('[data-track-id="track-5"] [data-track-remove]').click()
        add.click()
        expect(editor.locator('[data-track-id="track-7"]')).to_have_count(1)
        expect(track6.locator("[data-note-index]")).to_have_text(["II♪"])

        save = page.locator('#tools-chrome [data-menu="save"]')
        save.locator(":scope > summary").click()
        with page.expect_download(timeout=PYODIDE_BOOT_TIMEOUT_MS) as saved:
            save.locator("[data-chrome-io-row]").get_by_role("button", name="TOON を書き出す").click()
        expect(editor.locator("#song-status")).to_have_text("💾 song.toon")
        original = Path(saved.value.path()).read_bytes()
        assert b"track-6" in original and b"#aa0000" in original
        assert "notes[1]{degree,octave,note_value}:\n        II,4,8\n".encode() in original and b"transpose" not in original and b"text:" not in original   # 🎼 one note a row
        root = page.locator('[data-ui-design-scope="listen-compose"]')
        root.locator("#listen-compose-design-choice").evaluate("el=>{el.value='editing';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        expect(root).to_have_attribute("data-ui-design", "editing")
        save.locator(":scope > summary").click()
        with page.expect_download() as alternate:
            save.locator("[data-chrome-io-row]").get_by_role("button", name="TOON を書き出す").click()
        assert alternate.value.suggested_filename == "song.toon"
        assert Path(alternate.value.path()).read_bytes() == original
        editor.locator("#song-open-toon").set_input_files(
            {"name": "tracks.toon", "mimeType": "text/plain", "buffer": original.replace(b"track-7", b"track-8")}
        )
        expect(editor.locator("#song-status")).to_contain_text("tracks.toon", timeout=60000)
        assert tracks.evaluate_all("boxes => boxes.map(box => box.dataset.trackId)")[-2:] == ["track-6", "track-8"]
        expect(track6.locator("[data-note-index]")).to_have_text(["II♪"])
        appearance.locator("select").first.select_option("track-6")
        expect(appearance.locator('input[type="color"]')).to_have_value("#aa0000")
        add.click()
        assert tracks.evaluate_all("boxes => boxes.map(box => box.dataset.trackId)")[-3:] == ["track-6", "track-8", "track-9"]
        # 📝 the song is kept as one draft a moment after the last edit: wait for that draft to hold the last track, not a fixed pause
        page.wait_for_function("""() => JSON.parse(localStorage.getItem("portfolio-song") || '{"tracks": []}')
            .tracks.map(track => track.id).slice(-3).join() === 'track-6,track-8,track-9'""")
        page.reload()
        expect(tracks).to_have_count(7)
        expect(track6.locator("[data-note-index]")).to_have_text(["II♪"])
        fold = editor.locator("#song-look")
        expect(fold).to_have_js_property("open", False)
        fold.locator(":scope > summary").click()
        appearance.locator("select").first.select_option("track-6")
        expect(appearance.locator('input[type="color"]')).to_have_value("#aa0000")


@pytest.mark.parametrize("width", [320, 1280])
def test_tone_composer_restores_swapped_track_ids_atomically(staged_chromium, request, width):
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 800}) as context:
        page = context.new_page()
        page.add_init_script("""localStorage.setItem("portfolio-song", JSON.stringify({tracks:
            [6, 5, 8, 9, 2, 3, 4].map(n => ({
                id: "track-" + n, name: "Part " + n, voice: "piano", notes: [{degree: n === 6 ? "II" : "I", octave: 4, note_value: 8}],
                appearance: n === 6 ? {color: "#aa0000"} : n === 5 ? {color: "#00aa00"} : {},
            })),
        }))""")
        page.goto(f"{origin}/tools/#listen-compose")
        editor = page.locator("#listen-compose [data-music-editor]")
        tracks = editor.locator("[data-song-track]")
        expect(tracks).to_have_count(7)
        appearance = editor.locator("[data-song-appearance-host]")
        editor.locator("#song-look > summary").click()   # 🗂️ 🎨 トラックの見た目 is a fold
        for track_id, color in (("track-6", "#aa0000"), ("track-5", "#00aa00")):
            appearance.locator("select").first.select_option(track_id)
            expect(appearance.locator('input[type="color"]')).to_have_value(color)
        expect(editor.locator('[data-track-id="track-6"] [data-note-index]')).to_have_text(["II♪"])


def test_a_draft_of_the_first_rows_comes_back_as_todays(staged_chromium, request):
    """📥 A draft this browser kept with the first columns (value, an octave from 0, a kit's n-th sound, the track's octave) opens as
    today's rows, sounding the same, and is kept as those."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": 390, "height": 800}) as context:
        page = context.new_page()
        page.add_init_script("""if (!localStorage.getItem("portfolio-song")) localStorage.setItem("portfolio-song", JSON.stringify({key: "G", bpm: 90, order: "", tracks: [
            {id: "m", name: "M", voice: "piano", octave: 1, notes: [{degree: "I", octave: 0, value: 8}, {degree: null, octave: 0, value: 4}, {degree: "V", octave: -1, value: 4, dots: 1}]},
            {id: "r", name: "R", voice: "drums", octave: 0, notes: [{sound: 1, value: 4}, {sound: 3, value: 8}]}]}))""")
        page.goto(f"{origin}/tools/#listen-compose")
        tracks = page.locator("#listen-compose [data-song-track]")
        expect(tracks.first.locator("[data-note-index]")).to_have_text(["I♪", "⏸♩", "V₃♩·"], timeout=PYODIDE_BOOT_TIMEOUT_MS)   # 🐍 the door boots Pyodide
        assert heard(tracks.first) == ["G5", "⏸ 休符", "D5"] and tracks.first.locator("[data-track-octave]").input_value() == "1"
        assert chips(tracks.nth(1)) == ["🥁kick♩", "🥁closed_hat♪"]
        page.wait_for_function('!localStorage.getItem("portfolio-song").includes(\'"value":\')')
        kept = page.evaluate('JSON.parse(localStorage.getItem("portfolio-song")).tracks[0]')
        assert kept["octave_shift"] == 1 and "octave" not in kept and kept["notes"][0] == {"degree": "I", "octave": 4, "note_value": 8}


def test_the_studio_shows_its_song_without_python(staged_chromium, request):
    """🎚 A first visit draws the manuscript's song before (and without) Python; only playing needs it, and says why it cannot."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": 390, "height": 800}) as context:
        page = context.new_page()
        page.route("**/pyodide*", lambda route: route.abort())
        page.goto(f"{origin}/tools/#listen-compose")
        editor = page.locator("#listen-compose [data-music-editor]")
        tracks = editor.locator("[data-song-track]")
        expect(tracks.first.locator("[data-note-index]")).to_have_text(["I♪", "III♪", "V♪", "I₅♪"])
        assert chips(tracks.nth(2)) == ["🥁kick♩", "🥁closed_hat♩", "🥁snare♩", "🥁closed_hat♩"]
        expect(editor.locator("#song-status")).to_have_text("")
        editor.locator("#song-play").click()
        expect(editor.locator("#song-status")).to_contain_text("Python を読み込めません")


@pytest.mark.parametrize("track", [
    {"voice": "piano", "transpose": 12, "text": "C4 E4 G4 C5"},                                       # 📥 text, until 2026-12-27
    {"voice": "piano", "octave": 1, "notes": [{"degree": degree, "octave": octave, "value": 8}        # the first rows
                                               for degree, octave in (("I", 0), ("III", 0), ("V", 0), ("I", 1))]},
], ids=["text", "first-rows"])
def test_an_older_draft_waits_for_python_unharmed(staged_chromium, request, track):
    """📥 An older draft needs Python to be read. Without it the page says so and an edit is not written over the draft; the next
    visit with Python has the same song, kept as rows from then on."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    draft = {"key": "C", "bpm": 90, "order": "", "lyrics": "", "tracks": [{"id": "m", "name": "M", "chords": False, "loop": False, **track}]}
    with staged_chromium.new_context(viewport={"width": 390, "height": 800}) as context:
        page = context.new_page()
        page.add_init_script(f"""if (!localStorage.getItem("portfolio-song")) localStorage.setItem("portfolio-song", {json.dumps(json.dumps(draft))})""")
        page.route("**/pyodide*", lambda route: route.abort())
        page.goto(f"{origin}/tools/#listen-compose")
        editor = page.locator("#listen-compose [data-music-editor]")
        box = editor.locator("[data-song-track]").first
        expect(editor.locator("#song-status")).to_contain_text("Python を読み込めません")
        expect(editor.locator("#song-status")).to_contain_text("前回の曲は残してあります")
        editor.locator("#song-bpm").fill("77")
        page.wait_for_timeout(600)                               # 📝 longer than an edit waits to be kept
        assert page.evaluate('JSON.parse(localStorage.getItem("portfolio-song"))') == draft
        page.unroute("**/pyodide*")
        # Report the actual recovery state, not just the original four empty tracks, if the Python room cannot restore.
        failed_runtime = []
        def runtime_path(url):
            path = urlsplit(url).path
            return path if "pyodide" in path or path.endswith(("/python.json", "/toon.json", "/tone-studio.build.json")) else None
        def runtime_failed(request):
            if path := runtime_path(request.url):
                failed_runtime.append((path, request.failure))
        def runtime_response(response):
            if response.status >= 400 and (path := runtime_path(response.url)):
                failed_runtime.append((path, response.status))
        page.on("requestfailed", runtime_failed)
        page.on("response", runtime_response)
        page.reload()
        try:
            expect(editor.locator("[data-song-track]")).to_have_count(1, timeout=PYODIDE_BOOT_TIMEOUT_MS)
        except AssertionError as error:
            status = editor.locator("#song-status").text_content(timeout=5000)
            unchanged = page.evaluate('JSON.parse(localStorage.getItem("portfolio-song"))') == draft
            raise AssertionError(f"{error}\nRecovery status: {status!r}; original draft intact: {unchanged}; "
                                 f"failed runtime requests: {failed_runtime}") from error
        expect(box.locator("[data-note-index]")).to_have_text(["I♪", "III♪", "V♪", "I₅♪"])
        assert heard(box) == ["C5", "E5", "G5", "C6"]
        page.wait_for_function('JSON.parse(localStorage.getItem("portfolio-song")).tracks[0].octave_shift === 1')
        page.route("**/pyodide*", lambda route: route.abort())
        page.reload()                                            # 🐍 read once: the next visit shows it without Python
        expect(box.locator("[data-note-index]")).to_have_text(["I♪", "III♪", "V♪", "I₅♪"])
        expect(editor.locator("#song-bpm")).to_have_value("90")


def test_tone_composer_keeps_whole_draft_without_loading_legacy_fields(staged_chromium, request):
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": 320, "height": 800}) as context:
        page = context.new_page()
        page.add_init_script("""if (!localStorage.getItem("portfolio-song")) {
            for (const [key, value] of Object.entries({
                bpm: "137", lyrics: "以前の歌詞", "track-0": "D4", "solo-0": "1", "mute-1": "1",
            })) localStorage.setItem("pswb-drafts:portfolio-song-" + key, value);
        }""")
        page.goto(f"{origin}/tools/#listen-compose")
        editor = page.locator("#listen-compose [data-music-editor]")
        tracks = editor.locator("[data-song-track]")
        bpm = editor.locator("#song-bpm")
        expect(bpm).not_to_have_value("137")
        expect(editor.locator("#song-lyrics")).not_to_have_value("以前の歌詞")
        expect(tracks.nth(0).locator("[data-track-solo]")).not_to_be_checked()
        expect(tracks.nth(1).locator("[data-track-mute]")).not_to_be_checked()
        tracks.nth(0).locator("[data-track-solo]").check()
        tracks.nth(1).locator("[data-track-mute]").check()
        bpm.fill("149")
        page.wait_for_function('JSON.parse(localStorage.getItem("portfolio-song"))?.bpm === 149')
        page.reload()
        expect(bpm).to_have_value("149")
        expect(editor.locator("#song-lyrics")).not_to_have_value("以前の歌詞")
        expect(tracks.nth(0).locator("[data-track-solo]")).to_be_checked()
        expect(tracks.nth(1).locator("[data-track-mute]")).to_be_checked()
        assert page.evaluate('localStorage.getItem("pswb-drafts:portfolio-song-bpm")') == "137"


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Video Studio and TOON room")
def test_video_archify_plan_restores_track_appearance(staged_chromium):
    """Round-trip the workshop's own TOON plan, then replace it with a legacy JSON plan."""
    origin = os.environ["STUDIO_ORIGIN"]

    def open_studio(context):
        page = context.new_page()
        page.goto(origin + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        panel = page.locator("[data-video-appearance-host]")
        return page, panel.locator("select"), panel.locator('input[type="color"]'), panel.locator(
            'input[type="text"]'), panel.locator('input[type="number"]')

    def save_plan(page):
        button = page.locator("#video-save-plan")
        label = button.get_attribute("data-chrome-io")
        save = page.locator('.ui-chrome [data-menu="save"]')
        if save.get_attribute("open") is None:
            save.locator(":scope > summary").click()
        with page.expect_download(timeout=PYODIDE_BOOT_TIMEOUT_MS) as saved:
            save.locator("[data-chrome-io-row] :is(button, a)").filter(has_text=label).click()
        assert saved.value.suggested_filename == "video-plan.toon"
        return saved.value.path().read_bytes()

    with staged_chromium.new_context(viewport={"width": 1280, "height": 800}) as context:
        page, slot, color, font, size = open_studio(context)
        motion_tab(page, "[data-video-appearance-host]")
        slot.select_option("speech")
        expect(size).to_have_value("40")   # 📝 the example manuscript's ``video:`` block sets it
        slot.select_option("")             # 🌐 all tracks: a font here is what every track without its own shows
        font.fill("Yu Gothic")
        slot.select_option("gif")
        # PSWB shows inherited values as placeholders, not persisted overrides.
        expect(font).to_have_value("")
        expect(font).to_have_attribute("placeholder", "Yu Gothic")
        expect(page.locator("#video-caption")).to_have_css("font-family", re.compile("Yu Gothic"))
        slot.select_option("speech")
        motion_tab(page, "#video-speech")
        page.locator("#video-speech").fill("見出しを読む|1200")
        motion_tab(page, "[data-video-appearance-host]")
        color.fill("#ab1234")
        font.fill("Yu Mincho")
        size.fill("42")
        slot.select_option("sfx")
        color.fill("#386641")  # an empty lane's authored look is still part of the plan
        saved = save_plan(page)
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        if not settings.evaluate("el=>el.open"):
            settings.locator("> summary").click()
        settings.locator('[data-chrome-choice="motion-design"]').select_option("editing")
        expect(page.locator('[data-ui-design-scope="motion"]')).to_have_attribute("data-ui-design","editing")
        settings.locator("> summary").click()
        assert save_plan(page) == saved  # same actual TOON payload with the alternate design
        expect(slot).to_have_value("sfx")
        expect(color).to_have_value("#386641")
        assert saved.count(b"appearance:") == 3 and b"#16a34a" not in saved   # 🌐 + 🗣️ + 💿; 🎞 sets nothing
        from scripts.cli_support import toon as structure
        plan = structure.parse_toon(saved)
        assert plan["appearance"]["font"] == "Yu Gothic"
        tracks = {row["id"]: row for row in plan["tracks"]}
        assert tracks["speech"]["appearance"] == {"color": "#ab1234", "font": "Yu Mincho", "size": 42}
        assert tracks["sfx"]["appearance"] == {"color": "#386641"}
        assert not tracks.get("gif", {}).get("appearance")

    with staged_chromium.new_context(viewport={"width": 1280, "height": 800}) as context:
        page, slot, color, font, size = open_studio(context)
        page.locator("#video-open-plan").set_input_files(
            {"name": "plan.toon", "mimeType": "text/plain", "buffer": saved})
        expect(page.locator("#video-speech")).to_have_value("見出しを読む|1200", timeout=60000)
        motion_tab(page, "[data-video-appearance-host]")
        slot.select_option("speech")
        expect(color).to_have_value("#ab1234")
        expect(font).to_have_value("Yu Mincho")
        expect(size).to_have_value("42")
        slot.select_option("sfx")
        expect(color).to_have_value("#386641")
        expect(font).to_have_value("")
        expect(font).to_have_attribute("placeholder", "Yu Gothic")
        assert save_plan(page) == saved
        legacy = {"schema": "portfolio-video-plan/1", "speech": [{"text": "旧原稿", "duration_us": 900000}]}
        page.locator("#video-open-plan").set_input_files(
            {"name": "legacy.json", "mimeType": "application/json", "buffer": json.dumps(legacy).encode()})
        expect(page.locator("#video-speech")).to_have_value("旧原稿|900")
        expect(color).to_have_value("#ea580c")
        slot.select_option("speech")
        expect(color).to_have_value("#2563eb")
        expect(font).to_have_value("")
        expect(font).to_have_attribute("placeholder", "Meiryo")
        expect(size).to_have_value("")
        expect(size).to_have_attribute("placeholder", "36")
        expect(page.locator("#video-caption")).to_have_css("font-family", re.compile("Meiryo"))
        expect(page.locator("#video-caption")).to_have_css("font-size", "36px")


@pytest.mark.parametrize("width", [320, 1280])
def test_video_adds_independent_display_and_narration_tracks(staged_chromium, request, width):
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 800}) as context:
        page = context.new_page()
        page.add_init_script("""(() => {
          window.spoken = [];
          const start = AudioBufferSourceNode.prototype.start;
          AudioBufferSourceNode.prototype.start = function(...args) {
            if (this.buffer) window.spoken.push(this.buffer.duration);
            return start.apply(this, args);
          };
        })()""")
        page.goto(origin + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        speech = page.locator("#video-speech")
        motion_tab(page, "#video-speech")
        speech.fill("既定の字幕|2000")
        expect(page.locator("[data-video-track]")).to_have_count(3)
        for ident, text in [("display-1", "表示一|1800"), ("display-2", "表示二|2200"),
                            ("narration-3", "読み上げ一|1800"), ("narration-4", "読み上げ二|2000")]:
            motion_tab(page, "#video-add-display")      # 🗂️ a new track opens its own tab, its field focused
            page.locator("#video-add-display" if ident.startswith("display") else "#video-add-speech").click()
            expect(page.locator(f"[data-video-track='{ident}'] textarea")).to_be_focused()
            page.locator(f"[data-video-track='{ident}'] textarea").fill(text)
        expect(page.locator("#video-overlays span")).to_have_text(["表示一", "表示二"])
        expect(page.locator("#video-caption")).to_have_text("既定の字幕")
        plan = saved_plan(page)
        assert [row["id"] for row in plan["text_tracks"]] == ["display-1", "display-2", "narration-3", "narration-4"]
        assert plan["duration_us"] == 2200000
        assert plan["speech"][0]["duration_us"] == 2000000
        page.locator("#video-play").click()
        page.wait_for_function("spoken.length === 3", timeout=60000)
        assert all(duration > 0.2 for duration in page.evaluate("spoken"))
        page.locator("#video-stop").click()
        # 📂 a plan kept while a device's voice could be named (until 2026-12-29) opens as any other: the name is left out
        page.locator("#video-open-plan").set_input_files({"name": "plan.json", "mimeType": "application/json", "buffer": json.dumps(
            {**plan, "speech_voice": "fixture-en", "text_tracks": [{**row, "voice": "fixture-ja"} for row in plan["text_tracks"]]}).encode()})
        expect(page.locator("#video-status")).to_contain_text("計画の読み上げを復元しました")
        assert "voice" not in json.dumps(saved_plan(page, timeout=WARM_PYODIDE_TIMEOUT_MS))
        page.evaluate("spoken.length = 0")
        page.locator("#video-play").click()
        page.wait_for_function("spoken.length === 3", timeout=60000)
        assert all(duration > 0.2 for duration in page.evaluate("spoken"))
        page.locator("#video-stop").click()
        expect(page.locator("#video-overlays span")).to_have_text(["表示一", "表示二"])
        motion_tab(page, "[data-video-track='display-1']")
        page.locator("[data-video-track='display-1']").get_by_role("button", name="トラックを削除", exact=True).click()
        expect(page.locator("#video-overlays span")).to_have_text(["表示二"])
        expect(page.locator("#video-add-display")).to_be_focused()
        page.locator("#video-add-display").click()
        expect(page.locator("[data-video-track='display-5']")).to_have_count(1)


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the common artifact rail")
@pytest.mark.parametrize("width,theme", [(320,"modern"),(320,"github-like"),(1280,"modern"),(1280,"github-like")])
def test_video_artifact_tabs_keep_track_edits_and_export(staged_chromium, width, theme):
    """One track editor tab at a time; the existing silent timeline, plan, and GIF output still see every track."""
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width":width,"height":900}, accept_downloads=True) as context:
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: requests.append(req.url))
        assert page.goto(origin + "/tools/#motion").ok
        page.wait_for_function("uiViews.current === 'motion'")
        page.locator('[data-ui-theme-switch]').first.evaluate("(s,v)=>{s.value=v;s.dispatchEvent(new Event('change'))}", theme)
        rail = page.locator("#video-track-tabs")
        fixed = ["script","sound","visual","look","add","gif-maker"]
        order = lambda: rail.locator("[data-ui-artifact-tab]").evaluate_all("tabs=>tabs.map(tab=>tab.dataset.uiArtifactTab)")
        selected = lambda id: expect(rail.locator("[aria-current=page]")).to_have_attribute("data-ui-artifact-tab",id)
        expect(page.locator("#video-stage")).to_be_visible()
        selected("script")
        assert order() == fixed
        expect(page.locator("#gif-make")).to_be_hidden()
        assert page.locator("[data-motion-gif]").evaluate("el=>el.inert")
        assert page.locator("#gif-make").evaluate("el=>{el.focus();return document.activeElement!==el}")
        # The old manual's direct links still expose their owning subpage.
        page.evaluate("location.hash='video-speech'")
        selected("sound")
        page.locator("#video-speech").fill("")
        page.locator("#video-track-add").click()
        selected("add")
        expect(page.locator("#video-add-display")).to_be_focused()
        for ident, field, text in (("display-1","display","First|1500"),("display-2","display","Second|2100"),
                                   ("annotation-3","annotation","Marker"),("narration-4","speech","")):
            motion_tab(page,"#video-add-display")
            page.locator("#video-add-"+field).click()
            selected(ident)
            entry=page.locator(f'[data-video-track="{ident}"] textarea')
            expect(entry).to_be_focused()
            entry.fill(text)
            expect(page.locator('[data-video-editor] [data-video-page]:not([inert]):not([hidden])')).to_have_count(1)
        expect(page.locator("#video-overlays span")).to_have_text(["First","Second"])
        expect(page.locator("#video-annotations text")).to_contain_text("Marker")
        motion_tab(page,"[data-video-appearance-host]")
        appearance=page.locator("[data-video-appearance-host]")
        appearance.locator("select").first.select_option("display-2")
        appearance.locator("input[type=color]").fill("#ab1234")
        expect(page.locator("#video-overlays span").nth(1)).to_have_css("color","rgb(171, 18, 52)")
        first,second=(rail.locator(f'[data-ui-artifact-tab="{ident}"]') for ident in ("display-1","display-2"))
        first.click()
        first.press("ArrowRight")
        selected("display-2")
        expect(second).to_be_focused()
        # A drag changes the existing extra-track Map order, never the fixed navigation or clock.
        second.drag_to(first)
        assert order()==fixed+["display-2","display-1","annotation-3","narration-4"]
        expect(page.locator("#video-overlays span")).to_have_text(["Second","First"])
        motion_tab(page,"[data-video-appearance-host]")
        choices=page.locator('[data-video-appearance-host] select').first.locator('option').evaluate_all('rows=>rows.map(row=>row.value)')
        assert choices==["","speech","sfx","gif","display-2","display-1","annotation-3","narration-4"], choices
        expect(appearance.locator("select").first).to_have_value("display-2")
        expect(appearance.locator("input[type=color]")).to_have_value("#ab1234")
        page.locator('[data-ui-artifact-tab="annotation-3"]').click()
        plan=saved_plan(page)
        assert plan["duration_us"]==2100000 and not plan["speech"] and not plan["sfx"]
        assert [row["id"] for row in plan["text_tracks"]]==["display-2","display-1","annotation-3","narration-4"]
        assert [row["text"] for row in plan["text_tracks"]]==["Second|2100","First|1500","Marker",""]
        assert next(row for row in plan["tracks"] if row["id"]=="display-2")["appearance"]=={"color":"#ab1234"}
        page.locator('[data-video-track="annotation-3"] textarea').fill("Changed")
        page.locator("#video-open-plan").set_input_files({"name":"tabs-plan.json","mimeType":"application/json","buffer":json.dumps(plan).encode()})
        expect(page.locator("#video-status")).to_contain_text("計画の読み上げを復元しました")
        selected("annotation-3")
        expect(page.locator('[data-video-track="annotation-3"] textarea')).to_have_value("Marker")
        assert order()==fixed+["display-2","display-1","annotation-3","narration-4"]
        expect(page.locator("#video-overlays span")).to_have_text(["Second","First"])
        expect(page.locator("#video-overlays span").first).to_have_css("color","rgb(171, 18, 52)")
        # The global Save action remains available from the annotation editor without exposing the Add view.
        menu=page.locator('#tools-chrome [data-menu="save"]')
        if menu.get_attribute("open") is None:
            menu.locator(":scope > summary").click()
        with page.expect_download(timeout=30000) as gif:
            menu.locator("[data-chrome-io-row] button").filter(has_text="注釈つきGIF").click()
        raw=Path(gif.value.path()).read_bytes()
        assert raw[:6] in (b"GIF87a",b"GIF89a") and struct.unpack_from("<HH",raw,6)==(360,640)
        # The existing locally imported WAV path is still reachable after switching tabs. Tiny PCM silence needs no codec/model.
        frames=b"\0"*40
        wav=b"RIFF"+struct.pack("<I",36+len(frames))+b"WAVEfmt "+struct.pack("<IHHIIHH",16,1,1,8000,16000,2,16)+b"data"+struct.pack("<I",len(frames))+frames
        opening=page.locator('#tools-chrome [data-menu="open"]')
        if opening.get_attribute("open") is None:
            opening.locator(":scope > summary").click()
        opening.locator("[data-chrome-io-row] label").filter(has_text="効果音を追加").locator('input[type=file]').set_input_files(
            {"name":"silence.wav","mimeType":"audio/wav","buffer":wav})
        selected("sound")
        clip=page.locator("#video-sfx-list li")
        expect(clip).to_have_count(1)
        expect(clip).to_contain_text("silence.wav")
        clip.locator("input").fill("0.25")
        motion_tab(page,"[data-video-track='narration-4']")
        page.locator("[data-video-track='narration-4']").get_by_role("button",name="トラックを削除",exact=True).click()
        selected("add")
        expect(page.locator("#video-add-speech")).to_be_focused()
        page.locator("#video-add-display").click()
        selected("display-5")
        assert order()==fixed+["display-2","display-1","annotation-3","display-5"]
        motion_tab(page,"#video-speech")
        expect(clip.locator("input")).to_have_value("0.25")
        kept=saved_plan(page)
        assert kept["sfx"]==[{"id":"sfx-0","label":"silence.wav","start_us":250000,"duration_us":40000}]
        assert not any(re.search(r"/tools/vendor/(?:mame-tts|kome-tts|speech)/",url) for url in requests)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        assert not errors,errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages voice catalogue")
@pytest.mark.parametrize("width", [320, 1280])
def test_video_artifact_tabs_voice_catalogue(staged_chromium, width):
    """A failed optional catalogue must not replace a successful restore; real selected voices stay per track."""
    origin = os.environ["STUDIO_ORIGIN"]
    legacy = {"schema":"portfolio-video-plan/1","speech":[],"text_tracks":[{"id":"narration-1","text":""}],
              "speech_voice":"fixture-en"}
    restored = "計画の読み上げを復元しました"
    unavailable = "音声の一覧を読み込めませんでした"
    def open_plan(page, plan):
        page.locator("#video-open-plan").set_input_files(
            {"name":"voices.json","mimeType":"application/json","buffer":json.dumps(plan).encode()})
    def start(page):
        page.goto(origin+"/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        motion_tab(page,"#video-add-speech")
        page.locator("#video-add-speech").click()
        expect(page.locator("#video-track-tabs [aria-current=page]")).to_have_attribute("data-ui-artifact-tab","narration-1")
    with staged_chromium.new_context(viewport={"width":width,"height":800}) as context:
        page=context.new_page()
        pending=[]
        page.route("**/vendor/voice.mjs",lambda route:route.abort() if pending else pending.append(route))
        with page.expect_request("**/vendor/voice.mjs"):
            start(page)
        page.wait_for_function("document.querySelector('[data-video-track=narration-1] select').options.length === 1")
        assert len(pending)==1
        open_plan(page,legacy)
        expect(page.locator("#video-status")).to_contain_text(restored)
        expect(page.locator("#video-track-tabs [aria-current=page]")).to_have_attribute("data-ui-artifact-tab","narration-1")
        # Reject the very same delayed catalogue request only after the file was restored.
        pending[0].abort()
        page.evaluate("url=>import(url).catch(()=>null)", origin+"/tools/vendor/voice.mjs")
        expect(page.locator("#video-status")).to_contain_text(restored)
        # An explicit subsequent voice-choice action still reports the missing optional catalogue.
        motion_tab(page,"#video-speech")
        expect(page.locator("#video-status")).to_contain_text(unavailable)
        expect(page.locator('[data-video-track=speech] [data-video-voice]')).to_have_value("openjtalk:mei_normal")
    with staged_chromium.new_context(viewport={"width":width,"height":800},accept_downloads=True) as context:
        page=context.new_page()
        requests=[]
        page.on("request",lambda sent:requests.append(sent.url))
        start(page)
        selected=page.locator('[data-video-track=narration-1] [data-video-voice]')
        expect(selected.locator('option[value="mame:mio"]')).to_have_count(1)
        selected.select_option("mame:mio")
        motion_tab(page,"#video-speech")
        page.locator("#video-speech").fill("")
        main=page.locator('[data-video-track=speech] [data-video-voice]')
        main.select_option("mame:heart")
        motion_tab(page,"[data-video-track=narration-1]")
        plan=saved_plan(page)
        assert {row["id"]:row["voice"] for row in plan["tracks"] if "voice" in row}=={"speech":"mame:heart","narration-1":"mame:mio"}, plan
        selected.select_option("openjtalk:mei_normal")
        open_plan(page,plan)
        expect(page.locator("#video-status")).to_contain_text(restored)
        expect(selected).to_have_value("mame:mio")
        expect(main).to_have_value("mame:heart")
        assert saved_plan(page)==plan
        # Invalid explicit catalogue metadata remains a failed transaction, not a silent default.
        invalid={**plan,"tracks":[{**row,"voice":"fixture-unknown"} if row["id"]=="narration-1" else row for row in plan["tracks"]]}
        open_plan(page,invalid)
        expect(page.locator("#video-status")).to_contain_text("計画（TOON・JSON）を読めませんでした")
        expect(selected).to_have_value("mame:mio")
        expect(main).to_have_value("mame:heart")
        # Return both voices to their default; the empty main lane's own appearance persists independently.
        selected.select_option("openjtalk:mei_normal")
        motion_tab(page,"#video-speech")
        main.select_option("openjtalk:mei_normal")
        default=saved_plan(page)
        assert all("voice" not in row for row in default["tracks"])
        assert next(row for row in default["tracks"] if row["id"]=="speech")=={
            key:value for key,value in next(row for row in plan["tracks"] if row["id"]=="speech").items() if key!="voice"}
        assert not any(re.search(r"/tools/vendor/(?:mame-tts|kome-tts|speech)/",url) for url in requests)


@pytest.mark.parametrize("width", [320, 1280])
def test_motion_controls_sit_on_8px_steps_beside_their_preview(staged_chromium, request, width):
    """📏 #748: rows of 48px controls, a 48px colour swatch, one-line labels, a named 🌐 track choice, 🔇 the WebM note in
    view, and the tabs (🎞 the GIF maker among them) in one place beside the preview."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 800}) as context:
        page = context.new_page()
        page.goto(origin + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        expect(page.locator("#video-export-note")).to_be_visible()
        expect(page.locator("#video-export-note")).to_contain_text("WebM")
        motion_tab(page, "[data-video-appearance-host]")
        row = page.locator("#video-lab .ui-studio-track-appearance").first
        expect(row).to_be_visible()
        slot = row.locator("select").first
        assert slot.evaluate("s => s.selectedOptions[0]?.textContent.trim()"), "🌐 the first track choice reads as a word"
        heights = page.locator("#video-transport > .ui-button, #video-lab .ui-studio-track-appearance :is(select, .ui-input, .ui-button)"
                               ).evaluate_all("els => els.filter(e => e.offsetParent).map(e => e.getBoundingClientRect().height)")
        assert heights and all(round(h) % 8 == 0 and h >= 40 for h in heights), heights
        swatch = row.locator("input[type=color]").bounding_box()
        assert (round(swatch["width"]), round(swatch["height"])) == (48, 48), swatch
        wrapped = row.locator("label").evaluate_all("""labels => labels.filter(label => {
          const text = [...label.childNodes].find(node => node.nodeType === 3 && node.textContent.trim());
          if (!text) return false;
          const range = document.createRange(); range.selectNodeContents(text);
          return new Set([...range.getClientRects()].map(rect => Math.round(rect.top))).size > 1;
        }).map(label => label.textContent.trim())""")
        assert not wrapped, wrapped
        if page.locator("#video-stage > img").get_attribute("hidden") is not None and \
                page.locator("#video-stage > canvas").get_attribute("hidden") is not None:   # ⬜ no frame yet: no black strip
            assert page.locator("#video-stage").evaluate("e => getComputedStyle(e).backgroundColor") != "rgb(17, 17, 17)"
        maker, speech = page.locator("#gif-make"), page.locator("#video-speech")
        stage = page.locator("#video-stage").bounding_box()
        for inside, control in (("#gif-make", maker), ("#video-speech", speech)):   # 🗂️ each tab opens in the same place, beside (or under) the preview
            motion_tab(page, inside)
            box = control.bounding_box()
            if width >= 800:
                assert stage["x"] + stage["width"] <= box["x"], box
            else:
                assert stage["y"] + stage["height"] <= box["y"], box
        motion_tab(page, "#gif-make")
        assert not page.locator("[data-motion-gif] .ui-studio-row label").evaluate_all("""labels => labels.filter(label => label.offsetParent
          && label.getBoundingClientRect().height > 56).map(label => label.textContent.trim())"""), "a setting's label stays on one line"
        motion_tab(page, "#video-speech")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


@pytest.mark.parametrize("width", [320, 1280])
def test_video_annotations_stay_visual_and_export_to_gif(staged_chromium, request, width):
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 800}, accept_downloads=True) as context:
        page = context.new_page()
        page.goto(origin + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        motion_tab(page, "#video-speech")
        page.locator("#video-speech").fill("")
        for kind in ("text", "box", "arrow"):
            motion_tab(page, "#video-add-annotation")   # 🗂️ a new track opens its own tab, ready to type
            page.locator("#video-add-annotation").click()
            row = page.locator("[data-video-track^='annotation-']").last
            row.locator("select").select_option(kind)
        text = page.locator("[data-video-track='annotation-1'] textarea")
        motion_tab(page, "[data-video-track='annotation-1']")
        text.fill("注釈 🙂 <rect>")
        expect(page.locator("#video-annotations text")).to_contain_text("🙂")
        expect(page.locator("#video-annotations [data-layer='annotation-2'] rect")).to_have_count(1)
        expect(page.locator("#video-annotations [data-layer='annotation-3'] polygon")).to_have_count(1)
        motion_tab(page, "[data-video-track='annotation-3']")
        page.locator("[data-video-track='annotation-3'] [data-annotation-field='at']").fill("1")
        expect(page.locator("#video-annotations polygon")).to_have_count(0)
        plan = saved_plan(page)
        assert not plan["speech"]
        assert plan["text_tracks"][2]["annotation"]["at"] == 1
        page.locator("#video-open-plan").set_input_files(
            {"name": "annotation-plan.json", "mimeType": "application/json", "buffer": json.dumps(plan).encode()})
        expect(text).to_have_value("注釈 🙂 <rect>")
        menu = page.locator('#tools-chrome [data-menu="save"]')
        blue = page.evaluate("""() => {
          const c = document.createElement('canvas'); c.width=72; c.height=128;
          const ctx=c.getContext('2d'); ctx.fillStyle='#2040c0'; ctx.fillRect(0,0,c.width,c.height);
          return c.toDataURL().split(',')[1];
        }""")
        page.locator("#video-gif-files").set_input_files(
            {"name": "source.png", "mimeType": "image/png", "buffer": base64.b64decode(blue)})
        with page.expect_download(timeout=30000) as download:
            menu.locator(":scope > summary").click()
            menu.locator("[data-chrome-io-row] button").filter(has_text="注釈つきGIF").click()
        result = Path(download.value.path()).read_bytes()
        assert result.startswith((b"GIF87a", b"GIF89a"))
        assert struct.unpack_from("<HH", result, 6) == (360, 640)
        intervals = page.evaluate("""async bytes => {
          const list = [];
          const c=document.createElement('canvas'); c.width=360; c.height=640;
          const ctx=c.getContext('2d');
          await UiGif.readGifFrames(new Blob([new Uint8Array(bytes)], {type:'image/gif'}), frame => {
            ctx.drawImage(frame.image,0,0);
            const [r,g,b]=ctx.getImageData(1,1,1,1).data;
            list.push([frame.durationMs, b>140 && b>r && b>g]);
          });
          return list;
        }""", list(result))
        assert intervals == [[1000, True], [1000, True], [1000, True]]


@pytest.mark.parametrize("width", [320, 1280])
def test_video_mp4_uses_real_native_mime_or_keeps_webm(staged_chromium, request, width):
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 800}, accept_downloads=True) as context:
        page = context.new_page()
        page.goto(origin + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        motion_tab(page, "#video-speech")
        page.locator("#video-speech").fill("MP4|800")
        supported = page.evaluate("Boolean(globalThis.MediaRecorder?.isTypeSupported('video/mp4;codecs=avc1.42001f'))")
        control = page.locator("#video-export-mp4")
        assert control.evaluate("e => e.hidden") == (not supported)
        if supported:
            menu = page.locator('#tools-chrome [data-menu="save"]')
            with page.expect_download(timeout=60000) as download:
                menu.locator(":scope > summary").click()
                menu.locator("[data-chrome-io-row] button").filter(has_text="MP4").click()
            data = Path(download.value.path()).read_bytes()
            assert download.value.suggested_filename.endswith(".mp4") and data[4:8] == b"ftyp"
            # Actual native export completed; its notification is available across tool views.
            bell = page.locator('#tools-chrome .ui-world-tools details[data-menu="tool"]').filter(has=page.locator('summary', has_text="🔔"))
            bell.locator("summary").click()
            expect(bell.locator("[data-notification-operations]")).to_contain_text("✅ 動画・GIF工房：MP4書き出し")
            bell.locator("summary").click()
            dimensions = page.evaluate("""async ([bytes]) => {
              const video=document.createElement('video'), url=URL.createObjectURL(new Blob(
                [new Uint8Array(bytes)],{type:'video/mp4'}));
              video.muted=true; video.src=url;
              try { await video.play(); return [video.videoWidth,video.videoHeight]; }
              finally {video.pause(); URL.revokeObjectURL(url);}
            }""", [list(data)])
            assert dimensions == [720, 1280]
        # Preserve the existing audio export path instead of silently discarding an effect.
        tiny_wav = (b"RIFF" + struct.pack("<I", 44) + b"WAVEfmt " +
                    struct.pack("<IHHIIHH", 16, 1, 1, 8000, 16000, 2, 16) + b"data" +
                    struct.pack("<I", 8) + bytes(8))
        page.locator("#video-sfx-files").set_input_files(
            {"name":"effect.wav","mimeType":"audio/wav","buffer":tiny_wav})
        expect(page.locator("#video-sfx-list li")).to_have_count(1)
        assert control.evaluate("e => e.hidden")
        assert not page.locator("#video-export").evaluate("e => e.hidden")


@pytest.mark.parametrize("width", [320, 1280])
def test_motion_webm_uses_only_present_tracks(staged_chromium, request, width):
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    import math
    import wave
    import io

    samples = io.BytesIO()
    with wave.open(samples, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(b"".join(struct.pack("<h", round(8000 * math.sin(2 * math.pi * 440 * i / 16000)))
                                for i in range(16000)))
    with staged_chromium.new_context(viewport={"width": width, "height": 800}, accept_downloads=True) as context:
        page = context.new_page()
        # Observe the real native recorder and canvas without replacing their work.
        page.add_init_script("""(() => {
          window.motionCaptures = 0; window.motionTracks = [];
          const capture = HTMLCanvasElement.prototype.captureStream;
          HTMLCanvasElement.prototype.captureStream = function(...args) {
            window.motionCaptures++; return capture.apply(this,args);
          };
          const Native = window.MediaRecorder;
          window.MediaRecorder = class extends Native {
            constructor(stream,options) { super(stream,options);
              window.motionTracks.push(stream.getTracks().map(t=>t.kind).sort()); window.motionStream=stream; }
          };
        })()""")
        page.goto(origin + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        speech = page.locator("#video-speech")
        motion_tab(page, "#video-speech")
        speech.fill("")
        menu = page.locator('#tools-chrome [data-menu="save"]')
        label = page.locator("#video-export").get_attribute("data-chrome-io")
        audio = page.locator("#video-sfx-files")
        for has_audio, has_video, name in ((True, False, "audio-kobo.webm"),
                                           (True, True, "video-kobo.webm"),
                                           (False, True, "video-kobo.webm")):
            if has_video:
                speech.fill("Caption|1000")
            if has_audio and not page.locator("#video-sfx-list li").count():
                audio.set_input_files({"name":"tone.wav", "mimeType":"audio/wav", "buffer":samples.getvalue()})
                expect(page.locator("#video-sfx-list li")).to_have_count(1, timeout=PYODIDE_BOOT_TIMEOUT_MS)
                page.locator("#video-sfx-list li input[type=number]").fill("0.25")
            elif not has_audio:
                page.locator("#video-sfx-list li button").click()
            before = page.evaluate("motionCaptures")
            with page.expect_download(timeout=60000) as result:
                if not menu.evaluate("e => e.open"):
                    menu.locator(":scope > summary").click()
                menu.locator("[data-chrome-io-row]").get_by_role("button", name=label, exact=True).click()
            data = Path(result.value.path()).read_bytes()
            assert result.value.suggested_filename == name and data.startswith(b"\x1a\x45\xdf\xa3")
            assert page.evaluate("motionCaptures") - before == int(has_video)
            heard = has_audio or has_video
            assert page.evaluate("motionTracks.at(-1)") == [kind for kind, present in (("audio",heard),("video",has_video)) if present]
            dimensions, peak, gap_peak = page.evaluate("""async ([bytes,hasAudio]) => {
              const video=document.createElement('video'); video.muted=true;
              const url=URL.createObjectURL(new Blob([new Uint8Array(bytes)],{type:'video/webm'}));
              try {
                await new Promise((resolve,reject)=>{video.onloadedmetadata=resolve;video.onerror=reject;video.src=url;});
                const dimensions=[video.videoWidth,video.videoHeight];
                if (!hasAudio && dimensions[0] === 0) return [dimensions,null,null];
                const ac=new AudioContext();
                try { const a=await ac.decodeAudioData(new Uint8Array(bytes).buffer);
                  let peak=0; for (const v of a.getChannelData(0)) peak=Math.max(peak,Math.abs(v));
                  let gap=0; const channel=a.getChannelData(0);
                  for(let i=Math.round(.05*a.sampleRate);i<Math.round(.15*a.sampleRate);i++)
                    gap=Math.max(gap,Math.abs(channel[i]));
                  return [dimensions,peak,gap]; } finally { await ac.close(); }
              } finally { video.removeAttribute('src');video.load();URL.revokeObjectURL(url); }
            }""", [list(data), has_audio or has_video])
            assert dimensions == ([720,1280] if has_video else [0,0])
            if has_audio or has_video:
                assert peak > 0.05
                if not has_video:
                    assert gap_peak < 0.01  # actual decoded 50–150 ms silence before the 250 ms clip
            page.wait_for_function("motionStream.getTracks().every(track => track.readyState === 'ended')")

        # A corrupt audio-only input is not turned into a blank/silent file.
        speech.fill("")
        audio.set_input_files({"name":"bad.wav","mimeType":"audio/wav","buffer":b"invalid"})
        expect(page.locator("#video-sfx-list li")).to_have_count(1)
        before = page.evaluate("motionTracks.length")
        if not menu.evaluate("e => e.open"):
            menu.locator(":scope > summary").click()
        menu.locator("[data-chrome-io-row]").get_by_role("button", name=label, exact=True).click()
        error = page.locator("[data-video-editor]").evaluate("e=>JSON.parse(e.dataset.words).no_webm")
        expect(page.locator("#video-status")).to_contain_text(error, timeout=15000)
        assert page.evaluate("motionTracks.length") == before


def test_motion_lines_wait_for_the_voice_above_with_a_gif(staged_chromium, request, tmp_path):
    """🗣️ Lines whose written or guessed length is shorter than their voice: ▶ and 💾 WebM say one after the other, the pictures cut with
    the lines, and 🧾 the plan keeps the written lengths. Frames go to motion-voices-in-turn-<UTC>.gif beside the studio's evidence."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": 640, "height": 900}, accept_downloads=True) as context:
        page = context.new_page()
        # Observe where each real voice is placed on the sound's clock, without replacing it.
        page.add_init_script("""(() => {
          window.voicesPlaced = [];
          const start = AudioBufferSourceNode.prototype.start;
          AudioBufferSourceNode.prototype.start = function(when = 0, ...rest) {
            window.voicesPlaced.push([when, this.buffer.duration]); return start.call(this, when, ...rest);
          };
        })()""")
        page.goto(origin + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        page.locator("#motion-draw").click()
        expect(page.locator("#video-clips li")).to_have_count(3)
        motion_tab(page, "#video-speech")
        lines = ["今日は晴れ、風はおだやかです。", "動画の見本です|700", "終わり|1500"]
        page.locator("#video-speech").fill("\n".join(lines))
        for hold, ms in zip(page.locator("#video-clips input").all(), (1350, 700, 1500), strict=True):
            hold.evaluate("(e, ms) => { e.value = ms; e.dispatchEvent(new Event('input', {bubbles: true})); }", ms)
        timeline = page.locator("#video-timeline [data-ui-media-timeline]")
        expect(timeline).to_have_attribute("data-duration-us", "3550000")
        cam = gif_recorder.GifCamera(page)
        page.locator("#video-timeline").scroll_into_view_if_needed()
        cam.hold(800)
        page.locator("#video-play").evaluate("e => e.click()")
        words = page.locator("[data-video-editor]").evaluate("e => JSON.parse(e.dataset.words)")
        expect(page.locator("#video-status")).to_have_text(words["playing"], timeout=60000)
        page.evaluate("""() => {
          const now = track => document.querySelector(`#video-timeline [data-track="${track}"] [aria-current]`)?.dataset.clip;
          window.shownTogether = new Set();
          const look = () => { if (now("speech")) shownTogether.add(now("speech") + " " + now("gif")); requestAnimationFrame(look); };
          look();
        }""")
        while page.locator("#video-status").text_content() == words["playing"]:
            cam.hold(500)
        expect(page.locator("#video-status")).to_have_text(words["ended"], timeout=15000)
        assert set(page.evaluate("[...shownTogether]")) == {f"speech-{index} frame-{index}" for index in range(3)}
        placed = page.evaluate("voicesPlaced")
        assert len(placed) == 3
        for (when, seconds), (after, _) in zip(placed, placed[1:]):
            assert when + seconds <= after + 1e-4
        cuts = {track: timeline.locator(f'[data-track="{track}"] [data-clip]').evaluate_all("es => es.map(e => [Number(e.dataset.startUs), Number(e.dataset.durationUs)])")
                for track in ("speech", "gif")}
        assert cuts["speech"] == cuts["gif"] and cuts["speech"][0][1] > 2 * 1350000 * .9
        total = int(timeline.get_attribute("data-duration-us"))
        assert total >= 1e6 * sum(seconds for _, seconds in placed[:2]) + 1500000 - 3
        menu = page.locator('#tools-chrome [data-menu="save"]')
        with page.expect_download(timeout=60000) as result:
            menu.locator(":scope > summary").click()
            menu.locator("[data-chrome-io-row]").get_by_role("button", name=page.locator("#video-export").get_attribute("data-chrome-io"), exact=True).click()
        # The file's own sound: silent where one line hands over to the next, and as long as the timeline.
        seconds, loud, between = page.evaluate("""async ([bytes, edges]) => {
          const ac = new AudioContext();
          try {
            const heard = await ac.decodeAudioData(new Uint8Array(bytes).buffer), wave = heard.getChannelData(0), rate = heard.sampleRate;
            const peak = (from, to) => { let most = 0; for (let i = Math.max(0, Math.round(from * rate)); i < Math.min(wave.length, Math.round(to * rate)); i++) most = Math.max(most, Math.abs(wave[i])); return most; };
            return [heard.duration, peak(0, heard.duration), edges.map(edge => peak(edge - .08, edge + .08))];
          } finally { await ac.close(); }
        }""", [list(Path(result.value.path()).read_bytes()), [start / 1e6 for start, _ in cuts["speech"][1:]]])
        assert abs(seconds - total / 1e6) < 1 and loud > 0.05
        assert max(between) < loud / 10, (loud, between)
        plan = saved_plan(page)
        assert [clip["duration_us"] for clip in plan["speech"]] == [1350000, 700000, 1500000]
        folder = Path(os.environ.get("STUDIO_CLIPBOARD_EVIDENCE") or Path(__file__).resolve().parents[1] / "test-results/tools")
        target = gif_recorder.gif_targets(folder, ["motion-voices-in-turn"], run_details=["timestamp"])
        target["motion-voices-in-turn"].write_bytes(gif_recorder.encode_gif(cam.shots, width=392))


def test_video_capture_cli_uses_real_download(tmp_path, staged_chromium, request):
    import sys

    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"schema": "portfolio-video-plan/1",
                               "speech": [{"text": "CLI export", "duration_us": 900000}]}))
    output = tmp_path / "motion.webm"
    # Reuse the staged build of this job (Pages' artifact, else this file's site). The standalone CLI serves it via BTK.
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    # The browser entry point uses the public controls, with no stubbed encoder.
    from scripts.motion_capture import capture
    with staged_chromium.new_context(accept_downloads=True) as ctx:
        data = capture(ctx.new_page(), origin, plan, output, timeout_ms=15000)
    assert data["duration_us"] > 900000   # 🗣️ the exported line lasts until its voice ends
    assert output.read_bytes().startswith(b"\x1a\x45\xdf\xa3")

    denied = subprocess.run(
        [sys.executable, "-m", "scripts.motion_capture", "--site", str(tmp_path),
         "--plan", str(plan), "--output", str(output)],
        capture_output=True, text=True, timeout=10,
    )
    assert denied.returncode == 1 and "tools/index.html" in denied.stderr


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Portfolio")
@pytest.mark.parametrize("width,theme", [(320,"terminal"),(1280,"github-like")])
def test_reviewed_equations_across_three_workshops(staged_chromium, width, theme):
    """The Aoi integration suite also runs this exact staged-page check."""
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width":width,"height":848}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(origin + "/tools/#better-than-word")
        page.locator('.ui-chrome [data-menu="settings"] > summary').click()
        page.locator('.ui-chrome [data-ui-theme-switch]').select_option(theme)
        page.locator('.ui-chrome [data-menu="settings"] > summary').click()
        open_document(page,"docs/chemistry-physics-formulas.md")
        doc = page.frame_locator("#rich-markdown-live").locator("#rich-markdown-document")
        expect(doc.locator('[data-equation-review="verified"]')).to_have_count(21, timeout=90000)
        expect(doc.locator('details[data-example="true"][open]')).to_have_count(0)
        temp = doc.locator("section.reviewed-equation").filter(has_text="セルシウス温度から熱力学温度へ")
        example = temp.locator('details[data-example="true"]').first
        expect(example.locator("p").first).not_to_be_visible()
        example.locator("summary").click()
        expect(example.locator("p").first).to_contain_text("25 ℃")
        expect(example.locator("math")).to_contain_text("298.15")
        example.locator("summary").click()
        expect(example.locator("p").first).not_to_be_visible()
        expect(temp.locator("mi.eq-symbol-0")).to_have_text("T")
        expect(temp.locator("ul").first.locator(".eq-symbol-0")).to_have_text("T")
        style = lambda locator: locator.evaluate("(el) => { const s=getComputedStyle(el); return [s.color,s.fontWeight,s.textDecorationLine,s.textDecorationStyle]; }")
        first_symbol = style(temp.locator("mi.eq-symbol-0"))
        second_symbol = style(temp.locator("mi.eq-symbol-1"))
        assert first_symbol == style(temp.locator("ul").first.locator(".eq-symbol-0"))
        assert first_symbol[0] != second_symbol[0]
        assert int(first_symbol[1]) >= 600 and "underline" in first_symbol[2]
        assert first_symbol[3] != second_symbol[3]
        assert doc.evaluate("el=>el.ownerDocument.documentElement.scrollWidth <= el.ownerDocument.documentElement.clientWidth + 1")
        page.goto(origin + "/tools/#simulation")
        choose_library(page,"simulation-case","heat-pump")
        note = page.locator('[data-library-case="heat-pump"]')
        expect(note).to_be_visible()
        expect(note.locator('[data-equation-review="verified"]')).to_have_count(2)
        expect(note.locator('details[data-example="true"][open]')).to_have_count(0)
        case = note.locator('details[data-example="true"]').first
        expect(case.locator("p").first).not_to_be_visible()
        case.locator("summary").click()
        expect(case.locator("p").first).to_contain_text("2000 W")
        case.locator("summary").click()
        expect(case.locator("p").first).not_to_be_visible()
        for key, equations, count in (("thin-lens-imaging", 2, 6), ("arrhenius-ramp", 2, 4),
                                  ("bernoulli-streamline", 1, 3)):
            choose_library(page, "simulation-case", key)
            scroll = page.locator(f'[data-library-case="{key}"]')
            expect(scroll).to_be_visible()
            expect(scroll.locator('[data-equation-review="verified"]')).to_have_count(equations)
            expect(scroll.locator('details[data-example="true"]')).to_have_count(count)
            expect(scroll.locator('details[data-example="true"][open]')).to_have_count(0)
            charts = {"thin-lens-imaging": 2, "arrhenius-ramp": 3, "bernoulli-streamline": 1}
            expect(scroll.locator("figure.dragowing-figure")).to_have_count(charts[key])
            expect(scroll.get_by_text("図と対応する値")).to_be_visible()
            expect(scroll.locator("table").last).to_contain_text("条件")
            example = scroll.locator('details[data-example="true"]').first
            expect(example.locator("p").first).not_to_be_visible()
            example.locator("summary").click()
            expect(example.locator("p").first).to_be_visible()
            example.locator("summary").click()
            expect(example.locator("p").first).not_to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        page.goto(origin + "/tools/#unit-studio")
        field = page.locator("#unit-studio-expr")
        expect(field).to_have_value("")
        expect(field).to_have_attribute("placeholder","単位つきの式・等式を入力")
        # 📚 the calculator's own examples are the samples of its 📚, each with what it assumes; the page itself stacks none
        samples = page.locator('#tools-chrome [data-library-source="unit-studio-case"] label')
        expect(page.locator('#unit-studio-panel [data-example]')).to_have_count(0)
        from scripts.cli_support import rich_markdown
        authored = rich_markdown.app_data(SITE_READ("docs/site.md#unit-studio"), "unit-studio")["calculation"]["results"]
        expect(samples).to_have_count(len(authored))
        for index, item in enumerate(authored):
            row = samples.nth(index)
            expect(row).to_contain_text(item["label"])
            expect(row.locator("small")).to_have_text(item["premise"])
            expect(row.locator("input")).to_have_attribute("value", item["expression"] + (" -> " + item["unit"] if item["unit"] else ""))
        for label, expression in (
            ("薄レンズの像距離", "1/(1/(0.1 m)-1/(0.3 m)) -> m"),
            ("一次反応の外部温度", "290 K+0.8 K/s*10 s -> K"),
            ("流線の静圧差", "(1000 kg/m^3)*((2 m/s)^2-(1 m/s)^2)/2 -> Pa"),
        ):
            choose_library(page, "unit-studio-case", expression)
            expect(field).to_have_value(expression)
            expect(samples.filter(has_text=label).locator("input")).to_be_checked()
        # 🐺 what this calculator does not hold is one row of links under the keys, sent sideways
        asked = page.locator("#unit-studio-asked")
        expect(asked.locator("a").first).to_be_visible()
        assert asked.locator("a").evaluate_all("links => links.every(a => a.target === '_blank' && a.href.startsWith('https://www.wolframalpha.com/input'))")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        # 🖍️ 📱 the unit list: every unit carries the mark a unit has in a sentence, and the wide table scrolls inside its own box
        units = page.locator("#unit-studio-units")
        units.locator("summary").click()
        expect(units.locator("tbody tr").first.locator(".md-unit").first).to_have_text("m")
        assert page.evaluate("getComputedStyle(document.querySelector('#unit-studio-units .md-unit')).fontWeight") == "700"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert not errors, errors

# Full normalized 21-point poses for the explicitly enabled pen/scroll policy.
# This is a synthetic local detector answer, not recognition accuracy evidence.
UNIT_GESTURE_FINDER_JS = r"""export const HandLandmarker={async createFromOptions(files,options){
 const here=window.finder={files,options,times:[],closed:0};
 (window.finders??=[]).push(here);
 if(window.deferHandDetector)await new Promise(resolve=>window.finishHandDetector=resolve);
 return {close(){here.closed++},detectForVideo(picture,at){
 here.times.push(at);const poses=window.gestureHands??[];
 const make=({mode="neutral",finger=8,x=.5,y=.5})=>{
  const p=Array.from({length:21},()=>({x:.5,y:.8}));
  p[0]={x:.5,y:.83};p[4]={x:.08,y:.76};
  for(let j=0;j<4;j++){const k=8+4*j,a=.32+j*.11;p[k-3]={x:a,y:.61};p[k-2]={x:a,y:.48};p[k-1]={x:a,y:.46};p[k]={x:a,y:mode!=="neutral"&&k===finger?.24:.70}}
  if(mode==="pen")p[4]={x:p[finger].x+.01,y:p[finger].y+.01};
  const anchor=mode==="neutral"?p[0]:mode==="pen"?{x:(p[4].x+p[finger].x)/2,y:(p[4].y+p[finger].y)/2}:p[finger];
  return p.map(q=>({x:1-(x+(q.x-anchor.x)*.12),y:y+(q.y-anchor.y)*.12,z:0}))
 };
 return{landmarks:poses.map(make),handedness:poses.map(()=>[{categoryName:"Left",score:.97}])}
 }};
}};"""


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact and canonical hand modules")
@pytest.mark.parametrize("width,theme", [(320,"modern"),(320,"github-like"),(1280,"modern"),(1280,"github-like")])
def test_unit_studio_handwriting_and_pc_candidates_gesture_viewport(staged_chromium, width, theme):
    """Explicit strict front camera, synthetic hand poses, existing native ink and local target scrolling."""
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width":width,"height":900},has_touch=width==320) as context:
        page=context.new_page()
        requests,errors=[],[]
        page.on("request",lambda req:requests.append(req.url))
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.route("**/vendor/hand-landmarker/vision_bundle.mjs",lambda route:route.fulfill(content_type="text/javascript",body=UNIT_GESTURE_FINDER_JS))
        page.add_init_script(f"({AIR_JS})()")
        assert page.goto(f"{origin}/tools/#unit-studio").ok
        settings=page.locator('#tools-chrome [data-menu="settings"]')
        field=page.locator("#unit-studio-expr")
        root=page.locator("[data-unit-handwriting]")
        expect(root).to_be_hidden()
        field.fill("1234567890"*10)
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        mode=settings.locator('[data-chrome-choice="unit-studio-design"]')
        mode.select_option("reading")
        settings.locator(":scope > summary").click()
        expect(root).to_be_visible()
        press=root.locator("[data-hand-gesture-start]");cursor=root.locator("[data-hand-gesture-cursor]")
        status=root.locator("[data-hand-gesture-status]");pad=root.locator("[data-hand-pad]");target=root.locator("[data-hand-target]")
        expect(press).to_be_visible()
        assert page.evaluate("air.asked.length") == 0
        assert not any("hand-landmarker" in url for url in requests)
        # Stable native viewport before camera start: no activation-induced
        # target-list reflow or automatic document scrolling.
        root.scroll_into_view_if_needed()
        target.scroll_into_view_if_needed()
        pad.scroll_into_view_if_needed()
        press.scroll_into_view_if_needed()
        before_scroll=page.evaluate("scrollY")
        before_height=target.bounding_box()["height"]
        before_requests=len(requests)
        press.click()
        expect(press).to_have_attribute("aria-pressed","true")
        expect(status).to_have_text("手をかざしてください",timeout=30000)
        assert page.evaluate("air.asked[0].audio===false&&air.asked[0].video.facingMode.exact==='user'")
        assert target.bounding_box()["height"]==before_height and page.evaluate("scrollY")==before_scroll
        assert all(url.startswith(origin) for url in page.evaluate("[...Object.values(finder.files),finder.options.baseOptions.modelAssetPath]"))
        assert page.evaluate("finder.options.numHands===1")
        def norm(locator,dx=0,dy=0):
            box=root.bounding_box();rect=locator.bounding_box()
            return ((rect["x"]+rect["width"]/2+dx-box["x"])/box["width"],(rect["y"]+rect["height"]/2+dy-box["y"])/box["height"])
        def pose(kind=None,finger=8,where=None):
            hands=[] if kind is None else [{"mode":kind,"finger":finger,"x":where[0],"y":where[1]}]
            at=page.evaluate("finder.times.length")
            page.evaluate("poses=>window.gestureHands=poses",hands)
            page.wait_for_function("n=>finder.times.length>=n+4",arg=at,timeout=7000)
        snap=lambda:pad.evaluate("c=>Array.from(c.getContext('2d').getImageData(0,0,c.width,c.height).data).join(',')")
        empty=snap();pos=norm(pad)
        pose("neutral",where=pos);pose("pen",8,where=pos);pose("pen",8,where=norm(pad,8,5))
        assert snap()!=empty
        expect(cursor).to_have_attribute("data-tracking-state","pinch")
        assert cursor.evaluate("el=>getComputedStyle(el).pointerEvents==='none'&&el.querySelector('path').getAttribute('stroke')==='currentColor'")
        pinch=cursor.locator("path").get_attribute("d")
        pose("neutral",where=pos)
        expect(cursor).to_have_attribute("data-tracking-state","release")
        assert cursor.locator("path").get_attribute("d")!=pinch
        saved=snap();pose("neutral",where=pos);pose("pen",12,where=norm(pad,-15,0));pose("pen",12,where=norm(pad,-10,10))
        assert snap()!=saved
        pose();expect(cursor).to_be_hidden();assert snap()==saved
        scroll0=page.evaluate("scrollY");target0=target.evaluate("el=>el.scrollTop")
        assert target.evaluate("el=>el.scrollHeight>el.clientHeight")
        q=norm(target,0,-10)
        pose("neutral",where=q);pose("scroll",8,where=q);pose("scroll",8,where=norm(target,0,5))
        assert target.evaluate("el=>el.scrollTop")>target0
        assert page.evaluate("scrollY")==scroll0 and snap()==saved
        expect(cursor).to_have_attribute("data-tracking-state","scroll")
        press.click();expect(press).to_have_attribute("aria-pressed","false");expect(cursor).to_be_hidden()
        assert page.evaluate("air.tracks.every(t=>t.readyState==='ended')")
        box=pad.bounding_box()
        if width==320:
            page.touchscreen.tap(box["x"]+10,box["y"]+10)
        else:
            page.mouse.click(box["x"]+10,box["y"]+10)
        assert snap()!=saved and field.input_value()=="1234567890"*10
        page.evaluate("air.reportedFacing='environment'")
        press.click()
        expect(status).to_contain_text("内カメラを使えません",timeout=20000)
        assert page.evaluate("air.tracks.every(t=>t.readyState==='ended')")
        # The next physical session starts with an empty synthetic scene, not the previous frame's scroll pose.
        page.evaluate("delete air.reportedFacing;window.gestureHands=[]")
        restart_top=target.evaluate("el=>el.scrollTop")
        press.click();expect(status).to_have_text("手をかざしてください",timeout=30000)
        expect(cursor).to_be_hidden();assert target.evaluate("el=>el.scrollTop")==restart_top
        settings.locator(":scope > summary").click();mode.select_option("standard");settings.locator(":scope > summary").click()
        expect(root).to_be_hidden();assert page.evaluate("air.tracks.every(t=>t.readyState==='ended')")
        settings.locator(":scope > summary").click();mode.select_option("reading");settings.locator(":scope > summary").click()
        expect(root).to_be_visible();press.scroll_into_view_if_needed()
        # A detector that resolves after an actual route change is closed and
        # never asks to capture. No frame is attached/shown or sent.
        page.evaluate("window.deferHandDetector=true")
        asked=page.evaluate("air.asked.length")
        press.click();page.wait_for_function("Boolean(window.finishHandDetector)",timeout=10000)
        page.evaluate("location.hash='#pdf-studio'")
        page.wait_for_function("location.hash==='#pdf-studio'&&(!document.querySelector('[data-hand-gesture-start]')||document.querySelector('[data-hand-gesture-start]').getAttribute('aria-pressed')==='false')")
        page.evaluate("finishHandDetector()")
        page.wait_for_function("finder.closed===1")
        assert page.evaluate("air.asked.length")==asked
        assert root.locator("video").count()==0
        assert all(url.startswith(origin) for url in requests[before_requests:] if "hand-landmarker" in url)
        assert not errors,errors



@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with MAKIMONO's kana-power-number.mjs")
@pytest.mark.parametrize("width,theme", [(320,"modern"),(320,"github-like"),(1280,"modern"),(1280,"github-like")])
def test_unit_studio_handwriting_and_pc_candidates(staged_chromium, request, width, theme):
    """BTK browser gesture, known synthetic digit, explicit correction, one calculator."""
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": width, "height": 900}, has_touch=width == 320) as context:
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: requests.append(req.url))
        assert page.goto(f"{origin}/tools/#unit-studio").ok
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        field, root = page.locator("#unit-studio-expr"), page.locator("[data-unit-handwriting]")
        expect(root).to_be_hidden()
        assert not any("handwriting.js" in url or "kana-power-number.mjs" in url for url in requests)
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        mode = settings.locator('[data-chrome-choice="unit-studio-design"]')
        mode.select_option("reading")
        settings.locator(":scope > summary").click()
        expect(root).to_be_visible()
        # 🔢 the phone design keeps the keypad's own rows: 7 4 1 0 stand in one column
        lefts = [page.locator(f'#unit-studio-keys [data-unit-studio-key="{digit}"]').bounding_box()["x"] for digit in "7410"]
        assert max(lefts) - min(lefts) < 1, lefts
        field.fill("12.5 J")
        target = root.locator('[data-hand-target] button[data-start="1"]')
        expect(target).to_have_text("2")
        target.click()
        assert not any("kana-power-number.mjs" in url for url in requests)
        pad = root.locator("[data-hand-pad]")
        draft, confirm = root.locator("[data-hand-draft]"), root.locator("[data-hand-confirm]")
        points = [(45,31),(29,38),(14,31),(10,18),(20,8),(35,9),(46,23),(42,49),(30,65),(17,65)]
        def draw_nine():
            pad.scroll_into_view_if_needed()
            box = pad.bounding_box()
            def point_xy(x, y):
                return {"x": box["x"] + (55 + x*1.4)*box["width"]/320,
                        "y": box["y"] + (10 + y*1.4)*box["height"]/128}
            if width == 320:
                touch = context.new_cdp_session(page)
                touch.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [point_xy(*points[0])]})
                for point in points[1:]:
                    touch.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [point_xy(*point)]})
                touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                touch.detach()
            else:
                def move(x, y):
                    xy = point_xy(x, y)
                    page.mouse.move(xy["x"], xy["y"])
                move(*points[0])
                page.mouse.down()
                for point in points[1:]:
                    move(*point)
                page.mouse.up()
            root.locator("[data-hand-read]").click()
            expect(draft).to_have_value("9", timeout=15000)  # independent, known stroke
        draw_nine()
        expect(field).to_have_value("12.5 J")
        draft.fill("9,2")
        confirm.click()
        expect(field).to_have_value("12.5 J")
        draft.fill("9")
        confirm.click()
        expect(field).to_have_value("19.5 J")
        target.click()
        draw_nine()
        field.fill("20 J")
        expect(confirm).to_be_disabled()
        settings.locator(":scope > summary").click()
        mode.select_option("standard")
        settings.locator(":scope > summary").click()
        expect(root).to_be_hidden()
        expect(field).to_have_value("20 J")
        field.fill("5 mLx")
        field.press("Enter")
        candidates = page.locator("#unit-studio-tries [data-unit-studio-fill]")
        expect(candidates).to_have_count(2, timeout=120000)
        assert all(candidate.is_visible() for candidate in candidates.all())
        field.focus()
        field.press("Tab")
        expect(candidates.first).to_be_focused()
        candidate_values = [b.get_attribute("data-unit-studio-fill") for b in candidates.all()]
        for control in (candidates.nth(1), page.locator("#unit-studio-run"),
                        page.locator("#unit-studio-wolfram"), page.locator("#unit-studio-digits")):
            page.keyboard.press("Tab")
            expect(control).to_be_focused()
        for control in (page.locator("#unit-studio-wolfram"), page.locator("#unit-studio-run"),
                        candidates.nth(1), candidates.first, field):
            page.keyboard.press("Shift+Tab")
            expect(control).to_be_focused()
        for key_name in ("Space", "Enter"):
            field.press("Tab")
            expect(candidates.first).to_be_focused()
            page.keyboard.press(key_name)
            expect(field).to_have_value(candidate_values[0])
            field.fill("5 mLx")
            field.press("Enter")
            expect(candidates).to_have_count(2, timeout=120000)
        settings.locator(":scope > summary").click()
        mode.select_option("reading")
        settings.locator(":scope > summary").click()
        expect(candidates.first).to_be_visible()
        expect(candidates.nth(1)).to_be_hidden()
        page.locator("[data-unit-more]").click()
        expect(candidates.nth(1)).to_be_visible()
        field.fill("19.5 J")
        field.press("Enter")
        expect(page.locator("#unit-studio-out")).to_contain_text("19.5", timeout=30000)
        assert not errors, errors


@pytest.mark.parametrize("width,theme", [(320,"modern"),(320,"github-like"),(1000,"modern"),(1280,"modern"),(1280,"github-like")])
def test_unit_studio_is_a_calculator_with_a_value_inside_and_a_preview(staged_chromium, request, width,theme):
    """📐 The keys type, Aoi's unitcalc answers in the page's room, the pull-down changes the preview only, and 🐺 copies the question."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(f"{origin}/tools/#unit-studio").ok
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator(":scope > summary").click()
        field, shown, inside = (page.locator("#unit-studio-" + name) for name in ("expr", "shown", "out"))
        key = lambda name: page.locator(f'#unit-studio-keys [data-unit-studio-key="{name}"]')
        for name in ("2", "2", ".", "4", "L", "×", "mol", "⁻¹"):
            key(name).click()
        expect(field).to_have_value("22.4L×mol⁻¹")
        page.locator("#unit-studio-run").click()
        expect(inside).to_contain_text("🔒 = 0.0224 m³·mol⁻¹", timeout=120_000)      # the room starts once (Pyodide)
        expect(shown).to_contain_text("= 22.4")
        field.fill("22.4 L✖️kol^-1")
        field.press("Enter")
        expect(shown).to_contain_text("未知の単位: kol")
        page.locator("#unit-studio-tries button").first.click()                       # 💡 a rewrite is offered, not guessed
        expect(field).to_have_value("22.4 L✖️mol^-1")
        expect(inside).to_contain_text("🔒 = 0.0224 m³·mol⁻¹")
        field.fill("5 mg/mL")                                                        # ⌨️ the preview follows the typing once the room is up
        expect(inside).to_contain_text("🔒 = 5 kg·m⁻³")
        for unit, number in (("kg", "5×10⁻⁶"), ("g", "0.005"), ("µg", "5000"), ("mg", "5")):
            shown.locator("select").first.select_option(unit)
            expect(shown).to_contain_text(re.compile(rf"^= {re.escape(number)} "))
            expect(shown.locator("select").first).to_have_value(unit)
            expect(inside).to_contain_text("🔒 = 5 kg·m⁻³")
        for text, preview in (("½ m", "= 0.5"), ("2½ kg", "= 2.5"), ("⅓ m * 3", "= 1"), ("¹²/₉₇ m * 97", "= 12"), ("2¹/₇ m * 7", "= 15")):   # ½ and ¹²/₉₇ are one number, 2½ is two and a half
            field.fill(text)
            field.press("Enter")
            expect(shown).to_contain_text(re.compile(rf"^{re.escape(preview)} "))
        field.fill("I = 2 A; R = 3 kΩ; V = I*R")
        field.press("Enter")
        expect(shown).to_contain_text("= 6000")
        page.evaluate("Object.defineProperty(navigator, 'clipboard', {value: {writeText: async text => { window.copied = text; }}, configurable: true})")
        page.evaluate("document.querySelector('#unit-studio-wolfram').addEventListener('click', event => event.preventDefault())")   # the test stays here
        assert page.evaluate("""() => { const at = document.querySelector('#unit-studio-wolfram'); at.scrollIntoView({block: 'center'});
            const r = at.getBoundingClientRect(); return [r.left + 2, (r.left + r.right) / 2, r.right - 2].every(x => at.contains(document.elementFromPoint(x, (r.top + r.bottom) / 2))) }""")
        page.locator("#unit-studio-wolfram").click()
        expect(page.locator("#unit-studio-status")).to_contain_text("コピーしました")
        assert page.evaluate("window.copied") == "I = 2 A, R = 3 kΩ, V = I * R"
        # Clearing or partially editing must invalidate the previous result,
        # even during the live-preview debounce or after a rejected live input.
        field.fill("3 m +")
        expect(shown).to_have_text("")
        expect(inside).to_have_text("")
        expect(shown.locator("select")).to_have_count(0)
        page.wait_for_timeout(300)                 # cross the existing 200 ms live-preview boundary
        expect(shown).to_have_text("")
        field.press("Enter")
        expect(shown).to_have_attribute("data-ok", "false")
        field.fill("1 kg")
        field.press("Enter")
        expect(shown).to_contain_text("= 1")
        page.locator('.unit-studio-pad [data-unit-studio-key="C"]').click()
        expect(field).to_have_value("")
        expect(shown).to_have_text("")
        expect(inside).to_have_text("")
        expect(shown.locator("select")).to_have_count(0)
        field.fill("2 ")
        page.locator('.unit-studio-row [data-unit-studio-key="C"]').click()
        expect(field).to_have_value("2 C")
        field.press("Enter")
        expect(shown).to_contain_text("= 2")
        field.fill("25 °C -> °F")
        field.press("Enter")
        expect(shown).to_contain_text("77")
        expect(inside).to_contain_text("298.15 K")
        assert page.locator("#unit-studio-wolfram").get_attribute("href") == "https://www.wolframalpha.com/"
        digits = page.locator("#unit-studio-digits")
        expect(digits).to_have_value("15")
        field.fill("10 J / 3 s -> W")
        # Changing precision before an asynchronous result arrives invalidates that result too.
        page.evaluate("""() => {
            document.querySelector('#unit-studio-run').click();
            const digits = document.querySelector('#unit-studio-digits');
            digits.value = '6';
            digits.dispatchEvent(new Event('change', {bubbles:true}));
        }""")
        expect(shown).to_contain_text("3.33333")
        expect(shown).not_to_contain_text("3.33333333333333")
        digits.select_option("15")
        expect(shown).to_contain_text("3.33333333333333")
        digits.select_option("6")
        expect(shown).to_contain_text("3.33333")
        expect(shown).not_to_contain_text("3.33333333333333")
        digits.select_option("15")
        expect(shown).to_contain_text("3.33333333333333")
        field.fill("25 °C -> °F")
        field.press("Enter")
        expect(shown).to_contain_text("77")
        # A full-word fixed-unit key works; mixed suffixes cannot lose the numerator.
        field.fill("specific_heat_capacity_joules_per_kilogram_per_kelvin")
        field.press("Enter")
        expect(shown).to_contain_text("J/(kg*K)")
        field.fill("heat_capacity_joules_per_kg_k")
        field.press("Enter")
        expect(shown).to_have_attribute("data-ok", "false")
        expect(shown).to_contain_text("固定単位名")
        field.fill("energy_j")
        field.press("Enter")
        expect(shown).to_have_attribute("data-ok", "false")
        field.fill("25 °C -> °F")
        field.press("Enter")
        expect(shown).to_contain_text("77")
        # Explicitly defined inputs, constants, and result quantities use the same real Python room.
        formulas = page.locator("#unit-studio-formulas")
        formulas.locator(":scope > summary").click()
        energy = formulas.locator('form[data-unit-formula="electrical_energy"]')
        energy.locator("..").locator(":scope > summary").click()
        get = lambda form, ident: form.locator(f'[data-formula-result="{ident}"]')
        field_for = lambda form, ident: form.locator(f'[data-formula-variable="{ident}"]')
        expect(get(energy, "input_energy")).to_have_text("= 5400000 J")
        field_for(energy, "input_power").fill("100")
        field_for(energy, "duration").fill("2")
        field_for(energy, "efficiency").fill("80")
        expect(get(energy, "input_energy")).to_have_text("数値を入力して計算")
        energy.locator('button[type="submit"]').click()
        expect(get(energy, "input_energy")).to_have_text("= 720000 J")
        expect(get(energy, "useful_energy")).to_have_text("= 576000 J")
        expect(get(energy, "energy_loss")).to_have_text("= 144000 J")
        expect(get(energy, "converted_energy")).to_have_text("= 0.2 kWh")
        field_for(energy, "efficiency").fill("101")
        energy.locator('button[type="submit"]').click()
        expect(get(energy, "input_energy")).to_have_attribute("data-ok", "false")
        expect(energy.locator('[role=status]')).to_contain_text("定義域")
        field_for(energy, "efficiency").fill("0")
        energy.locator('button[type="submit"]').click()
        expect(get(energy, "useful_energy")).to_have_text("= 0 J")
        expect(get(energy, "energy_loss")).to_have_text("= 720000 J")
        # The fixed model heat capacity is shown (not editable), and the variable's Greek label is accessible.
        heat = formulas.locator('form[data-unit-formula="heat_energy"]')
        heat.locator("..").locator(":scope > summary").click()
        expect(heat.get_by_text("固定定数", exact=False)).to_contain_text("specific_heat")
        expect(field_for(heat, "specific_heat")).to_have_count(0)
        expect(field_for(heat, "temperature_change")).to_have_accessible_name("ΔT 温度差")
        field_for(heat, "temperature_change").fill("-3")
        heat.locator('button[type="submit"]').click()
        expect(get(heat, "heat")).to_have_text("= -25104 J")
        level = formulas.locator('form[data-unit-formula="power_level"]')
        level.locator("..").locator(":scope > summary").click()
        expect(get(level,"level")).to_have_text("= 50")
        field_for(level,"input_power").fill("0")
        level.locator('button[type="submit"]').click()
        expect(get(level,"level")).to_have_attribute("data-ok","false")
        field_for(level,"input_power").fill("1")
        level.locator('button[type="submit"]').click()
        expect(get(level,"level")).to_have_text("= 30")
        # The regular free expression is not replaced by a formula edit.
        expect(field).to_have_value("25 °C -> °F")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert not errors, errors


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_algorithm_workshop_draws_natural_log_limit(staged_chromium, request, width, scheme):
    """The actual two limit SVGs, guides and labels fit the mobile/desktop view."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme) as context:
        page = context.new_page()
        assert page.goto(f"{origin}/tools/#pyramid-sort-wave").ok
        math_replay = page.locator("#pyramid-math-replay")
        math_replay.locator("> summary").click()
        summary = math_replay.locator(":scope > .fold-tabs > details > summary").filter(has_text="極限への数値的な収束")
        summary.click()
        topic = summary.locator("..")
        expect(topic).to_have_attribute("open", "")
        plots = topic.locator(".dragowing-figure svg")
        expect(plots).to_have_count(2)
        for index, y_title in enumerate(("n ln(1+1/n)", "(1+1/n)ⁿ")):
            svg = plots.nth(index)
            expect(svg).to_be_visible()
            expect(svg.locator("text").filter(has_text="ln n")).to_have_count(1)
            expect(svg.locator("text").filter(has_text=y_title)).to_have_count(1)
            assert svg.locator("[stroke-dasharray]").count() > 0
            geometry = svg.evaluate("""el=>{
                const box=el.getBoundingClientRect(), plot=el.closest('.dw-plot').getBoundingClientRect();
                const labels=[...el.querySelectorAll('text')].map(t=>t.getBoundingClientRect()).filter(r=>r.width&&r.height);
                return {svg:[box.left,box.right,box.width,box.height], plot:[plot.left,plot.right,plot.width],
                        native:[el.viewBox.baseVal.width,el.viewBox.baseVal.height],
                        labelHeight:Math.min(...labels.map(r=>r.height)),
                        labels:labels.every(r=>r.left>=box.left-1&&r.right<=box.right+1), viewport:innerWidth};
            }""")
            left, right, drawn_width, drawn_height = geometry["svg"]
            assert drawn_width > 0 and left >= -1 and right <= geometry["viewport"] + 1, geometry
            assert geometry["plot"][0] >= -1 and geometry["plot"][1] <= geometry["viewport"] + 1, geometry
            assert abs(drawn_width - geometry["plot"][2]) <= 1, geometry
            assert geometry["native"] == [300, 260], geometry
            assert abs(drawn_height - drawn_width * 260 / 300) <= 1, geometry
            assert geometry["labels"] and geometry["labelHeight"] >= 8, geometry
        expect(topic.locator(".markdown-card")).to_have_count(10)
        expect(topic.locator(".markdown-card").last).to_contain_text("1,048,576")
        expect(topic.locator(".markdown-card").last).to_contain_text("1 との絶対誤差")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")



@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_algorithm_workshop_rank_matrices_native_preview_preserves_detail(staged_chromium, request, width, scheme):
    """Four actual implicit matrix records; the same native detail and print SVG, no hidden accessible duplicate."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    theme = "github-like" if scheme == "light" else "modern"
    with staged_chromium.new_context(viewport={"width": width, "height": 848}, color_scheme=scheme) as context:
        page = context.new_page()
        assert page.goto(f"{origin}/tools/#pyramid-sort-wave").ok
        math_replay = page.locator("#pyramid-math-replay")
        expect(math_replay).to_be_visible()
        menu = page.locator('.ui-chrome [data-menu="settings"]')
        if not menu.evaluate("e=>e.open"):
            menu.locator("> summary").click()
        page.select_option(".ui-chrome [data-ui-theme-switch]", theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        if menu.evaluate("e=>e.open"):
            menu.locator("> summary").click()
        math_replay.locator("> summary").click()
        normal_padding = math_replay.evaluate("e=>getComputedStyle(e,'::details-content').paddingInline")
        summary = math_replay.locator(":scope > .fold-tabs > details > summary").filter(has_text="行列の低ランク近似")
        summary.click()
        topic = summary.locator("..")
        expect(topic).to_have_attribute("data-rank-topic", "")
        figures = topic.locator("figure[data-rank-native]")
        expect(figures).to_have_count(4)
        for i, title in enumerate(("元の行列", "ランク 1", "ランク 2", "ランク 3")):
            figure = figures.nth(i)
            figure.evaluate("e=>e.closest('.markdown-card').scrollIntoView({block:'nearest',inline:'center'})")
            compact = figure.locator(":scope>svg[data-rank-compact]")
            original = figure.locator(":scope>svg:not([data-rank-compact])")
            toggle = figure.locator(":scope>.ui-figure-size>input")
            expect(toggle).to_have_count(1)
            expect(toggle).not_to_be_checked()
            expect(compact).to_be_visible()
            expect(original).to_be_hidden()
            expect(figure.get_by_role("img", name=title, exact=True)).to_have_count(1)
            wide_html = original.evaluate("e=>e.outerHTML")
            report = compact.evaluate("""s=>{
                const b=s.getBoundingClientRect(), view=s.viewBox.baseVal;
                const text=[...s.querySelectorAll('text')].map(t=>{const r=t.getBoundingClientRect(),m=t.getScreenCTM();
                    return {font:parseFloat(getComputedStyle(t).fontSize)*Math.hypot(m.a,m.b),
                            box:r.toJSON()};});
                return {box:b.toJSON(),view:[view.width,view.height],
                    figure:s.closest('figure').clientWidth,text};
            }""")
            box = report["box"]
            assert report["view"] == [280, 360] and box["width"] <= report["figure"]+1, report
            assert box["left"] >= -2 and box["right"] <= width+2, report
            assert all(t["font"] >= 14-0.01 for t in report["text"]), report
            labels = [t["box"] for t in report["text"]]
            for j, label in enumerate(labels):
                assert min(label["width"], label["height"]) > 0
                assert label["left"] >= box["left"]-1 and label["right"] <= box["right"]+1, report
                assert label["top"] >= box["top"]-1 and label["bottom"] <= box["bottom"]+1, report
                assert not any(min(label["right"], other["right"])-max(label["left"], other["left"]) > 1
                    and min(label["bottom"], other["bottom"])-max(label["top"], other["top"]) > 1
                    for other in labels[j+1:]), report
            toggle.check()
            expect(original).to_be_visible()
            expect(compact).to_be_hidden()
            expect(figure.get_by_role("img", name=title, exact=True)).to_have_count(1)
            expect(original).to_have_attribute("viewBox", "0 0 700 500")
            assert abs(original.bounding_box()["width"]-700) <= 1
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            toggle.uncheck()
            page.emulate_media(media="print")
            expect(original).to_be_visible()
            expect(compact).to_be_hidden()
            assert original.evaluate("e=>e.outerHTML") == wide_html
            print_box = original.bounding_box()
            assert abs(print_box["width"]-700) <= 1 and abs(print_box["height"]-500) <= 1, print_box
            page.emulate_media(media="screen")
        # Switching topics must restore the previous fold, not alter the
        # explicitly sized series elsewhere in this same workshop.
        math_replay.locator(":scope > .fold-tabs > details > summary").filter(has_text="極限への数値的な収束").click()
        expect(topic).not_to_have_attribute("open", "")
        assert math_replay.evaluate("e=>getComputedStyle(e,'::details-content').paddingInline") == normal_padding
        series = math_replay.locator(".compact-math-series svg")
        expect(series).to_have_count(2)
        for svg in series.all():
            expect(svg).to_have_attribute("viewBox", "0 0 300 260")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


@pytest.mark.parametrize("width", [320, 1280])
def test_mathematics_and_statistical_physics_crosslinks(staged_chromium, request, width):
    """Both views reach the same pinned calculation without inventing a page."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 800}) as context:
        page = context.new_page()
        assert page.goto(f"{origin}/tools/#pyramid-sort-wave").ok
        math = page.locator("#pyramid-math-replay")
        expect(math).to_be_visible()
        math.locator("> summary").click()
        expect(math.locator(".markdown-card")).to_have_count(77)
        expect(math.locator(".markdown-card").last).to_contain_text("32.")
        source = math.get_attribute("data-math-source-sha")
        assert source and re.fullmatch(r"[0-9a-f]{64}", source)
        math.locator('a[href="#simulation-ising-replay"]').click()
        physics = page.locator("#simulation-ising-replay")
        expect(physics).to_be_visible()
        assert page.url.endswith("#simulation-ising-replay")
        expect(physics).to_have_attribute("data-math-source-sha", source)
        expect(page.locator('[data-pick-experiment="ising-chain"]')).to_have_attribute("aria-pressed", "true")   # 🔗 the link picks the topic
        expect(page.locator("[data-library-of='simulation-case']:visible")).to_have_count(1)
        expect(physics.locator(".markdown-card")).to_have_count(32)
        expect(physics.locator(".markdown-card").last).to_contain_text("試行 32")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        physics.locator('a[href="#pyramid-math-replay"]').click()
        expect(math).to_be_visible()
        assert page.url.endswith("#pyramid-math-replay")
        expect(math).to_have_attribute("data-math-source-sha", source)
        # 🔗 the link opens the fold and shows its label, also when it was closed and another one of the row is open
        page.locator("#pyramid-graph-replay > summary").click()
        assert not math.evaluate("el=>el.open")
        for place in ("pyramid-sort-wave", "pyramid-math-replay"):
            page.evaluate("place=>location.hash=place", place)
        expect(math).to_have_attribute("open", "")
        expect(math.locator("> summary")).to_be_in_viewport()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_workshop_draws_stick_plan_at_native_phone_and_desktop_sizes(staged_chromium, width, scheme):
    """The rehearsal itself fits initially at readable native type sizes; detail may pan locally."""
    touch = width < 500
    with staged_chromium.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme,
                                     has_touch=touch, is_mobile=touch) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#stick-studio").ok
        scene = page.locator("#stick-studio-scene")
        expect(scene).to_be_visible()
        theme = "github-like" if scheme == "light" else "terminal"
        page.locator("[data-ui-theme-switch]").first.evaluate(
            "(e,t)=>{e.value=t;e.dispatchEvent(new Event('change',{bubbles:true}));}", theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        region = scene.locator("xpath=..")
        detail = page.locator("#stick-plan-detail")
        visible = scene.locator("[data-stick-drawing]:visible svg")
        expect(visible).to_have_count(1)

        def measured():
            return visible.evaluate("""svg=>{
              const s=svg.getBoundingClientRect(),region=svg.closest('[role=region]'),r=region.getBoundingClientRect();
              const scale=Math.abs(svg.getScreenCTM().a);
              const labels=[...svg.querySelectorAll('text')].map(t=>{
                const b=t.getBoundingClientRect();
                return {text:t.textContent,size:parseFloat(getComputedStyle(t).fontSize)*scale,
                        fits:b.left>=s.left-1 && b.right<=s.right+1 && b.top>=s.top-1 && b.bottom<=s.bottom+1};
              });
              return {labels,scale,native:+svg.getAttribute('width'),within:s.left>=r.left-1&&s.right<=r.right+1,
                      scroll:region.scrollWidth-region.clientWidth,scrollLeft:region.scrollLeft,
                      bodyFits:document.documentElement.scrollWidth<=innerWidth+1};
            }""")

        initial = measured()
        assert initial["native"] == (280 if touch else 480), initial
        assert initial["within"] and initial["scroll"] <= 1 and initial["scrollLeft"] == 0 and initial["bodyFits"], initial
        assert all(x["fits"] and x["size"] >= 11.5 for x in initial["labels"]), initial
        names = {x["text"] for x in initial["labels"]}
        assert {"観客の立場 — 舞台の段取り", "会場の横 [m]", "会場の奥行 [m]", "会場",
                "演者", "観客（自分）", "進行係", "選択人物の仮定した視野"} <= names, names
        assert any(label.startswith("音の距離 ") for label in names)
        expect(page.locator("#stick-studio-role")).to_have_value("audience")
        expect(page.locator("#stick-studio-step")).to_have_value("0")
        expect(page.locator("#stick-studio-left")).to_be_enabled()
        if touch:
            expect(detail).not_to_be_checked()
            detail.check()
            expect(scene.locator("[data-stick-drawing=detail] svg")).to_be_visible()
            large = measured()
            assert large["native"] == 480 and large["scroll"] > 0 and large["bodyFits"], large
            assert large["scale"] >= .99 and all(x["fits"] and x["size"] >= 12 for x in large["labels"]), large
            region.evaluate("el=>{el.scrollLeft=el.scrollWidth}")
            assert region.evaluate("el=>el.scrollLeft") > 0
            detail.uncheck()
            expect(scene.locator("[data-stick-drawing=fit] svg")).to_be_visible()
            again = measured()
            assert again["within"] and again["scroll"] <= 1 and again["scrollLeft"] == 0 and again["bodyFits"], again
            assert {x["text"] for x in again["labels"]} == names
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_stick_scene_uses_native_preview_and_readable_local_scroll(staged_chromium, width, scheme):
    """Keep the 🧍 workshop's one entry, native selection and font-sized local pan."""
    from btklib.platform_adapter import horizontal_scroll_checkpoint

    with staged_chromium.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#stick-studio").ok
        stick = page.locator("#stick-scene")
        # 🗂️ the plan and the posture scenes are two tabs: one shows at a time
        expect(page.locator("#stick-studio-scene")).to_be_visible()
        expect(stick).to_be_hidden()
        page.locator("#stick-studio-panel .ui-tab").filter(has_text="姿勢と五感").click()
        expect(stick).to_be_visible()
        expect(page.locator("#stick-studio-scene")).to_be_hidden()
        theme = "github-like" if scheme == "light" else "terminal"
        page.locator("[data-ui-theme-switch]").first.evaluate(
            "(e,t)=>{e.value=t;e.dispatchEvent(new Event('change',{bubbles:true}));}", theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        choice = stick.locator("[data-choice]")
        expect(stick.locator("fieldset")).to_be_enabled()
        fit = stick.locator("#stick-fit")
        expect(fit).not_to_be_checked()
        observations = []
        for index in range(5):
            choice.select_option(str(index))
            frame = stick.locator("[data-frame]:visible")
            expect(frame).to_have_count(1)
            expect(stick.locator("[data-status]")).to_have_text(frame.get_attribute("data-label"))
            figure = frame.locator("figure.dragowing-figure")
            svg = figure.locator("svg")
            expect(svg).to_be_visible()
            svg.scroll_into_view_if_needed()
            receipt = horizontal_scroll_checkpoint(figure, require_scroll=width == 320)
            assert receipt["ok"], receipt
            details = svg.evaluate("""s=>{
                const t=[...s.querySelectorAll('text')];
                return {width:s.getBoundingClientRect().width, scale:s.getScreenCTM().a,
                    labels:t.map(e=>e.textContent), fontSizes:t.map(e=>parseFloat(getComputedStyle(e).fontSize)),
                    fontPixels:t.map(e=>parseFloat(getComputedStyle(e).fontSize)*Math.abs(s.getScreenCTM().a))};
            }""")
            assert details["width"] >= 699 and details["scale"] >= 0.99
            assert max(details["fontPixels"]) >= 13.9
            if index == 0:
                assert any("-14.0°" in name for name in details["labels"])
                assert any("166.0°" in name for name in details["labels"])
            if index == 4:
                assert all(any(label in name for name in details["labels"]) for label in
                           ("視覚：眼", "聴覚：耳", "嗅覚：鼻", "味覚：舌", "触覚：皮膚"))
            fit.check()
            fitted = svg.evaluate("""s=>({
                width:s.getBoundingClientRect().width, viewport:s.closest('figure').clientWidth,
                extent:s.closest('figure').scrollWidth, scale:s.getScreenCTM().a})""")
            assert fitted["extent"] <= fitted["viewport"] + 1, fitted
            assert fitted["width"] <= fitted["viewport"] + 1, fitted
            if width == 320:
                assert fitted["scale"] < details["scale"]
            fit.uncheck()
            assert abs(svg.bounding_box()["width"] - details["width"]) < 1
            observations.append({"frame": index, "detail": details, "fit": fitted, "btk": receipt})
        stick.locator("[data-export]").click()
        expect(stick.locator("[data-spell-status]")).to_have_text("保存済み")
        choice.select_option("0")
        stick.locator("[data-import]").click()
        expect(choice).to_have_value("4")
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current==='home'")
        page.evaluate("location.hash='stick-studio'")
        expect(stick).to_be_visible()
        expect(choice).to_have_value("4")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        assert not errors, errors
        if os.environ.get("STICK_BROWSER_EVIDENCE"):
            output = Path(os.environ["STICK_BROWSER_EVIDENCE"])
            output.mkdir(parents=True, exist_ok=True)
            scene = stick.locator("[data-frame]:visible figure")
            for index, name in ((0, "stage"), (4, "senses")):
                choice.select_option(str(index))
                scene.evaluate("e=>e.scrollLeft=0")
                scene.screenshot(path=str(output / f"stick-{width}-{scheme}-{name}-left.png"))
                scene.evaluate("e=>e.scrollLeft=e.scrollWidth")
                scene.screenshot(path=str(output / f"stick-{width}-{scheme}-{name}-right.png"))
                fit.check()
                scene.screenshot(path=str(output / f"stick-{width}-{scheme}-{name}-fit.png"))
                fit.uncheck()
            (output / f"stick-{width}-{scheme}.json").write_text(
                json.dumps(observations, ensure_ascii=False, indent=2), encoding="utf-8")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_estimate_transition_projection_scrolls(staged_chromium, width, scheme):
    """The three validated projections keep equal-size figures and readable table cells."""
    from btklib.platform_adapter import horizontal_scroll_checkpoint

    with staged_chromium.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#simulation").ok
        theme = "github-like" if scheme == "light" else "terminal"
        page.locator("[data-ui-theme-switch]").first.evaluate(
            "(e,t)=>{e.value=t;e.dispatchEvent(new Event('change',{bubbles:true}));}", theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        for key, count in (("thin-lens-imaging", 2), ("bernoulli-streamline", 1), ("arrhenius-ramp", 3)):
            choose_library(page, "simulation-case", key)
            projection = page.locator(f'[data-library-case="{key}"] [data-estimate-transition]')
            expect(projection).to_be_visible()
            row = projection.locator('[data-ui-scroll="row"]')
            table = projection.locator('[data-ui-scroll="table"]')
            expect(row.locator('figure.dragowing-figure')).to_have_count(count)
            expect(table.locator('table')).to_have_count(1)
            for region in (row, table):
                region.scroll_into_view_if_needed()
                receipt = horizontal_scroll_checkpoint(region, require_scroll=width == 320)
                assert receipt["ok"], receipt
            bounds = row.evaluate("""r=>({content:r.scrollWidth,viewport:r.clientWidth,
                last:Math.max(...Array.from(r.querySelectorAll("figure"),f=>
                f.getBoundingClientRect().right-r.getBoundingClientRect().left+r.scrollLeft)),
                widths:Array.from(r.querySelectorAll('figure svg'),s=>s.getBoundingClientRect().width)})""")
            assert bounds["last"] <= bounds["content"] + 2, bounds
            assert len(bounds["widths"]) == count and min(bounds["widths"]) >= 300, bounds
            assert table.locator("th").first.evaluate("e=>getComputedStyle(e).whiteSpace") == "nowrap"
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            if os.environ.get("ESTIMATE_BROWSER_EVIDENCE"):
                output = Path(os.environ["ESTIMATE_BROWSER_EVIDENCE"])
                output.mkdir(parents=True, exist_ok=True)
                for kind, region in (("figures", row), ("table", table)):
                    region.evaluate("e=>e.scrollLeft=0")
                    region.screenshot(path=str(output / f"{key}-{width}-{scheme}-{kind}-left.png"))
                    region.evaluate("e=>e.scrollLeft=e.scrollWidth")
                    region.screenshot(path=str(output / f"{key}-{width}-{scheme}-{kind}-right.png"))
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages artifact")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_workshop_draws_stick_experience(staged_chromium, width, scheme):
    """Actual Python room, role selection, gaze and cues at different positions."""
    with staged_chromium.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#stick-studio").ok
        studio = page.locator("#stick-studio-panel")
        expect(studio).to_be_visible()
        def pick(name):
            return studio.locator("#stick-studio-" + name)
        expect(pick("sound")).to_contain_text("56.9 dB")
        # 🌗 The scene stands in the page on no paper of its own, and its words are the page's own ink: readable in light and dark,
        # at first paint and after the Python room drew it again.
        def follows_page(expected_label=None):
            receipt = pick("scene").evaluate("""e => {
              const box = e.parentElement, clear = n => getComputedStyle(n).backgroundColor === "rgba(0, 0, 0, 0)";
              const visible = [...e.querySelectorAll("svg")].filter(svg => svg.getBoundingClientRect().width > 0);
              if (visible.length !== 1) return {visible: visible.length};
              const svg = visible[0], rect = svg.getBoundingClientRect(), region = box.getBoundingClientRect();
              const scale = Math.abs(svg.getScreenCTM().a);
              return {visible: visible.length, variants: e.children.length,
                      kind: svg.parentElement.dataset.stickDrawing, native: +svg.getAttribute("width"),
                      clear: clear(e) && clear(svg), ink: getComputedStyle(svg.querySelector("text")).fill === getComputedStyle(e).color,
                      fit: rect.left >= region.left - 1 && rect.right <= region.right + 1 && box.scrollWidth <= box.clientWidth + 1,
                      labels: [...svg.querySelectorAll("text")].map(t => {
                        const b = t.getBoundingClientRect();
                        return {text: t.textContent, size: parseFloat(getComputedStyle(t).fontSize) * scale,
                                inside: b.left >= rect.left - 1 && b.right <= rect.right + 1 &&
                                        b.top >= rect.top - 1 && b.bottom <= rect.bottom + 1};
                      })};
            }""")
            assert receipt["visible"] == 1 and receipt["variants"] == 2 and receipt["clear"] and receipt["ink"], receipt
            assert receipt["kind"] == ("fit" if width < 521 else "detail"), receipt
            assert receipt["native"] == (280 if width < 521 else 480) and receipt["fit"], receipt
            assert all(t["inside"] and t["size"] >= 11.5 for t in receipt["labels"]), receipt
            if expected_label:
                assert any(expected_label in t["text"] for t in receipt["labels"]), receipt
        follows_page()
        def press(name):
            pick(name).click()
            expect(pick("status")).to_have_text("計算・図の更新完了", timeout=WARM_PYODIDE_TIMEOUT_MS)
        pick("role").select_option("performer")
        expect(studio).to_have_attribute("data-selected","performer",timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(pick("sound")).to_contain_text("59.0 dB")
        follows_page("演者の立場")
        pick("role").select_option("audience")
        expect(studio).to_have_attribute("data-selected","audience",timeout=30000)
        press("left"); press("left"); press("forward")
        press("turn_left"); press("turn_left")
        expect(studio.locator('[data-actor="performer"]')).to_have_attribute("data-visible","false")
        pick("step").select_option("1")
        expect(studio).to_have_attribute("data-step","1",timeout=30000)
        expect(pick("sound")).to_have_attribute("data-status","no_source")
        follows_page("スポットライト（模式）")
        press("focus")
        expect(studio.locator('[data-actor="performer"]')).to_have_attribute("data-visible","true")
        expect(pick("scene")).to_be_visible()
        follows_page()
        press("reset")
        expect(studio).to_have_attribute("data-step","0")
        expect(pick("sound")).to_contain_text("56.9 dB")
        follows_page("観客の立場")
        # 💡 One select lights the plan and every posture scene; "off" puts the built scenes back.
        scenes = studio.locator("#stick-scene figure.dragowing-figure > svg")
        night = studio.locator('#stick-scene figure.dragowing-figure > svg > rect[fill="#0b1030"]')
        expect(night).to_have_count(0)
        pick("light").select_option("hue")
        expect(night).to_have_count(5, timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(scenes).to_have_count(5)
        pick("light").select_option("off")
        expect(night).to_have_count(0, timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(scenes).to_have_count(5)
        expect(pick("light-note")).to_have_text("ページの明暗に合わせた図")
        if width == 320 and scheme == "dark":
            # Actual room: authored period reaches both surfaces; reduced motion stops decoration only.
            before = [pick(name).inner_text() for name in ("position", "rows", "sound", "focus-name")]
            pick("light").select_option("cycle")
            expect(pick("light-note")).to_have_text("12秒で色相が1周。動きを減らす設定では止まる", timeout=WARM_PYODIDE_TIMEOUT_MS)
            decorated = studio.locator("[data-illumination]")
            expect(decorated).to_have_count(7)
            assert decorated.evaluate_all("els=>els.every(e=>e.style.animationDuration==='12s')")
            page.emulate_media(reduced_motion="reduce")
            assert decorated.evaluate_all("els=>els.every(e=>getComputedStyle(e).animationName==='none')")
            assert [pick(name).inner_text() for name in ("position", "rows", "sound", "focus-name")] == before
            pick("light").select_option("off")
            expect(decorated).to_have_count(0, timeout=WARM_PYODIDE_TIMEOUT_MS)
            expect(pick("light-note")).to_have_text("ページの明暗に合わせた図")
            assert [pick(name).inner_text() for name in ("position", "rows", "sound", "focus-name")] == before
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages artifact")
def test_the_workshop_draws_and_releases_stick_room(staged_chromium):
    """Actual Worker lifecycle on exit during boot and after a successful action."""
    import time
    with staged_chromium.new_context(viewport={"width": 320, "height": 900}, color_scheme="dark") as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#stick-studio").ok
        studio = page.locator("#stick-studio-panel")
        role = studio.locator("#stick-studio-role")
        status = studio.locator("#stick-studio-status")
        expected = studio.locator("#stick-studio-position")
        expect(studio).to_be_visible()
        initial = expected.inner_text()
        def leave(worker):
            closed = []
            worker.on("close", lambda _: closed.append(True))
            page.evaluate("location.hash='unit-studio'")
            expect(studio).not_to_be_visible()
            deadline = time.monotonic() + 20
            while not closed and time.monotonic() < deadline:
                page.wait_for_timeout(50)
            assert closed and worker not in page.workers
        def back(position, selected):
            page.evaluate("location.hash='stick-studio'")
            expect(studio).to_be_visible()
            expect(expected).to_have_text(position)
            expect(role).to_have_value(selected)
            expect(role).to_be_enabled()
        # A new room must boot before a model action can be committed.
        with page.expect_event("worker", timeout=30000) as first:
            role.select_option("performer")
        expect(status).to_have_text("計算室を準備中")
        expect(studio).to_have_attribute("data-selected","audience")
        leave(first.value)
        workers = list(page.workers)
        back(initial,"audience")
        assert page.workers == workers
        assert status.inner_text() == ""
        started = time.monotonic()
        with page.expect_event("worker", timeout=30000) as second:
            role.select_option("performer")
        expect(status).to_have_text("計算・図の更新完了", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(studio).to_have_attribute("data-selected","performer")
        cold = time.monotonic() - started
        position = expected.inner_text()
        started = time.monotonic()
        studio.locator("#stick-studio-forward").click()
        expect(status).to_have_text("計算・図の更新完了", timeout=WARM_PYODIDE_TIMEOUT_MS)
        warm = time.monotonic() - started
        assert expected.inner_text() != position
        position = expected.inner_text()
        leave(second.value)
        workers = list(page.workers)
        back(position,"performer")
        assert page.workers == workers
        started = time.monotonic()
        with page.expect_event("worker", timeout=30000) as third:
            role.select_option("audience")
        expect(status).to_have_text("計算・図の更新完了", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(studio).to_have_attribute("data-selected","audience")
        assert third.value != second.value
        print(f"stick room first/cached-action/reopen seconds: {cold:.3f}/{warm:.3f}/{time.monotonic()-started:.3f}")
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width", [390, 1280])
def test_procedure_guide_leads_from_words_to_a_likely_procedure(staged_chromium, width):
    """🧭 Everyday words → candidates → one question at a time → an estimate with its official form; nothing typed is kept or sent."""
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        errors, sent = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: sent.append(request.url + (request.post_data or "")))
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#pdf-studio").ok
        guide = page.locator("#procedure-guide-panel")
        expect(guide).to_be_hidden()
        page.locator("#procedure-guide-fold > summary").click()
        expect(guide).to_be_visible()
        expect(guide.locator("#procedure-guide-question")).to_be_hidden()
        guide.locator("#procedure-guide-text").fill("去年入院して病院代が30万円かかった")
        guide.locator("#procedure-guide-go").click()
        question, card = guide.locator("#procedure-guide-question"), guide.locator('[data-program="iryohi-kojo"]')
        expect(card).to_have_attribute("data-truth", "unknown", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(guide.locator('[data-guide-event][value="ev_medical"]')).to_be_checked()
        expect(guide.locator('[data-guide-samples]')).to_be_hidden()
        assert set(guide.locator(".guide-links a").evaluate_all("links => links.map(link => link.getClientRects().length)")) == {1}
        expect(question.locator("h2")).to_be_visible()

        def answer(program, fact, value):                                    # a card's own question, then its answer
            guide.locator(f'[data-program="{program}"] .guide-ask button[data-guide*=\'"{fact}"\']').click()
            question.locator(f'button[data-guide*=\'"fact": "{fact}"\']').filter(has_text=value).click()

        answer("iryohi-kojo", "taxed", "はい")
        expect(card).to_have_attribute("data-truth", "true", timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(card.locator(".guide-amount strong")).to_have_count(0)
        card.locator("[data-guide-detail]").click()
        detail = page.locator("#application-assistance")
        expect(detail).to_have_attribute("open", "")
        control = lambda key: detail.locator(f'[data-assist-field="{key}"]')
        control("year").select_option("2026")
        control("method").select_option("ordinary")
        control("income-min").fill("3500000")
        control("eligible").select_option("yes")
        control("paid-min").fill("300000")
        control("reimbursement-min").fill("50000")
        control("reimbursement-status").select_option("confirmed")
        detail.locator("button[type=submit]").click()
        expect(detail.locator("[data-assist-result]")).to_have_attribute("data-status", "calculated", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(detail.locator("[data-assist-result]")).to_contain_text("150,000")
        expect(card.locator(".guide-amount strong")).to_have_count(0)
        expect(card.locator('.guide-links a[href^="https://www.nta.go.jp/"]')).to_have_count(1)
        assert set(guide.locator(".guide-links a").evaluate_all("links => links.map(link => link.getClientRects().length)")) == {1}      # 📄💻 one box each, none over another
        before = question.locator("h2").inner_text()
        question.get_by_role("button", name="わからない", exact=True).click()                 # it goes on
        expect(question.locator("h2")).not_to_have_text(before, timeout=WARM_PYODIDE_TIMEOUT_MS)
        guide.locator("#procedure-guide-back").click()
        expect(question.locator("h2")).to_have_text(before, timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")          # ↔️ only the cards move sideways
        kept = page.evaluate("JSON.stringify({...localStorage, ...sessionStorage})")
        assert "入院" not in kept and "medical_paid" not in kept and not [url for url in sent if "入院" in url or "%E5%85%A5%E9%99%A2" in url]
        with page.expect_download() as download:                                              # 💾 only on this press, and only to the device
            save = page.locator('#tools-chrome .ui-world-side [data-menu="save"]')
            save.locator(":scope > summary").click()
            save.locator("[data-chrome-io-row] button").filter(has_text="手続きの答え").click()
        answers = Path(download.value.path()).read_text(encoding="utf-8")
        assert "medical_paid: 300000" in answers and "入院" not in answers
        guide.locator("#procedure-guide-reset").click()
        expect(question).to_be_hidden(timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(guide.locator("#procedure-guide-keep")).to_be_disabled()
        guide.locator("#procedure-guide-open").set_input_files({"name": "procedure-guide.toon", "mimeType": "text/plain", "buffer": answers.encode()})
        expect(card).to_have_attribute("data-truth", "true", timeout=WARM_PYODIDE_TIMEOUT_MS)                     # 📂 where it was left
        guide.locator("#procedure-guide-reset").click()
        expect(question).to_be_hidden(timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(guide.locator('[data-guide-samples]')).to_be_visible()
        guide.locator("#procedure-guide-text").fill("横浜市で子どもの病院代がかかる")
        guide.locator("#procedure-guide-go").click()
        local = guide.locator('[data-program="kodomo-iryohi"]')
        expect(local).to_have_attribute("data-truth", "unknown", timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(local).to_contain_text("📍 横浜市")
        expect(local).to_contain_text("自治体の窓口で確認")
        expect(local.locator('.guide-links a[href^="https://pamatoco.city.yokohama.lg.jp/"]')).to_have_count(1)
        expect(local.locator(".guide-amount")).to_have_count(0)
        assert set(guide.locator(".guide-links a").evaluate_all("links => links.map(link => link.getClientRects().length)")) == {1}
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width", [390, 1280])
def test_procedure_guide_leads_from_words_receipt_refresh_keeps_copy_current(staged_chromium, width):
    """The real room rechecks its summary at a JST date boundary without adding answer history."""
    origin = os.environ["STUDIO_ORIGIN"] + "/tools/"
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        # Only the clipboard boundary is stubbed. The real Python room, route
        # listener, click handler, source receipts and answer state stay intact.
        page.add_init_script("""(() => {
            window.guideCopyWrites = [];
            Object.defineProperty(navigator, "clipboard", {configurable: true,
                value: {writeText: async text => {guideCopyWrites.push(text);}}});
        })()""")
        assert page.goto(origin + "#pdf-studio").ok
        guide = page.locator("#procedure-guide-panel")
        page.locator("#procedure-guide-fold > summary").click()
        guide.locator("#procedure-guide-text").fill("去年入院して病院代が30万円かかった")
        guide.locator("#procedure-guide-go").click()
        card = guide.locator('[data-program="iryohi-kojo"]')
        expect(card).to_have_attribute("data-truth", "unknown", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        copy = guide.locator("#procedure-guide-copy")
        # Deliberately invoke the click without a focus event, so the copy guard
        # itself (rather than the separate focus refresh) is under test.
        copy.evaluate("button=>button.click()")
        page.wait_for_function("guideCopyWrites.length===1")
        before = page.evaluate("guideCopyWrites[0]")
        assert "医療費控除" in before
        page.evaluate("""() => {
            const RealDate=window.Date, tomorrow=RealDate.now()+86400000;
            window.guideNativeDate=RealDate;
            window.Date=class extends RealDate {
                constructor(...args){super(...(args.length?args:[tomorrow]));}
                static now(){return tomorrow;}
            };
        }""")
        # replaceState does not invoke the existing router: it lets the actual
        # focus handler be tested with a still-mounted panel and sibling hash.
        started = page.evaluate("""() => {
            history.replaceState(history.state, "", "#pdf-studio-other");
            window.dispatchEvent(new Event("focus"));
            return document.querySelector("#procedure-guide-panel").hasAttribute("aria-busy");
        }""")
        assert not started
        assert page.evaluate("guideCopyWrites") == [before]
        # An explicit PDF query is a valid focus refresh target. The room itself
        # still observes its real date; only the page's date is advanced here.
        started = page.evaluate("""() => {
            history.replaceState(history.state, "", "#pdf-studio?procedure=iryohi-kojo");
            window.dispatchEvent(new Event("focus"));
            return document.querySelector("#procedure-guide-panel").hasAttribute("aria-busy");
        }""")
        assert started
        expect(guide).not_to_have_attribute("aria-busy", "true", timeout=WARM_PYODIDE_TIMEOUT_MS)
        page.evaluate('history.replaceState(history.state, "", "#pdf-studio")')
        copy.evaluate("button=>button.click()")
        expect(guide.locator("#procedure-guide-status")).to_have_text(
            "照合期限を再確認しました。もう一度操作してください。", timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert page.evaluate("guideCopyWrites") == [before]
        page.evaluate("window.Date=window.guideNativeDate; delete window.guideNativeDate")
        copy.evaluate("button=>button.click()")
        page.wait_for_function("guideCopyWrites.length===2", timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert page.evaluate("guideCopyWrites") == [before, before]
        guide.locator("#procedure-guide-back").click()
        expect(guide.locator("#procedure-guide-question")).to_be_hidden(timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(guide.locator("#procedure-guide-back")).to_be_disabled()
        expect(guide.locator("[data-guide-event]:checked")).to_have_count(0)


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width,theme", [(320, "modern"), (1280, "github-like")])
def test_procedure_guide_leads_from_words_search_target(staged_chromium, width, theme):
    """A target opens only its informational card; no personal answer, estimate, or form draft is changed."""
    origin = os.environ["STUDIO_ORIGIN"] + "/tools/"
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        assert page.goto(origin + "#pdf-studio").ok
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator(":scope > summary").click()
        panel = page.locator("#procedure-guide-panel")
        selected = panel.locator("#procedure-guide-selected")
        expect(panel).to_be_attached()
        expect(panel).to_be_hidden()
        page.evaluate("location.hash = 'pdf-studio?procedure=kogaku-ryoyohi'")
        card = selected.locator('[data-program="kogaku-ryoyohi"]')
        expect(card).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(card).to_have_attribute("data-truth", "unknown")
        expect(card.locator(".guide-amount")).to_have_count(0)
        expect(card.locator(".guide-links a").first).to_be_visible()
        expect(panel.locator("#procedure-guide-question")).to_be_hidden()
        expect(panel.locator("[data-guide-event]:checked")).to_have_count(0)
        panel.locator("#procedure-guide-text").fill("入力中の情報")
        page.evaluate("location.hash = 'pdf-studio?procedure=iryohi-kojo'")
        medical = selected.locator('[data-program="iryohi-kojo"]')
        expect(medical).to_be_visible(timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(medical.locator("[data-guide-detail]")).to_be_visible()
        expect(panel.locator("#procedure-guide-text")).to_have_value("入力中の情報")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        page.go_back()
        expect(card).to_be_visible(timeout=WARM_PYODIDE_TIMEOUT_MS)
        page.evaluate("location.hash = 'pdf-studio?procedure=unknown'")
        expect(panel).to_be_hidden()
        page.evaluate("location.hash = 'pdf-studio'")
        expect(panel).to_be_hidden()
        expect(selected.locator("article")).to_have_count(0)


@pytest.mark.parametrize("width,theme", [(320,"modern"), (1280,"github-like")])
def test_pdf_studio_application_assistance(staged_chromium, request, width, theme):
    """The anonymous application panel uses the real room, not a second calculator or network submission."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width":width,"height":900}, accept_downloads=True) as context:
        page = context.new_page()
        assert page.goto(f"{origin}/tools/#pdf-studio").ok
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator(":scope > summary").click()
        root = page.locator("#application-assistance")
        root.locator("summary").click()
        expect(root.get_by_role("link", name="令和8年分・国税庁の公式様式")).to_have_attribute("href", "https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/r08.htm")
        control = lambda key: root.locator(f'[data-assist-field="{key}"]')
        run = root.locator("button[type=submit]")
        output = root.locator("[data-assist-result]")
        run.click()
        expect(root.locator("[data-assist-next]")).to_contain_text("支払った年",timeout=120000)
        control("year").select_option("2026")
        control("method").select_option("ordinary")
        control("income-min").fill("1500000")
        control("income-max").fill("2000000")
        control("eligible").select_option("yes")
        control("paid-min").fill("120000")
        control("reimbursement-min").fill("0")
        control("reimbursement-status").select_option("confirmed")
        run.click()
        expect(output).to_have_attribute("data-status","estimate",timeout=120000)
        expect(output).to_contain_text("20,000〜45,000")
        with page.expect_download() as download:
            root.locator("[data-assist-save]").click()
        text = download.value.path().read_text(encoding="utf-8")
        assert "20,000〜45,000" in text and "公式提出書類ではない" in text
        control("income-max").fill("")
        expect(output).to_be_empty()
        expect(root.locator("[data-assist-save]")).to_be_disabled()
        run.click()
        expect(output).to_have_attribute("data-status","calculated",timeout=120000)
        expect(output).to_contain_text("45,000")
        control("method").select_option("self-medication")
        run.click()
        expect(output).to_have_attribute("data-status","unsupported",timeout=120000)
        root.locator("[data-assist-clear]").click()
        expect(control("year")).to_have_value("")
        expect(output).to_be_empty()

@pytest.mark.parametrize("width", [320, 390, 1280])
def test_pdf_studio_direct_frame_edit_synthetic(staged_chromium, width):
    """The generated PDF workspace, synthetic empty geometry only: touch/mouse, real TOON save/reopen, print projection."""
    import runpy
    from copy import deepcopy
    import pysaiyanweboo as ui
    from pswlib.sources import js_source

    rich = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/rich_markdown.py"))
    geometry = {"unit": "0.01pt", "page": {"width": 20000, "height": 30000},
                "x": [1000, 2000, 9000, 10000], "y": [4000, 6000, 10000, 10030],
                "rects": [{"l": 1, "t": 0, "r": 2, "b": 1}, {"l": 0, "t": 2, "r": 3, "b": 3}],
                "strokes": [{"x1": 2000, "y1": 18000, "x2": 18000, "y2": 18000, "width": 30, "dash": []},
                            {"x1": 1000, "y1": 10015, "x2": 10000, "y2": 10015, "width": 30, "dash": []}],
                "texts": [{"id": "p1-t001", "x": 2000, "y": 3000, "size": 900, "width": 4500,
                           "font": "MS-Mincho", "text": "Synthetic label", "source": "pdf-text"}]}
    case = {"id": "geometry", "label": "Synthetic blank geometry",
            "href": "https://www.kyoiku.metro.tokyo.lg.jp/example-only.pdf", "source_sha256": "0"*64,
            "pages": [{"number": 1, "omitted_drawings": 0, "omitted_images": 0, "geometry": geometry}]}
    ids = [v["case"] for v in rich["app_data"](rich["read"]("docs/site.md#pdf-studio"), "pdf-studio")["library"]
           if v["case"] != "library"]
    # Every case is a local synthetic blank projection, never an original PDF or personal data.
    cases = [rich["pdf_geometry_case"]({**deepcopy(case), "id": name}) for name in ids]
    rich["pdf_panel"].__globals__["pdf_form_cases"] = lambda: cases
    document = rich["pdf_panel"](ui)
    toon = rich["_toon"]()
    touch = width < 500
    with staged_chromium.new_context(viewport={"width": width, "height": 850}, has_touch=touch, accept_downloads=True) as context:
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda q: requests.append(q.url))
        # The actual codec runs directly in the local test runner; no external Pyodide download.
        page.expose_binding("fixtureToon", lambda source, op, data: toon.parse_toon(data) if op == "parse" else toon.dump_toon(data))
        page.add_init_script("document.addEventListener('ui-toon',e=>{const d=e.detail;if(!['parse','dump'].includes(d.op))return;"
                             "e.preventDefault();fixtureToon(d.op,d.input).then(d.resolve,d.reject);})")

        def local(route):
            url = route.request.url
            if url == "http://fixture.invalid/tools/index.html":
                route.fulfill(body=document, content_type="text/html; charset=utf-8")
            elif url.startswith("http://fixture.invalid/tools/vendor/pswb/js/"):
                route.fulfill(body=js_source(url.rsplit("/", 1)[-1]), content_type="application/javascript")
            else:
                route.abort()

        page.route("**/*", local)
        page.goto("http://fixture.invalid/tools/index.html")
        page.locator("#pdf-studio-case").evaluate("(e)=>{e.value='geometry';e.dispatchEvent(new Event('change',{bubbles:true}))}")
        frame = page.frame_locator("#pdf-studio-preview")
        shape = frame.locator("svg > rect").first
        expect(shape).to_have_attribute("x", "2000")
        page.locator("#pdf-studio-frame-unlock").check()
        expect(frame.locator("[data-pdf-frame-editor]")).to_have_count(1)
        cdp = context.new_cdp_session(page) if touch else None

        def drag(locator, dx, dy, cancel=False):
            locator.scroll_into_view_if_needed()
            b = locator.bounding_box()
            x, y = b["x"] + b["width"]/2, b["y"] + b["height"]/2

            def event(kind, xx=None, yy=None):
                cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if xx is None else [{"x": xx, "y": yy}]})

            if touch:
                event("touchStart", x, y)
            else:
                page.mouse.move(x, y)
                page.mouse.down()
            for i in range(1, 9):
                xx, yy = x+dx*i/8, y+dy*i/8
                if touch:
                    event("touchMove", xx, yy)
                else:
                    page.mouse.move(xx, yy)
            if touch:
                event("touchCancel" if cancel else "touchEnd")
            else:
                if cancel:
                    frame.locator("svg").dispatch_event("pointercancel")
                page.mouse.up()

        drag(shape, 12, 10)
        expect(page.locator("#pdf-studio-status")).to_contain_text("枠線を変更しました")
        moved = int(shape.get_attribute("x"))
        assert moved > 2000
        handle = frame.locator('[data-pdf-frame-handle="e"]')
        if handle.count() == 0:
            handle = frame.locator('[data-pdf-frame-handle="se"]')
        before = int(shape.get_attribute("width"))
        drag(handle, 12, 0)
        after = int(shape.get_attribute("width"))
        assert after > before
        drag(shape, 10, 12, cancel=True)
        expect(shape).to_have_attribute("x", str(moved))
        expect(shape).to_have_attribute("width", str(after))
        expect(frame.locator("[data-pdf-text-id]")).to_have_attribute("x", "2000")
        expect(page.locator("#pdf-studio-text-unlock")).not_to_be_checked()
        # The authored stroke lies exactly on the earlier, filled thin rectangle.
        # Select either element deliberately, then move only the chosen stroke.
        band = frame.locator("svg > rect").nth(1)
        line = frame.locator("svg > line").last
        before_band = band.evaluate("e=>[e.getAttribute('x'),e.getAttribute('y'),e.getAttribute('width'),e.getAttribute('height')]")
        before_line = line.evaluate("e=>[e.getAttribute('x1'),e.getAttribute('y1'),e.getAttribute('x2'),e.getAttribute('y2')]")
        drag(band, 0, 0)
        next_frame = page.locator("#pdf-studio-frame-next")
        expect(next_frame).to_be_enabled()
        # Touch coordinates are pixel-quantized, so either nearby target may
        # be nearest. The explicit selector must reach both.
        if next_frame.inner_text().endswith(" 線）"):
            next_frame.click()
        expect(next_frame).to_contain_text(" 矩形）")
        expect(frame.locator("[data-pdf-frame-handle='e']")).to_have_count(1)
        next_frame.click()
        expect(next_frame).to_contain_text(" 線）")
        expect(frame.locator("[data-pdf-frame-handle='first']")).to_have_count(1)
        drag(band, 9, 16, cancel=True)
        assert line.evaluate("e=>[e.getAttribute('x1'),e.getAttribute('y1'),e.getAttribute('x2'),e.getAttribute('y2')]") == before_line
        drag(band, 9, 16)
        moved_line = line.evaluate("e=>[e.getAttribute('x1'),e.getAttribute('y1'),e.getAttribute('x2'),e.getAttribute('y2')]")
        assert moved_line != before_line
        assert band.evaluate("e=>[e.getAttribute('x'),e.getAttribute('y'),e.getAttribute('width'),e.getAttribute('height')]") == before_band
        with page.expect_download() as saved:
            page.evaluate("document.dispatchEvent(new CustomEvent('ui-chrome-action',{bubbles:true,detail:{key:'geometry-toon'}}))")
        data = saved.value.path().read_bytes()
        decoded = toon.parse_toon(data.decode())
        g = decoded["pages"][0]["geometry"]
        rect = g["rects"][0]
        assert g["x"][rect["l"]] == moved and g["x"][rect["r"]]-moved == after
        assert g["texts"] == geometry["texts"] and g["page"] == geometry["page"]
        assert g["strokes"][0] == geometry["strokes"][0]
        assert [g["strokes"][1][key] for key in ("x1","y1","x2","y2")] == list(map(int, moved_line))
        r = g["rects"][1]
        assert [g["x"][r["l"]],g["y"][r["t"]],g["x"][r["r"]],g["y"][r["b"]]] == [1000,10000,10000,10030]
        # Reselect first rect so the existing per-shape reset still exercises it.
        drag(shape, 0, 0)
        page.locator("#pdf-studio-frame-reset").click()
        expect(shape).to_have_attribute("x", "2000")
        page.locator("#pdf-studio-text-file").set_input_files({"name": "synthetic.toon", "mimeType": "text/plain", "buffer": data})
        expect(page.locator("#pdf-studio-status")).to_contain_text("枠線・文字の修正を読み込みました")
        expect(shape).to_have_attribute("x", str(moved))
        expect(shape).to_have_attribute("width", str(after))
        assert line.evaluate("e=>[e.getAttribute('x1'),e.getAttribute('y1'),e.getAttribute('x2'),e.getAttribute('y2')]") == moved_line
        expect(page.locator("#pdf-studio-frame-unlock")).not_to_be_checked()
        expect(frame.locator("[data-pdf-frame-editor]")).to_have_count(0)
        with page.expect_download() as saved:
            page.evaluate("document.dispatchEvent(new CustomEvent('ui-chrome-action',{bubbles:true,detail:{key:'paged-html'}}))")
        printed = saved.value.path().read_text()
        assert f'x="{moved}"' in printed and 'viewBox="0 0 20000 30000"' in printed
        assert "data-pdf-frame-editor" not in printed and "data-pdf-frame-handle" not in printed
        assert not errors and all(url.startswith("http://fixture.invalid/") for url in requests), (errors, requests)
        if cdp:
            cdp.detach()


@pytest.mark.parametrize("width,theme", [(320,"modern"), (1280,"github-like")])
def test_pdf_studio_application_assistance_manuscript_editor(staged_chromium, request, width, theme):
    """Edit both canonical source kinds in PDF, with lossless protected fields and failed-edit retention."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width":width,"height":900}, accept_downloads=True) as context:
        page = context.new_page()
        assert page.goto(f"{origin}/tools/#pdf-studio").ok
        settings=page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator(":scope > summary").click()
        page.locator('#pdf-studio .manuscript-edit a[href="#pdf-studio-original-edit"]').click()
        edit=page.locator("#pdf-studio-original-edit")
        expect(edit).to_have_attribute("open","")
        draft=edit.locator("#pdf-studio-original-draft")
        opened=edit.locator("#pdf-studio-original-load")
        apply=edit.locator("#pdf-studio-original-apply")
        state=edit.locator("#pdf-studio-original-status")
        current=edit.locator("#pdf-studio-source")
        page.locator("#pdf-studio-field-form [name=licenseType]").fill("DEMO-PDF")
        opened.click()
        before=draft.input_value()
        edited=before.replace("文化財資料：登録台帳のレイアウト見本","文化財資料：編集後の台帳")
        assert edited!=before
        draft.fill(edited);apply.click()
        expect(state).to_contain_text("原稿を反映しました",timeout=120000)
        expect(current).to_have_value(edited)
        frame=page.frame_locator("#pdf-studio-preview")
        expect(frame.locator("h2",has_text="文化財資料：編集後の台帳")).to_be_visible()
        expect(frame.locator('[data-document-field="licenseType"]')).to_have_text("DEMO-PDF")
        menu=page.locator('.ui-chrome [data-menu="save"]')
        if not menu.evaluate("node=>node.open"):menu.locator("> summary").click()
        with page.expect_download() as download:
            menu.locator('[data-chrome-action="markdown"]:visible').click()
        casebook_file=download.value.path().read_bytes()
        assert casebook_file.decode("utf-8")==edited
        draft.fill(edited.replace("［licenseType］","［unknown］"));apply.click()
        expect(state).to_contain_text("⚠️",timeout=120000)
        expect(current).to_have_value(edited)
        expect(frame.locator('[data-document-field="licenseType"]')).to_have_text("DEMO-PDF")
        # Raw geometry TOON is editable in this very panel; use the same import validator as a file.
        choose_library(page,"pdf-studio-case","geometry")
        page.once("dialog",lambda d:d.accept())
        opened.click()
        expect(state).to_contain_text("座標・頁は固定",timeout=120000)
        raw=draft.input_value()
        label="教育職員免許状授与申請書"
        assert label in raw
        changed=raw.replace(label,label+"（編集）",1)
        draft.fill(changed);apply.click()
        expect(state).to_contain_text("原稿を反映しました",timeout=120000)
        expect(frame.locator("svg text").filter(has_text=label+"（編集）")).to_have_count(1,timeout=120000)
        def saved(key):
            if not menu.evaluate("node=>node.open"):menu.locator("> summary").click()
            with page.expect_download() as exported:
                menu.locator(f'[data-chrome-action="{key}"]:visible').click()
            return exported.value.path().read_bytes()
        geometry_toon=saved("geometry-toon")
        geometry_markdown=saved("markdown")
        assert label+"（編集）" in geometry_toon.decode("utf-8")
        assert label+"（編集）" in geometry_markdown.decode("utf-8")
        # A stale raw edit cannot overwrite another case or a later field edit.
        choose_library(page,"pdf-studio-case","library")
        apply.click()
        expect(state).to_contain_text("様式または記入値が変わっています")
        expect(frame.locator('[data-document-field="licenseType"]')).to_have_text("DEMO-PDF")

    # Fresh context: recover the actual downloaded bytes, without copying them
    # through the textarea, and do not persist personal field values.
    with staged_chromium.new_context(viewport={"width":width,"height":900}, accept_downloads=True) as context:
        page=context.new_page()
        assert page.goto(f"{origin}/tools/#pdf-studio").ok
        page.locator('#pdf-studio .manuscript-edit a[href="#pdf-studio-original-edit"]').click()
        edit=page.locator("#pdf-studio-original-edit")
        draft=edit.locator("#pdf-studio-original-draft")
        file=edit.locator("#pdf-studio-original-file")
        apply=edit.locator("#pdf-studio-original-apply")
        state=edit.locator("#pdf-studio-original-status")
        current=edit.locator("#pdf-studio-source")
        frame=page.frame_locator("#pdf-studio-preview")
        def reopen(name, data):
            file.set_input_files({"name":name,"mimeType":"text/plain","buffer":data})
        expect(current).to_have_value(before)
        reopen("document-library.md",casebook_file)
        expect(draft).to_have_value(edited)
        expect(state).to_contain_text("原稿ファイルを読み込みました")
        # Reading is not applying, even when the file was exported by this app.
        expect(current).to_have_value(before)
        expect(frame.locator("h2",has_text="文化財資料：編集後の台帳")).to_have_count(0)
        page.once("dialog",lambda d:d.dismiss())
        reopen("different.md",b"# discard me")
        expect(draft).to_have_value(edited)
        apply.click()
        expect(state).to_contain_text("原稿を反映しました",timeout=120000)
        expect(current).to_have_value(edited)
        expect(frame.locator("h2",has_text="文化財資料：編集後の台帳")).to_be_visible()
        expect(page.locator("#pdf-studio-field-form [name=licenseType]")).to_have_value("")
        reopen("invalid.md",edited.replace("［licenseType］","［unknown］").encode("utf-8"))
        apply.click()
        expect(state).to_contain_text("⚠️",timeout=120000)
        expect(current).to_have_value(edited)
        expect(frame.locator("h2",has_text="文化財資料：編集後の台帳")).to_be_visible()

        choose_library(page,"pdf-studio-case","geometry")
        page.once("dialog",lambda d:d.accept())
        reopen("geometry.toon",geometry_toon)
        expect(draft).to_have_value(geometry_toon.decode("utf-8"))
        expect(frame.locator("svg text").filter(has_text=label+"（編集）")).to_have_count(0)
        apply.click()
        expect(state).to_contain_text("原稿を反映しました",timeout=120000)
        expect(frame.locator("svg text").filter(has_text=label+"（編集）")).to_have_count(1)
        # The Markdown wrapper exported by PDF reopens its one raw TOON, too.
        reopen("geometry.md",geometry_markdown)
        expect(draft).to_have_value(geometry_toon.decode("utf-8"))
        apply.click()
        expect(state).to_contain_text("原稿を反映しました",timeout=120000)
        reopen("document-library.md",casebook_file)
        expect(state).to_contain_text("座標様式のMarkdown原稿ではありません")
        expect(draft).to_have_value(geometry_toon.decode("utf-8"))
        invalid=geometry_toon.decode("utf-8").replace("id: geometry","id: invalid-pdf",1)
        assert invalid!=geometry_toon.decode("utf-8")
        reopen("invalid.toon",invalid.encode("utf-8"))
        apply.click()
        expect(state).to_contain_text("⚠️",timeout=120000)
        expect(frame.locator("svg text").filter(has_text=label+"（編集）")).to_have_count(1)
        assert page.evaluate("Object.values(localStorage).every(value => !value.includes('DEMO-PDF') && !value.includes('文化財資料：編集後の台帳'))")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_rich_markdown_live_esm_first_static_figure_fits_with_native_detail(staged_chromium, width, scheme):
    from btklib.platform_adapter import horizontal_scroll_checkpoint

    with staged_chromium.new_context(viewport={"width": width, "height": 848}, color_scheme=scheme) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#better-than-word").ok
        page.locator("#rich-markdown-workspace details > summary").first.click()
        box = page.locator("#rich-markdown-source")
        frame = page.frame_locator("#rich-markdown-live")
        box.fill("# 図なしの原稿\n\n初めて入力する図。\n")
        expect(frame.locator("h1", has_text="図なしの原稿")).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
        assert frame.locator("figure.dragowing-figure").count() == 0
        source = ("# 初めての図\n\n" + "\x60\x60\x60toon\nbar:\n"
                  "  title: 注目の比較\n"
                  "  labels[2]: 観客,演者\n"
                  "  values[2]: 20,40\n"
                  "  x_title: 人物\n  y_title: 数値\n  spacing: wide\n"
                  + "\x60\x60\x60\n")
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location("rich_markdown_fit_parity", root / "tools/rich_markdown.py")
        rich = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rich)
        built_fit = rich.render_fragment(source, build_time={})
        built_native = rich.render_fragment(source, build_time={}, figure_display="native")
        assert 'data-figure-display="fit"' in built_fit and 'ui-figure-size' in built_fit
        assert 'ui-figure-size' not in built_native
        get_svg = lambda text: re.search(r"<svg\b.*?</svg>", text, re.S).group(0)
        assert get_svg(built_fit) == get_svg(built_native)
        box.fill(source)
        figure = frame.locator('figure.dragowing-figure[data-figure-display="fit"]')
        expect(figure).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(figure).to_have_attribute("data-figure-spacing", "wide")
        expect(figure).to_have_attribute("data-figure-spacing-explicit", "true")
        toggle = figure.locator(":scope > .ui-figure-size > input")
        expect(toggle).not_to_be_checked()
        svg = figure.locator(":scope > svg")
        markup = svg.evaluate("e=>e.outerHTML")
        assert svg.evaluate("""(node, source) => {const t=node.ownerDocument.createElement("template");
            t.innerHTML=source; return node.isEqualNode(t.content.firstElementChild);}""", get_svg(built_fit))
        labels = svg.locator("text").all_text_contents()
        assert all(t in labels for t in ("観客", "演者", "人物", "数値"))
        measure = """e=>{const f=e.parentElement,r=e.getBoundingClientRect(),b=f.getBoundingClientRect();
            const scale=Math.abs(e.getScreenCTM().a);
            return {scale, native:e.viewBox.baseVal.width, drawn:r.width,
                client:f.clientWidth, scroll:f.scrollWidth, inside:r.left>=b.left-1&&r.right<=b.right+1,
                font:[...e.querySelectorAll('text')].map(t=>parseFloat(getComputedStyle(t).fontSize)*scale)};}"""
        fitted = svg.evaluate(measure)
        assert fitted["inside"] and fitted["scroll"] <= fitted["client"] + 1, fitted
        assert fitted["font"] and min(fitted["font"])>0
        assert fitted["native"] >= 600
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        toggle.focus()
        toggle.press("Space")
        expect(toggle).to_be_checked()
        native = svg.evaluate(measure)
        assert abs(native["drawn"]-native["native"])<=1, native
        assert native["scale"] >= .99
        if width < 400:
            assert fitted["drawn"] < native["drawn"], (fitted, native)
            result = horizontal_scroll_checkpoint(figure, require_scroll=True)
            assert result["ok"] and result["restored"], result
        assert svg.evaluate("e=>e.outerHTML") == markup
        assert svg.locator("text").all_text_contents()==labels
        toggle.press("Space")
        expect(toggle).not_to_be_checked()
        expect(figure).to_be_visible()
        restored = svg.evaluate(measure)
        assert abs(restored["drawn"]-fitted["drawn"])<=1 and restored["inside"], restored
        page.emulate_media(media="print")
        expect(figure.locator(":scope > .ui-figure-size")).to_be_hidden()
        assert svg.evaluate("e=>e.outerHTML") == markup
        page.emulate_media(media="screen")
        assert box.input_value()==source
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged MAKIMONO modules")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_rich_markdown_native_tables_scroll_in_place_in_build_and_live(staged_chromium, width, scheme):
    from btklib.platform_adapter import horizontal_scroll_checkpoint

    with staged_chromium.new_context(viewport={"width": width, "height": 848}, color_scheme=scheme) as context:
        page = context.new_page()
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#better-than-word").ok
        static = page.locator('#rich-markdown-document .markdown-card [data-ui-scroll="table"]')
        expect(static.first).to_be_attached(timeout=60000)
        page.locator("#rich-markdown-workspace details > summary").first.click()
        values = ("n * R_gas * T / p", "101325 Pa", "24.4654 L/mol", "0.0489308 m³")
        source = (":::cards 数値\n| 記号 | 量 | 式 | 数値 | 差 | SI |\n|---|---|---|---|---|---|\n"
                  "| p | 圧力 | `" + values[0] + "` | " + " | ".join(values[1:]) + " |\n---\n次のカード\n:::\n"
                  "```toon\nseries:\n  title: 余白の例\n  x[2]: 0,1\n  y[2]: 2,3\n  spacing: wide\n```\n")
        page.locator("#rich-markdown-source").fill(source)
        frame = page.frame_locator("#rich-markdown-live")
        region = frame.locator('.markdown-card [data-ui-scroll="table"]')
        expect(region).to_be_visible(timeout=90000)
        expect(region.locator("td").first).to_have_text("p", timeout=90000)
        notes = region.locator(".md-unit-si")
        expect(notes).to_have_count(2)
        expect(notes.first).to_be_visible()
        note_text = notes.all_text_contents()
        switches = page.locator('.ui-chrome [data-menu="switches"]')
        switches.locator(":scope > summary").click()
        si = switches.locator('[data-chrome-switch="si"]')
        expect(si).to_be_checked()
        si.uncheck()
        expect(notes.first).to_be_hidden()
        assert "si" in frame.locator("html").get_attribute("data-ui-off").split()
        assert notes.all_text_contents() == note_text
        switches.locator(":scope > summary").click()
        assert region.locator("td").all_inner_texts() == ["p", "圧力", *values]
        state = horizontal_scroll_checkpoint(region, require_scroll=width < 400)
        assert state["ok"] and state["restored"], state
        for cell in region.locator("td").all()[2:]:
            assert cell.evaluate("""e => {const r = document.createRange(); r.selectNodeContents(e);
                const rs = [...r.getClientRects()].filter(b=>b.width>0);
                return rs.length>0 && Math.max(...rs.map(b=>b.top))-Math.min(...rs.map(b=>b.top)) < parseFloat(getComputedStyle(e).lineHeight)/2}""")
        region.evaluate("e=>e.scrollLeft=e.scrollWidth-e.clientWidth")
        assert region.locator("td").last.evaluate("""e=>{const r=e.getBoundingClientRect(), b=e.closest('[data-ui-scroll]').getBoundingClientRect();return r.right<=b.right+1&&r.left>=b.left-1}""")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        # The live preview is already rendered: changing common appearance must
        # update its root, not evaluate the manuscript again or change its data.
        drawing = frame.locator('figure.dragowing-figure[data-figure-spacing-explicit="true"]')
        expect(drawing).to_have_attribute("data-figure-spacing", "wide")
        expect(frame.locator("html")).to_have_attribute("data-ui-table-spacing", "narrow")
        svg = drawing.locator("svg").first.get_attribute("viewBox")
        first_cell = region.locator("td").first.element_handle()
        settings=page.locator('.ui-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        chooser = settings.locator("[data-ui-table-spacing-switch]")
        chooser.select_option("normal")
        expect(frame.locator("html")).to_have_attribute("data-ui-table-spacing", "normal")
        assert abs(region.locator("td").first.evaluate("e=>parseFloat(getComputedStyle(e).paddingLeft)/parseFloat(getComputedStyle(e).fontSize)")-.8)<.01
        chooser.select_option("wide")
        expect(frame.locator("html")).to_have_attribute("data-ui-table-spacing", "wide")
        font= settings.locator("[data-ui-font-switch]")
        font.select_option("mincho")
        expect(frame.locator("html")).to_have_attribute("data-ui-font", "mincho")
        assert "Noto Serif" in frame.locator("html").evaluate("e=>e.style.getPropertyValue('--ui-font')")
        font.select_option("")
        expect(frame.locator("html")).not_to_have_attribute("data-ui-font", "mincho")
        assert frame.locator("html").get_attribute("data-ui-font") is None
        assert frame.locator("html").evaluate("e=>e.style.getPropertyValue('--ui-font')") == ""
        chooser.select_option("narrow")
        expect(frame.locator("html")).to_have_attribute("data-ui-table-spacing", "narrow")
        assert first_cell.evaluate("e=>e.isConnected")
        assert page.locator("#rich-markdown-source").input_value()==source
        assert region.locator("td").all_inner_texts()==["p", "圧力", *values]
        expect(drawing).to_have_attribute("data-figure-spacing", "wide")
        assert drawing.locator("svg").first.get_attribute("viewBox")==svg
        settings.locator(":scope > summary").click()
        switches.locator(":scope > summary").click()
        si.check()
        expect(notes.first).to_be_visible()
        assert "si" not in (frame.locator("html").get_attribute("data-ui-off") or "").split()
        assert notes.all_text_contents() == note_text
        assert first_cell.evaluate("e=>e.isConnected")
        assert page.locator("#rich-markdown-source").input_value()==source



def _recognize_synthetic_japanese_line(page, panel, requests):
    """An explicit synthetic stroke, never personal handwriting. The provider runs the real local model."""
    source = panel.locator('[data-hand-target] button[data-start="1"]')
    expect(source).to_have_text("同")
    source.click()
    pad = panel.locator("[data-hand-pad]")
    pad.scroll_into_view_if_needed()
    box = pad.bounding_box()
    y = box["y"] + box["height"] * .47
    page.mouse.move(box["x"] + box["width"] * .13, y)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * .48, y, steps=15)
    page.mouse.up()
    assert not any("kana-power-single/" in url for url in requests)
    panel.locator("[data-hand-read]").click()
    expect(panel.locator("[data-hand-draft]")).to_have_value("一", timeout=20000)
    assert any("kana-power-single/" in url for url in requests)


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the pinned local Japanese handwriting model")
@pytest.mark.parametrize("width", [320, 1280])
def test_workbench_japanese_handwriting_updates_only_selected_text(staged_chromium, width):
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: requests.append(req.url))
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
        studio = _studio(page, origin, "slide-studio")
        studio.wait_for_function("() => !!window.IronmateSlideStudio")
        field = studio.locator("#slides-edit")
        for _ in range(2):
            studio.evaluate("window.IronmateSlideStudio.act('text')")
            expect(field).to_be_visible()
            field.fill("甲同乙")
        studio.locator("#slides-hand-open").click()
        expect(field).to_be_visible()
        panel = studio.locator("[data-handwriting-panel]")
        expect(panel).to_be_visible()
        assert not any("kana-power-single/" in url for url in requests)
        _recognize_synthetic_japanese_line(page, panel, requests)
        expect(field).to_have_value("甲同乙")
        panel.locator("[data-hand-confirm]").click()
        expect(field).to_have_value("甲一乙")
        expect(field).to_be_visible()
        panel.locator("[data-hand-close]").click()
        expect(field).to_be_visible()
        studio.evaluate("window.IronmateSlideStudio.act('clock')")
        expect(studio.locator("#slides-hand-open")).to_be_hidden()
        studio.evaluate("window.IronmateSlideStudio.act('edit')")
        expect(field).to_be_visible()
        expect(studio.locator("#slides-hand-open")).to_be_hidden()
        assert studio.evaluate("window.IronmateSlideStudio.deck.slides.flatMap(s=>s.layers.filter(l=>l.kind==='text').map(l=>l.text))") == ["甲同乙", "甲一乙"]
        assert not errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the pinned local Japanese handwriting model")
@pytest.mark.parametrize("width", [320, 1280])
def test_slide_tab_discards_unconfirmed_japanese(staged_chromium, width):
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: requests.append(req.url))
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
        studio = _studio(page, origin, "slide-studio")
        studio.wait_for_function("() => !!window.IronmateSlideStudio")
        studio.evaluate("IronmateSlideStudio.act('text')")
        field = studio.locator("#slides-edit")
        field.fill("甲同乙")
        studio.locator("#slides-hand-open").click()
        panel = studio.locator("[data-handwriting-panel]")
        _recognize_synthetic_japanese_line(page, panel, requests)
        expect(field).to_have_value("甲同乙")
        studio.locator("#slides-tab-add").click()
        assert studio.evaluate("IronmateSlideStudio.active") == 1
        expect(panel).to_have_count(0)
        assert studio.evaluate("IronmateSlideStudio.deck.slides[0].layers[0].text") == "甲同乙"
        assert studio.evaluate("IronmateSlideStudio.deck.slides[1].layers.length") == 0
        studio.locator("[data-ui-artifact-tab]").first.click()
        assert studio.evaluate("IronmateSlideStudio.active") == 0
        assert studio.evaluate("IronmateSlideStudio.deck.slides[0].layers[0].text") == "甲同乙"
        assert not errors
        assert not [url for url in requests if url.startswith(("http://", "https://")) and not url.startswith(origin + "/")]


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the pinned local Japanese handwriting model")
@pytest.mark.parametrize("width", [320, 1280])
def test_video_japanese_handwriting_only_updates_text_annotation(staged_chromium, width):
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: requests.append(req.url))
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
        assert page.goto(origin + "/tools/#motion").ok
        page.wait_for_function("uiViews.current === 'motion'")
        for _ in range(2):
            motion_tab(page, "#video-add-annotation")
            page.locator("#video-add-annotation").click()
            row = page.locator("[data-video-track^='annotation-']").last
            row.locator("select").select_option("text")
            row.locator("textarea").fill("甲同乙")
        first, selected = page.locator("[data-video-track^='annotation-']").first, page.locator("[data-video-track^='annotation-']").last
        selected.locator("[data-video-hand-open]").click()
        panel = selected.locator("[data-handwriting-panel]")
        expect(panel).to_be_visible()
        _recognize_synthetic_japanese_line(page, panel, requests)
        expect(selected.locator("textarea")).to_have_value("甲同乙")
        panel.locator("[data-hand-confirm]").click()
        expect(selected.locator("textarea")).to_have_value("甲一乙")
        expect(first.locator("textarea")).to_have_value("甲同乙")
        selected.locator("select").select_option("box")
        expect(panel).to_have_count(0)
        expect(selected.locator("[data-video-hand-open]")).to_be_hidden()
        expect(first.locator("textarea")).to_have_value("甲同乙")
        assert not errors

@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the licensed local voices and canonical waveform worker")
@pytest.mark.parametrize("width", [320, 1280])
def test_video_common_voice_assets_restore_without_resynthesis(staged_chromium, request, width):
    """Real licensed local voices and the canonical TalkCompress worker; a plan stores only voice ids."""
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 960}, accept_downloads=True) as context:
        page = context.new_page()
        fetched, errors = [], []
        page.on("request", lambda sent: fetched.append(sent.url))
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script("""(() => {
          window.voiceCalls={packed:0,restored:0,rates:[],streams:[],closed:0};window.voiceSources=[];window.voicePackInputs=[];
          const close=AudioContext.prototype.close;
          AudioContext.prototype.close=function(...args){voiceCalls.closed++;return close.apply(this,args);};
          const post=Worker.prototype.postMessage;
          Worker.prototype.postMessage=function(message,...args){
            const spelling=JSON.stringify(message);
            if(message?.[1]==="invoke_json"&&message?.[2]?.[0]==="talkcompress"&&message[2][1]==="pack_waveform_json"){
              voiceCalls.packed++;voicePackInputs.push(JSON.parse(message[2][2]).args[0]);
            }
            if(spelling?.includes('restore_waveform_json')&&!spelling.includes('pack_waveform_json'))voiceCalls.restored++;
            return post.call(this,message,...args);
          };
          const start=AudioBufferSourceNode.prototype.start;
          AudioBufferSourceNode.prototype.start=function(...args){
            if(this.buffer){voiceCalls.rates.push(this.playbackRate.value);voiceSources.push(this);}
            return start.apply(this,args);
          };
          const Native=window.MediaRecorder;
          window.MediaRecorder=class extends Native {
            constructor(stream,options){super(stream,options);voiceCalls.streams.push(stream.getTracks().map(t=>t.kind).sort());}
          };
        })()""")
        page.goto(origin + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        main = page.locator("[data-video-track='speech'] select[data-video-voice]")
        motion_tab(page, "#video-speech")
        expect(main.locator("option")).to_have_count(5)
        assert main.locator("option").evaluate_all("els=>els.map(el=>el.value)") == [
            "openjtalk:mei_normal", "mame:mio", "mame:yamato", "mame:heart", "mame:michael"]
        expect(main).to_have_value("openjtalk:mei_normal")
        main.select_option("mame:mio")
        page.locator("#video-speech").fill("Hello.|1000")
        motion_tab(page, "#video-add-speech")
        page.locator("#video-add-speech").click()
        extra = page.locator("[data-video-track='narration-1']")
        extra.locator("select[data-video-voice]").select_option("mame:yamato")
        extra.locator("textarea").fill("Hello.|1000")
        assert not any(re.search(r"/tools/vendor/(?:mame-tts|kome-tts|speech)/", url) for url in fetched)
        plan = saved_plan(page)
        assert {row["id"]: row["voice"] for row in plan["tracks"] if "voice" in row} == {
            "speech": "mame:mio", "narration-1": "mame:yamato"}
        assert page.evaluate("voiceCalls.packed") == 0
        assert not any(re.search(r"/tools/vendor/(?:mame-tts|kome-tts|speech)/", url) for url in fetched)
        page.locator("#video-open-plan").set_input_files({
            "name": "voice-plan.json", "mimeType": "application/json", "buffer": json.dumps(plan).encode()})
        expect(page.locator("#video-status")).to_contain_text("計画の読み上げを復元しました")
        expect(main).to_have_value("mame:mio")
        expect(extra.locator("select[data-video-voice]")).to_have_value("mame:yamato")
        bad = {**plan, "tracks": [{**row, "voice": "unknown:removed"} if row.get("id") == "speech" else row
                                     for row in plan["tracks"]]}
        page.locator("#video-open-plan").set_input_files({
            "name": "unknown-voice.json", "mimeType": "application/json", "buffer": json.dumps(bad).encode()})
        expect(page.locator("#video-status")).to_contain_text("計画（TOON・JSON）を読めませんでした")
        expect(main).to_have_value("mame:mio")
        expect(extra.locator("select[data-video-voice]")).to_have_value("mame:yamato")
        page.locator("#video-play").click()
        page.wait_for_function("voiceCalls.rates.length===2", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        assert page.evaluate("voiceCalls")["packed"] == 2
        assert page.evaluate("new Set(voicePackInputs).size") == 2
        assert page.evaluate("voiceCalls")["restored"] == 2
        assert page.evaluate("voiceCalls.rates") == [1, 1]
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current==='home'")
        page.wait_for_function("voiceCalls.closed>=1")
        assert page.evaluate("voiceSources.every(source=>source.onended===null)")
        assert page.evaluate("voiceCalls.rates.length") == 2
        page.evaluate("location.hash='motion'")
        page.wait_for_function("uiViews.current==='motion'")
        expect(main).to_have_value("mame:mio")
        page.locator("#video-play").click()
        page.wait_for_function("voiceCalls.rates.length===4", timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert page.evaluate("voiceCalls.packed") == 2
        assert page.evaluate("voiceCalls.restored") == 4
        page.locator("#video-stop").click()
        motion_tab(page, "#video-speech")
        page.locator("#video-speech").fill("A new original sentence for stop.|1000")
        page.locator("#video-play").click()
        expect(page.locator("#video-status")).to_contain_text("音声にしています")
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current==='home'")
        page.wait_for_function("voiceCalls.closed>=3")
        page.evaluate("location.hash='motion'")
        page.wait_for_function("uiViews.current==='motion'")
        expect(page.locator("#video-status")).to_contain_text("停止")
        assert page.evaluate("voiceCalls.rates.length") == 4
        motion_tab(page, "#video-speech")
        page.locator("#video-speech").fill("Hello.|1000")
        menu = page.locator('#tools-chrome [data-menu="save"]')
        if menu.get_attribute("open") is None:
            menu.locator(":scope > summary").click()
        with page.expect_download(timeout=60000) as recorded:
            menu.locator("[data-chrome-io-row] button").filter(
                has_text=page.locator("#video-export").get_attribute("data-chrome-io")).click()
            page.wait_for_function("voiceCalls.rates.length===6", timeout=WARM_PYODIDE_TIMEOUT_MS)
            page.evaluate("location.hash='home'")
        assert recorded.value.suggested_filename == "video-kobo.webm"
        assert Path(recorded.value.path()).read_bytes()[:4] == b"\x1aE\xdf\xa3"
        # An already-started aborted third-voice pack may complete; the original
        # two cached voices still must not be synthesized again by export.
        assert page.evaluate("voicePackInputs.slice(2).every(raw=>!voicePackInputs.slice(0,2).includes(raw))")
        assert page.evaluate("voiceCalls.restored") == 6
        assert page.evaluate("voiceCalls.rates") == [1] * 6
        assert page.evaluate("voiceCalls.streams") == [["audio", "video"]]
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")

@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with the canonical waveform codec")
@pytest.mark.parametrize("width,theme", [(320,"modern"),(320,"github-like"),(1280,"modern"),(1280,"github-like")])
def test_video_common_voice_assets_restore_without_resynthesis_imported_wav(staged_chromium, width, theme):
    """Original synthetic WAV bytes are kept only as a smaller verified asset; raw fallback is unchanged."""
    import base64
    import hashlib
    import io
    import wave
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(b"".join(struct.pack("<h", ((i % 40) - 20) * 300) for i in range(16000)))
    original = out.getvalue()
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": width, "height": 960}) as context:
        page = context.new_page()
        errors, external_posts = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda sent: external_posts.append(sent.url) if sent.method != "GET" and not sent.url.startswith(origin + "/") else None)
        page.add_init_script("""(() => {
          window.wavObs={packed:[],decoded:[],restore:0,starts:[],urls:[],revoked:[],cancelledReply:0};window.wavSources=[];
          window.holdRestore=false;window.releaseRestore=null;
          const post=Worker.prototype.postMessage;
          Worker.prototype.postMessage=function(m,...args){
            if(m?.[1]==='invoke_json'&&m?.[2]?.[0]==='talkcompress'){
              if(m[2][1]==='pack_waveform_json')wavObs.packed.push(JSON.parse(m[2][2]).args[0]);
              if(m[2][1]==='restore_waveform_json'){
                wavObs.restore++;
                if(holdRestore){holdRestore=false;const id=m[0],watch=e=>{if(e.data?.[0]===id){this.removeEventListener("message",watch);wavObs.cancelledReply++}};this.addEventListener("message",watch);releaseRestore=()=>{releaseRestore=null;return post.call(this,m,...args)};return}
              }
            }return post.call(this,m,...args)
          };
          const decode=AudioContext.prototype.decodeAudioData;
          AudioContext.prototype.decodeAudioData=function(bytes,...args){
            let s='';const view=new Uint8Array(bytes);for(let i=0;i<view.length;i+=16384)s+=String.fromCharCode(...view.slice(i,i+16384));
            wavObs.decoded.push(btoa(s));return decode.call(this,bytes,...args)
          };
          const start=AudioBufferSourceNode.prototype.start;
          AudioBufferSourceNode.prototype.start=function(...args){
            if(this.buffer){wavObs.starts.push([args[0],this.playbackRate.value]);wavSources.push(this)}
            return start.apply(this,args)
          };
          const make=URL.createObjectURL,revoke=URL.revokeObjectURL;
          URL.createObjectURL=function(blob){const url=make.call(this,blob);if(blob.type==='audio/wav')wavObs.urls.push(url);return url};
          URL.revokeObjectURL=function(url){if(wavObs.urls.includes(url))wavObs.revoked.push(url);return revoke.call(this,url)};
        })()""")
        page.goto(origin + "/tools/#motion")
        page.wait_for_function("uiViews.current === 'motion'")
        page.locator('[data-ui-theme-switch]').first.evaluate("(s,v)=>{s.value=v;s.dispatchEvent(new Event('change'))}", theme)
        motion_tab(page, "#video-speech")
        page.locator("#video-speech").fill("")
        audio = page.locator("#video-sfx-files")
        audio.set_input_files([{"name": name, "mimeType": "audio/wav", "buffer": original} for name in ("one.wav", "later.wav")])
        rows = page.locator("#video-sfx-list li")
        expect(rows).to_have_count(2, timeout=PYODIDE_BOOT_TIMEOUT_MS)
        rows.nth(1).locator("input[type=number]").fill("5")
        expected = hashlib.sha256(original).hexdigest()
        obs = page.evaluate("wavObs")
        assert len(obs["packed"]) == 2 and all(hashlib.sha256(base64.b64decode(raw)).hexdigest() == expected for raw in obs["packed"])
        assert obs["restore"] == 0 and not obs["decoded"] and not obs["starts"]
        assert len(obs["urls"]) == 2 and set(obs["urls"]) == set(obs["revoked"])
        page.locator("#video-play").click()
        page.wait_for_function("wavObs.starts.length === 1", timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert page.evaluate("wavObs.restore") == 1  # the clip at 5 s is outside the initial horizon
        assert page.evaluate("wavObs.starts[0][1]") == 1
        assert hashlib.sha256(base64.b64decode(page.evaluate("wavObs.decoded[0]"))).hexdigest() == expected
        page.locator("#video-stop").click()
        assert page.evaluate("wavSources.every(source=>source.onended===null)")
        page.evaluate("holdRestore=true")
        page.locator("#video-play").click()
        page.wait_for_function("releaseRestore !== null", timeout=WARM_PYODIDE_TIMEOUT_MS)
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current==='home'")
        page.evaluate("releaseRestore()")
        page.evaluate("location.hash='motion'")
        page.wait_for_function("uiViews.current==='motion'")
        page.wait_for_function("wavObs.cancelledReply===1", timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert page.evaluate("wavObs.starts.length") == 1
        assert len(page.evaluate("wavObs.packed")) == 2
        # A malformed WAV keeps the existing raw file path; no codec call for an invalid header.
        audio.set_input_files({"name":"bad.wav","mimeType":"audio/wav","buffer":b"invalid"})
        expect(rows).to_have_count(3)
        assert page.evaluate("wavObs.packed.length") == 2
        rows.nth(2).locator("button").click()
        # A tiny valid WAV cannot be smaller than the canonical receipt; keep it raw without starting the codec.
        tiny = io.BytesIO()
        with wave.open(tiny, "wb") as wav:
            wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            wav.writeframes(bytes(8))
        audio.set_input_files({"name":"tiny.wav","mimeType":"audio/wav","buffer":tiny.getvalue()})
        expect(rows).to_have_count(3)
        assert page.evaluate("wavObs.packed.length") == 2
        rows.nth(2).locator("button").click()
        assert not errors and not external_posts
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact with the licensed Tone.js build")
@pytest.mark.parametrize("width", [320, 1280])
def test_tone_composer_vocal_wav_restores_selected_pad_on_one_audio_clock(staged_chromium, width):
    """Synthetic diagnostic WAVs, not a copyrighted recording or microphone: original bytes stay encoded."""
    import hashlib
    import io
    import wave
    def waveform(frames, amplitude):
        out = io.BytesIO()
        with wave.open(out, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(24000)
            wav.writeframes(b"".join(struct.pack("<h", ((i % 24) - 12) * amplitude) for i in range(frames)))
        return out.getvalue()
    originals = [waveform(9631, 400), waveform(9643, 500)]
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        failures, external_posts = [], []
        page.on("pageerror", lambda error: failures.append(str(error)))
        page.on("request", lambda sent: external_posts.append(sent.url) if sent.method != "GET" and not sent.url.startswith(origin + "/") else None)
        page.add_init_script("""(() => {
          window.vocalObs={pack:0,restore:0,decode:0,legacyDecode:0,mic:0,starts:[],others:[],synth:[],planCalls:0,planReplies:0,dispatches:0};
          window.holdNextPlan=false;window.releaseHeldPlan=null;
          document.addEventListener("studio-audio-play",()=>vocalObs.dispatches++);
          const contexts=new WeakMap();let serial=0;
          const id=c=>{if(!contexts.has(c))contexts.set(c,++serial);return contexts.get(c)};
          Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{vocalObs.mic++;throw Error('unexpected microphone')}});
          const legacy=AudioContext.prototype.decodeAudioData;
          AudioContext.prototype.decodeAudioData=function(...args){vocalObs.legacyDecode++;return legacy.apply(this,args)};
          const decode=OfflineAudioContext.prototype.decodeAudioData;
          OfflineAudioContext.prototype.decodeAudioData=function(...args){vocalObs.decode++;return decode.apply(this,args)};
          const post=Worker.prototype.postMessage;Worker.prototype.postMessage=function(m,...args){
            if(m?.[1]==='invoke_json'&&m?.[2]?.[0]==='song_toon'&&m[2][1]==='track_plan'){
              vocalObs.planCalls++;
              if(holdNextPlan){
                holdNextPlan=false;const id=m[0],watch=e=>{if(e.data?.[0]===id){this.removeEventListener('message',watch);vocalObs.planReplies++}};
                this.addEventListener('message',watch);
                window.releaseHeldPlan=()=>{window.releaseHeldPlan=null;return post.call(this,m,...args)};return
              }
            }
            if(m?.[1]==='invoke_json'&&m?.[2]?.[0]==='talkcompress'){
              if(m[2][1]==='pack_waveform_json')vocalObs.pack++;
              if(m[2][1]==='restore_waveform_json')vocalObs.restore++;
            }return post.call(this,m,...args)
          };
          const start=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(...args){
            if([9631,9643].includes(this.buffer?.length))vocalObs.starts.push({frames:this.buffer.length,rate:this.playbackRate.value,when:args[0],ctx:id(this.context)});
            else if(this.buffer?.length)vocalObs.others.push({when:args[0],ctx:id(this.context)});
            return start.apply(this,args)
          };
        })()""")
        page.goto(origin + "/tools/#listen-compose")
        page.wait_for_function("uiViews.current === 'listen-compose'")
        editor = page.locator("#listen-compose [data-music-editor]")
        pads = editor.locator("#song-pads")
        def open_pads():
            if pads.get_attribute("open") is None:
                pads.locator("> summary").click()
        open_pads()
        select, upload, pitch, status = [pads.locator(name) for name in
            ("#song-pad", "#song-vocal-import", "#song-vocal-pitch", "#song-pad-status")]
        expect(select.locator("option").nth(2)).to_be_attached()
        # Both actual themes use the same existing controls and no additional document scroll.
        for theme in ("github-like", "modern"):
            page.locator('[data-ui-theme-switch]').first.evaluate("(s,v)=>{s.value=v;s.dispatchEvent(new Event('change'))}", theme)
            assert page.evaluate("localStorage.getItem('pswb-theme')")==theme
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            expect(pitch).to_be_visible()
        chosen = []
        for index, raw in enumerate(originals, 1):
            select.select_option(index=index)
            chosen.append(select.input_value())
            upload.set_input_files({"name": "diagnostic.wav", "mimeType": "audio/wav", "buffer": raw})
            expect(status).to_contain_text("原本", timeout=PYODIDE_BOOT_TIMEOUT_MS)
            expect(pitch).to_be_enabled()
            expect(pitch).not_to_be_checked()
        assert page.evaluate("[vocalObs.pack,vocalObs.restore,vocalObs.decode,vocalObs.mic]") == [2, 0, 0, 0]
        held = page.evaluate("""() => new Promise((resolve,reject)=>{
          const req=indexedDB.open('portfolio-song-pads',1);req.onerror=()=>reject(req.error);
          req.onsuccess=()=>{const db=req.result,all=db.transaction('samples').objectStore('samples').getAll();
            all.onsuccess=()=>{resolve(all.result.map(x=>({
              sha:x.sourceSha256,source:x.sourceBytes,stored:x.storedBytes,pitch:x.pitch,raw:!!x.wav,
              typed:Object.values(x.storage.objects).every(o=>o.body instanceof Uint8Array)})));db.close()}
          }
        })""")
        assert {row["sha"] for row in held} == {hashlib.sha256(raw).hexdigest() for raw in originals}
        assert all(not row["raw"] and not row["pitch"] and row["typed"] and row["stored"] < row["source"] for row in held)
        # Malformed persisted vocal must not fall through to the legacy raw instrument path,
        # and a forged logical size never gets a budget bypass.
        page.evaluate("""raw=>new Promise((resolve,reject)=>{
          const q=indexedDB.open('portfolio-song-pads',1);q.onsuccess=()=>{
            const db=q.result,tx=db.transaction('samples','readwrite'),store=tx.objectStore('samples'),get=store.getAll();
            get.onsuccess=()=>{const row=get.result[0];
              store.put({...row,sourceSha256:'bad',wav:new Uint8Array(raw).buffer},3);
              store.put({...row,storedBytes:1},4)};
            tx.oncomplete=()=>{db.close();resolve()};tx.onerror=()=>reject(tx.error)
          }
        })""", list(originals[0]))
        page.reload()
        page.wait_for_function("uiViews.current === 'listen-compose'")
        open_pads()
        expect(select.locator("option").filter(has_text="ボーカル")).to_have_count(2)
        assert page.evaluate("[vocalObs.restore,vocalObs.decode,vocalObs.legacyDecode]") == [0, 0, 0]
        assert not select.locator('option[value="3"],option[value="4"]').evaluate_all(
            'els=>els.some(el=>el.text.includes("録音")||el.text.includes("ボーカル"))')
        select.select_option(chosen[0])
        expect(pitch).not_to_be_checked()
        pads.locator("#song-pad-preview").click()
        page.wait_for_function("vocalObs.starts.length===1", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        assert page.evaluate("[vocalObs.starts[0].rate,vocalObs.restore,vocalObs.decode]") == [1, 1, 1]
        upload.set_input_files({"name": "bad.wav", "mimeType": "audio/wav", "buffer": b"not an integer PCM WAV"})
        expect(status).to_contain_text("元のパッドは保持")
        expect(pitch).not_to_be_checked()
        pitch.check()
        expect(pitch).to_be_enabled()
        assert page.evaluate("vocalObs.starts.length") == 1
        pads.locator("#song-pad-assign").click()
        if editor.locator("#song-keys-fold").get_attribute("open") is None:
            editor.locator("#song-keys-fold > summary").click()
        editor.locator('#song-keys button[data-note="G"]').click()
        page.wait_for_function("vocalObs.starts.length===2", timeout=WARM_PYODIDE_TIMEOUT_MS)
        rates = page.evaluate("vocalObs.starts.map(row=>row.rate)")
        assert rates[0] == 1 and rates[1] != 1
        open_pads()
        pitch.uncheck()
        expect(pitch).to_be_enabled()
        # Real Tone instruments and the original waveform use one native AudioContext.
        # Tone's rawContext is a standardized-audio-context wrapper, so compare the
        # underlying AudioNodes themselves, together with exact scheduled offsets.
        page.evaluate("""async()=>{
          const tone=await import('/tools/vendor/tone-studio.min.js');
          for(const C of [tone.Synth,tone.Sampler])if(C?.prototype?.triggerAttackRelease){
            const before=C.prototype.triggerAttackRelease;
            C.prototype.triggerAttackRelease=function(note,duration,time,...args){
              vocalObs.synth.push({note,duration,time});return before.call(this,note,duration,time,...args)
            }
          }
        }""")
        before = page.evaluate("vocalObs.others.length")
        editor.locator("#song-play").click()
        page.wait_for_function("vocalObs.starts.length>2&&vocalObs.synth.length>0", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        mixed = page.evaluate("vocalObs.starts.slice(2)")
        other = page.evaluate("n=>vocalObs.others.slice(n)", before)
        synth = page.evaluate("vocalObs.synth")
        assert all(row["rate"] == 1 and row["frames"] == 9631 for row in mixed)
        assert len({row["ctx"] for row in mixed}) == 1 and any(row["ctx"] == mixed[0]["ctx"] for row in other)
        plan = editor.locator("#song-timeline [data-track] .ui-media-clip").evaluate_all(
            "els=>els.map(e=>({track:e.closest('[data-track]').dataset.track,start:Number(e.dataset.startUs)}))")
        own = editor.locator(f'[data-song-track][data-track-pad="{chosen[0]}"]').get_attribute("data-track-id")
        sample_start = min(row["start"] for row in plan if row["track"] == own) / 1e6
        other_start = min(row["start"] for row in plan if row["track"] != own) / 1e6
        assert mixed[0]["when"] - sample_start == pytest.approx(min(row["time"] for row in synth) - other_start, abs=1e-6)
        editor.locator("#song-stop").click()
        # Hold an actual worker request, not a fabricated result; release it after leaving.
        baseline = page.evaluate("({starts:vocalObs.starts.length,dispatches:vocalObs.dispatches,plans:vocalObs.planCalls})")
        page.evaluate("holdNextPlan=true")
        editor.locator("#song-play").click()
        page.wait_for_function("releaseHeldPlan!==null")
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current==='home'")
        page.evaluate("releaseHeldPlan()")
        page.wait_for_function("vocalObs.planReplies===1", timeout=WARM_PYODIDE_TIMEOUT_MS)
        page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        assert page.evaluate("vocalObs.starts.length") == baseline["starts"]
        assert page.evaluate("vocalObs.dispatches") == baseline["dispatches"]
        assert page.evaluate("vocalObs.planCalls") == baseline["plans"] + 1
        page.evaluate("location.hash='listen-compose'")
        page.wait_for_function("uiViews.current==='listen-compose'")
        expect(editor.locator("#song-status")).to_contain_text("停止")
        assert page.evaluate("[vocalObs.pack,vocalObs.restore,vocalObs.decode,vocalObs.mic]") == [1, 3, 3, 0]
        assert not external_posts, external_posts
        assert not failures, failures
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the pinned Python runtime")
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["github-like", "terminal"])
def test_model_studio_color_number_cards_keep_handoff_private(molecule_chromium, width, theme):
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width":width,"height":848}, has_touch=width<500, is_mobile=width<500) as context:
        page = context.new_page()
        errors, posts = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda sent: posts.append(sent.url) if sent.method != "GET" and not sent.url.startswith(origin+"/") else None)
        page.add_init_script("""window.cardCameraCalls=0;
        if(navigator.mediaDevices?.getUserMedia){
          const get=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
          navigator.mediaDevices.getUserMedia=(...args)=>{cardCameraCalls++;return get(...args);};
        }""")
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        page.locator("[data-ui-theme-switch]").first.evaluate("(e,t)=>{e.value=t;e.dispatchEvent(new Event('change',{bubbles:true}));}", theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        mesh=page.locator("#model-source").input_value()
        page.locator("#model-board summary").click()
        page.locator('label[for="ui-tabs-model-board-games-1"]').click()
        panel=page.locator("#model-card-match")
        hand=panel.locator("[data-card-id]")
        control=lambda name:panel.locator("#model-card-"+name)
        click=lambda locator:locator.tap() if width<500 else locator.click()
        expect(control("mode")).to_have_value("basic")
        click(control("new"))
        expect(control("status")).to_have_text("✅ カードを更新しました。", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(control("mode")).to_be_disabled()
        expect(control("counts")).to_contain_text("1人目 5 枚、2人目 5 枚、山札 29 枚")
        expect(control("turn")).to_contain_text("1人目へ")
        expect(hand).to_have_count(0)
        expect(control("new")).to_be_disabled()
        expect(control("discard")).to_be_disabled()
        stored = page.evaluate("JSON.stringify({...localStorage})")
        turn_before, counts_before, address = control("turn").inner_text(), control("counts").inner_text(), page.url
        scene_before = workspace_record(page)
        _model_history(page, "hold")
        assert page.evaluate("JSON.stringify({...localStorage})") == stored
        page.locator("#model-add-obj").click()
        _model_history(page, "restore")
        assert workspace_record(page) == scene_before
        assert control("turn").inner_text() == turn_before and control("counts").inner_text() == counts_before
        expect(hand).to_have_count(0)
        assert page.url == address and page.evaluate("cardCameraCalls") == 0
        if width>=500: control("reveal").press("Enter")
        else: click(control("reveal"))
        expect(hand).to_have_count(5, timeout=WARM_PYODIDE_TIMEOUT_MS)
        initial=hand.evaluate_all("rows=>rows.map(row=>row.dataset.cardId)")
        for entry in hand.all():
            assert entry.inner_text().split()[0] in ("赤","青","緑","琥珀色")
        if width>=500:
            expect(hand.first).to_be_focused()
            hand.first.press("Space");expect(hand.first).to_have_attribute("aria-pressed","true")
            expect(hand.first).to_be_focused()
            hand.first.press("Enter");expect(hand.first).to_have_attribute("aria-pressed","false")
            expect(hand.first).to_be_focused()
            page.keyboard.press("Space");expect(hand.first).to_have_attribute("aria-pressed","true")
            expect(hand.first).to_be_focused()
            control("cancel").press("Enter");expect(hand.first).to_be_focused()
        else:
            click(hand.first);expect(hand.first).to_have_attribute("aria-pressed","true")
            click(control("cancel"))
        expect(panel.locator("[aria-pressed=true]")).to_have_count(0)
        expect(control("discard")).to_be_disabled()
        if width>=500: control("hide").press("Enter")
        else: click(control("hide"))
        expect(hand).to_have_count(0)
        if width>=500:
            expect(control("reveal")).to_be_focused();page.keyboard.press("Enter")
        else: click(control("reveal"))
        expect(hand).to_have_count(5, timeout=WARM_PYODIDE_TIMEOUT_MS)
        if width>=500: expect(hand.first).to_be_focused()
        assert hand.evaluate_all("rows=>rows.map(row=>row.dataset.cardId)")==initial
        playable=panel.locator("[data-card-id][data-playable=true]")
        if playable.count():
            if width>=500:
                playable.first.press("Space");expect(playable.first).to_be_focused()
                control("discard").press("Enter")
            else: click(playable.first);click(control("discard"))
            expect(control("counts")).to_contain_text("1人目 4 枚、2人目 5 枚")
        else:
            click(hand.first);expect(control("discard")).to_be_disabled()
            if width>=500: control("draw").press("Enter")
            else: click(control("draw"))
            expect(control("counts")).to_contain_text("1人目 6 枚、2人目 5 枚")
        expect(control("turn")).to_contain_text("2人目へ")
        expect(hand).to_have_count(0)
        if width>=500:
            expect(control("reveal")).to_be_focused();page.keyboard.press("Enter")
        else: click(control("reveal"))
        expect(hand).to_have_count(5,timeout=WARM_PYODIDE_TIMEOUT_MS)
        if width>=500: expect(hand.first).to_be_focused()
        second=hand.evaluate_all("rows=>rows.map(row=>row.dataset.cardId)")
        assert not set(initial)&set(second)
        if width>=500: control("draw").press("Enter")
        else: click(control("draw"))
        expect(control("counts")).to_contain_text("2人目 6 枚")
        expect(hand).to_have_count(0)
        if width>=500: expect(control("reveal")).to_be_focused()
        if width>=500:
            control("reveal").press("Enter")
            page.locator("#model-board summary").focus()
        else: click(control("reveal"))
        expect(hand.first).to_be_visible(timeout=WARM_PYODIDE_TIMEOUT_MS)
        if width>=500: expect(page.locator("#model-board summary")).to_be_focused()
        page.evaluate("location.hash='home'");page.wait_for_function("uiViews.current==='home'")
        page.evaluate("location.hash='model-studio'");page.wait_for_function("uiViews.current==='model-studio'")
        if page.locator("#model-board").get_attribute("open") is None: page.locator("#model-board summary").click()
        if not page.locator("#ui-tabs-model-board-games-1").is_checked():
            page.locator('label[for="ui-tabs-model-board-games-1"]').click()
        expect(hand).to_have_count(0)
        expect(control("turn")).to_contain_text("1人目へ")
        assert page.locator("#model-source").input_value()==mesh
        assert page.evaluate("cardCameraCalls")==0 and not errors and not posts
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the pinned Python runtime")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("theme", ["github-like", "terminal"])
def test_model_studio_board_and_card_shared_tabs_pause_and_conceal(molecule_chromium, width, theme):
    """Native shared tabs keep board clock and private hand independent; changing tabs performs no game action."""
    from ironlib.json_structure import parse_toon
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width":width,"height":848}, has_touch=width<500,
                                       is_mobile=width<500, accept_downloads=True) as context:
        page = context.new_page()
        errors, posts = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda sent: posts.append(sent.url) if sent.method!="GET" and not sent.url.startswith(origin+"/") else None)
        page.add_init_script("""window.tabCameraCalls=0;
          if(navigator.mediaDevices?.getUserMedia){
            const get=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
            navigator.mediaDevices.getUserMedia=(...args)=>{tabCameraCalls++;return get(...args);};
          }
          window.tabWorkerTest={hold:false};
          const post=Worker.prototype.postMessage;
          Worker.prototype.postMessage=function(message,...args){
            if(tabWorkerTest.hold&&Array.isArray(message)&&message[1]==="invoke_json"&&message[2]?.[0]==="board_studio"&&message[2]?.[1]==="act"){
              tabWorkerTest.hold=false;tabWorkerTest.release=()=>post.call(this,message,...args);return;
            }
            return post.call(this,message,...args);
          };""")
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        page.locator("[data-ui-theme-switch]").first.evaluate("(e,t)=>{e.value=t;e.dispatchEvent(new Event('change',{bubbles:true}));}", theme)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        mesh = page.locator("#model-source").input_value()
        page.locator("#model-board summary").click()
        board=lambda name:page.locator("#model-board-"+name)
        card=lambda name:page.locator("#model-card-"+name)
        inputs=[page.locator("#ui-tabs-model-board-games-"+str(i)) for i in range(2)]
        hand=card("hand").locator("[data-card-id]")
        def tab(index):
            if width<500:
                page.locator(f'label[for="ui-tabs-model-board-games-{index}"]').tap()
            else:
                inputs[1-index].focus()
                inputs[1-index].press("ArrowRight" if index==1 else "ArrowLeft")
            expect(inputs[index]).to_be_checked()
            expect(page.locator("#model-card-match" if index==1 else "#model-board-match")).to_be_visible()
            expect(page.locator("#model-board-match" if index==1 else "#model-card-match")).to_be_hidden()
        expect(inputs[0]).to_be_checked()
        expect(card("new")).to_be_disabled()
        initial=json.loads(page.locator("[data-board-config]").text_content())["initial"]
        # Explicit save warms the same board worker before starting the deterministic clock.
        with page.expect_download(timeout=PYODIDE_BOOT_TIMEOUT_MS) as init_dl:
            board("save").click()
        assert parse_toon(Path(init_dl.value.path()).read_text())==initial
        board("clock-minutes").fill("1")
        page.clock.install()
        board("clock-start").click()
        page.clock.run_for(1300)
        expect(board("white-time")).to_have_text("0:59")
        board("from").select_option("white-6-0")
        board("to").select_option("5,0")
        page.evaluate("tabWorkerTest.hold=true")
        board("move").click()
        page.wait_for_function("typeof tabWorkerTest.release==='function'", timeout=WARM_PYODIDE_TIMEOUT_MS)
        tab(1)
        expect(board("clock-start")).to_be_disabled()
        expect(board("from")).to_have_value("")
        frozen=board("white-time").inner_text()
        page.clock.run_for(5000)
        page.evaluate("tabWorkerTest.release()")
        expect(board("white-time")).to_have_text(frozen)
        expect(board("clock-status")).to_contain_text("時計は停止中")
        expect(hand).to_have_count(0)
        card("new").click()
        expect(card("counts")).to_contain_text("1人目 5 枚、2人目 5 枚", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        card("reveal").click()
        expect(hand).to_have_count(5, timeout=WARM_PYODIDE_TIMEOUT_MS)
        ids=hand.evaluate_all("rows=>rows.map(row=>row.dataset.cardId)")
        counts,turn=card("counts").inner_text(),card("turn").inner_text()
        hand.first.click()
        expect(hand.first).to_have_attribute("aria-pressed","true")
        board("clock-start").dispatch_event("click")
        expect(board("white-time")).to_have_text(frozen)
        tab(0)
        expect(hand).to_have_count(0)
        expect(card("reveal")).to_be_disabled()
        card("reveal").dispatch_event("click")
        expect(hand).to_have_count(0)
        expect(board("clock-status")).to_contain_text("時計は停止中")
        expect(board("turn")).to_be_disabled()
        expect(board("white-time")).to_have_text(frozen)
        with page.expect_download(timeout=PYODIDE_BOOT_TIMEOUT_MS) as dl:
            board("save").click()
        saved=parse_toon(Path(dl.value.path()).read_text())
        assert saved["board"]==initial["board"] and saved["turn"]=="white" and saved["clock"]["white_ms"]<60000
        assert saved["clock"]["black_ms"]==60000 and "ended" not in saved
        page.clock.run_for(5000)
        expect(board("white-time")).to_have_text(frozen)
        tab(1)
        expect(hand).to_have_count(0)
        expect(card("counts")).to_have_text(counts)
        expect(card("turn")).to_contain_text("1人目へ")
        card("reveal").click()
        expect(hand).to_have_count(5, timeout=PYODIDE_BOOT_TIMEOUT_MS)
        assert hand.evaluate_all("rows=>rows.map(row=>row.dataset.cardId)")==ids
        expect(card("turn")).to_have_text(turn)
        expect(card("hand").locator("[aria-pressed=true]")).to_have_count(0)
        assert page.locator("#model-source").input_value()==mesh
        assert page.evaluate("tabCameraCalls")==0 and not posts and not errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the pinned Python runtime")
@pytest.mark.parametrize("width", [390, 1280])
def test_model_studio_optional_action_cards_choose_wild_explicitly(molecule_chromium, width):
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width":width,"height":848}, has_touch=width<500, is_mobile=width<500) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        page.locator("#model-board summary").click()
        page.locator('label[for="ui-tabs-model-board-games-1"]').click()
        panel = page.locator("#model-card-match")
        control=lambda key:panel.locator("#model-card-"+key)
        hand=control("hand").locator("[data-card-id]")
        click=lambda loc:loc.tap() if width<500 else loc.press("Enter")
        expect(control("mode")).to_have_value("basic")
        control("mode").select_option("actions")
        click(control("new"))
        expect(control("counts")).to_contain_text("1人目 5 枚、2人目 5 枚、山札 45 枚", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(control("mode")).to_be_disabled()
        expect(hand).to_have_count(0)
        click(control("reveal"))
        expect(hand).to_have_count(5, timeout=WARM_PYODIDE_TIMEOUT_MS)
        # Numeric start, four wilds in a finite local deck: drawing every turn
        # must expose at least one wild without depending on random initial hands.
        wild=panel.locator("[data-card-action=wild]")
        for _ in range(46):
            if wild.count(): break
            before=control("counts").inner_text()
            click(control("draw"))
            expect(control("counts")).not_to_have_text(before, timeout=WARM_PYODIDE_TIMEOUT_MS)
            expect(hand).to_have_count(0)
            click(control("reveal"))
            expect(hand.first).to_be_visible(timeout=WARM_PYODIDE_TIMEOUT_MS)
        else: pytest.fail("finite action deck did not expose a wild")
        card_id=wild.first.get_attribute("data-card-id")
        current=hand.evaluate_all("rows=>rows.map(row=>row.dataset.cardId)")
        turn=control("turn").inner_text()
        if width>=500:
            wild.first.press("Space");expect(wild.first).to_be_focused()
        else: wild.first.tap()
        expect(wild.first).to_have_attribute("aria-pressed","true")
        expect(control("color-label")).to_be_visible()
        expect(control("color")).to_have_value("")
        expect(control("discard")).to_be_disabled()
        control("color").select_option("blue")
        expect(control("discard")).to_be_enabled()
        click(control("cancel"))
        if width>=500: expect(panel.locator(f'[data-card-id="{card_id}"]')).to_be_focused()
        expect(control("color-label")).to_be_hidden()
        expect(control("color")).to_have_value("")
        expect(control("discard")).to_be_disabled()
        click(panel.locator(f'[data-card-id="{card_id}"]'))
        expect(control("color")).to_have_value("")
        control("color").select_option("green")
        click(control("hide"))
        expect(hand).to_have_count(0)
        expect(control("color-label")).to_be_hidden()
        click(control("reveal"))
        expect(hand.first).to_be_visible(timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert hand.evaluate_all("rows=>rows.map(row=>row.dataset.cardId)")==current
        assert control("turn").inner_text()==turn
        click(panel.locator(f'[data-card-id="{card_id}"]'))
        expect(control("color")).to_have_value("")
        control("color").select_option("amber")
        click(control("discard"))
        expect(control("top")).to_contain_text("ワイルド", timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(control("top")).to_contain_text("指定色：琥珀色")
        expect(hand).to_have_count(0)
        expect(control("color-label")).to_be_hidden()
        if width>=500: expect(control("reveal")).to_be_focused()
        click(control("reveal"))
        expect(hand.first).to_be_visible(timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert not set(current)&set(hand.evaluate_all("rows=>rows.map(row=>row.dataset.cardId)"))
        assert all(row["playable"]==("true" if row.get("color")=="amber" or row.get("action")=="wild" else "false")
                   for row in hand.evaluate_all("rows=>rows.map(row=>({playable:row.dataset.playable,color:row.dataset.cardColor,action:row.dataset.cardAction}))"))
        assert not errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the pinned Python runtime")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("theme", ["github-like", "terminal"])
def test_model_studio_manual_board_uses_provider_and_keeps_mesh(molecule_chromium, width, theme):
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 848},
                                       has_touch=width < 500, is_mobile=width < 500, accept_downloads=True) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        settings.locator("> summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator("> summary").click()
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        mesh = page.locator("#model-source").input_value()
        pose = page.locator("#model-pose-summary").inner_text()
        page.locator("#model-board summary").click()
        board = page.locator("#model-board-view")
        status = page.locator("#model-board-status")
        turn = page.locator("#model-board-turn")
        cell = lambda r,c: board.locator(f'rect[data-grid-row="{r}"][data-grid-column="{c}"]')
        click = lambda r,c: cell(r,c).tap() if width < 500 else cell(r,c).click()
        expect(board.locator("rect")).to_have_count(64)
        expect(board.locator("text[data-grid-cell-glyph]")).to_have_count(32)
        click(6,0); click(4,0)
        expect(status).to_have_text("✅ 盤面を更新しました。", timeout=180000)
        expect(cell(4,0)).to_have_attribute("data-grid-value", "7")
        expect(turn).to_contain_text("白の手番")
        click(4,0); click(1,0)
        expect(status).to_contain_text("駒があります")
        page.locator("#model-board-move").click()
        expect(status).to_contain_text("元の配置は維持", timeout=30000)
        expect(board.locator("text[data-grid-cell-glyph]")).to_have_count(32)
        page.locator("#model-board-replace").click()
        expect(status).to_have_text("✅ 盤面を更新しました。")
        expect(board.locator("text[data-grid-cell-glyph]")).to_have_count(31)
        if width < 500:
            turn.tap()
        else:
            turn.focus(); page.keyboard.press("Space")
        expect(turn).to_contain_text("黒の手番")
        if width == 1280:
            origin_pick = page.locator("#model-board-from")
            origin_pick.focus(); origin_pick.press("Home"); origin_pick.press("ArrowDown")
            expect(origin_pick).to_have_value("black-0-0")
            target_pick = page.locator("#model-board-to")
            target_pick.focus(); target_pick.press("Home"); target_pick.press("ArrowDown")
            expect(target_pick).to_have_value("0,1")
            page.locator("#model-board-swap").focus(); page.keyboard.press("Enter")
            expect(status).to_have_text("✅ 盤面を更新しました。")
            expect(cell(0,1)).to_have_attribute("data-grid-value", "8")
        with page.expect_download() as download:
            page.locator("#model-board-save").click()
        saved = Path(download.value.path()).read_bytes()
        assert b'turn: black' in saved
        turn.click(); expect(turn).to_contain_text("白の手番")
        file_open = page.locator("#model-board-open")
        with page.expect_file_chooser() as chooser:
            if width < 500:
                file_open.tap()
            else:
                file_open.focus(); page.keyboard.press("Enter")
        chooser.value.set_files({"name":"board.toon","mimeType":"text/plain","buffer":saved})
        expect(turn).to_contain_text("黒の手番", timeout=30000)
        page.locator("#model-board-file").set_input_files({"name":"bad.toon","mimeType":"text/plain","buffer":b'schema: invalid'})
        expect(status).to_contain_text("元の配置は維持")
        expect(board.locator("text[data-grid-cell-glyph]")).to_have_count(31)
        page.locator("#model-board-cancel").click()
        page.locator("#model-board-file").set_input_files({"name":"bad-encoding.toon","mimeType":"text/plain","buffer":b"\xff"})
        expect(status).to_contain_text("元の配置は維持")
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current==='home'")
        page.evaluate("location.hash='model-studio'")
        page.wait_for_function("uiViews.current==='model-studio'")
        expect(turn).to_contain_text("黒の手番")
        expect(board.locator("text[data-grid-cell-glyph]")).to_have_count(31)
        assert page.locator("#model-source").input_value() == mesh
        assert page.locator("#model-pose-summary").inner_text() == pose
        # The discrete manual-board/1 record is intentionally not a model-workspace/1 mesh conversion.
        # In the same host, drawing and modifying a furnished workspace cannot mutate its separate manual board.
        page.locator("#model-furnish").click()
        expect(page.locator("#model-status")).to_contain_text("家具を並べました")
        free_room=workspace_record(page)
        assert free_room["schema"]=="model-workspace/1" and len(free_room["objects"])==8
        page.locator("#model-grid").click()
        gridded={**free_room,"grid":True}
        assert workspace_record(page)==gridded
        click(6,1); click(4,1)
        # Leaving and returning above closes the old worker; its first move can boot Pyodide again.
        expect(status).to_have_text("✅ 盤面を更新しました。", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(cell(4,1)).to_have_attribute("data-grid-value","7")
        assert workspace_record(page)==gridded
        with page.expect_download() as board_before:
            page.locator("#model-board-save").click()
        before_grid_change=Path(board_before.value.path()).read_bytes()
        assert b"schema: manual-board/1" in before_grid_change
        _model_history(page, "hold")
        _model_history(page, "undo")
        assert workspace_record(page) == free_room
        _model_history(page, "redo")
        assert workspace_record(page) == gridded
        _model_history(page, "restore")
        assert workspace_record(page) == gridded
        with page.expect_download() as board_shared_history:
            page.locator("#model-board-save").click()
        assert Path(board_shared_history.value.path()).read_bytes() == before_grid_change
        page.locator("#model-grid").click()
        assert workspace_record(page)==free_room
        with page.expect_download() as board_after:
            page.locator("#model-board-save").click()
        assert Path(board_after.value.path()).read_bytes()==before_grid_change
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert not errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the pinned Python runtime")
@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("theme", ["github-like", "terminal"])
def test_model_studio_manual_board_uses_provider_and_keeps_mesh_timed(molecule_chromium, width, theme):
    from ironlib.json_structure import parse_toon
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 848},
                                       has_touch=width < 500, is_mobile=width < 500, accept_downloads=True) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        settings = page.locator('.ui-chrome [data-menu="settings"]')
        settings.locator("> summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator("> summary").click()
        page.locator("#model-board summary").click()
        field = lambda name: page.locator("#model-board-"+name)
        mesh = page.locator("#model-source").input_value()
        board_projection = lambda: field("view").locator("svg rect, svg text").evaluate_all("nodes=>nodes.map(n=>[n.tagName,n.tagName==='text'?n.textContent:'',[...n.attributes].filter(a=>a.name!=='class').map(a=>[a.name,a.value])])")
        before = board_projection()
        initial = json.loads(page.locator("[data-board-config]").text_content())["initial"]
        expect(field("white-time")).to_have_text("—")
        expect(field("black-time")).to_have_text("—")
        field("clock-minutes").fill("1")
        # Accelerated clock drives the real common browser scheduler, not a separate board timer.
        page.clock.install()
        field("clock-start").click()
        expect(field("white-time")).to_have_text("1:00")
        page.clock.run_for(1300)
        expect(field("white-time")).to_have_text("0:59")
        expect(field("black-time")).to_have_text("1:00")
        field("turn").focus()
        field("turn").press("Space")
        expect(field("turn")).to_contain_text("黒の手番")
        field("turn").dispatch_event("click", {"detail": 2})
        expect(field("turn")).to_contain_text("黒の手番")
        page.clock.run_for(1300)
        expect(field("black-time")).to_have_text("0:59")
        field("clock-start").click()
        expect(field("clock-status")).to_contain_text("時計は停止中")
        expect(field("turn")).to_be_disabled()
        frozen = field("black-time").inner_text()
        page.clock.run_for(3000)
        expect(field("black-time")).to_have_text(frozen)
        _model_history(page, "hold")
        scene_before = workspace_record(page)
        page.locator("#model-add-obj").click()
        _model_history(page, "restore")
        assert workspace_record(page) == scene_before
        assert board_projection() == before
        expect(field("turn")).to_be_disabled()
        expect(field("clock-status")).to_contain_text("時計は停止中")
        expect(field("black-time")).to_have_text(frozen)
        with page.expect_download() as download:
            field("save").click()
        saved = Path(download.value.path()).read_bytes()
        record = parse_toon(saved.decode())
        assert record["turn"] == "black"
        assert 56000 < record["clock"]["white_ms"] < 60000 and 56000 < record["clock"]["black_ms"] < 60000
        assert set(record) == {"schema","board","turn","clock"}
        assert record["board"] == initial["board"]
        field("clock-start").click()
        page.clock.run_for(1000)
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current==='home'")
        page.clock.run_for(10000)
        page.evaluate("location.hash='model-studio'")
        page.wait_for_function("uiViews.current==='model-studio'")
        if page.locator("#model-board").get_attribute("open") is None:
            page.locator("#model-board summary").click()
        expect(field("clock-status")).to_contain_text("時計は停止中")
        field("file").set_input_files({"name":"board.toon","mimeType":"text/plain","buffer":saved})
        expect(field("status")).to_have_text("✅ 盤面を更新しました。",timeout=180000)
        expect(field("white-time")).to_have_text("0:59")
        expect(field("black-time")).to_have_text(frozen)
        expect(field("turn")).to_be_disabled()
        field("clock-start").click()
        page.clock.fast_forward(61000)
        expect(field("clock-status")).to_contain_text("持ち時間がなくなった")
        expect(field("black-time")).to_have_text("0:00")
        expect(field("turn")).to_be_disabled()
        expect(field("move")).to_be_disabled()
        expect(field("save")).to_be_enabled()
        assert board_projection() == before
        assert page.locator("#model-source").input_value()==mesh
        with page.expect_download() as download:
            field("save").click()
        ended = parse_toon(Path(download.value.path()).read_text())
        assert ended["ended"] is True and ended["clock"]["black_ms"]==0
        assert ended["board"] == initial["board"]
        field("file").set_input_files({"name":"board.toon","mimeType":"text/plain","buffer":saved})
        expect(field("clock-status")).to_contain_text("時計は停止中")
        expect(field("clock-start")).to_be_enabled()
        field("clock-start").click()
        page.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable:true,value:true}); document.dispatchEvent(new Event('visibilitychange')); }""")
        expect(field("clock-status")).to_contain_text("時計は停止中")
        frozen = field("black-time").inner_text()
        page.clock.run_for(6000)
        expect(field("black-time")).to_have_text(frozen)
        page.evaluate("""() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); }""")
        expect(field("turn")).to_be_disabled()
        field("finish").focus(); field("finish").press("Enter")
        expect(field("clock-status")).to_contain_text("盤面を終了")
        expect(field("clock-start")).to_be_disabled()
        with page.expect_download() as download:
            field("save").click()
        finished = parse_toon(Path(download.value.path()).read_text())
        assert finished["ended"] is True and finished["clock"]["black_ms"]>0
        assert not errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages with the pinned Python runtime")
@pytest.mark.parametrize("width", [320, 1280])
def test_model_studio_manual_board_uses_provider_and_keeps_mesh_deadline_boundary(molecule_chromium, width):
    from ironlib.json_structure import dump_toon, parse_toon
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width": width, "height": 848},
                                       has_touch=width < 500, is_mobile=width < 500,
                                       accept_downloads=True) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        # Inject time and defer the existing provider scheduler, not any board logic.
        # Only the clock module's 250 ms timer is held; other browser/worker work is real.
        page.add_init_script(r"""
        (() => {
          const test=window.boardDeadlineTest={time:null,reads:[],timers:new Map(),late:[],starts:0,seq:0,holdAct:false,release:null};
          const now=performance.now.bind(performance),schedule=window.setInterval.bind(window),cancel=window.clearInterval.bind(window);
          Object.defineProperty(performance,"now",{configurable:true,value:()=>test.time===null?now():test.reads.length?test.reads.shift():test.time});
          window.setInterval=(fn,ms,...args)=>{
            if(test.time!==null&&ms===250&&new Error().stack.includes("deadline-clock.js")){
              const id=--test.seq;test.timers.set(id,()=>fn(...args));test.starts++;return id;
            }
            return schedule(fn,ms,...args);
          };
          window.clearInterval=id=>{
            if(test.timers.has(id)){test.late.push(test.timers.get(id));test.timers.delete(id);}
            else if(id>=0)cancel(id);
          };
          const post=Worker.prototype.postMessage;
          Worker.prototype.postMessage=function(message,...args){
            if(test.holdAct&&Array.isArray(message)&&message[1]==="invoke_json"&&message[2]?.[0]==="board_studio"&&message[2]?.[1]==="act"){
              test.holdAct=false;test.release=()=>post.call(this,message,...args);return;
            }
            return post.call(this,message,...args);
          };
        })();
        """)
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        page.locator("#model-board summary").click()
        field = lambda name: page.locator("#model-board-"+name)
        initial = json.loads(page.locator("[data-board-config]").text_content())["initial"]
        fixture = {**initial,"clock":{"initial_ms":60000,"white_ms":1000,"black_ms":60000}}
        blob = dump_toon(fixture).encode()
        def start():
            field("file").set_input_files({"name":"board.toon","mimeType":"text/plain","buffer":blob})
            expect(field("status")).to_have_text("✅ 盤面を更新しました。", timeout=180000)
            expect(field("clock-status")).to_contain_text("時計は停止中")
            expect(field("clock-start")).to_be_enabled()
            page.evaluate("Object.assign(boardDeadlineTest,{time:0,reads:[],starts:0,late:[],release:null})")
            field("clock-start").click()
            assert page.evaluate("boardDeadlineTest.timers.size===1&&boardDeadlineTest.starts===1")
        def save():
            with page.expect_download() as download:
                field("save").click()
            return parse_toon(Path(download.value.path()).read_text())
        for t in (999, 1000, 1010):
            start()
            page.evaluate("(t)=>boardDeadlineTest.time=t",t)
            field("turn").click()
            if t==999:
                expect(field("turn")).to_contain_text("黒の手番")
                field("turn").dispatch_event("click", {"detail": 2})
                field("turn").dispatch_event("click", {"detail": 0})
                expect(field("turn")).to_contain_text("黒の手番")
                assert page.evaluate("boardDeadlineTest.timers.size===1&&boardDeadlineTest.starts===2")
                record=save()
                assert record["clock"]["white_ms"]==1 and record["clock"]["black_ms"]==60000
                assert "ended" not in record
            else:
                expect(field("clock-status")).to_contain_text("持ち時間がなくなった")
                page.evaluate("boardDeadlineTest.late.forEach(fn=>fn())")
                expect(field("turn")).to_contain_text("白の手番")
                assert page.evaluate("boardDeadlineTest.timers.size===0&&boardDeadlineTest.starts===1")
                record=save()
                assert record["ended"] and record["clock"]["white_ms"]==0 and record["clock"]["black_ms"]==60000
            assert record["board"]==initial["board"]
        # The physical click handler can cross the exact deadline while reading time.
        # Freeze only its first sample, 999 ms; every later clock read is 1000 ms.
        start()
        page.evaluate("""() => {boardDeadlineTest.time=1000;boardDeadlineTest.reads=[999];document.querySelector("#model-board-turn").click();}""")
        expect(field("turn")).to_contain_text("黒の手番")
        assert save()["clock"]["white_ms"]==1
        # Hold one real worker request, then release it after the outgoing clock expires.
        start()
        field("from").select_option("white-6-0")
        field("to").select_option("5,0")
        page.evaluate("boardDeadlineTest.time=900;boardDeadlineTest.holdAct=true")
        field("move").click()
        page.wait_for_function("typeof boardDeadlineTest.release==='function'")
        page.evaluate("boardDeadlineTest.time=1000;boardDeadlineTest.release()")
        expect(field("clock-status")).to_contain_text("持ち時間がなくなった",timeout=30000)
        expect(field("save")).to_be_enabled()
        expect(field("status")).not_to_have_text("✅ 盤面を更新しました。")
        record=save()
        assert record["ended"] and record["clock"]["white_ms"]==0 and record["board"]==initial["board"]
        # The ordinary view exit pauses the clock; a delayed request cannot mutate it.
        start()
        field("from").select_option("white-6-0")
        field("to").select_option("5,0")
        page.evaluate("boardDeadlineTest.time=300;boardDeadlineTest.holdAct=true")
        field("move").click()
        page.wait_for_function("typeof boardDeadlineTest.release==='function'")
        page.evaluate("location.hash='home'")
        page.wait_for_function("uiViews.current==='home'")
        page.evaluate("boardDeadlineTest.time=10000;boardDeadlineTest.release()")
        page.evaluate("location.hash='model-studio'")
        page.wait_for_function("uiViews.current==='model-studio'")
        if page.locator("#model-board").get_attribute("open") is None:
            page.locator("#model-board summary").click()
        expect(field("clock-status")).to_contain_text("時計は停止中")
        expect(field("turn")).to_be_disabled()
        assert page.evaluate("boardDeadlineTest.timers.size===0")
        record=save()
        assert record["clock"]["white_ms"]==700 and record["board"]==initial["board"] and "ended" not in record
        assert not errors


# Keep the existing rich_markdown_live_esm selection: the staged Pages Chromium rest shard
# actually runs these tests, not only the local front-page suite.
@pytest.fixture(scope="module")
def expected_full_site_toon():
    from scripts.cli_support import rich_markdown as rich

    return rich.site_toon_bytes()


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width", (320, 1280))
def test_rich_markdown_live_esm_site_toon_download_is_explicit(staged_chromium, width, expected_full_site_toon, tmp_path):
    from time import monotonic
    from scripts.cli_support import rich_markdown as rich

    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": width, "height": 800}, accept_downloads=True) as context:
        page = context.new_page()
        requests = []
        page.on("request", lambda request: requests.append(request.url))
        page.add_init_script("""window.siteToonPreviewCalls=0;
          window.siteToonOpenEvidence={proxyChanges:0,sourceChanges:0,sourceInputEvents:0,openRequests:0,openReplies:0,openErrors:0,readStarts:0,readEnds:0,readErrors:0};
          window.siteToonTransport=[];const ids=new WeakMap();let nextID=0;
          for(const type of ['input','change'])document.addEventListener(type,event=>{
            const input=event.target;if(input?.type!=='file')return;
            if(!ids.has(input))ids.set(input,++nextID);
            siteToonTransport.push({type,id:ids.get(input),proxy:!!input.closest('.ui-chrome'),
              name:input.files?.[0]?.name||'',connected:input.isConnected});
            if(siteToonTransport.length>32)siteToonTransport.shift();
          },true);
          const read=File.prototype.arrayBuffer;
          File.prototype.arrayBuffer=function(){
            const ordinary=this.name==='normal.md';if(ordinary)++siteToonOpenEvidence.readStarts;
            return read.call(this).then(bytes=>{if(ordinary)++siteToonOpenEvidence.readEnds;return bytes},
              error=>{if(ordinary)++siteToonOpenEvidence.readErrors;throw error});
          };
          document.addEventListener('change',event=>{
            const input=event.target;
            if(input.matches?.('input[type=file]')&&input.files?.[0]?.name==='normal.md') {
              if(input.closest('.ui-chrome [data-menu="open"]'))++siteToonOpenEvidence.proxyChanges;
              if(input.id==='rich-markdown-file')++siteToonOpenEvidence.sourceChanges;
            }
          },true);
          document.addEventListener('input',event=>{
            if(event.target.id==='rich-markdown-source')++siteToonOpenEvidence.sourceInputEvents;
          },true);
          const post=Worker.prototype.postMessage;
          Worker.prototype.postMessage=function(message,...args) {
            if(Array.isArray(message)&&message[1]==="invoke_json"&&message[2]?.[0]==="rich_markdown") {
              if(message[2]?.[1]==="preview")++window.siteToonPreviewCalls;
              if(message[2]?.[1]==="opened_text"&&JSON.parse(message[2][2]).args[0]==='normal.md') {
                ++siteToonOpenEvidence.openRequests;
                const worker=this,id=message[0],reply=event=>{
                  if(Array.isArray(event.data)&&event.data[0]===id) {
                    ++siteToonOpenEvidence.openReplies;
                    if(event.data[1]!=null)++siteToonOpenEvidence.openErrors;
                    worker.removeEventListener('message',reply);
                  }
                };
                worker.addEventListener('message',reply);
              }
            }
            return post.call(this,message,...args);
          };""")
        assert page.goto(origin + "/tools/#better-than-word").ok
        page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
        original = page.locator("#rich-markdown-source").input_value()
        assert not any(url.endswith("/docs/site.toon") for url in requests)
        seen_runtime = sum("pyodide@" in url for url in requests)
        save = page.locator('.ui-chrome [data-menu="save"]')
        save.locator(":scope > summary").click()
        with page.expect_download(timeout=60000) as download:
            save.locator('[data-chrome-action="site-toon"]').click()
        assert download.value.suggested_filename == "site.toon"
        assert Path(download.value.path()).read_bytes() == expected_full_site_toon
        assert sum(url.endswith("/docs/site.toon") for url in requests) == 1
        assert sum("pyodide@" in url for url in requests) == seen_runtime
        assert page.locator("#rich-markdown-source").input_value() == original
        # Exercise the shared Open menu's native proxy and its correct format-specific
        # source, not a hidden data-only input for ordinary Markdown files.
        def open_document(name, data, *, markdown=False):
            opening = page.locator('.ui-chrome [data-menu="open"]')
            if opening.get_attribute("open") is None:
                opening.locator(":scope > summary").click()
            selector = 'input[accept=".md,.markdown"]' if markdown else 'input[accept^=".xml,"]'
            file = tmp_path / name
            file.write_bytes(data)
            picker = opening.locator(selector)
            expect(picker).to_have_count(1)
            label = picker.locator("..")
            expect(label).to_be_visible()
            page.evaluate("siteToonTransport.length=0")
            # Select a real file through the same visible native chooser as a
            # person, rather than injecting File objects in the utility world.
            with page.expect_file_chooser() as selected:
                label.click()
            chooser = selected.value
            assert chooser.element.evaluate("e=>e.isConnected&&e===e.closest('[data-menu=open]').querySelector('input[accept='+CSS.escape(e.accept)+']')")
            chooser.set_files(str(file))
            deadline = monotonic() + WARM_PYODIDE_TIMEOUT_MS / 1000
            try:
                page.wait_for_function("""name=>[true,false].every(proxy=>['input','change'].every(type=>
                  siteToonTransport.filter(e=>e.proxy===proxy&&e.type===type&&e.name===name&&e.connected).length===1))""",
                                       arg=name, timeout=WARM_PYODIDE_TIMEOUT_MS)
            except sync_api_timeout:
                pytest.fail(f"Native file transport failed: {page.evaluate('siteToonTransport')}", pytrace=False)
            return deadline

        # Full archives are not silently reduced to the main draft. Cancel before loading a Python room.
        page.once("dialog", lambda dialog: dialog.dismiss())
        open_document("site.toon", expected_full_site_toon)
        expect(page.locator("#rich-markdown-status")).to_contain_text("現在の編集内容を保持")
        assert page.locator("#rich-markdown-source").input_value() == original
        assert sum("pyodide@" in url for url in requests) == seen_runtime
        if width == 1280:
            # Exercise a previously initialized frame, so resetting the full-draft guard
            # must reveal the same normal preview again rather than leave it hidden.
            open_document("warm.md", b"# Warm document\n", markdown=True)
            expect(page.frame_locator("#rich-markdown-live").locator("h1")).to_have_text(
                "Warm document", timeout=PYODIDE_BOOT_TIMEOUT_MS)
            expect(page.locator("#rich-markdown-live")).to_be_visible()
            notices = []
            page.once("dialog", lambda dialog: (notices.append(dialog.message), dialog.accept()))
            open_document("site.toon", Path(download.value.path()).read_bytes())
            source = (Path(__file__).resolve().parents[1] / "docs/site.md").read_text(encoding="utf-8")
            expect(page.locator("#rich-markdown-source")).to_have_value(source, timeout=PYODIDE_BOOT_TIMEOUT_MS)
            count = len(rich.site_archive_paths())
            expect(page.locator("#rich-markdown-status")).to_contain_text(f"他の{count}ファイル")
            assert notices and f"{count}ファイル" in notices[0]
            expect(page.locator("#rich-markdown-live")).to_be_hidden()
            previews = page.evaluate("window.siteToonPreviewCalls")
            editor = page.locator("#rich-markdown-source")
            editor.evaluate("e=>{e.value += '\\nDraft edit';e.dispatchEvent(new Event('input',{bubbles:true}))}")
            assert editor.input_value().endswith("Draft edit")
            page.wait_for_timeout(700)  # Beyond the existing 400ms preview debounce.
            expect(page.locator("#rich-markdown-live")).to_be_hidden()
            assert page.evaluate("window.siteToonPreviewCalls") == previews
            assert page.evaluate("uiViews.current") == "better-than-word"
            expect(page.locator("#rich-markdown-file-data")).to_have_count(1)
            expect(page.locator("#rich-markdown-file")).to_have_count(1)
            deadline = open_document("normal.md", b"# Normal document\n", markdown=True)
            # Diagnose a lost native proxy event, pending conversion, or stale
            # source generation without printing the complete draft on timeout.
            try:
                page.wait_for_function("document.querySelector('#rich-markdown-source')?.value === '# Normal document\\n'",
                                       timeout=max(1, int((deadline - monotonic()) * 1000)))
            except sync_api_timeout:
                evidence = page.evaluate("""() => ({...window.siteToonOpenEvidence,transport:siteToonTransport,previewCalls:siteToonPreviewCalls,
                  status:document.querySelector('#rich-markdown-status')?.textContent?.slice(0,160),
                  sourceLength:document.querySelector('#rich-markdown-source')?.value?.length,
                  view:uiViews.current,frameHidden:document.querySelector('#rich-markdown-live')?.hidden})""")
                pytest.fail(f"ordinary Markdown reopen was not applied: {evidence!r}", pytrace=False)
            # The validated identity file must have been read exactly once and
            # not sent through the opened_text conversion Worker.
            assert page.evaluate("siteToonOpenEvidence.readStarts===1 && siteToonOpenEvidence.readEnds===1 && siteToonOpenEvidence.readErrors===0")
            assert page.evaluate("siteToonOpenEvidence.openRequests===0")
            expect(page.frame_locator("#rich-markdown-live").locator("h1")).to_have_text(
                "Normal document", timeout=WARM_PYODIDE_TIMEOUT_MS)
            expect(page.locator("#rich-markdown-live")).to_be_visible()
            assert page.evaluate("window.siteToonPreviewCalls") > previews


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
def test_rich_markdown_live_esm_site_toon_import_uses_existing_pyodide_editor(staged_chromium):
    from scripts.cli_support import rich_markdown as rich

    source = "# Native structure\n\n本文\n\n" + chr(96) * 3 + "toon\nmath:\n  frac[2]: x,7\n" + chr(96) * 3 + "\n"
    saved = rich.saved("toon", source, None)
    with staged_chromium.new_context(viewport={"width": 1280, "height": 800}) as context:
        page = context.new_page()
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#better-than-word").ok
        page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
        page.locator("#rich-markdown-file-data").set_input_files(
            {"name": saved["name"], "mimeType": "text/plain", "buffer": base64.b64decode(saved["base64"])})
        expect(page.locator("#rich-markdown-source")).to_have_value(source, timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(page.frame_locator("#rich-markdown-live").locator("mfrac mn")).to_have_text("7", timeout=WARM_PYODIDE_TIMEOUT_MS)


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_rich_markdown_live_esm_page_add_uses_native_editor_history(staged_chromium, width, theme):
    """The completed-page rail appends a valid Markdown page, not another saved document."""
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": width, "height": 900}, accept_downloads=True) as context:
        page = context.new_page()
        # Delay only the outgoing real canonical append request to exercise stale ownership.
        # The released result still comes from the existing Python room, not a fixture reply.
        page.add_init_script("""window.deferPageAdd = false; window.releasePageAdd = null;
          const post = Worker.prototype.postMessage;
          Worker.prototype.postMessage = function(message, ...args) {
            if(window.deferPageAdd && Array.isArray(message) && message[1]==='invoke_json' &&
               message[2]?.[0]==='rich_markdown' && message[2]?.[1]==='append_document_page') {
              window.releasePageAdd = () => {window.releasePageAdd=null;return post.call(this,message,...args);};
              return;
            }
            return post.call(this,message,...args);
          };""")
        assert page.goto(origin + "/tools/#better-than-word").ok
        page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
        gear = page.locator('.ui-chrome [data-menu="settings"]')
        gear.locator(":scope > summary").click()
        gear.locator("[data-ui-theme-switch]").select_option(theme)
        gear.locator(":scope > summary").click()
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        page.locator("#rich-markdown-workspace details > summary").first.click()
        source = page.locator("#rich-markdown-source")
        original = "# First\n\nText\n\n```text\n---\n```\n"
        source.fill(original)
        inspector = page.locator('[data-studio-inspector="rich-markdown-inspector"]')
        inspector.locator("> summary").click()
        layer = inspector.locator("#rich-markdown-layer")
        layer.select_option("paged")
        live = page.frame_locator("#rich-markdown-live")
        preview = live.locator("section.markdown-page")
        nav = page.locator("#rich-markdown-page-nav")
        tabs = nav.locator("[data-ui-artifact-tab]")
        add = nav.get_by_role("button", name="頁を追加")
        expect(preview).to_have_count(1, timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(add).to_be_enabled()
        add.focus()
        add.press("Enter")
        expect(preview).to_have_count(2, timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(tabs).to_have_count(2)
        expect(tabs.last).to_have_attribute("aria-current", "page")
        expect(preview.first.locator("pre code")).to_have_text("---")
        expect(preview.last.locator("h1")).to_have_text("新しい頁")
        changed = source.input_value()
        assert changed.startswith(original) and changed.endswith("# 新しい頁\n")
        source.focus()
        source.press("Control+z")
        expect(source).to_have_value(original)
        expect(preview).to_have_count(1)
        source.press("Control+Shift+z")
        expect(source).to_have_value(changed)
        expect(preview).to_have_count(2)
        # The common saved Markdown is exactly the edited manuscript; reopening
        # reconstructs native page IDs via the same renderer, not saved tab state.
        save = page.locator('.ui-chrome [data-menu="save"]')
        save.locator(":scope > summary").click()
        with page.expect_download(timeout=60000) as downloaded:
            save.locator('[data-chrome-action="markdown"]:visible').click()
        payload = Path(downloaded.value.path()).read_bytes()
        assert payload.decode("utf-8") == changed
        source.fill("# Other\n")
        expect(preview).to_have_count(1)
        opening = page.locator('.ui-chrome [data-menu="open"]')
        if opening.get_attribute("open") is None:
            opening.locator(":scope > summary").click()
        opening.locator('input[accept=".md,.markdown"]').set_input_files(
            {"name": "pages.md", "mimeType": "text/plain", "buffer": payload})
        expect(source).to_have_value(changed, timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(preview).to_have_count(2)
        expect(tabs).to_have_count(2)
        # An unfinished fence can display as escaped prose, but a page separator
        # added inside it would be incorrect; the authoritative parser rejects it.
        unfinished = "# Unfinished\n\n```text\n---\n"
        source.fill(unfinished)
        expect(preview).to_have_count(1)
        expect(add).to_be_enabled()
        add.click()
        expect(page.locator("#rich-markdown-status")).to_contain_text("原稿は変更していません")
        expect(source).to_have_value(unfinished)
        source.fill("# Stable\n")
        expect(preview.first.locator("h1")).to_have_text("Stable")
        page.evaluate("window.deferPageAdd=true")
        add.click()
        page.wait_for_function("window.releasePageAdd !== null")
        expect(add).to_be_disabled()
        source.fill("# Newer author edit\n")
        page.evaluate("window.deferPageAdd=false; window.releasePageAdd()")
        expect(preview.first.locator("h1")).to_have_text("Newer author edit")
        expect(add).to_be_enabled()
        expect(source).to_have_value("# Newer author edit\n")
        expect(tabs).to_have_count(1)
        layer.select_option("")
        expect(nav).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
def test_rich_markdown_live_esm_plain_reopen_does_not_wait_for_conversion(staged_chromium, expected_full_site_toon, tmp_path):
    """Identity-mapped local text installs without a conversion Worker, but keeps the import transaction."""
    from time import monotonic
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": 1280, "height": 800}) as context:
        page = context.new_page()
        page.add_init_script("""window.heldPlainConversion=null;window.releasePlainRead=null;
          window.plainImportEvents=[];const fileEvents=window.plainImportEvents;
          const ids=new WeakMap();let nextID=0;
          const record=(kind,fields)=>{fileEvents.push({kind,...fields});if(fileEvents.length>100)fileEvents.shift()};
          for(const type of ['input','change'])document.addEventListener(type,event=>{
            const input=event.target;if(input?.type!=='file')return;
            if(!ids.has(input))ids.set(input,++nextID);
            record('event',{type,id:ids.get(input),proxy:!!input.closest('.ui-chrome'),
              name:input.files?.[0]?.name||'',connected:input.isConnected});
          },true);
          const send=Worker.prototype.postMessage, workers=new WeakSet();
          Worker.prototype.postMessage=function(message,...args) {
            if(!workers.has(this)){workers.add(this);
              this.addEventListener('message',e=>record('reply',{id:Array.isArray(e.data)?e.data[0]:null}));
              this.addEventListener('error',()=>record('worker-error',{}));}
            if(Array.isArray(message)&&message[1]==='invoke_json'&&message[2]?.[0]==='rich_markdown')
              record('call',{id:message[0],method:message[2][1]});
            if(Array.isArray(message)&&message[1]==='invoke_json'&&message[2]?.[0]==='rich_markdown'&&message[2]?.[1]==='opened_text'&&
                JSON.parse(message[2][2]).args[0]==='normal.md') {
              window.heldPlainConversion=()=>send.call(this,message,...args);return;
            }
            return send.call(this,message,...args);
          };
          const read=File.prototype.arrayBuffer;
          File.prototype.arrayBuffer=function() {
            const file=this;record('read-start',{name:file.name,size:file.size});
            const readFile=()=>read.call(file).then(bytes=>{record('read-end',{name:file.name,size:bytes.byteLength});return bytes},error=>{record('read-error',{name:file.name});throw error});
            if(['race.md','route.md'].includes(this.name)) {
              return new Promise((resolve,reject)=>{
                window.releasePlainRead=()=>{window.releasePlainRead=null;readFile().then(resolve,reject)};
              });
            }
            return readFile();
          };""")
        assert page.goto(origin + "/tools/#better-than-word").ok
        page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
        source = page.locator("#rich-markdown-source")
        status = page.locator("#rich-markdown-status")
        preview = page.frame_locator("#rich-markdown-live")

        def opened(name, data, selector='input[accept=".md,.markdown"]'):
            opening = page.locator('.ui-chrome [data-menu="open"]')
            if opening.get_attribute("open") is None:
                opening.locator(":scope > summary").click()
            # Click the actual visible native chooser label. A real local path
            # exercises browser file selection rather than injected File objects.
            path = tmp_path / name
            path.write_bytes(data)
            picker = opening.locator(selector)
            expect(picker).to_have_count(1)
            label = picker.locator("..")
            expect(label).to_be_visible()
            page.evaluate("window.plainImportEvents.length=0")
            with page.expect_file_chooser() as selected:
                label.click()
            chooser = selected.value
            assert chooser.element.evaluate("e=>e.isConnected&&e===e.closest('[data-menu=open]').querySelector('input[accept='+CSS.escape(e.accept)+']')")
            chooser.set_files(str(path))
            deadline = monotonic() + 5
            try:
                page.wait_for_function("""name=>{const events=window.plainImportEvents;
                  return [true,false].every(proxy=>['input','change'].every(type=>
                    events.filter(e=>e.kind==='event'&&e.proxy===proxy&&e.type===type&&e.name===name&&e.connected).length===1))}""", arg=name, timeout=5000)
            except Exception:
                pytest.fail(f"Native file transport failed: {page.evaluate('window.plainImportEvents')}", pytrace=False)
            return deadline

        def expect_imported(value, deadline):
            # Keep the same 5 s source deadline; diagnostics contain only
            # fixture names, event IDs, byte counts and status, never the draft.
            try:
                page.wait_for_function("value=>document.querySelector('#rich-markdown-source')?.value===value", arg=value, timeout=max(1, int((deadline - monotonic()) * 1000)))
            except Exception:
                pytest.fail("Native import did not apply: " + json.dumps(page.evaluate("""()=>({
                  events:window.plainImportEvents,held:!!window.heldPlainConversion,
                  route:location.hash,sourceLength:document.querySelector('#rich-markdown-source')?.value.length,
                  status:document.querySelector('#rich-markdown-status')?.textContent.slice(0,160)
                })"""), ensure_ascii=False), pytrace=False)

        opened("warm.md", b"# Warm document\n")
        expect(preview.locator("h1")).to_have_text("Warm document", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        page.once("dialog", lambda dialog: dialog.accept())
        opened("site.toon", expected_full_site_toon, 'input[accept^=".xml,"]')
        expect(status).to_contain_text("全原稿の自動プレビューは行いません", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(page.locator("#rich-markdown-live")).to_be_hidden()
        source.evaluate("e=>{e.value+='\\nDraft edit';e.dispatchEvent(new Event('input',{bubbles:true}))}")
        deadline = opened("normal.md", b"# Normal document\n")
        expect_imported("# Normal document\n", deadline)
        assert page.evaluate("window.plainImportEvents.filter(e=>e.kind==='read-end'&&e.name==='normal.md').length") == 1
        expect(preview.locator("h1")).to_have_text("Normal document", timeout=WARM_PYODIDE_TIMEOUT_MS)
        expect(page.locator("#rich-markdown-live")).to_be_visible()
        assert page.evaluate("window.heldPlainConversion") is None

        # Same existing TextDecoder and native textarea behavior: valid UTF-8,
        # BOM removal and textarea line-ending normalization are not a new parser.
        opened("note.MARKDOWN", b"\xef\xbb\xbf# BOM\r\nText\r\n")
        expect(source).to_have_value("# BOM\nText\n")
        opened("note.TXT", "# Text\n本文\n".encode(), 'input[accept=".txt"]')
        expect(source).to_have_value("# Text\n本文\n")
        opened("empty.md", b"")
        expect(source).to_have_value("")
        opened("valid.md", b"# Stable\n")
        expect(preview.locator("h1")).to_have_text("Stable")
        for filename, data in (("bad.md",b"\xff"),("large.md",b"x"*(16*2**20+1)),(".md",b"# Unsupported\n")):
            opened(filename,data)
            expect(status).to_contain_text("⚠️")
            expect(source).to_have_value("# Stable\n")

        # Reading bytes is still asynchronous: a newer edit wins, and a view
        # that was left cannot receive the late file result.
        opened("race.md", b"# Old request\n")
        page.wait_for_function("window.releasePlainRead !== null")
        if not source.is_visible():
            page.locator("#rich-markdown-workspace details > summary").first.click()
        source.fill("# Newer author edit\n")
        page.evaluate("window.releasePlainRead()")
        expect(status).to_contain_text("原稿が変更されたため読み込み結果を適用しませんでした")
        expect(source).to_have_value("# Newer author edit\n")
        expect(preview.locator("h1")).to_have_text("Newer author edit")
        page.evaluate("window.routeBox=document.querySelector('#rich-markdown-source');window.routeStatus=document.querySelector('#rich-markdown-status')")
        opened("route.md",b"# Late route file\n")
        page.wait_for_function("window.releasePlainRead !== null")
        page.evaluate("location.hash='unit-studio'")
        page.wait_for_function("uiViews.current === 'unit-studio'")
        page.evaluate("window.releasePlainRead()")
        page.wait_for_function("window.routeStatus.textContent.includes('原稿の表示が変更されたため')")
        assert page.evaluate("window.routeBox.value") == "# Newer author edit\n"


def _audit_figure_spec(kind, obj):
    """Reuse the canonical figure envelope for boundary cases."""
    import ascii_artist as aa
    return {'schema': aa.FIGURE_SCHEMA, 'kind': kind, 'data': obj}

def _figure_case(rich, name, kind, data, edit, selector, labels):
    import ascii_artist as aa
    from copy import deepcopy
    edited = deepcopy(data)
    edit(edited)
    for d in [data, edited]:
        aa.validate_figure(_audit_figure_spec(kind, d))
    return (name, rich.toon_fence(kind, data), rich.toon_fence(kind, edited), selector, labels)

def _reviewed_six_figure_cases(rich):
    """Representative current catalogue originals plus canonical figure boundaries, not fixture copies."""
    import ascii_artist as aa
    from copy import deepcopy
    case = lambda *args: _figure_case(rich, *args)

    def existing(kind, title):
        return deepcopy(next((v for v in rich.toon_values(SITE_READ('docs/site.md#examples'), kind) if v.get('title') == title)))
    cases = []
    ui = aa.figure_template('ui-mock')['data']
    ui['title'] = '独立UI'
    ui['parts'] = [{'kind': 'text', 'text': '独立文字'}]
    bits = aa.figure_template('bits')['data']
    bits['title'] = '独立bits'
    bits['rows'][0]['label'] = '独立ビット行'
    bits['rows'][0]['cells'] = [{'text': '１', 'tone': 'neutral'}, {'text': '０', 'tone': 'info'}]
    cases.append(case('standalone-ui', 'ui-mock', ui, lambda d: d['parts'][0].update(text='独立編集🙂'), '.aa-mock', ['独立編集🙂']))
    cases.append(case('standalone-bits', 'bits', bits, lambda d: d['rows'][0]['cells'][1].update(text='２'), '.aa-bits', ['独立ビット行', '１', '２']))
    nested = {'title': '複合カード', 'columns': 3, 'narrow': {'columns': 2}, 'cards': [{'id': 'first', 'label': '第一カード', 'row_span': 2, 'body': {'checklist': {'sections': [{'heading': '第一チェック', 'items': [{'label': '済み', 'state': 'done'}]}]}}}, {'id': 'second', 'label': '第二カード', 'col_span': 2, 'body': {'ui-mock': {'chrome': 'plain', 'parts': [{'kind': 'chip', 'text': '内側ON'}]}}}, {'id': 'third', 'label': '第三カード', 'col_span': 2, 'body': {'bits': {'columns': 2, 'rows': [{'label': '内側bit行', 'cells': [{'text': '１'}, {'text': '０'}]}]}}}]}

    def nestedit(d):
        d['cards'][1]['body']['ui-mock']['parts'][0]['text'] = '内側編集✨'
        d['cards'][2]['body']['bits']['rows'][0]['cells'][1]['text'] = '９'
    cases.append(case('nested-bento', 'bento', nested, nestedit, '.aa-bento', ['第一カード', '第一チェック', '第二カード', '内側編集✨', '第三カード', '内側bit行', '９']))
    second = {'title': '狭いカード', 'columns': 2, 'narrow': {'columns': 1}, 'cards': [{'id': 'one', 'label': '異なる配置', 'body': {'bits': {'rows': [{'cells': [{'text': '比較値'}]}]}}}]}
    frames = {'title': '静止フレーム', 'numbered': True, 'frames': [{'label': '静止前', 'bento': nested}, {'label': '静止後', 'bento': second}]}
    cases.append(case('static-frames', 'frames', frames, lambda d: d['frames'][1].update(label='静止後編集'), '.aa-frames', ['静止前', '静止後編集']))
    guide = deepcopy(frames)
    guide['title'] = '切替案内'
    guide['guide'] = True
    guide['frames'][0]['label'] = '案内前'
    guide['frames'][1]['label'] = '案内後'
    cases.append(case('guide-frames', 'frames', guide, lambda d: d['frames'][1].update(label='案内後編集'), '.aa-frames', ['案内前', '案内後編集']))
    t = aa.figure_template('diagram-diff')['data']
    before = t['before']
    after = t['after']
    both = deepcopy(after)
    both['title'] = '同一図'

    def dd(name, b, a, expected):
        d = {'title': name, 'before_label': '比較前', 'after_label': '比較後', 'before': deepcopy(b), 'after': deepcopy(a)}
        r = aa.compare_diagram_figures(_audit_figure_spec('diagram', d['before']), _audit_figure_spec('diagram', d['after']))
        assert r['changes'] == expected, (name, r['changes'], expected)
        cap = r['figure']['data']['caption']
        return case(name, 'diagram-diff', d, lambda d: d.update(title=name + '編集'), '.ascii-artist-card-diagram', ['比較前', '比較後', cap])

    def changes(b, a):
        return aa.compare_diagram_figures(_audit_figure_spec('diagram', b), _audit_figure_spec('diagram', a))['changes']
    adds = changes(before, after)
    assert adds['nodes']['added'] == ['b'] and len(adds['edges']['added']) == 1
    cases.append(dd('diff-add', before, after, adds))
    rem = changes(after, before)
    assert rem['nodes']['removed'] == ['b'] and len(rem['edges']['removed']) == 1
    cases.append(dd('diff-remove', after, before, rem))
    e = deepcopy(both)
    e['edges'][0]['label'] = '辺の変更'
    ec = changes(both, e)
    assert ec['nodes']['unchanged'] == ['a', 'b'] and (ec['edges']['added'] or ec['edges']['changed'])
    cases.append(dd('diff-edge', both, e, ec))
    m = deepcopy(both)
    m['rows'] = [['a', 'b']]
    mc = changes(both, m)
    assert mc['layout_changed'] and mc['nodes']['unchanged'] == ['a', 'b']
    cases.append(dd('diff-layout', both, m, mc))
    same = changes(both, both)
    assert not same['layout_changed'] and same['nodes']['unchanged'] == ['a', 'b'] and (len(same['edges']['unchanged']) == 1)
    cases.append(dd('diff-same', both, both, same))
    chat = existing('chat-scene', '道案内')

    def chat_edit(d):
        d['speaker'] = 'staff'
        d['messages'][0].update(who='staff', text='長い会話を編集しました🙂確認の順番は変えません。', side='right')
        d['messages'][1].update(side='left')
    cases.append(case('chat-scene', 'chat-scene', chat, chat_edit, '.aa-chat', ['案内係', '駅員', '長い会話を編集しました🙂確認の順番は変えません。', '改札は中央コンコースの先です。']))
    seq = aa.figure_template('sequence')['data']
    seq['title'] = '四者通信の順序'
    seq['actors'] = [{'id': 'a', 'label': '端末甲'}, {'id': 'b', 'label': '端末乙'}, {'id': 'c', 'label': '端末丙'}, {'id': 'd', 'label': '端末丁'}]
    seq['messages'] = [{'from': 'a', 'to': 'b', 'label': '長い日本語の確認を送る'}, {'from': 'a', 'to': 'c', 'label': '次の端末へ送る'}, {'from': 'a', 'to': 'd', 'label': '届かない通知', 'lost': True}, {'from': 'b', 'to': 'a', 'label': '応答する', 'reply': True}]
    cases.append(case('arp-sequence', 'sequence', seq, lambda d: d['messages'][3].update(label='編集された応答を返します'), '.aa-seq', ['端末甲', '端末乙', '端末丙', '端末丁', '長い日本語の確認を送る', '編集された応答を返します']))
    seq2 = aa.figure_template('sequence')['data']
    seq2['title'] = '最小通信'
    cases.append(case('minimal-sequence', 'sequence', seq2, lambda d: d['messages'][1].update(label='応答編集', lost=True), '.aa-seq', ['Request', '応答編集']))
    flow = existing('flow', '記事を公開するまで')
    cases.append(case('flow-canonical', 'flow', flow, lambda d: (d.update(connector='both'), d['steps'][-1].update(title='正式公開編集')), '.ui-flow', ['原稿', '画像', '下書き', 'レビュー', '正式公開編集']))
    flow2 = aa.figure_template('flow')['data']
    cases.append(case('flow-minimal', 'flow', flow2, lambda d: d['steps'][0].update(title='最小手順編集'), '.ui-flow', ['Input', '最小手順編集']))
    return cases

"""Seven scoped browser audits; authored TOON uses the existing figure renderer and codec."""
from copy import deepcopy


def seven_cases(rich):
    import ascii_artist as aa
    def case(name, kind, data, mutate, selector, order):
        edited = deepcopy(data)
        mutate(edited)
        # Both variants go through the same canonical owner before being given
        # to the actual editor; the editor itself still must render, save and reopen.
        for value in (data, edited):
            aa.validate_figure({'schema':aa.FIGURE_SCHEMA,'kind':kind,'data':value})
        return name, rich.toon_fence(kind,data),rich.toon_fence(kind,edited),selector,order

    axis=aa.figure_template('axis')['data']
    axis.update(title='数値軸監査',min=-10,max=40,ticks=5,direction='rtl',
                rows=[{'label':'許容範囲の長い日本語👩‍💻','segments':[{'from':-10,'to':40,'closed_end':False}],
                       'markers':[{'value':20,'label':'目標','symbol':'diamond','tone':'warning'}]},
                      {'label':'境界値','markers':[{'value':-10,'label':'下限'},{'value':40,'label':'上限'}]}])
    def axis_edit(d):
        d['title']='数値軸編集';d['rows'][0]['markers'][0].update(value=25,label='変更目標')
    yield case('axis-rtl','axis',axis,axis_edit,'figure.ascii-artist-axis',('数値軸編集','許容範囲の長い日本語👩‍💻','境界値'))
    axis_ltr=deepcopy(axis);axis_ltr.update(title='左から右の数値軸',direction='ltr')
    yield case('axis-ltr','axis',axis_ltr,lambda d:d['rows'][1]['markers'][0].update(label='下限編集'), 'figure.ascii-artist-axis',('左から右の数値軸','許容範囲の長い日本語👩‍💻','境界値'))

    compare=dict(title='比較監査',caption='左右の対応',sides=[{'label':'比較左','tone':'danger','body':{'text':'左の本文'}},
        {'label':'比較右','tone':'success','body':{'icon-array':{'icon':'👩‍💻','total':5,'lit':3,'label':'右の数量'}}}])
    def compare_edit(d):
        d['sides'][0]['body']['text']='左の本文編集';d['sides'][1]['body']['icon-array']['lit']=4
    yield case('compare','compare',compare,compare_edit,'figure.aa-compare',('比較監査','比較左','左の本文編集','比較右','右の数量'))

    algorithm=dict(title='疑似コード監査',input='入力甲',output='出力乙',lines=[{'text':'先頭行'},{'text':'長い日本語の処理内容を確認してから次の処理へ進む👩‍💻','indent':4},{'text':'最後行','mark':'hot'}])
    def algo_edit(d):
        d['lines'][1].update(text='変更された深い行',mark='hot');d['lines'][2]['mark']=''
    yield case('algorithm','algorithm',algorithm,algo_edit,'figure.aa-algo',('疑似コード監査','入力甲','出力乙','先頭行','変更された深い行','最後行'))

    for idx,glyph in enumerate(('👩‍💻','✈️','🇯🇵'),1):
        value=dict(title=f'数量監査{idx}',icon=glyph,total=5,lit=3,label=f'数量表示{idx}')
        yield case(f'icon-array-{idx}','icon-array',value,lambda d:d.update(lit=4), 'figure.aa-icons',(f'数量監査{idx}',f'数量表示{idx}'))
    frames=dict(title='数量フレーム監査',numbered=True,frames=[{'label':'途中','icon-array':{'icon':'👩‍💻','total':5,'lit':2,'label':'途中数量'}},
        {'label':'完成','icon-array':{'icon':'👩‍💻','total':5,'lit':5,'label':'完成数量'}}])
    yield case('icons-in-frames','frames',frames,lambda d:d['frames'][0]['icon-array'].update(lit=3),'figure.aa-frames',('数量フレーム監査','途中','途中数量','完成','完成数量'))

    board=dict(title='カード監査',numbered=True,groups=[{'label':'第一組','ids':['c']},{'label':'第二組','ids':['b','a']}],
        cards=[{'id':'a','title':'カード甲','lines':[{'text':'本文甲'}]},
               {'id':'b','title':'カード乙','lines':[{'text':'本文乙'}]},
               {'id':'c','title':'カード丙','lines':[{'text':'本文丙'}],'ui-mock':{'chrome':'window','parts':[{'kind':'text','text':'入れ子模型'}]}}])
    def board_edit(d):d['groups'][1]['ids']=['a','b'];d['cards'][0]['lines'][0]['text']='本文甲編集'
    yield case('card-board','card-board',board,board_edit,'figure.aa-board',('カード監査','第一組','カード丙','第二組','カード甲','本文甲編集','カード乙'))

    for idx,relation in enumerate(('intersects','contains_all','equal','proper_subset'),1):
        value=dict(title=f'集合監査{idx}',a='集合甲',b='集合乙',relation=relation)
        yield case(f'set-relation-{relation}','set-relation',value,lambda d:d.update(a='集合甲編集'), 'figure.ascii-artist-set-relation',(f'集合監査{idx}','集合甲編集','集合乙'))

    diagram=dict(title='図監査',layout='cards',nodes=[{'id':'a','label':'入口'}, {'id':'g','label':'グループ','rows':[['b','c']]},
            {'id':'b','label':'分岐甲'}, {'id':'c','label':'分岐乙'}, {'id':'z','label':'終了'}],
            rows=[['a'],['g'],['z']],edges=[{'source':'a','target':'g'}, {'source':'b','target':'z','label':'分岐辺'}])
    def diagram_edit(d):d['nodes'][2]['label']='分岐甲編集';d['edges'][1]['source']='c'
    yield case('diagram','diagram',diagram,diagram_edit,'figure.ascii-artist-card-diagram',('図監査','入口','グループ','分岐甲編集','分岐乙','終了'))

@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
def test_rich_markdown_live_esm_reviewed_figure_roundtrip(staged_chromium, tmp_path):
    """One actual room verifies the combined TOON figure audit without repeated cold boots."""
    from scripts.cli_support import rich_markdown as rich
    import ascii_artist as aa

    cases = [*_reviewed_six_figure_cases(rich), *seven_cases(rich)]
    assert len(cases) == 29 and len({case[0] for case in cases}) == len(cases)
    # The provider refuses unknown fields, but the editor must preserve the source.
    unknown = aa.figure_template("flow")["data"]
    unknown.update(title="unsupported attribute audit", future=True)
    invalid_nested = {"title": "不正入れ子監査", "sides": [
        {"label": "甲", "body": {"algorithm": {"lines": [{"text": "x"}]}}}, {"label": "乙"}]}
    negative = rich.toon_fence("flow", unknown) + "\n" + rich.toon_fence("compare", invalid_nested)
    def manuscript(variant):
        return ("# Figure audit\n\n" + "".join(f"## CASE {case[0]}\n\n{case[variant]}\n" for case in cases)
                + "## CASE invalid\n\n" + negative + ("\n## EDIT COMPLETE\n" if variant == 2 else ""))
    original, edited = manuscript(1), manuscript(2)
    origin = os.environ["STUDIO_ORIGIN"]
    with staged_chromium.new_context(viewport={"width": 1280, "height": 848}, accept_downloads=True) as context:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(origin + "/tools/#better-than-word").ok
        page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
        page.locator("#rich-markdown-workspace > details > summary").click()
        box, frame = page.locator("#rich-markdown-source"), page.frame_locator("#rich-markdown-live")

        def figure(case):
            name, _, _, selector, _ = case
            following = frame.get_by_text("CASE " + name, exact=True).locator("xpath=following-sibling::*[1]")
            return following if following.evaluate("(e,s)=>e.matches(s)", selector) else following.locator(selector).first

        def check(variant, compare_order):
            figures = {}
            for case in cases:
                name, _, _, _, labels = case
                f = figure(case)
                expect(f).to_have_count(1)
                if compare_order:
                    # Read DOM text order excluding style/script; guide panels that are
                    # intentionally not currently selected still preserve authored order.
                    spoken = f.evaluate("e=>{const c=e.cloneNode(true);c.querySelectorAll('style,script').forEach(n=>n.remove());return c.textContent}")
                    pos = 0
                    for label in labels:
                        found = spoken.find(label, pos)
                        assert found >= 0, (name, label)
                        pos = found + len(label)
                figures[name] = f.evaluate("e=>e.outerHTML")
            expect(frame.locator(".rich-fence-error")).to_have_count(2)
            expect(frame.locator("code.language-toon")).to_have_count(2)
            expect(frame.locator("code.language-toon").nth(0)).to_contain_text("future: true")
            expect(frame.locator("code.language-toon").nth(1)).to_contain_text("不正入れ子監査")
            expect(box).to_have_value(variant)
            return figures

        box.fill(original)
        expect(frame.get_by_text("CASE invalid", exact=True)).to_be_visible(timeout=PYODIDE_BOOT_TIMEOUT_MS)
        check(original, False)
        box.fill(edited)
        expect(frame.get_by_text("EDIT COMPLETE", exact=True)).to_be_visible(timeout=WARM_PYODIDE_TIMEOUT_MS)
        before = check(edited, True)
        save = page.locator('.ui-chrome [data-menu="save"]')
        save.locator(":scope > summary").click()
        with page.expect_download(timeout=60000) as downloaded:
            save.locator('[data-chrome-action="toon"]:visible').click()
        payload = Path(downloaded.value.path()).read_bytes()
        assert downloaded.value.suggested_filename.endswith(".toon")
        assert rich.import_site_toon(payload.decode("utf-8")) == edited
        assert b"\x1b" not in payload
        box.fill("# Other\n")
        expect(frame.locator("h1")).to_have_text("Other")
        opening = page.locator('.ui-chrome [data-menu="open"]')
        if opening.get_attribute("open") is None:
            opening.locator(":scope > summary").click()
        # Use the visible native chooser and real disk file, not a synthetic buffer.
        path = tmp_path / "roundtrip.toon"
        path.write_bytes(payload)
        target = opening.locator('input[accept^=".xml,"]')
        label = target.locator("..")
        expect(label).to_be_visible()
        with page.expect_file_chooser() as chooser:
            label.click()
        assert chooser.value.element.evaluate("e=>e.isConnected&&!!e.closest('.ui-chrome [data-menu=open][open]')")
        chooser.value.set_files(str(path))
        expect(box).to_have_value(edited, timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(frame.get_by_text("EDIT COMPLETE", exact=True)).to_be_visible(timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert check(edited, True) == before
        by_name = {case[0]: figure(case) for case in cases}
        cards = by_name["nested-bento"].locator("[data-bento-card]")
        assert cards.evaluate_all("a=>a.map(e=>[e.dataset.bentoCard,e.style.getPropertyValue('--cs'),e.style.getPropertyValue('--rs')])") == [
            ["first", "1", "2"], ["second", "2", "1"], ["third", "2", "1"]]
        expect(by_name["nested-bento"].locator(".aa-bits-cell")).to_have_text(["１", "９"])
        chat = by_name["chat-scene"]
        expect(chat).to_have_attribute("data-chat-stage", "dim_others")
        expect(chat.locator('[data-chat-cast="staff"]')).to_have_attribute("aria-current", "true")
        expect(chat.locator('.aa-chat-msg').first).to_have_class(re.compile("aa-chat-right"))
        messages = by_name["arp-sequence"].locator("[data-seq-message]")
        assert messages.evaluate_all("a=>a.map(e=>e.dataset.seqMessage)") == ["1", "2", "3", "4"]
        expect(messages.nth(2)).to_have_class(re.compile("aa-seq-lost"))
        expect(messages.nth(3)).to_have_class(re.compile("aa-seq-reply"))
        expect(by_name["flow-canonical"]).to_have_attribute("data-flow-connector", "both")
        for value, glyph in enumerate(("👩‍💻", "✈️", "🇯🇵"), 1):
            icons = by_name[f"icon-array-{value}"]
            expect(icons.locator(".aa-icons-grid span")).to_have_count(5)
            expect(icons.locator("[data-icons-off]")).to_have_count(1)
            assert icons.locator(".aa-icons-grid span").all_text_contents() == [glyph] * 5
            expect(icons.locator(".aa-icons-grid")).to_have_attribute("aria-label", re.compile("4/5"))
        assert by_name["card-board"].locator("[data-board-card]").evaluate_all("a=>a.map(e=>e.dataset.boardCard)") == ["c", "a", "b"]
        for relation, formula in (("intersects", "A ∩ B ≠ ∅"), ("contains_all", "B ⊆ A"),
                                  ("equal", "A = B"), ("proper_subset", "A ⊊ B")):
            target = by_name[f"set-relation-{relation}"]
            expect(target).to_have_attribute("data-set-relation", relation)
            expect(target.locator("[data-set-formula]")).to_have_text(formula)
        diagram = by_name["diagram"]
        assert sorted(diagram.locator("[data-diagram-node]").evaluate_all("a=>a.map(x=>x.dataset.diagramNode)")) == ["a", "b", "c", "g", "z"]
        assert sorted(map(tuple, diagram.locator("[data-diagram-edge-source]").evaluate_all(
            "a=>a.map(x=>[x.dataset.diagramEdgeSource,x.dataset.diagramEdgeTarget])"))) == [("a", "g"), ("c", "z")]
        # Real keyboard radio selection for a guide frame; plain still frames remain static.
        radios = by_name["guide-frames"].get_by_role("radio")
        expect(radios).to_have_count(2)
        expect(radios.nth(0)).to_be_checked()
        radios.nth(0).focus()
        radios.nth(0).press("ArrowRight")
        expect(radios.nth(1)).to_be_checked()
        expect(radios.nth(1)).to_have_accessible_name(re.compile("案内後編集"))
        expect(by_name["guide-frames"].locator(".aa-guide > section").nth(1)).to_be_visible()
        for width in (320, 375, 768, 1280):
            page.set_viewport_size({"width": width, "height": 848})
            for theme in ("terminal", "github-like"):
                menu = page.locator('.ui-chrome [data-menu="settings"]')
                if not menu.evaluate("d => d.open"):
                    menu.locator("> summary").click()
                menu.locator("[data-ui-theme-switch]").select_option(theme)
                menu.locator("> summary").click()
                expect(frame.locator("body")).to_have_attribute("data-ui-theme", theme)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                assert frame.locator("body").evaluate("e=>e.ownerDocument.documentElement.scrollWidth <= e.ownerDocument.defaultView.innerWidth + 1")
                for card in cards.all():
                    expect(card).to_be_visible()
            if width == 320:
                scroll = by_name["axis-ltr"].locator("[data-axis-scroll]")
                expect(scroll).to_have_attribute("tabindex", "0")
                scroll.focus()
                scroll.evaluate("e=>e.scrollLeft=0")
                scroll.press("ArrowRight")
                page.wait_for_function("document.querySelector('#rich-markdown-live').contentDocument.activeElement.scrollLeft > 0")
        assert not errors, errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires the staged Pages artifact")
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["terminal", "github-like"])
def test_rich_markdown_live_esm_terminal_prompt_text_art_roundtrip(staged_chromium, tmp_path, width, theme):
    """#1245/#1235/#1236: the same native figures survive the actual document editor."""
    import copy
    import ascii_artist as aa
    from scripts.cli_support import rich_markdown as rich

    codec = rich._toon_codec()
    terminal = aa.make_figure("terminal", title="端末監査", command="echo test",
        tabs=[{"label": "端末 A", "active": True}, {"label": "端末 B", "active": False}],
        frames=[{"label": "開始", "lines": ["日本語 ✓"]},
                {"label": "完了", "lines": [{"text": "強調 e\u0301", "strong": True, "tone": "success"}]}],
        log=[{"time": "00:01", "actor": "記録", "text": "ログ日本語", "tone": "danger"}],
        status=[{"key": "result", "value": "PASS", "tone": "success"}])
    # Same static data as the provider's advisor-setup-prompt.toon, not commands.
    prompt = aa.make_figure("prompt", title="Claude Code に貼る指示", target="Claude Code",
        steps=["メインを Sonnet、助言役を Opus にする。", "読み取り専用の Haiku サブエージェントを3つ作る。",
               "CLAUDE.md に「方針確定前・同じエラー2回・完了前に相談」を1行足す。",
               "変更はまず差分で見せ、承認まで編集しない。"],
        guard="実行前にかならず差分を見せる", caption="例示の指示で、この図は実行も検証もしない。")
    boxes = [aa.make_figure("text-art", art="box", title="文字箱 " + font, text="日本語\r\nA  B\n👩‍💻\ne\u0301",
                            style="double", font=font, align="center") for font in ("cell-mono", "mono")]
    tree = aa.make_figure("text-art", art="json-tree", title="JSON 木",
                          data={"本": {"題": "星の地図", "ページ": 240, "貸出中": False, "返却日": None}, "棚": ["A-3", "B-1"]})
    specs = [terminal, prompt, *boxes, tree, aa.make_figure("prompt", title="最小の指示", steps=["一つ目"]),
             aa.make_figure("terminal", title="最小端末"),
             aa.make_figure("prompt", title="上限の指示", target="対象" * 60,
                            steps=[f"境界手順 {i:02d}" for i in range(1, 12)] + ["長文" + "あ" * 398],
                            guard="確認" * 200)]
    edited = copy.deepcopy(specs)
    edited[0]["data"]["tabs"][0]["active"] = False
    edited[0]["data"]["tabs"][1]["active"] = True
    edited[0]["data"]["log"][0]["text"] = "更新ログ 日本語"
    edited[0]["data"]["frames"][1]["lines"][0]["text"] = "更新強調 e\u0301"
    edited[1]["data"]["steps"][2] = "変更しない記号: <>&, e\u0301"
    edited[1]["data"]["guard"] = "確認前に実行しない ✓"
    for i in (2, 3):
        edited[i]["data"]["text"] = "変更 日本語\r\nA  B\n👩‍💻\ne\u0301"
    edited[4]["data"]["data"]["本"]["ページ"] = 241

    def manuscript(figures):
        return "# TOON 監査\n\n" + "\n".join(
            "~~~toon\n" + aa.figure_toon(aa.validate_figure(f), toon=codec) + "~~~\n" for f in figures)

    source = manuscript(edited)
    compare_clipboard = width == 320 and theme == "terminal"
    if compare_clipboard:
        # Same host composition and canonical figure owners, not a second terminal renderer.
        plain, ansi = (rich.render_terminal(source, color=color, width=80) for color in (False, True))
        sgr = re.compile(r"\x1b\[[0-9;]*m")
        assert not sgr.search(plain) and sgr.search(ansi) and sgr.sub("", ansi) == plain
        for figure in edited:
            assert aa.figure_text(figure) in plain

    def ordered(text, markers):
        cursor = 0
        for marker in markers:
            cursor = text.index(marker, cursor) + len(marker)

    with staged_chromium.new_context(viewport={"width": width, "height": 900}, accept_downloads=True,
                                    permissions=["clipboard-read", "clipboard-write"] if compare_clipboard else []) as context:
        page = context.new_page()
        if compare_clipboard:
            _stub_device_reader(page)  # actual reader; only the device audio boundary is stubbed
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        assert page.goto(os.environ["STUDIO_ORIGIN"] + "/tools/#better-than-word").ok
        page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
        gear = page.locator('.ui-chrome [data-menu="settings"]')
        gear.locator(":scope > summary").click()
        gear.locator("[data-ui-theme-switch]").select_option(theme)
        gear.locator(":scope > summary").click()
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        page.locator("#rich-markdown-workspace details > summary").first.click()
        editor = page.locator("#rich-markdown-source")
        frame = page.frame_locator("#rich-markdown-live")

        def verify(figures, *, copied=False):
            terms = frame.locator("figure.aa-term")
            expect(terms).to_have_count(2, timeout=PYODIDE_BOOT_TIMEOUT_MS)
            term = terms.first
            expect(terms.last.locator("figcaption")).to_have_text("最小端末")
            assert terms.last.locator(".aa-term-frames,.aa-term-log").count() == 0
            data = figures[0]["data"]
            assert term.locator(".aa-tabs>span").all_text_contents() == [x["label"] for x in data["tabs"]]
            expect(term.locator(".aa-tabs>[aria-current=true]")).to_have_text(next(x["label"] for x in data["tabs"] if x["active"]))
            expect(term.locator(".aa-term-cmd code")).to_have_text(data["command"])
            assert term.locator(".aa-term-frames>li>b").all_text_contents() == ["開始 1/2", "完了 2/2"]
            expect(term.locator(".aa-term-frames strong")).to_have_text(data["frames"][1]["lines"][0]["text"])
            expect(term.locator(".aa-term-log li span")).to_have_text(data["log"][0]["text"])
            expect(term.locator(".aa-term-status li b")).to_have_text("PASS")
            # Terminal tabs are authored labels, not a second interactive tab state.
            # The terminal's frame strip is an actual keyboard-focusable scroll area.
            frames = term.locator(".aa-term-frames")
            expect(frames).to_have_attribute("tabindex", "0")
            frames.focus()
            assert frames.evaluate("e=>e===e.ownerDocument.activeElement")
            frames.press("End")
            page.wait_for_timeout(250)  # native scroll-snap settles before testing horizontal arrows
            if frames.evaluate("e=>e.scrollLeft") <= 0:
                for _ in range(4):
                    frames.press("ArrowRight")
            page.wait_for_function("""()=>{const e=document.querySelector('#rich-markdown-live').contentDocument
                .querySelector('.aa-term-frames');return e.scrollWidth>e.clientWidth&&e.scrollLeft>0}""", timeout=5000)
            ordered(term.aria_snapshot(), ["echo test", "開始 1/2", "日本語 ✓", "完了 2/2",
                data["frames"][1]["lines"][0]["text"], "ログ", data["log"][0]["text"], "状態", "result PASS"])

            prompts = frame.locator("figure.aa-prompt")
            expect(prompts).to_have_count(3)
            for i, f in enumerate((figures[1], figures[5], figures[7])):
                d, q = f["data"], prompts.nth(i)
                expect(q.locator("figcaption")).to_contain_text(d["title"])
                if d.get("target"):
                    expect(q.locator("figcaption")).to_contain_text(d["target"])
                assert q.locator("ol li").all_text_contents() == d["steps"]
                if d.get("guard"):
                    expect(q.locator(".aa-prompt-guard")).to_have_text(d["guard"])
                ordered(q.aria_snapshot(), [*d["steps"], *([d["guard"]] if d.get("guard") else [])])
                assert q.locator("button,input,script,img").count() == 0

            arts = frame.locator("figure.aa-text-art")
            expect(arts).to_have_count(3)
            for i, f in enumerate(figures[2:5]):
                pre = arts.nth(i).locator("pre")
                expected = aa.figure_text(f).split("\n", 1)[1]
                assert pre.text_content() == expected
                if i == 0:
                    widths = pre.evaluate(r"""e=>{let rows=[0];for(const n of e.childNodes){
                        if(n.nodeType===3){for(const c of n.textContent)if(c==='\n')rows.push(0)}
                        else rows[rows.length-1]+=parseFloat(n.style.width)||0}return rows}""")
                    assert widths == [aa.display_width(line) for line in expected.split("\n")]
                    # Same range-edge geometry used by the existing public Examples check.
                    pre.scroll_into_view_if_needed()
                    geometry = pre.evaluate(r"""box=>{
                      const rows=[[]];for(const c of box.childNodes){
                        if(c.nodeType===Node.TEXT_NODE){for(const v of c.textContent)if(v==='\n')rows.push([])}
                        else if(c.tagName==='SPAN')rows.at(-1).push(c)}
                      const endpoint=(span,last)=>{const n=span.firstChild,r=box.ownerDocument.createRange(),i=last?n.length-1:0;
                        r.setStart(n,i);r.setEnd(n,i+1);const q=r.getBoundingClientRect();return last?q.right:q.left};
                      const ends=rows.map(row=>[endpoint(row[0],false),endpoint(row.at(-1),true),row[0].getBoundingClientRect().top]);
                      const spread=a=>Math.max(...a)-Math.min(...a);
                      return {left:spread(ends.map(x=>x[0])),right:spread(ends.map(x=>x[1])),
                        pitch:ends.slice(1).map((x,i)=>x[2]-ends[i][2]),
                        height:parseFloat(box.ownerDocument.defaultView.getComputedStyle(box).lineHeight)}
                    }""")
                    assert geometry["left"] <= 1 and geometry["right"] <= 1, geometry
                    assert all(abs(pitch - geometry["height"]) <= 1 for pitch in geometry["pitch"]), geometry
                if i == 1:
                    assert pre.locator("span").count() == 0
                if copied and i in (0, 1):
                    pre.evaluate("""e=>{const sel=e.ownerDocument.getSelection();sel.removeAllRanges();
                        const r=e.ownerDocument.createRange();r.selectNodeContents(e);sel.addRange(r)}""")
                    page.keyboard.press("Control+c")
                    assert page.evaluate("navigator.clipboard.readText()") == expected
                    pre.evaluate("e=>e.ownerDocument.getSelection().removeAllRanges()")
            assert "\x1b" not in frame.locator("body").inner_html()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")

        editor.fill(manuscript(specs))
        verify(specs)
        editor.fill(source)
        expect(frame.locator(".aa-term-log li span")).to_have_text("更新ログ 日本語", timeout=WARM_PYODIDE_TIMEOUT_MS)
        verify(edited, copied=compare_clipboard)
        save = page.locator('.ui-chrome [data-menu="save"]')
        save.locator(":scope > summary").click()
        with page.expect_download(timeout=60000) as download:
            save.locator('[data-chrome-action="toon"]:visible').click()
        payload = Path(download.value.path()).read_bytes()
        assert b"\x1b" not in payload
        document = codec.loads(payload.decode("utf-8"))
        assert document["schema"] == "portfolio-site-toon/1"
        figures = [aa.parse_figure(codec.dumps(part["value"]), input_format="toon", toon=codec)
                   for pg in document["pages"] for part in pg["parts"] if part["kind"] == "toon"]
        assert figures == [aa.validate_figure(f) for f in edited]
        path = tmp_path / "audit.toon"
        path.write_bytes(payload)
        assert page.reload().ok
        page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('.ui-chrome[data-js]')")
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        opening = page.locator('.ui-chrome [data-menu="open"]')
        opening.locator(":scope > summary").click()
        picker = opening.locator('input[accept^=".xml,"]')
        with page.expect_file_chooser() as chosen:
            picker.locator("..").click()
        assert chosen.value.element.evaluate("e=>e.isConnected")
        chosen.value.set_files(str(path))
        expect(page.locator("#rich-markdown-source")).to_have_value(source, timeout=PYODIDE_BOOT_TIMEOUT_MS)
        expect(frame.locator(".aa-term-log li span")).to_have_text("更新ログ 日本語", timeout=WARM_PYODIDE_TIMEOUT_MS)
        verify(edited, copied=compare_clipboard)
        if compare_clipboard:
            # The common speaker reads the canonical article, never the user's
            # draft or an imported prompt. Their accessibility order is tested above.
            gear = page.locator('.ui-chrome [data-menu="settings"]')
            gear.locator(":scope > summary").click()
            gear.locator("[data-ui-read-voice]").select_option("fixture-ja")
            gear.locator(":scope > summary").click()
            intro = page.locator("#better-than-word [data-ui-read-source]")
            expect(intro).to_have_count(1)
            page.locator("[data-ui-read-start]").click()
            page.wait_for_function("voiceFixture.spoken.length>0")
            page.evaluate("voiceFixture.active?.onend?.()")
            page.wait_for_function("voiceFixture.spoken.length===2")
            spoken = page.evaluate("voiceFixture.spoken")
            assert "".join(spoken) == intro.text_content()
            assert all("TOON 監査" not in sentence and "更新ログ" not in sentence for sentence in spoken)
            page.locator("[data-ui-read] [data-read=stop]").click()
            expect(page.locator("[data-ui-read]")).to_have_attribute("data-state", "off")
            assert page.locator("#rich-markdown-source").input_value() == source
        assert not errors


@pytest.mark.skipif(not os.environ.get("STUDIO_ORIGIN"), reason="Requires staged Pages and pinned Python/Plotly runtimes")
@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["github-like", "terminal"])
def test_model_studio_explicit_rig_tab_lazy_calculation_save_history(molecule_chromium, width, theme):
    """The existing board/card tab lifecycle also owns the optional explicit rig; no camera or inferred rotations."""
    from ironlib.json_structure import parse_toon, dump_toon
    import math
    origin = os.environ["STUDIO_ORIGIN"]
    with molecule_chromium.new_context(viewport={"width":width,"height":848}, has_touch=width<500, accept_downloads=True) as context:
        page=context.new_page()
        requests, errors = [], []
        page.on("request", lambda req: requests.append(req.url))
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script("""window.rigCameraCalls=0;
          if(navigator.mediaDevices?.getUserMedia){const get=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
            navigator.mediaDevices.getUserMedia=(...args)=>{rigCameraCalls++;return get(...args);};}
          window.heldRig={hold:false}; const post=Worker.prototype.postMessage;
          Worker.prototype.postMessage=function(message,...args){
            if(heldRig.hold&&Array.isArray(message)&&message[1]==="invoke_json"&&message[2]?.[0]==="board_studio"&&message[2]?.[1]==="rig_figure"){
              heldRig.hold=false;heldRig.release=()=>post.call(this,message,...args);return;}
            return post.call(this,message,...args);};""")
        page.goto(f"{origin}/tools/#model-studio")
        expect(page.locator("#model-status")).to_have_text("✅ 描画しました。", timeout=30000)
        page.locator("[data-ui-theme-switch]").first.evaluate("(e,t)=>{e.value=t;e.dispatchEvent(new Event('change',{bubbles:true}));}", theme)
        mesh = page.locator("#model-source").input_value()
        before=workspace_record(page)
        page.locator("#model-furnish").click()
        expect(page.locator("#model-status")).to_contain_text("家具を並べました")
        _model_history(page, "undo");assert workspace_record(page)==before
        page.locator("#model-board summary").click()
        expect(page.locator("#model-undo")).to_have_attribute("data-chrome-history","undo")
        expect(page.locator("#model-rig-undo")).not_to_have_attribute("data-chrome-history","undo")
        tab=lambda i:page.locator(f'label[for="ui-tabs-model-board-games-{i}"]').click()
        # Warm the existing board-only worker: provider source is not fetched.
        with page.expect_download(timeout=PYODIDE_BOOT_TIMEOUT_MS):
            page.locator("#model-board-save").click()
        assert not any("/model-board/rig.json" in url for url in requests)
        tab(2)
        expect(page.locator("#model-rig-undo")).to_have_attribute("data-chrome-history","undo")
        expect(page.locator("#model-undo")).not_to_have_attribute("data-chrome-history","undo")
        assert not any("/model-board/rig.json" in url for url in requests)
        source,status,apply,save=(page.locator("#model-rig-"+key) for key in ("source","status","apply","save"))
        original=source.input_value()
        def ready():
            expect(status).to_contain_text("骨格を計算しました",timeout=PYODIDE_BOOT_TIMEOUT_MS)
        graph=page.locator("#model-rig-view .rig-graph:not(.rig-pending)")
        def coords():return graph.evaluate("g=>[g.data[1].x,g.data[1].y,g.data[1].z]")
        apply.click();ready()
        assert any("/model-board/rig.json" in url for url in requests)
        assert coords()[0][3]==2
        changed=parse_toon(original);changed["joints"][0]["angles_rad"]=[0,0,math.pi/2];changed=dump_toon(changed)
        source.fill(changed);apply.click();ready()
        assert coords()[0][3]==pytest.approx(1) and coords()[1][3]==pytest.approx(1)
        _model_history(page, "hold")
        _model_history(page, "undo");ready();assert coords()[0][3]==2
        _model_history(page, "redo");ready();assert coords()[1][3]==pytest.approx(1)
        _model_history(page, "undo");ready()
        _model_history(page, "restore");ready();assert coords()[1][3]==pytest.approx(1)
        source.fill("schema: invalid\n");apply.click()
        expect(status).to_contain_text("更新できません",timeout=WARM_PYODIDE_TIMEOUT_MS)
        assert coords()[1][3]==pytest.approx(1)
        expect(save).to_be_disabled()
        source.fill(changed);apply.click();ready()
        with page.expect_download() as download:save.click()
        assert Path(download.value.path()).read_text()==changed
        page.locator("#model-rig-file").set_input_files({"name":"rig.toon","mimeType":"text/plain","buffer":original.encode()})
        expect(source).to_have_value(original,timeout=PYODIDE_BOOT_TIMEOUT_MS)
        ready();assert coords()[0][3]==2
        # Hold a real worker request, switch the existing tab, and release the stale request.
        page.evaluate("heldRig.hold=true")
        source.fill(changed);apply.click()
        page.wait_for_function("typeof heldRig.release==='function'", timeout=PYODIDE_BOOT_TIMEOUT_MS)
        tab(0);expect(graph).to_be_hidden()
        page.evaluate("heldRig.release()")
        expect(page.locator("#model-undo")).to_have_attribute("data-chrome-history","undo")
        page.locator("#model-furnish").click()
        expect(page.locator("#model-status")).to_contain_text("家具を並べました")
        _model_history(page, "undo");assert workspace_record(page)==before
        expect(page.locator("#model-rig-undo")).not_to_have_attribute("data-chrome-history","undo")
        tab(2);expect(graph).to_be_visible();assert coords()[0][3]==2
        assert source.input_value()==changed
        apply.click();ready();assert coords()[1][3]==pytest.approx(1)
        page.locator("#model-board summary").click()
        expect(page.locator("#model-undo")).to_have_attribute("data-chrome-history","undo")
        page.locator("#model-board summary").click()
        expect(page.locator("#model-rig-undo")).to_have_attribute("data-chrome-history","undo")
        page.evaluate("location.hash='home'");page.wait_for_function("uiViews.current==='home'")
        page.evaluate("location.hash='model-studio'");page.wait_for_function("uiViews.current==='model-studio'")
        assert page.locator("#model-source").input_value()==mesh and page.evaluate("rigCameraCalls")==0
        assert not errors and page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")

@pytest.mark.parametrize("width,theme", [(320,"modern"),(1280,"github-like")])
def test_unit_studio_exact_arithmetic_native_toon(staged_chromium, request, width, theme):
    origin = os.environ.get("STUDIO_ORIGIN") or request.getfixturevalue("studio_origin")
    with staged_chromium.new_context(viewport={"width": width, "height": 900}) as context:
        page = context.new_page()
        errors, requested = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: requested.append(request.url))
        assert page.goto(f"{origin}/tools/#unit-studio").ok
        settings = page.locator('#tools-chrome [data-menu="settings"]')
        settings.locator(":scope > summary").click()
        settings.locator("[data-ui-theme-switch]").select_option(theme)
        settings.locator(":scope > summary").click()
        page.locator("#unit-studio-expr").fill("1 kg")
        page.locator("#unit-studio-run").click()
        expect(page.locator("#unit-studio-shown")).to_contain_text("= 1", timeout=120_000)
        assert not any("unit-studio/python.json" in url for url in requested)
        page.locator("#unit-studio-formulas > summary").click()
        page.locator('label[for="ui-tabs-unit-formulas-1"]').click()
        form = page.locator("[data-unit-exact]")
        expect(form).to_be_visible()
        assert not any("unit-studio/python.json" in url for url in requested)
        out = form.locator("[data-exact-result]")
        submit = form.locator("button[type=submit]")
        if width == 320:
            held = []
            page.route("**/unit-studio/python.json", lambda route: held.append(route))
            with page.expect_request("**/unit-studio/python.json", timeout=120_000):
                submit.click()
            page.locator('label[for="ui-tabs-unit-formulas-0"]').click()
            expect(form).not_to_be_visible()
            page.locator('label[for="ui-tabs-unit-formulas-1"]').click()
            expect(form.locator("[role=status]")).to_contain_text("停止しました")
            expect(submit).to_be_enabled()
            expect(out).to_have_text("")
            page.unroute("**/unit-studio/python.json")
            for route in held:
                try:
                    route.continue_()
                except Exception:
                    pass  # Worker already closed; its late reply must not be displayed.
        submit.click()
        expect(out).to_contain_text("rank: 2", timeout=120_000)
        assert any("unit-studio/python.json" in url for url in requested)
        samples = form.locator("[data-exact-example]")
        for value, shown in (("1", "rank: 1"), ("2", "absolute: 1/9"), ("3", "valuation_text: +infinity")):
            samples.select_option(value)
            expect(out).to_have_text("")
            submit.click()
            expect(out).to_contain_text(shown, timeout=120_000)
        source = form.locator("[data-exact-source]")
        source.fill('operation: rank\nprime: 2\nmatrix[2]:\n  - [2]: "9007199254740993","0"\n  - [2]: "0","2"\n')
        submit.click()
        expect(out).to_contain_text("rank: 1")
        source.fill('operation: rank\nprime: 3\nmatrix[1]:\n  - [1]: 1/3\n')
        expect(out).to_have_text("")
        submit.click()
        expect(form.locator("[role=status]")).to_contain_text("確かめて")
        expect(out).to_have_text("")
        page.locator('label[for="ui-tabs-unit-formulas-0"]').click()
        expect(form).not_to_be_visible()
        page.locator("#unit-studio-expr").fill("2 kg")
        page.locator("#unit-studio-run").click()
        expect(page.locator("#unit-studio-shown")).to_contain_text("= 2", timeout=120_000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        assert not errors, errors


@pytest.mark.parametrize("engine", os.environ.get("STUDIO_BROWSERS", "chromium").split(","))
def test_rich_markdown_live_esm_shared_print_recovers_images_and_frames(engine, playwright):
    """Both common print callers use this source; actual image/CSP/frame behavior, native print dialog doubled."""
    from playwright.sync_api import Error as PlaywrightError
    root = Path(__file__).resolve().parents[1]
    shared = runpy.run_path(str(root / "tools/rich_markdown.py"))["PAGED_SAVE_JS"]
    # The only import is the existing download helper, not part of printing.
    imported = "import { downloadText } from './vendor/pswb/js/records.js';"
    assert shared.count(imported) == 1
    source = shared.replace(imported, "", 1)
    own = {"executable_path": os.environ["STUDIO_CHROME"]} if engine == "chromium" and os.environ.get("STUDIO_CHROME") else (
        {"channel": "chromium"} if engine == "chromium" else {})
    with getattr(playwright, engine).launch(**own) as launched, launched.new_context() as context:
        page = context.new_page()
        forbidden, errors = [], []
        page.on("pageerror", lambda error: errors.append(error.message))
        page.route("https://print-test.invalid/**", lambda route: (forbidden.append(route.request.url), route.abort()))
        page.set_content("<main>Print fixture</main>")
        page.clock.install()
        page.add_script_tag(content=source + "\nwindow.printFixture = {printDocument,pagedDocument};")
        page.evaluate("""() => {
          const make = document.createElement.bind(document);
          window.printCalls = []; window.printMode = 'afterprint'; window.printMedia = false; window.held = false;
          document.createElement = (tag, ...args) => {
            const element = make(tag, ...args);
            if (tag === 'iframe') {
              const mode = window.printMode;
              element.addEventListener('load', () => {
                const win = element.contentWindow;
                win.focus = () => {};
                const media = win.matchMedia.bind(win);
                win.matchMedia = query => query === 'print' ? {matches: window.printMedia} : media(query);
                if (mode === 'held') win.HTMLImageElement.prototype.decode = () => {
                  window.held = true; return new Promise(() => {});
                };
                win.print = () => {
                  window.printCalls.push({mode, images:[...element.contentDocument.images].map(i => i.naturalWidth),
                                        sandbox:element.getAttribute('sandbox')});
                  if (mode === 'afterprint') win.dispatchEvent(new win.Event('afterprint'));
                  if (mode === 'throw') throw Error('native print refused');
                };
              }, {once:true});
            }
            return element;
          };
        }""")
        pixel = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aPfcAAAAASUVORK5CYII="
        pages = (f'<p>Document</p><img src="data:image/png;base64,{pixel}">'
                 '<img src="data:image/png;base64,broken"><img src="https://print-test.invalid/blocked.png">')
        page.evaluate("pages => printFixture.printDocument(printFixture.pagedDocument(pages,''))", pages)
        assert page.evaluate("printCalls") == [{"mode": "afterprint", "images": [1, 0, 0],
                                                 "sandbox": "allow-same-origin allow-modals"}]
        expect(page.locator('iframe[title="PDF 印刷"]')).to_have_count(0)
        assert not forbidden  # the existing frame CSP still blocks the external image
        # A browser without afterprint reclaims only after the print media is no longer active.
        page.evaluate("""() => {
          printMode='cancel'; printMedia=true;
          return printFixture.printDocument(printFixture.pagedDocument('<p>Cancel</p>',''));
        }""")
        expect(page.locator('iframe[title="PDF 印刷"]')).to_have_count(1)
        page.clock.fast_forward(60001)
        expect(page.locator('iframe[title="PDF 印刷"]')).to_have_count(1)
        page.evaluate("printMedia=false")
        page.clock.fast_forward(60001)
        expect(page.locator('iframe[title="PDF 印刷"]')).to_have_count(0)
        # A second print cancels an older preparation that cannot finish decoding.
        page.evaluate("""pages => {
          printMode='held';
          window.firstPrint=printFixture.printDocument(printFixture.pagedDocument(pages,''));
        }""", pages)
        page.wait_for_function("held")
        page.evaluate("""async () => {
          printMode='afterprint';
          await Promise.all([firstPrint, printFixture.printDocument(printFixture.pagedDocument('<p>Latest</p>',''))]);
        }""")
        assert page.evaluate("printCalls.map(call=>call.mode)") == ["afterprint", "cancel", "afterprint"]
        expect(page.locator('iframe[title="PDF 印刷"]')).to_have_count(0)
        page.evaluate("printMode='throw'")
        with pytest.raises(PlaywrightError, match="native print refused"):
            page.evaluate("printFixture.printDocument(printFixture.pagedDocument('<p>Error</p>',''))")
        expect(page.locator('iframe[title="PDF 印刷"]')).to_have_count(0)
        assert not errors and not forbidden
