"""Map sharing and persistent pins in Chromium; the exercised flow also becomes a CI GIF."""
import base64
import json
import subprocess
from urllib.parse import parse_qs, urlsplit

import pytest

from test_front_page import ROOT, browser, expect, site  # shared staged site and Chromium


CLIP = '#tools-chrome [data-menu="clip"]'           # 📋 PySaiyanWeBoo's side clipboard: 🕘 what was copied
SHARE = '#tools-chrome [data-menu="more"]'          # ⋯ this screen's actions: the map's point link, open links and share text are its rows
MAP = '#map '                                     # 📍 PySaiyanWeBoo's coordinates part (scripts/map_tool.py gives it the manuscript's places and words)


def clip(page, shown=True, menu=CLIP):
    """📋 Opens (or shuts) a side menu (⋯ with ``menu=SHARE``); its rows are made from the page as it is when it opens."""
    if page.locator(menu).evaluate('m => m.open') != shown:
        page.locator(menu + ' > summary').click()
    return page.locator(menu)



def open_legacy(page):
    """Explicitly reveal the optional old point formats/pins panel."""
    panel = page.locator("#map-legacy")
    expect(panel).to_be_visible()
    if panel.get_attribute("open") is None:
        panel.locator(":scope > summary").click()
    expect(page.locator("#map")).to_be_visible()


def formats(page):
    """The part's "all formats" list as {label: text} (it sits in a closed <details>)."""
    return page.evaluate("() => Object.fromEntries([...document.querySelectorAll('#map [data-out] dt')].map(dt => [dt.textContent, dt.nextElementSibling.textContent]))")


def radio(page, value):
    return page.locator(f'{MAP}input[type="radio"][value="{value}"]')



@pytest.mark.parametrize(
    "width,theme,lang",
    [(w, t, l) for w in (320, 1280) for t in ("modern", "github-like") for l in ("ja", "en")],
)
def test_minimal_coordinate_reference_no_location_or_automatic_sharing(site, browser, width, theme, lang):
    from test_front_page import choose, COLOURS

    page = browser.new_page(viewport={"width":width,"height":900})
    errors, external = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: external.append(request.url) if not request.url.startswith(site[1]) else None)
    page.route("https://**", lambda route: route.abort())
    page.add_init_script("""window.locationCalls=0;window.shareCalls=0;
       for(const name of ["getCurrentPosition","watchPosition"]) navigator.geolocation[name]=()=>{window.locationCalls++;throw Error("location requested")};
       Object.defineProperty(navigator,"share",{configurable:true,value:async()=>{window.shareCalls++}})""")
    try:
        page.goto(site[1]+"/tools/#maps")
        expect(page.locator("[data-route-result]")).to_be_visible()
        choose(page, "[data-lang]", lang)
        choose(page, COLOURS, theme)
        clip(page, False, '#tools-chrome [data-menu="settings"]')
        expect(page.locator(".ui-chrome [data-lang]")).to_have_value(lang)
        expect(page.locator("body")).to_have_attribute("data-ui-theme", theme)
        expect(page.locator("#map-legacy")).not_to_have_attribute("open","")
        expect(page.locator("#map")).to_be_hidden()
        expect(clip(page, menu=SHARE).locator("[data-chrome-share-action]")).to_have_count(0)
        clip(page, False, SHARE)
        expect(page.locator("[data-route-summary]")).to_contain_text("1.84 km / 南西 205.6°")
        expect(page.locator("[data-route-summary]")).to_contain_text("北東 25.6°")
        expect(page.locator("[data-route-landmarks] li")).to_have_count(3)
        expect(page.locator("[data-route-landmarks] li").first).to_contain_text("有楽町駅")
        expect(page.locator("[data-route-marker]")).to_have_count(5)
        page.locator("[data-route-pick]").select_option("tokyo-yurakucho")
        expect(page.locator("[data-route-observation]")).to_contain_text("32.5 m / 右側")
        expect(page.locator("[data-observation-line]")).to_have_count(1)
        expect(page.locator("[data-route-marker]")).to_have_count(5)
        page.locator("[data-route-swap]").click()
        expect(page.locator("[data-route-summary]")).to_contain_text("A: 新橋駅")
        page.locator("[data-route-start]").fill("91,139")
        page.locator("[data-route-show]").click()
        expect(page.locator("[data-route-result]")).to_be_hidden()
        expect(page.locator("[data-route-marker]")).to_have_count(0)
        page.locator("[data-route-start]").fill("0,179")
        page.locator("[data-route-end]").fill("0,-179")
        page.locator("[data-route-show]").click()
        expect(page.locator("[data-route-summary]")).to_contain_text("222.39 km / 東 90.0°")
        expect(page.locator("[data-route-landmark-status]")).to_contain_text("目印はありません")
        expect(page.locator("[data-route-marker]")).to_have_count(2)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate("[window.locationCalls,window.shareCalls]")==[0,0]
        assert not errors
        # New coordinate panel does not fetch arbitrary map tiles or a place lookup. The shell's pre-existing
        # model/static imports can be requested independently; verify no map or geocoding provider receives inputs.
        assert not [url for url in external if any(x in url.lower() for x in ("maps.apple", "google.com/maps", "openstreetmap", "overpass", "geocod", "nominatim"))]
        open_legacy(page)
        expect(clip(page, menu=SHARE).locator("[data-chrome-share-action]")).to_have_count(1)
    finally:
        page.close()


def test_map_links_pins_and_share_with_gif(site, browser):
    from pswlib import gif as psw_gif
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
        open_legacy(page)
        expect(page).to_have_title('📍 地図・座標生成工房')
        expect(page.get_by_role('heading', level=1)).to_have_text('📍 地図・座標生成工房')
        expect(page.locator(MAP + '[data-place] option')).to_have_count(9)       # 自分で入力 and the manuscript's 8 places, no Parallel Tokyo
        native_place = page.locator(MAP + '[data-place]')
        expect(native_place).to_have_value('tokyo-station')
        assert native_place.evaluate('el=>el.selectedOptions[0].textContent') == '東京駅'   # 📍 #832: live selectedOptions, not only the static attribute
        expect(native_place.locator('option[value="tokyo-station"]')).to_have_attribute('selected', '')
        expect(page.locator(MAP + '[data-point-preview]')).to_contain_text('東京駅')
        expect(page.locator(MAP + '[data-point-preview]')).to_contain_text('35.681236')
        radio(page, 350).check()
        page.locator(MAP + '[data-place]').select_option('nagoya-station')
        expect(page.locator(MAP + '[data-name]')).to_have_value('名古屋駅')
        expect(radio(page, 350)).to_be_checked()                                # a place keeps the radius
        point = '35.170915,136.881537'
        google = page.locator(MAP + '[data-open="google"]').get_attribute('href')
        apple = page.locator(MAP + '[data-open="apple"]').get_attribute('href')
        assert parse_qs(urlsplit(google).query) == {'api': ['1'], 'query': [point]}
        assert parse_qs(urlsplit(apple).query)['ll'] == [point]
        expect(page.locator(MAP + '[data-open="google"]')).to_be_hidden()          # 📤 the map's links and copies are rows of the side's share
        side = clip(page, menu=SHARE)
        expect(side.get_by_role('button', name='🔗 Google Mapsを開く', exact=True)).to_be_visible()
        expect(side.get_by_role('button', name='📋 Apple Mapsを開く', exact=True)).to_be_visible()
        expect(side.locator('[data-share-quote]')).to_be_visible()                # … above the page's own quote
        shot('Nagoya Station: point links in the side 📤 and a 350 m region')
        clip(page, False, SHARE)
        expect(clip(page).locator('[data-chrome-copy-row]')).to_have_count(0)    # 📋 holds no map rows now
        clip(page, False)
        page.locator(MAP + '[data-pin]').click()
        expect(page.locator(MAP + '[data-pins-list]')).to_contain_text('名古屋駅')
        page.locator(MAP + '[data-pin]').click()  # same coordinate updates rather than duplicating
        assert page.locator(MAP + '[data-pins-list] li').count() == 1
        side = clip(page, menu=SHARE)
        side.get_by_role('button', name='📋 地点リンク', exact=True).click()   # the row presses the map's own copy
        expect(page.locator(MAP + '[data-note]')).to_have_text('コピーしました。')
        shared = page.evaluate('navigator.clipboard.readText()')
        clip(page, False, SHARE)
        expect(clip(page).locator('[data-clip-held] button')).to_have_count(1)       # 🕘 📋 keeps what was copied
        expect(clip(page).locator('[data-clip-held] button')).to_have_attribute('title', shared)
        clip(page, False)
        assert parse_qs(urlsplit(shared).query)['lat'] == ['35.170915']
        assert parse_qs(urlsplit(shared).query)['radius_m'] == ['350']
        page.reload()
        open_legacy(page)
        expect(page.locator(MAP + '[data-pins-list]')).to_contain_text('名古屋駅')
        page.locator(MAP + '[data-pins-list] button').first.click()
        expect(page.locator(MAP + '[data-name]')).to_have_value('名古屋駅')
        expect(radio(page, 350)).to_be_checked()
        expect(page.locator(MAP + '[data-pins-list]')).to_contain_text('半径: 350 m')
        page.locator(MAP + '[data-pins-list]').scroll_into_view_if_needed()
        shot('Pin retained after reload; duplicate pin updates')

        # A recipient's browser opens the coordinate, without silently saving a pin.
        other = browser.new_context()
        try:
            recipient = other.new_page()
            recipient.goto(shared)
            expect(recipient.locator(MAP + '[data-lat]')).to_have_value('35.170915')
            expect(recipient.locator(MAP + '[data-name]')).to_have_value('名古屋駅')
            expect(radio(recipient, 350)).to_be_checked()
            assert json.loads(formats(recipient)['範囲データ（JSON）'])['radius_m'] == 350
            expect(recipient.locator(MAP + '[data-pins-list]')).to_have_text('ピンはまだありません。')
        finally:
            other.close()

        expect(page.locator(MAP + '[data-open="place"]')).to_be_hidden()        # 🗼 no place of the list opens another page
        page.locator(MAP + '[data-pin]').scroll_into_view_if_needed()
        # Native share is verified at its browser API boundary; no external recipient is contacted.
        page.evaluate('Object.defineProperty(navigator,"share",{configurable:true,value:async data=>{window.shared=data}})')
        expect(page.locator(MAP + '[data-share]')).to_be_hidden()
        clip(page, menu=SHARE).locator('[data-chrome-share-action]').click()
        expect(page.locator(MAP + '[data-note]')).to_have_text('共有しました。')
        payload = page.evaluate('window.shared')
        assert google in payload['text'] and apple in payload['text']
        assert '半径: 350 m' in payload['text']
        assert payload['url'] == shared
        page.get_by_role('button', name='解除: 名古屋駅').click()
        page.reload()
        open_legacy(page)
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
            encoder.set_content(psw_gif.gif_recorder_document())
            encoder.evaluate('() => {window.rec=new UiGif.Recorder({width:392,height:840,caption:32})}')
            encoder.evaluate('items => rec.add(items)', frames)
            encoded = encoder.evaluate('() => rec.encodeBase64({})')
            from btklib import gif_recorder
            target = gif_recorder.gif_targets(ROOT / 'test-results/maps', ['map-links-pins'], run_details=['timestamp'])['map-links-pins']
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
        open_legacy(page)
        page.locator(MAP + '[data-lat]').fill(lat)
        page.locator(MAP + '[data-lon]').fill(lon)
        expect(page.locator(MAP + '[data-status]')).to_have_text('緯度は−90〜90度、経度は−180〜180度の数値を入力してください。')
        assert page.locator(MAP + '[data-open="google"]').get_attribute('href') is None
        assert page.locator(MAP + '[data-open="apple"]').get_attribute('href') is None
        expect(page.locator(MAP + '[data-pin]')).to_be_disabled()
        expect(page.locator(MAP + '[data-share-text]')).to_have_value('')
    finally:
        page.close()


@pytest.mark.parametrize('width, theme', [(320, 'github-like'), (1280, 'modern')])   # each width once, each theme once
def test_maps_compact_workspace_and_single_share_menu(site, browser, theme, width):
    from test_front_page import choose, COLOURS

    page = browser.new_page(viewport={'width': width, 'height': 800})
    try:
        page.goto(site[1] + '/tools/#maps')
        open_legacy(page)
        choose(page, COLOURS, theme)
        expect(page.locator('body')).to_have_attribute('data-ui-theme', theme)
        clip(page, False, '#tools-chrome [data-menu="settings"]')
        result = page.locator(MAP + '.ui-coord-result')
        expect(result.locator('[data-point-preview]')).to_contain_text('東京駅')
        lat, lon = [page.locator(MAP + '[data-' + axis + ']').bounding_box() for axis in ('lat', 'lon')]
        assert abs(lat['y'] - lon['y']) < 2
        assert lon['x'] >= lat['x'] + lat['width'] - 1
        inputs = page.locator(MAP + '.ui-coord-workspace > div').first.bounding_box()
        output = result.bounding_box()
        if width == 1280:
            assert output['x'] >= inputs['x'] + inputs['width'] - 1
        else:
            assert output['y'] >= inputs['y'] + inputs['height'] - 1
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        expect(page.locator(MAP + '[data-share]')).to_be_hidden()
        menu = clip(page, menu=SHARE)
        expect(menu.locator('[data-chrome-share-action]')).to_have_count(1)
        clip(page, False, SHARE)
        page.locator(MAP + '[data-lat]').fill('91')
        expect(result.locator('[data-point-preview]')).to_have_text('')
        expect(page.locator(MAP + '[data-pin]')).to_be_disabled()
        expect(clip(page, menu=SHARE).locator('[data-chrome-share-action]')).to_have_count(0)
    finally:
        page.close()


def test_maps_url_storage_and_clipboard_fallbacks(site, browser):
    page = browser.new_page()
    try:
        page.add_init_script('''Storage.prototype.setItem=()=>{throw Error('denied')};
            Object.defineProperty(navigator,'clipboard',{value:{writeText:async()=>{throw Error('denied')}}});
            Object.defineProperty(navigator,'share',{value:undefined});''')
        page.goto(site[1] + '/tools/?lat=0&lon=0&name=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E#maps')
        open_legacy(page)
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
        clip(page, menu=SHARE).get_by_role('button', name='📋 Apple Mapsを開く', exact=True).click()   # the link's address, by the fallback copy
        expect(page.locator(SHARE + ' [data-share-said]')).to_have_text('📋 ✅')
        assert page.evaluate('window.fallbackCopy') == page.locator(MAP + '[data-open="apple"]').get_attribute('href')
        clip(page, False, SHARE)
        page.evaluate("() => { document.execCommand = () => false; }")
        expect(page.locator(MAP + '[data-share]')).to_be_hidden()
        clip(page, menu=SHARE).locator('[data-chrome-share-action]').click()
        expect(page.locator(MAP + '[data-note]')).to_contain_text('選択したテキスト')
        text = page.locator(MAP + '[data-share-text]')
        expect(text).to_be_focused()
        assert text.evaluate('(field) => field.selectionEnd - field.selectionStart') == len(text.input_value())
        assert '0.000000%2C0.000000' in text.input_value()
        page.locator(MAP + '[data-url]').fill('https://maps.apple.com/?ll=35.170915%2C136.881537&q=Nagoya')
        page.locator(MAP + '[data-use-url]').click()
        expect(page.locator(MAP + '[data-place]')).to_have_value('nagoya-station')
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
        open_legacy(page)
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
        open_legacy(page)
        expect(page.locator(MAP + '[data-nearby]')).to_be_hidden()                 # no place inside: no list
        shown = formats(page)
        area = json.loads(shown['範囲データ（JSON）'])
        assert area['radius_m'] == radius
        assert area['bounds']['wraps_antimeridian'] == wraps
        assert -90 <= area['bounds']['south'] <= area['bounds']['north'] <= 90
        apple = parse_qs(urlsplit(shown['Apple Maps（範囲）']).query)
        assert 'spn' not in apple  # a single span cannot describe these two cases
    finally:
        page.close()


def test_nearby_lists_the_representative_places_inside_the_radius(site, browser):
    page = browser.new_page()
    try:
        page.goto(site[1] + '/tools/?lat=35.17&lon=136.88&name=中心&radius_m=1000#maps')
        open_legacy(page)
        expect(page.locator(MAP + '[data-place]')).to_have_value('')               # an arbitrary centre, not a place of the list
        near = page.locator(MAP + '[data-nearby-list]')
        expect(near).to_contain_text('名古屋駅')
        expect(near).not_to_contain_text('バンテリンドーム')
        expect(near.locator('a')).to_have_count(0)                                 # 🗼 a place opens no other page
        radio(page, 0).check()
        assert '範囲データ（JSON）' not in formats(page)
        expect(page.locator(MAP + '[data-nearby]')).to_be_hidden()
    finally:
        page.close()


def test_a_tokyo_sheet_opens_the_map_at_its_coordinates(site, browser):
    page = browser.new_page()
    try:
        assert page.request.get(site[1] + '/tools/maps/tokyo.html').status == 404
        page.goto(site[1] + '/tools/#cities-spot-tokyo-kanda')
        page.locator('#cities-map .ui-world-pick-grid [data-emoji]').first.click()
        sheet = page.locator('#cities-spot-tokyo-kanda')
        expect(sheet).to_be_visible()
        expect(page.locator('#worlds .map-point-link')).to_have_count(21)
        sheet.get_by_role('link', name='この地点の地図・座標生成工房').click()
        open_legacy(page)
        expect(page.locator(MAP + '[data-lat]')).to_have_value('35.691800')
        expect(page.locator(MAP + '[data-name]')).to_have_value('神田')
        expect(page.locator(MAP + '[data-place]')).to_have_value('')               # 神田 is not one of the map's own places
    finally:
        page.close()


def _place_choice(page):
    """Live pull-down state: value, selectedOptions text, and which option still carries the static selected attribute."""
    return page.locator(MAP + '[data-place]').evaluate("""el => ({
      value: el.value,
      text: el.selectedOptions[0] && el.selectedOptions[0].textContent,
      attr: [...el.options].filter(option => option.hasAttribute('selected')).map(option => option.value),
      chosen: [...el.options].filter(option => option.selected).map(option => option.value),
    })""")


def test_maps_place_select_follows_the_live_point_apart_from_the_static_attribute(site, browser):
    """📍 #832: the closed pull-down follows the live point. The static selected attribute stays on the start place."""
    page = browser.new_page()
    try:
        page.goto(site[1] + '/tools/#maps')
        open_legacy(page)
        assert _place_choice(page) == {'value': 'tokyo-station', 'text': '東京駅',
                                       'attr': ['tokyo-station'], 'chosen': ['tokyo-station']}
        page.goto(site[1] + '/tools/?lat=35.170915&lon=136.881537&name=名古屋駅#maps')
        open_legacy(page)
        assert _place_choice(page) == {'value': 'nagoya-station', 'text': '名古屋駅',
                                       'attr': ['tokyo-station'], 'chosen': ['nagoya-station']}
        page.goto(site[1] + '/tools/?lat=35.17&lon=136.88&name=中心#maps')
        open_legacy(page)
        assert _place_choice(page) == {'value': '', 'text': '自分で入力',
                                       'attr': ['tokyo-station'], 'chosen': ['']}
        page.goto(site[1] + '/tools/#maps')
        open_legacy(page)
        page.locator(MAP + '[data-lat]').fill('35.000000')
        page.locator(MAP + '[data-lon]').fill('135.000000')
        assert _place_choice(page) == {'value': '', 'text': '自分で入力',
                                       'attr': ['tokyo-station'], 'chosen': ['']}
        page.locator(MAP + '[data-place]').select_option('osaka-station')
        page.locator(MAP + '[data-pin]').click()
        page.reload()
        open_legacy(page)
        expect(page.locator(MAP + '[data-pins-list]')).to_contain_text('大阪駅')
        assert _place_choice(page)['value'] == 'tokyo-station'                     # reload starts at the manuscript point again
        page.locator(MAP + '[data-pins-list] button').first.click()
        assert _place_choice(page) == {'value': 'osaka-station', 'text': '大阪駅',
                                       'attr': ['tokyo-station'], 'chosen': ['osaka-station']}
    finally:
        page.close()


def test_the_header_spell_restores_only_current_settings(site, browser):
    from pswlib import parts as psw_parts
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
            box.fill(psw_parts.save_text({'📜': values, 'scope': spell_scope}, 64))
            cast.click()
            expect(status).to_contain_text('⚠️')
            assert storage() == original
        box.fill(psw_parts.save_text({'📜': kept, 'scope': scope}, 64))
        with page.expect_navigation():
            cast.click()
        expect(header).to_be_visible()
        assert {k: storage().get(k) for k in kept} == kept
        assert not {'web-ui-theme', 'web-ui-labels'} & storage().keys()
        open_spell()
        header.locator('[data-spell-kinds]').select_option('64')
        header.locator('[data-spell="write"]').click()
        expect(status).to_contain_text('📜')
        exported = psw_parts.save_state(box.input_value(), 64)
        assert exported['scope'] == scope and kept.items() <= exported['📜'].items()
        assert not {'web-ui-theme', 'web-ui-labels'} & exported['📜'].keys()
    finally:
        page.close()


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["github-like", "modern"])
def test_maps_design_preserves_live_place_and_pin(site, browser, width, theme):
    from test_front_page import choose, COLOURS

    context = browser.new_context(viewport={"width": width, "height": 800},
                                  permissions=["clipboard-read", "clipboard-write"])
    page = context.new_page()
    try:
        page.goto(site[1] + "/tools/#maps")
        open_legacy(page)
        choose(page, COLOURS, theme)
        clip(page, False, '#tools-chrome [data-menu="settings"]')
        root = page.locator('[data-ui-design-scope="maps"]')
        expect(root).to_have_attribute("data-ui-design", "standard")
        expect(root.locator("#maps-design-choice")).to_be_hidden()
        native_place = page.locator(MAP + '[data-place]')
        expect(native_place).to_have_value("tokyo-station")
        assert native_place.evaluate("el=>el.selectedOptions[0].textContent") == "東京駅"
        native_place.select_option("nagoya-station")
        radio(page, 350).check()
        page.locator(MAP + '[data-pin]').click()
        original_formats = formats(page)
        page.evaluate("""() => {window.mapDesignBefore = {
            map: document.querySelector('#map'), input: document.querySelector('#map [data-lat]'),
            pins: document.querySelector('#map [data-pins-list]')};}""")
        for preset in ("reading", "standard", "reading"):
            choose(page, '[data-chrome-choice="maps-design"]', preset)
            clip(page, False, '#tools-chrome [data-menu="settings"]')
            expect(root).to_have_attribute("data-ui-design", preset)
            expect(root.locator("#maps-design-choice")).to_have_value(preset)
            assert page.evaluate("""() => {const before=window.mapDesignBefore;
              return before.map===document.querySelector('#map') &&
              before.input===document.querySelector('#map [data-lat]') &&
              before.pins===document.querySelector('#map [data-pins-list]');}""")
            expect(page.locator(MAP + '[data-name]')).to_have_value("名古屋駅")
            expect(radio(page, 350)).to_be_checked()
            expect(page.locator(MAP + "[data-pins-list] li")).to_have_count(1)
            assert formats(page) == original_formats
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            result = page.locator(MAP + ".ui-coord-result").bounding_box()
            inputs = page.locator(MAP + ".ui-coord-workspace > div").first.bounding_box()
            if preset == "reading" or width == 320:
                assert result["y"] >= inputs["y"] + inputs["height"] - 1
            else:
                assert result["x"] >= inputs["x"] + inputs["width"] - 1
        side = clip(page, menu=SHARE)
        side.get_by_role("button", name="📋 地点リンク", exact=True).click()
        shared = page.evaluate("navigator.clipboard.readText()")
        assert parse_qs(urlsplit(shared).query)["radius_m"] == ["350"]
        page.reload()
        open_legacy(page)
        expect(root).to_have_attribute("data-ui-design", "reading")
        expect(page.locator(MAP + '[data-pins-list]')).to_contain_text("名古屋駅")
        page.locator(MAP + '[data-pins-list] button').first.click()
        assert formats(page) == original_formats
    finally:
        context.close()


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["github-like", "modern"])
def test_world_design_switch_keeps_city_and_sheet(site, browser, width, theme):
    from test_front_page import choose, COLOURS

    page = browser.new_page(viewport={"width": width, "height": 800})
    try:
        page.goto(site[1] + "/tools/#cities-spot-tokyo-kanda")
        choose(page, COLOURS, theme)
        clip(page, False, '#tools-chrome [data-menu="settings"]')
        root = page.locator('[data-ui-design-scope="worlds"]')
        shell = root.locator('[data-world-shell]')
        expect(shell).to_have_attribute("data-world-route", "tokyo")
        page.locator('#cities-map .ui-world-pick-grid [data-emoji]').first.click()
        sheet = page.locator('#cities-spot-tokyo-kanda')
        expect(sheet).to_be_visible()
        before = page.evaluate("""() => {const shell=document.querySelector('[data-world-shell]');
            window.worldDesignBefore={shell,player:shell.player,city:document.querySelector('#cities-map'),
            sheet:document.querySelector('#cities-spot-tokyo-kanda')};
            return document.querySelector('[data-player-stats]').textContent;}""")
        for preset in ("reading", "standard"):
            choose(page, '[data-chrome-choice="worlds-design"]', preset)
            clip(page, False, '#tools-chrome [data-menu="settings"]')
            expect(root).to_have_attribute("data-ui-design", preset)
            expect(shell).to_have_attribute("data-world-route", "tokyo")
            expect(sheet).to_be_visible()
            assert page.evaluate("""() => {const old=window.worldDesignBefore;
              return old.shell===document.querySelector('[data-world-shell]') &&
              old.player===old.shell.player && old.city===document.querySelector('#cities-map') &&
              old.sheet===document.querySelector('#cities-spot-tokyo-kanda');}""")
            assert page.locator('[data-player-stats]').text_content() == before
        sheet.get_by_role('link', name='この地点の地図・座標生成工房').click()
        open_legacy(page)
        expect(page.locator(MAP + '[data-name]')).to_have_value('神田')
        expect(page.locator(MAP + '[data-lat]')).to_have_value('35.691800')
    finally:
        page.close()


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize("theme", ["github-like", "modern"])
def test_village_names_picker_and_relic_header_are_readable(site, browser, width, theme):
    from test_front_page import choose, COLOURS

    page = browser.new_page(viewport={"width": width, "height": 937}, reduced_motion="reduce")
    try:
        page.goto(site[1] + "/tools/#worlds")
        choose(page, COLOURS, theme)
        clip(page, False, '#tools-chrome [data-menu="settings"]')
        world = page.locator('[data-world-space="overworld"] .ui-world').first
        expect(world).to_have_attribute("data-names", "dots")
        picker = world.locator(".ui-world-pick")
        expect(picker).to_be_visible()
        expect(picker.locator("h3")).to_have_text("あなたの絵文字をえらんでください")
        expect(picker.locator("label")).to_contain_text("16文字まで")
        avatar = world.locator(".ui-player span").first
        original = avatar.text_content()
        picker.locator("[data-pick-close]").click()
        expect(picker).to_be_hidden()
        expect(avatar).to_have_text(original)

        settings = world.locator('details[data-menu="settings"]').first
        def reopen():
            if not settings.evaluate("el=>el.open"):
                settings.locator("> summary").click()
            settings.locator("[data-pick-open]").click()
            expect(picker).to_be_visible()
        reopen()
        picker.locator('button[type="submit"]').click()  # no new input: preserve current avatar
        expect(picker).to_be_hidden()
        expect(avatar).to_have_text(original)
        reopen()
        box = picker.locator('input[name="emoji"]')
        box.fill("a" * 17)
        picker.locator('button[type="submit"]').click()
        expect(picker).to_be_visible()
        assert box.evaluate("el=>!el.validity.valid")
        box.fill("🐱")
        picker.locator('button[type="submit"]').click()
        expect(picker).to_be_hidden()
        expect(avatar).to_have_text("🐱")
        page.mouse.move(0, 0)
        # In compact village mode only the near/focused ordinary name is exposed; all existing marks remain available.
        names = world.locator('.ui-floor[data-floor="meadow"] .ui-spot').evaluate_all("""es=>es.filter(e=>e.getBoundingClientRect().width && parseFloat(getComputedStyle(e).fontSize)>0).map(e=>e.textContent)""")
        assert len(names) <= 1, names
        assert world.locator('.ui-floor[data-floor="meadow"] .ui-spot').count() == 18
        relic = page.locator("#world-relics-btn")
        assert relic.evaluate("""e=>{
          const text=document.createRange(), count=e.querySelector('#world-relics-count');
          text.selectNode(e.firstChild);
          const a=text.getBoundingClientRect(),b=count.getBoundingClientRect();
          return a.height>0 && b.height>0 && Math.min(a.bottom,b.bottom)>Math.max(a.top,b.top) && a.right <= b.left+1;
        }""")
        # 🏷️ #809: names mode keeps 村長・道具屋・はじまりの村・研究員 readable instead of stacking them on one row.
        if not settings.evaluate("el=>el.open"):
            settings.locator("> summary").click()
        world.locator("[data-names-pick]").select_option("names")
        expect(world).to_have_attribute("data-names", "names")
        overlapping = """spots => {
          const wanted = ['道具屋の店主', '村長', 'はじまりの村', '研究員'];
          const boxes = spots.filter(e => wanted.some(name => e.textContent.includes(name))).map(e => {
            const r = e.getBoundingClientRect();
            return {text: e.textContent.trim(), l: r.left, r: r.right, t: r.top, b: r.bottom};
          });
          const hits = [];
          for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
            const a = boxes[i], b = boxes[j];
            const ox = Math.min(a.r, b.r) - Math.max(a.l, b.l), oy = Math.min(a.b, b.b) - Math.max(a.t, b.t);
            if (ox > 2 && oy > 2) hits.push([a.text, b.text, ox, oy]);
          }
          return {boxes, hits};
        }"""
        # ⏳ retried until the four names stand apart (a condition, not a fixed pause), then measured once more for the message
        page.wait_for_function(f"""world => {{ const seen = ({overlapping})([...world.querySelectorAll('.ui-floor[data-floor="meadow"] .ui-spot')]);
          return seen.boxes.length === 4 && !seen.hits.length; }}""", arg=world.element_handle(), timeout=5000)
        overlap = world.locator('.ui-floor[data-floor="meadow"] .ui-spot').evaluate_all(overlapping)
        assert len(overlap["boxes"]) == 4 and not overlap["hits"], overlap
        # 🙂 #848: once an emoji is chosen a reload keeps it and does not ask again; 🙂✏️ in ⚙️ still reopens the picker.
        page.reload()
        expect(world).to_have_attribute("data-js", "")
        expect(avatar).to_have_text("🐱")
        expect(picker).to_be_hidden()
        reopen()
        picker.locator("[data-pick-close]").click()
        expect(picker).to_be_hidden()
        expect(avatar).to_have_text("🐱")
    finally:
        page.close()
