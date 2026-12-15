"""Portfolio map links and local pins: PySaiyanWeBoo's coordinates part (places, 📌 pins, share) fed with Parallel Tokyo's points from
scripts/world.py, and the way back from a place of the world to the map."""
import html
import json
import re
import runpy
from pathlib import Path
from urllib.parse import urlencode


def manuscript(text):
    """📍 The tool's title and words from its manuscript (docs/tool-maps.md): its ``# `` line, and what its ``app: maps`` fence
    carries, ``words`` (name, text: PySaiyanWeBoo's coordinates part, a word left out stays English) and ``tokyo`` (name, text:
    the way between Parallel Tokyo and the map, ``link``, ``back``, ``range`` with its ``{n}`` metres, ``unread``, and without JavaScript
    ``noscript`` and ``open``)."""
    title = re.match(r'# (.+)\n', text)
    data = runpy.run_path(str(ROOT / 'tools/rich_markdown.py'))['app_data'](text, 'maps')
    said = {}
    for key in ('words', 'tokyo'):
        rows = data.get(key)
        if not isinstance(rows, list) or not all(isinstance(row, dict) and set(row) == {'name', 'text'} and isinstance(row['text'], str)
                                                 and row['text'] for row in rows) or len({row['name'] for row in rows}) != len(rows):
            raise ValueError(f'{MANUSCRIPT}: app: maps carries {key}[n]{{name,text}}, a name once')
        said[key] = {row['name']: row['text'] for row in rows}
    if not title or set(data) != {'words', 'tokyo'} or set(said['tokyo']) != {'link', 'back', 'range', 'unread', 'noscript', 'open'} or '{n}' not in said['tokyo']['range']:
        raise ValueError(f'{MANUSCRIPT}: a # title, and words and tokyo (link, back, range with {{n}}, unread, noscript, open) in app: maps')
    return title[1].strip(), said['words'], said['tokyo']


ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = 'docs/tool-maps.md'
TITLE, WORDS, TOKYO = manuscript((ROOT / MANUSCRIPT).read_text(encoding='utf-8'))

# One radius contract for the query string and the Tokyo handoff.
RANGE_HELPERS = r'''
function readRadius(raw){
 const text=String(raw).normalize('NFKC').trim().replace(/\u2212/g,'-');
 if(!/^[+]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$/.test(text))throw Error('radius');
 const value=Number(text);if(!Number.isFinite(value)||value<0)throw Error('radius');return value;
}
'''

TOKYO_SCRIPT = r'''
__RANGE_HELPERS__
const query=new URLSearchParams(location.search),banner=document.getElementById('tokyo-range');
try{const radius=readRadius(query.get('radius_m')??'100');
 for(const link of document.querySelectorAll('.map-point-link')){const url=new URL(link.href);url.searchParams.set('radius_m',String(radius));link.href=url.href}
 if(query.has('lat')||query.has('lon')){
  const [lat,lon]=globalThis.pswbCoordinates.parseCoordinate(query.get('lat')||'',query.get('lon')||'');
  const back=new URL('./',location.href);back.search=new URLSearchParams({lat:lat.toFixed(6),lon:lon.toFixed(6),name:(query.get('name')||'').slice(0,80),radius_m:String(radius)});back.hash='maps';
  document.getElementById('area-return').href=back.href;document.getElementById('area-return').hidden=false;
 }
 if(radius>0&&query.has('radius_m')){banner.hidden=false;document.getElementById('tokyo-range-label').textContent=SAID.range.replace('{n}',radius)}
}catch{banner.hidden=false;document.getElementById('tokyo-range-label').textContent=SAID.unread}
'''


COORDINATES_MODULE = '<script type="module" src="./vendor/pswb/js/coordinates.js"></script>'   # 🧰 from tools/ (the screen)


def tokyo_points(cities):
    tokyo = next(f for f in cities['floors'] if f['id'] == 'tokyo')
    return [dict(id='tokyo-' + p['id'], label=p['label'], lat=p['lat'], lon=p['lon'])
            for p in tokyo['place']['points']]


def map_spec(points):
    """📍 The coordinates part's spec: Tokyo's points are the places (each opens its sheet in the world of this screen), 📌 pins and share on."""
    first = points[0]
    return {'id': 'map', 'point': {'lat': first['lat'], 'lon': first['lon'], 'label': first['label']}, 'radius': 100, 'pins': 'portfolio-map-pins/1', 'share': True,
            'places': [{**point, 'href': '#cities-spot-' + point['id']} for point in points], 'words': WORDS}


def map_document(ui, points):
    # 📝 the notes under it are the manuscript's (docs/tool-maps.md, below its app: maps fence)
    body = (f'<main class="ui-page"><h1>{html.escape(TITLE)}</h1>' + ui.coordinates_html(map_spec(points))
            + f'<noscript><p>{html.escape(TOKYO["noscript"])}<a href="./#tokyo">{html.escape(TOKYO["open"])}</a></p></noscript></main>')
    # 🧰 The screen shows this panel when asked for: the world may have loaded the module first, so the part is bound here (once).
    bind = ui.module_script('globalThis.pswbCoordinates.bindCoordinates();')
    return ui.render_document(title=TITLE, trusted_html=body + COORDINATES_MODULE + bind, css=ui.bundled_css())


def tokyo_links(ui, world, points):
    # Keep PSWB's world behaviour and favorites; add a real-coordinate link to each existing sheet.
    for p in points:
        href = './?' + urlencode({'lat': ui.fixed(p['lat'], 6), 'lon': ui.fixed(p['lon'], 6), 'name': p['label']}) + '#maps'   # 🧰 the screen's map panel
        link = f'<p><a class="ui-button map-point-link" href="{html.escape(href, quote=True)}">{html.escape(TOKYO["link"])}</a></p>'
        pattern = r'(<article\b[^>]*\bid="cities-spot-' + re.escape(p['id']) + r'"[^>]*>.*?)(</article>)'
        world, count = re.subn(pattern, lambda m: m[1] + link + m[2], world, count=1, flags=re.S)
        if count != 1:
            raise ValueError(f'PSWB city sheet missing: {p["id"]}')
    banner = '<p id="tokyo-range" hidden><span id="tokyo-range-label"></span></p><p><a id="area-return" hidden>' + html.escape(TOKYO['back']) + '</a></p>'
    return banner + world


def tokyo_modules(ui):
    script = TOKYO_SCRIPT.replace('__RANGE_HELPERS__', RANGE_HELPERS + 'const SAID=' + json.dumps(TOKYO, ensure_ascii=False).replace('<', '\\u003c') + ';')
    return COORDINATES_MODULE + ui.module_script(script)
