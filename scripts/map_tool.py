"""Portfolio map links and local pins: PySaiyanWeBoo's coordinates part (places, 📌 pins, share) fed with the representative places of its
manuscript (docs/site.md#maps), and the way from a sheet of Parallel Tokyo to the map."""
import html
import math
import re
from pathlib import Path
from urllib.parse import urlencode


def manuscript(text):
    """📍 The tool's title, words and places from its manuscript (docs/site.md#maps): its ``# `` line, and what its ``app: maps`` fence
    carries, ``words`` (PySaiyanWeBoo's coordinates part, a word left out stays English), ``places`` (id, label, lat, lon: the
    representative places to pick from; their order does not set the default point) and ``tokyo`` (the link on a sheet of Parallel Tokyo)."""
    title, words, _ = _rich.app_words(text, 'maps')
    data = _rich.app_data(text, 'maps')
    places = data.get('places')
    if not isinstance(places, list) or not places or not all(isinstance(row, dict) and set(row) == {'id', 'label', 'lat', 'lon'} for row in places):
        raise ValueError(f'{MANUSCRIPT}: app: maps carries places[n]{{id,label,lat,lon}}')
    if set(data) - {'graph'} != {'words', 'places', 'tokyo', 'layout', 'design', 'route', 'defaults'} or not isinstance(data['tokyo'], str) or not isinstance(data['route'], dict):
        raise ValueError(f'{MANUSCRIPT}: words, places and tokyo (the link\'s text) in app: maps')
    map_defaults(data)
    return title, words, [dict(row, label=str(row['label'])) for row in places], data['tokyo'], data['route']


def map_defaults(data):
    """Authored opening locations and radii, not new coordinate calculations."""
    defaults = data.get("defaults")
    names = ("point", "route_start", "route_end")
    radii = ("radius_m", "route_radius_m")
    if not isinstance(defaults, dict) or set(defaults) != set(names + radii):
        raise ValueError("maps defaults must name the point, route endpoints and radii")
    if not all(isinstance(defaults[name], str) and defaults[name] for name in names) or not all(
            (type(defaults[name]) is int or type(defaults[name]) is float and math.isfinite(defaults[name]))
            and defaults[name] > 0 for name in radii):
        raise ValueError("maps defaults must carry named locations and positive finite radii")
    return defaults


def _default_place(places, ident):
    matches = [row for row in places if row["id"] == ident]
    if len(matches) != 1:
        raise ValueError(f"maps defaults must name one known place: {ident}")
    return matches[0]


ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = 'docs/site.md#maps'
from scripts.cli_support import rich_markdown as _rich   # 📝 the site's rich Markdown, one per process (#622)
_MANUSCRIPT_TEXT = _rich.read(MANUSCRIPT)
TITLE, WORDS, PLACES, TOKYO, ROUTE_WORDS = manuscript(_MANUSCRIPT_TEXT)
DEFAULTS = map_defaults(_rich.app_data(_MANUSCRIPT_TEXT, "maps"))
COORDINATES_MODULE = '<script type="module" src="./vendor/pswb/js/coordinates.js"></script>'   # 🧰 from tools/ (the screen)


def tokyo_points(cities):
    tokyo = next(f for f in cities['floors'] if f['id'] == 'tokyo')
    return [dict(id='tokyo-' + p['id'], label=p['label'], lat=p['lat'], lon=p['lon'])
            for p in tokyo['place']['points']]


def route_spec(cities):
    """Use real named locations already held by this site: representative places and Tokyo station points."""
    tokyo = next(f for f in cities['floors'] if f['id'] == 'tokyo')
    stations = [dict(id='tokyo-' + p['id'], label=p['label'] + '駅', lat=p['lat'], lon=p['lon'])
                for p in tokyo['place']['points'] if p['category'] == 'station']
    places = [*PLACES, *stations]
    start, end = (_default_place(places, DEFAULTS[key]) for key in ('route_start', 'route_end'))
    point = lambda row: {key: row[key] for key in ('label', 'lat', 'lon')}
    return {'id': 'map-reference', 'point': point(start), 'end': point(end), 'radius': DEFAULTS['route_radius_m'],
            'places': places, 'landmarks': [p['id'] for p in places if p['id'].endswith('-station') or p in stations],
            'words': {k: v for k, v in ROUTE_WORDS.items() if k != 'legacy'}}


def map_spec(places=None):
    """📍 The coordinates part's spec: the manuscript's places (authored default by id; custom lists start at their first point), 📌 pins and share on."""
    if places is None:
        places = PLACES
        point = _default_place(places, DEFAULTS['point'])
    else:
        point = places[0]
    return {'id': 'map', 'point': {'lat': point['lat'], 'lon': point['lon'], 'label': point['label']}, 'radius': DEFAULTS['radius_m'], 'pins': 'portfolio-map-pins/1', 'share': True,
            'places': places, 'words': WORDS}


DESIGN_VOCABULARY = {"movable": (), "variables": ("--ui-map-space",)}
DESIGN_CSS = """
[data-ui-design-scope=maps][data-ui-design=reading] .ui-coord-workspace{
    grid-template-columns:minmax(0,1fr);gap:var(--ui-map-space)}
[data-ui-design-scope=maps][data-ui-design=reading] .ui-coord-result{line-height:1.7}
[data-ui-design-scope=maps][data-ui-design=reading] .ui-coordinate-route-fields{grid-template-columns:1fr}
[data-map-legacy-body][hidden]{display:none!important}
/* ↔️ on a wide screen what is chosen stands on the left and the sketch on the right, down to the last (stretching) row */
@media(min-width:901px){[data-ui-design-scope=maps]:not([data-ui-design=reading]) .ui-coordinate-route{
    display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);grid-template-rows:repeat(20,auto) 1fr;column-gap:24px;align-items:start}
  [data-ui-design-scope=maps]:not([data-ui-design=reading]) .ui-coordinate-route>*{grid-column:1;min-width:0}
  [data-ui-design-scope=maps]:not([data-ui-design=reading]) .ui-coordinate-route>[data-route-result]{grid-column:2;grid-row:1/-1}}
.ui-coordinate-route>:is(h2,p,ol){margin-block:8px}
#maps-design-choice{max-width:100%}
"""


def map_document(ui, cities):
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import chrome as psw_chrome, page as psw_page
    from pswlib import coordinates
    # 📝 the notes under it are the manuscript's (docs/site.md#maps, below its app: maps fence)
    source = _rich.read(MANUSCRIPT)
    layout = _rich.app_layout(source, "maps", "workspace")
    design = _rich.app_design(ui, source, "maps", layout["workspace"], **DESIGN_VOCABULARY)
    workspace = '<div data-ui-design-workspace>' + _rich.region_html(layout["workspace"], {
        "coordinates": '<div data-ui-design-region="coordinates" data-ui-design-live>' + coordinates.coordinate_route_html(route_spec(cities))
        + '<details id="map-legacy"><summary>' + html.escape(ROUTE_WORDS["legacy"]) + '</summary><div data-map-legacy-body hidden>'
        + coordinates.coordinates_html(map_spec()) + '</div></details></div>',
    }) + '</div>'
    body = (f'<main id="map-design-panel" class="ui-page"{design["root"]}><h1>{html.escape(TITLE)}</h1>'
            + design["chooser"] + workspace
            + f'<noscript><p>{html.escape(WORDS["noscript"])}</p></noscript></main>')
    # 🧰 The screen shows this panel when asked for: the world may have loaded the module first, so the part is bound here (once).
    setup = ('root=>{globalThis.pswbCoordinates.bindCoordinates(root);bindCoordinateRoutes(root);'
             'const legacy=root.querySelector("#map-legacy"), q=new URLSearchParams(location.search);'
             'if(legacy&&!legacy.dataset.mapLegacyBound){legacy.dataset.mapLegacyBound="";'
             'const refresh=()=>{legacy.querySelector("[data-map-legacy-body]").hidden=!legacy.open};'
             'legacy.addEventListener("toggle",refresh);if(q.has("radius_m"))legacy.open=true;refresh();'
             'const r=root.querySelector("#map-reference");'
             'if(q.has("lat")&&q.has("lon")){r.querySelector("[data-route-start]").value=q.get("lat")+", "+q.get("lon");r.querySelector("[data-route-show]").click()}}}')
    bind = _psw_shared.module_script('import {bindCoordinateRoutes} from "./vendor/pswb/js/coordinate-route.js";' +
                            _rich.document_design_js(design, "map-design-panel", setup_js=setup))
    chrome = psw_chrome.chrome_rows_script({"settings": design["settings"]})
    return psw_page.render_document(title=TITLE, trusted_html=body + chrome + COORDINATES_MODULE + bind, css=psw_sources.bundled_css() + coordinates.coordinate_route_css() + design["css"] + DESIGN_CSS)


def tokyo_links(ui, world, points):
    from pswlib import coordinates
    # Keep PSWB's world behaviour and favorites; add a real-coordinate link to each existing sheet.
    for p in points:
        href = './?' + urlencode({'lat': coordinates.fixed(p['lat'], 6), 'lon': coordinates.fixed(p['lon'], 6), 'name': p['label']}) + '#maps'   # 🧰 the screen's map panel
        link = f'<p><a class="ui-button map-point-link" href="{html.escape(href, quote=True)}">{html.escape(TOKYO)}</a></p>'
        pattern = r'(<article\b[^>]*\bid="cities-spot-' + re.escape(p['id']) + r'"[^>]*>.*?)(</article>)'
        world, count = re.subn(pattern, lambda m: m[1] + link + m[2], world, count=1, flags=re.S)
        if count != 1:
            raise ValueError(f'PSWB city sheet missing: {p["id"]}')
    return world
