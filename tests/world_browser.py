"""Required Chromium contract for the 🌍 world (scripts/world.py), kept thin until the world is rebuilt: python tests/world_browser.py -v.

``AreaTests`` opens each area of the staged 🧰 page (🌍 村 · 🏫 Quiz School · 🗼 パラレル東京 · 🎡 Reverse London · 🥖 Fake Paris ·
🏮 せやかて大阪 · 🏯 世界の尾張, from ``world_shell.SPACES``): its name, its map and floor, a picked player, its HUD, no overflow, no error.
``ToolChromeTests`` records the tool chrome's ⭐ and 🌐 run (CI on main commits the GIF to docs/evidence/tools-chrome.gif).
Invoked explicitly by the browser CI job; missing Playwright/browser is an error. PSWB_CHROME may name a local Chrome.
"""
from contextlib import ExitStack
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import expect, sync_playwright

from btk import serve_static
from btklib import gif_recorder

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import world as W  # noqa: E402  (scripts/world.py: the engine and the specs)
from world_shell import SPACES  # noqa: E402  (route → (spec, label): the seven areas)
import pysaiyanweboo as ui  # noqa: E402  (the pinned web UI: the tool page's chrome and add_part)
from pswlib import page as psw_page
from scripts.cli_support import load_module  # noqa: E402  (world.py put the repository root on sys.path)

# What each area shows once a player is picked, beyond the player itself (the games' HUDs).
HUD = {"world": ".ui-rpg-hud", "london": ".ui-rpg-hud", "paris": ".ui-rescue-hud", "osaka": ".ui-detective-hud", "nagoya": "[data-rpg-fame-btn]"}
JOURNAL = {"world": "[data-rpg-journal-btn]", "paris": "[data-rescue-journal-btn]", "osaka": "[data-detective-journal-btn]"}


def setUpModule():
    # One driver/browser per process; each test still owns a fresh context.
    global _world_browser, _world_resources
    with ExitStack() as resources:
        driver = resources.enter_context(sync_playwright())
        browser = gif_recorder.launch_chromium(driver)
        resources.callback(browser.close)
        _world_browser = browser
        _world_resources = resources.pop_all()


def tearDownModule():
    try:
        if _world_browser.contexts:
            raise AssertionError("World tests left browser contexts open")
    finally:
        _world_resources.close()


class PhotoWorldTests(unittest.TestCase):
    def test_real_floor_accepts_chosen_photo_without_camera_request(self):
        import base64
        spec={"schema":"world/1","id":"photo-only","floors":[{"id":"real","label":"R","width":128,"height":128,"tile":32,"real":True,"player":{"emoji":"🙂","x":48,"y":48},"spots":[{"id":"a","label":"A","x":64,"y":64,"body":"b"}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp,"index.html").write_text(W.world_document(spec),encoding="utf-8")
            with serve_static(tmp) as origin, _world_browser.new_context(viewport={"width":390,"height":800}) as context:
                context.add_init_script("""(()=>{
                  window.cameraRequests=0;window.revoked=[];
                  Object.defineProperty(navigator,'mediaDevices',{configurable:true,value:{getUserMedia:()=>{cameraRequests++;throw Error('camera forbidden')}}});
                  const revoke=URL.revokeObjectURL.bind(URL);URL.revokeObjectURL=value=>{revoked.push(value);revoke(value)};
                })()""")
                page=context.new_page();page.goto(origin+"/index.html")
                picker=page.locator(".ui-world-pick-grid [data-emoji]")
                if picker.count() and picker.first.is_visible():picker.first.click()
                more=page.locator('[data-menu="more"]')
                def show():
                    if not more.locator(":scope > summary").evaluate("el=>el.parentElement.open"):more.locator(":scope > summary").click()
                    page.locator(".ui-world-real").click()
                    expect(page.locator(".ui-world-ask")).to_be_visible()
                    expect(page.locator(".ui-world-ask [data-t=camera]")).to_have_count(0)
                show()
                picture=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGZQAAAAASUVORK5CYII=")
                with page.expect_file_chooser() as chosen:
                    page.locator(".ui-world-ask [data-t=photo]").click()
                chosen.value.set_files({"name":"chosen.png","mimeType":"image/png","buffer":picture})
                image=page.locator(".ui-real")
                expect(image).to_have_count(1)
                self.assertEqual(image.evaluate("el=>el.tagName"),"IMG");url=image.get_attribute("src")
                self.assertTrue(url.startswith("blob:"))
                expect(page.locator("video")).to_have_count(0)
                self.assertEqual(page.evaluate("cameraRequests"),0)
                show();page.locator(".ui-world-ask [data-t=clear]").click()
                expect(image).to_have_count(0);self.assertEqual(page.evaluate("revoked"),[url])
                self.assertEqual(page.evaluate("cameraRequests"),0)


class AreaTests(unittest.TestCase):
    """Each area opens from its #route on the staged 🧰 page and draws: the shell names it, its map and a floor show,
    a picked player stands there with its game's HUD, nothing overflows and no script error or console error is raised."""

    @classmethod
    def setUpClass(cls):
        pages = load_module("project_pages", "scripts/project_pages.py")
        site = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="portfolio-world-", ignore_cleanup_errors=True)))
        pages.stage(site)
        cls.server_url = cls.enterClassContext(serve_static(site))
        cls.browser = _world_browser

    def test_world_place_star_keeps_the_named_target(self):
        """Use the staged world, not the separate tool chrome; saved rows and language share one target."""
        context = self.browser.new_context(viewport={"width": 1280, "height": 800})
        self.addCleanup(context.close)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{self.server_url}/tools/#world")
        space = page.locator('[data-world-space="overworld"]')
        expect(space).to_be_visible()
        space.locator(".ui-world-pick-grid [data-emoji]").first.click()
        spots = space.locator('[data-menu="spots"]')
        spots.locator(":scope > summary").click()
        row = spots.locator('li', has=page.locator('a[href="#overworld-spot-meadow-town"]'))
        target = "🏘️ はじまりの村"
        expect(row.locator("a")).to_contain_text(target)
        star = row.locator(".ui-world-star")
        expect(star).to_have_attribute("aria-label", "お気に入り：" + target)
        expect(star).to_have_attribute("data-label-target", target)
        star.click()
        expect(star).to_have_attribute("aria-pressed", "true")
        # The per-world list is hidden in the integrated site; the common header
        # presents it under the area's named path and reports removals back.
        local = space.locator(".ui-world-favs .ui-world-star")
        expect(local).to_have_count(1)
        expect(local).to_have_attribute("aria-label", "お気に入り：" + target)
        fav = page.locator('.ui-chrome [data-menu="favorites"]')
        fav.locator(":scope > summary").click()
        saved = fav.locator(".ui-world-star")
        expect(saved).to_have_count(1)
        expect(saved).to_have_attribute("aria-label", "お気に入り：🌍 村 › " + target)
        page.locator('.ui-chrome [data-menu="settings"] > summary').click()
        page.locator('.ui-chrome [data-lang]').select_option("en")
        # In the translated view the label uses the displayed place name and
        # remains tied to the same original data-label-target.
        translated = row.locator("a").evaluate("a => a.lastChild.textContent")
        expect(star).to_have_attribute("aria-label", "Favorite: " + translated)
        expect(local).to_have_attribute("aria-label", "Favorite: " + translated)
        expect(star).to_have_attribute("data-label-target", target)
        if not saved.is_visible():
            fav.locator(":scope > summary").click()
        saved_name = saved.locator("..").locator("a").evaluate("a => a.lastChild.textContent")
        expect(saved).to_have_attribute("aria-label", "Favorite: " + saved_name)
        saved.click()
        expect(saved).to_have_count(0)
        expect(local).to_have_count(0)
        expect(star).to_have_attribute("aria-pressed", "false")
        self.assertEqual(errors, [])

    def test_an_area_not_open_yet_is_not_drawn_and_keeps_what_was_saved(self):
        """🪶 #1061: only the opened area is drawn at first, the others start hidden. What an earlier visit or a 復活の呪文 kept for
        one of them (``ui-world:<id>``, here its 🙂) is there when the 🛗 lift opens it."""
        context = self.browser.new_context(viewport={"width": 390, "height": 800})
        self.addCleanup(context.close)
        context.add_init_script("localStorage.setItem('ui-world:school-map', JSON.stringify({avatar: '🐱'}))")
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{self.server_url}/tools/#world")
        first = {}
        for route, (spec, _) in SPACES.items():
            first.setdefault(spec, route)                                           # each section is named by its first area
        self.assertEqual(page.evaluate("""fetch('views/worlds.html').then(r => r.text()).then(t =>
            [...new DOMParser().parseFromString(t, 'text/html').querySelectorAll('[data-world-space]')].map(s => [s.id, s.hidden]))"""),
            [[route, n > 0] for n, route in enumerate(first.values())])
        village, school = page.locator('[data-world-space="overworld"]'), page.locator('[data-world-space="school"]')
        expect(village).to_be_visible()
        expect(school).to_be_hidden()
        village.locator(".ui-world-pick-grid [data-emoji]").first.click()
        village.locator(".ui-world-goto").select_option("#school:classroom")
        expect(page.locator("[data-world-shell]")).to_have_attribute("data-world-route", "school")
        expect(school).to_be_visible()
        expect(village).to_be_hidden()
        expect(school.locator(".ui-world-pick")).to_be_hidden()                    # the kept 🙂 is worn, so nothing is asked again
        player = school.locator(".ui-floor:visible .ui-player")
        expect(player).to_be_visible()
        expect(player.locator("span").first).to_have_text("🐱")
        self.assertEqual(errors, [])

    def area_opens(self, route):
        spec, label = SPACES[route]
        context = self.browser.new_context(viewport={"width": 1280, "height": 800})
        self.addCleanup(context.close)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: message.type == "error" and errors.append(message.text))
        page.goto(f"{self.server_url}/tools/#{route}")
        expect(page.locator("[data-world-shell]")).to_have_attribute("data-world-route", route)
        expect(page.locator("#world-space-name")).to_have_text(label)
        space = page.locator(f'[data-world-space="{spec}"]')
        expect(space).to_be_visible()
        if spec == "cities":
            expect(space.locator(".ui-world-goto")).to_have_value(route)
            expect(space.locator(f'.ui-floor[data-floor="{route}"]')).to_be_visible()
        space.locator(".ui-world-pick-grid [data-emoji]").first.click()
        expect(space.locator(".ui-floor:visible .ui-player")).to_be_visible()
        home = space.locator("[data-home]")
        if home.count() and home.first.is_visible():           # ❓ the world's modal ask: Tab and Shift+Tab stay on its buttons
            home.first.click()
            ask = space.locator(".ui-world-ask [role=dialog][aria-modal=true]")
            expect(ask).to_be_visible()
            for key in ("Tab", "Tab", "Tab", "Shift+Tab", "Shift+Tab", "Shift+Tab"):
                page.keyboard.press(key)
                self.assertTrue(ask.evaluate("card => card.contains(document.activeElement)"), key)
            page.keyboard.press("Escape")
            expect(ask).to_have_count(0)
        if route in HUD:
            expect(space.locator(HUD[route]).first).to_be_visible()
        if route in JOURNAL:                                    # 🪟 one card for every game: the focus goes in, Escape gives it back to the map
            space.locator(JOURNAL[route]).click()
            card = space.locator(".ui-rpg-overlay [role=dialog]")
            expect(card.locator(".ui-rpg-tabs [aria-pressed=true]")).to_have_count(1)
            expect(card).not_to_have_attribute("aria-modal", "true")   # 📜 outside the card stays usable: a non-modal dialog
            expect(card.locator(".ui-rpg-close")).to_be_focused()
            page.keyboard.press("Escape")
            expect(card).to_have_count(0)
            expect(space.locator(".ui-world-view")).to_be_focused()
        self.assertEqual(page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"), 0)
        self.assertEqual(errors, [])


# One test per area, from the shell's own list: a new or renamed area is a new test, not a silent gap.
for _route in SPACES:
    setattr(AreaTests, f"test_{_route}_opens", lambda self, route=_route: self.area_opens(route))


class ToolChromeTests(unittest.TestCase):
    """🧰 The chrome of a tool page (PySaiyanWeBoo's chrome, put on by add_part) on two pages of one site: ☰ this page's own rows with ☆,
    ⭐ and 🌐 that follow to the next tool. Recorded to test-results/tools-chrome/tools-chrome-star-and-language-<UTC>.gif."""
    SPEC = {"board": {"title": "TOOLS", "items": [{"text": "🎞 GIF工房"}, {"text": "🌊 流れの実験室"}]}, "home": "../../index.html#tools",
            "places": [{"label": "🌊 流れの実験室へ", "href": "../flow/index.html"}],
            "tools": {"🗼": {"label": "パラレル都市", "label_en": "Parallel cities", "links": [{"label": "🗼 パラレル東京", "href": "../demos/cities.html"}]}}}

    @classmethod
    def setUpClass(cls):
        def tool(title, parts):
            from pswlib import components as _psw_components
            body = f"<main><h1>{title}</h1>" + "".join(f'<h2>{part}</h2><p style="min-height:480px">{part}…</p>' for part in parts) + "</main>"
            return psw_page.add_part(W.render_document(trusted_html=body, title=title, css=W.bundled_css()), _psw_components.component_parts("chrome", cls.SPEC), at="top")
        cls.pages = {"/tools/gif/": tool("🎞 GIF工房", ["えらぶ", "ならべる", "つくる"]), "/tools/flow/index.html": tool("🌊 流れの実験室", [])}
        cls.browser = _world_browser

    def open(self, path="/tools/gif/", width=1280, height=800, js=True):
        context = self.browser.new_context(viewport={"width": width, "height": height}, java_script_enabled=js)
        self.addCleanup(context.close)
        self.requests = []
        context.route("http://tools.test/**", lambda route: (self.requests.append(route.request.url), route.fulfill(
            content_type="text/html", body=self.pages.get(route.request.url.removeprefix("http://tools.test"), "<main>404</main>")))[1])
        page = context.new_page()
        self.errors = []
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.goto("http://tools.test" + path)
        return page

    def menu(self, page, kind):
        page.click(f'.ui-chrome [data-menu="{kind}"] > summary')
        return page.locator(f'.ui-chrome [data-menu="{kind}"] .ui-world-panel')

    def test_star_and_language_follow_to_the_next_tool_with_a_gif(self):
        page = self.open(width=560, height=480)
        cam = gif_recorder.GifCamera(page)
        cam.hold(600)
        self.assertEqual(page.evaluate("Object.keys(localStorage)"), [])                                          # nothing is kept until asked
        rows = self.menu(page, "spots")
        cam.hold(700)
        rows.locator("li", has_text="つくる").locator(".ui-world-star").click()                                    # ☆ a section of this page
        rows.locator("li").first.locator(".ui-world-star").click()                                                # ☆ the page itself
        self.assertEqual(rows.locator(".ui-world-star").all_inner_texts(), ["★", "☆", "☆", "★", "☆"])
        cam.hold(700)
        favs = self.menu(page, "favorites")
        self.assertEqual([t.replace("\n", "") for t in favs.locator("a").all_inner_texts()], ["🎞 GIF工房 › つくる", "📍🎞 GIF工房"])
        cam.hold(900)
        self.menu(page, "settings")
        cam.hold(500)
        page.select_option(".ui-chrome [data-lang]", "en")
        self.assertEqual(page.get_attribute(".ui-chrome .ui-world-home", "aria-label"), "Home")
        self.assertEqual(page.get_attribute('.ui-chrome [data-menu="tool"] > summary', "title"), "Parallel cities")   # a page's own emoji, its own words
        self.assertEqual(page.get_attribute(".ui-chrome", "lang"), "en")
        cam.hold(700)
        self.menu(page, "spots").locator("a", has_text="流れの実験室へ").click()                                    # the row the page gave leads out
        page.wait_for_url("http://tools.test/tools/flow/index.html")
        page.wait_for_function("() => document.querySelector('.ui-chrome')?.hasAttribute('data-js')")
        cam.hold(600)
        self.assertEqual(page.get_attribute(".ui-chrome .ui-world-home", "aria-label"), "Home")                    # 🌐 followed
        current = page.locator('.ui-chrome .ui-world-spots li[data-here]', has=page.locator('a[aria-current="page"]'))
        expect(current.locator(".ui-world-star")).to_have_attribute("aria-label", "Favorite: 🌊 流れの実験室")   # this tool, not the saved rows above it
        favs = self.menu(page, "favorites")
        self.assertEqual([star.get_attribute("aria-label") for star in favs.locator(".ui-world-star").all()], ["Favorite: 🎞 GIF工房 › つくる", "Favorite: 🎞 GIF工房"])
        self.assertEqual(favs.locator("a").all_inner_texts(), ["🎞 GIF工房 › つくる", "🎞 GIF工房"])                   # ⭐ followed: places of another tool
        cam.hold(900)
        kept = page.evaluate("Object.fromEntries(Object.keys(localStorage).map(k => [k, JSON.parse(localStorage.getItem(k))]))")
        self.assertEqual(kept, {"ui-chrome:tools-chrome": {"lang": "en", "fav": [
            {"href": "/tools/gif/#tools-chrome-part-3", "label": "🎞 GIF工房 › つくる"}, {"href": "/tools/gif/", "label": "🎞 GIF工房"}]}})   # one key, two fields
        favs.locator("a").first.click()                                                                           # ⭐ leads to the starred section
        page.wait_for_url("http://tools.test/tools/gif/#tools-chrome-part-3")
        page.wait_for_function("() => document.querySelector('.ui-chrome')?.hasAttribute('data-js')")
        self.assertLess(page.evaluate("document.querySelector('#tools-chrome-part-3').getBoundingClientRect().top"), 240)
        cam.hold(700)
        self.menu(page, "favorites").locator(".ui-world-star").first.click()                                      # ★ again: gone, here and in ☰
        self.assertEqual(page.evaluate("JSON.parse(localStorage.getItem('ui-chrome:tools-chrome')).fav.map(f => f.href)"), ["/tools/gif/"])
        self.assertEqual(page.locator(".ui-chrome .ui-world-spots .ui-world-star").all_text_contents(), ["★", "☆", "☆", "☆", "☆"])
        cam.hold(600)
        self.assertEqual([url for url in self.requests if not url.startswith("http://tools.test/tools/")], [])    # the chrome asks for nothing
        self.assertEqual(self.errors, [])
        target = gif_recorder.gif_targets(ROOT / "test-results" / "tools-chrome", ["tools-chrome-star-and-language"], run_details=["timestamp"])
        gif = gif_recorder.encode_gif(cam.shots, width=392)
        target["tools-chrome-star-and-language"].write_bytes(gif)
        self.assertEqual(gif[:6], b"GIF89a")


if __name__ == "__main__":
    unittest.main()
