"""The portfolio's front page (index.html), built in Python: no index.html, index.js, style.css or renderer.css in the repository.

``document()`` returns the one page that ``scripts/project_pages.py`` writes at build time. Everything a visitor reads is
made here from ``api/repos.json`` and the page's manuscript ``docs/site.md`` (``manuscript``: the intro, then
the ``toon`` data of each later section, such as the profile and the Projects curation that ``profile.json`` and ``projects.json`` publish): the page shell, the 🧰 Tools cards
(``PORTAL``), and the profile and projects in each notation (cards, XML-like, JSON, Markdown). The colour themes are
PySaiyanWeBoo's palettes, picked in the site chrome's ⚙️ 🎨, beside 🎛️ the display mode of the profile (the row the page declares: ``rows()``).
The page is three pages of one manuscript (``---``): the profile, then 🚀 the repositories and 🧰 the tools, each a 🎮 row of consoles
swiped sideways (PySaiyanWeBoo's ``carousel_html(shelf=True)``) whose long screens are the pages they open. The page script only switches
the profile between what Python built.
"""
import html
import json
import re
import runpy
import types
from pathlib import Path

# 🌐 The site's address (services.json): a card's sample opens its tool there.
_services = json.loads((Path(__file__).resolve().parents[1] / 'services.json').read_text(encoding='utf-8'))['services']
_site_url = _services['portfolio']['pages']['url']


# 🧰 Tools: one card per tool (a #panel of tools/index.html, or a page elsewhere), practical tools only. What a visitor reads is written
# in the manuscript (docs/site.md, 🧰 Tools: ``tools`` and ``names``): each card's ``title`` (emoji, then Japanese; the tool's one
# name: the card, 🚪, the screen's 🏠 list and its tab), ``text``/``text_en`` (70 characters at most; on the card and on the
# screen's board while it is open), the shelf's order, ``in`` (a tool held by a card: its own #panel, the shared view group switches
# them; ``_card``, ``portal_tools``) and ``names`` (the names in 🌐's other languages). ``WIRING`` keeps, by ``id``, how each is made:
# ``links``: the first opens it (without ``links``, 開く → its #panel, ./tools/#id); any other leads to a relative, named by its own
# emoji and words. ``build``: a tool another repository makes, as ``{'repository', 'run'}`` (run with python in its checkout;
# ``{app}`` is what the manuscript tells it; its page is stdout, or ``portfolio:slide-studio``, scripts/publish_slide_studio.py); it is placed at
# tools/<id>/ and framed on the screen when it has its own CSP. ``make``: a tool this site makes, the function (scripts/project_pages.py,
# or ``path/to/module.py:function`` from the repository root) that returns its document, or ``{path: content}``: its one #panel and
# the files it brings (hash-locked); a maker that takes ``output`` is made when the site is built, from what ``record``, the function
# run at deploy time (``--record``), put there. One card is one tool: its folder, its #panel, 🚪, 🏠 and README's table follow from it.
# 💾 ``saves`` is what a tool also leaves as a file, rows of the header's 💾 while it shows (project_pages.py SAVES: txt, docx, csv, xlsx).
# ``from`` names the repositories a card is built from (🧩, plain text; 🚀 Projects links them): the card is a tool made of their
# parts, not those projects. Everything is escaped. ``tap``: what the card's 🎥 sample taps first on its pages
# (project_pages.py ``record_samples(taps=…)``).
# 🪐 The places of the one world, name → ``emoji words``, nothing written here: world_shell.py's one list (``places``: its areas, the
# first is where its panel opens, then 📷 each floor that shows the camera behind it, by its first spot's #name). An area or such a
# floor added there is a 🛗 row and a 🎥 frame, not another tool on the shelf or in 🚪. Its names join the card's words.
_shell, _world = (runpy.run_path(str(Path(__file__).with_name(name))) for name in ('world_shell.py', 'world.py'))
_tree = _shell['places'](types.SimpleNamespace(**_world))
_places = {place['route']: place['label'] for place in _tree} | {
    floor['href']: floor['label'] for place in _tree for floor in place['floors'] if floor['real'] and floor['href']}
_named = {label.partition(' ')[2] for label in _places.values()}
_english = {tool['label']: tool['label_en'] for spec in _world['EXAMPLES'].values()      # 🌐 a place the catalogue has no words for reads by
            for tool in (spec.get('tools') or {}).values() if tool.get('label_en')}        # the name its own world gives it (label_en)
WIRING = {
 'documents': {},
 'better-than-word': {'make': 'tools/rich_markdown.py:panel'},
 'pdf-studio': {'make': 'tools/rich_markdown.py:pdf_panel_with_guide'},
 'examples': {'make': 'tools/rich_markdown.py:examples_panel'},
 'maps': {'make': 'maps_panel'},
 'worlds': {'tap': '.ui-world-pick [data-emoji]', 'make': 'worlds_panel',   # 🌍 not the map
            'words': {**{ja: [en] * 10 for ja, en in _english.items() if ja in _named},
                      **{ja: list(row) for ja, *row in _world['WORLD_TEXT'].values() if ja in _named}},
            'sample_routes': tuple(f'./tools/#{name}' for name in list(_places)[1:])},
 'slide-studio': {'build': {'repository': 'myon-bioinformatics/Ironmate', 'run': ('portfolio:slide-studio',)}},
 'simplex-cells': {'saves': ('csv', 'xlsx'),
             'build': {'repository': 'myon-bioinformatics/DRAgoWing', 'run': ('scripts/build_heatmap_page.py', '{app}')},   # 🌡️ its page on stdout
             'links': [('開く →', './tools/#simplex-cells')]},
 'unit-studio': {'make': 'scripts/unit_studio.py:unit_panel'},
 'model-studio': {'make': 'scripts/model_studio.py:model_panel'},
 'chat': {'make': 'chat_panel', 'record': 'record_chat'},
 'motion': {'make': 'scripts/motion_lab.py:motion_panel'},
 'listen-compose': {'make': 'scripts/listen_lab.py:listen_panel'},
 'molecule': {'make': 'molecule_panel'},
 'simulation': {'make': 'scripts/pocket_lab.py:pocket_panel'},
 'pyramid-sort-wave': {'make': 'scripts/sort_wave_lab.py:pyramid_panel'},
 'tetris-board': {'make': 'scripts/sort_wave_lab.py:tetris_panel'},
 'virtual-toys': {},
 'etch-sketch': {'make': 'scripts/sort_wave_lab.py:etch_panel'},
 'pixel-toy': {'make': 'scripts/pixel_toy.py:pixel_toy_panel'},
 'stick-studio': {'make': 'scripts/stick_studio.py:stick_panel'},
 'round-face-studio': {'make': 'scripts/sort_wave_lab.py:face_panel'},
 'rotation-studio': {'make': 'scripts/rotation_lab.py:rotation_panel'},
 'judgment': {'make': 'scripts/search_tool.py:search_panel'}}
LANGUAGES = ('en', 'fr', 'es', 'pt', 'ar', 'zh', 'ru', 'id', 'de', 'sw')   # 🌐 the order of a ``names`` or ``words`` row


def wiring(written: dict, root: Path | None = None) -> dict[str, dict]:
    """🧰 How each tool is made, by ``id``: ``WIRING`` joined with the manuscript's ``tools`` rows. A row with ``from`` (the
    repositories it is built from, spaces between them) is a page of docs/site.md written in Markdown＋TOON (``source``:
    ``docs/site.md#<id>``, the page under the card's ``# `` title). A tool in ``WIRING`` keeps its working app (``make``/``build``), and
    its manuscript says where that app sits with one ``app: <id>`` fence, its prose around it; any other row is a page of its
    manuscript alone (``tools/rich_markdown.py:manuscript_panel``), so making or remaking it touches no Python."""
    base = Path(__file__).resolve().parents[1] if root is None else Path(root)
    rows, wired = written['tools'], dict(WIRING)
    if not all(isinstance(row, dict) and set(row) == {'id', 'in', 'title', 'text', 'text_en', 'from'} and isinstance(row['from'], str)
               for row in rows) or len({row['id'] for row in rows}) != len(rows) or not set(WIRING) <= {row['id'] for row in rows}:
        raise ValueError(f'{MANUSCRIPT}: 🧰 tools name every tool once: id, in, title, text, text_en, from')
    for row in rows:
        tool, made_from, how = row['id'], tuple(row['from'].split()), WIRING.get(row['id'])
        app = bool(how) and ('make' in how or 'build' in how)
        if bool(made_from) != (app or how is None):
            raise ValueError(f'{MANUSCRIPT}: 🧰 {tool}: from is the repositories it is made from, empty for a card that only holds others')
        if not made_from:
            continue
        source = f'{MANUSCRIPT}#{tool}'
        page = _markdown_source(base, source)
        if not re.match(r'# \S', page) or _rich_markdown().app_named(page) != ([tool] if app else []):
            raise ValueError(f'{source}: opens with a # title and holds one app: {tool} fence when the tool is an app, none otherwise')
        wired[tool] = {**(how or {'make': 'tools/rich_markdown.py:manuscript_panel'}), 'from': made_from, 'source': source}
    return wired


def _shelf(written: dict) -> list[dict]:
    """🧰 The cards as the manuscript places them (``tools``), each joined by ``id`` with how it is made (``wiring``) and its title's
    name (without the emoji) in 🌐's other languages (``names``; a tool with no row there keeps that name in all of them)."""
    rows, wired_by = written['tools'], wiring(written)
    names = {row['tool']: [row[code] for code in LANGUAGES] for row in written['names']}
    if len(names) != len(written['names']) or not set(names) <= set(wired_by):
        raise ValueError(f'{MANUSCRIPT}: 🧰 names name a tool of tools, once')
    cards, held = [], {}
    for row in rows:
        wired, name = dict(wired_by[row['id']]), row['title'].partition(' ')[2] or row['title']
        card = {'title': row['title'], 'id': row['id'],
                'text': row['text'],
                **({'text_en': row['text_en']} if row['text_en'] else {}),
                'words': {name: names.get(row['id'], [name] * len(LANGUAGES))} | wired.pop('words', {}), **wired}
        if row['in']:
            if row['in'] not in held:
                raise ValueError(f"{MANUSCRIPT}: 🧰 {row['id']} is in a card written above it")
            held[row['in']].append(card)
        else:
            cards.append(card)
            held[row['id']] = card.setdefault('with', []) if not ('make' in card or 'build' in card) else []
    return [{k: v for k, v in card.items() if k != 'with' or v} for card in cards]


def _year_time(year):
    """🗓️ A career year as <time>: a plain four-digit year also carries its machine-readable datetime."""
    stamp = f' datetime="{_e(year)}"' if re.fullmatch(r"\d{4}", str(year)) else ""
    return f'<time class="tl-year"{stamp}>{_e(year)}</time>'


def _card(card: dict) -> dict:
    """🔗 A card as the site reads it: 開く → its own #panel, or each tool it holds by that tool's own title. The first link opens
    the subproject on the shelf and in 🚪; the other held links stay available for internal entry and samples. Its ``words`` and ``from`` are its own and its tools' together, so 🌐 and the README know them all."""
    held = card.get('with', ())
    own = [('開く →', f"./tools/#{card['id']}")] if 'make' in card or 'build' in card else []
    entry = [(f"{tool['title']} →", f"./tools/#{tool['id']}") for tool in held]
    return {'links': own or entry, **card,
            'words': {ja: row for part in (card, *held) for ja, row in part.get('words', {}).items()},
            'from': tuple(dict.fromkeys(name for part in (card, *held) for name in part.get('from', ())))}


def portal_tools() -> list[dict]:
    """🧰 Every tool of the shelf, in the cards' order: a card that makes a #panel of its own, and each tool a card holds (``with``).
    One tool is one #panel (its ``id``), built by its ``make`` or ``build``; the cards are only how the shelf shows them."""
    return [tool for card in _portal() for tool in (*([card] if 'make' in card or 'build' in card else []), *card.get('with', ()))]


def about(root: Path | None = None) -> dict:
    """🐦 Who made the site, for every page's foot (scripts/project_pages.py ``tools_site``; PySaiyanWeBoo's foot card): the 👋 of
    docs/site.md and docs/intro.ja.md as its message in 🌐's two page languages, and 🐦 ``about``'s links."""
    base = Path(__file__).resolve().parents[1] if root is None else root
    data = manuscript(base)['about']
    if not isinstance(data, dict) or set(data) != {'label', 'links'}:
        raise ValueError(f'{MANUSCRIPT}: 🐦 about holds label and links')
    text = {lang: ' '.join((manuscript(base)['intro'] if source == MANUSCRIPT else _markdown_source(base, source)).partition('\n')[2].split())
            for lang, source in (('ja', 'docs/intro.ja.md'), ('en', MANUSCRIPT))}
    return {'emoji': '🐦', 'label': data['label'], 'text': text, 'links': [dict(row) for row in data['links']]}


# ── data ────────────────────────────────────────────────────────────────────────────────────────────────────────────

# 👁️ display mode -> the notation it draws (modern and github-like differ in colour only).
MODES = {'modern': 'web', 'xml-like': 'xml', 'json': 'json', 'markdown': 'markdown', 'github-like': 'web'}

NOTATION_CLASS = {'web': '', 'xml': 'notation-root xml-renderer', 'json': 'notation-root json-renderer', 'markdown': 'notation-root markdown-renderer'}


def project_catalog(catalog: dict, curated: list, samples=frozenset()) -> list[dict]:
    """The projects to show: every public, non-archived repository of ``api/repos.json``, with the manuscript's curation
    (``manuscript()["projects"]``, which ``projects.json`` publishes).

    The catalog owns name and URL; curation only adds a description and topics, and entries for repositories that are
    not in the catalog are ignored. Curated repositories come first, in the manuscript's order (related ones side by side);
    the rest follow in the catalog's order. ``samples`` (lower-case names) are the repositories whose 🎥 moving sample of
    their Pages was recorded for this build (``media/pages/<name>.gif``, project_pages.py --record-samples)."""
    if not isinstance(catalog.get('repos'), list):
        raise ValueError('Invalid repository catalog')
    overrides = {}
    for project in curated:
        unknown = set(project) - {'name', 'desc', 'topics', 'emoji'}
        if unknown:
            raise ValueError(f"Unsupported project curation fields: {', '.join(sorted(unknown))}")
        if project['name'] in overrides:
            raise ValueError(f"Duplicate project curation: {project['name']}")
        overrides[project['name']] = project
    projects = []
    for repo in catalog['repos']:
        if repo.get('archived') is True:
            continue
        project = overrides.get(repo['name'], {})
        projects.append({
            'name': repo['name'],
            'desc': project.get('desc') or repo.get('description') or repo.get('readmeSummary') or 'Explore the source and README on GitHub.',
            'url': repo['url'],
            'topics': list(dict.fromkeys([*(project.get('topics') or []), *(repo.get('topics') or [])])),
            'archived': False,
            **({'emoji': project['emoji']} if project.get('emoji') else {}),
            **({'pages': repo['pages']} if repo.get('pages') else {}),                     # 🌐 the repository's own Pages
            **({'sample': f"./media/pages/{repo['name'].lower()}.gif"} if repo.get('pages') and repo['name'].lower() in samples else {}),
        })
    rank = {project['name']: index for index, project in enumerate(curated)}
    projects.sort(key=lambda project: rank.get(project['name'], len(rank)))
    return projects


# ── notations: the same data as cards (web), XML-like, JSON and Markdown ────────────────────────────────────────────
# Everything a reader sees in a notation is written here. The page script only shows one of them and removes the
# projects a search hides.

def _e(text) -> str:
    return html.escape(str(text), quote=False)


def _a(text) -> str:
    return html.escape(str(text), quote=True)


def _link(url: str, text: str | None = None) -> str:
    from ironlib import html_structure as h
    return h.tag('a', url if text is None else text,
                 attrs={'href': url, 'target': '_blank', 'rel': 'noopener noreferrer'})


def _xml(indent: int, *parts: str, empty: bool = False) -> str:
    from ironlib import html_structure as h
    return h.tag('div', h.trusted_html(''.join(parts)),
                 attrs={'class': 'xml-line', 'style': f'--indent: {indent}', 'data-empty': empty})


def _tag(text: str) -> str:
    """One XML-like tag."""
    return '<span class="xml-tag">' + _e(text) + '</span>'


def _json_scalar(value) -> str:
    if isinstance(value, str):
        if re.match(r'https?://', value):
            return '"' + _link(value) + '"'
        return f'<span class="json-string">{_e(json.dumps(value, ensure_ascii=False))}</span>'
    return f'<span class="json-number">{_e(json.dumps(value))}</span>'


def _japanese(text: str) -> bool:
    """🈳 Kana or kanji anywhere in ``text``: a source record written in Japanese gets lang="ja"."""
    return re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', text) is not None


def json_lines(value, indent: int = 0, key: str | None = None, comma: str = '') -> str:
    """``value`` as indented JSON lines (what ``JSON.stringify(value, null, 2)`` would print, with links for URLs).

    ``comma`` is the HTML after the value: ``_COMMA`` between siblings, nothing after the last."""
    head = f'<div class="json-line" style="--indent: {indent}">' + (f'<span class="json-key">"{_e(key)}"</span>: ' if key is not None else '')
    close = lambda mark: f'<div class="json-line" style="--indent: {indent}"><span class="json-punctuation">{mark}</span>{comma}</div>'
    if isinstance(value, (list, dict)):                    # 🧺 an array's items have no key, an object's members do
        opening, closing = '{}' if isinstance(value, dict) else '[]'
        members = value.items() if isinstance(value, dict) else ((None, item) for item in value)
        return (head + f'<span class="json-punctuation">{opening}</span></div>'
                + ''.join(json_lines(item, indent + 1, name, _COMMA if at < len(value) - 1 else '') for at, (name, item) in enumerate(members))
                + close(closing))
    return head + _json_scalar(value) + comma + '</div>'


_COMMA = '<span class="json-punctuation">,</span>'


def profile_html(profile: dict, notation: str) -> str:
    from pswlib import page as psw_page
    if notation == 'xml':
        lines = [_xml(0, _tag('<Profile>')), _xml(1, _tag('<About>'), _e(profile['about']), _tag('</About>')), _xml(1, _tag('<Skills>'))]
        for group in profile['skills']:
            lines.append(_xml(2, _tag(f'<SkillGroup category="{group["category"]}">')))
            lines += [_xml(3, _tag(f'<Skill name="{item["name"]}" level="{item["level"]}" />')) for item in group['items']]
            lines.append(_xml(2, _tag('</SkillGroup>')))
        lines += [_xml(1, _tag('</Skills>')), _xml(1, _tag('<Career>'))]
        for entry in profile['career']:
            lines += [_xml(2, _tag(f'<Entry year="{entry["year"]}">')), _xml(3, _tag('<Title>'), _e(entry['title']), _tag('</Title>')),
                      _xml(3, _tag('<Description>'), _e(entry['desc']), _tag('</Description>')), _xml(2, _tag('</Entry>'))]
        return ''.join(lines + [_xml(1, _tag('</Career>')), _xml(0, _tag('</Profile>'))])
    if notation == 'json':
        return json_lines(profile)
    if notation == 'markdown':
        out = ['<h3 class="md-heading">### About</h3>', f'<p class="about-text">{_e(profile["about"])}</p>', '<h3 class="md-heading">### Skills</h3>']
        for group in profile['skills']:
            out.append(f'<h4 class="md-heading">#### {_e(group["category"])}</h4><ul class="md-list">'
                       + ''.join(f'<li>{_e(item["name"])} — {_e(item["level"])}%</li>' for item in group['items']) + '</ul>')
        return ''.join(out) + '<h3 class="md-heading">### Career</h3><ul class="md-list">' + ''.join(
            f'<li><strong>{_e(entry["year"])} — {_e(entry["title"])}</strong>: {_e(entry["desc"])}</li>' for entry in profile['career']) + '</ul>'
    import pysaiyanweboo as ui
    skills = ''.join(
        f'<div class="skill-group"><h3 class="skill-category">{_e(group["category"])}</h3>' + ''.join(
            f'<div class="skill-row"><span class="skill-label">{_e(item["name"])}</span><div class="skill-bar-track">'
            f'<div class="skill-bar-fill" style="--level:{int(item["level"])}%"></div></div></div>' for item in group['items']) + '</div>'
        for group in profile['skills'])
    career = '<ol class="timeline">' + ''.join(
        f'<li class="timeline-item">{_year_time(entry["year"])}<div class="tl-body"><strong>{_e(entry["title"])}</strong>'
        f'<p>{_e(entry["desc"])}</p></div></li>' for entry in profile['career']) + '</ol>'
    return psw_page.tabs_html((('About', f'<p class="about-text">{_e(profile["about"])}</p>'), ('Skills', skills), ('Career', career)), id='profile')


def project_card_labels(written: dict, projects: list[dict]) -> dict[str, str]:
    """Presentation-only names from TOON; never rewrite the public catalogue."""
    rows = written.get('project_labels', [])
    if not isinstance(rows, list):
        raise ValueError('project_labels must be a table of name and label')
    labels = {}
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {'name', 'label'}
                or not all(isinstance(row[k], str) and row[k].strip() == row[k] and row[k]
                           for k in ('name', 'label'))
                or row['name'] in labels):
            raise ValueError('invalid or duplicate project card label')
        labels[row['name']] = row['label']
    shown = [labels.get(project['name'], project['name']) for project in projects]
    if len(set(shown)) != len(shown):
        raise ValueError('duplicate visible project card label')
    return labels


def views_html(profile: dict) -> str:
    """The profile in every notation, as inert ``<template>`` elements the page script mounts (``tpl-profile-<notation>``)."""
    from ironlib import html_structure as h
    return ''.join(h.tag('template', h.trusted_html(profile_html(profile, notation)),
                         attrs={'id': f'tpl-profile-{notation}', 'data-class': NOTATION_CLASS[notation]}) + '\n'
                   for notation in dict.fromkeys(MODES.values()))


def _rich_markdown():
    """tools/rich_markdown.py, the one instance per process the scripts share (cli_support, #622)."""
    from scripts.cli_support import rich_markdown
    return rich_markdown


def _markdown_source(root: Path, relative: str) -> str:
    """Read a reviewed repository Markdown file (``docs/site.md#<page>``: that page of it), never visitor-supplied HTML."""
    path = (root / relative.partition('#')[0]).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file() or path.suffix.lower() != '.md':
        raise ValueError('Markdown source must be an existing repository .md file')
    return _rich_markdown().read(relative, root)


MANUSCRIPT = 'docs/site.md'
FRONT_DATA = 'docs/front-profile-projects.toon'
FRONT_SCHEMA = 'portfolio-front/1'


def structured(kind: str, name: str, url: str, description: str) -> str:
    """🪞 A page's schema.org description as a JSON-LD block (data, not a script that runs): what it is, its name and address."""
    from pswlib import shared as _psw_shared
    data = {'@context': 'https://schema.org', '@type': kind, 'name': name, 'url': url, 'description': description, 'inLanguage': 'ja'}
    return '<script type="application/ld+json">' + _psw_shared.script_json(data) + '</script>'


def _sections(text: str) -> list[str]:
    """The ``## `` sections of a Markdown manuscript, outside code fences, each with its heading line."""
    return [part for part in _rich_markdown().heading_sections(text) if part.strip()]


def manuscript(root: Path | None = None) -> dict:
    """📝 The front page's manuscript (``docs/site.md``): its first ``##`` section is the intro; each later ``##`` section is prose
    and one ``toon`` block whose top-level keys are page data (``profile``: the Profile section; ``projects``: the curation of
    the Projects cards), or the explicit paired references to the reviewed native profile/project source. Returns ``{'intro': str, **data}``; a key written twice, a data section without exactly one TOON
    block, or invalid TOON is an error."""
    base = Path(__file__).resolve().parents[1] if root is None else Path(root)
    intro, *rest = _sections(_markdown_source(base, MANUSCRIPT))
    rest = [section for section in rest if not _rich_markdown().HELP_HEADING.match(section)]   # ❓ 💡 🧰 Tools 🏠's own help
    data = {'intro': intro}
    for section in rest:
        heading = section.partition('\n')[0]
        value = _rich_markdown().toon_block(section, f'{MANUSCRIPT}: {heading} holds exactly one toon block')   # 📜 Ironmate's parse_toon
        if not isinstance(value, dict) or not value or set(value) & set(data):
            raise ValueError(f'{MANUSCRIPT}: {heading} names new page data as TOON keys')
        data |= value
    # The repository's two front data sections have one native authoritative source.
    # An explicit legacy inline manuscript remains a valid standalone input, never a fallback
    # when either declared source reference is present.
    referenced = {'profile_source', 'projects_source'} & data.keys()
    if referenced:
        if (referenced != {'profile_source', 'projects_source'}
                or data['profile_source'] != FRONT_DATA or data['projects_source'] != FRONT_DATA
                or {'profile', 'projects'} & data.keys()):
            raise ValueError(f'{MANUSCRIPT}: profile and projects must use the one reviewed native source')
        target = base.resolve() / FRONT_DATA
        if not target.is_file() or target.resolve() != target:
            raise ValueError(f'{FRONT_DATA}: expected a regular reviewed source')
        rich = _rich_markdown()
        native = rich._toon().parse_toon(rich.manuscript_source(FRONT_DATA, base))
        if not isinstance(native, dict) or set(native) != {'schema', 'profile', 'projects'} or native['schema'] != FRONT_SCHEMA:
            raise ValueError(f'{FRONT_DATA}: expected {FRONT_SCHEMA}')
        data = {key.removesuffix('_source') if key in referenced else key:
                native[key.removesuffix('_source')] if key in referenced else value for key, value in data.items()}
    profile = data.get('profile')
    text = lambda value: isinstance(value, str) and bool(value)
    if not isinstance(profile, dict) or set(profile) != {'name', 'headline', 'about', 'motto', 'links', 'skills', 'career', 'currentFocus'} \
            or not all(text(profile[key]) for key in ('name', 'headline', 'about', 'motto')) \
            or not isinstance(profile['links'], dict) or not profile['links'] \
            or not all(text(key) and text(value) for key, value in profile['links'].items()) \
            or not isinstance(profile['skills'], list) or not all(
                isinstance(group, dict) and set(group) == {'category', 'items'} and text(group['category'])
                and isinstance(group['items'], list) and all(
                    isinstance(item, dict) and set(item) == {'name', 'level'} and text(item['name'])
                    and isinstance(item['level'], int) and not isinstance(item['level'], bool) and 0 <= item['level'] <= 100
                    for item in group['items']) for group in profile['skills']) \
            or not isinstance(profile['career'], list) or not all(
                isinstance(entry, dict) and set(entry) == {'year', 'title', 'desc'}
                and all(text(entry[key]) for key in ('year', 'title', 'desc')) for entry in profile['career']) \
            or not isinstance(profile['currentFocus'], list) or not all(text(line) for line in profile['currentFocus']):
        raise ValueError(f'{MANUSCRIPT}: profile is name, headline, about, motto, links, skills, career, currentFocus')
    projects = data.get('projects')
    def topics(value):
        return (isinstance(value, list) and all(isinstance(topic, str) and topic.split() == [topic] for topic in value)
                if referenced else isinstance(value, str))

    if not isinstance(projects, list) or not all(
            isinstance(row, dict) and isinstance(row.get('name'), str) and row['name'] and all(
                topics(value) if key == 'topics' else isinstance(value, str) for key, value in row.items()) for row in projects):
        raise ValueError(f'{FRONT_DATA if referenced else MANUSCRIPT}: invalid projects record')
    return data if referenced else data | {'projects': [{**row, 'topics': row['topics'].split()} if 'topics' in row else row for row in projects]}


def _portal() -> list[dict]:
    """🧰 The cards, read from the manuscript on first use (importing this module reads no manuscript); a test may set ``PORTAL``."""
    if 'PORTAL' not in globals():
        globals()['PORTAL'] = [_card(card) for card in _shelf(manuscript())]
    return globals()['PORTAL']


def __getattr__(name):
    """``front_page.PORTAL``: the cards, built by ``_portal`` the first time they are asked for."""
    if name == 'PORTAL':
        return _portal()
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


def public_json(root: Path | None = None) -> dict[str, str]:
    """📤 The public JSON written from the manuscript, exactly as committed (``project_pages.py --refresh-content`` writes it)."""
    data = manuscript(root)
    return {name: json.dumps(data[key], indent=2, ensure_ascii=False) + '\n'
            for name, key in (('profile.json', 'profile'), ('projects.json', 'projects'))}


def markdown_fragment(root: Path, relative: str) -> str:
    return _rich_markdown().render_fragment(_markdown_source(root, relative))


def table_bars(fragment: str) -> str:
    """📊 A table column whose every cell is a number gets a bar per row, as long as the number against the column's largest (the
    👩‍💻 Skills bars' rules, no script). The .md stays an ordinary table: the picture is made from it at build time."""
    number = re.compile(r'\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?')
    value = lambda cell: float(cell.strip().replace(',', ''))
    # a plain cell, or one that only has the text-align a column's alignment colon gave it (table_alignment): both keep their alignment
    cell_of = re.compile(r'<td((?: style="text-align:(?:left|right|center)")?)>(.*?)</td>', re.S)

    def draw(body: re.Match) -> str:
        rows = [cell_of.findall(row) for row in re.findall(r'<tr>(.*?)</tr>', body[2], re.S)]
        if not rows or len(re.findall(r'<td[ >]', body[2])) != sum(map(len, rows)) or len({len(row) for row in rows}) != 1:
            return body[0]
        tops = {at: max(value(row[at][1]) for row in rows) for at in range(len(rows[0])) if all(number.fullmatch(row[at][1].strip()) for row in rows)}
        if not any(tops.values()):
            return body[0]
        bar = lambda at, align, cell: (f'<td class="document-number"{align}>{cell}<span class="skill-bar-track" aria-hidden="true"><span class="skill-bar-fill" '
                                       f'style="--level:{value(cell) / tops[at] * 100 if tops[at] else 0:.0f}%"></span></span></td>')
        return body[1] + '\n' + ''.join('<tr>' + ''.join(bar(at, align, cell) if at in tops else f'<td{align}>{cell}</td>' for at, (align, cell) in enumerate(row))
                                        + '</tr>\n' for row in rows) + body[3]
    return re.sub(r'(<tbody>)(.*?)(</tbody>)', draw, fragment, flags=re.S)


def documents_html(root: Path, documents) -> str:
    """📄 The reviewed .md files the 🗺️ layout lists (``document``: ``id``, ``title``, ``source``, optional ``note``), each one a section
    of this page at ``#id`` (so 🗒️ lists it), turned into HTML at build time. A new document is a new row there, not a new page.
    📊 A table's number columns are drawn as bars (``table_bars``)."""
    if not isinstance(documents, list) or len(documents) > 8:
        raise ValueError('documents lists up to 8 {id, title, source, note}')
    seen, parts = set(), []
    for entry in documents:
        if not isinstance(entry, dict) or set(entry) - {'id', 'title', 'source', 'note'} or not all(
                isinstance(entry.get(key), str) and entry[key].strip() for key in ('id', 'title', 'source', *(('note',) if 'note' in entry else ()))):
            raise ValueError('a document has id, title, source and an optional note')
        if not re.fullmatch(r'[a-z][a-z0-9-]{0,31}', entry['id']) or entry['id'] in seen:
            raise ValueError('a document id is a unique lowercase token')
        seen.add(entry['id'])
        note_lang = ' lang="ja"' if 'note' in entry and _japanese(entry['note']) else ''
        note = f'      <p class="section-sub"{note_lang}>{_e(entry["note"])}</p>\n' if 'note' in entry else ''
        article_html = table_bars(markdown_fragment(root, entry['source']))
        if _japanese(article_html):
            article_html = f'<div lang="ja">{article_html}</div>'
        parts.append(f'    <section id="{entry["id"]}" class="container document" aria-label="{_a(entry["title"])}">\n      <h2>{_e(entry["title"])}</h2>\n{note}'
                     f'      <article class="document-markdown">{article_html}</article>\n    </section>\n\n')
    return ''.join(parts)


def site_layout(root: Path) -> tuple[str, list]:
    """🗺️ The front page's order, read from its manuscript (docs/site.md, 🗺️ Page: ``view`` and ``layout``): each built-in
    section once (its heading and line under it, ``title``/``title_ja``, ``note``/``note_ja``; ``intro`` only if 👋 should stand on
    the page too, beside 🐦 ``about``), and up to eight reviewed Markdown documents (a row with ``source``). Placement and words
    only: no actions or expressions."""
    data = manuscript(root)
    mode, layout = data.get('view'), data.get('layout')
    if mode not in MODES:
        raise ValueError(f'{MANUSCRIPT}: 🗺️ view is one of {", ".join(MODES)}')
    required = {'profile', 'projects', 'tools'}
    keys = {'id', 'title', 'title_ja', 'note', 'note_ja', 'source'}
    if not isinstance(layout, list) or not all(isinstance(row, dict) and set(row) == keys and all(
            isinstance(row[key], str) for key in keys) for row in layout):
        raise ValueError(f'{MANUSCRIPT}: 🗺️ layout rows are {", ".join(sorted(keys))}')
    ids = [row['id'] for row in layout]
    documents = [row for row in layout if row['source']]
    if len(set(ids)) != len(ids) or {row['id'] for row in layout if not row['source']} - {'intro'} != required or len(documents) > 8:
        raise ValueError(f'{MANUSCRIPT}: 🗺️ layout places each built-in section once and up to eight documents')
    entries = []
    for row in layout:
        if row['source']:
            entries.append(('document', {'id': row['id'], 'title': row['title'], 'source': row['source'],
                                         **({'note': row['note']} if row['note'] else {})}))
        elif row['id'] != 'intro' and not row['title']:
            raise ValueError(f"{MANUSCRIPT}: 🗺️ {row['id']} has a title")
        else:
            entries.append(('section', {key: row[key] for key in ('id', 'title', 'title_ja', 'note', 'note_ja')}))
    return mode, entries


def heading(entry) -> str:
    """🗺️ A built-in section's heading in 🌐's two page languages (``title_ja`` only when the Japanese differs)."""
    return ui_text(entry['title'], entry['title_ja'] or entry['title'])


def note(entry) -> str:
    return ui_text(entry['note'], entry['note_ja'] or entry['note']) if entry['note'] else ''


def rows(ui) -> str:
    """⚙️ What this page asks the site's header for (PySaiyanWeBoo ``chrome_rows_script``; the header places it on its own): 🎛️ the
    notation the profile is shown in, beside 🌐 and 🎨, its name in 🌐's languages."""
    from pswlib import chrome as psw_chrome
    names = ('Modern', 'XML-like', 'JSON', 'Markdown', 'GitHub-like')
    return psw_chrome.chrome_rows_script({
        'settings': [{'label': '🎛️ Display mode', 'key': 'mode', 'options': [{'label': label, 'value': mode} for mode, label in zip(MODES, names)]}],
        'words': {'表示形式': ['Display mode', "Mode d'affichage", 'Modo de visualización', 'Modo de exibição', 'وضع العرض', '显示模式',
                              'Режим отображения', 'Mode tampilan', 'Anzeigemodus', 'Hali ya kuonyesha']}})


def document(root: Path | None = None, ui=None, samples=frozenset(), guide_demos=()) -> str:
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import theme as psw_theme
    import ascii_artist as aa
    from pswlib import render_market as market

    root = Path(__file__).resolve().parents[1] if root is None else Path(root)
    if ui is None:
        import pysaiyanweboo as ui
    read = lambda name: json.loads((root / name).read_text(encoding='utf-8'))
    data = manuscript(root)
    profile, projects = data['profile'], project_catalog(read('api/repos.json'), data['projects'], samples)
    labels = project_card_labels(data, projects)
    mode, layout = site_layout(root)
    palettes = ''.join(psw_theme.theme_css(name, tokens) for name, tokens in psw_theme.theme_palettes().items())
    data = f'<script type="application/json" id="page-data">{_psw_shared.script_json({"modes": MODES, "defaultViewMode": mode})}</script>\n'
    script = _psw_shared.module_script('\n'.join((psw_sources.js_source('collection.js'), SCRIPT)))
    data += f'<script type="application/json" id="projects-data">{_psw_shared.script_json([{**p, "label": labels.get(p["name"], p["name"])} for p in projects])}</script>\n'
    github = ('      <p class="more">More on <a href="https://github.com/myon-bioinformatics" target="_blank" '
              'rel="noopener noreferrer">GitHub</a></p>\n')
    sections = {'intro': lambda entry: intro_section_html(root), 'profile': lambda entry: profile_section_html(views_html(profile), entry),
                'projects': lambda entry: shelf_section_html(ui, 'projects', entry, project_consoles(projects, guide_demos, labels),
                                                               repository_details(projects, guide_demos) + github, before=project_filters(projects)),
                'tools': lambda entry: shelf_section_html(ui, 'tools', entry, tool_consoles(samples))}
    content = ''.join(sections[entry['id']](entry) if kind == 'section' else documents_html(root, [entry]) for kind, entry in layout)
    style = ('\n' + palettes + '\n' + psw_sources.css_source('carousel.css') + '\n' + market.fragment_css(content, ascii_artist=aa)   # 🗂️ its tabs rules too
             + _rich_markdown().studio_css(content) + '\n' + STYLE + '\n  ')
    return ''.join((
        '<!doctype html>\n<html lang="en">\n',
        head_html(style, description=profile["headline"]),
        '<body data-ui-theme="modern">\n',
        header_html(),
        '  <main>\n',
        content,
        '  </main>\n\n',
        data + rows(ui),
        '  ', script, '\n</body>\n</html>\n\n',
    ))


def head_html(style, *, description: str) -> str:
    return f'''<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>myon-bioinformatics — Portfolio</title>
  <meta name="description" content="{_a(description)}">
  <meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
  <meta name="theme-color" content="#0b0b0c" media="(prefers-color-scheme: dark)">
  <meta property="og:title" content="myon-bioinformatics — Portfolio">
  <meta property="og:description" content="{_a(description)}">
  <link rel="canonical" href="{_a(_site_url)}">
  <meta property="og:url" content="{_a(_site_url)}">
  <meta property="og:image" content="{_a(_site_url + 'assets/brand/myon-profile-icon.png')}">
  <meta name="twitter:card" content="summary">
  {structured('WebSite', 'myon-bioinformatics — Portfolio', _site_url, description)}
  <link rel="icon" href="./favicon.ico" sizes="16x16 32x32 48x48">
  <link rel="icon" type="image/png" sizes="32x32" href="./assets/brand/favicon-32x32.png">
  <link rel="icon" type="image/png" sizes="16x16" href="./assets/brand/favicon-16x16.png">
  <!-- 📱 Home screen / shortcut: label, icon and destination (tests/test_site.py checks them against manifest.webmanifest) -->
  <link rel="manifest" href="./manifest.webmanifest">
  <link rel="apple-touch-icon" sizes="170x170" href="./assets/brand/myon-profile-icon.png">
  <meta name="apple-mobile-web-app-title" content="🧬 myon">
  <meta name="application-name" content="🧬 myon">
  <link rel="stylesheet" href="./tools/vendor/pswb/css/core.css">
  <style>{style}</style>
</head>
'''


def header_html() -> str:
    return '''  <header class="site-header">
    <div class="container">
      <h1><img decoding="async" class="brand-icon" src="./assets/brand/myon-profile-icon.png" alt="" width="40" height="40">myon-bioinformatics</h1>
    </div>
  </header>

'''


def ui_text(en: str, ja: str) -> str:
    """Portfolio wording for the existing PSWB locale switch; other locales fall back to English."""
    return f'<span data-texts="{_a(json.dumps({"en": en, "ja": ja}, ensure_ascii=False))}">{_e(en)}</span>'


def intro_section_html(root: Path | None = None) -> str:
    base = Path(__file__).resolve().parents[1] if root is None else root
    titles, versions = {}, []
    for lang, source in (("en", MANUSCRIPT), ("ja", "docs/intro.ja.md")):
        first, _, body = (manuscript(base)['intro'] if source == MANUSCRIPT else _markdown_source(base, source)).partition('\n')
        if not first.startswith('## ') or not first[3:].strip():
            raise ValueError(f'Intro must start with a level-two title: {source}')
        titles[lang] = first[3:].strip()
        hidden = ' hidden' if lang == 'ja' else ''
        fragment = _rich_markdown().render_fragment(body.lstrip('\n')).strip()
        versions.append(f'<div lang="{lang}" data-portfolio-intro="{lang}"{hidden}>{fragment}</div>')
    # One heading means the shared TOC has one destination in either language.
    title = ui_text(titles["en"], titles["ja"])
    content = ''.join(versions)
    return f'    <section id="intro" class="container intro">\n      <h2 id="intro-title">{title}</h2>\n      {content}\n    </section>\n\n'


def profile_section_html(view, entry) -> str:
    return f'''    <section id="profile" class="container">
      <h2>{heading(entry)}</h2>
      <div id="profile-render-root"></div>
{view}
    </section>

'''


def project_consoles(projects, demos=(), labels=None) -> list[dict]:
    """🚀 One 🎮 console per repository: its name (or its short one from ``project_labels``; full names and topics are in repository_details), its own emoji (📦 Projects ``emoji``), its first recorded GIF demo or else the recorded sample of its Pages on
    the screen, and a link to its Pages (else GitHub): the long screens are there."""
    first = {}
    for row in demos:
        first.setdefault(row['repository'], f"./{row['file']}")
    labels = labels or {}
    return [{'title': labels.get(p['name'], p['name']), 'href': p.get('pages') or p['url'],
             **({'src': first.get(p['name']) or p['sample']} if first.get(p['name']) or p.get('sample') else {}),
             **({'emoji': p['emoji']} if p.get('emoji') else {})} for p in projects]


def tool_consoles(samples=frozenset()) -> list[dict]:
    """🧰 One 🎮 console per subproject card: its own emoji and name, first entry link, and recorded card sample.
    Held views and internal routes remain reachable within the subproject rather than repeating on the shelf."""
    out = []
    for card in _portal():
        emoji, _, name = card['title'].partition(' ')
        out.append({'title': name, 'href': card['links'][0][1], 'emoji': emoji,
                    **({'src': f"./media/pages/tools/{card['id']}.gif"} if f"tools/{card['id']}" in samples else {})})
    return out


def project_filters(projects):
    """Compact native disclosure; PSWB collection.js owns the actual query/facet predicate."""
    # 🌐 The page script's words, in one place: it reads them from data-words in the language picked ({shown}, {total}: counts).
    words = {'en': {'all': 'All', 'search': 'Name, description or topic', 'count': 'Showing {shown} of {total} projects',
             'none': 'No repositories match this search or topic.', 'clear': 'Clear filters'},
             'ja': {'all': 'すべて', 'search': '名前・説明・トピック', 'count': '表示 {shown} / {total}',
             'none': '検索・トピックに合うリポジトリはありません。', 'clear': '絞り込みを解除'}}
    options = ''.join(f'<option value="{_a(topic)}">{_e(topic)}</option>'
                      for topic in sorted({topic for p in projects for topic in p['topics']}))
    return (f'<details id="project-filters" data-words="{_a(json.dumps(words, ensure_ascii=False))}"><summary>'
            + ui_text('Search / filter', '検索・絞り込み') + '</summary>'
            '<label for="project-search-input">' + ui_text('Search repositories', 'リポジトリ検索') + '</label>'
            f'<input type="search" class="ui-input" id="project-search-input" autocomplete="off" enterkeyhint="search" placeholder="{_a(words["en"]["search"])}">'
            '<label for="project-topic-filter">' + ui_text('Topic', 'トピック') + '</label>'
            f'<select class="ui-input" id="project-topic-filter"><option value="">{_e(words["en"]["all"])}</option>'
            + options + '</select></details><output id="projects-count" aria-live="polite"></output>'
            # 🈳 0 matches: say so, and offer to clear the search and the topic (#834)
            '<p id="projects-empty" hidden>' + ui_text(words['en']['none'], words['ja']['none'])
            + ' <button type="button" class="ui-button" id="projects-clear">'
            + ui_text(words['en']['clear'], words['ja']['clear']) + '</button></p>')


def repository_details(projects, demos):
    """Keep the original repository facts and GIF destinations in disclosures, not a second card shelf."""
    from ironlib import html_structure as h
    by_name = {p['name']: p for p in projects}
    # Repository descriptions and evidence captions are verbatim source records,
    # not interface labels. Identify their original language as for documents_html.
    def source_attrs(text):
        return {'lang': 'ja'} if _japanese(text) else {}

    rows = ''.join(h.tag('li', h.trusted_html(_link(p['url'], p['name'])),
                        h.tag('p', p['desc'], attrs=source_attrs(p['desc'])),
                        h.tag('small', ' · '.join(p['topics']))) for p in projects)
    gifs, numbers = [], {}
    for row in demos:
        name = row['repository']
        if name not in by_name or not by_name[name].get('pages'):
            continue
        numbers[name] = numbers.get(name, 0) + 1
        # The link also becomes a shared chrome navigation label; keep its name
        # short and language-neutral, without discarding the original caption.
        gifs.append(h.tag('li', h.tag('a', f"{name} · GIF {numbers[name]}",
                                      attrs={'href': './' + row['file']}),
                          h.tag('p', row['label'], attrs=source_attrs(row['label']))))
    gifs = ''.join(gifs)
    return ('<details id="repository-details"><summary>' + ui_text('Repository details', 'リポジトリ詳細') +
            '</summary><ul>' + rows + '</ul></details>'
            '<details id="guide-demos"><summary>' + ui_text('GIF demos', 'GIF デモ') + '</summary><ul>' + gifs + '</ul></details>'
            '<p id="weekly">' + _link('https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/docs/weekly-view.md',
                                       '週次差分') + '</p>')


def shelf_section_html(ui, key, entry, consoles, more='', *, before='') -> str:
    """🎮 A page of the front page: its heading, the line under it and one row of consoles swiped sideways."""
    from pswlib import controls as psw_controls
    line = f'      <p class="section-sub">{note(entry)}</p>\n' if entry['note'] else ''
    shelf = psw_controls.carousel_html(consoles, label=entry['title'], shelf=True, id=f'{key}-shelf')
    return (f'    <section id="{key}" class="container">\n      <h2>{heading(entry)}</h2>\n{line}{before}      {shelf}\n{more}'
            '    </section>\n\n')


STYLE = '''#projects-shelf li[hidden]{display:none}
#project-filters label{display:block}
#project-filters :is(input,select){display:block;width:100%;max-width:28rem;min-width:0;box-sizing:border-box}
#projects-empty[hidden]{display:none}
#projects-empty{margin:.25rem 0}
#projects details{overflow-wrap:anywhere}
#projects details summary{cursor:pointer}
:root {
  --fg:#0b0b0c;
  --bg:#ffffff;
  --muted:#444;
  --border:#e5e7eb;
  --syntax-xml:#087ea4;
  --syntax-json-punctuation:#8250df;
  --syntax-json-key:#0550ae;
  --syntax-json-string:#116329;
  --syntax-json-number:#953800;
  --syntax-markdown-marker:#8250df;
  --syntax-markdown-link:#0969da;
  --terminal-bg:#0d1117;
  --terminal-panel:#101820;
  --terminal-fg:#d1f7c4;
  --terminal-muted:#8b949e;
  --terminal-border:#58a6ff;
  --terminal-accent:#7ee787;
}
@media (prefers-color-scheme: dark) {
  :root {
    --fg:#e6e6e6;
    --bg:#0b0b0c;
    --muted:#c9c9c9;
    --border:#222;
    --syntax-xml:#79c0ff;
    --syntax-json-punctuation:#d2a8ff;
    --syntax-json-key:#79c0ff;
    --syntax-json-string:#a5d6ff;
    --syntax-json-number:#ffa657;
    --syntax-markdown-marker:#d2a8ff;
    --syntax-markdown-link:#58a6ff;
  }
}
*{box-sizing:border-box} html{scrollbar-gutter:stable} body{margin:0;color:var(--fg);background:var(--bg);font:16px/1.6 var(--ui-font,Meiryo,メイリオ,sans-serif)} input,select,textarea{accent-color:var(--accent)} h1,h2,h3,h4{text-wrap:balance}
a{color:inherit}
.container{max-width:960px;margin:0 auto;padding:1.5rem}
@media not all and (max-width:960px){.ui-chrome~* .container{margin-inline-end:max(72px,(100% - 960px)/2)}}
.site-header{border-bottom:1px solid var(--border)}
.site-header .container{display:grid;grid-template-columns:minmax(0,1fr);align-items:center;gap:1rem}
.site-header h1{display:flex;align-items:center;gap:.75rem;margin:0;max-width:100%;font-size:1.25rem;overflow-wrap:anywhere}
.site-header .brand-icon{display:block;flex:none;width:40px;height:40px}
h2{margin:0 0 .75rem}
.document{scroll-margin-top:1rem}
.document-markdown{border:1px solid var(--border);border-radius:10px;padding:1rem;overflow-wrap:anywhere}
.document-markdown a{overflow-wrap:anywhere}
.document-markdown pre{overflow:auto}
.document-markdown table{border-collapse:collapse;max-width:100%;margin:0 0 16px}
.document-markdown th,.document-markdown td,.document-markdown td a{padding:4px 16px 4px 0;text-align:left;vertical-align:middle;overflow-wrap:anywhere}
.document-markdown td a{padding:0}
.document-markdown td.document-number{min-width:160px;font-variant-numeric:tabular-nums}
.document-markdown td.document-number .skill-bar-track,.document-markdown td.document-number .skill-bar-fill{display:block}

.intro{padding-top:.5rem}

#projects h2 { margin-bottom: 0.75rem; }
.section-sub {
  font-size: 0.9rem;
  color: var(--muted);
  margin-top: 0;
  margin-bottom: 0.85rem;
}
.more { margin-top: 8px; font-size: .95rem; }

/* ── Profile tabs (PySaiyanWeBoo's tabs_html: a radio and a label each, no script) ── */
#profile h2 { margin-bottom: 0.75rem; }
.ui-tabs { display: flex; flex-wrap: wrap; gap: 0 6px; margin: 0; }
.ui-tab {
  position: relative; background: none; border: 0; border-radius: 0; padding: 6px 16px; margin: 0;
  font: inherit; color: var(--muted); border-bottom: 2px solid transparent;
  transition: color .15s, border-color .15s;
}
.ui-tab:hover { color: var(--fg); }
.ui-tab-input:checked + .ui-tab { color: var(--fg); background: none; border-bottom-color: currentColor; font-weight: 600; }
.ui-tab-panel { flex: 0 0 100%; margin-top: -1px; padding-top: 1rem; border-top: 1px solid var(--border); }

/* About */
.about-text { line-height: 1.7; white-space: pre-line; }

/* Skills */
.skill-group { margin-bottom: 1.25rem; }
.skill-category { margin: 0 0 .5rem; font-size: .85rem; text-transform: uppercase; letter-spacing: .08em; color: var(--muted); }
.skill-row { display: grid; grid-template-columns: 144px 1fr; align-items: center; gap: 8px; margin-bottom: 8px; }
.skill-label { font-size: .9rem; }
.skill-bar-track {
  height: 8px; border-radius: 999px;
  background: var(--border); overflow: hidden;
}
.skill-bar-fill {
  height: 100%; border-radius: 999px;
  background: var(--fg);
  width: var(--level);
  animation: skill-grow .6s cubic-bezier(.4,0,.2,1);
}
@keyframes skill-grow { from { width: 0; } }

/* Career timeline */
.timeline { list-style: none; margin: 0; padding: 0; position: relative; }
.timeline::before {
  content: ''; position: absolute; left: 75px; top: 6px; bottom: 6px;   /* the middle of the 24px gap after the 64px year column */
  width: 2px; background: var(--border);
}
.timeline-item {
  display: grid; grid-template-columns: 64px 1fr; gap: 24px;   /* 🗓 the marker sits in this gap, not on the year's last digits (#852) */
  position: relative; margin-bottom: 1.25rem;
}
.timeline-item::before {
  content: ''; position: absolute; left: 69px; top: 5px;
  width: 10px; height: 10px; border-radius: 50%;
  background: var(--fg); border: 2px solid var(--bg);
  box-shadow: 0 0 0 2px var(--border);
}
.tl-year { font-size: .8rem; color: var(--muted); padding-top: 3px; text-align: right; }
.tl-body strong { display: block; margin-bottom: 2px; }
.tl-body p { margin: 0; color: var(--muted); font-size: .9rem; line-height: 1.5; }

/* ── Modern terminal / ASCII-inspired mode ─────────────────────────────── */
body[data-view-mode="modern"] {
  background: var(--terminal-bg);
  color: var(--terminal-fg);
}
body[data-view-mode="modern"] .site-header {
  border-color: var(--terminal-border);
  border-style: dashed;
}
body[data-view-mode="modern"] .site-header h1::before { content: "$ "; color: var(--terminal-accent); }
body[data-view-mode="modern"] .intro h2::before,
body[data-view-mode="modern"] #profile h2::before,
body[data-view-mode="modern"] #projects h2::before,
body[data-view-mode="modern"] #tools h2::before {
  content: "> ";
  color: var(--terminal-accent);
}
body[data-view-mode="modern"] #profile,
body[data-view-mode="modern"] #projects,
body[data-view-mode="modern"] #tools{
  position: relative;
  margin-top: 1rem;
  margin-bottom: 1rem;
  border: 1px solid var(--terminal-border);
  background: var(--terminal-panel);
  box-shadow: 6px 6px 0 rgba(88,166,255,.18);
}
body[data-view-mode="modern"] #profile::before,
body[data-view-mode="modern"] #projects::before,
body[data-view-mode="modern"] #tools::before{
  position: absolute;
  top: -.9rem;
  left: 1rem;
  padding: 0 .45rem;
  background: var(--terminal-bg);
  color: var(--terminal-border);
  font-size: .78rem;
}
body[data-view-mode="modern"] #profile::before { content: "+--[ profile ]--+"; }
body[data-view-mode="modern"] #projects::before { content: "+--[ projects ]--+"; }
body[data-view-mode="modern"] #tools::before { content: "+--[ tools ]--+"; }
body[data-view-mode="modern"] .ui-tab::before{ content: "[ "; color: var(--terminal-border); }
body[data-view-mode="modern"] .ui-tab::after{ content: " ]"; color: var(--terminal-border); }
body[data-view-mode="modern"] .ui-tabs { gap: 0; }
body[data-view-mode="modern"] .ui-tab-panel { border-top: 1px dashed var(--terminal-border); }
body[data-view-mode="modern"] .ui-tab {
  border-right: 1px solid var(--terminal-border);
  border-bottom: 0;
  color: var(--terminal-muted);
}
body[data-view-mode="modern"] .ui-tab-input:checked + .ui-tab {
  border-right-color: var(--terminal-border);
  color: var(--terminal-fg);
  background: rgba(126,231,135,.08);
}
body[data-view-mode="modern"] .ui-tab-input:checked + .ui-tab::before{ content: "[> "; color: var(--terminal-accent); }
body[data-view-mode="modern"] .tl-body p,
body[data-view-mode="modern"] .tl-year,
body[data-view-mode="modern"] .skill-category { color: var(--terminal-muted); }
body[data-view-mode="modern"] .skill-bar-track {
  box-sizing: border-box; height: 8px;
  border: 1px solid var(--terminal-border);
  border-radius: 0;
  background: transparent;
}
body[data-view-mode="modern"] .skill-bar-fill {
  border-radius: 0;
  background: repeating-linear-gradient(90deg, var(--terminal-accent) 0 6px, transparent 6px 8px);
}
body[data-view-mode="modern"] .timeline::before {
  background: none;
  border-left: 2px dashed var(--terminal-border);
}
body[data-view-mode="modern"] .timeline-item::before {
  border-radius: 0;
  background: var(--terminal-accent);
  border-color: var(--terminal-panel);
  box-shadow: 0 0 0 1px var(--terminal-border);
}
body[data-view-mode="modern"] a { color: inherit; }

/* ── JSON mode ───────────────────────────────────────────────────────────── */
/* Text stays in the body's Meiryo under every mode; only the XML/JSON source lines below are monospace. */
body[data-view-mode="json"] .container {
  border-left: 3px solid var(--border);
  padding-left: 1rem;
}

/* ── Markdown mode ───────────────────────────────────────────────────────── */
body[data-view-mode="markdown"] h2::before {
  content: "## ";
  color: var(--syntax-markdown-marker);
}
body[data-view-mode="markdown"] a {
  text-decoration: underline;
  text-underline-offset: 2px;
}

/* ── GitHub-like mode ────────────────────────────────────────────────────── */
body[data-view-mode="github-like"] {
  background: #f6f8fa;
  color: #24292f;
}
body[data-view-mode="github-like"] .site-header,
body[data-view-mode="github-like"] .ui-tab-panel {
  background: #ffffff;
  border-color: #d0d7de;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    scroll-behavior: auto !important;
    animation-duration: .01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: .01ms !important;
  }
}

@media(max-width:960px) {
  .container { padding: 1.25rem; }
  body[data-view-mode="json"] .container { padding-left: 1rem; }
  .site-header .container { grid-template-columns:1fr; }
  .ui-tab { padding: 10px 14px; }
  .skill-row {
    grid-template-columns: 1fr;
    gap: 8px;
  }
  .timeline::before {
    left: 12px;
    top: 8px;
    bottom: 8px;
  }
  .timeline-item {
    grid-template-columns: 1fr;
    gap: 6px;
    padding-left: 32px;
  }
  .timeline-item::before { left: 8px; }
  .tl-year {
    text-align: left;
    padding-top: 0;
    font-weight: 600;
  }
}

@media(max-width:600px) {
  .container { padding: 1rem; }
  .site-header h1 { font-size: 1.1rem; }
}

/* Projects extends the pinned PSWB components used by the tool pages. */
body[data-ui-theme="modern"] {
  --terminal-bg: var(--ui-bg);
  --terminal-panel: var(--ui-panel);
  --terminal-fg: var(--ui-fg);
  --terminal-muted: var(--ui-muted);
  --terminal-border: var(--ui-border);
  --terminal-accent: var(--ui-accent);
}
body[data-ui-theme="plain"] {
  --ui-bg: var(--bg); --ui-panel: var(--bg); --ui-fg: var(--fg);
  --ui-muted: var(--muted); --ui-border: var(--border);
}
body[data-ui-theme="github-like"] {
  --ui-bg: #f6f8fa; --ui-panel: #ffffff; --ui-fg: #24292f;
  --ui-muted: #57606a; --ui-border: #d0d7de;
}
body[data-view-mode="modern"] .section-sub { color: var(--terminal-muted); }

/* Dedicated notation renderers. Layout lives here; content still comes from the manuscript (docs/site.md). */
.notation-root {
  margin: .5rem 0 1rem;
}

.xml-renderer,
.json-renderer {
  font-family: var(--ui-font-mono, monospace);
}

.xml-renderer,
.json-renderer {
  font-size: .92rem;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.xml-line,
.json-line {
  padding-left: calc(var(--indent, 0) * 1.25rem);
  white-space: pre-wrap;
}

.xml-tag {
  color: var(--syntax-xml);
}

.xml-renderer a,
.json-renderer a {
  text-decoration: underline;
  text-underline-offset: 2px;
}

.json-line {
  color: var(--syntax-json-punctuation);
}

.json-key {
  color: var(--syntax-json-key);
  font-weight: 600;
}

.json-string {
  color: var(--syntax-json-string);
}

.json-number {
  color: var(--syntax-json-number);
}

.json-punctuation {
  color: var(--syntax-json-punctuation);
}

.json-renderer a {
  color: var(--syntax-json-string);
}

.markdown-renderer .md-heading {
  margin: 1rem 0 .4rem;
  color: var(--syntax-markdown-marker);
}

.markdown-renderer .md-heading:first-child {
  margin-top: 0;
}

.markdown-renderer .md-list {
  margin-top: .35rem;
  list-style-type: "-  ";
}

.markdown-renderer .md-list ::marker {
  color: var(--syntax-markdown-marker);
}

.markdown-renderer .md-list li,
.markdown-renderer p {
  color: var(--fg);
}

.markdown-renderer a {
  color: var(--syntax-markdown-link);
  text-decoration: underline;
  text-underline-offset: 2px;
}

@media(max-width:600px) {
  .xml-line,
  .json-line {
    padding-left: calc(var(--indent, 0) * .75rem);
  }
}

/* 🎨 A palette chosen in ⚙️ (PySaiyanWeBoo's, body[data-ui-theme=NAME]) drives this page's own colours too; Modern is this page's
   own look (body[data-ui-theme=modern] above). GitHub-like chosen as a colour is a palette like the others: left out, its light
   panels sat on the dark terminal page with text nobody could read (#834). */
body[data-ui-theme-chosen]:not([data-ui-theme-chosen="modern"]) {
  --fg: var(--ui-fg); --bg: var(--ui-bg); --muted: var(--ui-muted); --border: var(--ui-border);
  --terminal-bg: var(--ui-bg); --terminal-panel: var(--ui-panel); --terminal-fg: var(--ui-fg);
  --terminal-muted: var(--ui-muted); --terminal-border: var(--ui-accent); --terminal-accent: var(--ui-accent);
  --syntax-xml: var(--ui-accent); --syntax-json-punctuation: var(--ui-muted); --syntax-json-key: var(--ui-accent);
  --syntax-json-string: var(--ui-fg); --syntax-json-number: var(--ui-danger);
  --syntax-markdown-marker: var(--ui-accent); --syntax-markdown-link: var(--ui-accent);
}'''

SCRIPT = '''// The page script. What each notation of the profile looks like is decided in Python (scripts/front_page.py) and arrives as
// <template> elements; this script shows the one ⚙️ 🎛️ picks. Native console links remain independent of the optional filters.
import { pageTheme } from './tools/vendor/pswb/js/ui.js';

const DEFAULT_VIEW_MODE = 'modern';
const VIEW_MODE_KEY = 'site:view-mode';
const VIEW_MODE_BASE_KEY = 'site:view-mode-base';
const PAGE = JSON.parse(document.getElementById('page-data').textContent);
const configuredViewMode = normalizeViewMode(PAGE.defaultViewMode);

function normalizeViewMode(mode) {
  return Object.hasOwn(PAGE.modes, mode) ? mode : DEFAULT_VIEW_MODE;
}

function readStored(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}

function store(key, value) {
  try {
    if (value) localStorage.setItem(key, value); else localStorage.removeItem(key);
  } catch {
    // ignore storage failures
  }
}

// The profile in a notation, from its Python-built template.
function mount(root, notation) {
  const template = document.getElementById(`tpl-profile-${notation}`);
  root.replaceChildren(template.content.cloneNode(true));
  root.className = template.dataset.class;
  root.dataset.renderer = notation;
}

function applyViewMode(mode) {
  const normalized = normalizeViewMode(mode);
  document.body.dataset.viewMode = normalized;
  // 🎨 is ⚙️'s (PySaiyanWeBoo's bindTheme: one choice for every page of the site, so tools/ has it too); "this page's own" is the
  // display mode's look, which PySaiyanWeBoo's pageTheme tells it.
  pageTheme(normalized === 'modern' || normalized === 'github-like' ? normalized : 'plain');
  const choice = document.querySelector('[data-chrome-choice="mode"]');   // ⚙️ 🎛️ says the mode in effect
  if (choice && choice.value !== normalized) choice.value = normalized;
  const root = document.getElementById('profile-render-root');
  const notation = PAGE.modes[normalized];
  if (root.dataset.renderer !== notation) mount(root, notation);
}

function bindRepositoryFilters() {
  const projects = JSON.parse(document.getElementById('projects-data').textContent);
  const rows = [...document.querySelectorAll('#projects-shelf .ui-shelf-row > li')];
  const search = document.getElementById('project-search-input'), topic = document.getElementById('project-topic-filter');
  const count = document.getElementById('projects-count');
  const empty = document.getElementById('projects-empty'), clear = document.getElementById('projects-clear');
  const words = JSON.parse(document.getElementById('project-filters').dataset.words);   // Python's project_filters() owns the words
  rows.forEach((row, i) => { row.dataset.project = projects[i].name; });
  const update = event => {
    const shown = new Set(pswbCollections.filterItems(projects, {
      query: search.value, text: p => [p.name, p.label, p.desc, ...p.topics],
      facets: topic.value ? {topic: topic.value} : {}, facetValues: {topic: p => p.topics}
    }).map(p => p.name));
    rows.forEach(row => { row.hidden = !shown.has(row.dataset.project); });
    // ⏮ a new answer starts at its first card: clearing a topic used to stay scrolled where the narrower list had been (#834)
    if (event?.type !== 'ui-lang') for (const shelf of document.querySelectorAll('#projects-shelf .ui-shelf-row')) shelf.scrollLeft = 0;
    const said = words[document.documentElement.lang === 'ja' ? 'ja' : 'en'];
    topic.options[0].textContent = said.all;
    search.placeholder = said.search;
    count.textContent = said.count.replace('{shown}', shown.size).replace('{total}', projects.length);
    empty.hidden = shown.size !== 0 || !(search.value.trim() || topic.value);
  };
  clear.addEventListener('click', () => {
    search.value = '';
    topic.value = '';
    update();
    search.focus();
  });
  search.addEventListener('input', update);
  topic.addEventListener('change', update);
  document.addEventListener('ui-lang', update);
  update();
}

(() => {
  const stored = readStored(VIEW_MODE_BASE_KEY) === configuredViewMode ? readStored(VIEW_MODE_KEY) : null;
  const showIntro = lang => {
    document.documentElement.lang = lang || "en";
    for (const intro of document.querySelectorAll("[data-portfolio-intro]")) {
      intro.hidden = intro.lang !== (lang === "ja" ? "ja" : "en");
    }
  };
  document.addEventListener("ui-lang", event => showIntro(event.detail?.lang));
  showIntro(document.querySelector("[data-ui-chrome]")?.lang);
  document.addEventListener('ui-chrome-action', (event) => {              // ⚙️ 🎛️: the chrome tells the mode picked
    if (event.detail.key !== 'mode') return;
    const nextMode = normalizeViewMode(event.detail.value);
    applyViewMode(nextMode);
    store(VIEW_MODE_KEY, nextMode);
    store(VIEW_MODE_BASE_KEY, configuredViewMode);
  });
  applyViewMode(normalizeViewMode(stored || configuredViewMode));
  bindRepositoryFilters();
})();'''
