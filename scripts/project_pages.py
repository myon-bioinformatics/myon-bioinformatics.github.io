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
each page's own ☰ ⋯, and 🚪 its Door-to-Door, every 🧰 Tools link as a footer pull-down (``tools_site()``).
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
# 📜 the modules a page or a tool imports; 🎨 the four sheets 📄 HTML import links one by one (html_import_files' shared_base)
ASSETS = ('css/base.css', 'css/components.css', 'css/themes/modern.css', 'css/tokens.css',
          'js/navigation.js', 'js/ui.js', 'js/records.js', 'js/coordinates.js')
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
                    "(globalThis.chatInbox??=[]).push('/triage '+text);dispatchEvent(new Event('chat-inbox'));location.hash='chat'})")


def report_page(ui) -> str:
    """🧾 PySaiyanWeBoo's test report with a 🧯 button beside "Copy summary": the pasted run goes to the chat's /triage."""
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
    places = tools_places()                                               # 🧰 from tools/ (the screen)
    runtime = {key: _chat().RUNTIME[key] for key in ('wllama', 'model')}
    # 🔥 a question being typed is seconds from being sent: the box in focus → llama.cpp itself, its first letter → the model
    warm = ("for(const[type,what]of[['focusin','runtime'],['input','model']])document.addEventListener(type,e=>{"
            "if(e.target.matches?.('input[aria-label=\"話しかける\"]'))worldAnswer.warm(what)});\n")
    dialogue = WLLAMA_JS + f'\nconst worldAnswer = localModel({json.dumps(runtime)});\n' + warm
    dragon_png, dragon_grid = ('./' + path.removeprefix('tools/') for path in DRAGON_ASSETS)
    return shell.document(ui, _world(), maps, places, css, js, dialogue,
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


def tools_site(prefix: str = '../', tools: dict | None = None, *, home: bool = True) -> dict:
    """🧰 What this site says of itself to PySaiyanWeBoo's ``add_site_chrome`` (its ``site``), for a page ``prefix`` below the root:
    🏠 back to the cards (``home=False``: the front page itself), ``tools``, the emoji the page adds (``{'🔗': {'label': …, 'links': […]}}``),
    the cards' titles after what the page says of itself on the board, the cards' names in 🌐's languages (``tools_words``), 🚪 the
    cards and every tool (``tools_places``: the screen's #panels) and, after the pull-down, 🐦 the X account. ☰ is each page's own."""
    return {'home': prefix + 'index.html#tools' if home else False, 'tools': tools or {},
            'items': [{'text': card['title']} for card in _front_module().PORTAL], 'words': tools_words(),
            'door': [{'emoji': '🏠', 'label': 'Tools', 'href': prefix + 'index.html#tools'},         # 🌐 the names are the chrome's words (data-words)
                     *({'emoji': mark, 'label': words, 'href': place['href']} for place in tools_places(prefix) for mark, _, words in [place['label'].partition(' ')])],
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


def add_site_chrome(page: str, path: str, tools: dict | None = None, *, title: str = 'TOOLS', home: bool = True, views: dict | None = None) -> str:
    """🧰 The parts both pages of the site share (``index.html``, ``tools/index.html``: ``path``): PySaiyanWeBoo's ``add_site_chrome``,
    the one the repositories' guides carry, told what this site is (``tools_site``): 📟 the board (what the page says of itself, then
    the cards), 🫧, 🏠 ⭐ ⚙️, ☰ ⋯, and 🚪 every tool, 🐦 X and 📦 at the foot. What a page asks of the header it declares itself
    (``chrome_rows_script``: the front page's 🧾), and ``views``, a screen's panels (name → document), bring theirs while they show.
    ⌨️ ``add_skip_link`` puts the keyboard's way past the header first."""
    import pysaiyanweboo as ui
    prefix = '../' * path.count('/') or './'
    return add_skip_link(ui.add_site_chrome(page, [], title=title, site=tools_site(prefix, tools, home=home), views=views))


def render_front(root: Path = ROOT, samples=frozenset()) -> dict[str, bytes]:
    """The portfolio's own front page (scripts/front_page.py), built from profile.json, api/repos.json and projects.json, with the
    site's shared header, side and foot (``add_site_chrome``: the board reads the page's description, ☰ lists its sections).

    It is not in the lock: api/repos.json is refreshed by a workflow, and the page must follow it without a lock refresh."""
    front = _front_module()
    return {'index.html': add_site_chrome(front.document(root, samples=samples), 'index.html', front.LINKS, title='MYON', home=False).encode('utf-8')}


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
FLOW_REPOSITORIES = {'ffss': 'myon-bioinformatics/FluidFullSpeedSimulation', 'dragowing': 'myon-bioinformatics/DRAgoWing'}
FLOW_EXPERIMENTS = ('E30', 'E31', 'E32')
# 📊 which DRAgoWing figure sits with which FFSS scene; a figure not named here still shows, after the scenes
FLOW_FIGURES = {'circulation': ('blood-flow',), 'coal-power': ('energy-coal',), 'combined-cycle': ('energy-gtcc',),
                'heat-pump': ('balance-point',), 'hrsg-loop': ('pinch-tq',), 'startup': ('startup',), 'metal': ('rate-window',)}


def collect_flow(output: Path, ffss: Path, dragowing: Path, commits: dict[str, str]) -> dict:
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
    receipt = {'schema': 'flow-lab/2', 'commits': commits, 'demos': demos, 'figures': figures}
    (folder / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return receipt


def record_flow(output: Path, remote: str = 'https://github.com/') -> list[str]:
    """🌊 Clone FFSS and DRAgoWing at their default branches and ``collect_flow``; one log line each (best effort)."""
    with tempfile.TemporaryDirectory() as tmp:
        dirs, commits = {}, {}
        for key, repository in FLOW_REPOSITORIES.items():
            dirs[key] = Path(tmp) / key
            subprocess.run(['git', 'clone', '--quiet', '--depth', '1', remote + repository, str(dirs[key])], check=True, timeout=300)
            commits[key] = subprocess.run(['git', '-C', str(dirs[key]), 'rev-parse', 'HEAD'], check=True, capture_output=True,
                                          text=True).stdout.strip()
        receipt = collect_flow(output, dirs['ffss'], dirs['dragowing'], commits)
    return [f"🌊 FFSS @ {commits['ffss'][:7]} · 📊 DRAgoWing @ {commits['dragowing'][:7]}",
            f"🎞 {len(receipt['demos'])} 場面: " + ' '.join(f"{d['icon']}{d['id']}" for d in receipt['demos']),
            f"📊 {len(receipt['figures'])} 図: " + ' '.join(receipt['figures'])]


FLOW_MARKDOWN = 'tools/flow/records.md'
FLOW_RIG_JS = 'tools/flow/rig.mjs'
FLOW_RIG = """
<section id="workbench" aria-labelledby="flow-heading">
<h2 id="flow-heading">モニアック式の実験台</h2>
<p>入口と出口の弁を動かし、観察槽の残量を比べます。4素材は同じ収支モデルの例で、物性の再現ではありません。</p>
<div class="flow-fields">
<label>素材 <select id="flow-medium"><option value="water">水</option><option value="gold">金</option>
<option value="currency">通貨</option><option value="noodles">そうめん</option><option value="concept">概念</option></select></label>
</div><div id="flow-physical"><div class="flow-fields"><label>入口 / 秒 <input id="flow-in" type="number" min="0" max="100" step="1" value="5" required></label>
<label>出口 / 秒 <input id="flow-out" type="number" min="0" max="100" step="1" value="2" required></label>
</div>
<div class="flow-controls">
<button id="flow-run" type="button" disabled>開始</button>
<button id="flow-step" type="button" disabled>1秒進める</button>
<button id="flow-reset" type="button" disabled>初期化</button>
</div>
<noscript><p>操作するにはJavaScriptを有効にしてください。</p></noscript>
<div class="flow-fields">
<label>供給槽 <meter id="flow-source" min="0" max="100" value="100"></meter></label>
<label>観察槽 <meter id="flow-middle" min="0" max="100" value="0"></meter></label>
<label>回収槽 <meter id="flow-sink" min="0" max="100" value="0"></meter></label>
</div>
<p id="flow-status">0秒 · 供給 100 L · 観察 0 L · 回収 0 L</p>
<figure><figcaption>観察槽の残量（直近60秒・縦軸0〜100）</figcaption>
<svg id="flow-chart" viewBox="0 0 240 104" role="img" aria-label="観察槽の残量グラフ">
<path d="M2 2v100h236" fill="none" stroke="currentColor" opacity=".45"/>
<polyline id="flow-line" points="2,102" fill="none" stroke="currentColor" stroke-width="2"/>
</svg></figure>
</div></section>
"""
FLOW_RIG_CSS = """<style>
.flow-fields,.flow-controls{display:flex;gap:.75rem;flex-wrap:wrap;margin-block:1rem}
.flow-fields label{display:grid;gap:.25rem}
.flow-fields input{width:5em}
#workbench :is(input, select, button){font:inherit}
#flow-chart{width:min(100%,420px);display:block}
</style>"""
FLOW_RIG_SOURCE = r"""
const total = 100;
const limit = n => Number.isFinite(n) ? Math.min(total, Math.max(0, n)) : 0;
export function flowStep({source, middle, sink}, inlet, outlet) {
  const incoming = Math.min(source, limit(inlet));
  const outgoing = Math.min(middle + incoming, limit(outlet));
  return {source: source - incoming, middle: middle + incoming - outgoing, sink: sink + outgoing};
}
if (typeof document !== "undefined") {
  const get = id => document.getElementById("flow-" + id);
  const units = {water: "L", gold: "g", currency: "円", noodles: "束"};
  let tanks, elapsed, history, timer = null;
  function render() {
    const unit = units[get("medium").value];
    for (const [name, n] of Object.entries(tanks)) get(name).value = n;
    get("status").textContent =
      `${elapsed}秒 · 供給 ${tanks.source} ${unit} · 観察 ${tanks.middle} ${unit} · 回収 ${tanks.sink} ${unit}`;
    get("line").setAttribute("points", history.map((n, i) => `${2 + (236 * i / 60)},${102 - n}`).join(" "));
  }
  function stop() {
    if (timer !== null) clearInterval(timer);
    timer = null;
    get("run").textContent = "開始";
    get("step").disabled = false;
  }
  function tick() {
    if (!get("in").reportValidity() || !get("out").reportValidity()) { stop(); return; }
    tanks = flowStep(tanks, get("in").valueAsNumber, get("out").valueAsNumber);
    elapsed++;
    history.push(tanks.middle);
    if (history.length > 61) history.shift();
    render();
  }
  function reset() {
    stop();
    tanks = {source: total, middle: 0, sink: 0};
    elapsed = 0;
    history = [0];
    render();
  }
  get("run").onclick = () => {
    if (timer !== null) { stop(); return; }
    if (!get("in").reportValidity() || !get("out").reportValidity()) return;
    timer = setInterval(tick, 1000);
    get("run").textContent = "一時停止";
    get("step").disabled = true;
  };
  get("step").onclick = tick;
  get("reset").onclick = reset;
  get("medium").onchange = () => {
    const concept = get("medium").value === "concept";
    document.getElementById("flow-physical").hidden = concept;
    document.getElementById("knowledge-flow").hidden = !concept;
    if (concept) stop(); else reset();
  };
  for (const name of ["run", "reset"]) get(name).disabled = false;
  reset();
}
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


KNOWLEDGE_FLOW_JS = 'tools/flow/knowledge.mjs'
KNOWLEDGE_FLOW_HTML = """
<section id="knowledge-flow" hidden>
<h2>🧠 知識の流れ</h2>
<p>概念間の関係を無向の拡散経路として使います。活性度・確信度・数値属性は個別に表示します。</p>
<details><summary>ONTOのTurtleを読み込む</summary>
<p>ONTOの交換機能（RDFLib導入済み）でTurtleをグラフJSONに変換し、生成したJSONを下から読み込みます。無名ノードがある場合は、変換前に安定したIRIを付けてください。</p>
<pre><code>python -c 'import json, sys; from ontology import read_graph, graph_json; print(json.dumps(graph_json(read_graph(sys.argv[1]))))' graph.ttl &gt; graph.json</code></pre>
<p>初期活性度は <code>urn:knowledge-flow:activity</code>（0以上）、確信度は <code>urn:knowledge-flow:confidence</code>（0〜1）で指定できます。</p>
</details>
<details><summary>活性度の保存則</summary>
<p>FFSSの槽間移送と概念の拡散では、各移送の減少分と増加分が打ち消し合います。FFSSは供給槽から回収槽まで含めた収支を固定小数点の量で照合します。概念の拡散では各辺で活性度差に係数を掛け、最大次数で割った量を移します。係数が0〜1なら各概念の活性度は非負に保たれ、拡散ステップで合計が保存されます（丸め誤差を除く）。刺激は活性度を加え、初期化は読み込んだ値に戻します。</p>
</details>
<label>TTL（1行1三つ組）またはONTOのグラフJSON<textarea id="knowledge-ttl" rows="6" style="width:100%">@prefix ex: &lt;urn:example:&gt; .
ex:A ex:relatedTo ex:B .
ex:B ex:relatedTo ex:C .</textarea></label>
<label>TTL / JSONファイル <input id="knowledge-file" type="file" accept=".ttl,.json,text/turtle,application/json"></label>
<button id="knowledge-load">定義を適用</button>
<label>刺激対象 <select id="knowledge-target"></select></label>
<label>乱数シード <input id="knowledge-seed" type="number" value="1" min="0" max="4294967295" step="1"></label>
<button id="knowledge-random">ランダム選択</button>
<button id="knowledge-stimulate">刺激</button>
<label>拡散係数 <input id="knowledge-rate" type="range" min="0" max="1" step="0.05" value="0.5"></label>
<button id="knowledge-step">1ステップ進める</button>
<button id="knowledge-reset">初期化</button>
<svg id="knowledge-graph" viewBox="0 0 400 300" role="img" aria-label="概念の活性度グラフ" style="width:min(100%,500px)"></svg>
<pre id="knowledge-details" style="white-space:pre-wrap;overflow-wrap:anywhere"></pre>
<p id="knowledge-status" aria-live="polite"></p>
</section>
"""
KNOWLEDGE_FLOW_SOURCE = r'''
const IRI = /^<([A-Za-z][\w+.-]*:[^<>"{}|^`\\\s]*)>$/;
const XSD = 'http://www.w3.org/2001/XMLSchema#';
const NUMBER = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
const XSD_NUMBERS = new Set([
  'decimal', 'double', 'float', 'integer', 'long', 'int', 'short', 'byte',
  'nonPositiveInteger', 'negativeInteger', 'nonNegativeInteger', 'positiveInteger',
  'unsignedLong', 'unsignedInt', 'unsignedShort', 'unsignedByte'
].map(name => XSD + name));
// ONTO uses RDFLib's n3() for object terms, including language tags and long strings.
const LITERAL = /^("""(?:[^"\\]|\\[\s\S]|"(?!""))*"""|"(?:[^"\\\r\n]|\\.)*")(?:(?:\^\^<([^<>\s]+)>)|(@[a-z]+(?:-[a-z0-9]+)*))?$/i;

function turtleStatements(text) {
  const prefixes = new Map(), statements = [];
  const iri = '(?:<[^<>\\s]+>|(?:[A-Za-z][\\w-]*)?:[\\w-]+)';
  const triple = new RegExp('^(' + iri + ')\\s+(a|' + iri + ')\\s+(' + iri + '|[+\\d.\\-][\\d.eE+\\-]*)\\s*\\.$');
  function expand(token, row) {
    if (token.startsWith('<')) return token;
    const colon = token.indexOf(':');
    const prefix = token.slice(0, colon);
    if (!prefixes.has(prefix)) throw new Error(row + '行目: 未定義の接頭辞 ' + prefix);
    return '<' + prefixes.get(prefix) + token.slice(colon + 1) + '>';
  }
  for (const [index, raw] of text.split(/\r?\n/).entries()) {
    const row = index + 1, line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const prefix = line.match(/^@prefix\s+([A-Za-z][\w-]*)?:\s*(<[^<>\s]+>)\s*\.$/);
    if (prefix && IRI.test(prefix[2])) {
      prefixes.set(prefix[1] ?? '', prefix[2].slice(1, -1));
      continue;
    }
    const match = line.match(triple);
    if (!match) throw new Error(row + '行目: 未対応のTTL構文。ONTOでJSONに変換してください。');
    const [, subject, predicate, object] = match;
    let term;
    if (NUMBER.test(object)) {
      const datatype = /e/i.test(object) ? 'double' : object.includes('.') ? 'decimal' : 'integer';
      term = JSON.stringify(object) + '^^<' + XSD + datatype + '>';
    } else {
      if (!object.includes(':')) throw new Error(row + '行目: 未対応のRDF項 ' + object);
      term = expand(object, row);
    }
    statements.push({
      subject: expand(subject, row),
      predicate: predicate === 'a' ? '<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>' : expand(predicate, row),
      object: term,
      location: row + '行目'
    });
  }
  return statements;
}

function ontoStatements(data) {
  if (!Array.isArray(data?.nodes) || !Array.isArray(data.rels)) {
    throw new Error('ONTOのグラフJSON（nodes / rels）が必要です');
  }
  const terms = new Set();
  for (const node of data.nodes) {
    if (typeof node?.id !== 'string' || node.properties?.term !== node.id ||
        !Array.isArray(node.labels) || !node.labels.includes('OtlTerm') || terms.has(node.id)) {
      throw new Error('ONTOのOtlTermノードが不正です');
    }
    terms.add(node.id);
  }
  const used = new Set();
  const statements = data.rels.map((rel, index) => {
    const subject = rel?.start?.id, object = rel?.end?.id, predicate = rel?.properties?.predicate;
    const location = 'JSON文 ' + (index + 1);
    if (rel?.label !== 'OtlStatement' || !terms.has(subject) || !terms.has(object) ||
        typeof predicate !== 'string') throw new Error(location + ': ONTOの関係が不正です');
    used.add(subject);
    used.add(object);
    return {subject, predicate, object, location};
  });
  if (used.size !== terms.size) throw new Error('ONTOに文から参照されないノードがあります');
  return statements;
}

export function parseGraph(text) {
  if (text.length > 100000) throw new Error('入力上限を超えました');
  const statements = text.trimStart().startsWith('{') ? ontoStatements(JSON.parse(text)) : turtleStatements(text);
  const nodes = new Map(), pairs = new Map();
  const relations = [], attributes = [], initial = [], confidence = [];
  const index = iri => {
    if (!nodes.has(iri)) {
      nodes.set(iri, nodes.size);
      attributes.push([]);
      initial.push(0);
      confidence.push(null);
    }
    return nodes.get(iri);
  };
  const activityNodes = new Set();
  for (const {subject, predicate, object, location} of statements) {
    const from = subject.match(IRI), relation = predicate.match(IRI), to = object.match(IRI);
    if (!from || !relation) throw new Error(location + ': 主語と述語に絶対IRIが必要です');
    const a = index(from[1]), property = relation[1];
    const isActivity = property === 'urn:knowledge-flow:activity';
    const isConfidence = property === 'urn:knowledge-flow:confidence';
    if (to && !isActivity && !isConfidence) {
      const b = index(to[1]);
      relations.push({source: a, predicate: property, target: b});
      if (a !== b) {
        const edge = [Math.min(a, b), Math.max(a, b)], key = edge.join(':');
        if (!pairs.has(key)) pairs.set(key, edge);
      }
      continue;
    }
    const literal = object.match(LITERAL);
    if (!literal) throw new Error(location + ': 未対応のRDF項 ' + object);
    const [, lexical, datatype] = literal;
    let numeric = null;
    if (XSD_NUMBERS.has(datatype) && NUMBER.test(lexical.slice(1, -1))) {
      const value = Number(lexical.slice(1, -1));
      if (Number.isFinite(value)) numeric = value;
    }
    if (isActivity || isConfidence) {
      if (numeric === null || numeric < 0 || (isConfidence && numeric > 1)) {
        throw new Error(location + ': ' + property + ' の値が範囲外です');
      }
      if (isActivity ? activityNodes.has(a) : confidence[a] !== null) {
        throw new Error(location + ': ' + property + ' が重複しています');
      }
      if (isActivity) {
        activityNodes.add(a);
        initial[a] = numeric;
      } else {
        confidence[a] = numeric;
      }
    } else {
      attributes[a].push({predicate: property, term: object, numeric});
    }
  }
  if (!nodes.size || nodes.size > 100) throw new Error('概念数は1〜100');
  if (!Number.isFinite(initial.reduce((sum, value) => sum + value, 0))) {
    throw new Error('初期活性度の合計が範囲外です');
  }
  return {nodes: [...nodes.keys()], edges: [...pairs.values()], relations, attributes, initial, confidence};
}
export function knowledgeStep(values, rate, edges) {
  if(!values.length||values.some(v=>!Number.isFinite(v)||v<0)||!Number.isFinite(rate)||rate<0||rate>1) throw new RangeError('invalid diffusion input');
  const degree=values.map(()=>0);
  for(const [i,j] of edges){if(!Number.isInteger(i)||!Number.isInteger(j)||i<0||j<0||i>=values.length||j>=values.length||i===j)throw new RangeError('invalid edge');degree[i]++;degree[j]++;}
  const maxDegree = Math.max(1, ...degree);
  const weight = rate / maxDegree;
  const next = values.map((value, i) => (1 - rate * (degree[i] / maxDegree)) * value);
  for (const [i, j] of edges) {
    next[i] += weight * values[j];
    next[j] += weight * values[i];
  }
  return next;
}
export function seededIndex(seed,n){
  if(!Number.isInteger(seed)||seed<0||seed>4294967295||!Number.isInteger(n)||n<1)throw new RangeError('invalid seed');
  return Math.floor(((Math.imul(seed,1664525)+1013904223)>>>0)/4294967296*n);
}
if(typeof document!=='undefined'){
  const get=id=>document.getElementById('knowledge-'+id), svg=get('graph');
  let graph,values,step=0;
  function render(){
    svg.replaceChildren();
    const points=graph.nodes.map((_,i)=>[200+125*Math.cos(2*Math.PI*i/graph.nodes.length),150+110*Math.sin(2*Math.PI*i/graph.nodes.length)]);
    const add=(tag,attrs,text)=>{const el=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);if(text!==undefined)el.textContent=text;svg.append(el);return el;};
    graph.edges.forEach(([i,j])=>add('line',{x1:points[i][0],y1:points[i][1],x2:points[j][0],y2:points[j][1],stroke:'currentColor',opacity:.35}));
    points.forEach(([x,y],i)=>{add('circle',{cx:x,cy:y,r:12,fill:'currentColor',opacity:.12+.75*Math.min(1,values[i])});add('text',{x,y:y+22,'text-anchor':'middle',fill:'currentColor','font-size':10},(i+1)+': '+values[i].toFixed(2));});
    showDetails();
    get('status').textContent=step+' ステップ · '+graph.nodes.length+' 概念 · 活性度合計 '+values.reduce((a,b)=>a+b,0).toFixed(6);
  }
  function showDetails() {
    const i = Number(get('target').value);
    const details = [
      '活性度: ' + values[i].toPrecision(6),
      '確信度: ' + (graph.confidence[i] ?? '未指定'),
      ...graph.attributes[i].map(({predicate, term, numeric}) =>
        (numeric === null ? '属性: ' : '数値属性: ') + predicate + ' = ' + term),
      ...graph.relations.filter(({source, target}) => source === i || target === i)
        .map(({source, predicate, target}) => graph.nodes[source] + ' → ' + graph.nodes[target] + ' (' + predicate + ')')
    ];
    get('details').textContent = details.join('\n');
  }
  function reset(){values=[...graph.initial];step=0;render();}
  function load(){try{const candidate=parseGraph(get('ttl').value);graph=candidate;get('target').replaceChildren(...graph.nodes.map((n,i)=>new Option((i+1)+': '+n,i)));reset();}catch(e){get('status').textContent=e.message;}}
  get('load').onclick=load;
  get('file').onchange=async()=>{const f=get('file').files[0];if(f){if(f.size>100000){get('status').textContent='ファイル上限超過';return;}get('ttl').value=await f.text();load();}};
  get('target').onchange = () => {if (graph) showDetails();};
  get('random').onclick = () => {
    if (graph && get('seed').reportValidity()) {
      get('target').value = seededIndex(Number(get('seed').value), graph.nodes.length);
      showDetails();
    }
  };
  get('stimulate').onclick=()=>{if(graph){values[Number(get('target').value)]+=1;render();}};
  get('step').onclick=()=>{if(graph){values=knowledgeStep(values,Number(get('rate').value),graph.edges);step++;render();}};
  get('reset').onclick=()=>{if(graph)reset();};
  load();
}
'''


def render_flow(ui, output: Path | None = None) -> dict[str, bytes]:
    """Render the lab and a Markdown-derived archive from the same published flow receipt."""
    import markdown as md_market

    path = Path(output) / FLOW / 'receipt.json' if output else None
    receipt = json.loads(path.read_text(encoding='utf-8')) if path and path.is_file() else {}
    commits, demos, figures = receipt.get('commits', {}), receipt.get('demos', []), receipt.get('figures', [])
    link = lambda key: (f"https://github.com/{FLOW_REPOSITORIES[key]}/tree/{commits[key]}"
                        if key in commits else f"https://github.com/{FLOW_REPOSITORIES[key]}")
    blocks = [{'type': 'text', 'text': '水・金・通貨・そうめんを選んで、入口と出口の流量を比べます。'},
              {'type': 'text', 'text': 'FLOW_RIG_SLOT'},
              {'type': 'kv', 'rows': [['🌊', f"FFSS {commits.get('ffss', '—')[:7]} · 🎞 {len(demos)} 場面"],
                                      ['📊', f"DRAgoWing {commits.get('dragowing', '—')[:7]} · {len(figures)} 図"]]},
              {'type': 'links', 'items': [{'label': '📜 実験記録を見る', 'href': '#records'},
                                          {'label': 'Markdown原本', 'href': './' + FLOW_MARKDOWN.removeprefix('tools/')},
                                          {'label': '🌊 FFSS', 'href': link('ffss')},
                                          {'label': '📊 DRAgoWing', 'href': link('dragowing')}]}]
    if not demos and not figures:
        blocks.append({'type': 'text', 'text': '⏸ このビルドでは記録していない'})
    blocks.append({'type': 'section', 'title': '📜 実験記録', 'blocks': [{'type': 'text', 'text': 'FLOW_RECORDS_SLOT'}]})   # #records, one page
    page = ui.page_document({'schema': 'web-ui-page/1', 'title': '🌊 流れの実験室', 'blocks': blocks})
    slot = '<p>FLOW_RIG_SLOT</p>'
    if page.count(slot) != 1:
        raise ValueError('flow workbench placeholder missing')
    page = page.replace(slot, FLOW_RIG + KNOWLEDGE_FLOW_HTML, 1).replace('</head>', FLOW_RIG_CSS + '</head>', 1)
    page = page.replace('</body>', f'<script type="module" src="./{FLOW_RIG_JS.removeprefix("tools/")}"></script><script type="module" src="./{KNOWLEDGE_FLOW_JS.removeprefix("tools/")}"></script></body>', 1)

    records = flow_markdown(demos, figures)   # 📜 the same page, below the rig: its pictures load only when scrolled to
    slot = '<p>FLOW_RECORDS_SLOT</p>'
    if page.count(slot) != 1:
        raise ValueError('flow records placeholder missing')
    archive = md_market.markdown_to_html(records).replace('<img src="../../media/flow/', '<img loading="lazy" src="../media/flow/')   # 📜 from tools/
    page = page.replace(slot, f'<div id="records">{archive}</div>', 1)
    page = page.replace('</head>', '<style>#records img{max-width:100%;height:auto}</style></head>', 1)
    return {'tools/#flow': page.encode('utf-8'),   # 🧰 a #panel of the one screen (render_shell), built for tools/
            FLOW_MARKDOWN: records.encode('utf-8'), FLOW_RIG_JS: FLOW_RIG_SOURCE.encode('utf-8'), KNOWLEDGE_FLOW_JS: KNOWLEDGE_FLOW_SOURCE.encode('utf-8')}


# ── 🧠 リポジトリ地図: who copies what from whom, read from each repository's own vendor.lock.json (and Aoi's subtrees) ──
MAP = 'media/map/'                       # graph.json and map.svg, recorded at deploy time (pages.yml); not kept in git
OWNER = 'myon-bioinformatics'


def _ls_remote(repository: str) -> str:
    out = subprocess.run(['git', 'ls-remote', f'https://github.com/{repository}', 'HEAD'], check=True, capture_output=True,
                         text=True, timeout=60).stdout.split()
    return out[0]


def _raw(repository: str, commit: str, path: str) -> bytes | None:
    import urllib.error
    import urllib.request
    try:
        with urllib.request.urlopen(f'https://raw.githubusercontent.com/{repository}/{commit}/{path}', timeout=30) as response:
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
 let llm=null,busy=false,loading=null,tell=()=>{};
 // ⏳ One download, whoever wants it first: warm() a little ahead of the question, or the question itself (which then shows its progress).
 const wasm=runtime.wllama+"wasm/wllama.wasm",lib=()=>import(runtime.wllama+"index.js"),
  load=show=>{tell=show;return loading??=(async()=>{
   try{
    tell("⏳ 🤖 llama.cpp…");
    const {Wllama}=await lib(),engine=new Wllama({default:wasm});
    try{
     await engine.loadModelFromUrl(runtime.model,{n_ctx:2048,progressCallback:({loaded,total})=>
      tell(`⏳ 🤖 ${total?Math.round(100*loaded/total):0}% · ${Math.round(loaded/2**20)} / ${Math.round(total/2**20)} MB`)});
    }catch(error){await engine.exit?.();throw error}
    try{localStorage.setItem("portfolio-llm",runtime.model)}catch{}   // 🔁 this device has it: next time it warms as the page opens
    return llm=engine;
   }catch(error){loading=null;throw error}})()};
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
 // 🔥 warm("runtime"): llama.cpp itself (small). warm("model", show): the model too (large, once), its progress to show. Nothing on a
 // line that asks to save data or is slow (the question still loads it, as before). kept(): this device loaded the model before
 const frugal=()=>{const line=navigator.connection;return !!line&&(line.saveData||/(^|-)[23]g$/.test(line.effectiveType||""))};
 generate.warm=(what,show=()=>{})=>{if(llm||frugal())return;
  if(what==="model")load(show).then(()=>show("✅ 🤖 "+runtime.model.split("/").pop()),()=>show(""));
  else if(!loading){lib().catch(()=>{});fetch(wasm).catch(()=>{})}};
 generate.kept=async()=>{try{return localStorage.getItem("portfolio-llm")===runtime.model&&(await navigator.storage.estimate()).usage>3e8}catch{return false}};   // and the browser still holds about that much
 return generate;
}
"""

CHAT_JS = WLLAMA_JS + r"""const $ = (s) => document.querySelector(s);
const cfg = JSON.parse($("#chat-config").textContent);
const [chat] = webUiChat.bindChat(document);
// 🐍 Python has a room of its own (a worker): the page never stands still while it comes up, or while it answers. The room below is
// sent as it is written; a call is a message [n, name, args, kwargs], its answer [n, error, value].
const room = new Worker(URL.createObjectURL(new Blob(["(" + (() => { let bot; onmessage = async ({data: [n, name, args, kwargs]}) => { try {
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
} catch (error) { postMessage([n, String(error?.message ?? error)]); } }; }) + ")()"], {type: "text/javascript"})), {type: "module"});
const waits = [];
room.onmessage = ({data: [n, error, value]}) => waits[n][error == null ? 0 : 1](error == null ? value : new Error(error));
room.onerror = (event) => { for (const wait of waits) wait[1](new Error(event.message || "worker")); };
const python = (name, args = [], kwargs) => new Promise((...wait) => { room.postMessage([waits.push(wait) - 1, name, args, kwargs]); });
let ready = false;
const generateAnswer=localModel(cfg.runtime);
async function ask(text,reply){
 const messages=JSON.parse(await python("ask_messages",[text]));    // ⚖️ Jev picks the 🔌 MCP tools the model may call
 const tools={list:JSON.parse(await python("ask_tools")),call:async(name,args)=>{reply.text(`🔧 /${name} …`);return JSON.parse(await python("ask_call",[name,args]))}};
 const {output,tokens,seconds,llm}=await generateAnswer(messages,s=>reply.text(s),256,tools);
 return python("ask_html",[output,tokens,seconds],
     {threads:llm.isMultithread()?navigator.hardwareConcurrency:1,webgpu:llm.isSupportWebGPU()});
}
chat.respond = (text, reply) => /^\/ask(\s|$)/i.test(text.trim()) ? ask(text, reply) : python("reply_html",[text]);
// 🔥 Warm-up, a little before it is wanted: the box in focus → llama.cpp itself; "/a…" typed, or a pointer on an /ask example → the
// model; a device that loaded it before → as the chat opens. The status line says 🐍 and 🤖 side by side.
const said = {python: $("[data-chat-status]").textContent, model: ""}, status = (part) => { Object.assign(said, part); chat.status([said.python, said.model].filter(Boolean).join(" · ")); };
const warmModel = () => generateAnswer.warm("model", (model) => status({model}));
const box = $("[data-chat-input]");
box.addEventListener("focus", () => generateAnswer.warm("runtime"), {once: true});
box.addEventListener("input", () => { if (/^\s*\/a/i.test(box.value)) warmModel(); });
for (const type of ["pointerover", "focusin", "touchstart"]) document.addEventListener(type, (event) => {
  if (/^\/ask(\s|$)/i.test(event.target.closest?.("[data-chat-say]")?.dataset.chatSay ?? "")) warmModel(); }, {passive: true});
const kept = () => { if ((globalThis.uiViews?.current ?? "chat") === "chat") generateAnswer.kept().then((kept) => { if (kept) warmModel(); }); };
kept(); document.addEventListener("ui-chrome-view", kept);                    // 🤖 only with the chat in view: Python may start before that
const inbox = () => { if (ready) for (const text of (globalThis.chatInbox ??= []).splice(0)) chat.say(text); };   // 🧾 → 🧯: what another panel hands over
addEventListener("chat-inbox", inbox);
if (/[?&]triage\b/.test(location.hash + location.search)) {                       // 🧯 #chat?triage: ready for a paste
  const input = $("[data-chat-input]"); input.value = "/triage "; input.focus();
}
document.addEventListener("click", (event) => {         // 📇 a step of the index (beside the chat) sends its command there
  const chip = event.target.closest(".ui-step [data-chat-say]");
  if (!chip) return;
  const tab = $("#ui-tabs-chat-0");
  if (tab) tab.checked = true;
  chat.say(chip.dataset.chatSay);
});
for (const step of document.querySelectorAll(".ui-step")) {            // 📇 each step of the index can be sent as it is
  const command = step.querySelector("pre")?.textContent ?? "";
  const button = Object.assign(document.createElement("button"), {type: "button", className: "ui-button", textContent: "💬 送る"});
  button.dataset.chatSay = command;
  step.querySelector(".ui-code")?.after(button);
}
async function boot() {
  const here = (path) => new URL(path, location.href).href;      // 🚪 the room has no address of its own: every path goes in whole
  const {python: version, files} = await python("boot", [cfg.runtime.pyodide, here(cfg.sources), here(cfg.index), here(cfg.base)]);
  status({python: `✅ 🐍 ${version} · ` + (files === undefined ? "⏸ 索引なし" : `🔎 ${files} files`)});
  ready = true;
  chat.ready();
  document.documentElement.dataset.chatReady = "true";
  inbox();
}
boot().catch((error) => { status({python: "⚠️ Python を読み込めない: " + (error?.message ?? error)}); });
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
    groups = [('📝 Markdown', ('md', 'table', 'help')), ('🎨 ASCII art', ('ascii', 'box', 'flow')), ('🗂 圧縮 · 🔌 MCP', ('compress', 'mcp')),
              ('🔎 JSON / JSONL', ('find', 'show')), ('🧬 オントロジー', ('onto', 'guess')), ('🧷 OLNM', ('olnm',)),
              ('🧯 失敗 · 🤖 LLM', ('triage', 'ask')), ('⌨️ もしかして', ())]           # (a runbook holds 1..8 books)
    recorded = {'compress': '🗂 TalkCompress の短い文と 📏 文字数（TalkCompress は公開時に記録）',
                'mcp': '🔌 ページの中の MCP サーバーが答える（✅ tools/call・⚠️ isError・❌ JSON-RPC のエラー。mcp-toolcall-lab のコードは公開時に記録）',
                'find': '🔎 公開時に取得できた JSON / JSONL の索引から検索', 'show': '👀 そのコミットの raw を読んで表に',
                'onto': '🧬 OnTautoLogy の概念の台帳（concepts-*.json、索引のコミットの raw）から、属（似たものと共通）と種差（決め手）',
                'guess': '🎯 台帳の概念を 1 つ思い浮かべて y / n / ? で回答。最後に候補名を確認する',
                # argparse's error text varies by Python release; the live chat still shows its suggestions.
                'typo': '⌨️ もしかして: 入力ミスに近いコマンドや引数を提案する',
                'ask': '🤖 初回だけ約 560 MB のモデルを読み、端末の中で答える（⚡ WebGPU があれば GPU、なければ 🧮 CPU 1 スレッド）。'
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
                             'blocks': [{'type': 'tabs', 'id': 'chat', 'tabs': [
                                 {'label': '💬 チャット', 'blocks': [{'type': 'text', 'text': _CHAT_SLOT}]},
                                 {'label': '📇 索引', 'blocks': [{'type': 'runbook', 'id': 'chat-index', 'choice': '📇 道具',
                                                                  'books': chat_books()}]}]}]})
    parts = ui.component_parts('chat', chat_id='chat-box', placeholder='/help · /flow a > b · onto', ready=False,     # 💬 PySaiyanWeBoo's chat
                               chips=[(f'{icon} /{name}', example) for name, (icon, _, _, (example, *_)) in chat.COMMANDS.items()],
                               status='⏳ 🐍 Python（Pyodide）を読み込み中…')
    body = (parts['html'] + '<noscript><p>⏸ このチャットは JavaScript と Pyodide で動く。📇 索引のコマンドは scripts/chat.py でも試せる。</p></noscript>')
    data = lambda value: json.dumps(value, ensure_ascii=False).replace('<', '\\u003c')
    config = {'runtime': chat.RUNTIME, 'index': f'../{CHAT}index.json', 'base': f'../{CHAT}', 'sources': CHAT_SOURCES.removeprefix('tools/')}   # 🧰 from tools/
    body += (f'<script type="application/json" id="chat-config">{data(config)}</script>'
             + ui.module_script(parts['js']) + ui.module_script(CHAT_JS))
    slot = f'<p>{_CHAT_SLOT}</p>'
    if page.count(slot) != 1:
        raise ValueError('chat page has no single slot')
    return page.replace(slot, body, 1).replace('</head>', f'<style>{parts["css"]}{CHAT_CSS}</style></head>', 1)


CHAT_SOURCES = 'tools/chat/sources.json'   # 🐍 chat_sources(), beside it: the page fetches them when the chat opens


def chat_panel(ui) -> dict[str, bytes | str]:
    """💬 The chat's panel (``chat_document``) and 🐍 the sources it fetches when it opens."""
    return {'tools/#chat': chat_document(ui), CHAT_SOURCES: json.dumps(chat_sources(), ensure_ascii=False)}
def _tree(repository: str, commit: str) -> tuple[list[tuple[str, int]], bool]:
    """Return the API's blob paths and sizes at ``commit``, plus its truncation flag."""
    github = load_module('repos_catalog', 'scripts/repos_catalog.py')
    data = github._get_json(f'{github.API_ROOT}/repos/{repository}/git/trees/{commit}?recursive=1')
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


def record_tools(output: Path, remote: str = 'https://github.com/') -> list[str]:
    """🧰 Clone each repository the cards build from (``tool_builds``) at its default branch and ``collect_tools``; one log line
    each (best effort)."""
    checkouts, commits, lines = {}, {}, []
    with tempfile.TemporaryDirectory() as tmp:
        for repository in dict.fromkeys(repository for repository, _ in tool_builds()):
            checkout = Path(tmp) / repository.split('/')[1]
            try:
                subprocess.run(['git', 'clone', '--quiet', '--depth', '1', remote + repository, str(checkout)], check=True, timeout=300)
                checkouts[repository], commits[repository] = checkout, _checkout_commit(checkout)
            except (OSError, subprocess.SubprocessError) as exc:
                lines.append(f'⏸ {repository}: clone failed ({type(exc).__name__})')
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


def stage_tools(output: Path, root: Path = ROOT) -> dict | None:
    """🧪 Build the tools whose repository is checked out under ``root/.test-deps/<name>`` (CI pins the commit) into the
    staged ``output``, so tests and previews see them as Pages does; None when there is none."""
    found = {repository: root / CHECKOUTS / repository.split('/')[1] for repository, _ in tool_builds()}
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


def render_shell(ui, panels: dict[str, tuple[bytes | None, str | None]]) -> bytes:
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
                                'href="/tools/#slide-studio"')
            page = page.replace('🖼️ シーン JSON を Image Studio で開く ↗', '📽️ シーン JSON を工房で開く ↗')
            page = page.replace('Image Studio の「開く」で読み込み', '工房の「インポート → JSON」で読み込み')
        views.append({'source': source, 'document': page, 'title': place.get('label', ''), 'about': place.get('text', ''),
                      'repository': repository})
    description = 'myon-bioinformatics の道具を 1 つの画面で。🚪 で道具を選び、🏠 で一覧へ。'   # 📟 the board's first items while 🏠 is open
    screen = ui.component_parts('views', views, at=SHELL_PAGE, site=_site_url(), reserved=('door', 'door-select', 'tools-chrome'),
                                home={'title': '🧰 Tools', 'heading': '🧰 Tools', 'about': description})
    mark = '<!-- 🧰 views -->'                                             # the chrome first: a view's own header (🌍) is not the screen's
    sheet = posixpath.relpath(ASSET_BASE + 'css/bundle.css', posixpath.dirname(SHELL_PAGE))          # 🎨 the shared sheet, one file for both
    # 🔥 💬's first start, ahead of time: 🐍 Python has a room of its own (a worker), so it comes up — ≈6 MB on the wire, seconds of
    # work — without the page standing still: once 🏠 (where a tool is chosen) is idle, or with a hand on the way to 💬 from another
    # tool (the view mounts). A screen opened on another tool asks nothing of the outside. Not on a line that asks to save data or is slow.
    early = ("(()=>{const line=navigator.connection;if(line&&(line.saveData||/(^|-)[23]g$/.test(line.effectiveType||'')))return;"
             "const start=()=>globalThis.uiViews?.mount(document.getElementById('chat'));"
             "addEventListener('load',()=>(globalThis.requestIdleCallback||setTimeout)(()=>{if((globalThis.uiViews?.current||'home')==='home')start()}));"
             "for(const type of['pointerover','touchstart','focusin'])addEventListener(type,e=>{if(e.target.closest?.('a[href$=\"#chat\"]'))"
             "start()},{passive:true})})();")
    page = ui.render_document(title='🧰 Tools', theme='modern', trusted_html=mark + f'<script>{early}</script>', css=screen['css'])
    page = page.replace('<html lang="en">', '<html lang="ja">', 1).replace('<head>', f'<head><meta name="description" content="{description}">', 1).replace('<style>', f'<link rel="stylesheet" href="{sheet}"><style>', 1)
    page = ui.add_part(page, {'js': screen['js']})                         # a module: it binds once the views below are parsed
    hosted = {ui.view_name(view['source'], SHELL_PAGE): view['document'] for view in views if view['document']}   # ⚙️ ⋯ what each view declares (Ironmate's 📋 💻)
    page = add_site_chrome(page, SHELL_PAGE, views=hosted).replace(mark, screen['html'], 1)   # no emoji of its own: 🚪 lists every place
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
    payload = {**generate(root), **render_front(root, recorded_samples(output)), **card_parts(ui, output, recorded=True)}  # Fail closed first.
    own = {key: (payload.pop(key), None) for key in [key for key in payload if '#' in key]}   # 🧰 every #name is a panel
    payload[SHELL_PAGE] = render_shell(ui, {**own, **tool_panels(output)})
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
