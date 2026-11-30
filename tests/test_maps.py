"""Map sharing and persistent pins in Chromium; the exercised flow also becomes a CI GIF."""
import base64
import json
import re
import runpy
import subprocess
from urllib.parse import parse_qs, urlsplit

import pytest

from test_front_page import ROOT, browser, expect, site  # shared staged site and Chromium


MAP = '#map '                                     # 📍 PySaiyanWeBoo's coordinates part (scripts/map_tool.py gives it Tokyo's points and the words)


def formats(page):
    """The part's "all formats" list as {label: text} (it sits in a closed <details>)."""
    return page.evaluate("() => Object.fromEntries([...document.querySelectorAll('#map [data-out] dt')].map(dt => [dt.textContent, dt.nextElementSibling.textContent]))")


def radio(page, value):
    return page.locator(f'{MAP}input[type="radio"][value="{value}"]')


def test_map_links_pins_share_and_tokyo_with_gif(site, browser):
    import pysaiyanweboo as ui

    frames, passed = [], False
    context = browser.new_context(viewport={'width': 392, 'height': 840},
                                  permissions=['clipboard-read', 'clipboard-write'])
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.route('https://**', lambda route: route.abort())

    def shot(label):
        frames.append({'png': base64.b64encode(page.screenshot()).decode('ascii'),
                       'caption': label, 'ok': True, 'delay': 1200})

    try:
        page.goto(site[1] + '/tools/#maps')
        expect(page).to_have_title('📍 地図URL・座標ピン留め')
        expect(page.get_by_role('heading', level=1)).to_have_text('📍 地図URL・座標ピン留め')
        radio(page, 350).check()
        page.locator(MAP + '[data-place]').select_option('tokyo-kanda')
        expect(page.locator(MAP + '[data-name]')).to_have_value('神田')
        expect(radio(page, 350)).to_be_checked()                                # a place keeps the radius
        point = '35.691800,139.770900'
        google = page.locator(MAP + '[data-open="google"]').get_attribute('href')
        apple = page.locator(MAP + '[data-open="apple"]').get_attribute('href')
        assert parse_qs(urlsplit(google).query) == {'api': ['1'], 'query': [point]}
        assert parse_qs(urlsplit(apple).query)['ll'] == [point]
        page.locator(MAP + '[data-open="google"]').scroll_into_view_if_needed()
        shot('Kanda: point links and a 350 m region')
        page.locator(MAP + '[data-pin]').click()
        expect(page.locator(MAP + '[data-pins-list]')).to_contain_text('神田')
        page.locator(MAP + '[data-pin]').click()  # same coordinate updates rather than duplicating
        assert page.locator(MAP + '[data-pins-list] li').count() == 1
        page.locator(MAP + '[data-copy="link"]').click()
        expect(page.locator(MAP + '[data-note]')).to_have_text('コピーしました。')
        shared = page.evaluate('navigator.clipboard.readText()')
        assert parse_qs(urlsplit(shared).query)['lat'] == ['35.691800']
        assert parse_qs(urlsplit(shared).query)['radius_m'] == ['350']
        page.reload()
        expect(page.locator(MAP + '[data-pins-list]')).to_contain_text('神田')
        page.locator(MAP + '[data-pins-list] button').first.click()
        expect(page.locator(MAP + '[data-name]')).to_have_value('神田')
        expect(radio(page, 350)).to_be_checked()
        expect(page.locator(MAP + '[data-pins-list]')).to_contain_text('半径: 350 m')
        page.locator(MAP + '[data-pins-list]').scroll_into_view_if_needed()
        shot('Pin retained after reload; duplicate pin updates')

        # A recipient's browser opens the coordinate, without silently saving a pin.
        other = browser.new_context()
        try:
            recipient = other.new_page()
            recipient.goto(shared)
            expect(recipient.locator(MAP + '[data-lat]')).to_have_value('35.691800')
            expect(recipient.locator(MAP + '[data-name]')).to_have_value('神田')
            expect(radio(recipient, 350)).to_be_checked()
            assert json.loads(formats(recipient)['範囲データ（JSON）'])['radius_m'] == 350
            expect(recipient.locator(MAP + '[data-pins-list]')).to_have_text('ピンはまだありません。')
        finally:
            other.close()

        place = page.locator(MAP + '[data-open="place"]')
        assert place.get_attribute('target') is None                            # 🌍 the world is a panel of the same screen: no new tab
        place.click()
        expect(page.locator('#worlds .map-point-link')).to_have_count(21)
        assert urlsplit(page.url).path == '/tools/'
        assert set(page.locator('#cities-map .ui-floor').evaluate_all('(floors) => floors.map(f => f.dataset.floor)')) >= {'tokyo', 'london', 'paris'}
        # PSWB asks for the walking avatar on entry; choose it through the normal UI.
        expect(page.locator('#cities-map .ui-world-pick')).to_be_visible()
        page.locator('#cities-map .ui-world-pick-grid [data-emoji]').first.click()
        expect(page.locator('#tokyo-range')).to_contain_text('半径 350 m')
        sheet = page.locator('#cities-spot-tokyo-kanda')
        expect(sheet).to_be_visible()
        shot('Parallel Tokyo: Kanda sheet')
        sheet.get_by_role('link', name='この地点の地図URL・座標ピン留め').click()
        expect(page.locator(MAP + '[data-lat]')).to_have_value('35.691800')
        expect(page.locator(MAP + '[data-place]')).to_have_value('tokyo-kanda')
        expect(radio(page, 350)).to_be_checked()
        page.locator(MAP + '[data-open="google"]').scroll_into_view_if_needed()
        shot('Tokyo sheet returns to the same real coordinates')
        # Native share is verified at its browser API boundary; no external recipient is contacted.
        page.evaluate('Object.defineProperty(navigator,"share",{configurable:true,value:async data=>{window.shared=data}})')
        page.locator(MAP + '[data-share]').click()
        expect(page.locator(MAP + '[data-note]')).to_have_text('共有しました。')
        payload = page.evaluate('window.shared')
        assert google in payload['text'] and apple in payload['text']
        assert '半径: 350 m' in payload['text']
        assert payload['url'] == shared
        page.get_by_role('button', name='解除: 神田').click()
        page.reload()
        expect(page.locator(MAP + '[data-pins-list]')).to_have_text('ピンはまだありません。')
        assert errors == []
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        passed = True
    finally:
        if not passed:
            shot('FAILED: last observed browser state')
            frames[-1]['ok'] = False
        if frames:
            # Reuse the same PSWB encoder as the existing home-screen test and BTK recorder.
            encoder = context.new_page()
            encoder.set_content(ui.gif_recorder_document())
            encoder.evaluate('() => {window.rec=new UiGif.Recorder({width:392,height:840,caption:32})}')
            encoder.evaluate('items => rec.add(items)', frames)
            encoded = encoder.evaluate('() => rec.encodeBase64({})')
            target = ui.gif_targets(ROOT / 'test-results/maps', ['map-links-pins'], run_details=['timestamp'])['map-links-pins']
            target.write_bytes(base64.b64decode(encoded['gif']))
            target.with_suffix('.json').write_text(json.dumps({
                'schema': 'portfolio-map-browser/1', 'status': 'success' if passed else 'failure',
                'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                'browser': browser.version, 'frames': [f['caption'] for f in frames], 'page_errors': errors,
            }, ensure_ascii=False, indent=2), encoding='utf-8')
        context.close()


@pytest.mark.parametrize('lat,lon', [('', '139'), ('NaN', '139'), ('Infinity', '139'), ('91', '139'), ('35', '-181')])
def test_invalid_coordinates_clear_stale_links(site, browser, lat, lon):
    page = browser.new_page()
    try:
        page.goto(site[1] + '/tools/#maps')
        page.locator(MAP + '[data-lat]').fill(lat)
        page.locator(MAP + '[data-lon]').fill(lon)
        expect(page.locator(MAP + '[data-status]')).to_have_text('緯度は−90〜90、経度は−180〜180の数値を入力してください。')
        assert page.locator(MAP + '[data-open="google"]').get_attribute('href') is None
        assert page.locator(MAP + '[data-open="apple"]').get_attribute('href') is None
        expect(page.locator(MAP + '[data-pin]')).to_be_disabled()
        expect(page.locator(MAP + '[data-share-text]')).to_have_value('')
    finally:
        page.close()


def test_maps_url_storage_and_clipboard_fallbacks(site, browser):
    page = browser.new_page()
    try:
        page.add_init_script('''Storage.prototype.setItem=()=>{throw Error('denied')};
            Object.defineProperty(navigator,'clipboard',{value:{writeText:async()=>{throw Error('denied')}}});
            Object.defineProperty(navigator,'share',{value:undefined});''')
        page.goto(site[1] + '/tools/?lat=0&lon=0&name=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E#maps')
        expect(page.locator(MAP + '[data-lat]')).to_have_value('0')
        page.locator(MAP + '[data-pin]').click()
        expect(page.locator(MAP + '[data-pin-storage]')).to_contain_text('保存できません')
        assert page.locator(MAP + '[data-pins-list] img').count() == 0
        page.evaluate("""() => {
            document.execCommand = command => {
                if (command !== 'copy') return false;
                window.fallbackCopy = document.activeElement.value;
                return true;
            };
        }""")
        page.locator(MAP + '[data-copy="apple"]').click()
        expect(page.locator(MAP + '[data-note]')).to_have_text('コピーしました。')
        assert page.evaluate('window.fallbackCopy') == page.locator(MAP + '[data-open="apple"]').get_attribute('href')
        page.evaluate("() => { document.execCommand = () => false; }")
        page.locator(MAP + '[data-share]').click()
        expect(page.locator(MAP + '[data-note]')).to_contain_text('選択したテキスト')
        text = page.locator(MAP + '[data-share-text]')
        expect(text).to_be_focused()
        assert text.evaluate('(field) => field.selectionEnd - field.selectionStart') == len(text.input_value())
        assert '0.000000%2C0.000000' in text.input_value()
        page.locator(MAP + '[data-url]').fill('https://maps.apple.com/?ll=35.6918%2C139.7709&q=Kanda')
        page.locator(MAP + '[data-use-url]').click()
        expect(page.locator(MAP + '[data-place]')).to_have_value('tokyo-kanda')
        page.locator(MAP + '[data-url]').fill('https://maps.app.goo.gl/example')
        page.locator(MAP + '[data-use-url]').click()
        expect(page.locator(MAP + '[data-status]')).to_contain_text('読み取れません')
        page.locator(MAP + '[data-lat]').fill('－９０')
        page.locator(MAP + '[data-lon]').fill('１８０')
        expect(page.locator(MAP + '[data-status]')).to_have_text('有効な座標です。')
        expect(page.locator(MAP + '[data-open="place"]')).to_be_hidden()
        assert '-90.000000%2C180.000000' in page.locator(MAP + '[data-open="google"]').get_attribute('href')
        radio(page, 'custom').check()
        page.locator(MAP + '[data-radius]').fill('350')
        assert json.loads(formats(page)['範囲データ（JSON）'])['radius_m'] == 350
    finally:
        page.close()


@pytest.mark.parametrize('radius', ['', '-1', '0'])
def test_invalid_radius_clears_range_and_disables_pin(site, browser, radius):
    page = browser.new_page()
    try:
        page.goto(site[1] + '/tools/#maps')
        assert '範囲データ（JSON）' in formats(page)
        radio(page, 'custom').check()
        page.locator(MAP + '[data-radius]').fill(radius)
        expect(page.locator(MAP + '[data-pin]')).to_be_disabled()
        shown = formats(page)
        assert '範囲' in shown and '範囲データ（JSON）' not in shown and 'Apple Maps（範囲）' not in shown      # the reason, and no area
        expect(page.locator(MAP + '[data-share-text]')).to_have_value('')
    finally:
        page.close()


@pytest.mark.parametrize('lat,lon,radius,wraps', [(0, 179.99, 3500, True), (90, 0, 100, False)])
def test_range_handles_date_line_and_pole(site, browser, lat, lon, radius, wraps):
    page = browser.new_page()
    try:
        page.goto(site[1] + f'/tools/?lat={lat}&lon={lon}&radius_m={radius}#maps')
        expect(page.locator(MAP + '[data-nearby-count]')).to_contain_text('0件')
        shown = formats(page)
        area = json.loads(shown['範囲データ（JSON）'])
        assert area['radius_m'] == radius
        assert area['bounds']['wraps_antimeridian'] == wraps
        assert -90 <= area['bounds']['south'] <= area['bounds']['north'] <= 90
        apple = parse_qs(urlsplit(shown['Apple Maps（範囲）']).query)
        assert 'spn' not in apple  # a single span cannot describe these two cases
    finally:
        page.close()


def test_nearby_city_handoff_preserves_radius_and_original_area(site, browser):
    page = browser.new_page()
    try:
        page.goto(site[1] + '/tools/?lat=35.68135&lon=139.7665&name=中心&radius_m=350#maps')
        expect(page.locator(MAP + '[data-open="place"]')).to_be_hidden()  # arbitrary centre, rather than an exact city coordinate
        near = page.locator(MAP + '[data-nearby-list]')
        expect(near).to_contain_text('丸の内北口')
        expect(near).to_contain_text('八重洲中央口')
        expect(near).not_to_contain_text('大手町')
        near.get_by_role('link', name='丸の内中央口', exact=False).click()
        page.locator('#cities-map .ui-world-pick-grid [data-emoji]').first.click()
        expect(page.locator('#cities-spot-tokyo-marunouchi-c')).to_be_visible()
        page.locator('#area-return').click()
        expect(page.locator(MAP + '[data-lat]')).to_have_value('35.681350')
        expect(page.locator(MAP + '[data-name]')).to_have_value('中心')
        expect(radio(page, 350)).to_be_checked()
        near.get_by_role('link', name='丸の内中央口', exact=False).click()
        expect(page.locator('#cities-map .ui-world-pick-grid')).to_be_hidden()   # 🧰 one screen: the world kept its walker (no reload)
        page.locator('#cities-spot-tokyo-marunouchi-c .map-point-link').click()
        expect(page.locator(MAP + '[data-lat]')).to_have_value('35.681340')
        expect(radio(page, 350)).to_be_checked()
        radio(page, 0).check()
        assert '範囲データ（JSON）' not in formats(page)
        expect(page.locator(MAP + '[data-nearby]')).to_be_hidden()
    finally:
        page.close()


def test_city_bookmark_restores_spot_and_area(site, browser):
    page = browser.new_page()
    try:
        suffix = '?lat=35.68135&lon=139.7665&name=Centre&radius_m=0#cities-spot-tokyo-kanda'
        assert page.request.get(site[1] + '/tools/maps/tokyo.html').status == 404
        page.goto(site[1] + '/tools/' + suffix)
        page.locator('#cities-map .ui-world-pick-grid [data-emoji]').first.click()
        expect(page.locator('#cities-spot-tokyo-kanda')).to_be_visible()
        page.locator('#area-return').click()
        expect(page.locator(MAP + '[data-name]')).to_have_value('Centre')
        expect(radio(page, 0)).to_be_checked()
    finally:
        page.close()


@pytest.mark.parametrize('width', [390, 1280])
def test_the_world_shows_one_board_its_own_in_the_header(site, browser, width):
    """📟 One board: each space keeps its declared title, clock and "in N min"; the tool board returns for the next tool."""
    world = runpy.run_path(str(ROOT / 'scripts/world.py'))
    spaces = runpy.run_path(str(ROOT / 'scripts/world_shell.py'))['SPACES']
    titles = {route: world['world_validate'](world['example_data'](spaces[route][0]))['board']['title']
              for route in ('world', 'school', 'tokyo', 'nagoya')}
    titles['gif'] = 'TOOLS'
    context = browser.new_context(viewport={'width': width, 'height': 844}, is_mobile=width == 390, has_touch=width == 390)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    shown = """() => [...document.querySelectorAll('.ui-board')].filter(b => b.offsetParent !== null)
                 .map(b => [b.querySelector('strong').textContent, !!b.closest('.ui-chrome')])"""
    try:
        page.goto(site[1] + '/tools/#gif')
        expect(page.locator('.ui-chrome .ui-board strong:visible')).to_have_text('TOOLS')
        for route, title in titles.items():
            page.evaluate(f"location.hash = '#{route}'")
            expect(page.locator('.ui-chrome .ui-board strong:visible')).to_have_text(title)
            assert page.evaluate(shown) == [[title, True]], route
        page.goto('about:blank')
        page.goto(site[1] + '/tools/#school')                                  # straight into a space
        clock = page.locator('.ui-chrome .ui-board:visible [data-clock]')
        expect(clock).to_have_text(re.compile(r'^\d\d:\d\d:\d\d'))
        expect(page.locator('.ui-chrome .ui-board:visible [data-at]').first).to_have_text(re.compile(r'\d'))   # "in N min" goes on
        assert page.evaluate(shown) == [[titles['school'], True]] and not errors
    finally:
        context.close()


def test_the_worlds_follow_the_one_language_of_the_header(site, browser):
    """🌐 One 🌐, the header's: each world takes its language when it loads and on every change, a world's own saved one included;
    the worlds' own 🌐 is not shown inside the Tools screen."""
    context = browser.new_context(viewport={'width': 1280, 'height': 844})
    context.add_init_script("""if (!sessionStorage.getItem('seeded')) {
      localStorage.setItem('ui-world:school-map', JSON.stringify({lang: 'fr'}));        // a language the school kept on its own
      sessionStorage.setItem('seeded', '1');
    }""")
    page = context.new_page()
    langs = "() => [...document.querySelectorAll('.ui-chrome [data-lang], [data-world-space] [data-lang]')].map(s => s.value)"
    try:
        page.goto(site[1] + '/tools/#school')
        expect(page.locator('#school-map .ui-world-home')).to_have_attribute('aria-label', 'このワールドのホーム')   # 🏠 ⚙️ the world's own say so
        expect(page.locator('#school-map [data-menu="settings"] > summary')).to_have_attribute('title', 'このワールドの設定')
        expect(page.locator('.ui-chrome .ui-world-home')).to_have_attribute('aria-label', 'ホーム')
        assert set(page.evaluate(langs)) == {'ja'} and page.locator('[data-world-shell] .ui-world-lang').first.is_hidden()
        page.locator('.ui-chrome [data-menu="settings"] > summary').click()
        page.select_option('.ui-chrome [data-lang]', 'en')
        expect(page.locator('#school-map .ui-world-home')).to_have_attribute('aria-label', "This world's home")
        expect(page.locator('#school-map [data-menu="settings"] > summary')).to_have_attribute('aria-label', "This world's settings")
        expect(page.locator('.ui-chrome .ui-world-home')).to_have_attribute('aria-label', 'Home')
        assert set(page.evaluate(langs)) == {'en'}
        page.reload()
        expect(page.locator('#school-map .ui-world-home')).to_have_attribute('aria-label', "This world's home")
        assert set(page.evaluate(langs)) == {'en'}
    finally:
        context.close()


@pytest.mark.parametrize('width', [390, 1280])
def test_world_shell_routes_and_shared_favorites(site, browser, width):
    context = browser.new_context(viewport={'width': width, 'height': 844}, is_mobile=width == 390, has_touch=width == 390)
    context.add_init_script("""if (location.protocol === 'http:' && !sessionStorage.getItem('seeded')) {
      localStorage.setItem('ui-world:cities-map', JSON.stringify({fav:['#cities-spot-tokyo-kanda']}));
      sessionStorage.setItem('seeded','1');
    }""")
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    path = site[1] + '/tools/'                                            # 🧰 the world: a panel of the one screen
    space = page.locator('[data-world-shell]')

    def choose(name):                                                     # 🛗 the one list: an area (a city of this map by its own value)
        lift = page.locator('[data-world-space]:not([hidden]) .ui-world-goto')
        lift.select_option(name if lift.locator(f'option[value="{name}"]').count() else lift.locator(f'option[value^="#{name}"]').first.get_attribute('value'))
        expect(space).to_have_attribute('data-world-route', name)

    try:
        for name, label in [('paris', 'Fake Paris'), ('london', 'Reverse London'), ('osaka', '大阪')]:
            page.goto('about:blank')
            page.goto(path + '#' + name)
            expect(space).to_have_attribute('data-world-route', name)
            expect(page.locator('#world-space-name')).to_contain_text(label)
            expect(page.locator('#cities-map .ui-world-goto')).to_have_value(name)
            expect(page.locator(f'#cities-map [data-floor="{name}"].ui-floor')).to_be_visible()
        page.locator('#cities-map .ui-world-pick-grid [data-emoji]').first.click()
        page.locator('#cities-map .ui-world-home').click()
        page.locator('#cities-map .ui-world-ask button[data-t="home"]').click()
        expect(space).to_have_attribute('data-world-route', 'tokyo')
        page.go_back()
        expect(space).to_have_attribute('data-world-route', 'osaka')
        page.goto('about:blank')
        page.goto(path + '#school')
        page.evaluate('window.sameWorldDocument = true')
        school = page.locator('#school-map')
        school.locator('.ui-world-pick-grid [data-emoji]').first.click()
        school.locator('.ui-world-menu[data-menu="spots"] > summary').click()
        star = school.locator('.ui-world-spots:visible .ui-world-star:visible').first
        star.click()
        expect(star).to_have_attribute('aria-pressed', 'true')
        choose('london')
        assert page.evaluate('window.sameWorldDocument')
        expect(page.locator('#cities-map .ui-world-goto')).to_have_value('london')
        page.locator('#cities-map .ui-world-pick-grid [data-emoji]').first.click()
        choose('paris')
        expect(page.locator('#cities-map .ui-world-goto')).to_have_value('paris')
        page.go_back()
        expect(page.locator('#cities-map .ui-world-goto')).to_have_value('london')
        stars = page.locator('.ui-chrome .ui-world-favs a')                  # ⭐ one ⭐: the worlds' stars under the header's, "area › place"
        page.locator('.ui-chrome [data-menu="favorites"] > summary').click()
        expect(stars).to_have_count(2)
        assert stars.filter(has_text='🗼 パラレル東京 › ').count() == 1 and stars.filter(has_text='🏫 学校 › ').count() == 1
        assert '🗼 パラレル東京 › 神田' in stars.all_inner_texts()               # the place, without the way to it (📍 ⬆️ …)
        stars.filter(has_text='🗼 パラレル東京 › ').click()
        expect(page.locator('#cities-spot-tokyo-kanda')).to_be_visible()
        page.locator('#cities-spot-tokyo-kanda .ui-sheet-close').click()
        expect(page).to_have_url(path + '#tokyo')
        page.reload()
        page.locator('.ui-chrome [data-menu="favorites"] > summary').click()
        expect(stars).to_have_count(2)
        page.locator('.ui-chrome .ui-world-favs li', has=page.locator('a', has_text='🏫 学校 › ')).locator('.ui-world-star').click()   # ★ off in the header …
        expect(stars).to_have_count(1)
        expect(page.locator('#school-map .ui-world-favs a')).to_have_count(0)  # … and in the school
        assert page.locator('#world-switcher summary').all_text_contents() == ['🧑 主人公', '🐉 竜と秘宝 0/14', '📖 攻略ガイド']   # no ☰, 🧰 or ⭐ of its own: 🛗, 🚪 and the header's ⭐
        assert page.locator('[data-world-space]:not([hidden]) .ui-world-goto option').all_text_contents()[:3] == ['🌍 村 › 🌱 草原', '🌍 村 › 🌲 森', '🌍 村 › ⛰️ 山']
        door = page.locator('[data-door-select]')
        expect(door.locator('option[value$="#camera"]')).to_have_count(0)
        expect(door.locator('option[value$="#overworld-spot-real-gate"]')).to_have_count(1)
        page.evaluate("location.hash = '#overworld-spot-real-gate'")        # 📷 the camera is the village's real floor (#camera is gone)
        expect(page).to_have_url(path + '#overworld-spot-real-gate')
        expect(space).to_have_attribute('data-world-route', 'world')
        expect(page.locator('#overworld-map .ui-world-goto')).to_have_value('real')
        page.go_back()
        expect(space).to_have_attribute('data-world-route', 'tokyo')
        choose('world')
        page.locator('#overworld-map .ui-world-pick-grid [data-emoji]').first.click()
        expect(page.locator('#overworld-map .ui-rpg-hud')).to_be_visible()
        page.locator('#overworld-map [data-rpg-explore]').click()
        expect(page.locator('#overworld-map .ui-rpg-battle')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth') == 0
        assert not errors, errors
    finally:
        context.close()



def test_every_world_destination_is_reachable_from_every_other(site, browser):
    page = browser.new_page()
    base = site[1] + '/tools/'
    try:
        page.goto(base + '#overworld-spot-real-gate')
        expect(page).to_have_url(base + '#overworld-spot-real-gate')
        expect(page.locator('#overworld-map .ui-world-goto')).to_have_value('real')
        page.evaluate('window.originalWorldDocument = document')
        scenes = {name: scene for name, scene, _ in json.loads(page.locator('[data-world-shell]').get_attribute('data-world-spaces'))}
        assert set(scenes) == {'world', 'school', 'tokyo', 'nagoya', 'osaka', 'paris', 'london'}

        def ride(route):                                                  # 🛗 the one list moves between areas (a city of the open map: its own value)
            if page.locator('[data-world-shell]').get_attribute('data-world-route') == route:
                return
            lift = page.locator('[data-world-space]:not([hidden]) .ui-world-goto')
            lift.select_option(route if lift.locator(f'option[value="{route}"]').count()
                               else lift.locator(f'option[value="#{route}"], option[value^="#{route}:"]').first.get_attribute('value'))
        for origin in scenes:
            for destination, scene in scenes.items():
                if destination == origin:
                    continue
                for route in (origin, destination):
                    ride(route)
                    expect(page.locator('[data-world-shell]')).to_have_attribute('data-world-route', route)
                expect(page.locator(f'[data-world-space="{scene}"]')).to_be_visible()
                if scene == 'cities':
                    expect(page.locator(f'#cities-map .ui-floor[data-floor="{destination}"]')).to_be_visible()
        assert page.evaluate('window.originalWorldDocument === document')
        last_destination = page.locator('[data-world-shell]').get_attribute('data-world-route')
        page.go_back()
        expect(page.locator('[data-world-shell]')).to_have_attribute('data-world-route', origin)
        page.go_forward()
        expect(page.locator('[data-world-shell]')).to_have_attribute('data-world-route', last_destination)
    finally:
        page.close()


def test_every_relic_link_opens_its_world_floor_and_spot(site, browser):
    graph = json.loads((ROOT / 'docs/world-guide.json').read_text(encoding='utf-8'))
    resources = {n['id']: n for n in graph['nodes'] if n.get('collection')}
    destinations = {resources[e['target']]['href']: e['source'].split('/')[:2]
                    for e in graph['edges'] if e['kind'] == 'provides' and e['target'] in resources}
    page = browser.new_page(reduced_motion='reduce')
    page.goto(site[1] + '/tools/#school')
    page.evaluate('window.originalWorldDocument = document')
    menu = page.locator('#world-relics-menu')
    try:
        assert set(menu.locator('a').evaluate_all('(links) => links.map(a => a.hash)')) == set(destinations)
        expect(menu.locator('#world-relics-count')).to_have_text(f'0/{len(destinations)}')
        for href, (scene, floor) in destinations.items():
            menu.locator('summary').click()
            menu.locator(f'a[href="{href}"]').click()
            expect(page).to_have_url(site[1] + '/tools/' + href)
            expect(page.locator(f'[data-world-space="{scene}"] .ui-floor[data-floor="{floor}"]')).to_be_visible()
            expect(page.locator(href)).to_have_attribute('data-open', '')
        assert page.evaluate('window.originalWorldDocument === document')
    finally:
        page.close()


@pytest.mark.parametrize('export_button', ['セーブ文字列を作る', '復活の呪文を作る'])
def test_relic_collection_survives_loading_into_a_fresh_browser(site, browser, export_button):
    url = site[1] + '/tools/'
    page = browser.new_page(reduced_motion='reduce')
    restored = browser.new_page(reduced_motion='reduce')
    errors = []
    for tab in (page, restored):
        tab.on('pageerror', lambda error: errors.append(str(error)))

    def enter(tab, route, map_id):
        tab.goto(url + '#' + route)
        scene = tab.locator(map_id)
        picker = scene.locator('.ui-world-pick-grid [data-emoji]').first
        if picker.is_visible():
            picker.click()
        return scene

    def visit(tab, fragment, action='.ui-rpg-sheet-btn'):
        tab.goto(url + fragment)
        tab.locator(fragment).locator(action).click()

    def save_tab(scene):
        scene.locator('[data-rpg-journal-btn]').click()
        journal = scene.locator('.ui-rpg-journal-card')
        journal.get_by_role('button', name='💾 セーブ').click()
        return journal, journal.get_by_role('textbox', name='冒険データ')

    count = page.locator('#world-relics-count')
    unlocked = []
    try:
        enter(page, 'world', '#overworld-map')
        total = page.locator('#world-relics-list a').count()
        visit(page, '#overworld-spot-meadow-chest-sword')
        page.get_by_role('button', name='やったね！').click()
        expect(count).to_have_text(f'0/{total}')

        tokens = []
        for route, map_id, chest, dragon in (
            ('london', '#cities-map', '#cities-spot-london-rl-chest-potion', '#cities-spot-london-rl-dragon-dragoon'),
            ('nagoya', '#nagoya-map', '#nagoya-spot-nagoya-chest-flag', None),
        ):
            scene = enter(page, route, map_id)
            if route == 'london':
                visit(page, '#cities-spot-london-rl-chest-lance', '.ui-world-take')
                expect(scene.get_by_role('dialog', name='封印された宝箱')).to_be_visible()
                page.keyboard.press('Escape')
                expect(count).to_have_text(f'0/{total}')
            visit(page, chest)
            page.get_by_role('button', name='やったね！').click()
            unlocked.append(chest)
            expect(count).to_have_text(f'{len(unlocked)}/{total}')

            if dragon:
                visit(page, dragon, '.ui-world-take')
                for _ in range(4):
                    scene.get_by_role('button', name='🪮 ブラッシング').click()
                expect(count).to_have_text(f'{len(unlocked)}/{total}')
                scene.get_by_role('button', name='🪮 ブラッシング').click()
                scene.get_by_role('button', name='またね！').click()
                unlocked.append(dragon)
                expect(count).to_have_text(f'{len(unlocked)}/{total}')

            journal, box = save_tab(scene)
            if route == 'london':
                journal.get_by_role('button', name='🧙 ステータス').click()
                journal.get_by_role('button', name='女王の万能エリクサー', exact=False).click()
                expect(journal.get_by_role('button', name='女王の万能エリクサー', exact=False)).to_have_count(0)
                expect(count).to_have_text(f'{len(unlocked)}/{total}')
                journal.get_by_role('button', name='💾 セーブ').click()
            journal.get_by_role('button', name=export_button).click()
            expect(journal.get_by_role('status')).to_have_text(
                '空白・改行を含めてコピーできます' if export_button == '復活の呪文を作る' else '別の端末にコピーできます')
            tokens.append((route, map_id, box.input_value()))
            journal.locator('.ui-rpg-close').click()

        for i, (route, map_id, token) in enumerate(tokens, start=1):
            scene = enter(restored, route, map_id)
            journal, box = save_tab(scene)
            box.fill(token)
            journal.get_by_role('button', name='読み込む').click()
            expect(journal.get_by_role('status')).to_have_text('冒険データを復元しました')
            expect(restored.locator('#world-relics-count')).to_have_text(f'{i + 1}/{total}')
            journal.locator('.ui-rpg-close').click()
        for href in unlocked:
            status = restored.locator('#world-relics-list li').filter(has=restored.locator(f'a[href="{href}"]'))
            expect(status.locator('[data-relic-status]')).to_have_text('✅ 取得済み', use_inner_text=False)
        assert errors == []
    finally:
        restored.close()
        page.close()


def test_the_world_is_one_document_entered_by_fragment_with_queries_and_spots(site, browser):
    page = browser.new_page()
    base = site[1] + '/tools/'
    try:
        for old in ('demos/school.html', 'demos/cities.html', 'demos/world-shots.html', 'demos/world.html'):   # 🌍 no pages of its own: the scenes are #…
            assert page.goto(base + old).status == 404
        query = '?lat=35.68135&lon=139.7665&name=Centre&radius_m=0#cities-spot-tokyo-kanda'
        page.goto(base + query)
        expect(page).to_have_url(base + query)
        expect(page.locator('[data-world-shell]')).to_have_attribute('data-world-route', 'tokyo')
    finally:
        page.close()


def test_adventure_transfer_on_unified_world(site, browser, record_property):
    import pysaiyanweboo as ui

    def enter(page):
        page.goto(site[1] + '/tools/#world')
        world = page.locator('#overworld-map')
        world.locator('[data-emoji="🧙"]').click()
        return world

    def journal(world):
        world.locator('[data-rpg-journal-btn]').click()
        world.get_by_role('button', name='💾 セーブ').click()
        return world.get_by_role('textbox', name='冒険データ')

    source = browser.new_page()
    try:
        world = enter(source)
        for item in ('meadow-drop-herb', 'meadow-drop-mana', 'meadow-chest-sword'):
            world.locator('[data-menu="spots"] summary').click()
            world.locator(f'.ui-world-spots a[href="#overworld-spot-{item}"]').click()
            world.locator(f'[data-rpg-spot="{item}"]').click()
            world.get_by_role('button', name='やったね！').click()
        gear = world.locator('[data-rpg-gear]').inner_text()
        box = journal(world)
        world.get_by_text('セーブ文字列を作る', exact=True).click()
        normal = box.input_value()
        saved = ui.save_state(normal)
        assert saved['data']['exp'] > 0
        assert any(k.startswith('completedQuests:') for k in saved['data'])
        world.get_by_text('復活の呪文を作る', exact=True).click()
        expect(world.get_by_role('status').filter(has_text='空白・改行')).to_be_visible()
        spell = box.input_value()
        kana = len(''.join(spell.split()))
        record_property('save_characters', len(normal))
        record_property('spell_kana', kana)
        assert kana < len(normal)
    finally:
        source.close()

    for token in (normal, spell):
        recipient = browser.new_page()  # isolated context with no source storage
        try:
            world = enter(recipient)
            box = journal(world)
            for value in (token, token):  # importing twice cannot re-award loot or quests
                box.fill(value)
                world.get_by_role('button', name='読み込む').click()
                expect(world.get_by_text('冒険データを復元しました')).to_be_visible()
            expect(world.locator('[data-rpg-gear]')).to_have_text(gear)
            bag = world.locator('.ui-world-bag')
            assert 'はじまりの剣' in bag.text_content() and 'やくそう' in bag.text_content()
            assert len(recipient.evaluate('JSON.parse(localStorage["ui-world:overworld-map"]).bag')) == 3
            for bad in (token[:-2], ui.save_text({**saved, 'data': {**saved['data'], 'unknown': 1}}),
                        ui.save_text({**saved, 'world': 'school'}),
                        ui.save_text({**saved, 'data': {**saved['data'], 'hp': -1}})):
                box.fill(bad)
                world.get_by_role('button', name='読み込む').click()
                expect(world.get_by_text('読み込めません', exact=False)).to_be_visible()
                world.get_by_text('セーブ文字列を作る', exact=True).click()
                assert ui.save_state(box.input_value()) == saved
            world.get_by_role('button', name='🧙 ステータス').click()
            world.get_by_role('button', name='やくそう', exact=False).click()
            assert 'やくそう' not in bag.text_content()
            assert 'はじまりの剣' in bag.text_content()
        finally:
            recipient.close()


def test_the_header_spell_carries_the_site_and_casts_a_world_spell(site, browser):
    """📜 ⚙️'s 復活の呪文 on the 🧰 screen: 📜 writes 🎨 🌐 and a world's cache (and only the site's keys) as one spell that Python
    reads; 🔮 in a fresh browser sets them back and reloads; a world's own 💾 spell typed there goes to the world, which takes it."""
    import pysaiyanweboo as ui

    settings, spell = '#tools-chrome [data-menu="settings"] > summary', '#tools-chrome .ui-chrome-spell'
    stored = "() => Object.fromEntries(Object.keys(localStorage).map(k => [k, localStorage.getItem(k)]))"

    def open_spell(page):
        page.locator(settings).click()
        page.locator(spell + ' > summary').click()

    source = browser.new_page()
    try:
        source.goto(site[1] + '/tools/#world')
        source.wait_for_selector('#tools-chrome[data-js]')
        source.locator(settings).click()
        source.select_option('#tools-chrome [data-ui-theme-switch]', 'green')
        source.select_option('#tools-chrome [data-lang]', 'fr')
        source.evaluate("localStorage.setItem('ui-world:overworld-map', JSON.stringify({names: 'dot'}));"
                        "localStorage.setItem('portfolio/chat/elsewhere', 'kept out')")
        kept = {k: v for k, v in source.evaluate(stored).items() if k != 'portfolio/chat/elsewhere'}
        assert {'pswb-theme', 'ui-chrome:tools-chrome', 'ui-world:overworld-map'} <= set(kept)
        source.locator(spell + ' > summary').click()
        source.select_option('#tools-chrome [data-spell-kinds]', '64')
        source.locator('#tools-chrome [data-spell="write"]').click()
        expect(source.locator('#tools-chrome [data-spell-said]')).to_have_text(f'📜 {len(kept)}')
        text = source.input_value('#tools-chrome [data-spell-text]')
        assert ui.save_state(text, 64) == {'📜': kept, 'scope': 'myon-portfolio'}
        world = source.locator('#overworld-map')                                   # 🧙 then the village's own 💾 spell, further on
        world.locator('[data-emoji="🧙"]').click()
        world.locator('[data-rpg-journal-btn]').click()
        world.get_by_role('button', name='💾 セーブ').click()
        box = world.get_by_role('textbox', name='冒険データ')
        world.get_by_text('セーブ文字列を作る', exact=True).click()
        save = ui.save_state(box.input_value())
        box.fill(ui.save_text({**save, 'data': {**save['data'], 'exp': 422, 'gold': 65}}))
        world.get_by_role('button', name='読み込む').click()
        expect(world.get_by_text('冒険データを復元しました')).to_be_visible()
        world.get_by_text('復活の呪文を作る', exact=True).click()
        expect(world.get_by_text('空白・改行を含めてコピーできます')).to_be_visible()
        village, hud = box.input_value(), world.locator('.ui-rpg-hud').text_content()
        assert '65G' in hud and '422/' in hud
    finally:
        source.close()

    recipient = browser.new_page()
    try:
        recipient.goto(site[1] + '/tools/#world')
        recipient.wait_for_selector('#tools-chrome[data-js]')
        open_spell(recipient)
        recipient.fill('#tools-chrome [data-spell-text]', text)
        with recipient.expect_navigation():
            recipient.locator('#tools-chrome [data-spell="cast"]').click()
        recipient.wait_for_selector('#tools-chrome[data-js]')
        restored = recipient.evaluate(stored)                                    # 🌍 the world adds 🌐 to its own cache as it binds
        assert set(restored) == set(kept) and json.loads(restored['ui-world:overworld-map'])['names'] == 'dot'
        assert {k: v for k, v in restored.items() if not k.startswith('ui-world:')} == {k: v for k, v in kept.items() if not k.startswith('ui-world:')}
        assert recipient.evaluate('[document.body.dataset.uiTheme, document.querySelector("#tools-chrome").lang]') == ['green', 'fr']
        world = recipient.locator('#overworld-map')
        world.locator('[data-emoji="🧙"]').click()
        open_spell(recipient)
        recipient.fill('#tools-chrome [data-spell-text]', village)
        recipient.locator('#tools-chrome [data-spell="cast"]').click()
        expect(recipient.locator('#tools-chrome [data-spell-said]')).to_have_text('🔮 ✅')
        expect(world.locator('.ui-rpg-hud')).to_have_text(hud)                    # the village's adventure, as it was
    finally:
        recipient.close()


def test_the_header_spell_restores_only_current_settings(site, browser):
    import pysaiyanweboo as ui

    pins = 'portfolio-map-pins/1'
    kept = {pins: '[{"lat":35.681,"lon":139.767,"label":"Tokyo"}]', 'pswb-theme': 'green', 'pswb-labels': 'words'}
    legacy = {pins: kept[pins], 'web-ui-theme': 'green', 'web-ui-labels': 'words'}
    scope = 'myon-portfolio'
    page = browser.new_page()
    try:
        page.goto(site[1] + '/tools/')
        header = page.locator('#tools-chrome[data-js]')
        box = header.locator('[data-spell-text]')
        cast = header.locator('[data-spell="cast"]')
        status = header.locator('[data-spell-said]')

        def open_spell():
            header.locator('[data-menu="settings"] > summary').click()
            header.locator('.ui-chrome-spell > summary').click()

        def storage():
            return page.evaluate("() => Object.fromEntries(Object.entries(localStorage))")

        open_spell()
        original = storage()
        for values, spell_scope in (({**kept, 'unregistered': 'ignore'}, scope),
                                    (legacy, scope), (kept, 'another-site')):
            box.fill(ui.save_text({'📜': values, 'scope': spell_scope}, 64))
            cast.click()
            expect(status).to_contain_text('⚠️')
            assert storage() == original
        box.fill(ui.save_text({'📜': kept, 'scope': scope}, 64))
        with page.expect_navigation():
            cast.click()
        expect(header).to_be_visible()
        assert {k: storage().get(k) for k in kept} == kept
        assert not {'web-ui-theme', 'web-ui-labels'} & storage().keys()
        open_spell()
        header.locator('[data-spell-kinds]').select_option('64')
        header.locator('[data-spell="write"]').click()
        expect(status).to_contain_text('📜')
        exported = ui.save_state(box.input_value(), 64)
        assert exported['scope'] == scope and kept.items() <= exported['📜'].items()
        assert not {'web-ui-theme', 'web-ui-labels'} & exported['📜'].keys()
    finally:
        page.close()


def test_village_items_work_in_cities_and_on_hero(site, browser):
    import pysaiyanweboo as ui

    page = browser.new_page(reduced_motion='reduce')
    try:
        page.goto(site[1] + '/tools/#world')
        village = page.locator('#overworld-map')
        village.locator('[data-emoji="🧙"]').click()
        for item in ('meadow-drop-mana', 'meadow-hirugaoka'):
            village.locator('[data-menu="spots"] summary').click()
            village.locator(f'.ui-world-spots a[href="#overworld-spot-{item}"]').click()
            village.locator(f'[data-rpg-spot="{item}"]').click()
            village.get_by_role('button', name='やったね！').click()
        village.locator('[data-rpg-journal-btn]').click()
        tab = village.get_by_role('button', name='💾 セーブ')
        tab.click()
        box = village.get_by_role('textbox', name='冒険データ')
        export = village.get_by_text('セーブ文字列を作る', exact=True)
        export.click()
        original = ui.save_state(box.input_value())
        original['data']['mp'] = 0
        token = ui.save_text(original)

        def load(value):
            box.fill(value)
            village.get_by_role('button', name='読み込む').click()
            expect(village.get_by_text('冒険データを復元しました')).to_be_visible()

        load(token)
        village.get_by_role('button', name='🧙 ステータス').click()
        for label in ('癒しの水', 'サツマイモ'):
            village.get_by_role('button', name=label, exact=False).click()
        tab.click()
        export.click()
        used = ui.save_state(box.input_value())['data']
        assert (used['mp'], used['exp']) == (10, original['data']['exp'] + 20)
        load(token)
        village.locator('.ui-rpg-close').click()
        cities = page.locator('#cities-map')

        def travel(route):
            page.evaluate('(route) => location.hash = route', route)
            expect(page.locator('[data-world-shell]')).to_have_attribute('data-world-route', route)

        travel('london')
        cities.locator('.ui-world-pick-grid [data-emoji]').first.click()
        feed = cities.get_by_role('button', name='🍠 ドラゴンにあげる')
        feed.click()
        expect(cities.locator('output').filter(has_text='看板のドラゴン')).to_be_visible()
        sign = cities.locator('.ui-spot[href="#cities-spot-london-nogard"]')
        for _ in range(2):
            sign.evaluate('e => e.click()')
        feed.click()
        expect(cities.locator('output').filter(has_text='累計 20')).to_be_visible()
        expect(sign).to_have_attribute('data-reaction', '😋')
        travel('paris')
        water = cities.get_by_role('button', name='💧 目の前の火を消す')
        water.click()
        expect(cities.locator('output').filter(has_text='目の前に火がありません')).to_be_visible()
        floor = cities.locator('.ui-floor[data-floor="paris"]')
        fires = floor.locator('[data-kind="fire"]:not([hidden])')
        count = fires.count()
        # Walk to a reachable fire with two free tiles west, then face east from one tile away.
        floor.evaluate("""f=>{
          const t=+f.dataset.tile,rows=f.dataset.blocked.split(',');
          const fire=[...f.querySelectorAll('[data-kind="fire"]')].find(n=>{
            const x=parseInt(n.style.left)/t,y=parseInt(n.style.top)/t;
            return rows[y][x-1]==='0' && rows[y][x-2]==='0';
          });
          const form=f.closest('[data-ui-world]').querySelector('.ui-world-walk');
          form.elements.x.value=parseInt(fire.style.left)-1.5*t;
          form.elements.y.value=parseInt(fire.style.top)+0.5*t;
          form.requestSubmit();
        }""")
        cities.locator('[data-step="1,0"]').evaluate('b=>b.click()')
        water.click()
        expect(fires).to_have_count(count - 1)
        hud = cities.locator('[data-rescue-fires]')
        expect(hud).to_contain_text(f'鎮火 1/{count}')
        travel('world')
        village.locator('[data-rpg-journal-btn]').click()
        tab.click()
        export.click()
        progress = ui.save_state(box.input_value())
        assert progress['data']['dragonExp'] == 20
        assert 'spot:meadow-hirugaoka' not in progress['data'] and 'spot:meadow-drop-mana' not in progress['data']
        village.get_by_text('復活の呪文を作る', exact=True).click()
        expect(village.get_by_text('空白・改行を含めてコピーできます')).to_be_visible()
        spell = box.input_value()
        load(token)
        expect(fires).to_have_count(count)
        expect(hud).to_contain_text(f'鎮火 0/{count}')
        load(spell)
        expect(fires).to_have_count(count - 1)
        expect(hud).to_contain_text(f'鎮火 1/{count}')
        export.click()
        assert ui.save_state(box.input_value()) == progress
    finally:
        page.close()


def test_london_dragon_care_and_colors(site, browser):
    import pysaiyanweboo as ui

    page = browser.new_page(viewport={'width': 390, 'height': 844}, has_touch=True)
    try:
        page.goto(site[1] + '/tools/#london')
        cities = page.locator('#cities-map')
        cities.locator('.ui-world-pick-grid [data-emoji]').first.tap()
        sign = cities.locator('.ui-spot[href="#cities-spot-london-nogard"]')
        care = cities.locator('.dragon-care')
        expect(care).to_be_hidden()
        for _ in range(2):
            sign.evaluate('e=>e.click()')
        summon = page.get_by_role('button', name='📜 竜の巻物')
        expect(summon).to_be_hidden()
        pet = care.get_by_role('button', name='ドラゴンをなでる')
        expect(care.locator('img')).to_have_js_property('naturalWidth', 20)
        expect(care.locator('img')).to_have_js_property('naturalHeight', 15)
        with page.expect_download() as download:
            care.get_by_text('原画JSONを保存').tap()
        from pathlib import Path
        assert json.loads(Path(download.value.path()).read_text()) == json.loads(
            (ROOT / 'scripts/london-dragon.json').read_text())
        for reaction in ('💕', '🎵', '💤'):
            pet.tap()
            expect(sign).to_have_attribute('data-reaction', reaction)
            expect(care.locator('output')).to_contain_text(reaction)
        hue = care.get_by_label('ドラゴンの体色')
        fill = care.get_by_label('背景の塗りつぶし')
        hue.select_option('2')
        fill.fill('#000000')
        expect(care.locator('.dragon-portrait')).to_have_css('filter', 'hue-rotate(180deg)')
        expect(pet).to_have_css('background-color', 'rgb(0, 0, 0)')
        page.evaluate("location.hash='world'")
        village = page.locator('#overworld-map')
        village.locator('[data-emoji="🧙"]').tap()
        village.locator('[data-rpg-journal-btn]').tap()
        village.get_by_role('button', name='💾 セーブ').tap()
        box = village.get_by_role('textbox', name='冒険データ')
        export = village.get_by_text('セーブ文字列を作る', exact=True)
        export.tap()
        save = ui.save_state(box.input_value())
        assert save['data']['dragonScroll'] == 1
        assert (save['data']['dragonHue'], save['data']['dragonFill']) == (2, 1)
        village.get_by_text('復活の呪文を作る', exact=True).tap()
        expect(village.get_by_text('空白・改行を含めてコピーできます')).to_be_visible()
        spell = box.input_value()
        old = {k: v for k, v in save['data'].items() if k not in ('dragonHue', 'dragonFill', 'dragonScroll')}
        box.fill(ui.save_text({**save, 'data': old}))                     # a save without them: the colors go back
        load = village.get_by_role('button', name='読み込む')
        load.tap()
        expect(hue).to_have_value('0')
        expect(summon).to_be_hidden()
        box.fill(spell)
        load.tap()
        expect(hue).to_have_value('2')
        expect(fill).to_have_value('#000000')
        village.locator('.ui-rpg-close').tap()
        page.evaluate("location.hash='london'")
        page.evaluate("location.hash='school'")
        summon.tap()
        visiting = page.get_by_role('dialog', name='竜の巻物')
        visiting.get_by_role('button', name='ドラゴンをなでる').tap()
        expect(visiting.get_by_label('ドラゴンの体色')).to_have_value('2')
        visiting.get_by_role('button', name='🍠 サツマイモを渡す').tap()
        expect(visiting).to_contain_text('サツマイモがありません')
        visiting.get_by_role('button', name='閉じる').tap()
        page.evaluate("location.hash='london'")
        # Reopen the sheet if the scene switch closed it.
        cities.locator('.ui-world-spots a[href="#cities-spot-london-nogard"]').evaluate('a=>a.click()')
        care.get_by_role('button', name='元の色に戻す').tap()
        expect(hue).to_have_value('0')
        expect(fill).to_have_value('#ffffff')
    finally:
        page.close()


def test_shop_rumor_and_optional_world_dialogue(site, browser):
    page = browser.new_page()
    loads = []
    try:
        def engine(route):
            loads.append(route.request.url)
            route.fulfill(content_type='text/javascript', headers={'Access-Control-Allow-Origin': '*'}, body="""
              export class Wllama {
                async loadModelFromUrl(){window.modelLoads=(window.modelLoads||0)+1}
                async createChatCompletion({messages,onData}){
                  window.dialogueMessages=messages;
                  onData({choices:[{delta:{content:'木の看板の陰をのぞいてごらん。'}}]});
                }
              }
            """)
        page.route('**/wllama@*/esm/index.js', engine)
        page.goto(site[1] + '/tools/#world')
        village = page.locator('#overworld-map')
        village.locator('[data-emoji="🧙"]').click()
        village.locator('[data-menu="spots"] summary').click()
        village.locator('.ui-world-spots a[href="#overworld-spot-meadow-npc-smith"]').click()
        village.locator('[data-rpg-spot="meadow-npc-smith"]').click()
        card = village.get_by_role('dialog', name='道具屋の店主')
        card.get_by_role('button', name='サツマイモは誰にあげるといい？').click()
        rumor = card.locator('.ui-rpg-text').inner_text().split('] ', 1)[1]
        assert all(word in rumor for word in ('ドラゴン', '好き', 'リバースロンドン', '木の看板'))
        assert '回' not in rumor and '経験値' not in rumor
        card.get_by_text('もっと話す').click()
        assert loads == []                                            # opening it loads nothing
        expect(card).to_contain_text('質問を送ると、初回だけ約560 MBのモデルを読み込みます。')
        card.get_by_label('話しかける').focus()                       # 🔥 the box in focus: llama.cpp itself, not the model
        page.wait_for_function('() => performance.getEntriesByType("resource").some(e => /wllama@.*index\\.js/.test(e.name))')
        assert len(loads) == 1 and page.evaluate('window.modelLoads') is None
        card.get_by_label('話しかける').fill('おいもは誰が好き？')
        assert page.evaluate('window.modelLoads') is None            # typing does not load the model
        card.get_by_role('button', name='送る').click()
        expect(card.get_by_text('木の看板の陰をのぞいてごらん。')).to_be_visible()
        assert page.evaluate('window.modelLoads') == 1                # submission loads the model once
        messages = page.evaluate('window.dialogueMessages')
        assert rumor in messages[0]['content'] and '道具屋の店主' in messages[0]['content']
        assert messages[1]['content'] == 'おいもは誰が好き？'
        evidence = card.locator('form details')
        evidence.locator('summary').click()
        expect(evidence).to_contain_text('ドラゴン → 好物 → サツマイモ')
        expect(evidence).to_contain_text('ドラゴン → 現れる → 木の看板')
        assert '癒しの水' not in evidence.inner_text()
        for question in ('復活のじゅもんは？', '宇宙船の燃料は？'):
            card.get_by_label('話しかける').fill(question)
            card.get_by_role('button', name='送る').click()
            page.wait_for_function('q=>window.dialogueMessages[1].content===q', arg=question)
            if 'じゅもん' in question:
                assert {link.split('/')[4] for link in evidence.locator('a').evaluate_all('a=>a.map(n=>n.href)')} == {
                    'myon-bioinformatics.github.io', 'PySaiyanWeBoo'}
            else:
                expect(evidence).to_be_hidden()
                system = page.evaluate('window.dialogueMessages[0].content')
                assert 'この質問に対応する関係は台帳にない' in system and rumor not in system
        # The unrelated turn still occupies slot 1, so the spell is two exchanges back.
        for question, expected in [('２回前の話をもう一度', '復活の呪文'), ('3回前の話は？', '復活の呪文')]:
            card.get_by_label('話しかける').fill(question)
            card.get_by_role('button', name='送る').click()
            page.wait_for_function('q=>window.dialogueMessages[1].content===q', arg=question)
            assert expected in page.evaluate('window.dialogueMessages[0].content')
        card.get_by_label('話しかける').fill('探索の巻物の効果は？')
        card.get_by_role('button', name='送る').click()
        expect(evidence).to_contain_text('探索の巻物 → 発見対象 → 未取得のどうぐ')
        expect(evidence).to_contain_text('探索の巻物 → 発見対象 → やくそう')
        assert '竜の巻物' not in evidence.inner_text()
        question = '探索の巻物を戦闘中に使うと？'
        card.get_by_label('話しかける').fill(question)
        card.get_by_role('button', name='送る').click()
        page.wait_for_function('q=>window.dialogueMessages[1].content===q', arg=question)
        grounding = page.evaluate('window.dialogueMessages[0].content')
        assert '30%' in grounding and '1ターン' in grounding and '未取得のどうぐ' not in grounding
        card.locator('.ui-rpg-close').click()
        village.locator('[data-rpg-journal-btn]').click()
        village.get_by_role('button', name='💾 セーブ').click()
        village.get_by_text('セーブ文字列を作る', exact=True).click()
        import pysaiyanweboo as ui
        saved = ui.save_state(village.get_by_label('冒険データ').input_value())
        assert [saved['data'][f'topic{i}'] for i in (1, 2, 3)] == [13, 13, 11]
        assert len(loads) == 1
    finally:
        page.close()


def test_reusable_scrolls_in_field_and_battle(site, browser):
    import re
    import pysaiyanweboo as ui

    page = browser.new_page(reduced_motion='reduce')
    try:
        page.goto(site[1] + '/tools/#world')
        page.get_by_text('📖 攻略ガイド', exact=True).click()
        guide = page.get_by_role('article', name='探索の巻物をいつ使う？')
        expect(guide).to_contain_text('6マス以内')
        expect(guide).to_contain_text('1ターン使い、30%')
        expect(guide).to_contain_text('次が強攻撃なら、まずぼうぎょ')
        expect(guide.get_by_role('link', name='道具の定義（GitHub）')).to_be_visible()
        page.get_by_text('📖 攻略ガイド', exact=True).click()
        world = page.locator('#overworld-map')
        world.locator('[data-emoji="🧙"]').click()
        world.locator('[data-rpg-journal-btn]').click()
        world.get_by_role('button', name='💾 セーブ').click()
        world.get_by_text('セーブ文字列を作る', exact=True).click()
        box = world.get_by_label('冒険データ')
        saved = ui.save_state(box.input_value())
        # A save that looted the exploration scroll (and spent the dragon's) gets the reusable scroll back.
        saved['data'].update({'looted:meadow-drop-scroll': 1, 'dragonScroll': 1, 'dragonExp': 20, 'seed': 1})
        box.fill(ui.save_text(saved))
        world.get_by_role('button', name='読み込む').click()
        expect(world.get_by_text('冒険データを復元しました')).to_be_visible()
        world.locator('.ui-rpg-close').click()
        menu = page.locator('#world-switcher')
        herb = world.locator('.ui-spot[href="#overworld-spot-meadow-drop-herb"]')
        for _ in range(2):
            menu.get_by_role('button', name='📜 探索の巻物').click()
            expect(herb).to_have_attribute('data-scroll-found', '')
        assert world.locator('.ui-spot[href="#overworld-spot-meadow-drop-scroll"][data-scroll-found]').count() == 0
        world.locator('[data-rpg-explore]').click()
        battle = world.locator('.ui-rpg-battle')
        hp = battle.locator('.ui-rpg-foe-meta').filter(has_text='HP').inner_text()
        log = battle.locator('.ui-rpg-log')
        battle.get_by_role('button', name='💡 ヒント').click()
        expect(log).to_contain_text('探索の巻物で探せます（30%）')
        expect(log).to_contain_text('弱点')
        for result in ('1個拾った', '見つからなかった'):
            battle.get_by_role('button', name='探索の巻物', exact=False).click()
            expect(log).to_contain_text(result)
            assert battle.locator('.ui-rpg-foe-meta').filter(has_text='HP').inner_text() == hp
            battle.get_by_role('button', name='💡 ヒント').click()
            assert '探索の巻物で探せます' not in log.text_content().splitlines()[-1]
        expect(log).to_contain_text('次は強攻撃')
        battle.get_by_role('button', name='📜 竜の巻物').click()
        expect(battle.locator('.ui-rpg-log')).to_contain_text('ドラゴンの加勢')
        assert battle.locator('.ui-rpg-foe-meta').filter(has_text='HP').inner_text() != hp
        battle.locator('.ui-rpg-close').click()
        menu.get_by_role('button', name='📜 竜の巻物').click()
        expect(page.get_by_role('dialog', name='竜の巻物')).to_be_visible()
        page.get_by_role('dialog', name='竜の巻物').get_by_role('button', name='閉じる').click()
        world.locator('[data-rpg-journal-btn]').click()
        world.get_by_role('button', name='💾 セーブ').click()
        world.get_by_text('セーブ文字列を作る', exact=True).click()
        data = ui.save_state(box.input_value())
        assert data['data']['found:herb'] == 1
        world.get_by_text('復活の呪文を作る', exact=True).click()
        expect(box).to_have_value(re.compile('[ぁ-ヶ]'))
        world.get_by_role('button', name='読み込む').click()
        expect(world.get_by_text('冒険データを復元しました')).to_be_visible()
    finally:
        page.close()


def test_every_guide_floor_opens_from_its_world_route(site, browser):
    graph = json.loads((ROOT / 'docs/world-guide.json').read_text(encoding='utf-8'))
    nodes = {n['id']: n for n in graph['nodes']}
    page = browser.new_page(reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    url = site[1] + '/tools/'
    try:
        for edge in (e for e in graph['edges'] if e['kind'] == 'contains'):
            route = edge['source']
            _, floor = edge['target'].split('/')
            scene = nodes[route]['scene']
            page.goto(url + route)
            panel = page.locator(f'[data-world-space="{scene}"]')
            expect(panel).to_be_visible()
            picker = panel.locator('.ui-world-pick-grid [data-emoji]').first
            if picker.is_visible():
                picker.click()
            select = panel.locator('.ui-world-goto')
            if select.count():                                             # 🛗 its own floor: the engine's value, else the shell's (#route:floor)
                select.select_option(floor if select.locator(f'option[value="{floor}"]').count() else f'{route}:{floor}')
            else:
                radio = panel.locator(f'input[name$="-floor"][value="{floor}"]')
                panel.locator(f'label[for="{radio.get_attribute("id")}"]').first.click()
            active = panel.locator(f'.ui-floor[data-floor="{floor}"]')
            expect(active).to_be_visible()
            spot_count = sum(e['source'] == edge['target'] and 'x' in nodes[e['target']]
                             for e in graph['edges'])
            expect(active.locator('.ui-spot')).to_have_count(spot_count)
        assert errors == []
    finally:
        page.close()


def test_shared_player_spends_stamina_and_keeps_school_progress_across_routes(site, browser):
    lessons = runpy.run_path(str(ROOT / 'scripts/world.py'))['SCHOOL_LESSONS']
    total = len({lesson['prompt'] for rows in lessons.values() for lesson in rows})
    page = browser.new_page(reduced_motion='reduce')
    url = site[1] + '/tools/#'
    stats = page.locator('[data-player-stats]')
    try:
        page.goto(url + 'school-spot-classroom-board')
        page.locator('#school-map .ui-world-pick-grid [data-emoji]').first.click()
        board = page.locator('[aria-label="黒板の練習問題"]')
        answer = board.locator('[data-school-answer]').first
        answer.evaluate("(el) => { for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true }")
        answer.locator('summary').click()
        expect(board.locator('[data-school-progress]')).to_have_text(f'正解 1/{total}')
        before = stats.text_content()
        answer.locator('summary').click()
        answer.locator('summary').click()
        for route in ('world', 'tokyo', 'nagoya', 'london'):
            page.goto(url + route)
            expect(stats).to_have_text(before)
        page.goto(url + 'overworld-spot-meadow-enemy-slime')
        page.locator('#overworld-map .ui-world-pick-grid [data-emoji]').first.click()
        page.locator('#overworld-spot-meadow-enemy-slime .ui-rpg-sheet-btn').click()
        expect(stats).to_contain_text('スタミナ 47')
        page.goto(url + 'paris')
        scene = page.locator('#cities-map')
        scene.locator('.ui-world-pick-grid [data-emoji]').first.click()
        scene.locator('[data-fire-id="fire-0"]').dispatch_event('click')
        scene.get_by_role('button', name='放水ジェット', exact=False).click()
        expect(stats).to_contain_text('スタミナ 46')
        page.goto(url + 'school')
        expect(board.locator('[data-school-progress]')).to_have_text(f'正解 1/{total}')
        expect(stats).to_contain_text('スタミナ 46')
        page.goto(url + 'osaka')
        scene.locator('[data-shadow-boss="true"]').dispatch_event('click')
        scene.get_by_role('button', name='ポーカーフェイス', exact=False).click()
        expect(scene.locator('[data-detective-gear]')).to_contain_text('ポーカーフェイス 1/')
        scene.get_by_role('button', name='閃きロジックバースト', exact=False).click()
        expect(scene.locator('[data-detective-gear]')).to_contain_text('ポーカーフェイス 0/')
    finally:
        page.close()


def test_shared_school_progress_counts_repeated_questions_once_and_reaches_full_marks(site, browser):
    from collections import Counter

    lessons = runpy.run_path(str(ROOT / 'scripts/world.py'))['SCHOOL_LESSONS']
    prompts = [lesson['prompt'] for rows in lessons.values() for lesson in rows]
    unique = list(dict.fromkeys(prompts))
    duplicates = [prompt for prompt, count in Counter(prompts).items() if count > 1]
    assert len(prompts) == 29 and len(unique) == 27  # Existing content includes the same two questions under two topics.
    page = browser.new_page(reduced_motion='reduce')
    url = site[1] + '/tools/#school-spot-classroom-board'
    stats = page.locator('[data-player-stats]')
    try:
        page.goto(url)
        page.locator('#school-map .ui-world-pick-grid [data-emoji]').first.click()
        board = page.locator('[aria-label="黒板の練習問題"]')
        answers = board.locator('[data-school-answer]')
        assert answers.evaluate_all('(nodes) => nodes.map(n => n.dataset.schoolAnswer)') == prompts
        assert page.locator('[data-world-shell]').evaluate('(el) => el.player.lessons') == unique
        for solved, prompt in enumerate(duplicates, 1):
            for index in (i for i, value in enumerate(prompts) if value == prompt):
                answer = answers.nth(index)
                answer.evaluate("(el) => { for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true }")
                answer.locator(':scope > summary').click()
                expect(board.locator('[data-school-progress]')).to_have_text(f'正解 {solved}/{len(unique)}')
                expect(stats).to_contain_text(f'経験値 {solved}　')
        answers.evaluate_all('(nodes) => nodes.forEach(n => n.open = true)')
        expect(board.locator('[data-school-progress]')).to_have_text(f'正解 {len(unique)}/{len(unique)}')
        expect(stats).to_contain_text(f'経験値 {len(unique)}　')
        page.locator('[data-world-shell]').evaluate('(el) => el.player.rest()')  # The shared owner writes the same denominator.
        expect(board.locator('[data-school-progress]')).to_have_text(f'正解 {len(unique)}/{len(unique)}')
        page.reload()
        expect(board.locator('[data-school-progress]')).to_have_text(f'正解 {len(unique)}/{len(unique)}')
        expect(stats).to_contain_text(f'経験値 {len(unique)}　')
    finally:
        page.close()


@pytest.mark.parametrize('form', ['json', 'spell'])
def test_a_school_answer_travels_in_a_save_without_being_paid_twice(site, browser, form):
    """🏫 An answer made at school travels in a save from London (its line or its spell): a fresh browser counts it, seeds the
    education ledger with it, and answering it again pays nothing."""
    lessons = runpy.run_path(str(ROOT / 'scripts/world.py'))['SCHOOL_LESSONS']
    total = len({lesson['prompt'] for rows in lessons.values() for lesson in rows})
    url = site[1] + '/tools/#'

    def answer(board, prompt=None):
        answers = board.locator('[data-school-answer]')
        prompts = answers.evaluate_all('(nodes) => nodes.map(n => n.dataset.schoolAnswer)')
        one = answers.nth(prompts.index(prompt) if prompt else 0)
        one.evaluate("(el) => { for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true }")
        one.locator(':scope > summary').click()
        return prompt or prompts[0]

    source = browser.new_page(reduced_motion='reduce')
    try:
        source.goto(url + 'school-spot-classroom-board')
        source.locator('#school-map .ui-world-pick-grid [data-emoji]').first.click()
        lesson = answer(source.locator('[aria-label="黒板の練習問題"]'))
        expect(source.locator('[data-player-stats]')).to_contain_text('経験値 1　')
        source.goto(url + 'london')
        city = source.locator('#cities-map')
        city.locator('.ui-world-pick-grid [data-emoji]').first.click()
        city.locator('[data-rpg-journal-btn]').click()
        city.get_by_role('button', name='💾 セーブ', exact=True).click()
        city.get_by_text('セーブ文字列を作る' if form == 'json' else '復活の呪文を作る', exact=True).click()
        expect(city.get_by_text('別の端末にコピーできます' if form == 'json' else '空白・改行を含めてコピーできます')).to_be_visible()
        token = city.get_by_label('冒険データ').input_value()
    finally:
        source.close()
    page = browser.new_page(reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    stats = page.locator('[data-player-stats]')
    try:
        page.goto(url + 'london')
        city = page.locator('#cities-map')
        city.locator('.ui-world-pick-grid [data-emoji]').first.click()
        city.locator('[data-rpg-journal-btn]').click()
        city.get_by_role('button', name='💾 セーブ', exact=True).click()
        city.get_by_label('冒険データ').fill(token)
        city.get_by_role('button', name='読み込む', exact=True).click()
        expect(city.get_by_text('冒険データを復元しました', exact=True)).to_be_visible()
        city.locator('.ui-rpg-overlay .ui-rpg-close:visible').click()
        page.goto(url + 'school-spot-classroom-board')
        school = page.locator('#school-map')
        school.locator('.ui-world-pick-grid [data-emoji]').first.click()
        board = school.locator('[aria-label="黒板の練習問題"]')
        expect(board.locator('[data-school-progress]')).to_have_text(f'正解 1/{total}')
        expect(stats).to_contain_text('経験値 1　')
        assert school.evaluate('(el) => el.world.load().education.lessons') == [lesson]
        answer(board, lesson)
        expect(stats).to_contain_text('経験値 1　')
        expect(board.locator('[data-school-progress]')).to_have_text(f'正解 1/{total}')
        page.reload()
        expect(stats).to_contain_text('経験値 1　')
        expect(board.locator('[data-school-progress]')).to_have_text(f'正解 1/{total}')
        assert school.evaluate('(el) => [...el.education.state.schoolSolved]') == [lesson]
        assert school.evaluate('(el) => el.world.load().education.lessons') == [lesson]
        assert not errors
    finally:
        page.close()


def test_tokyo_field_reports_unlock_village_magic_and_a_second_squad(site, browser):
    page = browser.new_page(reduced_motion='reduce')
    url = site[1] + '/tools/#'
    village = page.locator('#overworld-map')

    def spells():
        page.goto(url + 'overworld-spot-meadow-enemy-slime')
        picker = village.locator('.ui-world-pick-grid [data-emoji]').first
        if picker.is_visible():
            picker.click()
        village.locator('#overworld-spot-meadow-enemy-slime .ui-rpg-sheet-btn').click()
        village.get_by_role('button', name='✨ とくぎ').click()

    try:
        spells()
        healing = village.get_by_role('button', name='PSWBヒーリング', exact=False)
        expect(healing).to_be_disabled()
        expect(healing).to_contain_text('かしこさ10')
        village.get_by_role('button', name='💨 にげる').click()

        page.goto(url + 'tokyo')
        survey = page.locator('#tokyo-survey')
        survey.locator('summary').click()
        teams = survey.locator('select')
        submit = survey.get_by_role('button')
        ids = teams.first.locator('option').evaluate_all('(rows) => rows.map(r=>r.value).filter(Boolean)')
        expect(teams.nth(1)).to_be_disabled()
        for index in range(6):
            teams.first.select_option(ids[index])
            submit.click()
            expect(survey.locator('output')).to_have_text(f'調査済み {index + 1}/21')
            expect(submit).to_be_disabled()
            if index < 5:
                expect(teams.nth(1)).to_be_disabled()
        expect(teams.nth(1)).to_be_enabled()
        expect(teams.nth(2)).to_be_disabled()
        teams.first.select_option(ids[6])
        expect(teams.nth(1).locator(f'option[value="{ids[6]}"]')).to_have_js_property("disabled", True)
        teams.nth(1).select_option(ids[7])
        submit.click()
        expect(survey.locator('li')).to_have_count(8)
        expect(page.locator('[data-player-stats]')).to_contain_text('経験値 40')
        spells()
        expect(healing).to_be_enabled()
        healing.click()
        expect(village.locator('.ui-rpg-log')).to_contain_text('PSWBヒーリング！')
        village.get_by_role('button', name='💨 にげる').click()
        village.locator('[data-rpg-journal-btn]').click()
        village.get_by_role('button', name='💾 セーブ').click()
        village.get_by_text('セーブ文字列を作る', exact=True).click()
        token = village.get_by_role('textbox', name='冒険データ').input_value()
        page.reload()
        village.locator('.ui-world-pick-grid [data-emoji]').first.click()
        village.locator('[data-rpg-journal-btn]').click()
        village.get_by_role('button', name='💾 セーブ').click()
        village.get_by_role('textbox', name='冒険データ').fill(token)
        village.get_by_role('button', name='読み込む').click()
        expect(village.get_by_role('status').filter(has_text='冒険データを復元しました')).to_be_visible()
        page.goto(url + 'tokyo')
        expect(survey.locator('li')).to_have_count(8)
        expect(teams.nth(1)).to_be_enabled()
    finally:
        page.close()


@pytest.mark.parametrize('hp,stamina,gold,opt_in', [
    (20, 0, 30, False), (94, 3, 30, False), (20, 3, 30, False),
    (20, 3, 30, True), (92, 3, 30, True), (20, 3, 29, False),
])
def test_nagoya_ticket_with_optional_recovery(site, browser, hp, stamina, gold, opt_in):
    import pysaiyanweboo as ui

    page = browser.new_page()
    url = site[1] + '/tools/#'
    scene = page.locator('#nagoya-map')
    try:
        page.goto(url + 'nagoya')
        scene.locator('.ui-world-pick-grid [data-emoji]').first.click()
        scene.locator('[data-rpg-journal-btn]').click()
        scene.get_by_role('button', name='💾 セーブ').click()
        box = scene.get_by_role('textbox', name='冒険データ')
        scene.get_by_text('セーブ文字列を作る', exact=True).click()
        saved = ui.save_state(box.input_value())
        # A veteran avoids the separate full heal from leveling up.
        saved['data'].update(exp=1250, hp=hp, stamina=stamina, gold=gold)
        box.fill(ui.save_text(saved))
        scene.get_by_role('button', name='読み込む').click()
        expect(scene.get_by_role('status').filter(has_text='冒険データを復元しました')).to_be_visible()
        scene.locator('.ui-rpg-journal-card .ui-rpg-close').click()
        page.goto(url + 'nagoya-spot-nagoya-farm-ballpark')
        scene.locator('#nagoya-spot-nagoya-farm-ballpark .ui-rpg-sheet-btn').click()
        action = scene.locator('[data-rpg-deed-btn]')
        stats = page.locator('[data-player-stats]')
        option = scene.get_by_role('checkbox', name='回復もする', exact=False)
        expect(option).not_to_be_checked()
        if hp == 94 or stamina < 3 or gold < 30:
            expect(option).to_be_disabled()
        if opt_in:
            option.check()
        if gold < 30:
            expect(action).to_be_disabled()
            expect(scene.locator('[data-rpg-gold]')).to_contain_text('29G')
            expect(scene.locator('[data-rpg-fame-text]')).to_contain_text('知名度 0pt')
        else:
            action.click()
            expect(scene.locator('[data-rpg-fame-text]')).to_contain_text('知名度 25pt')
            expect(option).not_to_be_checked()
            before = int(scene.locator('[data-rpg-gold]').inner_text().split()[1][:-1])
            action.click()
            expect(scene.locator('[data-rpg-gold]')).to_contain_text(f'{before - 30}G')
            expect(scene.locator('[data-rpg-fame-text]')).to_contain_text('知名度 50pt')
        page.goto(url + 'world')
        expect(stats).to_contain_text(f'スタミナ {stamina - (3 if opt_in else 0)}')
        expect(stats).to_contain_text(f'HP {min(94, hp + (16 if opt_in else 0))}')
    finally:
        page.close()


def _open_nagoya_save_tab(page, scene):
    scene.locator('[data-rpg-journal-btn]').click()
    scene.get_by_role('button', name='💾 セーブ').click()
    return scene.get_by_role('textbox', name='冒険データ')


def test_nagoya_purchase_deed_survives_save_and_restore(site, browser):
    """The mall deed is only in rpg.deeds (on_purchase), not in any npc.help: a save made after the purchase must still be accepted."""
    import pysaiyanweboo as ui

    page = browser.new_page(reduced_motion='reduce')
    url = site[1] + '/tools/#'
    scene = page.locator('#nagoya-map')
    try:
        page.goto(url + 'nagoya')
        scene.locator('.ui-world-pick-grid [data-emoji]').first.click()
        box = _open_nagoya_save_tab(page, scene)
        scene.get_by_text('セーブ文字列を作る', exact=True).click()
        start = ui.save_state(box.input_value())
        start['data']['gold'] = 500                                   # enough for the shop
        box.fill(ui.save_text(start))
        scene.get_by_role('button', name='読み込む').click()
        expect(scene.get_by_role('status').filter(has_text='冒険データを復元しました')).to_be_visible()
        scene.locator('.ui-rpg-journal-card .ui-rpg-close').click()
        page.goto(url + 'nagoya-spot-nagoya-aeon-mall')
        scene.locator('#nagoya-spot-nagoya-aeon-mall .ui-rpg-sheet-btn').click()
        scene.locator('.ui-rpg-card').get_by_role('button', name='🛒 おみせ').click()
        shop = scene.locator('.ui-rpg-card[aria-label="モール店員ナミのお店"]')
        shop.locator('.ui-rpg-row:has-text("ナゴヤエナジースカッシュ") button:has-text("かう")').click()
        expect(scene.locator('[data-rpg-fame-text]')).to_contain_text('知名度 15pt')
        shop.get_by_role('button', name='とじる', exact=True).click()
        box = _open_nagoya_save_tab(page, scene)
        scene.get_by_text('セーブ文字列を作る', exact=True).click()
        saved = ui.save_state(box.input_value())
        assert saved['data']['deed:mall-shopping'] == 1
        token = box.input_value()
        # a new visit: nothing is done yet, then the saved string brings the deed (and its fame) back
        page.goto(url + 'world')
        page.reload()
        page.goto(url + 'nagoya')
        picker = scene.locator('.ui-world-pick-grid [data-emoji]').first
        if picker.is_visible():
            picker.click()
        box = _open_nagoya_save_tab(page, scene)
        box.fill(token)
        scene.get_by_role('button', name='読み込む').click()
        expect(scene.get_by_role('status').filter(has_text='冒険データを復元しました')).to_be_visible()
        expect(scene.get_by_role('status').filter(has_text='復元できません')).to_have_count(0)
        scene.locator('.ui-rpg-journal-card .ui-rpg-close').click()
        expect(scene.locator('[data-rpg-fame-text]')).to_contain_text('知名度 15pt')
        box = _open_nagoya_save_tab(page, scene)
        scene.get_by_text('セーブ文字列を作る', exact=True).click()
        assert ui.save_state(box.input_value())['data']['deed:mall-shopping'] == 1
    finally:
        page.close()


def test_nagoya_save_accepts_every_declared_deed(site, browser):
    """Every id in rpg.deeds (help actions and purchase deeds alike) is a field of the save, so a save with all of them is restored."""
    import pysaiyanweboo as ui

    import importlib.util
    spec = importlib.util.spec_from_file_location('portfolio_world', ROOT / 'scripts/world.py')
    world = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(world)
    deed_ids = [d['id'] for d in world.example_data('nagoya')['rpg']['deeds']]
    assert 'mall-shopping' in deed_ids and len(deed_ids) == len(set(deed_ids))
    page = browser.new_page(reduced_motion='reduce')
    url = site[1] + '/tools/#'
    scene = page.locator('#nagoya-map')
    try:
        page.goto(url + 'nagoya')
        scene.locator('.ui-world-pick-grid [data-emoji]').first.click()
        box = _open_nagoya_save_tab(page, scene)
        scene.get_by_text('セーブ文字列を作る', exact=True).click()
        saved = ui.save_state(box.input_value())
        for deed in deed_ids:
            saved['data']['deed:' + deed] = 1
        box.fill(ui.save_text(saved))
        scene.get_by_role('button', name='読み込む').click()
        expect(scene.get_by_role('status').filter(has_text='冒険データを復元しました')).to_be_visible()
        scene.get_by_text('セーブ文字列を作る', exact=True).click()
        again = ui.save_state(box.input_value())['data']
        assert [d for d in deed_ids if again.get('deed:' + d) == 1] == deed_ids
    finally:
        page.close()


@pytest.mark.parametrize('width', [390, 1280])
def test_fake_paris_rescue_in_the_tools_shell(site, browser, width):
    context = browser.new_context(viewport={'width': width, 'height': 844},
                                  is_mobile=width == 390, has_touch=width == 390)
    page = context.new_page()
    errors, module_responses = [], {}
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('response', lambda response: module_responses.update({urlsplit(response.url).path: response.status}))
    page.route('https://**', lambda route: route.abort())
    try:
        page.goto(site[1] + '/tools/#paris')
        world = page.locator('#cities-map')
        expect(page.locator('[data-world-shell]')).to_have_attribute('data-world-route', 'paris')
        world.locator('.ui-world-pick-grid [data-emoji]').first.click()
        expect(world.locator('[data-rescue-hero]')).to_contain_text('見習い消防士')
        world.locator('[data-rescue-id="npc-captain"]').click()
        dialog = world.locator('.ui-rpg-card')
        expect(dialog).to_contain_text('マルゴ隊長')
        dialog.locator('.ui-rpg-close').click()
        drop = world.locator('[data-rescue-id="drop-capsule"]')
        drop.click()
        expect(drop).to_have_attribute('data-rescue-collected', 'true')
        world.locator('[data-floor="paris"] [data-fire-id="fire-0"]').click()
        expect(dialog).to_contain_text('小火スパーク')
        dialog.get_by_role('button', name='退避').click()
        expect(dialog).to_be_hidden()
        page.locator('[data-world-space]:not([hidden]) .ui-world-goto').select_option('tokyo')
        expect(page.locator('[data-world-shell]')).to_have_attribute('data-world-route', 'tokyo')
        expect(world.locator('[data-rescue-hero]')).to_be_hidden()
        assert module_responses['/tools/worlds/world.js'] == 200
        assert module_responses['/tools/vendor/web-ui/js/records.js'] == 200
        assert not errors
    finally:
        context.close()


@pytest.mark.parametrize('width', [390, 1280])
def test_osaka_detective_in_the_tools_shell(site, browser, width):
    context = browser.new_context(viewport={'width': width, 'height': 844},
                                  is_mobile=width == 390, has_touch=width == 390)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('https://**', lambda route: route.abort())
    try:
        page.goto(site[1] + '/tools/#osaka')
        space = page.locator('[data-world-shell]')
        expect(space).to_have_attribute('data-world-route', 'osaka')
        world = page.locator('#cities-map')
        world.locator('.ui-world-pick-grid [data-emoji]').first.click()
        expect(world.locator('[data-detective-hero]')).to_contain_text('見習い浪速調査員')
        drop = world.locator('[data-detective-id="drop-takoyaki"]')
        drop.click()
        expect(drop).to_have_attribute('data-detective-collected', 'true')
        page.locator('[data-world-space]:not([hidden]) .ui-world-goto').select_option('paris')
        expect(space).to_have_attribute('data-world-route', 'paris')
        expect(world.locator('[data-detective-hero]')).to_be_hidden()
        expect(world.locator('[data-rescue-hero]')).to_be_visible()
        assert not errors
    finally:
        context.close()


def test_world_favorites_keep_hidden_entries_and_remove_by_page_url(site, browser):
    context = browser.new_context()
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    origin = site[1]
    tools = origin + '/tools/#nagoya'
    header = page.locator('.ui-chrome .ui-world-favs')
    world = page.locator('#nagoya-map')

    def saved():
        return set(page.evaluate("JSON.parse(localStorage.getItem('portfolio-world:favorites/1'))['nagoya-map']"))

    def remove(href):
        header.locator('li').filter(has=page.locator(f'a[href="{href}"]')).locator('button').press("Enter")

    def open_favorites():
        page.locator('.ui-chrome [data-menu="favorites"] > summary').click()

    try:
        page.goto(tools)
        rows = world.locator('.ui-world-spots li:has(a[href^="#nagoya-spot-"])')
        expect(rows.first.locator('button')).to_have_attribute('aria-pressed', 'false')
        hrefs = rows.evaluate_all("(rows) => rows.slice(0, 33).map(row => row.querySelector('a').hash)")
        assert len(set(hrefs)) == 33
        rows.evaluate_all("(rows) => rows.slice(0, 30).forEach(row => row.querySelector('button').click())")
        for count in (31, 32, 33):
            rows.nth(count - 1).locator('button').evaluate('(button) => button.click()')
            expect(header.locator('a')).to_have_count(min(count, 32))
            expect(header.locator(f'a[href="/tools/{hrefs[count - 1]}"]')).to_have_count(1)
            assert saved() == set(hrefs[:count])

        oldest = f'/tools/{hrefs[0]}'
        expect(header.locator(f'a[href="{oldest}"]')).to_have_count(0)
        page.reload()
        page.locator('.ui-chrome [data-menu="settings"] > summary').click()
        page.select_option('.ui-chrome [data-lang]', 'en')
        expect(world.locator('[data-lang]')).to_have_value('en')
        expect(header.locator('a')).to_have_count(32)
        assert saved() == set(hrefs)
        assert world.locator('.ui-world-favs a').count() == 33

        # An unrelated favorite with the same fragment cannot remove this world's entry.
        other = f'/{hrefs[-1]}'
        page.evaluate("""href => document.dispatchEvent(new CustomEvent('ui-chrome-fav',
            {detail: {href, label: 'Another page', on: true}}))""", other)
        open_favorites()
        remove(other)
        assert saved() == set(hrefs)
        # An off-site entry with the same path and fragment is not owned by this world.
        offsite = f'https://example.test/tools/{hrefs[-1]}'
        page.evaluate("""href => document.dispatchEvent(new CustomEvent('ui-chrome-fav',
            {detail: {href, label: 'Off-site twin', on: true}}))""", offsite)
        remove(offsite)
        assert saved() == set(hrefs)
        # Removing a visible world entry reveals the oldest one and changes the world save once.
        remove(f'/tools/{hrefs[-1]}')
        expect(header.locator(f'a[href="{oldest}"]')).to_have_count(1)
        assert saved() == set(hrefs[:-1])

        # The home page shares the header but has no world controller to receive the live event.
        page.goto(origin + '/')
        open_favorites()
        remove(oldest)
        expect(header.locator(f'a[href="{oldest}"]')).to_have_count(0)
        page.goto(tools)
        expect(world.locator('.ui-world-favs a')).to_have_count(31)
        assert saved() == set(hrefs[1:-1])
        page.reload()
        expect(header.locator('a')).to_have_count(31)
        expect(header.locator(f'a[href="{oldest}"]')).to_have_count(0)
        assert saved() == set(hrefs[1:-1])
        assert not errors, errors
    finally:
        context.close()
