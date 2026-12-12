"""Generate the shared browser assets from the locked PySaiyanWeBoo dependency (main).

The generator is the ``pysaiyanweboo`` module from the ``pages`` dependency group (a git dependency following main,
resolved to one commit in ``uv.lock``; ``uv run --locked --only-group pages`` installs it). ``pswb-assets.lock.json`` records that commit and the
SHA-256 of every output, so a build fails closed when the installed module is not the
pinned commit or when its output drifted from the lock. The generated files are not kept in git: ``--output DIR``
writes them (Pages overlays them on its build), ``--stage DIR`` writes the whole site for tests and local previews,
and ``--refresh-lock`` rewrites the lock after ``uv lock --upgrade-package pysaiyanweboo``.

The 🧰 Tools cards (scripts/front_page.py ``PORTAL``) list the practical pages, each one working on what the visitor brings:
the 💬 cross-repo chat (scripts/chat.py, run by Pyodide in the page; its card's ``record`` indexes the other repositories at deploy
time, ``--record``) and PySaiyanWeBoo's own tool documents (🧾 the JUnit reader, which shares a bounded summary with the chat), published with
the portfolio's shortcut label and icons, and 🪐 the world (scripts/world.py: the village, 🏫 the school, 🗼 the parallel
cities and the other areas in the screen's #worlds panel). Repository guides retain their features and verification; the Portfolio
publishes the registered public GIF demonstrations from pinned original guide specs, separately from CI evidence.

🧰 Every tool, built here or in another repository, is a #panel of one screen, ``tools/index.html`` (``render_shell``): this
site's own are made by the function each card names (``make``: ``card_parts``, hash-locked, keyed ``folder/#name``), the others'
are built in their folders (``build``, at deploy time: ``--record``), and none is published as a page of its own. One card places
a tool everywhere: its #panel, 🚪, 🏠, its folder, README's table and what is recorded for it. The two
pages (the site and the screen) share one chrome, ``add_site_chrome()``: 🧰 PySaiyanWeBoo's board with the clock, 🏠 ⭐ ⚙️ and
each page's own ☰ ⋯, and 🚪 its Door-to-Door, every page one step from the front page as a footer pull-down (``front_doors()``).
``load_module()`` loads a file of this repository by path (a sibling script or a vendored module) without touching ``sys.path``.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import functools
import hashlib
import html
import importlib.util
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType
import posixpath
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
ASSET_BASE = 'tools/vendor/pswb/'
# 📄 HTML import now shares core.css through the pinned provider's html_import_files contract.
ASSETS = ('js/navigation.js', 'js/ui.js', 'js/records.js', 'js/current-item.js', 'js/coordinates.js', 'js/async-task.js', 'js/studio-audio.js', 'js/media-timeline.js', 'js/nli-judge.js', 'js/local-model.js')   # 📜 the modules a page or a tool imports
# 🎨 one sheet per page: the top's core.css (tokens, base, components, modern), the Tools screen's bundle.css (every sheet)
STYLESHEET_BUNDLES = {'css/bundle.css': 'bundled_css', 'css/core.css': 'core_css'}
DISTRIBUTION = 'pysaiyanweboo'
HTML_IMPORT_MODULE = 'tools/html-import/extract.mjs'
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
    'assets/brand/favicon-16x16.png',
    'assets/brand/favicon-32x32.png',
    'assets/brand/favicon-48x48.png',
    'assets/brand/myon-profile-icon.png',
    'docs/evidence/browser.gif',
    'docs/evidence/browser.json',
    'docs/evidence/chat.gif',
    'docs/evidence/home-screen.gif',
    'docs/html-import.md',
    'favicon.ico',
    'license',
    'manifest.webmanifest',
    'profile.json',
    'projects.json',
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
    grid = (ROOT / 'scripts/london-dragon.json').read_bytes()
    return {'tools/#worlds': world_page(ui), WORLD_CSS_ASSET: '@layer components{' + _world().world_base_css() + '}',
            WORLD_JS_ASSET: _world().WORLD_JS, DRAGON_GRID_ASSET: grid, DRAGON_PNG_ASSET: ui.pixel_grid_png(json.loads(grid))}


def world_page(ui) -> str:
    shell = load_module('world_shell', 'scripts/world_shell.py')
    maps = load_module('map_tool', 'scripts/map_tool.py')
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
    """The git commit the installed generator came from (pysaiyanweboo.installed_commit, i.e. pip's install record)."""
    if distribution != DISTRIBUTION:
        raise ValueError(f'{distribution} is not installed (uv run --locked --only-group pages)')
    try:
        import pysaiyanweboo
    except ImportError as exc:
        raise ValueError(f'{distribution} is not installed (uv run --locked --only-group pages)') from exc
    commit = pysaiyanweboo.installed_commit()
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
    result = {}
    for name in ASSETS:
        kind, filename = name.split('/', 1)
        source = ui.css_source(filename) if kind == 'css' else ui.js_source(filename)
        result[ASSET_BASE + name] = source.encode('utf-8')
    for name, builder in STYLESHEET_BUNDLES.items():
        result[ASSET_BASE + name] = getattr(ui, builder)().encode()
    return result


def load_module(name: str, relative_path: str | Path) -> ModuleType:
    """Load a Python module from an absolute path or a path relative to the repository root."""
    path = Path(relative_path)
    if not path.is_absolute():
        path = ROOT / path

    if not path.is_file():
        raise FileNotFoundError(f"Vendor module file not found: {path}")

    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {name} from {path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def _front_module():
    """🧰 scripts/front_page.py, loaded once: its ``PORTAL`` is the cards every part of the site is placed from."""
    return load_module('front_page', 'scripts/front_page.py')


def tools_places(prefix: str = '../') -> list[dict]:
    """🧰 Every link of the 🧰 Tools cards (front_page.py ``PORTAL``, so a new card is a new row) as ``{'id', 'label', 'href', 'text'}``,
    for a page ``prefix`` below the site root (``../``: the screen's): the doors of 🚪 Door-to-Door. A card's first link is the tool
    itself and takes the card's title (its one name, ``emoji words``) and ``text`` (what it does: the board shows it); another link
    leads to a relative, named by its own ``emoji words``, unless a card already names that place. 🌐 Its words in the other
    languages are the card's (``tools_words``): the chrome and a world carry them (``data-words``), so 🌐 finds them wherever the
    label is shown."""
    site, places, front = 'https://myon-bioinformatics.github.io/tools/', {}, _front_module()
    tools = {f"./tools/#{tool['id']}": tool for tool in front.portal_tools()}   # 🗂 a tool a card holds is a tool: its own name and text
    for first in (True, False):                                           # the tools first: a relative's link never names a tool
        for card in front.PORTAL:
            for label, link in card['links']:
                if (link in tools) != first:
                    continue
                href = prefix + link[2:] if link.startswith('./') else prefix + 'tools/' + link[len(site):] if link.startswith(site) else link
                name = re.sub(r'[^a-z0-9]+', '-', href.partition('tools/')[2].removesuffix('.html').lower()).strip('-') or card['id']
                mark, _, words = (tools[link]['title'] if first else label.removesuffix(' →')).partition(' ')
                places.setdefault(href, {'id': name, 'href': href, 'label': f'{mark} {words}', **({'text': tools[link]['text']} if first else {})})
    return list(places.values())


def tools_words() -> dict[str, list[str]]:
    """🌐 The 🧰 Tools cards' names in the ten other languages of 🌐 (each card's ``words``: its title and its links' words; 開く, the
    word every card's first link says), as PySaiyanWeBoo's chrome takes them: wherever a page shows one
    (the board, ☰, 🚪, a card), it reads in the visitor's language."""
    opens = {'開く': ['Open', 'Ouvrir', 'Abrir', 'Abrir', 'افتح', '打开', 'Открыть', 'Buka', 'Öffnen', 'Fungua'],
             # 🚪 a heading of the front page that groups its rows, and the link to the rest of them: the weekly note's (repos_catalog.py)
             'マージした PR': ['Merged PRs', 'PR fusionnées', 'PR fusionados', 'PRs mesclados', 'طلبات السحب المدمجة', '已合并的 PR', 'Слитые PR', 'PR yang digabung', 'Gemergte PRs', 'PR zilizounganishwa'],
             'GitHub の一覧': ['The list on GitHub', 'La liste sur GitHub', 'La lista en GitHub', 'A lista no GitHub', 'القائمة على GitHub', 'GitHub 上的列表', 'Список на GitHub', 'Daftar di GitHub', 'Die Liste auf GitHub', 'Orodha kwenye GitHub']}

    # Portfolio-authored controls use English as the fallback for locales not yet translated.
    local = {'MusicXML を読み込む': 'Import MusicXML', 'MusicXML を書き出す': 'Export MusicXML',
             'プロジェクトを検索': 'Search projects',
             '🎥 {0} の Pages': '🎥 {0} Pages',
             '名前・説明・トピックで絞り込む…': 'Search projects by name, description, or topic...'}
    return {**opens, **{ja: [en] * 10 for ja, en in local.items()},
            **{ja: row for card in _front_module().PORTAL for ja, row in card.get('words', {}).items()}}


def front_doors(document: str | None = None, *, samples: frozenset = frozenset()) -> tuple[dict, ...]:
    """🚪 Every page one step from the front page, read from the front page itself (PySaiyanWeBoo's ``page_doors``): a link added to
    it (a card, a card's link, a project, a note) is a row of 🚪, named by the headings above it (🧰 Tools › 🪐 仮想・拡張エリア ›
    🗼 パラレル東京). Nothing is listed for 🚪 anywhere else."""
    import pysaiyanweboo as ui
    if document is None:
        document = _front_module().document(ROOT, samples=samples)
    return tuple(ui.page_doors(document))


def _front_snapshot(root: Path, samples: frozenset, guide_demos=()):
    """Render the front once per build and extract navigation from those exact bytes."""
    document = _front_module().document(root, samples=samples, guide_demos=guide_demos)
    return document, front_doors(document)


def tools_site(prefix: str = '../', tools: dict | None = None, *, home: bool = True, samples: frozenset = frozenset(),
               doors: tuple[dict, ...] | None = None) -> dict:
    """🧰 What this site says of itself to PySaiyanWeBoo's ``add_site_chrome`` (its ``site``), for a page ``prefix`` below the root:
    🏠 back to the cards (``home=False``: the front page itself), ``tools``, the emoji the page adds (``{'🔗': {'label': …, 'links': […]}}``),
    the cards' titles after what the page says of itself on the board, the cards' names in 🌐's languages (``tools_words``), 🚪 every
    page one step from the front page (``front_doors``, with ``samples``, what was recorded for it) and, after the pull-down, 🐦 the X
    account. ☰ is each page's own."""
    if doors is None:
        doors = front_doors(samples=frozenset(samples))
    return {'home': prefix + 'index.html#tools' if home else False, 'tools': tools or {},
            'items': [{'text': card['title']} for card in _front_module().PORTAL], 'words': tools_words(),
            'door': [{'emoji': '🏠', 'label': 'Tools', 'href': prefix + 'index.html#tools'},         # 🌐 the names are the chrome's words (data-words)
                     *({**door, 'href': prefix + door['href'][2:] if door['href'].startswith('./') else door['href']} for door in doors)],
            'foot': [{'emoji': '🐦', 'label': f'X (Twitter) @{X_URL.rpartition("/")[2]}', 'href': X_URL}],
            'spell': {'scope': 'myon-portfolio', 'keys': spell_keys()}}


@functools.lru_cache(maxsize=None)
def spell_keys() -> tuple[str, ...]:
    """📜 What ⚙️'s 復活の呪文 carries on this site (PySaiyanWeBoo's ``spell``: these exact keys, nothing else this origin keeps):
    🎨 the colors and 💻 ⇄ 📱 of every page, 🌐 ⭐ of the shared chrome, the front page's view, 📍 the map's pins, and each area of
    the world (``ui-world:<id>-map``: its ⭐ 🌐 🏷️ 🫥 🎒) with the ⭐ they share, and 🧙 the adventure of each that has one
    (``ui-world-rpg:<id>-map``): the one way an adventure travels. The checklists keep their own 📤 JSON."""
    shell = load_module('world_shell', 'scripts/world_shell.py')
    areas = [_world().example_data(spec) for spec in dict.fromkeys(spec for spec, _ in shell.SPACES.values())]
    return ('pswb-theme', 'pswb-labels', 'ui-chrome:tools-chrome', 'site:view-mode', 'site:view-mode-base', 'portfolio-map-pins/1',
            'portfolio-world:favorites/1', *(f'ui-world:{area["id"]}-map' for area in areas), *(f'ui-world-rpg:{area["id"]}-map' for area in areas if area.get('rpg')))


X_URL = 'https://twitter.com/myonitbusiness'


# Keyboard entry to the current document or tool, across both layouts of the shared chrome.
_SKIP_TEXT = {'ja': '本文へ移動', 'en': 'Skip to content', 'fr': 'Aller au contenu', 'es': 'Saltar al contenido',
              'pt': 'Ir para o conteúdo', 'ar': 'انتقل إلى المحتوى', 'zh': '跳到主要内容', 'ru': 'Перейти к содержимому',
              'id': 'Langsung ke konten', 'de': 'Zum Inhalt springen', 'sw': 'Nenda kwenye maudhui'}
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
"""


def add_skip_link(page: str) -> str:
    """⌨️ 本文へ移動: the first stop of the shared header (right after its opening tag, before the board), a button that moves focus to the shown view (its frame, else the view) or
    to ``main``. The page's own ``<html lang>`` names it (🌐 ``page_language``), ``data-texts`` follows ⚙️'s language; one page has one, and 📦 counts it."""
    import pysaiyanweboo as ui
    head = re.search(r'<div class="ui-chrome ui-world-head"[^>]*>', page)
    if 'class="ui-skip-content"' in page or not head:
        return page
    lang = ui.page_language(page)
    skip = (f'<button type="button" hidden class="ui-skip-content" data-texts="{html.escape(json.dumps(_SKIP_TEXT, ensure_ascii=False))}">'
            f'{_SKIP_TEXT.get(lang, _SKIP_TEXT["en"])}</button>')
    return ui.stamp_page_size(ui.add_part(page[:head.end()] + skip + page[head.end():], {'css': _SKIP_CSS, 'js': _SKIP_JS}))   # 📦 after the last part


def add_site_chrome(page: str, path: str, tools: dict | None = None, *, title: str = 'TOOLS', home: bool = True, views: dict | None = None,
                    samples: frozenset = frozenset(), doors: tuple[dict, ...] | None = None) -> str:
    """🧰 The parts both pages of the site share (``index.html``, ``tools/index.html``: ``path``): PySaiyanWeBoo's ``add_site_chrome``,
    the one the repositories' guides carry, told what this site is (``tools_site``): 📟 the board (what the page says of itself, then
    the cards), 🫧, 🏠 ⭐ ⚙️, ☰ ⋯, and 🚪 every page one step from the front page, 🐦 X and 📦 at the foot. What a page asks of the header it declares itself
    (``chrome_rows_script``: the front page's 🧾), and ``views``, a screen's panels (name → document), bring theirs while they show.
    ⌨️ ``add_skip_link`` puts the keyboard's way past the header first."""
    import pysaiyanweboo as ui
    prefix = '../' * path.count('/') or './'
    return add_skip_link(ui.add_site_chrome(page, [], title=title, site=tools_site(prefix, tools, home=home, samples=samples, doors=doors), views=views))


def render_front(root: Path = ROOT, samples=frozenset(), *, snapshot: tuple[str, tuple[dict, ...]] | None = None) -> dict[str, bytes]:
    """The portfolio's own front page (scripts/front_page.py), built from profile.json, api/repos.json and projects.json, with the
    site's shared header, side and foot (``add_site_chrome``: the board reads the page's description, ☰ lists its sections).

    It is not in the lock: api/repos.json is refreshed by a workflow, and the page must follow it without a lock refresh."""
    import pysaiyanweboo as ui
    front = _front_module()
    document, doors = _front_snapshot(root, samples) if snapshot is None else snapshot
    page = add_site_chrome(document, 'index.html', {**front.LINKS, **chat_tool()}, title='MYON', home=False, doors=doors)
    return {'index.html': ui.stamp_page_size(chat_script(ui, page, 'index.html')).encode('utf-8')}   # 💬 the same chat as the screen's, from the root


HTML_IMPORT = posixpath.dirname(HTML_IMPORT_MODULE) + '/#html-import'   # 📄 its document beside its module (it imports ../vendor/…)


def html_import_files(ui):
    return ui.html_import_files(shared_base="../vendor/pswb", docs_href="../../docs/html-import.md")


def html_import_panel(ui) -> dict[str, bytes]:
    """📄 PySaiyanWeBoo's HTML import, its document beside its module (its own CSP: the screen frames it)."""
    files = html_import_files(ui)
    return {HTML_IMPORT: files['index.html'], HTML_IMPORT_MODULE: files['extract.mjs']}


def maps_panel(ui) -> str:
    """📍 The map tool, with the parallel cities' Tokyo as its first points."""
    map_tool = load_module('map_tool', 'scripts/map_tool.py')
    return map_tool.map_document(ui, map_tool.tokyo_points(_world().example_data('cities')))


def gif_panel(ui) -> str:
    """🎞 PySaiyanWeBoo's GIF maker."""
    return ui.gif_maker_document(filename='gif-kobo.gif', css=ui.bundled_css(),      # 📂 💾 its file inputs and its save are the header's here
                                 intro='📂 で画像を選ぶ → ▶ つくる → 💾 で保存。端末の中だけで作り、画像はどこにも送らず、残しもしない。')


# ⚛️ The molecule viewer: atoms are 3Dmol's (MAKIMONO's builder puts the pinned 3dmol.mjs in tools/vendor/ at deploy), the
# entry is MAKIMONO's browser_entry (vendored), the page PySaiyanWeBoo's. 3Dmol loads on the first structure, not with the screen.
# 📏 MAKIMONO's room directly calls SSIS geometry and DRAgoWing contact_report_svgs from tools/molecule/python.json.
# 3Dmol draws candidates and highlights atoms selected by SSIS's bin_index; Pyodide loads on the first measurement.
MOLECULE_FORMATS = {'pdb': 'pdb', 'ent': 'pdb', 'cif': 'cif', 'mmcif': 'cif', 'sdf': 'sdf', 'mol': 'sdf', 'mol2': 'mol2', 'xyz': 'xyz'}
# Display order, text and optional overlay colors; neither measurement nor figure implementation.
MOLECULE_LABELS = (('geometry-contact', '📏 すべて', None), ('hydrogen-bond-candidate', '🔗 水素結合', '#2da44e'),
                   ('salt-bridge-candidate', '⚡ 塩橋', '#db6d28'), ('disulfide-candidate', '🟡 S–S', '#bf8700'),
                   ('phosphate-contact-candidate', '⚡ リン酸基', '#0e7490'),
                   ('ionic-contact-candidate', '⚡ イオン性', '#c2410c'),
                   ('metal-coordination-candidate', '🧲 金属配位', '#6d28d9'),
                   ('metal-contact', '🧲 金属', '#8250df'),
                   ('rna-wc-edge-candidate', '🧬 WC型接触', '#2563eb'),
                   ('rna-wobble-edge-candidate', '🧬 G–U型接触', '#be185d'), ('water-contact', '💧 水', None),
                   ('hetero-contact', '🧪 HETATM', None), ('interface-contact', '🤝 鎖間', None))

MOLECULE_SCRIPT = """
const $ = id => document.getElementById("molecule-" + id);
const view = $("view"), status = $("status");
const official = $("official-source"), officialLinks = $("official-links");
let viewer = null, spinning = false, shown = null, room = null, links = [], linked = false, glow = [];
let bin = null, kind = null, kinds = [];
const colors = Object.fromEntries(input.labels.filter(row => row[2]).map(([key, , color]) => [key, color]));
const overlay = Object.keys(colors);
const labelNames = Object.fromEntries(input.labels.map(([key, name]) => [key, name]));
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
const say = text => { status.textContent = text; };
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
    value.textContent = `${count} 原子 · ${(100 * count / atoms.length).toFixed(2)}%`;
    row.append(chip, label, value);
    list.append(row);
  }
  $("composition").hidden = !atoms.length;
  $("element-total").textContent = `表示モデル · ${atoms.length} 原子（Jmol 元素色）`;
};
const paint = () => { if (viewer) { viewer.setStyle({}, style()); viewer.render(); } };
const contactPairs = report => report.contacts.map(contact => ({
  ...contact, ends: contact.atoms.map(i => report.atom_references[String(i)])
}));
const recordSource = (name, pdbId) => {
  official.textContent = pdbId
    ? `RCSB PDB ID ${pdbId} · 公式の原本mmCIFと構造注釈（SSISの推定接触とは別）`
    : `端末から読み込んだ原本: ${name} · PDB公式登録由来とは未確認`;
  officialLinks.replaceChildren();
  if (!pdbId) return;
  for (const [label, url] of [
    ["RCSB PDB 構造と公式注釈", `https://www.rcsb.org/structure/${pdbId}`],
    ["RCSB 原本mmCIF", `https://files.rcsb.org/download/${pdbId}.cif`]
  ]) {
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    anchor.textContent = label;
    officialLinks.append(anchor);
  }
};
const renderDeposited = report => {
  const list = $("deposited-list");
  const entries = report.records.map(entry => {
    const li = document.createElement("li");
    const heading = document.createElement("strong");
    const fields = entry.fields || {};
    const type = fields["_struct_conn.conn_type_id"];
    const distance = fields["_struct_conn.pdbx_dist_value"];
    heading.textContent = [entry.record, type && `型 ${type}`,
                           distance && !["?", "."].includes(distance) && `登録距離 ${distance} Å`,
                           entry.line && `原文行 ${entry.line}`].filter(Boolean).join(" ｜ ");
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
  $("deposited-count").textContent = `登録された接続注釈（全文） · ${entries.length} 件`;
  $("deposited").hidden = false;
};
const atomDescription = atom => `モデル ${atom.model} / ${atom.chain || "–"}鎖 ${atom.residue}${atom.residue_id} / ${atom.element} ${atom.name}${atom.altloc ? " (" + atom.altloc + ")" : ""} #${atom.id} · (${[atom.x, atom.y, atom.z].join(", ")}) Å`;
const renderRelationships = pairs => {
  $("relationship-count").textContent = `原子間の関係（候補） · ${pairs.length} 件`;
  const candidates = [], ordinary = [];
  for (const pair of pairs) {
    const row = document.createElement("li");
    const names = pair.labels.filter(label => Object.hasOwn(colors, label)).map(label => labelNames[label]);
    row.textContent = pair.ends.map(atomDescription).join(" ↔ ")
      + ` ｜ ${pair.distance_angstrom} Å ｜ ${names.join(" · ") || "📏 その他の接触候補"}（未確定）`;
    (names.length ? candidates : ordinary).push(row);
  }
  $("candidate-list").replaceChildren(...candidates);
  $("other-contact-list").replaceChildren(...ordinary);
  $("candidate-count").textContent = `種類別の推定候補（表示中 ${candidates.length} 件）`;
  $("other-contact-count").textContent = `その他の接触（表示中 ${ordinary.length} 件）`;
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
      `${contacts} 接触` + (listed < contacts ? `（最短 ${listed}）` : ""), `⚛️ ${atoms.length} 原子`].filter(Boolean).join(" · ");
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
async function show(text, format, name, pdbId = null) {
  say("⏳ " + name);
  const {createViewer, getColorFromStyle} = await load();
  viewer ??= createViewer(view, {backgroundColor: "white", backgroundAlpha: 0});
  viewer.clear();
  shown = null;
  $("composition").hidden = true;
  $("element-bar").replaceChildren();
  $("elements").replaceChildren();
  $("source-elements").textContent = "";
  $("measure").disabled = true;
  const atoms = viewer.addModel(text, format).selectedAtoms({});
  if (!atoms.length) throw Error("原子がありません");
  paint();
  viewer.zoomTo();
  viewer.render();
  view.dataset.atoms = String(atoms.length);
  composition(atoms, getColorFromStyle);
  say(`⚛️ ${name} · ${atoms.length} 原子 · 🧬 ${new Set(atoms.map(a => a.chain)).size} 鎖`);
  shown = {text, format, name, pdbId};
  recordSource(name, pdbId);
  $("deposited").hidden = true;
  $("deposited").open = false;
  $("deposited-count").textContent = "登録された接続注釈（全文）";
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
  $("candidate-count").textContent = "種類別の推定候補";
  $("other-contact-count").textContent = "その他の接触";
  $("relationships").open = false;
  $("measure").disabled = !input.measured.includes(format);
  tell(input.measured.includes(format) ? "📏 で SSIS が距離を数える（🐍 初回は Python を読み込む）" : "📏 SSIS の計測は PDB / mmCIF");
  if (input.measured.includes(format)) {
    const mine = shown;
    ensureRoom()
      .then(() => invoke("ssislib.structure_tools", "structure_connections", [mine.text], {format: mine.format}))
      .then(annotations => {
        if (shown !== mine) return;
        mine.connectionsSha256 = annotations.source_sha256;
        renderDeposited(annotations);
      })
      .catch(error => {
        if (shown !== mine) return;
        $("deposited-count").textContent = `登録された接続注釈（全文） · ⚠️ ${error && error.message || error}`;
        $("deposited").hidden = false;
      });
  }
}
const guarded = task => task().catch(error => say("⚠️ " + (error && error.message || error)));
$("file").addEventListener("change", () => guarded(async () => {
  const file = $("file").files[0];
  if (!file) return;
  const format = input.formats[file.name.split(".").pop().toLowerCase()];
  if (!format) throw Error("未対応の形式: " + file.name);
  await show(await file.text(), format, file.name);
}));
$("fetch").addEventListener("click", () => guarded(async () => {
  const id = $("id").value.trim().toUpperCase();
  if (!/^[0-9][A-Z0-9]{3}$/.test(id)) throw Error("PDB ID は 4 文字（例 1CRN）");
  const response = await fetch(`https://files.rcsb.org/download/${id}.cif`);
  if (!response.ok) throw Error(`RCSB ${response.status}: ${id}`);
  await show(await response.text(), "cif", id, id);
}));
$("measure").addEventListener("click", () => {
  const mine = shown;
  if (!mine) return;
  $("measure").disabled = true;
  tell("⏳ 🐍 Python（Pyodide）と SSIS を準備中…");
  (async () => {
    await ensureRoom();
    if (shown !== mine) return;
    tell("⏳ 📏 " + mine.name);
    const {composition: source, geometry: report} =
      await invoke("ssislib.structure_tools", "structure_analysis", [mine.text],
                   {format: mine.format, distance_bin: 0.1, labels: overlay, top: 300});
    if (shown !== mine) return;
    if (mine.connectionsSha256 && mine.connectionsSha256 !== source.source_sha256)
      throw Error("原本SHA-256が一致しません");
    $("source-elements").textContent = `SSIS 原本 · ${source.atom_count} 原子（全モデル・代替位置を含む）: ` +
      Object.entries(source.element_counts).map(([symbol, count]) =>
        `${symbol.length === 2 ? symbol[0] + symbol[1].toLowerCase() : symbol} ${count}（${(100 * count / source.atom_count).toFixed(2)}%）`).join(" · ");
    const {schema, contact_count, distance_histogram, contact_types} = report;
    const figures = await invoke("dragowing", "contact_report_svgs",
                                 [{schema, contact_count, distance_histogram, contact_types}, input.labels]);
    if (shown !== mine) return;
    $("figures").innerHTML = figures.join("");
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
    $("picked").textContent = "🎯 📏 の棒で距離、🏷️ の棒で種類を選ぶと、その原子が光る（両方なら両方に当てはまるもの）";
    links = contactPairs(report);
    renderRelationships(links);
    $("links").disabled = !links.length;
    link(links.length > 0);
    const pairs = report.interfaces.map(i => i.chains.join("–") + " " + i.contacts).join(" · ");
    tell(`📏 ${report.contact_count} 接触（≤ ${report.cutoff_angstrom} Å）· ⚛️ ${report.atom_count} 原子 · 🧬 ${report.chain_count} 鎖`
         + (pairs ? ` · 🤝 ${pairs}` : "") + ` · 🔗 ${links.length}` + (report.listed_contacts > links.length ? `／${report.listed_contacts} 本（最短から）` : " 本")
         + " · 幾何だけの候補（結合の証明ではない）");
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
$("spin").addEventListener("click", () => {
  if (!viewer) return;
  spinning = !spinning;
  viewer.spin(spinning ? "y" : false);
  $("spin").setAttribute("aria-pressed", String(spinning));
});
$("png").addEventListener("click", () => {
  if (!viewer) return;
  const link = Object.assign(document.createElement("a"), {href: viewer.pngURI(), download: "molecule.png"});
  link.click();
});
"""
MOLECULE_CSS = ('#molecule-view{position:relative;width:100%;height:min(64vh,480px);min-height:280px;'
                'border:1px solid var(--ui-border,#8888);border-radius:8px;overflow:hidden}'
                '.molecule-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}'
                '.molecule-bar input[type=text]{width:8em}'
                '#molecule-figures{display:grid;gap:8px}#molecule-figures svg{width:100%;height:auto;max-width:640px;color:inherit}'
                '#molecule-figures rect.point{cursor:pointer}'
                '#molecule-candidate-list,#molecule-other-contact-list{overflow-wrap:anywhere}' 
                '#molecule-official-links{display:flex;flex-wrap:wrap;gap:8px 16px}'
                '#molecule-deposited-list{overflow-wrap:anywhere}'
                '#molecule-deposited-list li{margin-block:8px;padding-block:4px;border-block-end:1px solid var(--ui-border,#8888)}'
                '#molecule-deposited-list pre{white-space:pre-wrap;overflow-wrap:anywhere}'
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
    from importlib.resources import files as package_files
    files = {'dragowing.py': 'vendor/dragowing/dragowing.py',
             'vendor/tools/stdlib_min/plotly_min.py': 'vendor/dragowing/vendor/tools/stdlib_min/plotly_min.py',
             **{f'ssislib/{name}': f'vendor/ssislib/{name}' for name in ('__init__.py', 'result_summary.py', 'structure_tools.py')}}
    runtime = package_files('pswlib').joinpath('makimono_pyodide.py').read_text(encoding='utf-8')
    return {'makimono_pyodide.py': runtime,
            **{name: (root / path).read_text(encoding='utf-8') for name, path in files.items()}}


def molecule_panel(ui) -> dict[str, str]:
    """⚛️ Open a structure (or fetch one by PDB ID from RCSB) and turn its atoms with 3Dmol; the file stays on the device.
    📏 SSIS counts its contact distances in the page (Pyodide) and DRAgoWing draws them: the panel and tools/molecule/python.json."""
    entry = load_module('makimono_browser_entry', 'vendor/browser_entry.py').entry_module
    body = ('<main class="ui-page"><h1>⚛️ 分子ビューア</h1><div class="molecule-bar">'
            '<label class="ui-button">📂 開く<input type="file" id="molecule-file" data-chrome-io="⚛️ 分子構造" hidden accept="'
            + ','.join('.' + extension for extension in MOLECULE_FORMATS) + '"></label>'
            '<input type="text" id="molecule-id" maxlength="4" list="molecule-id-presets" translate="no" autocomplete="off" autocapitalize="characters" spellcheck="false" enterkeyhint="search" placeholder="🔎 1CRN" aria-label="PDB ID">'
            '<datalist id="molecule-id-presets"><option value="1CRN"><option value="1UBQ"><option value="4HHB"><option value="1A3N"><option value="2PTC"></datalist>'
            '<button type="button" class="ui-button" id="molecule-fetch">⬇️ <abbr title="Research Collaboratory for Structural Bioinformatics">RCSB</abbr></button>'
            '<select id="molecule-style" aria-label="表示"><option value="ballstick">🍡 球棒</option>'   # 🍡 first: atoms without bonds still show
            '<option value="stick">🦯 棒</option><option value="sphere">⚪ 球</option><option value="line">〰️ 線</option></select>'
            '<select id="molecule-color" aria-label="色"><option value="element">⚛️ 元素</option><option value="chain">🧬 鎖</option></select>'
            '<button type="button" class="ui-button" id="molecule-spin" aria-pressed="false" aria-label="回転">🔄</button>'
            '<button type="button" class="ui-button" id="molecule-png" data-chrome-io="📷 PNG">📷 PNG</button>'
            '<button type="button" class="ui-button" id="molecule-measure" disabled>📏 計測</button>'
            '<button type="button" class="ui-button" id="molecule-links" aria-pressed="false" disabled'
            ' aria-label="候補線（推定相互作用）の表示切替">🔗</button></div>'
            '<p id="molecule-status" class="ui-muted" role="status">📂 <abbr title="Protein Data Bank">PDB</abbr>・<abbr title="macromolecular Crystallographic Information File">mmCIF</abbr>・<abbr title="Structure-Data File">SDF</abbr>・<abbr title="Tripos Mol2">MOL2</abbr>・<abbr title="Cartesian coordinate format">XYZ</abbr> か 🔎 PDB ID（📂 は端末の外へ出ない）</p>'
            '<div id="molecule-view" role="img" aria-label="分子の 3D 表示"></div>'
            '<section id="molecule-composition" aria-label="構成元素" hidden><h2>⚛️ 構成元素</h2>'
            '<p id="molecule-element-total" class="ui-muted"></p>'
            '<div id="molecule-element-bar" aria-hidden="true"></div><ul id="molecule-elements"></ul>'
            '<p class="ui-muted">表示モデルの原子数による割合（未表示・未記録の原子は含まない）。鎖色の場合も凡例は元素色。</p>'
            '<p id="molecule-source-elements" class="ui-muted" role="status"></p></section>'
            '<section aria-label="公式原本の出典"><h2>📖 原本と公式情報</h2>'
            '<p id="molecule-official-source" role="status">原本未選択</p>'
            '<nav id="molecule-official-links" aria-label="RCSB公式情報"></nav>'
            '<details id="molecule-deposited" hidden><summary id="molecule-deposited-count">登録された接続注釈（全文）</summary>'
            '<p class="ui-muted">注釈は原本に記録された値をSSISが転記します。原本にない結合は補完せず、'
            '記録がなくても結合の不在を意味せず、登録された接続種別も実験による結合の確定を意味しません。</p>'
            '<ol id="molecule-deposited-list" aria-label="原本の接続注釈全件"></ol></details>'
            '<p class="ui-muted">RCSBの公式記録と、SSISが座標から計算した候補は別情報です。'
            'ローカルファイルの公式登録や結合種は推定しません。</p></section>'
            '<section aria-label="📏 計測（SSIS · DRAgoWing）"><p id="molecule-measured" class="ui-muted" role="status"></p>'
            '<p id="molecule-picked" class="ui-muted" role="status"></p>'
            '<div id="molecule-figures"></div>'
            '<details id="molecule-relationships" hidden><summary id="molecule-relationship-count">原子間の関係（候補）</summary>'
            '<p class="ui-muted">SSIS の原本座標・候補の最短300件まで。表示モデルに限らず、結合の証明ではない。</p>'
            '<section aria-label="接触の分類"><h3 id="molecule-candidate-count">種類別の推定候補</h3>'
            '<p class="ui-muted">各分類はSSISの座標・部位等による候補で、確定した結合ではありません。'
            'RNAのWC型・G–U型は原子部位の近接候補で、塩基対の確定ではありません。'
            '同じ原子対は複数の分類に属することがあります。'
            'グラフで種類を選ぶと、その分類の原子対を再取得します。座標と距離の単位はÅです。</p>'
            '<ol id="molecule-candidate-list"></ol><h3 id="molecule-other-contact-count">その他の接触</h3>'
            '<ol id="molecule-other-contact-list"></ol></section></details></section>'
            '<noscript><p>3D 表示には JavaScript が必要です。</p></noscript></main>')
    source = entry('./vendor/3dmol.mjs', MOLECULE_SCRIPT, data={
        'formats': MOLECULE_FORMATS, 'labels': MOLECULE_LABELS, 'measured': ['pdb', 'cif'], 'pyodide': _chat().RUNTIME['pyodide'],
        'sources': './molecule/python.json', 'modules': shipped_modules()})   # 🧰 from tools/
    page = ui.render_document(title='⚛️ 分子ビューア', trusted_html=body + ui.module_script(source), css=ui.bundled_css() + MOLECULE_CSS)
    return {'tools/#molecule': page, 'tools/molecule/python.json': json.dumps(molecule_python_sources(), ensure_ascii=False)}


def pages_urls(root: Path = ROOT) -> dict[str, str]:
    """Repository name → its GitHub Pages root, from api/repos.json (generated from GitHub's ``has_pages``)."""
    path = root / 'api/repos.json'
    repos = json.loads(path.read_text(encoding='utf-8'))['repos'] if path.is_file() else []
    return {repo['name']: repo['pages'] for repo in repos if repo.get('pages') and not repo.get('archived')}


# ── 🎞 GIF工房 and 🎥 the moving samples: both draw with PySaiyanWeBoo's gif.js (window.UiGif) ──────────────────────────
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
                fetcher = queryu.PoliteFetcher(None)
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
                spec = json.loads(fetch(base + 'docs/guide.page.json', 2 * 1024 * 1024, 'application/json'))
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
    """🧰 ``tools/<id>`` → (every page the card opens, the card's title): what ``--record-samples`` records for the 🧰 Tools cards."""
    front = _front_module()
    return {f'tools/{card["id"]}': ([urljoin(front._site_url, href) for _, href in card['links']], card['title']) for card in front.PORTAL}


def shipped_modules() -> str:
    """🔗 ``module_base`` for a 🧰 panel (a part of tools/index.html): the shipped modules (ASSETS under ASSET_BASE), as seen from the
    screen, so a runbook or a lab imports them instead of carrying its own copy (PySaiyanWeBoo's page_document / component_parts)."""
    return './' + posixpath.relpath(ASSET_BASE.rstrip('/'), posixpath.dirname(SHELL_PAGE))


def sample_stand_in(title: str) -> str:
    """🖼 What a 🧰 Tools card's picture shows when its page could not be recorded: the page's name and ⏳, in the site's look,
    so the cards stay alike (``record_samples(stand_ins=…)``)."""
    import pysaiyanweboo as ui
    return ui.page_document({'schema': 'pswb-page/1', 'title': title, 'theme': 'modern', 'blocks': [
        {'type': 'heading', 'text': '🎥 ⏳', 'level': 2}, {'type': 'text', 'text': 'このページはまだ撮れていません。次の公開で撮り直します。', 'muted': True}]})


def record_samples(output: Path, pages: dict[str, str | list[str]], *, viewport=(392, 704), size=(240, 432), max_bytes=300_000,
                   browser=None, captions: dict[str, str] | None = None, stand_ins: dict[str, str] | None = None,
                   taps: dict[str, str] | None = None, workers=2) -> list[str]:
    """🎥 Open each page in Chromium at phone size, keep the top and one screen further down, and write a two-frame GIF
    per name as ``output/media/pages/<name>.gif`` with gif.js (a name may hold a folder: ``tools/gif``). A name with several
    pages (a list: a card's relatives) keeps the top of each instead, a frame per page. The caption is
    ``captions[name]``, else ``🌐 name``. Best effort: one line per name (🎥 / ⏸). A name in ``stand_ins`` (name → HTML) whose
    page cannot be opened gets that HTML as its picture instead (⏸ … 🖼), so it is never left without one. ``taps[name]``: what
    to tap first on a page that opens with a choice (a selector; the first one shown), so the picture is the page behind it.
    ``browser``: a launched Playwright browser to use (a caller already inside Playwright); otherwise Chromium is started.
    Independent cards use at most two browser workers by default, each owning its Playwright instance and encoder.
    Summaries retain input order; an injected browser and colliding output names stay serial.
    """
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
    import pysaiyanweboo as ui
    folder = Path(output) / SAMPLES
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    site_context, encoder_context = browser.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=True,
                                                        has_touch=True), browser.new_context()
    try:
        site, encoder = site_context.new_page(), encoder_context.new_page()
        encoder.set_content(ui.gif_recorder_document())
        def save(name: str, frames: list[bytes]) -> int:
            encoder.evaluate('o => { window.rec = new UiGif.Recorder(o); }', {'width': size[0], 'height': size[1], 'caption': 24})
            encoder.evaluate('items => rec.add(items)', [{'png': base64.b64encode(png).decode('ascii'), 'caption': (captions or {}).get(name, f'🌐 {name}'),
                                                         'ok': True, 'delay': 1500} for png in frames])
            gif = base64.b64decode(encoder.evaluate('o => rec.encodeBase64(o)', {'maxBytes': max_bytes})['gif'])
            (folder / f'{name.lower()}.gif').parent.mkdir(parents=True, exist_ok=True)
            (folder / f'{name.lower()}.gif').write_bytes(gif)
            return len(gif) // 1024

        def top(name: str, url: str) -> bytes:
            site.goto('about:blank')                       # 🧰 tools/#gif then tools/#maps: the same page under another # answers nothing, so start afresh
            response = site.goto(url, wait_until='load', timeout=30_000)
            if response is None or response.status >= 400:
                raise RuntimeError(f'HTTP {response.status if response else "no response"}')
            site.wait_for_timeout(800)
            if name in (taps or {}) and (choice := site.locator(taps[name]).locator('visible=true')).count():
                choice.first.tap()                         # 🙂 a world asks for an avatar first: the picture is the place, not the question
                site.wait_for_timeout(500)
            return site.screenshot()

        for name, urls in pages.items():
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
        site_context.close()
        encoder_context.close()
    return lines


# ── 🪄 Simulation: the first specialist workbench uses FFSS circuits and DRAgoWing figures ──
FLOW = 'media/flow/'                     # recorded at deploy time (pages.yml), with receipt.json; not kept in git
FLOW_REPOSITORIES = {'ffss': 'myon-bioinformatics/FluidFullSpeedSimulation', 'dragowing': 'myon-bioinformatics/DRAgoWing', 'onto': 'myon-bioinformatics/ONTO'}
FLOW_EXPERIMENTS = ('E30', 'E31', 'E32')


def flow_python_sources(ffss: Path, dragowing: Path) -> dict[str, str]:
    """Read the exact package paths written into the browser's Python filesystem."""
    package = ('__init__.py', 'fixedq.py', 'fluids.py', 'moniac_engine.py')
    sources = {f'fluidlib/{name}': (ffss / 'fluidlib' / name).read_text(encoding='utf-8') for name in package}
    sources['dragowing.py'] = (dragowing / 'dragowing.py').read_text(encoding='utf-8')
    sources['flow_lab.py'] = (ROOT / 'scripts/flow_lab.py').read_text(encoding='utf-8')
    return sources


WAVE_PRESET = '{"schema":"wave-lab/1","frequency_hz":2,"amplitude":0.9,"phase_deg":0}'


def _locked_wave_sources(root: Path = ROOT):
    """Read the existing SSIS sampler and the shared wave tool from their retained locks."""
    manifest = json.loads((root / 'vendor.lock.json').read_text(encoding='utf-8'))
    if manifest['schema'] != 'vendor-lock/1':
        raise ValueError('invalid wave vendor lock')
    sources, commits = {}, {}
    files = [('ssis', name, 'myon-bioinformatics/SciSeqInfSuites', name, 'vendor/' + name)
             for name in ('ssislib/__init__.py', 'ssislib/wave.py', 'ssislib/result_summary.py')]
    files.append(('tools', 'wave_lab.py', 'myon-bioinformatics/MAKIMONO',
                  'makimonolib/wave_lab.py', 'tools/vendor/lab/wave_lab.py'))
    for provider, name, repository, source, destination in files:
        rows = [r for r in manifest['files'] if r['destination'] == destination]
        if len(rows) != 1:
            raise ValueError('missing or ambiguous wave vendor entry: ' + name)
        row = rows[0]
        commit = row['commit']
        # The update target may follow main; the retained commit and hashes identify these bytes.
        if (row['repository'] != repository
                or row['source'] != source or row['ref'] not in ('main', commit)
                or not re.fullmatch(r'[0-9a-f]{40}', commit)):
            raise ValueError('invalid wave provider pin: ' + name)
        content = (root / destination).read_bytes()
        blob = hashlib.sha1(f'blob {len(content)}\0'.encode() + content, usedforsecurity=False).hexdigest()
        if hashlib.sha256(content).hexdigest() != row['sha256'] or blob != row['blob_sha']:
            raise ValueError('wave vendor bytes differ from lock: ' + name)
        sources[name] = content.decode('utf-8')
        commits.setdefault(provider, set()).add(commit)
    if any(len(revisions) != 1 for revisions in commits.values()):
        raise ValueError('inconsistent wave provider pins')
    return sources, {provider: revisions.pop() for provider, revisions in commits.items()}


def wave_python_sources(dragowing: Path, root: Path = ROOT) -> tuple[dict[str, str], dict[str, str]]:
    """Reuse the music studio's locked SSIS source and existing flow checkout."""
    sources, commits = _locked_wave_sources(root)
    commit, verified = _verified_provider_files(dragowing, ('dragowing.py',), 'dragowing')
    sources.update({name: content.decode('utf-8') for name, content in verified.items()})
    return sources, {**commits, 'dragowing': commit}


def nephron_flow_cases() -> list[dict]:
    """Read the authored FFSS circuit and vary its two valve openings."""
    from markdown import extract_code_blocks

    source = (ROOT / 'docs/nephron-filtration.md').read_text(encoding='utf-8')
    block, = (item['code'] for item in extract_code_blocks(source) if item['info'] == 'toon ffss')
    authored = _front_module()._rich_markdown()._toon_codec().loads(block, strict=True)
    circuit = authored['circuit']
    cases = []
    for case in authored['cases']:
        links = [link | {'opening': opening}
                 for link, opening in zip(circuit['links'], case['openings'], strict=True)]
        cases.append({'label': case['label'], 'spec': circuit | {'links': links},
                      'unit': authored['unit'], 'node_labels': authored['node_labels']})
    return cases


def collect_flow(output: Path, ffss: Path, dragowing: Path, commits: dict[str, str], onto: Path | None = None) -> dict:
    """Record the circuits, Python sources and DRAgoWing figures needed here.

    FFSS owns the complete demo GIF gallery in its README; never regenerate or
    copy it into Portfolio. Static DRAgoWing figures remain visible until their
    provider has a verified published gallery.
    """
    folder = Path(output) / FLOW
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        run = lambda cwd, *args: subprocess.run([sys.executable, '-S', *args], cwd=cwd, check=True, capture_output=True, timeout=900, env=_their_env())
        for experiment in FLOW_EXPERIMENTS:
            run(ffss, 'fluidfullspeedsimulation.py', 'run', experiment, '--jsonl', str(tmp / f'{experiment}.jsonl'))
        (tmp / 'records.jsonl').write_bytes(b''.join((tmp / f'{e}.jsonl').read_bytes() for e in FLOW_EXPERIMENTS))
        run(dragowing, 'dragowing.py', '--ffss', str(tmp / 'records.jsonl'), '--out', str(tmp / 'figures'))
        figures = []
        for svg in sorted((tmp / 'figures' / 'svg').glob('F*_*.svg')):
            shutil.copyfile(svg, folder / svg.name)
            figures.append(svg.stem)
    # The published lab receives FFSS hub presets and the documented circuit through its TTL contract.
    circuits = run(ffss, '-c', """
import json
import sys
import fluidfullspeedsimulation as ffss
from fluidlib.moniac_engine import build, spec_ttl

def field(key, value):
    return f'<urn:ffss:spec> <urn:ffss:field:{key}> {json.dumps(value, ensure_ascii=False)} .\\n'

presets = [
    {'label': f"🏛️ {hub['icon']} {name}",
     'ttl': ffss.export_ttl(name) + field('icon', hub['icon']) + field('title', name) + field('unit', hub['unit'])}
    for name, hub in ffss.HUB_FLOWS.items()
]
for case in json.loads(sys.argv[1]):
    spec, label = case['spec'], case['label']
    build(spec)
    ttl = spec_ttl(spec | {'title': label, 'unit': case['unit']}, node_labels=case['node_labels'])
    presets.append({'label': label, 'ttl': ttl})
print(json.dumps(presets))
""", json.dumps(nephron_flow_cases(), ensure_ascii=False))
    python = flow_python_sources(ffss, dragowing)
    (folder / FLOW_PYTHON).write_text(json.dumps(python, ensure_ascii=False), encoding='utf-8')
    presets = json.loads(circuits.stdout)
    if onto is not None:
        case = onto / 'examples/procedure-guide/housing-contract.json'
        result = run(ffss, str(ROOT / 'scripts/onto_flow.py'), str(ffss.resolve()), str(case.resolve()))
        presets.append({'label': '📋 ONTO 手続きの順序', 'ttl': result.stdout.decode('utf-8')})
        registry = onto / 'examples/variables.ttl'       # 🎚 ONTO's registered variables as they are, then a circuit that names ε
        if registry.is_file():
            presets.append({'label': '🎚 ONTO ε の弁', 'ttl': registry.read_text(encoding='utf-8') + FLOW_EPSILON})
    receipt = {'schema': 'flow-lab/4', 'commits': commits, 'figures': figures,
               'presets': presets, 'python': sorted(python)}
    (folder / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return receipt


def record_flow(output: Path, remote: str = 'https://github.com/', *, root: Path = ROOT) -> list[str]:
    """🌊 Record from the same FFSS, DRAgoWing and ONTO checkouts the consumer tests use.

    Missing checkouts start at the default branch; keep them for verification and never move an existing revision.
    """
    dirs, commits = {}, {}
    for key, repository in FLOW_REPOSITORIES.items():
        dirs[key], commits[key] = _recording_checkout(root / CHECKOUTS / 'flow' / repository.split('/')[1], repository, remote)
    receipt = collect_flow(output, dirs['ffss'], dirs['dragowing'], commits, dirs['onto'])
    return [f"🌊 FFSS @ {commits['ffss'][:7]} · 📊 DRAgoWing @ {commits['dragowing'][:7]} · 📋 ONTO @ {commits['onto'][:7]}",
            f"📊 {len(receipt['figures'])} 図: " + ' '.join(receipt['figures'])]


FLOW_PYTHON = 'python.json'           # 🐍 media/flow/: the lab's Python (flow_lab.py beside FFSS's engine and DRAgoWing), at deploy time
FLOW_RENDERER = './vendor/plotly.min.mjs'
FLOW_RENDERER_OPTIONS = {
    'inheritTheme': True,
    'layout': {'autosize': True, 'margin': {'t': 48, 'l': 48, 'r': 16, 'b': 40}},
    'config': {'responsive': True, 'displaylogo': False},
}
# 📜 the lab's own definitions: 🏛️ the bench (one per material: icon, name, unit) and 🧠 concepts; FFSS's verified circuits join at deploy
FLOW_BENCH = """@prefix f: <urn:ffss:field:> .
@prefix tank: <urn:ffss:tank:> .
@prefix link: <urn:ffss:link:> .
<urn:ffss:spec> f:dt 1 ; f:icon "{icon}" ; f:title "{title}" ; f:unit "{unit}" .
tank:供給槽 f:volume 100 .
tank:観察槽 f:volume 0 .
tank:回収槽 f:volume 0 .
link:入口 f:law "pump" ; f:src tank:供給槽 ; f:dst tank:観察槽 ; f:rate 5 .
link:出口 f:law "pump" ; f:src tank:観察槽 ; f:dst tank:回収槽 ; f:rate 2 .
"""
FLOW_CONCEPTS = """@prefix ex: <urn:example:> .
@prefix f: <urn:ffss:field:> .
<urn:ffss:spec> f:dt 0.5 ; f:icon "🧠" ; f:title "概念" ; f:unit "活性" .
ex:関連 f:tau 2 .
ex:雨 ex:関連 ex:川 .
ex:川 ex:関連 ex:海 , ex:田 .
ex:海 ex:関連 ex:雲 .
ex:雲 ex:関連 ex:雨 .
ex:雨 f:volume 1 ; ex:label "あめ"@ja .
"""
FLOW_EPSILON = """
@prefix f: <urn:ffss:field:> .
@prefix tank: <urn:ffss:tank:> .
@prefix link: <urn:ffss:link:> .
<urn:ffss:spec> f:dt 1 ; f:icon "🎚" ; f:title "ε の弁" ; f:unit "L" .
tank:供給槽 f:volume 100 .
link:入口 f:law "pump" ; f:src tank:供給槽 ; f:dst tank:中継 ; f:rate 5 .
link:すぐ流す f:law "valve" ; f:src tank:中継 ; f:dst tank:回収槽 ; f:tau <urn:onto:variable:epsilon> .
"""   # 🎚 after ONTO's examples/variables.ttl (collect_flow): the valve's τ is the registered ε, moved inside its range
FLOW_NOTES = """
<details name="flow-notes"><summary>📜 <abbr title="Terse RDF Triple Language">TTL</abbr> の書き方</summary>
<p>🏛️ 槽 <code translate="no">&lt;urn:ffss:tank:名前&gt;</code> · 🚰 管 <code translate="no">&lt;urn:ffss:link:名前&gt;</code>（<code translate="no">f:law</code>・<code translate="no">f:src</code>・<code translate="no">f:dst</code>・<code translate="no">f:rate</code>・<code translate="no">f:tau</code>…）· 🌐 全体 <code translate="no">&lt;urn:ffss:spec&gt;</code>（<code translate="no">f:dt</code>・<code translate="no">f:unit</code>）。
🧠 <code translate="no">ex:関連 f:tau 2</code> は双方向の弁。片方向は同じ述語に <code translate="no">f:direction "forward"</code> を指定します。意味的な関係は詳細に表示します。<code translate="no">ex:A f:volume 1</code> が初めの量。
🎛 つまみは管 1 本に 1 つ、📊 は槽 1 つに 1 つ。述語の管のつまみを動かすと、その管だけの <code translate="no">&lt;urn:ffss:link:A→B&gt; f:src ex:A ; f:dst ex:B ; f:tau …</code> が足されます（ほかの管は述語の係数のまま）。🎚 変数を名指す管のつまみは変数を動かし、値域は TTL で書きます。
ONTO から取り込めるのは名前付き <abbr title="Internationalized Resource Identifier">IRI</abbr> を使った FFSS 対応の Turtle 構文です。<code translate="no">f:</code> は <code translate="no">&lt;urn:ffss:field:&gt;</code>。
🎚 数の <code translate="no">rdf:value</code> を持つ主語は変数（ε に限らず <code translate="no">ex:x</code> など何でも）で、値域は <code translate="no">sh:minExclusive</code>・<code translate="no">sh:maxInclusive</code> など。係数にその IRI を書くと（<code translate="no">f:tau &lt;urn:onto:variable:epsilon&gt;</code>）つまみ 1 つで動き、値域の外は断ります。</p>
</details>
<details name="flow-notes"><summary>⚖️ 保存則</summary>
<p>FFSS は量を 2<sup>−48</sup> 刻みの整数で持ち、管が引いた整数をそのまま足すので、流しても総量は 1 <abbr title="unit in the last place（最小位単位）">ulp</abbr> も変わりません（状態の ⚖️ ±0）。
🎛 つまみで係数を変えても、組み直した回路が槽と遅れの管の中身を引き継ぎます（<code translate="no">carry</code>）。⚡ 刺激は量を足すので、総量はその分だけ増えます。</p>
</details>
"""   # 🏛️ the desk itself is PySaiyanWeBoo's pylab (component_parts in render_flow); these are the lab's own words below it


def render_flow(ui, output: Path | None = None) -> dict[str, bytes]:
    """Place the first specialist workbench in the shared simulation view; the card owns the public name."""
    card = next(tool for tool in _front_module().portal_tools() if tool.get('make') == 'render_flow')
    path = Path(output) / FLOW / 'receipt.json' if output else None
    receipt = json.loads(path.read_text(encoding='utf-8')) if path and path.is_file() else {}
    commits, figures = receipt.get('commits', {}), receipt.get('figures', [])
    link = lambda key: (f"https://github.com/{FLOW_REPOSITORIES[key]}/tree/{commits[key]}"
                        if key in commits else f"https://github.com/{FLOW_REPOSITORIES[key]}")
    ffss_readme = f"https://github.com/{FLOW_REPOSITORIES['ffss']}/blob/{commits.get('ffss', 'main')}/README.md"
    blocks = [{'type': 'text', 'text': '分野をまたぐシミュレーションの入口です。現在は 🌊 物理・🏦 経済・🧠 情報の循環モデルを、既存のプリセットから選択できます。'},
              {'type': 'text', 'text': '💧 水・🪙 金・💴 通貨・🍜 そうめん・🧠 概念、FFSS の 🏛️ 検証済みの回路を、同じ槽と管で流します。'},
              {'type': 'text', 'text': 'FLOW_RIG_SLOT'},
              {'type': 'kv', 'rows': [['🌊', f"FFSS {commits.get('ffss', '—')[:7]}"],
                                      ['📊', f"DRAgoWing {commits.get('dragowing', '—')[:7]} · {len(figures)} 図"]]},
              {'type': 'links', 'items': [{'label': '🎞 FFSS の全デモ・実験説明（README）', 'href': ffss_readme},
                                          {'label': '📊 DRAgoWing', 'href': link('dragowing')},
                                          {'label': '📋 ONTO', 'href': link('onto')}]}]
    if not receipt.get('python'):
        blocks.append({'type': 'text', 'text': '⏸ このビルドでは記録していない'})
    if figures:
        blocks.append({'type': 'section', 'title': '📊 DRAgoWing の静止図', 'blocks': [
            {'type': 'image', 'src': f'../{FLOW}{name}.svg', 'alt': f'📊 DRAgoWing {name}'} for name in figures]})
    page = ui.page_document({'schema': 'pswb-page/1', 'title': card['title'], 'theme': 'auto', 'blocks': blocks}, module_base=shipped_modules())
    slot = '<p>FLOW_RIG_SLOT</p>'
    if page.count(slot) != 1:
        raise ValueError('flow workbench placeholder missing')
    presets = [{'label': f'{icon} {title}', 'text': FLOW_BENCH.format(icon=icon, title=title, unit=unit)}
               for icon, title, unit in (('💧', '水', 'L'), ('🪙', '金', 'g'), ('💴', '通貨', '円'), ('🍜', 'そうめん', '束'))]
    presets += [{'label': '🧠 概念', 'text': FLOW_CONCEPTS},                        # 🏛️ FFSS's own circuits, recorded at deploy
                *({'label': p['label'], 'text': p['ttl']} for p in receipt.get('presets', []))]
    desk = ui.component_parts('pylab', module_base=shipped_modules(), sources=f'../{FLOW}{FLOW_PYTHON}' if receipt.get('python') else '', module='flow_lab',   # 🧰 from tools/
                              pyodide=_chat().RUNTIME['pyodide'], renderer=FLOW_RENDERER, renderer_options=FLOW_RENDERER_OPTIONS,
                              presets=presets, title='', item_label='🎯 槽',
                              text_label='📜 TTL（定義）', accept='.ttl,text/turtle')
    lab = (f'<section id="workbench" aria-labelledby="flow-heading"><h2 id="flow-heading">🏛️ モニアック式の実験台</h2>'
           '<p>📜 TTL で書いた槽と管を、🐍 FFSS の moniac_engine がそのまま流します（Pyodide の別室）。🧠 述語に指定した流路を矢印で表示します。</p>'
           f'{desk["html"]}{FLOW_NOTES}</section>' + ui.module_script(desk['js']))
    page = page.replace(slot, lab, 1).replace('</head>', f'<style>{desk["css"]}</style></head>', 1)

    if figures:
        page = page.replace('<img src="../media/flow/', '<img loading="lazy" decoding="async" src="../media/flow/')
        page = page.replace('</head>', '<style>.ui-page img{max-width:100%;height:auto}</style></head>', 1)
    return {f'tools/#{card["id"]}': page.encode('utf-8')}


# ── 🧠 リポジトリ地図: who copies what from whom, read from each repository's own vendor.lock.json (and Aoi's subtrees) ──
MAP = 'media/map/'                       # graph.json and map.svg, recorded at deploy time (pages.yml); not kept in git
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


def _map_name(repository: str) -> str:
    return repository.removeprefix(OWNER + '/')


def map_observations(locks: dict[str, dict | None], subtrees: dict | None, commits: dict) -> list[dict]:
    """One statement per recorded placement, not a claim that the code was executed."""
    observations = []
    for consumer, lock in sorted(locks.items()):
        target = f'{OWNER}/{consumer}'
        for row in (lock or {}).get('files', []):
            source = row['repository']
            if source == target:
                continue
            observations.append({'from': source, 'to': target, 'kind': 'vendor',
                                 'file': row['destination'], 'source_path': row.get('source'),
                                 'source_commit': row.get('commit'), 'blob_sha': row.get('blob_sha'),
                                 'sha256': row.get('sha256'), 'record_repository': target,
                                 'record_commit': commits[consumer], 'record_path': 'vendor.lock.json'})
    for child, head in sorted(((subtrees or {}).get('heads') or {}).items()):
        observations.append({'from': f'{OWNER}/Aoi', 'to': child, 'kind': 'subtree',
                             'file': head.get('optional', {}).get('subtree_prefix', '') + '/',
                             'child_head': head, 'record_repository': f'{OWNER}/Aoi',
                             'record_commit': commits['Aoi'], 'record_path': 'child-heads.json'})
    return sorted(observations, key=lambda r: (r['from'], r['to'], r['kind'], r['file']))


def map_edges(observations: list[dict]) -> list[dict]:
    """The precise original repository relationships, grouped for the textual overview."""
    edges = {}
    for row in observations:
        key = (_map_name(row['from']), _map_name(row['to']), row['kind'])
        edges.setdefault(key, []).append(row['file'])
    return [{'from': a, 'to': b, 'kind': kind, 'files': sorted(files)} for (a, b, kind), files in sorted(edges.items())]


# Explicit, non-exclusive presentation vocabulary for canonical files. The
# labels describe reviewed capabilities, not a claim about which API a
# historical consumer actually calls. Unclassified source paths remain in
# the original observation and are not guessed from their filenames.
MAP_TOPICS = {
    'command': 'コマンド実行', 'environment': '環境観測', 'validation': '検証',
    'data': 'データ', 'search': '検索・抽出', 'html-dom': 'HTML・DOM',
    'integrity': '完全性検証', 'visualization': '描画', 'signal': '波形・信号処理',
    'license': 'ライセンス', 'subtree': 'Aoi の subtree',
}
MAP_SOURCE_TOPICS = {
    ('myon-bioinformatics/cli_args', 'cli_args.py'): ('command',),
    ('myon-bioinformatics/yourself', 'yourself.py'): ('environment',),
    ('myon-bioinformatics/xprobe', 'xprobe.py'): ('validation', 'environment', 'search'),
    ('myon-bioinformatics/BlueProbe', 'blueprobe.py'): ('html-dom', 'validation', 'search'),
    ('myon-bioinformatics/CaChereCyCle', 'cacherecycle.py'): ('data', 'integrity', 'validation'),
    ('myon-bioinformatics/QueRyu', 'queryu.py'): ('data', 'search', 'integrity'),
    ('myon-bioinformatics/markdown', 'markdown.py'): ('data', 'html-dom', 'search'),
    ('myon-bioinformatics/NagoyAction', 'nagoyaction.py'): ('command', 'environment'),
    ('myon-bioinformatics/OneLaunchNumerousModules', 'olnm.py'): ('command',),
    ('myon-bioinformatics/PySaiyanWeBoo', 'pysaiyanweboo.py'): ('html-dom', 'visualization'),
    ('myon-bioinformatics/DRAgoWing', 'dragowing.py'): ('visualization',),
    ('myon-bioinformatics/SciSeqInfSuites', 'ssislib/wave.py'): ('signal',),
    ('myon-bioinformatics/SciSeqInfSuites', 'ssislib/signal.py'): ('signal',),
    ('myon-bioinformatics/Err-o-RoadRunner', 'erroroadrunner.py'): ('command', 'validation'),
}


def map_concept_input(graph: dict) -> dict:
    """Adapt recorded observations to ONTO's existing explicit-topic graph contract."""
    archived = set(graph['archived'])
    nodes, edges = {}, []

    def repository(full):
        identity = 'repo:' + full
        nodes.setdefault(identity, {'id': identity, 'name': ('🗄 ' if _map_name(full) in archived else '') + _map_name(full),
                                    'view_role': 'repository'})
        return identity

    for name in graph['repositories']:
        repository(f'{OWNER}/{name}')
    for row in graph['observations']:
        source, target = repository(row['from']), repository(row['to'])
        path = row.get('source_path')
        if row['kind'] == 'subtree':
            keys = ('subtree',)
        elif path in ('LICENSE', 'LICENSE.md', 'LICENSE.txt'):
            keys = ('license',)
        else:
            keys = MAP_SOURCE_TOPICS.get((row['from'], path), ())
        topics = []
        for key in keys:
            topic = 'topic:' + key
            nodes.setdefault(topic, {'id': topic, 'name': MAP_TOPICS[key], 'view_role': 'concept'})
            topics.append(topic)
        edges.append({'source': source, 'target': target, 'relation': row['kind'],
                      'topics': topics, 'observation': row})
    return {'schema': 'repo-map-observations/1', 'nodes': list(nodes.values()), 'edges': edges}


def _verified_provider_files(checkout: Path, files, key: str) -> tuple[str, dict[str, bytes]]:
    """Read retained provider source only when it matches the recorded Git revision."""
    if not (checkout / '.git').exists():
        raise FileNotFoundError('missing shared flow checkout: ' + key)
    commit = _checkout_commit(checkout)
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('invalid provider revision')
    verified = {}
    for name in files:
        expected = subprocess.run(['git', '-C', str(checkout), 'show', f'{commit}:{name}'],
                                  check=True, capture_output=True, timeout=30).stdout
        if (checkout / name).read_bytes() != expected:
            raise ValueError('provider source differs from recorded commit: ' + key + '/' + name)
        verified[name] = expected
    return commit, verified


def map_providers(root: Path = ROOT):
    """Reuse the checked-out ONTO and DRAgoWing already shared with the flow lab.

    Resolve the retained checkout SHA and verify the exact three source files
    before loading them. Do not fetch arbitrary providers from observed locks.
    """
    commits, paths = {}, {}
    for key, files in (
        ('onto', ('ontolib/knowledgegraph.py',)),
        ('dragowing', ('dragowing.py', 'vendor/tools/stdlib_min/plotly_min.py')),
    ):
        checkout = root / CHECKOUTS / 'flow' / FLOW_REPOSITORIES[key].split('/')[1]
        commit, _verified = _verified_provider_files(checkout, files, key)
        commits[key], paths[key] = commit, checkout / files[0]
    ontology = load_module('portfolio_map_knowledgegraph', paths['onto'])
    drawing = load_module('portfolio_map_dragowing', paths['dragowing'])
    return ontology, drawing, commits


def map_concept_view(graph: dict, root: Path = ROOT) -> tuple[dict, bytes | None, dict]:
    ontology, drawing, commits = map_providers(root)
    view = ontology.concept_memberships(map_concept_input(graph))
    if not view['spine']:
        return view, None, commits
    return view, drawing.figure_svg(map_membership_figure(view, drawing)), commits


def map_membership_figure(view: dict, drawing) -> dict:
    """Three display lanes for the same membership graph, without new assertions.

    A participant can occur in both outer lanes. The display IDs are role
    aliases only; ONTO retains the canonical ID and original statement IDs.
    DRAgoWing owns all figure construction and SVG rendering.
    """
    labels = {node['id']: node['name'] for node in view['nodes']}
    sides = {role: sorted({edge['target'] for edge in view['edges'] if edge['roles'][role]},
                          key=lambda node: (labels[node].casefold(), node))
             for role in ('source', 'target')}
    columns = [('source', sides['source'], -1, '#8763c4'),
               ('topic', view['spine'], 0, '#8245c4'),
               ('target', sides['target'], 1, '#299bbd')]
    lanes = {role: [role + ':' + member for member in members]
             for role, members, _, _ in columns}
    names = {role + ':' + member: labels[member]
             for role, members, _, _ in columns for member in members}
    positions = drawing.graph_lane_positions(
        list(lanes.values()), x_coordinates=[x for _, _, x, _ in columns])
    # Ask DRAgoWing to route all memberships together, preserving their order.
    # ONTO compacts statement IDs per (topic, participant, role); no new links.
    memberships = [(edge, role, color) for edge in view['edges']
                   for role, color in (('source', '#ad91d9'), ('target', '#79bed5'))
                   if edge['roles'][role]]
    edges = [(role + ':' + edge['target'], 'topic:' + edge['source'])
             for edge, role, _ in memberships]
    figure = drawing.graph_figure(
        list(positions), edges, positions=positions, node_labels=names,
        node_colors=[color for _, members, _, color in columns for _ in members],
        edge_colors=[color for _, _, color in memberships],
        title='提供元 — 関連する概念 — 利用先')
    for trace in figure['data']:
        if trace.get('ids'):
            trace['marker']['size'] = 12
        elif trace.get('mode') == 'lines':
            trace['line']['width'] = 1
            meta = trace['meta']
            meta['memberships'] = [
                {'topic': edge['source'], 'participant': edge['target'],
                 'role': role, 'statements': edge['roles'][role]}
                for i in meta.get('edge_indices', [])
                for edge, role, _ in (memberships[i],)]
    # Use the existing Plotly layout contract. Width/height only determine the
    # publication's image, never how many relations exist.
    layout = figure['layout']
    layout.update(width=1280, height=max(560, 48 * max(len(m) for _, m, _, _ in columns) + 100),
                  xaxis={'visible': False, 'range': [-1.38, 1.38]},
                  yaxis={'visible': False, 'range': [-.04, 1.04]})
    return figure


def record_map(output: Path, root: Path = ROOT, *, head=_ls_remote, raw=_raw, operations=True) -> list[str]:
    """🧠 Read every active repository's vendor.lock.json (and Aoi's child-heads.json) at its current commit and write
    ``output/media/map/graph.json`` and the ONTO/DRAgoWing ``map.svg`` when providers are available.
    Best effort: a repository that cannot be read is listed and is not treated as an empty lock."""
    catalog = json.loads((root / 'api/repos.json').read_text(encoding='utf-8'))
    names = [repo['name'] for repo in catalog['repos'] if not repo.get('archived')]
    commits, locks, missed, unavailable, subtrees = {}, {}, [], [], None
    for name in names:
        try:
            commits[name] = head(f'{OWNER}/{name}')
            data = raw(f'{OWNER}/{name}', commits[name], 'vendor.lock.json')
            locks[name] = json.loads(data) if data else None
            if name == 'Aoi' and (heads := raw(f'{OWNER}/Aoi', commits[name], 'child-heads.json')):
                subtrees = json.loads(heads)
        except Exception as exc:
            missed.append(f'⏸ {name}: {type(exc).__name__}')
            unavailable.append({'repository': name, 'reason': type(exc).__name__})
    observations = map_observations(locks, subtrees, commits)
    edges = map_edges(observations)
    folder = Path(output) / MAP
    folder.mkdir(parents=True, exist_ok=True)
    image = folder / 'map.svg'
    image.unlink(missing_ok=True)
    graph = {'schema': 'repo-map/2', 'commits': commits, 'repositories': sorted(names),
             'archived': sorted(repo['name'] for repo in catalog['repos'] if repo.get('archived')),
             'unavailable': unavailable, 'edges': edges, 'observations': observations}
    try:
        view, svg, providers = map_concept_view(graph, root)
        graph.update(concept_view=view, concept_providers=providers,
                     concept_status='recorded' if svg is not None else 'no_observations')
        if svg is not None:
            image.write_bytes(svg)
    except (OSError, ValueError, ImportError, AttributeError, subprocess.SubprocessError) as exc:
        graph.update(concept_status='unavailable', concept_error=type(exc).__name__)
        missed.append(f'⏸ concept view: {type(exc).__name__}')
    operational_image = folder / 'operations.svg'
    operational_image.unlink(missing_ok=True)
    timing_image = folder / 'operations-timing.svg'
    timing_image.unlink(missing_ok=True)
    concept_images = ('spine', 'drawing')
    for name in concept_images:
        (folder / f'operations-{name}.svg').unlink(missing_ok=True)
    if operations:
        try:
            adapter = load_module('portfolio_repo_operations', 'scripts/repo_operations.py')
            ontology, drawing, providers = map_providers(root)
            for name, render in zip(concept_images, (adapter.spine_concept_figure,
                                                      adapter.drawing_concept_figure), strict=True):
                try:
                    (folder / f'operations-{name}.svg').write_bytes(render(drawing))
                except (ValueError, TypeError, OSError, AttributeError) as exc:
                    missed.append(f'⏸ {name} concept: {type(exc).__name__}')
            import gh_identity
            nagoya = adapter.provider(root, 'NagoyAction', 'nagoyaction.py')
            xprobe = adapter.provider(root, 'xprobe', 'xprobe.py')
            timing = adapter.provider(root, 'myon-bioinformatics', 'tools/fleet_records.py')
            operational = adapter.collect(commits, tree=_tree, raw=raw, nagoya=nagoya,
                                          load_yaml=xprobe.load_yaml, ontology=ontology, gh=gh_identity,
                                          timing=timing, provider_root=root)
            operational['providers'].update(providers)
            graph['operations'] = operational
            svg = adapter.figure(operational, ontology, drawing)
            operational['figure_status'] = 'recorded' if svg is not None else 'no_observations'
            if svg is not None:
                operational_image.write_bytes(svg)
            try:
                timing_svg = adapter.timing_figure(operational, drawing)
                operational['timing_figure_status'] = 'recorded' if timing_svg is not None else 'no_observations'
                if timing_svg is not None:
                    timing_image.write_bytes(timing_svg)
            except (ValueError, TypeError, OSError, AttributeError) as exc:
                operational['timing_figure_status'] = 'unavailable'
                operational['timing_figure_error'] = type(exc).__name__
        except Exception as exc:
            state = graph.setdefault('operations', {'status': 'unavailable', 'reason': type(exc).__name__})
            state.update(figure_status='unavailable', figure_error=type(exc).__name__)
            missed.append(f'⏸ operational view: {type(exc).__name__}')
    (folder / 'graph.json').write_text(json.dumps(graph, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return [f'🧠 {len(commits)} repositories · {len(edges)} edges · {len(observations)} files', *missed]


def render_map(ui, output: Path | None = None) -> dict[str, bytes]:
    """The 🧠 map page from this build's graph.json (not in the lock, like the front page); ⏸ when nothing was read."""
    path = Path(output) / MAP / 'graph.json' if output else None
    graph = json.loads(path.read_text(encoding='utf-8')) if path and path.is_file() else None
    blocks = [{'type': 'text', 'text': '各リポジトリの vendor.lock.json と Aoi の subtree を公開時のコミットで観測し、関連する概念を中央に並べる。'
                                       '同じ概念に結び付いていても、別のリポジトリ間の依存やAPIの実行を意味しない。'}]
    if graph:
        users, uses = {}, {}
        for e in graph['edges']:
            users.setdefault(e['from'], []).append(e['to'])
            uses.setdefault(e['to'], []).append(e['from'])
        blocks += [{'type': 'kv', 'rows': [['🔗', f"{len(graph['edges'])} 本"], ['📦', f"{len(graph['commits'])} HEAD取得"],
                                           ['観測', 'vendor（配置の記録）・subtree（Aoi の子）']]},
                   {'type': 'links', 'items': [{'label': '観測・概念・根拠のJSON', 'href': f'../{MAP}graph.json'}]}]
        if graph.get('unavailable'):
            blocks.append({'type': 'text', 'text': '⏸ 取得不能: ' + ', '.join(row['repository'] for row in graph['unavailable'])})
        if graph.get('concept_status') == 'recorded' and (Path(output) / MAP / 'map.svg').is_file():
            view = graph['concept_view']
            nodes = {node['id']: node for node in view['nodes']}
            rows = []
            for topic in view['spine']:
                memberships = [edge for edge in view['edges'] if edge['source'] == topic]
                sources = sorted({nodes[edge['target']]['name'] for edge in memberships if edge['roles']['source']})
                targets = sorted({nodes[edge['target']]['name'] for edge in memberships if edge['roles']['target']})
                statements = {identity for edge in memberships for refs in edge['roles'].values() for identity in refs}
                rows.append([nodes[topic]['name'], f"{len(statements)} 記録 · 📤 {', '.join(sources)} · 📥 {', '.join(targets)}"])
            blocks += [{'type': 'image', 'src': f'../{MAP}map.svg', 'alt': '🧠 提供元・独立した概念・利用先の多対多ネットワーク'},
                       {'type': 'text', 'text': '左は提供元、中央は互いに独立した概念、右は利用先。同じリポジトリも両側に現れる。線は概念への参加（配置記録に基づく表示分類）であり、左右の全組合せの依存やAPI実行を示さない。未分類の元ファイルもJSONに残す。'},
                       {'type': 'section', 'title': '📋 概念ごと（提供元・利用先は別々の集合）',
                        'blocks': [{'type': 'kv', 'rows': rows}]}]
        else:
            blocks.append({'type': 'text', 'text': '⏸ 概念図は未生成（取得不能または観測なし）。'
                           + ('以下は観測済みの直接関係。' if graph['edges'] else '')})
        direct_rows = [
            [name, ' · '.join(part for part in (('📥 ' + ', '.join(sorted(uses[name]))) if name in uses else '',
                                               ('📤 ' + ', '.join(sorted(users[name]))) if name in users else '') if part)]
            for name in sorted(set(users) | set(uses), key=str.lower)]
        blocks.append({'type': 'section', 'title': '📋 リポジトリごと（直接関係）',
                       'blocks': [{'type': 'kv', 'rows': direct_rows}] if direct_rows else
                                 [{'type': 'text', 'text': '観測済みの直接関係はありません。'}]})
    else:
        blocks.append({'type': 'text', 'text': '⏸ このビルドでは記録していない'})
    adapter = load_module('portfolio_repo_operations', 'scripts/repo_operations.py')
    blocks.append({'type': 'section', 'title': '⚙️ 運用ビュー — GitHub Actions の脊椎',
                   'blocks': adapter.blocks((graph or {}).get('operations'),
                       image=bool(output and (Path(output) / MAP / 'operations.svg').is_file()),
                       timing_image=bool(output and (Path(output) / MAP / 'operations-timing.svg').is_file()),
                        spine_image=bool(output and (Path(output) / MAP / 'operations-spine.svg').is_file()),
                        drawing_image=bool(output and (Path(output) / MAP / 'operations-drawing.svg').is_file()))})
    page = ui.page_document({'schema': 'pswb-page/1', 'title': '🧠 リポジトリ地図', 'blocks': blocks}, module_base=shipped_modules()).replace(
        '</head>', '<style>.ui-page img{max-width:100%;height:auto}.ui-kv dd{overflow-wrap:anywhere}</style></head>', 1)
    return {'tools/#repo-map': page.encode('utf-8')}   # 🧰 a #panel of the one screen (render_shell), built for tools/


# ── 💬 横断チャット: scripts/chat.py in Pyodide with the pinned markdown.py · ascii_artist.py · cli_args.py (pages group);
# what it knows of the other repositories is recorded at deploy time (media/chat/, not kept in git) ──
CHAT = 'media/chat/'
_CHAT_SLOT = '💬chat-slot'
CHAT_CSS = '.ui-step [data-chat-say]{margin-top:8px}'    # 📇 the index's "💬 送る"; the chat itself is PySaiyanWeBoo's (chat.css)
# 💬 the page's part of the chat: the bubbles, Enter, chips and 😀 reactions are PySaiyanWeBoo's chat component (chat.js, pswbChat);
# here are only the bot (chat.py in Pyodide), 🤖 /ask (wllama) and the index's buttons
MODEL_IMPORT = 'import {createLocalModel} from "./vendor/pswb/js/local-model.js";'

CHAT_JS = ('import {pythonRoom} from "./vendor/pswb/js/async-task.js"; ' + MODEL_IMPORT + '\n') + r"""const $ = (s) => document.querySelector(s);
const cfg = JSON.parse($("#chat-config").textContent);
// 💬 The chat is the header's (PySaiyanWeBoo's chrome, a tool of kind chat): it opens beside whichever tool is in view, and stays open.
const talk = $(".ui-chrome [data-menu=chat]"), [chat] = pswbChat.bindChat(talk);
// 🐍 The shared PSWB room owns the worker, its source bundle, and teardown; this page owns status and command wiring.
let booting, ready = false, generation = 0;
const here = path => new URL(path, location.href).href;
const room = pythonRoom({
  runtime: cfg.runtime.pyodide, sources: cfg.sources, module: "chat",
  setup: ["configure_url", here(cfg.index), here(cfg.base)], onLost: failed
});
function failed(error) {
  generation++; ready = false; delete document.documentElement.dataset.chatReady;
  status({python: "⚠️ Python: " + (error?.message ?? error) + " · 送信で再試行"});
  chat.ready(); // a later submission may initialise a fresh worker; never replay a failed command
}
const python = async (name, args = [], kwargs) => {
  await boot();
  return room.call(name, args, kwargs);
};
const generateAnswer=createLocalModel(cfg.runtime);
let nliJudge;
async function judgeAsk(text,reply){
 const hypotheses = JSON.parse(await python("ask_nli_hypotheses",[text]));
 if (!hypotheses) return {failed:true};
 if (!Object.keys(hypotheses).length) return {};
 const epoch = generation;
 const closed = () => epoch !== generation || !room.ready;
 const label = "⏳ ⚖️ 判定モデル（初回 約470 MB）…";
 reply.text(label);status({model:label,gauge:{}});
 try {
   if (!nliJudge) {
     const {createNliJudge} = await import(new URL(cfg.nli, location.href).href);
     if (closed()) throw new DOMException("Chat closed", "AbortError");
     nliJudge = createNliJudge();
   }
   const scores = await nliJudge.score(text.replace(/^\s*\/ask\s*/i,"").trim(),hypotheses);
   if (closed()) throw new DOMException("Chat closed", "AbortError");
   return {scores:JSON.stringify(scores)};
 } catch (error) {
   if (closed()) throw error;
   return {failed:true};
 } finally {
   status({model:""});
 }
}
async function ask(text,reply){
 const useNli = /^\s*\/ask\s+--nli(?=\s|$)/i.test(text);
 const question = useNli ? text.replace(/^\s*\/ask\s+--nli/i,"/ask") : text;
 const nli = useNli && question.trim().toLowerCase() !== "/ask" ? await judgeAsk(question,reply) : {};
 const messages=JSON.parse(await python("ask_messages",[question],{place:place(),...(nli.scores ? {nli_scores:nli.scores} : {})}));    // ⚖️ Jev picks the 🔌 MCP tools the model may call
 const tools={list:JSON.parse(await python("ask_tools")),call:async(name,args)=>{reply.text(`🔧 /${name} …`);return JSON.parse(await python("ask_call",[name,args]))}};
 const {output,tokens,seconds,llm}=await generateAnswer(messages,(s,gauge)=>{reply.text(s);   // 🤖 while the model loads, the status line and its gauge say how far too
   if(gauge||said.model)status({model:gauge?s:"",gauge})},256,tools).finally(()=>{if(said.model)status({model:""})});
 return python("ask_html",[output,tokens,seconds],
     {threads:llm.isMultithread()?navigator.hardwareConcurrency:1,webgpu:llm.isSupportWebGPU(),nli_failed:!!nli.failed});
}
// 📍 what is open beside the chat goes with each message: the view's name and what it says of itself (the home list's), ☰'s sections
const place = () => { const view = globalThis.uiViews && document.getElementById(uiViews.current || "home");   // (a page with no views: the page itself)
  return JSON.stringify({name: view?.id, title: view ? view.dataset.title : document.title,
    about: view ? JSON.parse(view.dataset.about || "[]") : [$('meta[name="description"]')?.content].filter(Boolean),
    sections: [...document.querySelectorAll(".ui-chrome .ui-world-spots [data-here] a[data-head]")].map((a) => [a.textContent, a.getAttribute("href")])}); };
chat.respond = (text, reply) => /^\/ask(\s|$)/i.test(text.trim()) ? ask(text, reply) : python("reply_html",[text],{place:place()});
// ⏳ The status line (its first sign shows on 💬 itself): 🐍 as it starts (a gauge with no number: how far is not known), and while 🤖 the
// model loads, how far that is (a gauge with its numbers).
const said = {python: talk.querySelector("[data-chat-status]").textContent, model: "", gauge: undefined};
const status = (part) => { Object.assign(said, part);
  chat.status(said.model || said.python, said.model ? said.gauge : said.python.startsWith("⏳") ? {} : undefined); };
const box = talk.querySelector("[data-chat-input]");
// A hand near 💬 (or the chat opening) may start the Python worker, never the model runtime or weights.
const ahead = () => { if (!generateAnswer.frugal()) boot().catch(() => {}); };
for (const type of ["pointerover", "focusin", "touchstart"]) document.addEventListener(type, (event) => {
  if (event.target.closest?.('[data-menu=chat]>summary,a[href$="#chat"],a[href$="#' + chat.box.id + '"]')) ahead(); }, {passive: true});
// 🔥 The weights only on a yes: the first time the chat opens, a bubble offers to read them now and then the start of an /ask (who it is,
// the commands, the repositories, the tools) once, so the first /ask reads only its question. A question asked meanwhile waits for it.
chat.warm({ask: "🔥 /ask の 🤖 llama.cpp を先に温めますか？ 📦 約 560 MB（初回だけ・あとはブラウザが保持）· 📶 Wi-Fi 推奨"
    + (generateAnswer.frugal() ? " · ⚠️ いまはデータ節約中か低速回線" : ""),
  run: async () => { try {
    const messages = JSON.parse(await python("ask_messages", ["/ask"], {place: place(), trace: false})), tools = JSON.parse(await python("ask_tools"));
    await generateAnswer.warm(messages, (s, gauge) => status({model: gauge ? s : "", gauge}), tools);
    status({model: "", python: said.python + " · 🔥 🤖"});
  } catch (error) { status({model: "⚠️ 🤖 " + (error?.message ?? error)}); } }});
const idle = () => (globalThis.requestIdleCallback || setTimeout)(() => { if (globalThis.uiViews?.current === "home") ahead(); });   // the screen's 🏠 only: the front page waits for a hand on 💬
if (document.readyState === "complete") idle(); else addEventListener("load", idle);
const opened = () => { if (talk.open) boot().catch(() => {}); };
document.addEventListener("ui-chrome-chat", opened);
const inbox = () => { if (ready) for (const text of (globalThis.chatInbox ??= []).splice(0)) chat.say(text); };   // Other panels may hand a message to the shared chat.
addEventListener("chat-inbox", () => { talk.open = true; opened(); inbox(); });
// The chat owns report consultation. Its lazily mounted PSWB reader stays local.
document.addEventListener("click", async event => {
  const button = event.target.closest('[data-report-chat-share]');
  if (!button || button.disabled) return;
  const panel = button.closest('[data-ui-report]');
  const note = panel.querySelector('[data-report-chat-status]');
  let payload;
  try {
    const input = panel.querySelector('[data-report-input]').value.trim();
    const report = globalThis.pswbReport.junitReport(input, false);
    const short = value => Array.from(String(value ?? '').replace(/[\x00-\x1f\x7f]/g, ' ')).slice(0, 120).join('');
    payload = {counts: report.counts, failures: report.failures.slice(0, 100)
      .map(row => [short(row.class), short(row.name), row.kind]), failure_count: report.failures.length};
  } catch {
    note.textContent = '有効なJUnit XMLを貼り付けてください。共有していません。';
    return;
  }
  button.disabled = true;
  talk.open = true;
  note.textContent = "チャットを開いています。";
  try {
    if (!await python("attach_test_report", [JSON.stringify(payload)])) throw new Error("Invalid report");
    note.textContent = "集計と失敗名をチャットに共有しました。質問を編集して送信できます。";
    await chat.say("/test-results");
    if (!box.value.trim()) box.value = "/ask このテスト結果の不具合がわかる？";
    box.focus();
  } catch {
    note.textContent = "チャットに共有できませんでした。";
  } finally {
    button.disabled = false;
  }
});
// 📇 #chat, the index of what it answers, opens the chat beside it; each step there can be sent as it is. 🧯 #chat?triage: ready for a paste.
const index = (view) => { talk.open = true;
  for (const step of view.querySelectorAll(".ui-step")) { if (step.querySelector("[data-chat-say]")) continue;
    const button = Object.assign(document.createElement("button"), {type: "button", className: "ui-button", textContent: "💬 送る"});
    button.dataset.chatSay = step.querySelector("pre")?.textContent ?? "";
    step.querySelector(".ui-code")?.after(button); }
  if (/[?&]triage\b/.test(location.hash + location.search)) { box.value = "/triage "; box.focus(); } };
document.addEventListener("ui-chrome-view", (event) => { if (event.detail?.name === "chat") index(event.detail.root); });
addEventListener("hashchange", () => { if (globalThis.uiViews?.current === "chat") index(document.getElementById("chat")); });
document.addEventListener("click", (event) => {
  const chip = event.target.closest(".ui-step [data-chat-say]");
  if (chip) { talk.open = true; chat.say(chip.dataset.chatSay); }
});
let started = false;
function boot() {
  if (ready && room.ready) return Promise.resolve();
  if (booting) return booting;
  started = true;
  const epoch = generation;
  ready = false; chat.ready(false); delete document.documentElement.dataset.chatReady;
  status({python: "⏳ 🐍 Python（Pyodide）を読み込み中…"});
  booting = room.boot().then(({python: version, setup}) => {
    if (epoch !== generation || !room.ready) throw new DOMException("Chat closed", "AbortError");
    status({python: `✅ 🐍 ${version} · ${setup ?? "⏸ 索引なし"}`});
    ready = true; chat.ready(); document.documentElement.dataset.chatReady = "true";
    inbox();
  }).catch(error => {
    if (epoch === generation) { room.close(error); failed(error); }
    throw error;
  }).finally(() => { booting = undefined; });
  return booting;
}
addEventListener("pagehide", () => { generation++; ready = false; room.close(); nliJudge?.close(); delete document.documentElement.dataset.chatReady; });
addEventListener("pageshow", (event) => { if (event.persisted && started) boot().catch(() => {}); });
if (globalThis.uiViews?.current === "chat") index(document.getElementById("chat"));   // the screen opened on #chat, before this script ran
opened();
"""


@functools.lru_cache(maxsize=None)
def _chat() -> ModuleType:
    """💬 scripts/chat.py, loaded once (it imports the pinned markdown, ascii_artist and cli_args)."""
    return load_module('chat', 'scripts/chat.py')


def chat_sources() -> dict[str, str]:
    """The Python the page writes into Pyodide: chat.py and the pinned modules it imports, by file name (a package's as folder/file)."""
    chat = _chat()
    sources = {'chat.py': (ROOT / 'scripts/chat.py').read_text(encoding='utf-8')}
    for name in chat.MODULES:
        spec = importlib.util.find_spec(name)
        if spec.submodule_search_locations:              # 📦 a package (errlib): every module of it, under its folder
            for path in sorted(Path(spec.origin).parent.glob('*.py')):
                sources[f'{name}/{path.name}'] = path.read_text(encoding='utf-8')
        else:
            sources[f'{name}.py'] = Path(spec.origin).read_text(encoding='utf-8')
    return sources


def chat_books() -> list[dict]:
    """📇 The index as a runbook (records, search and state filter, as in olnm's guide): one book per kind of tool, one
    step per example; the expected reply is the bot's own where it needs nothing recorded at deploy time."""
    chat = _chat()
    groups = [('📝 Markdown', ('md', 'table', 'help', 'here')), ('🎨 ASCII art', ('ascii', 'box', 'flow')), ('🗂 圧縮 · 🔌 MCP', ('compress', 'mcp')),
              ('🔎 JSON / JSONL', ('find', 'show')), ('🧬 オントロジー', ('onto', 'guess')), ('🧷 OLNM', ('olnm',)),
              ('🧯 失敗 · 🤖 LLM', ('guide', 'triage', 'test-results', 'ask')), ('⌨️ もしかして', ())]           # (a runbook holds 1..8 books)
    recorded = {'compress': '🗂 TalkCompress の短い文と 📏 文字数（TalkCompress は公開時に記録）',
                'mcp': '🔌 ページの中の MCP サーバーが答える（✅ tools/call・⚠️ isError・❌ JSON-RPC のエラー。MAKIMONO のコードは公開時に記録）',
                'find': '🔎 公開時に取得できた JSON / JSONL の索引から検索', 'show': '👀 そのコミットの raw を読んで表に',
                'here': '📍 いま横で開いている道具の名前・自己紹介・見出し（画面がメッセージと一緒に教える）',
                'onto': '🧬 OnTautoLogy の概念の台帳（concepts.jsonl、索引のコミットの raw）から、属（似たものと共通）と種差（決め手）',
                'guess': '🎯 台帳の概念を 1 つ思い浮かべて y / n / ? で回答。最後に候補名を確認する',
                'guide': '🧭 CCCCに事前保存されたエラー型のグラフと部分検索索引。CI事例と原因候補・確認手順を表示（公開時に記録）',
                # argparse's error text varies by Python release; the live chat still shows its suggestions.
                'typo': '⌨️ もしかして: 入力ミスに近いコマンドや引数を提案する',
                'ask': '🤖 質問を送ると初回だけ約 560 MB のモデルを読み、端末の中で答える（⚡ WebGPU があれば GPU、なければ 🧮 CPU 1 スレッド）。'
                       '`/ask --nli 質問` は候補が空のときに判定モデルを端末内に読み込む（初回のみ約 470 MB）。'
                       '⚖️ Jev が渡した道具と 🔧 モデルが呼んだ道具（✅ 実行・❌ 渡していない／型が合わない）を答えの上に並べる'}
    books = []
    for label, names in groups:
        examples = [(name, example) for name in names for example in chat.COMMANDS[name][3]] or [('typo', t) for t in chat.TYPOS]
        steps = []
        for i, (name, example) in enumerate(examples):
            expect = recorded.get(name) or chat.respond(example, index={})
            steps.append({'id': f'{name}-{i}', 'title': f'{chat.COMMANDS.get(name, ("⌨️",))[0]} {example.splitlines()[0][:60]}',
                          'command': example, 'expect': expect if len(expect) <= 1000 else expect[:999] + '…'})
        books.append({'label': label, 'runbook': {'key': f'portfolio/chat/{names[0] if names else "typo"}', 'steps': steps}})
    return books


def chat_document(ui) -> str:
    """💬 One chat view: conversation, test report consultation and command index."""
    page = ui.page_document({'schema': 'pswb-page/1', 'title': '💬 横断チャット', 'description':
                             'markdown.py・ascii_artist・cli_args・TalkCompress・MAKIMONO・OnTautoLogy・OLNM・Err-o-RoadRunner をページの中の Python で。'
                             '公開リポジトリの JSON / JSONL を索引から検索できる。🔌 /mcp はページの中の MCP サーバー（Wikipedia・PokéAPI・oEmbed・Wikidata・UniProt・GitHub・索引・台帳）、'
                             '🤖 /ask は llama.cpp が端末の中で答え、⚖️ Jev が選んだその道具を呼ぶ。'
                             '送った文はどこにも送らない（/show は GitHub の raw を、/ask はモデルを読むだけ。🔌 API の道具だけは、その引数をその API へ）。',
                             'blocks': [{'type': 'text', 'text': _CHAT_SLOT},
                                        {'type': 'runbook', 'id': 'chat-index', 'choice': '📇 道具', 'books': chat_books()}]}, module_base=shipped_modules())
    report = ui.component_parts('report', module_base=shipped_modules())
    copy = '<button class="ui-button" type="button" data-report-copy>Copy summary</button>'
    status = '<p class="ui-report-status ui-muted" role="status" aria-live="polite" data-report-status>'
    if any(report['html'].count(part) != 1 for part in (copy, status)):
        raise ValueError('the shared report must have a single copy button and status')
    share = ' <button class="ui-button" type="button" data-report-chat-share>💬 不具合を相談</button>'
    note = ('<p class="ui-report-status ui-muted" role="status" aria-live="polite" data-report-chat-status>'
            '集計と先頭100件の失敗名のみ。原文は共有しません。</p>')
    report_html = report['html'].replace(copy, copy + share, 1).replace(status, note + status, 1)
    body = ('<p><a class="ui-button" href="#tools-chat">💬 チャットを開く</a>（ヘッダーの 💬。どの道具の横でも開いたまま使える）</p>'
            '<details data-chat-report><summary>🧾 テスト結果を取り込む（<abbr title="JUnit 形式のテスト結果 XML">JUnit XML</abbr>）</summary>'
            + report_html + '</details>'
            '<noscript><p>⏸ このチャットは JavaScript と Pyodide で動く。📇 索引のコマンドは scripts/chat.py でも試せる。</p></noscript>')
    slot = f'<p>{_CHAT_SLOT}</p>'
    if page.count(slot) != 1:
        raise ValueError('chat page has no single slot')
    page = page.replace(slot, body, 1).replace('</head>', f'<style>{CHAT_CSS}</style></head>', 1)
    return ui.add_part(page, {'css': report['css'], 'js': report['js']})


def chat_tool() -> dict:
    """💬 The chat among the screen's emoji (``add_site_chrome``'s ``tools``): PySaiyanWeBoo's chrome holds the conversation, and it stays
    open beside whichever tool is in view. Three chips: what it answers, 📍 what the tool beside it is, and 🤖 asking in plain words;
    📇 the index sends the rest. Keep this chat page-local, including attached test summaries."""
    commands = _chat().COMMANDS
    return {'💬': {'label': '横断チャット', 'label_en': 'Chat', 'slot': 'side', 'chat': {
        'placeholder': '/help · /flow a > b · onto', 'ready': False, 'status': '💤 🐍 開くと Python（Pyodide）を読み込む',
        'chips': [(f'{commands[name][0]} /{name}', commands[name][3][0]) for name in ('help', 'here', 'ask')]}}}


def chat_script(ui, page: str, path: str = 'tools/index.html') -> str:
    """💬 What answers in the header's chat, on both pages of the site (``path``: the screen, or ``index.html``): where 🐍 chat.py, its
    index, shared Python room and the browser model factory are from there, and CHAT_JS."""
    at = lambda target: posixpath.relpath(target, posixpath.dirname(path) or '.')
    config = {'runtime': _chat().RUNTIME, 'index': at(CHAT + 'index.json'), 'base': at(CHAT) + '/', 'sources': at(CHAT_SOURCES),
              'nli': at(ASSET_BASE + 'js/nli-judge.js')}
    data = json.dumps(config, ensure_ascii=False).replace('<', '\\u003c')
    wide = '@media not all and (max-width:960px){.ui-chrome [data-menu=chat] .ui-world-panel{width:min(560px,calc(100vw - 88px))}}'   # 📐 room for a table or a diagram
    script = CHAT_JS
    for module in ('js/async-task.js', 'js/local-model.js'):
        marker = f'"./vendor/pswb/{module}"'    # CHAT_JS starts from the Tools page
        if script.count(marker) != 1:
            raise ValueError(f'the chat script must import {module} exactly once')
        script = script.replace(marker, f'"./{at(ASSET_BASE + module)}"', 1)
    return ui.add_part(page, {'html': f'<script type="application/json" id="chat-config">{data}</script>', 'css': wide, 'js': script})


CHAT_SOURCES = 'tools/chat/sources.json'   # 🐍 chat_sources(), beside it: the page fetches them when the chat opens


def chat_panel(ui) -> dict[str, bytes | str]:
    """💬 The chat's panel (``chat_document``) and 🐍 the sources it fetches when it opens."""
    return {'tools/#chat': chat_document(ui), CHAT_SOURCES: json.dumps(chat_sources(), ensure_ascii=False)}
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
        for path in ('cacherecycle.py', 'store.jsonl'):
            data = raw(f'{OWNER}/CaChereCyCle', commit, path)
            if not isinstance(data, bytes) or len(data) > (8 << 20):
                raise ValueError(f'CCCC {path} is unavailable or oversized')
            (checkout / path).write_bytes(data)
        target = checkout / 'error-guide.json'
        subprocess.run([sys.executable, '-S', str(checkout / 'cacherecycle.py'),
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


def record_chat(output: Path, root: Path = ROOT, *, head=_ls_remote, raw=_raw, tree=_tree) -> list[str]:
    """💬 What the chat knows of the other repositories, at their current commits, under ``output/media/chat/``: index.json
    (observed JSON / JSONL paths and sizes, repository scan errors and README summaries from api/repos.json), TalkCompress's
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
        files += [[name, path, size] for path, size in blobs if path.lower().endswith(('.json', '.jsonl', '.ndjson'))]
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
    if lab_commit:
        index['lab_commit'] = lab_commit
    if guide:
        index['error_guide'] = guide
    (folder / 'index.json').write_text(json.dumps(index, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    return [f'💬 {len(commits)} repositories · {len(files)} JSON/JSONL · 🔌 MAKIMONO {lab} · 🗂 TalkCompress {compressor}', *missed]


# ── 🧰 道具 from other repositories (each card's ``build``: Ironmate's studios, the format lab, DRAgoWing's heatmap), built
# from their default branches at deploy time; each lives at tools/<card id>/, not at the repository's name ──
TOOLS = 'media/tools/receipt.json'       # what this build recorded; the pages live under their folders (not kept in git)
CHECKOUTS = '.test-deps'   # 🧪 local checkouts (CI pins them) that --stage builds the tools from, one folder per repository
_LINK_ATTR = re.compile(r'(?P<attr>\b(?:href|src)=)(?P<quote>["\'])(?P<url>[^"\']+)(?P=quote)')
_FORWARD_ONLY = re.compile(r'<meta\s+http-equiv=["\']?refresh', re.IGNORECASE)   # 🗑 a page that only forwards is not published


def tool_builds() -> dict[tuple[str, tuple[str, ...]], dict[str, str]]:
    """🧰 What the 🧰 Tools cards build from other repositories (each card's ``build``): (repository, run) → {page: card id}, one
    build for the cards that share one, each placed at tools/<id>/."""
    builds = {}
    for card in _front_module().portal_tools():
        if 'build' in card:
            build = card['build']
            builds.setdefault((build['repository'], tuple(build['run'])), {})[build.get('page', '')] = card['id']
    return builds


def place_built(built: Path, routes: dict[str, str], mapped: Path) -> set[str]:
    """🧰 Place a repository's built site under ``mapped``: each file goes to the folder of the longest ``routes`` prefix it is under
    (``{'': 'tools/slide-studio/', 'tools/': 'tools/other/'}``), and the links between them, a web manifest's shortcuts and
    scope follow the move. Returns the routes the build has no page (index.html) for: their files stay with the route above, so the
    others are placed (⏸ for that card only); a page that only forwards (meta refresh) is left out, and so is a page no card names
    (a second address of the same tool, or one no card took: Ironmate's slides/ and tools/): a link to it leads to its card's."""
    if '' not in routes:
        raise ValueError('a build places its root somewhere (routes has "")')
    missing = {page for page in routes if not (built / page / 'index.html').is_file()}
    routes = {page: folder for page, folder in routes.items() if not page or page not in missing}
    order, pages = sorted(routes, key=len, reverse=True), {page + 'index.html' for page in routes}
    def moved(path: str) -> str:
        prefix = next(prefix for prefix in order if path.startswith(prefix))
        if (path.endswith('/') and (built / path / 'index.html').is_file() and path not in routes) or (path.endswith('.html') and path not in pages):
            return routes[prefix] + ('' if path.endswith('/') else 'index.html')          # 🧰 an unnamed page: its card's page
        return routes[prefix] + path[len(prefix):]
    def link(source: str, url: str) -> str:
        parts = urlsplit(url)
        if not parts.path or parts.scheme or parts.netloc or parts.path.startswith('/'):
            return url
        target = posixpath.normpath(posixpath.join(posixpath.dirname(source), parts.path))
        if parts.path.endswith('/'):
            target = '' if target == '.' else target + '/'
        if target == '..' or target.startswith('../'):
            return url
        path = posixpath.relpath(moved(target), posixpath.dirname(moved(source))) + ('/' if parts.path.endswith('/') else '')
        return urlunsplit(('', '', path, parts.query, parts.fragment))
    for path in built.rglob('*'):
        if not path.is_file() or path.name == '.nojekyll':
            continue
        source = path.relative_to(built).as_posix()
        page = path.read_text(encoding='utf-8') if path.suffix == '.html' else ''
        if _FORWARD_ONLY.search(page) or path.suffix == '.html' and source not in pages:
            continue
        target = mapped / moved(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == '.html':
            target.write_text(_LINK_ATTR.sub(lambda m: m['attr'] + m['quote'] + link(source, m['url']) + m['quote'], page), encoding='utf-8')
        elif path.suffix == '.webmanifest':                    # 📱 one shared app opens its sibling tools under tools/
            manifest = json.loads(path.read_text(encoding='utf-8'))
            manifest['scope'] = posixpath.relpath('tools', posixpath.dirname(moved(source))) + '/'
            for shortcut in manifest.get('shortcuts', []):
                shortcut['url'] = link(source, shortcut['url'])
            target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        else:
            shutil.copyfile(path, target)
    return missing


def collect_tools(output: Path, checkouts: dict[str, Path], commits: dict[str, str]) -> dict:
    """Build each repository's tools (``tool_builds``) from its checkout (``checkouts``: repository → path) with this ``python``
    (📦 its pages group carries the locked PySaiyanWeBoo the tools render through) and place each at ``output/tools/<id>/`` (the 🧰
    screen takes its page in: ``tool_panels``), then write the receipt; a build that fails is left out, what was there stays."""
    made, failed = [], {}
    for (repository, run), pages in tool_builds().items():
        if repository not in checkouts:
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:       # build aside; what was there stays for a card the build did not make
                built, mapped = Path(tmp) / 'site', Path(tmp) / 'mapped'
                if run == ('portfolio:slide-studio',):
                    # Only the Office model and shell come from Ironmate. No historical site builder is executed.
                    load_module('publish_slide_studio', 'scripts/publish_slide_studio.py').publish(checkouts[repository], built)
                else:
                    done = subprocess.run([sys.executable, *(str(built) if arg == '{out}' else arg for arg in run)], cwd=checkouts[repository],
                                          check=True, capture_output=True, timeout=900, env=_their_env())
                    if '{out}' not in run:                   # 🌡️ one page on stdout
                        built.mkdir()
                        (built / 'index.html').write_bytes(done.stdout)
                missing = place_built(built, {page: f'tools/{card}/' for page, card in pages.items()}, mapped)
                failed.update({card: 'no page' for page, card in pages.items() if page in missing})   # ⏸ that card only
                for card in (card for page, card in pages.items() if page not in missing):
                    dest = Path(output) / 'tools' / card
                    if dest.exists():
                        shutil.rmtree(dest)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(mapped / 'tools' / card), str(dest))
                    made.append(card)
        except (OSError, subprocess.SubprocessError, ValueError, ImportError) as exc:
            failed.update({card: type(exc).__name__ for card in pages.values() if card not in made})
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
    for (repository, _), pages in tool_builds().items():
        if repository in checkouts:
            lines += [f"✅ {card} @ {commits[repository][:7]} → tools/{card}/" if card in receipt['made'] else
                      f"⏸ {card}: {receipt['failed'].get(card, 'not built')}" for card in pages.values()]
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
    """🧪 Build available tool checkouts, including providers already shared by flow, as recording does; None if absent."""
    found = {repository: _tool_checkout(root, repository) for repository, _ in tool_builds()}
    checkouts = {repository: path for repository, path in found.items() if (path / '.git').exists()}
    if not checkouts:
        return None
    return collect_tools(output, checkouts, {repository: _checkout_commit(path) for repository, path in checkouts.items()})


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
            data = built.read_bytes()
            if card['id'] == 'format-lab':
                notes = root / 'docs/format-lab'
                sample = _front_module().markdown_fragment(notes, 'verification.md')
                workbench = ('<details class="ui-panel"><summary>Markdown 検証の見本</summary>'
                             '<p><a href="verification.md" download>Markdown原本を保存</a></p>'
                             f'{sample}</details>').encode('utf-8')
                body, closing, tail = data.rpartition(b'</body>')
                if not closing:
                    raise ValueError('Format Lab document has no closing body')
                data = body + workbench + closing + tail
                for relative in ('verification.md', 'docs/guide.md'):
                    target = built.parent / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(notes / relative, target)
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
    return getattr(load_module(Path(path).stem, path), function) if path else globals()[function]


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
        made = make(ui, output) if recorded else make(ui)
        made = {f'tools/#{card["id"]}': made} if isinstance(made, str) else made
        if [key.partition('#')[2] for key in made if '#' in key] != [card['id']]:
            raise ValueError(f"🧰 {card['id']}: its maker makes one #panel, named as the card: {sorted(made)}")
        parts.update({key: data.encode('utf-8') if isinstance(data, str) else data for key, data in made.items()})
    return parts


def render_pages(ui, root: Path = ROOT) -> dict[str, bytes]:
    """🧰 This site's own parts (``card_parts``): the cards' #panels and the files they bring. Not in the lock: they are built from
    this repository's source at build time, so a hash would only make every change to a tool rewrite (and conflict on) the lock."""
    return card_parts(ui)


# ── 🧰 One screen: every tool is a #panel of tools/index.html, under one header, one foot and one ⚙️ ──
SHELL_PAGE = 'tools/index.html'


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
SAVES = {'txt': '📃 TXT', 'docx': '📄 Word', 'csv': '🧮 CSV', 'xlsx': '📊 Excel'}
SAVE_SOURCES = 'tools/save/python.json'   # 🐍 save_sources(): fetched when the room starts
SAVE_JS = r"""import {pythonRoom} from "./vendor/pswb/js/async-task.js";
const cfg = JSON.parse(document.querySelector("#save-config").textContent);
const said = text => { const out = document.querySelector(".ui-chrome [data-save-said]"), menu = out?.closest("details");
  if (out) { out.textContent = text; menu.open = true; } };   // 💾 stays open on what happened: a room takes a moment to start
const named = (title, kind) => ((title || "").replace(/[\\/:*?"<>|\u0000-\u001f\s]+/g, " ").trim().slice(0, 80).trim() || "page") + "." + kind;
const keep = (name, blob) => { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000); said("💾 " + name); };
const text = blocks => blocks.map(b => b.kind === "table" ? b.rows.map(row => row.join("\t")).join("\n") : b.kind === "rule" ? "――――"
  : b.kind === "item" ? "  ".repeat(b.depth) + b.mark + " " + b.text : b.text).join("\n\n") + "\n";
const cell = value => /[",\r\n]/.test(value) ? '"' + value.replaceAll('"', '""') + '"' : value;
const sheet = rows => rows.map(row => row.map(cell).join(",")).join("\r\n") + "\r\n";
const rowsOf = csv => { const rows = [[""]]; let quoted = false;                     // RFC 4180, as a spreadsheet writes it
  for (let i = 0; i < csv.length; i++) { const c = csv[i], row = rows[rows.length - 1];
    if (quoted) { if (c !== '"') row[row.length - 1] += c; else if (csv[i + 1] === '"') { row[row.length - 1] += '"'; i++; } else quoted = false; }
    else if (c === '"') quoted = true; else if (c === ",") row.push(""); else if (c === "\n") rows.push([""]); else if (c !== "\r") row[row.length - 1] += c; }
  if (rows[rows.length - 1].join("") === "") rows.pop(); return rows; };
let room;
const office = async (kind, blocks, title, saved) => {                               // 🐍 Ironmate writes Office XML; nothing here does
  room ??= pythonRoom({runtime: cfg.pyodide, sources: new URL(cfg.sources, location.href).href, module: "makimono_pyodide"});
  if (!room.ready) { said("⏳ 🐍"); await room.boot(); }
  const made = JSON.parse(await room.call("invoke_json", ["ironlib.page_ooxml", "page_file", JSON.stringify({args: [kind, blocks, title, saved]})]));
  return new Blob([Uint8Array.from(atob(made.base64), c => c.charCodeAt(0))], {type: made.type}); };
async function answer(event) {
  const d = event.detail || {}, scope = event.target, frame = scope.defaultView?.frameElement;
  const view = (frame || scope).closest?.("[data-ui-view]")?.id;
  if (!cfg.saves[view]?.includes(d.key) || !Array.isArray(d.blocks)) return;         // only a row this screen gave that tool
  const name = named(document.querySelector("#" + CSS.escape(view))?.dataset.title?.replace(/^\S+\s+/, "") || d.title, d.key);
  try {
    const own = scope.querySelector('a[download$=".csv"][href]');                    // 🧮 a tool's own CSV is its table
    const table = "csv,xlsx".includes(d.key) && own ? await (await (scope.defaultView || window).fetch(own.href)).text() : null;
    if (d.key === "txt") keep(name, new Blob([text(d.blocks)], {type: "text/plain;charset=utf-8"}));
    else if (d.key === "csv") keep(name, new Blob([table ?? d.blocks.filter(b => b.kind === "table").map(b => sheet(b.rows)).join("\r\n")], {type: "text/csv;charset=utf-8"}));
    else keep(name, await office(d.key, table === null ? d.blocks : [{kind: "table", rows: rowsOf(table)}], name.slice(0, -d.key.length - 1), d.saved));
  } catch (error) { said("⚠️ " + String(error?.message ?? error).trim().split("\n").pop()); }
}
const heard = new WeakSet(), hear = target => { if (target && !heard.has(target)) { heard.add(target); target.addEventListener("ui-chrome-action", answer); } };
hear(document);                                                                      // a view on the screen: its event comes up to here
// The studio reads the native clipboard in its frame, which must hold focus.
const focusStudioClipboard = event => {
  if (event.detail?.key === "clipboard") event.currentTarget.defaultView.focus();
};
const framed = frame => {
  try {
    const doc = frame.contentDocument;
    hear(doc);
    if (frame.closest("#slide-studio")) doc?.addEventListener("ui-chrome-action", focusStudioClipboard, {capture: true});
  } catch {}
};
document.querySelectorAll("iframe.ui-view-frame").forEach(framed);
document.addEventListener("load", event => { if (event.target.matches?.("iframe.ui-view-frame")) framed(event.target); }, true);
"""


def save_sources(root: Path = ROOT) -> dict[str, str]:
    """🐍 What the 💾 room loads (``tools/save/python.json``): MAKIMONO's room module and Ironmate's page writer with the workbook
    writer it calls, each as vendored. The slide writer is not here: no tool of this screen saves a deck through it."""
    from importlib.resources import files
    return {'makimono_pyodide.py': files('pswlib').joinpath('makimono_pyodide.py').read_text(encoding='utf-8'),
            **{f'ironlib/{name}.py': (root / 'vendor/ironlib' / f'{name}.py').read_text(encoding='utf-8')
               for name in ('page_ooxml', 'xlsx_ooxml', 'xlsx_spec', 'xml_structure')}}


def save_rows(ui, documents: dict[str, str]) -> tuple[dict[str, str], dict[str, list[str]]]:
    """💾 ``documents`` (view → its document) with each tool's ``saves`` declared as rows of 💾 (what the screen's header reads; a view's
    own declaration is kept), and view → the keys this screen answers. A tool that is not on the screen (⏸) declares nothing."""
    saves = {tool['id']: list(tool['saves']) for tool in _front_module().portal_tools() if tool.get('saves') and tool['id'] in documents}
    for view, keys in saves.items():
        own = ui.chrome_rows_of(documents[view])
        rows = [{'label': SAVES[key], 'key': key} for key in keys if key not in {row.get('key') for row in own.get('save', [])}]
        documents = {**documents, view: ui.chrome_rows_script({**own, 'save': [*own.get('save', []), *rows]})}
    return documents, saves


TOOL_IO_RAIL_JS = """
const chrome = document.querySelector("#tools-chrome");
const header = chrome.querySelector(":scope > .ui-world-tools");
const rail = chrome.querySelector(":scope > .ui-world-side");
for (const menu of header.querySelectorAll(':scope > [data-menu="open"], :scope > [data-menu="save"]')) {
  rail.insertBefore(menu, rail.querySelector(':scope > [data-menu="clip"]') || rail.querySelector(':scope > [data-menu="more"]'));   // 📂 💾 📋 ⋯
}
"""


# The desktop chrome rail is fixed on the right (48px buttons with 8px
# padding on both sides). Leave that strip outside a world's own map rail.
TOOL_WORLD_RAIL_CSS = """
@media (min-width: 961px) {
  [data-ui-view] .ui-world-body:has(> .ui-world-side) { padding-right: 68px; }
}
"""


def render_shell(ui, panels: dict[str, tuple[bytes | None, str | None]], samples: frozenset = frozenset(), *,
                 doors: tuple[dict, ...] | None = None) -> bytes:
    """🧰 tools/index.html: the screen every tool is a view of (``#gif``, ``#maps``, …; 🏠 ``#home`` lists them), built with
    PySaiyanWeBoo's ``views`` (``component_parts("views", …)``). ``panels`` maps the path a tool's document was built for to
    (document, repository): ``repository`` None is this site's own (an id it shares stops the build; another's, or one with no
    document, gets ⏸). An app
    with its own Content-Security-Policy runs in a frame, the others' parts join the screen (views decides). Each is named, described and
    ordered as its card (``tools_places``: 🚪's order). The header, the side and the foot are the site's (``add_site_chrome``) once."""
    places = {place['href']: place for place in tools_places()}
    front = _front_module()
    tools = {tool['id']: tool for tool in front.portal_tools()}
    rank = {href.partition('#')[2]: (i, 0) for i, href in enumerate(places)}
    groups = [tuple(tool['id'] for tool in card['with']) for card in front.PORTAL if card.get('with')]
    for group in groups:
        if group[0] in rank:
            rank.update({name: (rank[group[0]][0], i) for i, name in enumerate(group)})
    views = []
    for source in sorted(panels, key=lambda source: rank.get(ui.view_name(source, SHELL_PAGE), (len(rank), 0))):
        data, repository = panels[source]
        name = ui.view_name(source, SHELL_PAGE)
        tool = tools.get(name, {})
        page, place = data and data.decode('utf-8'), places.get(f'../tools/#{name}', {'label': tool.get('title', ''), 'text': tool.get('text', '')})
        if page and repository == 'myon-bioinformatics/Ironmate':
            page = _ironmate_frame_csp(page)
        if page and source == 'tools/heatmap/index.html':
            page = page.replace('href="https://myon-bioinformatics.github.io/tools/#image-studio"',
                                'href="#slide-studio"')                 # the same screen's view (a link that also works off the site's root)
            page = page.replace('🖼️ シーン JSON を Image Studio で開く ↗', '📽️ シーン JSON を画像・スライド工房で開く ↗')
            page = page.replace('Image Studio の「開く」で読み込み', '画像・スライド工房の「インポート → JSON」で読み込み')
        views.append({'source': source, 'document': page, 'title': place.get('label', ''), 'about': place.get('text', ''),
                      'repository': repository})
    description = 'myon-bioinformatics の道具を 1 つの画面で。🚪 で道具を選び、🏠 で一覧へ。'   # 📟 the board's first items while 🏠 is open
    names = {ui.view_name(view['source'], SHELL_PAGE) for view in views}
    screen = ui.component_parts('views', views, at=SHELL_PAGE, site=_site_url(), reserved=('door', 'door-select', 'tools-chrome'),
                                groups=[group for group in groups if set(group) <= names],
                                home={'title': '🧰 Tools', 'heading': '🧰 Tools', 'about': description})
    mark = '<!-- 🧰 views -->'                                             # the chrome first: a view's own header (🌍) is not the screen's
    sheet = posixpath.relpath(ASSET_BASE + 'css/bundle.css', posixpath.dirname(SHELL_PAGE))          # 🎨 the shared sheet, one file for both
    # The Tools side rail is fixed on desktop and can overlap the open settings panel.
    css = screen['css'] + '\n#tools-chrome .ui-world-tools [data-menu="settings"] > .ui-world-panel{z-index:3}' + TOOL_WORLD_RAIL_CSS
    page = ui.render_document(title='🧰 Tools', theme='modern', trusted_html=mark, css=css)
    page = page.replace('<html lang="en">', '<html lang="ja">', 1).replace('<head>', f'<head><meta name="description" content="{description}">', 1).replace('<style>', f'<link rel="stylesheet" href="{sheet}"><style>', 1)
    # Settings and favorites stay in the header. These existing PSWB menus
    # already follow the current view; move only their visual host.
    page = ui.add_part(page, {'js': screen['js'] + TOOL_IO_RAIL_JS})
    hosted = {ui.view_name(view['source'], SHELL_PAGE): view['document'] for view in views if view['document']}   # ⚙️ ⋯ what each view declares (Ironmate's 📋 💻)
    hosted, saves = save_rows(ui, hosted)                                  # 💾 a tool's own formats join the header's 💾 while it shows
    if saves:                                                              # what answers them listens from the start; it looks for the header only when a row is pressed
        config = json.dumps({'saves': saves, 'pyodide': _chat().RUNTIME['pyodide'], 'sources': posixpath.relpath(SAVE_SOURCES, posixpath.dirname(SHELL_PAGE))},
                            ensure_ascii=False).replace('<', '\\u003c')
        page = ui.add_part(page, {'html': f'<script type="application/json" id="save-config">{config}</script>', 'js': SAVE_JS})
    page = add_site_chrome(page, SHELL_PAGE, chat_tool(), views=hosted, samples=samples, doors=doors).replace(mark, screen['html'], 1)   # 💬 the one emoji of its own: 🚪 lists every place
    page = chat_script(ui, page)                                           # after the chrome's module: the chat is bound to its box
    icons = {'icon': '../assets/brand/favicon-32x32.png', 'touch_icon': '../assets/brand/myon-profile-icon.png'}   # 📱 the home-screen shortcut
    return ui.stamp_page_size(ui.home_label(page, '🧰 道具', **icons)).encode('utf-8')


@functools.lru_cache(maxsize=None)
def _site_url() -> str:
    return json.loads((ROOT / 'services.json').read_text(encoding='utf-8'))['services']['portfolio']['pages']['url']


def generate(root: Path = ROOT, ui=None, commit: str | None = None) -> dict[str, bytes]:
    lock = json.loads((root / 'pswb-assets.lock.json').read_text(encoding='utf-8'))
    if lock['schema'] != 'pswb-generated/3':
        raise ValueError('unsupported generated asset lock')
    commit = commit or installed_commit()
    verify_pin(commit, root)
    if commit != lock['commit']:
        raise ValueError(f'generator provenance mismatch: installed {commit[:8]}, lock {lock["commit"][:8]}')
    if ui is None:
        import pysaiyanweboo as ui
    result = render(ui)                         # 🔒 what the pinned generator writes: locked by hash
    if set(lock['outputs']) != set(result):
        raise ValueError('generated output paths differ from the shared assets')
    for target, data in result.items():
        if hashlib.sha256(data).hexdigest() != lock['outputs'][target]:
            raise ValueError(f'generated asset hash mismatch: {target}')
    return {**result, **render_pages(ui, root)}   # 🧰 this site's own parts: built from its source, which git already holds


def validate_output(output: Path, root: Path = ROOT) -> None:
    output = output.resolve()
    if output == root.resolve() or root.resolve().is_relative_to(output):
        raise ValueError('output must not overwrite the source snapshot')


def build(output: Path, root: Path = ROOT) -> None:
    validate_output(output, root)
    _write_site(output, root, generate(root))


def _write_site(output: Path, root: Path, generated: dict[str, bytes]) -> None:
    """Assemble the site from the assets and local panels already verified in this build."""
    import pysaiyanweboo as ui
    samples = recorded_samples(output)
    if not (output / GUIDE_DEMO_RECEIPT).is_file() and (root / GUIDE_DEMO_SOURCES).is_file():
        record_guide_demos(output, root, local_only=True)
    snapshot = _front_snapshot(root, samples, recorded_guide_demos(output))
    payload = {**generated, **render_front(root, samples, snapshot=snapshot), **card_parts(ui, output, recorded=True)}
    own = {key: (payload.pop(key), None) for key in [key for key in payload if '#' in key]}   # 🧰 every #name is a panel
    panels = {**own, **tool_panels(output, root)}
    music = load_module("publish_composition", "scripts/publish_composition.py")
    if music.attach_music_view(panels):
        payload[music.PLAYER] = music.audition_js(_chat().RUNTIME['pyodide']).encode()
        payload['tools/listen/python.json'] = json.dumps(music.python_sources(root), ensure_ascii=False).encode()
    payload[SHELL_PAGE] = render_shell(ui, panels, samples, doors=snapshot[1])
    payload[SAVE_SOURCES] = json.dumps(save_sources(root), ensure_ascii=False).encode()   # 🐍 beside the screen: fetched on the first 📄 📊
    for name, data in payload.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    # Publish the active asset provenance beside the generated files.
    (output / ASSET_BASE / 'generated.lock.json').write_bytes(
        (root / 'pswb-assets.lock.json').read_bytes())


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


def stage(output: Path, root: Path = ROOT) -> None:
    """Stage the public static files and generated files for tests and local previews."""
    validate_output(output, root)
    generated = generate(root)  # Fail closed before copying anything; keep the exact verified bytes.
    copy_source(output, root)
    stage_tools(output, root)   # 🧰 first: the screen takes in the tools that are its panels
    _write_site(output, root, generated)


README_TOOLS = ('<!-- 🧰 tools: --refresh-lock writes this table from the cards (front_page.py PORTAL) -->', '<!-- /🧰 tools -->')


def tools_readme() -> str:
    """One row per tool: purpose, assembly location, declared providers and links from the same PORTAL card."""
    front = _front_module()
    rows = ['| 🏷️ 道具 | 📝 説明 | 🛠️ 組み立てる場所 | 🧩 部品の提供元 | 🔗 開く |', '| --- | --- | --- | --- | --- |']
    for card in front.PORTAL:
        makers = []                                                         # 🗂 a card that holds tools: where each of them is put together
        for tool in [tool for tool in front.portal_tools() if tool is card or tool in card.get('with', ())] or [card]:
            maker = (tool['build']['repository'].split('/')[1] if 'build' in tool else 'このサイト' if card['links'][0][1].startswith('./')
                     else ' · '.join(card.get('from', ())) or '—')             # 🧭 a page elsewhere: its own repository
            makers.append('このサイト' if tool.get('build', {}).get('run') == ('portfolio:slide-studio',) else maker)
        maker = ' · '.join(dict.fromkeys(makers))
        providers = ' · '.join(card.get('from', ())) or '—'
        links = ' · '.join(f'[{label.removesuffix(" →")}]({urljoin(front._site_url, href)})' for label, href in card['links'])
        rows.append(f"| {card['title']} | {card['text']} | {maker} | {providers} | {links} |")
    return '\n'.join(rows)


def refresh_lock(root: Path = ROOT) -> dict:
    """After uv.lock moves PySaiyanWeBoo: rewrite the lock from the installed generator (its shared assets; the generated files are not kept in
    git) and README's table of the cards (``tools_readme``), which a new card also changes."""
    import pysaiyanweboo as ui
    commit = installed_commit()
    verify_pin(commit, root)
    lock = {
        'schema': 'pswb-generated/3',
        'generator': 'pysaiyanweboo (pyproject.toml pages group)',
        'commit': commit,
        'outputs': {target: hashlib.sha256(data).hexdigest() for target, data in render(ui).items()},
    }
    (root / 'pswb-assets.lock.json').write_text(json.dumps(lock, indent=2) + '\n', encoding='utf-8')
    readme = root / 'README.md'
    if readme.is_file():                                                  # 🧰 the table between its marks, nothing else
        text = readme.read_text(encoding='utf-8')
        start, end = (text.index(mark) for mark in README_TOOLS)
        readme.write_text(text[:start + len(README_TOOLS[0])] + '\n' + tools_readme() + '\n' + text[end:], encoding='utf-8')
    return lock


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='write the generated assets under this directory')
    parser.add_argument('--copy-source', type=Path, metavar='DIR', help='copy the static files served verbatim by Pages')
    parser.add_argument('--stage', type=Path, help='write the whole site (source tree plus generated assets) under this directory')
    parser.add_argument('--refresh-lock', action='store_true',
                        help="rewrite pswb-assets.lock.json from the installed generator, and the README's 🧰 table from the cards")
    parser.add_argument('--record-samples', type=Path, metavar='DIR',
                        help="🎥 record a moving sample of every repository's Pages and of every 🧰 Tools card's page under DIR/media/pages/ (Chromium; best effort)")
    parser.add_argument('--record', type=Path, metavar='DIR',
                        help="📼 what the cards record at deploy time, under DIR (each card's record: 🌊 media/flow/, 🧠 media/map/, "
                             "💬 media/chat/), and 🧰 the tools the cards build from other repositories' default branches (DIR/tools/<id>/)")
    args = parser.parse_args(argv)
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
    if args.refresh_lock:
        print(json.dumps(refresh_lock(), indent=2))
    if args.output:
        build(args.output)
    if args.stage:
        stage(args.stage)
    if not (args.refresh_lock or args.output or args.stage or args.copy_source or args.record_samples or args.record):
        parser.error('give --output DIR, --stage DIR, --refresh-lock, --record DIR and/or --record-samples DIR')


if __name__ == '__main__':
    raise SystemExit(main())
