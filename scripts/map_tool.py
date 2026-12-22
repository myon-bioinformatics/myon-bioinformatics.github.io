"""Portfolio map links and local pins: PySaiyanWeBoo's coordinates part (places, 📌 pins, share) fed with the representative places of its
manuscript (docs/site.md#maps), and the way from a sheet of Parallel Tokyo to the map."""
import html
import re
import runpy
from pathlib import Path
from urllib.parse import urlencode


def manuscript(text):
    """📍 The tool's title, words and places from its manuscript (docs/site.md#maps): its ``# `` line, and what its ``app: maps`` fence
    carries, ``words`` (name, text: PySaiyanWeBoo's coordinates part, a word left out stays English), ``places`` (id, label, lat, lon: the
    representative places to pick from; their order does not set the default point) and ``tokyo`` (name, text: ``link`` on a sheet of Parallel Tokyo,
    ``noscript`` without JavaScript)."""
    title = re.match(r'# (.+)\n', text)
    data = _rich['app_data'](text, 'maps')
    said = {}
    for key in ('words', 'tokyo'):
        rows = data.get(key)
        if not isinstance(rows, list) or not all(isinstance(row, dict) and set(row) == {'name', 'text'} and isinstance(row['text'], str)
                                                 and row['text'] for row in rows) or len({row['name'] for row in rows}) != len(rows):
            raise ValueError(f'{MANUSCRIPT}: app: maps carries {key}[n]{{name,text}}, a name once')
        said[key] = {row['name']: row['text'] for row in rows}
    places = data.get('places')
    if not isinstance(places, list) or not places or not all(isinstance(row, dict) and set(row) == {'id', 'label', 'lat', 'lon'} for row in places):
        raise ValueError(f'{MANUSCRIPT}: app: maps carries places[n]{{id,label,lat,lon}}')
    if not title or set(data) != {'words', 'places', 'tokyo'} or set(said['tokyo']) != {'link', 'noscript'}:
        raise ValueError(f'{MANUSCRIPT}: a # title, and words, places and tokyo (link, noscript) in app: maps')
    return title[1].strip(), said['words'], [dict(row, label=str(row['label'])) for row in places], said['tokyo']


ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = 'docs/site.md#maps'
_rich = runpy.run_path(str(ROOT / 'tools/rich_markdown.py'))        # 📝 the site's rich Markdown, run once (#622)
TITLE, WORDS, PLACES, TOKYO = manuscript(_rich['read'](MANUSCRIPT))
COORDINATES_MODULE = '<script type="module" src="./vendor/pswb/js/coordinates.js"></script>'   # 🧰 from tools/ (the screen)


def tokyo_points(cities):
    tokyo = next(f for f in cities['floors'] if f['id'] == 'tokyo')
    return [dict(id='tokyo-' + p['id'], label=p['label'], lat=p['lat'], lon=p['lon'])
            for p in tokyo['place']['points']]


def map_spec(places=None):
    """📍 The coordinates part's spec: the manuscript's places (Tokyo Station by id; custom lists start at their first point), 📌 pins and share on."""
    if places is None:
        places = PLACES
        point = next(row for row in places if row['id'] == 'tokyo-station')
    else:
        point = places[0]
    return {'id': 'map', 'point': {'lat': point['lat'], 'lon': point['lon'], 'label': point['label']}, 'radius': 100, 'pins': 'portfolio-map-pins/1', 'share': True,
            'places': places, 'words': WORDS}


def map_document(ui):
    # 📝 the notes under it are the manuscript's (docs/site.md#maps, below its app: maps fence)
    body = (f'<main class="ui-page"><h1>{html.escape(TITLE)}</h1>' + ui.coordinates_html(map_spec())
            + f'<noscript><p>{html.escape(TOKYO["noscript"])}</p></noscript></main>')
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
    return world
