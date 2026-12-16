"""The portfolio's front page (index.html), built in Python: no index.html, index.js, style.css or renderer.css in the repository.

``document()`` returns the one page that ``scripts/project_pages.py`` writes at build time. Everything a visitor reads is
made here from ``api/repos.json`` and the page's manuscript ``docs/intro.md`` (``manuscript``: the intro, then
the ``toon`` data of each later section, such as the profile and the Projects curation that ``profile.json`` and ``projects.json`` publish): the page shell, the 🧰 Tools cards
(``PORTAL``), and the profile and projects in each notation (cards, XML-like, JSON, Markdown). The colour themes are
PySaiyanWeBoo's palettes, picked in the site chrome's ⚙️ 🎨, beside 🎛️ the display mode (the row the page declares: ``rows()``). The page script only switches between what Python built, filters projects and fills the AI
highlight slots with what the public GitHub API returns in the browser.
"""
import html
import json
import re
import runpy
import types
from pathlib import Path
from urllib.parse import quote

# 🌐 The site's address (services.json): a card's sample opens its tool there.
_services = json.loads((Path(__file__).resolve().parents[1] / 'services.json').read_text(encoding='utf-8'))['services']
_site_url = _services['portfolio']['pages']['url']


# 🧰 Tools: one card per tool (a #panel of tools/index.html, or a page elsewhere), practical tools only. What a visitor reads is written
# in the manuscript (docs/intro.md, 🧰 Tools: ``tools`` and ``words``): each card's ``title`` (emoji, then Japanese; the tool's one
# name: the card, 🚪, the screen's 🏠 list and its tab), ``text``/``text_en`` (70 characters at most; on the card and on the
# screen's board while it is open), the shelf's order, ``in`` (a tool held by a card: its own #panel, the shared view group switches
# them; ``_card``, ``portal_tools``) and ``words`` (the names in 🌐's other languages). ``WIRING`` keeps, by ``id``, how each is made:
# ``links``: the first opens it (without ``links``, 開く → its #panel, ./tools/#id); any other leads to a relative, named by its own
# emoji and words. ``build``: a tool another repository makes, as ``{'repository', 'run', 'page'}`` (run with python in its checkout;
# ``{out}`` is where it writes its site, else its page is stdout; ``page``, the folder of that site the tool is); it is placed at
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
# floor added there is a 🛗 row, a link of the 🪐 card, so a 🚪 row (🚪 reads this page's links), and a 🎥 frame; its emoji follow
# the card's text and its names join the card's words.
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
 'maps': {'make': 'maps_panel'},
 'worlds': {'tap': '.ui-world-pick [data-emoji]', 'make': 'worlds_panel',   # 🌍 not the map
            'places': ' '.join(label.partition(' ')[0] for label in _places.values()),
            'words': {**{ja: [en] * 10 for ja, en in _english.items() if ja in _named},
                      **{ja: list(row) for ja, *row in _world['WORLD_TEXT'].values() if ja in _named}},
            'links': [('開く →', './tools/#worlds')] + [(f'{label} →', f'./tools/#{name}') for name, label in list(_places.items())[1:]]},
 'slide-studio': {'build': {'repository': 'myon-bioinformatics/Ironmate', 'run': ('portfolio:slide-studio',)}},
 'heatmap': {'saves': ('csv', 'xlsx'),
             'build': {'repository': 'myon-bioinformatics/DRAgoWing', 'run': ('scripts/build_heatmap_page.py',)},   # 🌡️ its page on stdout
             'links': [('開く →', './tools/#heatmap'), ('📽️ 画像・スライド工房で編集 →', './tools/#slide-studio')]},
 'chat': {'make': 'chat_panel', 'record': 'record_chat'},
 'gif': {'make': 'gif_panel'},
 'video': {'make': 'scripts/video_lab.py:video_panel'},
 'listen': {'make': 'scripts/listen_lab.py:listen_panel'},
 'molecule': {'make': 'molecule_panel'}}
LANGUAGES = ('en', 'fr', 'es', 'pt', 'ar', 'zh', 'ru', 'id', 'de', 'sw')   # 🌐 the order of a ``words`` row


def wiring(written: dict, root: Path | None = None) -> dict[str, dict]:
    """🧰 How each tool is made, by ``id``: ``WIRING`` joined with the manuscript's ``pages`` rows (``tool``, ``source``, ``from``).
    Every tool is a page written in Markdown＋TOON (``source``, a ``docs/*.md`` that opens with its ``# `` title) and built
    from the repositories in ``from`` (separated by spaces). A tool in ``WIRING`` keeps its working app (``make``/``build``), and
    its manuscript says where that app sits with one ``app: <id>`` fence, its prose around it; any other row is a page of its
    manuscript alone (``tools/rich_markdown.py:manuscript_panel``), so making or remaking it touches no Python."""
    base = Path(__file__).resolve().parents[1] if root is None else Path(root)
    pages = written.get('pages', [])
    named = [row.get('tool') for row in pages]
    apps = {tool for tool, wired in WIRING.items() if 'make' in wired or 'build' in wired}
    if len(set(named)) != len(named) or not apps <= set(named) or set(named) & (set(WIRING) - apps) or not all(
            isinstance(row, dict) and set(row) == {'tool', 'source', 'from'} and isinstance(row['tool'], str)
            and isinstance(row['source'], str) and re.fullmatch(r'docs/[a-z0-9]+(?:-[a-z0-9]+)*\.md', row['source'])
            and isinstance(row['from'], str) and row['from'].split() for row in pages):
        raise ValueError(f'{MANUSCRIPT}: 🧰 pages name every tool once, its docs/*.md manuscript and the repositories it is from')
    for row in pages:
        page = _markdown_source(base, row['source'])
        apps_named = _rich_markdown().app_named(page)
        if not re.match(r'# \S', page) or apps_named != ([row['tool']] if row['tool'] in apps else []):
            raise ValueError(f"{row['source']}: opens with a # title and holds one app: {row['tool']} fence when the tool "
                             f"is an app, none otherwise")
    return WIRING | {row['tool']: {**WIRING.get(row['tool'], {'make': 'tools/rich_markdown.py:manuscript_panel'}),
                                   'from': tuple(row['from'].split()), 'source': row['source']} for row in pages}


def _shelf(written: dict) -> list[dict]:
    """🧰 The cards as the manuscript places them (``tools``, ``words``), each joined by ``id`` with how it is made (``wiring``)."""
    rows, words, wired_by = written['tools'], written['words'], wiring(written)
    ids = [row['id'] for row in rows]
    if len(set(ids)) != len(ids) or set(ids) != set(wired_by) or {row['tool'] for row in words} - set(ids):
        raise ValueError(f'{MANUSCRIPT}: 🧰 tools name each WIRING or pages id once, and words name those tools')
    cards, held = [], {}
    for row in rows:
        wired = dict(wired_by[row['id']])
        places = wired.pop('places', '')
        card = {'title': row['title'], 'id': row['id'],
                'text': row['text'] + places if row['text'] else '',          # 🪐 a Japanese sentence ends in 。, no space
                **({'text_en': ' '.join(filter(None, (row['text_en'], places)))} if row['text_en'] else {}),
                'words': {word['ja']: [word[code] for code in LANGUAGES] for word in words if word['tool'] == row['id']}
                         | wired.pop('words', {}), **wired}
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
    """🔗 A card as the site reads it: 開く → its own #panel, or each tool it holds by that tool's own title (so 🚪 names them as the
    shelf does). Its ``words`` and ``from`` are its own and its tools' together, so 🌐 and the README know them all."""
    held = card.get('with', ())
    own = [('開く →', f"./tools/#{card['id']}")] if 'make' in card or 'build' in card else []
    entry = [(f"{tool['title']} →", f"./tools/#{tool['id']}") for tool in held]
    return {'links': own or entry, **card,
            'words': {ja: row for part in (card, *held) for ja, row in part.get('words', {}).items()},
            'from': tuple(dict.fromkeys(name for part in (card, *held) for name in part.get('from', ())))}


def portal_tools() -> list[dict]:
    """🧰 Every tool of the shelf, in the cards' order: a card that makes a #panel of its own, and each tool a card holds (``with``).
    One tool is one #panel (its ``id``), built by its ``make`` or ``build``; the cards are only how the shelf shows them."""
    return [tool for card in PORTAL for tool in (*([card] if 'make' in card or 'build' in card else []), *card.get('with', ()))]


def about(root: Path | None = None) -> dict:
    """🐦 Who made the site, for every page's foot (scripts/project_pages.py ``tools_site``; PySaiyanWeBoo's foot card): the 👋 of
    docs/intro.md and docs/intro.ja.md as its message in 🌐's two page languages, and 🐦 ``about``'s links."""
    base = Path(__file__).resolve().parents[1] if root is None else root
    data = manuscript(base)['about']
    if not isinstance(data, dict) or set(data) != {'label', 'links'}:
        raise ValueError(f'{MANUSCRIPT}: 🐦 about holds label and links')
    text = {lang: ' '.join((manuscript(base)['intro'] if source == MANUSCRIPT else _markdown_source(base, source)).partition('\n')[2].split())
            for lang, source in (('ja', 'docs/intro.ja.md'), ('en', MANUSCRIPT))}
    return {'emoji': '🐦', 'label': data['label'], 'text': text, 'links': [dict(row) for row in data['links']]}


def portal_card_html(card, samples=frozenset()) -> str:
    """One complete Tools card, with its optional recorded sample and links."""
    from pswlib import html as h
    key = card['id']
    parts = [h.tag('h3', card['title'], attrs={'id': key})]
    shown = f'tools/{key}' in samples
    if shown:
        parts.append(h.tag('a', h.tag('img', attrs={'src': f'./media/pages/tools/{key}.gif', 'alt': f'🎥 {card["title"]}',
                         'loading': 'lazy', 'width': 240, 'height': 456}),
                         attrs={'class': 'project-sample', 'href': card['links'][0][1]}))
    if card['text']:
        if card.get('text_en'):
            texts = json.dumps({'ja': card['text'], 'en': card['text_en']}, ensure_ascii=False, separators=(',', ':'))
            parts.append(h.tag('p', h.tag('span', card['text'], attrs={'data-texts': texts})))
        else:
            parts.append(h.tag('p', card['text']))
    if 'from' in card and not card.get('with'):
        repos = ' · '.join(card['from'])
        from_ja = f'🧩 出どころ: {repos}'
        from_texts = json.dumps({'ja': from_ja, 'en': f'🧩 Sources: {repos}'}, ensure_ascii=False, separators=(',', ':'))
        parts.append(h.tag('p', h.tag('span', from_ja, attrs={'data-texts': from_texts}), attrs={'class': 'portal-from'}))
    if not shown or len(card['links']) > 1:
        parts += [h.tag('a', label, attrs={'href': href}) for label, href in card['links']]
    return '        ' + h.tag('article', *parts, attrs={'class': 'card portal-card'}) + '\n'


def portal_cards(samples=frozenset()) -> str:
    """The Tools cartridge shelf; each recorded sample links to its existing tool."""
    import pysaiyanweboo as ui
    body = ''.join(portal_card_html(card, samples) for card in PORTAL)
    return '      ' + ui.scroll_html(body, label='Tools', id='tools-cartridges') + '\n'

# ── data ────────────────────────────────────────────────────────────────────────────────────────────────────────────

# 🤖 Shown until (and unless) the public GitHub API answers in the browser; they claim no star counts.
AI_FALLBACK = [
    {'name': 'ollama/ollama', 'desc': 'Get up and running with Llama 3.3, DeepSeek-R1, Gemma 2, and other large language models.',
     'url': 'https://github.com/ollama/ollama', 'stars': None, 'language': 'Go'},
    {'name': 'vllm-project/vllm', 'desc': 'A high-throughput and memory-efficient inference and serving engine for LLMs.',
     'url': 'https://github.com/vllm-project/vllm', 'stars': None, 'language': 'Python'},
    {'name': 'langchain-ai/langchain', 'desc': 'Building applications with LLMs through composability.',
     'url': 'https://github.com/langchain-ai/langchain', 'stars': None, 'language': 'Python'},
    {'name': 'huggingface/transformers', 'desc': 'State-of-the-art Machine Learning for Pytorch, TensorFlow, and JAX.',
     'url': 'https://github.com/huggingface/transformers', 'stars': None, 'language': 'Python'},
]
# 👁️ display mode -> the notation it draws (modern and github-like differ in colour only).
MODES = {'modern': 'web', 'xml-like': 'xml', 'json': 'json', 'markdown': 'markdown', 'github-like': 'web'}

NOTATION_CLASS = {'web': '', 'xml': 'notation-root xml-renderer', 'json': 'notation-root json-renderer', 'markdown': 'notation-root markdown-renderer'}


def project_catalog(catalog: dict, curated: list, samples=frozenset()) -> list[dict]:
    """The projects to show: every public, non-archived repository of ``api/repos.json``, with the manuscript's curation
    (``manuscript()["projects"]``, which ``projects.json`` publishes).

    The catalog owns name and URL; curation only adds a description and topics, and entries for repositories that are
    not in the catalog are ignored. ``samples`` (lower-case names) are the repositories whose 🎥 moving sample of their
    Pages was recorded for this build (``media/pages/<name>.gif``, project_pages.py --record-samples)."""
    if not isinstance(catalog.get('repos'), list):
        raise ValueError('Invalid repository catalog')
    overrides = {}
    for project in curated:
        unknown = set(project) - {'name', 'desc', 'topics'}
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
            **({'pages': repo['pages']} if repo.get('pages') else {}),                     # 🌐 the repository's own Pages
            **({'sample': f"./media/pages/{repo['name'].lower()}.gif"} if repo.get('pages') and repo['name'].lower() in samples else {}),
        })
    return projects


# ── notations: the same data as cards (web), XML-like, JSON and Markdown ────────────────────────────────────────────
# Everything a reader sees in a notation is written here. The page script only shows one of them, removes the projects
# a search hides, and fills the AI highlight templates with what the GitHub API returns.

def _e(text) -> str:
    return html.escape(str(text), quote=False)


def _a(text) -> str:
    return html.escape(str(text), quote=True)


def _link(url: str, text: str | None = None) -> str:
    from pswlib import html as h
    return h.tag('a', url if text is None else text,
                 attrs={'href': url, 'target': '_blank', 'rel': 'noopener noreferrer'})


def _xml(indent: int, *parts: str, empty: bool = False) -> str:
    from pswlib import html as h
    return h.tag('div', h.trusted_html(''.join(parts)),
                 attrs={'class': 'xml-line', 'style': f'--indent: {indent}', 'data-empty': empty})


def _tag(text: str, slots: bool = False) -> str:
    """One XML-like tag; with ``slots``, ``{field}`` becomes a slot the page script fills (AI highlights)."""
    text = _e(text)
    return '<span class="xml-tag">' + (re.sub(r'\{(\w+)\}', r'<span data-field="\1"></span>', text) if slots else text) + '</span>'


def _json_scalar(value) -> str:
    if isinstance(value, str):
        if re.match(r'https?://', value):
            return '"' + _link(value) + '"'
        return f'<span class="json-string">{_e(json.dumps(value, ensure_ascii=False))}</span>'
    return f'<span class="json-number">{_e(json.dumps(value))}</span>'


def json_lines(value, indent: int = 0, key: str | None = None, comma: str = '') -> str:
    """``value`` as indented JSON lines (what ``JSON.stringify(value, null, 2)`` would print, with links for URLs).

    ``comma`` is the HTML after the value: ``_COMMA`` between siblings, ``_LAST_COMMA`` where the page script decides."""
    head = f'<div class="json-line" style="--indent: {indent}">' + (f'<span class="json-key">"{_e(key)}"</span>: ' if key is not None else '')
    close = lambda mark: f'<div class="json-line" style="--indent: {indent}"><span class="json-punctuation">{mark}</span>{comma}</div>'
    if isinstance(value, list):
        return (head + '<span class="json-punctuation">[</span></div>'
                + ''.join(json_lines(item, indent + 1, None, _COMMA if at < len(value) - 1 else '') for at, item in enumerate(value)) + close(']'))
    if isinstance(value, dict):
        return (head + '<span class="json-punctuation">{</span></div>'
                + ''.join(json_lines(item, indent + 1, name, _COMMA if at < len(value) - 1 else '') for at, (name, item) in enumerate(value.items()))
                + close('}'))
    return head + _json_scalar(value) + comma + '</div>'


_COMMA = '<span class="json-punctuation">,</span>'
_LAST_COMMA = '<span class="json-punctuation" data-comma>,</span>'      # the page script drops the one after the last shown item


def profile_html(profile: dict, notation: str) -> str:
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
        f'<div class="skill-group"><h4 class="skill-category">{_e(group["category"])}</h4>' + ''.join(
            f'<div class="skill-row"><span class="skill-label">{_e(item["name"])}</span><div class="skill-bar-track">'
            f'<div class="skill-bar-fill" style="--level:{int(item["level"])}%"></div></div></div>' for item in group['items']) + '</div>'
        for group in profile['skills'])
    career = '<ol class="timeline">' + ''.join(
        f'<li class="timeline-item">{_year_time(entry["year"])}<div class="tl-body"><strong>{_e(entry["title"])}</strong>'
        f'<p>{_e(entry["desc"])}</p></div></li>' for entry in profile['career']) + '</ol>'
    return ui.tabs_html((('About', f'<p class="about-text">{_e(profile["about"])}</p>'), ('Skills', skills), ('Career', career)), id='profile')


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


def projects_html(projects: list[dict], notation: str, *, labels=None) -> str:
    """Every project in ``notation``; each one is a ``data-project`` unit the page script can drop, ``data-empty`` shows when none is left."""
    from pswlib import html as h
    unit = lambda project, inner, name='div', cls=None: h.tag(
        name, h.trusted_html(inner), attrs={'class': cls, 'data-project': project['name']})
    if notation == 'xml':
        body = ''.join(unit(p, ''.join([
            _xml(1, _tag(f'<Project name="{p["name"]}">')),
            *([_xml(2, _tag('<Status>'), 'Archived', _tag('</Status>'))] if p['archived'] else []),
            _xml(2, _tag('<Description>'), _e(p['desc']), _tag('</Description>')),
            _xml(2, _tag('<Url>'), _link(p['url']), _tag('</Url>')),
            *([_xml(2, _tag('<Pages>'), _link(p['pages']), _tag('</Pages>'))] if p.get('pages') else []),
            _xml(2, _tag('<Topics>')), *[_xml(3, _tag('<Topic>'), _e(topic), _tag('</Topic>')) for topic in p['topics']], _xml(2, _tag('</Topics>')),
            _xml(1, _tag('</Project>'))])) for p in projects)
        return (_xml(0, _tag('<Projects>')) + _xml(1, _e('<!-- No projects match your filter -->'), empty=True)
                + body + _xml(0, _tag('</Projects>')))
    if notation == 'json':
        return ('<div class="json-line" style="--indent: 0"><span class="json-punctuation">[</span></div>'
                + ''.join(unit(p, json_lines(p, 1, None, _LAST_COMMA)) for p in projects)
                + '<div class="json-line" style="--indent: 0"><span class="json-punctuation">]</span></div>')
    if notation == 'markdown':
        return '<p data-empty>No projects match your filter.</p>' + ''.join(unit(p, (
            f'<h3 class="md-heading">### {_link(p["url"], p["name"])}</h3><p>{_e(p["desc"])}</p><ul class="md-list">'
            + ('<li>Status: Archived</li>' if p['archived'] else '') + f'<li>Topics: {_e(", ".join(p["topics"]))}</li>'
            + (f'<li>Pages: {_link(p["pages"])}</li>' if p.get('pages') else '')
            + f'<li>Source: {_link(p["url"])}</li></ul>')) for p in projects)
    labels = labels or {}

    def card_link(project):
        name = project['name']
        label = labels.get(name, name)
        return h.tag('a', label, attrs={'href': project['url'], 'target': '_blank',
                    'rel': 'noopener noreferrer', 'title': name,
                    'aria-label': name if label == name else f'{label} ({name})'})

    cards = ''.join(unit(p, (
        f'<h3 class="ui-title">{card_link(p)}</h3>' + ('<span class="ui-tag project-status">Archived</span>' if p['archived'] else '')
        + (f'<a class="project-sample" href="{_a(p["pages"])}"><img src="{_a(p["sample"])}" alt="🎥 {_a(p["name"])} の Pages" '
           'loading="lazy" decoding="async" width="240" height="456"></a>' if p.get('sample') else '')
        + f'<p class="ui-muted">{_e(p["desc"])}</p><div class="project-topics">' + ''.join(
            f'<span class="ui-tag" data-topic="{_a(topic)}" style="cursor: pointer" title="Filter by {_a(topic)}">{_e(topic)}</span>'
            for topic in p['topics'][:6])
        + '</div><div class="project-card-actions">'
        + (f'<a class="ui-button project-pages" href="{_a(p["pages"])}" aria-label="Open the GitHub Pages of {_a(p["name"])}">🌐 Pages</a>' if p.get('pages') else '')
        + '<img decoding="async" loading="lazy" alt="GitHub stars" '
          f'src="https://img.shields.io/github/stars/myon-bioinformatics/{_a(quote(p["name"], safe=""))}?style=social">'
          f'<button type="button" class="ui-button project-copy" data-copy="{_a(p["url"])}" data-chrome-copy="{_a(p["name"])}" '
          f'aria-label="Copy repository URL for {_a(p["name"])}">Copy URL</button></div>'
    ), 'article', 'ui-card') for p in projects)
    import pysaiyanweboo as ui
    return ('<div class="empty-projects-msg" data-empty>No projects match your filter.</div>'
            + ui.scroll_html(cards, label='Projects', id='projects-cartridges'))


def highlights_html(notation: str) -> str:
    """AI highlights in ``notation`` for data that only exists in the browser: the frame, and one ``<template data-item>``
    whose ``data-field`` slots (and ``data-href`` links) the page script fills per highlight."""
    item = lambda inner: f'<template data-item>{inner}</template>'
    slot = lambda field, cls='', fmt='': f'<span{cls} data-field="{field}"{fmt}></span>'
    link = '<a target="_blank" rel="noopener noreferrer" data-href="url" data-field="{}"></a>'
    if notation == 'xml':
        return (_xml(0, _tag('<AiHighlights>')) + item(
            _xml(1, _tag('<Highlight name="{name}" stars="{stars}" language="{language}">', slots=True))
            + _xml(2, _tag('<Description>'), slot('desc'), _tag('</Description>')) + _xml(2, _tag('<Url>'), link.format('url'), _tag('</Url>'))
            + _xml(1, _tag('</Highlight>'))) + _xml(0, _tag('</AiHighlights>')))
    if notation == 'json':
        line = lambda key, value, comma=_COMMA: f'<div class="json-line" style="--indent: 2"><span class="json-key">"{key}"</span>: {value}{comma}</div>'
        text = lambda field: slot(field, ' class="json-string"', ' data-format="json"')
        return ('<div class="json-line" style="--indent: 0"><span class="json-punctuation">[</span></div>' + item(
            '<div class="json-line" style="--indent: 1"><span class="json-punctuation">{</span></div>'
            + line('name', text('name')) + line('desc', text('desc')) + line('url', '"' + link.format('url') + '"')
            + line('stars', slot('stars', ' class="json-number"', ' data-format="json"')) + line('language', text('language'), '')
            + f'<div class="json-line" style="--indent: 1"><span class="json-punctuation">}}</span>{_LAST_COMMA}</div>')
            + '<div class="json-line" style="--indent: 0"><span class="json-punctuation">]</span></div>')
    if notation == 'markdown':
        return item(f'<h3 class="md-heading">### {link.format("name")}</h3><p data-field="desc"></p>'
                    f'<ul class="md-list"><li>{slot("starsLabel")} • {slot("language")}</li></ul>')
    return item(f'<article class="card ai-card"><h3>{link.format("name")}</h3><p data-field="desc"></p>'
                '<div class="ai-meta"><span class="tag" data-field="starsLabel"></span><span class="tag" data-field="language"></span></div></article>')


def views_html(profile: dict, projects: list[dict], *, labels=None) -> dict[str, str]:
    """Every section in every notation, as inert ``<template>`` elements the page script mounts (``tpl-<section>-<notation>``),
    by section: each section's stand right after the place they are mounted in, so the page reads in its own order (🚪 reads
    what it links to under each heading: PySaiyanWeBoo's ``page_doors``)."""
    from pswlib import html as h
    section_class = {'highlights': {'web': 'grid'}}
    out = {}
    for notation in dict.fromkeys(MODES.values()):
        for section, body in (('profile', profile_html(profile, notation)), ('projects', projects_html(projects, notation, labels=labels)),
                              ('highlights', highlights_html(notation))):
            cls = section_class.get(section, {}).get(notation, NOTATION_CLASS[notation])
            out[section] = out.get(section, '') + h.tag('template', h.trusted_html(body),
                attrs={'id': f'tpl-{section}-{notation}', 'data-class': cls}) + '\n'
    return out


def topic_buttons(projects: list[dict]) -> str:
    from pswlib import html as h
    topics = sorted({topic for project in projects for topic in project['topics']})
    return ''.join(h.tag('button', 'All' if topic == 'all' else topic,
                         attrs={'type': 'button', 'class': 'tag-btn' + (' active' if topic == 'all' else ''),
                                'data-tag': topic, 'aria-pressed': str(topic == 'all').lower()})
                   for topic in ['all', *topics])


def _inline_json(value) -> str:
    """JSON that is safe inside a <script> element."""
    return json.dumps(value, ensure_ascii=False).replace('<', '\\u003c')


def _rich_markdown():
    import importlib.util
    import sys

    module = sys.modules.get('front_page_rich_markdown')
    if module is None:
        path = Path(__file__).resolve().parents[1] / 'tools/rich_markdown.py'
        spec = importlib.util.spec_from_file_location('front_page_rich_markdown', path)
        module = importlib.util.module_from_spec(spec)
        sys.modules['front_page_rich_markdown'] = module
        spec.loader.exec_module(module)
    return module


def _markdown_source(root: Path, relative: str) -> str:
    """Read a reviewed repository Markdown file, never visitor-supplied HTML."""
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file() or path.suffix.lower() != '.md':
        raise ValueError('Markdown source must be an existing repository .md file')
    return path.read_text(encoding='utf-8')


MANUSCRIPT = 'docs/intro.md'


def _sections(text: str) -> list[str]:
    """The ``## `` sections of a Markdown manuscript, outside code fences, each with its heading line."""
    parts, fence = [[]], None
    for line in text.splitlines(keepends=True):
        mark = re.match(r'(`{3,}|~{3,})', line)
        if mark and (fence is None or line.startswith(fence)):
            fence = None if fence else mark[1]
        elif fence is None and line.startswith('## '):
            parts.append([])
        parts[-1].append(line)
    return [''.join(part) for part in parts if ''.join(part).strip()]


def manuscript(root: Path | None = None) -> dict:
    """📝 The front page's manuscript (``docs/intro.md``): its first ``##`` section is the intro; each later ``##`` section is prose
    and one ``toon`` block whose top-level keys are page data (``profile``: the Profile section; ``projects``: the curation of
    the Projects cards). Returns ``{'intro': str, **data}``; a key written twice, a data section without exactly one TOON
    block, or invalid TOON is an error."""
    base = Path(__file__).resolve().parents[1] if root is None else Path(root)
    intro, *rest = _sections(_markdown_source(base, MANUSCRIPT))
    rest = [section for section in rest if not _rich_markdown().HELP_HEADING.match(section)]   # ❓ 💡 🧰 Tools 🏠's own help
    data = {'intro': intro}
    codec = _rich_markdown()._toon_codec()
    for section in rest:
        heading = section.partition('\n')[0]
        blocks = re.findall(r'^```toon\n(.*?)^```[ \t]*$', section, re.M | re.S)
        if len(blocks) != 1:
            raise ValueError(f'{MANUSCRIPT}: {heading} holds exactly one toon block')
        value = codec.loads(blocks[0], strict=True)
        if not isinstance(value, dict) or not value or set(value) & set(data):
            raise ValueError(f'{MANUSCRIPT}: {heading} names new page data as TOON keys')
        data |= value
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
    if not isinstance(projects, list) or not all(
            isinstance(row, dict) and isinstance(row.get('name'), str) and row['name']
            and isinstance(row.get('desc', ''), str) and isinstance(row.get('topics', []), list)
            and all(isinstance(topic, str) and topic for topic in row.get('topics', [])) for row in projects):
        raise ValueError(f'{MANUSCRIPT}: projects is a list of name, desc, topics')
    return data


PORTAL = [_card(card) for card in _shelf(manuscript())]


def public_json(root: Path | None = None) -> dict[str, str]:
    """📤 The public JSON written from the manuscript, exactly as committed (``project_pages.py --refresh-lock`` writes it)."""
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
    of this page at ``#id`` (so ☰ lists it), turned into HTML at build time. A new document is a new row there, not a new page.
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
        note_lang = ' lang="ja"' if 'note' in entry and re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', entry['note']) else ''
        note = f'      <p class="section-sub"{note_lang}>{_e(entry["note"])}</p>\n' if 'note' in entry else ''
        article_html = table_bars(markdown_fragment(root, entry['source']))
        if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', article_html):
            article_html = f'<div lang="ja">{article_html}</div>'
        parts.append(f'    <section id="{entry["id"]}" class="container document" aria-label="{_a(entry["title"])}">\n      <h2>{_e(entry["title"])}</h2>\n{note}'
                     f'      <article class="document-markdown">{article_html}</article>\n    </section>\n\n')
    return ''.join(parts)


def site_layout(root: Path) -> tuple[str, list]:
    """🗺️ The front page's order, read from its manuscript (docs/intro.md, 🗺️ Page: ``view`` and ``layout``): each built-in
    section once (its heading and line under it, ``title``/``title_ja``, ``note``/``note_ja``; ``intro`` only if 👋 should stand on
    the page too, beside 🐦 ``about``), and up to eight reviewed Markdown documents (a row with ``source``). Placement and words
    only: no actions or expressions."""
    data = manuscript(root)
    mode, layout = data.get('view'), data.get('layout')
    if mode not in MODES:
        raise ValueError(f'{MANUSCRIPT}: 🗺️ view is one of {", ".join(MODES)}')
    required = {'profile', 'projects', 'ai-highlights', 'tools'}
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
    notation the profile and projects are shown in, beside 🌐 and 🎨, its name in 🌐's languages."""
    names = ('Modern', 'XML-like', 'JSON', 'Markdown', 'GitHub-like')
    return ui.chrome_rows_script({
        'settings': [{'label': '🎛️ Display mode', 'key': 'mode', 'options': [{'label': label, 'value': mode} for mode, label in zip(MODES, names)]}],
        'words': {'表示形式': ['Display mode', "Mode d'affichage", 'Modo de visualización', 'Modo de exibição', 'وضع العرض', '显示模式',
                              'Режим отображения', 'Mode tampilan', 'Anzeigemodus', 'Hali ya kuonyesha']}})


def document(root: Path | None = None, ui=None, samples=frozenset(), guide_demos=()) -> str:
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
    palettes = ''.join(ui.theme_css(name, tokens) for name, tokens in ui.theme_palettes().items())
    data = (f'<script type="application/json" id="projects-data">{_inline_json([dict({k: p[k] for k in ("name", "desc", "topics")}, label=labels.get(p["name"], p["name"])) for p in projects])}</script>\n'
            f'<script type="application/json" id="page-data">{_inline_json({"modes": MODES, "fallback": AI_FALLBACK, "defaultViewMode": mode})}</script>\n')
    script = ui.module_script('\n'.join((ui.js_source('collection.js'), SCRIPT)))
    views = views_html(profile, projects, labels=labels)
    sections = {'intro': lambda entry: intro_section_html(root), 'profile': lambda entry: profile_section_html(views['profile'], entry),
                'projects': lambda entry: projects_section_html(views['projects'], topic_buttons(projects), entry,
                                                                guide_demo_gallery(ui, projects, guide_demos)),
                'ai-highlights': lambda entry: highlights_section_html(views['highlights'], entry),
                'tools': lambda entry: tools_section_html(entry, samples)}
    content = ''.join(sections[entry['id']](entry) if kind == 'section' else documents_html(root, [entry]) for kind, entry in layout)
    style = ('\n' + palettes + '\n' + ui.tabs_css() + '\n' + market.fragment_css(content, ascii_artist=aa)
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
    for lang, source in (("en", "docs/intro.md"), ("ja", "docs/intro.ja.md")):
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


def guide_demo_gallery(ui, projects, demos) -> str:
    """The same native scroll region for original GIFs, without nested tab batches."""
    by_name = {p['name']: p for p in projects if p.get('pages')}
    cards = []
    for row in demos:
        name = row['repository']
        if name not in by_name:
            continue
        label_lang = ' lang="ja"' if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', row['label']) else ''
        cards.append(
            f'<article class="card guide-demo-card"><a class="guide-demo-image" href="{_a(by_name[name]["pages"])}">'
            f'<img decoding="async" loading="lazy" src="./{_a(row["file"])}" alt="{_a(row["label"])}"{label_lang}></a>'
            f'<p{label_lang}>{_e(row["label"])}</p><p class="ui-muted">{_e(name)} · {_e(row["revision"][:7])}</p></article>')
    if not cards:
        return ''
    return ('<section id="guide-demos" aria-labelledby="guide-demos-title"><h3 id="guide-demos-title">🎞 GIF デモ</h3>'
            + ui.scroll_html(''.join(cards), label='GIF demo', id='guide-demo-cartridges') + '</section>')

def projects_section_html(view, topics, entry, guide_demos='') -> str:
    return f'''    <section id="projects" class="container">
      <h2>{heading(entry)}</h2>
      <p class="section-sub">{note(entry)}</p>
      <div class="projects-controls" id="projects-controls">
        <search class="project-search-wrap">
          <input class="ui-input" type="search" id="project-search-input" autocomplete="off" enterkeyhint="search" spellcheck="false" placeholder="Search projects by name, description, or topic..." aria-label="Search projects">
          <button type="button" id="project-search-clear" class="btn-clear" aria-label="Clear search">✕</button>
        </search>
        <details class="project-topic-controls">
          <summary>{ui_text('Filter by topic', 'トピックで絞り込む')}</summary>
          <div class="project-tags-filter" id="project-tags-filter" role="group" aria-label="Filter projects by topic">{topics}</div>
        </details>
      </div>
      <div id="projects-count" class="projects-count" aria-live="polite"></div>
      <div id="projects-render-root"></div>
{view}
      {guide_demos}
      <p class="more">
        More on <a href="https://github.com/myon-bioinformatics" target="_blank" rel="noopener noreferrer">GitHub</a>
      </p>
    </section>

'''


def highlights_section_html(view, entry) -> str:
    return f'''    <section id="ai-highlights" class="container">
      <div class="section-header-wrap">
        <h2>{heading(entry)}</h2>
        <button type="button" id="ai-highlights-refresh" class="btn-refresh" aria-label="Refresh AI highlights">🎲 Shuffle</button>
      </div>
      <p id="ai-highlights-status" class="section-sub" role="status">Curated examples — checking live GitHub data.</p>
      <div id="ai-highlights-render-root"></div>
{view}
    </section>

'''


def tools_section_html(entry, samples=frozenset()) -> str:
    return f'''    <section id="tools" class="container">
      <h2>{heading(entry)}</h2>
      <p>{note(entry)}</p>
{portal_cards(samples)}    </section>

'''

STYLE = ''':root {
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
*{box-sizing:border-box} html{scrollbar-gutter:stable} body{margin:0;color:var(--fg);background:var(--bg);font:16px/1.6 Meiryo,メイリオ,sans-serif} input,select,textarea{accent-color:var(--accent)} h1,h2,h3,h4{text-wrap:balance}
a{color:inherit}
.container{max-width:960px;margin:0 auto;padding:1.5rem}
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

/* AI Highlights section & refresh button */
.section-header-wrap {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.25rem;
  flex-wrap: wrap;
  gap: 8px;
}
.section-header-wrap h2 {
  margin: 0;
}
.section-sub {
  font-size: 0.9rem;
  color: var(--muted);
  margin-top: 0;
  margin-bottom: 0.85rem;
}
.btn-refresh {
  background: transparent;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 4px 12px;
  font: inherit;
  font-size: 0.85rem;
  color: var(--muted);
  cursor: pointer;
  transition: all .15s ease;
}
.btn-refresh:hover {
  color: var(--fg);
  border-color: var(--fg);
}
.ai-meta {
  display: flex;
  gap: 6px;
  margin-top: 10px;
}

/* Projects controls: Search & Tag Filter */
.projects-controls {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 0.75rem;
}
.project-search-wrap {
  position: relative;
  width: 100%;
  max-width: 480px;
}
#project-search-input {
  width: 100%;
  padding: 6px 30px 6px 12px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--bg);
  color: var(--fg);
  font: inherit;
  font-size: 0.9rem;
}
.btn-clear {
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  background: none;
  border: none;
  color: var(--muted);
  cursor: pointer;
  padding: 2px 6px;
  font-size: 0.9rem;
  line-height: 1;
}
.btn-clear:hover {
  color: var(--fg);
}
#project-search-input:placeholder-shown + .btn-clear {
  display: none;
}
.project-tags-filter {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.tag-btn {
  background: transparent;
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 3px 10px;
  font: inherit;
  font-size: 0.8rem;
  color: var(--muted);
  cursor: pointer;
  transition: background .15s, color .15s, border-color .15s;
}
.tag-btn:hover {
  color: var(--fg);
  border-color: var(--fg);
}
.tag-btn.active {
  background: var(--fg);
  color: var(--bg);
  border-color: var(--fg);
  font-weight: 600;
}
.projects-count {
  font-size: 0.85rem;
  color: var(--muted);
  margin-bottom: 0.75rem;
}
.empty-projects-msg {
  padding: 1rem 0;
  color: var(--muted);
  font-style: italic;
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill,minmax(260px,1fr));
  gap: 12px;
}
.card {
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px;
  transition: transform .08s ease, box-shadow .12s ease;
  background: var(--bg);
}
.card:hover { transform: translateY(-2px); box-shadow: 0 6px 20px rgba(0,0,0,.06); }
.card h3 { margin: 0 0 6px; font-size: 1.05rem; }
.card p { margin: 0 0 10px; color: var(--muted); line-height: 1.4; }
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
  content: ''; position: absolute; left: 52px; top: 6px; bottom: 6px;
  width: 2px; background: var(--border);
}
.timeline-item {
  display: grid; grid-template-columns: 64px 1fr; gap: 12px;
  position: relative; margin-bottom: 1.25rem;
}
.timeline-item::before {
  content: ''; position: absolute; left: 48px; top: 5px;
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
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}
body[data-view-mode="modern"] .site-header {
  border-color: var(--terminal-border);
  border-style: dashed;
}
body[data-view-mode="modern"] .site-header h1::before { content: "$ "; color: var(--terminal-accent); }
body[data-view-mode="modern"] .intro h2::before,
body[data-view-mode="modern"] #profile h2::before,
body[data-view-mode="modern"] #projects h2::before {
  content: "> ";
  color: var(--terminal-accent);
}
body[data-view-mode="modern"] #profile,
body[data-view-mode="modern"] #projects,
body[data-view-mode="modern"] #ai-highlights {
  position: relative;
  margin-top: 1rem;
  margin-bottom: 1rem;
  border: 1px solid var(--terminal-border);
  background: var(--terminal-panel);
  box-shadow: 6px 6px 0 rgba(88,166,255,.18);
}
body[data-view-mode="modern"] #profile::before,
body[data-view-mode="modern"] #projects::before,
body[data-view-mode="modern"] #ai-highlights::before {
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
body[data-view-mode="modern"] #ai-highlights::before { content: "+--[ ai highlights ]--+"; }
body[data-view-mode="modern"] .btn-refresh {
  border-radius: 0;
  border-color: var(--terminal-border);
  background: var(--terminal-panel);
  color: var(--terminal-fg);
}
body[data-view-mode="modern"] .btn-refresh::before,
body[data-view-mode="modern"] .ui-tab::before,
body[data-view-mode="modern"] .tag-btn::before { content: "[ "; color: var(--terminal-border); }
body[data-view-mode="modern"] .btn-refresh::after,
body[data-view-mode="modern"] .ui-tab::after,
body[data-view-mode="modern"] .tag-btn::after { content: " ]"; color: var(--terminal-border); }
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
body[data-view-mode="modern"] .ui-tab-input:checked + .ui-tab::before,
body[data-view-mode="modern"] .tag-btn.active::before { content: "[> "; color: var(--terminal-accent); }
body[data-view-mode="modern"] .card {
  border-radius: 0;
  border-color: var(--terminal-border);
  background: var(--terminal-panel);
  box-shadow: 3px 3px 0 rgba(88,166,255,.16);
}
body[data-view-mode="modern"] .card h3::before { content: "> "; color: var(--terminal-accent); }
body[data-view-mode="modern"] .card p,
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
body[data-view-mode="modern"] #project-search-input {
  border-radius: 0;
  border-color: var(--terminal-border);
  background: var(--terminal-panel);
  color: var(--terminal-fg);
}
body[data-view-mode="modern"] .btn-clear {
  color: var(--terminal-muted);
}
body[data-view-mode="modern"] .tag-btn {
  border-radius: 0;
  border-color: var(--terminal-border);
  color: var(--terminal-muted);
}
body[data-view-mode="modern"] .tag-btn.active {
  background: rgba(126, 231, 135, .12);
  color: var(--terminal-fg);
  border-color: var(--terminal-accent);
}
body[data-view-mode="modern"] .projects-count,
body[data-view-mode="modern"] .empty-projects-msg {
  color: var(--terminal-muted);
}

/* ── XML-like mode ───────────────────────────────────────────────────────── */
body[data-view-mode="xml-like"] {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}
body[data-view-mode="xml-like"] .card {
  border-radius: 0;
}

/* ── JSON mode ───────────────────────────────────────────────────────────── */
body[data-view-mode="json"] {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}
body[data-view-mode="json"] .container {
  border-left: 3px solid var(--border);
  padding-left: 1rem;
}
body[data-view-mode="json"] .card {
  border-radius: 4px;
}

/* ── Markdown mode ───────────────────────────────────────────────────────── */
body[data-view-mode="markdown"] h2::before {
  content: "## ";
  color: var(--syntax-markdown-marker);
}
body[data-view-mode="markdown"] .card h3::before {
  content: "### ";
  color: var(--syntax-markdown-marker);
}
body[data-view-mode="markdown"] a {
  text-decoration: underline;
  text-underline-offset: 2px;
}
body[data-view-mode="markdown"] .card {
  border-radius: 6px;
  border-style: dashed;
}

/* ── GitHub-like mode ────────────────────────────────────────────────────── */
body[data-view-mode="github-like"] {
  background: #f6f8fa;
  color: #24292f;
}
body[data-view-mode="github-like"] .site-header,
body[data-view-mode="github-like"] .card,
body[data-view-mode="github-like"] .ui-tab-panel {
  background: #ffffff;
  border-color: #d0d7de;
}
body[data-view-mode="github-like"] .card {
  border-radius: 6px;
  box-shadow: none;
}
body[data-view-mode="github-like"] .card:hover {
  transform: none;
  box-shadow: 0 1px 0 rgba(27, 31, 36, 0.04);
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    scroll-behavior: auto !important;
    animation-duration: .01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: .01ms !important;
  }
  .card:hover { transform: none; }
}

@media(max-width:960px) {
  .container { padding: 1.25rem; }
  body[data-view-mode="json"] .container { padding-left: 1rem; }
  .site-header .container { grid-template-columns:1fr; }
  .grid {
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  }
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
  .card { padding: 14px; }
}

@media(max-width:600px) {
  .container { padding: 1rem; }
  .site-header h1 { font-size: 1.1rem; }
  .grid { grid-template-columns: 1fr; }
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
body[data-ui-theme="github-like"] #projects .ui-card { background: var(--ui-panel); }
body[data-view-mode="modern"] #projects .section-sub { color: var(--terminal-muted); }
#projects .ui-card { min-width: 0; overflow-wrap: anywhere; }
#projects .ui-title { margin: 0 0 .5rem; font-size: 1.05rem; }
#projects .ui-button, #projects .ui-input { min-height: 48px; }
.project-topics { display: flex; flex-wrap: wrap; gap: .4rem; font-size: .75rem; }
.project-sample { display: block; margin: .5rem 0; }
.project-sample img { display: block; width: 100%; max-width: 240px; height: auto; border-radius: 8px; }
.guide-demo-image { display: block; margin: .5rem 0; }
.guide-demo-image img { display: block; max-width: 100%; height: auto; border-radius: 8px; }
.project-card-actions { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: .5rem; margin-top: .75rem; }
/* 📋 Each card's repository URL is a row of the side's clipboard (data-chrome-copy); the card keeps the button for the row to press. */
.project-copy { display: none; }
#projects-render-root { overflow-wrap: anywhere; }
.project-topic-controls summary { cursor: pointer; margin: .75rem 0; }
.project-topic-controls .project-tags-filter { max-height: 12rem; overflow-y: auto; overscroll-behavior: contain; padding: .25rem; }
.project-status { margin-bottom: .5rem; font-size: .8rem; }

/* ── 🧰 Tools portal ──────────────────────────────────────────────── */
/* The PSWB scroll_html region is picked up by the shared side menu's scroll shortcut.
   Native scrolling, scrollbar, focus and CSS snap handle movement; no second controller. */
:is(#projects-cartridges, #tools-cartridges, #guide-demo-cartridges) {
  display: flex;
  align-items: stretch;
  flex-wrap: nowrap;
  gap: 16px;
  min-width: 0;
  max-width: 100%;
  overflow-x: auto;
  overscroll-behavior-x: contain;
  scroll-snap-type: x proximity;
  padding: 8px 0;
}
:is(#projects-cartridges, #tools-cartridges, #guide-demo-cartridges):empty { display: none; }
:is(#projects-cartridges, #tools-cartridges, #guide-demo-cartridges) > article {
  flex: 0 0 clamp(10rem, 42vw, 16rem);
  box-sizing: border-box;
  min-width: 0;
  overflow-wrap: anywhere;
  scroll-snap-align: start;
}
:is(#projects-cartridges, #tools-cartridges) .project-sample img,
#guide-demo-cartridges .guide-demo-image img {
  width: 100%;
  height: clamp(6rem, 20vw, 10rem);
  object-fit: contain;
}
.portal-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.portal-card > a {
  margin-top: auto;
  font-weight: 600;
}
.portal-card > a.project-sample { margin: 0 0 8px; }
.portal-from { margin: 0 0 8px; font-size: 0.8em; color: var(--ui-muted); overflow-wrap: anywhere; }

/* Dedicated notation renderers. Layout lives here; content still comes from the manuscript (docs/intro.md). */
.notation-root {
  margin: .5rem 0 1rem;
}

.xml-renderer,
.json-renderer,
.markdown-renderer {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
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

/* 🎨 A palette chosen in ⚙️ (PySaiyanWeBoo's, body[data-ui-theme=NAME]) drives this page's own colours too; Modern and GitHub-like are
   this page's own looks (body[data-ui-theme=modern] above). */
body[data-ui-theme-chosen]:not([data-ui-theme-chosen="modern"], [data-ui-theme-chosen="github-like"]) {
  --fg: var(--ui-fg); --bg: var(--ui-bg); --muted: var(--ui-muted); --border: var(--ui-border);
  --terminal-bg: var(--ui-bg); --terminal-panel: var(--ui-panel); --terminal-fg: var(--ui-fg);
  --terminal-muted: var(--ui-muted); --terminal-border: var(--ui-accent); --terminal-accent: var(--ui-accent);
  --syntax-xml: var(--ui-accent); --syntax-json-punctuation: var(--ui-muted); --syntax-json-key: var(--ui-accent);
  --syntax-json-string: var(--ui-fg); --syntax-json-number: var(--ui-danger);
  --syntax-markdown-marker: var(--ui-accent); --syntax-markdown-link: var(--ui-accent);
}'''

SCRIPT = '''// The page script. What each notation looks like is decided in Python (scripts/front_page.py) and arrives as <template>
// elements; this script shows one, drops the projects a search hides, and fills the AI highlight slots.
import { copyText, pageTheme } from './tools/vendor/pswb/js/ui.js';

const DEFAULT_VIEW_MODE = 'modern';
const VIEW_MODE_KEY = 'site:view-mode';
const VIEW_MODE_BASE_KEY = 'site:view-mode-base';
const PAGE = JSON.parse(document.getElementById('page-data').textContent);
const PROJECTS = JSON.parse(document.getElementById('projects-data').textContent);

const configuredViewMode = normalizeViewMode(PAGE.defaultViewMode);
let currentTagFilter = 'all';
let currentSearchQuery = '';
let aiHighlightsPool = [];
let displayedAiHighlights = [];

function shuffleItems(items) {
  const shuffled = [...items];
  for (let i = shuffled.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
  }
  return shuffled;
}

// A fresh project order on each page load, the same in every notation.
const projectOrder = shuffleItems(PROJECTS.map((project) => project.name));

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

function getCurrentMode() {
  return normalizeViewMode(document.body.dataset.viewMode || configuredViewMode);
}

// The notation of a section, from its Python-built template.
function mount(root, section, notation) {
  const template = document.getElementById(`tpl-${section}-${notation}`);
  root.replaceChildren(template.content.cloneNode(true));
  root.className = template.dataset.class;
  root.dataset.renderer = notation;
}

function dropLastComma(root) {
  const commas = root.querySelectorAll('[data-comma]');
  if (commas.length) commas[commas.length - 1].remove();
}

function applyViewMode(mode) {
  const normalized = normalizeViewMode(mode);
  document.body.dataset.viewMode = normalized;
  // 🎨 is ⚙️'s (PySaiyanWeBoo's bindTheme: one choice for every page of the site, so tools/ has it too); "this page's own" is the
  // display mode's look, which PySaiyanWeBoo's pageTheme tells it.
  pageTheme(normalized === 'modern' || normalized === 'github-like' ? normalized : 'plain');
  const choice = document.querySelector('[data-chrome-choice="mode"]');   // ⚙️ 🎛️ says the mode in effect
  if (choice && choice.value !== normalized) choice.value = normalized;
  renderPortfolio();
}

function getFilteredProjects() {
  const facets = {};
  if (currentTagFilter !== 'all') facets.topic = currentTagFilter;
  return pswbCollections.filterItems(PROJECTS, {
    query: currentSearchQuery,
    text: project => [project.name, project.label, project.desc, ...(project.topics || [])],
    facets,
    facetValues: { topic: project => project.topics || [] },
  });
}

function updateProjectsCount(filteredCount, totalCount) {
  const countEl = document.getElementById('projects-count');
  if (!countEl) return;
  if (filteredCount === totalCount) {
    countEl.textContent = `Showing all ${totalCount} projects`;
  } else if (filteredCount > 0) {
    countEl.textContent = `Showing ${filteredCount} of ${totalCount} projects`;
  } else {
    countEl.textContent = 'No matching projects found.';
  }
}

function renderProjects(notation) {
  const root = document.getElementById('projects-render-root');
  mount(root, 'projects', notation);
  const shown = new Set(getFilteredProjects().map((project) => project.name));
  const units = new Map([...root.querySelectorAll('[data-project]')].map((unit) => [unit.dataset.project, unit]));
  const first = units.values().next().value;
  const parent = first ? first.parentNode : root;
  const after = first ? [...units.values()].pop().nextSibling : null;
  for (const name of projectOrder) {
    const unit = units.get(name);
    if (shown.has(name)) parent.insertBefore(unit, after); else unit.remove();
  }
  if (shown.size) root.querySelectorAll('[data-empty]').forEach((note) => note.remove());
  dropLastComma(root);
  updateProjectsCount(shown.size, PROJECTS.length);
}

function setTagFilter(tag) {
  currentTagFilter = tag;
  document.querySelectorAll('#project-tags-filter .tag-btn').forEach((btn) => {
    const active = btn.dataset.tag === tag;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-pressed', String(active));
  });
  renderPortfolio();
}

async function copyUrl(button) {                                            // 📋 the side's row presses it; 🕘 keeps the URL
  try {
    await copyText(button.dataset.copy);
  } catch (err) {
    console.error('Copy failed:', err);
  }
}

function highlightStars(stars) {
  return stars == null ? 'Curated example' : `★ ${stars.toLocaleString()} stars`;
}

function pickRandomAiHighlights(count = 3) {
  if (!aiHighlightsPool.length) aiHighlightsPool = [...PAGE.fallback];
  displayedAiHighlights = shuffleItems(aiHighlightsPool).slice(0, count);
}

function renderAiHighlights(notation) {
  const root = document.getElementById('ai-highlights-render-root');
  mount(root, 'highlights', notation);
  const slot = root.querySelector('template[data-item]');
  for (const highlight of displayedAiHighlights) {
    const values = { ...highlight, starsLabel: highlightStars(highlight.stars) };
    const item = slot.content.cloneNode(true);
    item.querySelectorAll('[data-field]').forEach((node) => {
      const value = values[node.dataset.field];
      node.textContent = node.dataset.format === 'json' ? JSON.stringify(value) : String(value);
    });
    item.querySelectorAll('[data-href]').forEach((link) => { link.href = values[link.dataset.href]; });
    slot.before(item);
  }
  slot.remove();
  dropLastComma(root);
}

async function fetchAiHighlights() {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 2000);
  let live = false;
  try {
    const res = await fetch('https://api.github.com/search/repositories?q=topic:ai+stars:>1000&sort=updated&order=desc&per_page=12', {
      headers: { Accept: 'application/vnd.github.v3+json' }, signal: controller.signal,
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const items = Array.isArray(data.items) ? data.items : [];
    aiHighlightsPool = items.filter(item => {
      try {
        const url = new URL(item.html_url);
        return url.protocol === 'https:' && url.hostname === 'github.com' && typeof item.full_name === 'string';
      } catch { return false; }
    }).map(item => ({
      name: item.full_name, desc: item.description || '', url: item.html_url,
      stars: Number.isFinite(item.stargazers_count) ? item.stargazers_count : null,
      language: item.language || 'Code',
    }));
    live = aiHighlightsPool.length > 0;
  } catch {
    aiHighlightsPool = [];
  } finally {
    clearTimeout(timeoutId);
  }
  if (!live) aiHighlightsPool = [...PAGE.fallback];
  const status = document.getElementById('ai-highlights-status');
  if (status) status.textContent = live
    ? 'Recently updated AI projects from the public GitHub API.'
    : 'Curated examples — live GitHub data is unavailable.';
  pickRandomAiHighlights();
  renderAiHighlights(PAGE.modes[getCurrentMode()]);
}

function renderPortfolio() {
  const notation = PAGE.modes[getCurrentMode()];
  const profileRoot = document.getElementById('profile-render-root');
  if (profileRoot.dataset.renderer !== notation) mount(profileRoot, 'profile', notation);
  renderProjects(notation);
  renderAiHighlights(notation);
}

function bindControls() {
  const searchInput = document.getElementById('project-search-input');
  const searchClear = document.getElementById('project-search-clear');
  // Keep input entered before the script ran.
  currentSearchQuery = searchInput.value || '';
  searchInput.addEventListener('input', () => {
    currentSearchQuery = searchInput.value;
    renderPortfolio();
  });
  searchClear.addEventListener('click', () => {
    searchInput.value = '';
    currentSearchQuery = '';
    renderPortfolio();
  });
  document.getElementById('project-tags-filter').addEventListener('click', (event) => {
    const button = event.target.closest('.tag-btn');
    if (button) setTagFilter(button.dataset.tag);
  });
  document.getElementById('projects-render-root').addEventListener('click', (event) => {
    const topic = event.target.closest('.ui-tag[data-topic]');
    const copy = event.target.closest('.project-copy');
    if (topic) setTagFilter(topic.dataset.topic);
    else if (copy) void copyUrl(copy);
  });
  document.addEventListener('ui-chrome-action', (event) => {              // ⚙️ 🎛️: the chrome tells the mode picked
    if (event.detail.key !== 'mode') return;
    const nextMode = normalizeViewMode(event.detail.value);
    applyViewMode(nextMode);
    store(VIEW_MODE_KEY, nextMode);
    store(VIEW_MODE_BASE_KEY, configuredViewMode);
  });
  document.getElementById('ai-highlights-refresh').addEventListener('click', () => {
    pickRandomAiHighlights();
    renderAiHighlights(PAGE.modes[getCurrentMode()]);
  });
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
  bindControls();
  pickRandomAiHighlights();
  applyViewMode(normalizeViewMode(stored || configuredViewMode));
  void fetchAiHighlights();
})();'''
