"""Generate the shared browser assets from the locked PySaiyanWeBoo dependency (main).

The generator is the ``pysaiyanweboo`` module from the ``pages`` dependency group (a git dependency following main,
resolved to one commit in ``uv.lock``; ``uv run --locked --only-group pages`` installs it).
Normal generation verifies the installed commit against that sole pin. The generated assets and their
SHA-256 receipt are not kept in git: ``--output DIR`` writes them, and ``--stage DIR`` writes the whole
site for tests and local previews. CI compares two independent generations byte for byte.
``--refresh-content`` only refreshes the public JSON, manifest description and README table from the manuscript.

The 🧰 Tools cards (scripts/front_page.py ``PORTAL``) list the practical pages, each one working on what the visitor brings:
the 💬 cross-repo chat (scripts/chat.py, run by Pyodide in the page; its card's ``record`` indexes the other repositories at deploy
time, ``--record``; 🧾 test results are shared in that chat), published with
the portfolio's shortcut label and icons, and 🪐 the world (scripts/world.py: the village, 🏫 the school, 🗼 the parallel
cities and the other areas in the screen's #worlds panel). Repository guides retain their features and verification; the Portfolio
publishes the registered public GIF demonstrations from pinned original guide specs, separately from CI evidence.

🧰 Every tool, built here or in another repository, is a #panel of one screen, ``tools/index.html`` (``render_shell``): this
site's own are made by the function each card names (``make``: ``card_parts``, keyed ``folder/#name``, not in the shared-asset receipt), the others'
are built in their folders (``build``, at deploy time: ``--record``), and none is published as a page of its own. One card places
a tool everywhere: its #panel, 🚪, 🏠, its folder, README's table and what is recorded for it. The two
pages (the site and the screen) share one chrome, ``add_site_chrome()``: 🧰 PySaiyanWeBoo's board with the clock, 🏠 ⭐ ⚙️ and
each page's own 🗒️ ⋯, and 🚪 its Door-to-Door, every page one step from the front page as a footer pull-down (``front_doors()``).
``load_module()`` (scripts/cli_support.py, #622) loads a file of this repository by path (a sibling script or a vendored module).
"""
from __future__ import annotations

from collections import Counter
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import functools
import hashlib
import html
import importlib.util
import inspect
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType
import posixpath
from urllib.parse import quote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
# 📦 The sibling-module loader is scripts/cli_support.py's (#622); the repository root goes on sys.path so this
# file finds it however the caller loaded it (by path, as a script, or as scripts.project_pages).
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.cli_support import load_module, makimono_room_source, onto_graph, toon   # 📜 toon: Ironmate's TOON reader and writer


def _rich() -> ModuleType:
    """📝 tools/rich_markdown.py, the scripts' one instance (cli_support): the molecule words, each card's ``make`` there, and
    ``around_app``, which puts each tool's manuscript around its app."""
    from scripts.cli_support import rich_markdown
    return rich_markdown


ASSET_BASE = 'tools/vendor/pswb/'
ASSETS = ('js/navigation.js', 'js/ui.js', 'js/input.js', 'js/artifact-tabs.js', 'js/pager.js', 'js/records.js', 'js/current-item.js', 'js/coordinates.js', 'js/coordinate-route.js', 'js/async-task.js', 'js/studio-audio.js', 'js/media-timeline.js', 'js/element-appearance.js', 'js/imagestudio.js', 'js/pixel-grid.js', 'js/play.js', 'js/sfx.js', 'js/deadline-clock.js', 'js/nli-judge.js', 'js/local-model.js', 'js/handwriting.js', 'js/dial.js', 'js/hand.js', 'js/voice.js', 'js/camera-session.js', 'js/marker-camera.js')   # 📜 the modules a page or a tool imports
# 🎨 one sheet per page: the top's core.css (tokens, base, components, modern), the Tools screen's bundle.css (every sheet)
STYLESHEET_BUNDLES = {'css/bundle.css': 'bundled_css', 'css/core.css': 'core_css'}
SHARED_ASSET_PATHS = frozenset(ASSET_BASE + name for name in (*ASSETS, *STYLESHEET_BUNDLES))
ASSET_RECEIPT = ASSET_BASE + 'generated.lock.json'  # published evidence, never a build input
DISTRIBUTION = 'pysaiyanweboo'
WORLD_CSS_ASSET = 'tools/worlds/world.css'
WORLD_JS_ASSET = 'tools/worlds/world.js'
WORLD_ASSETS = (WORLD_CSS_ASSET, WORLD_JS_ASSET)
DRAGON_PNG_ASSET = 'tools/worlds/london-dragon.png'
DRAGON_GRID_ASSET = 'tools/worlds/london-dragon.json'
DRAGON_ASSETS = (DRAGON_PNG_ASSET, DRAGON_GRID_ASSET)

# Files served verbatim. The generators write every other public file to the output tree.
PUBLIC_SOURCE_FILES = (
    '.nojekyll',
    'api/repos.json',
    'api/honesty.json',
    'assets/brand/favicon-16x16.png',
    'assets/brand/favicon-32x32.png',
    'assets/brand/favicon-48x48.png',
    'assets/brand/myon-profile-icon.png',
    'docs/evidence/browser.gif',
    'docs/evidence/browser.json',
    'docs/evidence/chat.gif',
    'docs/evidence/home-screen.gif',
    'favicon.ico',
    'license',
    'manifest.webmanifest',
    'services.json',   # 🌐 the public endpoints every repository's AGENTS.md names as canonical (#869: it was a 404)
    'tools/vendor/lab/LICENSE',
    'tools/vendor/pswb/LICENSE',
    'vendor/xprobe-LICENSE',
)

@functools.lru_cache(maxsize=None)
def _world() -> ModuleType:
    """🌍 scripts/world.py (the world engine and its specs), loaded once."""
    return load_module('world', 'scripts/world.py')


def worlds_panel(ui) -> dict[str, bytes | str]:
    """🪐 The world's panel (``world_page``) and the files it loads beside it: its engine's CSS and JS, 🐉 the London dragon."""
    from pswlib import pixel_grid
    grid = _world().dragon_grid()   # 🐉 the TOON original; the 原画 download stays the pixel grid's JSON, as Ironmate/PySaiyanWeBoo read it
    return {'tools/#worlds': world_page(ui), WORLD_CSS_ASSET: '@layer components{' + _world().world_base_css() + '}',
            WORLD_JS_ASSET: _world().WORLD_JS, DRAGON_GRID_ASSET: json.dumps(grid, ensure_ascii=False, separators=(',', ':')) + '\n',
            DRAGON_PNG_ASSET: pixel_grid.pixel_grid_png(grid)}


def world_page(ui) -> str:
    shell, maps = _sibling('scripts/world_shell.py'), _sibling('scripts/map_tool.py')
    css, js = ('./' + path.removeprefix('tools/') for path in WORLD_ASSETS)       # from tools/ (the screen); ./ : an import specifier needs it
    runtime = {key: _chat().RUNTIME[key] for key in ('wllama', 'model')}
    # Focus may warm the runtime, but only a submitted question may load the model.
    warm = ("document.addEventListener('focusin',e=>{"
            "if(e.target.matches?.('input[aria-label=\"話しかける\"]'))worldAnswer.warmRuntime()});\n")
    dialogue = MODEL_IMPORT + f'\nconst worldAnswer = createLocalModel({json.dumps(runtime)});\n' + warm
    dragon_png, dragon_grid = ('./' + path.removeprefix('tools/') for path in DRAGON_ASSETS)
    page = shell.document(ui, _world(), maps, css, js, dialogue,
                          dragon_png=dragon_png, dragon_grid=dragon_grid, site_words=tools_words())
    # A standalone World links to the public tools; this panel opens those tools in the same screen, including local previews.
    tools_url = html.escape(_site_url().rstrip('/') + '/tools/', quote=True)
    return page.replace(f'href="{tools_url}#', 'href="#').replace(f'href="{tools_url}"', 'href="#home"')


def installed_commit(distribution: str = DISTRIBUTION) -> str:
    """The git commit the installed generator came from (pswlib.shared.installed_commit, i.e. pip's install record)."""
    if distribution != DISTRIBUTION:
        raise ValueError(f'{distribution} is not installed (uv run --locked --only-group pages)')
    try:
        from pswlib import shared as psw_shared
    except ImportError as exc:
        raise ValueError(f'{distribution} is not installed (uv run --locked --only-group pages)') from exc
    commit = psw_shared.installed_commit()
    if not commit:
        raise ValueError(f'{distribution} was not installed from its git source')
    return commit


def pinned_commit(root: Path = ROOT) -> str:
    """The PySaiyanWeBoo commit uv.lock resolved (pyproject.toml follows main); refresh must never adopt another install."""
    import tomllib
    packages = tomllib.loads((root / 'uv.lock').read_text(encoding='utf-8')).get('package', [])
    sources = [p.get('source', {}).get('git', '') for p in packages if p.get('name') == DISTRIBUTION]
    match = len(sources) == 1 and re.fullmatch(
        r'https://github\.com/myon-bioinformatics/PySaiyanWeBoo\?[a-z]+=[^#]+#([0-9a-f]{40})', sources[0])
    if not match:
        raise ValueError('expected one full PySaiyanWeBoo commit in uv.lock')
    return match[1]


def verify_pin(commit: str, root: Path = ROOT) -> None:
    if commit != pinned_commit(root):
        raise ValueError('installed generator differs from the uv.lock commit')


def render(ui) -> dict[str, bytes]:
    """PySaiyanWeBoo's shared assets (tools/vendor/pswb/), keyed by their published paths; a tool's own files come with its card
    (``card_parts``)."""
    from pswlib import sources as psw_sources, theme as psw_theme
    result = {}
    for name in ASSETS:
        kind, filename = name.split('/', 1)
        source = psw_sources.css_source(filename) if kind == 'css' else psw_sources.js_source(filename)
        result[ASSET_BASE + name] = source.encode('utf-8')
    builders = {"bundled_css": psw_sources.bundled_css, "core_css": psw_theme.core_css}
    for name, builder in STYLESHEET_BUNDLES.items():
        result[ASSET_BASE + name] = builders[builder]().encode()
    return result


@functools.cache
def _front_module():
    """🧰 scripts/front_page.py, loaded once: its ``PORTAL`` is the cards every part of the site is placed from."""
    return load_module('front_page', 'scripts/front_page.py')


def tools_places(prefix: str = '../') -> list[dict]:
    """🧰 One entry per subproject card, at its first link and with its parent name. Internal routes remain valid but are not
    separate top-level doors. A group's first view is the entrance; individual views retain their own titles and content."""
    site, places = 'https://myon-bioinformatics.github.io/tools/', []
    for card in _front_module().PORTAL:
        link = card['links'][0][1]
        href = prefix + link[2:] if link.startswith('./') else prefix + 'tools/' + link[len(site):] if link.startswith(site) else link
        name = re.sub(r'[^a-z0-9]+', '-', href.partition('tools/')[2].removesuffix('.html').lower()).strip('-') or card['id']
        places.append({'id': name, 'href': href, 'label': card['title'], 'text': card['text']})
    return places


@functools.lru_cache(maxsize=None)
def _site() -> dict:
    """🧰 What docs/site.md's 🧰 Tools says of the site itself: ``site`` (the one screen's ``about`` and ``label``, ``not_recorded``,
    README's ``readme`` heading and ``this_site``) and its ``words`` (🌐's names for the
    site's own controls, ``{ja: [the ten other languages]}``)."""
    front = _front_module()
    written = front.manuscript()
    return {**written['site'], 'words': {row['ja']: [row[code] for code in front.LANGUAGES] for row in written['words']}}


def tools_words() -> dict[str, list[str]]:
    """🌐 The 🧰 Tools cards' names in the ten other languages of 🌐 (each card's ``words``: its title and its links' words), the site's
    own words (``_site``: 開く, the word every card's first link says, and the rest), and 💾 📂's MusicXML words from the music
    studio's manuscript (English for every other language until it says them), as PySaiyanWeBoo's chrome takes them: wherever a
    page shows one (the board, 🗒️, 🚪, a card), it reads in the visitor's language."""
    _, said, _ = _rich().app_words(_rich().read('docs/site.md#listen-compose'), 'listen-compose')
    music = {said[name]: [said[name + '_en']] * 10 for name in ('song_import', 'song_export')}
    return {**_site()['words'], **music, **{ja: row for card in _front_module().PORTAL for ja, row in card.get('words', {}).items()}}


def front_doors(document: str | None = None, *, samples: frozenset = frozenset()) -> tuple[dict, ...]:
    """🚪 Every page one step from the front page, read from the front page itself (PySaiyanWeBoo's ``page_doors``): a link added to
    it (a card, a card's link, a project, a note) is a row of 🚪, named by the headings above it (🧰 Tools › 🪐 仮想・拡張エリア).
    Internal destinations such as 🗼 パラレル東京 are not front-page links. A link text the page repeats under many headings (each project's
    🌐 Pages) is named by its heading as well (🌐 Aoi Pages), so every row says where it goes."""
    from pswlib.doors import page_doors
    if document is None:
        document = _front_module().document(ROOT, samples=samples)
    doors = tuple(page_doors(document))
    seen = Counter(door['label'] for door in doors)
    doors = tuple({**door, 'label': f"{door['path'][-1]} {door['label']}", 'path': door['path'][:-1]}
                  if seen[door['label']] > 1 and len(door.get('path', [])) > 1 else door for door in doors)
    # A project's public guide and GitHub repository can share its short name.
    # Distinguish the two destinations without changing their order or href.
    identities = Counter((tuple(d.get('path', [])), d['label']) for d in doors)
    def destination(door):
        key = (tuple(door.get('path', [])), door['label'])
        if identities[key] == 1:
            return door
        host = urlsplit(door['href']).hostname
        suffix = 'Pages' if host == 'myon-bioinformatics.github.io' else 'GitHub' if host == 'github.com' else ''
        return {**door, 'label': f"{door['label'][:40-len(suffix)-3]} · {suffix}"} if suffix else door
    return tuple(destination(door) for door in doors)


def _front_snapshot(root: Path, samples: frozenset, guide_demos=()):
    """Render the front once per build and extract navigation from those exact bytes."""
    document = _front_module().document(root, samples=samples, guide_demos=guide_demos)
    return document, front_doors(document)


@functools.lru_cache(maxsize=None)
def oss_doors(*outputs: str) -> tuple[dict, ...]:
    """📜 The side's 🚪 rows for the OSS behind the browser modules this site delivers, as MAKIMONO's builder lists them (its
    ``oss()``): the modules ``pipelines/pages-browser-modules.toml`` builds into ``outputs`` (``{documents}``: 🎨🧮 the rich
    Markdown's, which every page is written in; ``{assets}``: the 🧰 screen's tools), each ``📜 name`` linking to its GitHub page.
    Without the plan or the builder's checkout, none."""
    import runpy, tomllib
    source = ROOT / 'pipelines/pages-browser-modules.toml'
    plan = tomllib.loads(source.read_text(encoding='utf-8')) if source.is_file() else {'vars': {'builder': '.'}, 'step': []}
    build = ROOT / plan['vars']['builder'] / 'build.py'
    oss = runpy.run_path(str(build)).get('oss') if build.is_file() else None
    if oss is None:
        return ()
    names = [step['run'][3] for step in plan['step'] if step['run'][2:3] == ['{builder}/build.py'] and step['run'][4] in outputs]
    return tuple({'label': f"📜 {row['name'].rpartition('/')[2]}"[:40], 'href': row['href']} for row in oss(*names))   # 🐙 the name and its GitHub page


def tools_site(prefix: str = '../', tools: dict | None = None, *, samples: frozenset = frozenset(),
               doors: tuple[dict, ...] | None = None, oss: tuple[dict, ...] = ()) -> dict:
    """🧰 What this site says of itself to PySaiyanWeBoo's ``add_site_chrome`` (its ``site``), for a page ``prefix`` below the root:
    🏠 back to the cards (also on the front page), ``tools``, the emoji the page adds (``{'🔗': {'label': …, 'links': […]}}``),
    the cards' titles after what the page says of itself on the board, the cards' names in 🌐's languages (``tools_words``), 🚪 every
    page one step from the front page (``front_doors``, with ``samples``, what was recorded for it) and, after the pull-down, 🐦 who
    made the site (``front_page.about``: a card with the 👋 and the links), and 📜 ``oss``, the side's 🚪 rows for the OSS the page's modules come from (``oss_doors``). 🗒️ is each page's own."""
    if doors is None:
        doors = front_doors(samples=frozenset(samples))
    return {'home': prefix + 'index.html#tools',
            'favicon': prefix + 'assets/brand/favicon-32x32.png',
            'face_preference': 'myon-portfolio', 'table_spacing': 'narrow', 'tools': tools or {},
            'items': [{'text': card['title']} for card in _front_module().PORTAL], 'words': tools_words(),
            'door': [{'emoji': '🏠', 'label': 'Tools', 'href': prefix + 'index.html#tools'},         # 🌐 the names are the chrome's words (data-words)
                     *({**door, 'href': prefix + door['href'][2:] if door['href'].startswith('./') else door['href']} for door in doors)],
            'foot': [_front_module().about()],
            # 🪧 their emoji and words are TaxOntOy's signs (switch.si, switch.warm); docs/site.md's words say them in 🌐's languages
            'settings': [_rich().emoji_sign_row('switch.si', 'si', True), _rich().emoji_sign_row('switch.warm', 'warm', False),
                         {'label': '🙂 丸顔編集工房', 'href': prefix + 'tools/#round-face-studio'}],                     # 💬 the chat's models before the first question (chat_script decides what is in effect)                    # 🔘 every page's 🔘 button in the header: the SI base value after a unit (rich_markdown.UNIT_SI_SWITCH_CSS)
            'spell': {'scope': 'myon-portfolio', 'keys': spell_keys(), 'private': ['📝 原稿・入力', '📋 コピー履歴'], 'without': ['🎙️ 録音'], 'module': prefix + 'tools/spell.mjs'}, **({'doors': list(oss)} if oss else {})}


@functools.lru_cache(maxsize=None)
def spell_keys() -> dict[str, tuple[str, ...]]:
    """📜 What ⚙️'s 復活の呪文 carries on this site (PySaiyanWeBoo's ``spell``): everything it keeps in this browser, in groups to tick,
    the ones one QR code should hold first ahead. 🎨 the colors and 💻 ⇄ 📱 of every page with 🌐 ⭐ and the front page's view; 🌍 each area of
    the world (``ui-world:<id>-map``: its ⭐ 🌐 🏷️ 🫥 🎒), the ⭐ they share and 🧙 the adventure of each that has one
    (``ui-world-rpg:<id>-map``); 📍 the map's pins; 🎼 the song and its keys; 📝 the drafts of the workshops (``data-ui-draft``: each tool's design,
    the checklists) and DRAgoWing's table with its look; 🎞️ the slides and their screen's design; 📋 what was copied, which starts unticked. Exact names, or this site's own prefix: other projects share
    this origin. Left out on purpose: 🎙️ the recorded pads (IndexedDB: sound) the saved header face (device-local) and ``portfolio-warm-v1`` (each device says yes to its own download)."""
    shell = _sibling('scripts/world_shell.py')
    areas = [_world().example_data(spec) for spec in dict.fromkeys(spec for spec, _ in shell.SPACES.values())]
    designs = dict.fromkeys(('model', *(tool['id'] for tool in _front_module().portal_tools())))
    return {'🎨 設定': ('pswb-theme', 'pswb-labels', 'ui-chrome:tools-chrome', 'site:view-mode', 'site:view-mode-base'),
            '🌍 ワールド': ('portfolio-world:favorites/1', *(f'ui-world:{area["id"]}-map' for area in areas),
                       *(f'ui-world-rpg:{area["id"]}-map' for area in areas if area.get('rpg'))),
            '📍 地図のピン': ('portfolio-map-pins/1',),
            '🎼 曲': ('portfolio-song', 'portfolio-song-pc-keys'),
            '📝 下書き': ('pswb-drafts:portfolio*', 'pswb-drafts:runbook-chat-index:choice', *(f'pswb-drafts:{tool}-design' for tool in designs),
                     'dragowing-heatmap/2:*'),
            '🎞️ スライド': ('ironmate-slides-deck', 'pswb-drafts:workbench-design'),
            '📝 原稿・入力': ('pswb-drafts:myon-portable-unit-expression', 'pswb-drafts:myon-portable-markdown',
                             'pswb-drafts:myon-portable-model', 'pswb-drafts:myon-portable-model-desk', 'pswb-drafts:myon-portable-model-dial', 'pswb-drafts:myon-portable-motion-script'),
            '📋 コピー履歴': ('pswb-clip',)}


def spell_module() -> bytes:
    """🔳 What 📜 loads at its first press: MAKIMONO's ``qr`` (built into tools/vendor by the pipeline: a code's modules, the reader, deflate),
    DRAgoWing's drawing of those modules, and the compressed dictionary. Its bytes are inflated only on the explicit first use."""
    packed = base64.b64encode((ROOT / 'assets/spell-dictionary.zlib').read_bytes()).decode('ascii')
    return ("import {qrMatrix, unzlibSync} from './vendor/qr.mjs';\nexport {readQR, locateQR, zlibSync, unzlibSync} from './vendor/qr.mjs';\n"
            + _rich()._dragowing().static_svg().QR_SVG_JS
            + 'export const drawQR = segments => {const rows = qrMatrix(segments);return rows && qrSvg(rows)};\n'
            + f'export const dictionary = new TextDecoder("utf-8",{{fatal:true}}).decode(unzlibSync(Uint8Array.from(atob("{packed}"), c => c.charCodeAt(0))));\n').encode()


# 🚪 The shared foot is position:sticky and 57px tall. PSWB's .ui-page pad is 1rem, so the last controls sit under it (#830).
_DOOR_FOOT_CLEARANCE_CSS = """
html:has(body > .ui-door-foot){scroll-padding-bottom:calc(57px + 1.5rem)}
body:has(> .ui-door-foot) :is(main, .ui-page){padding-bottom:calc(57px + 1.5rem)}
"""

# Keyboard entry to the current document or tool, across both layouts of the shared chrome (its words: ``_site``'s 本文へ移動).
_SKIP_CSS = """
.ui-skip-content:not(:focus){position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);padding:0;border:0}
.ui-skip-content:focus{position:fixed;inset-block-start:.5rem;inset-inline-start:.5rem;z-index:1000;padding:.6rem 1rem}
"""
_SKIP_JS = """
const skipContent=document.querySelector('[data-ui-chrome] .ui-skip-content');
skipContent.hidden=false;
skipContent.addEventListener('click',()=>{
 const panel=document.querySelector('[data-ui-view]:not([hidden])');
 const target=panel?.querySelector(':scope > iframe')||panel||document.querySelector('main');
 if(!target)return;
 if(!target.matches('iframe,[tabindex]'))target.tabIndex=-1;
 target.focus();
 target.scrollIntoView({block:'start'});
});
// 🗂️ A jump (❓ a manual's card, a #link) to a fold shown as a button lands on its summary, for the fold has no box of its own.
// PSWB's views.js opens the folds around any target and lands there.
addEventListener('hashchange',()=>{
 let target=null;try{target=document.getElementById(decodeURIComponent(location.hash.slice(1)))}catch{}
 if(target?.matches('.fold-tabs>details'))target.firstElementChild.scrollIntoView();
});
"""

# 🔔 The tools retain work/abort ownership. The header projects PSWB native busy
# markup and the latest state of each declared operation, including detached views.
# Only fixed labels, a state and numeric progress are retained in memory; no history.
_NOTIFICATION_JS = """
{
const bell = [...document.querySelectorAll('[data-ui-chrome] > .ui-world-tools > details')].find(menu => menu.querySelector('summary')?.textContent === '🔔');
if (bell) {
  const panel = bell.querySelector('.ui-world-panel'), heading = document.createElement('p'), list = document.createElement('ul');
  const ja = () => bell.closest('[data-ui-chrome]').lang === 'ja';
  const localize = () => { heading.textContent = ja() ? '処理状況' : 'Running operations'; };
  localize(); list.className = 'ui-world-rows'; list.dataset.notificationOperations = ''; list.setAttribute('aria-live','polite');
  panel.append(heading,list);
  const states = {doing:'🔄',done:'✅',failed:'⚠️',cancelled:'⏹️',blocked:'⛔'};
  const progress = bar => bar && bar.hasAttribute('value') && Number.isFinite(bar.value) && Number.isFinite(bar.max) && bar.max > 0 ? bar.value + ' / ' + bar.max : '';
  const sources = () => [...document.querySelectorAll('[data-ui-busy]:not([data-ui-operation])')].filter(node=>!bell.contains(node));
  // A view can be detached on navigation. Keep just its latest declared state,
  // not a DOM reference, query, filename or operation history.
  const latest = new Map();
  const label = node => {
    const view = node.closest('[data-ui-view]');
    return (ja() ? view?.dataset.title : null) || view?.id || (ja() ? '横断チャット' : 'Cross-repo chat');
  };
  const draw = () => {
    const rows = [...latest.values()].map(row => states[row.state]+' '+(ja()?row.ja:row.en)+(row.number?' · '+row.number:''));
    for (const node of sources()) {
      if (node.dataset.uiBusy !== 'on') continue;
      const name = (ja() ? node.dataset.uiBusyLabel : null) || label(node);
      const number = progress(node.querySelector('progress'));
      rows.push(states.doing+' '+name+(number?' · '+number:''));
    }
    const chat = document.querySelector('[data-chat-progress]:not([hidden])');
    if (chat) {
      const number = progress(chat);
      rows.push((ja()?'🔄 横断チャット':'🔄 Cross-repo chat')+(number?' · '+number:''));
    }
    if (!rows.length) rows.push(ja()?'実行中・直近の処理はありません':'No active or recent operations');
    if (list.children.length === rows.length && rows.every((text,n)=>list.children[n].textContent===text)) return;
    list.replaceChildren(...rows.map(text=>Object.assign(document.createElement('li'),{textContent:text})));
  };
  document.addEventListener('ui-operation', event => {
    const node = event.detail;
    if (!node?.id || !node.dataset?.uiOperation || !node.dataset.uiOperationEn) return;
    const state = node.dataset.uiOperationState, value = node.dataset.uiOperationProgress || '';
    if (!Object.hasOwn(states,state)) return;
    // Only a fixed operation label and a bounded numeric progress string cross the view boundary.
    const number = /^(?:[0-9]{1,8} [/] [0-9]{1,8}|[0-9]{1,3}%)$/.test(value) ? value : '';
    latest.set(node.id,{state, ja:node.dataset.uiOperation, en:node.dataset.uiOperationEn, number});
    if (bell.open) draw();
  });
  const observer = new MutationObserver(draw);
  const watch = () => {
    observer.disconnect();
    localize();
    if (!bell.open) { list.replaceChildren(); return; }
    for (const node of sources()) observer.observe(node,{attributes:true,subtree:true,attributeFilter:['data-ui-busy','value','max']});
    const chat = document.querySelector('[data-chat-status]')?.parentElement;
    if (chat) observer.observe(chat,{childList:true,subtree:true,attributes:true,attributeFilter:['hidden','value','max']});
    draw();
  };
  bell.addEventListener('toggle',watch);
  document.addEventListener('ui-chrome-view',watch);
  document.addEventListener('ui-lang',watch);
  if (bell.open) watch();
}
}
"""
_PROGRESS = {"todo": "⏳", "doing": "🔄", "done": "✅"}


def progress_states() -> dict[str, str]:
    """🔔 Finished work from docs/site.md 🧰 Tools ``progress``: a tool's id, and todo, doing or done. Ongoing tools are not listed."""
    written = _front_module().manuscript()
    states = written.get('progress', {})
    if not isinstance(states, dict) or not set(states) <= {row['id'] for row in written['tools'] if row['from']} \
            or not set(states.values()) <= set(_PROGRESS):
        raise ValueError('docs/site.md: 🔔 progress names a tool and todo, doing or done')
    return states


def progress_tool(path: str) -> dict:
    """🔔 Notifications are a head-slot tool in PSWB's shared chrome, not a link before the board."""
    front = _front_module()
    names = {tool['id']: tool['title'].partition(' ')[2] or tool['title'] for tool in front.portal_tools()}
    prefix = '../' * path.count('/') or './'
    root = '' if path == SHELL_PAGE else prefix + 'tools/'
    links = [{'label': f'{_PROGRESS[state]} {names[tool]}', 'href': f'{root}#{tool}'}
             for tool, state in progress_states().items() if tool in names]
    return {'label': '通知', 'label_en': 'Notifications', 'slot': 'head',
            **({'links': links} if links else {'body': '通知はありません'})}


# The existing view title owns its representative glyph. The shared face binder
# alone chooses between that glyph, the saved face, and the original favicon.
HOME_IDENTITY_JS = r"""
{
 const chrome=document.querySelector('[data-ui-chrome][data-face-preference]');
 const showHomeIdentity=()=>{
  if(!chrome)return;
  const name=globalThis.uiViews?.current;
  const view=name&&document.getElementById(name);
  const glyph=(name&&name!=='home'&&name!=='round-face-studio'&&view?.matches('[data-ui-view]'))
     ? (view.dataset.title||'').split(' ',1)[0]||null : null;
  document.dispatchEvent(new CustomEvent('ui-header-face-context',{detail:{scope:chrome.dataset.facePreference,glyph}}));
 };
 for(const event of ['ui-chrome-view','ui-view-loading','ui-chrome-ready','ui-header-face-ready'])
    document.addEventListener(event,showHomeIdentity);
 showHomeIdentity();
}
"""


def add_skip_link(page: str) -> str:
    """⌨️ 本文へ移動: the first stop of the shared header (right after its opening tag, before the board), a button that moves focus to the shown view (its frame, else the view) or
    to ``main``. The page's own ``<html lang>`` names it (🌐 ``page_language``), ``data-texts`` follows ⚙️'s language; one page has one, and 📦 counts it."""
    from pswlib import page as psw_page
    from pswlib.doors import stamp_page_size
    head = re.search(r'<div class="ui-chrome ui-world-head"[^>]*>', page)
    if 'class="ui-skip-content"' in page or not head:
        return page
    lang = psw_page.page_language(page)
    texts = dict(zip(('ja', *_front_module().LANGUAGES), ('本文へ移動', *_site()['words']['本文へ移動'])))
    skip = (f'<button type="button" hidden class="ui-skip-content" data-texts="{html.escape(json.dumps(texts, ensure_ascii=False))}">'
            f'{html.escape(texts.get(lang, texts["en"]))}</button>')
    return stamp_page_size(psw_page.add_part(page[:head.end()] + skip + page[head.end():], {'css': _SKIP_CSS + LIBRARY_CHROME_CSS, 'js': _SKIP_JS + _NOTIFICATION_JS + LIBRARY_CHROME_JS + HOME_IDENTITY_JS}))   # 📦 after the last part


# The site's placement of existing chrome controls: no new clipboard or preset
# state. 📚 lists its view's choices at once (one native radio each, no second
# pull-down inside the panel): one press sets the view's own select and fires its
# change, whose handler owns draft confirmation, import and rendering, framed views too.
LIBRARY_CHROME_JS = r"""
const chrome = document.querySelector('[data-ui-chrome]');
const clip = chrome?.querySelector('[data-menu="clip"]');
const head = chrome?.querySelector(':scope > .ui-world-tools');
if (head && clip) head.insertBefore(clip, head.querySelector('[data-menu="settings"]'));
const menu = [...(chrome?.querySelectorAll(':scope > .ui-world-side > details[data-menu="tool"]') || [])]
  .find(node => node.querySelector('summary')?.textContent === '📚');
if (menu) {
  const panel = menu.querySelector('.ui-world-panel');
  const summary = menu.querySelector('summary');
  const availableLabels = summary.dataset.labels;
  const unavailableLabels = JSON.stringify({ja: 'この画面にライブラリはありません', en: 'No library on this page'});
  const binding = new Map();
  const rows = pick => [...pick.options].filter(option => option.value);   // a blank first option only says "nothing yet"
  // 🔰 the option the page opens on (its HTML default, selected) and 💬 its title, what the sample shows or lets you do
  const shown = option => [option.value, option.text, option.title, option.defaultSelected];
  const sync = () => {
    for (const [pick, choice] of binding) {
      const options = rows(pick);
      if (choice.dataset.rows !== JSON.stringify(options.map(shown))) {
        choice.dataset.rows = JSON.stringify(options.map(shown));
        choice.replaceChildren(choice.querySelector('legend'), ...options.map(option => {
          const row = document.createElement('label'), input = document.createElement('input');
          const name = document.createElement('span');
          input.type = 'radio';
          input.name = 'library-' + pick.id;
          input.value = option.value;
          name.append(option.text);
          if (option.defaultSelected) {
            const mark = document.createElement('abbr');
            mark.title = document.documentElement.lang === 'ja' ? '規定（最初に開く見本）' : 'Default (opened first)';
            mark.textContent = ' 🔰';
            name.append(mark);
          }
          if (option.title) {
            const note = document.createElement('small');
            note.textContent = option.title;
            name.append(note);
          }
          row.append(input, name);
          return row;
        }));
      }
      for (const input of choice.querySelectorAll('input')) input.checked = input.value === pick.value;
      choice.disabled = pick.disabled;
    }
  };
  const adopt = root => {
    for (const pick of binding.keys()) pick.closest('.library-picker').hidden = false;
    binding.clear();
    panel.replaceChildren();
    for (const pick of root?.querySelectorAll('.library-picker select') || []) {
      const wrapper = pick.closest('.library-picker');
      if (wrapper.hidden || wrapper.parentElement.closest('[hidden]')) continue;
      const choice = document.createElement('fieldset'), legend = document.createElement('legend');
      legend.className = 'ui-visually-hidden';
      legend.textContent = wrapper.querySelector('label')?.textContent.trim() || '📚 ライブラリから選択';
      choice.append(legend);
      choice.className = 'library-list';
      choice.dataset.librarySource = pick.id;
      panel.append(choice);
      binding.set(pick, choice);
      wrapper.hidden = true;
      // A press (or an arrow key) opens the row, the shown one too: pressing it again reloads it, as picking it did.
      choice.addEventListener('click', event => {
        if (event.target.type !== 'radio' || !pick.isConnected || pick.disabled) return;
        pick.value = event.target.value;
        pick.dispatchEvent(new pick.ownerDocument.defaultView.Event('change', {bubbles: true}));
        sync();                                          // ✋ a draft the view kept (its confirm said no) keeps its own row checked
        menu.open = false;
      });
    }
    // 🗃️ below the samples, the tool's own examples: the link its page has beside ✏️, so a tool without samples opens them here too
    const examples = root?.querySelector('.manuscript-edit a[href^="#examples-"]');
    if (examples) {
      const row = document.createElement('a');
      row.href = examples.getAttribute('href');
      row.dataset.libraryExamples = '';
      row.textContent = `${examples.textContent} ${examples.title}`;
      row.addEventListener('click', () => { menu.open = false; });
      panel.append(row);
    }
    // Keep the dock's fixed geometry: the unavailable library is a visibly
    // muted, inert indicator, not an empty slot or an operable menu (#819).
    menu.inert = !binding.size && !examples;
    menu.toggleAttribute('data-library-unavailable', menu.inert);
    summary.dataset.labels = menu.inert ? unavailableLabels : availableLabels;
    const labels = JSON.parse(summary.dataset.labels);
    summary.title = labels[document.documentElement.lang] || labels.en;
    summary.setAttribute('aria-label', summary.title);
    if (menu.inert) {
      summary.setAttribute('aria-disabled', 'true');
      menu.open = false;
    } else summary.removeAttribute('aria-disabled');
    sync();
  };
  menu.querySelector('summary').addEventListener('click', sync);
  menu.addEventListener('toggle', () => { if (menu.open) sync(); });
  // PSWB announces the requested route as soon as a deferred view starts
  // loading. Drop the previous view's library rather than adopt its stale rows.
  document.addEventListener('ui-view-loading', () => { menu.open = false; adopt(null); });
  document.addEventListener('ui-chrome-view', event => { menu.open = false; adopt(event.detail?.root); });
  const view = document.getElementById(globalThis.uiViews?.current || '');
  adopt(view?.querySelector('iframe.ui-view-frame')?.contentDocument || view);
}
"""
LIBRARY_CHROME_CSS = (
    # 📚 one row per choice; the checked one is marked (HTML radios, no pull-down)
    '#tools-chrome .ui-world-side .library-list{display:grid;gap:4px;margin:0;padding:0;border:0;min-width:0}'   # 📜 the panel scrolls a long list: one scrollbar
    '#tools-chrome .ui-world-side :is(.library-list label,[data-library-examples]){display:flex;align-items:center;gap:8px;min-height:40px;padding:0 8px;box-sizing:border-box;'
    'border:1px solid transparent;border-radius:var(--ui-radius);cursor:pointer;overflow-wrap:anywhere}'
    '#tools-chrome .ui-world-side .library-list label:has(:checked){border-color:var(--ui-accent);background:color-mix(in srgb,var(--ui-accent) 16%,transparent)}'
    '#tools-chrome .ui-world-side .library-list input{margin:0;flex:none}'
    '#tools-chrome .ui-world-side .library-list span{min-width:0;padding-block:4px}'
    '#tools-chrome .ui-world-side .library-list abbr{text-decoration:none}'
    '#tools-chrome .ui-world-side .library-list small{display:block;opacity:.8}'   # 💬 under the name, one line of what it gives
    '#tools-chrome .ui-world-side [data-library-unavailable] > summary{opacity:.5}'
    '.library-picker[hidden]{display:none!important}'
    # 📽️ The slide studio's tool column (384px, undo/redo among it) stands beside the dock's 72px: its 📚 opens over the slide instead (#808).
    '@media not all and (max-width:960px){body:has(#slide-studio:not([hidden])) #tools-chrome .ui-world-side '
    '.ui-world-menu:has([data-library-source])>.ui-world-panel{right:456px}}'
    # 📄 #842: while 📄 PDF工房 is on its way, keep the side bar it settles with: 📚 stays visible and
    # 📂 💾 ❓ 💡 keep their places (their rows arrive with the view), so the icon count does not jump.
    'html[data-ui-view-loading=pdf-studio] #tools-chrome .ui-world-side>details[hidden]{display:block}'
    'html[data-ui-view-loading=pdf-studio] #tools-chrome[data-ui-view-loading] .ui-world-side [data-menu=tool]{visibility:visible}'
    'html[data-ui-view-loading=pdf-studio] #tools-chrome .ui-world-side>details{pointer-events:none}'
    # 📄 keep the normal scrollbar behavior: a reserved gutter shifts the shared dock by 15px on mobile.
    # A loading PDF is about to scroll; force only its loading scrollbar, respecting overlay/hidden scrollbars.
    'html[data-ui-view-loading=pdf-studio]{overflow-y:scroll}'
)


def add_site_chrome(page: str, path: str, tools: dict | None = None, *, title: str = 'TOOLS', views: dict | None = None,
                    samples: frozenset = frozenset(), doors: tuple[dict, ...] | None = None, oss: tuple[dict, ...] = ()) -> str:
    """🧰 The parts both pages of the site share (``index.html``, ``tools/index.html``: ``path``): PySaiyanWeBoo's ``add_site_chrome``,
    the one the repositories' guides carry, told what this site is (``tools_site``): 📟 the board (what the page says of itself, then
    the cards), 🏠 ⭐ ⚙️, 🗒️ 🚪 (📜 ``oss``) ⋯, and 🚪 every page one step from the front page, 🐦 who made it and 📦 at the foot. What a page asks of the header it declares itself
    (``chrome_rows_script``: the front page's 🧾), and ``views``, a screen's panels (name → document), bring theirs while they show.
    ⌨️ ``add_skip_link`` puts the keyboard's way past the header first."""
    from pswlib import chrome as psw_chrome, page as psw_page
    prefix = '../' * path.count('/') or './'
    # 🔊 the page read aloud by the scroll's voice (kome-tts, mame-tts for a pronunciation): nothing of it is fetched before the press
    tools = {"🔊": {"label": "読み上げ", "label_en": "Read aloud", "read": prefix + "tools/vendor/voice.mjs", "read_cache": prefix + "tools/vendor/pswb/js/sfx.js"}, **(tools or {}), "🔔": progress_tool(path)}
    if views is not None:
        tools["📚"] = {"label": "ライブラリから選択", "label_en": "Choose from library", "slot": "side",
                       "body": "この画面のライブラリ"}
    built = psw_chrome.add_site_chrome(page, [], title=title, site=tools_site(prefix, tools, samples=samples, doors=doors, oss=oss), views=views, svg_icons=True)
    built = psw_page.add_part(built, {'css': _DOOR_FOOT_CLEARANCE_CSS})          # 🚪 sticky foot is 57px; main's 16px pad leaves last controls under it (#830)
    return add_skip_link(built)



# 🌐 #834: the English front page (/) still carried Japanese in its ❓ manual, 💡 hints and 💬 chat controls.
# Each Japanese wording gets its English beside it (data-texts / data-labels, which PySaiyanWeBoo's language switch
# follows); the English front page starts in English, and 🌐 日本語 brings the Japanese back.
def front_english(root: Path = ROOT) -> dict[str, str]:
    """The front-only manual, hints and chat translations from the Page manuscript."""
    rows = _front_module().manuscript(root).get('front_english')
    if not isinstance(rows, list) or not rows or not all(
        isinstance(row, dict) and set(row) == {'ja', 'en'}
        and all(isinstance(value, str) and value.strip() for value in row.values()) for row in rows
    ) or len({row['ja'] for row in rows}) != len(rows):
        raise ValueError('front_english names distinct Japanese phrases and their English translations')
    return {row['ja']: row['en'] for row in rows}


FRONT_LANGUAGE_JS = """<script>
(() => {
  // 🌐 #834: ❓ 💡 and the 💬 design names follow 🌐; their lang says which language they are in now.
  const roots = () => [document.getElementById('home-manual'), document.getElementById('home-hint'),
    document.querySelector('[data-ui-sheet-open="home-manual"]'), document.querySelector('[data-ui-tour-start="home-hint"]'),
    document.getElementById('chat-design-workspace')].filter(Boolean);
  const sync = () => {
    const lang = document.querySelector('[data-ui-chrome]')?.lang === 'ja' ? 'ja' : 'en';
    for (const root of roots()) {
      root.lang = lang;
      for (const node of root.querySelectorAll('[data-front-words]')) {
        const words = JSON.parse(node.dataset.frontWords), text = words[lang];
        if (node.textContent !== text) node.textContent = text;
        if (node.hasAttribute('aria-label')) node.setAttribute('aria-label', text);
        for (const attr of ['data-ui-design-iconic', 'data-ui-design-words']) if (node.hasAttribute(attr)) node.setAttribute(attr, text);
      }
    }
    const input = document.getElementById('tools-chat-input');
    if (input?.dataset.placeholderTexts) input.placeholder = JSON.parse(input.dataset.placeholderTexts)[lang];
  };
  document.addEventListener('ui-lang', sync);
  document.addEventListener('DOMContentLoaded', sync);   // this script sits in <head>, ahead of the page content
  // the design switch writes its own (Japanese) summary label back; say it again in the page's language
  document.addEventListener('change', event => { if (event.target?.id === 'chat-design-choice') queueMicrotask(sync); });
  sync();
})();
</script>"""


def english_front(page: str, root: Path = ROOT) -> str:
    """🌐 The English front page says its ❓ manual, 💡 hints and 💬 chat controls in English first (#834)."""
    translations = front_english(root)

    def front_texts(ja: str) -> str:
        return html.escape(json.dumps({'en': translations[ja], 'ja': ja}, ensure_ascii=False), quote=True)

    start = page.find('<button type="button" lang="ja" class="ui-button ui-sheet-open" data-ui-sheet-open="home-manual"')
    end = page.find('</dialog></div></div>', page.find('id="home-hint-4-steps"'))
    if start < 0 or end < 0:
        raise ValueError('the front page has no 🏠 manual and hints to localize')
    end += len('</dialog></div></div>')
    help_html = page[start:end]

    def text_node(match):
        ja = match.group(2)
        if ja not in translations:
            return match.group(0)
        return f'{match.group(1)}<span data-texts="{front_texts(ja)}">{html.escape(translations[ja], quote=False)}</span>{match.group(3)}'

    help_html = re.sub(r'(>)([^<>]+)(<)', text_node, help_html)

    def labelled(match):
        tag = match.group(0)
        found = {}
        for attr in ('aria-label', 'title'):
            hit = re.search(rf' {attr}="([^"]*)"', tag)
            if hit and html.unescape(hit.group(1)) in translations:
                found[attr] = html.unescape(hit.group(1))
        if not found or 'data-labels=' in tag or 'data-t=' in tag:
            return tag
        words = found.get('aria-label') or found.get('title')
        for attr, ja in found.items():
            tag = tag.replace(f' {attr}="{html.escape(ja, quote=True)}"', f' {attr}="{html.escape(translations[ja], quote=True)}"', 1)
        labels = html.escape(json.dumps({'en': translations[words], 'ja': words}, ensure_ascii=False), quote=True)
        return tag[:-1].rstrip() + f' data-labels="{labels}"' + (' />' if tag.endswith('/>') else '>')

    help_html = re.sub(r'<[a-z][^<>]*>', labelled, help_html)
    page = page[:start] + help_html + page[end:]

    def chat_text(ja: str, tag: str) -> str:
        return f'<{tag} data-front-words="{front_texts(ja)}">{html.escape(translations[ja], quote=False)}</{tag}>'

    swaps = [
        ('<label for="chat-design-choice">画面デザイン</label>',
         '<label for="chat-design-choice">' + chat_text('画面デザイン', 'span') + '</label>'),
        ('<label for="chat-command-choice">機能</label>',
         '<label for="chat-command-choice">' + chat_text('機能', 'span') + '</label>'),
        ('<label for="chat-command-example">オプション・例</label>',
         '<label for="chat-command-example">' + chat_text('オプション・例', 'span') + '</label>'),
        ('data-chat-command-insert>入力欄へ</button>',
         'data-chat-command-insert>' + chat_text('入力欄へ', 'span') + '</button>'),
    ]
    for ja in ('標準（アイコン）', '読書（文字ラベル）', '調査（根拠・判定カード）'):
        swaps.append((f'>{ja}</option>', f' data-texts="{front_texts(ja)}">{html.escape(translations[ja], quote=False)}</option>'))
    for old, new in swaps:
        if page.count(old) != 1:
            raise ValueError(f'the front chat has no single {old}')
        page = page.replace(old, new, 1)

    # 📇 the picker's book names (the manuscript's Japanese book labels) read in English too
    choice = re.search(r'<select class="ui-input" id="chat-command-choice"[^>]*>.*?</select>', page, re.S)
    if not choice:
        raise ValueError('the front chat has no command choice')
    block = choice.group(0)
    for ja in ('🗂 圧縮 · 🔌 MCP', '🧬 オントロジー', '🧯 失敗 · 🤖 LLM'):
        en = translations[ja]
        if ja not in block:
            raise ValueError(f'the front chat command choice has no {ja}')
        texts = front_texts(ja)
        block = re.sub(r'(<option [^>]*>)' + re.escape(ja) + r'( · )',
                       lambda m: m.group(1) + f'<span data-texts="{texts}">{html.escape(en, quote=False)}</span>' + m.group(2), block)
    page = page.replace(choice.group(0), block, 1)

    summary = re.search(r'<summary data-ui-design-iconic="🧰 機能・オプション"[^>]*>🧰 機能・オプション</summary>', page)
    if not summary:
        raise ValueError('the front chat has no 機能・オプション summary')
    tag = summary.group(0)
    # the design binder needs this summary text-only, so the summary itself carries both wordings
    iconic = html.escape(translations['🧰 機能・オプション'], quote=True)
    label = html.escape(translations['機能・オプション'], quote=True)
    new = tag.replace('>🧰 機能・オプション</summary>', f'>{iconic}</summary>')
    new = new.replace('<summary ', '<summary data-front-words="' + front_texts('🧰 機能・オプション') + '" ', 1)
    new = new.replace('aria-label="🧰 機能・オプション"', f'aria-label="{iconic}"')
    new = new.replace('data-ui-design-iconic="🧰 機能・オプション"', f'data-ui-design-iconic="{iconic}"')
    new = new.replace('data-ui-design-words="機能・オプション"', f'data-ui-design-words="{label}"')
    page = page.replace(tag, new, 1)

    old = 'placeholder="質問か、/help でコマンド一覧"'
    if page.count(old) != 1:
        raise ValueError('the front chat has no single placeholder')
    page = page.replace(old, f'placeholder="{html.escape(translations["質問か、/help でコマンド一覧"], quote=True)}" data-placeholder-texts="{front_texts("質問か、/help でコマンド一覧")}"', 1)

    # 💬 the chat script stays the last thing before </body>, and the shared chrome the first thing in <body> (tests hold both),
    # so this one goes in <head> and waits for DOMContentLoaded
    if page.count('</head>') != 1:
        raise ValueError('the front page has no single </head>')
    return page.replace('</head>', FRONT_LANGUAGE_JS + '</head>', 1)


def _png_size(path: Path) -> tuple[int, int] | None:
    with path.open('rb') as stream:
        head = stream.read(24)
    if len(head) >= 24 and head[:8] == b'\x89PNG\r\n\x1a\n' and head[12:16] == b'IHDR':
        width, height = struct.unpack('>II', head[16:24])
        if width > 0 and height > 0:
            return width, height
    return None


def reduced_motion_posters(page: str, output: Path) -> str:
    """🖼️ #866: a console's moving GIF keeps moving, but a reader who asks for reduced motion gets its still first frame.

    CSS cannot stop a GIF, so each shelf thumbnail whose poster ``01.png`` this build published is wrapped in
    ``<picture>`` with a ``<source media="(prefers-reduced-motion: reduce)">``. When the poster has a valid PNG IHDR,
    both the ``source`` and ``img`` elements adopt its actual intrinsic dimensions instead of the generic 144×96 placeholder (#853)."""
    def swap(match: re.Match) -> str:
        tag, src = match.group(0), match.group(1)
        poster = src.removeprefix('./').removesuffix('.gif') + '.png'
        poster_path = output / poster
        if not poster_path.is_file():
            return tag
        size = _png_size(poster_path)
        size_attrs = ''
        if size is not None:
            width, height = size
            size_attrs = f' width="{width}" height="{height}"'
            tag = re.sub(r'\swidth="\d+"', f' width="{width}"', tag)
            tag = re.sub(r'\sheight="\d+"', f' height="{height}"', tag)
        return (f'<picture><source media="(prefers-reduced-motion: reduce)" srcset="./{poster}"{size_attrs}>{tag}</picture>')
    return re.sub(r'<' r'img src="(\./media/guide-demos/[a-z0-9_.-]+/[0-9]{2}\.gif)"[^>]*>', swap, page)


def render_front(root: Path = ROOT, samples=frozenset(), *, snapshot: tuple[str, tuple[dict, ...]] | None = None) -> dict[str, bytes]:
    """The portfolio's own front page (scripts/front_page.py), built from docs/site.md and api/repos.json, with the
    site's shared header, side and foot (``add_site_chrome``: the board reads the page's description, 🗒️ lists its sections).

    It is not in the lock: api/repos.json is refreshed by a workflow, and the page must follow it without a lock refresh."""
    from pswlib import page as psw_page
    import pysaiyanweboo as ui
    from pswlib.doors import stamp_page_size
    front = _front_module()
    document, doors = _front_snapshot(root, samples) if snapshot is None else snapshot
    for part in _rich().help_parts(ui, _rich().read(front.MANUSCRIPT, root), 'home')[1]:   # ❓ 💡 as 🧰 Tools' 🏠
        document = psw_page.add_part(document, part)
    page = add_site_chrome(document, 'index.html', chat_tool(), title='MYON', doors=doors,
                           oss=oss_doors('{documents}'))   # 📜 the rich Markdown's Shiki and Temml
    page = english_front(chat_script(ui, page, 'index.html'), root)   # 🌐 #834: ❓ 💡 and the 💬 controls start in English
    return {'index.html': stamp_page_size(page).encode('utf-8')}   # 💬 the same chat as the screen's, from the root


def maps_panel(ui) -> str:
    """📍 The map tool, with its manuscript's representative places (docs/site.md#maps)."""
    return _sibling('scripts/map_tool.py').map_document(ui, _world().example_data('cities'))



# ⚛️ The molecule viewer: atoms are 3Dmol's (MAKIMONO's builder puts the pinned 3dmol.mjs in tools/vendor/ at deploy), the
# entry is MAKIMONO's browser_entry (vendored), the page PySaiyanWeBoo's. 3Dmol loads on the first structure, not with the screen.
# 📏 MAKIMONO's room directly calls SSIS geometry and DRAgoWing contact_report_svgs from tools/molecule/python.json.
# 3Dmol draws candidates and highlights atoms selected by SSIS's bin_index; Pyodide loads on the first measurement.
MOLECULE_FORMATS = {'pdb': 'pdb', 'ent': 'pdb', 'cif': 'cif', 'mmcif': 'cif', 'sdf': 'sdf', 'mol': 'sdf', 'mol2': 'mol2', 'xyz': 'xyz'}
# ⚛️ What the viewer says is docs/site.md#molecule's (its ``app: molecule`` fence); here are only the contact kinds' order and
# optional overlay colours, each kind's label being the manuscript word of its id. Neither measurement nor figure implementation.
def molecule_data():
    """Read the current authored molecule labels through the shared manuscript source."""
    rich = _rich()
    manuscript = rich.read('docs/site.md#molecule')
    title, words, abbr = rich.app_words(manuscript, 'molecule')
    labels = tuple((row['id'], row['label'], row['color'] or None) for row in rich.app_data(manuscript, 'molecule')['kinds'])
    return {'title': title, 'words': words, 'abbr': abbr, 'labels': labels}


MOLECULE_SCRIPT = """
const home = document.getElementById("molecule-view").closest("main") ?? document;   // ♻️ the view's own nodes, in the page or held out of it while another view shows
const $ = id => home.querySelector("#molecule-" + id);
const view = $("view"), status = $("status"), airBar = $("air"), airPress = $("air-press"), airOut = $("air-out");
const official = $("official-source"), officialLinks = $("official-links");
const fileInput = $("file"), fileLive = () => home.isConnected && !home.closest("[hidden]");
let fileReady = false, pendingFile = null, activeFile = null;
// The visible file input can be used while the shared report tabs import is pending.
function chooseLocalFile() {
  activeFile = null;
  const file = fileInput.files[0];
  pendingFile = file && fileLive() ? {file} : null;
  if (fileReady) readPendingFile();
}
fileInput.addEventListener("change", chooseLocalFile);
chooseLocalFile();   // also retain a file selected before this module began
for (const name of ["ui-view-loading", "ui-chrome-view"]) document.addEventListener(name, event => {
  if ((event.detail?.name && event.detail.name !== "molecule") || !fileLive()) {
    if (pendingFile || activeFile) fileInput.value = "";   // allow an explicit re-selection after cancellation
    pendingFile = activeFile = null;
  }
});
let viewer = null, spinning = false, shown = null, room = null, links = [], linked = false, glow = [];
let bin = null, kind = null, kinds = [];
const colors = Object.fromEntries(input.labels.filter(row => row[2]).map(([key, , color]) => [key, color]));
const overlay = Object.keys(colors);
const labelNames = Object.fromEntries(input.labels.map(([key, name]) => [key, name]));
const words = input.words, word = (name, values) => words[name].replace(/[{](\\w+)[}]/g, (_, key) => values[key]);
// The rail is a presentation-only choice for the existing report, never another molecule or measurement.
const {bindArtifactTabs} = await import(input.modules + "/js/artifact-tabs.js");
const reportItems = [{id:"source", label:words.report_source}, {id:"measure", label:words.report_measure}];
let reportView = "source";
const selectReport = id => {
  reportView = id;
  for (const panel of home.querySelectorAll("[data-molecule-report-panel]"))
    panel.hidden = panel.dataset.moleculeReportPanel !== id;
};
const reportTabs = bindArtifactTabs($("report-tabs").querySelector("[data-ui-artifact-tabs]"), {
  read: () => ({items: shown ? reportItems : [], selected: shown ? reportView : null}), select: selectReport
});
const openReport = id => { selectReport(id); reportTabs.render(); };
openReport("source");
const ensureRoom = async () => {
  if (!room) {
    const {pythonRoom} = await import(input.modules + "/js/async-task.js");
    room ??= pythonRoom({runtime: input.pyodide, sources: input.sources, module: "makimono_pyodide"});
  }
  await room.boot();
  return room;
};
const invoke = async (module, name, args, kwargs = {}) =>
  JSON.parse(await room.call("invoke_json", [module, name, JSON.stringify({args, kwargs})]));
const say = text => { status.textContent = text; status.classList.toggle("ui-muted", !String(text).startsWith("⚠️")); };
const tell = text => { $("measured").textContent = text; };
const style = () => {
  const color = {colorscheme: $("color").value === "chain" ? "chain" : "Jmol"};
  return {stick: {stick: {...color, radius: 0.15}}, sphere: {sphere: {...color, scale: 0.9}},
          line: {line: {...color}}, ballstick: {stick: {...color, radius: 0.12}, sphere: {...color, scale: 0.25}}}[$("style").value];
};
const composition = (atoms, getColorFromStyle) => {
  const counts = new Map();
  for (const atom of atoms) {
    const symbol = String(atom.elem ?? "").trim().toUpperCase() || "?";
    if (!counts.has(symbol)) counts.set(symbol, {
      count: 0, color: "#" + getColorFromStyle(atom, {colorscheme: "Jmol"}).getHex().toString(16).padStart(6, "0")
    });
    counts.get(symbol).count++;
  }
  const items = [...counts].sort(([a], [b]) => a.localeCompare(b));
  const bar = $("element-bar"), list = $("elements");
  bar.replaceChildren();
  list.replaceChildren();
  for (const [symbol, {count, color}] of items) {
    const segment = document.createElement("span");
    segment.style.backgroundColor = color;
    segment.style.flexGrow = String(count);
    bar.append(segment);
    const row = document.createElement("li");
    row.dataset.element = symbol;
    row.dataset.count = String(count);
    const chip = document.createElement("span");
    chip.className = "molecule-swatch";
    chip.style.backgroundColor = color;
    chip.setAttribute("aria-hidden", "true");
    const label = document.createElement("span");
    label.textContent = symbol.length === 2 ? symbol[0] + symbol[1].toLowerCase() : symbol;
    const value = document.createElement("span");
    value.textContent = word("atoms_share", {count, share: (100 * count / atoms.length).toFixed(2)});
    row.append(chip, label, value);
    list.append(row);
  }
  $("composition").hidden = !atoms.length;
  $("element-total").textContent = word("element_total", {count: atoms.length});
};
const paint = () => { if (viewer) { viewer.setStyle({}, style()); viewer.render(); } };
const contactPairs = report => report.contacts.map(contact => ({
  ...contact, ends: contact.atoms.map(i => report.atom_references[String(i)])
}));
const recordSource = (name, pdbId) => {
  official.textContent = pdbId
    ? word("official", {id: pdbId})
    : word("local", {name});
  officialLinks.replaceChildren();
  if (!pdbId) return;
  for (const [label, url] of [
    [words.rcsb_structure, `https://www.rcsb.org/structure/${pdbId}`],
    [words.rcsb_mmcif, `https://files.rcsb.org/download/${pdbId}.cif`]
  ]) {
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    anchor.textContent = label;
    officialLinks.append(anchor);
  }
};
const renderDeposited = (report, pdbId) => {
  const list = $("deposited-list");
  const kinds = {disulf: labelNames["disulfide-candidate"], saltbr: labelNames["salt-bridge-candidate"],
                 hydrog: labelNames["hydrogen-bond-candidate"], metalc: words.conn_metalc};
  const entries = report.records.map(entry => {
    const li = document.createElement("li");
    const heading = document.createElement("strong");
    const fields = entry.fields || {};
    const type = fields["_struct_conn.conn_type_id"];
    const distance = fields["_struct_conn.pdbx_dist_value"];
    heading.textContent = [entry.record, type && word("conn_type", {type}),
                           distance && !["?", "."].includes(distance) && word("conn_distance", {distance}),
                           entry.line && word("conn_line", {line: entry.line})].filter(Boolean).join(" ｜ ");
    if (entry.record === "_struct_conn") {
      const end = (partner, resolved) => {
        if (resolved) return atomDescription(resolved);
        const deposited = (...names) => names.map(name => fields[`_struct_conn.${partner}_${name}`])
          .find(value => value && !["?", "."].includes(value));
        const chain = deposited("auth_asym_id", "label_asym_id"), residue = deposited("auth_comp_id", "label_comp_id");
        const residueId = deposited("auth_seq_id", "label_seq_id"), name = deposited("label_atom_id");
        return chain && residue && residueId && name
          ? word("conn_end", {chain, residue, residue_id: residueId, name}) : null;
      };
      const ends = [end("ptnr1", entry.ends?.[0]), end("ptnr2", entry.ends?.[1])];
      if (ends.every(Boolean)) {
        const summary = document.createElement("div");
        summary.className = "molecule-deposited-summary";
        const kind = kinds[type] || (type?.startsWith("covale") ? words.conn_covale : type);
        summary.textContent = [ends.join(" ↔ "),
                               distance && !["?", "."].includes(distance) && `${distance} Å`,
                               kind && word("conn_registered", {kind})].filter(Boolean).join(" ｜ ");
        li.append(summary);
      }
      const evidence = document.createElement("a");
      evidence.href = pdbId ? `https://files.rcsb.org/download/${pdbId}.cif`
        : "https://mmcif.wwpdb.org/dictionaries/mmcif_pdbx_v50.dic/Categories/struct_conn.html";
      evidence.target = "_blank";
      evidence.rel = "noopener noreferrer";
      evidence.textContent = `${words.conn_evidence}: ${pdbId ? words.rcsb_mmcif : words.conn_dictionary}`;
      const evidenceRow = document.createElement("div");
      evidenceRow.append(evidence);
      li.append(evidenceRow);
    }
    li.append(heading);
    if (entry.raw !== undefined) {
      const original = document.createElement("pre");
      original.textContent = entry.raw;
      li.append(original);
    }
    for (const [key, value] of Object.entries(fields)) {
      const row = document.createElement("div");
      row.className = "molecule-deposited-field";
      const label = document.createElement("code"), text = document.createElement("span");
      label.textContent = key;
      text.textContent = value;
      row.append(label, text);
      li.append(row);
    }
    return li;
  });
  list.replaceChildren(...entries);
  $("deposited-count").textContent = word("counted", {title: words.deposited, count: entries.length});
  $("deposited").hidden = false;
};
const atomDescription = atom => word("atom", {...atom, chain: atom.chain || "–", altloc: atom.altloc ? " (" + atom.altloc + ")" : "",
                                                xyz: [atom.x, atom.y, atom.z].join(", ")});
const renderRelationships = pairs => {
  $("relationship-count").textContent = word("counted", {title: words.relationships, count: pairs.length});
  const candidates = [], ordinary = [];
  for (const pair of pairs) {
    const row = document.createElement("li");
    const names = pair.labels.filter(label => Object.hasOwn(colors, label)).map(label => labelNames[label]);
    row.textContent = word("relation", {ends: pair.ends.map(atomDescription).join(" ↔ "), distance: pair.distance_angstrom,
                                        kinds: names.join(" · ") || words.other_candidate});
    (names.length ? candidates : ordinary).push(row);
  }
  $("candidate-list").replaceChildren(...candidates);
  $("other-contact-list").replaceChildren(...ordinary);
  $("candidate-count").textContent = word("shown", {title: words.candidates, count: candidates.length});
  $("other-contact-count").textContent = word("shown", {title: words.others, count: ordinary.length});
  $("relationships").hidden = false;
};
const draw = () => {                                     // 🔗 SSIS's candidates (dashed, 🏷️ colours) and 🎯 the picked bin's atoms
  viewer.removeAllShapes();
  for (const {labels, ends: [a, b]} of linked ? links : [])
    viewer.addCylinder({start: {x: a.x, y: a.y, z: a.z}, end: {x: b.x, y: b.y, z: b.z}, radius: 0.08,
                        color: colors[overlay.find(key => labels.includes(key))], dashed: true, fromCap: 1, toCap: 1});
  for (const [x, y, z] of glow) viewer.addSphere({center: {x, y, z}, radius: 0.6, color: "#f778ba", alpha: 0.6});
  view.dataset.links = String(linked ? links.length : 0);
  view.dataset.glow = String(glow.length);
  $("links").setAttribute("aria-pressed", String(linked));
  viewer.render();
};
const link = on => { linked = on; draw(); };
const marks = n => $("figures").children[n]?.querySelectorAll("rect.point") ?? [];   // 0: 📏 bins · 1: 🏷️ kinds
const light = () => {                     // 🎯 a 📏 bin and/or a 🏷️ kind: light up the atoms of the contacts in both
  const chosen = [bin, kind === null ? null : kinds.findIndex(([key]) => key === kind)];
  chosen.forEach((point, n) => {
    for (const each of marks(n)) {
      const on = Number(each.dataset.point) === point;
      if (on) { each.setAttribute("stroke", "currentColor"); each.setAttribute("stroke-width", "2"); }
      else each.removeAttribute("stroke");
      each.setAttribute("aria-pressed", String(on));
    }
  });
  glow = [];
  if (bin === null && kind === null) { $("picked").textContent = ""; renderRelationships(links); draw(); return; }
  const mine = shown, ask = {...(bin === null ? {} : {bin_index: bin}), ...(kind === null ? {} : {label: kind})};
  $("picked").textContent = "⏳ 🎯";
  $("relationships").hidden = true;
  draw();
  invoke("ssislib.structure_tools", "geometry", [mine.text], {
    format: mine.format, distance_bin: 0.1, top: 300,
    ...(bin === null ? {} : {bin_index: bin}), ...(kind === null ? {} : {labels: [kind]})
  }).then(report => {
    if (shown !== mine || ask.bin_index !== (bin ?? undefined) || ask.label !== (kind ?? undefined)) return;
    const {listed_bin: range, listed_contacts: contacts} = report;
    const listed = report.contacts.length;
    const atoms = Object.values(report.atom_references).map(atom => [atom.x, atom.y, atom.z]);
    glow = atoms;
    renderRelationships(contactPairs(report));
    $("picked").textContent = "🎯 " + [range && `${range[0]}–${range[1]} Å`, kind && kinds.find(([key]) => key === kind)[1],
      word("contacts", {count: contacts}) + (listed < contacts ? word("nearest", {count: listed}) : ""),
      word("atoms", {count: atoms.length})].filter(Boolean).join(" · ");
    draw();
  }).catch(error => {
    if (shown === mine && ask.bin_index === (bin ?? undefined) && ask.label === (kind ?? undefined))
      $("picked").textContent = "⚠️ " + (error && error.message || error);
  });
};
const pick = mark => {                    // pressing the chosen bar again lets it go
  const point = Number(mark.dataset.point);
  if ([...marks(0)].includes(mark)) bin = bin === point ? null : point;
  else kind = kind === kinds[point][0] ? null : kinds[point][0];
  light();
};
async function show(text, format, name, pdbId = null, current = () => true) {
  if (!current()) return;
  stopAir(); airPress.disabled = true;
  say("⏳ " + name);
  openReport("source");
  recordSource(name, pdbId);   // 📄 the 原本 is what was read or fetched, even when 3D cannot draw it (#808)
  if (!viewer) {   // 🧊 3Dmol needs WebGL and throws a raw TypeError without it: ask the browser once and say so in the page's words
    const gl = document.createElement("canvas").getContext("webgl");
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
    const en = (home.closest?.("[lang]")?.lang || "ja") !== "ja";
    if (!gl) throw Error(en ? words.unavailable_en : words.unavailable);
  }
  let module;
  try { module = await load(); } catch { throw Error(words.viewer_load_failed); }
  if (!current()) return;
  const {createViewer, getColorFromStyle} = module;
  if (!viewer) {
    const en = (home.closest?.("[lang]")?.lang || "ja") !== "ja";
    view.replaceChildren(); delete view.dataset.state;
    try { viewer = createViewer(view, {backgroundColor: "white", backgroundAlpha: 0}); }
    catch {
      view.replaceChildren();
      throw Error(en ? words.viewer_failed_en : words.viewer_failed);
    }
  }
  viewer.clear();
  shown = null;
  openReport("source");
  $("composition").hidden = true;
  $("element-bar").replaceChildren();
  $("elements").replaceChildren();
  $("source-elements").textContent = "";
  $("measure").disabled = true;
  const atoms = viewer.addModel(text, format, {keepH: true})   // 💧 3Dmol drops the hydrogens of a PDB file unless told
    .selectedAtoms({});
  if (!atoms.length) throw Error(words.no_atoms);
  paint();
  viewer.zoomTo();
  viewer.render();
  view.dataset.atoms = String(atoms.length);
  composition(atoms, getColorFromStyle);
  say(word("loaded", {name, atoms: atoms.length, chains: new Set(atoms.map(a => a.chain)).size}));
  shown = {text, format, name, pdbId};
  openReport("source");
  airPress.disabled = false;
  $("deposited").hidden = true;
  $("deposited").open = false;
  $("deposited-count").textContent = words.deposited;
  $("deposited-list").replaceChildren();
  links = [];
  glow = [];
  bin = kind = null;
  kinds = [];
  linked = false;
  $("picked").textContent = "";
  view.dataset.links = "0";
  view.dataset.glow = "0";
  $("links").disabled = true;
  $("links").setAttribute("aria-pressed", "false");
  $("figures").replaceChildren();
  $("relationships").hidden = true;
  $("candidate-list").replaceChildren();
  $("other-contact-list").replaceChildren();
  $("candidate-count").textContent = words.candidates;
  $("other-contact-count").textContent = words.others;
  $("relationships").open = false;
  $("measure").disabled = !input.measured.includes(format);
  tell(input.measured.includes(format) ? words.measure_ready : words.measure_formats);
  if (input.measured.includes(format)) {
    const mine = shown;
    ensureRoom()
      .then(() => invoke("ssislib.structure_tools", "structure_connections", [mine.text], {format: mine.format}))
      .then(annotations => {
        if (shown !== mine) return;
        mine.connectionsSha256 = annotations.source_sha256;
        renderDeposited(annotations, mine.pdbId);
      })
      .catch(error => {
        if (shown !== mine) return;
        $("deposited-count").textContent = `${words.deposited} · ⚠️ ${error && error.message || error}`;
        $("deposited").hidden = false;
      });
  }
}
const guarded = (task, current = () => true) => task().catch(error => {
  if (!current()) return;
  const message = "⚠️ " + (error && error.message || error);
  say(message);
  if (!viewer) { view.dataset.state = "unavailable"; view.textContent = message; view.setAttribute("aria-label", message); }
});
$("open")?.addEventListener("click", () => $("file")?.click());
async function readPendingFile() {
  const request = pendingFile;
  pendingFile = null;
  if (!request || !fileLive()) return;
  activeFile = request;
  const current = () => activeFile === request && fileLive(), {file} = request;
  await guarded(async () => {
    const format = input.formats[file.name.split(".").pop().toLowerCase()];
    if (!format) throw Error(word("unsupported", {name: file.name}));
    await show(await file.text(), format, file.name, null, current);
  }, current);
  if (activeFile === request) activeFile = null;
}
$("case").addEventListener("change", () => {   // 📚 a PDB ID picked at the top is fetched as one typed
  if (!$("case").value) return;
  $("id").value = $("case").value;
  $("fetch").click();
});
$("fetch").addEventListener("click", () => guarded(async () => {
  const id = $("id").value.trim().toUpperCase();
  if (!/^[0-9][A-Z0-9]{3}$/.test(id)) throw Error(words.pdb_id_rule);
  const response = await fetch(`https://files.rcsb.org/download/${id}.cif`);
  if (!response.ok) throw Error(`RCSB ${response.status}: ${id}`);
  await show(await response.text(), "cif", id, id);
}));
$("measure").addEventListener("click", () => {
  const mine = shown;
  if (!mine) return;
  openReport("measure");
  $("measure").disabled = true;
  tell(words.preparing);
  (async () => {
    await ensureRoom();
    if (shown !== mine) return;
    tell("⏳ 📏 " + mine.name);
    const {composition: source, geometry: report} =
      await invoke("ssislib.structure_tools", "structure_analysis", [mine.text],
                   {format: mine.format, distance_bin: 0.1, labels: overlay, top: 300});
    if (shown !== mine) return;
    if (mine.connectionsSha256 && mine.connectionsSha256 !== source.source_sha256)
      throw Error(words.sha_mismatch);
    $("source-elements").textContent = word("source_elements", {count: source.atom_count, elements:
      Object.entries(source.element_counts).map(([symbol, count]) => word("element_share", {count,
        symbol: symbol.length === 2 ? symbol[0] + symbol[1].toLowerCase() : symbol,
        share: (100 * count / source.atom_count).toFixed(2)})).join(" · ")});
    const {schema, contact_count, distance_histogram, contact_types} = report;
    const figures = await invoke("dragowing", "contact_report_svgs",
                                 [{schema, contact_count, distance_histogram, contact_types}, input.labels]);
    if (shown !== mine) return;
    const figureMarkup = new DOMParser().parseFromString(figures.join(""), "text/html");
    $("figures").replaceChildren(...figureMarkup.body.childNodes);
    kinds = input.labels.filter(([key]) => contact_types[key]).map(([key, name]) => [key, name]);
    [0, 1].forEach(n => {
      for (const each of marks(n)) {
        each.setAttribute("tabindex", "0");
        each.setAttribute("role", "button");
        each.setAttribute("aria-pressed", "false");
        each.setAttribute("aria-label", n ? kinds[each.dataset.point][1] : `🎯 ${each.dataset.point / 10} Å〜`);
      }
    });
    glow = [];
    bin = kind = null;
    $("picked").textContent = words.pick_hint;
    links = contactPairs(report);
    renderRelationships(links);
    $("links").disabled = !links.length;
    link(links.length > 0);
    const pairs = report.interfaces.map(i => i.chains.join("–") + " " + i.contacts).join(" · ");
    tell(word("measured", {contacts: report.contact_count, cutoff: report.cutoff_angstrom, atoms: report.atom_count,
                           chains: report.chain_count, interfaces: pairs ? ` · 🤝 ${pairs}` : "",
                           lines: report.listed_contacts > links.length
                             ? word("lines_some", {count: links.length, listed: report.listed_contacts})
                             : word("lines_all", {count: links.length})}));
  })().catch(error => {
    if (shown === mine) tell("⚠️ " + (error && error.message || error));
  }).finally(() => {
    if (shown === mine) $("measure").disabled = !input.measured.includes(mine.format);
  });
});
$("links").addEventListener("click", () => link($("links").getAttribute("aria-pressed") !== "true"));
const mark = event => [...marks(0), ...marks(1)].find(each => each === event.target);
$("figures").addEventListener("click", event => { const hit = mark(event); if (hit) pick(hit); });
$("figures").addEventListener("keydown", event => {
  const hit = mark(event);
  if (hit && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); pick(hit); }
});
$("style").addEventListener("change", paint);
$("color").addEventListener("change", paint);
// 🔄 40° a second, one frame at a time: 3Dmol's own spin draws every 25 ms into a canvas the browser never waits for, so on a
// slow GPU the undrawn frames pile up and 📷 (which reads the canvas back) freezes the page until every one of them is drawn.
let turning = 0;
const turn = () => {
  const gl = viewer.getRenderer().getContext();
  let last, drawn;
  const step = now => {
    turning = requestAnimationFrame(step);
    if (drawn && gl.clientWaitSync(drawn, 0, 0) === gl.TIMEOUT_EXPIRED) return;
    if (drawn) gl.deleteSync(drawn);
    drawn = null;
    if (view.checkVisibility()) {
      viewer.rotate((now - (last ?? now)) * 0.04, "y");
      drawn = gl.fenceSync?.(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      gl.flush();
    }
    last = now;
  };
  turning = requestAnimationFrame(step);
};
$("spin").addEventListener("click", () => {
  if (!viewer) return;
  spinning = !spinning;
  if (spinning) { stopAir(); turn(); } else cancelAnimationFrame(turning);
  $("spin").setAttribute("aria-pressed", String(spinning));
});
// Hand tracking changes the viewer's camera only. Atom coordinates, bonds,
// source SHA, measurements and selection remain the existing molecule's.
let airWanted=false, airEpoch=0, airCamera, airParts, airController, finder, grip;
const airLive = () => airWanted && !!shown && home.isConnected && !home.closest("[hidden]") && !document.hidden;
function airUI(state) {
  const on=["loading","requesting","live"].includes(state);
  if (!on) { airWanted=false; airController?.abort(); airController=null; finder=null; }
  airPress.setAttribute("aria-pressed",String(on));
  airPress.textContent=words["air_"+(on?state:"start")];
  airOut.textContent=words["air_"+({live:"how",unavailable:"unavailable",failed:"failed"}[state]??"note")];
}
function stopAir() {
  ++airEpoch; airWanted=false; airCamera?.stop(); airUI("idle");
}
function stopSpin() {
  if (!spinning) return;
  spinning=false; cancelAnimationFrame(turning); $("spin").setAttribute("aria-pressed","false");
}
const viewPoint = p => { const box=view.getBoundingClientRect(); return {x:p.x*box.width,y:p.y*box.height}; };
const cameraTool = {
  grab(p) {
    if (!airLive() || !viewer) return false;
    stopSpin(); grip={model:shown,pose:viewer.getView(),last:p,scale:1,turn:0};
    return true;
  },
  move(p) {
    if (!grip || grip.model!==shown) return;
    const box=view.getBoundingClientRect(), dx=(p.x-grip.last.x)/Math.max(1,box.width),dy=(p.y-grip.last.y)/Math.max(1,box.height), length=Math.hypot(dx,dy);
    grip.last=p;
    if(length) viewer.rotate(length*180,{vx:dy/length,vy:dx/length,vz:0});
  },
  spread({scale,turn}) {
    if (!grip || grip.model!==shown) return;
    const zoom=Math.max(.4,Math.min(2.5,scale));
    if(zoom!==grip.scale) viewer.zoom(zoom/grip.scale);
    if(turn!==grip.turn) viewer.rotate(turn-grip.turn,"vz");
    grip.scale=zoom;grip.turn=turn;
  },
  drop() { grip=null; },
  cancel() { if(grip?.model===shown) viewer.setView(grip.pose); grip=null; }
};
async function prepareAir(signal) {
  const [camera,handAPI]=await (airParts??=Promise.all([import(input.modules+"/js/marker-camera.js"),import(input.modules+"/js/hand.js")]).catch(error=>{airParts=undefined;throw error;}));
  if(signal.aborted)throw new DOMException("Camera stopped","AbortError");
  if(!airCamera){
    const transaction=handAPI.hand(cameraTool);
    airCamera=camera.handCamera({root:airBar,view:"molecule",active:airLive,
      preview:{button:$("air-mask"),mount:$("air-preview")},
      tracker:[0,1].map(()=>handAPI.trackedHand(transaction,{project:viewPoint,joins:true})),
      detect:(picture,at)=>finder.detectForVideo(picture,at),changed:airUI});
  }
  return camera.localHandDetector(new URL("./vendor/hand-landmarker/",import.meta.url),{numHands:2,signal});
}
airPress.addEventListener("click",async()=>{
  if(airWanted){stopAir();return;}
  if(!shown||!viewer)return;
  const mine=++airEpoch,controller=new AbortController();airController=controller;airWanted=true;stopSpin();airUI("loading");
  let next;
  try{next=await prepareAir(controller.signal);}catch{if(mine===airEpoch&&airWanted)airUI("failed");return;}
  if(mine!==airEpoch||!airLive()){controller.abort();if(mine===airEpoch)stopAir();return;}
  finder=next;
  if(!await airCamera.start()&&mine===airEpoch&&airWanted)airUI("unavailable");
});
for(const name of ["ui-view-loading","ui-chrome-view"])document.addEventListener(name,event=>{
  if(airWanted&&((event.detail?.name&&event.detail.name!=="molecule")||!airLive()))stopAir();
});
document.addEventListener("visibilitychange",()=>{if(document.hidden&&airWanted)stopAir();});
window.addEventListener("pagehide",()=>{if(airWanted)stopAir();});
// Ordinary native 3Dmol pointer/touch remains the owner when the person touches the view.
view.addEventListener("pointerdown",()=>{if(airWanted)stopAir();},{capture:true});
view.addEventListener("keydown",event=>{
  if(!viewer||!shown)return;
  const actions={ArrowLeft:()=>viewer.rotate(-12,"vy"),ArrowRight:()=>viewer.rotate(12,"vy"),
    ArrowUp:()=>viewer.rotate(-12,"vx"),ArrowDown:()=>viewer.rotate(12,"vx"),
    "+":()=>viewer.zoom(1.1),"=":()=>viewer.zoom(1.1),"-":()=>viewer.zoom(1/1.1)};
  if(!Object.hasOwn(actions,event.key))return;const action=actions[event.key];
  event.preventDefault();stopAir();stopSpin();action();
});
airUI("idle");
$("png").addEventListener("click", () => {
  if (!viewer) return;
  const href = viewer.pngURI();
  const link = Object.assign(document.createElement("a"), {href, download: "molecule.png"});
  link.click();
});
fileReady = true;
readPendingFile();   // consume the latest retained selection exactly once after binding
"""
MOLECULE_CSS = ('#molecule-view{position:relative;width:100%;height:min(64vh,480px);min-height:280px;'
                'border:1px solid var(--ui-border,#8888);border-radius:8px;overflow:hidden}'
                '#molecule-view[data-state]{display:grid;place-items:center;box-sizing:border-box;padding:16px;text-align:center;overflow-wrap:anywhere}'
                '#molecule-view[data-state=unavailable]{color:var(--ui-fg);border-style:dashed;font-weight:600}'
                # 📖 before anything is open there is no source to tell: the view stands alone, and low
                '#molecule-view[data-state=idle]{height:280px}#molecule-view[data-state=idle]~[data-molecule-summary]{display:none}'
                '[data-molecule-workspace]:has(>#molecule-view[data-state=idle]){grid-template-columns:minmax(0,1fr)}'
                '#molecule-status:not(.ui-muted){color:var(--ui-fg);font-weight:600}'
                '[data-molecule-workspace]{align-items:start}[data-molecule-workspace]>*{min-width:0}'
                '#molecule-deposited-count,#molecule-measured,#molecule-picked{overflow-wrap:anywhere}'
                '#molecule-panel [data-molecule-report-panel][hidden]{display:none}'
                '@media print{#molecule-panel [data-molecule-report-panel][hidden]{display:block!important}#molecule-report-tabs{display:none!important}}'
                '.molecule-bar input[type=text]{width:8em}.molecule-bar .ui-input{flex:0 1 auto}'
                '.molecule-bar :is(.ui-button,input[type=text],select){min-height:48px;box-sizing:border-box}'
                '#molecule-figures{display:grid;gap:8px}#molecule-figures svg{width:100%;height:auto;max-width:640px;color:inherit}'
                '#molecule-figures rect.point{cursor:pointer}'
                '#molecule-candidate-list,#molecule-other-contact-list{overflow-wrap:anywhere}' 
                '#molecule-official-links{display:flex;flex-wrap:wrap;gap:8px 16px}'
                '#molecule-deposited-list{overflow-wrap:anywhere}'
                '#molecule-deposited-list li{margin-block:8px;padding-block:4px;border-block-end:1px solid var(--ui-border,#8888)}'
                '#molecule-deposited-list pre{white-space:pre-wrap;overflow-wrap:anywhere}'
                '.molecule-deposited-summary{font-weight:600;margin-block:2px}'
                '.molecule-deposited-field{display:flex;flex-wrap:wrap;gap:4px 12px;margin-block:2px}'
                '.molecule-deposited-field code{overflow-wrap:anywhere;min-width:0}'
                '#molecule-element-bar{display:flex;height:12px;border:1px solid var(--ui-border,#888);border-radius:6px;overflow:hidden}'
                '#molecule-element-bar span{flex-basis:0;min-width:0}'
                '#molecule-elements{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:4px 12px}'
                '#molecule-elements li{display:flex;align-items:center;gap:8px;min-width:0}'
                '#molecule-elements li span:last-child{margin-inline-start:auto;font-variant-numeric:tabular-nums}'
                '.molecule-swatch{width:14px;height:14px;flex:none;border:1px solid #888;border-radius:50%}')


def molecule_python_sources(root: Path = ROOT) -> dict[str, str]:
    """Bundle only canonical providers, including MAKIMONO from the pinned PSWB package."""
    files = {'dragowing.py': 'vendor/dragowing/dragowing.py',
             'dragolib/static_svg.py': 'vendor/dragowing/dragolib/static_svg.py',
             **{f'ssislib/{name}': f'vendor/ssislib/{name}' for name in ('__init__.py', 'result_summary.py', 'centroid.py', 'structure_tools.py')}}
    return {**makimono_room_source(),
            **{name: (root / path).read_text(encoding='utf-8') for name, path in files.items()}}


def molecule_panel(ui) -> dict[str, str]:
    """⚛️ Open a structure (or fetch one by PDB ID from RCSB) and turn its atoms with 3Dmol; the file stays on the device.
    📏 SSIS counts its contact distances in the page (Pyodide) and DRAgoWing draws them: the panel and tools/molecule/python.json."""
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import theme as psw_theme
    from pswlib import chrome as psw_chrome, page as psw_page, controls as psw_controls
    entry = load_module('makimono_browser_entry', 'vendor/browser_entry.py').entry_module
    data = molecule_data()
    words = {name: html.escape(text, quote=True) for name, text in data["words"].items()}
    words["report_tabs"] = psw_controls.artifact_tabs_html(label=data["words"]["report_tabs"], rail_id="molecule-report-rail", wrap_layout=True)
    words.update(title=html.escape(data["title"], quote=False), accept=','.join('.' + extension for extension in MOLECULE_FORMATS),
                 **{name: _rich().abbr_marked(data["words"][name], data["abbr"]) for name in ('fetch', 'status')})
    # 📚 the PDB IDs to try, in the pull-down at the page's top (the one 📝 📄 🪄 use): picking one fetches it as ⬇️ does
    rich = _rich()
    manuscript = rich.read('docs/site.md#molecule')
    layout = rich.app_layout(manuscript, 'molecule', 'workspace')
    design = rich.app_design(ui, manuscript, 'molecule', layout['workspace'], movable=(),
                             variables=('--ui-molecule-gap',))
    words['design_root'], words['design_chooser'] = design['root'], design['chooser']
    for name in ('measure', 'composition_title', 'sources_title'):
        words[name + '_attrs'] = psw_theme.design_label_attrs(data["words"][name])
    library = rich.app_data(manuscript, 'molecule')['library']
    words['picker'] = rich.library_picker(ui, [('', '🔎 PDB ID'), *((row['case'], f"🧬 {row['case']}") for row in library)],
                                          id='molecule-case', library=library)
    # 🔰 the default PDB ID waits in the box: one ⬇️ fetches it from RCSB (no download before the press)
    words['default_id'] = html.escape(str(library[0]['case']), quote=True)
    body = ('<main id="molecule-panel" class="ui-page"{design_root}><h1>{title}</h1>{picker}{design_chooser}<div class="ui-studio-row molecule-bar">'
            '<label class="ui-button">{open}<input type="file" id="molecule-file" data-chrome-io="{structure}" hidden accept="{accept}"></label>'
            '<button type="button" class="ui-button" id="molecule-open">{open}</button>'
            '<input type="text" class="ui-input" id="molecule-id" value="{default_id}" maxlength="4" translate="no" autocomplete="off" autocapitalize="characters" spellcheck="false" enterkeyhint="search" placeholder="🔎 1CRN" aria-label="PDB ID">'
                        '<button type="button" class="ui-button" id="molecule-fetch">{fetch}</button>'
            '<select class="ui-input" id="molecule-style" aria-label="{style}"><option value="ballstick">{ballstick}</option>'   # 🍡 first: atoms without bonds still show
            '<option value="stick">{stick}</option><option value="sphere">{sphere}</option><option value="line">{line}</option></select>'
            '<select class="ui-input" id="molecule-color" aria-label="{color}"><option value="element">{element}</option><option value="chain">{chain}</option></select>'
            '<button type="button" class="ui-button" id="molecule-spin" aria-pressed="false" aria-label="{spin}">🔄</button>'
            '<button type="button" class="ui-button" id="molecule-png" data-chrome-io="📷 PNG">📷 PNG</button>'
            '<button type="button" class="ui-button" id="molecule-measure" disabled{measure_attrs}>{measure}</button>'
            '<button type="button" class="ui-button" id="molecule-links" aria-pressed="false" disabled'
            ' aria-label="{links}">🔗</button></div><div id="molecule-air" class="ui-studio-row" role="group" aria-label="{air_start}">'
            '<button type="button" class="ui-button" id="molecule-air-press" aria-pressed="false" disabled>{air_start}</button><button type="button" class="ui-button" id="molecule-air-mask" aria-pressed="true" disabled>{air_mask}</button><output id="molecule-air-out" aria-live="polite">{air_note}</output><div id="molecule-air-preview" role="group" aria-label="{air_preview}" hidden></div></div>'
            '<p id="molecule-status" class="ui-muted" role="status">{status}</p>'
            '<div class="ui-grid" data-molecule-workspace data-ui-design-workspace><div data-ui-design-region="viewer" data-ui-design-live id="molecule-view" data-state="idle" tabindex="0" role="img" aria-label="{view}">{preview_idle}</div>'
            '<section data-molecule-summary data-ui-design-region="summary" data-ui-design-live aria-label="{summary}">'
            '<div id="molecule-report-tabs">{report_tabs}</div><div data-molecule-report-panel="source">'
            '<section id="molecule-composition" aria-label="{composition}" hidden><h2{composition_title_attrs}>{composition_title}</h2>'
            '<p id="molecule-element-total" class="ui-muted"></p>'
            '<div id="molecule-element-bar" aria-hidden="true"></div><ul id="molecule-elements"></ul>'
            '<p class="ui-muted">{composition_note}</p>'
            '<p id="molecule-source-elements" class="ui-muted" role="status"></p></section>'
            '<section aria-label="{sources}"><h2{sources_title_attrs}>{sources_title}</h2>'
            '<p id="molecule-official-source" role="status">{no_source}</p>'
            '<nav id="molecule-official-links" aria-label="{rcsb}"></nav>'
            '<details id="molecule-deposited" hidden><summary id="molecule-deposited-count">{deposited}</summary>'
            '<p class="ui-muted">{deposited_note}</p>'
            '<ol id="molecule-deposited-list" aria-label="{deposited_list}"></ol></details>'
            '<p class="ui-muted">{sources_note}</p></section></div>'
            '<section aria-label="{measure}" data-molecule-report-panel="measure" hidden><p id="molecule-measured" class="ui-muted" role="status"></p>'
            '<p id="molecule-picked" class="ui-muted" role="status"></p>'
            '<div id="molecule-figures"></div>'
            '<details id="molecule-relationships" hidden><summary id="molecule-relationship-count">{relationships}</summary>'
            '<p class="ui-muted">{relationships_note}</p>'
            '<section aria-label="{kinds}"><h3 id="molecule-candidate-count">{candidates}</h3>'
            '<p class="ui-muted">{candidates_note}</p>'
            '<ol id="molecule-candidate-list"></ol><h3 id="molecule-other-contact-count">{others}</h3>'
            '<ol id="molecule-other-contact-list"></ol></section></details></section></section></div>'
            '<noscript><p>{noscript}</p></noscript></main>').format_map(words)
    rooms = rich.room_bundles(molecule_python_sources(), 'tools/molecule/python.json')   # 📦 DRAgoWing is the bundle 📝 loads too
    source = entry('./vendor/3dmol.mjs', MOLECULE_SCRIPT + rich.document_design_js(design, 'molecule-panel'), data={
        'formats': MOLECULE_FORMATS, 'labels': data["labels"], 'words': data["words"], 'measured': ['pdb', 'cif'], 'pyodide': _chat().RUNTIME['pyodide'],
        'sources': ['./' + posixpath.relpath(path, 'tools') for path in rooms], 'modules': shipped_modules()})   # 🧰 from tools/
    page = psw_page.render_document(title=data["title"],
                              trusted_html=body + psw_chrome.chrome_rows_script({"settings": design["settings"]}) + _psw_shared.module_script(source),
                              css=psw_sources.bundled_css() + psw_sources.css_source("artifact-tabs.css") + MOLECULE_CSS + rich.LIBRARY_PICKER_CSS + design["css"] +
                              '[data-ui-design-scope=molecule][data-ui-design=study] [data-molecule-workspace]{grid-template-columns:minmax(0,1fr);gap:var(--ui-molecule-gap)}')
    return {'tools/#molecule': page, **rich.room_files(rooms)}


def pages_urls(root: Path = ROOT) -> dict[str, str]:
    """Repository name → its GitHub Pages root, from api/repos.json (generated from GitHub's ``has_pages``)."""
    path = root / 'api/repos.json'
    repos = json.loads(path.read_text(encoding='utf-8'))['repos'] if path.is_file() else []
    return {repo['name']: repo['pages'] for repo in repos if repo.get('pages') and not repo.get('archived')}


# ── 🎬 動画・GIF工房 and 🎥 the moving samples: both draw with PySaiyanWeBoo's gif.js (window.UiGif) ──────────────────────────
SAMPLES = 'media/pages/'          # 🎥 one moving sample per repository's Pages, recorded at deploy time (not kept in git)
def recorded_samples(output: Path) -> frozenset[str]:
    """The lower-case names whose 🎥 sample is under ``output`` (the front page shows only those): a repository's name, or
    ``tools/<id>`` for a 🧰 Tools card."""
    folder = Path(output) / SAMPLES
    return frozenset(path.relative_to(folder).as_posix().removesuffix('.gif') for path in folder.rglob('*.gif'))


# 🎞 Public guide demonstrations, not generated screenshots or CI evidence.
GUIDE_DEMO_SOURCES = 'docs/guide-demos.jsonl'
GUIDE_DEMO_DIR = 'media/guide-demos'
GUIDE_DEMO_RECEIPT = GUIDE_DEMO_DIR + '/manifest.jsonl'
GUIDE_DEMO_MAX = 8 * 1024 * 1024


def _guide_gifs(spec):
    """Read only the public GIF tab of the immutable guide, in its original order."""
    def images(value):
        if isinstance(value, dict):
            if value.get('type') == 'image' and str(value.get('src', '')).endswith('.gif'):
                yield value
            for item in value.values():
                yield from images(item)
        elif isinstance(value, list):
            for item in value:
                yield from images(item)
    tabs = [tab for block in spec['blocks'] if block.get('type') == 'tabs' and block.get('id') == 'guide'
            for tab in block['tabs'] if tab['label'] == '🎞 GIF デモ']
    if len(tabs) != 1:
        raise ValueError('expected exactly one public GIF tab')
    return list(images(tabs[0]['blocks']))


def _demo_gif(data):
    return (len(data) >= 13 and data[:6] in (b'GIF87a', b'GIF89a')
            and int.from_bytes(data[6:8], 'little') > 0 and int.from_bytes(data[8:10], 'little') > 0)


def record_guide_demos(output: Path, root: Path = ROOT, *, fetch=None, local_only=False) -> list[str]:
    """Publish transferred original GIFs from Portfolio's single media directory.
    Only source registrations not yet transferred use the pinned QueRyu fetch.
    A damaged local original fails closed; never fall back to an older copy.
    """
    validate_output(output, root)
    sources = [json.loads(line) for line in (root / GUIDE_DEMO_SOURCES).read_text(encoding='utf-8').splitlines() if line.strip()]
    active = pages_urls(root)
    if fetch is None:
        fetcher = None
        def fetch(url, limit, media_type):
            nonlocal fetcher
            if fetcher is None:
                queryu = load_module('guide_demo_queryu', root / 'vendor/queryu.py')
                # ⏱ Pinned commits on raw.githubusercontent.com: no 3 s pause between files (51 GIFs were 2.5 min of waiting).
                fetcher = queryu.PoliteFetcher(None, wait=0)
            return fetcher.get_bytes(url, url, 'guide-demos', max_bytes=limit, media_type=media_type)
    target = output / GUIDE_DEMO_RECEIPT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    rows, lines, seen = [], [], set()
    for source in sources:
        name, revision = source['repository'], source['revision']
        stored = source.get('stored')
        try:
            if (name not in active or not re.fullmatch(r'[A-Za-z0-9_.-]+', name)
                    or name in ('.', '..') or not re.fullmatch(r'[0-9a-f]{40}', revision) or name.lower() in seen):
                raise ValueError('invalid, inactive or repeated source')
            seen.add(name.lower())
            if stored is None:
                if local_only:
                    continue
                base = f'https://raw.githubusercontent.com/myon-bioinformatics/{name}/{revision}/'
                # 📜 the guide's TOON original at the pinned commit, through Ironmate's parse_toon
                spec = toon.parse_toon(fetch(base + 'docs/guide.page.toon', 2 * 1024 * 1024, 'text/plain').decode('utf-8'))
                images = _guide_gifs(spec)
                entries = []
                for image in images:
                    published = image['src'].removeprefix('./')
                    prefix = source['published_prefix']
                    if not published.startswith(prefix):
                        raise ValueError('unmapped guide asset')
                    path = source['source_prefix'] + published[len(prefix):]
                    entries.append({'source': path, 'label': str(image.get('alt') or Path(path).stem)[:300]})
            else:
                entries = stored
            if len(entries) != source['count'] or not 1 <= len(entries) <= 64:
                raise ValueError('registered GIF count differs from source')
            ready = []
            for i, entry in enumerate(entries, 1):
                path = entry['source']
                if (not re.fullmatch(r'[A-Za-z0-9_./-]+\.gif', path)
                        or any(part in ('', '.', '..') for part in path.split('/'))):
                    raise ValueError('unsafe GIF source')
                relative = f'{GUIDE_DEMO_DIR}/{name.lower()}/{i:02d}.gif'
                if stored is None:
                    data = fetch(base + quote(path, safe='/'), GUIDE_DEMO_MAX, 'image/gif')
                else:
                    file = root.resolve() / relative
                    if (not file.is_file() or file.resolve() != file
                            or file.stat().st_size != entry['bytes'] or entry['bytes'] > GUIDE_DEMO_MAX):
                        raise ValueError('missing or wrong-sized stored GIF')
                    data = file.read_bytes()
                    git_blob = hashlib.sha1(f'blob {len(data)}\0'.encode() + data, usedforsecurity=False).hexdigest()
                    if git_blob != entry['blob_sha']:
                        raise ValueError('stored GIF differs from original Git blob')
                if len(data) > GUIDE_DEMO_MAX or not _demo_gif(data):
                    raise ValueError('invalid GIF')
                row = {'repository': name, 'revision': revision, 'source': path,
                       'label': str(entry['label'])[:300], 'file': relative,
                       'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                if stored is not None:
                    row['blob_sha'] = entry['blob_sha']
                ready.append((row, data))
            for row, data in ready:
                file = output / row['file']
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
                poster = (root.resolve() / row['file']).with_suffix('.png')
                if poster.is_file() and poster.resolve() != file.with_suffix('.png').resolve():
                    shutil.copyfile(poster, file.with_suffix('.png'))   # 🖼️ first frame, for prefers-reduced-motion (#866)
            rows.extend(row for row, _ in ready)
            lines.append(f'🎞 {name}: {len(ready)} original GIFs @ {revision[:7]}')
        except Exception as exc:
            if stored is not None:
                raise ValueError(f'{name}: local guide demo integrity failed: {exc}') from exc
            lines.append(f'⏸ {name} guide GIFs: {type(exc).__name__}: {str(exc)[:120]}')
    # This directory is reserved for published guide GIFs. Retire stale generated
    # files (not any source, README or CI evidence) when a registration changes.
    kept = {row['file'] for row in rows}
    for file in target.parent.glob('*/*.gif'):
        relative = file.relative_to(output).as_posix()
        if (not file.parent.is_symlink() and re.fullmatch(r'media/guide-demos/[a-z0-9_.-]+/[0-9]{2}\.gif', relative)
                and relative not in kept):
            file.unlink()
    target.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows), encoding='utf-8')
    return lines


def recorded_guide_demos(output: Path) -> list[dict]:
    """Read the publication receipt and reject missing or changed local assets."""
    receipt = output / GUIDE_DEMO_RECEIPT
    if not receipt.is_file():
        return []
    rows = [json.loads(line) for line in receipt.read_text(encoding='utf-8').splitlines() if line.strip()]
    seen = set()
    for row in rows:
        relative = row['file']
        if (not re.fullmatch(r'media/guide-demos/[a-z0-9_.-]+/[0-9]{2}\.gif', relative)
                or '..' in relative.split('/') or relative in seen
                or relative.split('/')[2] != row['repository'].lower()):
            raise ValueError('invalid guide demo receipt path')
        seen.add(relative)
        file = output / relative
        if not file.is_file() or file.stat().st_size != row['bytes'] or row['bytes'] > GUIDE_DEMO_MAX:
            raise ValueError('missing or wrong-sized guide demo')
        data = file.read_bytes()
        if not _demo_gif(data) or hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError('changed guide demo')
    return rows


def tools_samples() -> dict[str, tuple[list[str], str]]:
    """🧰 ``tools/<id>`` → (entry links and internal sample routes, card title): what ``--record-samples`` records."""
    front = _front_module()
    return {f'tools/{card["id"]}': ([urljoin(front._site_url, href) for href in
                                    [*(href for _, href in card['links']), *card.get('sample_routes', ())]],
                                   card['title']) for card in front.PORTAL}


def shipped_modules() -> str:
    """🔗 ``module_base`` for a 🧰 panel (a part of tools/index.html): the shipped modules (ASSETS under ASSET_BASE), as seen from the
    screen, so a runbook or a lab imports them instead of carrying its own copy (PySaiyanWeBoo's page_document / component_parts)."""
    return './' + posixpath.relpath(ASSET_BASE.rstrip('/'), posixpath.dirname(SHELL_PAGE))


def sample_stand_in(title: str) -> str:
    """🖼 What a 🧰 Tools card's picture shows when its page could not be recorded: the page's name and ⏳, in the site's look,
    so the cards stay alike (``record_samples(stand_ins=…)``)."""
    from pswlib import page as psw_page
    return psw_page.page_document({'schema': 'pswb-page/1', 'title': title, 'theme': 'github-like', 'blocks': [
        {'type': 'heading', 'text': '🎥 ⏳', 'level': 2}, {'type': 'text', 'text': _site()['not_recorded'], 'muted': True}]})


def record_samples(output: Path, pages: dict[str, str | list[str]], *, viewport=(392, 704), size=(240, 432), max_bytes=300_000,
                   browser=None, captions: dict[str, str] | None = None, stand_ins: dict[str, str] | None = None,
                   taps: dict[str, str] | None = None, workers=2) -> list[str]:
    """🎥 Open each page in Chromium at phone size, keep the top and one screen further down, and write a two-frame GIF
    per name as ``output/media/pages/<name>.gif`` with gif.js (a name may hold a folder: ``tools/motion``). A name with several
    pages (a list: a card's relatives) keeps the top of each instead, a frame per page. The caption is
    ``captions[name]``, else ``🌐 name``. Best effort: one line per name (🎥 / ⏸). A name in ``stand_ins`` (name → HTML) whose
    page cannot be opened gets that HTML as its picture instead (⏸ … 🖼), so it is never left without one. ``taps[name]``: what
    to tap first on a page that opens with a choice (a selector; the first one shown), so the picture is the page behind it.
    ``browser``: a launched Playwright browser to use (a caller already inside Playwright); otherwise Chromium is started.
    Tools card previews select the existing light GitHub-like theme in the isolated recording context; the live page's
    default and other repositories' samples are unchanged. Independent cards use at most two browser workers by default,
    each owning its Playwright instance and encoder. Summaries retain input order; an injected browser and colliding
    output names stay serial.
    """
    from pswlib import gif as psw_gif
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError("sample workers must be between 1 and 4")
    if browser is None:
        items = list(pages.items())
        count = min(workers, len(items))
        if count > 1 and len({name.lower() for name in pages}) == len(items):
            def batch(group):
                # Never share a synchronous Playwright object between threads.
                try:
                    return record_samples(output, dict(group), viewport=viewport, size=size,
                                          max_bytes=max_bytes, captions=captions, stand_ins=stand_ins,
                                          taps=taps, workers=1)
                except Exception as exc:
                    return [f'⏸ {name}: {type(exc).__name__}' for name, _ in group]

            groups = [items[i::count] for i in range(count)]
            with ThreadPoolExecutor(max_workers=count) as pool:
                batches = list(pool.map(batch, groups))
            by_name = {name: line for group, lines in zip(groups, batches, strict=True)
                       for (name, _), line in zip(group, lines, strict=True)}
            return [by_name[name] for name, _ in items]
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            chromium = playwright.chromium.launch()
            try:
                return record_samples(output, pages, viewport=viewport, size=size, max_bytes=max_bytes, browser=chromium, captions=captions,
                                      stand_ins=stand_ins, taps=taps)
            finally:
                chromium.close()
    import base64
    folder = Path(output) / SAMPLES
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    mobile = dict(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=True, has_touch=True)
    site_context, encoder_context = browser.new_context(**mobile), browser.new_context()
    tool_context = None
    try:
        repo_site, encoder = site_context.new_page(), encoder_context.new_page()
        # GitHub Pages projects can share the same origin. Keep the showcase's
        # theme preference separate from repository captures even if interleaved.
        if any(name.startswith('tools/') for name in pages):
            # Seed PSWB's existing saved theme before navigation. A tool can
            # open a dock or focus its editor immediately (notably chat), so
            # clicking the settings disclosure changes the very view we record.
            origins = sorted({f'{parts.scheme}://{parts.netloc}'
                              for name, urls in pages.items() if name.startswith('tools/')
                              for url in ([urls] if isinstance(urls, str) else urls)
                              if (parts := urlsplit(url)).scheme in ('http', 'https') and parts.netloc})
            tool_context = browser.new_context(**mobile, storage_state={
                'cookies': [], 'origins': [
                    {'origin': origin, 'localStorage': [{'name': 'pswb-theme', 'value': 'github-like'}]}
                    for origin in origins]})
            tool_site = tool_context.new_page()
        else:
            tool_site = repo_site
        encoder.set_content(psw_gif.gif_recorder_document())
        def save(name: str, frames: list[bytes]) -> int:
            encoder.evaluate('o => { window.rec = new UiGif.Recorder(o); }', {'width': size[0], 'height': size[1], 'caption': 24})
            encoder.evaluate('items => rec.add(items)', [{'png': base64.b64encode(png).decode('ascii'), 'caption': (captions or {}).get(name, f'🌐 {name}'),
                                                         'ok': True, 'delay': 1500} for png in frames])
            gif = base64.b64decode(encoder.evaluate('o => rec.encodeBase64(o)', {'maxBytes': max_bytes})['gif'])
            (folder / f'{name.lower()}.gif').parent.mkdir(parents=True, exist_ok=True)
            (folder / f'{name.lower()}.gif').write_bytes(gif)
            return len(gif) // 1024

        def top(name: str, url: str) -> bytes:
            site.goto('about:blank')                       # 🧰 tools/#motion then tools/#maps: the same page under another # answers nothing, so start afresh
            response = site.goto(url, wait_until='load', timeout=30_000)
            if response is None or response.status >= 400:
                raise RuntimeError(f'HTTP {response.status if response else "no response"}')
            site.wait_for_timeout(800)
            if name.startswith('tools/'):
                # The real header must have applied its saved theme. Do not
                # count an early/default view or recolor screenshot pixels.
                site.locator('body[data-ui-theme="github-like"]').wait_for(state='attached', timeout=5000)
            if name in (taps or {}) and (choice := site.locator(taps[name]).locator('visible=true')).count():
                choice.first.tap()                         # 🙂 a world asks for an avatar first: the picture is the place, not the question
                site.wait_for_timeout(500)
            return site.screenshot()

        for name, urls in pages.items():
            site = tool_site if name.startswith('tools/') else repo_site
            try:
                frames = [top(name, url) for url in ([urls] if isinstance(urls, str) else urls)]
                if len(frames) == 1:
                    site.evaluate('h => window.scrollBy(0, h)', viewport[1])
                    site.wait_for_timeout(500)
                    if (lower := site.screenshot()) != frames[0]:
                        frames.append(lower)
                lines.append(f'🎥 {name}: {len(frames)} frames · {save(name, frames)} KiB')
            except Exception as exc:                       # one Pages failing keeps the rest (and the deploy) going
                lines.append(f'⏸ {name}: {type(exc).__name__}: {str(exc).splitlines()[0][:120] if str(exc) else ""}')
                if name in (stand_ins or {}):
                    try:
                        site.set_content(stand_ins[name])
                        lines[-1] += f' · 🖼 {save(name, [site.screenshot()])} KiB'
                    except Exception:                      # no picture then: the card keeps its links in words
                        pass
    finally:
        if tool_context is not None:
            tool_context.close()
        site_context.close()
        encoder_context.close()
    return lines


# ── 🔗 GitHub reads shared by the recordings below ──
OWNER = 'myon-bioinformatics'


def _ls_remote(repository: str) -> str:
    from cli_args import ls_remote
    commit = ls_remote(repository)
    if commit is None:
        raise OSError(f'could not resolve HEAD for {repository}')
    return commit


def _raw(repository: str, commit: str, path: str) -> bytes | None:
    import urllib.error
    import urllib.request
    from cli_args import github_links
    url = github_links(repository, ref=commit, path=path)['raw']
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise


# ── 💬 横断チャット: scripts/chat.py in Pyodide with the pinned markdown.py · ascii_artist.py · cli_args.py (pages group);
# what it knows of the other repositories is recorded at deploy time (media/chat/, not kept in git) ──
CHAT = 'media/chat/'
_CHAT_SLOT = '💬chat-slot'
CHAT_CSS = ('.ui-step [data-chat-say]{margin-top:8px}'
            '.ui-steps.ui-shelf-row{display:flex;align-items:flex-start}.ui-steps.ui-shelf-row>.ui-step{flex:0 0 min(92%,400px);scroll-snap-align:start}'
            '.ui-steps.ui-shelf-row:focus-visible{outline:2px solid var(--ui-accent);outline-offset:2px}'
            # 💬 on its own page the chat is the wide column, and the page beside it the narrow one
            '@media(min-width:1200px){body:has(>#chat[data-ui-view]:not([hidden])){--chat-page:min(960px,60vw)}'
            'body:has(>#chat[data-ui-view]:not([hidden])) .ui-chrome [data-menu=chat] .ui-world-panel{width:var(--chat-page);height:min(960px,calc(100dvh - 160px))}'
            'body:has(.ui-chrome [data-menu=chat][open])>#chat[data-ui-view]:not([hidden]){margin-inline-end:calc(var(--chat-page) + 88px)}'
            'body:has(>#chat[data-ui-view]:not([hidden])) #tools-chat-sheet [data-ui-design-scope="chat"] #tools-chat-log{max-height:none}}')    # 📇 the index's "💬 送る"; the chat itself is PySaiyanWeBoo's (chat.css)
# 💬 the page's part of the chat: the bubbles, Enter, chips and 😀 reactions are PySaiyanWeBoo's chat component (chat.js, pswbChat);
# here are only the bot (chat.py in Pyodide), 🤖 /ask (wllama) and the index's buttons
MODEL_IMPORT = 'import {createLocalModel} from "./vendor/pswb/js/local-model.js";'

CHAT_JS = ('import {pythonRoom} from "./vendor/pswb/js/async-task.js"; ' + MODEL_IMPORT + '\n') + r"""const $ = (s) => document.querySelector(s);
const cfg = JSON.parse($("#chat-config").textContent);
const words = cfg.words, word = (name, values) => words[name].replace(/[{](\w+)[}]/g, (_, key) => values[key]);   // 💬 docs/site.md's 💬 command page's script_ words
// 💬 The chat is the header's (PySaiyanWeBoo's chrome, a tool of kind chat): it opens beside whichever tool is in view, and stays open.
const talk = $(".ui-chrome [data-menu=chat]"), [chat] = pswbChat.bindChat(talk);
// 🌐 What the chat says of itself (🔥 the offer, ⏳ 🐍 loading) follows the chrome's language where the manuscript has a word for it
// (name_en; Japanese has none, other languages read English); its answers stay Japanese (#627). both(): the word per language,
// for PySaiyanWeBoo's data-texts (#761).
const lang = () => talk.closest("[lang]")?.lang || "ja";
const both = (name) => ({ja: words[name], en: words[name + "_en"] ?? words[name]}), say = (name) => both(name)[lang() === "ja" ? "ja" : "en"];   // (as data-texts picks)
// 🐍 The shared PSWB room owns the worker, its source bundle, and teardown; this page owns status and command wiring.
let booting, ready = false, generation = 0;
const here = path => new URL(path, location.href).href;
const room = pythonRoom({
  runtime: cfg.runtime.pyodide, sources: cfg.sources, module: "chat",
  setup: ["configure_url", here(cfg.index), here(cfg.base)], onLost: failed
});
function failed(error) {
  generation++; ready = false; delete document.documentElement.dataset.chatReady;
  status({python: word("script_python_failed", {error: error?.message ?? error}), word: undefined, busy: false});
  chat.ready(); // a later submission may initialise a fresh worker; never replay a failed command
}
const python = async (name, args = [], kwargs) => {
  await boot();
  return room.call(name, args, kwargs);
};
// Both discovery views use this same lazy Python room, including a deferred PDF view.
const discoveryVersions = new WeakMap(), discoveryPending = new Set();
const discoveryVersion = form => discoveryVersions.get(form) ?? 0;
const discoveryClear = form => {
  discoveryVersions.set(form, discoveryVersion(form) + 1);
  discoveryPending.delete(form);
  form.removeAttribute("aria-busy");
  form.querySelector("[data-discovery-results]").replaceChildren();
  form.querySelector("[data-discovery-status]").textContent = "";
};
const discoveryFormOf = event => event.target.closest?.("form[data-portfolio-discovery]");
for (const eventName of ["input", "change"]) document.addEventListener(eventName, event => {
  const form = discoveryFormOf(event);
  if (form) discoveryClear(form);
});
addEventListener("hashchange", () => {
  // Preserve completed searches in their own view, but never show a late result after leaving.
  for (const form of discoveryPending) discoveryClear(form);
});
document.addEventListener("submit", async event => {
  const discoveryForm = discoveryFormOf(event);
  if (!discoveryForm) return;
  event.preventDefault();
  const query = discoveryForm.elements.namedItem("query"), kind = discoveryForm.elements.namedItem("kind"),
        topic = discoveryForm.elements.namedItem("topic"), resultList = discoveryForm.querySelector("[data-discovery-results]"),
        resultStatus = discoveryForm.querySelector("[data-discovery-status]");
  const pdf = discoveryForm.hasAttribute("data-discovery-pdf");
  const local = (ja, en) => lang() === "ja" ? ja : en;
  const route = href => href.startsWith("https://myon-bioinformatics.github.io/tools/#") ? "#" + href.split("#")[1] : href;
  discoveryClear(discoveryForm);
  const text = query.value.trim(), token = discoveryVersion(discoveryForm);
  const current = () => discoveryForm.isConnected && token === discoveryVersion(discoveryForm);
  if (!text) {resultStatus.textContent = local("検索語を入力してください。","Enter search terms.");return;}
  discoveryPending.add(discoveryForm);
  discoveryForm.setAttribute("aria-busy","true");
  resultStatus.textContent = local("検索中…","Searching…");
  try {
    const scope = pdf && !topic.value.startsWith("PdfSource:") ? "Tool:pdf-studio" : topic.value;
    const answer = JSON.parse(await python("navigation_search_json", [text], {kind:pdf ? "form" : kind.value,topic:scope}));
    if (!current()) return;
    if (!answer.available || (pdf && !answer.pdf_available)) {
      resultStatus.textContent = pdf
        ? local("PDF参照索引を取得できませんでした。","The PDF reference index is unavailable.")
        : local("索引を取得できませんでした。","The discovery index is unavailable.");
      return;
    }
    // Scope choices arrive from explicit graph parents, not inferred relations.
    const selected = topic.value, topics = pdf ? answer.topics.filter(row => row.id.startsWith("PdfSource:")) : answer.topics;
    topic.replaceChildren(topic.options[0], ...topics.map(row => new Option(row.label, row.id)));
    topic.value = selected;
    for (const row of answer.rows) {
      const item = document.createElement("li"), anchor = document.createElement("a"), reason = document.createElement("small");
      anchor.href = route(row.href); anchor.textContent = row.label;
      const match = row.match_scope === "label" ? local("名称のキーワード一致","Label keyword match")
        : row.match_scope === "metadata" ? local("記録のキーワード一致","Metadata keyword match") : local("ベクトル候補","Vector candidate");
      reason.textContent = match + (row.vector_score === null ? "" : " · " + row.vector_score.toFixed(3))
        + (row.reference_only ? local(" · 参考資料（提出可否未確認）"," · Reference only (submission not verified)") : "");
      item.dataset.discoveryMatch = row.match_scope;
      item.append(anchor, document.createTextNode(" "), reason);
      // Reference-only rows link to the pinned Aoi record, not the raw PDF.
      if (row.workshop && !pdf) {
        const workshop = document.createElement("a");
        workshop.href = route(row.workshop); workshop.textContent = local("申請・PDF工房","Applications & PDF workshop");
        item.append(document.createTextNode(" · "), workshop);
      }
      resultList.append(item);
    }
    resultStatus.textContent = (answer.rows.length
      ? local("候補 ", "Candidates: ") + answer.rows.length : local("候補なし","No candidates"))
      + (answer.pdf_available ? "" : local("（PDF参照の取得記録なし）"," (PDF references unavailable)"));
  } catch (_) {
    if (current()) resultStatus.textContent = local("検索を完了できませんでした。","Search could not complete.");
  } finally {
    if (token === discoveryVersion(discoveryForm)) {
      discoveryPending.delete(discoveryForm); discoveryForm.removeAttribute("aria-busy");
    }
  }
});

const {lite: liteUrl, ...normalRuntime} = cfg.runtime;
const generateAnswer=createLocalModel(normalRuntime,{leanGb:3});   // 🧠 lean: half the context, compact prompts and no tool schemas
let nliJudge, judgeLoading, unknownJudgeReady = false, judgeWarming = false, liteAnswer, liteWorking = false, liteWarmReady = false;
const lightweight = () => {
 if (!liteUrl) throw new Error("🧠 メモリ未観測: 軽量モデルが指定されていません");
 return liteAnswer ??= createLocalModel({wllama:normalRuntime.wllama,model:liteUrl,lite:liteUrl},{nCtx:1024});
};
const liteMissing = (error) => /軽量モデルが指定されていません/.test(String(error?.message ?? error));
// The NLI worker is a separate slot; never hold both GGUFs if a memory hint changes between uses.
async function releaseLiteSlot(){
 if (liteAnswer) {await liteAnswer.unload(); liteWarmReady = false;}
}

// /ask uses NLI unless explicitly disabled. The same prefix is stripped in chat.py.
const ASK = /^\s*\/ask(?:\s+(--nli|--no-nli|--lite))?(?=\s|$)/i;
const unknownMemory = () => generateAnswer.plan().gb === undefined;
const judgeFits = () => (generateAnswer.plan().gb ?? 0) >= 1 || (unknownMemory() && unknownJudgeReady);
const unavailableJudge = () => words.script_nli_unavailable + (unknownMemory() ? words.script_nli_try : "");
async function getJudge(){
 if (!nliJudge) {
   const epoch = generation;
   judgeLoading ??= import(new URL(cfg.nli, location.href).href).then(({createNliJudge}) => {
     if (epoch !== generation) throw new DOMException("Chat closed", "AbortError");
     return nliJudge = createNliJudge();
   }).finally(() => {judgeLoading = undefined;});
   await judgeLoading;
 }
 return nliJudge;
}
async function judgeAsk(text,reply){
 const {question, hypotheses} = JSON.parse(await python("ask_nli_hypotheses",[text]));
 if (!hypotheses) return {failed:true};
 if (!Object.keys(hypotheses).length) return {skipped:true};
 if (!judgeFits()) return {failed:true};
 const epoch = generation;
 const closed = () => epoch !== generation || !room.ready;
 const label = words.script_nli_loading;
 reply.text(label);status({model:label,gauge:{}});
 try {
   const judge = await getJudge();
   if (closed()) throw new DOMException("Chat closed", "AbortError");
   const scores = await judge.score(question,hypotheses);
   if (closed()) throw new DOMException("Chat closed", "AbortError");
   return {scores:JSON.stringify(scores)};
 } catch (error) {
   if (closed()) throw error;
   return {failed:true};
 } finally {
   status({model:""});
 }
}
// An explicit premise and proposition are a classification task, not an open-world fact check.
const proposition = text => text.match(/^[ \t]*(?:前提|premise)[ \t]*[:：][ \t]*([^\r\n]+)\r?\n(?:[ \t]*\r?\n)*[ \t]*(?:命題|hypothesis)[ \t]*[:：][ \t]*([^\r\n]+)$/i);
const labeledProposition = text => /^(?:前提|premise|命題|hypothesis)[ \t]*[:：]/i.test(text);
async function judgeVerdict(pair,reply){
 // Safari does not expose a usable memory estimate; consent can be renewed after a Qwen trial or judge failure.
 if (liteWorking || judgeWarming) {reply.text(words.script_lite_wait);return;}
 const trial = unknownMemory() && !unknownJudgeReady;
 if (!judgeFits() && !trial) {reply.text(unavailableJudge());return;}
 if (trial && !globalThis.confirm(words.script_warm_unknown)) {reply.text(unavailableJudge());return;}
 const epoch = generation, label = words.script_nli_loading;
 reply.text(label);status({model:label,gauge:{}});
 try {
   if (trial) await generateAnswer.unload();
   if (epoch !== generation || !room.ready) throw new DOMException("Chat closed","AbortError");
   const judge = await getJudge();
   const scores = await judge.classify(pair[1].trim(), pair[2].trim());
   if (epoch !== generation || !room.ready) throw new DOMException("Chat closed","AbortError");
   const labels = ["entailment","contradiction","neutral"], values = labels.map(key => scores[key]);
   if (!values.every(v => Number.isFinite(v) && v >= 0 && v <= 1) || Math.abs(values.reduce((a,b)=>a+b,0)-1)>1e-6)
     throw new Error("Invalid NLI scores");
   if (trial) unknownJudgeReady = true;
   const verdict = scores.entailment >= .8 ? "yes" : scores.contradiction >= .8 ? "no" : "unknown";
   // Presentation marker on the actual reply node; no new score or copy of the verdict.
   reply.node.dataset.chatVerdict = verdict;
   reply.text(word("script_nli_verdict", {verdict:words["script_nli_"+verdict], ...Object.fromEntries(labels.map(key=>[key,scores[key].toFixed(3)]))}));
 } catch (error) {
   if (epoch !== generation || !room.ready) throw error;
   if (unknownMemory()) { unknownJudgeReady = false; nliJudge?.close(); nliJudge = undefined; }
   reply.text(words.script_nli_verdict_failed);
 } finally {status({model:""});}
}
// Explicit trial only. The existing provider owns lazy load, deadline, context and teardown.
async function askLite(text,question,reply){
 if (!question || new TextEncoder().encode(question).length > 256) {reply.text(words.script_lite_short);return;}
 const gb = generateAnswer.plan().gb;
 if (gb !== undefined && gb < 1) {reply.text(words.script_lite_blocked);return;}
 if (judgeWarming || liteWorking) {reply.text(words.script_lite_wait);return;}
 const keepWarm = unknownMemory() && liteWarmReady;
 // Only an observed normal-fit device or an explicitly warmed unknown-memory pair may retain the NLI slot.
 const keepJudge = keepWarm || gb >= 3;
 if (!keepWarm && !globalThis.confirm(word("script_lite_consent", {judge:words[keepJudge?"script_lite_keep_judge":"script_lite_release_judge"]}))) {reply.text(words.script_lite_cancel + words.script_ask_fallback);return;}
 liteWorking = true;
 if (!keepJudge) { unknownJudgeReady = false; nliJudge?.close(); nliJudge = undefined; }
 const epoch = generation, closed = () => epoch !== generation || !room.ready;
 const requireLive = () => { if (closed()) throw new DOMException("Chat closed","AbortError"); };
 let trialModel, released = false;
 try {
   // Never hold the two GGUFs. The existing judge can remain in its separate slot on a normal-fit device.
   await generateAnswer.unload(); requireLive();
   const messages = JSON.parse(await python("ask_messages",[text],{lite:true})); requireLive();
   trialModel = lightweight();
   const {output,tokens,seconds,llm} = await trialModel(messages,(s,gauge)=>{
     if (closed()) return;
     reply.text(s); if (gauge || said.model) status({model:gauge?s:"",gauge});},64,null);
   requireLive();
   const receipt = {lite:true,threads:llm.isMultithread()?navigator.hardwareConcurrency:1,webgpu:llm.isSupportWebGPU()};
   if (!keepWarm) {await trialModel.unload(); liteWarmReady = false; released = true; requireLive();}
   const answer = await python("ask_html",[output,tokens,seconds],receipt);
   requireLive(); if (keepWarm) released = true; return answer;
 } finally {
   if (!closed()) status({model:"",gauge:undefined});
   try { if (trialModel && (!released || closed())) {liteWarmReady = false; await trialModel.unload();} } finally { liteWorking = false; }
 }
}
// 💬 #844: /ask before any warm-up still fetches the model, so say why ⏳ lasts and point at 🔥 温める.
let modelPrepared = false;
const coldAskNoted = () => modelPrepared || readWarm() === "ready";
function noteColdAsk(reply){
  if (coldAskNoted() || talk.querySelector("[data-chat-cold-ask]")) return;
  const offerShown = !!talk.querySelector("[data-chat-warm]");
  const note = chat.bubble("bot", {text: say("script_ask_cold") + (offerShown ? "" : " " + say("script_ask_cold_later"))});
  note.dataset.chatColdAsk = "";
  reply.node.before(note);
}
async function ask(text,reply){
 if (judgeWarming) {reply.text(words.script_lite_wait);return;}
 const [head, flag] = ASK.exec(text), useNli = flag?.toLowerCase() !== "--no-nli", question = text.slice(head.length).trim();
 if (!flag && /SI\s*基本単位/i.test(question)) {
  const exact = await python("ask_unit_reference", [text]);
  if (exact) return exact;
 }
 noteColdAsk(reply);
 if (flag?.toLowerCase() === "--lite") return askLite(text,question,reply);
 const pair = useNli && proposition(question);
 if (pair && pair[1].trim() && pair[2].trim()) return judgeVerdict(pair,reply);   // no llama import, load or generation
 if (useNli && labeledProposition(question)) {reply.text(words.script_nli_format);return;}
 // Unobserved memory is not measured shortage. The existing, consent-bound lightweight llama.cpp path serves ordinary short questions too.
 const plan = generateAnswer.plan();   // 🧠 check the load plan before judgeAsk: NLI (~107 MB) must not download when no answer model can load
 if (!plan.model && unknownMemory()) {
  if (!liteUrl) {reply.text(words.script_ask_no_lite + words.script_ask_fallback);return;}
  return askLite(text,question,reply);
 }
 if(!plan.model){reply.text(words.script_ask_unavailable + words.script_ask_fallback + (useNli ? judgeFits() ? words.script_nli_only : unavailableJudge() : "") + (unknownMemory() ? words.script_lite_hint : ""));return;}
 // A memory estimate is a load plan, not a reason to reject a short question.
 const compact = plan.n_ctx < 2048;
 if (liteWarmReady) await releaseLiteSlot();
 const nli = !compact && useNli && question ? await judgeAsk(text,reply) : {};
 const messages=JSON.parse(await python("ask_messages",[text],{place:place(),compact,...(nli.scores ? {nli_scores:nli.scores} : {})}));    // ⚖️ Jev picks the 🔌 MCP tools the model may call
 const tools=compact ? null : {list:JSON.parse(await python("ask_tools")),call:async(name,args)=>{
   reply.text(`🔧 /${name} …`);status({request:"script_tool_running",model:"",gauge:undefined});
   try {return JSON.parse(await python("ask_call",[name,args]));}
   finally {status({request:"script_generation_running"});}
 }};
 status({request:"script_generation_running"});
 const {output,tokens,seconds,llm}=await generateAnswer(messages,(s,gauge)=>{reply.text(s);   // 🤖 while the model loads, the status line and its gauge say how far too
   if(gauge||said.model)status({model:gauge?s:"",gauge})},compact ? 128 : 256,tools).finally(()=>{if(said.model)status({model:""})});
 status({request:"script_answer_running"});
 return python("ask_html",[output,tokens,seconds],
     {threads:llm.isMultithread()?navigator.hardwareConcurrency:1,webgpu:llm.isSupportWebGPU(),nli_failed:!!nli.failed,nli_skipped:!!nli.skipped,compact});
}
// 📍 what is open beside the chat goes with each message: the view's name and what it says of itself (the home list's), 🗒️'s sections
const place = () => { const view = globalThis.uiViews && document.getElementById(uiViews.current || "home");   // (a page with no views: the page itself)
  return JSON.stringify({name: view?.id, title: view ? view.dataset.title : document.title,
    about: view ? JSON.parse(view.dataset.about || "[]") : [$('meta[name="description"]')?.content].filter(Boolean),
    sections: [...document.querySelectorAll(".ui-chrome .ui-world-spots [data-here] a[data-head]")].map((a) => [a.textContent, a.getAttribute("href")])}); };
// Reuse PSWB's status/progress for the actual lifetime of a reply, even when every model is already warm.
chat.respond = async (text, reply) => {
  status({request:ASK.test(text) ? "script_answer_running" : "script_command_running"});
  try {return await (ASK.test(text) ? ask(text, reply) : python("reply_html",[text],{place:place()}));}
  catch (error) {
    if (ASK.test(text) && liteMissing(error)) {reply.text(words.script_ask_no_lite + words.script_ask_fallback);return;}
    throw error;
  }
  finally {status({request:undefined});}
};
// ⏳ The status line (its first sign shows on 💬 itself): 🐍 as it starts (busy: a gauge with no number, how far is not known), and while
// 🤖 the model loads, how far that is (a gauge with its numbers). Busy is a flag, never read back from the words (#650).
const line = talk.querySelector("[data-chat-status]");
const said = {python: line.textContent, busy: false, model: "", gauge: undefined, word: undefined, request: undefined};   // word: the python line's name, said again on 🌐
const status = (part) => { Object.assign(said, part);
  // A measured model gauge takes precedence over the indeterminate request, never a made-up percentage.
  const request = said.request ? say(said.request) : "";
  const model = said.model && (said.gauge || !request);
  chat.status(model ? said.model : said.busy ? said.python : request || said.python,
      model ? said.gauge : said.busy || request ? {} : undefined);
  line.lang = /[\u3040-\u30ff\u3400-\u9fff]/.test(line.textContent) ? "ja" : lang(); };
const sayPython = (name, part) => status({python: say(name), word: name, ...part});
words.script_asleep ??= line.textContent;   // 💤 the page wrote it in Japanese (page_asleep); another language has its own word (_en)
sayPython("script_asleep");
document.addEventListener("ui-lang", () => { if (said.word) sayPython(said.word); else if (said.request) status({}); });
const box = talk.querySelector("[data-chat-input]");
// The single manuscript drives all examples, including /ask's options; selection never sends or warms a model.
const picker = talk.querySelector("[data-chat-command-picker]");
const command = picker.querySelector("#chat-command-choice"), example = picker.querySelector("#chat-command-example");
const details = picker.querySelector("[data-chat-command-detail]");
const choose = () => {
  const entry = cfg.commands[command.value];
  details.textContent = "/" + command.value + (entry.args ? " " + entry.args : "") + " — " + entry.does;
  example.replaceChildren(...entry.examples.map((text, i) => new Option(text.split("\n")[0], String(i))));
};
command.addEventListener("change", choose);
picker.querySelector("[data-chat-command-insert]").addEventListener("click", () => {
  const selection = cfg.commands[command.value].examples[Number(example.value)];
  if (selection === undefined || (box.value.trim() && box.value !== selection && !confirm(say("script_command_replace")))) return;
  box.value = selection; box.dispatchEvent(new Event("input", {bubbles:true})); box.focus();
});
choose();

// A hand near 💬 (or the chat opening) may start the Python worker, never the model runtime or weights.
const ahead = () => { if (!generateAnswer.frugal()) boot().catch(() => {}); };
for (const type of ["pointerover", "focusin", "touchstart"]) document.addEventListener(type, (event) => {
  if (event.target.closest?.('[data-menu=chat]>summary,a[href$="#chat"],a[href$="#' + chat.box.id + '"]')) ahead(); }, {passive: true});
// 🔥 The first download is explicit (hundreds of MB); later chat openings prepare the same model pair automatically.
// Unknown-memory devices use only the bounded Qwen model; known devices below 3 GiB keep the judge-only offer.
// The pending marker prevents a crash/reload loop on Safari. No auto-start at page idle, on hover, or with data saver.
const frugal = generateAnswer.frugal(), uncertain = unknownMemory(), dual = uncertain || (generateAnswer.plan().gb ?? 0) >= 3;
const offer = both(uncertain ? "script_warm_both_unknown" : dual ? "script_warm" : "script_warm_judge_only"), slow = both("script_warm_frugal");
const privacy = both("script_warm_privacy"), next = both("script_warm_next");
// 💬 #844: the first bubble stays short; the privacy and next-time notes live in 🧰 機能・オプション.
const offerText = {ja:offer.ja+(frugal?slow.ja:""), en:offer.en+(frugal?slow.en:"")};
const warmKey = "portfolio-warm-v1:"+JSON.stringify([uncertain?"lite":dual?"full":"judge",cfg.runtime.wllama,uncertain?liteUrl:normalRuntime.model,new URL(cfg.nli,location.href).pathname]);
const readWarm = () => {try{return localStorage.getItem(warmKey)}catch{return null}};
const saveWarm = state => {try{if(state)localStorage.setItem(warmKey,state);else localStorage.removeItem(warmKey)}catch{}};
// 🔘 🔥 先に温める is a switch under the header's 🔘 button (the site's row "warm"): this page says what is in effect
// (ui-chrome-switch: consent and a finished first load decide it, not the press alone) and hears a press (ui-chrome-action).
let warmOn = false;
const autoWarmSwitch = {get checked(){return warmOn}, set checked(on){warmOn = !!on;
  document.dispatchEvent(new CustomEvent("ui-chrome-switch",{detail:{key:"warm",value:warmOn?"on":"off"}}))}};
// 🔔 The bell says how the warm-up stands (doing, done, failed): one fixed label, no model name or address.
const warmOperation = Object.assign(document.createElement("span"),{id:"chat-warm-operation"});
const tellWarm = state => {Object.assign(warmOperation.dataset,{uiOperation:"🔥 先に温める",uiOperationEn:"🔥 Warm up ahead",uiOperationState:state});
  document.dispatchEvent(new CustomEvent("ui-operation",{detail:warmOperation}))};
const refreshWarmLabels = () => {
  picker.querySelector("[data-chat-model-privacy]").textContent = say("script_warm_privacy");
};
refreshWarmLabels(); document.addEventListener("ui-lang", refreshWarmLabels);
let autoStarted = false;
autoWarmSwitch.checked = readWarm() === "ready";
const warmBusy = () => liteWorking || judgeWarming || chat.busy;
const deferWarm = () => {
  // A busy attempt must not present a saved opt-in or suppress a later idle attempt.
  const saved = readWarm();
  autoWarmSwitch.checked = saved === "ready" || (saved === "pending" && judgeWarming);
  chat.bubble("bot",{text:say("script_warm_busy")});
};
async function runWarm(){
    if (warmBusy()) {deferWarm();return;}
    autoStarted = true;
    judgeWarming = true;
    autoWarmSwitch.checked = true;
    saveWarm("pending");
    tellWarm("doing");
    let succeeded = false;
    const epoch = generation, trial = uncertain && unknownMemory();
    const live = () => epoch === generation;
    let judgeReady = false, warmingModel;
    try {
      if (!judgeFits() && !trial) {status({model:words.script_nli_unavailable,gauge:undefined});return;}
      status({model:words.script_nli_loading,gauge:{}});
      await (await getJudge()).warm();
      if (!live()) return;
      judgeReady = true;
      if (trial) unknownJudgeReady = true; // consent plus successful warm; never an inferred memory estimate
      // Recheck the memory plan. Do not start the normal GGUF on an unobserved device.
      const plan = generateAnswer.plan();
      if ((trial && (plan.gb === undefined || plan.gb >= 1)) || (dual && plan.gb >= 3 && plan.model)) {
        if (trial) await generateAnswer.unload();
        else if (liteWarmReady) await releaseLiteSlot();
        if (!live()) return;
        warmingModel = trial ? lightweight() : generateAnswer;
        const messages = JSON.parse(await python("ask_messages",["/ask"],{lite:trial,trace:false}));
        if (!live()) return;
        await warmingModel.warm(messages,(s,gauge)=>{if(live())status({model:s,gauge})});
        if (!live()) {await warmingModel.unload();return;}
        if (trial) liteWarmReady = true;
        status({model:"",python:said.python+" · 🔥 ⚖️ 🤖",gauge:undefined});
        succeeded = true; modelPrepared = true;
      } else {status({model:"",python:said.python+" · 🔥 ⚖️",gauge:undefined});succeeded = true;}
    } catch (error) {
      if (warmingModel) {liteWarmReady = false; try {await warmingModel.unload();} catch {}}
      if (!live()) return;
      if (!judgeReady) {unknownJudgeReady = false; nliJudge?.close(); nliJudge = undefined;}
      status({model:"⚠️ "+(judgeReady?"🤖 ":"⚖️ ")+(error?.message ?? error),gauge:undefined});
    } finally {
      judgeWarming = false;
      if (!live()) return; // a crashed/interrupted first load leaves "pending" rather than auto-reloading
      tellWarm(succeeded ? "done" : "failed");
      if (succeeded && autoWarmSwitch.checked) saveWarm("ready");
      else {saveWarm(""); autoWarmSwitch.checked = false;}
    }

}
const autoWarmAllowed = () => autoWarmSwitch.checked && readWarm() === "ready" && !generateAnswer.frugal() && (unknownMemory() || generateAnswer.plan().gb >= 1);
const autoWarm = () => {
  if (!talk.open || autoStarted || !autoWarmAllowed() || warmBusy()) return;
  chat.bubble("bot",{text:say("script_warm_auto_note")+say("script_warm_privacy")});
  runWarm();
};
if (!autoWarmAllowed()) chat.warm({ask:offerText,
  ...(uncertain ? {yes: {ja:"🔥 両方温める", en:"🔥 Warm both"}} : {}),
  run:runWarm});
document.addEventListener("ui-chrome-action",event=>{
  if (event.detail?.key !== "warm") return;
  warmOn = event.detail.value === "on";
  if (!autoWarmSwitch.checked) {saveWarm("");return;}
  if (warmBusy()) {deferWarm();return;}
  if (!globalThis.confirm(offerText[lang()==="ja"?"ja":"en"])) {autoWarmSwitch.checked=false;saveWarm("");return;}
  runWarm();
});
const idle = () => (globalThis.requestIdleCallback || setTimeout)(() => { if (globalThis.uiViews?.current === "home") ahead(); });   // the screen's 🏠 only: the front page waits for a hand on 💬
if (document.readyState === "complete") idle(); else addEventListener("load", idle);
const opened = () => { if (talk.open) {boot().catch(() => {});autoWarm();} };
document.addEventListener("ui-chrome-chat", opened);
const inbox = () => { if (ready) for (const text of (globalThis.chatInbox ??= []).splice(0)) chat.say(text); };   // Other panels may hand a message to the shared chat.
addEventListener("chat-inbox", () => { keep(); talk.open = true; opened(); inbox(); });
// The judgment workshop shares this exact MCP room; only the explicitly selected term is sent.
document.addEventListener("ui-workshop-evidence", event => {
  const {term, lang, terms, resolve, reject} = event.detail ?? {};
  if (typeof term !== "string" || typeof resolve !== "function" || typeof reject !== "function") return;
  event.preventDefault();
  python("workshop_evidence", [term, lang], {context_terms: terms}).then(value => resolve(JSON.parse(value)), reject).catch(reject);
});
// 📇 #chat, the index of what it answers, opens the chat beside it; each step there can be sent as it is.
// A chat that #chat opened by itself closes when another view shows (#620: it would cover that view); one shut and opened again,
// talked in, stays open beside whichever tool is in view.
let byIndex = false;
const keep = () => { byIndex = false; };
talk.addEventListener("toggle", () => { if (!talk.open) keep(); });
box.addEventListener("input", keep);
const index = (view) => { if (!talk.open) byIndex = true; talk.open = true;
  for (const step of view.querySelectorAll(".ui-step")) { const said = step.querySelector("pre")?.textContent;
    if (!said || step.querySelector("[data-chat-say]")) continue;   // 💬 nothing to send: no button
    const button = Object.assign(document.createElement("button"), {type: "button", className: "ui-button", textContent: words.script_send});
    button.dataset.chatSay = said;
    step.querySelector(".ui-code")?.after(button); } };
// Close only a chat opened by its own route during a deferred transition.
// PSWB deliberately leaves manually opened chat alone.
document.addEventListener("ui-view-loading", (event) => {
  if (event.detail?.name !== "chat" && byIndex) { byIndex = false; talk.open = false; } });
document.addEventListener("ui-chrome-view", (event) => {
  if (event.detail?.name === "chat") index(event.detail.root);
  else if (byIndex) { byIndex = false; talk.open = false; } });
addEventListener("hashchange", () => { if (!document.documentElement.dataset.uiViewLoading && globalThis.uiViews?.current === "chat") index(document.getElementById("chat")); });
document.addEventListener("click", (event) => {
  const chip = event.target.closest(".ui-step [data-chat-say]");
  if (chip) { keep(); talk.open = true; chat.say(chip.dataset.chatSay); }
});
let started = false;
function boot() {
  if (ready && room.ready) return Promise.resolve();
  if (booting) return booting;
  started = true;
  const epoch = generation;
  ready = false; chat.ready(false); delete document.documentElement.dataset.chatReady;
  sayPython("script_python_loading", {busy: true});
  booting = room.boot().then(({python: version, setup}) => {
    if (epoch !== generation || !room.ready) throw new DOMException("Chat closed", "AbortError");
    status({python: `✅ 🐍 ${version} · ${setup ?? words.index_none}`, word: undefined, busy: false});
    ready = true; chat.ready(); document.documentElement.dataset.chatReady = "true";
    inbox();
  }).catch(error => {
    if (epoch === generation) { room.close(error); failed(error); }
    throw error;
  }).finally(() => { booting = undefined; });
  return booting;
}
addEventListener("pagehide", () => { generation++; ready = false; room.close(); unknownJudgeReady = false; liteWarmReady = false; nliJudge?.close(); nliJudge = undefined; delete document.documentElement.dataset.chatReady; });
addEventListener("pageshow", (event) => { if (event.persisted && started) {autoStarted=false;opened();if(!talk.open)boot().catch(() => {});} });
if (globalThis.uiViews?.current === "chat") index(document.getElementById("chat"));   // the screen opened on #chat, before this script ran
opened();
"""


@functools.lru_cache(maxsize=None)
def _chat() -> ModuleType:
    """💬 scripts/chat.py, loaded once (it imports the pinned markdown, ascii_artist and cli_args)."""
    return load_module('chat', 'scripts/chat.py')


@functools.lru_cache(maxsize=1)
def toon_contracts() -> dict:
    """Build the scoped contract graph from the actual locked providers, not from inferred handbook words.
    Project only its local field neighbourhoods for the chat worker; the full graph need not be shipped."""
    import tomllib
    from importlib.metadata import distribution
    chat, rich = _chat(), _rich()
    packages = tomllib.loads((ROOT / 'uv.lock').read_text(encoding='utf-8'))['package']
    ascii_source = next(p['source']['git'] for p in packages if p['name'] == 'ascii-artist-dev')
    ascii_pin = ascii_source.rsplit('#', 1)[1]
    installed = json.loads(distribution('ascii-artist-dev').read_text('direct_url.json') or '{}')
    if installed.get('vcs_info', {}).get('commit_id') != ascii_pin:
        raise ValueError('ascii_artist contract source must match uv.lock')
    draw = next(row for row in json.loads((ROOT / 'vendor.lock.json').read_text(encoding='utf-8'))['files']
                if row['destination'] == 'vendor/dragowing/dragowing.py')
    if hashlib.sha256((ROOT / draw['destination']).read_bytes()).hexdigest() != draw['sha256']:
        raise ValueError('DRAgoWing contract source must match vendor.lock.json')
    providers = {
        'ascii_artist': {'commit': ascii_pin, 'file': 'ascii_artist.py'},
        'DRAgoWing': {'commit': draw['commit'], 'file': draw['source']},
    }
    graph_api = rich._onto_graphs()
    nodes = [{'id': p, 'type': 'Provider'} for p in providers]
    edges = []
    scopes = []
    def add(provider, scope, required, optional):
        sid = provider + '/' + scope
        if set(required) & set(optional):
            raise ValueError('conflicting contract: ' + sid)
        nodes.append({'id': sid, 'type': 'Component'})
        edges.append({'source': sid, 'relation': 'providedBy', 'target': provider})
        scopes.append(sid)
        for relation, fields in (('required', required), ('optional', optional)):
            for field in fields:
                fid = sid + '/' + field
                nodes.append({'id': fid, 'type': 'Field'})
                edges.append({'source': sid, 'relation': relation, 'target': fid})
    for kind, (required, optional) in chat.aa._MOCK_PART_FIELDS.items():
        add('ascii_artist', 'ui-mock/parts/' + kind, required, optional)
    parent = 'ascii_artist/ui-mock/parts'
    nodes.append({'id': parent, 'type': 'Component'})
    edges.append({'source': parent, 'relation': 'providedBy', 'target': 'ascii_artist'})
    edges.extend({'source': parent, 'relation': 'hasPart', 'target': sid} for sid in scopes)
    for kind, factory in rich._dragowing().FIGURE_KINDS.items():
        parameters = inspect.signature(factory).parameters
        if any(p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in parameters.values()):
            raise ValueError('unbounded function signature: ' + kind)
        add('DRAgoWing', kind, [k for k, v in parameters.items() if v.default is v.empty],
            [k for k, v in parameters.items() if v.default is not v.empty])
    graph = graph_api.build_graph(nodes, edges)
    rows = []
    for scope in scopes:
        fragment = graph_api.slice_graph(graph, scope, depth=1, direction='out',
                                         relations=('providedBy', 'required', 'optional'))
        owner = [e['target'] for e in fragment['edges'] if e['relation'] == 'providedBy']
        if len(owner) != 1:
            raise ValueError('missing or ambiguous provider for ' + scope)
        for edge in fragment['edges']:
            if edge['relation'] in ('required', 'optional'):
                rows.append({'scope': scope, 'field': edge['target'].removeprefix(scope + '/'),
                             'relation': edge['relation'], 'provider': owner[0]})
    return {'providers': providers, 'fields': rows}


def _chat_package_sources(base: Path, name: str, sources: dict[str, str]) -> dict[str, str]:
    """Use the parent's import closure, and reject reached files the isolated room cannot import."""
    parts = name.split('.')
    checked = load_module('fleet_check', 'vendor/fleet_check.py').check_imports(
        base, '/'.join(parts) + '.py', allow=('onto', 'ontolib'))
    reached = {rel: (base / rel).read_text(encoding='utf-8') for rel in checked['modules']}
    # onto/ontolib are the graph_algorithms typed-graph projections: /guide never calls them.
    projections = {'onto.py', 'ontolib/__init__.py', 'ontolib/knowledgegraph.py'}
    missing = sorted(rel for rel, code in reached.items()
                     if not rel.startswith(parts[0] + '/') and rel not in projections and sources.get(rel) != code)
    if missing:
        raise ValueError(f'chat room would lack reached modules: {missing}')
    for row in checked['dynamic']:
        rel, line = row.rsplit(':', 1)
        # guide._exception_class probes dotted exception names and handles unavailable modules.
        # An unreviewed dynamic call is not proof of a complete closure.
        if rel == 'errlib/guide.py' and reached[rel].splitlines()[int(line) - 1].strip() == (
                'return getattr(importlib.import_module(module), attr)'):
            continue
        raise ValueError(f'chat room has unreviewed dynamic import: {row}')
    return {rel: code for rel, code in reached.items() if rel.startswith(parts[0] + '/')}


def chat_sources() -> dict[str, str]:
    """The Python the page writes into Pyodide: chat.py and the pinned modules it imports, by file name (a package's as folder/file:
    only the modules ``chat.MODULES`` names and what they import of their package)."""
    chat = _chat()
    sources = {'chat.py': (ROOT / 'scripts/chat.py').read_text(encoding='utf-8'),
               'discovery.py': (ROOT / 'scripts/discovery.py').read_text(encoding='utf-8'),
               'ontolib/knowledgegraph.py': (ROOT / 'vendor/ontolib/knowledgegraph.py').read_text(encoding='utf-8'),
               'chat.md': chat.manuscript_page(_rich().site_source()),   # 💬 the commands' page, beside chat.py
               'toon-guide.md': chat.toon_guide_text(_rich().site_archive_guide_source()),  # 📗 🗃️ derived from the manuscript the site is made of
               'toon-contracts.toon': toon.dump_toon(toon_contracts()),  # graph-derived provider facts
               'unitcalc.py': (ROOT / 'vendor/unitcalc.py').read_text(encoding='utf-8'),  # shared unit room, no duplicate delivery
               **_rich().toon_sources()}   # 📜 Ironmate's parse_toon and the pinned codec the manuscript is read with
    for name in chat.MODULES:
        if '.' not in name:
            sources[f'{name}.py'] = Path(importlib.util.find_spec(name).origin).read_text(encoding='utf-8')
    # OTL owns the strict reader's source-room closure as well as its installed wheel.
    # Keep those provider paths (room_bundles aliases identical bytes to the shared codec).
    from tautolib import embedded_sources
    for name, source in embedded_sources().items():
        if name in sources and sources[name] != source:
            raise ValueError(f'conflicting chat provider source: {name}')
        sources[name] = source
    for name in chat.MODULES:
        if '.' in name:   # 📦 each package after the explicitly shipped single-file modules are known
            origin = Path(importlib.util.find_spec(name).origin)
            base = origin.parents[len(name.split('.')) - 1]
            sources.update(_chat_package_sources(base, name, sources))
    return sources


@functools.cache
def chat_rooms() -> dict[str, dict[str, str]]:
    """📦 ``chat_sources()`` as the bundles the chat's room loads: the ones other rooms load too, then ``CHAT_SOURCES``."""
    return _rich().room_bundles(chat_sources(), CHAT_SOURCES)


def chat_books() -> list[dict]:
    """📇 The index as a runbook (records, search and state filter, as in olnm's guide): one book per kind of tool, one
    step per example; the expected reply is the bot's own where it needs nothing recorded at deploy time. Each command names its
    book in the manuscript (``book``, one of ``page_books``, in the manuscript's order); a book no command names holds the typos."""
    import markdown as md
    chat = _chat()
    words = chat.WORDS
    groups = [(label, [name for name, command in chat.COMMANDS.items() if command.book == label])
              for label in words['page_books'].split('、')]   # (a runbook holds 1..8 books)
    # argparse's error text varies by Python release, so ⌨️ (typo) says what it does; the live chat still shows its suggestions.
    recorded = {name.removeprefix('page_expect_'): text for name, text in words.items() if name.startswith('page_expect_')}
    books = []
    for label, names in groups:
        examples = [(name, example) for name in names for example in chat.COMMANDS[name].examples] or [('typo', t) for t in chat.TYPOS]
        steps = []
        for i, (name, example) in enumerate(examples):
            # 📝 the reply as it reads once rendered (no raw #, ** or backticks): the board shows text, not Markdown (#809)
            expect = md.markdown_to_plain_text(recorded.get(name) or chat.respond(example, index={})).strip()
            steps.append({'id': f'{name}-{i}', 'title': f'{chat.COMMANDS[name].icon if name in chat.COMMANDS else "⌨️"} {example.splitlines()[0][:60]}',
                          'command': example, 'expect': expect if len(expect) <= 1000 else expect[:999] + '…'})
        books.append({'label': label, 'runbook': {'key': f'portfolio/chat/{names[0] if names else "typo"}', 'steps': steps}})
    return books


def chat_document(ui) -> str:
    """💬 One chat view: conversation and command index."""
    from pswlib import page as psw_page
    words = _chat().WORDS
    page = psw_page.page_document({'schema': 'pswb-page/1', 'title': f"💬 {words['page_label']}", 'description': words['page_description'],
                             'blocks': [{'type': 'text', 'text': _CHAT_SLOT},
                                        {'type': 'runbook', 'id': 'chat-index', 'choice': words['page_index'], 'books': chat_books()}]}, module_base=shipped_modules())
    said = lambda name: html.escape(words[name], quote=False)
    body = (f'<p><a class="ui-button" href="#tools-chat">{said("page_open")}</a>{said("page_open_note")}</p>'
            f'<noscript><p>{said("page_noscript")}</p></noscript>')
    slot = f'<p>{_CHAT_SLOT}</p>'
    if page.count(slot) != 1:
        raise ValueError('chat page has no single slot')
    # ↔️ a book's examples stand in one sideways strip (PSWB's ``ui-shelf-row``, a labelled tab stop) instead of a tall column
    page = page.replace('<div class="ui-steps" ', f'<div class="ui-steps ui-shelf-row" role="group" tabindex="0" aria-label="{said("page_index")}（↔️ 横に送れます）" ')
    # 🧾 the examples one by one with their records are a fold: the page is the chat's, and 🗃️ the examples page lists what can be typed
    start, end = page.index('<div class="ui-runbook"'), page.index('</main>')
    page = (page[:start] + f'<details class="ui-panel" data-chat-record><summary>{said("page_record")}</summary>' + page[start:end] + '</details>' + page[end:])
    return page.replace(slot, body, 1).replace('</head>', f'<style>{CHAT_CSS}</style></head>', 1)


def chat_tool() -> dict:
    """💬 Shared PSWB chat: only quick help/current-screen chips; every command and option is in the picker."""
    commands, words = _chat().COMMANDS, _chat().WORDS
    return {'💬': {'label': words['page_label'], 'label_en': 'Chat', 'slot': 'side', 'chat': {
        'placeholder': '質問か、/help でコマンド一覧', 'ready': False, 'status': words['page_asleep'],
        'chips': [(f'{c.icon} ' + re.match(r'/\S+(?:\s+--\S+)*', example)[0], example)
                  for c in commands.values() if c.chip for example in c.examples]}}}


def chat_command_options(ui) -> str:
    """Reuse native PSWB selects, drawing command/option examples from the same TOON as /help and the runbook."""
    from pswlib import forms as psw_forms
    from pswlib import theme as psw_theme
    commands, words = _chat().COMMANDS, _chat().WORDS
    choices = tuple((name, f"{entry.book} · {entry.icon} /{name}") for name, entry in commands.items())
    examples = tuple((str(i), text.splitlines()[0]) for i, text in enumerate(commands["ask"].examples))
    return (f'<details data-chat-command-picker><summary{psw_theme.design_label_attrs(words["page_command_picker"])}>{html.escape(words["page_command_picker"])}</summary>'
            + psw_forms.select(choices, id="chat-command-choice", label=words["page_command_choice"], selected="ask")
            + '<p class="ui-muted" data-chat-command-detail></p>'
            + psw_forms.select(examples, id="chat-command-example", label=words["page_command_example"])
            + f'<button type="button" class="ui-button" data-chat-command-insert>{html.escape(words["page_command_insert"])}</button>'
            + f'<p class="ui-muted" data-chat-model-privacy>{html.escape(words["script_warm_privacy"])}</p></details>')


def chat_script(ui, page: str, path: str = 'tools/index.html') -> str:
    """💬 What answers in the header's chat, on both pages of the site (``path``: the screen, or ``index.html``): where 🐍 chat.py, its
    index, shared Python room and the browser model factory are from there, and CHAT_JS."""
    from pswlib import shared as _psw_shared
    from pswlib import page as psw_page
    at = lambda target: posixpath.relpath(target, posixpath.dirname(path) or '.')
    config = {'runtime': _chat().RUNTIME, 'index': at(CHAT + 'index.json'), 'base': at(CHAT) + '/', 'sources': [at(room) for room in chat_rooms()],
              'nli': at(ASSET_BASE + 'js/nli-judge.js'),
              'commands': {name: {'args': entry.args, 'does': entry.does, 'examples': entry.examples}
                           for name, entry in _chat().COMMANDS.items()},
              'words': {name: text for name, text in _chat().WORDS.items() if name.startswith('script_') or name == 'index_none'}}
    data = _psw_shared.script_json(config)
    wide = ('@media not all and (max-width:960px){.ui-chrome [data-menu=chat] .ui-world-panel{width:min(560px,calc(100vw - 88px))}}'   # 📐 room for a table or a diagram
            # 🪟 side by side on a wide screen (#627): the open chat keeps its column (its width + the 72px rail + 16px), the view or main the rest
            '@media (min-width:1200px){body:has(.ui-chrome [data-menu=chat][open])>:is([data-ui-view],main){margin-inline-end:calc(min(560px,100vw - 88px) + 88px)}'
            'body:has(.ui-chrome [data-menu=chat][open])>:is([data-ui-view],main) :is(.ui-page,.tool-manuscript,.container){margin-inline-end:auto}'
            'body:has(.ui-chrome [data-menu=chat][open])>[data-ui-view]>:is(.ui-view-frame,main:not(.ui-page)){width:100%}}')
    script = CHAT_JS
    for module in ('js/async-task.js', 'js/local-model.js'):
        marker = f'"./vendor/pswb/{module}"'    # CHAT_JS starts from the Tools page
        if script.count(marker) != 1:
            raise ValueError(f'the chat script must import {module} exactly once')
        script = script.replace(marker, f'"./{at(ASSET_BASE + module)}"', 1)
    for mark in ('data-chat-log>', 'data-chat-status>'):   # 🌐 what the chat says is Japanese, also on the English front page (#627)
        if page.count(mark) != 1:
            raise ValueError(f'the chat must hold {mark[:-1]} exactly once')
        page = page.replace(mark, mark[:-1] + ' lang="ja">', 1)
    marker = '<form class="ui-chat-form" data-chat-form>'
    if page.count(marker) != 1:
        raise ValueError("chat has no single composer")
    page = page.replace(marker, chat_command_options(ui) + marker, 1)
    # The shared chat stays mounted while answering. Only its fixed layout and static summary label
    # follow this one native preset selector (available even in the modal chat at narrow widths).
    rich = _rich()
    manuscript = rich.read("docs/site.md#chat")
    layout = rich.app_layout(manuscript, "chat", "workspace")
    # PSWB emits these fixed DOM regions in this order; never accept a layout that would
    # require reparenting the running chat's log, composer or status.
    if layout["workspace"] != ["log", "chips", "commands", "composer", "status"]:
        raise ValueError("chat design must preserve the provider's region order")
    design = rich.app_design(ui, manuscript, "chat", layout["workspace"], movable=(),
                             variables=("--ui-chat-gap", "--ui-chat-log-extra", "--ui-chat-card-min", "--ui-chat-card-gap"))
    chat_markup = re.findall(r'<section class="ui-chat" id="tools-chat" data-ui-chat[^>]*>.*?</section>', page, re.S)
    if len(chat_markup) != 1:
        raise ValueError("chat design needs one shared chat")
    box = chat_markup[0].replace('data-ui-chat ', 'data-ui-chat data-ui-design-workspace ', 1)
    for old, region in (('data-chat-log ', "log"), ('data-chat-chips>', "chips"),
                        ('data-chat-command-picker>', "commands"), ('data-chat-form>', "composer")):
        if box.count(old) != 1:
            raise ValueError(f"chat design needs one {region} region")
        tail = old[-1]
        box = box.replace(old, old[:-1] + f' data-ui-design-region="{region}" data-ui-design-live' + tail, 1)
    # chat.status() puts its progress bar immediately after the status line. Keep both in
    # one fixed region so inserting the gauge cannot invalidate the shared preset binder.
    box, count = re.subn(r'(<p class="ui-muted" role="status" data-chat-status[^>]*>.*?</p>)(</section>)',
                         r'<div data-ui-design-region="status" data-ui-design-live>\1</div>\2', box, flags=re.S)
    if count != 1:
        raise ValueError("chat design needs one status region")
    page = page.replace(chat_markup[0], '<div id="chat-design-workspace"' + design["root"] + '>'
                        + design["chooser"] + box + '</div>', 1)
    binding = rich.document_design_js(design, "chat-design-workspace")
    binding = binding.replace("import('./vendor/pswb/js/records.js')",
                              f"import({json.dumps('./' + at(ASSET_BASE + 'js/records.js'))})", 1)
    script = binding + "\n" + script
    wide += ('[data-chat-command-picker] select{display:block;max-width:100%;min-width:0;width:100%;margin-block:4px}'
             # 📇 an expected reply is the bot's text: its lines kept and its columns (a /table, a /box) lined up in monospace (#809)
             '.ui-step[id^="steps-portfolio-chat-"]>.ui-facts>dd:first-of-type{white-space:pre-wrap;overflow-x:auto;'
             'font-family:var(--ui-font-mono,monospace);max-block-size:160px;overflow-y:auto}'
             '[data-ui-design-scope="chat"]{display:grid;gap:var(--ui-chat-gap,8px);min-width:0}'
             '[data-ui-design-scope="chat"] .ui-chat{gap:var(--ui-chat-gap,8px)}'
             '[data-ui-design-scope="chat"] .ui-chat-log{height:calc(48vh + var(--ui-chat-log-extra,0px));gap:var(--ui-chat-gap,8px)}'
             # 💬 #844: in the chat sheet only the message log scrolls, so the chips, the input and 📤 stay in view
             # however tall the 🔥 offer or the conversation is. The 画面デザイン row stays one compact line.
             '#tools-chat-sheet .ui-sheet-body{min-height:0;overflow:hidden}'
             '#tools-chat-sheet #chat-design-workspace{display:flex;flex-direction:column;flex:1 1 auto;align-self:stretch;min-height:0;max-height:100%;overflow:hidden}'
             '#tools-chat-sheet #chat-design-workspace>[data-ui-design-local]{flex:none;display:flex;align-items:center;gap:8px;min-width:0}'
             '#tools-chat-sheet #chat-design-workspace>[data-ui-design-local]>label{flex:none;margin:0}'
             '#tools-chat-sheet #chat-design-choice{flex:1 1 auto;min-width:0;min-height:36px;padding-block:2px}'
             '#tools-chat-sheet #chat-design-workspace>#tools-chat{flex:1 1 auto;min-height:0;overflow:hidden}'
             '#tools-chat-sheet #tools-chat>[data-ui-design-region]:not([data-ui-design-region=log]){flex:none}'
             '#tools-chat-sheet #tools-chat>details[data-ui-design-region=commands][open]{flex:0 1 auto;min-height:0;overflow:auto}'
             '#tools-chat-sheet [data-ui-design-scope="chat"] #tools-chat-log{flex:1 1 0;height:auto;min-height:min(7rem,30%);max-height:calc(48vh + var(--ui-chat-log-extra,0px))}'
             # Ordinary conversation and reading keep the same content flow; investigation projects the
             # very same semantic nodes as cards. No reparenting or automatic disclosure changes.
             '[data-ui-design-scope="chat"] :is([data-chat-result],[data-chat-part]){display:contents}'
             '[data-ui-design="investigation"][data-ui-design-scope="chat"] .ui-chat-bot:has([data-chat-result]){align-self:stretch;max-width:100%}'
             '[data-ui-design="investigation"][data-ui-design-scope="chat"] [data-chat-result]{display:grid;'
             'grid-template-columns:repeat(auto-fit,minmax(min(100%,var(--ui-chat-card-min,192px)),1fr));gap:var(--ui-chat-card-gap,8px)}'
             '[data-ui-design="investigation"][data-ui-design-scope="chat"] [data-chat-part]{display:block;min-width:0;'
             'overflow-wrap:anywhere;border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:8px}'
             '[data-ui-design="investigation"][data-ui-design-scope="chat"] [data-chat-part="receipt"]{grid-column:1/-1;border:0;padding:0}'
             '[data-ui-design="investigation"][data-ui-design-scope="chat"] [data-chat-part]>:first-child{margin-block-start:0}'
             '[data-ui-design="investigation"][data-ui-design-scope="chat"] [data-chat-part]>:last-child{margin-block-end:0}'
             '[data-ui-design="investigation"][data-ui-design-scope="chat"] .ui-chat-msg[data-chat-verdict]{align-self:stretch;'
             'max-width:100%;border-inline-start:3px solid var(--ui-accent)}')
    wide += design["css"]
    page = psw_page.add_part(page, {'html': f'<script type="application/json" id="chat-config">{data}</script>', 'css': wide, 'js': script})
    return _chat_sheet_title_not_first_heading(page)


_CHAT_SHEET_TITLE = re.compile(r'<h2 class="ui-sheet-title" id="tools-chat-sheet-title">(.*?)</h2>', re.S)


def _chat_sheet_title_not_first_heading(page: str) -> str:
    """💬 The closed chat sheet sits in the chrome before ``<main>``, so its ``<h2>`` was the document's first heading (#830).
    PySaiyanWeBoo's chrome binds ``[data-menu=chat] dialog`` and lays the open sheet out as a descendant of that menu, so the
    dialog stays there. The closed title keeps its id and heading role without being an ``h1``/``h2`` in document order."""
    if page.count('id="tools-chat-sheet-title"') != 1 or not _CHAT_SHEET_TITLE.search(page):
        raise ValueError('the shared chat sheet needs one tools-chat-sheet-title heading')
    return _CHAT_SHEET_TITLE.sub(
        r'<p class="ui-sheet-title" id="tools-chat-sheet-title" role="heading" aria-level="2">\1</p>', page, count=1)


CHAT_SOURCES = 'tools/chat/sources.json'   # 🐍 chat_sources(), beside it: the page fetches them when the chat opens


def chat_panel(ui) -> dict[str, bytes | str]:
    """💬 The chat's panel (``chat_document``) and 🐍 the sources it fetches when it opens."""
    return {'tools/#chat': chat_document(ui), **_rich().room_files(chat_rooms())}
def _tree(repository: str, commit: str) -> tuple[list[tuple[str, int]], bool]:
    """Use gh_identity's verified full-tree inventory at the exact commit."""
    import gh_identity
    with gh_identity.operation(timeout=30, max_pages=2, max_items=100_000, max_bytes=32_000_000):
        data = gh_identity.tree(repository, ref=commit, depth=None, bulk=True, transport='urllib')
    if (data.get('repository') != repository or data.get('commit_sha') != commit
            or type(data.get('truncated')) is not bool
            or data.get('complete') is not (not data['truncated'])):
        raise ValueError('unverified tree identity')
    blobs = [(item['path'], item.get('size', 0)) for item in data['entries'] if item['type'] == 'blob']
    return blobs, data['truncated']


def record_error_guide(folder: Path, commit: str, *, raw=_raw) -> dict:
    """♻️ Extract one checked CCCC asset at the observed commit, with CCCC's own CLI.

    Don't vendor another decoder or embed the 6 MiB store in the page: only the
    hash-checked JSON asset is published. Missing evidence is not a valid guide.
    """
    with tempfile.TemporaryDirectory() as temp:
        checkout = Path(temp)
        for path in ('cccc.py', 'store.jsonl'):
            data = raw(f'{OWNER}/CaChereCyCle', commit, path)
            if not isinstance(data, bytes) or len(data) > (8 << 20):
                raise ValueError(f'CCCC {path} is unavailable or oversized')
            (checkout / path).write_bytes(data)
        target = checkout / 'error-guide.json'
        subprocess.run([sys.executable, '-S', str(checkout / 'cccc.py'),
                        '--store', str(checkout / 'store.jsonl'), 'get',
                        'Err-o-RoadRunner.error-guide', '--out', str(target)],
                       check=True, capture_output=True, timeout=90, env=_their_env())
        data = target.read_bytes()
        if len(data) > (512 << 10):
            raise ValueError('the cached error guide exceeds 512 KiB')
        graph = json.loads(data)
        if graph.get('schema') != 'error-guide/1' or graph.get('index', {}).get('schema') != 'kg-vectors/1':
            raise ValueError('the cached error guide has an unsupported schema')
        folder.mkdir(parents=True, exist_ok=True)
        published = folder / 'error-guide.json'
        if not published.exists() or published.read_bytes() != data:
            published.write_bytes(data)
        return {'path': 'error-guide.json', 'sha256': hashlib.sha256(data).hexdigest(),
                'bytes': len(data), 'repository': 'CaChereCyCle', 'commit': commit}


def guide_documents(root: Path = ROOT) -> dict[str, bytes]:
    """Publish both guide formats from the existing game specifications and codecs."""
    from scripts import osaka_guide, world_guide

    osaka = osaka_guide.build(osaka_guide.example_data("cities"))
    if osaka["diagnostics"]:
        raise ValueError("Osaka guide has diagnostics")
    world = world_guide.build()
    documents = {}
    for name, graph, render in (("osaka", osaka, osaka_guide.markdown),
                                ("world", world, world_guide.render)):
        stem = f"docs/{name}-guide"
        markdown = render(graph).encode("utf-8")
        native = toon.dump_toon(graph)
        restored = toon.parse_toon(native)
        if restored != graph or render(restored).encode("utf-8") != markdown:
            raise ValueError(f"guide formats differ: {stem}")
        documents[stem + ".md"] = markdown
        documents[stem + ".toon"] = native.encode("utf-8")
    return documents


def knowledge_documents(root: Path = ROOT, guides: dict[str, bytes] | None = None) -> dict[str, bytes]:
    """🕸️ The site's own tables as one graph, TOON and 🐢 Turtle. Each is read where it is written, by the ``graph:`` that says once what
    its columns are (ONTO's ``table_graph``): the tools and the repositories they are made from, each tool's samples, the notes with
    their calculations, equations and terms, 🪄's topics, the units in use, the faces' moods, the controls' emoji signs, the names of
    the emoji any of them shows, and the worlds' guides. Nothing is
    written for the graph. What two tables say of one thing meets only on a column declared as its ``key``, and the node keeps that
    column's name; the same symbol in two manuscripts stays two quantities."""
    from ontautology_shared._onto.ontology import turtle
    from scripts import pocket_lab, discovery
    from scripts.cli_support import rich_markdown as rich

    graphs, shown = rich._onto_graphs(), rich._equation_unitcalc().shown_unit   # 📏 one spelling of a unit, as in a calculation
    parts = []

    def read(data, shape, scope='', own=(), inside=None):
        """The tables ``shape`` names and the definition's ``own`` fields (words, layout and design stay the screen's); ``inside``: the
        node its rows belong to."""
        named = {place['table'].partition('.')[0] for place in shape['nodes']} | set(own)
        keep(graphs.table_graph({key: value for key, value in data.items() if key in named}, shape, scope=scope), inside)

    def keep(graph, inside=None):
        held = {edge['source'] for edge in graph['edges'] if edge['relation'] == 'partOf'}
        parts.append(graph)
        parts.append({'nodes': [], 'edges': [{'source': node['id'], 'relation': 'partOf', 'target': inside} for node in graph['nodes']
                                             if inside and node['id'] not in held and not node['id'].startswith(f"{node['type']}:")]})

    def fences(text, inside, scope):
        """What a manuscript's equations, card boards, tagged lists and checklists hold."""
        for index, value in enumerate(rich.toon_values(text, 'checked-equation'), 1):
            read({**value, 'symbols': [{**row, 'unit': shown(row.get('unit') or '')} for row in value['symbols']]}, shapes['checked-equation'],
                 f'{scope}/equation-{index}', ('title', 'condition', 'source', 'equation'), inside)
        for value in rich.toon_values(text, 'card-board'):
            read(value, shapes['card-board'], scope, inside=inside)
        for block in (block for blocks in rich.toon_values(text, 'blocks') for block in blocks):
            if block.get('type') in ('filter', 'checklist'):
                read(block, shapes[block['type']], scope, inside=inside)

    (front, tools), presets = rich._site_written(), rich.preset_documents()
    tool_ids = {tool['id'] for tool in _front_module().portal_tools()}
    features = {}
    site = rich._toon_tables(front)
    # The graph uses the same authoritative profile/curation as the front page.
    # Its existing table contract reads space-separated topics, not the native array.
    authored = _front_module().manuscript(root)
    site['profile'] = authored['profile']
    site['projects'] = [{**row, 'topics': ' '.join(row['topics'])} if 'topics' in row else row
                        for row in authored['projects']]
    shapes = site['graphs']
    repos = json.loads((root / 'api/repos.json').read_text(encoding='utf-8'))['repos']   # what changes every day (stars, dates) stays there
    read({**site, 'repos': [{key: repo.get(key) for key in ('name', 'url', 'description', 'language', 'topics')} for repo in repos]}, site['graph'])
    notes = {rich.page_key(path): (label, text) for (path, label), text in zip(rich.preset_entries(), presets.values(), strict=True)}
    notes |= {key: (label, text) for key, label, text in rich.simulation_cases()}
    documents = {key: {'id': key, 'title': label} for key, (label, _) in notes.items()}
    if 'document-library' in documents:
        documents['document-library']['tool'] = 'pdf-studio'
    for row in tools:
        tool, page = row['id'], rich.read(f"{rich.SITE}#{row['id']}")
        data = rich.app_data(page, tool) if tool in rich.app_named(page) else {}
        if tool in tool_ids and isinstance(data.get('design'), list):
            features[tool] = [design['label'] for design in data['design']
                              if isinstance(design, dict) and isinstance(design.get('label'), str)]
        if tool == 'chat':
            data |= rich._toon_tables(rich.read(f'{rich.SITE}#💬 横断チャットのコマンド'))
        samples = [case for case in data.get('library', ()) if case['case'] not in notes]
        for case in data.get('library', ()):
            if case['case'] in notes:
                documents[case['case']] |= {'note': case['note'], 'tool': tool}
        if tool != pocket_lab.TOOL and (samples or 'graph' in data):
            read({**data, 'library': samples, 'name': tool}, data.get('graph') or shapes['library'], f'Tool:{tool}', ('name',))
        if tool != rich.EXAMPLES:   # 🗃️ its fences are samples of how to write
            fences(page, f'Tool:{tool}', tool)
        if 'calculation' in data:
            keep(rich.calculation_graph(data['calculation'], tool), f'Tool:{tool}')
        # The authored formulas' stable row ids are scoped by the case, not by a Latin/Greek symbol.
        if tool == 'unit-studio':
            from scripts.unit_studio import formula_cases
            for ident, (_, checked) in formula_cases(data, rich._equation_unitcalc()).items():
                keep(graphs.table_graph(checked, scope=f'{tool}/{ident}'), f'Tool:{tool}')
        if tool == "pdf-studio":
            from scripts.application_assistance_ui import definition
            procedure, _, _ = definition()
            keep(graphs.table_graph(procedure, scope=f'{tool}/{procedure["procedure"]}'), f'Tool:{tool}')
            # The same canonical procedure manuscript supplies the guide and the global index.
            # Aoi's detailed medical rule above owns its existing node; do not add a second one.
            from scripts.procedure_guide import tables
            rows = [row for row in tables(root)["programs"] if row["id"] != "iryohi-kojo"]
            nodes = [{"id": f"{tool}/procedure/{row['id']}", "type": "Procedure",
                      "name": row["name"], "text": row["plain"], "keywords": row["words"]}
                     for row in rows]
            keep({"nodes": nodes, "edges": [{"source": node["id"], "relation": "partOf",
                   "target": f"Tool:{tool}"} for node in nodes]})

    read({'documents': list(documents.values())}, shapes['documents'])
    for key, (_, text) in notes.items():
        values = rich.toon_values(text, 'calculation')
        for index, value in enumerate(values, 1):
            keep(rich.calculation_graph(value, key + (f'/{index}' if len(values) > 1 else '')), f'Document:{key}')
        if f'{rich.SITE}#{key}' not in presets:   # 📗 the handbook's other fences are samples of how to write
            fences(text, f'Document:{key}', key)
    for name, record in pocket_lab.definitions().items():
        keep(graphs.table_graph(record, scope=f'{pocket_lab.TOOL}/{name}'))
    units, icons, moods = toon.parse_toon((root / 'vendor/units-in-use.toon').read_text(encoding='utf-8')), rich._toon_tables(rich.manuscript_source('docs/icons.md', root)), rich._emoji_moods()[1]
    read({'units': [{**row, 'unit': shown(row['unit'])} for row in units['units']]}, units['graph'])
    read(icons, icons['graph'], 'icons')
    read(moods, moods['graph'])
    signs, table = rich._emoji_signs()
    keep(graphs.table_graph(signs.tables(table)))   # 🪧 what an emoji stands for on a control: the same emoji as a mood's or a repository's
    for path, data in (guides or guide_documents(root)).items():   # 🗺️ already graphs, made from the worlds' own tables
        if path.endswith('.toon'):
            guide, scope = toon.parse_toon(data.decode('utf-8')), Path(path).stem
            keep({'nodes': [{**node, 'id': f"{scope}/{node['id']}"} for node in guide['nodes']],
                  'edges': [{**{key: value for key, value in edge.items() if key != 'kind'}, 'relation': edge['kind'],
                             **{end: f'{scope}/{edge[end]}' for end in ('source', 'target')}} for edge in guide['edges']]}, 'Tool:worlds')
    names, used = toon.parse_toon((root / 'vendor/emoji_names.toon').read_text(encoding='utf-8')), {node['id'] for part in parts for node in part['nodes']}
    keep(graphs.table_graph({'names': {key: name for key, name in names['names'].items() if f'Emoji:{key}' in used}}, names['graph']))   # 🔤 QueRyu's names, for the emoji met above
    graph = graphs.join_graphs(parts)
    # Only a compact projection of this same graph and actual TOON design labels is loaded on discovery requests.
    search = discovery.catalog(graph, tool_ids, features=features,
                               active_repos={repo['name'] for repo in repos if not repo.get('archived')})
    discovery.validate_catalog(search)
    return {'docs/knowledge-graph.toon': toon.dump_toon(graph).encode('utf-8'), 'docs/knowledge-graph.ttl': turtle(graph).encode('utf-8'),
            discovery.CATALOG_PATH: (json.dumps(search, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')}


def record_chat(output: Path, root: Path = ROOT, *, head=_ls_remote, raw=_raw, tree=_tree) -> list[str]:
    """💬 What the chat knows of the other repositories, at their current commits, under ``output/media/chat/``: index.json
    (observed JSON / JSONL / TOON paths and sizes, repository scan errors and README summaries from api/repos.json), TalkCompress's
    shorthand compressor (talkcompress/) and the MAKIMONO code the page's MCP server runs (lab/: ``chat.LAB``).
    Repositories in commits without a scan error were fully listed."""
    catalog = json.loads((root / 'api/repos.json').read_text(encoding='utf-8'))
    folder = Path(output) / CHAT
    commits, files, scan_errors, missed, compressor, lab = {}, [], {}, [], '⏸', '⏸'
    lab_commit = None
    for name in [repo['name'] for repo in catalog['repos'] if not repo.get('archived')]:
        try:
            commit = head(f'{OWNER}/{name}')
            blobs, truncated = tree(f'{OWNER}/{name}', commit)
        except Exception as exc:
            scan_errors[name] = 'unavailable'
            missed.append(f'⏸ {name}: {type(exc).__name__}')
            continue
        if truncated:
            scan_errors[name] = 'truncated_tree'
            missed.append(f'⚠️ {name}: truncated_tree')
        commits[name] = commit
        files += [[name, path, size] for path, size in blobs if path.lower().endswith(('.json', '.jsonl', '.ndjson', '.toon'))]
        try:
            if name == 'MAKIMONO':                 # 🔌 the code the page's MCP server runs (chat.LAB), all or nothing
                provider = _chat()
                texts = {path: raw(f'{OWNER}/{name}', provider.LAB_COMMIT, path) for path in provider.LAB}
                if None in texts.values():
                    raise FileNotFoundError(next(path for path, data in texts.items() if data is None))
                for path, data in texts.items():
                    (folder / 'lab' / path).parent.mkdir(parents=True, exist_ok=True)
                    (folder / 'lab' / path).write_bytes(data)
                lab_commit = provider.LAB_COMMIT
                lab = f'✅ {lab_commit[:7]}'
            if name == 'TalkCompress':
                for path in _chat().TALKCOMPRESS:
                    data = raw(f'{OWNER}/{name}', commit, path)
                    if data is None:
                        raise FileNotFoundError(path)
                    (folder / 'talkcompress' / path).parent.mkdir(parents=True, exist_ok=True)
                    (folder / 'talkcompress' / path).write_bytes(data)
                compressor = f'✅ {commit[:7]}'
        except Exception as exc:
            missed.append(f'⏸ {name}: {type(exc).__name__}')
    guide = None
    if 'CaChereCyCle' in commits:
        try:
            guide = record_error_guide(folder, commits['CaChereCyCle'], raw=raw)
        except (OSError, ValueError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
            missed.append(f'⏸ error-guide: {type(exc).__name__}')
    folder.mkdir(parents=True, exist_ok=True)
    summaries = {}                                          # 🤖 what /ask tells the model of each one: its README summary
    for repo in catalog['repos']:
        text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', repo.get('description') or repo.get('readmeSummary') or '')
        text = ' '.join(text.split())
        if text and not repo.get('archived'):
            summaries[repo['name']] = text if len(text) <= 160 else text[:159] + '…'
    index = {'schema': 'chat-index/1', 'owner': OWNER, 'commits': commits, 'files': files, 'repos': summaries, 'scan_errors': scan_errors}
    if aoi_commit := commits.get('Aoi'):
        chat = _chat()
        matches = [size for name, path, size in files if name == 'Aoi' and path == chat.EPS_ARCHIVE_PATH]
        if matches:
            try:
                if len(matches) != 1 or type(matches[0]) is not int or not 0 < matches[0] <= chat.SHOW_MAX:
                    raise ValueError('epsilon archive tree size')
                archive = raw(f'{OWNER}/Aoi', aoi_commit, chat.EPS_ARCHIVE_PATH)
                index['epsilon_archive'] = chat.eps_archive_receipt(archive, aoi_commit, matches[0])
            except (OSError, ValueError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
                index['epsilon_archive_error'] = True
                missed.append(f'⏸ epsilon archive: {type(exc).__name__}')
        # Reference metadata only, from the Aoi commit observed by this same recording. Never ship a PDF or its extracted text.
        from scripts import discovery
        try:
            index['pdf_discovery'] = discovery.pdf_receipt(
                raw(f'{OWNER}/Aoi', aoi_commit, discovery.PDF_REPORT), aoi_commit, toon.parse_toon)
        except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
            missed.append(f'⏸ Aoi PDF references: {type(exc).__name__}')
    # The two public guide graphs are generated from this checkout, not a remote
    # Git tree. Replace any old rows rather than offering two copies of a guide.
    portfolio = 'myon-bioinformatics.github.io'
    if any(repo['name'] == portfolio and not repo.get('archived') for repo in catalog['repos']):
        documents = guide_documents(root)
        guides = {path: data for path, data in documents.items() if path.endswith('.toon')}
        source_commit = _checkout_commit(root)
        files[:] = [row for row in files if (row[0] != portfolio or row[1] not in guides)]
        files.extend([portfolio, path, len(data)] for path, data in guides.items())
        index['generated_guides'] = {
            path: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'source_commit': source_commit}
            for path, data in guides.items()
        }
    if lab_commit:
        index['lab_commit'] = lab_commit
    if guide:
        index['error_guide'] = guide
    (folder / 'index.json').write_text(json.dumps(index, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    return [f'💬 {len(commits)} repositories · {len(files)} JSON/JSONL/TOON · 🔌 MAKIMONO {lab} · 🗂 TalkCompress {compressor}', *missed]


# ── 🧰 道具 from other repositories (each card's ``build``: Ironmate's studios, the format lab, DRAgoWing's heatmap), built
# from their default branches at deploy time; each lives at tools/<card id>/, not at the repository's name ──
TOOLS = 'media/tools/receipt.json'       # what this build recorded; the pages live under their folders (not kept in git)
CHECKOUTS = '.test-deps'   # 🧪 local checkouts (CI pins them) that --stage builds the tools from, one folder per repository


def tool_builds() -> dict[tuple[str, tuple[str, ...]], str]:
    """🧰 What the 🧰 Tools cards build from other repositories (each card's ``build``): (repository, run) → the card's id, placed at tools/<id>/."""
    return {(card['build']['repository'], tuple(card['build']['run'])): card['id'] for card in _front_module().portal_tools() if 'build' in card}


def collect_tools(output: Path, checkouts: dict[str, Path], commits: dict[str, str]) -> dict:
    """Build each repository's tool (``tool_builds``) from its checkout (``checkouts``: repository → path) with this ``python``
    (📦 its pages group carries the locked PySaiyanWeBoo the tools render through) and place each at ``output/tools/<id>/`` (the 🧰
    screen takes its page in: ``tool_panels``), then write the receipt; a build that fails, or has no index.html, is left out and
    what was there stays."""
    made, failed = [], {}
    for (repository, run), card in tool_builds().items():
        if repository not in checkouts:
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:       # build aside; what was there stays for a card the build did not make
                built, dest = Path(tmp) / 'site', Path(output) / 'tools' / card
                if run == ('portfolio:slide-studio',):
                    # Only the Office model and shell come from Ironmate. No historical site builder is executed.
                    load_module('publish_slide_studio', 'scripts/publish_slide_studio.py').publish(checkouts[repository], built)
                else:                                        # 🌡️ one page on stdout
                    told = {'{app}': lambda: simplex_cells_app('docs/site.md#simplex-cells')}
                    done = subprocess.run([sys.executable, *(told[arg]() if arg in told else arg for arg in run)], cwd=checkouts[repository], check=True, capture_output=True, timeout=900, env=_their_env())
                    built.mkdir()
                    (built / 'index.html').write_bytes(done.stdout)
                if not (built / 'index.html').is_file():
                    raise FileNotFoundError('index.html')
                if dest.exists():
                    shutil.rmtree(dest)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(built, dest)
                made.append(card)
        except (OSError, subprocess.SubprocessError, ValueError, ImportError) as exc:
            failed[card] = type(exc).__name__
    receipt = {'schema': 'portfolio-tools/2', 'commits': commits, 'made': made, 'failed': failed}
    path = Path(output) / TOOLS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    return receipt


def record_tools(output: Path, remote: str = 'https://github.com/', *, root: Path = ROOT) -> list[str]:
    """🧰 Build from the same checkouts as ``stage_tools``; clone missing default branches once (best effort)."""
    checkouts, commits, lines = {}, {}, []
    for repository in dict.fromkeys(repository for repository, _ in tool_builds()):
        checkout = _tool_checkout(root, repository)
        try:
            checkouts[repository], commits[repository] = _recording_checkout(checkout, repository, remote)
        except (OSError, subprocess.SubprocessError) as exc:
            lines.append(f'⏸ {repository}: checkout failed ({type(exc).__name__})')
    receipt = collect_tools(output, checkouts, commits)
    for (repository, _), card in tool_builds().items():
        if repository in checkouts:
            lines.append(f"✅ {card} @ {commits[repository][:7]} → tools/{card}/" if card in receipt['made'] else
                         f"⏸ {card}: {receipt['failed'].get(card, 'not built')}")
    return lines


def _their_env() -> dict[str, str]:
    """🔑 The environment another repository's code runs in at deploy time: this one's, without its GITHUB_TOKEN (the chat's
    recording reads the API with it; the code a card builds or records from never needs it)."""
    return {key: value for key, value in os.environ.items() if key != 'GITHUB_TOKEN'}


def record(output: Path) -> list[str]:
    """📼 At deploy time, under ``output``: what each card records (its ``record``), then the tools other repositories build
    (``record_tools``), each best effort: one that fails says ⏸ and the others still record."""
    lines = []
    for job in ['record_guide_demos', *(card['record'] for card in _front_module().portal_tools() if 'record' in card), 'record_tools']:
        try:
            lines += _named(job)(output)
        except Exception as exc:                                          # noqa: BLE001 — a recording never stops the deploy
            lines.append(f'⏸ {job}: {type(exc).__name__}')
    return lines


def _checkout_commit(checkout: Path) -> str:
    return subprocess.run(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()


def _recording_checkout(checkout: Path, repository: str, remote: str) -> tuple[Path, str]:
    """Resolve once into the test checkout. Leave local edits untouched; the receipt records HEAD."""
    if not (checkout / '.git').exists():
        checkout.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git', 'clone', '--quiet', '--depth', '1', remote + repository, str(checkout)], check=True, timeout=300)
    return checkout, _checkout_commit(checkout)


def _tool_checkout(root: Path, repository: str) -> Path:
    checkout = root / CHECKOUTS / repository.split('/')[1]
    shared = root / CHECKOUTS / 'flow' / repository.split('/')[1]
    return shared if not (checkout / '.git').exists() and (shared / '.git').exists() else checkout


def stage_tools(output: Path, root: Path = ROOT) -> dict | None:
    """🧪 Build available tool checkouts, including providers already shared under flow/, as recording does; None if absent."""
    found = {repository: _tool_checkout(root, repository) for repository, _ in tool_builds()}
    checkouts = {repository: path for repository, path in found.items() if (path / '.git').exists()}
    if not checkouts:
        return None
    return collect_tools(output, checkouts, {repository: _checkout_commit(path) for repository, path in checkouts.items()})


def simplex_cells_app(source: str) -> str:
    """🧮 What the provider's ``page()`` is told (``{app}`` of the card's build): the manuscript's title and headings, its palette and
    the first 📚 table; the header's ⚙️ and the manual are this screen's (not ``alone``)."""
    rich = _rich()
    manuscript = rich.read(source)
    (title, words, _), data = rich.app_words(manuscript, 'simplex-cells'), rich.app_data(manuscript, 'simplex-cells')
    return json.dumps({'title': title, **{name: words[name] for name in ('cells', 'data', 'preview')}, 'palette': data['palette'],
                       'first': data['library'][0]['case'], 'alone': False}, ensure_ascii=False)


def simplex_cells_document(page: str, source: str) -> str:
    """Compose the provider's existing numeric editor as a table-first workshop: its 画面デザイン, the 📚 notes and the 💾 menu.

    DRAgoWing owns the layout, parsing, formulas, SVG and persistence (``simplex_cells_app`` names it); Ironmate still owns its workbook."""
    from pswlib import chrome as psw_chrome, page as psw_page
    rich, ui = _rich(), importlib.import_module(DISTRIBUTION)
    manuscript = rich.read(source)
    design = rich.app_design(ui, manuscript, 'simplex-cells', rich.app_layout(manuscript, 'simplex-cells', 'workspace')['workspace'], movable=(),
                             variables=('--ui-table-gap',))
    for before, after in (('<main class="ui-page">', '<main id="simplex-design-panel" class="ui-page"' + design['root'] + '>'),
                          ('<div class="ui-grid" data-simplex-workspace', design['chooser'] + '<div class="ui-grid" data-simplex-workspace')):
        if page.count(before) != 1:
            raise ValueError('DRAgoWing layout changed: cannot assemble simplex-cells')
        page = page.replace(before, after, 1)
    # 🔰 the app fence's library rows: 数式の例 first (what the textarea now holds), each sample with its note
    page = rich.library_marked(page, rich.app_data(manuscript, 'simplex-cells').get('library'), id='table-library')
    # The full-width design changes only CSS; neither contenteditable nor SVG
    # may be detached. The shared provider owns the one design preference.
    page = psw_page.add_part(page, {
        'css': design['css'] + '[data-ui-design-scope=simplex-cells][data-ui-design=wide] [data-simplex-workspace]{grid-template-columns:minmax(0,1fr);gap:var(--ui-table-gap)}'
               '#downloads a[download$=".csv"],#downloads a[download^="matrix."]{display:none!important}',   # 💾 has them as its rows
        'js': rich.document_design_js(design, 'simplex-design-panel'),
    })
    own = psw_chrome.chrome_rows_of(page)
    rows = psw_chrome.chrome_rows_script({**own, 'settings': [*own.get('settings', []), *design['settings']]})
    # Replace a future provider declaration rather than creating two copies.
    if own:
        page = re.sub(r'<script type="application/json" id="ui-chrome-rows">.*?</script>', lambda _: rows, page, count=1, flags=re.S)
    else:
        page = psw_page.add_part(page, {'html': rows})
    return page


def tool_panels(output: Path | None = None, root: Path = ROOT) -> dict[str, tuple[bytes | None, str]]:
    """🧰 The tools the cards build from other repositories as #panels of the screen (none has a page of its own): each page
    ``--record`` placed at tools/<id>/, taken out of the tree (its files stay), else None (the screen shows ⏸);
    ``{source: (document, repository)}`` for ``render_shell``."""
    path = Path(output) / TOOLS if output else None
    made = json.loads(path.read_text(encoding='utf-8'))['made'] if path and path.is_file() else []
    panels = {}
    for card in _front_module().portal_tools():
        if 'build' not in card:
            continue
        source, repository = f'tools/{card["id"]}/index.html', card['build']['repository']
        built = Path(output) / source if output else None
        if card['id'] in made and built.is_file():
            document = built.read_text(encoding='utf-8')
            if card['id'] == 'simplex-cells':
                document = simplex_cells_document(document, card['source'])
            data = _rich().around_app(importlib.import_module(DISTRIBUTION), document, card['source'], card['id']).encode('utf-8')
            panels[source] = data, repository
            built.unlink()
            if not any(built.parent.iterdir()):        # 🌡️ a one-page tool leaves no folder behind
                built.parent.rmdir()
        else:
            panels[source] = None, repository
    return panels


def _named(name: str):
    """A card's ``make`` or ``record``: a local function, or ``path/to/module.py:function`` from the repository root."""
    path, _, function = name.rpartition(':')
    if not path:
        return globals()[function]
    return getattr(_rich() if path == 'tools/rich_markdown.py' else _sibling(path), function)


@functools.cache
def _sibling(path: str) -> ModuleType:
    """A repository script (a card's maker, 🪐 world_shell for the world page and spell keys, 📍 map_tool), loaded once per
    build: 🔺 sort_wave_lab's three cards share one, 🎧 listen_lab makes its clips once."""
    return load_module(Path(path).stem, path)


def card_parts(ui, output: Path | None = None, *, recorded: bool = False) -> dict[str, bytes]:
    """🧰 What the cards this site makes (``make``) put on the site: each card's #panel of the one screen (``render_shell``), keyed
    ``folder/#id`` (the folder its document is built for: the screen's, ``tools/``, unless it says), and the files it brings.
    A maker returns its document, or ``{path: content}`` with its one #panel among them. ``recorded``: the makers that take
    ``output`` instead, made when the site is built from what their card's ``record`` put there (not in the lock)."""
    parts = {}
    for card in _front_module().portal_tools():
        if 'make' not in card:
            continue
        make = _named(card['make'])
        if ('output' in inspect.signature(make).parameters) != recorded:
            continue
        alone = card['make'] == 'tools/rich_markdown.py:manuscript_panel'
        made = make(ui, output) if recorded else make(ui, card['source']) if alone else make(ui)
        made = {f'tools/#{card["id"]}': made} if isinstance(made, str) else made
        panel = [key for key in made if '#' in key]
        if [key.partition('#')[2] for key in panel] != [card['id']]:
            raise ValueError(f"🧰 {card['id']}: its maker makes one #panel, named as the card: {sorted(made)}")
        if not alone and 'source' in card:                      # 📝 its manuscript's words around the app
            page = made[panel[0]]
            made[panel[0]] = _rich().around_app(ui, page.decode('utf-8') if isinstance(page, bytes) else page, card['source'], card['id'])
        parts.update({key: data.encode('utf-8') if isinstance(data, str) else data for key, data in made.items()})
    return parts


def render_pages(ui, root: Path = ROOT) -> dict[str, bytes]:
    """🧰 This site's own parts (``card_parts``): the cards' #panels and the files they bring. Not in the lock: they are built from
    this repository's source at build time, so a hash would only make every change to a tool rewrite (and conflict on) the lock."""
    return card_parts(ui)


# ── 🧰 One screen: every tool is a #panel of tools/index.html, under one header, one foot and one ⚙️ ──
SHELL_PAGE = 'tools/index.html'
SHELL_TITLE = '🧰 Tools — myon-bioinformatics'   # the tab and what a search result shows; the screen itself says 🧰 Tools


def _ironmate_frame_csp(page: str) -> str:
    # Firefox evaluates a srcdoc document's self against about:srcdoc. Trust the
    # exact asset origin in these frames while preserving the provider's CSP.
    origin = urlsplit(os.environ.get('PORTFOLIO_STUDIO_PREVIEW_ORIGIN') or _site_url())
    if origin.scheme not in {'http', 'https'} or not origin.netloc or origin.username is not None:
        raise ValueError('Invalid studio asset origin')
    asset_origin = f'{origin.scheme}://{origin.netloc}'
    return re.sub(r"(?<![\w-])(script-src|style-src|img-src|font-src|manifest-src) 'self'(?=[ ;])",
                  lambda match: f"{match[0]} {asset_origin}", page)


# 💾 What a tool also leaves as a file (its card's ``saves``): rows of the header's 💾 while that tool shows. PySaiyanWeBoo hands a pressed
# row what the tool shows, read into blocks (``ui-chrome-action``: key, title, saved, blocks). 📃 TXT and 🧮 CSV are those blocks as
# plain text and as their tables; a tool that offers a CSV of its own (🌡️ heatmap.csv) is that table. 📄 Word and 📊 Excel are
# Ironmate's to write (``ironlib.page_ooxml.page_file``, vendored), asked in MAKIMONO's Pyodide room, which starts on the first such save.
SAVES = {'csv': '🧮 CSV', 'xlsx': '📊 Excel'}
SAVE_SOURCES = 'tools/save/python.json'   # 🐍 save_sources(): fetched when the room starts
SAVE_JS = r"""import {pythonRoom} from "./vendor/pswb/js/async-task.js";
import {downloadText} from "./vendor/pswb/js/records.js";
const cfg = JSON.parse(document.querySelector("#save-config").textContent);
const said = (text, show = true) => { const out = document.querySelector(".ui-chrome [data-save-said]"), menu = out?.closest("details");
  if (out) { out.textContent = text; if (show) menu.open = true; } };   // 💾 stays open on what a 💾 press did: a room takes a moment to start;
                                                                         // a tool's own TOON ask (ui-toon) only writes, it never opens 💾 (#808)
const named = (title, kind) => ((title || "").replace(/[\\/:*?"<>|\u0000-\u001f\s]+/g, " ").trim().slice(0, 80).trim() || "page") + "." + kind;
const keep = (name, held, type) => { downloadText(name, held, type); said("💾 " + name); };
const inert = value => /^[=+\-@\t\r]/.test(value) && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(value) ? "'" + value : value;   // 🧮 no formula: =+-@ lead with ' (a number stays)
const cell = raw => { const value = inert(raw); return /[",\r\n]/.test(value) ? '"' + value.replaceAll('"', '""') + '"' : value; };
const sheet = rows => rows.map(row => row.map(cell).join(",")).join("\r\n") + "\r\n";
const rowsOf = csv => { const rows = [[""]]; let quoted = false;                     // RFC 4180, as a spreadsheet writes it
  for (let i = 0; i < csv.length; i++) { const c = csv[i], row = rows[rows.length - 1];
    if (quoted) { if (c !== '"') row[row.length - 1] += c; else if (csv[i + 1] === '"') { row[row.length - 1] += '"'; i++; } else quoted = false; }
    else if (c === '"') quoted = true; else if (c === ",") row.push(""); else if (c === "\n") rows.push([""]); else if (c !== "\r") row[row.length - 1] += c; }
  if (rows[rows.length - 1].join("") === "") rows.pop(); return rows; };
let room;
const ironmate = async (module, name, args, show = false) => {                      // 🐍 the room starts on the first such ask
  room ??= pythonRoom({runtime: cfg.pyodide, sources: cfg.sources, module: "makimono_pyodide"});
  if (!room.ready) { said("⏳ 🐍", show);
    try { await room.boot(); } catch (error) { room = undefined; throw error; } finally { said("", false); } }   // ⏳ 🐍 does not outlive the start
  return JSON.parse(await room.call("invoke_json", [module, name, JSON.stringify({args})]));
};
const office = async (kind, blocks, title, saved) => {                               // 🐍 Ironmate writes Office XML; nothing here does
  const made = await ironmate("ironlib.page_ooxml", "page_file", [kind, blocks, title, saved], true);
  return [Uint8Array.from(atob(made.base64), c => c.charCodeAt(0)), made.type]; };
async function answer(event) {
  const d = event.detail || {}, scope = event.target, frame = scope.defaultView?.frameElement;
  const view = (frame || scope).closest?.("[data-ui-view]")?.id;
  if (!cfg.saves[view]?.includes(d.key) || !Array.isArray(d.blocks)) return;         // only a row this screen gave that tool
  const name = named(document.querySelector("#" + CSS.escape(view))?.dataset.title?.replace(/^\S+\s+/, "") || d.title, d.key);
  try {
    const own = scope.querySelector('a[download$=".csv"][href]');                    // 🧮 a tool's own CSV is its table
    const table = "csv,xlsx".includes(d.key) && own ? await (await (scope.defaultView || window).fetch(own.href)).text() : null;
    if (d.key === "csv") keep(name, table ?? d.blocks.filter(b => b.kind === "table").map(b => sheet(b.rows)).join("\r\n"), "text/csv;charset=utf-8");
    else keep(name, ...await office(d.key, table === null ? d.blocks : [{kind: "table", rows: rowsOf(table)}], name.slice(0, -d.key.length - 1), d.saved));
  } catch (error) { said("⚠️ " + String(error?.message ?? error).trim().split("\n").pop()); }
}
// 📜 PySaiyanWeBoo's ui-toon (the header's 🧾 → 📜 TOON, the slide editor's 📤 TOON / 📥 / 📤 PPTX): Ironmate's dump_toon / parse_toon
// and its deck writer deck_file answer in the same room. Claiming the ask is what turns the page's JSON into a TOON original; if the
// room fails, the page keeps JSON (a PPTX says it failed).
const toon = event => {
  const {op, input, resolve, reject} = event.detail || {};
  if (["pdf-coverage","application-assess"].includes(op)) {
    if (!event.target?.matches?.("#pdf-studio-panel") || event.target.ownerDocument !== event.currentTarget) return;
    event.preventDefault();
    const [module, name, args] = op === "application-assess"
      ? ["application_assistance", "assess", [input?.rule, input?.answers]]
      : ["aoi_pdf_text_coverage", "audit_text_coverage", [input?.expected, input?.observed]];
    ironmate(module, name, args).then(resolve, reject);
    return;
  }
  if (["mesh-inspect", "mesh-export"].includes(op)) {
    if (!event.target?.matches?.("#model-design-panel") || event.target.ownerDocument !== event.currentTarget) return;
    event.preventDefault();
    const [module, name, args] = op === "mesh-inspect"
      ? ["aoi_mesh3d", "inspect_mesh3d", [input?.mesh, input?.unit || "mm"]]
      : ["aoi_mesh3d", "mesh3d_export_payload", [input?.mesh, input?.format || "glb", input?.unit || "mm", Boolean(input?.ground ?? true), input?.name || "mesh3d", input?.fit ?? null]];
    ironmate(module, name, args, op === "mesh-export").then(resolve, reject);
    return;
  }
  if (!["dump", "parse", "probe", "pptx"].includes(op)) return;
  event.preventDefault();
  if (op === "probe") return resolve(true);
  const [module, name, args] = op === "pptx" ? ["ironlib.page_ooxml", "deck_file", [input?.deck, input?.shell]]
    : ["ironlib.json_structure", op === "dump" ? "dump_toon" : "parse_toon", [input]];
  ironmate(module, name, args).then(resolve, reject);
};
const heard = new WeakSet(), hear = target => { if (target && !heard.has(target)) { heard.add(target);
  target.addEventListener("ui-chrome-action", answer); target.addEventListener("ui-toon", toon); } };
hear(document);                                                                      // a view on the screen: its event comes up to here
globalThis.hearSaves = hear;                                                         // a framed view's event: FRAME_JS hands its document here
"""
# 🖼 A framed view's document, as it loads: 💾 hears its rows (when SAVE_JS is on the screen, it comes first) and the studio, which
# reads the native clipboard in its frame, takes focus for 📋. On every screen, whether or not a tool saves.
FRAME_JS = r"""const focusStudioClipboard = event => {
  if (event.detail?.key === "clipboard") event.currentTarget.defaultView.focus();
};
const framed = frame => {
  try {
    const doc = frame.contentDocument;
    globalThis.hearSaves?.(doc);
    if (frame.closest("#slide-studio")) doc?.addEventListener("ui-chrome-action", focusStudioClipboard, {capture: true});
  } catch {}
};
document.querySelectorAll("iframe.ui-view-frame").forEach(framed);
document.addEventListener("load", event => { if (event.target.matches?.("iframe.ui-view-frame")) framed(event.target); }, true);
"""


def save_sources(root: Path = ROOT) -> dict[str, str]:
    """🐍 What the 💾 room loads (``tools/save/python.json``): MAKIMONO's room module, Ironmate's page writer with the workbook
    writer it calls (its deck writer ``deck_file`` answers the slide editor's 📤 PPTX over ui-toon), and Ironmate's TOON reader/writer
    with its pinned codec (📜 ui-toon), each as vendored. The blocks-to-slides writer (pptx_mapping) is not here: no tool of this screen
    saves a page as slides through it."""
    return {**makimono_room_source(),
            'unitcalc.py': (root / 'vendor/unitcalc.py').read_text(encoding='utf-8'),
            'application_assistance.py': (root / 'vendor/aoi_application_assistance.py').read_text(encoding='utf-8'),
            'aoi_pdf_text_coverage.py': (root / 'vendor/aoi_pdf_text_coverage.py').read_text(encoding='utf-8'),
            'aoi_mesh3d.py': (root / 'vendor/aoi_mesh3d.py').read_text(encoding='utf-8'),
            **{f'ironlib/{name}.py': (root / 'vendor/ironlib' / f'{name}.py').read_text(encoding='utf-8')
               for name in ('page_ooxml', 'xlsx_ooxml', 'xlsx_spec', 'xml_structure')},
            **_rich().toon_sources(root)}


def save_rows(ui, documents: dict[str, str]) -> tuple[dict[str, str], dict[str, list[str]]]:
    """💾 ``documents`` (view → its document) with each tool's ``saves`` declared as rows of 💾 (what the screen's header reads; a view's
    own declaration is kept), and view → the keys this screen answers. A tool that is not on the screen (⏸) declares nothing."""
    from pswlib import chrome as psw_chrome
    saves = {tool['id']: list(tool['saves']) for tool in _front_module().portal_tools() if tool.get('saves') and tool['id'] in documents}
    # DRAgoWing's native workbook action preserves formulae and source order;
    # the generic spreadsheet action would export the displayed CSV a second time.
    native_xlsx = '<button type="button" class="ui-button" id="xlsx-save" data-chrome-io="📊 Excel"'
    if 'simplex-cells' in saves and native_xlsx in documents['simplex-cells']:
        saves['simplex-cells'] = [key for key in saves['simplex-cells'] if key != 'xlsx']
    for view, keys in saves.items():
        own = psw_chrome.chrome_rows_of(documents[view])
        existing = own.get('save', [])
        existing_keys = {row.get('key') for row in existing}
        existing_labels = {row.get('label') for row in existing}
        rows = [{'label': SAVES[key], 'key': key} for key in keys
                if key not in existing_keys and SAVES[key] not in existing_labels]
        documents = {**documents, view: psw_chrome.chrome_rows_script({**own, 'save': [*existing, *rows]})}
    return documents, saves


# The desktop chrome rail is fixed on the right (48px buttons with 8px
# padding on both sides). PySaiyanWeBoo ends a tool's column (.ui-page) and a view as wide as the window (🪐 the world,
# 📽️ a framed app) before it; the manuscript below a tool ends where the column does, so the two stay one column.
TOOL_WORLD_RAIL_CSS = """
@media (min-width: 961px) {
  .ui-chrome ~ * .tool-manuscript:not(main *) { margin-inline-end: max(72px, (100% - var(--ui-max)) / 2); }
}
"""


# 🎞️ /tools/ route changes that cannot show the next view at once (#841): a 🪶 deferred view (template[data-src]) is
# fetched first, and a framed view (📽️ slide-studio) paints only once its frame has loaded. PSWB views.js hides the view
# that was shown before either is ready, so the dark page and "⏳ 読み込み中" showed meanwhile. Here the view that was shown
# stays, dimmed and inert (aria-busy), until the next view is ready (ui-chrome-view), and the 📚 menu of the view left closes
# at once. It runs from <head>: its hashchange listener comes before views.js routes, and notes which .library-picker the
# chrome had folded before the route unfolds them. views.js takes a hidden joined view out of the document in a microtask;
# the MutationObserver callback runs before that microtask, while the view still holds its nodes.
ROUTE_HOLD_CSS = '[data-ui-view][data-route-hold]{opacity:.6}'
ROUTE_HOLD_JS = r"""
{
const views = () => [...document.querySelectorAll('[data-ui-view]')];
const styles = (view, off) => { for (const s of view.querySelectorAll('style,link[rel~=stylesheet]')) s.disabled = off; };
let shown = null, hold = null, target = null, folded = [];
const release = () => {
  if (!hold) return;
  const view = hold, next = target;
  hold = target = null;
  if (next && next.hidden && next.id === shown) next.hidden = false;   // not a view the route left before it was ready
  delete view.dataset.routeHold;
  view.removeAttribute('aria-busy');
  if (view.id !== shown) {
    view.hidden = view.inert = true;
    styles(view, true);
    // 📚 the hold folded the held view's picker again; a view left unfolds it, or it would come back hidden when views.js
    // puts the joined view back, and 📚 would skip it ("この画面にライブラリはありません")
    for (const picker of folded) if (view.contains(picker)) picker.hidden = false;
  }
};
addEventListener('hashchange', () => {
  folded = [...document.querySelectorAll('[data-ui-view] .library-picker[hidden]')];
  for (const menu of document.querySelectorAll('[data-ui-chrome] details[data-menu="tool"][open]')) menu.open = false;
});
new MutationObserver(() => {
  if (hold) {
    // The deferred markup itself can contain a frame. When PSWB activates that markup it hides the old view
    // and shows the new one again, but its frame has not necessarily loaded (ui-chrome-view has not fired).
    const waiting = target.querySelector(':scope>[data-ui-view-wait]')
      || (globalThis.uiViews?.current === target.id && target.querySelector('iframe.ui-view-frame:not([data-ready])'));
    if (waiting) {
      if (hold.hidden) {
        hold.hidden = false;
        hold.inert = true;
        styles(hold, false);
        for (const picker of folded) if (hold.contains(picker)) picker.hidden = true;
      }
      if (!target.hidden) target.hidden = true;
    }
    return;
  }
  const prev = shown && document.getElementById(shown);
  if (!prev || !prev.hidden || !prev.childNodes.length || prev.querySelector(':scope>template')) return;
  const loading = document.documentElement.dataset.uiViewLoading;
  let next = loading ? document.getElementById(loading) : views().find(view => !view.hidden);
  if (!next || next === prev) return;
  if (!loading && !next.querySelector('iframe.ui-view-frame:not([data-ready])')) return;
  hold = prev;
  target = next;
  prev.hidden = false;
  prev.inert = true;
  styles(prev, false);
  for (const picker of folded) if (prev.contains(picker)) picker.hidden = true;
  prev.dataset.routeHold = '';
  prev.setAttribute('aria-busy', 'true');
  next.hidden = true;
}).observe(document, {subtree: true, childList: true, attributes: true, attributeFilter: ['hidden']});
document.addEventListener('ui-chrome-view', event => {
  const name = event.detail?.name;
  if (hold && name === target.id) { shown = name; release(); } else if (!hold) shown = name;
  else if (name !== hold.id) { shown = name; release(); }
});
addEventListener('DOMContentLoaded', () => { shown = shown || globalThis.uiViews?.current || null; });
}
"""


DEFERRED_SCREEN_BYTES = 48_000    # 🧺 #853: 単位・動き・テトリス盤面・分子などのビューも、開いたときに取る


def view_markup(site: Path, name: str) -> str | None:
    """🧰 The markup of the screen's ``#name`` view as published under ``site``: what its ``<template>`` holds, or the file that
    template names (a 🪶 deferred view, ``render_shell(files=…)``). None when the screen has no such view."""
    page = (site / SHELL_PAGE).read_text(encoding='utf-8')
    found = re.search(rf'<section id="{re.escape(name)}"[^>]*\bdata-ui-view[^>]*><template(?: data-src="([^"]*)")?>(.*?)</template></section>', page, re.S)
    if not found:
        return None
    return (site / posixpath.dirname(SHELL_PAGE) / html.unescape(found[1])).read_text(encoding='utf-8') if found[1] else found[2]


def whole_screen(site: Path) -> str:
    """🧰 The screen as a browser has it once every view was opened: the published page with each 🪶 deferred view's file put
    back into its ``<template>``. What the screen holds is checked on this; what it weighs, on the page itself."""
    base = site / posixpath.dirname(SHELL_PAGE)
    return re.sub(r'<template data-src="([^"]*)"></template>',
                  lambda found: '<template>' + (base / html.unescape(found[1])).read_text(encoding='utf-8') + '</template>',
                  (site / SHELL_PAGE).read_text(encoding='utf-8'))


# 🧰 #1220: each label wraps its own control and the pair wraps as one flex item, so a narrow screen never leaves a
# label at a row's end with its control on the next row; min-width:0 with width:100% keeps a select whose options
# were filled in after a search inside the form instead of stretching to its longest option.
DISCOVERY_FORM_CSS = (
    'form[data-portfolio-discovery]{display:flex;flex-wrap:wrap;gap:.5rem;align-items:end;box-sizing:border-box;max-width:100%}'
    'form[data-portfolio-discovery]>label{display:flex;flex-direction:column;gap:.25rem;flex:1 1 10rem;min-width:0}'
    'form[data-portfolio-discovery]>label:first-of-type{flex-grow:2}'
    'form[data-portfolio-discovery] :is(input,select){width:100%;max-width:100%;min-width:0;box-sizing:border-box}'
    'form[data-portfolio-discovery]>:is(p,ul){flex:1 1 100%;min-width:0;margin:0}')


def discovery_form(*, pdf: bool = False) -> str:
    """One discovery control, with a PDF-only instance in the existing PDF view."""
    ui_text = _front_module().ui_text
    name = "pdf-reference" if pdf else "discovery"
    form_id = "pdf-reference-form" if pdf else "portfolio-discovery-form"

    def option(value, en, ja):
        words = html.escape(json.dumps({'en': en, 'ja': ja}, ensure_ascii=False), quote=True)
        return f'<option value="{value}" data-texts="{words}">{html.escape(ja)}</option>'

    heading = ui_text("Find a PDF reference form", "PDF参考様式を探す") if pdf else ui_text("Find a workshop or topic", "工房・トピック・様式を探す")
    note = (ui_text("Search names locally. Open the pinned reference record to find the official source. These are not editable or approved submission forms.",
                    "名称で端末内検索し、固定版の出典記録から公式の資料を確認します。ここでは編集用様式や提出可否が確認済みの様式として配布しません。")
            if pdf else ui_text("Keyword matches first; similar text is only a candidate. PDF references lead to the source record, not a completed official form.",
                                "キーワード一致を優先し、ベクトルで近い候補も表示します。PDF参照は出典記録への案内であり、公式提出用の完成様式ではありません。"))
    kind = ('<input type="hidden" name="kind" value="form">' if pdf else
            '<label for="discovery-kind">' + ui_text("Content type", "種類")
            + '<select class="ui-input" id="discovery-kind" name="kind">'
            + option('', 'All types', 'すべて') + option('workshop', 'Workshops', '工房')
            + option('topic', 'Topics', 'トピック') + option('form', 'PDF reference forms', 'PDF参考様式')
            + option('repository', 'Repositories', 'リポジトリ') + '</select></label>')
    topic = option('Tool:pdf-studio', 'All PDF sources', 'すべてのPDF出典') if pdf else option('', 'All topics', 'すべてのトピック')
    placeholder = "様式名" if pdf else "工房・トピック・様式"
    # Keep the casebook preview reachable on the first mobile screen; the reference search is explicit.
    start = (f'<details id="pdf-reference-search" class="ui-panel"><summary id="{name}-heading">{heading}</summary>'
             if pdf else f'<section class="ui-panel" aria-labelledby="{name}-heading"><h2 id="{name}-heading">{heading}</h2>')
    end = '</details>' if pdf else '</section>'
    return (start + f'<p>{note}</p>'
            f'<form id="{form_id}" class="ui-panel" data-portfolio-discovery' + (' data-discovery-pdf' if pdf else '') + '>'
            f'<label for="{name}-query">{ui_text("Search terms", "検索語")}'
            f'<input type="search" class="ui-input" id="{name}-query" name="query" maxlength="160" autocomplete="off" enterkeyhint="search" data-chrome-private placeholder="{placeholder}"></label>'
            + kind + f'<label for="{name}-topic">{ui_text("Source scope", "出典の絞り込み") if pdf else ui_text("Topic scope", "トピックの絞り込み")}'
            f'<select class="ui-input" id="{name}-topic" name="topic">' + topic + '</select></label>'
            f'<button type="submit" class="ui-button">{ui_text("Search", "検索")}</button>'
            f'<p id="{name}-status" data-discovery-status role="status" aria-live="polite"></p>'
            f'<ul id="{name}-results" data-discovery-results></ul></form>' + end)


def render_shell(ui, panels: dict[str, tuple[bytes | None, str | None]], samples: frozenset = frozenset(), *,
                 doors: tuple[dict, ...] | None = None, files: dict[str, bytes] | None = None) -> bytes:
    """🧰 tools/index.html: the screen every tool is a view of (``#motion``, ``#maps``, …; 🏠 ``#home`` lists them), built with
    PySaiyanWeBoo's ``views`` (``component_parts("views", …)``). ``panels`` maps the path a tool's document was built for to
    (document, repository): ``repository`` None is this site's own (an id it shares stops the build; another's, or one with no
    document, gets ⏸). An app
    with its own Content-Security-Policy runs in a frame, the others' parts join the screen (views decides). Each is named, described and
    ordered as its card (``tools_places``: 🚪's order). The header, the side and the foot are the site's (``add_site_chrome``) once.
    🪶 With ``files`` (a dict to fill), a view heavier than ``DEFERRED_SCREEN_BYTES`` is left out of the screen and put there as
    ``tools/views/<name>.html`` for the site to publish: PySaiyanWeBoo's views fetch it when that view is first opened.
    💬 chat, 🪞 honesty, 🏠 home and 🎼 listen-compose stay in the screen even when they are heavier than that."""
    from pswlib import components as _psw_components, shared as psw_shared
    from pswlib import page as psw_page, views as psw_views
    from pswlib.doors import stamp_page_size
    places = {place['href']: place for place in tools_places()}
    front = _front_module()
    tools = {tool['id']: tool for tool in front.portal_tools()}
    rank = {href.partition('#')[2]: (i, 0) for i, href in enumerate(places)}
    groups = [tuple(tool['id'] for tool in card['with']) for card in front.PORTAL if len(card.get('with', ())) > 1]
    for group in groups:
        if group[0] in rank:
            rank.update({name: (rank[group[0]][0], i) for i, name in enumerate(group)})
    views = []
    for source in sorted(panels, key=lambda source: rank.get(psw_views.view_name(source, SHELL_PAGE), (len(rank), 0))):
        data, repository = panels[source]
        name = psw_views.view_name(source, SHELL_PAGE)
        tool = tools.get(name, {})
        page = data and data.decode('utf-8')
        if name == 'pdf-studio' and page:
            heading = '<h1>📄 申請・PDF工房</h1>'
            if page.count(heading) != 1:
                raise ValueError('PDF workshop must have one reference discovery location')
            page = page.replace(heading, heading + discovery_form(pdf=True), 1)
        if page and repository == 'myon-bioinformatics/Ironmate':
            page = _ironmate_frame_csp(page)
        page = page and _rich().figure_css_once(page)                      # 🧹 each view's figures share one <style> (#620)
        views.append({'source': source, 'document': page, 'title': tool.get('title', ''), 'about': tool.get('text', ''),
                      'repository': repository})
    description = _site()['about']                                         # 📟 the board's first items while 🏠 is open
    names = {psw_views.view_name(view['source'], SHELL_PAGE) for view in views}
    asked = {'at': SHELL_PAGE, 'site': _site_url(), 'reserved': ('door', 'door-select', 'tools-chrome'),
             'groups': [group for group in groups if set(group) <= names],
             'home': {'title': '🧰 Tools', 'heading': '🧰 Tools', 'about': description,
                      'entry_titles': {place['id']: place['label'] for place in places.values() if place['id'] in names}}}
    # 🧺 the sheets most views repeat word for word (#853: 13 × the manuscript panel's, 8 × ascii_artist's ui-mock): once, in the
    # views' own sheet. Both are closed over their own classes, so they are safe on every view.
    import ascii_artist as aa
    asked['shared_css'] = (_rich().MANUSCRIPT_CSS, aa.figure_css('ui-mock').strip('\n'))
    if files is not None:
        # 🧺 #853: 💬 chat stays in the screen, because the header's 💬 is that view.
        # 🎼 listen-compose stays too: a deferred view scrolls to the top while it loads, and #song-key leaves the 320 px viewport.
        candidates = {psw_views.view_name(view['source'], SHELL_PAGE): f"views/{psw_views.view_name(view['source'], SHELL_PAGE)}.html"
                      for view in views if view['document'] and len(view['document'].encode('utf-8')) > DEFERRED_SCREEN_BYTES
                      and psw_views.view_name(view['source'], SHELL_PAGE) not in ('chat', 'honesty', 'home', 'listen-compose', 'maps')}
        rendered = psw_views.view_files(views, **asked, deferred=candidates)
        asked['deferred'] = {name: address for name, address in candidates.items()
                             if len(rendered[address].encode('utf-8')) > DEFERRED_SCREEN_BYTES}
        files |= {posixpath.join(posixpath.dirname(SHELL_PAGE), address): rendered[address].encode('utf-8')
                  for address in asked['deferred'].values()}
    screen = _psw_components.component_parts('views', views, **asked)
    home_list = '<ul class="ui-view-index">'
    if screen['html'].count(home_list) != 1:
        raise ValueError('Tools home must have one discovery location')
    screen['html'] = screen['html'].replace(home_list, discovery_form() + home_list, 1)
    _, helps = _rich().help_parts(ui, _rich().read(front.MANUSCRIPT), 'home')   # ❓ 💡 🏠's own, the top's too
    screen['html'] = screen['html'].replace('</ul></main></section>', '</ul></main>' + ''.join(part['html'] for part in helps) + '</section>', 1)
    mark = '<!-- 🧰 views -->'                                             # the chrome first: a view's own header (🌍) is not the screen's
    sheet = posixpath.relpath(ASSET_BASE + 'css/bundle.css', posixpath.dirname(SHELL_PAGE))          # 🎨 the shared sheet, one file for both
    # The Tools side rail is fixed on desktop and can overlap the open settings panel.
    # ⚙ A closed <details> hides its panel, but the shared sheet's display:flex on .ui-world-tools .ui-world-panel
    # overrides that, so the hosted 画面デザイン select stayed on screen inside a panel squeezed to its padding (#836).
    css = screen['css'] + ('\n#tools-chrome .ui-world-tools [data-menu="settings"] > .ui-world-panel{z-index:3}'
                           '\n#tools-chrome .ui-world-menu:not([open]) > .ui-world-panel{display:none}') + TOOL_WORLD_RAIL_CSS + DISCOVERY_FORM_CSS + _rich().LOCAL_MANUSCRIPT_CSS
    address = _site_url().rstrip('/') + '/' + posixpath.dirname(SHELL_PAGE) + '/'
    page = psw_page.render_document(title=SHELL_TITLE, theme='modern', trusted_html=mark, css=css, url=address)   # 🔗 canonical + og:url (#735 C)
    # 📱 Share and browser-chrome meta, as the front page's head_html writes them (#621).
    meta = (f'<meta name="description" content="{html.escape(description, quote=True)}">'
            '<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">'
            '<meta name="theme-color" content="#0b0b0c" media="(prefers-color-scheme: dark)">'
            f'<meta property="og:title" content="{html.escape(SHELL_TITLE, quote=True)}">'
            f'<meta property="og:description" content="{html.escape(description, quote=True)}">'
            f'<meta property="og:image" content="{html.escape(_site_url().rstrip("/") + "/assets/brand/myon-profile-icon.png", quote=True)}">'
            '<meta name="twitter:card" content="summary">'
            + _front_module().structured('WebApplication', SHELL_TITLE, address, description))   # 🪞 what a crawler reads of the screen
    page = page.replace('<html lang="en">', '<html lang="ja">', 1).replace('<head>', f'<head>{meta}', 1).replace('<style>', f'<link rel="stylesheet" href="{sheet}"><style>', 1)
    # 🎞️ in <head>, so its hashchange listener runs before PSWB views.js binds the route (#841)
    page = page.replace('</head>', '<style>' + ROUTE_HOLD_CSS + '</style><script>' + ROUTE_HOLD_JS.strip() + '</script></head>', 1)
    page = psw_page.add_part(page, {'js': screen['js']})                         # 📂 💾 📋 ⋯ already sit in PSWB's side
    for part in helps:
        page = psw_page.add_part(page, {'css': part['css'], 'js': part['js']})
    hosted = {psw_views.view_name(view['source'], SHELL_PAGE): view['document'] for view in views if view['document']}   # ⚙️ ⋯ what each view declares (Ironmate's 📋 💻)
    hosted, saves = save_rows(ui, hosted)                                  # 💾 a tool's own formats join the header's 💾 while it shows
    # 💾 What answers the rows listens from the start (it looks for the header only when a row is pressed), on every screen: 📜 the
    # header's 🧾 and the slide editor's 📤 TOON ask it over ui-toon even where no tool declares a format. The room starts on a press.
    config = psw_shared.script_json({'saves': saves, 'pyodide': _chat().RUNTIME['pyodide'], 'sources': [posixpath.relpath(room, posixpath.dirname(SHELL_PAGE)) for room in _rich().room_bundles(save_sources(), SAVE_SOURCES)]})
    page = psw_page.add_part(page, {'html': f'<script type="application/json" id="save-config">{config}</script>', 'js': SAVE_JS})
    page = psw_page.add_part(page, {'js': _rich().local_manuscript_open_js()})
    page = psw_page.add_part(page, {'js': FRAME_JS})                             # 🖼 after 💾: a frame that loads hears both
    page = add_site_chrome(page, SHELL_PAGE, chat_tool(), views=hosted, samples=samples, doors=doors, oss=oss_doors('{documents}', '{assets}')).replace(mark, screen['html'], 1)   # 💬 the one emoji of its own: 🚪 lists every place
    page = chat_script(ui, page)                                           # after the chrome's module: the chat is bound to its box
    icons = {'icon': '../assets/brand/favicon-32x32.png', 'touch_icon': '../assets/brand/myon-profile-icon.png'}   # 📱 the home-screen shortcut
    return stamp_page_size(psw_shared.home_label(page, _site()['label'], **icons)).encode('utf-8')


@functools.lru_cache(maxsize=None)
def _site_url() -> str:
    return json.loads((ROOT / 'services.json').read_text(encoding='utf-8'))['services']['portfolio']['pages']['url']


def _clear_site_build_views():
    for cached in (_world, _front_module, _site, spell_keys, _chat, toon_contracts, chat_rooms, _sibling):
        cached.cache_clear()


@contextmanager
def _site_build_input(root):
    with _rich().site_archive_build_input(root) as fresh:
        if fresh:
            _clear_site_build_views()
        try:
            if fresh:
                # Existing package imports retain authored data at import time. Refresh once per build.
                import importlib
                for name in ('scripts.world', 'scripts.world_shell', 'scripts.osaka_guide', 'scripts.world_guide'):
                    if (module := sys.modules.get(name)) is not None and Path(module.__file__).resolve().parents[1] == Path(root).resolve():
                        importlib.reload(module)
            yield
        finally:
            if fresh:
                _clear_site_build_views()


def generate(root: Path = ROOT, ui=None, commit: str | None = None) -> dict[str, bytes]:
    with _site_build_input(root):
        return _generate(root, ui, commit)


def _generate(root: Path = ROOT, ui=None, commit: str | None = None) -> dict[str, bytes]:
    commit = commit or installed_commit()
    verify_pin(commit, root)
    if ui is None:
        import pysaiyanweboo as ui
    result = render(ui)
    if result.keys() != SHARED_ASSET_PATHS or not all(result.values()):
        raise ValueError('generated output paths or empty assets differ from the shared assets')
    pages = {name: japanese_tools_labels(data.decode()).encode() if name.startswith('tools/views/') and '#' not in name else data   # 🗃️ a part of a view
             for name, data in render_pages(ui, root).items()}
    if any(name.startswith(ASSET_BASE) for name in pages):
        raise ValueError('site pages may not replace shared assets')
    receipt = {
        'schema': 'pswb-generated/3',
        'generator': 'pysaiyanweboo (pyproject.toml pages group)',
        'commit': commit,
        'outputs': {target: hashlib.sha256(data).hexdigest() for target, data in result.items()},
    }
    result[ASSET_RECEIPT] = (json.dumps(receipt, indent=2) + '\n').encode()
    result['tools/spell.mjs'] = spell_module()
    result['tools/handwriting-text.mjs'] = load_module('handwriting_text', 'scripts/handwriting_text.py').module_source().encode('utf-8')
    guides = guide_documents(root)
    knowledge = knowledge_documents(root, guides)
    if not _rich().site_archive_is_grade_projection():
        result["docs/site.toon"] = _rich().site_toon_bytes(root)
    front_data = {name: text.encode('utf-8') for name, text in _front_module().public_json(root).items()}
    return {**result, **pages, **guides, **knowledge, **front_data}


def validate_output(output: Path, root: Path = ROOT) -> None:
    output = output.resolve()
    if output == root.resolve() or root.resolve().is_relative_to(output):
        raise ValueError('output must not overwrite the source snapshot')


def build(output: Path, root: Path = ROOT) -> None:
    validate_output(output, root)
    with _site_build_input(root):
        _write_site(output, root, generate(root))


def _subpage_id(token: str | None, tools: set[str], worlds: set[str]) -> str | None:
    """Map a panel id or hash to its published subpage, including internal section links."""
    if not token or token in {'home', 'tools'}:
        return 'tools'
    name = token.split('?', 1)[0]
    if name in tools:
        return name
    # The example links target sections of one existing hub, not separate pages.
    if 'examples' in tools and name.startswith('examples-'):
        section = name.removeprefix('examples-')
        return 'examples' if section != 'examples' and section in tools else None
    if (name in worlds or name.split('-', 1)[0] in worlds
            or name.startswith(tuple(f'{area}-' for area in worlds))
            or name.startswith(('cities-', 'overworld-', 'school-', 'nagoya-', 'world-'))):
        return 'worlds'
    return None


def _link_subpage(href: str, base: str, tools: set[str], worlds: set[str]) -> str | None:
    parts = urlsplit(urljoin(base, href))
    if parts.scheme not in {'http', 'https'} or parts.netloc != 'myon-bioinformatics.github.io':
        return None
    path = parts.path or '/'
    if path in {'/', '/index.html'}:
        return 'front'
    if path in {'/tools', '/tools/', '/tools/index.html'}:
        return _subpage_id(parts.fragment, tools, worlds)
    return None


def _navigation_links(page: str):
    """Read published anchors in their owning UI view, including deferred templates."""
    snapshot = load_module('html_snapshot', 'tools/vendor/lab/html_snapshot.py')
    reader = snapshot.Parser()
    reader.feed(page)
    reader.close()

    def visit(node, panel=None):
        if node.tag in {'script', 'style', 'noscript'}:
            return
        if 'data-ui-view' in node.attrs:
            panel = node.attrs.get('id') or panel
        if node.tag == 'a' and node.attrs.get('href'):
            yield panel, node.attrs['href']
        # Unlike the snapshot's visible-text walk, published deferred views count.
        for child in node.children:
            if isinstance(child, snapshot.Node):
                yield from visit(child, panel)

    yield from visit(reader.root)


def measure_page_centrality(front_html: str, tools_html: str) -> dict[str, dict[str, float]]:
    """Centrality of this site's subpages, from the links those pages publish.

    Nodes are the front page, the tools screen, and each tool panel. A published
    link is an edge, including a link inside a deferred tool view. ONTO computes
    degree as incident directed links, and closeness, harmonic, betweenness,
    PageRank and eigenvector centrality with both link directions.
    """
    front = _front_module()
    tools = {tool['id'] for tool in front.portal_tools()}
    worlds = set(load_module('world_shell', 'scripts/world_shell.py').SPACES)   # 🧪 test_tooling stands a stub in for load_module here
    nodes = ['front', 'tools', *sorted(tools)]

    edges: set[tuple[str, str]] = set()
    for _panel, href in _navigation_links(front_html):
        dest = _link_subpage(href, 'https://myon-bioinformatics.github.io/', tools, worlds)
        if dest and dest != 'front':
            edges.add(('front', dest))
    for panel, href in _navigation_links(tools_html):
        source = _subpage_id(panel, tools, worlds) or 'tools'
        dest = _link_subpage(href, 'https://myon-bioinformatics.github.io/tools/', tools, worlds)
        if dest and dest != source and source in nodes and dest in nodes:
            edges.add((source, dest))

    Graph, algorithms = onto_graph()
    graph = Graph()
    for node in nodes:
        graph.add(node, 'Page')
    for left, right in sorted(edges):
        graph.link(left, 'links', right)
    pagerank = algorithms.pagerank(graph, direction='both')
    eigenvector = algorithms.eigenvector_centrality(graph, direction='both')
    if not pagerank['converged'] or not eigenvector['converged']:
        raise ValueError('page centrality did not converge')
    measured = {
        'degree': algorithms.degree_centrality(graph, direction='both'),
        'closeness': algorithms.closeness_centrality(graph, direction='both'),
        'harmonic': algorithms.harmonic_centrality(graph, direction='both'),
        'betweenness': algorithms.betweenness_centrality(graph, direction='both'),
        'pagerank': pagerank['scores'],
        'eigenvector': eigenvector['scores'],
    }
    return {node: {name: float(scores[node]) for name, scores in measured.items()} for node in nodes}


def _centrality_number(score: float) -> str:
    return f'{score:.3f}'.rstrip('0').rstrip('.')


CENTRALITY_LABELS = (
    ('degree', '次数', 'degree'),
    ('closeness', '近接', 'closeness'),
    ('harmonic', '調和', 'harmonic'),
    ('betweenness', '媒介', 'betweenness'),
    ('pagerank', 'ページランク', 'PageRank'),
    ('eigenvector', '固有', 'eigenvector'),
)


def centrality_table(scores: dict[str, dict[str, float]]) -> str:
    """One audit table, not navigation-card decoration. Order by degree then page ID."""
    from pswlib import parts as psw_parts
    titles = {'front': 'トップ', 'tools': 'Tools', **{tool['id']: tool['title'] for tool in _front_module().portal_tools()}}
    ordered = sorted(scores, key=lambda page: (-scores[page]['degree'], page))
    headers = ['画面']
    for _, ja, en in CENTRALITY_LABELS:
        label = html.escape(json.dumps({'ja': ja, 'en': en}, ensure_ascii=False), quote=True)
        headers.append(f'<span data-texts="{label}">{html.escape(ja)}</span>')
    rows = [[titles.get(page, page), *[{'text': (f'{scores[page][key]:.2f}'.rstrip('0').rstrip('.')
                 if key == 'betweenness' else _centrality_number(scores[page][key])), 'num': True}
                for key, _, _ in CENTRALITY_LABELS]] for page in ordered]
    table = psw_parts.table(headers, rows, id='honesty-centrality', row_headers=True, row_ids=ordered, trusted_headers=True,
                     caption='公開リンクの中心性（次数の降順。同数は画面ID順）')
    return ('<h2>🔗 公開リンクの中心性</h2><p>画面間の公開リンク構造を測った値です。利用頻度・人気ではありません。</p>'
            + psw_parts.scroll_html(table, label='公開リンクの中心性', kind='table'))


def published_tools_html(shell_html: str, files: dict[str, bytes]) -> str:
    """Restore deferred markup (including nested kind fragments) for the link census only."""
    base = posixpath.dirname(SHELL_PAGE)
    pattern = re.compile(r'<template data-src="([^"]*)"></template>')
    active: set[str] = set()

    @functools.cache
    def fragment(name: str) -> str:
        if name in active:
            raise ValueError(f'cyclic deferred view: {name}')
        active.add(name)
        try:
            return pattern.sub(restore, files[name].decode('utf-8'))
        finally:
            active.remove(name)

    def restore(found: re.Match[str]) -> str:
        # The browser fetches these addresses relative to the tools document,
        # not relative to the file that supplied the template.
        name = posixpath.normpath(posixpath.join(base, html.unescape(found[1])))
        return '<template>' + fragment(name) + '</template>'

    return pattern.sub(restore, shell_html)



# 🧺 #853: / と /tools/ が同じチャット・共通操作のスクリプトを埋め込んでいた。それぞれ1つの外部ファイルにする。
CHAT_CHROME_FILE = 'assets/site-chat-chrome.js'
CHAT_PAGE_FILE = 'assets/site-chat.js'
SITE_CONTROLS_FILE = 'assets/site-controls.js'
SITE_DOOR_FILE = 'assets/site-door.js'
_SCRIPT = re.compile(r'<script type="module">(.*?)</script>', re.S)


def _module_scripts(page: str):
    return list(_SCRIPT.finditer(page))


def _chrome_chat_script(page: str) -> re.Match:
    found = [m for m in _module_scripts(page) if m.group(1).lstrip().startswith('/* 💬 PSWB chat')]
    if len(found) != 1:
        raise ValueError('each page must carry one PSWB chat script')
    return found[0]


def _page_chat_script(page: str) -> re.Match:
    found = [m for m in _module_scripts(page) if '#chat-config' in m.group(1)]
    if len(found) != 1:
        raise ValueError('each page must carry one page chat script')
    return found[0]


def _chrome_text_span(script: str) -> tuple[int, int]:
    """Start and end of the CHROME_TEXT object, end exclusive."""
    start = script.index('CHROME_TEXT=')
    brace = script.index('{', start)
    depth = 0
    for index in range(brace, len(script)):
        if script[index] == '{':
            depth += 1
        elif script[index] == '}':
            depth -= 1
            if depth == 0:
                return brace, index + 1
    raise ValueError('CHROME_TEXT is not closed')


def _chrome_text_keys(script: str) -> set[str]:
    brace, end = _chrome_text_span(script)
    return set(json.loads(script[brace:end]))


def _shared_chrome_chat(front: str, tools: str) -> str:
    """The longer chrome script, when the shorter one differs only by missing CHROME_TEXT keys."""
    if front == tools:
        return front
    longer, shorter = (front, tools) if len(front) >= len(tools) else (tools, front)
    if not _chrome_text_keys(shorter) <= _chrome_text_keys(longer):
        raise ValueError('the chat chrome scripts differ by more than extra chrome words')
    # Rebuild the shorter text by dropping the extra keys is unnecessary: the only allowed difference is those keys.
    # Confirm the rest matches by removing the CHROME_TEXT object from both and comparing.
    def without_text(script: str) -> str:
        brace, end = _chrome_text_span(script)
        return script[:brace] + script[end:]
    if without_text(front) != without_text(tools):
        raise ValueError('the chat chrome scripts differ outside CHROME_TEXT')
    return longer


def _shared_page_chat(front: str, tools: str) -> str:
    """One module, with imports resolved from assets/ beside the site root."""
    front_shared = front.replace('"./tools/vendor/pswb/', '"../tools/vendor/pswb/').replace("'./tools/vendor/pswb/", "'../tools/vendor/pswb/")
    tools_shared = tools.replace('"./vendor/pswb/', '"../tools/vendor/pswb/').replace("'./vendor/pswb/", "'../tools/vendor/pswb/")
    if front_shared != tools_shared:
        raise ValueError('the page chat scripts differ by more than their vendor paths')
    if '../tools/vendor/pswb/' not in front_shared:
        raise ValueError('the page chat script has no vendor import to share')
    return front_shared


def share_site_scripts(front: str, tools: str) -> tuple[str, str, dict[str, bytes]]:
    """Move identical site controls, door and duplicated chat scripts into shared external modules."""
    from pswlib.shared import module_script
    from pswlib import sources as psw_sources

    chrome = _shared_chrome_chat(_chrome_chat_script(front).group(1), _chrome_chat_script(tools).group(1))
    page = _shared_page_chat(_page_chat_script(front).group(1), _page_chat_script(tools).group(1))
    controls = _SKIP_JS + _NOTIFICATION_JS + LIBRARY_CHROME_JS + HOME_IDENTITY_JS
    door = psw_sources.js_source('door.js')
    shared_tags = (
        (SITE_CONTROLS_FILE, module_script(controls), 'one identical site controls script'),
        (SITE_DOOR_FILE, module_script(door), 'one identical door script'),
    )

    def replace(document: str, prefix: str, *, views: bool = False) -> str:
        # Shared sources retain their exact bytes. The tools screen's chrome and save/TOON
        # event host must initialize before its inline views module mounts the first joined view.
        # A missing, changed or repeated module is a build error, not a silent fall-back.
        for target, tag, label in shared_tags:
            if document.count(tag) != 1:
                raise ValueError(f'each page must carry {label}')
            document = document.replace(tag, f'<script type="module" src="{prefix}{target}"></script>', 1)
        chrome_match = _chrome_chat_script(document)
        chrome_tag = f'<script type="module" src="{prefix}{CHAT_CHROME_FILE}"></script>'
        if views:
            hosts = [m for m in _module_scripts(document) if '/* PSWB views:' in m.group(1)]
            if len(hosts) != 1:
                raise ValueError('the tools screen must carry one PSWB views module')
            room_hosts = [m for m in _module_scripts(document) if '#save-config' in m.group(1)
                          and 'target.addEventListener("ui-toon", toon)' in m.group(1)]
            if len(room_hosts) != 1:
                raise ValueError('the tools screen must carry one save/TOON event host')
            room = room_hosts[0]
            room_tag = room.group(0)
            # Parser-inserted, non-async modules run in document order. Both the saved
            # preferences and the shared TOON event listener must be available when a
            # deferred editor initializes; a fast view otherwise loses its first ask.
            for match in sorted((chrome_match, room), key=lambda m: m.start(), reverse=True):
                document = document[:match.start()] + document[match.end():]
            host = next(m for m in _module_scripts(document) if '/* PSWB views:' in m.group(1))
            document = document[:host.start()] + chrome_tag + room_tag + document[host.start():]
        else:
            document = document[:chrome_match.start()] + chrome_tag + document[chrome_match.end():]
        page_match = _page_chat_script(document)
        document = document[:page_match.start()] + f'<script type="module" src="{prefix}{CHAT_PAGE_FILE}"></script>' + document[page_match.end():]
        return document

    return replace(front, './'), replace(tools, '../', views=True), {
        CHAT_CHROME_FILE: chrome.encode('utf-8'),
        CHAT_PAGE_FILE: page.encode('utf-8'),
        SITE_CONTROLS_FILE: controls.encode('utf-8'),
        SITE_DOOR_FILE: door.encode('utf-8'),
    }


SITE_CHROME_CSS_FILE = 'assets/site-chrome.css'
_STYLE = re.compile(r'<style>(.*?)</style>', re.S)
# 🖨️ Paper carries the page, not the chrome that stays on screen: top bar, side dock and bottom bar.
CHROME_PRINT_CSS = '@media print{#tools-chrome,.ui-world-side,.ui-door-foot,#door{display:none!important}}'


def _head_span(page: str, label: str) -> tuple[int, int]:
    """Start and end of the document's <head> inner markup."""
    match = re.search(r'<head\b[^>]*>(.*?)</head>', page, re.S)
    if not match:
        raise ValueError(f'{label} must carry one <head> element')
    return match.start(1), match.end(1)



def _chrome_startup_at_head_end(page: str) -> str:
    """Keep PSWB's one canonical prepaint bootstrap in head, after the contiguous shared style blocks."""
    from pswlib.chrome import CHROME_STARTUP_JS
    from pswlib.shared import classic_script

    tag = classic_script(CHROME_STARTUP_JS)
    start, end = _head_span(page, 'common startup')
    head = page[start:end]
    if page.count(tag) != 1 or tag not in head:
        raise ValueError('each common page must carry one PSWB startup bootstrap in head')
    return page[:start] + head.replace(tag, '', 1) + tag + page[end:]


def share_site_styles(front: str, tools: str) -> tuple[str, str, dict[str, bytes]]:
    """Move the contiguous identical chrome <style> blocks shared in <head> into one external stylesheet."""
    f_start, f_end = _head_span(front, 'front page')
    t_start, t_end = _head_span(tools, 'tools page')
    f_blocks = list(_STYLE.finditer(front, f_start, f_end))
    t_blocks = list(_STYLE.finditer(tools, t_start, t_end))
    t_texts = {m.group(0) for m in t_blocks}
    shared_f = [m for m in f_blocks if m.group(0) in t_texts]
    if not shared_f:
        raise ValueError('pages share no identical <head> <style> blocks')
    shared_texts = [m.group(0) for m in shared_f]
    shared_set = set(shared_texts)
    shared_t = [m for m in t_blocks if m.group(0) in shared_set]
    if [m.group(0) for m in shared_t] != shared_texts:
        raise ValueError('shared <style> blocks differ in count or order between pages')
    for text in shared_texts:
        if front.count(text) != 1 or tools.count(text) != 1:
            raise ValueError('each shared <style> block must appear exactly once per page')
    for label, page, blocks in (('front page', front, shared_f), ('tools page', tools, shared_t)):
        if any(page[a.end():b.start()] for a, b in zip(blocks, blocks[1:])):
            raise ValueError(f'shared <style> blocks are not contiguous in {label}')
    span = ''.join(shared_texts)
    css = '\n'.join([*(m.group(1) for m in shared_f), CHROME_PRINT_CSS])
    return (
        front.replace(span, f'<link rel="stylesheet" href="./{SITE_CHROME_CSS_FILE}">', 1),
        tools.replace(span, f'<link rel="stylesheet" href="../{SITE_CHROME_CSS_FILE}">', 1),
        {SITE_CHROME_CSS_FILE: css.encode('utf-8')},
    )

# ♿ #866: 英語の / に残る日本語の aria-label と、日本語の /tools/ に残る英語の aria-label を、そのページの言語にそろえる。
_FRONT_LABEL_EN = {
    'SI 基本単位での値': 'Value in SI base units',
    '先に温める': 'Warm up ahead',
}
_TOOLS_LABEL_JA = {
    'About': '自己紹介',
    '💬 message': '💬 メッセージ',
    'send': '送る',
    'done': '完了',
    'Views': '表示',
}


_PROTECTED_MARKUP = re.compile(r'<(script|style)\b[^>]*>.*?</\1\s*>', re.S | re.I)


def _outside_script_and_style(page: str, rewrite) -> str:
    """Apply ``rewrite`` to markup, leaving ``<script>`` and ``<style>`` bodies unchanged."""
    parts = []
    last = 0
    for found in _PROTECTED_MARKUP.finditer(page):
        parts.append(rewrite(page[last:found.start()]))
        parts.append(found.group(0))
        last = found.end()
    parts.append(rewrite(page[last:]))
    return ''.join(parts)


def english_front_labels(page: str, chrome: str | None = None) -> str:
    """♿ #866: the English front page starts its chrome labels in English.

    Labels taken from ``_FRONT_LABEL_EN`` also get ``data-labels`` with both languages, so 🌐 can put the Japanese back.
    ``<script>`` and ``<style>`` are not rewritten.
    """
    english = {key: row[1] for key, row in (_chrome_catalogue(page) or _chrome_catalogue(chrome or '')).items() if isinstance(row, list) and len(row) > 1}

    def swap(match: re.Match) -> str:
        tag = match.group(0)
        key = re.search(r' data-t="([^"]+)"', tag)
        labels = re.search(r' data-labels="([^"]*)"', tag)
        translated = None
        if key and key.group(1) in english:
            translated = english[key.group(1)]
        elif labels:
            words = json.loads(html.unescape(labels.group(1)))
            translated = words.get('en')
        kept = {}

        def replace_attr(attr_match: re.Match) -> str:
            value = html.unescape(attr_match.group(2))
            target = translated or _FRONT_LABEL_EN.get(value)
            if not target or not re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', value):
                return attr_match.group(0)
            if translated is None and value in _FRONT_LABEL_EN:
                kept['ja'] = value
                kept['en'] = target
            return f' {attr_match.group(1)}="{html.escape(target, quote=True)}"'

        rewritten = re.sub(r' (aria-label|title)="([^"]*)"', replace_attr, tag)
        if kept and ' data-labels=' not in rewritten and ' data-t=' not in rewritten:
            both = html.escape(json.dumps({'ja': kept['ja'], 'en': kept['en']}, ensure_ascii=False), quote=True)
            if rewritten.endswith('/>'):
                rewritten = rewritten[:-2].rstrip() + f' data-labels="{both}" />'
            else:
                rewritten = rewritten[:-1] + f' data-labels="{both}">'
        return rewritten

    return _outside_script_and_style(page, lambda chunk: re.sub(r'<[a-zA-Z][^<>]*>', swap, chunk))



_ONCE_FN = re.compile(
    r'function once\(kind,el\)\{\n const seen=\(globalThis\[Symbol\.for\("pysaiyanweboo\.once"\)\]\?\?=\{\}\)\[kind\]\?\?=new WeakSet\(\);\n return!seen\.has\(el\)&&!!seen\.add\(el\)\}\n'
)


def share_once_helper(page: str, ui_js: str) -> str:
    """♿ #866: separate module scripts each carried ``function once``. Import the one in ui.js instead.

    A ``<template>`` copy stays, because that view can open on its own.
    """
    if page.count('function once(kind,el)') < 2:
        return page

    def rewrite_scripts(chunk: str) -> str:
        def swap(match: re.Match) -> str:
            body = match.group(2)
            if 'function once(kind,el)' not in body:
                return match.group(0)
            body = _ONCE_FN.sub('', body, count=1)
            if 'function once(kind,el)' in body:
                return match.group(0)
            if re.search(r'\bimport\s*\{[^}]*\bonce\b', body):
                return match.group(0)
            body = f'import {{once}} from "{ui_js}";\n' + body
            return match.group(1) + body + match.group(3)
        return re.sub(r'(<script\b[^>]*>)(.*?)(</script>)', swap, chunk, flags=re.S | re.I)

    # Leave template contents alone: a deferred view is its own document when opened alone.
    parts = []
    last = 0
    for found in re.finditer(r'<template\b[^>]*>.*?</template>', page, re.S | re.I):
        parts.append(rewrite_scripts(page[last:found.start()]))
        parts.append(found.group(0))
        last = found.end()
    parts.append(rewrite_scripts(page[last:]))
    return ''.join(parts)



def _chrome_catalogue(chrome: str) -> dict:
    """CHROME_TEXT from the shared chrome script, or an empty catalogue."""
    if 'CHROME_TEXT=' not in chrome:
        return {}
    brace, end = _chrome_text_span(chrome)
    data = json.loads(chrome[brace:end])
    return data if isinstance(data, dict) else {}


def restore_label_single_language(page: str, chrome: str) -> str:
    """♿ #866: /tools/ の「保存した JSON から戻す」は JSON がラテン文字なので、日本語だけの「保存した記録から戻す」にする.

    ``data-t="save-load"`` は 🌐 のときに語彙の文へ戻すので、``data-labels`` を付けてそちらを使わせる.
    """
    row = _chrome_catalogue(chrome).get('save-load')
    langs = ['ja', 'en', 'fr', 'es', 'pt', 'ar', 'zh', 'ru', 'id', 'de', 'sw']
    words = {'ja': '保存した記録から戻す'}
    if isinstance(row, list):
        for lang, word in zip(langs, row):
            if lang != 'ja':
                words[lang] = word
    else:
        words['en'] = 'Restore from a saved JSON'
    encoded = html.escape(json.dumps(words, ensure_ascii=False), quote=True)

    def swap(match: re.Match) -> str:
        tag = match.group(0)
        if '保存した JSON から戻す' not in tag:
            return tag
        tag = tag.replace('aria-label="保存した JSON から戻す"', 'aria-label="保存した記録から戻す"')
        tag = tag.replace('title="保存した JSON から戻す"', 'title="保存した記録から戻す"')
        if ' data-labels=' not in tag:
            if tag.endswith('/>'):
                tag = tag[:-2].rstrip() + f' data-labels="{encoded}" />'
            else:
                tag = tag[:-1] + f' data-labels="{encoded}">'
        return tag

    return _outside_script_and_style(page, lambda chunk: re.sub(r'<[a-zA-Z][^<>]*>', swap, chunk))



_VOID = {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
_TAG = re.compile(r'<!--.*?-->|</?([a-zA-Z][\w:-]*)\b[^>]*>', re.S)


def _attrs(tag: str) -> dict[str, str]:
    return {name: html.unescape(value) for name, value in re.findall(r'\s([\w:-]+)="([^"]*)"', tag)}


def _set_attr(tag: str, name: str, value: str) -> str:
    encoded = html.escape(value, quote=True)
    pattern = rf'\s{name}="[^"]*"'
    if re.search(pattern, tag):
        return re.sub(pattern, f' {name}="{encoded}"', tag, count=1)
    if tag.endswith('/>'):
        return tag[:-2].rstrip() + f' {name}="{encoded}" />'
    return tag[:-1] + f' {name}="{encoded}">'


def distinguish_duplicate_labels(page: str, language: str) -> str:
    """♿ #866: 同じ aria-label が並ぶ操作に、そのシートやページ送りの名前を ``aria-description`` で足す.

    ``aria-label`` と ``title`` は変えない。
    """
    protected = []
    def hide(match: re.Match) -> str:
        protected.append(match.group(0))
        return f'\x00{len(protected)-1}\x00'
    visible = _PROTECTED_MARKUP.sub(hide, page)

    labels = []
    for match in _TAG.finditer(visible):
        tag = match.group(0)
        if tag.startswith('</') or tag.startswith('<!--'):
            continue
        attrs = _attrs(tag)
        if 'aria-label' in attrs:
            labels.append(attrs['aria-label'])
    audit_duplicates = {
        '最初', 'ステップ', '最後', '前へ', '次へ', 'Close', '閉じる', 'Favorite', 'お気に入り', 'About', '自己紹介',
        'ステップ 1', 'ステップ 2', 'ステップ 3', 'ステップ 4', 'ステップ 5', 'ステップ 6',
    }
    duplicated = {label for label, count in Counter(labels).items() if count > 1 and label in audit_duplicates}

    stack: list[dict[str, str]] = []
    sheet_title: dict[str, str] | None = None
    last_heading = ''
    out = []
    last = 0
    for match in _TAG.finditer(visible):
        out.append(visible[last:match.start()])
        tag = match.group(0)
        last = match.end()
        name = (match.group(1) or '').lower()
        if tag.startswith('<!--'):
            out.append(tag)
            continue
        if tag.startswith('</'):
            if stack and stack[-1].get('name') == name:
                closed = stack.pop()
                if closed.get('sheet') == '1':
                    sheet_title = None
            out.append(tag)
            continue
        attrs = _attrs(tag)
        # sheet titles carry both languages
        if 'data-texts' in attrs and any(frame.get('title') == '1' for frame in stack):
            try:
                words = json.loads(attrs['data-texts'])
            except json.JSONDecodeError:
                words = {}
            if isinstance(words, dict) and ('ja' in words or 'en' in words):
                sheet_title = {k: str(v) for k, v in words.items()}
        context = None
        if 'aria-label' in attrs and attrs['aria-label'] in duplicated:
            label = attrs['aria-label']
            pager = None
            for frame in reversed(stack):
                if frame.get('pager'):
                    pager = json.loads(frame['pager'])
                    break
            if pager:
                context = dict(pager)
                pager_id = next((frame.get('pager_id') for frame in reversed(stack) if frame.get('pager_id')), '')
                if pager_id.startswith('chat-'):
                    context = {lang: f'{value} / chat' for lang, value in context.items()}
                kind = attrs.get('data-ui-pager-part') or ('dial' if name == 'input' and attrs.get('name') == 'page' else '')
                if attrs.get('data-ui-pager-to'):
                    kind = 'dot'
                kinds = {
                    'up': {'en': 'd-pad', 'ja': '十字キー'},
                    'down': {'en': 'd-pad', 'ja': '十字キー'},
                    'first': {'en': 'ends', 'ja': '端'},
                    'last': {'en': 'ends', 'ja': '端'},
                    'slider': {'en': 'slider', 'ja': 'スライダー'},
                    'dial': {'en': 'dial', 'ja': 'ダイヤル'},
                    'dot': {'en': 'dots', 'ja': '点'},
                    'prev': {'en': 'arrows', 'ja': '矢印'},
                    'next': {'en': 'arrows', 'ja': '矢印'},
                }
                extra = kinds.get(kind)
                if extra:
                    context = {lang: f"{value} / {extra.get(lang) or extra['en']}" for lang, value in context.items()}
                    for lang, word in extra.items():
                        context.setdefault(lang, word)
            elif label in {'Close', '閉じる', 'Favorite', 'お気に入り'} and (sheet_title or last_heading):
                context = dict(sheet_title) if sheet_title else {'ja': last_heading, 'en': last_heading}
                dialog_id = next((frame.get('dialog') for frame in reversed(stack) if frame.get('dialog')), '')
                owner = dialog_id.removesuffix('-manual').removesuffix('-sheet')
                if owner and owner not in {'home', 'tools-chat'}:
                    context = {lang: f'{value} / {owner}' for lang, value in context.items()}
            elif 'ui-door-card-open' in attrs.get('class', ''):
                context = {'en': 'open', 'ja': '開く'}
            elif name == 'div' and 'ui-door-card' in attrs.get('class', '').split():
                context = {'en': 'card', 'ja': 'カード'}
        if context:
            shown = context.get(language) or context.get('en') or context.get('ja') or ''
            shown = shown.strip()
            if shown and 'aria-description' not in attrs:
                tag = _set_attr(tag, 'aria-description', shown)
        out.append(tag)
        if name == 'h3' or any(frame.get('title') == '1' for frame in stack) or ('ui-sheet-title' in attrs.get('class', '').split()):
            close = visible.find('<', match.end())
            raw = visible[match.end():close if close >= 0 else match.end()]
            plain = html.unescape(re.sub(r'<[^>]+>', '', raw)).strip()
            if plain and any(frame.get('title') == '1' for frame in stack) or (plain and 'ui-sheet-title' in attrs.get('class', '').split()):
                if 'data-texts' not in visible[match.end():match.end()+120] and not (sheet_title and sheet_title.get('en') != sheet_title.get('ja')):
                    sheet_title = {'ja': plain, 'en': plain}
            if plain and name == 'h3':
                last_heading = plain
        if name not in _VOID and not tag.endswith('/>'):
            frame = {'name': name}
            if 'data-ui-pager' in attrs and 'data-labels' in attrs:
                frame['pager'] = attrs['data-labels']
            elif 'data-ui-pager' in attrs and attrs.get('aria-label'):
                frame['pager'] = json.dumps({'ja': attrs['aria-label'], 'en': attrs['aria-label']}, ensure_ascii=False)
            if 'ui-sheet-title' in attrs.get('class', '').split() or attrs.get('id', '').endswith('-title'):
                frame['title'] = '1'
            if name == 'dialog' or 'ui-sheet' in attrs.get('class', '').split():
                frame['sheet'] = '1'
                if attrs.get('id'):
                    frame['dialog'] = attrs['id']
            if 'data-ui-pager' in attrs and attrs.get('id'):
                frame['pager_id'] = attrs['id']
            stack.append(frame)
    out.append(visible[last:])
    result = ''.join(out)
    for index, block in enumerate(protected):
        result = result.replace(f'\x00{index}\x00', block)
    return result




def japanese_tools_labels(page: str) -> str:
    """♿ #866: the Japanese tools screen uses Japanese names for controls that were English.

    Only markup is rewritten. Strings inside ``<script>`` and ``<style>`` stay as they are.
    """
    def swap(match: re.Match) -> str:
        attr, value = match.group(1), html.unescape(match.group(2))
        target = _TOOLS_LABEL_JA.get(value)
        if not target:
            return match.group(0)
        return f' {attr}="{html.escape(target, quote=True)}"'

    return _outside_script_and_style(page, lambda chunk: re.sub(r' (aria-label|title)="([^"]*)"', swap, chunk))


def not_found_page(root: Path = ROOT) -> bytes:
    """The not-found view's TOON copy, with links resolved from canonical public services."""
    from pswlib import page as psw_page
    data = _front_module().manuscript(root).get('not_found')
    valid_text = lambda value: isinstance(value, str) and bool(value.strip())
    if not isinstance(data, dict) or set(data) != {'title', 'heading', 'links'} or not all(valid_text(data[key]) for key in ('title', 'heading')):
        raise ValueError('not_found requires title, heading and links')
    links = data['links']
    if not isinstance(links, list) or len(links) != 2 or not all(
        isinstance(row, dict) and set(row) == {'label', 'service'} and valid_text(row['label'])
        and row['service'] in ('pages', 'tools') for row in links
    ) or {row['service'] for row in links} != {'pages', 'tools'}:
        raise ValueError('not_found links name the pages and tools services once')
    services = json.loads((root / 'services.json').read_text(encoding='utf-8'))['services']['portfolio']
    site = services['pages']['url'].rstrip('/') + '/'
    if urlsplit(site).scheme != 'https' or not urlsplit(site).netloc or services['tools']['url'] != site + 'tools/':
        raise ValueError('not_found requires the canonical HTTPS pages and tools addresses')
    buttons = ' '.join(f'<a class="ui-button" href="{html.escape(services[row["service"]]["url"])}">{html.escape(row["label"])}</a>' for row in links)
    return psw_page.render_document(
        title=data['title'], stylesheets=(site + 'tools/vendor/pswb/css/core.css',),
        trusted_html=f'<main class="ui-page"><h1>{html.escape(data["heading"])}</h1><p>{buttons}</p></main>').encode('utf-8')


def _write_site(output: Path, root: Path, generated: dict[str, bytes]) -> None:
    """Assemble the site from the assets and local panels already verified in this build."""
    import pysaiyanweboo as ui
    from pswlib.doors import stamp_page_size
    samples = recorded_samples(output)
    if not (output / GUIDE_DEMO_RECEIPT).is_file() and (root / GUIDE_DEMO_SOURCES).is_file():
        record_guide_demos(output, root, local_only=True)
    snapshot = _front_snapshot(root, samples, recorded_guide_demos(output))
    index_file = output / CHAT / 'index.json'
    if index_file.is_file():
        metadata = json.loads(index_file.read_text(encoding='utf-8')).get('generated_guides', {})
        for path, receipt in metadata.items():
            data = generated.get(path)
            if data is None or len(data) != receipt['bytes'] or hashlib.sha256(data).hexdigest() != receipt['sha256']:
                raise ValueError(f"recorded guide differs from generated output: {path}")
    payload = {**generated, **render_front(root, samples, snapshot=snapshot), **card_parts(ui, output, recorded=True)}
    own = {key: (payload.pop(key), None) for key in [key for key in payload if '#' in key]}   # 🧰 every #name is a panel
    panels = {**own, **tool_panels(output, root)}
    music = load_module("publish_composition", "scripts/publish_composition.py")
    if "tools/#listen-compose" in panels:   # 🎵 the listen panel holds the composer: its player and its song model
        rooms = _rich().room_bundles(music.python_sources(root), 'tools/listen/python.json')
        payload[music.PLAYER] = music.audition_js(_chat().RUNTIME['pyodide'], [posixpath.relpath(room, posixpath.dirname(music.PLAYER)) for room in [*rooms, 'tools/audio/python.json']]).encode()
        payload.update({name: text.encode() for name, text in _rich().room_files(rooms).items()})
        payload['tools/audio/python.json'] = _rich().waveform_room_bundle().encode()
    site = _site_url().rstrip('/') + '/'                                  # 🗺️ what a crawler may read and where the pages are
    pages = [site + (posixpath.dirname(name) + '/' if posixpath.dirname(name) else '')
             for name in sorted({*payload, SHELL_PAGE}) if posixpath.basename(name) == 'index.html']
    payload['robots.txt'] = f'User-agent: *\nAllow: /\nSitemap: {site}sitemap.xml\n'.encode()
    # 🧭 GitHub Pages serves /404.html for any missing address, at any depth: its links are whole addresses (#868)
    payload['404.html'] = not_found_page(root)
    xml = _rich()._module('portfolio_xml_structure', ROOT / 'vendor/ironlib/xml_structure.py')   # 🌳 XML is Ironmate's to write
    element = lambda name, children, **attributes: {'kind': 'element', 'name': name, 'attributes': attributes, 'children': children}
    payload['sitemap.xml'] = b'<?xml version="1.0" encoding="UTF-8"?>\n' + xml.structure_to_xml({'schema': xml.SCHEMA, 'children': [
        element('urlset', [element('url', [element('loc', [{'kind': 'text', 'text': page}])]) for page in pages],
                xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')]}) + b'\n'
    shell = render_shell(ui, panels, samples, doors=snapshot[1], files=payload)   # 🪶 the heavy views beside it, as files
    front, tools, shared = share_site_scripts(payload['index.html'].decode('utf-8'), shell.decode('utf-8'))
    front, tools, shared_styles = share_site_styles(_chrome_startup_at_head_end(front), _chrome_startup_at_head_end(tools))
    payload['index.html'] = front.encode('utf-8')
    payload.update(shared)
    payload.update(shared_styles)
    shell = tools.encode('utf-8')
    payload[SHELL_PAGE] = honest(shell, output, payload)
    for name, text in _rich().room_files(_rich().room_bundles(save_sources(root), SAVE_SOURCES)).items():
        payload[name] = text.encode()                                   # 🐍 beside the screen: fetched on the first 📄 📊
    chrome = payload.get(CHAT_CHROME_FILE, b'').decode('utf-8')
    payload['index.html'] = stamp_page_size(english_front_labels(reduced_motion_posters(payload['index.html'].decode('utf-8'), output), chrome)).encode('utf-8')
    front_page = share_once_helper(payload['index.html'].decode('utf-8'), './tools/vendor/pswb/js/ui.js')
    payload['index.html'] = stamp_page_size(distinguish_duplicate_labels(front_page, 'en')).encode('utf-8')
    tools_page = japanese_tools_labels(payload[SHELL_PAGE].decode('utf-8'))
    tools_page = restore_label_single_language(tools_page, chrome)
    tools_page = tools_page.replace(
        "far.innerHTML=text;far.removeAttribute('data-src')",
        "const parsed=new DOMParser().parseFromString(text,'text/html');far.content.replaceChildren(...parsed.head.childNodes,...parsed.body.childNodes);far.removeAttribute('data-src')",
    )
    tools_page = share_once_helper(tools_page, './vendor/pswb/js/ui.js')
    payload[SHELL_PAGE] = stamp_page_size(distinguish_duplicate_labels(tools_page, 'ja')).encode('utf-8')
    views = posixpath.dirname(SHELL_PAGE) + '/views/'
    for name, data in list(payload.items()):
        if name.startswith(views) and name.endswith('.html'):
            payload[name] = distinguish_duplicate_labels(japanese_tools_labels(data.decode('utf-8')), 'ja').encode('utf-8')
    if any(payload.get(name) != generated[name] for name in (*SHARED_ASSET_PATHS, ASSET_RECEIPT)):
        raise ValueError('site assembly replaced shared assets or their receipt')
    if not _rich().site_archive_is_grade_projection() and generated.get('docs/site.toon') != _rich().site_toon_bytes(root):
        raise ValueError('site archive source changed during build')
    for name, data in payload.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


HONESTY_SLOT = '<p>🪞 ここに、ビルドのたびに測った結果が入ります。</p>'


def _honesty_needs_context(kind: str, written: bool, error: Exception) -> bool:
    """Only a documented host requirement is a specification limitation, not an arbitrary rendering failure."""
    messages = {
        'grid-height': '3D figures require an explicit Plotly host',
        'xyz': '3D figures require an explicit Plotly host',
        'structure': '3D figures require an explicit Plotly host',
        'graph': '3D figures require an explicit Plotly host',     # (dims: 3 only: a 2D one that fails is still said)
        'spatial': '3D figures require an explicit Plotly host',
        'app': 'TOON fence requires exactly one renderer key',   # 🧰 the app's own TOON follows its id
        'gather': 'TOON renderer is not selected by the host',
        'blocks': 'quiz requires a page host; not a static fragment block',
    }
    return written and isinstance(error, ValueError) and messages.get(kind) == str(error)


def _honesty_toon_kinds(text: str) -> Counter:
    """Count the TOON fences the Markdown renderer would delegate, not nested literal examples."""
    import markdown as md
    counts = Counter()

    def encounter(body):
        named = re.match(r'\s*([\w-]+)\s*[\[:{]', body)
        counts[named[1] if named else '(式)'] += 1
        return ''

    md.markdown_to_html(text, raw_html=False, definition_lists=True,
                        fence_renderers={'toon': encounter}, **_rich().notation_options())
    return counts


def _honesty_view_body(shell: str, name: str, output: Path, payload: dict[str, bytes]) -> str | None:
    """🧰 The published markup of one ``#name`` view: a ``<template>``, the 🪶 file it names, or 🏠 the home view's own body.
    A checklist inside the view also closes a ``<section>``, so the view ends at its own ``</template></section>``."""
    found = re.search(rf'<section id="{re.escape(name)}"[^>]*\bdata-ui-view\b[^>]*>', shell)
    if not found:
        return None
    start = found.end()
    if shell.startswith('<template', start):
        held = re.match(r'<template(?: data-src="([^"]*)")?>(.*?)</template>', shell[start:], re.S)
        if not held:
            return None
        if held[1]:
            address = posixpath.normpath(posixpath.join(posixpath.dirname(SHELL_PAGE), html.unescape(held[1])))
            data = payload.get(address)
            if data is None:
                path = output / address
                data = path.read_bytes() if path.is_file() else b''
            return data.decode('utf-8')
        return held[2]
    depth, at = 1, start
    for tag in re.finditer(r'</?section\b[^>]*>', shell[start:]):
        depth += -1 if tag[0].startswith('</') else 1
        if depth == 0:
            return shell[start:start + tag.start()]
        at = tag.end()
    return shell[start:]


def _honesty_stretch(honesty, body: str) -> dict:
    """📏 One view's length as it opens: a sheet (🗒️ a world's side panel) is closed, and of the worlds and of a runbook's panels one shows."""
    return {**honesty.stretch(body, shut=('ui-sheet',), turns=('data-world-space', 'data-ui-choice-panel')),
            'whole': honesty.stretch(body, whole=True)}


def _honesty_views(shell: str, output: Path, payload: dict[str, bytes], honesty) -> list[dict]:
    """🪞 Each ``#name`` view of the screen, measured with ``honesty.stretch``: a 🪶 deferred view from the file ``payload``
    already holds, a framed view from its ``srcdoc`` (``stretch`` reads that). 🪞 The honesty view is still the manuscript
    before this build's write-up is put in, so it is marked ``partial``."""
    titles = {tool['id']: tool['title'] for tool in _front_module().portal_tools()}
    titles.setdefault('home', '🧰 Tools')
    views = []
    for found in re.finditer(r'<section id="([\w-]+)"[^>]*\bdata-ui-view\b', shell):
        name = found[1]
        body = _honesty_view_body(shell, name, output, payload)
        if body is None:
            continue
        views.append({'id': name, 'title': titles.get(name, name),
                      'deferred': bool(re.search(
                          rf'<section id="{re.escape(name)}"[^>]*\bdata-ui-view\b[^>]*><template data-src="', shell)),
                      'partial': name == 'honesty', 'unbuilt': '⏸' in body[:500],
                      **_honesty_stretch(honesty, body)})
    return views


def _honesty_sections(fragment: str) -> str:
    """🧭 The write-up one section at a time, as 📗 the handbook's: a nav made from its ``h2`` (so neither can miss a section), each
    with the address ``#honesty-<its words>``, its counts left out so that a link to it outlives a build."""
    import markdown as md
    from pswlib import render_market as market
    rich, items = _rich(), []

    def named(heading):
        icon, label = html.unescape(heading[1]).split(' ', 1)
        address = 'honesty-' + md.slugify(re.sub(r' *\d+/\d+$', '', label))
        items.append({'icon': icon, 'label': label, 'href': '#' + address})
        return f'<h2 id="{address}">{heading[1]}</h2>'

    body = re.sub(r'<h2>([^<]+)</h2>', named, fragment)
    nav = {'type': 'nav', 'look': 'sticky sections', 'label': '測った結果の見出し', 'items': items}
    return market.nav_sections(rich.render_fragment(rich.toon_fence('blocks', [nav]), build_time={}) + body)


def honest(shell: bytes, output: Path, payload: dict[str, bytes]) -> bytes:
    """🪞 セルフ正直工房's page with what this build measured (scripts/honesty.py) in place of its one line that says so: the
    files already staged in ``output`` and the ones about to be written, the screen itself as it is before this is put in."""
    from pswlib import page as psw_page
    import ascii_artist as aa
    import markdown as md
    from pswlib import render_market as market
    rich, honesty = _rich(), load_module('honesty', 'scripts/honesty.py')
    page = shell.decode('utf-8')
    if page.count(HONESTY_SLOT) != 1:           # 📶 a level of the manuscript without its prose (--gradation) has no line to fill
        if HONESTY_SLOT in page:
            raise ValueError('🪞 the honesty page keeps one line for what the build measured')
        return shell
    scores = measure_page_centrality(payload['index.html'].decode('utf-8'), published_tools_html(page, payload))
    centrality = centrality_table(scores)
    files = {path.relative_to(output).as_posix(): path.read_bytes() for path in sorted(output.rglob('*')) if path.is_file()}
    files |= payload | {SHELL_PAGE: shell}
    # 🧩 the kinds the handbook and 🗃️'s catalogue show as written only (inside a 4-backquote fence), and what each needs around it to be drawn
    solid = '立体の図。Plotly を載せたページだけで描ける'
    needs = {'grid-height': solid, 'xyz': solid, 'structure': solid, 'graph': solid, 'spatial': solid,
             'app': '道具を置く場所の印。ページを組むときに道具そのものへ置き換わる',
             'gather': 'ほかの原稿を集める印。ビルドのときにその中身へ置き換わる',
             'blocks': 'クイズを含むページ部品。対話用のページホストで描く'}
    drawn, context, unsupported = [], set(), set()
    for ticks, lang, body in rich.FENCE.findall(rich.preset_documents(paths=(rich.SOURCE,))[rich.SOURCE] + rich.catalogue()):
        written = len(ticks) > 3                               # 📄 a sample shown as written: tried, and not counted in 📏
        for sample in ([found[2] for found in rich.FENCE.findall(body) if found[1].strip() == 'toon'] if written
                       else [body] * (lang.strip() == 'toon')):
            named = re.match(r'\s*([\w-]+)\s*[\[:{]', sample)
            kind = named[1] if named else '(式)'
            try:
                output_html = rich.render_fragment(f'```toon\n{sample}```\n', build_time={})
            except Exception as error:                         # 🚧 said, not hidden: only the known host requirement is context
                known = _honesty_needs_context(kind, written, error)
                if known and kind == 'blocks':
                    # A static-fragment rejection alone does not prove the nested quiz is well formed.
                    # Validate the exact written sample in its canonical page host, without publishing another page.
                    try:
                        data = rich._toon().parse_toon(sample)
                        psw_page.page_document({'schema': psw_page.PAGE_SCHEMA, 'title': '手引きの検証', 'blocks': data['blocks']})
                    except Exception:
                        known = False
                (context if known else unsupported).add(kind)
            else:
                drawn += [] if written else [(kind, sample, output_html)]
    cards = [card for card in _front_module().portal_tools() if 'source' in card]
    alone = sum(card.get('make') == 'tools/rich_markdown.py:manuscript_panel' for card in cards)
    # ✍️ count Markdown TOON fences eligible for rendering in docs/, except the samples of the handbook and of 🗃️'s catalogue.
    used = sum((_honesty_toon_kinds(rich.manuscript_source(path.relative_to(ROOT).as_posix(), ROOT))
                for path in sorted((ROOT / 'docs').rglob('*.md'))), Counter())
    used.subtract(_honesty_toon_kinds(rich.read(rich.SOURCE)))
    used.subtract(_honesty_toon_kinds(rich.catalogue()))
    if any(count < 0 for count in used.values()):
        raise ValueError('handbook TOON count exceeds the manuscript count')
    observed_path = ROOT / 'api/honesty.json'
    observed = json.loads(observed_path.read_text(encoding='utf-8')) if observed_path.is_file() else None
    report, gains = honesty.measure(files), honesty.gain(drawn)
    views = _honesty_views(page, output, payload, honesty)
    keys = ('h2', 'h3', 'p', 'tr', 'details', 'text', 'folded', 'bytes')
    before, rest = page.split(HONESTY_SLOT)
    owed, rest = rest[:(end := rest.index('</article>'))], rest[end:]         # 🧱 what the manuscript itself says after the line is a section too

    def written(views):
        text = honesty.manuscript(report, gains, sorted(unsupported),
                                  {'all': len(cards), 'manuscript': alone}, dump=rich._toon().dump_toon,
                                  context=[(kind, needs[kind]) for kind in needs if kind in context],
                                  used=dict(used), observed=observed, views=views)
        fragment = market.scroll_markdown_tables(rich.render_fragment(text, build_time={}))
        fragment = _honesty_sections(fragment + centrality + owed)
        css = (market.fragment_css(fragment, ascii_artist=aa) + rich.notation_css(fragment, md)
               # 📐 a card is as wide as a checklist needs, a table keeps each row on one line and its first column in sight, the ✏️ takes no column
               + '#honesty .markdown-card{flex-basis:min(416px,100% - 32px)}#honesty .markdown-card>figure{margin:0;padding:0;border:0}'
               '#honesty .markdown-card>figure svg{max-width:100%!important;height:auto}'
               '#honesty [data-ui-scroll=table] > table.ui-table{table-layout:auto;width:max-content;min-width:100%;max-width:none}'
               '#honesty [data-ui-scroll=table] :is(th,td){padding-inline:8px}'
               '#honesty [data-ui-scroll=table] > table.ui-table :is(th,td){white-space:nowrap}'
               '#honesty [data-ui-scroll=table] tr>:first-child{position:sticky;inset-inline-start:0;background:var(--ui-bg)}'
               '#honesty .manuscript-panel{display:block}#honesty .manuscript-edit{text-align:end;line-height:24px}')
        filled = before + fragment + rest
        return filled if not css or css in filled else filled.replace('</head>', f'<style>{css}</style></head>', 1)

    filled = page
    for _ in range(3):                                         # 🪞 the honesty view grows by what it writes about itself
        filled = written(views)
        measured = _honesty_stretch(honesty, _honesty_view_body(filled, 'honesty', output, payload) or '')
        current = next(view for view in views if view['id'] == 'honesty')
        if not current.get('partial') and all(current[key] == measured[key] for key in keys):
            break
        current.update(measured)
        current['partial'] = False
    else:
        filled = written(views)
    from pswlib.doors import stamp_page_size
    return stamp_page_size(filled).encode('utf-8')                     # 📦 the screen grew by what it says about itself


def copy_source(output: Path, root: Path = ROOT) -> None:
    """Copy the static files served verbatim. Generated and recorded assets can share this output tree."""
    root = root.resolve()
    validate_output(output, root)
    sources = [root / name for name in PUBLIC_SOURCE_FILES]
    for source in sources:
        if not source.is_file() or source.resolve() != source:
            raise ValueError(f'expected a regular public file: {source.relative_to(root)}')

    for source in sources:
        target = output / source.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def _stage_source_commit(root: Path):
    """A clean actual Git checkout, never an environment-provided or derived-source SHA."""
    if not (root / '.git').exists():
        return None
    import gh_identity
    try:
        actual = gh_identity.local_identity(cwd=str(root), env={})
    except (gh_identity.Error, OSError, ValueError):
        return None
    return actual['sha'] if actual['source'] == 'git' and actual['dirty'] is False else None


def _save_stage_work(root: Path, work):
    """One aggregate diagnostic for the actual stage, outside the published file manifest."""
    evidence = root / 'test-results' / 'work'
    receipt = work.receipt()
    if receipt['source_commit_sha'] is not None and receipt['source_commit_sha'] != _stage_source_commit(root):
        receipt['source_commit_sha'] = None   # a changed/dirty checkout is not an exact source observation
    try:
        evidence.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=evidence,
                                         prefix='site-pages-', suffix='-work-receipt.json', delete=False) as handle:
            json.dump(receipt, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write('\n')
    except OSError:
        print('work observation receipt unavailable', file=sys.stderr)


def _preserve_level_work(source: Path, root: Path, level: str):
    """The derived source tree is temporary; preserve its observed receipt in the existing evidence area."""
    for receipt in sorted((source / 'test-results' / 'work').glob('*work-receipt.json')):
        if not receipt.is_file() or receipt.is_symlink():
            continue
        target = root / 'test-results' / 'work' / f'{level}-{receipt.name}'
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with receipt.open('rb') as incoming, target.open('xb') as outgoing:
                shutil.copyfileobj(incoming, outgoing)
        except OSError:
            print('derived work observation receipt unavailable', file=sys.stderr)


def stage(output: Path, root: Path = ROOT) -> None:
    """Stage public files and keep a separate advisory for executed classification work."""
    from errlib.vital_monitor import WorkObservation
    validate_output(output, root)
    work = WorkObservation(source_commit_sha=_stage_source_commit(root))
    try:
        with _site_build_input(root), _rich().observe_site_classification(work):
            generated = generate(root)  # Verify provenance before copying anything; keep the exact generated bytes.
            copy_source(output, root)
            stage_tools(output, root)   # 🧰 first: the screen takes in the tools that are its panels
            _write_site(output, root, generated)
    finally:
        _save_stage_work(root, work)  # Advisory only: do not replace the actual stage success/failure.


def stage_once(output: Path, root: Path = ROOT) -> Path:
    """🧵 Stage the site (``stage``) into ``output`` for a test process, and return it. In a GitHub Actions job the site is
    generated once: the first process to ask stages it under a lock into a folder in the temporary directory named by the run,
    its attempt and the job, and every process (the front page's rounds, the maps and the chat beside them; the static plan's
    workers) copies that folder into its own ``output``, so each may still change its copy (the front page rewrites
    index.html's default mode) without another process seeing it. The runner is thrown away after the job, so it is never stale."""
    if not os.environ.get('GITHUB_RUN_ID'):
        stage(output, root)
        return output
    import fcntl
    job = '-'.join(os.environ.get(name, '') for name in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_JOB'))
    shared = Path(tempfile.gettempdir()) / f'portfolio-site-{job}'
    with open(f'{shared}.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not shared.is_dir():                    # 🔒 staged beside it, then renamed: a folder that exists is whole
            partial = Path(f'{shared}.partial')
            shutil.rmtree(partial, ignore_errors=True)
            stage(partial, root)
            partial.rename(shared)
    shutil.copytree(shared, output, dirs_exist_ok=True)
    return output


@contextmanager
def _stage_source_copy(root):
    """One isolated source copy for explicit alternate builds; share the pinned test dependencies."""
    with tempfile.TemporaryDirectory(prefix='portfolio-source-') as temporary:
        copy = Path(temporary) / 'source'
        shutil.copytree(root, copy, symlinks=True, ignore=shutil.ignore_patterns(
            '.git', '.venv', '.test-deps', 'node_modules', 'test-results', 'reports', '_site', '__pycache__'))
        if (root / '.test-deps').is_dir():
            (copy / '.test-deps').symlink_to((root / '.test-deps').resolve(), target_is_directory=True)
        yield copy


def stage_site_toon(output: Path, manuscript: Path, root: Path = ROOT) -> None:
    """Explicitly build a native TOON manuscript in the existing staging layout, never overwrite the authored file."""
    validate_output(output, root)
    if output.resolve().is_relative_to(root.resolve()):
        raise ValueError('site TOON stage output must be outside the source snapshot')
    limit = _rich().MANUSCRIPT_MIB * 2 ** 20
    with manuscript.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('site TOON is too large')
    restored = _rich().import_site_archive(raw.decode('utf-8'), _rich().site_archive_paths(root))
    with _stage_source_copy(root) as copy:
        for path, text in restored.items():
            target = copy / path
            if not target.is_file() or target.resolve() != target:
                raise ValueError('archive target is not an existing regular manuscript')
            target.write_bytes(text.encode('utf-8'))
        # Refresh only the tracked manifest and README projections in the isolated source copy.
        for path in ('manifest.webmanifest', 'README.md'):
            target = copy / path
            if not target.is_file() or target.resolve() != target:
                raise ValueError('derived target is not an existing regular file')
        subprocess.run([sys.executable, str(copy / 'scripts/project_pages.py'), '--refresh-content'],
                       check=True, cwd=copy)
        # Normal generation derives both public guide formats from these isolated authored worlds.
        subprocess.run([sys.executable, str(copy / 'scripts/project_pages.py'), '--stage', str(output.resolve())],
                       check=True, cwd=copy)


def stage_gradation(output: Path, level: str, root: Path = ROOT) -> None:
    """📶 Stage the site with every 🧰 page's manuscript (docs/site.md) cut to one ``level`` of its gradation
    (tools/rich_markdown.py ``gradation``, from bare to everything). It is staged from a copy of the source by that copy's own
    ``--stage``, so the tree stays as written; checkouts the tools are built from (.test-deps) are shared, not copied."""
    if level not in _rich().GRADATION:
        raise ValueError(f'📶 a level of {_rich().GRADATION}: {level!r}')
    validate_output(output, root)
    with _stage_source_copy(root) as copy:
        rich, wired = _rich(), _front_module().wiring(_front_module().manuscript(root), root)
        tools = {rich.read(tool['source'], root) for tool in wired.values() if 'source' in tool}
        authored = rich.site_source(root)
        authored_file = copy.parent / 'authored-site.md'
        authored_file.write_bytes(authored.encode('utf-8'))
        pages = rich.site_split(authored)
        def graded_page(page):
            if page not in tools:
                return page
            graded = rich.gradation(page, level)
            if 'simulation' in rich.app_named(page):
                from scripts.pocket_lab import project_graded_categories
                graded = project_graded_categories(page, graded)
            return graded
        (copy / rich.SITE).write_text(rich.site_join(graded_page(page) for page in pages), encoding='utf-8')
        try:
            subprocess.run([sys.executable, str(copy / 'scripts/project_pages.py'), '--stage', str(Path(output).resolve()), '--derived-grade', str(authored_file)],
                           check=True, cwd=copy)
        finally:
            _preserve_level_work(copy, root, level)


README_TOOLS = ('<!-- 🧰 tools: --refresh-content writes this table from the cards (front_page.py PORTAL) -->', '<!-- /🧰 tools -->')


def tools_readme() -> str:
    """One row per tool: purpose, assembly location, declared providers and links from the same PORTAL card."""
    front = _front_module()
    heading, here = _site()['readme'], _site()['this_site']
    rows = ['| ' + ' | '.join(heading) + ' |', '|' + ' --- |' * len(heading)]
    for card in front.PORTAL:
        makers = []                                                         # 🗂 a card that holds tools: where each of them is put together
        for tool in [tool for tool in front.portal_tools() if tool is card or tool in card.get('with', ())] or [card]:
            maker = (tool['build']['repository'].split('/')[1] if 'build' in tool else here if card['links'][0][1].startswith('./')
                     else ' · '.join(card.get('from', ())) or '—')             # 🧭 a page elsewhere: its own repository
            makers.append(here if tool.get('build', {}).get('run') == ('portfolio:slide-studio',) else maker)
        maker = ' · '.join(dict.fromkeys(makers))
        providers = ' · '.join(card.get('from', ())) or '—'
        links = ' · '.join(f'[{label.removesuffix(" →")}]({urljoin(front._site_url, href)})' for label, href in card['links'])
        description = card['text'] or ' / '.join(dict.fromkeys(tool['text'] for tool in card.get('with', ()) if tool.get('text')))
        rows.append(f"| {card['title']} | {description} | {maker} | {providers} | {links} |")
    return '\n'.join(rows)


def refresh_content(root: Path = ROOT) -> tuple[str, ...]:
    """Refresh the checked-in manifest description and README table from the manuscript."""
    verify_pin(installed_commit(), root)
    public_data = _front_module().public_json(root)
    files = {}
    manifest = root / 'manifest.webmanifest'
    if manifest.is_file():
        # The icon, scope and app identity stay in the manifest; the description
        # is the same profile headline as the front page's metadata.
        record = json.loads(manifest.read_text(encoding='utf-8'))
        record['description'] = json.loads(public_data['profile.json'])['headline']
        files['manifest.webmanifest'] = json.dumps(record, ensure_ascii=False, indent=2) + '\n'
    readme = root / 'README.md'
    if readme.is_file():
        text = readme.read_text(encoding='utf-8')
        start, end = (text.index(mark) for mark in README_TOOLS)
        files['README.md'] = text[:start + len(README_TOOLS[0])] + '\n' + tools_readme() + '\n' + text[end:]
    for name, text in files.items():
        (root / name).write_text(text, encoding='utf-8')
    return tuple(files)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='write the generated assets under this directory')
    parser.add_argument('--copy-source', type=Path, metavar='DIR', help='copy the static files served verbatim by Pages')
    parser.add_argument('--stage', type=Path, help='write the whole site (source tree plus generated assets) under this directory')
    parser.add_argument('--site-toon', type=Path, metavar='FILE', help='with --stage, build this structured TOON in an isolated source copy')
    parser.add_argument('--derived-grade', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--gradation', choices=_rich().GRADATION, metavar='LEVEL',
                        help=f"📶 with --stage: every 🧰 page's manuscript cut to LEVEL ({' / '.join(_rich().GRADATION)})")
    parser.add_argument('--refresh-content', action='store_true',
                        help="rewrite the manifest description from the canonical front data and the README's 🧰 table from the cards")
    parser.add_argument('--record-samples', type=Path, metavar='DIR',
                        help="🎥 record a moving sample of every repository's Pages and of every 🧰 Tools card's page under DIR/media/pages/ (Chromium; best effort)")
    parser.add_argument('--record', type=Path, metavar='DIR',
                        help="📼 what is recorded at deploy time, under DIR (guide demos, each card's record: 💬 media/chat/), and 🧰 the tools the cards build from other repositories' default branches (DIR/tools/<id>/)")
    args = parser.parse_args(argv)
    if args.derived_grade:
        if not args.stage or any((args.site_toon, args.gradation, args.output, args.copy_source, args.refresh_content, args.record_samples, args.record)):
            parser.error('--derived-grade requires only --stage')
        source = args.derived_grade.resolve()
        if source != ROOT.parent / 'authored-site.md' or not source.is_file() or args.derived_grade.is_symlink():
            parser.error('expected the isolated grade original')
        with _rich().site_archive_grade_projection(source.read_bytes().decode('utf-8')):
            stage(args.stage)
        return
    if args.site_toon:
        if not args.stage or any((args.gradation, args.output, args.copy_source, args.refresh_content, args.record_samples, args.record)):
            parser.error('--site-toon requires only --stage')
        stage_site_toon(args.stage, args.site_toon)
        return
    for target in (args.output, args.stage, args.copy_source):
        if target:
            validate_output(target)
    if args.copy_source:
        copy_source(args.copy_source)
    if args.record_samples:
        # 🎥 this portfolio too: its card shows the front page as Pages serves it now (the deploy before this one), and so do the 🧰 Tools
        tools = tools_samples()
        print('\n'.join(record_samples(args.record_samples, {**pages_urls(), **{name: urls for name, (urls, _) in tools.items()}},
                                       captions={name: title for name, (_, title) in tools.items()},
                                       taps={f'tools/{card["id"]}': card['tap'] for card in _front_module().PORTAL if 'tap' in card},
                                       stand_ins={name: sample_stand_in(title) for name, (_, title) in tools.items()})))
    if args.record:
        print('\n'.join(record(args.record)))
    if args.refresh_content:
        print(json.dumps(refresh_content(), indent=2))
    if args.output:
        build(args.output)
    if args.gradation and not args.stage:
        parser.error('--gradation goes with --stage DIR')
    if args.stage:
        stage_gradation(args.stage, args.gradation) if args.gradation else stage(args.stage)
    if not (args.refresh_content or args.output or args.stage or args.copy_source or args.record_samples or args.record):
        parser.error('give --output DIR, --stage DIR, --refresh-content, --record DIR and/or --record-samples DIR')


if __name__ == '__main__':
    raise SystemExit(main())
