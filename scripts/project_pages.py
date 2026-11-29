"""Generate the shared browser assets from the pinned PySaiyanWeBoo dependency.

The generator is the ``pysaiyanweboo`` module from the ``pages`` dependency group (a git dependency
pinned by commit in ``pyproject.toml``; ``uv run --locked --only-group pages`` installs it). ``web-ui-assets.lock.json`` records that commit and the
SHA-256 of every output, so a build fails closed when the installed module is not the
pinned commit or when its output drifted from the lock. The generated files are not kept in git: ``--output DIR``
writes them (Pages overlays them on its build), ``--stage DIR`` writes the whole site for tests and local previews,
and ``--refresh-lock`` rewrites the lock after the pin moves.

The 🧰 Tools cards (scripts/front_page.py ``PORTAL``) list the practical pages, each one working on what the visitor brings:
the 💬 cross-repo chat (scripts/chat.py, run by Pyodide in the page; its card's ``record`` indexes the other repositories at deploy
time, ``--record``) and PySaiyanWeBoo's own tool documents (🧾 the JUnit reader, whose 🧯 hands a run to the chat's /triage), published with
the portfolio's shortcut label and icons, and 🪐 the world (scripts/world.py: the travel world, 🏫 the school, 🗼 the parallel
cities, 🎬 the camera: the screen's #worlds panel). Each repository's own Pages carry its 🧩 機能一覧 / 🔬 検証ガイド / 🎞 GIF デモ; nothing here copies them.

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
from urllib.parse import urljoin, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
ASSET_BASE = 'tools/vendor/web-ui/'
# 📄 HTML import now shares core.css through the pinned provider's html_import_files contract.
ASSETS = ('js/navigation.js', 'js/ui.js', 'js/records.js', 'js/coordinates.js', 'js/async-task.js')   # 📜 the modules a page or a tool imports
# 🎨 one sheet per page: the top's core.css (tokens, base, components, modern), the Tools screen's bundle.css (every sheet)
STYLESHEET_BUNDLES = {'css/bundle.css': 'bundled_css', 'css/core.css': 'core_css'}
DISTRIBUTION = 'pysaiyanweboo'
# 🌍 One document: the school, the cities and the camera are its #school, #tokyo and #camera (no forwarding pages).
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
    'site.config.json',
    'tools/vendor/web-ui/LICENSE',
)

# 🧯 the report's current run to the 💬 chat's /triage (Err-o-RoadRunner), on the same screen: the chat takes it from its inbox
REPORT_TRIAGE_JS = ("document.querySelector('[data-report-triage]')?.addEventListener('click',()=>{"
                    "const text=document.querySelector('[data-report-input]')?.value.trim();if(!text)return;"
                    "(globalThis.chatInbox??=[]).push('/triage '+text);dispatchEvent(new Event('chat-inbox'))})")   # 💬 the header's chat opens beside the report


def report_page(ui) -> str:
    """🧾 PySaiyanWeBoo's test report with a 🧯 button beside "Copy summary": the pasted run goes to the chat's /triage, and the
    header's chat opens beside the report."""
    page, copy = ui.report_document(), '<button class="ui-button" type="button" data-report-copy>Copy summary</button>'
    if page.count(copy) != 1 or page.count('</main>') != 1:
        raise ValueError('the test report has no single Copy summary button')
    page = page.replace(copy, copy + ' <button class="ui-button" type="button" data-report-triage>🧯 /triage</button>', 1)
    return page.replace('</main>', '</main>' + ui.module_script(REPORT_TRIAGE_JS), 1)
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
    dialogue = WLLAMA_JS + f'\nconst worldAnswer = localModel({json.dumps(runtime)});\n' + warm
    dragon_png, dragon_grid = ('./' + path.removeprefix('tools/') for path in DRAGON_ASSETS)
    return shell.document(ui, _world(), maps, css, js, dialogue,
                          dragon_png=dragon_png, dragon_grid=dragon_grid, site_words=tools_words())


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
    """Read the immutable dependency pin ([tool.uv.sources] in pyproject.toml); refresh must never adopt another install."""
    import tomllib
    sources = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8')).get('tool', {}).get('uv', {}).get('sources', {})
    source, rev = sources.get(DISTRIBUTION, {}), sources.get(DISTRIBUTION, {}).get('rev', '')
    if source.get('git') != 'https://github.com/myon-bioinformatics/PySaiyanWeBoo' or not re.fullmatch(r'[0-9a-f]{40}', rev):
        raise ValueError('expected one full PySaiyanWeBoo commit pin')
    return rev


def verify_pin(commit: str, root: Path = ROOT) -> None:
    if commit != pinned_commit(root):
        raise ValueError('installed generator differs from the pyproject.toml pin')


def render(ui) -> dict[str, bytes]:
    """PySaiyanWeBoo's shared assets (tools/vendor/web-ui/), keyed by their published paths; a tool's own files come with its card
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
@functools.lru_cache(maxsize=None)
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
    site, places, cards = 'https://myon-bioinformatics.github.io/tools/', {}, _front_module().PORTAL
    for first in (True, False):                                           # the tools first: a relative's link never names a tool
        for card in cards:
            for label, href in card['links'][:1] if first else card['links'][1:]:
                href = prefix + href[2:] if href.startswith('./') else prefix + 'tools/' + href[len(site):] if href.startswith(site) else href
                name = re.sub(r'[^a-z0-9]+', '-', href.partition('tools/')[2].removesuffix('.html').lower()).strip('-') or card['id']
                mark, _, words = (card['title'] if first else label.removesuffix(' →')).partition(' ')
                places.setdefault(href, {'id': name, 'href': href, 'label': f'{mark} {words}', **({'text': card['text']} if first else {})})
    return list(places.values())


def tools_words() -> dict[str, list[str]]:
    """🌐 The 🧰 Tools cards' names in the ten other languages of 🌐 (each card's ``words``: its title and its links' words; 開く, the
    word every card's first link says), as PySaiyanWeBoo's chrome takes them: wherever a page shows one
    (the board, ☰, 🚪, a card), it reads in the visitor's language."""
    opens = {'開く': ['Open', 'Ouvrir', 'Abrir', 'Abrir', 'افتح', '打开', 'Открыть', 'Buka', 'Öffnen', 'Fungua']}
    return {**opens, **{ja: row for card in _front_module().PORTAL for ja, row in card.get('words', {}).items()}}


@functools.lru_cache(maxsize=None)
def front_doors(samples: frozenset = frozenset()) -> tuple[dict, ...]:
    """🚪 Every page one step from the front page, read from the front page itself (PySaiyanWeBoo's ``page_doors``): a link added to
    it (a card, a card's link, a project, a note) is a row of 🚪, named by the headings above it (🧰 Tools › 🪐 仮想・拡張エリア ›
    🗼 パラレル東京). Nothing is listed for 🚪 anywhere else."""
    import pysaiyanweboo as ui
    return tuple(ui.page_doors(_front_module().document(ROOT, samples=samples)))


def tools_site(prefix: str = '../', tools: dict | None = None, *, home: bool = True, samples: frozenset = frozenset()) -> dict:
    """🧰 What this site says of itself to PySaiyanWeBoo's ``add_site_chrome`` (its ``site``), for a page ``prefix`` below the root:
    🏠 back to the cards (``home=False``: the front page itself), ``tools``, the emoji the page adds (``{'🔗': {'label': …, 'links': […]}}``),
    the cards' titles after what the page says of itself on the board, the cards' names in 🌐's languages (``tools_words``), 🚪 every
    page one step from the front page (``front_doors``, with ``samples``, what was recorded for it) and, after the pull-down, 🐦 the X
    account. ☰ is each page's own."""
    return {'home': prefix + 'index.html#tools' if home else False, 'tools': tools or {},
            'items': [{'text': card['title']} for card in _front_module().PORTAL], 'words': tools_words(),
            'door': [{'emoji': '🏠', 'label': 'Tools', 'href': prefix + 'index.html#tools'},         # 🌐 the names are the chrome's words (data-words)
                     *({**door, 'href': prefix + door['href'][2:] if door['href'].startswith('./') else door['href']} for door in front_doors(frozenset(samples)))],
            'foot': [{'emoji': '🐦', 'label': f'X (Twitter) @{X_URL.rpartition("/")[2]}', 'href': X_URL}]}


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
                    samples: frozenset = frozenset()) -> str:
    """🧰 The parts both pages of the site share (``index.html``, ``tools/index.html``: ``path``): PySaiyanWeBoo's ``add_site_chrome``,
    the one the repositories' guides carry, told what this site is (``tools_site``): 📟 the board (what the page says of itself, then
    the cards), 🫧, 🏠 ⭐ ⚙️, ☰ ⋯, and 🚪 every page one step from the front page, 🐦 X and 📦 at the foot. What a page asks of the header it declares itself
    (``chrome_rows_script``: the front page's 🧾), and ``views``, a screen's panels (name → document), bring theirs while they show.
    ⌨️ ``add_skip_link`` puts the keyboard's way past the header first."""
    import pysaiyanweboo as ui
    prefix = '../' * path.count('/') or './'
    return add_skip_link(ui.add_site_chrome(page, [], title=title, site=tools_site(prefix, tools, home=home, samples=samples), views=views))


def render_front(root: Path = ROOT, samples=frozenset()) -> dict[str, bytes]:
    """The portfolio's own front page (scripts/front_page.py), built from profile.json, api/repos.json and projects.json, with the
    site's shared header, side and foot (``add_site_chrome``: the board reads the page's description, ☰ lists its sections).

    It is not in the lock: api/repos.json is refreshed by a workflow, and the page must follow it without a lock refresh."""
    import pysaiyanweboo as ui
    front = _front_module()
    page = add_site_chrome(front.document(root, samples=samples), 'index.html', {**front.LINKS, **chat_tool()}, title='MYON', home=False, samples=samples)
    return {'index.html': ui.stamp_page_size(chat_script(ui, page, 'index.html')).encode('utf-8')}   # 💬 the same chat as the screen's, from the root


HTML_IMPORT = posixpath.dirname(HTML_IMPORT_MODULE) + '/#html-import'   # 📄 its document beside its module (it imports ../vendor/…)


def html_import_files(ui):
    return ui.html_import_files(shared_base="../vendor/web-ui", docs_href="../../docs/html-import.md")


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
    return ui.gif_maker_document(filename='gif-kobo.gif', css=ui.bundled_css())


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


def tools_samples() -> dict[str, tuple[list[str], str]]:
    """🧰 ``tools/<id>`` → (every page the card opens, the card's title): what ``--record-samples`` records for the 🧰 Tools cards."""
    front = _front_module()
    return {f'tools/{card["id"]}': ([urljoin(front._site_url, href) for _, href in card['links']], card['title']) for card in front.PORTAL}


def sample_stand_in(title: str) -> str:
    """🖼 What a 🧰 Tools card's picture shows when its page could not be recorded: the page's name and ⏳, in the site's look,
    so the cards stay alike (``record_samples(stand_ins=…)``)."""
    import pysaiyanweboo as ui
    return ui.page_document({'schema': 'web-ui-page/1', 'title': title, 'theme': 'modern', 'blocks': [
        {'type': 'heading', 'text': '🎥 ⏳', 'level': 2}, {'type': 'text', 'text': 'このページはまだ撮れていません。次の公開で撮り直します。', 'muted': True}]})


def record_samples(output: Path, pages: dict[str, str | list[str]], *, viewport=(392, 704), size=(240, 432), max_bytes=300_000,
                   browser=None, captions: dict[str, str] | None = None, stand_ins: dict[str, str] | None = None,
                   taps: dict[str, str] | None = None) -> list[str]:
    """🎥 Open each page in Chromium at phone size, keep the top and one screen further down, and write a two-frame GIF
    per name as ``output/media/pages/<name>.gif`` with gif.js (a name may hold a folder: ``tools/gif``). A name with several
    pages (a list: a card's relatives) keeps the top of each instead, a frame per page. The caption is
    ``captions[name]``, else ``🌐 name``. Best effort: one line per name (🎥 / ⏸). A name in ``stand_ins`` (name → HTML) whose
    page cannot be opened gets that HTML as its picture instead (⏸ … 🖼), so it is never left without one. ``taps[name]``: what
    to tap first on a page that opens with a choice (a selector; the first one shown), so the picture is the page behind it.
    ``browser``: a launched Playwright browser to use (a caller already inside Playwright); otherwise Chromium is started."""
    if browser is None:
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


# ── 🌊 流れの実験室: every FFSS scene as it moves (FFSS's demo GIFs) and every DRAgoWing figure from the same records ──
FLOW = 'media/flow/'                     # recorded at deploy time (pages.yml), with receipt.json; not kept in git
FLOW_REPOSITORIES = {'ffss': 'myon-bioinformatics/FluidFullSpeedSimulation', 'dragowing': 'myon-bioinformatics/DRAgoWing', 'onto': 'myon-bioinformatics/ONTO'}
FLOW_EXPERIMENTS = ('E30', 'E31', 'E32')
# 📊 which DRAgoWing figure sits with which FFSS scene; a figure not named here still shows, after the scenes
FLOW_FIGURES = {'circulation': ('blood-flow',), 'coal-power': ('energy-coal',), 'combined-cycle': ('energy-gtcc',),
                'heat-pump': ('balance-point',), 'hrsg-loop': ('pinch-tq',), 'startup': ('startup',), 'metal': ('rate-window',)}


def collect_flow(output: Path, ffss: Path, dragowing: Path, commits: dict[str, str], onto: Path | None = None) -> dict:
    """Run FFSS's experiments and every demo in ``ffss`` and DRAgoWing's figures from those same records in ``dragowing``
    (both ``python -S``, standard library only), copy each GIF and SVG to ``output/media/flow/`` and write the receipt
    (commits, the demos as FFSS lists them in demos.json, and the figures made) there; returns the receipt."""
    folder = Path(output) / FLOW
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        run = lambda cwd, *args: subprocess.run([sys.executable, '-S', *args], cwd=cwd, check=True, capture_output=True, timeout=900, env=_their_env())
        for experiment in FLOW_EXPERIMENTS:
            run(ffss, 'fluidfullspeedsimulation.py', 'run', experiment, '--jsonl', str(tmp / f'{experiment}.jsonl'))
        (tmp / 'records.jsonl').write_bytes(b''.join((tmp / f'{e}.jsonl').read_bytes() for e in FLOW_EXPERIMENTS))
        run(ffss, 'fluidfullspeedsimulation.py', 'demos', '--out-dir', str(tmp / 'demos'))      # 🎞 all of them, none picked
        run(dragowing, 'dragowing.py', '--ffss', str(tmp / 'records.jsonl'), '--out', str(tmp / 'figures'))
        listed = json.loads((tmp / 'demos' / 'demos.json').read_text(encoding='utf-8'))['demos']
        demos = []
        for demo in listed:
            gif = tmp / 'demos' / demo['file']
            if gif.is_file():
                shutil.copyfile(gif, folder / f"{demo['id']}.gif")
                demos.append({key: demo[key] for key in ('id', 'icon', 'scene', 'fluid')})
        figures = []
        for svg in sorted((tmp / 'figures' / 'svg').glob('F*_*.svg')):
            shutil.copyfile(svg, folder / svg.name)
            figures.append(svg.stem)
    # 🏛️ the lab: FFSS's verified circuits as TTL (its own export_ttl, with the hub's icon and unit), and 🐍 the Python the page runs
    circuits = run(ffss, '-c', "import json, fluidfullspeedsimulation as F\n"
                   "line = lambda key, value: f'<urn:ffss:spec> <urn:ffss:field:{key}> {json.dumps(value, ensure_ascii=False)} .\\n'\n"
                   "print(json.dumps([{'label': f\"🏛️ {h['icon']} {k}\", 'ttl': F.export_ttl(k) + line('icon', h['icon']) + line('title', k)"
                   " + line('unit', h['unit'])} for k, h in F.HUB_FLOWS.items()]))")
    python = {name: (Path(ffss) / name).read_text(encoding='utf-8') for name in ('moniac_engine.py', 'fixedq.py', 'fluids.py')}
    python |= {'dragowing.py': (Path(dragowing) / 'dragowing.py').read_text(encoding='utf-8'),
               'flow_lab.py': (ROOT / 'scripts/flow_lab.py').read_text(encoding='utf-8')}
    (folder / FLOW_PYTHON).write_text(json.dumps(python, ensure_ascii=False), encoding='utf-8')
    presets = json.loads(circuits.stdout)
    if onto is not None:
        case = onto / 'examples/procedure-guide/housing-contract.json'
        result = run(ffss, str(ROOT / 'scripts/onto_flow.py'), str(ffss.resolve()), str(case.resolve()))
        presets.append({'label': '📋 ONTO 手続きの順序', 'ttl': result.stdout.decode('utf-8')})
    receipt = {'schema': 'flow-lab/3', 'commits': commits, 'demos': demos, 'figures': figures,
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
            f"🎞 {len(receipt['demos'])} 場面: " + ' '.join(f"{d['icon']}{d['id']}" for d in receipt['demos']),
            f"📊 {len(receipt['figures'])} 図: " + ' '.join(receipt['figures'])]


FLOW_MARKDOWN = 'tools/flow/records.md'
FLOW_PYTHON = 'python.json'           # 🐍 media/flow/: the lab's Python (flow_lab.py beside FFSS's engine and DRAgoWing), at deploy time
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
FLOW_LAB = """
<section id="workbench" aria-labelledby="flow-heading" aria-busy="true">
<h2 id="flow-heading">🏛️ モニアック式の実験台</h2>
<p>📜 TTL で書いた槽と管を、🐍 FFSS の moniac_engine がそのまま流します（Pyodide）。🧠 述語に指定した流路を矢印で表示します。</p>
<div class="flow-fields">
<label>素材 <select id="flow-medium"></select></label>
<label>🎯 槽 <select id="flow-target"></select></label>
<label>🎲 seed <input id="flow-seed" type="number" value="1" min="0" max="4294967295" step="1"></label>
</div>
<div id="flow-knobs" class="flow-fields"></div>
<div class="flow-controls">
<button id="flow-run" type="button" disabled>▶️ 開始</button>
<button id="flow-step" type="button" disabled>⏭ 1 進める</button>
<button id="flow-reset" type="button" disabled>🔄 初期化</button>
<button id="flow-pick" type="button" disabled>🎲 選ぶ</button>
<button id="flow-stimulate" type="button" disabled>⚡ 刺激</button>
<button id="flow-dims" type="button" aria-pressed="false" disabled>🧊 3D</button>
</div>
<noscript><p>⚙️ 動かすには JavaScript と Pyodide が要ります。</p></noscript>
<p id="flow-status" aria-live="polite">⏳ 🐍 Python（Pyodide）を読み込み中…</p>
<div id="flow-graph" class="flow-plot" role="img" aria-label="槽と管の図"></div>
<div id="flow-chart" class="flow-plot" role="img" aria-label="量の推移（直近 60）"></div>
<pre id="flow-details"></pre>
<details><summary>📜 TTL（定義）</summary>
<textarea id="flow-ttl" rows="12" spellcheck="false"></textarea>
<div class="flow-controls"><label>📂 TTL <input id="flow-file" type="file" accept=".ttl,text/turtle"></label>
<button id="flow-load" type="button" disabled>✅ 定義を適用</button></div>
<p>🏛️ 槽 <code>&lt;urn:ffss:tank:名前&gt;</code> · 🚰 管 <code>&lt;urn:ffss:link:名前&gt;</code>（<code>f:law</code>・<code>f:src</code>・<code>f:dst</code>・<code>f:rate</code>・<code>f:tau</code>…）· 🌐 全体 <code>&lt;urn:ffss:spec&gt;</code>（<code>f:dt</code>・<code>f:unit</code>）。
🧠 <code>ex:関連 f:tau 2</code> は双方向の弁。片方向は同じ述語に <code>f:direction "forward"</code> を指定します。意味的な関係は詳細に表示します。<code>ex:A f:volume 1</code> が初めの量。
ONTO から取り込めるのは名前付き IRI を使った FFSS 対応の Turtle 構文です。<code>f:</code> は <code>&lt;urn:ffss:field:&gt;</code>。</p>
</details>
<details><summary>⚖️ 保存則</summary>
<p>FFSS は量を 2<sup>−48</sup> 刻みの整数で持ち、管が引いた整数をそのまま足すので、流しても総量は 1 ulp も変わりません（状態の ⚖️ ±0）。
🎛 つまみで係数を変えても、組み直した回路が槽と遅れの管の中身を引き継ぎます（<code>carry</code>）。⚡ 刺激は量を足すので、総量はその分だけ増えます。</p>
</details>
</section>
"""
FLOW_LAB_CSS = """<style>
.flow-fields,.flow-controls{display:flex;gap:.75rem;flex-wrap:wrap;margin-block:1rem;align-items:end}
.flow-fields label{display:grid;gap:.25rem}
#flow-knobs input{width:8em}
#workbench :is(input, select, button, textarea){font:inherit}
#flow-ttl{width:100%;box-sizing:border-box}
.flow-plot{width:100%;min-height:320px}
#flow-details{white-space:pre-wrap;overflow-wrap:anywhere}
</style>"""
FLOW_LAB_JS = 'import {workerClient} from "./vendor/web-ui/js/async-task.js";\n' + r"""const cfg = JSON.parse(document.getElementById("flow-config").textContent);
const $ = (id) => document.getElementById("flow-" + id);
// 🐍 the lab's Python has a room of its own (a worker, as the chat's): the page never stands still while it comes up or flows.
// A call is a message [n, name, args]; its answer [n, error, value] (flow_lab answers JSON text).
const roomSource = "(" + (() => { let lab; onmessage = async ({data: [n, name, args]}) => { try {
  if (name !== "boot") return postMessage([n, null, lab[name](...args)]);
  const [runtime, sources] = args, {loadPyodide} = await import(runtime + "pyodide.mjs"), py = await loadPyodide({indexURL: runtime});
  py.FS.mkdirTree("/flow");
  for (const [file, text] of Object.entries(await (await fetch(sources)).json())) py.FS.writeFile("/flow/" + file, text);
  py.runPython("import sys; sys.path.insert(0, '/flow')");
  lab = py.pyimport("flow_lab");
  postMessage([n, null, py.runPython("import sys; sys.version.split()[0]")]);
} catch (error) { postMessage([n, String(error?.message ?? error)]); } }; }) + ")()";
let room = null, booting = null, timer = null, queue = Promise.resolve(), waiting = 0, ready = false, generation = 0;
const plot = (el, figure) => Plotly.react(el, figure.data, {...figure.layout, autosize: true, margin: {t: 48, l: 48, r: 16, b: 40},
  paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: {...figure.layout.font, color: getComputedStyle(el).color},
  xaxis: {...figure.layout.xaxis, gridcolor: "rgba(128,128,128,.3)"}, yaxis: {...figure.layout.yaxis, gridcolor: "rgba(128,128,128,.3)"}},
  {responsive: true, displaylogo: false});                    // 🎨 the page's own ink on a clear ground (light and dark themes)
function show(json) {                                          // 🐍 every call answers the same: figures, status, nodes, knobs, TTL
  const v = JSON.parse(json);
  plot($("graph"), v.graph);
  plot($("chart"), v.chart);
  $("status").textContent = v.status;
  $("details").textContent = v.details;
  $("ttl").value = v.ttl;
  const target = $("target");
  if (target.dataset.key !== v.nodes.join("\n")) {
    target.dataset.key = v.nodes.join("\n");
    target.replaceChildren(...v.nodes.map((node, i) => new Option(v.labels[i], node)));
  }
  target.value = v.focus;
  const knobs = $("knobs"), key = JSON.stringify(v.knobs.map(({index, label}) => [index, label]));
  if (knobs.dataset.key !== key) {                             // 🎛 one input per coefficient of the TTL (管の rate・道の tau…)
    knobs.dataset.key = key;
    knobs.replaceChildren(...v.knobs.map(({index, label, value}) => {
      const field = document.createElement("label"), input = Object.assign(document.createElement("input"), {type: "number", step: "any", value});
      input.onchange = () => { if (Number.isFinite(input.valueAsNumber)) act("retune", index, input.valueAsNumber); };
      field.append("🎛 " + label, input);
      return field;
    }));
  }
}
function boot() {                                              // 🔁 only an explicit load starts a replacement room
  if (booting) return booting;
  if (room && !room.closed) return Promise.resolve(room);
  booting ??= Promise.resolve().then(async () => {
    const url = URL.createObjectURL(new Blob([roomSource], {type: "text/javascript"}));
    try {
      room = workerClient(new Worker(url, {type: "module"}));
      await room.request(["boot", [cfg.pyodide, new URL(cfg.sources, location.href).href]], {timeoutMs: 180000}).promise;
      return room;
    } catch (error) { room?.close(error); throw error; }
    finally { URL.revokeObjectURL(url); booting = null; }
  });
  return booting;
}
function act(name, ...args) {                                  // 🧵 one call at a time, in the order asked; aria-busy while any waits
  const turn = generation;
  $("graph").closest("section").ariaBusy = String(Boolean(++waiting));
  queue = queue.then(async () => {
    if (turn !== generation) return;
    if (name !== "load" && (!ready || room?.closed)) return restart();
    const client = name === "load" ? await boot() : room;
    if (turn !== generation) return;
    const result = await client.request([name, args]).promise;
    if (turn !== generation) return;
    show(result);
    if (name === "load") setReady(true);
  }).catch((error) => {
    if (turn !== generation) return;
    stop();
    const message = String(error?.message ?? error).trim().split("\n").pop();
    if (room?.closed || !ready || name === "load") restart(room?.closed ? undefined : message);
    else $("status").textContent = "⚠️ " + message;
  })
    .finally(() => { $("graph").closest("section").ariaBusy = String(Boolean(--waiting)); });
  return queue;
}
function stop() {
  if (timer !== null) clearInterval(timer);
  timer = null;
  $("run").textContent = "▶️ 開始";
  $("step").disabled = !ready;
}
function setReady(value) {
  ready = value;
  for (const name of ["run", "step", "reset", "pick", "stimulate", "dims", "target"]) $(name).disabled = !ready;
  for (const input of $("knobs").querySelectorAll("input")) input.disabled = !ready;
  if (ready) document.documentElement.dataset.flowReady = "true";
  else delete document.documentElement.dataset.flowReady;
}
function restart(message = "実験が停止しました") {
  generation++;                                               // old queued actions never reach a new experiment
  room?.close();
  setReady(false);
  stop();
  $("dims").setAttribute("aria-pressed", "false");
  $("dims").textContent = "🧊 3D";
  $("graph").closest("section").ariaBusy = String(Boolean(waiting));
  $("load").disabled = !cfg.sources || !globalThis.Plotly;
  $("status").textContent = "⚠️ " + message + "。「定義を適用」で、現在の定義から実験を最初からやり直せます。";
}
const shown = () => !document.hidden && (globalThis.uiViews?.current ?? "flow") === "flow";   // 👀 no ticks while nobody looks
$("medium").replaceChildren(...cfg.presets.map(({label}) => new Option(label)));
$("ttl").value = cfg.presets[0].ttl;
$("run").onclick = () => {
  if (timer !== null) return stop();
  timer = setInterval(() => { if (!waiting && shown()) act("tick", 1); }, 1000);
  $("run").textContent = "⏯ 一時停止";
  $("step").disabled = true;
};
$("step").onclick = () => act("tick", 1);
$("reset").onclick = () => { stop(); act("reset"); };
$("pick").onclick = () => { if ($("seed").reportValidity()) act("pick", $("seed").valueAsNumber); };
$("stimulate").onclick = () => act("stimulate", $("target").value, 1);
$("target").onchange = () => act("view", null, $("target").value);
$("dims").onclick = () => {
  const deep = $("dims").getAttribute("aria-pressed") !== "true";
  $("dims").setAttribute("aria-pressed", String(deep));
  $("dims").textContent = deep ? "🗺 2D" : "🧊 3D";
  act("view", deep ? 3 : 2);
};
$("load").onclick = () => { stop(); act("load", $("ttl").value); };
$("medium").onchange = () => { $("ttl").value = cfg.presets[$("medium").selectedIndex].ttl; if (room) $("load").click(); };
$("file").onchange = async () => {
  const file = $("file").files[0];
  if (!file) return;
  if (file.size > 100000) { $("status").textContent = "⚠️ 100 KB まで"; return; }
  $("ttl").value = await file.text();
  if (room) $("load").click();
};
async function start() {
  const turn = generation;
  if (!cfg.sources) return $("graph").closest("section").ariaBusy = "false";   // nothing recorded: the page says so (render_flow)
  if (!globalThis.Plotly) await new Promise((ok, fail) => document.head.append(Object.assign(document.createElement("script"),
    {src: cfg.plotly, onload: ok, onerror: () => fail(new Error("plotly.js"))})));
  $("load").disabled = false;
  if (turn !== generation) return;
  await act("load", $("ttl").value);
}
setReady(false);
addEventListener("pagehide", () => restart("実験を終了しました"));
start().catch((error) => {
  $("graph").closest("section").ariaBusy = "false";
  $("status").textContent = "⚠️ 🐍 を読み込めない: " + (error?.message ?? error);
});
"""


def flow_markdown(demos: list[dict], figures: list[str]) -> str:
    """One record of all displayed media, in FFSS order, with unmatched figures last."""
    def label(value: str) -> str:
        return str(value).replace('\n', ' ').replace('[', '（').replace(']', '）').replace('<', '＜').replace('>', '＞')

    named = {name.split('_', 1)[-1]: name for name in figures}
    lines = ['# 流れの実験記録']
    used = set()

    def figure(name):
        return f'![📊 DRAgoWing {label(name)}](../../{FLOW}{name}.svg)'

    for demo in demos:
        name, scene = demo['id'], demo['scene']
        fluid = '' if demo['fluid'] == 'water' else f" · {demo['fluid']}"
        title = label(f"{demo['icon']} {name} {scene}{fluid}")
        lines += [f'## {title}', f'![🌊 FFSS {label(name)}: {label(scene)}](../../{FLOW}{name}.gif)']
        for key in FLOW_FIGURES.get(scene, ()):
            if key in named:
                used.add(named[key])
                lines.append(figure(named[key]))
    remaining = [name for name in figures if name not in used]
    if remaining:
        lines += ['## 📊 ほかの図', *map(figure, remaining)]
    if not demos and not figures:
        lines.append('⏸ このビルドでは記録していない')
    return '\n\n'.join(lines) + '\n'


def render_flow(ui, output: Path | None = None) -> dict[str, bytes]:
    """Render the lab and a Markdown-derived archive from the same published flow receipt."""
    import markdown as md_market

    path = Path(output) / FLOW / 'receipt.json' if output else None
    receipt = json.loads(path.read_text(encoding='utf-8')) if path and path.is_file() else {}
    commits, demos, figures = receipt.get('commits', {}), receipt.get('demos', []), receipt.get('figures', [])
    link = lambda key: (f"https://github.com/{FLOW_REPOSITORIES[key]}/tree/{commits[key]}"
                        if key in commits else f"https://github.com/{FLOW_REPOSITORIES[key]}")
    blocks = [{'type': 'text', 'text': '💧 水・🪙 金・💴 通貨・🍜 そうめん・🧠 概念、FFSS の 🏛️ 検証済みの回路を、同じ槽と管で流します。'},
              {'type': 'text', 'text': 'FLOW_RIG_SLOT'},
              {'type': 'kv', 'rows': [['🌊', f"FFSS {commits.get('ffss', '—')[:7]} · 🎞 {len(demos)} 場面"],
                                      ['📊', f"DRAgoWing {commits.get('dragowing', '—')[:7]} · {len(figures)} 図"]]},
              {'type': 'links', 'items': [{'label': '📜 実験記録を見る', 'href': '#records'},
                                          {'label': 'Markdown原本', 'href': './' + FLOW_MARKDOWN.removeprefix('tools/')},
                                          {'label': '🌊 FFSS', 'href': link('ffss')},
                                          {'label': '📊 DRAgoWing', 'href': link('dragowing')},
                                          {'label': '📋 ONTO', 'href': link('onto')}]}]
    if not demos and not figures:
        blocks.append({'type': 'text', 'text': '⏸ このビルドでは記録していない'})
    blocks.append({'type': 'section', 'title': '📜 実験記録', 'blocks': [{'type': 'text', 'text': 'FLOW_RECORDS_SLOT'}]})   # #records, one page
    page = ui.page_document({'schema': 'web-ui-page/1', 'title': '🌊 流れの実験室', 'blocks': blocks})
    slot = '<p>FLOW_RIG_SLOT</p>'
    if page.count(slot) != 1:
        raise ValueError('flow workbench placeholder missing')
    presets = [{'label': f'{icon} {title}', 'ttl': FLOW_BENCH.format(icon=icon, title=title, unit=unit)}
               for icon, title, unit in (('💧', '水', 'L'), ('🪙', '金', 'g'), ('💴', '通貨', '円'), ('🍜', 'そうめん', '束'))]
    presets += [{'label': '🧠 概念', 'ttl': FLOW_CONCEPTS}, *receipt.get('presets', [])]   # 🏛️ FFSS's own circuits, recorded at deploy
    data = lambda value: json.dumps(value, ensure_ascii=False).replace('<', '\\u003c')
    config = {'presets': presets, 'pyodide': _chat().RUNTIME['pyodide'], 'plotly': ui.remote_scripts('plotly.js')[0],
              'sources': f'../{FLOW}{FLOW_PYTHON}' if receipt.get('python') else None}   # 🧰 from tools/
    lab = FLOW_LAB if config['sources'] else FLOW_LAB.replace('⏳ 🐍 Python（Pyodide）を読み込み中…', '⏸ このビルドでは記録していない（🐍 FFSS・DRAgoWing）', 1)
    lab += f'<script type="application/json" id="flow-config">{data(config)}</script>' + ui.module_script(FLOW_LAB_JS)
    page = page.replace(slot, lab, 1).replace('</head>', FLOW_LAB_CSS + '</head>', 1)

    records = flow_markdown(demos, figures)   # 📜 the same page, below the rig: its pictures load only when scrolled to
    slot = '<p>FLOW_RECORDS_SLOT</p>'
    if page.count(slot) != 1:
        raise ValueError('flow records placeholder missing')
    archive = md_market.markdown_to_html(records).replace('<img src="../../media/flow/', '<img loading="lazy" src="../media/flow/')   # 📜 from tools/
    page = page.replace(slot, f'<div id="records">{archive}</div>', 1)
    page = page.replace('</head>', '<style>#records img{max-width:100%;height:auto}</style></head>', 1)
    return {'tools/#flow': page.encode('utf-8'),   # 🧰 a #panel of the one screen (render_shell), built for tools/
            FLOW_MARKDOWN: records.encode('utf-8')}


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


def map_edges(locks: dict[str, dict | None], subtrees: dict | None) -> list[dict]:
    """📤 → 📥 edges: one per (source repository, consumer) from the locks' rows, and Aoi → each subtree child."""
    edges = {}
    for consumer, lock in locks.items():
        for row in (lock or {}).get('files', []):
            source = row['repository'].split('/')[-1]
            if source != consumer:
                edges.setdefault((source, consumer, 'vendor'), []).append(row['destination'])
    for child, head in ((subtrees or {}).get('heads') or {}).items():
        edges[('Aoi', child.split('/')[-1], 'subtree')] = [head.get('optional', {}).get('subtree_prefix', '') + '/']
    return [{'from': a, 'to': b, 'kind': kind, 'files': sorted(files)} for (a, b, kind), files in sorted(edges.items())]


def map_svg(edges: list[dict], archived=frozenset()) -> str:
    """The edges as one SVG: suppliers on the left, users on the right (most connected first), Meiryo, sizes in 8s;
    an ``archived`` repository is marked 🗄."""
    out_deg, in_deg = {}, {}
    for e in edges:
        out_deg[e['from']] = out_deg.get(e['from'], 0) + 1
        in_deg[e['to']] = in_deg.get(e['to'], 0) + 1
    left = sorted(out_deg, key=lambda n: (-out_deg[n], n.lower()))
    right = sorted(in_deg, key=lambda n: (-in_deg[n], n.lower()))
    row, top, width = 24, 48, 720
    height = top + row * max(len(left), len(right), 1) + 16
    y = lambda side, name: top + row * side.index(name) + row // 2
    esc = lambda text: html.escape(text, quote=True)
    mark = lambda name: ('🗄 ' if name in archived else '') + name
    color = {'vendor': '#19d3f3', 'subtree': '#00cc96'}
    paths = ''.join(f'<path d="M232 {y(left, e["from"])} C360 {y(left, e["from"])} 360 {y(right, e["to"])} 488 {y(right, e["to"])}" '
                    f'stroke="{color[e["kind"]]}" stroke-width="{1 + min(4, len(e["files"]))}" fill="none" opacity=".55">'
                    f'<title>{esc(e["from"])} → {esc(e["to"])}: {esc(", ".join(e["files"]))}</title></path>' for e in edges)
    labels = (''.join(f'<text x="224" y="{y(left, n) + 4}" text-anchor="end">{esc(mark(n))} ({out_deg[n]})</text>' for n in left)
              + ''.join(f'<text x="496" y="{y(right, n) + 4}">{esc(mark(n))} ({in_deg[n]})</text>' for n in right))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            'font-family="Meiryo, \'メイリオ\', sans-serif" font-size="13" fill="#e6edf3">'
            f'<rect width="{width}" height="{height}" fill="#0d1117"/>'
            '<text x="224" y="24" text-anchor="end" font-size="15">📤 写す元</text><text x="496" y="24" font-size="15">📥 写す先</text>'
            f'{paths}{labels}</svg>')


def record_map(output: Path, root: Path = ROOT, *, head=_ls_remote, raw=_raw) -> list[str]:
    """🧠 Read every active repository's vendor.lock.json (and Aoi's child-heads.json) at its current commit and write
    ``output/media/map/graph.json`` and ``map.svg``. Best effort: a repository that cannot be read is listed and skipped."""
    catalog = json.loads((root / 'api/repos.json').read_text(encoding='utf-8'))
    names = [repo['name'] for repo in catalog['repos'] if not repo.get('archived')]
    commits, locks, missed, subtrees = {}, {}, [], None
    for name in names:
        try:
            commits[name] = head(f'{OWNER}/{name}')
            data = raw(f'{OWNER}/{name}', commits[name], 'vendor.lock.json')
            locks[name] = json.loads(data) if data else None
            if name == 'Aoi' and (heads := raw(f'{OWNER}/Aoi', commits[name], 'child-heads.json')):
                subtrees = json.loads(heads)
        except Exception as exc:
            missed.append(f'⏸ {name}: {type(exc).__name__}')
    edges = map_edges(locks, subtrees)
    folder = Path(output) / MAP
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'graph.json').write_text(json.dumps({'schema': 'repo-map/1', 'commits': commits, 'edges': edges},
                                                  indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    archived = frozenset(repo['name'] for repo in catalog['repos'] if repo.get('archived'))
    (folder / 'map.svg').write_text(map_svg(edges, archived), encoding='utf-8')
    return [f'🧠 {len(commits)} repositories · {len(edges)} edges · {sum(len(e["files"]) for e in edges)} files', *missed]


def render_map(ui, output: Path | None = None) -> dict[str, bytes]:
    """The 🧠 map page from this build's graph.json (not in the lock, like the front page); ⏸ when nothing was read."""
    path = Path(output) / MAP / 'graph.json' if output else None
    graph = json.loads(path.read_text(encoding='utf-8')) if path and path.is_file() else None
    blocks = [{'type': 'text', 'text': 'どのリポジトリが、どのリポジトリのファイルを写して使っているか。各リポジトリの vendor.lock.json と、'
                                       'Aoi の subtree（child-heads.json）を、公開のたびにそのときのコミットで読む。線の太さはファイルの数。'}]
    if graph:
        users, uses = {}, {}
        for e in graph['edges']:
            users.setdefault(e['from'], []).append(e['to'])
            uses.setdefault(e['to'], []).append(e['from'])
        blocks += [{'type': 'kv', 'rows': [['🔗', f"{len(graph['edges'])} 本"], ['📦', f"{len(graph['commits'])} リポジトリ"],
                                           ['🟦', 'vendor（ファイルを写す）'], ['🟩', 'subtree（Aoi の子）']]},
                   {'type': 'image', 'src': f'../{MAP}map.svg', 'alt': '🧠 写す元 → 写す先の地図'},
                   {'type': 'section', 'title': '📋 リポジトリごと', 'blocks': [{'type': 'kv', 'rows': [
                       [name, ' · '.join(part for part in (('📥 ' + ', '.join(sorted(uses[name]))) if name in uses else '',
                                                          ('📤 ' + ', '.join(sorted(users[name]))) if name in users else '') if part)]
                       for name in sorted(set(users) | set(uses), key=str.lower)]}]}]
    else:
        blocks.append({'type': 'text', 'text': '⏸ このビルドでは記録していない'})
    page = ui.page_document({'schema': 'web-ui-page/1', 'title': '🧠 リポジトリ地図', 'blocks': blocks}).replace(
        '</head>', '<style>.ui-page img{max-width:100%;height:auto}.ui-kv dd{overflow-wrap:anywhere}</style></head>', 1)
    return {'tools/#repo-map': page.encode('utf-8')}   # 🧰 a #panel of the one screen (render_shell), built for tools/


# ── 💬 横断チャット: scripts/chat.py in Pyodide with the pinned markdown.py · ascii_artist.py · cli_args.py (pages group);
# what it knows of the other repositories is recorded at deploy time (media/chat/, not kept in git) ──
CHAT = 'media/chat/'
_CHAT_SLOT = '💬chat-slot'
CHAT_CSS = '.ui-step [data-chat-say]{margin-top:8px}'    # 📇 the index's "💬 送る"; the chat itself is PySaiyanWeBoo's (chat.css)
# 💬 the page's part of the chat: the bubbles, Enter, chips and 😀 reactions are PySaiyanWeBoo's chat component (chat.js, webUiChat);
# here are only the bot (chat.py in Pyodide), 🤖 /ask (wllama) and the index's buttons
WLLAMA_JS = r"""
function localModel(runtime){
 let llm=null,busy=false;
 // Only an actual question loads the model; concurrent generation is already guarded by busy.
 const wasm=runtime.wllama+"wasm/wllama.wasm",lib=()=>import(runtime.wllama+"index.js"),
  load=async show=>{
    show("⏳ 🤖 llama.cpp…");
    const {Wllama}=await lib(),engine=new Wllama({default:wasm});
    try{
     await engine.loadModelFromUrl(runtime.model,{n_ctx:2048,progressCallback:({loaded,total})=>
      show(`⏳ 🤖 ${total?Math.round(100*loaded/total):0}% · ${Math.round(loaded/2**20)} / ${Math.round(total/2**20)} MB`)});
    }catch(error){await engine.exit?.();throw error}
    return llm=engine;
  };
 // 🔧 tools {list, call}: first the model may call the advertised tools (call(name, arguments) → {result}); their results join the talk
 const generate=async(messages,show,limit=256,tools=null)=>{
  if(busy)throw new Error("生成中です");
  busy=true;
  try{
   if(!llm)await load(show);
   let output="",tokens=0;
   const start=performance.now(),quiet={temperature:0.3,chat_template_kwargs:{enable_thinking:false}};
   const info=llm.getLoadedContextInfo?.()??{};
   if(tools?.list.length&&Math.min(info.n_ctx??0,info.n_ctx_train||info.n_ctx||0)>=2048){   // 🔧 tools need the room; a small model answers as before
    let message={};
    try{const first=await llm.createChatCompletion({messages,tools:tools.list,tool_choice:"auto",max_tokens:limit,...quiet});
     message=first.choices?.[0]?.message??{};tokens+=first.usage?.completion_tokens??0}catch{}   // ⏸ no tool pass: answer as before
    const calls=message.tool_calls??[];
    if(!calls.length&&message.content){output=message.content;show(output);return {output,tokens,seconds:(performance.now()-start)/1000,llm}}
    if(calls.length){messages=[...messages,{role:"assistant",content:message.content??"",tool_calls:calls}];
     for(const call of calls)messages.push({role:"tool",tool_call_id:call.id,content:(await tools.call(call.function.name,call.function.arguments)).result});
     Object.assign(quiet,{tools:tools.list,tool_choice:"none"})}
   }
   await llm.createChatCompletion({messages,max_tokens:limit,...quiet,stream:true,onData:chunk=>{
     output+=chunk.choices?.[0]?.delta?.content??"";tokens++;show(output);
    }});
   return {output,tokens,seconds:(performance.now()-start)/1000,llm};
  }finally{busy=false}
 };
 // Warming the runtime cannot invoke loadModelFromUrl, even when the browser has cached a model.
 const frugal=()=>{const line=navigator.connection;return !!line&&(line.saveData||/(^|-)[23]g$/.test(line.effectiveType||""))};
 generate.warmRuntime=()=>{if(!llm&&!busy&&!frugal()){lib().catch(()=>{});fetch(wasm).catch(()=>{})}};
 generate.frugal=frugal;
 return generate;
}
"""

CHAT_JS = 'import {workerClient} from "./vendor/web-ui/js/async-task.js";\n' + WLLAMA_JS + r"""const $ = (s) => document.querySelector(s);
const cfg = JSON.parse($("#chat-config").textContent);
// 💬 The chat is the header's (PySaiyanWeBoo's chrome, a tool of kind chat): it opens beside whichever tool is in view, and stays open.
const talk = $(".ui-chrome [data-menu=chat]"), [chat] = webUiChat.bindChat(talk);
// 🐍 Python has a room of its own (a worker): the page never stands still while it comes up, or while it answers. The room below is
// sent as it is written; a call is a message [n, name, args, kwargs], its answer [n, error, value].
const workerSource = "(" + (() => { let bot; onmessage = async ({data: [n, name, args, kwargs]}) => { try {
  if (name !== "boot") return postMessage([n, null, kwargs ? bot[name].callKwargs(...args, kwargs) : bot[name](...args)]);
  const [runtime, sources, index, base] = args, {loadPyodide} = await import(runtime + "pyodide.mjs"), py = await loadPyodide({indexURL: runtime});
  py.FS.mkdirTree("/chat");
  for (const [file, text] of Object.entries(await (await fetch(sources)).json())) {   // 📦 a package's modules under its folder (errlib/)
    if (file.includes("/")) py.FS.mkdirTree("/chat/" + file.split("/").slice(0, -1).join("/"));
    py.FS.writeFile("/chat/" + file, text);
  }
  let found = null;
  try { const response = await fetch(index); if (response.ok) found = await response.text(); } catch {}
  py.runPython("import sys; sys.path.insert(0, '/chat')");
  bot = py.pyimport("chat");
  bot.configure(found, base);
  postMessage([n, null, {python: py.runPython("import sys; sys.version.split()[0]"), files: found ? JSON.parse(found).files?.length : undefined}]);
} catch (error) { postMessage([n, String(error?.message ?? error)]); } }; }) + ")()";
let room, booting, roomUrl, ready = false;
const releaseUrl = () => { if (roomUrl) URL.revokeObjectURL(roomUrl); roomUrl = undefined; };
const failed = (error) => {
  ready = false; delete document.documentElement.dataset.chatReady;
  status({python: "⚠️ Python: " + (error?.message ?? error) + " · 送信で再試行"});
  chat.ready(); // a later submission may initialise a fresh worker; never replay a failed command
};
const python = async (name, args = [], kwargs) => {
  const current = await boot();
  try { return await current.request([name, args, kwargs]).promise; }
  catch (error) { if (current.closed) failed(error); throw error; }
};
const generateAnswer=localModel(cfg.runtime);
async function ask(text,reply){
 const messages=JSON.parse(await python("ask_messages",[text],{place:place()}));    // ⚖️ Jev picks the 🔌 MCP tools the model may call
 const tools={list:JSON.parse(await python("ask_tools")),call:async(name,args)=>{reply.text(`🔧 /${name} …`);return JSON.parse(await python("ask_call",[name,args]))}};
 const {output,tokens,seconds,llm}=await generateAnswer(messages,s=>reply.text(s),256,tools);
 return python("ask_html",[output,tokens,seconds],
     {threads:llm.isMultithread()?navigator.hardwareConcurrency:1,webgpu:llm.isSupportWebGPU()});
}
// 📍 what is open beside the chat goes with each message: the view's name and what it says of itself (the home list's), ☰'s sections
const place = () => { const view = globalThis.uiViews && document.getElementById(uiViews.current || "home");   // (a page with no views: the page itself)
  return JSON.stringify({name: view?.id, title: view ? view.dataset.title : document.title,
    about: view ? JSON.parse(view.dataset.about || "[]") : [$('meta[name="description"]')?.content].filter(Boolean),
    sections: [...document.querySelectorAll(".ui-chrome .ui-world-spots [data-here] a[data-head]")].map((a) => [a.textContent, a.getAttribute("href")])}); };
chat.respond = (text, reply) => /^\/ask(\s|$)/i.test(text.trim()) ? ask(text, reply) : python("reply_html",[text],{place:place()});
const status = ({python}) => chat.status(python);
const box = talk.querySelector("[data-chat-input]");
for (const type of ["pointerdown", "keydown"]) box.addEventListener(type, () => generateAnswer.warmRuntime(), {once: true});
// Opening the header chat may start the Python worker, never the model.
const ahead = () => { if (!generateAnswer.frugal()) boot().catch(() => {}); };
for (const type of ["pointerover", "focusin", "touchstart"]) document.addEventListener(type, (event) => {
  if (event.target.closest?.('[data-menu=chat]>summary,a[href$="#chat"],a[href$="#' + chat.box.id + '"]')) ahead(); }, {passive: true});
const idle = () => (globalThis.requestIdleCallback || setTimeout)(() => { if (globalThis.uiViews?.current === "home") ahead(); });   // the screen's 🏠 only: the front page waits for a hand on 💬
if (document.readyState === "complete") idle(); else addEventListener("load", idle);
const opened = () => { if (talk.open) boot().catch(() => {}); };
document.addEventListener("ui-chrome-chat", opened);
const inbox = () => { if (ready) for (const text of (globalThis.chatInbox ??= []).splice(0)) chat.say(text); };   // 🧾 → 🧯: what another panel hands over
addEventListener("chat-inbox", () => { talk.open = true; opened(); inbox(); });   // … the chat opens beside that panel, and takes it when 🐍 is in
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
  if (ready && room && !room.closed) return Promise.resolve(room);
  if (booting) return booting;
  started = true;
  ready = false; chat.ready(false); delete document.documentElement.dataset.chatReady;
  status({python: "⏳ 🐍 Python（Pyodide）を読み込み中…"});
  booting = Promise.resolve().then(async () => {
    const here = (path) => new URL(path, location.href).href; // the worker receives absolute addresses
    roomUrl = URL.createObjectURL(new Blob([workerSource], {type: "text/javascript"}));
    room = workerClient(new Worker(roomUrl, {type: "module"}));
    const {python: version, files} = await room.request(["boot", [cfg.runtime.pyodide, here(cfg.sources), here(cfg.index), here(cfg.base)]], {timeoutMs: 180000}).promise;
    status({python: `✅ 🐍 ${version} · ` + (files === undefined ? "⏸ 索引なし" : `🔎 ${files} files`)});
    ready = true; chat.ready(); document.documentElement.dataset.chatReady = "true";
    inbox();
    return room;
  }).catch((error) => { room?.close(error); failed(error); throw error; }).finally(() => { releaseUrl(); booting = undefined; });
  return booting;
}
addEventListener("pagehide", () => { ready = false; room?.close(); releaseUrl(); delete document.documentElement.dataset.chatReady; });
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
              ('🧯 失敗 · 🤖 LLM', ('triage', 'ask')), ('⌨️ もしかして', ())]           # (a runbook holds 1..8 books)
    recorded = {'compress': '🗂 TalkCompress の短い文と 📏 文字数（TalkCompress は公開時に記録）',
                'mcp': '🔌 ページの中の MCP サーバーが答える（✅ tools/call・⚠️ isError・❌ JSON-RPC のエラー。mcp-toolcall-lab のコードは公開時に記録）',
                'find': '🔎 公開時に取得できた JSON / JSONL の索引から検索', 'show': '👀 そのコミットの raw を読んで表に',
                'here': '📍 いま横で開いている道具の名前・自己紹介・見出し（画面がメッセージと一緒に教える）',
                'onto': '🧬 OnTautoLogy の概念の台帳（concepts-*.json、索引のコミットの raw）から、属（似たものと共通）と種差（決め手）',
                'guess': '🎯 台帳の概念を 1 つ思い浮かべて y / n / ? で回答。最後に候補名を確認する',
                # argparse's error text varies by Python release; the live chat still shows its suggestions.
                'typo': '⌨️ もしかして: 入力ミスに近いコマンドや引数を提案する',
                'ask': '🤖 質問を送ると初回だけ約 560 MB のモデルを読み、端末の中で答える（⚡ WebGPU があれば GPU、なければ 🧮 CPU 1 スレッド）。'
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
    """💬 The chat page: 💬 the conversation (Pyodide runs chat.py in the page) and 📇 the index of what it answers."""
    chat = _chat()
    page = ui.page_document({'schema': 'web-ui-page/1', 'title': '💬 横断チャット', 'description':
                             'markdown.py・ascii_artist・cli_args・TalkCompress・mcp-toolcall-lab・OnTautoLogy・OLNM・Err-o-RoadRunner をページの中の Python で。'
                             '公開リポジトリの JSON / JSONL を索引から検索できる。🔌 /mcp はページの中の MCP サーバー（Wikipedia・PokéAPI・oEmbed・Wikidata・UniProt・GitHub・索引・台帳）、'
                             '🤖 /ask は llama.cpp が端末の中で答え、⚖️ Jev が選んだその道具を呼ぶ。'
                             '送った文はどこにも送らない（/show は GitHub の raw を、/ask はモデルを読むだけ。🔌 API の道具だけは、その引数をその API へ）。',
                             'blocks': [{'type': 'text', 'text': _CHAT_SLOT},
                                        {'type': 'runbook', 'id': 'chat-index', 'choice': '📇 道具', 'books': chat_books()}]})
    body = ('<p><a class="ui-button" href="#tools-chat">💬 チャットを開く</a>（ヘッダーの 💬。どの道具の横でも開いたまま使える）</p>'
            '<noscript><p>⏸ このチャットは JavaScript と Pyodide で動く。📇 索引のコマンドは scripts/chat.py でも試せる。</p></noscript>')
    slot = f'<p>{_CHAT_SLOT}</p>'
    if page.count(slot) != 1:
        raise ValueError('chat page has no single slot')
    return page.replace(slot, body, 1).replace('</head>', f'<style>{CHAT_CSS}</style></head>', 1)


def chat_tool() -> dict:
    """💬 The chat among the screen's emoji (``add_site_chrome``'s ``tools``): PySaiyanWeBoo's chrome holds the conversation, and it stays
    open beside whichever tool is in view. Three chips: what it answers, 📍 what the tool beside it is, and 🤖 asking in plain words;
    📇 the index sends the rest."""
    commands = _chat().COMMANDS
    return {'💬': {'label': '横断チャット', 'label_en': 'Chat', 'slot': 'side', 'chat': {
        'placeholder': '/help · /flow a > b · onto', 'ready': False, 'status': '💤 🐍 開くと Python（Pyodide）を読み込む',
        'chips': [(f'{commands[name][0]} /{name}', commands[name][3][0]) for name in ('help', 'here', 'ask')]}}}


def chat_script(ui, page: str, path: str = 'tools/index.html') -> str:
    """💬 What answers in the header's chat, on both pages of the site (``path``: the screen, or ``index.html``): where 🐍 chat.py, its
    index and the shared worker client are from there, and CHAT_JS."""
    at = lambda target: posixpath.relpath(target, posixpath.dirname(path) or '.')
    config = {'runtime': _chat().RUNTIME, 'index': at(CHAT + 'index.json'), 'base': at(CHAT) + '/', 'sources': at(CHAT_SOURCES)}
    data = json.dumps(config, ensure_ascii=False).replace('<', '\\u003c')
    wide = '@media(min-width:960px){.ui-chrome [data-menu=chat] .ui-world-panel{width:min(560px,calc(100vw - 88px))}}'   # 📐 room for a table or a diagram
    client = '"./vendor/web-ui/js/async-task.js"'                                   # CHAT_JS is written for the screen (tools/)
    if CHAT_JS.count(client) != 1:
        raise ValueError('the chat script imports the worker client once')
    script = CHAT_JS.replace(client, f'"./{at(ASSET_BASE + "js/async-task.js")}"', 1)
    return ui.add_part(page, {'html': f'<script type="application/json" id="chat-config">{data}</script>', 'css': wide, 'js': script})


CHAT_SOURCES = 'tools/chat/sources.json'   # 🐍 chat_sources(), beside it: the page fetches them when the chat opens


def chat_panel(ui) -> dict[str, bytes | str]:
    """💬 The chat's panel (``chat_document``) and 🐍 the sources it fetches when it opens."""
    return {'tools/#chat': chat_document(ui), CHAT_SOURCES: json.dumps(chat_sources(), ensure_ascii=False)}
def _tree(repository: str, commit: str) -> tuple[list[tuple[str, int]], bool]:
    """Return the API's blob paths and sizes at ``commit``, plus its truncation flag."""
    github = load_module('repos_catalog', 'scripts/repos_catalog.py')
    data = github.get_json(f'repos/{repository}/git/trees/{commit}?recursive=1')
    if not isinstance(data, dict) or not isinstance(data.get('tree'), list) or type(data.get('truncated')) is not bool:
        raise ValueError('invalid tree response')
    blobs = [(item['path'], item.get('size', 0)) for item in data['tree'] if item.get('type') == 'blob']
    return blobs, data['truncated']


def record_chat(output: Path, root: Path = ROOT, *, head=_ls_remote, raw=_raw, tree=_tree) -> list[str]:
    """💬 What the chat knows of the other repositories, at their current commits, under ``output/media/chat/``: index.json
    (observed JSON / JSONL paths and sizes, repository scan errors and README summaries from api/repos.json), TalkCompress's
    shorthand compressor (talkcompress/) and the mcp-toolcall-lab code the page's MCP server runs (lab/: ``chat.LAB``).
    Repositories in commits without a scan error were fully listed."""
    catalog = json.loads((root / 'api/repos.json').read_text(encoding='utf-8'))
    folder = Path(output) / CHAT
    commits, files, scan_errors, missed, compressor, lab = {}, [], {}, [], '⏸', '⏸'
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
            if name == 'mcp-toolcall-lab':                 # 🔌 the code the page's MCP server runs (chat.LAB), all or nothing
                texts = {path: raw(f'{OWNER}/{name}', commit, path) for path in _chat().LAB}
                if None in texts.values():
                    raise FileNotFoundError(next(path for path, data in texts.items() if data is None))
                for path, data in texts.items():
                    (folder / 'lab' / path).parent.mkdir(parents=True, exist_ok=True)
                    (folder / 'lab' / path).write_bytes(data)
                lab = f'✅ {commit[:7]}'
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
    folder.mkdir(parents=True, exist_ok=True)
    summaries = {}                                          # 🤖 what /ask tells the model of each one: its README summary
    for repo in catalog['repos']:
        text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', repo.get('description') or repo.get('readmeSummary') or '')
        text = ' '.join(text.split())
        if text and not repo.get('archived'):
            summaries[repo['name']] = text if len(text) <= 160 else text[:159] + '…'
    index = {'schema': 'chat-index/1', 'owner': OWNER, 'commits': commits, 'files': files, 'repos': summaries, 'scan_errors': scan_errors}
    (folder / 'index.json').write_text(json.dumps(index, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    return [f'💬 {len(commits)} repositories · {len(files)} JSON/JSONL · 🔌 mcp-toolcall-lab {lab} · 🗂 TalkCompress {compressor}', *missed]


# ── 🧰 道具 from other repositories (each card's ``build``: Ironmate's studios, the format lab, DRAgoWing's heatmap), built
# from their default branches at deploy time; each lives at tools/<card id>/, not at the repository's name ──
TOOLS = 'media/tools/receipt.json'       # what this build recorded; the pages live under their folders (not kept in git)
CHECKOUTS = '.test-deps'   # 🧪 local checkouts (CI pins them) that --stage builds the tools from, one folder per repository
_LINK_ATTR = re.compile(r'(?P<attr>\b(?:href|src)=)(?P<quote>["\'])(?P<url>[^"\']+)(?P=quote)')
_FORWARD_ONLY = re.compile(r'<meta\s+http-equiv=["\']?refresh', re.IGNORECASE)   # 🗑 a page that only forwards is not published


def tool_builds() -> dict[tuple[str, tuple[str, ...]], dict[str, str]]:
    """🧰 What the 🧰 Tools cards build from other repositories (each card's ``build``): (repository, run) → {page: card id}, one
    build for the cards that share one (Ironmate's editor and browser tools), each placed at tools/<id>/."""
    builds = {}
    for card in _front_module().PORTAL:
        if 'build' in card:
            build = card['build']
            builds.setdefault((build['repository'], tuple(build['run'])), {})[build.get('page', '')] = card['id']
    return builds


def place_built(built: Path, routes: dict[str, str], mapped: Path) -> set[str]:
    """🧰 Place a repository's built site under ``mapped``: each file goes to the folder of the longest ``routes`` prefix it is under
    (``{'': 'tools/slide-studio/', 'tools/': 'tools/browser-tools/'}``), and the links between them, a web manifest's shortcuts and
    scope follow the move. Returns the routes the build has no page (index.html) for: their files stay with the route above, so the
    others are placed (⏸ for that card only); a page that only forwards (meta refresh) is left out."""
    if '' not in routes:
        raise ValueError('a build places its root somewhere (routes has "")')
    missing = {page for page in routes if not (built / page / 'index.html').is_file()}
    routes = {page: folder for page, folder in routes.items() if not page or page not in missing}
    order = sorted(routes, key=len, reverse=True)
    def moved(path: str) -> str:
        prefix = next(prefix for prefix in order if path.startswith(prefix))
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
        if _FORWARD_ONLY.search(page):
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
    (📦 its pages group carries the pinned PySaiyanWeBoo the tools render through) and place each at ``output/tools/<id>/`` (the 🧰
    screen takes its page in: ``tool_panels``), then write the receipt; a build that fails is left out, what was there stays."""
    made, failed = [], {}
    for (repository, run), pages in tool_builds().items():
        if repository not in checkouts:
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:       # build aside; what was there stays for a card the build did not make
                built, mapped = Path(tmp) / 'site', Path(tmp) / 'mapped'
                done = subprocess.run([sys.executable, *(str(built) if arg == '{out}' else arg for arg in run)], cwd=checkouts[repository],
                                      check=True, capture_output=True, timeout=900, env=_their_env())
                if '{out}' not in run:                       # 🌡️ one page on stdout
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
    for job in [*(card['record'] for card in _front_module().PORTAL if 'record' in card), 'record_tools']:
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


def tool_panels(output: Path | None = None) -> dict[str, tuple[bytes | None, str]]:
    """🧰 The tools the cards build from other repositories as #panels of the screen (none has a page of its own): each page
    ``--record`` placed at tools/<id>/, taken out of the tree (its files stay), else None (the screen shows ⏸);
    ``{source: (document, repository)}`` for ``render_shell``."""
    path = Path(output) / TOOLS if output else None
    made = json.loads(path.read_text(encoding='utf-8'))['made'] if path and path.is_file() else []
    panels = {}
    for card in _front_module().PORTAL:
        if 'build' not in card:
            continue
        source, repository = f'tools/{card["id"]}/index.html', card['build']['repository']
        built = Path(output) / source if output else None
        if card['id'] in made and built.is_file():
            data = built.read_bytes()
            panels[source] = data, repository
            built.unlink()
            if not any(built.parent.iterdir()):        # 🌡️ a one-page tool leaves no folder behind
                built.parent.rmdir()
        else:
            panels[source] = None, repository
    return panels


def _named(name: str):
    """A card's ``make`` or ``record``: a function of this module, or ``module:function`` of scripts/module.py."""
    module, _, function = name.rpartition(':')
    return getattr(load_module(module, f'scripts/{module}.py'), function) if module else globals()[function]


def card_parts(ui, output: Path | None = None, *, recorded: bool = False) -> dict[str, bytes]:
    """🧰 What the cards this site makes (``make``) put on the site: each card's #panel of the one screen (``render_shell``), keyed
    ``folder/#id`` (the folder its document is built for: the screen's, ``tools/``, unless it says), and the files it brings.
    A maker returns its document, or ``{path: content}`` with its one #panel among them. ``recorded``: the makers that take
    ``output`` instead, made when the site is built from what their card's ``record`` put there (not in the lock)."""
    parts = {}
    for card in _front_module().PORTAL:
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
    """🧰 This site's own hash-locked parts (``card_parts``): the cards' #panels and the files they bring."""
    return card_parts(ui)


# ── 🧰 One screen: every tool is a #panel of tools/index.html, under one header, one foot and one ⚙️ ──
SHELL_PAGE = 'tools/index.html'
# The heading comes from the functional card. This provider wordmark duplicates
# the adjacent link to the editor; the downloadable logo assets are retained.
_IRONMATE_WORDMARK = re.compile(
    r'(<header>\s*)<a class="brand" href="\.\./slide-studio/"><img src="\.\./slide-studio/brand/heatmap\.svg"[^>]*>'
    r'\s*IRONMATE\s*</a>\s*'
)


def render_shell(ui, panels: dict[str, tuple[bytes | None, str | None]], samples: frozenset = frozenset()) -> bytes:
    """🧰 tools/index.html: the screen every tool is a view of (``#gif``, ``#maps``, …; 🏠 ``#home`` lists them), built with
    PySaiyanWeBoo's ``views`` (``component_parts("views", …)``). ``panels`` maps the path a tool's document was built for to
    (document, repository): ``repository`` None is this site's own (an id it shares stops the build; another's, or one with no
    document, gets ⏸). An app
    with its own Content-Security-Policy runs in a frame, the others' parts join the screen (views decides). Each is named, described and
    ordered as its card (``tools_places``: 🚪's order). The header, the side and the foot are the site's (``add_site_chrome``) once."""
    places = {place['href']: place for place in tools_places()}
    rank = {href.partition('#')[2]: i for i, href in enumerate(places)}    # 🚪 the home list reads like the door: the cards' order
    views = []
    for source in sorted(panels, key=lambda source: rank.get(ui.view_name(source, SHELL_PAGE), len(rank))):
        data, repository = panels[source]
        page, place = data and data.decode('utf-8'), places.get(f'../tools/#{ui.view_name(source, SHELL_PAGE)}', {})
        if page and source == 'tools/browser-tools/index.html':
            page = _IRONMATE_WORDMARK.sub(r'\g<1>', page, count=1)
            page = re.sub(r'(<a href="\.\./slide-studio/">)Image Studio ↗(?=</a\s*>)',
                          r'\g<1>📽️ 工房で編集 ↗', page, count=1)
        if page and source == 'tools/heatmap/index.html':
            page = page.replace('href="https://myon-bioinformatics.github.io/tools/#image-studio"',
                                'href="#slide-studio"')                 # the same screen's view (a link that also works off the site's root)
            page = page.replace('🖼️ シーン JSON を Image Studio で開く ↗', '📽️ シーン JSON を工房で開く ↗')
            page = page.replace('Image Studio の「開く」で読み込み', '工房の「インポート → JSON」で読み込み')
        views.append({'source': source, 'document': page, 'title': place.get('label', ''), 'about': place.get('text', ''),
                      'repository': repository})
    description = 'myon-bioinformatics の道具を 1 つの画面で。🚪 で道具を選び、🏠 で一覧へ。'   # 📟 the board's first items while 🏠 is open
    screen = ui.component_parts('views', views, at=SHELL_PAGE, site=_site_url(), reserved=('door', 'door-select', 'tools-chrome'),
                                home={'title': '🧰 Tools', 'heading': '🧰 Tools', 'about': description})
    mark = '<!-- 🧰 views -->'                                             # the chrome first: a view's own header (🌍) is not the screen's
    sheet = posixpath.relpath(ASSET_BASE + 'css/bundle.css', posixpath.dirname(SHELL_PAGE))          # 🎨 the shared sheet, one file for both
    page = ui.render_document(title='🧰 Tools', theme='modern', trusted_html=mark, css=screen['css'])
    page = page.replace('<html lang="en">', '<html lang="ja">', 1).replace('<head>', f'<head><meta name="description" content="{description}">', 1).replace('<style>', f'<link rel="stylesheet" href="{sheet}"><style>', 1)
    page = ui.add_part(page, {'js': screen['js']})                         # a module: it binds once the views below are parsed
    hosted = {ui.view_name(view['source'], SHELL_PAGE): view['document'] for view in views if view['document']}   # ⚙️ ⋯ what each view declares (Ironmate's 📋 💻)
    page = add_site_chrome(page, SHELL_PAGE, chat_tool(), views=hosted, samples=samples).replace(mark, screen['html'], 1)   # 💬 the one emoji of its own: 🚪 lists every place
    page = chat_script(ui, page)                                           # after the chrome's module: the chat is bound to its box
    icons = {'icon': '../assets/brand/favicon-32x32.png', 'touch_icon': '../assets/brand/myon-profile-icon.png'}   # 📱 the home-screen shortcut
    return ui.stamp_page_size(ui.home_label(page, '🧰 道具', **icons)).encode('utf-8')


@functools.lru_cache(maxsize=None)
def _site_url() -> str:
    return json.loads((ROOT / 'services.json').read_text(encoding='utf-8'))['services']['portfolio']['pages']['url']


def _locked(ui, root: Path = ROOT) -> tuple[dict[str, bytes], dict[str, bytes]]:
    """What the lock holds: (``outputs``, the shared assets and the files the cards bring; ``pages``, the cards' #panels)."""
    parts = render_pages(ui, root)
    return {**render(ui), **{key: data for key, data in parts.items() if '#' not in key}}, {key: data for key, data in parts.items() if '#' in key}


def generate(root: Path = ROOT, ui=None, commit: str | None = None) -> dict[str, bytes]:
    lock = json.loads((root / 'web-ui-assets.lock.json').read_text(encoding='utf-8'))
    if lock['schema'] != 'web-ui-generated/2':
        raise ValueError('unsupported generated asset lock')
    commit = commit or installed_commit()
    verify_pin(commit, root)
    if commit != lock['commit']:
        raise ValueError(f'generator provenance mismatch: installed {commit[:8]}, lock {lock["commit"][:8]}')
    if ui is None:
        import pysaiyanweboo as ui
    result, pages = _locked(ui, root)
    if set(lock['outputs']) != set(result):
        raise ValueError('generated output paths differ from the cards and the shared assets')
    for target, data in result.items():
        if hashlib.sha256(data).hexdigest() != lock['outputs'][target]:
            raise ValueError(f'generated asset hash mismatch: {target}')
    if set(lock.get('pages', {})) != set(pages):
        raise ValueError('generated page paths differ from the cards')
    for target, data in pages.items():
        if hashlib.sha256(data).hexdigest() != lock['pages'][target]:
            raise ValueError(f'generated page hash mismatch: {target}')
    return {**result, **pages}


def validate_output(output: Path, root: Path = ROOT) -> None:
    output = output.resolve()
    if output == root.resolve() or root.resolve().is_relative_to(output):
        raise ValueError('output must not overwrite the source snapshot')


def build(output: Path, root: Path = ROOT) -> None:
    validate_output(output, root)
    import pysaiyanweboo as ui
    samples = recorded_samples(output)
    payload = {**generate(root), **render_front(root, samples), **card_parts(ui, output, recorded=True)}  # Fail closed first.
    own = {key: (payload.pop(key), None) for key in [key for key in payload if '#' in key]}   # 🧰 every #name is a panel
    payload[SHELL_PAGE] = render_shell(ui, {**own, **tool_panels(output)}, samples)
    for name, data in payload.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    # Publish the active asset provenance beside the generated files.
    (output / ASSET_BASE / 'generated.lock.json').write_bytes(
        (root / 'web-ui-assets.lock.json').read_bytes())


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
    generate(root)  # Fail closed before copying anything.
    copy_source(output, root)
    stage_tools(output, root)   # 🧰 first: the screen (build) takes in the tools that are its panels
    build(output, root)


README_TOOLS = ('<!-- 🧰 tools: --refresh-lock writes this table from the cards (front_page.py PORTAL) -->', '<!-- /🧰 tools -->')


def tools_readme() -> str:
    """🧰 README's table of the 🧰 Tools cards, one row each: the name, what it does, who makes it (this site, or the repository a
    card's ``build`` names) and its links on the site. ``refresh_lock`` writes it between README_TOOLS."""
    front = _front_module()
    rows = ['| 🏷️ 道具 | 📝 説明 | 🛠️ 作るところ | 🔗 開く |', '| --- | --- | --- | --- |']
    for card in front.PORTAL:
        maker = (card['build']['repository'].split('/')[1] if 'build' in card else 'このサイト' if card['links'][0][1].startswith('./')
                 else ' · '.join(card.get('from', ())) or '—')                 # 🧭 a page elsewhere: its own repository
        links = ' · '.join(f'[{label.removesuffix(" →")}]({urljoin(front._site_url, href)})' for label, href in card['links'])
        rows.append(f"| {card['title']} | {card['text']} | {maker} | {links} |")
    return '\n'.join(rows)


def refresh_lock(root: Path = ROOT) -> dict:
    """After moving the pin, or a card: rewrite the lock from the installed generator (the generated files are not kept in git) and
    README's table of the cards (``tools_readme``)."""
    import pysaiyanweboo as ui
    commit = installed_commit()
    verify_pin(commit, root)
    payload, pages = _locked(ui, root)
    lock = {
        'schema': 'web-ui-generated/2',
        'generator': 'pysaiyanweboo (pyproject.toml pages group)',
        'commit': commit,
        'outputs': {target: hashlib.sha256(data).hexdigest() for target, data in payload.items()},
        'pages': {target: hashlib.sha256(data).hexdigest() for target, data in pages.items()},
    }
    (root / 'web-ui-assets.lock.json').write_text(json.dumps(lock, indent=2) + '\n', encoding='utf-8')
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
                        help="rewrite web-ui-assets.lock.json from the installed generator, and the README's 🧰 table from the cards")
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
