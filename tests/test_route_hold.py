"""🎞️ /tools/ route changes that cannot show the next view at once (#841): the view that was shown stays, dimmed and
inert, until a 🪶 deferred view (template[data-src]) is fetched or a framed view's frame (📽️ slide-studio) has loaded, instead of
the dark page with "⏳ 読み込み中"; the 📚 menu of the view left closes at once."""
import importlib.util
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def pages():
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def site(pages):
    folder = Path(tempfile.mkdtemp(prefix='route-hold-'))
    pages.stage_once(folder)
    return folder


def test_route_hold_script_is_in_the_tools_head_before_views_js(pages, site):
    shell = (site / pages.SHELL_PAGE).read_text(encoding='utf-8')
    script = '<script>' + pages.ROUTE_HOLD_JS.strip() + '</script>'
    assert shell.count(script) == 1
    assert shell.count('<style>' + pages.ROUTE_HOLD_CSS + '</style>') == 1
    assert shell.index(script) < shell.index('</head>') < shell.index('/* PSWB views:')   # 🎞️ its hashchange listener runs before views.js routes
    assert 'data-route-hold' not in (site / 'index.html').read_text(encoding='utf-8')   # the front page has no views to hold


def visible_views(page):
    return page.evaluate("[...document.querySelectorAll('[data-ui-view]')].filter(v => !v.hidden).map(v => v.id)")


def held_view(page):
    return page.evaluate("document.querySelector('[data-ui-view][data-route-hold]')?.id ?? null")


def wait_for_view(page, name):
    # The provider's route and chrome events are independent: framed views
    # can become current before the frame is ready and the old view is released.
    page.wait_for_function("""name => {
      const view = document.getElementById(name);
      const visible = [...document.querySelectorAll('[data-ui-view]')].filter(v => !v.hidden);
      return globalThis.uiViews?.current === name && window.routeHoldChromeView === name
        && !document.documentElement.dataset.uiViewLoading
        && !document.querySelector('[data-ui-view][data-route-hold]')
        && visible.length === 1 && visible[0] === view && !view.inert;
    }""", arg=name)


def open_view(page, origin, pages, name):
    page.add_init_script("""document.addEventListener('ui-chrome-view', event => {
      window.routeHoldChromeView = event.detail?.name;
    });""")
    page.goto(f"{origin}/{pages.SHELL_PAGE}#{name}")
    wait_for_view(page, name)


def test_deferred_view_keeps_the_previous_view_until_it_is_ready(pages, site):
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    with serve_static(site) as origin, sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chromium')
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 937})
            open_view(page, origin, pages, 'maps')
            library = page.locator('#tools-chrome .ui-world-side > details[data-menu="tool"]').filter(has=page.locator('summary', has_text='📚'))
            held = []
            page.route('**/views/worlds.html', lambda route: held.append(route))
            with page.expect_request('**/views/worlds.html'):
                page.evaluate("location.hash = 'worlds'")
            page.wait_for_function("""document.documentElement.dataset.uiViewLoading === 'worlds'
                && document.querySelector('#maps[data-route-hold]') !== null""")
            assert len(held) == 1
            assert held_view(page) == 'maps'
            assert visible_views(page) == ['maps']                                   # 🌑 no dark page with ⏳ meanwhile
            maps = page.locator('#maps')
            sync_api.expect(maps).to_have_attribute('aria-busy', 'true')
            assert maps.evaluate('v => v.inert')
            assert maps.evaluate("v => getComputedStyle(v).opacity") == '0.6'
            assert maps.evaluate('v => v.childNodes.length') > 0
            assert not page.locator('#worlds [data-ui-view-wait]').is_visible()
            held[0].continue_()
            wait_for_view(page, 'worlds')
            assert held_view(page) is None
            assert visible_views(page) == ['worlds']
            assert library.count() == 1
        finally:
            browser.close()


def test_framed_view_keeps_the_previous_view_until_its_frame_loads_and_closes_the_library(pages, site):
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    if not (site / 'tools/views/pdf-studio.html').is_file():
        pytest.skip('PDF studio is not built in this stage')
    with serve_static(site) as origin, sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chromium')
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 937})
            open_view(page, origin, pages, 'pdf-studio')
            library = page.locator('#tools-chrome .ui-world-side > details[data-menu="tool"]').filter(has=page.locator('summary', has_text='📚'))
            library.locator('> summary').click()
            sync_api.expect(library).to_have_attribute('open', '')
            held = []
            page.route('**/slide-studio/**', lambda route: held.append(route))       # 🖼️ the frame's own files wait
            with page.expect_request('**/slide-studio/**'):
                page.evaluate("location.hash = 'slide-studio'")
            page.wait_for_function("""document.querySelector('#slide-studio iframe.ui-view-frame:not([data-ready])') !== null
                && document.querySelector('#pdf-studio[data-route-hold]') !== null""")
            assert held, "the frame's assets must still be intercepted"
            assert held_view(page) == 'pdf-studio'
            assert visible_views(page) == ['pdf-studio']
            assert page.evaluate("uiViews.current") == 'slide-studio'
            pdf = page.locator('#pdf-studio')
            sync_api.expect(pdf).to_have_attribute('aria-busy', 'true')
            assert pdf.evaluate('v => v.inert')
            assert pdf.evaluate("v => getComputedStyle(v).opacity") == '0.6'
            assert pdf.evaluate('v => v.childNodes.length') > 0
            assert not library.evaluate('e => e.open')                                  # 📚 closed on leaving
            assert page.locator('#pdf-studio .library-picker').evaluate('e => e.hidden')   # the folded picker stays folded
            for route in held:
                route.continue_()
            page.unroute('**/slide-studio/**')
            page.wait_for_function("document.querySelector('#slide-studio iframe.ui-view-frame')?.dataset.ready === '1'")
            wait_for_view(page, 'slide-studio')
            assert held_view(page) is None
            assert visible_views(page) == ['slide-studio']
        finally:
            browser.close()


def test_leaving_during_a_held_transition_shows_only_the_new_view(pages, site):
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    with serve_static(site) as origin, sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chromium')
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 937})
            open_view(page, origin, pages, 'maps')
            held = []
            page.route('**/views/worlds.html', lambda route: held.append(route))
            with page.expect_request('**/views/worlds.html'):
                page.evaluate("location.hash = 'worlds'")
            page.wait_for_function("""document.documentElement.dataset.uiViewLoading === 'worlds'
                && document.querySelector('#maps[data-route-hold]') !== null""")
            assert len(held) == 1
            assert held_view(page) == 'maps'
            page.evaluate("location.hash = 'molecule'")                              # ↩️ away before worlds arrives
            page.wait_for_function("uiViews.current === 'molecule'")
            for route in held:
                route.continue_()
            page.wait_for_timeout(1500)
            assert held_view(page) is None
            assert visible_views(page) == ['molecule']
            assert page.evaluate('uiViews.current') == 'molecule'
        finally:
            browser.close()


def test_route_between_ready_inline_views_holds_nothing(pages, site):
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    with serve_static(site) as origin, sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chromium')
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 937})
            open_view(page, origin, pages, 'maps')
            page.evaluate("""() => { window.heldSeen = false;
              new MutationObserver(() => { if (document.querySelector('[data-route-hold]')) window.heldSeen = true; })
                .observe(document.body, {subtree: true, attributes: true, attributeFilter: ['data-route-hold']}); }""")
            # Molecule is now a deferred view in the full staged fixture.
            # Home is the always-inline destination; keep the historical observation
            # window to prove a ready inline change never briefly holds the old view.
            assert page.locator('#home > template[data-src]').count() == 0
            page.evaluate("location.hash = 'home'")
            wait_for_view(page, 'home')
            page.wait_for_timeout(500)
            assert page.evaluate('window.heldSeen') is False
            assert visible_views(page) == ['home']
        finally:
            browser.close()


def test_library_menu_follows_a_held_view_when_it_is_opened_again(pages, site):
    """📚 a joined view that was held (pdf-studio while simulation loaded) comes back with its picker folded away, not
    hidden for good: 📚 lists its rows again instead of "この画面にライブラリはありません"."""
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    if not (site / 'tools/views/pdf-studio.html').is_file():
        pytest.skip('PDF studio is not built in this stage')
    with serve_static(site) as origin, sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chromium')
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 937})
            open_view(page, origin, pages, 'home')
            library = page.locator('#tools-chrome .ui-world-side > details[data-menu="tool"]').filter(has=page.locator('summary', has_text='📚'))
            for view, source in (('pdf-studio', 'pdf-studio-case'), ('simulation', 'simulation-case'), ('pdf-studio', 'pdf-studio-case')):
                page.evaluate("id => { location.hash = id }", view)
                wait_for_view(page, view)
                assert held_view(page) is None
                assert visible_views(page) == [view]
                sync_api.expect(library.locator(f'[data-library-source="{source}"]')).to_have_count(1)
                assert not library.evaluate('e => e.inert')
                assert library.locator('> summary').get_attribute('aria-disabled') is None
                assert page.locator(f'#{view} .library-picker').evaluate('e => e.hidden')   # folded into 📚, as before
        finally:
            browser.close()
