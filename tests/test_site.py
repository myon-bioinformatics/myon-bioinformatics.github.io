"""🌐 The published site: portal links, HTML import and the lab publication (the set Dockerfile.html-import runs)."""

import importlib.util
import json
import re
import socket
import struct
import subprocess
import sys
import tempfile
from fnmatch import fnmatch
from html.parser import HTMLParser
from os import walk
from pathlib import Path
from urllib.parse import quote, urlparse

import pytest

ROOT = Path(__file__).resolve().parents[1]


# The front page, the demos and the project pages are generated, not committed, so pages are read from the staged site:
# the public static and generated files (scripts/project_pages.py --stage).
def _staged_site() -> tuple:
    import atexit, shutil
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    site = Path(tempfile.mkdtemp(prefix='portfolio-site-'))
    atexit.register(shutil.rmtree, site, ignore_errors=True)
    pages.stage(site)
    return site, pages


SITE, PAGES = _staged_site()
# 🧰 the tools stage() built from checkouts (.test-deps/) of the repositories the cards build from (each card's build), if any
_RECEIPT = SITE / PAGES.TOOLS
MADE = json.loads(_RECEIPT.read_text(encoding='utf-8'))['made'] if _RECEIPT.is_file() else []


def test_stage_serves_published_static_files_verbatim():
    for name in ('api/repos.json', 'profile.json', 'projects.json',
                 'docs/html-import.md', 'docs/evidence/browser.gif', 'docs/evidence/browser.json',
                 'docs/evidence/chat.gif', 'docs/evidence/home-screen.gif',
                 'tools/vendor/pswb/LICENSE', 'vendor/xprobe-LICENSE'):
        assert (SITE / name).read_bytes() == (ROOT / name).read_bytes(), name
    assert not (SITE / 'site.xml').exists() and not (SITE / 'site.config.json').exists()


def test_format_lab_builds_the_markdown_workbench_with_its_relative_files():
    if 'format-lab' not in MADE:
        pytest.skip('Format Lab provider checkout is required')

    shell = (SITE / 'tools/index.html').read_text(encoding='utf-8')
    panel = re.search(r'<section id="format-lab"[^>]*><template>(.*?)</template>', shell, re.S)[1]
    assert '<h1>Markdown 検証ノート</h1>' in panel
    for relative in ('verification.md', 'docs/guide.md'):
        assert f'href="./format-lab/{relative}"' in panel
        assert (SITE / 'tools/format-lab' / relative).read_bytes() == (ROOT / 'docs/format-lab' / relative).read_bytes()
    assert not (SITE / 'tools/format-lab/index.html').exists()


def test_rich_markdown_publishes_composed_figures_and_the_original_in_one_view():
    shell = (SITE / 'tools/index.html').read_text(encoding='utf-8')
    panel = re.search(r'<section id="rich-markdown"[^>]*><template>(.*?)</template>', shell, re.S)[1]
    article = re.search(r'<article[^>]*id="rich-markdown-document"[^>]*>(.*)</article>', panel, re.S)[1]
    for rendered in ('<table', 'ascii-artist-checklist', 'dragowing-figure', 'ui-card', '<math',
                     'ascii-artist-grid', 'ascii-artist-card-diagram', 'data-grid-cell-label', 'data-diagram-route-label'):
        assert rendered in article, rendered
    for fence in ('ascii-figure', 'dragowing-figure', 'mathml', 'toon'):
        assert f'language-{fence}' not in article, fence
    assert 'markdown="1"' not in article
    assert 'class="ui-grid rich-markdown-math-grid"' in article
    assert 'figure.dragowing-figure img{display:block;max-width:none!important}' in shell
    # 🎨🧮 with MAKIMONO's Shiki and Temml built (.test-deps/makimono/modules), code is colored and TeX is MathML; else code blocks
    summoned = (ROOT / '.test-deps/makimono/modules/shiki.mjs').is_file()
    assert article.count("<math ") == 6 + summoned
    assert ('<pre class="shiki' in article, '<msqrt>' in article) == (summoned, summoned)
    assert ('language-python' in article, 'language-latex' in article) == (not summoned, not summoned)
    assert '&#x3C;/script>' in article if summoned else '&lt;/script&gt;' in article     # the sample's tag is text either way
    assert all(f'<h3 id="{title}">{title}</h3>' in article for title in ("分数", "上下添字", "長い数式", "行列"))
    # ✍️ the Markdown is typed here (the build's drawing shows until it is), 💾 its own rows, 📂 a Word file back; no file of the sample
    import html
    source = (ROOT / 'docs/rich-markdown.md').read_text(encoding='utf-8')
    assert re.search(r'<textarea id="rich-markdown-source"[^>]*data-chrome-copy="Markdown 原稿"[^>]*>(.*?)</textarea>', panel, re.S)[1] == html.escape(source)
    assert 'id="rich-markdown-copy"' not in panel
    nested = re.search(r'<iframe id="rich-markdown-live" title="プレビュー" sandbox="allow-same-origin" hidden srcdoc="([^"]+)"></iframe>', panel)
    assert nested is not None
    policy_document = html.unescape(nested[1])
    assert policy_document == _front()._rich_markdown().PREVIEW_DOCUMENT
    assert '<meta http-equiv="Content-Security-Policy"' in policy_document
    assert "default-src 'none'; img-src 'self' data: blob:" in policy_document
    assert "form-action 'none'" in policy_document
    assert not (SITE / 'tools/rich-markdown/source.md').exists() and not (SITE / 'tools/rich-markdown/index.html').exists()
    own = re.search(r'<template data-chrome-view="rich-markdown"[^>]*>(.*?)</template>', shell, re.S)[1]
    assert re.findall(r'data-chrome-action="([a-z]+)">([^<]+)<', own) == [
        ('markdown', '📝 Markdown'), ('docx', '📄 Word'), ('pptx', '📽 PowerPoint'), ('xlsx', '📊 Excel'),
        ('txt', '📃 TXT（原稿）'), ('csv', '🧮 CSV（最初の表）'), ('json', '🧾 JSON（最初のJSONコード）')]
    config = json.loads(re.search(r'<script type="application/json" id="rich-markdown-config">(.*?)</script>', panel)[1])
    # Offline builds advertise no optional renderers; a wired build advertises
    # the registered grammars, not just the languages in the sample document.
    module_root = ROOT / '.test-deps/makimono/modules'
    languages = ['latex', *json.loads((module_root / 'shiki.build.json').read_text(encoding='utf-8'))['languages']] if summoned else []
    assert config == {'pyodide': CHAT.RUNTIME['pyodide'], 'sources': 'rich-markdown/python.json',
                      'saves': ['markdown', 'docx', 'pptx', 'xlsx', 'txt', 'csv', 'json'], 'languages': languages}
    assert 'id="rich-markdown-workspace"' in panel and 'id="rich-markdown-conversion"' in panel
    rich = _front()._rich_markdown()
    declared = re.findall(r'id="rich-markdown-(file(?:-data|-code)?)"[^>]*accept="([^"]+)"', panel)
    assert declared == [(key, ",".join(formats)) for key, (_, formats) in rich.INPUT_FORMATS.items()]
    suffixes = [suffix for _, accept in declared for suffix in accept.split(",")]
    assert len(suffixes) == len(set(suffixes)) and set(suffixes) == set(rich.TEXT_FORMATS) | {".docx"}
    for name in ('shiki.mjs', 'temml.mjs', 'temml-bridge.mjs',
                 'shiki.LICENSE.txt', 'temml.LICENSE.txt', 'shiki.build.json', 'temml.build.json'):
        assert (SITE / 'tools/rich-markdown' / name).is_file() == summoned, name
    room = json.loads((SITE / 'tools/rich-markdown/python.json').read_text(encoding='utf-8'))      # 🐍 the room: this tool's module and its owners' files
    assert sorted(room) == ['ascii_artist.py', 'dragowing.py', 'ironlib/page_ooxml.py', 'ironlib/pptx_mapping.py', 'ironlib/slide_shell.json',
                            'ironlib/xlsx_ooxml.py', 'ironlib/xlsx_spec.py', 'ironlib/xml_structure.py', 'makimono_pyodide.py', 'markdown.py',
                            'pswlib/mathml.py', 'rich_markdown.py', 'rich_markdown_drawn.json',
                            'toon_format/LICENSE', 'toon_format/__init__.py', 'toon_format/_api.py',
                            'toon_format/_decoder.py', 'toon_format/_encoder.py', 'toon_format/_errors.py',
                            'toon_format/_text.py', 'vendor/tools/stdlib_min/plotly_min.py']
    assert room['rich_markdown.py'] == (ROOT / 'tools/rich_markdown.py').read_text(encoding='utf-8')
    assert all(room[f'ironlib/{name}'] == (ROOT / 'vendor/ironlib' / name).read_text(encoding='utf-8') for name in ('page_ooxml.py', 'pptx_mapping.py', 'slide_shell.json'))
    drawn = json.loads(room['rich_markdown_drawn.json'])                         # 🎨 every fence of the sample as the build drew it
    assert {key.partition('\n')[0] for key in drawn} == {'ascii-figure', 'dragowing-figure', 'mathml', 'toon', *(('latex', 'python') if summoned else ())}
    for name in ('LICENSE', '__init__.py', '_api.py', '_decoder.py', '_encoder.py', '_errors.py', '_text.py'):
        assert room[f'toon_format/{name}'] == (ROOT / 'vendor/toon_format' / name).read_text(encoding='utf-8')
    toon_drawn = {key.split('\n', 1)[1]: value for key, value in drawn.items() if key.startswith('toon\n')}
    assert len(toon_drawn) == 3
    assert any('<mfrac>' in value for value in toon_drawn.values())
    assert any('dragowing-figure' in value for value in toon_drawn.values())
    assert any('ascii-artist-card-diagram' in value for value in toon_drawn.values())
    for value in drawn.values():
        # PSWB's outer view removes nested title tags, including this grid's
        # hover-only SVG titles. All the remaining rendered markup must match.
        published = re.sub(r'<title>\d+ · (?:HIT|MISS)</title>', '', value)
        assert value in article or published in article
    # The two added examples must be real provider output, not escaped source
    # or manually drawn HTML. Check the exact stair geometry and shaded spans.
    import base64
    from xml.etree import ElementTree as ET

    wave_key, = [key for key in drawn if key.startswith('dragowing-figure\n') and '復元の完全性（模式）' in key]
    wave = json.loads(wave_key.split('\n', 1)[1])['args']
    assert wave['series'][0]['x'] == [-0.5, 0.5, None, 2.5, 4.5]
    assert wave['series'][1]['x'] == [0.5, 0.5, 2.5, 2.5, None, 4.5, 4.5, 5.5]
    assert wave['series'][1]['y'] == [0, 1, 1, 0, None, 0, 1, 1]
    assert [(s['x0'], s['x1']) for s in wave['shapes']] == [(0.5, 2.5), (4.5, 5.5)]
    encoded = re.search(r'src="data:image/svg\+xml;base64,([^"]+)"', drawn[wave_key])[1]
    svg = ET.fromstring(base64.b64decode(encoded))
    ns = '{http://www.w3.org/2000/svg}'
    red_paths = [p for p in svg.iter(ns + 'path') if p.get('stroke') == '#b91c1c']
    assert len(red_paths) == 2
    for path in red_paths:
        points = [tuple(map(float, p.split())) for p in re.split(r'[ML]', path.attrib['d']) if p.strip()]
        assert all(a[0] == b[0] or a[1] == b[1] for a, b in zip(points, points[1:]))
        assert any(a[0] == b[0] and a[1] != b[1] for a, b in zip(points, points[1:]))
    bands = [r for r in svg.iter(ns + 'rect') if r.get('fill') == '#dc2626']
    assert len(bands) == 2 and all(float(r.get('fill-opacity')) == 0.12 for r in bands)
    assert float(bands[0].get('width')) == pytest.approx(2 * float(bands[1].get('width')), abs=0.1)

    flow_key, = [key for key in drawn if key.startswith('ascii-figure\n') and 'ワークフローの部分再実行（模式）' in key]
    diagram = json.loads(flow_key.split('\n', 1)[1])['data']
    assert diagram['rows'] == [['input'], ['py', 'js'], ['rerun', 'restore'], ['join']]
    assert {(e['source'], e['target']) for e in diagram['edges']} == {
        ('input', 'py'), ('input', 'js'), ('py', 'rerun'), ('js', 'restore'),
        ('rerun', 'join'), ('restore', 'join')}
    assert all(label in drawn[flow_key] for label in ('入力・変更確認', '関連テスト再実行', '検証済み結果復元', '検証結果の統合'))
    assert 'ascii-artist-card-diagram' in drawn[flow_key]
    taxonomy = {json.loads(key.split('\n', 1)[1])['data']['title']: (json.loads(key.split('\n', 1)[1]), value)
                for key, value in drawn.items() if key.startswith('ascii-figure\n')}
    sets, shown = taxonomy['RCC-5の集合関係（模式）']
    relations = ['equal', 'proper_subset', 'proper_superset', 'overlap', 'disjoint']
    assert [child['data']['relation'] for child in sets['data']['figures']] == relations
    assert all(f'data-set-relation="{relation}"' in shown for relation in relations)
    assert shown.count('data-set-formula=""') == 5
    for title, expected in (
        ('概念束（模式）', {('all','string'), ('all','electronic'), ('string','both'), ('electronic','both')}),
        ('分類体系の変遷（模式）', {('a','a1'), ('a','a2'), ('b','bc'), ('c','bc')}),
        ('3つの専門体系（模式）', {('onto','tol'), ('onto','too')}),
    ):
        spec, shown = taxonomy[title]
        assert {(edge['source'], edge['target']) for edge in spec['data']['edges']} == expected
        assert 'ascii-artist-card-diagram' in shown
        assert all(node['label'] in shown for node in spec['data']['nodes'])
    assert all(name in article for name in ('アコースティックギター', 'エレキギター', 'シンセサイザー'))
    for provider in ('markdown', 'ascii_artist', 'DRAgoWing', 'Ironmate', 'PySaiyanWeBoo'):
        assert f'https://github.com/myon-bioinformatics/{provider}' in panel, provider


def _contents_of(article):
    """The 📑 目次 of an article: its link targets and labels, and the ids the article carries."""
    nav = re.search(r'<details class="rich-markdown-contents"><summary>📑 目次</summary><nav aria-label="目次">(.*?)</nav></details>', article, re.S)
    return nav and re.findall(r'<a href="#([^"]*)">([^<]*)</a>', nav[1]), re.findall(r'\sid="([^"]*)"', article)


def test_rich_markdown_published_contents_link_only_to_ids_inside_the_document():
    shell = (SITE / 'tools/index.html').read_text(encoding='utf-8')
    panel = re.search(r'<section id="rich-markdown"[^>]*><template>(.*?)</template>', shell, re.S)[1]
    article = re.search(r'<article[^>]*id="rich-markdown-document"[^>]*>(.*)</article>', panel, re.S)[1]
    assert article.startswith('<details class="rich-markdown-contents"><summary>📑 目次</summary>')       # static, closed, above the document
    assert '<details class="rich-markdown-contents" open' not in article and article.index('<h1 ') > article.index('</details>')
    links, ids = _contents_of(article)
    body = article[article.index('</details>'):]
    headings = re.findall(r'<h([1-6]) id="([^"]+)">(.*?)</h\1>', body)
    import markdown as md
    rich = _front()._rich_markdown()
    source = (ROOT / rich.SOURCE).read_text(encoding="utf-8")
    toc = md.table_of_contents(source, raw_html=True, reserved_ids=rich.RESERVED_IDS)
    assert toc and md.markdown_to_html(toc, raw_html=True) in article
    assert links and [ident for _, ident, _ in headings] == [ident for ident, _ in links]
    assert all(ident and ident in ids for ident, _ in links) and 'id=""' not in article
    assert ('手順と状態を並べる', '手順と状態を並べる') in links and ('tex-で書く', 'TeX で書く') in links
    every = re.findall(r'\sid="([^"]*)"', shell)
    assert [ident for ident, _ in links if every.count(ident) != 1] == []                  # no heading id is shared with the rest of the screen
    assert (links[0], links[-1]) == (('-リッチmarkdown', '📝 リッチMarkdown'), ('行列', '行列'))


def test_rich_markdown_contents_use_the_provider_across_raw_html():
    import markdown as md
    rich = _front()._rich_markdown()
    text = ('# 見出し\n\n# !!!\n\n# !!!\n\n## 😀\n\n'
            '<article markdown="1">\n\n### [リンク](https://example.com/) `c` & x\n\n#### 深い\n\n</article>\n\n'
            '## 浅い\n\n# 見出し\n\n<div id="見出し-1">raw</div>\n')
    made = rich.document_html(text)
    links, ids = _contents_of(made)
    assert links == [('見出し', '見出し'), ('リンク-c--x', 'リンク c &amp; x'), ('深い', '深い'),
                     ('浅い', '浅い'), ('見出し-2', '見出し')]
    assert len(ids) == len(set(ids)) and all(ident in ids for ident, _ in links)
    assert 'id=""' not in made and 'href="#"' not in made
    assert '<h1>!!!</h1>' in made and '<h2>😀</h2>' in made
    assert '<h1 id="見出し-2">見出し</h1>' in made and '<div id="見出し-1">raw</div>' in made
    assert made.split('</nav></details>', 1)[1] == md.markdown_to_html(
        text, raw_html=True, heading_ids=True, reserved_ids=rich.RESERVED_IDS)
    # Raw HTML headings and raw block text do not enter the Markdown contents.
    for odd in ('# a\n\n<h2>raw</h2>\n', '# a\n\n<h2 id="x">raw</h2>\n',
                '# a\n\n<div>\n# inside\n</div>\n'):
        assert _contents_of(rich.document_html(odd))[0] == [('a', 'a')], odd
    # Entity text no longer disables the whole contents; its target must resolve.
    links, ids = _contents_of(rich.document_html('# a &amp; b\n'))
    assert len(links) == 1 and links[0][0] in ids
    for none in ('', 'no heading\n', '# !!!\n\n## 😀\n', '<div>\n# inside\n</div>\n'):
        assert rich.document_html(none) == md.markdown_to_html(none, raw_html=True), none
    fenced = '# a\n\n```\n# b\n```\n'
    assert _contents_of(rich.document_html(fenced))[0] == [('a', 'a')]


def test_rich_markdown_typed_text_is_shown_with_its_contents_by_the_room(monkeypatch, tmp_path):
    """✍️ What the Pyodide room draws for typed text (``preview``) carries the same 目次 as the build's drawing."""
    rich = _front()._rich_markdown()
    room = json.loads((SITE / 'tools/rich-markdown/python.json').read_text(encoding='utf-8'))
    (tmp_path / 'rich_markdown_drawn.json').write_text(room['rich_markdown_drawn.json'], encoding='utf-8')
    monkeypatch.syspath_prepend(str(ROOT / 'vendor/dragowing'))
    monkeypatch.setattr(rich, '__file__', str(tmp_path / 'rich_markdown.py'))
    rich._drawn.cache_clear()
    try:
        typed = '# 試す\n\n## 二つ目\n\n# !!!\n\n<div class="ui-card">raw</div>\n\n```mathml\n<math><mi>z</mi></math>\n```\n'
        made = rich.preview(typed)
        links, ids = _contents_of(made)
        assert links == [('試す', '試す'), ('二つ目', '二つ目')] and all(ident in ids for ident, _ in links)
        assert made.index('</details>') < made.index('<h1 id="試す">') and '<h1>!!!</h1>' in made and '<math' in made
        assert 'rich-markdown-contents' not in rich.preview('本文だけ\n')
    finally:
        rich._drawn.cache_clear()


@pytest.mark.parametrize("raw, heading", [
    ("<p id='foo'>RAW-P</p>", "Foo"),                       # single quotes
    ("<p id=foo>RAW-P</p>", "Foo"),                         # no quotes
    ('<p id = "foo">RAW-P</p>', "Foo"),                     # spaces around =
    ('<p id="fo&#111;">RAW-P</p>', "Foo"),                  # an entity in the value
    ("<p id='f&#x6f;o'>RAW-P</p>", "Foo"),
    ("<hr id='rule'/>", "Rule"),                            # a self-closing element
    ('<div ID="up">x</div>', "Up"),                         # attribute names are case-insensitive
])
def test_rich_markdown_contents_see_every_form_of_a_raw_html_id(raw, heading):
    import markdown as md
    rich = _front()._rich_markdown()
    text = f"{raw}\n\n# {heading}\n\n## 残る\n"
    made = rich.document_html(text)
    links, _ = _contents_of(made)
    assert links == [(md.slugify(heading) + '-1', heading), ('残る', '残る')]
    assert f'<h1 id="{md.slugify(heading)}-1">{heading}</h1>' in made
    assert raw in made


def test_rich_markdown_contents_never_take_an_id_that_stands_before_the_document():
    import markdown as md
    from html.parser import HTMLParser
    rich = _front()._rich_markdown()
    shell = (SITE / 'tools/index.html').read_text(encoding='utf-8')

    class Order(HTMLParser):                       # every id of the published page in document order, templates included
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.ids = []
        def handle_starttag(self, tag, attrs):
            self.ids.extend(value for name, value in attrs if name == "id" and value)
        handle_startendtag = handle_starttag
    order = Order()
    order.feed(shell)
    before = order.ids[:order.ids.index('rich-markdown-document') + 1]      # up to and including the article itself
    assert set(before) <= rich.RESERVED_IDS <= set(order.ids) and len(before) == len(set(before))
    for ident in sorted(rich.RESERVED_IDS):
        text = f"# {ident.replace('-', ' ')}\n\n本文\n\n## 残る\n"
        made = rich.document_html(text)
        assert _contents_of(made)[0] == [(ident + '-1', ident.replace('-', ' ')), ('残る', '残る')], ident
    assert _contents_of(rich.document_html("# rich markdown document\n"))[0] == [
        ('rich-markdown-document-1', 'rich markdown document')]
    assert _contents_of(rich.document_html("# rich markdown live\n"))[0] == [
        ('rich-markdown-live-1', 'rich markdown live')]
    assert 'live.id = article.id' in rich.SCRIPT


def test_rich_markdown_blueprobe_static_and_editor_id_observations(monkeypatch):
    """Use BlueProbe's existing DOM observations, not a second ID validator."""
    checkout = ROOT / '.test-deps/blueprobe'
    if not (checkout / 'blueprobe.py').is_file():
        pytest.skip('BlueProbe standalone checkout is required (CI provisions its fixed SHA)')
    monkeypatch.syspath_prepend(str(checkout))
    import blueprobe

    rich = _front()._rich_markdown()
    monkeypatch.syspath_prepend(str(ROOT / 'vendor/dragowing'))
    monkeypatch.setattr(rich, '_drawn', lambda: {})
    typed = ('# Foo\n\n<div id="foo-1" markdown="1">\n\n## Foo\n\n</div>\n\n'
             '<p id="foo">raw</p>\n\n## Foo\n\n# rich markdown document\n\n# rich markdown live\n')
    static = rich.render_fragment(typed, build_time={}, with_toc=True)
    edited = rich.preview(typed)
    assert static == edited
    shell = (SITE / 'tools/index.html').read_text(encoding='utf-8')
    panel = re.search(r'<section id="rich-markdown"[^>]*><template>(.*?)</template>', shell, re.S)[1]
    published = re.search(r'<article[^>]*id="rich-markdown-document"[^>]*>(.*)</article>', panel, re.S)[1]
    expected = ['foo-2', 'foo-3', 'foo-4', 'rich-markdown-document-1', 'rich-markdown-live-1']
    # The independent published-source TOC contract above covers completeness.
    # For each fragment BlueProbe must see every heading once, in source order.
    for fragment, exact in ((published, None), (static, expected), (edited, expected)):
        report = blueprobe.references.observe(fragment)
        assert report['complete'] and not report['counts'].get('duplicate_id', 0), report
        assert not report['counts'].get('invalid_id', 0), report
        dom = blueprobe.HtmlTree(fragment)
        targets = [node.attributes['href'][1:] for node in dom.css('.rich-markdown-contents a')]
        headings = [node.attributes['id'] for node in dom.css('[id]') if node.tag in {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}]
        assert targets and len(set(targets)) == len(targets) and targets == headings
        if exact is not None:
            assert targets == exact
    # Negative control: a duplicate is detected by BlueProbe, not hidden.
    negative = blueprobe.references.observe(edited + '<p id="foo-2">duplicate</p>')
    assert negative['counts'].get('duplicate_id') == 1


def test_rich_markdown_toon_uses_pinned_codec_and_live_providers(monkeypatch):
    import ascii_artist as aa
    import markdown as md
    from pswlib.mathml import formula

    rich = _front()._rich_markdown()
    codec = rich._toon_codec()
    assert Path(codec.__file__).resolve() == ROOT / 'vendor/toon_format/__init__.py'
    monkeypatch.syspath_prepend(str(ROOT / 'vendor/dragowing'))
    import dragowing as dw
    monkeypatch.setattr(rich, '_drawn', lambda: {})
    source = (ROOT / 'docs/rich-markdown.md').read_text(encoding='utf-8')
    bodies = re.findall(r'^\x60\x60\x60toon\n(.*?)^\x60\x60\x60
    """💾 The kept files are made from the typed Markdown alone: the 目次 and the heading ids are only on the screen."""
    import base64, hashlib, io, zipfile
    monkeypatch.syspath_prepend(str(ROOT / 'vendor'))
    rich = _front()._rich_markdown()
    typed = ('# 目次の確認\n\n## 手順\n\n本文 **太字**\n\n| 項目 | 値 |\n| --- | --- |\n| a | 1 |\n| b | 2 |\n\n# !!!\n\n## 😀\n\n'
             '<div class="ui-card">raw</div>\n\n```json\n{"a": 1}\n```\n')
    # taken from the same call before the 目次 existed (and again after markdown moved to 30f0724f): the Office files by what they contain
    kept = {'markdown': ('目次の確認.md', 'text/markdown;charset=utf-8', '6be5cb45965bf182cb091cfd194bfb41886cac255ab7114f9c35520c47c81f92'),
            'txt': ('目次の確認.txt', 'text/plain;charset=utf-8', '6be5cb45965bf182cb091cfd194bfb41886cac255ab7114f9c35520c47c81f92'),
            'csv': ('目次の確認.csv', 'text/csv;charset=utf-8', '97d862141ab0a70b4a4128b995fe1b03dd3f035e3006dafe8d7f2c0542771d25'),
            'json': ('目次の確認.json', 'application/json;charset=utf-8', '5e36b6560513586ced65eca0e8b025fe88edbcab82ba2cb67a5fcb2d7b202383'),
            'docx': ('目次の確認.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                     '2499f2c31f5e531e3a2a4c10b019878cff6127e17b70aef3011e2f96786741f5'),
            'pptx': ('目次の確認.pptx', 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
                     'd9ae4af6ff4f3da150e2cbae4c77946768832f9af3b92c3adafd67cd179196e5'),
            'xlsx': ('目次の確認.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                     'dd7ef95678a810cd44b8c8d140caa1bea6bbc50e9ab3e39be09bceace57ae7d4')}
    for kind, (name, mime, digest) in kept.items():
        made = rich.saved(kind, typed, '2026-01-02T03:04:05Z')
        data = base64.b64decode(made['base64'])
        if kind in ('docx', 'pptx', 'xlsx'):
            with zipfile.ZipFile(io.BytesIO(data)) as package:
                digest_of = hashlib.sha256()
                for part in sorted(package.namelist()):
                    digest_of.update(part.encode() + b'\0' + hashlib.sha256(package.read(part)).digest())
                assert not any(b'rich-markdown-contents' in package.read(part) for part in package.namelist())
            actual = digest_of.hexdigest()
        else:
            actual = hashlib.sha256(data).hexdigest()
        assert (made['name'], made['type'], actual) == (name, mime, digest), kind
    assert base64.b64decode(rich.saved('markdown', typed, '')['base64']).decode('utf-8') == typed


# ═══ 🔗 portal links ══════════════════════════════════════════════════════════════════════════════════════

EXPECTED_PAGES = {
    "https://myon-bioinformatics.github.io/PySaiyanWeBoo/",
    # Other repositories' Pages (each checked to load on 2026-11-13): usage guides.
    "https://myon-bioinformatics.github.io/markdown/",
    *(f"https://myon-bioinformatics.github.io/{name}/" for name in
      ("Aoi", "NagoyAction", "FluidFullSpeedSimulation", "xprobe", "gh_identity", "yourself", "cli_args", "ascii_artist")),
}

class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])

def test_the_restore_spell_of_both_pages_carries_this_sites_settings_and_nothing_else():
    """📜 ⚙️'s 復活の呪文 is the same on the front page and the 🧰 screen (one scope, one list), so a spell from either is cast on the
    other: 🎨 💻⇄📱 🌐 ⭐ the view, 📍 the pins and every area of the world (each ``data-ui-world="map"`` the screen carries), read
    from what the pages write; the checklists' drafts stay out (their own 📤 JSON)."""
    found = {}
    for name in ("index.html", "tools/index.html"):
        page = (SITE / name).read_text(encoding="utf-8")
        config = re.findall(r'data-spell-config="([^"]+)"', page)
        assert len(config) == 1, name
        found[name] = json.loads(config[0].replace("&quot;", '"'))
    spell, screen = found["index.html"], (SITE / "tools/index.html").read_text(encoding="utf-8")
    assert found["tools/index.html"] == spell and spell["scope"] == "myon-portfolio" and len(set(spell["keys"])) == len(spell["keys"])
    areas = re.findall(r'<section class="ui-world ui-world-map" id="([a-z-]+)" data-ui-world="map"', screen)
    pins = re.findall(r'data-pins="([^"]+)"', screen)
    assert areas and pins and {f"ui-world:{area}" for area in areas} | set(pins) <= set(spell["keys"])
    adventures = re.findall(r'<section class="ui-world ui-world-map" id="([a-z-]+)" data-ui-world="map"[^>]*\sdata-rpg[\s>]', screen)
    assert adventures and {f"ui-world-rpg:{area}" for area in adventures} <= set(spell["keys"])   # 🧙 each adventure too
    assert {"pswb-theme", "pswb-labels", "ui-chrome:tools-chrome", "site:view-mode", "portfolio-world:favorites/1"} <= set(spell["keys"])
    assert not any(key.startswith(("portfolio/chat/", "ui-chat:")) for key in spell["keys"])


def test_portal_exposes_expected_pages():
    parser = LinkParser()
    parser.feed((SITE / "index.html").read_text(encoding="utf-8"))
    assert "tools" in parser.ids
    assert EXPECTED_PAGES <= set(parser.links)
    assert {"./tools/#listen", "./tools/#slide-studio", "./tools/#simulation"} <= set(parser.links)
    assert "./tools/#flow" not in parser.links
    shell = (SITE / "tools/index.html").read_text(encoding="utf-8")
    assert re.search(r'<section\b[^>]*\bid="simulation"[^>]*\bdata-ui-view\b', shell) or re.search(r'<section\b[^>]*\bdata-ui-view\b[^>]*\bid="simulation"', shell)
    assert not re.search(r'<section\b[^>]*\bid="flow"(?:\s|>)', shell)   # 🧰 #panels of the one screen, from the site
    assert "./tools/#browser-tools" not in parser.links                          # 🎵 the music studio took that page's place


def test_readme_lists_every_card_as_the_cards_say():
    """🧰 README's table of the tools is the cards' (``tools_readme``, written by --refresh-lock between its marks): a new card is a new
    row, with what it does, who makes it and its links."""
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    start, end = (readme.index(mark) for mark in PAGES.README_TOOLS)
    assert readme[start + len(PAGES.README_TOOLS[0]):end].strip() == PAGES.tools_readme(), 'run: python scripts/project_pages.py --refresh-lock'
    assert PAGES.tools_readme().count('\n| ') == len(PAGES._front_module().PORTAL) + 1


def test_one_card_places_a_tool_everywhere(monkeypatch):
    """🧰 One card is all a tool needs: the function it names (``make``) makes its #panel and the files it brings, and the screen's
    view, 🚪, 🏠, the board and README's row follow from the card; what it records (``record``) runs with every card's at deploy
    time (``--record``), each best effort; a maker that takes ``output`` is made from that recording when the site is built."""
    import pysaiyanweboo as ui
    page = lambda text: f'<!doctype html><html><head><title>T</title></head><body><main><p>{text}</p></main></body></html>'
    monkeypatch.setitem(vars(PAGES), 'trial_panel', lambda ui: {'tools/#trial': page('🧪'), 'tools/trial/data.json': '{}'})
    monkeypatch.setitem(vars(PAGES), 'trial_record', lambda output: ['🧪 recorded'])
    monkeypatch.setitem(vars(PAGES), 'trial_late', lambda ui, output: page(f'📼 {output}'))
    monkeypatch.setitem(vars(PAGES), 'broken_record', lambda output: 1 / 0)
    monkeypatch.setattr(PAGES, 'record_guide_demos', lambda output: ['🎞 demos'])
    monkeypatch.setattr(PAGES, 'record_tools', lambda output: ['🧰 built'])
    cards = [{'title': '🧪 試し', 'id': 'trial', 'text': '一枚で置かれる。', 'links': [('開く →', './tools/#trial')], 'make': 'trial_panel', 'record': 'trial_record'},
             {'title': '📼 記録から', 'id': 'late', 'text': '記録から作る。', 'links': [('開く →', './tools/#late')], 'make': 'trial_late', 'record': 'broken_record'}]
    monkeypatch.setattr(PAGES._front_module(), 'PORTAL', cards)
    assert PAGES.card_parts(ui) == {'tools/#trial': page('🧪').encode(), 'tools/trial/data.json': b'{}'}       # 🔒 hash-locked
    assert PAGES.card_parts(ui, Path('out'), recorded=True) == {'tools/#late': page('📼 out').encode()}      # 📼 made at build
    assert PAGES.record(Path('out')) == ['🎞 demos', '🧪 recorded', '⏸ broken_record: ZeroDivisionError', '🧰 built']
    assert [place['href'] for place in PAGES.tools_places()] == ['../tools/#trial', '../tools/#late']       # 🚪
    assert '| 🧪 試し | 一枚で置かれる。 | このサイト | — | [開く](https://myon-bioinformatics.github.io/tools/#trial) |' in PAGES.tools_readme()
    cards[0]['from'] = ['CanonicalCore', 'DomainTool']
    assert '| 🧪 試し | 一枚で置かれる。 | このサイト | CanonicalCore · DomainTool | [開く](https://myon-bioinformatics.github.io/tools/#trial) |' in PAGES.tools_readme()
    shell = PAGES.render_shell(ui, {'tools/#trial': (page('🧪').encode(), None)}).decode()
    assert '<section id="trial" data-ui-view data-title="🧪 試し"' in shell and 'href="#trial"' in shell        # 🏠 and its view
    monkeypatch.setitem(vars(PAGES), 'trial_panel', lambda ui: {'tools/#other': page('🧪')})
    with pytest.raises(ValueError, match='one #panel, named as the card'):
        PAGES.card_parts(ui)


def test_the_service_catalog_names_where_the_cards_place_their_tools():
    """🧰 A card is where its tool is (tools/#<id>, a #panel of the screen); services.json, which other repositories read, names the
    same places, and a relative's shortcut (the heatmap's to 🖼️) is no second door."""
    services = json.loads((ROOT / 'services.json').read_text(encoding='utf-8'))['services']['projects']
    assert 'browserTools' not in services['Ironmate']                           # 🎵 no card of its own any more
    assert set(services['Ironmate']) == {'slides'}
    for project, endpoint, card in (('Ironmate', 'slides', 'slide-studio'),):
        assert services[project][endpoint]['url'] == f'https://myon-bioinformatics.github.io/tools/#{card}', (project, endpoint)
        assert any(c['id'] == card and c['links'][0][1] == f'./tools/#{card}' for c in PAGES._front_module().PORTAL), card
    doors = [place['href'] for place in PAGES.tools_places('../../')]
    assert doors.count('../../tools/#slide-studio') == 1


def test_every_active_repository_with_pages_is_one_tap_away():
    """🌐 api/repos.json (has_pages) owns the Pages roots: each project card links its repository's own Pages (🧰 Tools has no
    list of them, and no portfolio copy of a repository's page)."""
    catalog = json.loads((ROOT / "api/repos.json").read_text())
    pages = {repo["name"]: repo["pages"] for repo in catalog["repos"] if repo.get("pages") and not repo.get("archived")}
    assert len(pages) >= 20 and all(url.startswith("https://myon-bioinformatics.github.io/") and url.endswith("/") for url in pages.values())
    page = (SITE / "index.html").read_text(encoding="utf-8")
    assert page.count('class="ui-button project-pages"') == len(pages)                         # one 🌐 on each project card
    assert 'id="guides"' not in page and "tools/projects/" not in page and not (SITE / "tools/projects").exists()
    archived = [repo["name"] for repo in catalog["repos"] if repo.get("archived")]
    assert not any(f"github.io/{name}/" in page for name in archived)                          # archived repositories leave the portal


def test_public_guide_demos_reuse_original_bytes_and_tabs(tmp_path):
    import hashlib
    import pysaiyanweboo as ui
    source = tmp_path / "source"
    (source / "docs").mkdir(parents=True)
    (source / "api").mkdir()
    name, revision = "Example", "a" * 40
    pages = "https://myon-bioinformatics.github.io/Example/"
    (source / "api/repos.json").write_text(json.dumps({"repos": [{"name": name, "pages": pages}]}))
    (source / PAGES.GUIDE_DEMO_SOURCES).write_text(json.dumps(
        {"repository": name, "revision": revision, "published_prefix": "demos/",
         "source_prefix": "docs/evidence/", "count": 2}) + "\n")
    gif = b"GIF89a" + b"\x01\x00\x01\x00\x00\x00\x00"
    spec = {"blocks": [{"type": "tabs", "id": "guide", "tabs": [
        {"label": "🎞 GIF デモ", "blocks": [{"type": "card", "blocks": [
            {"type": "image", "src": "./demos/first.gif", "alt": "First <demo>"},
            {"type": "image", "src": "./demos/second.gif", "alt": "Second"}]}]},
        {"label": "🔬 検証ガイド", "blocks": [{"type": "image", "src": "./demos/ignored.gif"}]}]}]}
    fetched = []
    def fetch(url, limit, mime):
        fetched.append(url)
        assert url.startswith(f"https://raw.githubusercontent.com/myon-bioinformatics/{name}/{revision}/")
        return json.dumps(spec).encode() if mime == "application/json" else gif
    output = tmp_path / "site"
    assert PAGES.record_guide_demos(output, source, fetch=fetch) == ["🎞 Example: 2 original GIFs @ aaaaaaa"]
    rows = PAGES.recorded_guide_demos(output)
    assert len(rows) == 2 and len(fetched) == 3
    assert all(row["sha256"] == hashlib.sha256(gif).hexdigest() for row in rows)
    assert fetched[1].endswith("/docs/evidence/first.gif")
    assert (output / rows[0]["file"]).read_bytes() == gif
    markup = _front().guide_demo_gallery(ui, [{"name": name, "pages": pages}], rows)
    assert 'id="guide-demos"' in markup and markup.count('class="ui-tab-input"') == 2
    assert "First &lt;demo&gt;" in markup and markup.count(f'href="{pages}"') == 2
    assert _front().guide_demo_gallery(ui, [], rows) == ''
    # A bad or escaped source is not published, even if one earlier asset was valid.
    spec["blocks"][0]["tabs"][0]["blocks"][0]["blocks"][1]["src"] = "./demos/../bad.gif"
    assert PAGES.record_guide_demos(output, source, fetch=fetch)[0].startswith("⏸")
    assert PAGES.recorded_guide_demos(output) == []
    spec["blocks"][0]["tabs"][0]["blocks"][0]["blocks"][1]["src"] = "./demos/second.gif"
    PAGES.record_guide_demos(output, source, fetch=fetch)
    (output / rows[0]["file"]).write_bytes(gif[:-1] + b"\x01")
    with pytest.raises(ValueError, match="changed guide demo"):
        PAGES.recorded_guide_demos(output)


def test_transferred_guide_demos_publish_without_network_and_reject_changed_bytes(tmp_path):
    import hashlib
    source, output = tmp_path / "source", tmp_path / "site"
    (source / "docs").mkdir(parents=True)
    (source / "api").mkdir()
    name, revision = "Example", "a" * 40
    (source / "api/repos.json").write_text(json.dumps({"repos": [{"name": name, "pages": "https://example.test/"}]}))
    gif = b"GIF89a" + b"\x01\x00\x01\x00\x00\x00\x00"
    file = source / PAGES.GUIDE_DEMO_DIR / "example/01.gif"
    file.parent.mkdir(parents=True)
    file.write_bytes(gif)
    blob_sha = hashlib.sha1(f'blob {len(gif)}\0'.encode() + gif, usedforsecurity=False).hexdigest()
    entry = {"source": "docs/demo.gif", "label": "Demo", "bytes": len(gif), "blob_sha": blob_sha}
    (source / PAGES.GUIDE_DEMO_SOURCES).write_text(json.dumps(
        {"repository": name, "revision": revision, "count": 1, "stored": [entry]}) + "\n")
    stale = output / PAGES.GUIDE_DEMO_DIR / "example/02.gif"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(gif)
    evidence = output / "docs/evidence/browser.gif"
    evidence.parent.mkdir(parents=True)
    evidence.write_bytes(gif)
    def no_network(*args):
        pytest.fail("transferred original must not be fetched")
    PAGES.record_guide_demos(output, source, fetch=no_network, local_only=True)
    rows = PAGES.recorded_guide_demos(output)
    assert len(rows) == 1 and rows[0]["blob_sha"] == blob_sha
    assert (output / rows[0]["file"]).read_bytes() == gif
    assert not stale.exists() and evidence.read_bytes() == gif
    assert file.read_bytes() == gif
    file.write_bytes(gif[:-1] + b"\x01")
    with pytest.raises(ValueError, match="local guide demo integrity failed"):
        PAGES.record_guide_demos(output, source, fetch=no_network, local_only=True)


def test_public_guide_demo_source_inventory():
    rows = [json.loads(line) for line in (ROOT / PAGES.GUIDE_DEMO_SOURCES).read_text().splitlines()]
    assert len(rows) == 10 and sum(row["count"] for row in rows) == 59
    assert len({row["repository"] for row in rows}) == len(rows)
    assert all(re.fullmatch(r"[0-9a-f]{40}", row["revision"]) for row in rows)
    stored = {f'{row["repository"].lower()}/{i:02d}.gif'
              for row in rows for i, _ in enumerate(row.get("stored", []), 1)}
    assert len(stored) == 8
    assert stored == {p.relative_to(ROOT / PAGES.GUIDE_DEMO_DIR).as_posix()
                      for p in (ROOT / PAGES.GUIDE_DEMO_DIR).rglob("*.gif")}
    published = PAGES.recorded_guide_demos(SITE)
    assert {row["file"].removeprefix(PAGES.GUIDE_DEMO_DIR + "/") for row in published} == stored


def test_front_page_shows_only_the_moving_samples_this_build_recorded(tmp_path):
    """🎥 A card carries its repository's sample only when the deploy recorded it (media/pages/<name>.gif), linked to its Pages."""
    front = _front()
    catalog = json.loads((ROOT / "api/repos.json").read_text())
    with_pages = [repo["name"] for repo in catalog["repos"] if repo.get("pages") and not repo.get("archived")]
    assert "media/pages/" not in (SITE / "index.html").read_text(encoding="utf-8")             # nothing recorded, nothing shown
    page = front.document(ROOT, samples=frozenset({with_pages[0].lower(), "no-such-repository"}))
    assert page.count('class="project-sample"') == 1
    assert f'<a class="project-sample" href="https://myon-bioinformatics.github.io/{with_pages[0]}/"><img src="./media/pages/{with_pages[0].lower()}.gif"' in page
    (tmp_path / "media/pages").mkdir(parents=True)
    (tmp_path / "media/pages" / f"{with_pages[1].lower()}.gif").write_bytes(b"GIF89a")
    assert PAGES.recorded_samples(tmp_path) == {with_pages[1].lower()}
    # 🧭 this portfolio's own card too (--record-samples records every Pages of api/repos.json, this one included)
    assert PAGES.pages_urls(ROOT)["myon-bioinformatics.github.io"] == "https://myon-bioinformatics.github.io/"
    own = front.document(ROOT, samples=frozenset({"myon-bioinformatics.github.io"}))
    assert ('<a class="project-sample" href="https://myon-bioinformatics.github.io/">'
            '<img src="./media/pages/myon-bioinformatics.github.io.gif"') in own
    (tmp_path / "media/pages/myon-bioinformatics.github.io.gif").write_bytes(b"GIF89a")           # the dots stay in the name
    assert "myon-bioinformatics.github.io" in PAGES.recorded_samples(tmp_path)


def test_a_tools_card_shows_its_moving_sample_and_the_picture_opens_the_tool(tmp_path):
    """🎥 A 🧰 Tools card carries its sample only when the deploy recorded it (media/pages/tools/<id>.gif); the picture is a link to
    the card's first page, as on a 🚀 Projects card. Every card has an id, so every card can have one (🧭 the dashboard on another
    repository's Pages too). With its picture, a card keeps its links in words only when it opens several pages of a kind."""
    from html import escape as html_escape
    front = _front()
    ids = [card["id"] for card in front.PORTAL]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"[a-z][a-z0-9-]*", key) for key in ids)
    assert "project-sample" not in front.portal_cards() and "media/pages/tools/" not in (SITE / "index.html").read_text(encoding="utf-8")
    plain = front.portal_cards()
    assert all(f'<a href="{html_escape(href)}">{html_escape(label, quote=False)}</a>' in plain for card in front.PORTAL for label, href in card["links"])
    cards = front.portal_cards(frozenset({"tools/gif", "tools/operations", "tools/maps", "gif", "tools/no-such-tool"}))
    assert cards.count('class="project-sample"') == 3
    assert '<a href="./tools/#gif">' not in cards and '<a href="./tools/#simulation">開く →</a>' in cards        # one page: the picture; no picture: the words
    assert '<a class="project-sample" href="./tools/#maps">' in cards and '<a href="./tools/#maps">' not in cards   # 📍 real coordinates: one page
    worlds = front.portal_cards(frozenset({"tools/worlds"}))                                               # 🪐 walked places: relatives stay side by side
    spaces = PAGES.load_module('world_shell', 'scripts/world_shell.py').SPACES                             # every space of the world, as it names them
    assert {'world', 'school', 'tokyo', 'london', 'paris', 'osaka', 'nagoya'} == set(spaces) and next(iter(spaces)) == 'world'
    places = {name: label for name, (_, label) in spaces.items()} | {'overworld-spot-real-gate': '📷 実空間×仮想'}   # 📷 the camera floor, by its first spot
    assert ('<a class="project-sample" href="./tools/#worlds"><img src="./media/pages/tools/worlds.gif"' in worlds and '<a href="./tools/#worlds">開く →</a>'
            + ''.join(f'<a href="./tools/#{name}">{label} →</a>' for name, label in list(places.items())[1:]) + '</article>' in worlds)
    area = next(card for card in front.PORTAL if card['id'] == 'worlds')                                    # nothing of it is written by hand:
    assert area['text'].endswith(' '.join(label.split(' ')[0] for label in places.values()))               # its emoji are the places'
    names = PAGES._world().WORLD_TEXT.values()                                                              # 🌐 and their names world.py's
    assert all(area['words'][ja] == list(row) for ja, *row in names if ja in {'パラレル東京', '実空間×仮想'})
    assert all(area['words'][name] == [english] * 10 for name, english in (
        ('Quiz School', 'Quiz School'), ('せやかて大阪', 'Seyakate Osaka'), ('世界の尾張', 'World of Owari')))   # proper names: the world's label_en
    said, written = PAGES.tools_words(), re.compile(r'[\u3040-\u30ff\u4e00-\u9fff]')                       # 🚪 no row or heading is left in Japanese
    assert not {name for door in PAGES.front_doors() for name in (*(h.partition(' ')[2] for h in door.get('path', [])), door['label'])
                if written.search(name) and name not in said}
    world_said = said.keys() | {row[0] for row in names}                                                    # 🛗 nor an area or a floor of the lift
    lift_names = {re.sub(r'^\W+ ', '', label) for place in front._tree for label in (place['label'], *(floor['label'] for floor in place['floors']))}
    assert not {name for name in lift_names if written.search(name) and name not in world_said}
    doors = {place['id']: place['label'] for place in PAGES.tools_places()}                                # 🚪 a row each, under the place's own emoji
    assert doors['worlds'] == '🪐 仮想・拡張エリア' and all(doors[name] == label for name, label in list(places.items())[1:])
    assert 'camera' not in doors and './tools/#camera' not in worlds
    assert all(len(card["text"]) <= 70 for card in front.PORTAL)                # 📝 short
    assert all(len(tool["text"]) <= 70 for tool in front.portal_tools())
    assert all(card.get("text_en") for card in front.PORTAL if card["text"])
    assert all(tool.get("text_en") for tool in front.portal_tools() if tool["text"])
    assert 'data-texts=' in plain and '🧩 Sources:' in plain
    holders = [card for card in front.PORTAL if "with" in card]                 # 🗂 a card may hold tools: one card on the shelf, a #panel each
    assert [(card["id"], [tool["id"] for tool in card["with"]]) for card in holders] == [
        ("documents", ["rich-markdown", "html-import", "format-lab"])]
    for card in front.PORTAL:                                                   # 🔗 開く → its own #panel first, then each tool it holds, by name
        own = [("開く →", f"./tools/#{card['id']}")] if "make" in card or "build" in card else []
        held = card.get('with', ())
        entry = [('開く →', f"./tools/#{held[0]['id']}")] if held else []
        assert card['links'][:len(own or entry)] == (own or entry) and (own or entry), card['id']
    tools = front.portal_tools()                                                # 🧰 every tool once, whoever shows it; no card is a tool twice
    assert len({tool["id"] for tool in tools}) == len(tools) == 14 and len(front.PORTAL) == 12
    assert "documents" not in {tool["id"] for tool in tools} and not any("with" in tool for card in holders for tool in card["with"])
    assert set(holders[0]["words"]) >= {"文書生成工房", "リッチMarkdown", "HTML文書取込", "形式変換・検証"} and "テスト結果" in next(card for card in front.PORTAL if card["id"] == "chat")["words"]
    assert holders[0]["from"] == ("markdown", "ascii_artist", "DRAgoWing", "Ironmate", "PySaiyanWeBoo", "myon-bioinformatics")
    rows = {place["id"]: place for place in PAGES.tools_places()}               # 🚪 a held tool is a place under its own name and text
    assert rows["rich-markdown"]["label"] == "📝 リッチMarkdown" and not {"html-import", "format-lab", "documents", "test-report"} & rows.keys()
    assert "テスト結果" in rows["chat"]["text"]
    workshop = front.portal_card_html(holders[0])
    assert "文書生成工房" in workshop and "出どころ:" not in workshop and workshop.count("<a href=") == 1
    assert 'href="./tools/#rich-markdown"' in workshop and "#html-import" not in workshop and "#format-lab" not in workshop
    titles = [card["title"] for card in front.PORTAL]                          # 🏷️ one name each: an emoji, then its words
    assert len(set(titles)) == len(titles) and all(re.fullmatch(r"\S+ \S.*", title) and not title[0].isalnum() for title in titles)
    everything = front.portal_cards(frozenset(f"tools/{key}" for key in ids))
    several = [card for card in front.PORTAL if len(card["links"]) > 1]
    assert everything.count('class="project-sample"') == len(ids) and several
    assert everything.count("<a href=") == sum(len(card["links"]) for card in several)
    assert ('<h3 id="gif">🎞 GIF工房</h3><a class="project-sample" href="./tools/#gif"><img src="./media/pages/tools/gif.gif" '
            'alt="🎥 🎞 GIF工房" loading="lazy" width="240" height="456"></a><p>') in cards
    assert '<a class="project-sample" href="./tools/#operations"><img src="./media/pages/tools/operations.gif"' in cards
    samples = PAGES.tools_samples()                                              # what --record-samples opens: every page of the card, on the site
    assert list(samples) == [f"tools/{key}" for key in ids] and samples["tools/gif"] == (["https://myon-bioinformatics.github.io/tools/#gif"], "🎞 GIF工房")
    assert all(url.startswith("https://myon-bioinformatics.github.io/") for urls, _ in samples.values() for url in urls)
    assert [url.rpartition("#")[2] for url in samples["tools/worlds"][0]] == ["worlds", *list(places)[1:]]   # 🪐 a frame per place
    assert [len(urls) for urls, _ in samples.values()] == [len(card["links"]) for card in front.PORTAL]
    (tmp_path / "media/pages/tools").mkdir(parents=True)
    (tmp_path / "media/pages/tools/gif.gif").write_bytes(b"GIF89a")
    (tmp_path / "media/pages/aoi.gif").write_bytes(b"GIF89a")
    assert PAGES.recorded_samples(tmp_path) == {"tools/gif", "aoi"}
    page = PAGES.render_front(ROOT, PAGES.recorded_samples(tmp_path))["index.html"].decode("utf-8")
    assert page.count('<img src="./media/pages/tools/') == 1 and '<img src="./media/pages/tools/gif.gif"' in page


def test_tool_route_emoji_are_unique_and_round_trip_without_browser():
    import pysaiyanweboo as ui

    front = _front()
    places = PAGES.tools_places('./')
    doors = {door['href']: door for door in PAGES.front_doors()}
    pages = [{'emoji': '🏠', 'href': './index.html#tools'}]
    for place in places:
        emoji = place['label'].partition(' ')[0]
        assert ui.emoji_key(doors[place['href']]['emoji']) == ui.emoji_key(emoji), place
        pages.append({'emoji': emoji, 'href': place['href']})

    # A route is named by one normalized emoji, not a generic external-link icon.
    # Repeated decoration or the same destination elsewhere is not a new route.
    settings = ui.chrome_rows_of(front.rows(ui))['settings']
    marks = [page['emoji'] for page in pages]
    marks += list(front.LINKS)
    marks += [row['label'].partition(' ')[0] for menu in front.LINKS.values() for row in menu['links']]
    marks += [row['label'].partition(' ')[0] for row in settings]
    keys = [ui.emoji_key(mark) for mark in marks]
    assert len(keys) == len(set(keys)), {key: [mark for mark in marks if ui.emoji_key(mark) == key]
                                        for key in keys if keys.count(key) > 1}
    for target in pages[1:]:
        emoji = ui.emoji_key(target['emoji'])
        assert ui.emoji_path(f'🏠 ↔ {emoji}', pages) == [pages[0]['href'], target['href'], pages[0]['href']]
    # Distinct public world areas have distinct normalized marks. The village's
    # panel entry is the 🪐 card; repeated decoration is not another route.
    shell = PAGES.load_module('world_shell', 'scripts/world_shell.py')
    world = PAGES._world()
    assert shell._space_index(shell.SPACE_GROUPS) == shell.SPACES
    assert list(shell.SPACES) == ['world', 'school', 'tokyo', 'london', 'paris', 'osaka', 'nagoya']
    labels_by_href = {place['href']: place['label'] for place in places}
    for route, (spec, label) in shell.SPACES.items():
        if route != 'world':
            assert labels_by_href[f'./tools/#{route}'] == label
        if spec == 'cities':
            assert [ui.emoji_key(mark) for mark, tool in world.EXAMPLES[spec]['tools'].items()
                    if tool.get('floor') == route] == [ui.emoji_key(label.partition(' ')[0])]


def test_flow_lab_links_provider_demos_without_regenerating_them(tmp_path):
    """The FFSS README owns demos; Portfolio retains the lab and every static figure."""
    import pysaiyanweboo as ui
    ffss, dragowing = tmp_path / "ffss", tmp_path / "dragowing"
    ffss.mkdir(); dragowing.mkdir()
    (ffss / "fluidfullspeedsimulation.py").write_text(
        "import sys, pathlib, json\n"
        "HUB_FLOWS = {'gold': {'icon': '🪙', 'unit': 't'}}\n"
        "export_ttl = lambda kind: '<urn:ffss:tank:vault> <urn:ffss:field:volume> 128.0 .\\n'\n"
        "a = sys.argv[1:]\n"
        "if not a: pass                                                # 🏛️ imported by name (the lab's circuits)\n"
        "elif a[0] == 'run': pathlib.Path(a[a.index('--jsonl') + 1]).write_text('{\"id\": \"%s\", \"run\": \"x\"}\\n' % a[1])\n"
        "else: raise AssertionError('unexpected FFSS command: ' + repr(a))\n", encoding="utf-8")
    (dragowing / "dragowing.py").write_text(
        "import sys, pathlib\n"
        "a = sys.argv[1:]\n"
        "assert pathlib.Path(a[a.index('--ffss') + 1]).read_text().count('\\n') == 3   # E30, E31 and E32 records\n"
        "svg = pathlib.Path(a[a.index('--out') + 1]) / 'svg'; svg.mkdir(parents=True)\n"
        "for f in ('F03_losses', 'F09_blood-flow'): (svg / (f + '.svg')).write_text('<svg/>')\n", encoding="utf-8")
    (ffss / "fluidlib").mkdir()
    for name in ("__init__.py", "moniac_engine.py", "fixedq.py", "fluids.py"):
        (ffss / "fluidlib" / name).write_text(f"# {name}\n", encoding="utf-8")
    receipt = PAGES.collect_flow(tmp_path / "site", ffss, dragowing, {"ffss": "a" * 40, "dragowing": "b" * 40})
    assert receipt["presets"] == [{"label": "🏛️ 🪙 gold", "ttl": '<urn:ffss:tank:vault> <urn:ffss:field:volume> 128.0 .\n'
                                   '<urn:ffss:spec> <urn:ffss:field:icon> "🪙" .\n<urn:ffss:spec> <urn:ffss:field:title> "gold" .\n'
                                   '<urn:ffss:spec> <urn:ffss:field:unit> "t" .\n'}]
    python = json.loads((tmp_path / "site/media/flow/python.json").read_text(encoding="utf-8"))
    assert receipt["python"] == sorted(python) == [
        "dragowing.py", "flow_lab.py", "fluidlib/__init__.py", "fluidlib/fixedq.py", "fluidlib/fluids.py", "fluidlib/moniac_engine.py",
    ]
    assert python["fluidlib/moniac_engine.py"] == "# moniac_engine.py\n"
    assert python["flow_lab.py"] == (ROOT / "scripts/flow_lab.py").read_text(encoding="utf-8")   # 🐍 the page runs this file
    assert receipt["schema"] == "flow-lab/4" and "demos" not in receipt
    assert receipt["figures"] == ["F03_losses", "F09_blood-flow"]
    assert sorted(p.name for p in (tmp_path / "site/media/flow").iterdir()) == [
        "F03_losses.svg", "F09_blood-flow.svg", "python.json", "receipt.json"]
    rendered = PAGES.render_flow(ui, tmp_path / "site")
    page = rendered["tools/#simulation"].decode()                                            # 🧰 a #panel, built for tools/
    assert 'id="workbench"' in page and "/flow/rig.mjs" not in page and "knowledge-" not in page   # 🏛️ one lab, no JS file of its own
    assert 'href="https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/' + "a" * 40 + '/README.md"' in page
    assert '#records' not in page and 'records.md' not in page and "⏸" not in page
    config = json.loads(page.partition('data-pylab-config>')[2].partition("</script>")[0])      # 🐍 PySaiyanWeBoo's pylab desk
    assert config["module"] == "flow_lab" and "data-ui-pylab" in page and "bindPylab(root, {pythonRoom, startTask})" in page
    assert config["sources"] == "../media/flow/python.json" and config["pyodide"] == PAGES._chat().RUNTIME["pyodide"]
    assert config["renderer"] == PAGES.FLOW_RENDERER and config["renderer_options"] == PAGES.FLOW_RENDERER_OPTIONS
    # The shared PSWB component owns the controls, not Portfolio's page.
    # Compare its complete markup instead of maintaining another button list or
    # recreating the run/pause/reset lifecycle in the consumer.
    desk = ui.pylab_html(sources=config["sources"], module=config["module"],
                         pyodide=config["pyodide"], renderer=config["renderer"],
                         renderer_options=config["renderer_options"], presets=config["presets"],
                         title="", item_label="🎯 槽", text_label="📜 TTL（定義）",
                         accept=".ttl,text/turtle", interval_ms=config["interval"])
    assert page.count(desk) == 1
    assert "plotly" not in config and "window.Plotly" not in page
    assert [p["label"] for p in config["presets"]] == ["💧 水", "🪙 金", "💴 通貨", "🍜 そうめん", "🧠 概念", "🏛️ 🪙 gold"]
    assert set(rendered) == {"tools/#simulation"}
    assert "4次元ポケットシミュレーション" in page
    assert "物理・🏦 経済・🧠 情報" in page
    assert page.count('loading="lazy" src="../media/flow/') == 2
    for name in receipt["figures"]:
        assert f'src="../media/flow/{name}.svg"' in page
    assert not re.search(r'../media/flow/[^"]+\.gif', page)
    assert "2 図" in page and "FFSS aaaaaaa" in page and "/tree/" + "b" * 40 in page
    staged = shell_panel("simulation")                                                         # 🧰 a #panel of the one screen
    assert "⏸ このビルドでは記録していない" in staged and "media/flow/" not in staged


def test_repository_map_reads_each_lock_and_aois_subtrees(tmp_path):
    """🧠 Edges come from each repository's own vendor.lock.json rows and Aoi's child-heads.json; an unreadable one is ⏸."""
    import pysaiyanweboo as ui
    root = tmp_path / "root"
    (root / "api").mkdir(parents=True)
    (root / "api/repos.json").write_text(json.dumps({"repos": [{"name": n} for n in ("Aoi", "markdown", "xprobe", "Broken")]
                                                     + [{"name": "Old", "archived": True}]}))
    row = lambda repo, dest: {"repository": f"myon-bioinformatics/{repo}", "source": "x.py", "destination": dest}
    files = {("markdown", "vendor.lock.json"): {"files": [row("xprobe", "vendor/xprobe.py"), row("xprobe", "vendor/xprobe-LICENSE"),
                                                          row("markdown", "vendor/self.py")]},
             ("Aoi", "vendor.lock.json"): {"files": [row("markdown", "vendor/markdown.py")]},
             ("Aoi", "child-heads.json"): {"heads": {"myon-bioinformatics/QueRyu": {"optional": {"subtree_prefix": "queryu"}}}}}
    def head(repository):
        if repository.endswith("Broken"):
            raise OSError("unreachable")
        return "c" * 40
    raw = lambda repository, commit, path: (json.dumps(files[(repository.split("/")[1], path)]).encode()
                                            if (repository.split("/")[1], path) in files else None)
    lines = PAGES.record_map(tmp_path / "site", root, head=head, raw=raw, operations=False)
    assert lines == ["🧠 3 repositories · 3 edges · 4 files", "⏸ Broken: OSError", "⏸ concept view: FileNotFoundError"]
    graph = json.loads((tmp_path / "site/media/map/graph.json").read_text())
    assert [(e["from"], e["to"], e["kind"], len(e["files"])) for e in graph["edges"]] == [
        ("Aoi", "QueRyu", "subtree", 1), ("markdown", "Aoi", "vendor", 1), ("xprobe", "markdown", "vendor", 2)]   # no self-edge
    assert graph["schema"] == "repo-map/2"
    assert graph["unavailable"] == [{"repository": "Broken", "reason": "OSError"}]
    assert graph["concept_status"] == "unavailable"
    assert not (tmp_path / "site/media/map/map.svg").exists()
    assert len(graph["observations"]) == 4
    assert all(row["record_commit"] == "c" * 40 for row in graph["observations"])
    source = PAGES.map_concept_input(graph)
    assert len(source["edges"]) == 4 and all("observation" in edge for edge in source["edges"])
    assert any(node["id"] == "repo:myon-bioinformatics/Broken" for node in source["nodes"])
    assert not any("Broken" in edge["source"] or "Broken" in edge["target"] for edge in source["edges"])
    page = PAGES.render_map(ui, tmp_path / "site")["tools/#repo-map"].decode()
    assert 'src="../media/map/map.svg"' not in page and "📥 xprobe" in page and "⏸" in page
    assert "⏸" in shell_panel("repo-map")                                                # nothing recorded in the staged site


def test_gif_workshop_page_keeps_images_in_the_browser():
    tool = shell_panel("gif")                                                                     # 🧰 the #gif panel of the one screen
    assert 'id="gif-files"' in tool and 'accept="image/*"' in tool and "function bindMaker" in tool   # PySaiyanWeBoo's gif_maker_document
    import pysaiyanweboo as ui
    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    chrome = page.partition('<script type="module">' + ui.component_parts('chrome', {'tools': PAGES.chat_tool()})['js'][:64])[2]    # 🧰 the chrome's module (💬 its chat's first), then 🚪 the door's
    assert "bindChrome();" in chrome and "bindDoor()" in chrome and "fetch(" not in tool and "XMLHttpRequest" not in tool   # nothing is sent
    assert "localStorage" not in tool                                                             # the tool keeps nothing: no image, no setting
    assert sorted(set(re.findall(r"save\(\{(\w+)", chrome))) == ["fav", "lang"]                     # the chrome keeps ⭐ and 🌐 only


def test_catalog_pages_come_from_has_pages():
    spec = importlib.util.spec_from_file_location("repos_catalog_pages", ROOT / "scripts" / "repos_catalog.py")
    catalog = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(catalog)
    owner = "myon-bioinformatics"
    assert catalog.pages_url(owner, {"name": "Aoi", "has_pages": True}) == "https://myon-bioinformatics.github.io/Aoi/"
    assert catalog.pages_url(owner, {"name": "myon-bioinformatics.github.io", "has_pages": True}) == "https://myon-bioinformatics.github.io/"
    assert catalog.pages_url(owner, {"name": "Aoi", "has_pages": False}) is None


def test_portal_pages_stay_under_owned_pages_host():
    for url in EXPECTED_PAGES:
        parsed = urlparse(url)
        assert parsed.scheme == "https"
        assert parsed.netloc == "myon-bioinformatics.github.io"
        assert parsed.path.startswith("/")


def test_ironmate_metadata_lives_with_the_portfolio():
    import json
    metadata = json.loads((ROOT / "project-ironmate.json").read_text())
    assert metadata["schema"] == "project-metadata/1"
    assert metadata["repository"] == "https://github.com/myon-bioinformatics/Ironmate"
    parser = LinkParser()
    page = (SITE / "index.html").read_text()
    tools = page[page.index('<section id="tools"'):]
    parser.feed(tools[:tools.index("</section>")])          # the 🧰 Tools cards; the project list links every repository
    assert parser.links and metadata["repository"] not in parser.links
    # The former repository fallback is removed; metadata remains machine-readable.
    assert "./project-ironmate.json" not in parser.links
    assert (ROOT / "project-ironmate.json").is_file()
    assert not any("/Ironmate/mcp-stub.html" in url for url in parser.links)


def test_ironmate_pptx_status_is_prototype_not_product_ready():
    import json

    metadata = json.loads((ROOT / "project-ironmate.json").read_text(encoding="utf-8"))
    assert metadata["status"] == "prototype_implemented"
    assert metadata["pptx"]["status"] == "prototype"
    conversion = metadata["pptx"]["markdown_to_pptx"]
    editing = metadata["pptx"]["existing_pptx_editing"]
    assert conversion["cli"] == "ironmate.py"
    assert conversion["args"] == ["pipeline"]
    assert conversion["input_modes"] == ["Markdown file", "inline --text", "stdin -"]
    assert "preinstalled Marp CLI" in conversion["requires"]
    assert "Marp-generated slides may not have editable text" in conversion["limitations"]
    assert editing["cli"] == "ironmate.py"
    assert editing["args"] == ["replace"]
    assert "text replacement within each text run" in editing["supported"]
    assert "explicit solid RGB slide background" in editing["supported"]
    assert "theme/inherited text colors and slide backgrounds" in editing["unsupported"]
    assert "arrow attributes and advanced formatting" in editing["unsupported"]

    html = (SITE / "index.html").read_text(encoding="utf-8")
    card_start = html.index('<h3 id="slide-studio">📽️ 画像・スライド工房</h3>')
    card = html[card_start:html.index("</article>", card_start)]
    assert "PPTX対応は計画段階" not in card
    assert "ヒートマップのシーン JSON" in card and "PPTX" in card
    assert "Open Repository" not in card
    assert "tools/#slide-studio" in card


def test_tool_cards_are_named_for_what_they_do_not_for_a_repository():
    """Every source names a real repository; grouped cards keep provenance off the shelf."""
    front = _front()
    names = {repo['name'].lower() for repo in json.loads((ROOT / 'api/repos.json').read_text(encoding='utf-8'))['repos']}
    page = (SITE / "index.html").read_text(encoding="utf-8")
    for card in front.PORTAL:
        assert card['title'].lower() not in names and card['id'].lower() not in names, card['title']
        providers = tuple(dict.fromkeys(
            name for item in (card, *card.get('with', ())) for name in item.get('from', ())
        ))
        for name in providers:
            assert name.lower() in names, name
        start = page.index(f'<h3 id="{card["id"]}">')
        markup = page[start:page.index("</article>", start)]
        if card.get('with'):
            assert 'class="portal-from"' not in markup, card['title']
        elif providers:
            assert '🧩 出どころ: ' + ' · '.join(providers) in markup, card['title']
        links = card['links'] if isinstance(card['links'], list) else []
        assert not any(f'/tools/{name}/' in href.lower() for _, href in links for name in names), card['title']


# 🧰 This site's own panels (render_pages: PySaiyanWeBoo's tool documents, 🌍 the world, …) and the other repositories' tools are panels of the screen.
def shell_frame(name: str) -> str:
    """🖼️ The document the one screen's framed ``#name`` panel runs (its ``<iframe srcdoc>``), None for a joined one."""
    from html import unescape
    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    found = re.search(rf'<section id="{name}"[^>]*\bdata-ui-view[^>]*><template><iframe[^>]*\bsrcdoc="([^"]*)"', page, re.S)
    return unescape(found[1]) if found else None                         # None: a joined panel


def shell_panel(name: str) -> str:
    """🧰 The markup of the one screen's ``#name`` panel (inert in its <template> until it is opened)."""
    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    return re.search(rf'<section id="{name}"[^>]*\bdata-ui-view[^>]*><template>(.*?)</template></section>', page, re.S)[1]


def test_tools_built_from_other_repositories_never_404():
    """🧰 Every tool a card builds from another repository is a #panel of the one screen, never a page of its own: framed when it
    carries its own CSP (an app that owns its document), else joined; without a recording (tests, a failed clone) a ⏸ joined panel.
    A failed rebuild keeps what was there."""
    for card in (card for card in PAGES._front_module().portal_tools() if 'build' in card):   # 🧰 a tool that says how another repository builds it
        name, repository = card['id'], card['build']['repository']
        assert not (SITE / f'tools/{name}/index.html').exists(), name
        if name in MADE:                                      # built from a pinned checkout: no ⏸
            html = shell_frame(name) or shell_panel(name)     # 🖼️ framed when it carries its own CSP
            assert '⏸' not in html and 'data-testid="portfolio-back"' not in html and 'class="ui-door-foot"' not in html, name   # the screen's chrome only
            assert (shell_frame(name) is not None) == ('Content-Security-Policy' in html), name
            continue
        html = shell_panel(name)
        assert '⏸' in html and f'https://github.com/{repository}' in html, name
    front = LinkParser()
    front.feed((SITE / "index.html").read_text(encoding="utf-8"))
    assert "./tools/#heatmap" in front.links                                         # 🌡️ the 🧰 Tools card opens it (a #panel)
    with tempfile.TemporaryDirectory() as tmp:
        kept = Path(tmp) / 'tools/slide-studio/index.html'
        kept.parent.mkdir(parents=True)
        kept.write_text('kept', encoding='utf-8')
        receipt = PAGES.collect_tools(Path(tmp), {'myon-bioinformatics/Ironmate': Path(tmp) / 'no-checkout'}, {'myon-bioinformatics/Ironmate': '0' * 40})
        assert receipt['made'] == [] and 'slide-studio' in receipt['failed'] and kept.read_text(encoding='utf-8') == 'kept'


def test_ironmate_publication_places_the_editor_alone_with_its_brand_assets(tmp_path):
    provider, mapped = tmp_path / "provider", tmp_path / "mapped"
    (provider / "tools").mkdir(parents=True)
    (provider / "brand").mkdir()
    (provider / "index.html").write_text('<script src="studio.js"></script><a href="tools/">tools</a>')
    (provider / "studio.js").write_text("shared")
    (provider / "slides").mkdir()                                            # 🧰 a second address of the editor, which no card names
    (provider / "slides/index.html").write_text('<script src="../studio.js"></script>')
    (provider / "tools/index.html").write_text(
        '<header><a class="brand" href="../"><img src="../brand/heatmap.svg" /> IRONMATE</a>'
        '<nav><a href="../">Image Studio ↗</a> <a href="../slides/">Slides</a> <a href="#brand">ロゴ素材</a></nav></header>'
        '<a href="#digest">画像一覧</a\n><a href="#composition">音楽工房</a>'
        '<p id="message" role="status" aria-live="polite"></p>'
        '<section id="digest"><input id="images"><div id="image-list"></div></section>'
        '<section id="composition">作曲する</section>'
        '<table><tr><td>画像一覧・比較</td><td><a href="#digest">一覧作成</a></td><td>image_digest.py</td></tr>'
        '<tr><td>PPTX</td></tr></table>'
        '<section id="brand"><a href="../brand/heatmap.svg" download>Logo</a></section>', encoding="utf-8"
    )
    (provider / "brand/heatmap.svg").write_text("<svg/>")
    (provider / "brand/manifest.webmanifest").write_text('{"shortcuts":[{"url":"../"}]}')
    routes = {"": "tools/slide-studio/"}                                     # 🧰 one card: the editor. The build's tools/ is no card
    assert PAGES.tool_builds()[("myon-bioinformatics/Ironmate", ("portfolio:slide-studio",))] == {"": "slide-studio"}
    assert PAGES.place_built(provider, routes, mapped) == set()
    studio = mapped / "tools/slide-studio/index.html"
    assert 'href="./"' in studio.read_text() and 'src="studio.js"' in studio.read_text()     # a link to tools/ leads to the card's page
    assert not (mapped / "tools/image-studio").exists() and not (mapped / "tools/browser-tools").exists()
    assert sorted(p.relative_to(mapped).as_posix() for p in mapped.rglob("*.html")) == [     # the card's page only
        "tools/slide-studio/index.html"]
    assert (studio.parent / "brand/heatmap.svg").read_text() == "<svg/>"
    assert json.loads((studio.parent / "brand/manifest.webmanifest").read_text()) == {
        "shortcuts": [{"url": "../"}], "scope": "../../",
    }
    import html
    import pysaiyanweboo as ui
    panels = {
        "tools/slide-studio/index.html": (studio.read_bytes(), "myon-bioinformatics/Ironmate"),
        "tools/heatmap/index.html": (b'<a href="https://myon-bioinformatics.github.io/tools/#image-studio">heat</a>', None),
    }
    rendered = html.unescape(PAGES.render_shell(ui, panels).decode())
    assert 'id="browser-tools"' not in rendered and all(marker not in rendered for marker in ('id="digest"', '#digest', '画像一覧'))
    assert "tools/#image-studio" not in rendered and "data-slide-handoff" not in rendered
    assert 'href="#slide-studio">heat' in rendered
    out = tmp_path / "site"                                              # 🧩 a build with the editor alone is the whole card
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    office = checkout / "ironlib"
    office.mkdir()
    (office / "slide_shell.json").write_text('{"ppt/presentation.xml":"office shell"}', encoding="utf-8")
    (office / "studio_model.cjs").write_text("/* current Office model */", encoding="utf-8")
    receipt = PAGES.collect_tools(out, {"myon-bioinformatics/Ironmate": checkout}, {"myon-bioinformatics/Ironmate": "0" * 40})
    assert receipt["made"] == ["slide-studio"] and receipt["failed"] == {}
    package = out / "tools/slide-studio"
    document = (package / "index.html").read_text(encoding="utf-8")
    assert '<title>画像・スライド工房</title>' in document and 'office shell' in document
    assert 'id="workbench-presets"' in document and 'id="pixel-editor"' in document
    assert 'brand/' not in document
    assert {p.name for p in package.iterdir()} == {"index.html", "model.js", "studio.js", "style.css"}
    assert (package / "model.js").read_bytes() == (office / "studio_model.cjs").read_bytes()
    script = (package / "studio.js").read_text(encoding="utf-8")
    assert script.count("function pixelGridRGBA(") == 1
    assert "const C = WorkbenchPixelGrid;" in script
    assert "const C = IronmateTools;" not in script
    assert "data.data.set(C.rgba(grid));" in script


def test_the_screen_carries_the_site_chrome_once_and_every_door_is_a_panel():
    """🧰 PySaiyanWeBoo's add_site_chrome told what the site is (tools_site) on the screen: the board with the clock, 🏠, ⭐ ⚙️ and ☰ ⋯
    for its own (☰ lists nothing of other pages); and 🚪 PySaiyanWeBoo's Door-to-Door with 🏠 and every 🧰 Tools link, each a #panel of it.
    Its panels' own headers (🌍) are theirs: the site's parts come once."""
    import html
    import re
    import pysaiyanweboo as ui
    chrome = ui.component_parts('chrome', {'tools': PAGES.chat_tool()})['js']   # 💬 the chat's script first; 🌐 a page keeps, of the body's words, only those it holds
    module = (re.compile(re.escape('<script type="module">' + chrome[:chrome.index('CHROME_TEXT=')]) + '.*?' + re.escape(chrome[-64:] + '</script><div class="ui-door-foot"><div class="ui-door ui-door-compact" id="door" data-ui-door '), re.S),
              '</span></p></div><script type="module">' + ui.js_source('door.js') + '</script>' + ui.module_script(PAGES._SKIP_JS) + '<script type="application/json" id="chat-config">')   # ⌨️ the site's skip link follows it, then 💬 what answers in the header's chat
    assert 'addEventListener("pageshow",fill)' in module[1]                                   # PySaiyanWeBoo's door.js alone
    cards = [html.escape(card['title']) for card in PAGES.load_module('front_page', 'scripts/front_page.py').PORTAL]
    published_html = []
    for directory, subdirs, files in walk(SITE):
        subdirs[:] = [name for name in subdirs if name != 'media']
        published_html.extend((Path(directory) / name).relative_to(SITE).as_posix()
                              for name in subdirs + files if fnmatch(name, '*.html'))
    assert sorted(published_html) == ['index.html', PAGES.SHELL_PAGE]   # 🧰 two pages
    for name in (PAGES.SHELL_PAGE,):
        page = full = (SITE / name).read_text(encoding='utf-8')
        first = page.index('data-ui-view', page.index('<section id="home"') + 32)   # 🧰 the screen's own chrome, not what its panels hold
        page = page[:page.rindex('<section id="', 0, first)] + page[page.index('<script type="module">/* PSWB views:'):]   # up to the screen's own script
        prefix = '../' * name.count('/')
        body = re.search(r'<body[^>]*>', page)
        assert '<div class="ui-board"' in page and page.count('<div class="ui-door-foot">') == 1, name   # 📟 🚪
        lang = 'ja' if '<html lang="ja"' in page else 'en'                          # 🌐 the chrome starts in the page's own language
        assert page[body.end():].startswith(f'<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome lang="{lang}" data-words="'), name
        assert all(card['words'].keys() <= set(json.loads(html.unescape(re.search(r'data-words="([^"]*)"', page)[1]))) for card in PAGES._front_module().PORTAL if 'words' in card), name
        assert page.count('<div class="ui-chrome') == 1 and '<span class="ui-board-clock" data-clock>--:--:--</span>' in page, name
        assert len(module[0].findall(page)) == 1 and page.count(module[1]) == 1 and page.count('<div class="ui-door-foot">') == 1, name
        foot = re.search(r'<p class="ui-door-extras"><a href="https://twitter\.com/myonitbusiness"[^>]* target="_blank" rel="noopener noreferrer">🐦</a>'
                         r'<span class="ui-door-size"[^>]*>📦 (\d+) KB</span></p></div>', page)
        assert foot and abs(int(foot[1]) - len(full.encode('utf-8')) / 1024) <= 1, name                     # 🐦 X and 📦 this page's own size
        assert f'<a class="ui-world-home" href="{prefix}index.html#tools"' in page, name
        chrome = page[body.end():page.index('<div class="ui-world-side">', body.end())]          # the board and the header's tools; ☰ follows
        assert '<img' not in chrome and 'lab-execution-link' not in chrome, name   # 🔌 the lab's logo and links go to the lab's own <header>
        assert page.count('<button type="button" class="ui-gaze"') == 1 and '</div><button type="button" class="ui-gaze"' in chrome, name   # 🫧 after the board
        items = re.findall(r'<span class="ui-board-item"[^>]*>(.*?)</span>', chrome)
        half = len(items) // 2
        assert 1 <= half <= 12 and items[:half] == items[half:], name         # the board says its items (up to 12) twice (the loop)
        about = [item for item in items[:half] if item not in cards]          # 📝 what this page is: its description, a sentence per item
        assert 1 <= len(about) <= 3 and items[:half] == about + cards[:12 - len(about)], name
        assert '<ul class="ui-world-rows ui-world-spots"></ul>' in page and 'data-fav' not in page, name   # ☰ this page's own: the script lists it
        assert page.count('data-scroll="top"') == page.count('data-scroll="bottom"') == 1, name            # ⋯ 🔝 🔚
        rows = [(place['href'], place['id']) for place in PAGES.tools_places(prefix)]                      # 🚪 every tool
        assert len(rows) == len({fav for _, fav in rows}) >= len(cards), name
        for href, fav in rows:
            path = urlparse(href).path
            target = (SITE / name).parent / path
            assert (target / 'index.html' if path.endswith('/') else target).resolve().is_file(), (name, href)
        doors = re.findall(r'<option value="([^"]+)"( selected disabled)?>([^<]+)</option>', page[page.index('<div class="ui-door-foot">'):page.index(module[1])])
        front = [prefix + door['href'][2:] if door['href'].startswith('./') else door['href'] for door in PAGES.front_doors()]
        assert doors[0] == (f'{prefix}index.html#tools', '', '🏠 Tools') and [href for href, _, _ in doors[1:]] == front, name   # 🚪 = 🏠 + every page one step from the front page
        assert {href for href, _ in rows} <= set(front) and not any(mark for _, mark, _ in doors), name   # 🧰 each #panel is a door; the screen marks the open one
        foot = page[page.index('<div class="ui-door-foot">'):page.index(module[1])]                  # 🧭 named by the headings above its link
        assert '<optgroup label="🧰 Tools">' in foot and f'<option value="{prefix}tools/#tokyo">🪐 仮想・拡張エリア › 🗼 パラレル東京</option>' in foot, name
        assert '<optgroup label="🚀 Projects">' in foot and '<option value="https://myon-bioinformatics.github.io/Aoi/">Aoi › 🌐 Pages</option>' in foot, name
        assert {urlparse(href).fragment for href, _ in rows if href.startswith('../tools/#')} <= {*re.findall(r'<section id="([^"]+)"[^>]*\bdata-ui-view', full),
                                                                                                *' '.join(re.findall(r'\bdata-routes="([^"]*)"', full)).split(), *PageParser.of(full).ids}, name
        assert len({place['label'].split(' ')[0] for place in PAGES.tools_places(prefix)}) == len(rows), name   # one emoji, one panel (a project's links share theirs)
    screen = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')                  # 🔗 an emoji a page adds for its own use: the front page's
    assert '>🔗</summary>' in (SITE / 'index.html').read_text(encoding='utf-8') and '>🔗</summary>' not in screen
    assert 'aria-label="パラレル都市"' not in screen                                 # 🧰 the screen adds none: 🚪 lists every place


def test_html_import_keeps_its_own_csp_in_its_frame():
    html = shell_frame('html-import')                                                     # 🖼️ framed: its CSP is its own, the screen's chrome is outside it
    assert re.search(r"script-src 'self'; style-src 'self' 'unsafe-inline';", html), re.findall(r'script-src[^;]*;', html)
    assert "'sha256-" not in html and "'unsafe-inline'; img-src" in html and "connect-src 'none'" in html
    assert html.index('<base href="./html-import/">') < html.index('Content-Security-Policy')   # 🖼️ the frame's base and #link fix come before it
    assert html.count('<script') == 2 and '<script type="module" src="/tools/html-import/extract.mjs"></script>' in html


def test_door_to_door_in_chromium_with_a_gif():
    """🚪 PySaiyanWeBoo's Door-to-Door on the tool pages, in Chromium: only its pull-down is drawn, in a 56px row at the window's foot;
    it shows the page you are on, goes where you choose (a place under two headings too: 🪐 仮想・拡張エリア › 🏫 Quiz School), follows the
    browser's own way back and 🛗 the world's lift (one list: area › floor), and 🏠 leads to the cards. 📱 On a narrow window the
    heading before a name is its emoji (🪐 › 🏫 Quiz School) and 📦 leaves its room, so the closed row shows every tool and area whole.
    🌐 The lift's rows and 🚪 read in the language, and the row stays. Nothing is kept. On every
    view the header and the foot are the home view's (a joined tool's styles do not reach them).
    Frames go to test-results/door-to-door/door-to-door-pulldown-<UTC>.gif."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    from btk import serve_static

    shown = "() => document.querySelector('.ui-door-foot [data-door-select]').selectedOptions[0].textContent"
    rows = "() => [...document.querySelectorAll('.ui-chrome .ui-world-spots a')].map(a => [a.textContent, a.getAttribute('href')])"
    reached = ("s => { const n = document.querySelector(s), r = n.getBoundingClientRect(), top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);"
               " return n === top || n.contains(top) }")
    frame = ("() => ['.ui-chrome', '.ui-chrome summary', '.ui-chrome button', '.ui-door-foot', '.ui-door-foot label', '.ui-door-foot select', '.ui-door-foot a'].map(s => {"
             " const n = document.querySelector(s), r = n.getBoundingClientRect(), c = getComputedStyle(n);"       # its box and what a stray rule would change
             " return [s, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), c.fontSize, c.fontFamily, c.lineHeight, c.margin, c.padding, c.color, c.display] })")
    lift = '[data-world-space]:not([hidden]) .ui-world-goto'
    whole = ("() => { const s = document.querySelector('.ui-door-foot [data-door-select]'), c = document.createElement('canvas').getContext('2d'), k = getComputedStyle(s);"
             " c.font = k.font; const room = s.clientWidth - parseFloat(k.paddingLeft) - parseFloat(k.paddingRight) - 20, rows = [...s.querySelector('optgroup[label^=🧰]').children].map(o => o.textContent);"   # 🧰 Tools: the views
             " return {rows, cut: rows.filter(t => c.measureText(t).width > room), size: !!document.querySelector('.ui-door-size').offsetParent} }")
    speak = "code => { const s = document.querySelector('.ui-chrome select[data-lang]'); s.value = code; s.dispatchEvent(new Event('change', {bubbles: true})) }"
    with serve_static(SITE) as origin:
        base, errors = f'{origin}/', []
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                for width, height in ((392, 848), (1280, 800)):                   # a phone and a desktop: one row at the window's foot
                    page = browser.new_page(viewport={'width': width, 'height': height})
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(base + 'tools/#maps')
                    page.wait_for_selector('#door[data-door_ready]')
                    foot, select = page.locator('.ui-door-foot').bounding_box(), page.locator('.ui-door-foot [data-door-select]')
                    assert (foot['x'], foot['width'], round(foot['y'] + foot['height'])) == (0, width, height) and foot['height'] <= 64, foot
                    assert select.bounding_box()['height'] == 40 and page.evaluate(shown) == '📍 地図URL・座標ピン留め'
                    visible = page.evaluate("[...document.querySelectorAll('.ui-door-foot .ui-door *')].filter(e => e.offsetParent && e.tagName !== 'OPTION' && e.getBoundingClientRect().width > 1).map(e => e.tagName)")
                    assert visible == ['LABEL', 'SPAN', 'SELECT'], visible                 # 🚪 and the pull-down (compact): no panel
                    assert page.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth') == 0
                    assert page.evaluate(rows)[:2] == [['📍📍 地図URL・座標ピン留め', '#maps'], ['地点', '#maps-part-1']]   # ☰ the open tool, then its sections
                    names = page.evaluate(whole)
                    assert names['size'] and not names['cut'], names   # and every tool's and area's name is whole in the closed row
                    assert ('🪐 › 🗼 パラレル東京' in names['rows']) == (width <= 600) and ('🪐 仮想・拡張エリア › 🗼 パラレル東京' in names['rows']) == (width > 600)
                    page.goto(base + 'tools/#gif')                                # a tool shorter than the window: the foot stays at the window's foot,
                    page.wait_for_function(shown + " === '🎞 GIF工房'")
                    foot = page.locator('.ui-door-foot').bounding_box()
                    assert round(foot['y'] + foot['height']) == height and page.evaluate(rows) == [['📍🎞 GIF工房', '#gif']], foot
                    assert page.evaluate(reached, '.ui-chrome [data-menu="spots"] > summary')   # off ☰ (at a desktop's side)
                    page.goto(base + 'tools/#worlds')                             # 🪐 the world's own sheet does not hide ☰'s rows
                    page.wait_for_function(shown + " === '🪐 仮想・拡張エリア'")
                    page.click('.ui-chrome [data-menu="spots"] > summary')
                    assert page.evaluate(rows)[0] == ['📍🪐 仮想・拡張エリア', '#worlds'] and page.locator('.ui-chrome .ui-world-spots a').first.bounding_box()['height'] > 0
                    if width == 392:                                              # 🧱 every view under the same header and foot: a tool's own styles stay its own
                        page.goto(base + 'tools/#home')
                        page.wait_for_function(shown + " === '🏠 Tools'")
                        names = page.evaluate("[...document.querySelectorAll('section[data-ui-view]')].map(view => view.id).filter(name => name !== 'home')")
                        home = page.evaluate(frame)
                        for name in names:
                            page.evaluate("name => uiViews.show(document.getElementById(name))", name)
                            page.wait_for_function("name => !document.getElementById(name).hidden && uiViews.current === name", arg=name)
                            page.evaluate('scrollTo(0, 0)')
                            assert page.evaluate(frame) == home, name
                    page.close()
                page = browser.new_page(viewport={'width': 560, 'height': 480})
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base + 'tools/#gif')
                page.wait_for_selector('#door[data-door_ready]')
                cam = ui.GifCamera(page)
                page.wait_for_function(shown + " === '🎞 GIF工房'")             # 🧰 the screen's panel: the pull-down shows where you are
                cam.hold(900)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🪄 4次元ポケットシミュレーション')
                page.wait_for_url(base + 'tools/#simulation')
                page.wait_for_function(shown + " === '🪄 4次元ポケットシミュレーション'")
                assert page.evaluate(rows)[:2] == [['📍🪄 4次元ポケットシミュレーション', '#simulation'], ['🏛️ モニアック式の実験台', '#flow-heading']]   # the chrome's ☰ is the open tool's own
                page.click('.ui-chrome [data-menu="spots"] > summary')
                cam.hold(900)
                page.click('.ui-chrome [data-menu="spots"] > summary')
                assert not page.evaluate("[...document.querySelectorAll('.ui-chrome .ui-world-spots a')].some(a => a.pathname !== location.pathname)")
                cam.hold(900)
                page.go_back()                                                    # ← the browser's own way back: the pull-down follows
                page.wait_for_url(base + 'tools/#gif')
                page.wait_for_function(shown + " === '🎞 GIF工房'")
                cam.hold(700)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🪄 4次元ポケットシミュレーション')       # the same door again still opens
                page.wait_for_url(base + 'tools/#simulation')
                page.wait_for_function(shown + " === '🪄 4次元ポケットシミュレーション'")
                cam.hold(600)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🪐 › 🏫 Quiz School')   # a place two headings down (a narrow window)
                page.wait_for_url(base + 'tools/#school')
                page.wait_for_function(shown + " === '🪐 › 🏫 Quiz School'")
                page.locator('#school-map .ui-world-pick-grid [data-emoji]').first.click()
                page.locator(lift).scroll_into_view_if_needed()
                assert page.locator(lift).evaluate('lift => lift.selectedOptions[0].textContent') == '🏫 Quiz School › 教室'
                cam.hold(900)
                page.locator(lift).select_option(label='🌍 村 › 🌲 森')            # 🛗 one list: another area's floor
                page.wait_for_url(base + 'tools/#world')
                page.wait_for_function(shown + " === '🪐 仮想・拡張エリア'")       # 🌍 the village is the card's own row
                page.locator(lift).scroll_into_view_if_needed()
                assert page.locator(lift).evaluate('lift => lift.selectedOptions[0].textContent') == '🌍 村 › 🌲 森'
                cam.hold(900)
                page.locator(lift).select_option(label='🗼 パラレル東京')          # 🛗 an area: 🚪 follows
                page.wait_for_function(shown + " === '🪐 › 🗼 パラレル東京'")
                page.locator(lift).scroll_into_view_if_needed()
                cam.hold(900)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🏠 Tools')
                page.wait_for_url(base + 'index.html#tools')
                cam.hold(700)
                assert page.evaluate("[Object.keys(localStorage).filter(k => !k.startsWith('ui-world-rpg:')), sessionStorage.length]") == [[], 0]   # the door keeps nothing (🧙 the worlds walked through keep their adventure)
                gif = ui.encode_gif(cam.shots, width=392)
                page = browser.new_page(viewport={'width': 392, 'height': 848})   # 🌐 in another language (🌐 keeps the choice, so apart from the above):
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base + 'tools/#school')
                page.wait_for_function(shown + " === '🪐 › 🏫 Quiz School'")
                page.locator('#school-map .ui-world-pick-grid [data-emoji]').first.click()
                page.evaluate(speak, 'en')                                        # the lift's rows read name by name, and 🚪 keeps its row
                page.wait_for_function(f"document.querySelector('{lift}').selectedOptions[0].textContent === '🏫 Quiz School › Classroom'")
                assert page.evaluate(shown) == '🪐 › 🏫 Quiz School'
                assert page.locator(lift).evaluate("lift => [...lift.options].map(o => o.textContent).filter(t => /[\u3040-\u30ff\u4e00-\u9fff]/.test(t))") == []
                page.evaluate(speak, 'ja')
                page.wait_for_function(f"document.querySelector('{lift}').selectedOptions[0].textContent === '🏫 Quiz School › 教室'")
                assert page.evaluate(shown) == '🪐 › 🏫 Quiz School'
            finally:
                browser.close()
    assert errors == [] and gif[:6] == b'GIF89a'
    target = ui.gif_targets(ROOT / 'test-results' / 'door-to-door', ['door-to-door-pulldown'], run_details=['timestamp'])
    target['door-to-door-pulldown'].write_bytes(gif)


def test_chat_worker_recovers_after_failure_and_releases_page_resources(tmp_path):
    """The page uses the published worker client, retries only a later command, and releases workers/blob URLs."""
    import shutil

    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is required for the worker lifecycle contract")
    shared = tmp_path / "vendor/pswb/js"
    shared.mkdir(parents=True)
    for filename in ("async-task.js", "local-model.js"):
        shutil.copyfile(SITE / PAGES.ASSET_BASE / "js" / filename, shared / filename)
    (tmp_path / "chat.mjs").write_text(PAGES.CHAT_JS, encoding="utf-8")
    script = tmp_path / "check.mjs"
    script.write_text(r'''
import assert from "node:assert/strict";
const events = new Map(), workers = [], urls = new Set();
globalThis.addEventListener = (name, callback) => events.set(name, callback);
URL.createObjectURL = () => { const url = "blob:" + workers.length; urls.add(url); return url; };
URL.revokeObjectURL = url => urls.delete(url);
globalThis.Worker = class extends EventTarget {
  messages = []; terminated = 0;
  constructor() { super(); workers.push(this); }
  postMessage(data) {
    this.messages.push(data);
    const [id, name, args] = data;
    if (name === "boot") queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: workers.length === 1
      ? [id, "first boot failed"] : [id, null, {python: "test", setup: "🔎 1 files"}]})));
    else if (args[0] !== "pending") queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: [id, null, args[0]]})));
  }
  terminate() { this.terminated++; }
};
const input = new EventTarget(), status = {textContent: "loading"};
const chat = {box: {id: "tools-chat"}, ready(value = true) { this.canSend = value; }, status(value) { status.textContent = value; },
  warm(offer) { this.offer = offer; }};   // 🔥 offered, never taken here
const talk = {open: true, querySelector: selector => selector === "[data-chat-input]" ? input : status};   // 💬 the header's chat, open as the script runs
globalThis.pswbChat = {bindChat: () => [chat]};
globalThis.uiViews = {current: "home"};
globalThis.location = {href: "https://portfolio.test/tools/", hash: "", search: ""};
const config = {runtime: {pyodide: "https://runtime.test/", wllama: "https://model.test/", model: "model"}, sources: "chat/sources.json", index: "../media/chat/index.json", base: "../media/chat/"};
globalThis.document = {
  documentElement: {dataset: {}}, addEventListener() {}, querySelectorAll: () => [], getElementById: () => null,
  querySelector: selector => selector === "#chat-config" ? {textContent: JSON.stringify(config)} : talk,
};
const settled = () => new Promise(resolve => setImmediate(resolve));
await import("./chat.mjs");
await settled();
assert.equal(workers.length, 1); assert.equal(workers[0].terminated, 1);
assert.equal(chat.canSend, true); assert.match(status.textContent, /送信で再試行/);
assert.equal(urls.size, 0); assert.equal(document.documentElement.dataset.chatReady, undefined);
assert.equal(await chat.respond("next command"), "next command");
assert.equal(workers.length, 2); assert.equal(urls.size, 0);
assert.equal(document.documentElement.dataset.chatReady, "true");
assert.deepEqual(workers[1].messages.map(data => data[1]), ["boot", "reply_html"]);
assert.deepEqual(workers[1].messages[0][2][3], ["configure_url", "https://portfolio.test/media/chat/index.json", "https://portfolio.test/media/chat/"]);
const lost = chat.respond("pending"), rejected = assert.rejects(lost, /Worker communication failed/);
await settled(); workers[1].dispatchEvent(new Event("messageerror")); await rejected;
assert.equal(workers[1].terminated, 1); assert.equal(document.documentElement.dataset.chatReady, undefined);
assert.equal(workers.length, 2); // a failed command is never replayed
assert.equal(await chat.respond("retry explicitly"), "retry explicitly");
assert.equal(workers.length, 3);
const leaving = chat.respond("pending"), aborted = assert.rejects(leaving, {name: "AbortError"});
await settled(); events.get("pagehide")(); await aborted;
assert.equal(workers[2].terminated, 1); assert.equal(urls.size, 0);
events.get("pageshow")({persisted: true}); await settled();
assert.equal(workers.length, 4); assert.equal(document.documentElement.dataset.chatReady, "true");
events.get("pagehide")(); assert.equal(workers[3].terminated, 1);
''', encoding="utf-8")
    subprocess.run([node, str(script)], check=True, timeout=15)


def test_chat_in_chromium_is_shared_by_the_front_page_header():
    """💬 The front page's header holds the same chat as the screen's: what answers is told where things are from the root. 🐍 does
    not start while the front page is idle (only the screen's 🏠 does that); a hand on 💬 starts it."""
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    front = (SITE / 'index.html').read_text(encoding='utf-8')
    assert front.count('data-menu="chat"') == 1 and '<section class="ui-chat" id="tools-chat" data-ui-chat' in front
    assert json.loads(re.search(r'id="chat-config">(.*?)</script>', front).group(1)) == {
        'runtime': CHAT.RUNTIME, 'index': 'media/chat/index.json', 'base': 'media/chat/', 'sources': PAGES.CHAT_SOURCES,
        'nli': PAGES.ASSET_BASE + 'js/nli-judge.js'}
    client = f'./{PAGES.ASSET_BASE}js/async-task.js'
    assert f'import {{pythonRoom}} from "{client}"' in front and (SITE / client).is_file()
    model_module = f'./{PAGES.ASSET_BASE}js/local-model.js'
    assert front.count(f'import {{createLocalModel}} from "{model_module}";') == 1
    assert (SITE / model_module).is_file()
    screen = (SITE / 'tools/index.html').read_text(encoding='utf-8')
    assert screen.count(PAGES.MODEL_IMPORT) == 2  # header chat and the world use the same generated module
    assert 'function localModel(' not in front and 'function localModel(' not in screen
    assert front.count(PAGES.CHAT_JS.partition('\n')[2] + '</script></body>') == 1                    # the screen's script, but for that address

    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                page, seen = browser.new_page(viewport={'width': 390, 'height': 740}), []
                page.route(lambda url: url.startswith('https://'), lambda r: r.abort())                # (badges and the like: not this test's)
                page.route(lambda url: url.startswith(CHAT.RUNTIME['pyodide']), lambda r: (seen.append(r.request.url.rpartition('/')[2]), r.fulfill(
                    content_type='text/javascript', headers={'Access-Control-Allow-Origin': '*'}, body='export const loadPyodide = () => new Promise(() => {});')))
                page.goto(f'{origin}/index.html')
                page.wait_for_selector('.ui-chrome[data-js]')
                page.wait_for_timeout(800)
                status = "document.querySelector('.ui-chrome [data-chat-status]').textContent"
                assert seen == [] and page.evaluate(status).startswith('💤'), seen                    # idle: nothing starts here
                page.hover('.ui-chrome [data-menu=chat] > summary')                                    # a hand on 💬: 🐍 starts in its room
                page.wait_for_function(f"() => /Pyodide/.test({status})")
                page.wait_for_timeout(300)
                assert seen == ['pyodide.mjs'], seen
                page.click('.ui-chrome [data-menu=chat] > summary')
                page.wait_for_selector('.ui-chrome [data-chat-input]')
                assert seen == ['pyodide.mjs'] and page.evaluate('location.hash') == ''
            finally:
                browser.close()


def test_the_header_chat_disables_storage_and_export_on_both_pages():
    spec = PAGES.chat_tool()['💬']['chat']
    assert not spec.get('keep') and {'placeholder', 'ready', 'status', 'chips'} <= set(spec)
    for path in ('index.html', PAGES.SHELL_PAGE):
        page = (SITE / path).read_text(encoding='utf-8')
        assert page.count('<section class="ui-chat"') == 1
        assert not re.search(r'<section class="ui-chat"[^>]*data-chat-keep', page)
        assert '<div class="ui-chrome ui-world-head" id="tools-chrome"' in page
        assert 'data-chat-export="json"' not in page and 'data-chat-export="md"' not in page


def test_chat_in_chromium_shows_what_it_is_preparing():
    """⏳ What the chat is doing can be seen: 💬 itself wears the first sign of the status line (💤 → ⏳ → ✅), shut or open, and a
    gauge runs under the line — with no number while 🐍 starts (how far is not known), with the model's own numbers while 🤖 loads
    — and goes when the wait is over. 🔥 The chat offers the model when it opens: on 🔥 温める the weights load before any question
    and the start of an /ask is read once (one token); the first /ask then answers from them, with no second download. Stand-ins
    hold each load until the test lets it go. A GIF is kept."""
    sync_api = pytest.importorskip('playwright.sync_api')
    import pysaiyanweboo as ui
    from btk import serve_static

    python = """export const loadPyodide = async () => ({
      FS: {mkdirTree(){}, writeFile(){}}, runPython(){return '3.test'},
      pyimport(){return {configure_url(index, base){
        if (new URL(index).pathname !== '/media/chat/index.json' || new URL(base).pathname !== '/media/chat/')
          throw Error('chat setup did not receive absolute index and base URLs');
        return '🔎 1 files';
      }, ask_messages: {callKwargs(){return '[]'}}, ask_tools(){return '[]'},
        ask_html: {callKwargs(){return '<p>Model answered</p>'}}, reply_html: {callKwargs(){return '<p>Python answered</p>'}}}}
    });"""
    engine = """export class Wllama {
      async loadModelFromUrl(url, {progressCallback}){progressCallback({loaded: 280 * 2 ** 20, total: 560 * 2 ** 20}); await (await fetch(url)).arrayBuffer()}
      async createChatCompletion({onData, max_tokens}){(window.tokens ??= []).push(max_tokens);
        if (!onData) return {choices: [{message: {content: ''}}]}; onData({choices:[{delta:{content:'Model answered'}}]})}
      isMultithread(){return false}
      isSupportWebGPU(){return false}
    }"""
    line = "document.querySelector('.ui-chrome [data-chat-status]').textContent"
    offer = '.ui-chrome [data-chat-warm] button'
    mark = "getComputedStyle(document.querySelector('.ui-chrome [data-menu=chat] > summary'), '::after').content"
    gauge = "(b => b && !b.hidden ? [b.hasAttribute('value'), b.value / b.max] : null)(document.querySelector('.ui-chrome [data-chat-progress]'))"
    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                page, held, cors = browser.new_page(viewport={'width': 560, 'height': 480}), {}, {'Access-Control-Allow-Origin': '*'}
                model_runtime = []
                page.route(lambda u: u.startswith(CHAT.RUNTIME['pyodide']), lambda r: held.__setitem__('python', r))     # each load waits for the test
                page.route(lambda u: u.startswith(CHAT.RUNTIME['wllama']), lambda r: r.fulfill(
                    content_type='text/javascript' if r.request.url.endswith('.js') else 'application/wasm',
                    headers=cors, body=engine if r.request.url.endswith('.js') else ''))
                page.on('request', lambda r: model_runtime.append(r.url) if r.url.startswith(CHAT.RUNTIME['wllama']) else None)
                models = []
                page.route(CHAT.RUNTIME['model'], lambda r: (models.append(r.request.url), held.__setitem__('model', r)))
                page.goto(f'{origin}/tools/#maps')
                page.wait_for_selector('.ui-chrome[data-js]')
                cam = ui.GifCamera(page)
                assert page.evaluate(mark) == '"💤"' and page.evaluate(gauge) is None             # 💤 nothing has started: 💬 says so, shut
                cam.hold(700)
                page.click('.ui-chrome [data-menu=chat] > summary')                                # 💬 opens: 🐍 starts
                page.wait_for_function(f"() => {line}.startsWith('⏳ 🐍')")
                assert page.evaluate(mark) == '"⏳"' and page.evaluate(gauge) == [False, 0], page.evaluate(gauge)   # ⏳ at work, how far unknown
                cam.hold(900)
                held['python'].fulfill(content_type='text/javascript', headers=cors, body=python)
                page.wait_for_function(f"() => {line}.startsWith('✅ 🐍')")
                assert page.evaluate(mark) == '"✅"' and page.evaluate(gauge) is None             # ✅ ready: the gauge goes
                sync_api.expect(page.locator(offer)).to_have_count(2)                              # 🔥 the chat offers the model …
                assert models == model_runtime == []                                               # … and fetched neither weights nor runtime
                cam.hold(900)
                page.click(offer + ':text-is("🔥 温める")')                                        # 🔥 yes: the model loads before a question
                page.wait_for_function(f"() => {line} === '⏳ 🤖 50% · 280 / 560 MB'")
                assert page.evaluate(mark) == '"⏳"' and page.evaluate(gauge) == [True, 0.5]       # … and the gauge says how far
                cam.hold(1100)
                held['model'].fulfill(content_type='application/octet-stream', headers=cors, body=b'x')
                assert model_runtime
                page.wait_for_function(f"() => {line}.endsWith(' · 🔥 🤖')")                       # ✅ warm: the start of an /ask read once
                assert page.evaluate(mark) == '"✅"' and page.evaluate(gauge) is None and page.evaluate('window.tokens') == [1]
                cam.hold(700)
                page.fill('.ui-chrome [data-chat-input]', '/ask この道具の使い方は？')
                page.keyboard.press('Enter')                                                       # 🤖 the first question: no wait for weights
                sync_api.expect(page.get_by_text('Model answered', exact=True)).to_have_count(1)
                page.wait_for_function(f"() => {line}.startsWith('✅ 🐍')")
                assert page.evaluate(mark) == '"✅"' and page.evaluate(gauge) is None and models == [CHAT.RUNTIME['model']]
                cam.hold(900)
                gif = ui.encode_gif(cam.shots)
            finally:
                browser.close()
    target = ui.gif_targets(ROOT / 'test-results' / 'chat-gauge', ['chat-gauge'], run_details=['timestamp'])
    target['chat-gauge'].write_bytes(gif)
    assert gif[:6] == b'GIF89a'


@pytest.mark.parametrize('width', [390, 1280])
def test_chat_in_chromium_loads_model_only_after_submit(width):
    """Use a 1-byte model response to observe requests without downloading the real model."""
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    python = """export const loadPyodide = async () => ({
      FS: {mkdirTree(){}, writeFile(){}}, runPython(){return '3.test'},
      pyimport(){let judged=false;return {configure_url(index, base){
        if (new URL(index).pathname !== '/media/chat/index.json' || new URL(base).pathname !== '/media/chat/')
          throw Error('chat setup did not receive absolute index and base URLs');
        return '🔎 1 files';
      },
        ask_nli_hypotheses(text){return text.includes("keyword hit") ? '{}' : '{"none":"No tool is required"}'},
        ask_messages: {callKwargs(text, {nli_scores}){judged=!!nli_scores && JSON.parse(nli_scores).none === 0.9;return '[]'}},
        ask_tools(){return '[]'},
        ask_html: {callKwargs(output,tokens,seconds,{nli_failed}){return '<p>'+(nli_failed?'Judge failed':judged?'Judge answered':'Model answered')+'</p>'}},
        reply_html: {callKwargs(){return '<p>Python answered</p>'}}}}   // 📍 a message goes with what is open beside the chat (kwargs)
    });"""
    engine = """export class Wllama {
      async loadModelFromUrl(url){await (await fetch(url)).arrayBuffer()}
      async createChatCompletion({onData}){onData({choices:[{delta:{content:'Model answered'}}]})}
      isMultithread(){return false}
      isSupportWebGPU(){return false}
    }"""
    with serve_static(SITE) as origin:
        base = f'{origin}/tools/'
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                context = browser.new_context(viewport={'width': width, 'height': 740})
                context.add_init_script(f"""localStorage.setItem('portfolio-llm', {json.dumps(CHAT.RUNTIME['model'])});
                  navigator.storage.estimate = async () => ({{usage: 6e8, quota: 1e10}});""")
                page, models, pyodide, judges, model_runtime = context.new_page(), [], [], [], []
                page.on('request', lambda r: model_runtime.append(r.url) if r.url.startswith(CHAT.RUNTIME['wllama']) else None)
                cors = {'Access-Control-Allow-Origin': '*'}
                page.route(lambda u: u.startswith(CHAT.RUNTIME['pyodide']), lambda r: (
                    pyodide.append(r.request.url), r.fulfill(content_type='text/javascript', headers=cors, body=python)))
                page.route(lambda u: u.startswith(CHAT.RUNTIME['wllama']), lambda r: r.fulfill(
                    content_type='text/javascript' if r.request.url.endswith('.js') else 'application/wasm',
                    headers=cors, body=engine if r.request.url.endswith('.js') else ''))
                page.route(CHAT.RUNTIME['model'], lambda r: (
                    models.append(r.request.url), r.fulfill(content_type='application/octet-stream', headers=cors, body=b'x')))
                page.route('**/nli-judge.js', lambda r: (
                    judges.append(r.request.url), r.fulfill(content_type='text/javascript', body='''
                        export const createNliJudge = () => ({close(){}, async score(text, hypotheses){
                            if (text === 'judge fails') throw new Error('offline');
                            if (text === 'empty candidate' && hypotheses.none) return {none:0.9};
                            throw new Error('unexpected input');
                        }});
                    ''')))
                page.goto(base)
                page.wait_for_function("document.documentElement.dataset.chatReady === 'true'")
                drawer = page.locator('.ui-chrome [data-menu=chat]')
                assert len(pyodide) == 1 and not drawer.evaluate('el => el.open')
                assert page.evaluate("performance.getEntriesByType('resource').every(e => !e.name.includes('pyodide'))")
                page.evaluate("location.hash = 'chat'")
                box = drawer.locator('[data-chat-input]')
                sync_api.expect(box).to_be_visible()
                sync_api.expect(drawer.locator('[data-chat-warm] button')).to_have_count(2)    # 🔥 offered, not taken: nothing loads
                assert models == model_runtime == []
                box.fill('/a')
                example = page.locator('[data-chat-say^="/ask"]').first
                example.hover()
                example.dispatch_event('touchstart')
                example.focus()
                drawer.locator('[data-chat-warm] button').filter(has_text='あとで').click()
                # Complete a plain Python request to flush UI events without asking for a model.
                box.fill('ordinary text')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Python answered', exact=True)).to_be_visible()
                assert models == model_runtime == []
                box.fill('/ask first question')
                box.press('Enter')
                answer = page.get_by_text('Model answered', exact=True)
                sync_api.expect(answer).to_have_count(1)
                assert models == [CHAT.RUNTIME['model']] and model_runtime
                box.fill('/ask another question')
                box.press('Enter')
                sync_api.expect(answer).to_have_count(2)
                assert models == [CHAT.RUNTIME['model']] and len(pyodide) == 1
                assert judges == []
                box.fill('/ask --nli keyword hit')
                box.press('Enter')
                sync_api.expect(answer).to_have_count(3)
                assert judges == []
                box.fill('/ask --nli empty candidate')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Judge answered', exact=True)).to_be_visible()
                assert len(judges) == 1
                box.fill('/ask --nli judge fails')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Judge failed', exact=True)).to_be_visible()
                assert len(judges) == 1
            finally:
                browser.close()


def test_tools_shell_has_one_normalized_return_link():
    from html.parser import HTMLParser
    from urllib.parse import urljoin

    class Anchors(HTMLParser):
        def __init__(self):
            super().__init__()
            self.targets = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "a" and "href" in attrs:
                self.targets.append(urljoin("https://example.test/tools/index.html", attrs["href"]))

    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    parser = Anchors()
    parser.feed(page)
    assert parser.targets.count("https://example.test/index.html#tools") == 1
    assert 'data-testid="portfolio-back"' not in page
    assert '<a class="ui-world-home" href="../index.html#tools"' in page


# ═══ 🐍 front page (scripts/front_page.py) ═══════════════════════════════════════════════════════════════════════
# The catalog rules and the four notations are Python; the browser only switches, filters and fills AI highlights.

def _front():
    spec = importlib.util.spec_from_file_location('front_page', ROOT / 'scripts/front_page.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text, self.links, self.units = [], [], []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'a' and 'href' in values:
            self.links.append(values['href'])
        if 'data-project' in values:
            self.units.append(values['data-project'])

    def handle_data(self, data):
        self.text.append(data)


def _read(fragment):
    parser = _Text()
    parser.feed(fragment)
    return ''.join(parser.text), parser.links, parser.units


def test_front_page_components_have_complete_tag_boundaries():
    """Every component can be rendered independently; user text is not a shell placeholder."""
    front = _front()

    class Boundary(HTMLParser):
        void = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

        def __init__(self):
            super().__init__()
            self.stack, self.roots = [], []

        def handle_starttag(self, tag, attrs):
            if not self.stack:
                self.roots.append(tag)
            if tag not in self.void:
                self.stack.append(tag)

        def handle_endtag(self, tag):
            assert self.stack and self.stack.pop() == tag

    card = {'id': 'sample', 'title': 'A < B & @@TOPICS@@', 'text': 'x & y',
            'from': ('A & B',), 'links': [('Open < now', './tools/#sample')]}
    sample = front.portal_card_html(card, frozenset({'tools/sample'}))
    assert 'A &lt; B &amp; @@TOPICS@@' in sample
    assert 'alt="🎥 A &lt; B &amp; @@TOPICS@@"' in sample
    assert 'x &amp; y' in sample
    assert front._link('https://example.test/?a=1&b=2', 'A < B') == (
        '<a href="https://example.test/?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">A &lt; B</a>')
    assert front.topic_buttons([{'topics': ['a"<&']}]) == (
        '<button type="button" class="tag-btn active" data-tag="all" aria-pressed="true">All</button>'
        '<button type="button" class="tag-btn" data-tag="a&quot;&lt;&amp;" aria-pressed="false">a"&lt;&amp;</button>')
    components = (
        ('head', front.head_html('body{color:red}')),
        ('header', front.header_html()),
        ('section', front.intro_section_html()),
        ('section', front.profile_section_html('<template id="profile-test"></template>')),
        ('section', front.projects_section_html('<template id="projects-test"></template>', '<button>All</button>')),
        ('section', front.highlights_section_html('<template id="highlight-test"></template>')),
        ('article', sample),
        ('div', front.portal_cards()),
        ('section', front.tools_section_html()),
    )
    for root, fragment in components:
        reader = Boundary()
        reader.feed(fragment)
        reader.close()
        assert reader.roots == [root]
        assert reader.stack == []
    assert front.portal_cards().count('<article class="card portal-card">') == len(front.PORTAL)
    assert front.portal_cards().strip().endswith('</div>')
    assert '@@TOPICS@@' in front.projects_section_html('<template>@@TOPICS@@</template>', '<button>All</button>')
    assert '@@VIEWS:profile@@' in front.profile_section_html('<template>@@VIEWS:profile@@</template>')


def test_front_page_catalog_shows_active_repositories_and_curation_cannot_override_them():
    front = _front()
    repo = lambda name, **more: {'name': name, 'url': f'https://github.com/myon-bioinformatics/{name}', **more}
    catalog = {'repos': [repo('Kept', description='From GitHub', topics=['python', 'cli']), repo('Legacy', archived=True, topics=['legacy-topic']),
                         repo('Future', description=None, readmeSummary='New README summary', topics=['future-topic']), repo('Bare')]}
    curated = [{'name': 'Kept', 'desc': 'Curated text', 'topics': ['curated-topic', 'python']},
               {'name': 'Removed-repository', 'desc': 'Stale entry'}]
    for url in ('https://example.com/stale', catalog['repos'][0]['url']):
        with pytest.raises(ValueError, match='Unsupported project curation fields: url'):
            front.project_catalog(catalog, [dict(curated[0], url=url)])
    with pytest.raises(ValueError, match='Duplicate project curation'):
        front.project_catalog(catalog, [curated[0], curated[0]])
    projects = {p['name']: p for p in front.project_catalog(catalog, curated)}
    assert list(projects) == ['Kept', 'Future', 'Bare']                                  # archived and stale curated entries never show
    assert projects['Kept'] == {'name': 'Kept', 'desc': 'Curated text', 'url': 'https://github.com/myon-bioinformatics/Kept',
                                'topics': ['curated-topic', 'python', 'cli'], 'archived': False}   # the catalog owns the URL
    assert projects['Future']['desc'] == 'New README summary'                            # a refreshed repository needs no curated card
    assert projects['Bare']['desc'] == 'Explore the source and README on GitHub.'
    assert [p['name'] for p in front.project_catalog(catalog, [])] == ['Kept', 'Future', 'Bare']   # no curation at all
    with pytest.raises(ValueError, match='Invalid repository catalog'):                  # a broken catalog fails the build
        front.project_catalog({}, curated)


def test_front_page_notations_carry_the_same_profile_and_projects():
    front = _front()
    profile = json.loads((ROOT / 'profile.json').read_text(encoding='utf-8'))
    projects = front.project_catalog(json.loads((ROOT / 'api/repos.json').read_text(encoding='utf-8')),
                                     json.loads((ROOT / 'projects.json').read_text(encoding='utf-8')))
    assert json.loads(_read(front.profile_html(profile, 'json'))[0]) == profile          # the JSON notation is the data itself
    names = [p['name'] for p in projects]
    urls = sorted({p[key] for p in projects for key in ('url', 'pages', 'page') if p.get(key)})   # 🐙 repository · 🌐 Pages · 📄 portfolio page
    for notation in ('web', 'xml', 'json', 'markdown'):
        text, links, units = _read(front.projects_html(projects, notation))
        assert units == names, notation                                                  # one removable unit per project
        assert sorted(set(links)) == urls, notation
        assert profile['career'][0]['title'] in _read(front.profile_html(profile, notation))[0], notation
    # Without the comma the page script drops after the last shown project, the JSON notation parses back to the catalog.
    listing = front.projects_html(projects, 'json')
    last = listing.rindex(front._LAST_COMMA)
    assert json.loads(_read(listing[:last] + listing[last + len(front._LAST_COMMA):])[0]) == projects
    text = _read(front.projects_html(projects, 'xml'))[0]
    assert text.startswith('<Projects>') and text.endswith('</Projects>') and text.count('<Project name=') == len(projects)
    assert '<script' not in front.profile_html({**profile, 'about': '<script>alert(1)</script>'}, 'web')   # data is escaped


def test_front_page_ai_highlight_templates_have_the_same_slots_in_every_notation():
    front = _front()
    for notation in ('web', 'xml', 'json', 'markdown'):
        frame = front.highlights_html(notation)
        assert frame.count('<template data-item>') == 1, notation
        fields = set(re.findall(r'data-field="(\w+)"', frame))
        assert {'name', 'desc', 'language'} <= fields and fields & {'stars', 'starsLabel'}, (notation, fields)
        assert 'data-href="url"' in frame and 'href="' not in frame.replace('data-href="', ''), notation   # links are filled, never written


def test_front_page_offers_the_shared_colour_themes_and_embeds_no_unsafe_json():
    """⚙️ holds both: 🎨 the site's colours (the chrome's, so tools/ shares the choice) and 🎛️ this page's display mode; the header has neither."""
    front = _front()
    ui = pytest.importorskip('pysaiyanweboo')
    page = PAGES.render_front()['index.html'].decode('utf-8')
    settings = page[page.index('data-menu="settings"'):page.index('data-menu="spots"')]
    for name in ui.theme_palettes():
        assert f'<option value="{name}">' in settings and f'body[data-ui-theme="{name}"]' in page, name
    assert set(front.MODES) == {'modern', 'xml-like', 'json', 'markdown', 'github-like'}
    mode_options = settings[settings.index('data-chrome-choice="mode"'):].split('</select>', 1)[0]
    assert re.findall(r'<option value="([a-z-]+)">', mode_options) == list(front.MODES)
    assert 'id="theme-select"' not in page and 'id="view-mode-select"' not in page
    page = front.document()
    data = page[page.index('id="projects-data">') + len('id="projects-data">'):]
    assert '<' not in data[:data.index('</script>')]                                     # nothing can close the script element early


# ═══ 🧭 canonical data (docs/ssot.md) ═══════════════════════════════════════════════════════════════════════
# One owner per fact: api/repos.json (repository facts), projects.json (curation), services.json (endpoints),
# profile.json (person). These are the relationships between them.

SERVICE_KINDS = {'external-profile', 'static-data', 'pages', 'mcp-stub'}


def canonical_data_errors(profile: dict, projects: list, catalog: dict, registry: dict) -> list[str]:
    errors = []
    repos = {repo['name']: repo for repo in catalog['repos']}
    services = registry.get('services') or {}
    for project in projects:
        repo = repos.get(project['name'])
        if repo is None:
            errors.append(f"projects.json references unknown repository: {project['name']}")
        unknown = set(project) - {'name', 'desc', 'topics'}
        if unknown:
            errors.append(f"unsupported project curation fields for {project['name']}: {', '.join(sorted(unknown))}")

    def url(*path):
        entry = services
        for key in path:
            entry = (entry or {}).get(key)
        return (entry or {}).get('url')

    for path in (('account', 'github'), ('portfolio', 'pages'), ('portfolio', 'profileData'),
                 ('portfolio', 'projectsData'), ('portfolio', 'repositoryCatalog')):
        if not url(*path):
            errors.append(f"services.json is missing required service URL: {'.'.join(path)}")
    if url('portfolio', 'repositoryCatalog') != 'https://myon-bioinformatics.github.io/api/repos.json':
        errors.append('portfolio.repositoryCatalog must point to the canonical repos.json endpoint')
    links = profile.get('links') or {}
    if links.get('portfolio') != url('portfolio', 'pages'):
        errors.append('profile.links.portfolio must match services.portfolio.pages.url')
    if links.get('github') != url('account', 'github'):
        errors.append('profile.links.github must match services.account.github.url')

    def check_entry(path, entry):
        if not isinstance(entry, dict):
            return
        if 'kind' in entry or 'url' in entry:
            if entry.get('kind') not in SERVICE_KINDS:
                errors.append(f"unknown service kind at {path}: {entry.get('kind')}")
            if not entry.get('url'):
                errors.append(f'missing URL at {path}')
            return
        for key, value in entry.items():
            check_entry(f'{path}.{key}', value)

    check_entry('services', services)
    for name, group in (services.get('projects') or {}).items():
        if not isinstance(group, dict):
            errors.append(f'invalid project service group at services.projects.{name}')
            continue
        repo = repos.get(name)
        if repo is None:
            errors.append(f'services.json references unknown repository: {name}')
            continue
        if not group:
            errors.append(f'empty project service group for {name}')
        seen_urls = set()
        repository_urls = {repo.get('url'), repo.get('pages')}
        for service_name, service in group.items():
            if not isinstance(service, dict):
                continue
            endpoint = service.get('url')
            if not endpoint:
                continue
            if endpoint in repository_urls or service_name == 'repository':
                errors.append(f'redundant repository endpoint for {name}.{service_name}')
            if endpoint in seen_urls:
                errors.append(f'duplicate project service URL for {name}.{service_name}')
            seen_urls.add(endpoint)
        prefix = f'https://myon-bioinformatics.github.io/{name}/'
        # 🧰 a tool built here from this repository lives at its feature route (TOOL_SOURCES), not at the repository's name
        built_here = tuple(f'https://myon-bioinformatics.github.io/tools/#{card["id"]}' for card in PAGES._front_module().portal_tools()
                           if card.get('build', {}).get('repository') == f'myon-bioinformatics/{name}')
        for service_name, service in group.items():
            if not isinstance(service, dict):
                errors.append(f'invalid service entry at services.projects.{name}.{service_name}')
            elif service.get('kind') in ('pages', 'mcp-stub') and service.get('url') and not service['url'].startswith((prefix, *built_here)):
                errors.append(f'{service_name} URL for {name} must be under {prefix}')
    return errors


def _canonical_data():
    return [json.loads((ROOT / name).read_text(encoding='utf-8'))
            for name in ('profile.json', 'projects.json', 'api/repos.json', 'services.json')]


def test_canonical_data_relationships_hold():
    assert canonical_data_errors(*_canonical_data()) == []


def test_canonical_data_check_reports_drift():
    profile, projects, catalog, registry = _canonical_data()
    name = next(iter(registry['services']['projects']))
    group = registry['services']['projects'][name]
    group['alias'] = dict(group['slides'])
    group['repository'] = {'kind': 'repository', 'url': next(repo['url'] for repo in catalog['repos'] if repo['name'] == name)}
    group['pages'] = {'kind': 'pages', 'url': 'https://example.test/elsewhere/'}
    projects = projects + [{'name': 'no-such-repository'}]
    existing = projects[0]['name']
    projects[0]['url'] = next(repo['url'] for repo in catalog['repos'] if repo['name'] == existing)
    registry['services']['portfolio']['broken'] = {'kind': 'unknown-kind', 'url': ''}
    errors = canonical_data_errors(profile, projects, catalog, registry)
    assert 'projects.json references unknown repository: no-such-repository' in errors
    assert f'unsupported project curation fields for {existing}: url' in errors
    assert f'pages URL for {name} must be under https://myon-bioinformatics.github.io/{name}/' in errors
    assert f'duplicate project service URL for {name}.alias' in errors
    assert f'redundant repository endpoint for {name}.repository' in errors
    assert 'unknown service kind at services.portfolio.broken: unknown-kind' in errors
    assert 'missing URL at services.portfolio.broken' in errors


# ═══ 📱 home screen ═══════════════════════════════════════════════════════════════════════════════════════
# A shortcut or home-screen icon of the portfolio opens index.html with its label and icon (manifest.webmanifest);
# a shortcut of a tool page opens that page. Every local link and asset of these pages resolves.

class PageParser(HTMLParser):
    """<title>, <link> attributes, named <meta> contents, ids, and every href/src of one page."""
    def __init__(self):
        super().__init__()
        self.title, self.links, self.metas, self.ids, self.refs, self._in_title = "", [], {}, set(), [], False
    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.ids.update([values["id"]] if "id" in values else [])
        self.ids.update((values.get("data-routes") or "").split())           # 🖼️ the #sections a framed panel holds
        self.links += [values] if tag == "link" else []
        self.metas.update({values["name"]: values.get("content")} if tag == "meta" and "name" in values else {})
        self.refs += [(tag, key, values[key]) for key in ("href", "src") if values.get(key)]
        self._in_title = tag == "title"
    def handle_endtag(self, tag):
        self._in_title = False
    @classmethod
    def of(cls, text):
        parser = cls()
        parser.feed(text)
        return parser
    def handle_data(self, data):
        self.title += data if self._in_title else ""


def parse_page(path):
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def rel_links(page, rel):
    return [link for link in page.links if rel in (link.get("rel") or "").split()]


def png_size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    return "{}x{}".format(*struct.unpack(">II", data[16:24]))


def home_manifest():
    return json.loads((SITE / "manifest.webmanifest").read_text(encoding="utf-8"))


def largest_icon(manifest):
    return max(manifest["icons"], key=lambda icon: int(icon["sizes"].split("x")[0]))


def test_home_screen_shortcut_opens_the_portfolio_with_its_label_and_real_icons():
    manifest = home_manifest()
    # 🏠 The icon opens index.html, the whole site is in scope, and it opens in the browser ("browser"), so the
    # other repositories' Pages it links to keep their back button.
    assert (manifest["id"], manifest["start_url"], manifest["scope"], manifest["display"]) == ("./", "./", "./", "browser")
    page = parse_page(SITE / "index.html")
    assert manifest["name"] == page.title
    assert len(manifest["short_name"]) <= 12                       # longer home-screen labels are cut off
    for icon in manifest["icons"]:
        assert icon["type"] == "image/png" and icon["sizes"] == png_size(SITE / icon["src"]), icon
    assert int(largest_icon(manifest)["sizes"].split("x")[0]) >= 144   # Chromium's smallest home-screen icon


def test_home_screen_index_head_matches_the_manifest():
    page, manifest = parse_page(SITE / "index.html"), home_manifest()
    assert [link["href"] for link in rel_links(page, "manifest")] == ["./manifest.webmanifest"]
    largest = largest_icon(manifest)
    [touch] = rel_links(page, "apple-touch-icon")                  # 🍎 iOS: icon and label come from the page itself
    assert (touch["href"], touch["sizes"]) == ("./" + largest["src"], largest["sizes"])
    assert page.metas["apple-mobile-web-app-title"] == page.metas["application-name"] == manifest["short_name"]
    for icon in rel_links(page, "icon"):
        assert (SITE / icon["href"]).is_file(), icon
        assert icon.get("type") != "image/png" or icon["sizes"] == png_size(SITE / icon["href"]), icon


def test_home_screen_tool_page_shortcuts_open_that_page_and_show_an_icon():
    for name in (PAGES.SHELL_PAGE,):
        page = parse_page(SITE / name)
        # 🔗 With the portfolio manifest linked, Android would open index.html instead of this page.
        assert not rel_links(page, "manifest"), name
        label = page.metas["apple-mobile-web-app-title"]         # 🏷️ the <title> would be cut off under the icon
        assert label == page.metas["application-name"] and len(label) <= 12, (name, label)
        for rel in ("icon", "apple-touch-icon"):
            [icon] = rel_links(page, rel)
            png_size((SITE / name).parent / icon["href"])
    assert "img-src 'self'" in shell_frame('html-import')   # 🖼️ the framed HTML import's CSP lets images load


def test_home_screen_every_local_link_and_asset_resolves():
    import base64
    import binascii
    from xml.etree import ElementTree as ET

    # The generated site is immutable during this check; keep only fragment IDs for targets.
    pages = {name: parse_page(SITE / name) for name in ("index.html", PAGES.SHELL_PAGE)}
    ids_by_path = {(SITE / name).resolve(): page.ids for name, page in pages.items()}

    def check_reference(name, tag, attribute, ref):
        url = urlparse(ref)
        if url.scheme == "data":
            # DRAgoWing embeds its static SVG as an image, never as an active document or link.
            header, _, payload = ref.partition(",")
            assert (tag, attribute, header) == ("img", "src", "data:image/svg+xml;base64"), (name, tag, attribute, header)
            assert ET.fromstring(base64.b64decode(payload, validate=True)).tag == "{http://www.w3.org/2000/svg}svg"
            return
        if url.scheme:                                            # 🌐 other sites
            assert url.scheme == "https", (name, ref)
            return
        base = SITE if url.path.startswith("/") else (SITE / name).parent
        target = (base / url.path.lstrip("/")).resolve() if url.path else SITE / name
        target = target / "index.html" if target.is_dir() else target
        assert target.is_file(), (name, ref)
        if url.fragment and target.suffix == ".html":
            key = target.resolve()
            if key not in ids_by_path:
                ids_by_path[key] = parse_page(target).ids
            assert url.fragment in ids_by_path[key], (name, ref)

    for name, page in pages.items():
        for tag, attribute, ref in page.refs:
            check_reference(name, tag, attribute, ref)

    prefix = "data:image/svg+xml;base64,"
    svg = prefix + base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"/>').decode()
    for markup in (f'<a href="{svg}">link</a>', f'<script src="{svg}"></script>',
                   '<img src="data:text/html;base64,PGh0bWwvPg==">',
                   f'<img src="{prefix}not-base64">', f'<img src="{prefix}PGh0bWwvPg==">',
                   '<a href="http://example.test/">link</a>'):
        with pytest.raises((AssertionError, binascii.Error, ET.ParseError)):
            check_reference(PAGES.SHELL_PAGE, *PageParser.of(markup).refs[0])
    # A cached target still rejects missing fragments; missing paths are not hidden by the cache.
    for ref in ("#__missing_home_screen_fragment__", "__missing_home_screen_page__.html#missing"):
        with pytest.raises(AssertionError):
            check_reference(PAGES.SHELL_PAGE, "a", "href", ref)


def test_home_screen_in_chromium_with_a_gif():
    """Chromium reads the manifest, loads every icon, opens start_url, and a tool page keeps its own shortcut.

    The frames, with a sketch of the home-screen tiles, go to test-results/home-screen/home-screen-shortcut-<UTC>.gif.
    """
    sync_api = pytest.importorskip("playwright.sync_api")
    ui = pytest.importorskip("pysaiyanweboo")
    import base64
    from html import escape
    from btk import serve_static

    load = """hrefs => Promise.all(hrefs.map(href => new Promise(done => { const image = new Image();
        image.onload = () => done(image.naturalWidth + "x" + image.naturalHeight); image.onerror = () => done("error"); image.src = href; })))"""
    with serve_static(SITE) as origin:
        base, manifest, frames = f"{origin}/", home_manifest(), []
        with sync_api.sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(channel="chromium")
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f"Chromium is not installed: {exc}")
            page = browser.new_page(viewport={"width": 392, "height": 840}, is_mobile=True, has_touch=True)
            page.route("https://**", lambda route: route.abort())  # no external data or avatars
            page.goto(base + "index.html")
            cdp = page.context.new_cdp_session(page)
            read = cdp.send("Page.getAppManifest")
            assert read["errors"] == [] and read["url"] == base + "manifest.webmanifest"
            app = read["manifest"]
            assert (app["id"], app["startUrl"], app["scope"], app["name"]) == (base, base, base, manifest["name"])
            assert [icon["url"] for icon in app["icons"]] == [base + icon["src"] for icon in manifest["icons"]]
            assert json.loads(read["data"])["short_name"] == manifest["short_name"]
            # Chromium finds nothing missing. It only notes that this is a shortcut rather than an app window
            # ("browser" display, chosen above), and that a test context is incognito.
            reasons = {error["errorId"] for error in cdp.send("Page.getInstallabilityErrors")["installabilityErrors"]}
            assert reasons <= {"manifest-display-not-supported", "in-incognito"}, reasons
            head = page.evaluate("""() => [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"]')]
                .map(link => [link.href, link.sizes.value])""")
            # Icons load in a page of their own: with any route in place, Chromium refuses favicon.ico to new Image().
            probe = browser.new_page()
            probe.goto(base + "manifest.webmanifest")
            sizes = probe.evaluate(load, [base + icon["src"] for icon in manifest["icons"]] + [href for href, _ in head])
            assert sizes[:len(manifest["icons"])] == [icon["sizes"] for icon in manifest["icons"]]
            for (href, declared), actual in zip(head, sizes[len(manifest["icons"]):]):
                assert actual != "error" and (actual in declared.split() if declared else True), (href, declared, actual)
            frames.append((page.screenshot(), "🧬 index.html · manifest ✅ · icons " + " ".join(sizes)))

            # 📱 How the tiles look (a sketch: 64px icon, 80px label): the portfolio on iOS and Android, then each tool page.
            #    An icon served by another repository's Pages shows as 🌐; every label has to fit without "…".
            tiles = [("🍎 iOS", base + largest_icon(manifest)["src"], manifest["short_name"]),
                     ("🤖 Android", base + largest_icon(manifest)["src"], manifest["short_name"])]
            for name in (PAGES.SHELL_PAGE,):
                tool = parse_page(SITE / name)
                [touch] = rel_links(tool, "apple-touch-icon")
                local = not touch["href"].startswith("/")
                tiles.append(("📄 " + name.split("/")[1], base + str(Path(name).parent / touch["href"]) if local else None,
                              tool.metas["apple-mobile-web-app-title"]))
            tile_html = "".join(f'<figure><figcaption>{escape(kind)}</figcaption>'
                                + (f'<img src="{src}" alt="" width="64" height="64">' if src else '<b>🌐</b>')
                                + f'<span>{escape(label)}</span></figure>' for kind, src, label in tiles)
            page.set_content(ui.render_document(title="home screen", trusted_html=f"<main>{tile_html}</main>", css=(
                "main{display:flex;flex-wrap:wrap;gap:24px;padding:32px;background:#1e2a3a;min-height:100vh;align-content:flex-start;"
                "font-family:Meiryo,'メイリオ',sans-serif}"
                "figure{margin:0;width:80px;text-align:center;color:#fff;font-size:12px}figcaption{margin-bottom:8px;opacity:.8}"
                "img,b{border-radius:16px;display:block;margin:0 auto 8px;width:64px;height:64px}b{font-size:40px;line-height:64px;background:#2e3e52}"
                "span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}")))
            page.wait_for_function("() => [...document.images].every(image => image.complete && image.naturalWidth > 0)")
            cut = page.evaluate("() => [...document.querySelectorAll('figure span')].filter(s => s.scrollWidth > s.clientWidth).map(s => s.textContent)")
            assert cut == [], cut
            frames.append((page.screenshot(), "📱 tiles (sketch) · " + " · ".join(label for _, _, label in tiles)))

            page.goto(app["startUrl"])                               # 👆 tapping the shortcut
            assert page.title() == manifest["name"]
            frames.append((page.screenshot(), "👆 start_url → " + page.title()))

            probe.goto(base + "tools/")                              # 🧰 the one screen
            assert probe.context.new_cdp_session(probe).send("Page.getAppManifest")["url"] == ""   # its shortcut opens this page
            icons = probe.evaluate("""() => [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"]')].map(l => l.href)""")
            assert probe.evaluate(load, icons) == ["32x32", "170x170"]
            page.goto(base + "tools/")
            frames.append((page.screenshot(), "🧰 " + page.title() + " · no manifest · icons 32x32 170x170"))
            page.locator(".ui-chrome a.ui-world-home").click()
            page.wait_for_url(base + "index.html#tools")
            frames.append((page.screenshot(), "↩️ 🏠 → index.html#tools"))

            recorder = browser.new_page()
            recorder.set_content(ui.gif_recorder_document())
            recorder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 392, "height": 840, "caption": 32})
            recorder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption,
                                                           "ok": True, "delay": 1200} for png, caption in frames])
            gif = base64.b64decode(recorder.evaluate("() => rec.encodeBase64({})")["gif"])
            browser.close()
    target = ui.gif_targets(ROOT / "test-results" / "home-screen", ["home-screen-shortcut"], run_details=["timestamp"])
    target["home-screen-shortcut"].write_bytes(gif)
    assert gif[:6] == b"GIF89a"


# ═══ 📥 HTML import ═══════════════════════════════════════════════════════════════════════════════════════

extractor = PAGES.load_module('html_snapshot', 'tools/vendor/lab/html_snapshot.py')
CASES = json.loads((ROOT / 'tests/fixtures/html-import/cases.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('case', CASES, ids=lambda c: c['name'])
def test_shared_contract(case, monkeypatch):
    def deny(*args, **kwargs):
        raise AssertionError('fixture extraction must be offline')

    monkeypatch.setattr(socket.socket, 'connect', deny)
    if 'error' in case:
        with pytest.raises(ValueError) as caught:
            extractor.extract(case['html'], case['url'], case['profile'], case['selector'])
        assert str(caught.value) == case['error']
    else:
        result = extractor.extract(case['html'], case['url'], case['profile'], case['selector'])
        result.pop('tag_counts')
        assert result == case['expected']


def test_generated_page_is_current():
    # Built by the site builder from this repository's source (not kept in git, not in the lock: only the generator's assets are).
    import pysaiyanweboo as ui
    lock = json.loads((ROOT / 'pswb-assets.lock.json').read_text(encoding='utf-8'))
    built = PAGES.render_pages(ui)[PAGES.HTML_IMPORT].decode('utf-8')
    mounted = shell_frame('html-import')
    assert mounted is not None
    # Compare the actual staged iframe body, allowing only the shell's documented link relocation.
    body = re.search(r'<main\b[^>]*>.*?</main>', built, re.S)[0]
    assert body.replace('href="../../docs/html-import.md"', 'target="_top" href="/docs/html-import.md"') in mounted
    assert '<base href="./html-import/">' in mounted
    assert 'Content-Security-Policy' in mounted
    assert '<script type="module" src="/tools/html-import/extract.mjs"></script>' in mounted
    assert PAGES.HTML_IMPORT not in lock['outputs'] and 'pages' not in lock
    assert not (SITE / 'tools/html-import/index.html').exists()


def test_fixture_oracles_are_explicit():
    # Independent checks of the contract: not just regeneration from Python.
    by_name = {c['name']: c for c in CASES}
    assert by_name['article']['expected']['text'] == 'A Hello world ! Link'
    assert by_name['multiple']['expected']['text'] == 'A nested B'
    assert by_name['multiple']['expected']['scope_count'] == 2
    assert by_name['main']['expected']['text'] == 'Main a b 日'
    assert by_name['links']['expected']['links'] == [
        {'text': 'R', 'url': 'https://example.test/r'},
        {'text': 'X', 'url': 'https://example.test/dir/page#x'},
        {'text': 'A', 'url': 'https://other.test/a'},
        {'text': 'B', 'url': 'https://other.test/b'},
    ]
    assert by_name['whitespace']['expected']['text'] == 'A B C'


# ═══ 💬 chat ═══════════════════════════════════════════════════════════════════════════════════════════

def test_lab_ref_matches_published_source_for_both_ci_jobs():
    """Static and browser jobs test the exact source revision published by record_chat."""
    workflow = (ROOT / '.github/workflows/ci.yml').read_text()
    refs = re.findall(r'repository: myon-bioinformatics/MAKIMONO\n\s+ref: (\S+)\n\s+path: \.test-deps/MAKIMONO\n', workflow)
    assert re.fullmatch(r"[0-9a-f]{40}", CHAT.LAB_COMMIT)
    assert refs == [CHAT.LAB_COMMIT, CHAT.LAB_COMMIT], refs
    assert re.findall(r'repository: myon-bioinformatics/MAKIMONO\n\s+ref: (\S+)\n\s+path: \.test-deps/makimono\n', workflow) == ['main']
    assert 'MAKIMONO' not in (ROOT / '.github/workflows/html-import.yml').read_text()     # 🐳 the Docker contract builds no lab


CHAT = PAGES._chat()


def test_server_info_version_is_the_recorded_makimono_commit():
    """💬 The chat's MCP server reports the short commit recorded for the MAKIMONO repository, and '-' when it has none."""
    assert CHAT._server_info({'lab_commit': 'a1b2c3d4e5', 'commits': {'MAKIMONO': 'fffffff'}}) == {'name': 'myon-bioinformatics chat', 'version': 'a1b2c3d'}
    assert CHAT._server_info({'commits': {'MAKIMONO': 'fffffff'}})['version'] == '-'
    assert CHAT._server_info({'commits': {'mcp-toolcall-lab': 'a1b2c3d4e5'}})['version'] == '-'
    assert CHAT._server_info(None)['version'] == '-'


@pytest.mark.parametrize(('layout', 'preload'), [
    ('repository', 'foreign'), ('bundle', 'foreign'), ('bundle', 'same'), ('bundle', 'none'),
])
@pytest.mark.parametrize('provider_name', ['mcp_inprocess', 'xprobe'])
def test_chat_session_source_identity_in_fresh_python(tmp_path, layout, preload, provider_name):
    """A preloaded name cannot replace the selected provider; the actual Worker source bundle remains usable."""
    bundle = tmp_path / 'bundle'
    for name, source in PAGES.chat_sources().items():
        path = bundle / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding='utf-8')
    source = ROOT / 'scripts/chat.py' if layout == 'repository' else bundle / 'chat.py'
    provider_path = {'mcp_inprocess': 'tools/vendor/lab/mcp_inprocess.py', 'xprobe': 'vendor/xprobe.py'}[provider_name]
    provider = ROOT / provider_path if layout == 'repository' else bundle / f'{provider_name}.py'
    foreign = tmp_path / 'unrelated.py'
    foreign.write_text('unrelated = True\n', encoding='utf-8')
    code = '''
import importlib.util, sys
from pathlib import Path
bundle, source, provider, foreign = map(Path, sys.argv[1:5])
mode = sys.argv[5]
provider_name = sys.argv[6]
assert sys.flags.no_site
sys.path.insert(0, str(bundle))
if mode != 'none':
    path = foreign if mode == 'foreign' else provider
    spec = importlib.util.spec_from_file_location(provider_name, path)
    preloaded = importlib.util.module_from_spec(spec)
    sys.modules[provider_name] = preloaded
    spec.loader.exec_module(preloaded)
spec = importlib.util.spec_from_file_location('chat', source)
chat = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(chat)
except ImportError as exc:
    assert mode == 'foreign', str(exc)
    assert str(exc) == f'module name already bound to another source: {provider_name}'
    assert sys.modules[provider_name] is preloaded
    print('rejected')
else:
    assert mode != 'foreign'
    loaded = getattr(chat, provider_name)
    assert Path(loaded.__file__).resolve() == provider.resolve()
    if mode == 'same':
        assert loaded is preloaded
    chat._STATE['lab'] = False
    result = chat.mcp_rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                          'params': {'name': 'find', 'arguments': {}}},
                         {'files': [['Example', 'data.json', 10]], 'commits': {'Example': 'a' * 40}})['result']
    assert not result['isError'] and 'data.json' in result['content'][0]['text']
    print('accepted')
'''
    command = CHAT.cli_args.Command((sys.executable, '-S', '-c', code, str(bundle), str(source), str(provider), str(foreign), preload, provider_name))
    result = CHAT.cli_args.run_command(command, cwd=tmp_path, timeout=15, max_output_bytes=16_384)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == ('rejected' if preload == 'foreign' else 'accepted')


CHAT_INDEX = {'schema': 'chat-index/1', 'owner': 'myon-bioinformatics',
              'commits': {'onto': 'a' * 40, 'Aoi': 'b' * 40, 'TaxOntOy': 'c' * 40, 'OnTautoLogy': 'd' * 40},
              'files': [['onto', 'docs/graph.json', 120], ['Aoi', 'cycles/c001/outputs/allocation.jsonl', 80],
                        ['Aoi', 'cycles/c003/units.jsonl', 40 * 1024 ** 2], ['TaxOntOy', 'package.json', 30],
                        ['TaxOntOy', 'otl-relations.json', 64], ['OnTautoLogy', 'examples/concepts.jsonl', 900]],
              'scan_errors': {},
              'repos': {'onto': 'ONTO: an index linking ontology-related repositories', 'Aoi': 'Hypothesis-driven baseball analytics.',
                        'TaxOntOy': 'TaxOntOy: Taxonomy × Ontology', 'OnTautoLogy': 'Stdlib-only Python graphlib knowledge graph.'}}
CHAT_CONCEPTS = {'schema': 'ontautology-concepts/1',                    # 🧬 a small ledger in OnTautoLogy's shape (both entry forms)
                 'concepts': {'ギター': {'id': 'C001-guitar', 'elements': ['楽器', '弦楽器', '撥弦', 'フレット', '6弦標準']},
                              'ベース': ['楽器', '弦楽器', '撥弦', 'フレット', '4弦標準', '低音主体'],
                              'ウクレレ': ['楽器', '弦楽器', '撥弦', 'フレット', '4弦標準', '小型'],
                              'バイオリン': ['楽器', '弦楽器', '擦弦', '4弦標準', '弓で弾く'],
                              'マリオ': ['ゲームキャラクター', '帽子', '赤色', '兄'], 'ルイージ': ['ゲームキャラクター', '帽子', '緑色', '弟']},
                 'similar': [['ギター', 'ベース'], ['ギター', 'ウクレレ'], ['ギター', 'バイオリン'], ['マリオ', 'ルイージ']],
                 'names': {'ギター': ['英名:Guitar', '略称:ギタ'],      # 🎩 ties; 👻 is ルイージ's (同じ beats 代用), so マリオ's face is 🍄
                           'マリオ': ['英名:Mario', '主役シリーズ:スーパーマリオ', '絵文字略称/似たもの:🍄', '絵文字略称/代用:👻', '絵文字略称:🎩'],
                           'ルイージ': ['同音語:類似', '絵文字略称/同じ:👻', '絵文字略称:🎩', '別名:マリオ']},   # マリオ stays マリオ
                 'name_basis': {'絵文字略称': ['同じ', '代用', '似たもの']}}


def _concept_jsonl(*documents):
    return ''.join(json.dumps({'id': ident, 'document': doc}, ensure_ascii=False) + '\n'
                   for ident, doc in documents)


CHAT_RAW = {'onto/docs/graph.json': json.dumps({'schema': 'graph/1', 'nodes': [{'id': 'a'}, {'id': 'b'}], 'edges': [['a', 'b']]}),
            'OnTautoLogy/examples/concepts.jsonl': _concept_jsonl(('concepts-20261115', CHAT_CONCEPTS)),
            'Aoi/cycles/c001/outputs/allocation.jsonl': '{"team": "d", "z": -0.7}\n{"team": "s", "z": 0.2}\n'}


def _chat_fetch(url):
    path = url.split('raw.githubusercontent.com/myon-bioinformatics/', 1)[1]
    name, _, rest = path.partition('/')
    return CHAT_RAW[f'{name}/{rest.split("/", 1)[1]}']


LAB_CHECKOUT = ROOT / '.test-deps' / 'MAKIMONO'     # 🔌 where CI checks the lab out (ci.yml pins the commit)
needs_lab = pytest.mark.skipif(not (LAB_CHECKOUT / '.git').exists(), reason='🔌 needs the MAKIMONO checkout CI makes in .test-deps')


def _lab_fetch(url):
    """🔌 The lab's code as record_chat copies it (lab/…); PokéAPI and MediaWiki answered from the lab's own fixtures."""
    if url.startswith('lab/'):
        return (LAB_CHECKOUT / url[4:]).read_text(encoding='utf-8')
    if url.startswith(CHAT.POKEAPI.format(name='')):
        if url.endswith('/ditto'):
            return (LAB_CHECKOUT / 'fixtures/pokeapi/ditto.json').read_text(encoding='utf-8')
        raise OSError(f'HTTP 404: {url}')
    if '.wikipedia.org/w/api.php?' in url:
        assert 'origin=%2A' in url                                           # 🌐 CORS for the page
        return (LAB_CHECKOUT / 'fixtures/wikipedia/exampleville_extract.json').read_text(encoding='utf-8')
    return _chat_fetch(url)


@pytest.fixture
def mcp_session(monkeypatch):
    """A new shared MCP session and optional readers, with no trace or route."""
    for key, value in {'lab': None, 'session': None, 'context': None, 'route': None, 'trace': [], 'calls': []}.items():
        monkeypatch.setitem(CHAT._STATE, key, value)


def test_chat_local_tools_use_shared_session_when_optional_lab_cannot_load(mcp_session, monkeypatch):
    """Missing readers leave local tools callable through the same protocol and argument checks."""
    monkeypatch.setitem(sys.modules, 'makimonolib.jev_router', None)
    monkeypatch.setitem(CHAT._STATE, 'test_report', None)
    fetched, ran = [], []

    def offline(url):
        fetched.append(url)
        raise OSError('offline')

    run = CHAT._run_tool

    def observe(name, arguments, index, fetch):
        ran.append((name, arguments))
        return run(name, arguments, index, fetch)

    monkeypatch.setattr(CHAT, '_run_tool', observe)
    rpc = lambda message: CHAT.mcp_rpc(message, CHAT_INDEX, offline)
    listed = rpc({'jsonrpc': '2.0', 'id': 101, 'method': 'tools/list'})['result']['tools']
    assert fetched and CHAT._STATE['lab'] is False
    assert type(CHAT._STATE['session']) is CHAT.mcp_inprocess.Session
    assert [tool['name'] for tool in listed] == ['find', 'show', 'onto']
    call = lambda arguments: rpc({'jsonrpc': '2.0', 'id': 102, 'method': 'tools/call',
                                 'params': {'name': 'find', 'arguments': arguments}})
    result = call({'kind': 'onto'})['result']
    assert not result['isError'] and 'docs/graph.json' in result['content'][0]['text']
    assert call({'words': 'not an array'})['error']['code'] == -32602
    assert ran == [('find', {'kind': 'onto'})]
    route = CHAT.ask_route('find the files', offline)
    assert route['offered'] == ['find', 'show', 'onto'] and route['fallback_reason'] == 'no_backend'
    assert [tool['function']['name'] for tool in json.loads(CHAT.ask_tools(CHAT_INDEX, offline))] == route['offered']
    assert json.loads(CHAT.ask_call('find', '{"kind":"onto"}', CHAT_INDEX, offline))['ok']
    assert CHAT.ask_nli_hypotheses('/ask missing readers', offline) == 'null'
    assert '✅ 2 · ⚠️ 0 · ❌ 1' in CHAT.mcp_log()


def test_shared_python_room_setup_survives_an_unavailable_or_invalid_index(monkeypatch):
    for key in ('index', 'base', 'fetch'):
        monkeypatch.setitem(CHAT._STATE, key, None)
    monkeypatch.setattr(CHAT, '_fetch', lambda url: '{"files": [["Test", "record.json", 1]]}')
    assert CHAT.configure_url('https://site.test/index.json', 'https://site.test/') == '🔎 1 files'
    assert CHAT._STATE['index']['files'][0][0] == 'Test'
    monkeypatch.setattr(CHAT, '_fetch', lambda url: (_ for _ in ()).throw(OSError('offline')))
    assert CHAT.configure_url('https://site.test/index.json', 'https://site.test/') == '⏸ 索引なし'
    assert CHAT._STATE['index'] is None and CHAT._STATE['base'] == 'https://site.test/'


def test_chat_answers_every_command_from_the_fleets_modules():
    """💬 Each command is one Markdown reply built by markdown.py, ascii_artist or cli_args; /help lists them all."""
    say = lambda text: CHAT.respond(text, index={})
    assert all(f'`/{name}' in say('/help') for name in CHAT.COMMANDS)
    assert say('こんにちは') == say('/help')
    flow = say('/flow 入力, 履歴 > 圧縮 > 出力')
    assert '入力 + 履歴\n ↓\n圧縮' in flow and '```mermaid' in flow and 'S1 --> T0' in flow
    table = say('/table 道具,行数;markdown,7284')
    assert '| markdown | 7284 |' in table and '╭' in table
    assert '#   #' in say('/ascii HI') and '╭────╮' in say('/box hi')
    assert say('/box Format') == '```text\n╭────────╮\n│ Format │\n╰────────╯\n```'
    assert CHAT.reply_html('/BOX\t例えば\n<em>Format</em>') == (
        CHAT.aa.box_html('例えば\n<em>Format</em>')
    )
    assert CHAT.reply_html('/box') == CHAT.aa.box_html('💬')
    assert '🧭 見出し 1 · 🔗 リンク 1' in say('/md # A\n\n[x](https://example.com)')
    asked = CHAT.ask_html('<think>台帳を探す</think>**TaxOntOy**', 8, 2.0)        # 🤖 reasoning, when there is any, is quoted as 💭
    assert '<blockquote>' in asked and '💭 台帳を探す' in asked and '<strong>TaxOntOy</strong>' in asked and '4.0 tok/s' in asked
    html = CHAT.reply_html('/md <img src=x onerror=alert(1)> **b**')
    assert '<img' not in html and '&lt;img' in html and '<strong>b</strong>' in html


def test_chat_says_what_tool_is_open_beside_it():
    """📍 /here: the page tells what is open beside the chat with each message (its title, what it says of itself, its sections). The
    last told stays, /ask's system message carries it, and what the page tells is text: no markup, and only #links of the page."""
    place = {'name': 'gif', 'title': '🎞 GIF工房', 'about': ['画像を選ぶ → ▶ つくる → ⬇ 保存。', '<b>端末</b>の中だけで作る。'],
             'sections': [['えらぶ [1]', '#gif-part-1'], ['外へ', 'javascript:alert(1)']]}
    try:
        CHAT._STATE['place'] = None
        assert '分からない' in CHAT.respond('/here', index={}) and '道具が分からない' in CHAT.reply_html('/here', index={})
        told = CHAT.respond('/here', index={}, place=json.dumps(place, ensure_ascii=False))
        assert told.startswith('## 📍 🎞 GIF工房\n\n画像を選ぶ → ▶ つくる → ⬇ 保存。\n\nb 端末 /b の中だけで作る。\n\n☰ [えらぶ  1](#gif-part-1)\n\n'), told
        assert 'javascript' not in told and '<b>' not in CHAT.reply_html('/here', index={})
        assert CHAT.respond('/here', index={}) == told                                   # the last place told stays …
        system = json.loads(CHAT.ask_messages('/ask これの使い方は？', index={}))[0]['content']
        assert 'いま横で開いている道具（「これ」「この道具」はこれのこと）: 🎞 GIF工房 画像を選ぶ' in system and '- 見出し: えらぶ [1]' in system
        other = json.loads(CHAT.ask_messages('/ask これは？', index={}, place={'title': '🧾 テスト結果', 'about': []}))[0]['content']
        assert '🧾 テスト結果' in other and 'GIF工房' not in other                        # … until the page tells another
        fragment = '#part) [outside](https://example.test)'
        html = CHAT.reply_html('/here', index={}, place={'title': 'Fragment', 'sections': [['part', fragment], ['encoded', '#%E7%AB%A0']]})
        links = LinkParser()
        links.feed(html)
        assert links.links == [quote(fragment, safe='#%'), '#%E7%AB%A0']                # Markdown punctuation cannot create another link; encoded anchors stay encoded once
    finally:
        CHAT._STATE['place'] = None


def test_chat_typos_get_what_cli_args_suggests():
    """⌨️ A mistyped command, option or --kind gets "maybe you meant" from cli_args, shown as what to type."""
    assert '⌨️ もしかして `/flow`' in CHAT.respond('/flwo a > b', index={})
    assert '⌨️ もしかして `--kind`' in CHAT.respond('/find --kidn onto', index={})
    assert '⌨️ もしかして `--kind onto`' in CHAT.respond('/find --kind ont', index={})


def test_chat_finds_and_shows_json_and_jsonl_across_repositories():
    """🔎👀 /find (and plain words) search every recorded repository; /show reads the file at its commit into tables."""
    found = CHAT.respond('onto', index=CHAT_INDEX)
    assert 'docs/graph.json' in found and 'otl-relations.json' in found and '/blob/' + 'a' * 40 in found
    assert CHAT.kinds_of('TaxOntOy', 'package.json') == ['onto', 'config'] and CHAT.kinds_of('Aoi', 'x/units.jsonl') == ['jsonl']
    assert [path for _, path, _ in CHAT.find(CHAT_INDEX, kind='jsonl')] == ['examples/concepts.jsonl', 'cycles/c003/units.jsonl', 'cycles/c001/outputs/allocation.jsonl']
    assert 'Aoi' in CHAT.respond('Aoi jsonl', index=CHAT_INDEX) and 'onto' not in CHAT.respond('/find --repo Aoi', index=CHAT_INDEX).split('|', 5)[-1]
    graph = CHAT.respond('/show onto/docs/graph.json', index=CHAT_INDEX, fetch=_chat_fetch)
    assert '🧬 nodes **2**' in graph and '🧬 edges **1**' in graph and '`schema`' in graph
    jsonl = CHAT.respond('/show Aoi/cycles/c001/outputs/allocation.jsonl', index=CHAT_INDEX, fetch=_chat_fetch)
    assert '🧾 行 **2**' in jsonl and '| team | z |' in jsonl
    assert '🐘' in CHAT.respond('/show Aoi/cycles/c003/units.jsonl', index=CHAT_INDEX, fetch=lambda url: pytest.fail(url))
    assert '❓ 記録にない' in CHAT.respond('/show Aoi/nope.json', index=CHAT_INDEX)
    assert '⏸' in CHAT.respond('onto', index={}) and '⏸' in CHAT.respond('/mcp', index={})
    files = [['Fleet', 'deep/example.json', 10], ['Fleet', 'example.json', 20],
             ['Fleet', 'docs/EXAMPLE.JSON', 30], ['Other', 'example.json', 40],
             ['Fleet', 'data/例題[1].json', 50], ['Fleet', 'data/Straße.json', 60],
             ['Fleet', 'with space.json', 70], ['Fleet', 'data/line\nbreak.json', 80]]
    index = {'files': files}
    assert CHAT.find(index, ['FLEET', 'example']) == [tuple(files[i]) for i in (1, 0, 2)]
    assert CHAT.find(index, ['[1]'], repo='fLEEt', kind='data') == [tuple(files[4])]
    assert CHAT.find(index, ['例題']) == [tuple(files[4])]
    assert CHAT.find(index, ['.*']) == []
    assert CHAT.find(index, ['STRASSE']) == []  # /find preserves lower(), unlike JUnit's casefold().
    assert CHAT.find(index, ['straße']) == [tuple(files[5])]
    assert CHAT.find(index, [' ']) == [tuple(files[6])]
    assert CHAT.find(index, ['line\nbreak']) == [tuple(files[7])]
    assert CHAT.find(index, ['']) == CHAT.find(index)


def test_chat_canonical_ledger_uses_provider_once_and_ignores_old_paths(monkeypatch):
    monkeypatch.setitem(CHAT._STATE, 'concepts', None)
    parse, view = CHAT.otl.parse_concept_corpora, CHAT.otl.concept_view
    requests, parsed, views = [], [], []

    def provider(text):
        parsed.append(text)
        return parse(text)

    def project(corpora):
        views.append(list(corpora))
        return view(corpora)

    def unexpected_path(*args):
        pytest.fail('chat must not write a temporary ledger or use the path reader')

    def fetch(url):
        requests.append(url)
        return _chat_fetch(url)

    monkeypatch.setattr(CHAT.otl, 'parse_concept_corpora', provider)
    monkeypatch.setattr(CHAT.otl, 'concept_view', project)
    monkeypatch.setattr(CHAT.otl, 'read_concept_corpora', unexpected_path)
    old = ['OnTautoLogy', 'examples/concepts-20261115.json', 900]
    unrelated = ['Other', 'examples/concepts.jsonl', 100]
    index = CHAT_INDEX | {'files': [old, unrelated, *CHAT_INDEX['files']]}
    corpus = CHAT.concepts(index, fetch)
    assert corpus['concepts'] == CHAT_CONCEPTS['concepts']
    assert corpus['sources'] == ['OnTautoLogy/examples/concepts.jsonl@ddddddd#concepts-20261115']
    assert CHAT.concepts(index, fetch) is corpus
    assert requests == ['https://raw.githubusercontent.com/myon-bioinformatics/OnTautoLogy/' +
                        'd' * 40 + '/examples/concepts.jsonl']
    assert len(parsed) == 1 and isinstance(parsed[0], str)
    assert views == [['concepts-20261115']]
    assert CHAT.concepts(index | {'files': [old, unrelated]}, fetch) == {}
    assert CHAT.concepts(index | {'files': [['OnTautoLogy', 'examples/concepts.jsonl', CHAT.SHOW_MAX + 1]]}, fetch) == {}
    assert len(requests) == 1
    changed = index | {'commits': index['commits'] | {'OnTautoLogy': 'e' * 40}}
    assert CHAT.concepts(changed, fetch)['sources'][0].endswith('@eeeeeee#concepts-20261115')
    assert len(requests) == len(parsed) == len(views) == 2


@pytest.mark.parametrize('bad', ['duplicate-id', 'duplicate-key', 'bad-schema', 'missing-concepts', 'invalid-json', 'overlap'])
def test_chat_canonical_ledger_rejects_invalid_second_row_without_partial_cache(bad, monkeypatch):
    monkeypatch.setitem(CHAT._STATE, 'concepts', None)
    good = _concept_jsonl(('one', CHAT_CONCEPTS))
    second = {
        'duplicate-id': good,
        'overlap': _concept_jsonl(('two', CHAT_CONCEPTS)),
        'duplicate-key': '{"id":"two","id":"three","document":{}}\n',
        'bad-schema': _concept_jsonl(('two', {'schema': 'unrelated/1', 'concepts': {}})),
        'missing-concepts': _concept_jsonl(('two', {'schema': CHAT.otl.CONCEPT_SCHEMA})),
        'invalid-json': '{\n',
    }[bad]
    raw = [good + second]

    def fetch(_):
        return raw[0]

    assert CHAT.concepts(CHAT_INDEX, fetch) == {}
    assert CHAT._STATE['concepts'] is None
    raw[0] = good
    assert len(CHAT.concepts(CHAT_INDEX, fetch)['concepts']) == 6


def test_chat_public_ledger_preserves_all_85_concepts(monkeypatch):
    # Immutable provider fixture, checked out by the existing full CI job, not copied into Portfolio.
    ledger = ROOT / '.test-deps/OnTautoLogy/examples/concepts.jsonl'
    if not ledger.is_file():
        pytest.skip('requires the canonical OnTautoLogy #127 ledger checkout')
    pin = 'dab9c71f650c7a855dc2edaff54c41e4cc758013'
    monkeypatch.setitem(CHAT._STATE, 'concepts', None)
    monkeypatch.setitem(CHAT._STATE, 'guess', None)
    index = CHAT_INDEX | {'commits': CHAT_INDEX['commits'] | {'OnTautoLogy': pin},
                          'files': [['OnTautoLogy', 'examples/concepts.jsonl', ledger.stat().st_size]]}
    requests = []

    def fetch(url):
        requests.append(url)
        return ledger.read_text(encoding='utf-8')

    docs = CHAT.otl.read_concept_corpora(ledger)
    assert [len(doc['concepts']) for doc in docs.values()] == [43, 11, 31]
    corpus = CHAT.concepts(index, fetch)
    assert len(corpus['concepts']) == 85
    assert corpus['concepts'] == {name: body for doc in docs.values() for name, body in doc['concepts'].items()}
    assert corpus['similar'] == [pair for doc in docs.values() for pair in doc['similar']]
    assert corpus['names'] == {name: aliases for doc in docs.values() for name, aliases in doc.get('names', {}).items()}
    assert corpus['sources'] == [f'OnTautoLogy/examples/concepts.jsonl@{pin[:7]}#{ident}' for ident in docs]
    assert '🧬 **85** 概念' in CHAT.onto_reply('', index, fetch)
    for alias, name in [('Guitar', 'ギター'), ('human', '人間'), ('ramen', 'ラーメン'), ('🦅', '東北楽天ゴールデンイーグルス')]:
        reply = CHAT.onto_reply(alias, index, fetch)
        assert f'→ **{name}**' in reply, reply
    assert 'ギター' in ' '.join(CHAT.grounding('Guitar', index, fetch)['concepts'])
    assert 'Q1' in CHAT.guess_reply('', index, fetch)
    game, _ = CHAT._STATE['guess']
    assert set(game.candidates) == {name for name, body in corpus['concepts'].items()
                                     if (body.get('elements') if isinstance(body, dict) else body) is not None}
    assert len(requests) == 1 and requests[0].endswith(f'/{pin}/examples/concepts.jsonl')


def test_chat_onto_defines_concepts_and_looks_them_up_with_ontautology():
    """🧬 /onto: genus + differentia and the table against what is similar (OnTautoLogy's define_concepts), + for a reverse
    lookup (roundtrip_elements) with the element that would tell the rest apart, and "maybe" for a name the ledger lacks."""
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_chat_fetch)
    listing = say('/onto')
    assert '🧬 **6** 概念' in listing and 'ギター · ベース' in listing and 'OnTautoLogy/examples/concepts.jsonl@ddddddd#concepts-20261115' in listing
    guitar = say('/onto ギター')
    assert '### 🧬 ギター' in guitar and '**6弦標準** のもの' in guitar and '✅ これだけ' in guitar
    assert '| 🤝 ベース |' in guitar and '🔑 決め手（それだけで ギター）: 6弦標準' in guitar
    assert '⚠️ 3 つ（ウクレレ・ギター・ベース）' in say('/onto 撥弦 + フレット') and '`/onto 撥弦 + フレット + 4弦標準`' in say('/onto 撥弦 + フレット')
    assert '✅ **ギター** だけ' in say('/onto 撥弦 + 6弦標準')
    assert '⌨️ もしかして: `/onto バイオリン`' in say('/onto バイオリ') and '🫥' in say('/onto 楽器 + 赤色')
    assert '🏷 guitar → **ギター**' in say('/onto guitar') and '### 🧬 ギター' in say('/onto ギタ')      # 🏷 the ledger's names
    assert '### 🧬 🍄 マリオ' in say('/onto Mario') and '❓ 台帳にない' in say('/onto スーパーマリオ') and '❓' in say('/onto 類似')
    assert '→ **ルイージ**' in say('/onto 👻\ufe0f') and '### 🧬 👻 ルイージ' in say('/onto 👻')      # 🏷 絵文字略称, the strongest wins
    assert '🏷 👻 → **ルイージ**（同じ） · ほかに `/onto マリオ`（代用）' in say('/onto 👻')
    assert '🏷 **🎩** は 2 つ: `/onto マリオ` · `/onto ルイージ`' in say('/onto 🎩') and '### 🧬 🍄 マリオ' in say('/onto マリオ')
    assert '⏸' in CHAT.respond('/onto ギター', index={})


def test_chat_guess_finds_every_concept_by_yes_and_no():
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_chat_fetch)
    for target, body in CHAT_CONCEPTS['concepts'].items():
        elements = body['elements'] if isinstance(body, dict) else body
        reply = say('/guess')
        for _ in range(10):
            element = re.search(r'『\*\*(.+?)\*\*』', reply)
            if element is None:
                break
            reply = say('y' if element.group(1) in elements else 'n')
        face = {'マリオ': '🍄 ', 'ルイージ': '👻 '}.get(target, '')
        assert f'候補は **{face}{target}**' in reply and '🎯 それは' not in reply
        assert f'🎯 それは **{face}{target}**' in say('y')
    assert '🔎' in say('y')
    first = say('/guess')
    assert '❔' in say('?') and '`y`（はい）' in say('/guess maybe') and 'おしまい' in say('/guess stop')
    assert 'Q1' in first and '🔎' in say('n')


@pytest.mark.parametrize('final_answer', ['n', '?'])
def test_chat_guess_rejects_an_unknown_with_identical_features(final_answer):
    corpus = {'schema': CHAT_CONCEPTS['schema'], 'concepts': {'うどん': ['麺']},
              'broader': {'麺': ['食品']}, 'maybe': {'うどん': ['小麦']}}

    def fetch(_):
        return _concept_jsonl(('one', corpus))

    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=fetch)
    assert CHAT.concepts(CHAT_INDEX, fetch)['maybe'] == {'うどん': ['小麦']}
    assert '食品' in say('/guess')
    assert '麺' in say('?')
    prompt = say('y')
    assert '候補は **うどん**' in prompt and '🎯 それは' not in prompt
    assert '確認できなかった' in say(final_answer)
    assert '🔎' in say('y')


def test_chat_runs_olnm_to_list_read_and_calculate():
    """🧷 /olnm runs olnm.py itself: sections, search, "maybe you meant", a one-liner's definition and the calculator; running
    a one-liner stays in the terminal, with the one-line install."""
    say = lambda text: CHAT.respond(text, index={})
    first = say('/olnm')
    assert '🧷 **OLNM**' in first and '`git`' in first and 'OneLaunchNumerousModules/HEAD/olnm.py' in first
    assert 'uvtest' in say('/olnm like uvtets') and 'git push' in say('/olnm show gp') and 'git push' in say('/olnm gp')
    assert '= **42**' in say('/olnm calc 6 mul 7') and '⚠️ ZeroDivisionError' in say('/olnm calc 1/0')
    assert '🌿 gs' in say('/olnm ls git') and 'jsonf' in say('/olnm grep json')
    assert '❓ そのワンライナーはない' in say('/olnm show gpp') and 'gp' in say('/olnm show gpp')
    assert 'git push' in say('/olnm run gp') and '▶️ `olnm doctor` は端末で' in say('/olnm doctor')


def test_chat_ask_stands_on_readme_summaries_concepts_and_files():
    """🤖 /ask's system message carries what the question names: repositories (by name, capitals or summary words, with their
    README summary), the ledger's concepts (by name or 🏷 alias, as genus + differentia) and the recorded files — and stays short."""
    ask = lambda text: json.loads(CHAT.ask_messages(text, CHAT_INDEX, _chat_fetch))
    system, user = ask('/ask OTL と baseball の Guitar は？')
    assert user == {'role': 'user', 'content': 'OTL と baseball の Guitar は？'}
    content = system['content']
    assert ('関係しそうなリポジトリ（README の要約）:\n- OnTautoLogy（OTL）: Stdlib-only Python graphlib knowledge graph.\n'
            '- Aoi: Hypothesis-driven baseball analytics.\n- TaxOntOy（TOO）: TaxOntOy: Taxonomy × Ontology\n') in content   # OTL is in its file
    assert '- ギター: 弦楽器・楽器 のうち、6弦標準 のもの（似たもの: ウクレレ・バイオリン・ベース）' in content
    assert 'リポジトリ: Aoi, OnTautoLogy, onto, TaxOntOy' in content and '記録にあるファイル: TaxOntOy/otl-relations.json' in content
    found = CHAT.grounding('マリオとルイージの違い、オントロジーの台帳はどこ？', CHAT_INDEX, _chat_fetch)
    assert found['concepts'] == ['🍄 マリオ: ゲームキャラクター・帽子 のうち、兄 のもの（似たもの: ルイージ）',
                                 '👻 ルイージ: ゲームキャラクター・帽子 のうち、弟 のもの（似たもの: マリオ）']
    assert [c.split(':')[0] for c in CHAT.grounding('🎩 って誰？', CHAT_INDEX, _chat_fetch)['concepts']] == ['🍄 マリオ', '👻 ルイージ']
    assert 'onto/docs/graph.json' in found['files'] and [r.split('（')[0].split(':')[0] for r in found['repos']] == ['TaxOntOy', 'onto']
    quiet = CHAT.grounding('MAIN の話', CHAT_INDEX, _chat_fetch)                 # AI is not in MAIN, nothing is named
    assert quiet['repos'] == [] and quiet['concepts'] == [] and quiet['files'] == []
    assert CHAT.abbr('PySaiyanWeBoo') == 'PSWB' and CHAT.abbr('Aoi') == '' and CHAT.abbr('CaChereCyCle') == 'CCCC'
    assert len(CHAT.ask_messages('/ask ' + ' '.join(['ギター マリオ ルイージ ベース OTL onto Aoi'] * 3), CHAT_INDEX, _chat_fetch)) < 2400
    assert 'リポジトリ' not in json.loads(CHAT.ask_messages('/ask', {}))[0]['content'].split('。')[-1]


@pytest.mark.parametrize(('errors', 'note'), [({}, ''), ({'Aoi': 'truncated_tree'}, '部分取得 1 件'),
                                            ({'Broken': 'unavailable'}, '取得不可 1 件'), (None, '取得範囲は未記録')])
def test_chat_empty_search_distinguishes_index_coverage(errors, note):
    index = {'commits': {} if errors == {'Broken': 'unavailable'} else {'Aoi': 'b' * 40}, 'files': []}
    if errors is not None:
        index['scan_errors'] = errors
    for query in ('/find never-matches', 'never-matches'):
        reply = CHAT.respond(query, index=index)
        assert '0 件（索引内）' in reply
        assert ('⚠️' in reply) is bool(note)
        assert note in reply
    assert '索引を記録していない' in CHAT.respond('/find', index={})


@needs_lab
def test_chat_mcp_server_speaks_json_rpc_with_the_labs_tools(mcp_session, monkeypatch):
    """🔌 The page's MCP server answers JSON-RPC 2.0 as the lab's /mcp does: initialize, the initialized notification (no reply),
    ping, tools/list (the lab's FastMCP Wikipedia catalog, its PokéAPI reader, this chat's find · show · onto) and tools/call — an
    unknown tool or arguments against the inputSchema are -32602 errors, a tool that fails is a result with isError."""
    lab = CHAT._lab(_lab_fetch)
    assert lab and CHAT.mcp_inprocess.__name__ == 'mcp_inprocess'
    shared_rpc, delegated = CHAT.mcp_inprocess.Session.rpc, []

    def observe(session, message):
        delegated.append(message)
        return shared_rpc(session, message)

    monkeypatch.setattr(CHAT.mcp_inprocess.Session, 'rpc', observe)
    rpc = lambda message: CHAT.mcp_rpc(message, CHAT_INDEX, _lab_fetch)
    init = rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                'params': {'protocolVersion': CHAT.mcp_inprocess.PROTOCOL, 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}}})
    assert init['result']['protocolVersion'] == CHAT.mcp_inprocess.PROTOCOL and init['result']['capabilities'] == {'tools': {'listChanged': False}}
    assert rpc('{"jsonrpc": "2.0", "method": "notifications/initialized"}') is None
    assert rpc({'jsonrpc': '2.0', 'id': 2, 'method': 'ping'})['result'] == {}
    listed = rpc({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/list'})['result']['tools']
    catalog = json.loads((LAB_CHECKOUT / 'deploy/wikipedia-mcp/catalog.generated.json').read_text(encoding='utf-8'))['tools']
    assert [t['name'] for t in listed] == [t['name'] for t in catalog] + ['fetch_pokemon', *['fetch_oembed', 'search_wikidata', 'fetch_wikidata_entity', 'search_uniprot', 'fetch_github_repo'], 'find', 'show', 'onto']
    assert [t['inputSchema'] for t in listed[:len(catalog)]] == [t['inputSchema'] for t in catalog]   # 📚 the lab's, not a copy
    call = lambda name, args: rpc({'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}})
    ditto = call('fetch_pokemon', {'name': 'Ditto'})['result']
    assert not ditto['isError'] and '# ditto (#132)' in ditto['content'][0]['text'] and '| imposter | yes |' in ditto['content'][0]['text']
    assert ditto['structuredContent']['schema'] == 'pokeapi-pokemon/1' and 'markdown' not in ditto['structuredContent']   # 🧱 the record
    article = call('fetch_wikipedia_article', {'title': 'Exampleville'})['result']
    wiki = article['structuredContent']                                       # 📚 the lab's result as data, Markdown to read
    assert wiki['canonical_title'] == 'Exampleville' and wiki['extract'].startswith('Exampleville is a mock municipality')
    assert article['content'][0]['text'].startswith('### 📚 Exampleville (en)\n\n- Exampleville\n  - Geography') and '    - Climate' in article['content'][0]['text']
    section = call('fetch_wikipedia_section', {'title': 'Exampleville', 'heading': 'Geography'})['result']
    assert section['content'][0]['text'].startswith('## Geography\n\nExample Region') and section['structuredContent']['sections'][0]['heading'] == 'Geography'
    assert call('fetch_wikipedia_section', {'title': 'Exampleville'})['result']['content'][0]['text'].startswith('- Exampleville\n- Geography')
    found = call('find', {'kind': 'onto'})['result']
    assert not found['isError'] and 'docs/graph.json' in found['content'][0]['text']
    missing = call('fetch_pokemon', {'name': 'missingno'})['result']
    assert missing['isError'] and 'HTTP 404' in missing['content'][0]['text']
    assert call('fetch_wikipedia_artcle', {})['error'] == {'code': -32602, 'message': 'Unknown tool: fetch_wikipedia_artcle',
                                                           'data': {'did_you_mean': 'fetch_wikipedia_article'}}
    bad = call('fetch_wikipedia_article', {'title': 3, 'x': 1})['error']
    assert bad['code'] == -32602 and set(bad['data']['problems']) == {'arguments.title: string ではない（int）', 'arguments.x: 広告にない引数'}
    assert rpc({'jsonrpc': '2.0', 'id': 5, 'method': 'resources/list'})['error']['code'] == -32601
    assert rpc('{nope')['error']['code'] == -32700 and rpc({'id': 6})['error']['code'] == -32600
    trace = CHAT._STATE['trace']
    assert len(delegated) == 15
    assert CHAT._shared_session(CHAT_INDEX, _lab_fetch) is CHAT._STATE['session']
    assert [row['event'] for row in trace].count('mcp/request') == 15 and [row['event'] for row in trace].count('mcp/response') == 14


OPEN_API_ANSWERS = {    # 🌐 what each keyless API answers (its documented shape, cut down), by a piece of the request URL
    'oembed-providers@': [{'provider_name': 'YouTube', 'endpoints': [{'schemes': ['https://youtu.be/*'], 'url': 'https://www.youtube.com/oembed'}]},
                          {'provider_name': 'Vimeo', 'endpoints': [{'schemes': ['https://vimeo.com/*'], 'url': 'https://vimeo.com/api/oembed.{format}'}]}],
    'https://vimeo.com/api/oembed.json?': {'type': 'video', 'title': 'A Vimeo video', 'author_name': 'Someone', 'author_url': '', 'width': 640, 'height': 360},
    'https://www.youtube.com/oembed?': {'title': 'A video', 'author_name': 'A channel', 'author_url': 'https://www.youtube.com/@a', 'type': 'video',
                                        'thumbnail_url': 'https://i.ytimg.com/vi/x/hqdefault.jpg', 'thumbnail_width': 480, 'thumbnail_height': 360,
                                        'provider_name': 'YouTube', 'html': '<iframe src="https://www.youtube.com/embed/x"></iframe>'},
    'action=wbsearchentities': {'search': [{'id': 'Q6607', 'label': 'ギター', 'description': '弦楽器'}]},
    'props=labels%7Cdescriptions%7Caliases%7Cclaims': {'entities': {'Q6607': {
        'labels': {'ja': {'value': 'ギター'}}, 'descriptions': {'ja': {'value': '弦楽器'}}, 'aliases': {'ja': [{'value': 'Guitar'}]},
        'claims': {'P31': [{'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'id': 'Q1798603'}}}}],
                   'P279': [{'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'id': 'Q1063767'}}}},
                            {'mainsnak': {'snaktype': 'somevalue'}}]}}}},
    'props=labels&': {'entities': {'Q1798603': {'labels': {'en': {'value': 'type of musical instrument'}}},
                                   'Q1063767': {'labels': {'ja': {'value': '撥弦楽器'}}}}},
    'https://rest.uniprot.org/uniprotkb/search?': {'results': [{
        'primaryAccession': 'P69905', 'proteinDescription': {'recommendedName': {'fullName': {'value': 'Hemoglobin subunit alpha'}}},
        'organism': {'scientificName': 'Homo sapiens'}, 'genes': [{'geneName': {'value': 'HBA1'}}, {'geneName': {'value': 'HBA2'}}],
        'sequence': {'length': 142}}]},
    'https://api.github.com/repos/myon-bioinformatics/ONTO': {
        'full_name': 'myon-bioinformatics/ONTO', 'html_url': 'https://github.com/myon-bioinformatics/ONTO', 'description': 'ontology index',
        'language': 'Python', 'topics': ['ontology'], 'stargazers_count': 3, 'forks_count': 0, 'open_issues_count': 1, 'archived': False,
        'license': {'spdx_id': 'MIT'}, 'pushed_at': '2026-11-28T00:00:00Z'}}


@needs_lab
def test_chat_mcp_wraps_keyless_apis_into_markdown_and_records(mcp_session):
    """🌐 The lab's keyless readers (adapters/keyless.py) are tools of the page's MCP server; the page fetches what they ask for:
    🔗 oEmbed (the provider from oembed.com's registry by the shape of the URL), 🕸️ Wikidata (search, and an item with what it is an instance and a subclass of, labelled by a second
    request), 🧬 UniProt, 🐙 GitHub — each a Markdown table to read and its record as structuredContent; a bad argument stops
    before any request, and the lab's BROWSER_BLOCKED providers are not listed."""
    asked = []

    def fetch(url):
        if url.startswith('lab/'):
            return _lab_fetch(url)
        asked.append(url)
        return json.dumps(next(answer for piece, answer in OPEN_API_ANSWERS.items() if piece in url))
    call = lambda name, args, part='result': CHAT.mcp_rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}},
                                                         CHAT_INDEX, fetch)[part]
    CHAT._STATE['lab'] or CHAT._lab(fetch)
    CHAT._STATE['lab']['keyless']._REGISTRY.clear()                            # 📇 the registry is read once per page
    video = call('fetch_oembed', {'url': 'https://youtu.be/x'})
    assert asked[-2:] == [CHAT._STATE['lab']['keyless'].OEMBED_PROVIDERS, 'https://www.youtube.com/oembed?url=https%3A%2F%2Fyoutu.be%2Fx&format=json']
    assert video['content'][0]['text'].startswith('### 🔗 [A video](https://youtu.be/x) — YouTube') and 'html' not in video['structuredContent']
    assert video['structuredContent'] | {} == {'schema': 'oembed/1', 'url': 'https://youtu.be/x', 'provider': 'YouTube', 'type': 'video', 'title': 'A video',
                                              'author_name': 'A channel', 'author_url': 'https://www.youtube.com/@a', 'provider_name': 'YouTube',
                                              'thumbnail_url': 'https://i.ytimg.com/vi/x/hqdefault.jpg', 'thumbnail_width': 480, 'thumbnail_height': 360,
                                              'width': None, 'height': None}
    vimeo = call('fetch_oembed', {'url': 'https://vimeo.com/1'})                 # 🔗 another provider, by its scheme; the registry once
    assert asked[-1] == 'https://vimeo.com/api/oembed.json?url=https%3A%2F%2Fvimeo.com%2F1&format=json' and asked.count(asked[-3]) == 1
    assert vimeo['structuredContent']['provider'] == 'Vimeo' and '640×360' in vimeo['content'][0]['text']
    assert 'no oEmbed provider' in call('fetch_oembed', {'url': 'https://example.com/x'})['content'][0]['text']
    found = call('search_wikidata', {'query': 'ギター'})
    assert 'origin=%2A' in asked[-1] and 'language=ja' in asked[-1] and '| [Q6607](https://www.wikidata.org/wiki/Q6607) | ギター | 弦楽器 |' in found['content'][0]['text']
    item = call('fetch_wikidata_entity', {'id': 'q6607'})
    assert asked[-1].endswith('ids=Q1063767%7CQ1798603&props=labels&languages=ja%7Cen&format=json&origin=%2A')   # 🏷️ one request for the labels
    assert item['structuredContent']['instance_of'] == [{'id': 'Q1798603', 'label': 'type of musical instrument'}]  # (en when ja is missing)
    assert item['structuredContent']['subclass_of'] == [{'id': 'Q1063767', 'label': '撥弦楽器'}] and item['structuredContent']['aliases'] == ['Guitar']
    assert '| P279 subclass of | 撥弦楽器 (Q1063767) |' in item['content'][0]['text']
    protein = call('search_uniprot', {'query': 'hemoglobin', 'size': 3})
    assert 'size=3' in asked[-1] and 'fields=accession%2Cprotein_name' in asked[-1]
    assert '| [P69905](https://www.uniprot.org/uniprotkb/P69905) | Hemoglobin subunit alpha | Homo sapiens | HBA1, HBA2 | 142 |' in protein['content'][0]['text']
    repo = call('fetch_github_repo', {'repo': 'https://github.com/myon-bioinformatics/ONTO/'})
    assert asked[-1] == 'https://api.github.com/repos/myon-bioinformatics/ONTO' and repo['structuredContent']['stars'] == 3
    assert '| Python | 3 | 0 | 1 | MIT | 2026-11-28 |' in repo['content'][0]['text']
    before = len(asked)
    bad = [call('fetch_oembed', {'url': 'javascript:alert(1)'}, 'error'), call('fetch_wikidata_entity', {'id': 'Q0; drop'}, 'error'),
           call('fetch_github_repo', {'repo': '../../users/x'}, 'error')]
    assert [r['data']['problems'] for r in bad] == [['arguments.url: ^https?://[^\\s/]+/\\S*$ の形ではない'], ['arguments.id: Q42 の形ではない'],
                                                           ['arguments.repo: OWNER/NAME の形ではない']] and len(asked) == before   # 🧩 the schema's pattern; no request
    listed = {t['name'] for t in CHAT.server_tools(fetch).values()}
    assert set(CHAT._STATE['lab']['keyless'].TOOLS) <= listed and not any('niconico' in t or 'pixiv' in t for t in listed)


@needs_lab
def test_chat_mcp_command_lists_calls_and_logs(mcp_session, monkeypatch):
    """🔌 /mcp is a client of that server: tools/list with ⚖️ Jev's family of each tool, one tools/call (✅, ⚠️ isError, ❌ an
    error), and /mcp log — the requests by method, the outcomes, Jev's decisions and the last rows of the JSONL trace."""
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_lab_fetch)
    assert '🧾 まだ記録がない' in say('/mcp log')
    listed = say('/mcp')
    assert '| `fetch_pokemon` | pokeapi | name |' in listed and '| `find` | github | — |' in listed and '| `onto` | — | word |' in listed
    ok = say('/mcp fetch_pokemon {"name": "ditto"}')
    assert ok.startswith('### 🔌 ✅ tools/call') and '"method": "tools/call"' in ok and '| hp | 48 |' in ok
    assert 'string ではない' in say('/mcp fetch_wikipedia_article {"title": 3}') and '❌' in say('/mcp fetch_wikipedia_article {}')
    assert 'もしかして fetch_wikipedia_article' in say('/mcp fetch_wikipedia_artcle {}')
    assert '⚠️ isError' in say('/mcp fetch_pokemon {"name": "missingno"}')
    assert 'JSON ではない' in say('/mcp fetch_pokemon {name}')
    log = say('/mcp log')
    assert 'initialize 1 · notifications/initialized 1 · tools/list 1 · tools/call 5' in log and '✅ 1 · ⚠️ 1 · ❌ 3' in log, log
    assert '```jsonl\n{"event": "mcp/' in log and log.count('\n{"event"') == 8                # 🧾 the last 8 rows
    monkeypatch.setitem(CHAT._STATE, 'lab', False)                        # ⏸ no lab: this chat's own tools
    assert '`fetch_pokemon`' not in say('/mcp') and '⏸ MAKIMONO の追加ツールを読めない' in say('/mcp') and '`onto`' in say('/mcp')


WORDS = {   # 🗣️ /mcp in words → the tool and its arguments (🏷️ named, ⚖️ Jev, 🧩 a shaped argument)
    'ditto のポケモン': ('fetch_pokemon', {'name': 'ditto'}, '⚖️ Jev'), 'ポケモンのditto': ('fetch_pokemon', {'name': 'ditto'}, '⚖️ Jev'),
    'pokemon ditto': ('fetch_pokemon', {'name': 'ditto'}, '🏷️ 名指し'),
    'https://youtu.be/x の題名': ('fetch_oembed', {'url': 'https://youtu.be/x'}, '🏷️ 名指し · 🧩 形'),
    'この動画は？https://vimeo.com/1': ('fetch_oembed', {'url': 'https://vimeo.com/1'}, '🏷️ 名指し · 🧩 形'),
    'Q6607 って何': ('fetch_wikidata_entity', {'id': 'Q6607'}, '既定の順 · 🧩 形'),
    'ギターをwikidataで探して': ('search_wikidata', {'query': 'ギター', 'lang': 'ja'}, '🏷️ 名指し'),
    '東京タワーについて調べて': ('fetch_wikipedia_article', {'title': '東京タワー', 'lang': 'ja'}, '⚖️ Jev'),
    'wikipedia 君の名は': ('fetch_wikipedia_article', {'title': '君の名は', 'lang': 'ja'}, '🏷️ 名指し'),     # 🈁 a は of the title stays
    'github myon-bioinformatics/Ironmate': ('fetch_github_repo', {'repo': 'myon-bioinformatics/Ironmate'}, '🏷️ 名指し · 🧩 形'),
    'P53 タンパク質': ('search_uniprot', {'query': 'P53'}, '🏷️ 名指し')}


@needs_lab
def test_chat_mcp_takes_words_without_json_or_quotes(mcp_session):
    """🗣️ /mcp without JSON: a tool's name and its values (key=値, an enum's value, the rest for the required arguments; quotes
    optional, 「」 too; numbers by the schema; Japanese sets lang), or a sentence — the tool it names, or ⚖️ Jev offers, or the one
    whose shaped argument (a pattern) a word fits, its free argument what is left once the naming words and particles go. The
    reply says which and shows the JSON-RPC it sent; /ask's route stays."""
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_lab_fetch)
    tools = CHAT.server_tools(_lab_fetch)
    loose = lambda name, raw: CHAT.mcp_inprocess.loose_arguments(tools[name]['inputSchema'], raw)
    assert loose('fetch_wikipedia_article', 'New York lang=en') == {'title': 'New York', 'lang': 'en'}
    assert loose('fetch_wikipedia_section', '「東京タワー」 heading＝歴史') == {'title': '東京タワー', 'heading': '歴史'}
    assert loose('search_uniprot', 'hemoglobin size=3') == {'query': 'hemoglobin', 'size': 3}
    assert loose('find', 'onto') == {'kind': 'onto'} and loose('find', 'otl json repo=Aoi') == {'repo': 'Aoi', 'words': ['otl', 'json']}
    CHAT._STATE['route'] = {'offered': ['find']}
    assert {sentence: CHAT._shared_session(fetch=_lab_fetch).from_words(sentence) for sentence in WORDS} == WORDS
    assert CHAT._STATE['route'] == {'offered': ['find']} and CHAT._shared_session(fetch=_lab_fetch).from_words('ポケモン') is None
    ok = say('/mcp ditto のポケモン')
    assert ok.startswith('### 🔌 ✅ tools/call\n\n🗣️ → `fetch_pokemon`（⚖️ Jev）') and '"arguments": {"name": "ditto"}' in ok and '| hp | 48 |' in ok
    assert '"arguments": {"title": "東京タワー", "lang": "ja"}' in say('/mcp fetch_wikipedia_article 東京タワー')
    assert 'Q42 の形ではない' in say('/mcp fetch_wikidata_entity Q0') and say('/mcp ポケモン').startswith('🤔')
    assert '⚖️ **pokeapi ' in say('/mcp log')                                  # 🧾 Jev's decisions on the sentences join the trace


def test_chat_triages_a_pasted_failure_and_hands_it_to_ask(monkeypatch):
    """🧯 /triage runs Err-o-RoadRunner's triage on a traceback, a JUnit XML or an Actions log, without the facts of the machine
    it runs on (they would describe the page); a JUnit report points to 🧾 テスト結果, and /ask gets the facts and hints."""
    monkeypatch.setitem(CHAT._STATE, 'triage', None)
    reply = CHAT.respond("/triage Traceback (most recent call last):\n  File \"app.py\", line 3, in <module>\n"
                         "ModuleNotFoundError: No module named 'numpy'", index={})
    assert '- python exception type: ModuleNotFoundError' in reply and "web search keywords: ModuleNotFoundError No module named 'numpy'" in reply
    assert 'environment variable' not in reply and 'python version' not in reply and 'exit code' not in reply
    assert '[💬 横断チャット](#chat)' not in reply                                               # 🧾 only for a JUnit report
    junit = CHAT.respond('/triage <?xml version="1.0"?><testsuite tests="1" failures="1"><testcase classname="tests.test_a" name="t">'
                         '<failure message="assert 1 == 2">E   assert 1 == 2</failure></testcase></testsuite>', index={})
    assert '- junit failures: 1' in junit and 'junit.xml' not in junit and '[💬 横断チャット](#chat)' in junit
    system = json.loads(CHAT.ask_messages('/ask この失敗は？', {}))[0]['content']
    assert 'FOUND: junit failures: 1' in system and 'HINT: junit framework guess: pytest/python' in system and 'NOT FOUND' not in system
    assert '❓' in CHAT.respond('/triaeg x', index={}) and '`/triage`' in CHAT.respond('/triaeg x', index={})
    assert '🧯' in CHAT.respond('/triage', index={})
    monkeypatch.setitem(CHAT._STATE, 'triage', None)
    assert '直前の 🧯 triage' not in json.loads(CHAT.ask_messages('/ask この失敗は？', {}))[0]['content']


@needs_lab
def test_chat_ask_offers_what_jev_picks_and_calls_through_mcp(mcp_session, monkeypatch):
    """⚖️ /ask asks the lab's Jev router which tools to offer — one family's when it is confident (wikipedia, pokeapi, github →
    find · show), none for a confident no-tool, every tool on a low confidence — and offers them from tools/list. A call runs as
    tools/call only when offered, within ASK_CALLS, with JSON arguments the server's schema check passes; ⚖️ and the 🔧 trail
    stand above the answer and every decision joins the trace."""
    offered = lambda question: (CHAT.ask_messages(question, CHAT_INDEX, _lab_fetch),
                                [t['function']['name'] for t in json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch))])[1]
    assert offered('/ask ditto の種族値は？') == ['fetch_pokemon']
    assert offered('/ask Exampleville をウィキペディアで') == ['fetch_wikipedia_article', 'fetch_wikipedia_section', 'search_wikidata', 'fetch_wikidata_entity']
    assert offered('/ask TaxOntOy って何？') == [] and '呼んでよい' not in json.loads(CHAT.ask_messages('/ask TaxOntOy って何？', CHAT_INDEX, _lab_fetch))[0]['content']
    assert offered('/ask 調べて') == ['fetch_wikipedia_article', 'fetch_wikipedia_section', 'fetch_pokemon', *['fetch_oembed', 'search_wikidata', 'fetch_wikidata_entity', 'search_uniprot', 'fetch_github_repo'], 'find', 'show', 'onto']
    assert offered('/ask オントロジーの台帳はどのリポジトリ？') == ['fetch_github_repo', 'find', 'show']
    assert offered('/ask この動画は？ https://youtu.be/x') == ['fetch_oembed']                        # 🔗 a cue (a URL) where Jev says none
    assert offered('/ask ヘモグロビンのタンパク質は？') == ['search_uniprot']
    system = json.loads(CHAT.ask_messages('/ask オントロジーの台帳はどのリポジトリ？', CHAT_INDEX, _lab_fetch))[0]['content']
    assert '道具（fetch_github_repo・find・show）を呼んでよい' in system
    call = lambda name, args: json.loads(CHAT.ask_call(name, args, CHAT_INDEX, _lab_fetch))
    found = call('find', '{"kind": "onto"}')
    assert found['ok'] and found['call'] == 'find {"kind": "onto"}' and 'docs/graph.json' in found['result']
    assert call('fetch_pokemon', '{"name": "ditto"}')['result'] == '❌ 渡していない道具'
    assert '1 つの質問につき 2 回まで' in call('show', '{"target": "onto/docs/graph.json"}')['result']
    page = CHAT.ask_html('答え', 3, 1.0)
    assert '⚖️ Jev github → <code>fetch_github_repo</code> · <code>find</code> · <code>show</code>' in page
    assert page.index('🔧 ✅ <code>find {"kind": "onto"}</code>') < page.index('🔧 ❌ <code>fetch_pokemon {"name": "ditto"}</code>') < page.index('答え')
    CHAT.ask_messages('/ask ditto の種族値は？', CHAT_INDEX, _lab_fetch)
    assert 'string ではない' in call('fetch_pokemon', '{"name": 3}')['result'] and 'JSON ではない' in call('fetch_pokemon', '{name}')['result']
    CHAT.ask_messages('/ask ditto の種族値は？', CHAT_INDEX, _lab_fetch)
    ditto = call('fetch_pokemon', {'name': 'ditto'})
    assert ditto['ok'] and len(ditto['result']) <= CHAT.ASK_RESULT and ditto['result'].startswith('# ditto (#132)')
    kept = lambda: (list(CHAT._STATE['trace']), CHAT._STATE['route'], list(CHAT._STATE['calls']))
    before = kept()                                                       # 🔥 the page reads an /ask's start ahead: nothing of it is kept
    assert json.loads(CHAT.ask_messages('/ask', CHAT_INDEX, _lab_fetch, trace=False))[0]['role'] == 'system' and kept() == before
    routes = [row for row in CHAT._STATE['trace'] if row['event'] == 'jev/route_decision']
    assert {row['prob_source'] for row in routes} == {'keyword'} and routes[0]['tool_family'] == 'pokeapi'
    assert [row['question'] for row in routes if row['fallback_reason'] == 'low_confidence'] == ['調べて']
    assert '⚖️ **pokeapi 3 · wikipedia 1 · none 4 · ⏸ low_confidence 1 · github 2**' in CHAT.respond('/mcp log', index=CHAT_INDEX)
    monkeypatch.setitem(CHAT._STATE, 'lab', False)                        # ⏸ no lab: this chat's own tools, Jev not asked
    assert offered('/ask ditto の種族値は？') == ['find', 'show', 'onto'] and CHAT._STATE['route']['fallback_reason'] == 'no_backend'
    assert '⚖️ Jev ⏸ no_backend' in CHAT.ask_html('答え', 3, 1.0)


@needs_lab
def test_chat_optional_nli_judge_shares_the_mcp_tool_contract(mcp_session):
    assert json.loads(CHAT.ask_nli_hypotheses('/ask ポケモンのタイプ', _lab_fetch)) == {}
    question = '/ask ピカチュウのタイプは？'
    prompts = json.loads(CHAT.ask_nli_hypotheses(question, _lab_fetch))
    assert {'wikipedia', 'pokeapi', 'github', 'oembed', 'uniprot', 'none'} == prompts.keys()
    assert CHAT._STATE['route'] is None and not CHAT._STATE['trace']
    scores = dict.fromkeys(prompts, 0.1) | {'pokeapi': 0.8}
    messages = json.loads(CHAT.ask_messages(question, CHAT_INDEX, _lab_fetch, nli_scores=json.dumps(scores)))
    assert '道具（fetch_pokemon）' in messages[0]['content']
    assert [tool['function']['name'] for tool in json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch))] == ['fetch_pokemon']
    assert '⚖️ NLI pokeapi' in CHAT.ask_html('答え', 3, 1.0)
    assert not json.loads(CHAT.ask_call('find', '{}', CHAT_INDEX, _lab_fetch))['ok']
    CHAT.ask_messages(question, CHAT_INDEX, _lab_fetch)
    assert json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch)) == []
    scores = dict.fromkeys(prompts, 0.1) | {'github': 0.8}
    CHAT.ask_messages('/ask TaxOntOy って何？', CHAT_INDEX, _lab_fetch,
                      nli_scores=json.dumps(scores))
    assert [tool['function']['name'] for tool in json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch))] == [
        'fetch_github_repo', 'find', 'show',
    ]
    assert '⚖️ NLI github' in CHAT.ask_html('答え', 3, 1.0)


def test_shared_junit_summary_search_is_deterministic_and_never_exposes_payload(monkeypatch, mcp_session):
    monkeypatch.setitem(CHAT._STATE, 'test_report', None)
    monkeypatch.setitem(CHAT._STATE, 'lab', False)
    monkeypatch.setitem(CHAT._STATE, 'place', None)
    assert 'まだテスト結果を共有していません' in CHAT.respond('/test-results timeout')
    assert 'test_results' not in CHAT.server_tools()
    counts = dict.fromkeys(CHAT._REPORT_COUNTS, 0) | {'passed': 7, 'failed': 2, 'error': 1}
    failures = [['suite', 'TestTimeout', 'failure'], ['suite', 'test_null', 'failure'], ['suite', 'Boundary', 'error']]
    report = {'counts': counts, 'failures': failures, 'failure_count': 3, 'raw_xml': 'UNSHARED_RAW_XML'}
    assert CHAT.attach_test_report(json.dumps(report))
    answer = CHAT.respond('/test-results TIMEOUT')
    assert '成功 7' in answer and 'TestTimeout' in answer and 'test_null' not in answer and 'UNSHARED_RAW_XML' not in answer
    assert '0 件一致' in CHAT.respond('/test-results missing')
    assert CHAT._STATE['test_report'] == {'counts': counts, 'failures': failures, 'failure_count': 3}
    assert 'test_results' in CHAT.server_tools()
    assert 'TestTimeout' in CHAT._run_tool('test_results', {'query': 'timeout'}, None, None)[0]
    monkeypatch.setitem(CHAT._STATE, 'triage', ['UNRELATED_TRIAGE'])
    messages = json.loads(CHAT.ask_messages('/ask このテスト結果の不具合がわかる？', index={}))
    assert messages[-1]['content'] == 'このテスト結果の不具合がわかる？'
    system = messages[0]['content']
    assert '共有済みテスト結果: 失敗・エラー 3件' in system and '原因は断定せず' in system
    assert 'UNSHARED_RAW_XML' not in system and 'UNRELATED_TRIAGE' not in system
    assert 'test_results' in {tool['function']['name'] for tool in json.loads(CHAT.ask_tools(index={}))}
    # An offline fallback offers all tools; that alone must not replace an unrelated log with the saved report.
    other = json.loads(CHAT.ask_messages('/ask この例外を説明して', index={}, place={'name': 'chat'}))[0]['content']
    assert '共有済みテスト結果' not in other and 'UNRELATED_TRIAGE' in other
    assert not CHAT.attach_test_report(json.dumps({'counts': counts, 'failures': [row + ['raw'] for row in failures], 'failure_count': 3}))
    failures = [['Straße', '例題[1]', 'failure'], ['other', '例題[1]', 'error']]
    counts = dict.fromkeys(CHAT._REPORT_COUNTS, 0) | {'failed': 1, 'error': 1}
    assert CHAT.attach_test_report(json.dumps({'counts': counts, 'failures': failures, 'failure_count': 2}))
    assert '1 件一致' in CHAT.test_results_reply('  STRASSE\t[1]  ')
    assert 'Straße' in CHAT.test_results_reply('  STRASSE\t[1]  ')
    assert 'other' not in CHAT.test_results_reply('  STRASSE\t[1]  ')
    assert '2 件一致' in CHAT.test_results_reply('例題')
    assert '0 件一致' in CHAT.test_results_reply('.*')
    assert '2 件一致' in CHAT.test_results_reply(' \t\n ')
    assert '160文字まで' in CHAT.test_results_reply('x' * 161)


def test_the_test_report_shares_only_its_summary_for_chat_consultation():
    report = shell_panel('chat')
    screen = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    assert '<section id="test-report"' not in screen and '#test-report' not in screen
    assert not hasattr(PAGES, 'report_page') and not hasattr(PAGES, 'REPORT_SHARE_JS')
    assert 'chat-share-test-report' not in PAGES.CHAT_JS
    assert report.count('data-chat-report>') == 1 and report.count('data-report-input ') == 1
    assert 'data-report-chat-share' in report and '原文は共有しません' in report and '不具合を相談' in report
    assert 'data-report-triage' not in report
    assert 'pswbReport.junitReport(input, false)' in PAGES.CHAT_JS
    assert 'pswbReport.reportRead(' not in PAGES.CHAT_JS
    assert '<p class="ui-report-status ui-muted" role="status" aria-live="polite" data-report-chat-status>' in report
    assert 'attach_test_report' in PAGES.CHAT_JS and 'await chat.say("/test-results")' in PAGES.CHAT_JS
    assert 'if (!box.value.trim()) box.value = "/ask このテスト結果の不具合がわかる？"' in PAGES.CHAT_JS


def test_chat_compresses_with_talkcompress_and_markdown(monkeypatch):
    """🗂 TalkCompress's compressor (fetched once, here a stand-in) and markdown.py's compact_llm_output."""
    import types
    monkeypatch.setitem(CHAT._STATE, 'talkcompress', types.SimpleNamespace(compress=lambda text: text.replace('As soon as possible', 'ASAP')))
    reply = CHAT.respond('/compress As soon as possible, please.', index={'commits': {'TalkCompress': 'd' * 40}})
    assert 'ASAP, please.' in reply and 'ShorthandSessionEdge @ ddddddd' in reply and '📏 **' in reply
    monkeypatch.setitem(CHAT._STATE, 'talkcompress', None)
    monkeypatch.setitem(CHAT._STATE, 'fetch', lambda url: (_ for _ in ()).throw(OSError(url)))
    monkeypatch.setitem(sys.modules, 'shorthand_session_edge', None)          # not importable here
    assert '⏸ TalkCompress を読めない（OSError）' in CHAT.respond('/compress a\n\n\n\nb', index={})


def test_chat_record_indexes_every_repository_and_the_page_runs_the_pinned_modules(tmp_path, monkeypatch):
    """💬 --record (the chat card's record) records observed paths and scan errors, the lab's advertised tools and TalkCompress's files;
    the page carries chat.py and exactly the installed markdown / ascii_artist / cli_args, and an index of every example."""
    import gh_identity

    root = tmp_path / 'root'
    (root / 'api').mkdir(parents=True)
    names = ('TalkCompress', 'MAKIMONO', 'onto', 'Empty', 'BrokenHead', 'BrokenTree', 'InvalidTree')
    (root / 'api/repos.json').write_text(json.dumps({'repos': [{'name': n, **({'description': '', 'readmeSummary': '📘 [Guide](https://x.test/)  for  ' + 'x' * 200} if n == 'onto' else {})} for n in names] + [{'name': 'Old', 'archived': True}]}))
    trees = {'onto': [('docs/graph.json', 120), ('README.md', 9)], 'TalkCompress': [('x.jsonl', 3)],
             'MAKIMONO': [('fixtures/prompt_experiments/a.json', 50), ('fixtures/other.json', 2)], 'Empty': []}
    requests = []

    def head(repository):
        if repository.endswith('BrokenHead'):
            raise OSError('unreachable')
        return 'e' * 40

    def open_tree(method, path, *, timeout, transport):
        name = path.split('/')[2]
        assert method == 'GET' and transport == 'urllib'
        if path == f'repos/{PAGES.OWNER}/{name}/commits/{"e" * 40}':
            requests.append((name, 'commit'))
            return {'sha': 'e' * 40, 'commit': {'tree': {'sha': 'b' * 40}}}
        assert path == f'repos/{PAGES.OWNER}/{name}/git/trees/{"b" * 40}?recursive=1'
        requests.append((name, 'tree'))
        if name == 'BrokenTree':
            raise gh_identity.Error('transport_error')
        if name == 'InvalidTree':
            return {'sha': 'b' * 40, 'tree': []}  # no completeness claim
        directories = { '/'.join(path.split('/')[:i])
                        for path, _ in trees[name] for i in range(1, len(path.split('/'))) }
        return {'sha': 'b' * 40,
                'tree': [{'type': 'tree', 'mode': '040000', 'sha': 'c' * 40, 'path': path}
                         for path in sorted(directories)] +
                        [{'type': 'blob', 'mode': '100644', 'sha': 'd' * 40, 'path': path, 'size': size}
                         for path, size in trees[name]],
                'truncated': name == 'onto'}

    monkeypatch.setattr(gh_identity, 'request', open_tree)
    raw_calls = []
    def raw(repository, commit, path):
        raw_calls.append((repository, commit, path))
        return f'# {path}'.encode()
    lines = PAGES.record_chat(tmp_path / 'site', root, head=head, raw=raw)
    assert requests == [(name, phase) for name in names if name != 'BrokenHead'
                        for phase in ('commit', 'tree')]
    assert lines == [f'💬 4 repositories · 4 JSON/JSONL · 🔌 MAKIMONO ✅ {CHAT.LAB_COMMIT[:7]} · 🗂 TalkCompress ✅ eeeeeee', '⚠️ onto: truncated_tree',
                     '⏸ BrokenHead: OSError', '⏸ BrokenTree: Error', '⏸ InvalidTree: Error']
    index = json.loads((tmp_path / 'site/media/chat/index.json').read_text())
    assert [row[:2] for row in index['files']] == [['TalkCompress', 'x.jsonl'], ['MAKIMONO', 'fixtures/other.json'],
                                                   ['MAKIMONO', 'fixtures/prompt_experiments/a.json'], ['onto', 'docs/graph.json']]
    assert 'tools' not in index and set(index['commits']) == set(names[:4])
    assert index['lab_commit'] == CHAT.LAB_COMMIT
    assert index['commits']['MAKIMONO'] != index['lab_commit']
    assert [(commit, path) for repository, commit, path in raw_calls if repository == 'myon-bioinformatics/MAKIMONO'] == [(CHAT.LAB_COMMIT, path) for path in CHAT.LAB]
    lab = tmp_path / 'site/media/chat/lab'                                  # 🔌 the code the page's MCP server runs, at that commit
    assert sorted(str(f.relative_to(lab)) for f in lab.rglob('*') if f.is_file()) == sorted(CHAT.LAB)
    assert (lab / 'makimonolib/jev_router.py').read_text() == '# makimonolib/jev_router.py'
    assert index['repos'] == {'onto': ('📘 Guide for ' + 'x' * 200)[:159] + '…'}           # 🤖 README summaries for /ask, links as their text
    assert index['scan_errors'] == {'onto': 'truncated_tree', 'BrokenHead': 'unavailable', 'BrokenTree': 'unavailable',
                                    'InvalidTree': 'unavailable'}
    say = lambda query: CHAT.respond(query, index=index, fetch=lambda url: pytest.fail(url))
    assert '部分取得 1 件・取得不可 3 件' in say('/find graph') and 'docs/graph.json' in say('/find graph')
    assert '部分取得 1 件' in say('/find missing --repo ONTO') and '取得不可' not in say('/find missing --repo ONTO')
    assert '取得不可 1 件' in say('/find --repo brokentree')
    assert say('/find --repo Empty') == '🔎 📦 Empty: 0 件（索引内）'
    assert '索引の対象外' in say('/find --repo Old')
    assert '部分取得 1 件' in say('/show onto/missing.json')
    assert '取得不可 1 件' in say('/show BrokenTree/missing.json')
    assert '⚠️' not in say('/show Empty/missing.json')
    assert all((tmp_path / 'site/media/chat/talkcompress' / name).is_file() for name in CHAT.TALKCOMPRESS)

    page = shell_panel('chat')                                                       # 💬 a #panel of the one screen
    sources = json.loads((SITE / PAGES.CHAT_SOURCES).read_text(encoding='utf-8'))       # 🐍 fetched when the chat opens
    import importlib.util as util
    files = lambda n: ({f'{n}/{f.name}': f for f in Path(util.find_spec(n).origin).parent.glob('*.py')}     # 📦 errlib/: a package
                       if util.find_spec(n).submodule_search_locations else {f'{n}.py': Path(util.find_spec(n).origin)})
    assert sources == {'chat.py': (ROOT / 'scripts/chat.py').read_text(encoding='utf-8'),
                       **{name: f.read_text(encoding='utf-8') for n in CHAT.MODULES for name, f in files(n).items()}}
    assert {'errlib/triage.py', 'errlib/__init__.py', 'errlib/junit_redact.py'} <= set(sources)
    assert sources['xprobe.py'] == (ROOT / 'vendor/xprobe.py').read_text(encoding='utf-8')
    screen = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')                   # 💬 the chat is the header's: what answers is the screen's, once
    assert screen.count('id="chat-config"') == 1 and screen.rstrip().endswith(PAGES.CHAT_JS + '</script></body></html>')
    assert 'data-ui-chat' not in page and '<a class="ui-button" href="#tools-chat">💬 チャットを開く</a>' in page   # 📇 the panel is the index, and the way to the chat
    assert '<section class="ui-chat" id="tools-chat" data-ui-chat' in screen.split('<div class="ui-world-side">', 1)[1].split('<section id="home"', 1)[0]
    config = json.loads(re.search(r'id="chat-config">(.*?)</script>', screen).group(1))
    assert config == {'runtime': CHAT.RUNTIME, 'index': '../media/chat/index.json', 'base': '../media/chat/',
                      'sources': 'chat/sources.json', 'nli': 'vendor/pswb/js/nli-judge.js'}
    assert 'id="chat-sources"' not in page
    assert all(html_escape(example) in page for _, _, _, examples in CHAT.COMMANDS.values() for example in examples)
    assert page.count('class="ui-card ui-step"') == sum(len(c[3]) for c in CHAT.COMMANDS.values()) + len(CHAT.TYPOS)
    assert '💬chat-slot' not in page and not (SITE / 'tools/chat/index.html').exists()
    front = (SITE / 'index.html').read_text(encoding='utf-8')
    assert 'id="chat"' in front and './tools/#chat' in front and 'Markdown 道具箱' not in front
    assert not (SITE / 'tools/demos/chat.html').exists() and not (SITE / 'tools/demos/index.html').exists()   # 💬 one card, one address; no 🤖 stubs list


def html_escape(text):
    from html import escape
    return escape(text)


STORIES = 'https://huggingface.co/ggml-org/models/resolve/main/tinyllamas/stories260K.gguf'   # 🤖 1.2 MB, for /ask in tests
# 🔧 wllama's place in a test of the tool pass: the first completion calls an advertised tool and one that is not, the second answers
TOOL_ENGINE = """export class Wllama {
  async loadModelFromUrl() {}
  getLoadedContextInfo() { return {n_ctx: 2048, n_ctx_train: 32768}; }
  isMultithread() { return false; }
  isSupportWebGPU() { return false; }
  async createChatCompletion(o) {
    (globalThis.engineCalls ??= []).push(JSON.parse(JSON.stringify({messages: o.messages, tools: (o.tools ?? []).map((t) => t.function.name),
                                                                     choice: o.tool_choice ?? null, stream: !!o.stream})));
    if (!o.stream) return {choices: [{message: {role: 'assistant', content: '', tool_calls: [
      {id: 'c1', type: 'function', function: {name: 'find', arguments: '{"kind": "onto"}'}},
      {id: 'c2', type: 'function', function: {name: 'delete_repo', arguments: '{}'}}]}}], usage: {completion_tokens: 12}};
    o.onData({choices: [{delta: {content: '台帳は onto の docs/graph.json'}}]});
  }
}"""


def test_chat_in_chromium_with_pyodide_and_a_gif():
    """💬 In Chromium, Pyodide runs chat.py: typed and tapped commands, a typo, MCP, the cross-repo index, /show, 🧯 /triage
    (Err-o-RoadRunner), 🧾 → 💬 (the test report shares only its summary with the chat), the 📇 index's 💬 button, raw HTML stays text, and
    🤖 /ask runs llama.cpp (wllama) in the page — on a 1.2 MB model in place of the real one; 🔌 /mcp talks to the page's MCP
    server (the lab's code; PokéAPI from its fixture), and ⚖️ Jev narrows what /ask offers, the calls a model makes going through
    it (an engine that answers with tool calls stands in for the model there).
    Pyodide and wllama come from jsDelivr; CHAT_MIRROR=DIR serves them from DIR/pyodide/ and DIR/wllama/ (the esm folder), the model
    from DIR/model.gguf and TalkCompress's files from DIR/talkcompress/ (then /compress runs it). Frames go to
    test-results/chat/chat-conversation-<UTC>.gif."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    import base64, os
    from btk import serve_static

    mirror = Path(os.environ['CHAT_MIRROR']) if os.environ.get('CHAT_MIRROR') else None
    cors = {'access-control-allow-origin': '*', 'access-control-expose-headers': 'content-length, content-range, etag'}
    kinds = {'.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json'}

    def route(r):
        url = r.request.url
        for key in ('pyodide', 'wllama'):
            if url.startswith(CHAT.RUNTIME[key]):
                if not mirror:
                    return r.continue_()
                name = url[len(CHAT.RUNTIME[key]):].split('?')[0]
                return r.fulfill(path=str(mirror / key / name), headers={'content-type': kinds.get(Path(name).suffix, 'application/octet-stream'), **cors})
        if url.startswith(CHAT.RUNTIME['model']):
            if mirror:
                return r.fulfill(path=str(mirror / 'model.gguf'), headers={'content-type': 'application/octet-stream', **cors})
            response = r.fetch(url=STORIES)
            return r.fulfill(response=response, headers={**response.headers, **cors})
        if url.startswith('https://raw.githubusercontent.com/'):
            return r.fulfill(body=_chat_fetch(url), headers=cors)
        answer = next((answer for piece, answer in OPEN_API_ANSWERS.items() if piece in url), None)
        if answer is not None:                                             # 🌐 a keyless API, answered with CORS as it does
            return r.fulfill(body=json.dumps(answer), content_type='application/json', headers=cors)
        if url.startswith(CHAT.POKEAPI.format(name='')) and LAB_CHECKOUT.exists():   # 🐾 PokéAPI answered from the lab's fixture
            try:
                return r.fulfill(body=_lab_fetch(url), content_type='application/json', headers=cors)
            except OSError:
                return r.fulfill(status=404, body='', headers=cors)
        return r.abort()

    def local_media(r):
        name = r.request.url.split('/media/chat/', 1)[1]
        if name == 'index.json':
            index = CHAT_INDEX | {'scan_errors': {'onto': 'truncated_tree', 'Broken': 'unavailable'}}
            return r.fulfill(body=json.dumps(index), content_type='application/json')
        if mirror and name.startswith('talkcompress/') and (mirror / name).is_file():
            return r.fulfill(path=str(mirror / name))
        if name.startswith('lab/') and (LAB_CHECKOUT / name[4:]).is_file():   # 🔌 the lab's code, as record_chat copies it
            return r.fulfill(path=str(LAB_CHECKOUT / name[4:]))
        return r.fulfill(status=404, body='')

    with serve_static(SITE) as origin:
        base, frames, errors = f'{origin}/', [], []
        with sync_api.sync_playwright() as playwright:
            try:
                browser = ui.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f'Chromium is not installed: {exc}')
            context = browser.new_context(viewport={'width': 640, 'height': 800})
            context.route(lambda url: url.startswith('https://'), route)      # (a 'https://**' glob misses the dynamic import)
            context.route(lambda url: '/media/chat/' in url, local_media)      # the context's routes reach wllama's workers too
            # Capture only the proposed handoff at the Worker boundary, not other conversation traffic.
            context.add_init_script(r'''
                globalThis.sharedReportPayloads = [];
                const post = Worker.prototype.postMessage;
                Worker.prototype.postMessage = function (message, ...args) {
                    if (Array.isArray(message) && message[1] === "attach_test_report")
                        globalThis.sharedReportPayloads.push(JSON.parse(message[2][0]));
                    return post.call(this, message, ...args);
                };
            ''')
            model_requests = []
            context.on('request', lambda request: model_requests.append(request.url)
                       if request.url.startswith(CHAT.RUNTIME['model']) else None)
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base + 'tools/#chat')                                   # 🧰 the one screen's chat panel
            page.wait_for_function('() => document.documentElement.dataset.chatReady === "true"', timeout=180_000)
            status = page.locator('[data-chat-status]').text_content()
            assert status.startswith('✅ 🐍 3.') and '🔎 6 files' in status, status
            frames.append((page.screenshot(), '💬 ' + status))
            bot = page.locator('[data-chat-who="bot"]')

            def say(text, expect, *, tap=None, done=None):
                count = bot.count()
                if tap:
                    page.locator(tap).click()
                else:
                    page.fill('[data-chat-input]', text)
                    page.press('[data-chat-input]', 'Enter')
                # 💬 PySaiyanWeBoo's chat shows ⏳ at once and turns ➤ back on when the answer is in
                page.wait_for_function('n => document.querySelectorAll("[data-chat-who=bot]").length > n'
                                       ' && !document.querySelector("[data-chat-send]").disabled', arg=count, timeout=300_000)
                if done:
                    page.wait_for_function('t => document.querySelector("[data-chat-who=bot]:last-child").textContent.includes(t)',
                                           arg=done, timeout=300_000)
                reply = bot.last.inner_text()
                assert expect in reply, (text, reply)
                frames.append((page.screenshot(), f'💬 {text or tap}'[:120]))
                return reply

            say('/flow 入力 > 圧縮 > 出力', 'flowchart TB')
            say('/flwo a', 'もしかして /flow')
            say('', '/mcp', tap='.ui-chat-chips [data-chat-say="/help"]')                   # ❓ a chip of the header's chat: what it answers
            page.goto(base + 'tools/#gif')                                                  # 📍 the chat comes along to another tool: what is this one?
            here = say('', '📍 🎞 GIF工房', tap='.ui-chat-chips [data-chat-say="/here"]')
            card = next(card for card in PAGES._front_module().PORTAL if card.get('id') == 'gif')   # … what its card says of it
            assert card['text'].split('。')[0] in here and page.evaluate('uiViews.current') == 'gif', here
            say('/mcp', 'fetch_pokemon')                                                    # 🔌 the page's MCP server
            say('/mcp fetch_pokemon {"name": "ditto"}', 'imposter')
            say('/mcp Q6607 って何', '撥弦楽器')                               # 🗣️ in words; 🕸️ two requests from the page (the item, its labels)
            say('/mcp log', 'tools/call 2')
            assert '部分取得 1 件・取得不可 1 件' in say('onto', 'docs/graph.json')
            assert '部分取得 1 件' in say('/find missing --repo onto', '0 件（索引内）')
            assert '取得不可 1 件' in say('/find --repo Broken', '0 件（索引内）')
            assert '⚠️' not in say('/find missing --repo Aoi', '0 件（索引内）')
            say('/show onto/docs/graph.json', '🧬 nodes 2')
            say('/onto ギター', '6弦標準')                                     # 🧬 OnTautoLogy (ontautology.py) in Pyodide
            for final_answer, expected in [('n', '確認できなかった'), ('y', '🎯 それは ギター')]:
                question = say('/guess', 'Q1')
                for _ in range(10):
                    if '候補は ギター' in question:
                        break
                    element = re.search(r'『(.+?)』', question).group(1)
                    question = say('y' if element in CHAT_CONCEPTS['concepts']['ギター']['elements'] else 'n', 'Q')
                assert '候補は ギター' in question and '🎯 それは' not in question
                say(final_answer, expected)
            say('/olnm calc 6 mul 7', '42')                                  # 🧷 OLNM (olnm.py) in Pyodide
            say('/olnm show gp', 'git push')
            say("/triage Traceback (most recent call last):\n  File \"app.py\", line 3, in <module>\nKeyError: 'x'",
                'python exception type: KeyError')                                    # 🧯 Err-o-RoadRunner's triage in the page
            compress = mirror and (mirror / 'talkcompress').is_dir()
            say('/compress As soon as possible, please send me the report.', 'ASAP' if compress else '⏸ TalkCompress')
            say('/md <img src=x onerror="window.pwned=1"> **ok**', '<img src=x')
            assert page.evaluate('() => window.pwned') is None and bot.last.locator('img').count() == 0
            # 🧾 A real pasted JUnit report is only shared after an explicit click, and without
            # raw input, failure text or hashes. No model is needed for either lookup.
            page.goto(base + 'tools/#chat')
            header = page.locator('.ui-chrome [data-menu=chat]')
            page.click('.ui-chrome [data-chat-shut]')
            page.locator('[data-chat-report] > summary').click()
            report_xml = ('<?xml version="1.0"?><testsuite name="RAW_SUITE_SENTINEL" tests="3" failures="2">'
                          '<testcase classname="tests.chat" name="TestTimeout"><failure message="MESSAGE_SENTINEL">'
                          'STACK_SENTINEL</failure></testcase><testcase classname="tests.chat" name="UnrelatedFailure">'
                          '<failure message="OTHER_SENTINEL"/></testcase><testcase name="TestPassed"/></testsuite>')
            old_history = json.dumps({'version': 1, 'messages': [
                {'who': 'you', 'text': 'OLD_CONVERSATION_SENTINEL', 'at': '2026-12-01T00:00:00.000Z'},
            ]})
            page.evaluate("(value) => localStorage.setItem('ui-chat:tools-chat', value)", old_history)
            page.locator('[data-report-input]').fill(report_xml)
            assert page.evaluate('globalThis.sharedReportPayloads') == []
            assert not header.evaluate('(e) => e.open')
            header.locator(':scope > summary').click()
            say('/test-results timeout', 'まだテスト結果を共有していません')
            assert page.evaluate('globalThis.sharedReportPayloads') == []
            page.click('.ui-chrome [data-chat-shut]')
            say('', '共有したテスト結果', tap='[data-report-chat-share]')
            page.wait_for_function('() => document.querySelector("[data-chat-input]").value === "/ask このテスト結果の不具合がわかる？"')
            assert not page.locator('[data-report-triage]').count() and model_requests == []
            reply = say('/test-results TIMEOUT', 'TestTimeout')
            assert '1 件一致' in reply and 'UnrelatedFailure' not in reply
            assert header.locator('[data-chat-export]').count() == 0
            assert page.evaluate("Object.keys(localStorage).filter(key => key.startsWith('ui-chat:'))") == ['ui-chat:tools-chat']
            assert page.evaluate("localStorage.getItem('ui-chat:tools-chat')") == old_history
            assert page.evaluate('globalThis.sharedReportPayloads') == [{
                'counts': {'passed': 1, 'failed': 2, 'skipped': 0, 'xfailed': 0, 'xpassed': 0, 'error': 0},
                'failures': [['tests.chat', 'TestTimeout', 'failure'], ['tests.chat', 'UnrelatedFailure', 'failure']],
                'failure_count': 2,
            }]
            assert page.evaluate('location.hash') == '#chat' and model_requests == []
            page.click('.ui-chrome [data-chat-shut]')
            # Even a complete non-XML event stream is outside the report contract.
            events = [
                {'type': 'suite', 'suite': {'id': 1, 'path': 'test/report_test.dart'}},
                {'type': 'testStart', 'test': {'id': 2, 'suiteID': 1, 'name': 'UnsupportedReport'}},
                {'type': 'testDone', 'testID': 2, 'result': 'failure'},
                {'type': 'done', 'success': False},
            ]
            for invalid in ('\n'.join(json.dumps(event) for event in events), '<testsuite>'):
                page.locator('[data-report-input]').fill(invalid)
                page.locator('[data-report-chat-share]').click()
                assert '共有していません' in page.locator('[data-report-chat-status]').inner_text()
                assert page.locator('[data-report-input]').input_value() == invalid
                assert len(page.evaluate('globalThis.sharedReportPayloads')) == 1
                assert not header.evaluate('(e) => e.open')
            header.locator(':scope > summary').click()
            assert 'TestTimeout' in say('/test-results TIMEOUT', 'TestTimeout')
            assert model_requests == [] and page.evaluate('location.hash') == '#chat'
            page.goto(base + 'tools/#chat')
            asked = say('/ask TaxOntOy って何？', 'tok/s', done='tok/s')                 # 🤖 llama.cpp answered in the page
            assert '🤖 ' + CHAT.RUNTIME['model'].rsplit('/', 1)[-1] in asked and ' tokens · ' in asked, asked
            page.goto(base + 'tools/#chat')                                # 📇 the index: it is under the open chat on this narrow window, so ✕;
            page.click('.ui-chrome [data-chat-shut]')                      # a step's 💬 button opens the chat again and sends
            page.select_option('select[data-ui-choice]', '1')               # 🎨 ASCII art
            frames.append((page.screenshot(), '📇 索引 · 🎨 ASCII art'))
            say('', 'cross-repo chat', tap='.ui-step [data-chat-say^="/box"]')
            for label in ('Format', '例えば'):
                say(f'/box {label}', label)
                box = bot.last.locator('.ascii-artist-box')
                assert box.inner_text() == label
                assert box.evaluate("(box) => getComputedStyle(box).borderStyle") == 'solid'
            assert page.evaluate("document.querySelector('.ui-chrome [data-menu=chat]').open") and errors == [], errors
            tooled = context.new_page()                                            # 🔧 an engine that answers with tool calls
            tooled.route(lambda url: url.startswith(CHAT.RUNTIME['wllama'] + 'index.js'), lambda r: r.fulfill(
                content_type='text/javascript', headers=cors, body=TOOL_ENGINE))
            tooled.on('pageerror', lambda error: errors.append(str(error)))
            tooled.goto(base + 'tools/#chat')
            tooled.wait_for_function('() => document.documentElement.dataset.chatReady === "true"', timeout=180_000)
            tooled.fill('[data-chat-input]', '/ask オントロジーの台帳はどのリポジトリ？')         # ⚖️ Jev: github → find · show
            tooled.press('[data-chat-input]', 'Enter')
            tooled.wait_for_function('() => document.querySelector("[data-chat-who=bot]:last-child")?.textContent.includes("tok/s")',
                                     timeout=300_000)
            answer = tooled.locator('[data-chat-who="bot"]').last.inner_text()
            assert '⚖️ Jev github → fetch_github_repo · find · show' in answer and '🔧 ✅ find {"kind": "onto"}' in answer, answer
            assert '🔧 ❌ delete_repo {}' in answer and '台帳は onto' in answer, answer
            first, final = tooled.evaluate('globalThis.engineCalls')
            assert first['tools'] == ['fetch_github_repo', 'find', 'show'] and first['choice'] == 'auto' and not first['stream']
            results = [m['content'] for m in final['messages'] if m['role'] == 'tool']
            assert 'docs/graph.json' in results[0] and '渡していない道具' in results[1] and final['choice'] == 'none', final
            frames.append((tooled.screenshot(), '⚖️ Jev → 🔌 MCP find'))
            assert errors == [], errors
            recorder = browser.new_page()
            recorder.set_content(ui.gif_recorder_document())
            recorder.evaluate('o => { window.rec = new UiGif.Recorder(o); }', {'width': 640, 'height': 800, 'caption': 32})
            recorder.evaluate('items => rec.add(items)', [{'png': base64.b64encode(png).decode('ascii'), 'caption': caption,
                                                           'ok': True, 'delay': 1200} for png, caption in frames])
            gif = base64.b64decode(recorder.evaluate('() => rec.encodeBase64({})')['gif'])
            browser.close()
    target = ui.gif_targets(ROOT / 'test-results' / 'chat', ['chat-conversation'], run_details=['timestamp'])
    target['chat-conversation'].write_bytes(gif)
    assert gif[:6] == b'GIF89a'

def test_documents_of_the_site_manifest_become_sections_of_the_front_page(tmp_path):
    """📄 site.xml orders built-in sections and reviewed Markdown on the same page."""
    from xml.etree import ElementTree as ET
    front = _front()
    page = front.document()
    assert '<section id="weekly" class="container document" aria-label="🗓️ 週次ノート">' in page and '<h2>🗓️ 週次ノート</h2>' in page
    assert '<h2>📊 日ごと</h2>' in page and '@@DOCUMENTS@@' not in page and 'weekly-markdown' not in page
    two = front.documents_html(ROOT, [{'id': 'weekly', 'title': '🗓️ 週次ノート', 'source': 'docs/weekly-view.md'},
                                      {'id': 'ssot', 'title': '📚 SSOT', 'source': 'docs/ssot.md', 'note': 'a <note>'}])
    assert two.count('<article class="document-markdown">') == 2 and '<section id="ssot" class="container document"' in two
    assert '<p class="section-sub">a &lt;note&gt;</p>' in two and two.count('section-sub') == 1
    assert front.documents_html(ROOT, []) == ''
    for bad in ({'id': 'weekly'}, [{'id': 'Weekly', 'title': 't', 'source': 'docs/ssot.md'}], [{'id': 'a', 'title': 't', 'source': 'docs/ssot.md', 'url': 'x'}],
                [{'id': 'a', 'title': 't', 'source': 'docs/ssot.md'}] * 2, [{'id': 'a', 'title': '', 'source': 'docs/ssot.md'}]):
        with pytest.raises(ValueError):
            front.documents_html(ROOT, bad)
    # Move the document before the built-in sections and intro after them, without changing Python.
    layout = ET.parse(ROOT / 'site.xml').getroot()
    layout[:] = [layout[-1], *layout[1:-1], layout[0]]
    layout.set('defaultViewMode', 'markdown')
    (tmp_path / 'site.xml').write_text(ET.tostring(layout, encoding='unicode'), encoding='utf-8')
    for name in ('profile.json', 'projects.json', 'api/repos.json', 'docs/weekly-view.md', 'docs/intro.md', 'docs/intro.ja.md'):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / name).read_bytes())
    reordered = front.document(tmp_path)
    ids = [node.attrib['id'] for node in layout]
    offsets = [reordered.index(f'<section id="{key}"') for key in ids]
    assert offsets == sorted(offsets)
    config = json.loads(re.search(r'id="page-data">(.*?)</script>', reordered, re.S)[1])
    assert config['defaultViewMode'] == 'markdown'


@pytest.mark.parametrize('change', ['duplicate', 'unknown', 'missing', 'document-id', 'source', 'nested', 'mode', 'too-many'])
def test_site_manifest_rejects_invalid_sections(tmp_path, change):
    from xml.etree import ElementTree as ET
    layout = ET.parse(ROOT / 'site.xml').getroot()
    if change == 'duplicate':
        layout.append(ET.Element('section', id='profile'))
    elif change == 'unknown':
        layout[0].set('id', 'missing-renderer')
    elif change == 'missing':
        layout.remove(layout[0])
    elif change == 'document-id':
        layout[-1].set('id', 'projects')
    elif change == 'source':
        del layout[-1].attrib['source']
    elif change == 'nested':
        ET.SubElement(layout[0], 'section', id='profile')
    elif change == 'mode':
        layout.set('defaultViewMode', 'unknown')
    else:
        for i in range(8):
            layout.append(ET.Element('document', id=f'extra-{i}', title='Extra', source='docs/weekly-view.md'))
    (tmp_path / 'site.xml').write_text(ET.tostring(layout, encoding='unicode'), encoding='utf-8')
    with pytest.raises(ValueError):
        front = _front()
        _mode, entries = front.site_layout(tmp_path)
        front.documents_html(ROOT, [entry for kind, entry in entries if kind == 'document'])


def test_the_front_page_carries_the_shared_header_side_and_foot():
    """🧰 The front page has the parts every tool page has (add_site_chrome): the board reads its description, 🔗 its links, no 🏠
    (it is the home), ☰ ⋯ at the side, and the foot with 🚪 every tool, 🐦 X and 📦 its own size; its old nav, contact and footer are gone."""
    import re
    page = (SITE / 'index.html').read_text(encoding='utf-8')
    body = re.search(r'<body[^>]*>', page)
    assert page[body.end():].startswith('<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome lang="en" data-words="')   # 🌐 an English page: its chrome starts in English
    assert page.count('<div class="ui-chrome') == 1 and page.count('<div class="ui-door-foot">') == 1 and 'class="ui-world-home"' not in page
    board = page[body.end():page.index('<nav class="ui-world-tools">')]
    assert '>MYON<' in board and 'Bioinformatics → Security/Backend engineer.' in board and 'Practical CLI and browser tools in Python' in board
    assert all(href in page for href in ('https://github.com/myon-bioinformatics', 'https://lit.link/myon123', 'https://linktr.ee/myon123'))
    size = re.search(r'<span class="ui-door-size"[^>]*>📦 (\d+) KB</span>', page)
    assert size and abs(int(size[1]) - len(page.encode('utf-8')) / 1024) <= 1 and 'href="https://twitter.com/myonitbusiness"' in page
    assert '<nav class="nav">' not in page and 'site-footer"' not in page and '📬 Contact' not in page
    assert page.count('class="ui-gaze"') == 1 and 'class="ui-gaze"' in page[body.end():page.index('<nav class="ui-world-tools">')]   # 🫧 in the shared header
    assert 'value="./tools/#chat"' in page or './tools/#chat' in page                       # 🚪 the doors lead from the root


def test_a_tool_page_board_reads_its_card():
    """🧰 The board of a page starts with what the page says of itself (PySaiyanWeBoo board_sentences: a sentence per item, up to three,
    120 characters each), then the cards (tools_site); 🏠 leads to them, except on the front page itself."""
    site = PAGES.tools_site('../../')
    assert site['items'][0]['text'] == PAGES.load_module('front_page', 'scripts/front_page.py').PORTAL[0]['title'] and site['home'] == '../../index.html#tools'
    assert PAGES.tools_site('./', home=False)['home'] is False and site['door'][0]['href'] == '../../index.html#tools'
    assert {'emoji': '🗼', 'label': 'パラレル東京', 'href': '../../tools/#tokyo', 'path': ['🧰 Tools', '🪐 仮想・拡張エリア']} in site['door']   # 🚪 the front page's own links
    page = '<!doctype html><html lang="en"><head><meta name="description" content="一つ目。二つ目！ Third one. markdown.py は切らない。五つ目。"><title>T</title></head><body><main></main></body></html>'
    items = re.findall(r'<span class="ui-board-item">([^<]*)</span>', PAGES.add_site_chrome(page, 'tools/index.html', title='MYON'))
    assert items[:3] == ['一つ目。', '二つ目！', 'Third one.'] and items[3].endswith(site['items'][0]['text'].partition(' ')[2]) and len(items) <= 12
    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')                     # 🧰 the one screen says what it is
    assert 'myon-bioinformatics の道具を 1 つの画面で。' in page[:page.index('<nav class="ui-world-tools">')]


def test_a_document_table_draws_its_number_columns_as_bars():
    """📊 table_bars: a column of numbers gets a bar per row against the column's largest; the .md itself is an ordinary table, and
    the weekly note's counts add up to what its text says."""
    import markdown as md_market
    front = _front()
    source = (ROOT / 'docs/weekly-view.md').read_text(encoding='utf-8')
    counts = [int(row['PR']) for row in md_market.markdown_table_to_records(source)]           # the first table: a day a row
    assert len(counts) == 7 and sum(counts) == int(re.search(r'マージした PR は (\d+) 本', source)[1]) and 'class=' not in source
    weekly = front.documents_html(ROOT, [{'id': 'weekly', 'title': 't', 'source': 'docs/weekly-view.md'}])
    levels = [int(level) for level in re.findall(r'<td class="document-number">\d+<span class="skill-bar-track" aria-hidden="true">'
                                                 r'<span class="skill-bar-fill" style="--level:(\d+)%"></span></span></td>', weekly)]
    assert levels[:7] == [round(count / max(counts) * 100) for count in counts] and levels.count(100) == weekly.count('<table>') == 2
    assert weekly.count('document-number') == len(levels) and '<td>11-' in weekly                # the dates and labels keep their cells
    body = '<table><tbody>\n<tr><td>a</td><td>1,200</td><td>x</td></tr>\n<tr><td>b</td><td>300</td><td>2</td></tr>\n</tbody></table>'
    drawn = front.table_bars(body)
    assert re.findall(r'--level:(\d+)%', drawn) == ['100', '25'] and '<td>x</td>' in drawn and '<td>2</td>' in drawn   # every cell a number, or none
    for kept in ('<p>no table</p>', '<table><tbody>\n<tr><td>a</td><td>b</td></tr>\n</tbody></table>',
                 '<table><tbody>\n<tr><td>0</td></tr>\n</tbody></table>', '<table><tbody>\n<tr><td align="right">3</td></tr>\n</tbody></table>'):
        assert front.table_bars(kept) == kept


def test_the_front_page_sheet_names_only_what_the_page_can_draw():
    """🧹 Every class and id the front page's own sheet (STYLE) selects is one the page can hold: written by the generator or its
    script, or present in the built page. A rule for something nobody draws any more is dead weight on every visit."""
    front = _front()
    source = (ROOT / 'scripts/front_page.py').read_text(encoding='utf-8')
    assert source.count(front.STYLE) == 1
    drawn = source.replace(front.STYLE, '') + (SITE / 'index.html').read_text(encoding='utf-8').replace(front.STYLE, '')
    selectors = re.findall(r'(?:^|[{};])\s*([^{}@;]+?)\s*\{', re.sub(r'/\*.*?\*/', '', front.STYLE, flags=re.S))
    names = sorted(set(re.findall(r'[.#]([A-Za-z_][\w-]*)', ' '.join(selectors))))
    assert len(names) > 50 and 'portal-card' in names and 'skill-bar-fill' in names
    unused = [name for name in names if not re.search(r'(?<![\w-])' + re.escape(name) + r'(?![\w-])', drawn)]
    assert unused == [], unused


def test_weekly_markdown_fragment_rejects_invalid_paths():
    front = _front()
    with pytest.raises(ValueError):
        front.markdown_fragment(ROOT, '../README.md')
    with pytest.raises(ValueError):
        front.markdown_fragment(ROOT, 'docs/not-found.md')


def test_front_page_renders_intro_and_rich_markdown_documents(tmp_path, monkeypatch):
    front = _front()
    intro = front.intro_section_html()
    assert '<section id="intro" class="container intro">' in intro and '<h2>👋 Hello</h2>' in intro
    (tmp_path / 'docs').mkdir()
    monkeypatch.setattr(front, "site_layout", lambda root: ("modern", [
        ("document", {"id": "rich", "title": "📝 Rich", "source": "docs/rich-markdown.md"})
    ]))
    rendered = front.document(ROOT)
    assert 'class="dragowing-figure"' in rendered
    assert 'figure.dragowing-figure img{display:block;max-width:none!important}' in rendered
    # The top page is not sandboxed like the editor, so only Markdown and the existing fence owners can emit markup.
    (tmp_path / 'docs/rich.md').write_text('<div data-raw-marker="front">plain</div>', encoding='utf-8')
    assert '<div data-raw-marker="front">' not in front.markdown_fragment(tmp_path, 'docs/rich.md')
    with pytest.raises(ValueError, match="Markdown source"):
        front.intro_section_html(tmp_path)


def test_rich_markdown_initializes_only_selected_renderers(monkeypatch, tmp_path):
    rich = _front()._rich_markdown()
    original = rich.importlib.util.spec_from_file_location
    loaded = []

    def observe(name, *args, **kwargs):
        if name in ("rich_markdown_dragowing", "rich_markdown_entry", "makimonolib"):
            loaded.append(name)
        return original(name, *args, **kwargs)

    monkeypatch.setattr(rich.importlib.util, "spec_from_file_location", observe)
    assert "<h1>Plain</h1>" in rich.render_fragment("# Plain", build_time={})
    assert loaded == []
    source = (ROOT / "docs/rich-markdown.md").read_text(encoding="utf-8")
    fence = re.search(r"^```dragowing-figure\n.*?^```$", source, re.S | re.M)[0]
    result = rich.render_fragment(fence + "\n\n" + fence, build_time={})
    assert result.count('class="dragowing-figure"') == 2
    assert loaded == ["rich_markdown_dragowing"]

    lab = tmp_path / ".test-deps/makimono"
    (lab / "modules").mkdir(parents=True)
    (lab / "makimonolib").mkdir()
    for name in ("shiki.mjs", "temml.mjs", "shiki.build.json"):
        (lab / "modules" / name).write_text('{"languages":["python"]}', encoding="utf-8")
    (lab / "makimonolib/esm.py").touch()
    monkeypatch.setattr(rich, "ROOT", tmp_path)
    extras = rich.summoned()
    assert set(extras) == {"latex", "python"}
    assert "<p>Plain</p>" in rich.render_fragment("Plain", build_time=extras)
    assert loaded == ["rich_markdown_dragowing"]
    assert not (lab / "modules/temml-bridge.mjs").exists()


def test_portfolio_worlds_share_one_engine_and_standalone_stays_self_contained():
    import pysaiyanweboo as ui
    world = PAGES._world()
    css, js = PAGES.WORLD_ASSETS
    assert (SITE / js).read_text(encoding='utf-8') == world.WORLD_JS
    assert (SITE / css).read_text(encoding='utf-8') == '@layer components{' + world.world_base_css() + '}'
    css_link = '<link rel="stylesheet" href="./worlds/world.css">'                # 📁 under the panel's own name
    js_link = '<script type="module" src="./worlds/world.js"></script>'
    page = shell_panel('worlds')                                     # 🌍 a #panel of the one screen
    assert not (SITE / 'tools/demos').exists() and not (SITE / 'tools/worlds.html').exists()
    assert page.count(css_link) == page.count(js_link) == 1
    screen = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')
    assert screen.index('css/bundle.css') < screen.index(css_link)
    assert world.world_base_css() not in page and world.WORLD_JS not in page
    assert page.index(js_link) < page.index('export function bindRpgWorlds') < page.index('js/coordinates.js')
    assert page.index('js/coordinates.js') < page.index("getElementById('tokyo-range')")
    assert page.count('class="ui-button map-point-link"') == 21
    assert page.count('id="world-switcher"') == 1 and 'id="world-favorites"' not in page and "'ui-chrome-fav'" in page   # ⭐ the header's
    for route in ('world', 'school', 'tokyo', 'london', 'paris', 'osaka', 'nagoya'):
        assert f'<option value="#{route}' in page and f'id="{route}"' in page
    assert 'id="camera"' not in page and '<option value="#camera' not in page
    assert 'id="demo-shots"' not in page
    assert 'data-world-nav' not in page and '🧰 道具' not in page
    shell = PAGES.load_module('world_shell', 'scripts/world_shell.py')     # 🛗 🚪 one list of the world's places (SPACES and their specs' floors)
    from types import SimpleNamespace

    calls = []

    def read_spec(name):
        calls.append(('read', name))
        return world.example_data(name)

    def validate_spec(data):
        calls.append(('validate', data['id']))
        return world.world_validate(data)

    tree = shell.places(SimpleNamespace(example_data=read_spec, world_validate=validate_spec))
    specs = [spec for spec, _, _ in shell.SPACE_GROUPS]
    assert specs == ['overworld', 'school', 'cities', 'nagoya']
    assert calls == [(action, spec) for spec in specs for action in ('read', 'validate')]
    assert len({id(place['floors']) for place in tree}) == len(tree)
    assert [place['route'] for place in tree] == list(shell.SPACES) and [floor['label'] for floor in tree[0]['floors']][-1] == '📷 実空間×仮想'
    assert not any(place['floors'] for place in tree if place['spec'] == 'cities')                        # a city is an area: a floor of the shared map
    for spec in dict.fromkeys(place['spec'] for place in tree):
        options = re.findall(r'<option value="([^"]+)">([^<]*)</option>', shell.lift_options(tree, spec))
        assert options and len(options) == len({value for value, _ in options}) == len({label for _, label in options}), spec
    lift = shell.lift_options(tree, 'school')
    for row in ('<option value="#world:forest">🌍 村 › 🌲 森</option>', '<option value="classroom">🏫 Quiz School › 教室</option>',     # its own floors: the engine's values
                '<option value="#tokyo">🗼 パラレル東京</option>', '<option value="#world:real">🌍 村 › 📷 実空間×仮想</option>'):
        assert row in lift and page.count(row) >= 1, row
    assert '<option value="london">🎡 Reverse London</option>' in shell.lift_options(tree, 'cities')
    front = PAGES._front_module()
    assert front._places == {place['route']: place['label'] for place in tree} | {'overworld-spot-real-gate': '📷 実空間×仮想'}   # 🪐 the card links the same places
    for name in ('school', 'overworld', 'cities'):
        world_data = world.example_data(name)
        records_url = 'data:text/javascript,' + quote(ui.js_source('records.js'), safe='') if world_data.get('rpg') else ''
        standalone = world.world_document(world_data)
        games = world.world_game_modules([world_data], records_url)
        module = world.WORLD_JS + ('\n' + games if games else '')                # a world with no game module adds no empty line
        assert world.world_base_css() in standalone and ui.module_script(module) in standalone
        assert 'worlds/' not in standalone and './vendor/pswb/' not in standalone


def test_world_catalog_rejects_duplicates_before_rendering(monkeypatch):
    """All areas share one identity contract, including public floor routes."""
    shell = PAGES.load_module('world_shell', 'scripts/world_shell.py')
    groups = shell.SPACE_GROUPS
    for extra, message in (
        ((groups[0],), "duplicate world spec"),
        ((('other', False, (('world', '🧪 Other'),)),), "duplicate world route"),
        ((('other', False, (('other', '🏫️ Other'),)),), "duplicate world emoji"),
        ((('other', False, (('other', '🧪 quiz  school'),)),), "duplicate world name"),
        ((('other', False, (('other', '🧪 Other'), ('second', '🧩 Second'))),), "invalid world group"),
        ((('other', True, ()),), "invalid world group"),
    ):
        with pytest.raises(ValueError, match=message):
            shell._space_index(groups + extra)
    with pytest.raises(ValueError, match="must not be empty"):
        shell._space_index(())

    # Use a small checked provider to isolate the routing contract, without
    # rebuilding the world or launching a browser for these negative cases.
    from types import SimpleNamespace

    for spec, by_floor, areas in groups:
        monkeypatch.setattr(shell, 'SPACE_GROUPS', ((spec, by_floor, areas),))
        provider = SimpleNamespace(
            example_data=lambda name: {'id': name + '-wrong', 'floors': []},
            world_validate=lambda data: data,
        )
        with pytest.raises(ValueError, match="world spec ID mismatch"):
            shell.places(provider)
        if by_floor:
            for floor_ids in (
                [route for route, _ in areas[:-1]],
                [route for route, _ in areas] + ['unregistered'],
            ):
                provider.example_data = lambda name: {
                    'id': name, 'floors': [{'id': fid} for fid in floor_ids],
                }
                with pytest.raises(ValueError, match="world floor routes do not cover"):
                    shell.places(provider)


def test_each_panel_brings_the_rows_it_declares_to_the_screens_header():
    """⚙️ ⋯ A panel that declares rows (PySaiyanWeBoo chrome_rows_script; Ironmate's studios: 📋 the shelf, 💻 ⇄ 📱) gets them in the
    screen's one header while it shows, a panel that declares none gets none, and the screen tells the header which panel shows."""
    import pysaiyanweboo as ui
    shelf = ui.chrome_rows_script({'screen': [{'label': '📋 シェルフ', 'key': 'shelf'}], 'replaces': '#studio-head'})
    page = lambda body, head='': f'<!doctype html><html><head>{head}<title>T</title></head><body>{body}</body></html>'.encode()
    csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'">'                    # 🔒 an app: framed
    shell = PAGES.render_shell(ui, {'tools/app/index.html': (page('<header id="studio-head">🏭</header>' + shelf, csp), 'myon-bioinformatics/App'),
                                    'tools/a/index.html': (page('<p>a</p>'), None)}).decode()
    assert '<template data-chrome-view="app" data-replaces="#studio-head">' in shell and 'data-chrome-view="a"' not in shell
    assert shell.index('<template data-chrome-view="app"') < shell.index('<section id="app"')               # the header's, not the panel's
    assert "document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name:view.id,root:frame?frame.contentDocument:view}}))" in shell   # PySaiyanWeBoo views
    front = PAGES.render_front()['index.html'].decode('utf-8')                                              # 🎛️ the front page declares its own
    assert ui.chrome_rows_of(_front().document())['settings'][0]['key'] == 'mode' and front.count('data-chrome-choice="mode"') >= 1


def test_a_tools_own_formats_are_rows_of_the_headers_save_and_ironmate_writes_office():
    """💾 A card says what its tool also leaves as a file (``saves``); the screen gives that tool those rows of the header's 💾 and
    answers them: TXT and CSV from the blocks PySaiyanWeBoo hands over, Word and Excel by Ironmate's page writer (vendored), which
    takes PySaiyanWeBoo's blocks as they are. No Office XML is written here."""
    import base64, io, random, zipfile
    import pysaiyanweboo as ui
    front = PAGES._front_module()
    saves = {tool['id']: tool['saves'] for tool in front.portal_tools() if 'saves' in tool}
    assert saves == {'html-import': ('txt', 'docx'), 'format-lab': ('txt', 'docx'), 'heatmap': ('csv', 'xlsx')}   # 📝 rich-markdown brings its own rows
    assert PAGES.SAVES == {'txt': '📃 TXT', 'docx': '📄 Word', 'csv': '🧮 CSV', 'xlsx': '📊 Excel'}
    page = lambda body: f'<!doctype html><html><head><title>T</title></head><body><main>{body}</main></body></html>'
    own = ui.chrome_rows_script({'save': [{'label': '📄 Word', 'key': 'docx'}], 'settings': [{'label': '🎚 x', 'key': 'x'}]})
    documents, answered = PAGES.save_rows(ui, {'format-lab': page('<p>a</p>'), 'html-import': page('<p>b</p>' + own), 'gif': page('<p>c</p>')})
    assert answered == {'format-lab': ['txt', 'docx'], 'html-import': ['txt', 'docx']} and documents['gif'] == page('<p>c</p>')   # ⏸ heatmap: no rows
    assert ui.chrome_rows_of(documents['format-lab'])['save'] == [{'label': '📃 TXT', 'key': 'txt'}, {'label': '📄 Word', 'key': 'docx'}]
    kept = ui.chrome_rows_of(documents['html-import'])                         # a view's own declaration stays, and its own Word is not doubled
    assert [row['key'] for row in kept['save']] == ['docx', 'txt'] and kept['settings'][0]['key'] == 'x'
    shell = PAGES.render_shell(ui, {'tools/#format-lab': (page('<h1>原稿</h1>').encode(), None),
                                    'tools/heatmap/index.html': (page('<p id="downloads"></p>').encode(), 'myon-bioinformatics/DRAgoWing'),
                                    'tools/#gif': (page('<p>🎞</p>').encode(), None)}).decode()
    config = json.loads(re.search(r'<script type="application/json" id="save-config">(.*?)</script>', shell)[1])
    assert config == {'saves': {'format-lab': ['txt', 'docx'], 'heatmap': ['csv', 'xlsx']}, 'pyodide': CHAT.RUNTIME['pyodide'], 'sources': 'save/python.json'}
    assert shell.count('const office = async (kind, blocks, title, saved)') == 1 and [shell.count(f'data-chrome-action="{key}"') for key in PAGES.SAVES] == [1, 1, 1, 1]
    plain = PAGES.render_shell(ui, {'tools/#gif': (page('<p>🎞</p>').encode(), None)}).decode()
    assert 'save-config' not in plain and 'ironlib.page_ooxml' not in plain     # a screen with no such tool carries none of it
    assert not any(mark in PAGES.SAVE_JS for mark in ('w:document', 'worksheet', '[Content_Types]')) and '"ironlib.page_ooxml", "page_file"' in PAGES.SAVE_JS
    sources = PAGES.save_sources()                                              # 🐍 the room's files are the vendored bytes
    assert sorted(sources) == ['ironlib/page_ooxml.py', 'ironlib/xlsx_ooxml.py', 'ironlib/xlsx_spec.py', 'ironlib/xml_structure.py', 'makimono_pyodide.py']
    assert all(sources[f'ironlib/{name}.py'] == (ROOT / 'vendor/ironlib' / f'{name}.py').read_text(encoding='utf-8') for name in ('page_ooxml', 'xlsx_ooxml', 'xlsx_spec'))
    locked = {row['destination'] for row in json.loads((ROOT / 'vendor.lock.json').read_text(encoding='utf-8'))['files']}
    assert {f'vendor/{name}' for name in sources if name.startswith('ironlib/')} <= locked
    # 🧱 → 📄 the seam: what PySaiyanWeBoo reads out of its own Markdown is what Ironmate's writer takes, unchanged
    sys.path.insert(0, str(ROOT / 'vendor'))
    try:
        from ironlib import page_ooxml
    finally:
        sys.path.remove(str(ROOT / 'vendor'))
    rng = random.Random(20261209)
    value = f'{rng.randint(1, 9) / 10 ** (digits := rng.randint(1, 9)):.{digits}f}'   # A×10^-N, as a cell shows it
    blocks = ui.markdown_blocks('\n\n'.join(('> https://example.test/tools/#format-lab · 2026-12-09T10:00:00.000Z', '# 巻物 & *Scroll*', 'A **bold** word.',
                                             '- one\n  - inner', f'| 名前 | 値 |\n| --- | --- |\n| a\\|b | {value} |', '```python\nprint(1)\n```')))
    assert [block['kind'] for block in blocks] == ['quote', 'heading', 'text', 'item', 'item', 'table', 'code']
    word = page_ooxml.page_file('docx', blocks, '形式変換・検証', '2026-12-09T10:00:00.000Z')
    assert word['name'] == '形式変換・検証.docx' and word['type'].endswith('wordprocessingml.document')
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(word['base64']))) as package:
        assert package.testzip() is None and '巻物 &amp; Scroll' in (document := package.read('word/document.xml').decode()) and 'a|b' in document
    book = page_ooxml.page_file('xlsx', [{'kind': 'table', 'rows': [['', '0', '1'], ['0', value, 'x']]}], 'ヒートマップ')
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(book['base64']))) as package:
        assert package.testzip() is None and f'<v>{float(value)!r}</v>' in package.read('xl/worksheets/sheet2.xml').decode()
    with pytest.raises(ValueError):
        page_ooxml.page_file('docx', [{'kind': 'picture'}], 't')


def test_a_tools_own_formats_are_saved_from_the_header_in_chromium_and_a_gif():
    """💾 In Chromium: a tool on the screen and a framed one save 📃 TXT from what they show; 📄 Word is written by Ironmate in a real
    Pyodide room (the same parts CPython writes from the blocks the row heard); a tool that offers a CSV of its own saves that as
    🧮 CSV and, through Ironmate, as 📊 Excel. Pyodide comes from jsDelivr; CHAT_MIRROR=DIR serves it from DIR/pyodide/.
    Frames go to test-results/tool-saves/tool-saves-header-<UTC>.gif."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    import io, os, zipfile
    from btk import serve_static
    sys.path.insert(0, str(ROOT / 'vendor'))
    try:
        from ironlib import page_ooxml
    finally:
        sys.path.remove(str(ROOT / 'vendor'))
    mirror = Path(os.environ['CHAT_MIRROR']) if os.environ.get('CHAT_MIRROR') else None
    kinds = {'.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json'}

    def outside(r):
        url = r.request.url
        if not url.startswith(CHAT.RUNTIME['pyodide']):
            return r.abort()
        if not mirror:
            return r.continue_()
        name = url[len(CHAT.RUNTIME['pyodide']):].split('?')[0]
        return r.fulfill(path=str(mirror / 'pyodide' / name), headers={'content-type': kinds.get(Path(name).suffix, 'application/octet-stream'), 'access-control-allow-origin': '*'})

    page_of = lambda body, head='': f'<!doctype html><html lang="ja"><head>{head}<title>T</title></head><body><main>{body}</main></body></html>'.encode()
    csv = ',0,1\r\n0,0.5,"x,y"\r\n'
    offer = ('<h1>🌡️</h1><p id="downloads"></p><script>{const a=document.createElement("a");a.download="heatmap.csv";a.textContent="heatmap.csv";'
             f'a.href=URL.createObjectURL(new Blob([{json.dumps(csv)}],{{type:"text/csv"}}));document.getElementById("downloads").append(a)}}</script>')
    csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
    shell = PAGES.render_shell(ui, {
        'tools/#format-lab': (page_of('<h1>巻物 &amp; <em>Scroll</em></h1><p>A <strong>bold</strong> word.</p><table><thead><tr><th>名前</th><th>値</th></tr></thead>'
                                         '<tbody><tr><td>a|b</td><td>0.5</td></tr></tbody></table>'), None),
        'tools/html-import/index.html': (page_of('<h1>枠の中</h1><p>framed words</p>', csp), None),
        'tools/heatmap/index.html': (page_of(offer), 'myon-bioinformatics/DRAgoWing')})
    assert shell.count(b'class="ui-view-frame"') == 1                           # html-import runs in a frame; the others are on the screen
    saved, errors, gif = {}, [], b''
    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            try:
                browser = ui.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f'Chromium is not installed: {exc}')
            try:
                context = browser.new_context(viewport={'width': 640, 'height': 800})
                context.route(lambda url: url.startswith('https://'), outside)
                context.route(lambda url: url.split('#')[0].split('?')[0] == f'{origin}/tools/', lambda r: r.fulfill(body=shell, content_type='text/html; charset=utf-8'))
                context.add_init_script("addEventListener('ui-chrome-action', e => (window.heard ??= {})[e.detail.key] = e.detail, true)")
                page = context.new_page()
                page.on('pageerror', lambda error: errors.append(str(error)))
                menu, said = '.ui-chrome [data-menu="save"]', '.ui-chrome [data-save-said]'

                def save(view, key, wait=15000):
                    if page.evaluate("document.querySelector('.ui-chrome [data-menu=save]').open") is False:
                        page.click(menu + ' > summary')
                    with page.expect_download(timeout=wait) as download:
                        page.click(f'{menu} [data-chrome-action="{key}"]:visible')
                    saved[view, key] = (download.value.suggested_filename, Path(download.value.path()).read_bytes())
                    assert page.locator(said).text_content() == '💾 ' + download.value.suggested_filename
                    return saved[view, key][1]

                page.goto(f'{origin}/tools/#format-lab')
                page.wait_for_function("uiViews.current === 'format-lab' && document.querySelector('.ui-chrome[data-js]')")
                cam = ui.GifCamera(page)
                page.click(menu + ' > summary')
                assert page.locator(f'{menu} [data-chrome-action]:visible').evaluate_all("rows => rows.map(row => row.textContent.trim())") == ['📃 TXT', '📄 Word']
                cam.hold(500)
                text = save('format-lab', 'txt').decode('utf-8')
                assert saved['format-lab', 'txt'][0] == '形式変換・検証.txt' and '\n\n巻物 & Scroll\n\nA bold word.\n\n名前\t値\na|b\t0.5\n\n' in text and text.startswith(f'{origin}/tools/#format-lab · ')   # then 📜 the site's spell
                cam.hold(500)
                word = save('format-lab', 'docx', wait=180000)                # 🐍 the room starts here: Pyodide, then Ironmate's writer
                heard = page.evaluate("window.heard.docx")
                assert [block['kind'] for block in heard['blocks']][:4] == ['quote', 'heading', 'text', 'table'] and heard['blocks'][3]['rows'] == [['名前', '値'], ['a|b', '0.5']]
                with zipfile.ZipFile(io.BytesIO(word)) as made, zipfile.ZipFile(io.BytesIO(page_ooxml.page_bytes('docx', heard['blocks'], '形式変換・検証', heard['saved']))) as wanted:
                    assert made.testzip() is None and made.namelist() == wanted.namelist()
                    assert all(made.read(name) == wanted.read(name) for name in wanted.namelist())   # Pyodide wrote what CPython writes
                    assert '巻物 &amp; Scroll' in made.read('word/document.xml').decode('utf-8')
                cam.hold(700)
                page.goto(f'{origin}/tools/#html-import')                        # 🖼 a framed tool hears its row inside its frame
                page.wait_for_function("uiViews.current === 'html-import'")
                page.frame_locator('#html-import iframe').locator('h1').wait_for()
                assert 'framed words' in save('html-import', 'txt').decode('utf-8') and saved['html-import', 'txt'][0] == 'HTML文書取込.txt'
                page.goto(f'{origin}/tools/#heatmap')                            # 🧮 a tool with a CSV of its own
                page.wait_for_function("uiViews.current === 'heatmap' && document.querySelector('#heatmap a[download]')")
                page.click(menu + ' > summary') if not page.evaluate("document.querySelector('.ui-chrome [data-menu=save]').open") else None
                assert page.locator(f'{menu} [data-chrome-action]:visible').evaluate_all("rows => rows.map(row => row.textContent.trim())") == ['🧮 CSV', '📊 Excel']
                cam.hold(500)
                assert save('heatmap', 'csv').decode('utf-8') == csv and saved['heatmap', 'csv'][0] == 'ヒートマップ.csv'
                book = save('heatmap', 'xlsx', wait=60000)                       # the room is up: the CSV's rows, as a workbook
                with zipfile.ZipFile(io.BytesIO(book)) as made:
                    assert made.testzip() is None and saved['heatmap', 'xlsx'][0] == 'ヒートマップ.xlsx'
                    sheet = made.read('xl/worksheets/sheet2.xml').decode('utf-8')
                    assert '<v>0.5</v>' in sheet and '>x,y</t>' in sheet and '<f>' not in sheet
                cam.hold(700)
                gif = ui.encode_gif(cam.shots, width=392)
            finally:
                browser.close()
    assert errors == [] and gif[:6] == b'GIF89a'
    target = ui.gif_targets(ROOT / 'test-results' / 'tool-saves', ['tool-saves-header'], run_details=['timestamp'])
    target['tool-saves-header'].write_bytes(gif)


def test_a_tools_own_open_and_save_are_the_headers_in_chromium():
    """📂 💾 A tool's own way in and out is the header's: 📝 リッチMarkdown takes its Markdown or Word file through 📂 (its own
    input is out of sight) and declares its formats as rows of 💾, and 📄 HTML文書取込, a framed tool, takes its file through 📂
    and gives its result through 💾. The tools' scripts are as they were: the header works their controls."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    from btk import serve_static
    opens, saves = '.ui-chrome [data-menu="open"]', '.ui-chrome [data-menu="save"]'
    errors = []
    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            try:
                browser = ui.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f'Chromium is not installed: {exc}')
            try:
                page = browser.new_page(viewport={'width': 640, 'height': 800})
                page.route(lambda url: not url.startswith(origin + '/'), lambda r: r.abort())
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(f'{origin}/tools/#rich-markdown')
                page.wait_for_function("uiViews.current === 'rich-markdown' && document.querySelector('.ui-chrome[data-js]')")
                sync_api.expect(page.locator('#rich-markdown-file')).to_be_hidden()                                 # 📂 its file is the header's to take
                page.click(opens + ' > summary')
                assert page.locator(opens + ' [data-chrome-io-row] label').all_text_contents() == [
                    '📝 文書（.md/.markdown/.txt/.html/.htm/.docx）',
                    '🧾 データ（.csv/.json/.jsonl/.xml/.yaml/.yml/.toml）',
                    '⌨️ コード・数式（.tex/.py/.js/.ts）']
                with page.expect_file_chooser() as chooser:
                    page.locator(opens + ' [data-chrome-io-row] label').filter(has_text='📝 文書').click()
                chooser.value.set_files({'name': 'mine.md', 'mimeType': 'text/markdown', 'buffer': '# 巻物\n\nheader gave this file\n'.encode()})
                sync_api.expect(page.locator('#rich-markdown-source')).to_have_value('# 巻物\n\nheader gave this file\n')
                page.click(saves + ' > summary')                                                                   # 💾 its formats are rows it declares
                assert page.locator(saves + ' [data-chrome-io-row]').count() == 0
                assert page.locator(saves + ' [data-chrome-action]:visible').all_text_contents() == [
                    '📝 Markdown', '📄 Word', '📽 PowerPoint', '📊 Excel', '📃 TXT（原稿）',
                    '🧮 CSV（最初の表）', '🧾 JSON（最初のJSONコード）']
                page.goto(f'{origin}/tools/#html-import')                                                          # 🖼 a framed tool
                page.wait_for_function("uiViews.current === 'html-import'")
                frame = page.frame_locator('#html-import iframe')
                frame.locator('#status').wait_for()
                sync_api.expect(frame.locator('#file-input')).to_be_hidden()
                sync_api.expect(frame.locator('label[for="file-input"]')).to_be_hidden()
                page.click(opens + ' > summary')
                assert page.locator(opens + ' [data-chrome-io-row] label').all_text_contents() == ['📄 HTML']
                page.click(saves + ' > summary')                                                                   # the sample is loaded: its result can be saved
                sync_api.expect(page.locator(saves + ' [data-chrome-io-row] a')).to_have_text(['🧾 結果 JSON'])
                page.click(opens + ' > summary')
                with page.expect_file_chooser() as chooser:
                    page.click(opens + ' [data-chrome-io-row] label')
                chooser.value.set_files({'name': 'mine.html', 'mimeType': 'text/html', 'buffer': '<main><h1>巻物</h1><p>header gave this file</p></main>'.encode()})
                sync_api.expect(frame.locator('#body-result')).to_contain_text('header gave this file')
                page.click(saves + ' > summary')
                with page.expect_download() as download:
                    page.click(saves + ' [data-chrome-io-row] a')
                assert json.loads(Path(download.value.path()).read_text(encoding='utf-8'))['input'] == {'kind': 'file', 'name': 'mine.html'}
            finally:
                browser.close()
    assert errors == []


def test_the_one_screen_keeps_one_owner_per_id():
    """🆔 Two tools of the one screen never share an id (getElementById would hand one the other's element): the portfolio's own
    panels fail the build, a tool of another repository gets ⏸ in its place; a <body> class (ui-elements) holds for its panel."""
    import pysaiyanweboo as ui
    page = lambda body, attrs='', head='': f'<!doctype html><html><head>{head}<title>T</title></head><body{attrs}>{body}</body></html>'.encode()
    with pytest.raises(ValueError, match=r"\['status'\]"):
        PAGES.render_shell(ui, {'tools/a/index.html': (page('<p id="status">'), None), 'tools/b/index.html': (page('<p id="status">'), None)})
    csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'">'                    # 🔒 an app: framed
    shell = PAGES.render_shell(ui, {'tools/a/index.html': (page('<p id="status">'), None),
                                    'tools/heatmap/index.html': (page('<p id="status">'), 'myon-bioinformatics/DRAgoWing'),
                                    'tools/format-lab/index.html': (page('<i id="own">', ' class="ui-elements"'), 'myon-bioinformatics/myon-bioinformatics'),
                                    'tools/app/index.html': (page('<p id="status"><a href="#status">s</a><a href="../a/">a</a>', head=csp), 'myon-bioinformatics/App')}).decode()
    heatmap = re.search(r'<section id="heatmap"[^>]*><template>(.*?)</template>', shell, re.S)[1]
    assert '⏸' in heatmap and 'id がほかとぶつかるので、ここでは開かない（status）' in heatmap and 'id="status"' not in heatmap
    assert '<section id="format-lab" class="ui-elements" data-ui-view' in shell and '<i id="own">' in shell
    assert '<p id="status">' in shell and shell.count('id="status"') == 1
    framed = re.search(r'<section id="app"[^>]*><template><iframe[^>]*\bsrcdoc="([^"]*)"', shell, re.S)   # 🖼️ an app that owns its document: framed,
    assert framed and 'data-routes' not in shell[framed.start() - 200:framed.start()]                    # its own ids (status is the joined panel's)
    from html import unescape
    inner = unescape(framed[1])
    assert '<base href="./app/">' in inner and '<a target="_top" href="/tools/#a">' in inner and '<a href="#status">' in inner


def test_the_skip_link_is_added_once_and_only_to_a_page_with_the_header():
    """⌨️ 本文へ移動 comes with the site's header once: a page that has it keeps it, a page without a header gets nothing."""
    import pysaiyanweboo as ui
    plain = ui.render_document(title='plain', theme='modern', trusted_html='<main>本文</main>')
    assert PAGES.add_skip_link(plain) == plain                                       # no header: nothing to put it in
    built = PAGES.add_site_chrome(plain, 'tools/index.html', title='MYON')
    assert built.count('class="ui-skip-content"') == 1 and built.index('class="ui-skip-content"') < built.index('class="ui-board"')
    assert PAGES.add_skip_link(built) == built                                       # twice: still once


# 🌐 The HTML import in a browser (the tests/html-import.spec.js that was): the framed #html-import of the one screen, from paste
# or file to the download, on a desktop and a phone. HTML_IMPORT_BROWSERS names the engines (Dockerfile.html-import: chromium,
# webkit); HTML_TOOL_BASE_URL points them at the published site, otherwise the staged one is served here. A screenshot per engine
# and device goes to HTML_IMPORT_EVIDENCE.
HTML_IMPORT_ENGINES = __import__('os').environ.get('HTML_IMPORT_BROWSERS', 'chromium').split(',')
HTML_IMPORT_INPUT = '<article class="markdown-body"><h1>見出し</h1><p>本文 <b>日本語</b></p><a href="/ref">参照</a></article>'
HTML_IMPORT_SOURCE = 'https://example.test/dir/page'
DOCUMENT_WORKSHOP_LINK = '.portal-card a[href="./tools/#rich-markdown"]'  # one public entrance
HTML_IMPORT_DEVICES = {'desktop': {'viewport': {'width': 1440, 'height': 900}},
                       'mobile': {'viewport': {'width': 390, 'height': 844}, 'is_mobile': True, 'has_touch': True}}


def _html_import(engine, device='desktop'):
    """🧪 (base, context, page, expect, frame()) for one engine and device; frame() opens the import, where the published front
    page's link points (a move is published after it merges) or the screen's #html-import here, and fills the source URL."""
    import contextlib, os
    from urllib.parse import urljoin
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    @contextlib.contextmanager
    def session():
        base = os.environ.get('HTML_TOOL_BASE_URL', '').rstrip('/')
        with serve_static(None if base else SITE) as origin:
            base = base or origin
            with sync_api.sync_playwright() as playwright:
                kind = getattr(playwright, engine)
                try:
                    browser = kind.launch()                                           # the headless shell (Docker installs only it)
                except Exception:
                    if engine != 'chromium':
                        raise
                    browser = kind.launch(channel='chromium')
                try:
                    context = browser.new_context(accept_downloads=True, **HTML_IMPORT_DEVICES[device])
                    page = context.new_page()
                    page.set_default_timeout(30000)
                    sync_api.expect.set_options(timeout=30000)

                    def frame():
                        page.goto(base + '/tools/#html-import')
                        name, framed = 'html-import', page.main_frame
                        if name:
                            page.wait_for_function('n => document.querySelector(`#${n} iframe`)?.dataset.ready', arg=name)
                            framed = page.locator(f'#{name} iframe').element_handle().content_frame()
                        framed.locator('#source-url').fill(HTML_IMPORT_SOURCE)
                        return framed
                    yield base, context, page, sync_api.expect, frame
                finally:
                    browser.close()
    return session()


def _html_import_pasted(expect, f, html=HTML_IMPORT_INPUT):
    f.locator('#html-input').fill(html)
    f.locator('#paste-load').click()
    expect(f.locator('#status')).to_contain_text('抽出しました')


def _html_import_download(page, f):
    """The result JSON, saved the way the page offers it: 💾 in the header (the tool's own button is out of sight there), or the
    tool's button on a site that has not taken that header yet (HTML_TOOL_BASE_URL may name a site published before it)."""
    with page.expect_download() as downloaded:
        if f.locator('#download').is_visible():
            f.locator('#download').click()
        else:
            page.click('.ui-chrome [data-menu="save"] > summary')
            page.click('.ui-chrome [data-menu="save"] [data-chrome-io-row] a:has-text("結果 JSON")')
    return json.loads(Path(downloaded.value.path()).read_text(encoding='utf-8'))


@pytest.mark.parametrize('device', list(HTML_IMPORT_DEVICES))
@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_pastes_extracts_downloads_and_clears(engine, device, tmp_path):
    """📥 paste → extraction → conditions → download → clear: the snapshot keeps no HTML and stays the same when only the
    conditions change; an unsupported selector disables the download; nothing overflows sideways."""
    import os
    with _html_import(engine, device) as (base, context, page, expect, frame):
        f = frame()
        assert f.locator('#profile').evaluate('el => getComputedStyle(el).colorScheme') == 'dark'
        _html_import_pasted(expect, f)
        expect(f.locator('#body-result')).to_have_text('見出し 本文 日本語 参照')
        expect(f.locator('#links-result')).to_contain_text('https://example.test/ref')
        first = _html_import_download(page, f)
        assert first['snapshot']['schema'] == 'html-snapshot/1' and first['snapshot']['fetched_at'] is None and 'html' not in first['snapshot']
        f.locator('#html-input').fill('<p>not loaded</p>')
        f.locator('#source-url').fill('https://changed.test/')
        f.locator('#selector').fill('article > p')
        f.locator('#apply').click()
        expect(f.locator('#body-result')).to_have_text('本文 日本語')
        second = _html_import_download(page, f)
        assert second['snapshot'] == first['snapshot'] and second['extraction']['source_url'] == HTML_IMPORT_SOURCE
        f.locator('#selector').fill('[id]')
        f.locator('#apply').click()
        expect(f.locator('#status')).to_contain_text('unsupported selector syntax')
        expect(f.locator('#download')).to_be_disabled()
        f.locator('#selector').fill('')
        f.locator('#profile').select_option('github-readme')
        f.locator('#apply').click()
        expect(f.locator('#body-result')).to_contain_text('見出し')
        assert f.evaluate('() => document.documentElement.scrollWidth <= innerWidth')
        f.locator('#html-input').fill(HTML_IMPORT_INPUT)
        f.locator('#source-url').fill(HTML_IMPORT_SOURCE)
        evidence = Path(os.environ.get('HTML_IMPORT_EVIDENCE') or tmp_path)
        evidence.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(evidence / f'{engine}-{device}.png'), full_page=True)
        f.locator('#clear').click()
        expect(f.locator('#body-result')).to_be_empty()
        expect(f.locator('#html-input')).to_have_value('')
        expect(f.locator('#download')).to_be_disabled()


@pytest.mark.parametrize('device', list(HTML_IMPORT_DEVICES))
@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_reads_a_file_once(engine, device):
    """📄 A file is read once and never again when only the conditions change."""
    with _html_import(engine, device) as (base, context, page, expect, frame):
        f = frame()
        f.evaluate('() => { window.fileReads = 0; const read = File.prototype.arrayBuffer;'
                   ' File.prototype.arrayBuffer = function () { window.fileReads++; return read.call(this); }; }')
        f.locator('#file-input').set_input_files({'name': 'sample.html', 'mimeType': 'text/html', 'buffer': HTML_IMPORT_INPUT.encode()})
        expect(f.locator('#body-result')).to_contain_text('日本語')
        assert _html_import_download(page, f)['input'] == {'kind': 'file', 'name': 'sample.html'}
        f.evaluate("() => { File.prototype.arrayBuffer = () => { throw Error('must not reread'); }; }")
        f.locator('#selector').fill('h1')
        f.locator('#apply').click()
        expect(f.locator('#body-result')).to_have_text('見出し')
        assert f.evaluate('() => window.fileReads') == 1


@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_matches_the_shared_fixtures(engine):
    """🤝 The browser's extract.mjs gives what tests/fixtures/html-import/cases.json says (the Python side reads the same cases),
    errors included."""
    with _html_import(engine) as (base, context, page, expect, frame):
        f = frame()
        for case in CASES:
            observed = f.evaluate("""async c => { const {parseHTML, extract} = await import('/tools/html-import/extract.mjs');
                try { return {result: extract(parseHTML(c.html), c.url, c.profile, c.selector)}; } catch (e) { return {error: e.message}; } }""", case)
            assert observed == ({'error': case['error']} if case.get('error') else {'result': case['expected']}), case['name']


@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_keeps_the_input_inert(engine):
    """🧯 The input's scripts, handlers, frames and resources stay inert: no request, no dialog, nothing stored."""
    with _html_import(engine) as (base, context, page, expect, frame):
        f = frame()
        page.wait_for_load_state('networkidle')
        requests, dialogs = [], []
        page.on('request', lambda sent: requests.append(sent.url))

        def dismissed(dialog):
            dialogs.append(dialog.message)
            dialog.dismiss()
        page.on('dialog', dismissed)
        f.evaluate("() => { window.inputExecuted = false; for (const key of ['localStorage', 'sessionStorage']) window[key].clear(); }")
        _html_import_pasted(expect, f, '<article><h1>Safe</h1><p onclick="window.inputExecuted=true">Text</p>'
                            '<img src="https://attack.test/img" onerror="window.inputExecuted=true"><iframe src="https://attack.test/frame"></iframe>'
                            '<link rel="stylesheet" href="https://attack.test/style"><script>window.inputExecuted=true;fetch(\'https://attack.test/send\');'
                            "alert('bad')</script><style>@import 'https://attack.test/css';</style><template><p>hidden</p></template>"
                            '<noscript>hidden</noscript><a href="javascript:alert(1)">bad link</a></article>')
        f.locator('#selector').fill('p')
        f.locator('#apply').click()
        expect(f.locator('#body-result')).to_have_text('Text')
        assert f.evaluate('() => window.inputExecuted') is False and dialogs == [] and requests == []
        assert f.evaluate('() => [localStorage.length, sessionStorage.length]') == [0, 0]
        assert f.locator('#body-result script,#body-result img,#body-result iframe').count() == 0


@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_clears_stale_downloads_on_failures(engine):
    """⚠️ Bad UTF-8, over 2 MiB, a non-HTTP(S) URL and nesting deeper than 128 each stop with the download disabled or said why."""
    with _html_import(engine) as (base, context, page, expect, frame):
        f = frame()
        _html_import_pasted(expect, f)
        f.locator('#file-input').set_input_files({'name': 'bad.html', 'mimeType': 'text/html', 'buffer': b'\xff\xfe'})
        expect(f.locator('#download')).to_be_disabled()
        f.locator('#file-input').set_input_files({'name': 'big.html', 'mimeType': 'text/html', 'buffer': b'A' * (2 * 1024 * 1024 + 1)})
        expect(f.locator('#status')).to_contain_text('2 MiB')
        f.locator('#source-url').fill('javascript:alert(1)')
        f.locator('#paste-load').click()
        expect(f.locator('#status')).to_contain_text('HTTP(S)')
        f.locator('#source-url').fill(HTML_IMPORT_SOURCE)
        f.locator('#html-input').fill('<div>' * 129 + 'text' + '</div>' * 129)
        f.locator('#paste-load').click()
        expect(f.locator('#status')).to_contain_text('128')


@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_is_in_the_document_workshop(engine):
    """🏠 One entrance, then the provider's shared tabs; each tab activates its own view."""
    with _html_import(engine) as (base, context, page, expect, frame):
        page.goto(base + '/')
        link = page.locator(DOCUMENT_WORKSHOP_LINK).first
        expect(link).to_be_visible()
        expect(page.locator('.portal-card a[href$="#html-import"], .portal-card a[href$="#format-lab"]')).to_have_count(0)
        expect(page.locator('a[href$="#chat"]').first).to_be_visible()
        expect(page.locator('a[href$="#slide-studio"]').first).to_be_visible()
        link.click()
        group = page.locator('[data-ui-view-group="rich-markdown"]')
        expect(group).to_be_visible()
        for name in ('html-import', 'format-lab', 'rich-markdown'):
            tab = group.locator(f'a[data-ui-nav="{name}"]')
            tab.click()
            expect(tab).to_have_attribute('aria-current', 'page')
            expect(page.locator(f'section[data-ui-view][id="{name}"]')).to_be_visible()
        page.goto(base + '/tools/#maps')
        expect(group).to_be_hidden()


@pytest.mark.parametrize('device', list(HTML_IMPORT_DEVICES))
@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_opens_the_source_only_on_a_tap(engine, device):
    """🔗 The chosen source opens only on a tap, in a new tab with no opener and no referrer; an unsafe URL gets no link."""
    with _html_import(engine, device) as (base, context, page, expect, frame):
        f = frame()
        _html_import_pasted(expect, f)
        page.wait_for_load_state('networkidle')
        requests, seen = [], {}
        context.on('request', lambda sent: requests.append(sent.url))

        def fulfilled(route):
            seen['referer'] = route.request.headers.get('referer')
            route.fulfill(content_type='text/html', body='<h1>Selected source</h1>')
        context.route('https://source.example/chosen-source', fulfilled)
        f.locator('#source-url').fill('https://source.example/chosen-source')
        expect(f.locator('#source-open')).to_be_visible()
        assert requests == []
        with context.expect_page() as opened:
            f.locator('#source-open').click()
        popup = opened.value
        popup.wait_for_load_state()
        assert popup.url == 'https://source.example/chosen-source'
        assert popup.evaluate('() => window.opener') is None and seen.get('referer') is None
        popup.close()
        expect(f.locator('#body-result')).to_have_text('見出し 本文 日本語 参照')
        for invalid in ('javascript:alert(1)', 'ftp://example.test/', 'https://user:secret@example.test/', 'https://example.test\\bad'):
            f.locator('#source-url').fill(invalid)
            expect(f.locator('#source-open')).to_be_hidden()
            assert f.locator('#source-open').get_attribute('href') is None, invalid


def test_makimono_is_described_as_capability_integration_not_an_mcp_lab():
    import runpy
    profile = json.loads((ROOT / 'profile.json').read_text(encoding='utf-8'))
    line = next(item for item in profile['currentFocus'] if 'MAKIMONO' in item)
    assert 'Cross-runtime capability integration' in line and 'tool-call experiments' not in line
    lessons = runpy.run_path(str(ROOT / 'scripts/world.py'))['SCHOOL_LESSONS']
    lesson = next(row for rows in lessons.values() for row in rows if row['repo'] == 'MAKIMONO')
    assert '機能統合' in lesson['choices'][lesson['correct']] and '機能統合' in lesson['explanation']
    assert 'MCP' not in lesson['prompt'] + ''.join(lesson['choices'])


def _operations_snapshot():
    return json.dumps({
        'schema': 'integrated-operations/1', 'built_at': '2026-12-09T00:00:00Z',
        'coverage': '取得範囲のみ',
        'integrations': [
            {'repository': 'Aoi', 'open_prs': 0, 'ci': 'FAILED', 'head_sha': 'a' * 40},
            {'repository': 'SSIS', 'open_prs': None, 'ci': 'UNKNOWN'},
        ],
        'counts': [], 'pins': [],
        'queue': [{'id': 'Aoi#1', 'priority': 0, 'title': '観測されたPR', 'open': True,
                   'ci': '失敗', 'flags': ['CI失敗'], 'state': 'ブロッカー', 'next': '証跡確認'}],
        'operations': [{'id': 'ops:01:Aoi', 'repo': 'Aoi', 'title': '確認', 'state': '調査中', 'next': 'CI確認'}],
        'research': {'observed_at': '2026-11-14T00:00:00Z', 'head_sha': 'd' * 40, 'main_sha': 'e' * 40,
                     'scope': '保存済み研究監査。再実行なし。',
                     'cases': [{'id': 'E10', 'registration_status': 'unknown', 'history': [{'at': '2026-11-14', 'state': '調査中'}]}],
                     'sources': {'issue30': {'title': '台帳', 'url': 'https://github.com/myon-bioinformatics/Aoi/issues/30'}},
                     'checks': [{'name': 'CI', 'conclusion': 'success'}]},
        'development_tasks': {'captured_at': '2026-11-24', 'capacity': {'active': 12, 'limit': 15},
                              'tasks': [{'title': '保存済み監査', 'state': '着手中'}],
                              'pr_tracking': [{'repository': 'Aoi', 'number': 1, 'state': '保留'}]},
        'plan': {'order': ['Aoi#1', 'SSIS#2'], 'blocked': ['Aoi#3'],
                 'edges': {'Aoi#1': [], 'SSIS#2': ['Aoi#1'], 'Aoi#3': ['missing#4']},
                 'waiting': {'SSIS#2': ['Aoi#1']}, 'missing': {'Aoi#3': ['missing#4']}, 'cycle': []},
        'comparison': {'available': True, 'previous_at': '2026-12-08T00:00:00Z',
                       'added': [], 'changed': [{'id': 'Aoi#1', 'changes': {'ci': {'before': 'FAILED', 'after': 'SUCCESS'}}}],
                       'absent': [{'id': 'Aoi#5', 'title': 'absence is not closure'}]},
        'history': {'weeks': [{'week': '2026-W49', 'at': '2026-12-04T00:00:00Z'}]},
        'pages_inspections': [{'repository': 'Aoi', 'current_main': False, 'status': 'partial'}],
        'main_workflows': {'runs': [{'repository': 'Aoi', 'run_id': 123, 'attempt': 2,
                                    'current_main': False, 'url': 'https://github.com/myon-bioinformatics/Aoi/actions/runs/123',
                                    'head_sha': 'a' * 40, 'jobs_complete': False,
                                    'jobs': [{'id': 456, 'name': 'test', 'failed_steps': ['pytest']}],
                                    'corpus_ref': {'key': 'myon-bioinformatics/aoi:123', 'exact_cases': []}}]},
        'ci_failure_evidence': {'status': 'available', 'source_sha': 'b' * 40,
                                'runs': {'myon-bioinformatics/aoi:123': {
                                    'repository': 'myon-bioinformatics/Aoi', 'run_id': 123,
                                    'url': 'https://github.com/myon-bioinformatics/Aoi/actions/runs/123',
                                    'cases': [{'id': 'case:1', 'name': 'test_sample', 'attempt': 1,
                                               'head_sha': 'c' * 40, 'historical': True,
                                               'links': {'junit': 'https://github.com/myon-bioinformatics/Err-o-RoadRunner/blob/' + 'b' * 40 + '/case.xml'},
                                               'findings': [{'kind': 'unavailable-endpoint', 'relation': 'has_triage'}]}]}}},
        'records': [{'repository': 'Aoi', 'id': 'Aoi#1', 'title': '<img src=x onerror=alert(1)>',
                     'inventory_absent': True, 'url': 'javascript:alert(1)',
                     'events': [{'type': 'ci', 'run_id': 123, 'attempt': 2,
                                 'corpus_ref': {'key': 'myon-bioinformatics/aoi:123', 'exact_cases': []}}]}],
    }, ensure_ascii=False).encode()


def test_operations_dashboard_reuses_recorded_snapshot(tmp_path):
    import hashlib
    import io
    import pysaiyanweboo as ui

    dashboard = PAGES.load_module('operations_dashboard', 'tools/operations_dashboard.py')
    assert '未取得' in shell_panel('operations')
    raw = _operations_snapshot()
    calls = []

    def read(url, *, timeout):
        calls.append((url, timeout))
        return io.BytesIO(raw)

    dashboard.record(tmp_path, opener=read)
    assert calls == [(dashboard.SOURCE, 30)]
    data = json.loads((tmp_path / dashboard.RECORD).read_text(encoding='utf-8'))
    assert data['source_sha256'] == hashlib.sha256(raw).hexdigest()
    assert data['datasets']['integrations'][0][1] == 0
    assert data['datasets']['integrations'][1][1] is None
    assert data['datasets']['runs'][0][6] is False
    assert data['datasets']['runs'][0][-1]['exact_cases'] == []
    assert data['datasets']['run-jobs'][0][:6] == ['Aoi', 123, 2, 'a' * 40, False, 456]
    assert data['datasets']['record-events'][0][1] == 'Aoi#1'
    assert data['datasets']['record-events'][0][-2]['exact_cases'] == []
    case, = data['datasets']['failure-cases']
    assert case[:7] == ['myon-bioinformatics/Aoi', 123, 'myon-bioinformatics/aoi:123', 'case:1', 'test_sample', 1, 'c' * 40]
    assert case[7] is True and case[10].endswith('/case.xml') and case[11] is None
    assert case[-2] == 'b' * 40
    unavailable = json.loads(raw)
    unavailable['ci_failure_evidence']['status'] = 'unavailable'
    assert dashboard.project(json.dumps(unavailable).encode())['datasets']['failure-cases'] is None
    assert data['datasets']['counts'] == []
    assert data['datasets']['queue'][0][1] == 0
    assert data['datasets']['queue'][0][9:11] == ['ブロッカー', '証跡確認']
    assert data['datasets']['research-cases'][0][3] == 'unknown'
    assert data['datasets']['research-history'][0][:3] == ['E10', '2026-11-14', '調査中']
    assert data['datasets']['research-sources'][0][0] == 'issue30'
    assert data['tasks']['captured_at'] == '2026-11-24'
    assert data['datasets']['development-tasks'][0][0] == '保存済み監査'
    assert data['datasets']['dependency-order'] == [[1, 'Aoi#1', [], None], [2, 'SSIS#2', ['Aoi#1'], ['Aoi#1']]]
    assert data['datasets']['dependency-blocked'] == [['Aoi#3', ['missing#4'], ['missing#4'], []]]
    assert data['datasets']['absent'][0][0] == 'Aoi#5'
    assert data['datasets']['changed'][0][1]['ci']['before'] == 'FAILED'
    assert data['datasets']['weeks'][0][0] == '2026-W49'
    assert data['datasets']['links'] is None
    assert data['datasets']['inspections'][0][3] is False
    absent = json.loads(raw)
    absent['comparison']['available'] = False
    assert dashboard.project(json.dumps(absent).encode())['datasets']['absent'] is None
    del absent['counts']
    assert dashboard.project(json.dumps(absent).encode())['datasets']['counts'] is None
    page = dashboard.panel(ui, tmp_path)
    assert 'operations-integrations-filter' in page and 'operations-runs-filter' in page
    assert 'data-ui-draft="Aoi#1:state"' in page and 'data-ui-draft="Aoi#1:next"' in page
    assert 'data-ui-draft="ops:01:Aoi:next"' in page and 'data-ui-export="ops-records.json"' in page
    assert 'data-ui-export="queue-records.json"' in page and 'data-ui-import' in page
    assert 'ライブ状態ではありません' in page and '2026-11-14T00:00:00Z' in page
    assert 'operations-dependency-order-filter' in page and 'operations-absent-filter' in page
    assert '2026-12-08T00:00:00Z' in page and '一覧からの不在をマージ・クローズとは判定しません' in page
    assert '<td>0</td>' in page and 'data-missing' in page
    assert '観測済みの行: 0件' in page and data['source_sha256'] in page
    assert 'https://github.com/myon-bioinformatics/Aoi/actions/runs/123' in page
    assert '&lt;img src=x onerror=alert(1)&gt;' in page and '<img src=x onerror=alert(1)>' not in page
    assert 'href="javascript:' not in page
    panels = PAGES.card_parts(ui, tmp_path, recorded=True)
    assert 'tools/#operations' in panels
    assert 'operations-integrations-filter' in panels['tools/#operations'].decode()
    with pytest.raises(ValueError, match='invalid audit snapshot'):
        dashboard.record(tmp_path, opener=lambda *args, **kwargs: io.BytesIO(b'{}'))
    assert not (tmp_path / dashboard.RECORD).exists()
    assert 'このビルドでは監査データを取得していません' in dashboard.panel(ui, tmp_path)


def test_operations_dashboard_browser(tmp_path):
    import io
    import pysaiyanweboo as ui

    sync_api = pytest.importorskip('playwright.sync_api')
    dashboard = PAGES.load_module('operations_dashboard', 'tools/operations_dashboard.py')
    dashboard.record(tmp_path, opener=lambda *args, **kwargs: io.BytesIO(_operations_snapshot()))
    document = dashboard.panel(ui, tmp_path).encode()
    shell = PAGES.render_shell(ui, {'tools/#operations': (document, None)})
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel='chromium')
        except Exception as exc:
            pytest.skip(f'Chromium is not installed: {exc}')
        try:
            for width in (320, 1280):
                for theme in ('light', 'dark'):
                    page = browser.new_page(viewport={'width': width, 'height': 840}, color_scheme=theme)
                    page.route('https://**', lambda route: route.abort())

                    def serve(route):
                        path = urlparse(route.request.url).path
                        if path == '/tools/':
                            route.fulfill(body=shell, content_type='text/html')
                        else:
                            local = SITE / path.lstrip('/')
                            if local.is_file():
                                route.fulfill(path=str(local))
                            else:
                                route.abort()

                    page.route('http://portfolio.test/**', serve)
                    page.goto('http://portfolio.test/tools/#operations')
                    table = page.locator('#operations-integrations')
                    sync_api.expect(table).to_be_visible()
                    sync_api.expect(table.locator('tbody tr:visible')).to_have_count(2)
                    page.locator('#operations-integrations-filter').fill('SSIS')
                    sync_api.expect(table.locator('tbody tr:visible')).to_have_count(1)
                    sync_api.expect(table.locator('tbody tr:visible')).to_contain_text('SSIS')
                    page.locator('label[for="ui-tabs-operations-datasets-2"]').click()
                    sync_api.expect(page.locator('#operations-runs')).to_be_visible()
                    sync_api.expect(page.locator('#operations-run-jobs')).to_contain_text('pytest')
                    sync_api.expect(page.locator('#operations-failure-cases')).to_contain_text('test_sample')
                    sync_api.expect(page.locator('#operations-failure-cases a[href$="/case.xml"]')).to_have_count(1)
                    page.locator('label[for="ui-tabs-operations-datasets-5"]').click()
                    sync_api.expect(page.locator('#operations-dependency-order')).to_be_visible()
                    sync_api.expect(page.locator('#operations-dependency-blocked')).to_contain_text('missing#4')
                    page.locator('label[for="ui-tabs-operations-datasets-6"]').click()
                    sync_api.expect(page.locator('#operations-absent')).to_contain_text('Aoi#5')
                    page.locator('label[for="ui-tabs-operations-datasets-4"]').click()
                    sync_api.expect(page.locator('#operations-queue')).to_contain_text('CI失敗')
                    state = page.locator('[data-ui-draft="Aoi#1:state"]')
                    next_action = page.locator('[data-ui-draft="Aoi#1:next"]')
                    sync_api.expect(state).to_have_value('block')
                    next_action.fill('ブラウザ内の記録')
                    next_action.press('Tab')
                    state.select_option('hold')
                    sync_api.expect(page.locator('#operations-queue-drafts-board [data-ui-export]')).to_be_hidden()   # 💾 of the header saves it
                    save = page.locator('#tools-chrome > .ui-world-side [data-menu="save"]')
                    save.locator(':scope > summary').click()
                    with page.expect_download() as download:
                        save.locator('[data-chrome-io-row]').get_by_role('button', name='🔎 優先確認の記録').click()
                    assert download.value.suggested_filename == 'queue-records.json'
                    page.reload()
                    page.locator('label[for="ui-tabs-operations-datasets-4"]').click()
                    sync_api.expect(next_action).to_have_value('ブラウザ内の記録')
                    sync_api.expect(state).to_have_value('hold')
                    page.locator('label[for="ui-tabs-operations-datasets-7"]').click()
                    sync_api.expect(page.locator('#operations-research-cases')).to_contain_text('unknown')
                    sync_api.expect(page.locator('#operations-development-tasks')).to_contain_text('保存済み監査')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.close()
        finally:
            browser.close()



def test_rich_markdown_text_formats_reuse_markdown_provider():
    import base64
    import markdown as md

    rich = _front()._rich_markdown()
    original = "# 日本語\n\n**文字**\n"
    assert rich.opened_text("a.MD", original) == original
    assert rich.opened_text("a.txt", original) == original
    html_source = "<h1>日本語</h1><p><strong>文字</strong></p><script>bad()</script>"
    result = rich.opened_text("a.htm", html_source)
    assert result == md.html_to_markdown(html_source) and "# 日本語" in result and "bad()" not in result
    csv_source = '名前,値\n"東京,横浜",2\n'
    table = rich.opened_text("a.csv", csv_source)
    data = '{"名前":"日本語","値":2}'
    fenced = rich.opened_text("a.JSON", data)
    assert md.markdown_to_json(fenced) == {"名前": "日本語", "値": 2}
    assert rich.opened_text("a.xml", "<script>text</script>") == md.code_block("<script>text</script>", "xml")
    def read(kind, text):
        return base64.b64decode(rich.saved(kind, text, "2026-12-10T00:00:00Z")["base64"]).decode()
    assert read("txt", original) == original
    assert read("csv", table) == csv_source
    assert json.loads(read("json", fenced)) == json.loads(data)
    for kind, source in (("csv", original), ("json", original)):
        with pytest.raises(ValueError):
            read(kind, source)
    with pytest.raises(ValueError, match="未対応"):
        rich.opened_text("a.exe", original)
    with pytest.raises(ValueError, match="2 MiB"):
        rich.opened_text("a.html", "x" * (2 ** 21 + 1))
, source, re.M | re.S)
    assert len(bodies) == 3
    render = rich._toon_renderer(md, ascii_figure=aa.figure_fence_html,
                                 dragowing_figure=dw.figure_fence_html)
    for body in bodies:
        envelope = codec.loads(body, strict=True)
        name, value = envelope['renderer'], envelope['value']
        expected = (formula(value) if name == 'math' else
                    {'ascii-figure': aa.figure_fence_html, 'dragowing-figure': dw.figure_fence_html}[name](
                        json.dumps(value, ensure_ascii=False)))
        assert render(body) == expected
        assert render(codec.dumps(envelope)) == expected
        edited = md.code_block(codec.dumps(envelope).replace('TOON', '編集'), 'toon')
        assert rich.render_fragment(edited, build_time={}, with_toc=True) == rich.preview(edited)
        # A Shiki language of the same name must not steal a rich fence.
        assert rich.preview(edited, languages=("toon",)) == rich.preview(edited)
    for body in ('renderer: math\nvalue:\n  frac[3]: x,2',
                 'renderer: arbitrary\nvalue: x',
                 'renderer: math\nvalue:\n  unknown: x'):
        with pytest.raises(ValueError):
            render(body)
        # A refused fence in the editor remains visible, escaped source.
        assert 'language-toon' in rich.preview(md.code_block(body, 'toon'))


def test_rich_markdown_contents_do_not_change_what_is_kept(monkeypatch):
    """💾 The kept files are made from the typed Markdown alone: the 目次 and the heading ids are only on the screen."""
    import base64, hashlib, io, zipfile
    monkeypatch.syspath_prepend(str(ROOT / 'vendor'))
    rich = _front()._rich_markdown()
    typed = ('# 目次の確認\n\n## 手順\n\n本文 **太字**\n\n| 項目 | 値 |\n| --- | --- |\n| a | 1 |\n| b | 2 |\n\n# !!!\n\n## 😀\n\n'
             '<div class="ui-card">raw</div>\n\n```json\n{"a": 1}\n```\n')
    # taken from the same call before the 目次 existed (and again after markdown moved to 30f0724f): the Office files by what they contain
    kept = {'markdown': ('目次の確認.md', 'text/markdown;charset=utf-8', '6be5cb45965bf182cb091cfd194bfb41886cac255ab7114f9c35520c47c81f92'),
            'txt': ('目次の確認.txt', 'text/plain;charset=utf-8', '6be5cb45965bf182cb091cfd194bfb41886cac255ab7114f9c35520c47c81f92'),
            'csv': ('目次の確認.csv', 'text/csv;charset=utf-8', '97d862141ab0a70b4a4128b995fe1b03dd3f035e3006dafe8d7f2c0542771d25'),
            'json': ('目次の確認.json', 'application/json;charset=utf-8', '5e36b6560513586ced65eca0e8b025fe88edbcab82ba2cb67a5fcb2d7b202383'),
            'docx': ('目次の確認.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                     '2499f2c31f5e531e3a2a4c10b019878cff6127e17b70aef3011e2f96786741f5'),
            'pptx': ('目次の確認.pptx', 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
                     'd9ae4af6ff4f3da150e2cbae4c77946768832f9af3b92c3adafd67cd179196e5'),
            'xlsx': ('目次の確認.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                     'dd7ef95678a810cd44b8c8d140caa1bea6bbc50e9ab3e39be09bceace57ae7d4')}
    for kind, (name, mime, digest) in kept.items():
        made = rich.saved(kind, typed, '2026-01-02T03:04:05Z')
        data = base64.b64decode(made['base64'])
        if kind in ('docx', 'pptx', 'xlsx'):
            with zipfile.ZipFile(io.BytesIO(data)) as package:
                digest_of = hashlib.sha256()
                for part in sorted(package.namelist()):
                    digest_of.update(part.encode() + b'\0' + hashlib.sha256(package.read(part)).digest())
                assert not any(b'rich-markdown-contents' in package.read(part) for part in package.namelist())
            actual = digest_of.hexdigest()
        else:
            actual = hashlib.sha256(data).hexdigest()
        assert (made['name'], made['type'], actual) == (name, mime, digest), kind
    assert base64.b64decode(rich.saved('markdown', typed, '')['base64']).decode('utf-8') == typed


# ═══ 🔗 portal links ══════════════════════════════════════════════════════════════════════════════════════

EXPECTED_PAGES = {
    "https://myon-bioinformatics.github.io/PySaiyanWeBoo/",
    # Other repositories' Pages (each checked to load on 2026-11-13): usage guides.
    "https://myon-bioinformatics.github.io/markdown/",
    *(f"https://myon-bioinformatics.github.io/{name}/" for name in
      ("Aoi", "NagoyAction", "FluidFullSpeedSimulation", "xprobe", "gh_identity", "yourself", "cli_args", "ascii_artist")),
}

class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])

def test_the_restore_spell_of_both_pages_carries_this_sites_settings_and_nothing_else():
    """📜 ⚙️'s 復活の呪文 is the same on the front page and the 🧰 screen (one scope, one list), so a spell from either is cast on the
    other: 🎨 💻⇄📱 🌐 ⭐ the view, 📍 the pins and every area of the world (each ``data-ui-world="map"`` the screen carries), read
    from what the pages write; the checklists' drafts stay out (their own 📤 JSON)."""
    found = {}
    for name in ("index.html", "tools/index.html"):
        page = (SITE / name).read_text(encoding="utf-8")
        config = re.findall(r'data-spell-config="([^"]+)"', page)
        assert len(config) == 1, name
        found[name] = json.loads(config[0].replace("&quot;", '"'))
    spell, screen = found["index.html"], (SITE / "tools/index.html").read_text(encoding="utf-8")
    assert found["tools/index.html"] == spell and spell["scope"] == "myon-portfolio" and len(set(spell["keys"])) == len(spell["keys"])
    areas = re.findall(r'<section class="ui-world ui-world-map" id="([a-z-]+)" data-ui-world="map"', screen)
    pins = re.findall(r'data-pins="([^"]+)"', screen)
    assert areas and pins and {f"ui-world:{area}" for area in areas} | set(pins) <= set(spell["keys"])
    adventures = re.findall(r'<section class="ui-world ui-world-map" id="([a-z-]+)" data-ui-world="map"[^>]*\sdata-rpg[\s>]', screen)
    assert adventures and {f"ui-world-rpg:{area}" for area in adventures} <= set(spell["keys"])   # 🧙 each adventure too
    assert {"pswb-theme", "pswb-labels", "ui-chrome:tools-chrome", "site:view-mode", "portfolio-world:favorites/1"} <= set(spell["keys"])
    assert not any(key.startswith(("portfolio/chat/", "ui-chat:")) for key in spell["keys"])


def test_portal_exposes_expected_pages():
    parser = LinkParser()
    parser.feed((SITE / "index.html").read_text(encoding="utf-8"))
    assert "tools" in parser.ids
    assert EXPECTED_PAGES <= set(parser.links)
    assert {"./tools/#listen", "./tools/#slide-studio", "./tools/#simulation"} <= set(parser.links)
    assert "./tools/#flow" not in parser.links
    shell = (SITE / "tools/index.html").read_text(encoding="utf-8")
    assert re.search(r'<section\b[^>]*\bid="simulation"[^>]*\bdata-ui-view\b', shell) or re.search(r'<section\b[^>]*\bdata-ui-view\b[^>]*\bid="simulation"', shell)
    assert not re.search(r'<section\b[^>]*\bid="flow"(?:\s|>)', shell)   # 🧰 #panels of the one screen, from the site
    assert "./tools/#browser-tools" not in parser.links                          # 🎵 the music studio took that page's place


def test_readme_lists_every_card_as_the_cards_say():
    """🧰 README's table of the tools is the cards' (``tools_readme``, written by --refresh-lock between its marks): a new card is a new
    row, with what it does, who makes it and its links."""
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    start, end = (readme.index(mark) for mark in PAGES.README_TOOLS)
    assert readme[start + len(PAGES.README_TOOLS[0]):end].strip() == PAGES.tools_readme(), 'run: python scripts/project_pages.py --refresh-lock'
    assert PAGES.tools_readme().count('\n| ') == len(PAGES._front_module().PORTAL) + 1


def test_one_card_places_a_tool_everywhere(monkeypatch):
    """🧰 One card is all a tool needs: the function it names (``make``) makes its #panel and the files it brings, and the screen's
    view, 🚪, 🏠, the board and README's row follow from the card; what it records (``record``) runs with every card's at deploy
    time (``--record``), each best effort; a maker that takes ``output`` is made from that recording when the site is built."""
    import pysaiyanweboo as ui
    page = lambda text: f'<!doctype html><html><head><title>T</title></head><body><main><p>{text}</p></main></body></html>'
    monkeypatch.setitem(vars(PAGES), 'trial_panel', lambda ui: {'tools/#trial': page('🧪'), 'tools/trial/data.json': '{}'})
    monkeypatch.setitem(vars(PAGES), 'trial_record', lambda output: ['🧪 recorded'])
    monkeypatch.setitem(vars(PAGES), 'trial_late', lambda ui, output: page(f'📼 {output}'))
    monkeypatch.setitem(vars(PAGES), 'broken_record', lambda output: 1 / 0)
    monkeypatch.setattr(PAGES, 'record_guide_demos', lambda output: ['🎞 demos'])
    monkeypatch.setattr(PAGES, 'record_tools', lambda output: ['🧰 built'])
    cards = [{'title': '🧪 試し', 'id': 'trial', 'text': '一枚で置かれる。', 'links': [('開く →', './tools/#trial')], 'make': 'trial_panel', 'record': 'trial_record'},
             {'title': '📼 記録から', 'id': 'late', 'text': '記録から作る。', 'links': [('開く →', './tools/#late')], 'make': 'trial_late', 'record': 'broken_record'}]
    monkeypatch.setattr(PAGES._front_module(), 'PORTAL', cards)
    assert PAGES.card_parts(ui) == {'tools/#trial': page('🧪').encode(), 'tools/trial/data.json': b'{}'}       # 🔒 hash-locked
    assert PAGES.card_parts(ui, Path('out'), recorded=True) == {'tools/#late': page('📼 out').encode()}      # 📼 made at build
    assert PAGES.record(Path('out')) == ['🎞 demos', '🧪 recorded', '⏸ broken_record: ZeroDivisionError', '🧰 built']
    assert [place['href'] for place in PAGES.tools_places()] == ['../tools/#trial', '../tools/#late']       # 🚪
    assert '| 🧪 試し | 一枚で置かれる。 | このサイト | — | [開く](https://myon-bioinformatics.github.io/tools/#trial) |' in PAGES.tools_readme()
    cards[0]['from'] = ['CanonicalCore', 'DomainTool']
    assert '| 🧪 試し | 一枚で置かれる。 | このサイト | CanonicalCore · DomainTool | [開く](https://myon-bioinformatics.github.io/tools/#trial) |' in PAGES.tools_readme()
    shell = PAGES.render_shell(ui, {'tools/#trial': (page('🧪').encode(), None)}).decode()
    assert '<section id="trial" data-ui-view data-title="🧪 試し"' in shell and 'href="#trial"' in shell        # 🏠 and its view
    monkeypatch.setitem(vars(PAGES), 'trial_panel', lambda ui: {'tools/#other': page('🧪')})
    with pytest.raises(ValueError, match='one #panel, named as the card'):
        PAGES.card_parts(ui)


def test_the_service_catalog_names_where_the_cards_place_their_tools():
    """🧰 A card is where its tool is (tools/#<id>, a #panel of the screen); services.json, which other repositories read, names the
    same places, and a relative's shortcut (the heatmap's to 🖼️) is no second door."""
    services = json.loads((ROOT / 'services.json').read_text(encoding='utf-8'))['services']['projects']
    assert 'browserTools' not in services['Ironmate']                           # 🎵 no card of its own any more
    assert set(services['Ironmate']) == {'slides'}
    for project, endpoint, card in (('Ironmate', 'slides', 'slide-studio'),):
        assert services[project][endpoint]['url'] == f'https://myon-bioinformatics.github.io/tools/#{card}', (project, endpoint)
        assert any(c['id'] == card and c['links'][0][1] == f'./tools/#{card}' for c in PAGES._front_module().PORTAL), card
    doors = [place['href'] for place in PAGES.tools_places('../../')]
    assert doors.count('../../tools/#slide-studio') == 1


def test_every_active_repository_with_pages_is_one_tap_away():
    """🌐 api/repos.json (has_pages) owns the Pages roots: each project card links its repository's own Pages (🧰 Tools has no
    list of them, and no portfolio copy of a repository's page)."""
    catalog = json.loads((ROOT / "api/repos.json").read_text())
    pages = {repo["name"]: repo["pages"] for repo in catalog["repos"] if repo.get("pages") and not repo.get("archived")}
    assert len(pages) >= 20 and all(url.startswith("https://myon-bioinformatics.github.io/") and url.endswith("/") for url in pages.values())
    page = (SITE / "index.html").read_text(encoding="utf-8")
    assert page.count('class="ui-button project-pages"') == len(pages)                         # one 🌐 on each project card
    assert 'id="guides"' not in page and "tools/projects/" not in page and not (SITE / "tools/projects").exists()
    archived = [repo["name"] for repo in catalog["repos"] if repo.get("archived")]
    assert not any(f"github.io/{name}/" in page for name in archived)                          # archived repositories leave the portal


def test_public_guide_demos_reuse_original_bytes_and_tabs(tmp_path):
    import hashlib
    import pysaiyanweboo as ui
    source = tmp_path / "source"
    (source / "docs").mkdir(parents=True)
    (source / "api").mkdir()
    name, revision = "Example", "a" * 40
    pages = "https://myon-bioinformatics.github.io/Example/"
    (source / "api/repos.json").write_text(json.dumps({"repos": [{"name": name, "pages": pages}]}))
    (source / PAGES.GUIDE_DEMO_SOURCES).write_text(json.dumps(
        {"repository": name, "revision": revision, "published_prefix": "demos/",
         "source_prefix": "docs/evidence/", "count": 2}) + "\n")
    gif = b"GIF89a" + b"\x01\x00\x01\x00\x00\x00\x00"
    spec = {"blocks": [{"type": "tabs", "id": "guide", "tabs": [
        {"label": "🎞 GIF デモ", "blocks": [{"type": "card", "blocks": [
            {"type": "image", "src": "./demos/first.gif", "alt": "First <demo>"},
            {"type": "image", "src": "./demos/second.gif", "alt": "Second"}]}]},
        {"label": "🔬 検証ガイド", "blocks": [{"type": "image", "src": "./demos/ignored.gif"}]}]}]}
    fetched = []
    def fetch(url, limit, mime):
        fetched.append(url)
        assert url.startswith(f"https://raw.githubusercontent.com/myon-bioinformatics/{name}/{revision}/")
        return json.dumps(spec).encode() if mime == "application/json" else gif
    output = tmp_path / "site"
    assert PAGES.record_guide_demos(output, source, fetch=fetch) == ["🎞 Example: 2 original GIFs @ aaaaaaa"]
    rows = PAGES.recorded_guide_demos(output)
    assert len(rows) == 2 and len(fetched) == 3
    assert all(row["sha256"] == hashlib.sha256(gif).hexdigest() for row in rows)
    assert fetched[1].endswith("/docs/evidence/first.gif")
    assert (output / rows[0]["file"]).read_bytes() == gif
    markup = _front().guide_demo_gallery(ui, [{"name": name, "pages": pages}], rows)
    assert 'id="guide-demos"' in markup and markup.count('class="ui-tab-input"') == 2
    assert "First &lt;demo&gt;" in markup and markup.count(f'href="{pages}"') == 2
    assert _front().guide_demo_gallery(ui, [], rows) == ''
    # A bad or escaped source is not published, even if one earlier asset was valid.
    spec["blocks"][0]["tabs"][0]["blocks"][0]["blocks"][1]["src"] = "./demos/../bad.gif"
    assert PAGES.record_guide_demos(output, source, fetch=fetch)[0].startswith("⏸")
    assert PAGES.recorded_guide_demos(output) == []
    spec["blocks"][0]["tabs"][0]["blocks"][0]["blocks"][1]["src"] = "./demos/second.gif"
    PAGES.record_guide_demos(output, source, fetch=fetch)
    (output / rows[0]["file"]).write_bytes(gif[:-1] + b"\x01")
    with pytest.raises(ValueError, match="changed guide demo"):
        PAGES.recorded_guide_demos(output)


def test_transferred_guide_demos_publish_without_network_and_reject_changed_bytes(tmp_path):
    import hashlib
    source, output = tmp_path / "source", tmp_path / "site"
    (source / "docs").mkdir(parents=True)
    (source / "api").mkdir()
    name, revision = "Example", "a" * 40
    (source / "api/repos.json").write_text(json.dumps({"repos": [{"name": name, "pages": "https://example.test/"}]}))
    gif = b"GIF89a" + b"\x01\x00\x01\x00\x00\x00\x00"
    file = source / PAGES.GUIDE_DEMO_DIR / "example/01.gif"
    file.parent.mkdir(parents=True)
    file.write_bytes(gif)
    blob_sha = hashlib.sha1(f'blob {len(gif)}\0'.encode() + gif, usedforsecurity=False).hexdigest()
    entry = {"source": "docs/demo.gif", "label": "Demo", "bytes": len(gif), "blob_sha": blob_sha}
    (source / PAGES.GUIDE_DEMO_SOURCES).write_text(json.dumps(
        {"repository": name, "revision": revision, "count": 1, "stored": [entry]}) + "\n")
    stale = output / PAGES.GUIDE_DEMO_DIR / "example/02.gif"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(gif)
    evidence = output / "docs/evidence/browser.gif"
    evidence.parent.mkdir(parents=True)
    evidence.write_bytes(gif)
    def no_network(*args):
        pytest.fail("transferred original must not be fetched")
    PAGES.record_guide_demos(output, source, fetch=no_network, local_only=True)
    rows = PAGES.recorded_guide_demos(output)
    assert len(rows) == 1 and rows[0]["blob_sha"] == blob_sha
    assert (output / rows[0]["file"]).read_bytes() == gif
    assert not stale.exists() and evidence.read_bytes() == gif
    assert file.read_bytes() == gif
    file.write_bytes(gif[:-1] + b"\x01")
    with pytest.raises(ValueError, match="local guide demo integrity failed"):
        PAGES.record_guide_demos(output, source, fetch=no_network, local_only=True)


def test_public_guide_demo_source_inventory():
    rows = [json.loads(line) for line in (ROOT / PAGES.GUIDE_DEMO_SOURCES).read_text().splitlines()]
    assert len(rows) == 10 and sum(row["count"] for row in rows) == 59
    assert len({row["repository"] for row in rows}) == len(rows)
    assert all(re.fullmatch(r"[0-9a-f]{40}", row["revision"]) for row in rows)
    stored = {f'{row["repository"].lower()}/{i:02d}.gif'
              for row in rows for i, _ in enumerate(row.get("stored", []), 1)}
    assert len(stored) == 8
    assert stored == {p.relative_to(ROOT / PAGES.GUIDE_DEMO_DIR).as_posix()
                      for p in (ROOT / PAGES.GUIDE_DEMO_DIR).rglob("*.gif")}
    published = PAGES.recorded_guide_demos(SITE)
    assert {row["file"].removeprefix(PAGES.GUIDE_DEMO_DIR + "/") for row in published} == stored


def test_front_page_shows_only_the_moving_samples_this_build_recorded(tmp_path):
    """🎥 A card carries its repository's sample only when the deploy recorded it (media/pages/<name>.gif), linked to its Pages."""
    front = _front()
    catalog = json.loads((ROOT / "api/repos.json").read_text())
    with_pages = [repo["name"] for repo in catalog["repos"] if repo.get("pages") and not repo.get("archived")]
    assert "media/pages/" not in (SITE / "index.html").read_text(encoding="utf-8")             # nothing recorded, nothing shown
    page = front.document(ROOT, samples=frozenset({with_pages[0].lower(), "no-such-repository"}))
    assert page.count('class="project-sample"') == 1
    assert f'<a class="project-sample" href="https://myon-bioinformatics.github.io/{with_pages[0]}/"><img src="./media/pages/{with_pages[0].lower()}.gif"' in page
    (tmp_path / "media/pages").mkdir(parents=True)
    (tmp_path / "media/pages" / f"{with_pages[1].lower()}.gif").write_bytes(b"GIF89a")
    assert PAGES.recorded_samples(tmp_path) == {with_pages[1].lower()}
    # 🧭 this portfolio's own card too (--record-samples records every Pages of api/repos.json, this one included)
    assert PAGES.pages_urls(ROOT)["myon-bioinformatics.github.io"] == "https://myon-bioinformatics.github.io/"
    own = front.document(ROOT, samples=frozenset({"myon-bioinformatics.github.io"}))
    assert ('<a class="project-sample" href="https://myon-bioinformatics.github.io/">'
            '<img src="./media/pages/myon-bioinformatics.github.io.gif"') in own
    (tmp_path / "media/pages/myon-bioinformatics.github.io.gif").write_bytes(b"GIF89a")           # the dots stay in the name
    assert "myon-bioinformatics.github.io" in PAGES.recorded_samples(tmp_path)


def test_a_tools_card_shows_its_moving_sample_and_the_picture_opens_the_tool(tmp_path):
    """🎥 A 🧰 Tools card carries its sample only when the deploy recorded it (media/pages/tools/<id>.gif); the picture is a link to
    the card's first page, as on a 🚀 Projects card. Every card has an id, so every card can have one (🧭 the dashboard on another
    repository's Pages too). With its picture, a card keeps its links in words only when it opens several pages of a kind."""
    from html import escape as html_escape
    front = _front()
    ids = [card["id"] for card in front.PORTAL]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"[a-z][a-z0-9-]*", key) for key in ids)
    assert "project-sample" not in front.portal_cards() and "media/pages/tools/" not in (SITE / "index.html").read_text(encoding="utf-8")
    plain = front.portal_cards()
    assert all(f'<a href="{html_escape(href)}">{html_escape(label, quote=False)}</a>' in plain for card in front.PORTAL for label, href in card["links"])
    cards = front.portal_cards(frozenset({"tools/gif", "tools/operations", "tools/maps", "gif", "tools/no-such-tool"}))
    assert cards.count('class="project-sample"') == 3
    assert '<a href="./tools/#gif">' not in cards and '<a href="./tools/#simulation">開く →</a>' in cards        # one page: the picture; no picture: the words
    assert '<a class="project-sample" href="./tools/#maps">' in cards and '<a href="./tools/#maps">' not in cards   # 📍 real coordinates: one page
    worlds = front.portal_cards(frozenset({"tools/worlds"}))                                               # 🪐 walked places: relatives stay side by side
    spaces = PAGES.load_module('world_shell', 'scripts/world_shell.py').SPACES                             # every space of the world, as it names them
    assert {'world', 'school', 'tokyo', 'london', 'paris', 'osaka', 'nagoya'} == set(spaces) and next(iter(spaces)) == 'world'
    places = {name: label for name, (_, label) in spaces.items()} | {'overworld-spot-real-gate': '📷 実空間×仮想'}   # 📷 the camera floor, by its first spot
    assert ('<a class="project-sample" href="./tools/#worlds"><img src="./media/pages/tools/worlds.gif"' in worlds and '<a href="./tools/#worlds">開く →</a>'
            + ''.join(f'<a href="./tools/#{name}">{label} →</a>' for name, label in list(places.items())[1:]) + '</article>' in worlds)
    area = next(card for card in front.PORTAL if card['id'] == 'worlds')                                    # nothing of it is written by hand:
    assert area['text'].endswith(' '.join(label.split(' ')[0] for label in places.values()))               # its emoji are the places'
    names = PAGES._world().WORLD_TEXT.values()                                                              # 🌐 and their names world.py's
    assert all(area['words'][ja] == list(row) for ja, *row in names if ja in {'パラレル東京', '実空間×仮想'})
    assert all(area['words'][name] == [english] * 10 for name, english in (
        ('Quiz School', 'Quiz School'), ('せやかて大阪', 'Seyakate Osaka'), ('世界の尾張', 'World of Owari')))   # proper names: the world's label_en
    said, written = PAGES.tools_words(), re.compile(r'[\u3040-\u30ff\u4e00-\u9fff]')                       # 🚪 no row or heading is left in Japanese
    assert not {name for door in PAGES.front_doors() for name in (*(h.partition(' ')[2] for h in door.get('path', [])), door['label'])
                if written.search(name) and name not in said}
    world_said = said.keys() | {row[0] for row in names}                                                    # 🛗 nor an area or a floor of the lift
    lift_names = {re.sub(r'^\W+ ', '', label) for place in front._tree for label in (place['label'], *(floor['label'] for floor in place['floors']))}
    assert not {name for name in lift_names if written.search(name) and name not in world_said}
    doors = {place['id']: place['label'] for place in PAGES.tools_places()}                                # 🚪 a row each, under the place's own emoji
    assert doors['worlds'] == '🪐 仮想・拡張エリア' and all(doors[name] == label for name, label in list(places.items())[1:])
    assert 'camera' not in doors and './tools/#camera' not in worlds
    assert all(len(card["text"]) <= 70 for card in front.PORTAL)                # 📝 short
    assert all(len(tool["text"]) <= 70 for tool in front.portal_tools())
    assert all(card.get("text_en") for card in front.PORTAL if card["text"])
    assert all(tool.get("text_en") for tool in front.portal_tools() if tool["text"])
    assert 'data-texts=' in plain and '🧩 Sources:' in plain
    holders = [card for card in front.PORTAL if "with" in card]                 # 🗂 a card may hold tools: one card on the shelf, a #panel each
    assert [(card["id"], [tool["id"] for tool in card["with"]]) for card in holders] == [
        ("documents", ["rich-markdown", "html-import", "format-lab"])]
    for card in front.PORTAL:                                                   # 🔗 開く → its own #panel first, then each tool it holds, by name
        own = [("開く →", f"./tools/#{card['id']}")] if "make" in card or "build" in card else []
        held = card.get('with', ())
        entry = [('開く →', f"./tools/#{held[0]['id']}")] if held else []
        assert card['links'][:len(own or entry)] == (own or entry) and (own or entry), card['id']
    tools = front.portal_tools()                                                # 🧰 every tool once, whoever shows it; no card is a tool twice
    assert len({tool["id"] for tool in tools}) == len(tools) == 14 and len(front.PORTAL) == 12
    assert "documents" not in {tool["id"] for tool in tools} and not any("with" in tool for card in holders for tool in card["with"])
    assert set(holders[0]["words"]) >= {"文書生成工房", "リッチMarkdown", "HTML文書取込", "形式変換・検証"} and "テスト結果" in next(card for card in front.PORTAL if card["id"] == "chat")["words"]
    assert holders[0]["from"] == ("markdown", "ascii_artist", "DRAgoWing", "Ironmate", "PySaiyanWeBoo", "myon-bioinformatics")
    rows = {place["id"]: place for place in PAGES.tools_places()}               # 🚪 a held tool is a place under its own name and text
    assert rows["rich-markdown"]["label"] == "📝 リッチMarkdown" and not {"html-import", "format-lab", "documents", "test-report"} & rows.keys()
    assert "テスト結果" in rows["chat"]["text"]
    workshop = front.portal_card_html(holders[0])
    assert "文書生成工房" in workshop and "出どころ:" not in workshop and workshop.count("<a href=") == 1
    assert 'href="./tools/#rich-markdown"' in workshop and "#html-import" not in workshop and "#format-lab" not in workshop
    titles = [card["title"] for card in front.PORTAL]                          # 🏷️ one name each: an emoji, then its words
    assert len(set(titles)) == len(titles) and all(re.fullmatch(r"\S+ \S.*", title) and not title[0].isalnum() for title in titles)
    everything = front.portal_cards(frozenset(f"tools/{key}" for key in ids))
    several = [card for card in front.PORTAL if len(card["links"]) > 1]
    assert everything.count('class="project-sample"') == len(ids) and several
    assert everything.count("<a href=") == sum(len(card["links"]) for card in several)
    assert ('<h3 id="gif">🎞 GIF工房</h3><a class="project-sample" href="./tools/#gif"><img src="./media/pages/tools/gif.gif" '
            'alt="🎥 🎞 GIF工房" loading="lazy" width="240" height="456"></a><p>') in cards
    assert '<a class="project-sample" href="./tools/#operations"><img src="./media/pages/tools/operations.gif"' in cards
    samples = PAGES.tools_samples()                                              # what --record-samples opens: every page of the card, on the site
    assert list(samples) == [f"tools/{key}" for key in ids] and samples["tools/gif"] == (["https://myon-bioinformatics.github.io/tools/#gif"], "🎞 GIF工房")
    assert all(url.startswith("https://myon-bioinformatics.github.io/") for urls, _ in samples.values() for url in urls)
    assert [url.rpartition("#")[2] for url in samples["tools/worlds"][0]] == ["worlds", *list(places)[1:]]   # 🪐 a frame per place
    assert [len(urls) for urls, _ in samples.values()] == [len(card["links"]) for card in front.PORTAL]
    (tmp_path / "media/pages/tools").mkdir(parents=True)
    (tmp_path / "media/pages/tools/gif.gif").write_bytes(b"GIF89a")
    (tmp_path / "media/pages/aoi.gif").write_bytes(b"GIF89a")
    assert PAGES.recorded_samples(tmp_path) == {"tools/gif", "aoi"}
    page = PAGES.render_front(ROOT, PAGES.recorded_samples(tmp_path))["index.html"].decode("utf-8")
    assert page.count('<img src="./media/pages/tools/') == 1 and '<img src="./media/pages/tools/gif.gif"' in page


def test_tool_route_emoji_are_unique_and_round_trip_without_browser():
    import pysaiyanweboo as ui

    front = _front()
    places = PAGES.tools_places('./')
    doors = {door['href']: door for door in PAGES.front_doors()}
    pages = [{'emoji': '🏠', 'href': './index.html#tools'}]
    for place in places:
        emoji = place['label'].partition(' ')[0]
        assert ui.emoji_key(doors[place['href']]['emoji']) == ui.emoji_key(emoji), place
        pages.append({'emoji': emoji, 'href': place['href']})

    # A route is named by one normalized emoji, not a generic external-link icon.
    # Repeated decoration or the same destination elsewhere is not a new route.
    settings = ui.chrome_rows_of(front.rows(ui))['settings']
    marks = [page['emoji'] for page in pages]
    marks += list(front.LINKS)
    marks += [row['label'].partition(' ')[0] for menu in front.LINKS.values() for row in menu['links']]
    marks += [row['label'].partition(' ')[0] for row in settings]
    keys = [ui.emoji_key(mark) for mark in marks]
    assert len(keys) == len(set(keys)), {key: [mark for mark in marks if ui.emoji_key(mark) == key]
                                        for key in keys if keys.count(key) > 1}
    for target in pages[1:]:
        emoji = ui.emoji_key(target['emoji'])
        assert ui.emoji_path(f'🏠 ↔ {emoji}', pages) == [pages[0]['href'], target['href'], pages[0]['href']]
    # Distinct public world areas have distinct normalized marks. The village's
    # panel entry is the 🪐 card; repeated decoration is not another route.
    shell = PAGES.load_module('world_shell', 'scripts/world_shell.py')
    world = PAGES._world()
    assert shell._space_index(shell.SPACE_GROUPS) == shell.SPACES
    assert list(shell.SPACES) == ['world', 'school', 'tokyo', 'london', 'paris', 'osaka', 'nagoya']
    labels_by_href = {place['href']: place['label'] for place in places}
    for route, (spec, label) in shell.SPACES.items():
        if route != 'world':
            assert labels_by_href[f'./tools/#{route}'] == label
        if spec == 'cities':
            assert [ui.emoji_key(mark) for mark, tool in world.EXAMPLES[spec]['tools'].items()
                    if tool.get('floor') == route] == [ui.emoji_key(label.partition(' ')[0])]


def test_flow_lab_links_provider_demos_without_regenerating_them(tmp_path):
    """The FFSS README owns demos; Portfolio retains the lab and every static figure."""
    import pysaiyanweboo as ui
    ffss, dragowing = tmp_path / "ffss", tmp_path / "dragowing"
    ffss.mkdir(); dragowing.mkdir()
    (ffss / "fluidfullspeedsimulation.py").write_text(
        "import sys, pathlib, json\n"
        "HUB_FLOWS = {'gold': {'icon': '🪙', 'unit': 't'}}\n"
        "export_ttl = lambda kind: '<urn:ffss:tank:vault> <urn:ffss:field:volume> 128.0 .\\n'\n"
        "a = sys.argv[1:]\n"
        "if not a: pass                                                # 🏛️ imported by name (the lab's circuits)\n"
        "elif a[0] == 'run': pathlib.Path(a[a.index('--jsonl') + 1]).write_text('{\"id\": \"%s\", \"run\": \"x\"}\\n' % a[1])\n"
        "else: raise AssertionError('unexpected FFSS command: ' + repr(a))\n", encoding="utf-8")
    (dragowing / "dragowing.py").write_text(
        "import sys, pathlib\n"
        "a = sys.argv[1:]\n"
        "assert pathlib.Path(a[a.index('--ffss') + 1]).read_text().count('\\n') == 3   # E30, E31 and E32 records\n"
        "svg = pathlib.Path(a[a.index('--out') + 1]) / 'svg'; svg.mkdir(parents=True)\n"
        "for f in ('F03_losses', 'F09_blood-flow'): (svg / (f + '.svg')).write_text('<svg/>')\n", encoding="utf-8")
    (ffss / "fluidlib").mkdir()
    for name in ("__init__.py", "moniac_engine.py", "fixedq.py", "fluids.py"):
        (ffss / "fluidlib" / name).write_text(f"# {name}\n", encoding="utf-8")
    receipt = PAGES.collect_flow(tmp_path / "site", ffss, dragowing, {"ffss": "a" * 40, "dragowing": "b" * 40})
    assert receipt["presets"] == [{"label": "🏛️ 🪙 gold", "ttl": '<urn:ffss:tank:vault> <urn:ffss:field:volume> 128.0 .\n'
                                   '<urn:ffss:spec> <urn:ffss:field:icon> "🪙" .\n<urn:ffss:spec> <urn:ffss:field:title> "gold" .\n'
                                   '<urn:ffss:spec> <urn:ffss:field:unit> "t" .\n'}]
    python = json.loads((tmp_path / "site/media/flow/python.json").read_text(encoding="utf-8"))
    assert receipt["python"] == sorted(python) == [
        "dragowing.py", "flow_lab.py", "fluidlib/__init__.py", "fluidlib/fixedq.py", "fluidlib/fluids.py", "fluidlib/moniac_engine.py",
    ]
    assert python["fluidlib/moniac_engine.py"] == "# moniac_engine.py\n"
    assert python["flow_lab.py"] == (ROOT / "scripts/flow_lab.py").read_text(encoding="utf-8")   # 🐍 the page runs this file
    assert receipt["schema"] == "flow-lab/4" and "demos" not in receipt
    assert receipt["figures"] == ["F03_losses", "F09_blood-flow"]
    assert sorted(p.name for p in (tmp_path / "site/media/flow").iterdir()) == [
        "F03_losses.svg", "F09_blood-flow.svg", "python.json", "receipt.json"]
    rendered = PAGES.render_flow(ui, tmp_path / "site")
    page = rendered["tools/#simulation"].decode()                                            # 🧰 a #panel, built for tools/
    assert 'id="workbench"' in page and "/flow/rig.mjs" not in page and "knowledge-" not in page   # 🏛️ one lab, no JS file of its own
    assert 'href="https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/' + "a" * 40 + '/README.md"' in page
    assert '#records' not in page and 'records.md' not in page and "⏸" not in page
    config = json.loads(page.partition('data-pylab-config>')[2].partition("</script>")[0])      # 🐍 PySaiyanWeBoo's pylab desk
    assert config["module"] == "flow_lab" and "data-ui-pylab" in page and "bindPylab(root, {pythonRoom, startTask})" in page
    assert config["sources"] == "../media/flow/python.json" and config["pyodide"] == PAGES._chat().RUNTIME["pyodide"]
    assert config["renderer"] == PAGES.FLOW_RENDERER and config["renderer_options"] == PAGES.FLOW_RENDERER_OPTIONS
    # The shared PSWB component owns the controls, not Portfolio's page.
    # Compare its complete markup instead of maintaining another button list or
    # recreating the run/pause/reset lifecycle in the consumer.
    desk = ui.pylab_html(sources=config["sources"], module=config["module"],
                         pyodide=config["pyodide"], renderer=config["renderer"],
                         renderer_options=config["renderer_options"], presets=config["presets"],
                         title="", item_label="🎯 槽", text_label="📜 TTL（定義）",
                         accept=".ttl,text/turtle", interval_ms=config["interval"])
    assert page.count(desk) == 1
    assert "plotly" not in config and "window.Plotly" not in page
    assert [p["label"] for p in config["presets"]] == ["💧 水", "🪙 金", "💴 通貨", "🍜 そうめん", "🧠 概念", "🏛️ 🪙 gold"]
    assert set(rendered) == {"tools/#simulation"}
    assert "4次元ポケットシミュレーション" in page
    assert "物理・🏦 経済・🧠 情報" in page
    assert page.count('loading="lazy" src="../media/flow/') == 2
    for name in receipt["figures"]:
        assert f'src="../media/flow/{name}.svg"' in page
    assert not re.search(r'../media/flow/[^"]+\.gif', page)
    assert "2 図" in page and "FFSS aaaaaaa" in page and "/tree/" + "b" * 40 in page
    staged = shell_panel("simulation")                                                         # 🧰 a #panel of the one screen
    assert "⏸ このビルドでは記録していない" in staged and "media/flow/" not in staged


def test_repository_map_reads_each_lock_and_aois_subtrees(tmp_path):
    """🧠 Edges come from each repository's own vendor.lock.json rows and Aoi's child-heads.json; an unreadable one is ⏸."""
    import pysaiyanweboo as ui
    root = tmp_path / "root"
    (root / "api").mkdir(parents=True)
    (root / "api/repos.json").write_text(json.dumps({"repos": [{"name": n} for n in ("Aoi", "markdown", "xprobe", "Broken")]
                                                     + [{"name": "Old", "archived": True}]}))
    row = lambda repo, dest: {"repository": f"myon-bioinformatics/{repo}", "source": "x.py", "destination": dest}
    files = {("markdown", "vendor.lock.json"): {"files": [row("xprobe", "vendor/xprobe.py"), row("xprobe", "vendor/xprobe-LICENSE"),
                                                          row("markdown", "vendor/self.py")]},
             ("Aoi", "vendor.lock.json"): {"files": [row("markdown", "vendor/markdown.py")]},
             ("Aoi", "child-heads.json"): {"heads": {"myon-bioinformatics/QueRyu": {"optional": {"subtree_prefix": "queryu"}}}}}
    def head(repository):
        if repository.endswith("Broken"):
            raise OSError("unreachable")
        return "c" * 40
    raw = lambda repository, commit, path: (json.dumps(files[(repository.split("/")[1], path)]).encode()
                                            if (repository.split("/")[1], path) in files else None)
    lines = PAGES.record_map(tmp_path / "site", root, head=head, raw=raw, operations=False)
    assert lines == ["🧠 3 repositories · 3 edges · 4 files", "⏸ Broken: OSError", "⏸ concept view: FileNotFoundError"]
    graph = json.loads((tmp_path / "site/media/map/graph.json").read_text())
    assert [(e["from"], e["to"], e["kind"], len(e["files"])) for e in graph["edges"]] == [
        ("Aoi", "QueRyu", "subtree", 1), ("markdown", "Aoi", "vendor", 1), ("xprobe", "markdown", "vendor", 2)]   # no self-edge
    assert graph["schema"] == "repo-map/2"
    assert graph["unavailable"] == [{"repository": "Broken", "reason": "OSError"}]
    assert graph["concept_status"] == "unavailable"
    assert not (tmp_path / "site/media/map/map.svg").exists()
    assert len(graph["observations"]) == 4
    assert all(row["record_commit"] == "c" * 40 for row in graph["observations"])
    source = PAGES.map_concept_input(graph)
    assert len(source["edges"]) == 4 and all("observation" in edge for edge in source["edges"])
    assert any(node["id"] == "repo:myon-bioinformatics/Broken" for node in source["nodes"])
    assert not any("Broken" in edge["source"] or "Broken" in edge["target"] for edge in source["edges"])
    page = PAGES.render_map(ui, tmp_path / "site")["tools/#repo-map"].decode()
    assert 'src="../media/map/map.svg"' not in page and "📥 xprobe" in page and "⏸" in page
    assert "⏸" in shell_panel("repo-map")                                                # nothing recorded in the staged site


def test_gif_workshop_page_keeps_images_in_the_browser():
    tool = shell_panel("gif")                                                                     # 🧰 the #gif panel of the one screen
    assert 'id="gif-files"' in tool and 'accept="image/*"' in tool and "function bindMaker" in tool   # PySaiyanWeBoo's gif_maker_document
    import pysaiyanweboo as ui
    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    chrome = page.partition('<script type="module">' + ui.component_parts('chrome', {'tools': PAGES.chat_tool()})['js'][:64])[2]    # 🧰 the chrome's module (💬 its chat's first), then 🚪 the door's
    assert "bindChrome();" in chrome and "bindDoor()" in chrome and "fetch(" not in tool and "XMLHttpRequest" not in tool   # nothing is sent
    assert "localStorage" not in tool                                                             # the tool keeps nothing: no image, no setting
    assert sorted(set(re.findall(r"save\(\{(\w+)", chrome))) == ["fav", "lang"]                     # the chrome keeps ⭐ and 🌐 only


def test_catalog_pages_come_from_has_pages():
    spec = importlib.util.spec_from_file_location("repos_catalog_pages", ROOT / "scripts" / "repos_catalog.py")
    catalog = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(catalog)
    owner = "myon-bioinformatics"
    assert catalog.pages_url(owner, {"name": "Aoi", "has_pages": True}) == "https://myon-bioinformatics.github.io/Aoi/"
    assert catalog.pages_url(owner, {"name": "myon-bioinformatics.github.io", "has_pages": True}) == "https://myon-bioinformatics.github.io/"
    assert catalog.pages_url(owner, {"name": "Aoi", "has_pages": False}) is None


def test_portal_pages_stay_under_owned_pages_host():
    for url in EXPECTED_PAGES:
        parsed = urlparse(url)
        assert parsed.scheme == "https"
        assert parsed.netloc == "myon-bioinformatics.github.io"
        assert parsed.path.startswith("/")


def test_ironmate_metadata_lives_with_the_portfolio():
    import json
    metadata = json.loads((ROOT / "project-ironmate.json").read_text())
    assert metadata["schema"] == "project-metadata/1"
    assert metadata["repository"] == "https://github.com/myon-bioinformatics/Ironmate"
    parser = LinkParser()
    page = (SITE / "index.html").read_text()
    tools = page[page.index('<section id="tools"'):]
    parser.feed(tools[:tools.index("</section>")])          # the 🧰 Tools cards; the project list links every repository
    assert parser.links and metadata["repository"] not in parser.links
    # The former repository fallback is removed; metadata remains machine-readable.
    assert "./project-ironmate.json" not in parser.links
    assert (ROOT / "project-ironmate.json").is_file()
    assert not any("/Ironmate/mcp-stub.html" in url for url in parser.links)


def test_ironmate_pptx_status_is_prototype_not_product_ready():
    import json

    metadata = json.loads((ROOT / "project-ironmate.json").read_text(encoding="utf-8"))
    assert metadata["status"] == "prototype_implemented"
    assert metadata["pptx"]["status"] == "prototype"
    conversion = metadata["pptx"]["markdown_to_pptx"]
    editing = metadata["pptx"]["existing_pptx_editing"]
    assert conversion["cli"] == "ironmate.py"
    assert conversion["args"] == ["pipeline"]
    assert conversion["input_modes"] == ["Markdown file", "inline --text", "stdin -"]
    assert "preinstalled Marp CLI" in conversion["requires"]
    assert "Marp-generated slides may not have editable text" in conversion["limitations"]
    assert editing["cli"] == "ironmate.py"
    assert editing["args"] == ["replace"]
    assert "text replacement within each text run" in editing["supported"]
    assert "explicit solid RGB slide background" in editing["supported"]
    assert "theme/inherited text colors and slide backgrounds" in editing["unsupported"]
    assert "arrow attributes and advanced formatting" in editing["unsupported"]

    html = (SITE / "index.html").read_text(encoding="utf-8")
    card_start = html.index('<h3 id="slide-studio">📽️ 画像・スライド工房</h3>')
    card = html[card_start:html.index("</article>", card_start)]
    assert "PPTX対応は計画段階" not in card
    assert "ヒートマップのシーン JSON" in card and "PPTX" in card
    assert "Open Repository" not in card
    assert "tools/#slide-studio" in card


def test_tool_cards_are_named_for_what_they_do_not_for_a_repository():
    """Every source names a real repository; grouped cards keep provenance off the shelf."""
    front = _front()
    names = {repo['name'].lower() for repo in json.loads((ROOT / 'api/repos.json').read_text(encoding='utf-8'))['repos']}
    page = (SITE / "index.html").read_text(encoding="utf-8")
    for card in front.PORTAL:
        assert card['title'].lower() not in names and card['id'].lower() not in names, card['title']
        providers = tuple(dict.fromkeys(
            name for item in (card, *card.get('with', ())) for name in item.get('from', ())
        ))
        for name in providers:
            assert name.lower() in names, name
        start = page.index(f'<h3 id="{card["id"]}">')
        markup = page[start:page.index("</article>", start)]
        if card.get('with'):
            assert 'class="portal-from"' not in markup, card['title']
        elif providers:
            assert '🧩 出どころ: ' + ' · '.join(providers) in markup, card['title']
        links = card['links'] if isinstance(card['links'], list) else []
        assert not any(f'/tools/{name}/' in href.lower() for _, href in links for name in names), card['title']


# 🧰 This site's own panels (render_pages: PySaiyanWeBoo's tool documents, 🌍 the world, …) and the other repositories' tools are panels of the screen.
def shell_frame(name: str) -> str:
    """🖼️ The document the one screen's framed ``#name`` panel runs (its ``<iframe srcdoc>``), None for a joined one."""
    from html import unescape
    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    found = re.search(rf'<section id="{name}"[^>]*\bdata-ui-view[^>]*><template><iframe[^>]*\bsrcdoc="([^"]*)"', page, re.S)
    return unescape(found[1]) if found else None                         # None: a joined panel


def shell_panel(name: str) -> str:
    """🧰 The markup of the one screen's ``#name`` panel (inert in its <template> until it is opened)."""
    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    return re.search(rf'<section id="{name}"[^>]*\bdata-ui-view[^>]*><template>(.*?)</template></section>', page, re.S)[1]


def test_tools_built_from_other_repositories_never_404():
    """🧰 Every tool a card builds from another repository is a #panel of the one screen, never a page of its own: framed when it
    carries its own CSP (an app that owns its document), else joined; without a recording (tests, a failed clone) a ⏸ joined panel.
    A failed rebuild keeps what was there."""
    for card in (card for card in PAGES._front_module().portal_tools() if 'build' in card):   # 🧰 a tool that says how another repository builds it
        name, repository = card['id'], card['build']['repository']
        assert not (SITE / f'tools/{name}/index.html').exists(), name
        if name in MADE:                                      # built from a pinned checkout: no ⏸
            html = shell_frame(name) or shell_panel(name)     # 🖼️ framed when it carries its own CSP
            assert '⏸' not in html and 'data-testid="portfolio-back"' not in html and 'class="ui-door-foot"' not in html, name   # the screen's chrome only
            assert (shell_frame(name) is not None) == ('Content-Security-Policy' in html), name
            continue
        html = shell_panel(name)
        assert '⏸' in html and f'https://github.com/{repository}' in html, name
    front = LinkParser()
    front.feed((SITE / "index.html").read_text(encoding="utf-8"))
    assert "./tools/#heatmap" in front.links                                         # 🌡️ the 🧰 Tools card opens it (a #panel)
    with tempfile.TemporaryDirectory() as tmp:
        kept = Path(tmp) / 'tools/slide-studio/index.html'
        kept.parent.mkdir(parents=True)
        kept.write_text('kept', encoding='utf-8')
        receipt = PAGES.collect_tools(Path(tmp), {'myon-bioinformatics/Ironmate': Path(tmp) / 'no-checkout'}, {'myon-bioinformatics/Ironmate': '0' * 40})
        assert receipt['made'] == [] and 'slide-studio' in receipt['failed'] and kept.read_text(encoding='utf-8') == 'kept'


def test_ironmate_publication_places_the_editor_alone_with_its_brand_assets(tmp_path):
    provider, mapped = tmp_path / "provider", tmp_path / "mapped"
    (provider / "tools").mkdir(parents=True)
    (provider / "brand").mkdir()
    (provider / "index.html").write_text('<script src="studio.js"></script><a href="tools/">tools</a>')
    (provider / "studio.js").write_text("shared")
    (provider / "slides").mkdir()                                            # 🧰 a second address of the editor, which no card names
    (provider / "slides/index.html").write_text('<script src="../studio.js"></script>')
    (provider / "tools/index.html").write_text(
        '<header><a class="brand" href="../"><img src="../brand/heatmap.svg" /> IRONMATE</a>'
        '<nav><a href="../">Image Studio ↗</a> <a href="../slides/">Slides</a> <a href="#brand">ロゴ素材</a></nav></header>'
        '<a href="#digest">画像一覧</a\n><a href="#composition">音楽工房</a>'
        '<p id="message" role="status" aria-live="polite"></p>'
        '<section id="digest"><input id="images"><div id="image-list"></div></section>'
        '<section id="composition">作曲する</section>'
        '<table><tr><td>画像一覧・比較</td><td><a href="#digest">一覧作成</a></td><td>image_digest.py</td></tr>'
        '<tr><td>PPTX</td></tr></table>'
        '<section id="brand"><a href="../brand/heatmap.svg" download>Logo</a></section>', encoding="utf-8"
    )
    (provider / "brand/heatmap.svg").write_text("<svg/>")
    (provider / "brand/manifest.webmanifest").write_text('{"shortcuts":[{"url":"../"}]}')
    routes = {"": "tools/slide-studio/"}                                     # 🧰 one card: the editor. The build's tools/ is no card
    assert PAGES.tool_builds()[("myon-bioinformatics/Ironmate", ("portfolio:slide-studio",))] == {"": "slide-studio"}
    assert PAGES.place_built(provider, routes, mapped) == set()
    studio = mapped / "tools/slide-studio/index.html"
    assert 'href="./"' in studio.read_text() and 'src="studio.js"' in studio.read_text()     # a link to tools/ leads to the card's page
    assert not (mapped / "tools/image-studio").exists() and not (mapped / "tools/browser-tools").exists()
    assert sorted(p.relative_to(mapped).as_posix() for p in mapped.rglob("*.html")) == [     # the card's page only
        "tools/slide-studio/index.html"]
    assert (studio.parent / "brand/heatmap.svg").read_text() == "<svg/>"
    assert json.loads((studio.parent / "brand/manifest.webmanifest").read_text()) == {
        "shortcuts": [{"url": "../"}], "scope": "../../",
    }
    import html
    import pysaiyanweboo as ui
    panels = {
        "tools/slide-studio/index.html": (studio.read_bytes(), "myon-bioinformatics/Ironmate"),
        "tools/heatmap/index.html": (b'<a href="https://myon-bioinformatics.github.io/tools/#image-studio">heat</a>', None),
    }
    rendered = html.unescape(PAGES.render_shell(ui, panels).decode())
    assert 'id="browser-tools"' not in rendered and all(marker not in rendered for marker in ('id="digest"', '#digest', '画像一覧'))
    assert "tools/#image-studio" not in rendered and "data-slide-handoff" not in rendered
    assert 'href="#slide-studio">heat' in rendered
    out = tmp_path / "site"                                              # 🧩 a build with the editor alone is the whole card
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    office = checkout / "ironlib"
    office.mkdir()
    (office / "slide_shell.json").write_text('{"ppt/presentation.xml":"office shell"}', encoding="utf-8")
    (office / "studio_model.cjs").write_text("/* current Office model */", encoding="utf-8")
    receipt = PAGES.collect_tools(out, {"myon-bioinformatics/Ironmate": checkout}, {"myon-bioinformatics/Ironmate": "0" * 40})
    assert receipt["made"] == ["slide-studio"] and receipt["failed"] == {}
    package = out / "tools/slide-studio"
    document = (package / "index.html").read_text(encoding="utf-8")
    assert '<title>画像・スライド工房</title>' in document and 'office shell' in document
    assert 'id="workbench-presets"' in document and 'id="pixel-editor"' in document
    assert 'brand/' not in document
    assert {p.name for p in package.iterdir()} == {"index.html", "model.js", "studio.js", "style.css"}
    assert (package / "model.js").read_bytes() == (office / "studio_model.cjs").read_bytes()
    script = (package / "studio.js").read_text(encoding="utf-8")
    assert script.count("function pixelGridRGBA(") == 1
    assert "const C = WorkbenchPixelGrid;" in script
    assert "const C = IronmateTools;" not in script
    assert "data.data.set(C.rgba(grid));" in script


def test_the_screen_carries_the_site_chrome_once_and_every_door_is_a_panel():
    """🧰 PySaiyanWeBoo's add_site_chrome told what the site is (tools_site) on the screen: the board with the clock, 🏠, ⭐ ⚙️ and ☰ ⋯
    for its own (☰ lists nothing of other pages); and 🚪 PySaiyanWeBoo's Door-to-Door with 🏠 and every 🧰 Tools link, each a #panel of it.
    Its panels' own headers (🌍) are theirs: the site's parts come once."""
    import html
    import re
    import pysaiyanweboo as ui
    chrome = ui.component_parts('chrome', {'tools': PAGES.chat_tool()})['js']   # 💬 the chat's script first; 🌐 a page keeps, of the body's words, only those it holds
    module = (re.compile(re.escape('<script type="module">' + chrome[:chrome.index('CHROME_TEXT=')]) + '.*?' + re.escape(chrome[-64:] + '</script><div class="ui-door-foot"><div class="ui-door ui-door-compact" id="door" data-ui-door '), re.S),
              '</span></p></div><script type="module">' + ui.js_source('door.js') + '</script>' + ui.module_script(PAGES._SKIP_JS) + '<script type="application/json" id="chat-config">')   # ⌨️ the site's skip link follows it, then 💬 what answers in the header's chat
    assert 'addEventListener("pageshow",fill)' in module[1]                                   # PySaiyanWeBoo's door.js alone
    cards = [html.escape(card['title']) for card in PAGES.load_module('front_page', 'scripts/front_page.py').PORTAL]
    published_html = []
    for directory, subdirs, files in walk(SITE):
        subdirs[:] = [name for name in subdirs if name != 'media']
        published_html.extend((Path(directory) / name).relative_to(SITE).as_posix()
                              for name in subdirs + files if fnmatch(name, '*.html'))
    assert sorted(published_html) == ['index.html', PAGES.SHELL_PAGE]   # 🧰 two pages
    for name in (PAGES.SHELL_PAGE,):
        page = full = (SITE / name).read_text(encoding='utf-8')
        first = page.index('data-ui-view', page.index('<section id="home"') + 32)   # 🧰 the screen's own chrome, not what its panels hold
        page = page[:page.rindex('<section id="', 0, first)] + page[page.index('<script type="module">/* PSWB views:'):]   # up to the screen's own script
        prefix = '../' * name.count('/')
        body = re.search(r'<body[^>]*>', page)
        assert '<div class="ui-board"' in page and page.count('<div class="ui-door-foot">') == 1, name   # 📟 🚪
        lang = 'ja' if '<html lang="ja"' in page else 'en'                          # 🌐 the chrome starts in the page's own language
        assert page[body.end():].startswith(f'<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome lang="{lang}" data-words="'), name
        assert all(card['words'].keys() <= set(json.loads(html.unescape(re.search(r'data-words="([^"]*)"', page)[1]))) for card in PAGES._front_module().PORTAL if 'words' in card), name
        assert page.count('<div class="ui-chrome') == 1 and '<span class="ui-board-clock" data-clock>--:--:--</span>' in page, name
        assert len(module[0].findall(page)) == 1 and page.count(module[1]) == 1 and page.count('<div class="ui-door-foot">') == 1, name
        foot = re.search(r'<p class="ui-door-extras"><a href="https://twitter\.com/myonitbusiness"[^>]* target="_blank" rel="noopener noreferrer">🐦</a>'
                         r'<span class="ui-door-size"[^>]*>📦 (\d+) KB</span></p></div>', page)
        assert foot and abs(int(foot[1]) - len(full.encode('utf-8')) / 1024) <= 1, name                     # 🐦 X and 📦 this page's own size
        assert f'<a class="ui-world-home" href="{prefix}index.html#tools"' in page, name
        chrome = page[body.end():page.index('<div class="ui-world-side">', body.end())]          # the board and the header's tools; ☰ follows
        assert '<img' not in chrome and 'lab-execution-link' not in chrome, name   # 🔌 the lab's logo and links go to the lab's own <header>
        assert page.count('<button type="button" class="ui-gaze"') == 1 and '</div><button type="button" class="ui-gaze"' in chrome, name   # 🫧 after the board
        items = re.findall(r'<span class="ui-board-item"[^>]*>(.*?)</span>', chrome)
        half = len(items) // 2
        assert 1 <= half <= 12 and items[:half] == items[half:], name         # the board says its items (up to 12) twice (the loop)
        about = [item for item in items[:half] if item not in cards]          # 📝 what this page is: its description, a sentence per item
        assert 1 <= len(about) <= 3 and items[:half] == about + cards[:12 - len(about)], name
        assert '<ul class="ui-world-rows ui-world-spots"></ul>' in page and 'data-fav' not in page, name   # ☰ this page's own: the script lists it
        assert page.count('data-scroll="top"') == page.count('data-scroll="bottom"') == 1, name            # ⋯ 🔝 🔚
        rows = [(place['href'], place['id']) for place in PAGES.tools_places(prefix)]                      # 🚪 every tool
        assert len(rows) == len({fav for _, fav in rows}) >= len(cards), name
        for href, fav in rows:
            path = urlparse(href).path
            target = (SITE / name).parent / path
            assert (target / 'index.html' if path.endswith('/') else target).resolve().is_file(), (name, href)
        doors = re.findall(r'<option value="([^"]+)"( selected disabled)?>([^<]+)</option>', page[page.index('<div class="ui-door-foot">'):page.index(module[1])])
        front = [prefix + door['href'][2:] if door['href'].startswith('./') else door['href'] for door in PAGES.front_doors()]
        assert doors[0] == (f'{prefix}index.html#tools', '', '🏠 Tools') and [href for href, _, _ in doors[1:]] == front, name   # 🚪 = 🏠 + every page one step from the front page
        assert {href for href, _ in rows} <= set(front) and not any(mark for _, mark, _ in doors), name   # 🧰 each #panel is a door; the screen marks the open one
        foot = page[page.index('<div class="ui-door-foot">'):page.index(module[1])]                  # 🧭 named by the headings above its link
        assert '<optgroup label="🧰 Tools">' in foot and f'<option value="{prefix}tools/#tokyo">🪐 仮想・拡張エリア › 🗼 パラレル東京</option>' in foot, name
        assert '<optgroup label="🚀 Projects">' in foot and '<option value="https://myon-bioinformatics.github.io/Aoi/">Aoi › 🌐 Pages</option>' in foot, name
        assert {urlparse(href).fragment for href, _ in rows if href.startswith('../tools/#')} <= {*re.findall(r'<section id="([^"]+)"[^>]*\bdata-ui-view', full),
                                                                                                *' '.join(re.findall(r'\bdata-routes="([^"]*)"', full)).split(), *PageParser.of(full).ids}, name
        assert len({place['label'].split(' ')[0] for place in PAGES.tools_places(prefix)}) == len(rows), name   # one emoji, one panel (a project's links share theirs)
    screen = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')                  # 🔗 an emoji a page adds for its own use: the front page's
    assert '>🔗</summary>' in (SITE / 'index.html').read_text(encoding='utf-8') and '>🔗</summary>' not in screen
    assert 'aria-label="パラレル都市"' not in screen                                 # 🧰 the screen adds none: 🚪 lists every place


def test_html_import_keeps_its_own_csp_in_its_frame():
    html = shell_frame('html-import')                                                     # 🖼️ framed: its CSP is its own, the screen's chrome is outside it
    assert re.search(r"script-src 'self'; style-src 'self' 'unsafe-inline';", html), re.findall(r'script-src[^;]*;', html)
    assert "'sha256-" not in html and "'unsafe-inline'; img-src" in html and "connect-src 'none'" in html
    assert html.index('<base href="./html-import/">') < html.index('Content-Security-Policy')   # 🖼️ the frame's base and #link fix come before it
    assert html.count('<script') == 2 and '<script type="module" src="/tools/html-import/extract.mjs"></script>' in html


def test_door_to_door_in_chromium_with_a_gif():
    """🚪 PySaiyanWeBoo's Door-to-Door on the tool pages, in Chromium: only its pull-down is drawn, in a 56px row at the window's foot;
    it shows the page you are on, goes where you choose (a place under two headings too: 🪐 仮想・拡張エリア › 🏫 Quiz School), follows the
    browser's own way back and 🛗 the world's lift (one list: area › floor), and 🏠 leads to the cards. 📱 On a narrow window the
    heading before a name is its emoji (🪐 › 🏫 Quiz School) and 📦 leaves its room, so the closed row shows every tool and area whole.
    🌐 The lift's rows and 🚪 read in the language, and the row stays. Nothing is kept. On every
    view the header and the foot are the home view's (a joined tool's styles do not reach them).
    Frames go to test-results/door-to-door/door-to-door-pulldown-<UTC>.gif."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    from btk import serve_static

    shown = "() => document.querySelector('.ui-door-foot [data-door-select]').selectedOptions[0].textContent"
    rows = "() => [...document.querySelectorAll('.ui-chrome .ui-world-spots a')].map(a => [a.textContent, a.getAttribute('href')])"
    reached = ("s => { const n = document.querySelector(s), r = n.getBoundingClientRect(), top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);"
               " return n === top || n.contains(top) }")
    frame = ("() => ['.ui-chrome', '.ui-chrome summary', '.ui-chrome button', '.ui-door-foot', '.ui-door-foot label', '.ui-door-foot select', '.ui-door-foot a'].map(s => {"
             " const n = document.querySelector(s), r = n.getBoundingClientRect(), c = getComputedStyle(n);"       # its box and what a stray rule would change
             " return [s, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), c.fontSize, c.fontFamily, c.lineHeight, c.margin, c.padding, c.color, c.display] })")
    lift = '[data-world-space]:not([hidden]) .ui-world-goto'
    whole = ("() => { const s = document.querySelector('.ui-door-foot [data-door-select]'), c = document.createElement('canvas').getContext('2d'), k = getComputedStyle(s);"
             " c.font = k.font; const room = s.clientWidth - parseFloat(k.paddingLeft) - parseFloat(k.paddingRight) - 20, rows = [...s.querySelector('optgroup[label^=🧰]').children].map(o => o.textContent);"   # 🧰 Tools: the views
             " return {rows, cut: rows.filter(t => c.measureText(t).width > room), size: !!document.querySelector('.ui-door-size').offsetParent} }")
    speak = "code => { const s = document.querySelector('.ui-chrome select[data-lang]'); s.value = code; s.dispatchEvent(new Event('change', {bubbles: true})) }"
    with serve_static(SITE) as origin:
        base, errors = f'{origin}/', []
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                for width, height in ((392, 848), (1280, 800)):                   # a phone and a desktop: one row at the window's foot
                    page = browser.new_page(viewport={'width': width, 'height': height})
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(base + 'tools/#maps')
                    page.wait_for_selector('#door[data-door_ready]')
                    foot, select = page.locator('.ui-door-foot').bounding_box(), page.locator('.ui-door-foot [data-door-select]')
                    assert (foot['x'], foot['width'], round(foot['y'] + foot['height'])) == (0, width, height) and foot['height'] <= 64, foot
                    assert select.bounding_box()['height'] == 40 and page.evaluate(shown) == '📍 地図URL・座標ピン留め'
                    visible = page.evaluate("[...document.querySelectorAll('.ui-door-foot .ui-door *')].filter(e => e.offsetParent && e.tagName !== 'OPTION' && e.getBoundingClientRect().width > 1).map(e => e.tagName)")
                    assert visible == ['LABEL', 'SPAN', 'SELECT'], visible                 # 🚪 and the pull-down (compact): no panel
                    assert page.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth') == 0
                    assert page.evaluate(rows)[:2] == [['📍📍 地図URL・座標ピン留め', '#maps'], ['地点', '#maps-part-1']]   # ☰ the open tool, then its sections
                    names = page.evaluate(whole)
                    assert names['size'] and not names['cut'], names   # and every tool's and area's name is whole in the closed row
                    assert ('🪐 › 🗼 パラレル東京' in names['rows']) == (width <= 600) and ('🪐 仮想・拡張エリア › 🗼 パラレル東京' in names['rows']) == (width > 600)
                    page.goto(base + 'tools/#gif')                                # a tool shorter than the window: the foot stays at the window's foot,
                    page.wait_for_function(shown + " === '🎞 GIF工房'")
                    foot = page.locator('.ui-door-foot').bounding_box()
                    assert round(foot['y'] + foot['height']) == height and page.evaluate(rows) == [['📍🎞 GIF工房', '#gif']], foot
                    assert page.evaluate(reached, '.ui-chrome [data-menu="spots"] > summary')   # off ☰ (at a desktop's side)
                    page.goto(base + 'tools/#worlds')                             # 🪐 the world's own sheet does not hide ☰'s rows
                    page.wait_for_function(shown + " === '🪐 仮想・拡張エリア'")
                    page.click('.ui-chrome [data-menu="spots"] > summary')
                    assert page.evaluate(rows)[0] == ['📍🪐 仮想・拡張エリア', '#worlds'] and page.locator('.ui-chrome .ui-world-spots a').first.bounding_box()['height'] > 0
                    if width == 392:                                              # 🧱 every view under the same header and foot: a tool's own styles stay its own
                        page.goto(base + 'tools/#home')
                        page.wait_for_function(shown + " === '🏠 Tools'")
                        names = page.evaluate("[...document.querySelectorAll('section[data-ui-view]')].map(view => view.id).filter(name => name !== 'home')")
                        home = page.evaluate(frame)
                        for name in names:
                            page.evaluate("name => uiViews.show(document.getElementById(name))", name)
                            page.wait_for_function("name => !document.getElementById(name).hidden && uiViews.current === name", arg=name)
                            page.evaluate('scrollTo(0, 0)')
                            assert page.evaluate(frame) == home, name
                    page.close()
                page = browser.new_page(viewport={'width': 560, 'height': 480})
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base + 'tools/#gif')
                page.wait_for_selector('#door[data-door_ready]')
                cam = ui.GifCamera(page)
                page.wait_for_function(shown + " === '🎞 GIF工房'")             # 🧰 the screen's panel: the pull-down shows where you are
                cam.hold(900)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🪄 4次元ポケットシミュレーション')
                page.wait_for_url(base + 'tools/#simulation')
                page.wait_for_function(shown + " === '🪄 4次元ポケットシミュレーション'")
                assert page.evaluate(rows)[:2] == [['📍🪄 4次元ポケットシミュレーション', '#simulation'], ['🏛️ モニアック式の実験台', '#flow-heading']]   # the chrome's ☰ is the open tool's own
                page.click('.ui-chrome [data-menu="spots"] > summary')
                cam.hold(900)
                page.click('.ui-chrome [data-menu="spots"] > summary')
                assert not page.evaluate("[...document.querySelectorAll('.ui-chrome .ui-world-spots a')].some(a => a.pathname !== location.pathname)")
                cam.hold(900)
                page.go_back()                                                    # ← the browser's own way back: the pull-down follows
                page.wait_for_url(base + 'tools/#gif')
                page.wait_for_function(shown + " === '🎞 GIF工房'")
                cam.hold(700)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🪄 4次元ポケットシミュレーション')       # the same door again still opens
                page.wait_for_url(base + 'tools/#simulation')
                page.wait_for_function(shown + " === '🪄 4次元ポケットシミュレーション'")
                cam.hold(600)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🪐 › 🏫 Quiz School')   # a place two headings down (a narrow window)
                page.wait_for_url(base + 'tools/#school')
                page.wait_for_function(shown + " === '🪐 › 🏫 Quiz School'")
                page.locator('#school-map .ui-world-pick-grid [data-emoji]').first.click()
                page.locator(lift).scroll_into_view_if_needed()
                assert page.locator(lift).evaluate('lift => lift.selectedOptions[0].textContent') == '🏫 Quiz School › 教室'
                cam.hold(900)
                page.locator(lift).select_option(label='🌍 村 › 🌲 森')            # 🛗 one list: another area's floor
                page.wait_for_url(base + 'tools/#world')
                page.wait_for_function(shown + " === '🪐 仮想・拡張エリア'")       # 🌍 the village is the card's own row
                page.locator(lift).scroll_into_view_if_needed()
                assert page.locator(lift).evaluate('lift => lift.selectedOptions[0].textContent') == '🌍 村 › 🌲 森'
                cam.hold(900)
                page.locator(lift).select_option(label='🗼 パラレル東京')          # 🛗 an area: 🚪 follows
                page.wait_for_function(shown + " === '🪐 › 🗼 パラレル東京'")
                page.locator(lift).scroll_into_view_if_needed()
                cam.hold(900)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🏠 Tools')
                page.wait_for_url(base + 'index.html#tools')
                cam.hold(700)
                assert page.evaluate("[Object.keys(localStorage).filter(k => !k.startsWith('ui-world-rpg:')), sessionStorage.length]") == [[], 0]   # the door keeps nothing (🧙 the worlds walked through keep their adventure)
                gif = ui.encode_gif(cam.shots, width=392)
                page = browser.new_page(viewport={'width': 392, 'height': 848})   # 🌐 in another language (🌐 keeps the choice, so apart from the above):
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base + 'tools/#school')
                page.wait_for_function(shown + " === '🪐 › 🏫 Quiz School'")
                page.locator('#school-map .ui-world-pick-grid [data-emoji]').first.click()
                page.evaluate(speak, 'en')                                        # the lift's rows read name by name, and 🚪 keeps its row
                page.wait_for_function(f"document.querySelector('{lift}').selectedOptions[0].textContent === '🏫 Quiz School › Classroom'")
                assert page.evaluate(shown) == '🪐 › 🏫 Quiz School'
                assert page.locator(lift).evaluate("lift => [...lift.options].map(o => o.textContent).filter(t => /[\u3040-\u30ff\u4e00-\u9fff]/.test(t))") == []
                page.evaluate(speak, 'ja')
                page.wait_for_function(f"document.querySelector('{lift}').selectedOptions[0].textContent === '🏫 Quiz School › 教室'")
                assert page.evaluate(shown) == '🪐 › 🏫 Quiz School'
            finally:
                browser.close()
    assert errors == [] and gif[:6] == b'GIF89a'
    target = ui.gif_targets(ROOT / 'test-results' / 'door-to-door', ['door-to-door-pulldown'], run_details=['timestamp'])
    target['door-to-door-pulldown'].write_bytes(gif)


def test_chat_worker_recovers_after_failure_and_releases_page_resources(tmp_path):
    """The page uses the published worker client, retries only a later command, and releases workers/blob URLs."""
    import shutil

    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is required for the worker lifecycle contract")
    shared = tmp_path / "vendor/pswb/js"
    shared.mkdir(parents=True)
    for filename in ("async-task.js", "local-model.js"):
        shutil.copyfile(SITE / PAGES.ASSET_BASE / "js" / filename, shared / filename)
    (tmp_path / "chat.mjs").write_text(PAGES.CHAT_JS, encoding="utf-8")
    script = tmp_path / "check.mjs"
    script.write_text(r'''
import assert from "node:assert/strict";
const events = new Map(), workers = [], urls = new Set();
globalThis.addEventListener = (name, callback) => events.set(name, callback);
URL.createObjectURL = () => { const url = "blob:" + workers.length; urls.add(url); return url; };
URL.revokeObjectURL = url => urls.delete(url);
globalThis.Worker = class extends EventTarget {
  messages = []; terminated = 0;
  constructor() { super(); workers.push(this); }
  postMessage(data) {
    this.messages.push(data);
    const [id, name, args] = data;
    if (name === "boot") queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: workers.length === 1
      ? [id, "first boot failed"] : [id, null, {python: "test", setup: "🔎 1 files"}]})));
    else if (args[0] !== "pending") queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: [id, null, args[0]]})));
  }
  terminate() { this.terminated++; }
};
const input = new EventTarget(), status = {textContent: "loading"};
const chat = {box: {id: "tools-chat"}, ready(value = true) { this.canSend = value; }, status(value) { status.textContent = value; },
  warm(offer) { this.offer = offer; }};   // 🔥 offered, never taken here
const talk = {open: true, querySelector: selector => selector === "[data-chat-input]" ? input : status};   // 💬 the header's chat, open as the script runs
globalThis.pswbChat = {bindChat: () => [chat]};
globalThis.uiViews = {current: "home"};
globalThis.location = {href: "https://portfolio.test/tools/", hash: "", search: ""};
const config = {runtime: {pyodide: "https://runtime.test/", wllama: "https://model.test/", model: "model"}, sources: "chat/sources.json", index: "../media/chat/index.json", base: "../media/chat/"};
globalThis.document = {
  documentElement: {dataset: {}}, addEventListener() {}, querySelectorAll: () => [], getElementById: () => null,
  querySelector: selector => selector === "#chat-config" ? {textContent: JSON.stringify(config)} : talk,
};
const settled = () => new Promise(resolve => setImmediate(resolve));
await import("./chat.mjs");
await settled();
assert.equal(workers.length, 1); assert.equal(workers[0].terminated, 1);
assert.equal(chat.canSend, true); assert.match(status.textContent, /送信で再試行/);
assert.equal(urls.size, 0); assert.equal(document.documentElement.dataset.chatReady, undefined);
assert.equal(await chat.respond("next command"), "next command");
assert.equal(workers.length, 2); assert.equal(urls.size, 0);
assert.equal(document.documentElement.dataset.chatReady, "true");
assert.deepEqual(workers[1].messages.map(data => data[1]), ["boot", "reply_html"]);
assert.deepEqual(workers[1].messages[0][2][3], ["configure_url", "https://portfolio.test/media/chat/index.json", "https://portfolio.test/media/chat/"]);
const lost = chat.respond("pending"), rejected = assert.rejects(lost, /Worker communication failed/);
await settled(); workers[1].dispatchEvent(new Event("messageerror")); await rejected;
assert.equal(workers[1].terminated, 1); assert.equal(document.documentElement.dataset.chatReady, undefined);
assert.equal(workers.length, 2); // a failed command is never replayed
assert.equal(await chat.respond("retry explicitly"), "retry explicitly");
assert.equal(workers.length, 3);
const leaving = chat.respond("pending"), aborted = assert.rejects(leaving, {name: "AbortError"});
await settled(); events.get("pagehide")(); await aborted;
assert.equal(workers[2].terminated, 1); assert.equal(urls.size, 0);
events.get("pageshow")({persisted: true}); await settled();
assert.equal(workers.length, 4); assert.equal(document.documentElement.dataset.chatReady, "true");
events.get("pagehide")(); assert.equal(workers[3].terminated, 1);
''', encoding="utf-8")
    subprocess.run([node, str(script)], check=True, timeout=15)


def test_chat_in_chromium_is_shared_by_the_front_page_header():
    """💬 The front page's header holds the same chat as the screen's: what answers is told where things are from the root. 🐍 does
    not start while the front page is idle (only the screen's 🏠 does that); a hand on 💬 starts it."""
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    front = (SITE / 'index.html').read_text(encoding='utf-8')
    assert front.count('data-menu="chat"') == 1 and '<section class="ui-chat" id="tools-chat" data-ui-chat' in front
    assert json.loads(re.search(r'id="chat-config">(.*?)</script>', front).group(1)) == {
        'runtime': CHAT.RUNTIME, 'index': 'media/chat/index.json', 'base': 'media/chat/', 'sources': PAGES.CHAT_SOURCES,
        'nli': PAGES.ASSET_BASE + 'js/nli-judge.js'}
    client = f'./{PAGES.ASSET_BASE}js/async-task.js'
    assert f'import {{pythonRoom}} from "{client}"' in front and (SITE / client).is_file()
    model_module = f'./{PAGES.ASSET_BASE}js/local-model.js'
    assert front.count(f'import {{createLocalModel}} from "{model_module}";') == 1
    assert (SITE / model_module).is_file()
    screen = (SITE / 'tools/index.html').read_text(encoding='utf-8')
    assert screen.count(PAGES.MODEL_IMPORT) == 2  # header chat and the world use the same generated module
    assert 'function localModel(' not in front and 'function localModel(' not in screen
    assert front.count(PAGES.CHAT_JS.partition('\n')[2] + '</script></body>') == 1                    # the screen's script, but for that address

    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                page, seen = browser.new_page(viewport={'width': 390, 'height': 740}), []
                page.route(lambda url: url.startswith('https://'), lambda r: r.abort())                # (badges and the like: not this test's)
                page.route(lambda url: url.startswith(CHAT.RUNTIME['pyodide']), lambda r: (seen.append(r.request.url.rpartition('/')[2]), r.fulfill(
                    content_type='text/javascript', headers={'Access-Control-Allow-Origin': '*'}, body='export const loadPyodide = () => new Promise(() => {});')))
                page.goto(f'{origin}/index.html')
                page.wait_for_selector('.ui-chrome[data-js]')
                page.wait_for_timeout(800)
                status = "document.querySelector('.ui-chrome [data-chat-status]').textContent"
                assert seen == [] and page.evaluate(status).startswith('💤'), seen                    # idle: nothing starts here
                page.hover('.ui-chrome [data-menu=chat] > summary')                                    # a hand on 💬: 🐍 starts in its room
                page.wait_for_function(f"() => /Pyodide/.test({status})")
                page.wait_for_timeout(300)
                assert seen == ['pyodide.mjs'], seen
                page.click('.ui-chrome [data-menu=chat] > summary')
                page.wait_for_selector('.ui-chrome [data-chat-input]')
                assert seen == ['pyodide.mjs'] and page.evaluate('location.hash') == ''
            finally:
                browser.close()


def test_the_header_chat_disables_storage_and_export_on_both_pages():
    spec = PAGES.chat_tool()['💬']['chat']
    assert not spec.get('keep') and {'placeholder', 'ready', 'status', 'chips'} <= set(spec)
    for path in ('index.html', PAGES.SHELL_PAGE):
        page = (SITE / path).read_text(encoding='utf-8')
        assert page.count('<section class="ui-chat"') == 1
        assert not re.search(r'<section class="ui-chat"[^>]*data-chat-keep', page)
        assert '<div class="ui-chrome ui-world-head" id="tools-chrome"' in page
        assert 'data-chat-export="json"' not in page and 'data-chat-export="md"' not in page


def test_chat_in_chromium_shows_what_it_is_preparing():
    """⏳ What the chat is doing can be seen: 💬 itself wears the first sign of the status line (💤 → ⏳ → ✅), shut or open, and a
    gauge runs under the line — with no number while 🐍 starts (how far is not known), with the model's own numbers while 🤖 loads
    — and goes when the wait is over. 🔥 The chat offers the model when it opens: on 🔥 温める the weights load before any question
    and the start of an /ask is read once (one token); the first /ask then answers from them, with no second download. Stand-ins
    hold each load until the test lets it go. A GIF is kept."""
    sync_api = pytest.importorskip('playwright.sync_api')
    import pysaiyanweboo as ui
    from btk import serve_static

    python = """export const loadPyodide = async () => ({
      FS: {mkdirTree(){}, writeFile(){}}, runPython(){return '3.test'},
      pyimport(){return {configure_url(index, base){
        if (new URL(index).pathname !== '/media/chat/index.json' || new URL(base).pathname !== '/media/chat/')
          throw Error('chat setup did not receive absolute index and base URLs');
        return '🔎 1 files';
      }, ask_messages: {callKwargs(){return '[]'}}, ask_tools(){return '[]'},
        ask_html: {callKwargs(){return '<p>Model answered</p>'}}, reply_html: {callKwargs(){return '<p>Python answered</p>'}}}}
    });"""
    engine = """export class Wllama {
      async loadModelFromUrl(url, {progressCallback}){progressCallback({loaded: 280 * 2 ** 20, total: 560 * 2 ** 20}); await (await fetch(url)).arrayBuffer()}
      async createChatCompletion({onData, max_tokens}){(window.tokens ??= []).push(max_tokens);
        if (!onData) return {choices: [{message: {content: ''}}]}; onData({choices:[{delta:{content:'Model answered'}}]})}
      isMultithread(){return false}
      isSupportWebGPU(){return false}
    }"""
    line = "document.querySelector('.ui-chrome [data-chat-status]').textContent"
    offer = '.ui-chrome [data-chat-warm] button'
    mark = "getComputedStyle(document.querySelector('.ui-chrome [data-menu=chat] > summary'), '::after').content"
    gauge = "(b => b && !b.hidden ? [b.hasAttribute('value'), b.value / b.max] : null)(document.querySelector('.ui-chrome [data-chat-progress]'))"
    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                page, held, cors = browser.new_page(viewport={'width': 560, 'height': 480}), {}, {'Access-Control-Allow-Origin': '*'}
                model_runtime = []
                page.route(lambda u: u.startswith(CHAT.RUNTIME['pyodide']), lambda r: held.__setitem__('python', r))     # each load waits for the test
                page.route(lambda u: u.startswith(CHAT.RUNTIME['wllama']), lambda r: r.fulfill(
                    content_type='text/javascript' if r.request.url.endswith('.js') else 'application/wasm',
                    headers=cors, body=engine if r.request.url.endswith('.js') else ''))
                page.on('request', lambda r: model_runtime.append(r.url) if r.url.startswith(CHAT.RUNTIME['wllama']) else None)
                models = []
                page.route(CHAT.RUNTIME['model'], lambda r: (models.append(r.request.url), held.__setitem__('model', r)))
                page.goto(f'{origin}/tools/#maps')
                page.wait_for_selector('.ui-chrome[data-js]')
                cam = ui.GifCamera(page)
                assert page.evaluate(mark) == '"💤"' and page.evaluate(gauge) is None             # 💤 nothing has started: 💬 says so, shut
                cam.hold(700)
                page.click('.ui-chrome [data-menu=chat] > summary')                                # 💬 opens: 🐍 starts
                page.wait_for_function(f"() => {line}.startsWith('⏳ 🐍')")
                assert page.evaluate(mark) == '"⏳"' and page.evaluate(gauge) == [False, 0], page.evaluate(gauge)   # ⏳ at work, how far unknown
                cam.hold(900)
                held['python'].fulfill(content_type='text/javascript', headers=cors, body=python)
                page.wait_for_function(f"() => {line}.startsWith('✅ 🐍')")
                assert page.evaluate(mark) == '"✅"' and page.evaluate(gauge) is None             # ✅ ready: the gauge goes
                sync_api.expect(page.locator(offer)).to_have_count(2)                              # 🔥 the chat offers the model …
                assert models == model_runtime == []                                               # … and fetched neither weights nor runtime
                cam.hold(900)
                page.click(offer + ':text-is("🔥 温める")')                                        # 🔥 yes: the model loads before a question
                page.wait_for_function(f"() => {line} === '⏳ 🤖 50% · 280 / 560 MB'")
                assert page.evaluate(mark) == '"⏳"' and page.evaluate(gauge) == [True, 0.5]       # … and the gauge says how far
                cam.hold(1100)
                held['model'].fulfill(content_type='application/octet-stream', headers=cors, body=b'x')
                assert model_runtime
                page.wait_for_function(f"() => {line}.endsWith(' · 🔥 🤖')")                       # ✅ warm: the start of an /ask read once
                assert page.evaluate(mark) == '"✅"' and page.evaluate(gauge) is None and page.evaluate('window.tokens') == [1]
                cam.hold(700)
                page.fill('.ui-chrome [data-chat-input]', '/ask この道具の使い方は？')
                page.keyboard.press('Enter')                                                       # 🤖 the first question: no wait for weights
                sync_api.expect(page.get_by_text('Model answered', exact=True)).to_have_count(1)
                page.wait_for_function(f"() => {line}.startsWith('✅ 🐍')")
                assert page.evaluate(mark) == '"✅"' and page.evaluate(gauge) is None and models == [CHAT.RUNTIME['model']]
                cam.hold(900)
                gif = ui.encode_gif(cam.shots)
            finally:
                browser.close()
    target = ui.gif_targets(ROOT / 'test-results' / 'chat-gauge', ['chat-gauge'], run_details=['timestamp'])
    target['chat-gauge'].write_bytes(gif)
    assert gif[:6] == b'GIF89a'


@pytest.mark.parametrize('width', [390, 1280])
def test_chat_in_chromium_loads_model_only_after_submit(width):
    """Use a 1-byte model response to observe requests without downloading the real model."""
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    python = """export const loadPyodide = async () => ({
      FS: {mkdirTree(){}, writeFile(){}}, runPython(){return '3.test'},
      pyimport(){let judged=false;return {configure_url(index, base){
        if (new URL(index).pathname !== '/media/chat/index.json' || new URL(base).pathname !== '/media/chat/')
          throw Error('chat setup did not receive absolute index and base URLs');
        return '🔎 1 files';
      },
        ask_nli_hypotheses(text){return text.includes("keyword hit") ? '{}' : '{"none":"No tool is required"}'},
        ask_messages: {callKwargs(text, {nli_scores}){judged=!!nli_scores && JSON.parse(nli_scores).none === 0.9;return '[]'}},
        ask_tools(){return '[]'},
        ask_html: {callKwargs(output,tokens,seconds,{nli_failed}){return '<p>'+(nli_failed?'Judge failed':judged?'Judge answered':'Model answered')+'</p>'}},
        reply_html: {callKwargs(){return '<p>Python answered</p>'}}}}   // 📍 a message goes with what is open beside the chat (kwargs)
    });"""
    engine = """export class Wllama {
      async loadModelFromUrl(url){await (await fetch(url)).arrayBuffer()}
      async createChatCompletion({onData}){onData({choices:[{delta:{content:'Model answered'}}]})}
      isMultithread(){return false}
      isSupportWebGPU(){return false}
    }"""
    with serve_static(SITE) as origin:
        base = f'{origin}/tools/'
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                context = browser.new_context(viewport={'width': width, 'height': 740})
                context.add_init_script(f"""localStorage.setItem('portfolio-llm', {json.dumps(CHAT.RUNTIME['model'])});
                  navigator.storage.estimate = async () => ({{usage: 6e8, quota: 1e10}});""")
                page, models, pyodide, judges, model_runtime = context.new_page(), [], [], [], []
                page.on('request', lambda r: model_runtime.append(r.url) if r.url.startswith(CHAT.RUNTIME['wllama']) else None)
                cors = {'Access-Control-Allow-Origin': '*'}
                page.route(lambda u: u.startswith(CHAT.RUNTIME['pyodide']), lambda r: (
                    pyodide.append(r.request.url), r.fulfill(content_type='text/javascript', headers=cors, body=python)))
                page.route(lambda u: u.startswith(CHAT.RUNTIME['wllama']), lambda r: r.fulfill(
                    content_type='text/javascript' if r.request.url.endswith('.js') else 'application/wasm',
                    headers=cors, body=engine if r.request.url.endswith('.js') else ''))
                page.route(CHAT.RUNTIME['model'], lambda r: (
                    models.append(r.request.url), r.fulfill(content_type='application/octet-stream', headers=cors, body=b'x')))
                page.route('**/nli-judge.js', lambda r: (
                    judges.append(r.request.url), r.fulfill(content_type='text/javascript', body='''
                        export const createNliJudge = () => ({close(){}, async score(text, hypotheses){
                            if (text === 'judge fails') throw new Error('offline');
                            if (text === 'empty candidate' && hypotheses.none) return {none:0.9};
                            throw new Error('unexpected input');
                        }});
                    ''')))
                page.goto(base)
                page.wait_for_function("document.documentElement.dataset.chatReady === 'true'")
                drawer = page.locator('.ui-chrome [data-menu=chat]')
                assert len(pyodide) == 1 and not drawer.evaluate('el => el.open')
                assert page.evaluate("performance.getEntriesByType('resource').every(e => !e.name.includes('pyodide'))")
                page.evaluate("location.hash = 'chat'")
                box = drawer.locator('[data-chat-input]')
                sync_api.expect(box).to_be_visible()
                sync_api.expect(drawer.locator('[data-chat-warm] button')).to_have_count(2)    # 🔥 offered, not taken: nothing loads
                assert models == model_runtime == []
                box.fill('/a')
                example = page.locator('[data-chat-say^="/ask"]').first
                example.hover()
                example.dispatch_event('touchstart')
                example.focus()
                drawer.locator('[data-chat-warm] button').filter(has_text='あとで').click()
                # Complete a plain Python request to flush UI events without asking for a model.
                box.fill('ordinary text')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Python answered', exact=True)).to_be_visible()
                assert models == model_runtime == []
                box.fill('/ask first question')
                box.press('Enter')
                answer = page.get_by_text('Model answered', exact=True)
                sync_api.expect(answer).to_have_count(1)
                assert models == [CHAT.RUNTIME['model']] and model_runtime
                box.fill('/ask another question')
                box.press('Enter')
                sync_api.expect(answer).to_have_count(2)
                assert models == [CHAT.RUNTIME['model']] and len(pyodide) == 1
                assert judges == []
                box.fill('/ask --nli keyword hit')
                box.press('Enter')
                sync_api.expect(answer).to_have_count(3)
                assert judges == []
                box.fill('/ask --nli empty candidate')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Judge answered', exact=True)).to_be_visible()
                assert len(judges) == 1
                box.fill('/ask --nli judge fails')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Judge failed', exact=True)).to_be_visible()
                assert len(judges) == 1
            finally:
                browser.close()


def test_tools_shell_has_one_normalized_return_link():
    from html.parser import HTMLParser
    from urllib.parse import urljoin

    class Anchors(HTMLParser):
        def __init__(self):
            super().__init__()
            self.targets = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "a" and "href" in attrs:
                self.targets.append(urljoin("https://example.test/tools/index.html", attrs["href"]))

    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    parser = Anchors()
    parser.feed(page)
    assert parser.targets.count("https://example.test/index.html#tools") == 1
    assert 'data-testid="portfolio-back"' not in page
    assert '<a class="ui-world-home" href="../index.html#tools"' in page


# ═══ 🐍 front page (scripts/front_page.py) ═══════════════════════════════════════════════════════════════════════
# The catalog rules and the four notations are Python; the browser only switches, filters and fills AI highlights.

def _front():
    spec = importlib.util.spec_from_file_location('front_page', ROOT / 'scripts/front_page.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text, self.links, self.units = [], [], []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'a' and 'href' in values:
            self.links.append(values['href'])
        if 'data-project' in values:
            self.units.append(values['data-project'])

    def handle_data(self, data):
        self.text.append(data)


def _read(fragment):
    parser = _Text()
    parser.feed(fragment)
    return ''.join(parser.text), parser.links, parser.units


def test_front_page_components_have_complete_tag_boundaries():
    """Every component can be rendered independently; user text is not a shell placeholder."""
    front = _front()

    class Boundary(HTMLParser):
        void = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

        def __init__(self):
            super().__init__()
            self.stack, self.roots = [], []

        def handle_starttag(self, tag, attrs):
            if not self.stack:
                self.roots.append(tag)
            if tag not in self.void:
                self.stack.append(tag)

        def handle_endtag(self, tag):
            assert self.stack and self.stack.pop() == tag

    card = {'id': 'sample', 'title': 'A < B & @@TOPICS@@', 'text': 'x & y',
            'from': ('A & B',), 'links': [('Open < now', './tools/#sample')]}
    sample = front.portal_card_html(card, frozenset({'tools/sample'}))
    assert 'A &lt; B &amp; @@TOPICS@@' in sample
    assert 'alt="🎥 A &lt; B &amp; @@TOPICS@@"' in sample
    assert 'x &amp; y' in sample
    assert front._link('https://example.test/?a=1&b=2', 'A < B') == (
        '<a href="https://example.test/?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">A &lt; B</a>')
    assert front.topic_buttons([{'topics': ['a"<&']}]) == (
        '<button type="button" class="tag-btn active" data-tag="all" aria-pressed="true">All</button>'
        '<button type="button" class="tag-btn" data-tag="a&quot;&lt;&amp;" aria-pressed="false">a"&lt;&amp;</button>')
    components = (
        ('head', front.head_html('body{color:red}')),
        ('header', front.header_html()),
        ('section', front.intro_section_html()),
        ('section', front.profile_section_html('<template id="profile-test"></template>')),
        ('section', front.projects_section_html('<template id="projects-test"></template>', '<button>All</button>')),
        ('section', front.highlights_section_html('<template id="highlight-test"></template>')),
        ('article', sample),
        ('div', front.portal_cards()),
        ('section', front.tools_section_html()),
    )
    for root, fragment in components:
        reader = Boundary()
        reader.feed(fragment)
        reader.close()
        assert reader.roots == [root]
        assert reader.stack == []
    assert front.portal_cards().count('<article class="card portal-card">') == len(front.PORTAL)
    assert front.portal_cards().strip().endswith('</div>')
    assert '@@TOPICS@@' in front.projects_section_html('<template>@@TOPICS@@</template>', '<button>All</button>')
    assert '@@VIEWS:profile@@' in front.profile_section_html('<template>@@VIEWS:profile@@</template>')


def test_front_page_catalog_shows_active_repositories_and_curation_cannot_override_them():
    front = _front()
    repo = lambda name, **more: {'name': name, 'url': f'https://github.com/myon-bioinformatics/{name}', **more}
    catalog = {'repos': [repo('Kept', description='From GitHub', topics=['python', 'cli']), repo('Legacy', archived=True, topics=['legacy-topic']),
                         repo('Future', description=None, readmeSummary='New README summary', topics=['future-topic']), repo('Bare')]}
    curated = [{'name': 'Kept', 'desc': 'Curated text', 'topics': ['curated-topic', 'python']},
               {'name': 'Removed-repository', 'desc': 'Stale entry'}]
    for url in ('https://example.com/stale', catalog['repos'][0]['url']):
        with pytest.raises(ValueError, match='Unsupported project curation fields: url'):
            front.project_catalog(catalog, [dict(curated[0], url=url)])
    with pytest.raises(ValueError, match='Duplicate project curation'):
        front.project_catalog(catalog, [curated[0], curated[0]])
    projects = {p['name']: p for p in front.project_catalog(catalog, curated)}
    assert list(projects) == ['Kept', 'Future', 'Bare']                                  # archived and stale curated entries never show
    assert projects['Kept'] == {'name': 'Kept', 'desc': 'Curated text', 'url': 'https://github.com/myon-bioinformatics/Kept',
                                'topics': ['curated-topic', 'python', 'cli'], 'archived': False}   # the catalog owns the URL
    assert projects['Future']['desc'] == 'New README summary'                            # a refreshed repository needs no curated card
    assert projects['Bare']['desc'] == 'Explore the source and README on GitHub.'
    assert [p['name'] for p in front.project_catalog(catalog, [])] == ['Kept', 'Future', 'Bare']   # no curation at all
    with pytest.raises(ValueError, match='Invalid repository catalog'):                  # a broken catalog fails the build
        front.project_catalog({}, curated)


def test_front_page_notations_carry_the_same_profile_and_projects():
    front = _front()
    profile = json.loads((ROOT / 'profile.json').read_text(encoding='utf-8'))
    projects = front.project_catalog(json.loads((ROOT / 'api/repos.json').read_text(encoding='utf-8')),
                                     json.loads((ROOT / 'projects.json').read_text(encoding='utf-8')))
    assert json.loads(_read(front.profile_html(profile, 'json'))[0]) == profile          # the JSON notation is the data itself
    names = [p['name'] for p in projects]
    urls = sorted({p[key] for p in projects for key in ('url', 'pages', 'page') if p.get(key)})   # 🐙 repository · 🌐 Pages · 📄 portfolio page
    for notation in ('web', 'xml', 'json', 'markdown'):
        text, links, units = _read(front.projects_html(projects, notation))
        assert units == names, notation                                                  # one removable unit per project
        assert sorted(set(links)) == urls, notation
        assert profile['career'][0]['title'] in _read(front.profile_html(profile, notation))[0], notation
    # Without the comma the page script drops after the last shown project, the JSON notation parses back to the catalog.
    listing = front.projects_html(projects, 'json')
    last = listing.rindex(front._LAST_COMMA)
    assert json.loads(_read(listing[:last] + listing[last + len(front._LAST_COMMA):])[0]) == projects
    text = _read(front.projects_html(projects, 'xml'))[0]
    assert text.startswith('<Projects>') and text.endswith('</Projects>') and text.count('<Project name=') == len(projects)
    assert '<script' not in front.profile_html({**profile, 'about': '<script>alert(1)</script>'}, 'web')   # data is escaped


def test_front_page_ai_highlight_templates_have_the_same_slots_in_every_notation():
    front = _front()
    for notation in ('web', 'xml', 'json', 'markdown'):
        frame = front.highlights_html(notation)
        assert frame.count('<template data-item>') == 1, notation
        fields = set(re.findall(r'data-field="(\w+)"', frame))
        assert {'name', 'desc', 'language'} <= fields and fields & {'stars', 'starsLabel'}, (notation, fields)
        assert 'data-href="url"' in frame and 'href="' not in frame.replace('data-href="', ''), notation   # links are filled, never written


def test_front_page_offers_the_shared_colour_themes_and_embeds_no_unsafe_json():
    """⚙️ holds both: 🎨 the site's colours (the chrome's, so tools/ shares the choice) and 🎛️ this page's display mode; the header has neither."""
    front = _front()
    ui = pytest.importorskip('pysaiyanweboo')
    page = PAGES.render_front()['index.html'].decode('utf-8')
    settings = page[page.index('data-menu="settings"'):page.index('data-menu="spots"')]
    for name in ui.theme_palettes():
        assert f'<option value="{name}">' in settings and f'body[data-ui-theme="{name}"]' in page, name
    assert set(front.MODES) == {'modern', 'xml-like', 'json', 'markdown', 'github-like'}
    mode_options = settings[settings.index('data-chrome-choice="mode"'):].split('</select>', 1)[0]
    assert re.findall(r'<option value="([a-z-]+)">', mode_options) == list(front.MODES)
    assert 'id="theme-select"' not in page and 'id="view-mode-select"' not in page
    page = front.document()
    data = page[page.index('id="projects-data">') + len('id="projects-data">'):]
    assert '<' not in data[:data.index('</script>')]                                     # nothing can close the script element early


# ═══ 🧭 canonical data (docs/ssot.md) ═══════════════════════════════════════════════════════════════════════
# One owner per fact: api/repos.json (repository facts), projects.json (curation), services.json (endpoints),
# profile.json (person). These are the relationships between them.

SERVICE_KINDS = {'external-profile', 'static-data', 'pages', 'mcp-stub'}


def canonical_data_errors(profile: dict, projects: list, catalog: dict, registry: dict) -> list[str]:
    errors = []
    repos = {repo['name']: repo for repo in catalog['repos']}
    services = registry.get('services') or {}
    for project in projects:
        repo = repos.get(project['name'])
        if repo is None:
            errors.append(f"projects.json references unknown repository: {project['name']}")
        unknown = set(project) - {'name', 'desc', 'topics'}
        if unknown:
            errors.append(f"unsupported project curation fields for {project['name']}: {', '.join(sorted(unknown))}")

    def url(*path):
        entry = services
        for key in path:
            entry = (entry or {}).get(key)
        return (entry or {}).get('url')

    for path in (('account', 'github'), ('portfolio', 'pages'), ('portfolio', 'profileData'),
                 ('portfolio', 'projectsData'), ('portfolio', 'repositoryCatalog')):
        if not url(*path):
            errors.append(f"services.json is missing required service URL: {'.'.join(path)}")
    if url('portfolio', 'repositoryCatalog') != 'https://myon-bioinformatics.github.io/api/repos.json':
        errors.append('portfolio.repositoryCatalog must point to the canonical repos.json endpoint')
    links = profile.get('links') or {}
    if links.get('portfolio') != url('portfolio', 'pages'):
        errors.append('profile.links.portfolio must match services.portfolio.pages.url')
    if links.get('github') != url('account', 'github'):
        errors.append('profile.links.github must match services.account.github.url')

    def check_entry(path, entry):
        if not isinstance(entry, dict):
            return
        if 'kind' in entry or 'url' in entry:
            if entry.get('kind') not in SERVICE_KINDS:
                errors.append(f"unknown service kind at {path}: {entry.get('kind')}")
            if not entry.get('url'):
                errors.append(f'missing URL at {path}')
            return
        for key, value in entry.items():
            check_entry(f'{path}.{key}', value)

    check_entry('services', services)
    for name, group in (services.get('projects') or {}).items():
        if not isinstance(group, dict):
            errors.append(f'invalid project service group at services.projects.{name}')
            continue
        repo = repos.get(name)
        if repo is None:
            errors.append(f'services.json references unknown repository: {name}')
            continue
        if not group:
            errors.append(f'empty project service group for {name}')
        seen_urls = set()
        repository_urls = {repo.get('url'), repo.get('pages')}
        for service_name, service in group.items():
            if not isinstance(service, dict):
                continue
            endpoint = service.get('url')
            if not endpoint:
                continue
            if endpoint in repository_urls or service_name == 'repository':
                errors.append(f'redundant repository endpoint for {name}.{service_name}')
            if endpoint in seen_urls:
                errors.append(f'duplicate project service URL for {name}.{service_name}')
            seen_urls.add(endpoint)
        prefix = f'https://myon-bioinformatics.github.io/{name}/'
        # 🧰 a tool built here from this repository lives at its feature route (TOOL_SOURCES), not at the repository's name
        built_here = tuple(f'https://myon-bioinformatics.github.io/tools/#{card["id"]}' for card in PAGES._front_module().portal_tools()
                           if card.get('build', {}).get('repository') == f'myon-bioinformatics/{name}')
        for service_name, service in group.items():
            if not isinstance(service, dict):
                errors.append(f'invalid service entry at services.projects.{name}.{service_name}')
            elif service.get('kind') in ('pages', 'mcp-stub') and service.get('url') and not service['url'].startswith((prefix, *built_here)):
                errors.append(f'{service_name} URL for {name} must be under {prefix}')
    return errors


def _canonical_data():
    return [json.loads((ROOT / name).read_text(encoding='utf-8'))
            for name in ('profile.json', 'projects.json', 'api/repos.json', 'services.json')]


def test_canonical_data_relationships_hold():
    assert canonical_data_errors(*_canonical_data()) == []


def test_canonical_data_check_reports_drift():
    profile, projects, catalog, registry = _canonical_data()
    name = next(iter(registry['services']['projects']))
    group = registry['services']['projects'][name]
    group['alias'] = dict(group['slides'])
    group['repository'] = {'kind': 'repository', 'url': next(repo['url'] for repo in catalog['repos'] if repo['name'] == name)}
    group['pages'] = {'kind': 'pages', 'url': 'https://example.test/elsewhere/'}
    projects = projects + [{'name': 'no-such-repository'}]
    existing = projects[0]['name']
    projects[0]['url'] = next(repo['url'] for repo in catalog['repos'] if repo['name'] == existing)
    registry['services']['portfolio']['broken'] = {'kind': 'unknown-kind', 'url': ''}
    errors = canonical_data_errors(profile, projects, catalog, registry)
    assert 'projects.json references unknown repository: no-such-repository' in errors
    assert f'unsupported project curation fields for {existing}: url' in errors
    assert f'pages URL for {name} must be under https://myon-bioinformatics.github.io/{name}/' in errors
    assert f'duplicate project service URL for {name}.alias' in errors
    assert f'redundant repository endpoint for {name}.repository' in errors
    assert 'unknown service kind at services.portfolio.broken: unknown-kind' in errors
    assert 'missing URL at services.portfolio.broken' in errors


# ═══ 📱 home screen ═══════════════════════════════════════════════════════════════════════════════════════
# A shortcut or home-screen icon of the portfolio opens index.html with its label and icon (manifest.webmanifest);
# a shortcut of a tool page opens that page. Every local link and asset of these pages resolves.

class PageParser(HTMLParser):
    """<title>, <link> attributes, named <meta> contents, ids, and every href/src of one page."""
    def __init__(self):
        super().__init__()
        self.title, self.links, self.metas, self.ids, self.refs, self._in_title = "", [], {}, set(), [], False
    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.ids.update([values["id"]] if "id" in values else [])
        self.ids.update((values.get("data-routes") or "").split())           # 🖼️ the #sections a framed panel holds
        self.links += [values] if tag == "link" else []
        self.metas.update({values["name"]: values.get("content")} if tag == "meta" and "name" in values else {})
        self.refs += [(tag, key, values[key]) for key in ("href", "src") if values.get(key)]
        self._in_title = tag == "title"
    def handle_endtag(self, tag):
        self._in_title = False
    @classmethod
    def of(cls, text):
        parser = cls()
        parser.feed(text)
        return parser
    def handle_data(self, data):
        self.title += data if self._in_title else ""


def parse_page(path):
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def rel_links(page, rel):
    return [link for link in page.links if rel in (link.get("rel") or "").split()]


def png_size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    return "{}x{}".format(*struct.unpack(">II", data[16:24]))


def home_manifest():
    return json.loads((SITE / "manifest.webmanifest").read_text(encoding="utf-8"))


def largest_icon(manifest):
    return max(manifest["icons"], key=lambda icon: int(icon["sizes"].split("x")[0]))


def test_home_screen_shortcut_opens_the_portfolio_with_its_label_and_real_icons():
    manifest = home_manifest()
    # 🏠 The icon opens index.html, the whole site is in scope, and it opens in the browser ("browser"), so the
    # other repositories' Pages it links to keep their back button.
    assert (manifest["id"], manifest["start_url"], manifest["scope"], manifest["display"]) == ("./", "./", "./", "browser")
    page = parse_page(SITE / "index.html")
    assert manifest["name"] == page.title
    assert len(manifest["short_name"]) <= 12                       # longer home-screen labels are cut off
    for icon in manifest["icons"]:
        assert icon["type"] == "image/png" and icon["sizes"] == png_size(SITE / icon["src"]), icon
    assert int(largest_icon(manifest)["sizes"].split("x")[0]) >= 144   # Chromium's smallest home-screen icon


def test_home_screen_index_head_matches_the_manifest():
    page, manifest = parse_page(SITE / "index.html"), home_manifest()
    assert [link["href"] for link in rel_links(page, "manifest")] == ["./manifest.webmanifest"]
    largest = largest_icon(manifest)
    [touch] = rel_links(page, "apple-touch-icon")                  # 🍎 iOS: icon and label come from the page itself
    assert (touch["href"], touch["sizes"]) == ("./" + largest["src"], largest["sizes"])
    assert page.metas["apple-mobile-web-app-title"] == page.metas["application-name"] == manifest["short_name"]
    for icon in rel_links(page, "icon"):
        assert (SITE / icon["href"]).is_file(), icon
        assert icon.get("type") != "image/png" or icon["sizes"] == png_size(SITE / icon["href"]), icon


def test_home_screen_tool_page_shortcuts_open_that_page_and_show_an_icon():
    for name in (PAGES.SHELL_PAGE,):
        page = parse_page(SITE / name)
        # 🔗 With the portfolio manifest linked, Android would open index.html instead of this page.
        assert not rel_links(page, "manifest"), name
        label = page.metas["apple-mobile-web-app-title"]         # 🏷️ the <title> would be cut off under the icon
        assert label == page.metas["application-name"] and len(label) <= 12, (name, label)
        for rel in ("icon", "apple-touch-icon"):
            [icon] = rel_links(page, rel)
            png_size((SITE / name).parent / icon["href"])
    assert "img-src 'self'" in shell_frame('html-import')   # 🖼️ the framed HTML import's CSP lets images load


def test_home_screen_every_local_link_and_asset_resolves():
    import base64
    import binascii
    from xml.etree import ElementTree as ET

    # The generated site is immutable during this check; keep only fragment IDs for targets.
    pages = {name: parse_page(SITE / name) for name in ("index.html", PAGES.SHELL_PAGE)}
    ids_by_path = {(SITE / name).resolve(): page.ids for name, page in pages.items()}

    def check_reference(name, tag, attribute, ref):
        url = urlparse(ref)
        if url.scheme == "data":
            # DRAgoWing embeds its static SVG as an image, never as an active document or link.
            header, _, payload = ref.partition(",")
            assert (tag, attribute, header) == ("img", "src", "data:image/svg+xml;base64"), (name, tag, attribute, header)
            assert ET.fromstring(base64.b64decode(payload, validate=True)).tag == "{http://www.w3.org/2000/svg}svg"
            return
        if url.scheme:                                            # 🌐 other sites
            assert url.scheme == "https", (name, ref)
            return
        base = SITE if url.path.startswith("/") else (SITE / name).parent
        target = (base / url.path.lstrip("/")).resolve() if url.path else SITE / name
        target = target / "index.html" if target.is_dir() else target
        assert target.is_file(), (name, ref)
        if url.fragment and target.suffix == ".html":
            key = target.resolve()
            if key not in ids_by_path:
                ids_by_path[key] = parse_page(target).ids
            assert url.fragment in ids_by_path[key], (name, ref)

    for name, page in pages.items():
        for tag, attribute, ref in page.refs:
            check_reference(name, tag, attribute, ref)

    prefix = "data:image/svg+xml;base64,"
    svg = prefix + base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"/>').decode()
    for markup in (f'<a href="{svg}">link</a>', f'<script src="{svg}"></script>',
                   '<img src="data:text/html;base64,PGh0bWwvPg==">',
                   f'<img src="{prefix}not-base64">', f'<img src="{prefix}PGh0bWwvPg==">',
                   '<a href="http://example.test/">link</a>'):
        with pytest.raises((AssertionError, binascii.Error, ET.ParseError)):
            check_reference(PAGES.SHELL_PAGE, *PageParser.of(markup).refs[0])
    # A cached target still rejects missing fragments; missing paths are not hidden by the cache.
    for ref in ("#__missing_home_screen_fragment__", "__missing_home_screen_page__.html#missing"):
        with pytest.raises(AssertionError):
            check_reference(PAGES.SHELL_PAGE, "a", "href", ref)


def test_home_screen_in_chromium_with_a_gif():
    """Chromium reads the manifest, loads every icon, opens start_url, and a tool page keeps its own shortcut.

    The frames, with a sketch of the home-screen tiles, go to test-results/home-screen/home-screen-shortcut-<UTC>.gif.
    """
    sync_api = pytest.importorskip("playwright.sync_api")
    ui = pytest.importorskip("pysaiyanweboo")
    import base64
    from html import escape
    from btk import serve_static

    load = """hrefs => Promise.all(hrefs.map(href => new Promise(done => { const image = new Image();
        image.onload = () => done(image.naturalWidth + "x" + image.naturalHeight); image.onerror = () => done("error"); image.src = href; })))"""
    with serve_static(SITE) as origin:
        base, manifest, frames = f"{origin}/", home_manifest(), []
        with sync_api.sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(channel="chromium")
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f"Chromium is not installed: {exc}")
            page = browser.new_page(viewport={"width": 392, "height": 840}, is_mobile=True, has_touch=True)
            page.route("https://**", lambda route: route.abort())  # no external data or avatars
            page.goto(base + "index.html")
            cdp = page.context.new_cdp_session(page)
            read = cdp.send("Page.getAppManifest")
            assert read["errors"] == [] and read["url"] == base + "manifest.webmanifest"
            app = read["manifest"]
            assert (app["id"], app["startUrl"], app["scope"], app["name"]) == (base, base, base, manifest["name"])
            assert [icon["url"] for icon in app["icons"]] == [base + icon["src"] for icon in manifest["icons"]]
            assert json.loads(read["data"])["short_name"] == manifest["short_name"]
            # Chromium finds nothing missing. It only notes that this is a shortcut rather than an app window
            # ("browser" display, chosen above), and that a test context is incognito.
            reasons = {error["errorId"] for error in cdp.send("Page.getInstallabilityErrors")["installabilityErrors"]}
            assert reasons <= {"manifest-display-not-supported", "in-incognito"}, reasons
            head = page.evaluate("""() => [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"]')]
                .map(link => [link.href, link.sizes.value])""")
            # Icons load in a page of their own: with any route in place, Chromium refuses favicon.ico to new Image().
            probe = browser.new_page()
            probe.goto(base + "manifest.webmanifest")
            sizes = probe.evaluate(load, [base + icon["src"] for icon in manifest["icons"]] + [href for href, _ in head])
            assert sizes[:len(manifest["icons"])] == [icon["sizes"] for icon in manifest["icons"]]
            for (href, declared), actual in zip(head, sizes[len(manifest["icons"]):]):
                assert actual != "error" and (actual in declared.split() if declared else True), (href, declared, actual)
            frames.append((page.screenshot(), "🧬 index.html · manifest ✅ · icons " + " ".join(sizes)))

            # 📱 How the tiles look (a sketch: 64px icon, 80px label): the portfolio on iOS and Android, then each tool page.
            #    An icon served by another repository's Pages shows as 🌐; every label has to fit without "…".
            tiles = [("🍎 iOS", base + largest_icon(manifest)["src"], manifest["short_name"]),
                     ("🤖 Android", base + largest_icon(manifest)["src"], manifest["short_name"])]
            for name in (PAGES.SHELL_PAGE,):
                tool = parse_page(SITE / name)
                [touch] = rel_links(tool, "apple-touch-icon")
                local = not touch["href"].startswith("/")
                tiles.append(("📄 " + name.split("/")[1], base + str(Path(name).parent / touch["href"]) if local else None,
                              tool.metas["apple-mobile-web-app-title"]))
            tile_html = "".join(f'<figure><figcaption>{escape(kind)}</figcaption>'
                                + (f'<img src="{src}" alt="" width="64" height="64">' if src else '<b>🌐</b>')
                                + f'<span>{escape(label)}</span></figure>' for kind, src, label in tiles)
            page.set_content(ui.render_document(title="home screen", trusted_html=f"<main>{tile_html}</main>", css=(
                "main{display:flex;flex-wrap:wrap;gap:24px;padding:32px;background:#1e2a3a;min-height:100vh;align-content:flex-start;"
                "font-family:Meiryo,'メイリオ',sans-serif}"
                "figure{margin:0;width:80px;text-align:center;color:#fff;font-size:12px}figcaption{margin-bottom:8px;opacity:.8}"
                "img,b{border-radius:16px;display:block;margin:0 auto 8px;width:64px;height:64px}b{font-size:40px;line-height:64px;background:#2e3e52}"
                "span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}")))
            page.wait_for_function("() => [...document.images].every(image => image.complete && image.naturalWidth > 0)")
            cut = page.evaluate("() => [...document.querySelectorAll('figure span')].filter(s => s.scrollWidth > s.clientWidth).map(s => s.textContent)")
            assert cut == [], cut
            frames.append((page.screenshot(), "📱 tiles (sketch) · " + " · ".join(label for _, _, label in tiles)))

            page.goto(app["startUrl"])                               # 👆 tapping the shortcut
            assert page.title() == manifest["name"]
            frames.append((page.screenshot(), "👆 start_url → " + page.title()))

            probe.goto(base + "tools/")                              # 🧰 the one screen
            assert probe.context.new_cdp_session(probe).send("Page.getAppManifest")["url"] == ""   # its shortcut opens this page
            icons = probe.evaluate("""() => [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"]')].map(l => l.href)""")
            assert probe.evaluate(load, icons) == ["32x32", "170x170"]
            page.goto(base + "tools/")
            frames.append((page.screenshot(), "🧰 " + page.title() + " · no manifest · icons 32x32 170x170"))
            page.locator(".ui-chrome a.ui-world-home").click()
            page.wait_for_url(base + "index.html#tools")
            frames.append((page.screenshot(), "↩️ 🏠 → index.html#tools"))

            recorder = browser.new_page()
            recorder.set_content(ui.gif_recorder_document())
            recorder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 392, "height": 840, "caption": 32})
            recorder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption,
                                                           "ok": True, "delay": 1200} for png, caption in frames])
            gif = base64.b64decode(recorder.evaluate("() => rec.encodeBase64({})")["gif"])
            browser.close()
    target = ui.gif_targets(ROOT / "test-results" / "home-screen", ["home-screen-shortcut"], run_details=["timestamp"])
    target["home-screen-shortcut"].write_bytes(gif)
    assert gif[:6] == b"GIF89a"


# ═══ 📥 HTML import ═══════════════════════════════════════════════════════════════════════════════════════

extractor = PAGES.load_module('html_snapshot', 'tools/vendor/lab/html_snapshot.py')
CASES = json.loads((ROOT / 'tests/fixtures/html-import/cases.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('case', CASES, ids=lambda c: c['name'])
def test_shared_contract(case, monkeypatch):
    def deny(*args, **kwargs):
        raise AssertionError('fixture extraction must be offline')

    monkeypatch.setattr(socket.socket, 'connect', deny)
    if 'error' in case:
        with pytest.raises(ValueError) as caught:
            extractor.extract(case['html'], case['url'], case['profile'], case['selector'])
        assert str(caught.value) == case['error']
    else:
        result = extractor.extract(case['html'], case['url'], case['profile'], case['selector'])
        result.pop('tag_counts')
        assert result == case['expected']


def test_generated_page_is_current():
    # Built by the site builder from this repository's source (not kept in git, not in the lock: only the generator's assets are).
    import pysaiyanweboo as ui
    lock = json.loads((ROOT / 'pswb-assets.lock.json').read_text(encoding='utf-8'))
    built = PAGES.render_pages(ui)[PAGES.HTML_IMPORT].decode('utf-8')
    mounted = shell_frame('html-import')
    assert mounted is not None
    # Compare the actual staged iframe body, allowing only the shell's documented link relocation.
    body = re.search(r'<main\b[^>]*>.*?</main>', built, re.S)[0]
    assert body.replace('href="../../docs/html-import.md"', 'target="_top" href="/docs/html-import.md"') in mounted
    assert '<base href="./html-import/">' in mounted
    assert 'Content-Security-Policy' in mounted
    assert '<script type="module" src="/tools/html-import/extract.mjs"></script>' in mounted
    assert PAGES.HTML_IMPORT not in lock['outputs'] and 'pages' not in lock
    assert not (SITE / 'tools/html-import/index.html').exists()


def test_fixture_oracles_are_explicit():
    # Independent checks of the contract: not just regeneration from Python.
    by_name = {c['name']: c for c in CASES}
    assert by_name['article']['expected']['text'] == 'A Hello world ! Link'
    assert by_name['multiple']['expected']['text'] == 'A nested B'
    assert by_name['multiple']['expected']['scope_count'] == 2
    assert by_name['main']['expected']['text'] == 'Main a b 日'
    assert by_name['links']['expected']['links'] == [
        {'text': 'R', 'url': 'https://example.test/r'},
        {'text': 'X', 'url': 'https://example.test/dir/page#x'},
        {'text': 'A', 'url': 'https://other.test/a'},
        {'text': 'B', 'url': 'https://other.test/b'},
    ]
    assert by_name['whitespace']['expected']['text'] == 'A B C'


# ═══ 💬 chat ═══════════════════════════════════════════════════════════════════════════════════════════

def test_lab_ref_matches_published_source_for_both_ci_jobs():
    """Static and browser jobs test the exact source revision published by record_chat."""
    workflow = (ROOT / '.github/workflows/ci.yml').read_text()
    refs = re.findall(r'repository: myon-bioinformatics/MAKIMONO\n\s+ref: (\S+)\n\s+path: \.test-deps/MAKIMONO\n', workflow)
    assert re.fullmatch(r"[0-9a-f]{40}", CHAT.LAB_COMMIT)
    assert refs == [CHAT.LAB_COMMIT, CHAT.LAB_COMMIT], refs
    assert re.findall(r'repository: myon-bioinformatics/MAKIMONO\n\s+ref: (\S+)\n\s+path: \.test-deps/makimono\n', workflow) == ['main']
    assert 'MAKIMONO' not in (ROOT / '.github/workflows/html-import.yml').read_text()     # 🐳 the Docker contract builds no lab


CHAT = PAGES._chat()


def test_server_info_version_is_the_recorded_makimono_commit():
    """💬 The chat's MCP server reports the short commit recorded for the MAKIMONO repository, and '-' when it has none."""
    assert CHAT._server_info({'lab_commit': 'a1b2c3d4e5', 'commits': {'MAKIMONO': 'fffffff'}}) == {'name': 'myon-bioinformatics chat', 'version': 'a1b2c3d'}
    assert CHAT._server_info({'commits': {'MAKIMONO': 'fffffff'}})['version'] == '-'
    assert CHAT._server_info({'commits': {'mcp-toolcall-lab': 'a1b2c3d4e5'}})['version'] == '-'
    assert CHAT._server_info(None)['version'] == '-'


@pytest.mark.parametrize(('layout', 'preload'), [
    ('repository', 'foreign'), ('bundle', 'foreign'), ('bundle', 'same'), ('bundle', 'none'),
])
@pytest.mark.parametrize('provider_name', ['mcp_inprocess', 'xprobe'])
def test_chat_session_source_identity_in_fresh_python(tmp_path, layout, preload, provider_name):
    """A preloaded name cannot replace the selected provider; the actual Worker source bundle remains usable."""
    bundle = tmp_path / 'bundle'
    for name, source in PAGES.chat_sources().items():
        path = bundle / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding='utf-8')
    source = ROOT / 'scripts/chat.py' if layout == 'repository' else bundle / 'chat.py'
    provider_path = {'mcp_inprocess': 'tools/vendor/lab/mcp_inprocess.py', 'xprobe': 'vendor/xprobe.py'}[provider_name]
    provider = ROOT / provider_path if layout == 'repository' else bundle / f'{provider_name}.py'
    foreign = tmp_path / 'unrelated.py'
    foreign.write_text('unrelated = True\n', encoding='utf-8')
    code = '''
import importlib.util, sys
from pathlib import Path
bundle, source, provider, foreign = map(Path, sys.argv[1:5])
mode = sys.argv[5]
provider_name = sys.argv[6]
assert sys.flags.no_site
sys.path.insert(0, str(bundle))
if mode != 'none':
    path = foreign if mode == 'foreign' else provider
    spec = importlib.util.spec_from_file_location(provider_name, path)
    preloaded = importlib.util.module_from_spec(spec)
    sys.modules[provider_name] = preloaded
    spec.loader.exec_module(preloaded)
spec = importlib.util.spec_from_file_location('chat', source)
chat = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(chat)
except ImportError as exc:
    assert mode == 'foreign', str(exc)
    assert str(exc) == f'module name already bound to another source: {provider_name}'
    assert sys.modules[provider_name] is preloaded
    print('rejected')
else:
    assert mode != 'foreign'
    loaded = getattr(chat, provider_name)
    assert Path(loaded.__file__).resolve() == provider.resolve()
    if mode == 'same':
        assert loaded is preloaded
    chat._STATE['lab'] = False
    result = chat.mcp_rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                          'params': {'name': 'find', 'arguments': {}}},
                         {'files': [['Example', 'data.json', 10]], 'commits': {'Example': 'a' * 40}})['result']
    assert not result['isError'] and 'data.json' in result['content'][0]['text']
    print('accepted')
'''
    command = CHAT.cli_args.Command((sys.executable, '-S', '-c', code, str(bundle), str(source), str(provider), str(foreign), preload, provider_name))
    result = CHAT.cli_args.run_command(command, cwd=tmp_path, timeout=15, max_output_bytes=16_384)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == ('rejected' if preload == 'foreign' else 'accepted')


CHAT_INDEX = {'schema': 'chat-index/1', 'owner': 'myon-bioinformatics',
              'commits': {'onto': 'a' * 40, 'Aoi': 'b' * 40, 'TaxOntOy': 'c' * 40, 'OnTautoLogy': 'd' * 40},
              'files': [['onto', 'docs/graph.json', 120], ['Aoi', 'cycles/c001/outputs/allocation.jsonl', 80],
                        ['Aoi', 'cycles/c003/units.jsonl', 40 * 1024 ** 2], ['TaxOntOy', 'package.json', 30],
                        ['TaxOntOy', 'otl-relations.json', 64], ['OnTautoLogy', 'examples/concepts.jsonl', 900]],
              'scan_errors': {},
              'repos': {'onto': 'ONTO: an index linking ontology-related repositories', 'Aoi': 'Hypothesis-driven baseball analytics.',
                        'TaxOntOy': 'TaxOntOy: Taxonomy × Ontology', 'OnTautoLogy': 'Stdlib-only Python graphlib knowledge graph.'}}
CHAT_CONCEPTS = {'schema': 'ontautology-concepts/1',                    # 🧬 a small ledger in OnTautoLogy's shape (both entry forms)
                 'concepts': {'ギター': {'id': 'C001-guitar', 'elements': ['楽器', '弦楽器', '撥弦', 'フレット', '6弦標準']},
                              'ベース': ['楽器', '弦楽器', '撥弦', 'フレット', '4弦標準', '低音主体'],
                              'ウクレレ': ['楽器', '弦楽器', '撥弦', 'フレット', '4弦標準', '小型'],
                              'バイオリン': ['楽器', '弦楽器', '擦弦', '4弦標準', '弓で弾く'],
                              'マリオ': ['ゲームキャラクター', '帽子', '赤色', '兄'], 'ルイージ': ['ゲームキャラクター', '帽子', '緑色', '弟']},
                 'similar': [['ギター', 'ベース'], ['ギター', 'ウクレレ'], ['ギター', 'バイオリン'], ['マリオ', 'ルイージ']],
                 'names': {'ギター': ['英名:Guitar', '略称:ギタ'],      # 🎩 ties; 👻 is ルイージ's (同じ beats 代用), so マリオ's face is 🍄
                           'マリオ': ['英名:Mario', '主役シリーズ:スーパーマリオ', '絵文字略称/似たもの:🍄', '絵文字略称/代用:👻', '絵文字略称:🎩'],
                           'ルイージ': ['同音語:類似', '絵文字略称/同じ:👻', '絵文字略称:🎩', '別名:マリオ']},   # マリオ stays マリオ
                 'name_basis': {'絵文字略称': ['同じ', '代用', '似たもの']}}


def _concept_jsonl(*documents):
    return ''.join(json.dumps({'id': ident, 'document': doc}, ensure_ascii=False) + '\n'
                   for ident, doc in documents)


CHAT_RAW = {'onto/docs/graph.json': json.dumps({'schema': 'graph/1', 'nodes': [{'id': 'a'}, {'id': 'b'}], 'edges': [['a', 'b']]}),
            'OnTautoLogy/examples/concepts.jsonl': _concept_jsonl(('concepts-20261115', CHAT_CONCEPTS)),
            'Aoi/cycles/c001/outputs/allocation.jsonl': '{"team": "d", "z": -0.7}\n{"team": "s", "z": 0.2}\n'}


def _chat_fetch(url):
    path = url.split('raw.githubusercontent.com/myon-bioinformatics/', 1)[1]
    name, _, rest = path.partition('/')
    return CHAT_RAW[f'{name}/{rest.split("/", 1)[1]}']


LAB_CHECKOUT = ROOT / '.test-deps' / 'MAKIMONO'     # 🔌 where CI checks the lab out (ci.yml pins the commit)
needs_lab = pytest.mark.skipif(not (LAB_CHECKOUT / '.git').exists(), reason='🔌 needs the MAKIMONO checkout CI makes in .test-deps')


def _lab_fetch(url):
    """🔌 The lab's code as record_chat copies it (lab/…); PokéAPI and MediaWiki answered from the lab's own fixtures."""
    if url.startswith('lab/'):
        return (LAB_CHECKOUT / url[4:]).read_text(encoding='utf-8')
    if url.startswith(CHAT.POKEAPI.format(name='')):
        if url.endswith('/ditto'):
            return (LAB_CHECKOUT / 'fixtures/pokeapi/ditto.json').read_text(encoding='utf-8')
        raise OSError(f'HTTP 404: {url}')
    if '.wikipedia.org/w/api.php?' in url:
        assert 'origin=%2A' in url                                           # 🌐 CORS for the page
        return (LAB_CHECKOUT / 'fixtures/wikipedia/exampleville_extract.json').read_text(encoding='utf-8')
    return _chat_fetch(url)


@pytest.fixture
def mcp_session(monkeypatch):
    """A new shared MCP session and optional readers, with no trace or route."""
    for key, value in {'lab': None, 'session': None, 'context': None, 'route': None, 'trace': [], 'calls': []}.items():
        monkeypatch.setitem(CHAT._STATE, key, value)


def test_chat_local_tools_use_shared_session_when_optional_lab_cannot_load(mcp_session, monkeypatch):
    """Missing readers leave local tools callable through the same protocol and argument checks."""
    monkeypatch.setitem(sys.modules, 'makimonolib.jev_router', None)
    monkeypatch.setitem(CHAT._STATE, 'test_report', None)
    fetched, ran = [], []

    def offline(url):
        fetched.append(url)
        raise OSError('offline')

    run = CHAT._run_tool

    def observe(name, arguments, index, fetch):
        ran.append((name, arguments))
        return run(name, arguments, index, fetch)

    monkeypatch.setattr(CHAT, '_run_tool', observe)
    rpc = lambda message: CHAT.mcp_rpc(message, CHAT_INDEX, offline)
    listed = rpc({'jsonrpc': '2.0', 'id': 101, 'method': 'tools/list'})['result']['tools']
    assert fetched and CHAT._STATE['lab'] is False
    assert type(CHAT._STATE['session']) is CHAT.mcp_inprocess.Session
    assert [tool['name'] for tool in listed] == ['find', 'show', 'onto']
    call = lambda arguments: rpc({'jsonrpc': '2.0', 'id': 102, 'method': 'tools/call',
                                 'params': {'name': 'find', 'arguments': arguments}})
    result = call({'kind': 'onto'})['result']
    assert not result['isError'] and 'docs/graph.json' in result['content'][0]['text']
    assert call({'words': 'not an array'})['error']['code'] == -32602
    assert ran == [('find', {'kind': 'onto'})]
    route = CHAT.ask_route('find the files', offline)
    assert route['offered'] == ['find', 'show', 'onto'] and route['fallback_reason'] == 'no_backend'
    assert [tool['function']['name'] for tool in json.loads(CHAT.ask_tools(CHAT_INDEX, offline))] == route['offered']
    assert json.loads(CHAT.ask_call('find', '{"kind":"onto"}', CHAT_INDEX, offline))['ok']
    assert CHAT.ask_nli_hypotheses('/ask missing readers', offline) == 'null'
    assert '✅ 2 · ⚠️ 0 · ❌ 1' in CHAT.mcp_log()


def test_shared_python_room_setup_survives_an_unavailable_or_invalid_index(monkeypatch):
    for key in ('index', 'base', 'fetch'):
        monkeypatch.setitem(CHAT._STATE, key, None)
    monkeypatch.setattr(CHAT, '_fetch', lambda url: '{"files": [["Test", "record.json", 1]]}')
    assert CHAT.configure_url('https://site.test/index.json', 'https://site.test/') == '🔎 1 files'
    assert CHAT._STATE['index']['files'][0][0] == 'Test'
    monkeypatch.setattr(CHAT, '_fetch', lambda url: (_ for _ in ()).throw(OSError('offline')))
    assert CHAT.configure_url('https://site.test/index.json', 'https://site.test/') == '⏸ 索引なし'
    assert CHAT._STATE['index'] is None and CHAT._STATE['base'] == 'https://site.test/'


def test_chat_answers_every_command_from_the_fleets_modules():
    """💬 Each command is one Markdown reply built by markdown.py, ascii_artist or cli_args; /help lists them all."""
    say = lambda text: CHAT.respond(text, index={})
    assert all(f'`/{name}' in say('/help') for name in CHAT.COMMANDS)
    assert say('こんにちは') == say('/help')
    flow = say('/flow 入力, 履歴 > 圧縮 > 出力')
    assert '入力 + 履歴\n ↓\n圧縮' in flow and '```mermaid' in flow and 'S1 --> T0' in flow
    table = say('/table 道具,行数;markdown,7284')
    assert '| markdown | 7284 |' in table and '╭' in table
    assert '#   #' in say('/ascii HI') and '╭────╮' in say('/box hi')
    assert say('/box Format') == '```text\n╭────────╮\n│ Format │\n╰────────╯\n```'
    assert CHAT.reply_html('/BOX\t例えば\n<em>Format</em>') == (
        CHAT.aa.box_html('例えば\n<em>Format</em>')
    )
    assert CHAT.reply_html('/box') == CHAT.aa.box_html('💬')
    assert '🧭 見出し 1 · 🔗 リンク 1' in say('/md # A\n\n[x](https://example.com)')
    asked = CHAT.ask_html('<think>台帳を探す</think>**TaxOntOy**', 8, 2.0)        # 🤖 reasoning, when there is any, is quoted as 💭
    assert '<blockquote>' in asked and '💭 台帳を探す' in asked and '<strong>TaxOntOy</strong>' in asked and '4.0 tok/s' in asked
    html = CHAT.reply_html('/md <img src=x onerror=alert(1)> **b**')
    assert '<img' not in html and '&lt;img' in html and '<strong>b</strong>' in html


def test_chat_says_what_tool_is_open_beside_it():
    """📍 /here: the page tells what is open beside the chat with each message (its title, what it says of itself, its sections). The
    last told stays, /ask's system message carries it, and what the page tells is text: no markup, and only #links of the page."""
    place = {'name': 'gif', 'title': '🎞 GIF工房', 'about': ['画像を選ぶ → ▶ つくる → ⬇ 保存。', '<b>端末</b>の中だけで作る。'],
             'sections': [['えらぶ [1]', '#gif-part-1'], ['外へ', 'javascript:alert(1)']]}
    try:
        CHAT._STATE['place'] = None
        assert '分からない' in CHAT.respond('/here', index={}) and '道具が分からない' in CHAT.reply_html('/here', index={})
        told = CHAT.respond('/here', index={}, place=json.dumps(place, ensure_ascii=False))
        assert told.startswith('## 📍 🎞 GIF工房\n\n画像を選ぶ → ▶ つくる → ⬇ 保存。\n\nb 端末 /b の中だけで作る。\n\n☰ [えらぶ  1](#gif-part-1)\n\n'), told
        assert 'javascript' not in told and '<b>' not in CHAT.reply_html('/here', index={})
        assert CHAT.respond('/here', index={}) == told                                   # the last place told stays …
        system = json.loads(CHAT.ask_messages('/ask これの使い方は？', index={}))[0]['content']
        assert 'いま横で開いている道具（「これ」「この道具」はこれのこと）: 🎞 GIF工房 画像を選ぶ' in system and '- 見出し: えらぶ [1]' in system
        other = json.loads(CHAT.ask_messages('/ask これは？', index={}, place={'title': '🧾 テスト結果', 'about': []}))[0]['content']
        assert '🧾 テスト結果' in other and 'GIF工房' not in other                        # … until the page tells another
        fragment = '#part) [outside](https://example.test)'
        html = CHAT.reply_html('/here', index={}, place={'title': 'Fragment', 'sections': [['part', fragment], ['encoded', '#%E7%AB%A0']]})
        links = LinkParser()
        links.feed(html)
        assert links.links == [quote(fragment, safe='#%'), '#%E7%AB%A0']                # Markdown punctuation cannot create another link; encoded anchors stay encoded once
    finally:
        CHAT._STATE['place'] = None


def test_chat_typos_get_what_cli_args_suggests():
    """⌨️ A mistyped command, option or --kind gets "maybe you meant" from cli_args, shown as what to type."""
    assert '⌨️ もしかして `/flow`' in CHAT.respond('/flwo a > b', index={})
    assert '⌨️ もしかして `--kind`' in CHAT.respond('/find --kidn onto', index={})
    assert '⌨️ もしかして `--kind onto`' in CHAT.respond('/find --kind ont', index={})


def test_chat_finds_and_shows_json_and_jsonl_across_repositories():
    """🔎👀 /find (and plain words) search every recorded repository; /show reads the file at its commit into tables."""
    found = CHAT.respond('onto', index=CHAT_INDEX)
    assert 'docs/graph.json' in found and 'otl-relations.json' in found and '/blob/' + 'a' * 40 in found
    assert CHAT.kinds_of('TaxOntOy', 'package.json') == ['onto', 'config'] and CHAT.kinds_of('Aoi', 'x/units.jsonl') == ['jsonl']
    assert [path for _, path, _ in CHAT.find(CHAT_INDEX, kind='jsonl')] == ['examples/concepts.jsonl', 'cycles/c003/units.jsonl', 'cycles/c001/outputs/allocation.jsonl']
    assert 'Aoi' in CHAT.respond('Aoi jsonl', index=CHAT_INDEX) and 'onto' not in CHAT.respond('/find --repo Aoi', index=CHAT_INDEX).split('|', 5)[-1]
    graph = CHAT.respond('/show onto/docs/graph.json', index=CHAT_INDEX, fetch=_chat_fetch)
    assert '🧬 nodes **2**' in graph and '🧬 edges **1**' in graph and '`schema`' in graph
    jsonl = CHAT.respond('/show Aoi/cycles/c001/outputs/allocation.jsonl', index=CHAT_INDEX, fetch=_chat_fetch)
    assert '🧾 行 **2**' in jsonl and '| team | z |' in jsonl
    assert '🐘' in CHAT.respond('/show Aoi/cycles/c003/units.jsonl', index=CHAT_INDEX, fetch=lambda url: pytest.fail(url))
    assert '❓ 記録にない' in CHAT.respond('/show Aoi/nope.json', index=CHAT_INDEX)
    assert '⏸' in CHAT.respond('onto', index={}) and '⏸' in CHAT.respond('/mcp', index={})
    files = [['Fleet', 'deep/example.json', 10], ['Fleet', 'example.json', 20],
             ['Fleet', 'docs/EXAMPLE.JSON', 30], ['Other', 'example.json', 40],
             ['Fleet', 'data/例題[1].json', 50], ['Fleet', 'data/Straße.json', 60],
             ['Fleet', 'with space.json', 70], ['Fleet', 'data/line\nbreak.json', 80]]
    index = {'files': files}
    assert CHAT.find(index, ['FLEET', 'example']) == [tuple(files[i]) for i in (1, 0, 2)]
    assert CHAT.find(index, ['[1]'], repo='fLEEt', kind='data') == [tuple(files[4])]
    assert CHAT.find(index, ['例題']) == [tuple(files[4])]
    assert CHAT.find(index, ['.*']) == []
    assert CHAT.find(index, ['STRASSE']) == []  # /find preserves lower(), unlike JUnit's casefold().
    assert CHAT.find(index, ['straße']) == [tuple(files[5])]
    assert CHAT.find(index, [' ']) == [tuple(files[6])]
    assert CHAT.find(index, ['line\nbreak']) == [tuple(files[7])]
    assert CHAT.find(index, ['']) == CHAT.find(index)


def test_chat_canonical_ledger_uses_provider_once_and_ignores_old_paths(monkeypatch):
    monkeypatch.setitem(CHAT._STATE, 'concepts', None)
    parse, view = CHAT.otl.parse_concept_corpora, CHAT.otl.concept_view
    requests, parsed, views = [], [], []

    def provider(text):
        parsed.append(text)
        return parse(text)

    def project(corpora):
        views.append(list(corpora))
        return view(corpora)

    def unexpected_path(*args):
        pytest.fail('chat must not write a temporary ledger or use the path reader')

    def fetch(url):
        requests.append(url)
        return _chat_fetch(url)

    monkeypatch.setattr(CHAT.otl, 'parse_concept_corpora', provider)
    monkeypatch.setattr(CHAT.otl, 'concept_view', project)
    monkeypatch.setattr(CHAT.otl, 'read_concept_corpora', unexpected_path)
    old = ['OnTautoLogy', 'examples/concepts-20261115.json', 900]
    unrelated = ['Other', 'examples/concepts.jsonl', 100]
    index = CHAT_INDEX | {'files': [old, unrelated, *CHAT_INDEX['files']]}
    corpus = CHAT.concepts(index, fetch)
    assert corpus['concepts'] == CHAT_CONCEPTS['concepts']
    assert corpus['sources'] == ['OnTautoLogy/examples/concepts.jsonl@ddddddd#concepts-20261115']
    assert CHAT.concepts(index, fetch) is corpus
    assert requests == ['https://raw.githubusercontent.com/myon-bioinformatics/OnTautoLogy/' +
                        'd' * 40 + '/examples/concepts.jsonl']
    assert len(parsed) == 1 and isinstance(parsed[0], str)
    assert views == [['concepts-20261115']]
    assert CHAT.concepts(index | {'files': [old, unrelated]}, fetch) == {}
    assert CHAT.concepts(index | {'files': [['OnTautoLogy', 'examples/concepts.jsonl', CHAT.SHOW_MAX + 1]]}, fetch) == {}
    assert len(requests) == 1
    changed = index | {'commits': index['commits'] | {'OnTautoLogy': 'e' * 40}}
    assert CHAT.concepts(changed, fetch)['sources'][0].endswith('@eeeeeee#concepts-20261115')
    assert len(requests) == len(parsed) == len(views) == 2


@pytest.mark.parametrize('bad', ['duplicate-id', 'duplicate-key', 'bad-schema', 'missing-concepts', 'invalid-json', 'overlap'])
def test_chat_canonical_ledger_rejects_invalid_second_row_without_partial_cache(bad, monkeypatch):
    monkeypatch.setitem(CHAT._STATE, 'concepts', None)
    good = _concept_jsonl(('one', CHAT_CONCEPTS))
    second = {
        'duplicate-id': good,
        'overlap': _concept_jsonl(('two', CHAT_CONCEPTS)),
        'duplicate-key': '{"id":"two","id":"three","document":{}}\n',
        'bad-schema': _concept_jsonl(('two', {'schema': 'unrelated/1', 'concepts': {}})),
        'missing-concepts': _concept_jsonl(('two', {'schema': CHAT.otl.CONCEPT_SCHEMA})),
        'invalid-json': '{\n',
    }[bad]
    raw = [good + second]

    def fetch(_):
        return raw[0]

    assert CHAT.concepts(CHAT_INDEX, fetch) == {}
    assert CHAT._STATE['concepts'] is None
    raw[0] = good
    assert len(CHAT.concepts(CHAT_INDEX, fetch)['concepts']) == 6


def test_chat_public_ledger_preserves_all_85_concepts(monkeypatch):
    # Immutable provider fixture, checked out by the existing full CI job, not copied into Portfolio.
    ledger = ROOT / '.test-deps/OnTautoLogy/examples/concepts.jsonl'
    if not ledger.is_file():
        pytest.skip('requires the canonical OnTautoLogy #127 ledger checkout')
    pin = 'dab9c71f650c7a855dc2edaff54c41e4cc758013'
    monkeypatch.setitem(CHAT._STATE, 'concepts', None)
    monkeypatch.setitem(CHAT._STATE, 'guess', None)
    index = CHAT_INDEX | {'commits': CHAT_INDEX['commits'] | {'OnTautoLogy': pin},
                          'files': [['OnTautoLogy', 'examples/concepts.jsonl', ledger.stat().st_size]]}
    requests = []

    def fetch(url):
        requests.append(url)
        return ledger.read_text(encoding='utf-8')

    docs = CHAT.otl.read_concept_corpora(ledger)
    assert [len(doc['concepts']) for doc in docs.values()] == [43, 11, 31]
    corpus = CHAT.concepts(index, fetch)
    assert len(corpus['concepts']) == 85
    assert corpus['concepts'] == {name: body for doc in docs.values() for name, body in doc['concepts'].items()}
    assert corpus['similar'] == [pair for doc in docs.values() for pair in doc['similar']]
    assert corpus['names'] == {name: aliases for doc in docs.values() for name, aliases in doc.get('names', {}).items()}
    assert corpus['sources'] == [f'OnTautoLogy/examples/concepts.jsonl@{pin[:7]}#{ident}' for ident in docs]
    assert '🧬 **85** 概念' in CHAT.onto_reply('', index, fetch)
    for alias, name in [('Guitar', 'ギター'), ('human', '人間'), ('ramen', 'ラーメン'), ('🦅', '東北楽天ゴールデンイーグルス')]:
        reply = CHAT.onto_reply(alias, index, fetch)
        assert f'→ **{name}**' in reply, reply
    assert 'ギター' in ' '.join(CHAT.grounding('Guitar', index, fetch)['concepts'])
    assert 'Q1' in CHAT.guess_reply('', index, fetch)
    game, _ = CHAT._STATE['guess']
    assert set(game.candidates) == {name for name, body in corpus['concepts'].items()
                                     if (body.get('elements') if isinstance(body, dict) else body) is not None}
    assert len(requests) == 1 and requests[0].endswith(f'/{pin}/examples/concepts.jsonl')


def test_chat_onto_defines_concepts_and_looks_them_up_with_ontautology():
    """🧬 /onto: genus + differentia and the table against what is similar (OnTautoLogy's define_concepts), + for a reverse
    lookup (roundtrip_elements) with the element that would tell the rest apart, and "maybe" for a name the ledger lacks."""
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_chat_fetch)
    listing = say('/onto')
    assert '🧬 **6** 概念' in listing and 'ギター · ベース' in listing and 'OnTautoLogy/examples/concepts.jsonl@ddddddd#concepts-20261115' in listing
    guitar = say('/onto ギター')
    assert '### 🧬 ギター' in guitar and '**6弦標準** のもの' in guitar and '✅ これだけ' in guitar
    assert '| 🤝 ベース |' in guitar and '🔑 決め手（それだけで ギター）: 6弦標準' in guitar
    assert '⚠️ 3 つ（ウクレレ・ギター・ベース）' in say('/onto 撥弦 + フレット') and '`/onto 撥弦 + フレット + 4弦標準`' in say('/onto 撥弦 + フレット')
    assert '✅ **ギター** だけ' in say('/onto 撥弦 + 6弦標準')
    assert '⌨️ もしかして: `/onto バイオリン`' in say('/onto バイオリ') and '🫥' in say('/onto 楽器 + 赤色')
    assert '🏷 guitar → **ギター**' in say('/onto guitar') and '### 🧬 ギター' in say('/onto ギタ')      # 🏷 the ledger's names
    assert '### 🧬 🍄 マリオ' in say('/onto Mario') and '❓ 台帳にない' in say('/onto スーパーマリオ') and '❓' in say('/onto 類似')
    assert '→ **ルイージ**' in say('/onto 👻\ufe0f') and '### 🧬 👻 ルイージ' in say('/onto 👻')      # 🏷 絵文字略称, the strongest wins
    assert '🏷 👻 → **ルイージ**（同じ） · ほかに `/onto マリオ`（代用）' in say('/onto 👻')
    assert '🏷 **🎩** は 2 つ: `/onto マリオ` · `/onto ルイージ`' in say('/onto 🎩') and '### 🧬 🍄 マリオ' in say('/onto マリオ')
    assert '⏸' in CHAT.respond('/onto ギター', index={})


def test_chat_guess_finds_every_concept_by_yes_and_no():
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_chat_fetch)
    for target, body in CHAT_CONCEPTS['concepts'].items():
        elements = body['elements'] if isinstance(body, dict) else body
        reply = say('/guess')
        for _ in range(10):
            element = re.search(r'『\*\*(.+?)\*\*』', reply)
            if element is None:
                break
            reply = say('y' if element.group(1) in elements else 'n')
        face = {'マリオ': '🍄 ', 'ルイージ': '👻 '}.get(target, '')
        assert f'候補は **{face}{target}**' in reply and '🎯 それは' not in reply
        assert f'🎯 それは **{face}{target}**' in say('y')
    assert '🔎' in say('y')
    first = say('/guess')
    assert '❔' in say('?') and '`y`（はい）' in say('/guess maybe') and 'おしまい' in say('/guess stop')
    assert 'Q1' in first and '🔎' in say('n')


@pytest.mark.parametrize('final_answer', ['n', '?'])
def test_chat_guess_rejects_an_unknown_with_identical_features(final_answer):
    corpus = {'schema': CHAT_CONCEPTS['schema'], 'concepts': {'うどん': ['麺']},
              'broader': {'麺': ['食品']}, 'maybe': {'うどん': ['小麦']}}

    def fetch(_):
        return _concept_jsonl(('one', corpus))

    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=fetch)
    assert CHAT.concepts(CHAT_INDEX, fetch)['maybe'] == {'うどん': ['小麦']}
    assert '食品' in say('/guess')
    assert '麺' in say('?')
    prompt = say('y')
    assert '候補は **うどん**' in prompt and '🎯 それは' not in prompt
    assert '確認できなかった' in say(final_answer)
    assert '🔎' in say('y')


def test_chat_runs_olnm_to_list_read_and_calculate():
    """🧷 /olnm runs olnm.py itself: sections, search, "maybe you meant", a one-liner's definition and the calculator; running
    a one-liner stays in the terminal, with the one-line install."""
    say = lambda text: CHAT.respond(text, index={})
    first = say('/olnm')
    assert '🧷 **OLNM**' in first and '`git`' in first and 'OneLaunchNumerousModules/HEAD/olnm.py' in first
    assert 'uvtest' in say('/olnm like uvtets') and 'git push' in say('/olnm show gp') and 'git push' in say('/olnm gp')
    assert '= **42**' in say('/olnm calc 6 mul 7') and '⚠️ ZeroDivisionError' in say('/olnm calc 1/0')
    assert '🌿 gs' in say('/olnm ls git') and 'jsonf' in say('/olnm grep json')
    assert '❓ そのワンライナーはない' in say('/olnm show gpp') and 'gp' in say('/olnm show gpp')
    assert 'git push' in say('/olnm run gp') and '▶️ `olnm doctor` は端末で' in say('/olnm doctor')


def test_chat_ask_stands_on_readme_summaries_concepts_and_files():
    """🤖 /ask's system message carries what the question names: repositories (by name, capitals or summary words, with their
    README summary), the ledger's concepts (by name or 🏷 alias, as genus + differentia) and the recorded files — and stays short."""
    ask = lambda text: json.loads(CHAT.ask_messages(text, CHAT_INDEX, _chat_fetch))
    system, user = ask('/ask OTL と baseball の Guitar は？')
    assert user == {'role': 'user', 'content': 'OTL と baseball の Guitar は？'}
    content = system['content']
    assert ('関係しそうなリポジトリ（README の要約）:\n- OnTautoLogy（OTL）: Stdlib-only Python graphlib knowledge graph.\n'
            '- Aoi: Hypothesis-driven baseball analytics.\n- TaxOntOy（TOO）: TaxOntOy: Taxonomy × Ontology\n') in content   # OTL is in its file
    assert '- ギター: 弦楽器・楽器 のうち、6弦標準 のもの（似たもの: ウクレレ・バイオリン・ベース）' in content
    assert 'リポジトリ: Aoi, OnTautoLogy, onto, TaxOntOy' in content and '記録にあるファイル: TaxOntOy/otl-relations.json' in content
    found = CHAT.grounding('マリオとルイージの違い、オントロジーの台帳はどこ？', CHAT_INDEX, _chat_fetch)
    assert found['concepts'] == ['🍄 マリオ: ゲームキャラクター・帽子 のうち、兄 のもの（似たもの: ルイージ）',
                                 '👻 ルイージ: ゲームキャラクター・帽子 のうち、弟 のもの（似たもの: マリオ）']
    assert [c.split(':')[0] for c in CHAT.grounding('🎩 って誰？', CHAT_INDEX, _chat_fetch)['concepts']] == ['🍄 マリオ', '👻 ルイージ']
    assert 'onto/docs/graph.json' in found['files'] and [r.split('（')[0].split(':')[0] for r in found['repos']] == ['TaxOntOy', 'onto']
    quiet = CHAT.grounding('MAIN の話', CHAT_INDEX, _chat_fetch)                 # AI is not in MAIN, nothing is named
    assert quiet['repos'] == [] and quiet['concepts'] == [] and quiet['files'] == []
    assert CHAT.abbr('PySaiyanWeBoo') == 'PSWB' and CHAT.abbr('Aoi') == '' and CHAT.abbr('CaChereCyCle') == 'CCCC'
    assert len(CHAT.ask_messages('/ask ' + ' '.join(['ギター マリオ ルイージ ベース OTL onto Aoi'] * 3), CHAT_INDEX, _chat_fetch)) < 2400
    assert 'リポジトリ' not in json.loads(CHAT.ask_messages('/ask', {}))[0]['content'].split('。')[-1]


@pytest.mark.parametrize(('errors', 'note'), [({}, ''), ({'Aoi': 'truncated_tree'}, '部分取得 1 件'),
                                            ({'Broken': 'unavailable'}, '取得不可 1 件'), (None, '取得範囲は未記録')])
def test_chat_empty_search_distinguishes_index_coverage(errors, note):
    index = {'commits': {} if errors == {'Broken': 'unavailable'} else {'Aoi': 'b' * 40}, 'files': []}
    if errors is not None:
        index['scan_errors'] = errors
    for query in ('/find never-matches', 'never-matches'):
        reply = CHAT.respond(query, index=index)
        assert '0 件（索引内）' in reply
        assert ('⚠️' in reply) is bool(note)
        assert note in reply
    assert '索引を記録していない' in CHAT.respond('/find', index={})


@needs_lab
def test_chat_mcp_server_speaks_json_rpc_with_the_labs_tools(mcp_session, monkeypatch):
    """🔌 The page's MCP server answers JSON-RPC 2.0 as the lab's /mcp does: initialize, the initialized notification (no reply),
    ping, tools/list (the lab's FastMCP Wikipedia catalog, its PokéAPI reader, this chat's find · show · onto) and tools/call — an
    unknown tool or arguments against the inputSchema are -32602 errors, a tool that fails is a result with isError."""
    lab = CHAT._lab(_lab_fetch)
    assert lab and CHAT.mcp_inprocess.__name__ == 'mcp_inprocess'
    shared_rpc, delegated = CHAT.mcp_inprocess.Session.rpc, []

    def observe(session, message):
        delegated.append(message)
        return shared_rpc(session, message)

    monkeypatch.setattr(CHAT.mcp_inprocess.Session, 'rpc', observe)
    rpc = lambda message: CHAT.mcp_rpc(message, CHAT_INDEX, _lab_fetch)
    init = rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                'params': {'protocolVersion': CHAT.mcp_inprocess.PROTOCOL, 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}}})
    assert init['result']['protocolVersion'] == CHAT.mcp_inprocess.PROTOCOL and init['result']['capabilities'] == {'tools': {'listChanged': False}}
    assert rpc('{"jsonrpc": "2.0", "method": "notifications/initialized"}') is None
    assert rpc({'jsonrpc': '2.0', 'id': 2, 'method': 'ping'})['result'] == {}
    listed = rpc({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/list'})['result']['tools']
    catalog = json.loads((LAB_CHECKOUT / 'deploy/wikipedia-mcp/catalog.generated.json').read_text(encoding='utf-8'))['tools']
    assert [t['name'] for t in listed] == [t['name'] for t in catalog] + ['fetch_pokemon', *['fetch_oembed', 'search_wikidata', 'fetch_wikidata_entity', 'search_uniprot', 'fetch_github_repo'], 'find', 'show', 'onto']
    assert [t['inputSchema'] for t in listed[:len(catalog)]] == [t['inputSchema'] for t in catalog]   # 📚 the lab's, not a copy
    call = lambda name, args: rpc({'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}})
    ditto = call('fetch_pokemon', {'name': 'Ditto'})['result']
    assert not ditto['isError'] and '# ditto (#132)' in ditto['content'][0]['text'] and '| imposter | yes |' in ditto['content'][0]['text']
    assert ditto['structuredContent']['schema'] == 'pokeapi-pokemon/1' and 'markdown' not in ditto['structuredContent']   # 🧱 the record
    article = call('fetch_wikipedia_article', {'title': 'Exampleville'})['result']
    wiki = article['structuredContent']                                       # 📚 the lab's result as data, Markdown to read
    assert wiki['canonical_title'] == 'Exampleville' and wiki['extract'].startswith('Exampleville is a mock municipality')
    assert article['content'][0]['text'].startswith('### 📚 Exampleville (en)\n\n- Exampleville\n  - Geography') and '    - Climate' in article['content'][0]['text']
    section = call('fetch_wikipedia_section', {'title': 'Exampleville', 'heading': 'Geography'})['result']
    assert section['content'][0]['text'].startswith('## Geography\n\nExample Region') and section['structuredContent']['sections'][0]['heading'] == 'Geography'
    assert call('fetch_wikipedia_section', {'title': 'Exampleville'})['result']['content'][0]['text'].startswith('- Exampleville\n- Geography')
    found = call('find', {'kind': 'onto'})['result']
    assert not found['isError'] and 'docs/graph.json' in found['content'][0]['text']
    missing = call('fetch_pokemon', {'name': 'missingno'})['result']
    assert missing['isError'] and 'HTTP 404' in missing['content'][0]['text']
    assert call('fetch_wikipedia_artcle', {})['error'] == {'code': -32602, 'message': 'Unknown tool: fetch_wikipedia_artcle',
                                                           'data': {'did_you_mean': 'fetch_wikipedia_article'}}
    bad = call('fetch_wikipedia_article', {'title': 3, 'x': 1})['error']
    assert bad['code'] == -32602 and set(bad['data']['problems']) == {'arguments.title: string ではない（int）', 'arguments.x: 広告にない引数'}
    assert rpc({'jsonrpc': '2.0', 'id': 5, 'method': 'resources/list'})['error']['code'] == -32601
    assert rpc('{nope')['error']['code'] == -32700 and rpc({'id': 6})['error']['code'] == -32600
    trace = CHAT._STATE['trace']
    assert len(delegated) == 15
    assert CHAT._shared_session(CHAT_INDEX, _lab_fetch) is CHAT._STATE['session']
    assert [row['event'] for row in trace].count('mcp/request') == 15 and [row['event'] for row in trace].count('mcp/response') == 14


OPEN_API_ANSWERS = {    # 🌐 what each keyless API answers (its documented shape, cut down), by a piece of the request URL
    'oembed-providers@': [{'provider_name': 'YouTube', 'endpoints': [{'schemes': ['https://youtu.be/*'], 'url': 'https://www.youtube.com/oembed'}]},
                          {'provider_name': 'Vimeo', 'endpoints': [{'schemes': ['https://vimeo.com/*'], 'url': 'https://vimeo.com/api/oembed.{format}'}]}],
    'https://vimeo.com/api/oembed.json?': {'type': 'video', 'title': 'A Vimeo video', 'author_name': 'Someone', 'author_url': '', 'width': 640, 'height': 360},
    'https://www.youtube.com/oembed?': {'title': 'A video', 'author_name': 'A channel', 'author_url': 'https://www.youtube.com/@a', 'type': 'video',
                                        'thumbnail_url': 'https://i.ytimg.com/vi/x/hqdefault.jpg', 'thumbnail_width': 480, 'thumbnail_height': 360,
                                        'provider_name': 'YouTube', 'html': '<iframe src="https://www.youtube.com/embed/x"></iframe>'},
    'action=wbsearchentities': {'search': [{'id': 'Q6607', 'label': 'ギター', 'description': '弦楽器'}]},
    'props=labels%7Cdescriptions%7Caliases%7Cclaims': {'entities': {'Q6607': {
        'labels': {'ja': {'value': 'ギター'}}, 'descriptions': {'ja': {'value': '弦楽器'}}, 'aliases': {'ja': [{'value': 'Guitar'}]},
        'claims': {'P31': [{'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'id': 'Q1798603'}}}}],
                   'P279': [{'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'id': 'Q1063767'}}}},
                            {'mainsnak': {'snaktype': 'somevalue'}}]}}}},
    'props=labels&': {'entities': {'Q1798603': {'labels': {'en': {'value': 'type of musical instrument'}}},
                                   'Q1063767': {'labels': {'ja': {'value': '撥弦楽器'}}}}},
    'https://rest.uniprot.org/uniprotkb/search?': {'results': [{
        'primaryAccession': 'P69905', 'proteinDescription': {'recommendedName': {'fullName': {'value': 'Hemoglobin subunit alpha'}}},
        'organism': {'scientificName': 'Homo sapiens'}, 'genes': [{'geneName': {'value': 'HBA1'}}, {'geneName': {'value': 'HBA2'}}],
        'sequence': {'length': 142}}]},
    'https://api.github.com/repos/myon-bioinformatics/ONTO': {
        'full_name': 'myon-bioinformatics/ONTO', 'html_url': 'https://github.com/myon-bioinformatics/ONTO', 'description': 'ontology index',
        'language': 'Python', 'topics': ['ontology'], 'stargazers_count': 3, 'forks_count': 0, 'open_issues_count': 1, 'archived': False,
        'license': {'spdx_id': 'MIT'}, 'pushed_at': '2026-11-28T00:00:00Z'}}


@needs_lab
def test_chat_mcp_wraps_keyless_apis_into_markdown_and_records(mcp_session):
    """🌐 The lab's keyless readers (adapters/keyless.py) are tools of the page's MCP server; the page fetches what they ask for:
    🔗 oEmbed (the provider from oembed.com's registry by the shape of the URL), 🕸️ Wikidata (search, and an item with what it is an instance and a subclass of, labelled by a second
    request), 🧬 UniProt, 🐙 GitHub — each a Markdown table to read and its record as structuredContent; a bad argument stops
    before any request, and the lab's BROWSER_BLOCKED providers are not listed."""
    asked = []

    def fetch(url):
        if url.startswith('lab/'):
            return _lab_fetch(url)
        asked.append(url)
        return json.dumps(next(answer for piece, answer in OPEN_API_ANSWERS.items() if piece in url))
    call = lambda name, args, part='result': CHAT.mcp_rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}},
                                                         CHAT_INDEX, fetch)[part]
    CHAT._STATE['lab'] or CHAT._lab(fetch)
    CHAT._STATE['lab']['keyless']._REGISTRY.clear()                            # 📇 the registry is read once per page
    video = call('fetch_oembed', {'url': 'https://youtu.be/x'})
    assert asked[-2:] == [CHAT._STATE['lab']['keyless'].OEMBED_PROVIDERS, 'https://www.youtube.com/oembed?url=https%3A%2F%2Fyoutu.be%2Fx&format=json']
    assert video['content'][0]['text'].startswith('### 🔗 [A video](https://youtu.be/x) — YouTube') and 'html' not in video['structuredContent']
    assert video['structuredContent'] | {} == {'schema': 'oembed/1', 'url': 'https://youtu.be/x', 'provider': 'YouTube', 'type': 'video', 'title': 'A video',
                                              'author_name': 'A channel', 'author_url': 'https://www.youtube.com/@a', 'provider_name': 'YouTube',
                                              'thumbnail_url': 'https://i.ytimg.com/vi/x/hqdefault.jpg', 'thumbnail_width': 480, 'thumbnail_height': 360,
                                              'width': None, 'height': None}
    vimeo = call('fetch_oembed', {'url': 'https://vimeo.com/1'})                 # 🔗 another provider, by its scheme; the registry once
    assert asked[-1] == 'https://vimeo.com/api/oembed.json?url=https%3A%2F%2Fvimeo.com%2F1&format=json' and asked.count(asked[-3]) == 1
    assert vimeo['structuredContent']['provider'] == 'Vimeo' and '640×360' in vimeo['content'][0]['text']
    assert 'no oEmbed provider' in call('fetch_oembed', {'url': 'https://example.com/x'})['content'][0]['text']
    found = call('search_wikidata', {'query': 'ギター'})
    assert 'origin=%2A' in asked[-1] and 'language=ja' in asked[-1] and '| [Q6607](https://www.wikidata.org/wiki/Q6607) | ギター | 弦楽器 |' in found['content'][0]['text']
    item = call('fetch_wikidata_entity', {'id': 'q6607'})
    assert asked[-1].endswith('ids=Q1063767%7CQ1798603&props=labels&languages=ja%7Cen&format=json&origin=%2A')   # 🏷️ one request for the labels
    assert item['structuredContent']['instance_of'] == [{'id': 'Q1798603', 'label': 'type of musical instrument'}]  # (en when ja is missing)
    assert item['structuredContent']['subclass_of'] == [{'id': 'Q1063767', 'label': '撥弦楽器'}] and item['structuredContent']['aliases'] == ['Guitar']
    assert '| P279 subclass of | 撥弦楽器 (Q1063767) |' in item['content'][0]['text']
    protein = call('search_uniprot', {'query': 'hemoglobin', 'size': 3})
    assert 'size=3' in asked[-1] and 'fields=accession%2Cprotein_name' in asked[-1]
    assert '| [P69905](https://www.uniprot.org/uniprotkb/P69905) | Hemoglobin subunit alpha | Homo sapiens | HBA1, HBA2 | 142 |' in protein['content'][0]['text']
    repo = call('fetch_github_repo', {'repo': 'https://github.com/myon-bioinformatics/ONTO/'})
    assert asked[-1] == 'https://api.github.com/repos/myon-bioinformatics/ONTO' and repo['structuredContent']['stars'] == 3
    assert '| Python | 3 | 0 | 1 | MIT | 2026-11-28 |' in repo['content'][0]['text']
    before = len(asked)
    bad = [call('fetch_oembed', {'url': 'javascript:alert(1)'}, 'error'), call('fetch_wikidata_entity', {'id': 'Q0; drop'}, 'error'),
           call('fetch_github_repo', {'repo': '../../users/x'}, 'error')]
    assert [r['data']['problems'] for r in bad] == [['arguments.url: ^https?://[^\\s/]+/\\S*$ の形ではない'], ['arguments.id: Q42 の形ではない'],
                                                           ['arguments.repo: OWNER/NAME の形ではない']] and len(asked) == before   # 🧩 the schema's pattern; no request
    listed = {t['name'] for t in CHAT.server_tools(fetch).values()}
    assert set(CHAT._STATE['lab']['keyless'].TOOLS) <= listed and not any('niconico' in t or 'pixiv' in t for t in listed)


@needs_lab
def test_chat_mcp_command_lists_calls_and_logs(mcp_session, monkeypatch):
    """🔌 /mcp is a client of that server: tools/list with ⚖️ Jev's family of each tool, one tools/call (✅, ⚠️ isError, ❌ an
    error), and /mcp log — the requests by method, the outcomes, Jev's decisions and the last rows of the JSONL trace."""
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_lab_fetch)
    assert '🧾 まだ記録がない' in say('/mcp log')
    listed = say('/mcp')
    assert '| `fetch_pokemon` | pokeapi | name |' in listed and '| `find` | github | — |' in listed and '| `onto` | — | word |' in listed
    ok = say('/mcp fetch_pokemon {"name": "ditto"}')
    assert ok.startswith('### 🔌 ✅ tools/call') and '"method": "tools/call"' in ok and '| hp | 48 |' in ok
    assert 'string ではない' in say('/mcp fetch_wikipedia_article {"title": 3}') and '❌' in say('/mcp fetch_wikipedia_article {}')
    assert 'もしかして fetch_wikipedia_article' in say('/mcp fetch_wikipedia_artcle {}')
    assert '⚠️ isError' in say('/mcp fetch_pokemon {"name": "missingno"}')
    assert 'JSON ではない' in say('/mcp fetch_pokemon {name}')
    log = say('/mcp log')
    assert 'initialize 1 · notifications/initialized 1 · tools/list 1 · tools/call 5' in log and '✅ 1 · ⚠️ 1 · ❌ 3' in log, log
    assert '```jsonl\n{"event": "mcp/' in log and log.count('\n{"event"') == 8                # 🧾 the last 8 rows
    monkeypatch.setitem(CHAT._STATE, 'lab', False)                        # ⏸ no lab: this chat's own tools
    assert '`fetch_pokemon`' not in say('/mcp') and '⏸ MAKIMONO の追加ツールを読めない' in say('/mcp') and '`onto`' in say('/mcp')


WORDS = {   # 🗣️ /mcp in words → the tool and its arguments (🏷️ named, ⚖️ Jev, 🧩 a shaped argument)
    'ditto のポケモン': ('fetch_pokemon', {'name': 'ditto'}, '⚖️ Jev'), 'ポケモンのditto': ('fetch_pokemon', {'name': 'ditto'}, '⚖️ Jev'),
    'pokemon ditto': ('fetch_pokemon', {'name': 'ditto'}, '🏷️ 名指し'),
    'https://youtu.be/x の題名': ('fetch_oembed', {'url': 'https://youtu.be/x'}, '🏷️ 名指し · 🧩 形'),
    'この動画は？https://vimeo.com/1': ('fetch_oembed', {'url': 'https://vimeo.com/1'}, '🏷️ 名指し · 🧩 形'),
    'Q6607 って何': ('fetch_wikidata_entity', {'id': 'Q6607'}, '既定の順 · 🧩 形'),
    'ギターをwikidataで探して': ('search_wikidata', {'query': 'ギター', 'lang': 'ja'}, '🏷️ 名指し'),
    '東京タワーについて調べて': ('fetch_wikipedia_article', {'title': '東京タワー', 'lang': 'ja'}, '⚖️ Jev'),
    'wikipedia 君の名は': ('fetch_wikipedia_article', {'title': '君の名は', 'lang': 'ja'}, '🏷️ 名指し'),     # 🈁 a は of the title stays
    'github myon-bioinformatics/Ironmate': ('fetch_github_repo', {'repo': 'myon-bioinformatics/Ironmate'}, '🏷️ 名指し · 🧩 形'),
    'P53 タンパク質': ('search_uniprot', {'query': 'P53'}, '🏷️ 名指し')}


@needs_lab
def test_chat_mcp_takes_words_without_json_or_quotes(mcp_session):
    """🗣️ /mcp without JSON: a tool's name and its values (key=値, an enum's value, the rest for the required arguments; quotes
    optional, 「」 too; numbers by the schema; Japanese sets lang), or a sentence — the tool it names, or ⚖️ Jev offers, or the one
    whose shaped argument (a pattern) a word fits, its free argument what is left once the naming words and particles go. The
    reply says which and shows the JSON-RPC it sent; /ask's route stays."""
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_lab_fetch)
    tools = CHAT.server_tools(_lab_fetch)
    loose = lambda name, raw: CHAT.mcp_inprocess.loose_arguments(tools[name]['inputSchema'], raw)
    assert loose('fetch_wikipedia_article', 'New York lang=en') == {'title': 'New York', 'lang': 'en'}
    assert loose('fetch_wikipedia_section', '「東京タワー」 heading＝歴史') == {'title': '東京タワー', 'heading': '歴史'}
    assert loose('search_uniprot', 'hemoglobin size=3') == {'query': 'hemoglobin', 'size': 3}
    assert loose('find', 'onto') == {'kind': 'onto'} and loose('find', 'otl json repo=Aoi') == {'repo': 'Aoi', 'words': ['otl', 'json']}
    CHAT._STATE['route'] = {'offered': ['find']}
    assert {sentence: CHAT._shared_session(fetch=_lab_fetch).from_words(sentence) for sentence in WORDS} == WORDS
    assert CHAT._STATE['route'] == {'offered': ['find']} and CHAT._shared_session(fetch=_lab_fetch).from_words('ポケモン') is None
    ok = say('/mcp ditto のポケモン')
    assert ok.startswith('### 🔌 ✅ tools/call\n\n🗣️ → `fetch_pokemon`（⚖️ Jev）') and '"arguments": {"name": "ditto"}' in ok and '| hp | 48 |' in ok
    assert '"arguments": {"title": "東京タワー", "lang": "ja"}' in say('/mcp fetch_wikipedia_article 東京タワー')
    assert 'Q42 の形ではない' in say('/mcp fetch_wikidata_entity Q0') and say('/mcp ポケモン').startswith('🤔')
    assert '⚖️ **pokeapi ' in say('/mcp log')                                  # 🧾 Jev's decisions on the sentences join the trace


def test_chat_triages_a_pasted_failure_and_hands_it_to_ask(monkeypatch):
    """🧯 /triage runs Err-o-RoadRunner's triage on a traceback, a JUnit XML or an Actions log, without the facts of the machine
    it runs on (they would describe the page); a JUnit report points to 🧾 テスト結果, and /ask gets the facts and hints."""
    monkeypatch.setitem(CHAT._STATE, 'triage', None)
    reply = CHAT.respond("/triage Traceback (most recent call last):\n  File \"app.py\", line 3, in <module>\n"
                         "ModuleNotFoundError: No module named 'numpy'", index={})
    assert '- python exception type: ModuleNotFoundError' in reply and "web search keywords: ModuleNotFoundError No module named 'numpy'" in reply
    assert 'environment variable' not in reply and 'python version' not in reply and 'exit code' not in reply
    assert '[💬 横断チャット](#chat)' not in reply                                               # 🧾 only for a JUnit report
    junit = CHAT.respond('/triage <?xml version="1.0"?><testsuite tests="1" failures="1"><testcase classname="tests.test_a" name="t">'
                         '<failure message="assert 1 == 2">E   assert 1 == 2</failure></testcase></testsuite>', index={})
    assert '- junit failures: 1' in junit and 'junit.xml' not in junit and '[💬 横断チャット](#chat)' in junit
    system = json.loads(CHAT.ask_messages('/ask この失敗は？', {}))[0]['content']
    assert 'FOUND: junit failures: 1' in system and 'HINT: junit framework guess: pytest/python' in system and 'NOT FOUND' not in system
    assert '❓' in CHAT.respond('/triaeg x', index={}) and '`/triage`' in CHAT.respond('/triaeg x', index={})
    assert '🧯' in CHAT.respond('/triage', index={})
    monkeypatch.setitem(CHAT._STATE, 'triage', None)
    assert '直前の 🧯 triage' not in json.loads(CHAT.ask_messages('/ask この失敗は？', {}))[0]['content']


@needs_lab
def test_chat_ask_offers_what_jev_picks_and_calls_through_mcp(mcp_session, monkeypatch):
    """⚖️ /ask asks the lab's Jev router which tools to offer — one family's when it is confident (wikipedia, pokeapi, github →
    find · show), none for a confident no-tool, every tool on a low confidence — and offers them from tools/list. A call runs as
    tools/call only when offered, within ASK_CALLS, with JSON arguments the server's schema check passes; ⚖️ and the 🔧 trail
    stand above the answer and every decision joins the trace."""
    offered = lambda question: (CHAT.ask_messages(question, CHAT_INDEX, _lab_fetch),
                                [t['function']['name'] for t in json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch))])[1]
    assert offered('/ask ditto の種族値は？') == ['fetch_pokemon']
    assert offered('/ask Exampleville をウィキペディアで') == ['fetch_wikipedia_article', 'fetch_wikipedia_section', 'search_wikidata', 'fetch_wikidata_entity']
    assert offered('/ask TaxOntOy って何？') == [] and '呼んでよい' not in json.loads(CHAT.ask_messages('/ask TaxOntOy って何？', CHAT_INDEX, _lab_fetch))[0]['content']
    assert offered('/ask 調べて') == ['fetch_wikipedia_article', 'fetch_wikipedia_section', 'fetch_pokemon', *['fetch_oembed', 'search_wikidata', 'fetch_wikidata_entity', 'search_uniprot', 'fetch_github_repo'], 'find', 'show', 'onto']
    assert offered('/ask オントロジーの台帳はどのリポジトリ？') == ['fetch_github_repo', 'find', 'show']
    assert offered('/ask この動画は？ https://youtu.be/x') == ['fetch_oembed']                        # 🔗 a cue (a URL) where Jev says none
    assert offered('/ask ヘモグロビンのタンパク質は？') == ['search_uniprot']
    system = json.loads(CHAT.ask_messages('/ask オントロジーの台帳はどのリポジトリ？', CHAT_INDEX, _lab_fetch))[0]['content']
    assert '道具（fetch_github_repo・find・show）を呼んでよい' in system
    call = lambda name, args: json.loads(CHAT.ask_call(name, args, CHAT_INDEX, _lab_fetch))
    found = call('find', '{"kind": "onto"}')
    assert found['ok'] and found['call'] == 'find {"kind": "onto"}' and 'docs/graph.json' in found['result']
    assert call('fetch_pokemon', '{"name": "ditto"}')['result'] == '❌ 渡していない道具'
    assert '1 つの質問につき 2 回まで' in call('show', '{"target": "onto/docs/graph.json"}')['result']
    page = CHAT.ask_html('答え', 3, 1.0)
    assert '⚖️ Jev github → <code>fetch_github_repo</code> · <code>find</code> · <code>show</code>' in page
    assert page.index('🔧 ✅ <code>find {"kind": "onto"}</code>') < page.index('🔧 ❌ <code>fetch_pokemon {"name": "ditto"}</code>') < page.index('答え')
    CHAT.ask_messages('/ask ditto の種族値は？', CHAT_INDEX, _lab_fetch)
    assert 'string ではない' in call('fetch_pokemon', '{"name": 3}')['result'] and 'JSON ではない' in call('fetch_pokemon', '{name}')['result']
    CHAT.ask_messages('/ask ditto の種族値は？', CHAT_INDEX, _lab_fetch)
    ditto = call('fetch_pokemon', {'name': 'ditto'})
    assert ditto['ok'] and len(ditto['result']) <= CHAT.ASK_RESULT and ditto['result'].startswith('# ditto (#132)')
    kept = lambda: (list(CHAT._STATE['trace']), CHAT._STATE['route'], list(CHAT._STATE['calls']))
    before = kept()                                                       # 🔥 the page reads an /ask's start ahead: nothing of it is kept
    assert json.loads(CHAT.ask_messages('/ask', CHAT_INDEX, _lab_fetch, trace=False))[0]['role'] == 'system' and kept() == before
    routes = [row for row in CHAT._STATE['trace'] if row['event'] == 'jev/route_decision']
    assert {row['prob_source'] for row in routes} == {'keyword'} and routes[0]['tool_family'] == 'pokeapi'
    assert [row['question'] for row in routes if row['fallback_reason'] == 'low_confidence'] == ['調べて']
    assert '⚖️ **pokeapi 3 · wikipedia 1 · none 4 · ⏸ low_confidence 1 · github 2**' in CHAT.respond('/mcp log', index=CHAT_INDEX)
    monkeypatch.setitem(CHAT._STATE, 'lab', False)                        # ⏸ no lab: this chat's own tools, Jev not asked
    assert offered('/ask ditto の種族値は？') == ['find', 'show', 'onto'] and CHAT._STATE['route']['fallback_reason'] == 'no_backend'
    assert '⚖️ Jev ⏸ no_backend' in CHAT.ask_html('答え', 3, 1.0)


@needs_lab
def test_chat_optional_nli_judge_shares_the_mcp_tool_contract(mcp_session):
    assert json.loads(CHAT.ask_nli_hypotheses('/ask ポケモンのタイプ', _lab_fetch)) == {}
    question = '/ask ピカチュウのタイプは？'
    prompts = json.loads(CHAT.ask_nli_hypotheses(question, _lab_fetch))
    assert {'wikipedia', 'pokeapi', 'github', 'oembed', 'uniprot', 'none'} == prompts.keys()
    assert CHAT._STATE['route'] is None and not CHAT._STATE['trace']
    scores = dict.fromkeys(prompts, 0.1) | {'pokeapi': 0.8}
    messages = json.loads(CHAT.ask_messages(question, CHAT_INDEX, _lab_fetch, nli_scores=json.dumps(scores)))
    assert '道具（fetch_pokemon）' in messages[0]['content']
    assert [tool['function']['name'] for tool in json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch))] == ['fetch_pokemon']
    assert '⚖️ NLI pokeapi' in CHAT.ask_html('答え', 3, 1.0)
    assert not json.loads(CHAT.ask_call('find', '{}', CHAT_INDEX, _lab_fetch))['ok']
    CHAT.ask_messages(question, CHAT_INDEX, _lab_fetch)
    assert json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch)) == []
    scores = dict.fromkeys(prompts, 0.1) | {'github': 0.8}
    CHAT.ask_messages('/ask TaxOntOy って何？', CHAT_INDEX, _lab_fetch,
                      nli_scores=json.dumps(scores))
    assert [tool['function']['name'] for tool in json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch))] == [
        'fetch_github_repo', 'find', 'show',
    ]
    assert '⚖️ NLI github' in CHAT.ask_html('答え', 3, 1.0)


def test_shared_junit_summary_search_is_deterministic_and_never_exposes_payload(monkeypatch, mcp_session):
    monkeypatch.setitem(CHAT._STATE, 'test_report', None)
    monkeypatch.setitem(CHAT._STATE, 'lab', False)
    monkeypatch.setitem(CHAT._STATE, 'place', None)
    assert 'まだテスト結果を共有していません' in CHAT.respond('/test-results timeout')
    assert 'test_results' not in CHAT.server_tools()
    counts = dict.fromkeys(CHAT._REPORT_COUNTS, 0) | {'passed': 7, 'failed': 2, 'error': 1}
    failures = [['suite', 'TestTimeout', 'failure'], ['suite', 'test_null', 'failure'], ['suite', 'Boundary', 'error']]
    report = {'counts': counts, 'failures': failures, 'failure_count': 3, 'raw_xml': 'UNSHARED_RAW_XML'}
    assert CHAT.attach_test_report(json.dumps(report))
    answer = CHAT.respond('/test-results TIMEOUT')
    assert '成功 7' in answer and 'TestTimeout' in answer and 'test_null' not in answer and 'UNSHARED_RAW_XML' not in answer
    assert '0 件一致' in CHAT.respond('/test-results missing')
    assert CHAT._STATE['test_report'] == {'counts': counts, 'failures': failures, 'failure_count': 3}
    assert 'test_results' in CHAT.server_tools()
    assert 'TestTimeout' in CHAT._run_tool('test_results', {'query': 'timeout'}, None, None)[0]
    monkeypatch.setitem(CHAT._STATE, 'triage', ['UNRELATED_TRIAGE'])
    messages = json.loads(CHAT.ask_messages('/ask このテスト結果の不具合がわかる？', index={}))
    assert messages[-1]['content'] == 'このテスト結果の不具合がわかる？'
    system = messages[0]['content']
    assert '共有済みテスト結果: 失敗・エラー 3件' in system and '原因は断定せず' in system
    assert 'UNSHARED_RAW_XML' not in system and 'UNRELATED_TRIAGE' not in system
    assert 'test_results' in {tool['function']['name'] for tool in json.loads(CHAT.ask_tools(index={}))}
    # An offline fallback offers all tools; that alone must not replace an unrelated log with the saved report.
    other = json.loads(CHAT.ask_messages('/ask この例外を説明して', index={}, place={'name': 'chat'}))[0]['content']
    assert '共有済みテスト結果' not in other and 'UNRELATED_TRIAGE' in other
    assert not CHAT.attach_test_report(json.dumps({'counts': counts, 'failures': [row + ['raw'] for row in failures], 'failure_count': 3}))
    failures = [['Straße', '例題[1]', 'failure'], ['other', '例題[1]', 'error']]
    counts = dict.fromkeys(CHAT._REPORT_COUNTS, 0) | {'failed': 1, 'error': 1}
    assert CHAT.attach_test_report(json.dumps({'counts': counts, 'failures': failures, 'failure_count': 2}))
    assert '1 件一致' in CHAT.test_results_reply('  STRASSE\t[1]  ')
    assert 'Straße' in CHAT.test_results_reply('  STRASSE\t[1]  ')
    assert 'other' not in CHAT.test_results_reply('  STRASSE\t[1]  ')
    assert '2 件一致' in CHAT.test_results_reply('例題')
    assert '0 件一致' in CHAT.test_results_reply('.*')
    assert '2 件一致' in CHAT.test_results_reply(' \t\n ')
    assert '160文字まで' in CHAT.test_results_reply('x' * 161)


def test_the_test_report_shares_only_its_summary_for_chat_consultation():
    report = shell_panel('chat')
    screen = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    assert '<section id="test-report"' not in screen and '#test-report' not in screen
    assert not hasattr(PAGES, 'report_page') and not hasattr(PAGES, 'REPORT_SHARE_JS')
    assert 'chat-share-test-report' not in PAGES.CHAT_JS
    assert report.count('data-chat-report>') == 1 and report.count('data-report-input ') == 1
    assert 'data-report-chat-share' in report and '原文は共有しません' in report and '不具合を相談' in report
    assert 'data-report-triage' not in report
    assert 'pswbReport.junitReport(input, false)' in PAGES.CHAT_JS
    assert 'pswbReport.reportRead(' not in PAGES.CHAT_JS
    assert '<p class="ui-report-status ui-muted" role="status" aria-live="polite" data-report-chat-status>' in report
    assert 'attach_test_report' in PAGES.CHAT_JS and 'await chat.say("/test-results")' in PAGES.CHAT_JS
    assert 'if (!box.value.trim()) box.value = "/ask このテスト結果の不具合がわかる？"' in PAGES.CHAT_JS


def test_chat_compresses_with_talkcompress_and_markdown(monkeypatch):
    """🗂 TalkCompress's compressor (fetched once, here a stand-in) and markdown.py's compact_llm_output."""
    import types
    monkeypatch.setitem(CHAT._STATE, 'talkcompress', types.SimpleNamespace(compress=lambda text: text.replace('As soon as possible', 'ASAP')))
    reply = CHAT.respond('/compress As soon as possible, please.', index={'commits': {'TalkCompress': 'd' * 40}})
    assert 'ASAP, please.' in reply and 'ShorthandSessionEdge @ ddddddd' in reply and '📏 **' in reply
    monkeypatch.setitem(CHAT._STATE, 'talkcompress', None)
    monkeypatch.setitem(CHAT._STATE, 'fetch', lambda url: (_ for _ in ()).throw(OSError(url)))
    monkeypatch.setitem(sys.modules, 'shorthand_session_edge', None)          # not importable here
    assert '⏸ TalkCompress を読めない（OSError）' in CHAT.respond('/compress a\n\n\n\nb', index={})


def test_chat_record_indexes_every_repository_and_the_page_runs_the_pinned_modules(tmp_path, monkeypatch):
    """💬 --record (the chat card's record) records observed paths and scan errors, the lab's advertised tools and TalkCompress's files;
    the page carries chat.py and exactly the installed markdown / ascii_artist / cli_args, and an index of every example."""
    import gh_identity

    root = tmp_path / 'root'
    (root / 'api').mkdir(parents=True)
    names = ('TalkCompress', 'MAKIMONO', 'onto', 'Empty', 'BrokenHead', 'BrokenTree', 'InvalidTree')
    (root / 'api/repos.json').write_text(json.dumps({'repos': [{'name': n, **({'description': '', 'readmeSummary': '📘 [Guide](https://x.test/)  for  ' + 'x' * 200} if n == 'onto' else {})} for n in names] + [{'name': 'Old', 'archived': True}]}))
    trees = {'onto': [('docs/graph.json', 120), ('README.md', 9)], 'TalkCompress': [('x.jsonl', 3)],
             'MAKIMONO': [('fixtures/prompt_experiments/a.json', 50), ('fixtures/other.json', 2)], 'Empty': []}
    requests = []

    def head(repository):
        if repository.endswith('BrokenHead'):
            raise OSError('unreachable')
        return 'e' * 40

    def open_tree(method, path, *, timeout, transport):
        name = path.split('/')[2]
        assert method == 'GET' and transport == 'urllib'
        if path == f'repos/{PAGES.OWNER}/{name}/commits/{"e" * 40}':
            requests.append((name, 'commit'))
            return {'sha': 'e' * 40, 'commit': {'tree': {'sha': 'b' * 40}}}
        assert path == f'repos/{PAGES.OWNER}/{name}/git/trees/{"b" * 40}?recursive=1'
        requests.append((name, 'tree'))
        if name == 'BrokenTree':
            raise gh_identity.Error('transport_error')
        if name == 'InvalidTree':
            return {'sha': 'b' * 40, 'tree': []}  # no completeness claim
        directories = { '/'.join(path.split('/')[:i])
                        for path, _ in trees[name] for i in range(1, len(path.split('/'))) }
        return {'sha': 'b' * 40,
                'tree': [{'type': 'tree', 'mode': '040000', 'sha': 'c' * 40, 'path': path}
                         for path in sorted(directories)] +
                        [{'type': 'blob', 'mode': '100644', 'sha': 'd' * 40, 'path': path, 'size': size}
                         for path, size in trees[name]],
                'truncated': name == 'onto'}

    monkeypatch.setattr(gh_identity, 'request', open_tree)
    raw_calls = []
    def raw(repository, commit, path):
        raw_calls.append((repository, commit, path))
        return f'# {path}'.encode()
    lines = PAGES.record_chat(tmp_path / 'site', root, head=head, raw=raw)
    assert requests == [(name, phase) for name in names if name != 'BrokenHead'
                        for phase in ('commit', 'tree')]
    assert lines == [f'💬 4 repositories · 4 JSON/JSONL · 🔌 MAKIMONO ✅ {CHAT.LAB_COMMIT[:7]} · 🗂 TalkCompress ✅ eeeeeee', '⚠️ onto: truncated_tree',
                     '⏸ BrokenHead: OSError', '⏸ BrokenTree: Error', '⏸ InvalidTree: Error']
    index = json.loads((tmp_path / 'site/media/chat/index.json').read_text())
    assert [row[:2] for row in index['files']] == [['TalkCompress', 'x.jsonl'], ['MAKIMONO', 'fixtures/other.json'],
                                                   ['MAKIMONO', 'fixtures/prompt_experiments/a.json'], ['onto', 'docs/graph.json']]
    assert 'tools' not in index and set(index['commits']) == set(names[:4])
    assert index['lab_commit'] == CHAT.LAB_COMMIT
    assert index['commits']['MAKIMONO'] != index['lab_commit']
    assert [(commit, path) for repository, commit, path in raw_calls if repository == 'myon-bioinformatics/MAKIMONO'] == [(CHAT.LAB_COMMIT, path) for path in CHAT.LAB]
    lab = tmp_path / 'site/media/chat/lab'                                  # 🔌 the code the page's MCP server runs, at that commit
    assert sorted(str(f.relative_to(lab)) for f in lab.rglob('*') if f.is_file()) == sorted(CHAT.LAB)
    assert (lab / 'makimonolib/jev_router.py').read_text() == '# makimonolib/jev_router.py'
    assert index['repos'] == {'onto': ('📘 Guide for ' + 'x' * 200)[:159] + '…'}           # 🤖 README summaries for /ask, links as their text
    assert index['scan_errors'] == {'onto': 'truncated_tree', 'BrokenHead': 'unavailable', 'BrokenTree': 'unavailable',
                                    'InvalidTree': 'unavailable'}
    say = lambda query: CHAT.respond(query, index=index, fetch=lambda url: pytest.fail(url))
    assert '部分取得 1 件・取得不可 3 件' in say('/find graph') and 'docs/graph.json' in say('/find graph')
    assert '部分取得 1 件' in say('/find missing --repo ONTO') and '取得不可' not in say('/find missing --repo ONTO')
    assert '取得不可 1 件' in say('/find --repo brokentree')
    assert say('/find --repo Empty') == '🔎 📦 Empty: 0 件（索引内）'
    assert '索引の対象外' in say('/find --repo Old')
    assert '部分取得 1 件' in say('/show onto/missing.json')
    assert '取得不可 1 件' in say('/show BrokenTree/missing.json')
    assert '⚠️' not in say('/show Empty/missing.json')
    assert all((tmp_path / 'site/media/chat/talkcompress' / name).is_file() for name in CHAT.TALKCOMPRESS)

    page = shell_panel('chat')                                                       # 💬 a #panel of the one screen
    sources = json.loads((SITE / PAGES.CHAT_SOURCES).read_text(encoding='utf-8'))       # 🐍 fetched when the chat opens
    import importlib.util as util
    files = lambda n: ({f'{n}/{f.name}': f for f in Path(util.find_spec(n).origin).parent.glob('*.py')}     # 📦 errlib/: a package
                       if util.find_spec(n).submodule_search_locations else {f'{n}.py': Path(util.find_spec(n).origin)})
    assert sources == {'chat.py': (ROOT / 'scripts/chat.py').read_text(encoding='utf-8'),
                       **{name: f.read_text(encoding='utf-8') for n in CHAT.MODULES for name, f in files(n).items()}}
    assert {'errlib/triage.py', 'errlib/__init__.py', 'errlib/junit_redact.py'} <= set(sources)
    assert sources['xprobe.py'] == (ROOT / 'vendor/xprobe.py').read_text(encoding='utf-8')
    screen = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')                   # 💬 the chat is the header's: what answers is the screen's, once
    assert screen.count('id="chat-config"') == 1 and screen.rstrip().endswith(PAGES.CHAT_JS + '</script></body></html>')
    assert 'data-ui-chat' not in page and '<a class="ui-button" href="#tools-chat">💬 チャットを開く</a>' in page   # 📇 the panel is the index, and the way to the chat
    assert '<section class="ui-chat" id="tools-chat" data-ui-chat' in screen.split('<div class="ui-world-side">', 1)[1].split('<section id="home"', 1)[0]
    config = json.loads(re.search(r'id="chat-config">(.*?)</script>', screen).group(1))
    assert config == {'runtime': CHAT.RUNTIME, 'index': '../media/chat/index.json', 'base': '../media/chat/',
                      'sources': 'chat/sources.json', 'nli': 'vendor/pswb/js/nli-judge.js'}
    assert 'id="chat-sources"' not in page
    assert all(html_escape(example) in page for _, _, _, examples in CHAT.COMMANDS.values() for example in examples)
    assert page.count('class="ui-card ui-step"') == sum(len(c[3]) for c in CHAT.COMMANDS.values()) + len(CHAT.TYPOS)
    assert '💬chat-slot' not in page and not (SITE / 'tools/chat/index.html').exists()
    front = (SITE / 'index.html').read_text(encoding='utf-8')
    assert 'id="chat"' in front and './tools/#chat' in front and 'Markdown 道具箱' not in front
    assert not (SITE / 'tools/demos/chat.html').exists() and not (SITE / 'tools/demos/index.html').exists()   # 💬 one card, one address; no 🤖 stubs list


def html_escape(text):
    from html import escape
    return escape(text)


STORIES = 'https://huggingface.co/ggml-org/models/resolve/main/tinyllamas/stories260K.gguf'   # 🤖 1.2 MB, for /ask in tests
# 🔧 wllama's place in a test of the tool pass: the first completion calls an advertised tool and one that is not, the second answers
TOOL_ENGINE = """export class Wllama {
  async loadModelFromUrl() {}
  getLoadedContextInfo() { return {n_ctx: 2048, n_ctx_train: 32768}; }
  isMultithread() { return false; }
  isSupportWebGPU() { return false; }
  async createChatCompletion(o) {
    (globalThis.engineCalls ??= []).push(JSON.parse(JSON.stringify({messages: o.messages, tools: (o.tools ?? []).map((t) => t.function.name),
                                                                     choice: o.tool_choice ?? null, stream: !!o.stream})));
    if (!o.stream) return {choices: [{message: {role: 'assistant', content: '', tool_calls: [
      {id: 'c1', type: 'function', function: {name: 'find', arguments: '{"kind": "onto"}'}},
      {id: 'c2', type: 'function', function: {name: 'delete_repo', arguments: '{}'}}]}}], usage: {completion_tokens: 12}};
    o.onData({choices: [{delta: {content: '台帳は onto の docs/graph.json'}}]});
  }
}"""


def test_chat_in_chromium_with_pyodide_and_a_gif():
    """💬 In Chromium, Pyodide runs chat.py: typed and tapped commands, a typo, MCP, the cross-repo index, /show, 🧯 /triage
    (Err-o-RoadRunner), 🧾 → 💬 (the test report shares only its summary with the chat), the 📇 index's 💬 button, raw HTML stays text, and
    🤖 /ask runs llama.cpp (wllama) in the page — on a 1.2 MB model in place of the real one; 🔌 /mcp talks to the page's MCP
    server (the lab's code; PokéAPI from its fixture), and ⚖️ Jev narrows what /ask offers, the calls a model makes going through
    it (an engine that answers with tool calls stands in for the model there).
    Pyodide and wllama come from jsDelivr; CHAT_MIRROR=DIR serves them from DIR/pyodide/ and DIR/wllama/ (the esm folder), the model
    from DIR/model.gguf and TalkCompress's files from DIR/talkcompress/ (then /compress runs it). Frames go to
    test-results/chat/chat-conversation-<UTC>.gif."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    import base64, os
    from btk import serve_static

    mirror = Path(os.environ['CHAT_MIRROR']) if os.environ.get('CHAT_MIRROR') else None
    cors = {'access-control-allow-origin': '*', 'access-control-expose-headers': 'content-length, content-range, etag'}
    kinds = {'.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json'}

    def route(r):
        url = r.request.url
        for key in ('pyodide', 'wllama'):
            if url.startswith(CHAT.RUNTIME[key]):
                if not mirror:
                    return r.continue_()
                name = url[len(CHAT.RUNTIME[key]):].split('?')[0]
                return r.fulfill(path=str(mirror / key / name), headers={'content-type': kinds.get(Path(name).suffix, 'application/octet-stream'), **cors})
        if url.startswith(CHAT.RUNTIME['model']):
            if mirror:
                return r.fulfill(path=str(mirror / 'model.gguf'), headers={'content-type': 'application/octet-stream', **cors})
            response = r.fetch(url=STORIES)
            return r.fulfill(response=response, headers={**response.headers, **cors})
        if url.startswith('https://raw.githubusercontent.com/'):
            return r.fulfill(body=_chat_fetch(url), headers=cors)
        answer = next((answer for piece, answer in OPEN_API_ANSWERS.items() if piece in url), None)
        if answer is not None:                                             # 🌐 a keyless API, answered with CORS as it does
            return r.fulfill(body=json.dumps(answer), content_type='application/json', headers=cors)
        if url.startswith(CHAT.POKEAPI.format(name='')) and LAB_CHECKOUT.exists():   # 🐾 PokéAPI answered from the lab's fixture
            try:
                return r.fulfill(body=_lab_fetch(url), content_type='application/json', headers=cors)
            except OSError:
                return r.fulfill(status=404, body='', headers=cors)
        return r.abort()

    def local_media(r):
        name = r.request.url.split('/media/chat/', 1)[1]
        if name == 'index.json':
            index = CHAT_INDEX | {'scan_errors': {'onto': 'truncated_tree', 'Broken': 'unavailable'}}
            return r.fulfill(body=json.dumps(index), content_type='application/json')
        if mirror and name.startswith('talkcompress/') and (mirror / name).is_file():
            return r.fulfill(path=str(mirror / name))
        if name.startswith('lab/') and (LAB_CHECKOUT / name[4:]).is_file():   # 🔌 the lab's code, as record_chat copies it
            return r.fulfill(path=str(LAB_CHECKOUT / name[4:]))
        return r.fulfill(status=404, body='')

    with serve_static(SITE) as origin:
        base, frames, errors = f'{origin}/', [], []
        with sync_api.sync_playwright() as playwright:
            try:
                browser = ui.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f'Chromium is not installed: {exc}')
            context = browser.new_context(viewport={'width': 640, 'height': 800})
            context.route(lambda url: url.startswith('https://'), route)      # (a 'https://**' glob misses the dynamic import)
            context.route(lambda url: '/media/chat/' in url, local_media)      # the context's routes reach wllama's workers too
            # Capture only the proposed handoff at the Worker boundary, not other conversation traffic.
            context.add_init_script(r'''
                globalThis.sharedReportPayloads = [];
                const post = Worker.prototype.postMessage;
                Worker.prototype.postMessage = function (message, ...args) {
                    if (Array.isArray(message) && message[1] === "attach_test_report")
                        globalThis.sharedReportPayloads.push(JSON.parse(message[2][0]));
                    return post.call(this, message, ...args);
                };
            ''')
            model_requests = []
            context.on('request', lambda request: model_requests.append(request.url)
                       if request.url.startswith(CHAT.RUNTIME['model']) else None)
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base + 'tools/#chat')                                   # 🧰 the one screen's chat panel
            page.wait_for_function('() => document.documentElement.dataset.chatReady === "true"', timeout=180_000)
            status = page.locator('[data-chat-status]').text_content()
            assert status.startswith('✅ 🐍 3.') and '🔎 6 files' in status, status
            frames.append((page.screenshot(), '💬 ' + status))
            bot = page.locator('[data-chat-who="bot"]')

            def say(text, expect, *, tap=None, done=None):
                count = bot.count()
                if tap:
                    page.locator(tap).click()
                else:
                    page.fill('[data-chat-input]', text)
                    page.press('[data-chat-input]', 'Enter')
                # 💬 PySaiyanWeBoo's chat shows ⏳ at once and turns ➤ back on when the answer is in
                page.wait_for_function('n => document.querySelectorAll("[data-chat-who=bot]").length > n'
                                       ' && !document.querySelector("[data-chat-send]").disabled', arg=count, timeout=300_000)
                if done:
                    page.wait_for_function('t => document.querySelector("[data-chat-who=bot]:last-child").textContent.includes(t)',
                                           arg=done, timeout=300_000)
                reply = bot.last.inner_text()
                assert expect in reply, (text, reply)
                frames.append((page.screenshot(), f'💬 {text or tap}'[:120]))
                return reply

            say('/flow 入力 > 圧縮 > 出力', 'flowchart TB')
            say('/flwo a', 'もしかして /flow')
            say('', '/mcp', tap='.ui-chat-chips [data-chat-say="/help"]')                   # ❓ a chip of the header's chat: what it answers
            page.goto(base + 'tools/#gif')                                                  # 📍 the chat comes along to another tool: what is this one?
            here = say('', '📍 🎞 GIF工房', tap='.ui-chat-chips [data-chat-say="/here"]')
            card = next(card for card in PAGES._front_module().PORTAL if card.get('id') == 'gif')   # … what its card says of it
            assert card['text'].split('。')[0] in here and page.evaluate('uiViews.current') == 'gif', here
            say('/mcp', 'fetch_pokemon')                                                    # 🔌 the page's MCP server
            say('/mcp fetch_pokemon {"name": "ditto"}', 'imposter')
            say('/mcp Q6607 って何', '撥弦楽器')                               # 🗣️ in words; 🕸️ two requests from the page (the item, its labels)
            say('/mcp log', 'tools/call 2')
            assert '部分取得 1 件・取得不可 1 件' in say('onto', 'docs/graph.json')
            assert '部分取得 1 件' in say('/find missing --repo onto', '0 件（索引内）')
            assert '取得不可 1 件' in say('/find --repo Broken', '0 件（索引内）')
            assert '⚠️' not in say('/find missing --repo Aoi', '0 件（索引内）')
            say('/show onto/docs/graph.json', '🧬 nodes 2')
            say('/onto ギター', '6弦標準')                                     # 🧬 OnTautoLogy (ontautology.py) in Pyodide
            for final_answer, expected in [('n', '確認できなかった'), ('y', '🎯 それは ギター')]:
                question = say('/guess', 'Q1')
                for _ in range(10):
                    if '候補は ギター' in question:
                        break
                    element = re.search(r'『(.+?)』', question).group(1)
                    question = say('y' if element in CHAT_CONCEPTS['concepts']['ギター']['elements'] else 'n', 'Q')
                assert '候補は ギター' in question and '🎯 それは' not in question
                say(final_answer, expected)
            say('/olnm calc 6 mul 7', '42')                                  # 🧷 OLNM (olnm.py) in Pyodide
            say('/olnm show gp', 'git push')
            say("/triage Traceback (most recent call last):\n  File \"app.py\", line 3, in <module>\nKeyError: 'x'",
                'python exception type: KeyError')                                    # 🧯 Err-o-RoadRunner's triage in the page
            compress = mirror and (mirror / 'talkcompress').is_dir()
            say('/compress As soon as possible, please send me the report.', 'ASAP' if compress else '⏸ TalkCompress')
            say('/md <img src=x onerror="window.pwned=1"> **ok**', '<img src=x')
            assert page.evaluate('() => window.pwned') is None and bot.last.locator('img').count() == 0
            # 🧾 A real pasted JUnit report is only shared after an explicit click, and without
            # raw input, failure text or hashes. No model is needed for either lookup.
            page.goto(base + 'tools/#chat')
            header = page.locator('.ui-chrome [data-menu=chat]')
            page.click('.ui-chrome [data-chat-shut]')
            page.locator('[data-chat-report] > summary').click()
            report_xml = ('<?xml version="1.0"?><testsuite name="RAW_SUITE_SENTINEL" tests="3" failures="2">'
                          '<testcase classname="tests.chat" name="TestTimeout"><failure message="MESSAGE_SENTINEL">'
                          'STACK_SENTINEL</failure></testcase><testcase classname="tests.chat" name="UnrelatedFailure">'
                          '<failure message="OTHER_SENTINEL"/></testcase><testcase name="TestPassed"/></testsuite>')
            old_history = json.dumps({'version': 1, 'messages': [
                {'who': 'you', 'text': 'OLD_CONVERSATION_SENTINEL', 'at': '2026-12-01T00:00:00.000Z'},
            ]})
            page.evaluate("(value) => localStorage.setItem('ui-chat:tools-chat', value)", old_history)
            page.locator('[data-report-input]').fill(report_xml)
            assert page.evaluate('globalThis.sharedReportPayloads') == []
            assert not header.evaluate('(e) => e.open')
            header.locator(':scope > summary').click()
            say('/test-results timeout', 'まだテスト結果を共有していません')
            assert page.evaluate('globalThis.sharedReportPayloads') == []
            page.click('.ui-chrome [data-chat-shut]')
            say('', '共有したテスト結果', tap='[data-report-chat-share]')
            page.wait_for_function('() => document.querySelector("[data-chat-input]").value === "/ask このテスト結果の不具合がわかる？"')
            assert not page.locator('[data-report-triage]').count() and model_requests == []
            reply = say('/test-results TIMEOUT', 'TestTimeout')
            assert '1 件一致' in reply and 'UnrelatedFailure' not in reply
            assert header.locator('[data-chat-export]').count() == 0
            assert page.evaluate("Object.keys(localStorage).filter(key => key.startsWith('ui-chat:'))") == ['ui-chat:tools-chat']
            assert page.evaluate("localStorage.getItem('ui-chat:tools-chat')") == old_history
            assert page.evaluate('globalThis.sharedReportPayloads') == [{
                'counts': {'passed': 1, 'failed': 2, 'skipped': 0, 'xfailed': 0, 'xpassed': 0, 'error': 0},
                'failures': [['tests.chat', 'TestTimeout', 'failure'], ['tests.chat', 'UnrelatedFailure', 'failure']],
                'failure_count': 2,
            }]
            assert page.evaluate('location.hash') == '#chat' and model_requests == []
            page.click('.ui-chrome [data-chat-shut]')
            # Even a complete non-XML event stream is outside the report contract.
            events = [
                {'type': 'suite', 'suite': {'id': 1, 'path': 'test/report_test.dart'}},
                {'type': 'testStart', 'test': {'id': 2, 'suiteID': 1, 'name': 'UnsupportedReport'}},
                {'type': 'testDone', 'testID': 2, 'result': 'failure'},
                {'type': 'done', 'success': False},
            ]
            for invalid in ('\n'.join(json.dumps(event) for event in events), '<testsuite>'):
                page.locator('[data-report-input]').fill(invalid)
                page.locator('[data-report-chat-share]').click()
                assert '共有していません' in page.locator('[data-report-chat-status]').inner_text()
                assert page.locator('[data-report-input]').input_value() == invalid
                assert len(page.evaluate('globalThis.sharedReportPayloads')) == 1
                assert not header.evaluate('(e) => e.open')
            header.locator(':scope > summary').click()
            assert 'TestTimeout' in say('/test-results TIMEOUT', 'TestTimeout')
            assert model_requests == [] and page.evaluate('location.hash') == '#chat'
            page.goto(base + 'tools/#chat')
            asked = say('/ask TaxOntOy って何？', 'tok/s', done='tok/s')                 # 🤖 llama.cpp answered in the page
            assert '🤖 ' + CHAT.RUNTIME['model'].rsplit('/', 1)[-1] in asked and ' tokens · ' in asked, asked
            page.goto(base + 'tools/#chat')                                # 📇 the index: it is under the open chat on this narrow window, so ✕;
            page.click('.ui-chrome [data-chat-shut]')                      # a step's 💬 button opens the chat again and sends
            page.select_option('select[data-ui-choice]', '1')               # 🎨 ASCII art
            frames.append((page.screenshot(), '📇 索引 · 🎨 ASCII art'))
            say('', 'cross-repo chat', tap='.ui-step [data-chat-say^="/box"]')
            for label in ('Format', '例えば'):
                say(f'/box {label}', label)
                box = bot.last.locator('.ascii-artist-box')
                assert box.inner_text() == label
                assert box.evaluate("(box) => getComputedStyle(box).borderStyle") == 'solid'
            assert page.evaluate("document.querySelector('.ui-chrome [data-menu=chat]').open") and errors == [], errors
            tooled = context.new_page()                                            # 🔧 an engine that answers with tool calls
            tooled.route(lambda url: url.startswith(CHAT.RUNTIME['wllama'] + 'index.js'), lambda r: r.fulfill(
                content_type='text/javascript', headers=cors, body=TOOL_ENGINE))
            tooled.on('pageerror', lambda error: errors.append(str(error)))
            tooled.goto(base + 'tools/#chat')
            tooled.wait_for_function('() => document.documentElement.dataset.chatReady === "true"', timeout=180_000)
            tooled.fill('[data-chat-input]', '/ask オントロジーの台帳はどのリポジトリ？')         # ⚖️ Jev: github → find · show
            tooled.press('[data-chat-input]', 'Enter')
            tooled.wait_for_function('() => document.querySelector("[data-chat-who=bot]:last-child")?.textContent.includes("tok/s")',
                                     timeout=300_000)
            answer = tooled.locator('[data-chat-who="bot"]').last.inner_text()
            assert '⚖️ Jev github → fetch_github_repo · find · show' in answer and '🔧 ✅ find {"kind": "onto"}' in answer, answer
            assert '🔧 ❌ delete_repo {}' in answer and '台帳は onto' in answer, answer
            first, final = tooled.evaluate('globalThis.engineCalls')
            assert first['tools'] == ['fetch_github_repo', 'find', 'show'] and first['choice'] == 'auto' and not first['stream']
            results = [m['content'] for m in final['messages'] if m['role'] == 'tool']
            assert 'docs/graph.json' in results[0] and '渡していない道具' in results[1] and final['choice'] == 'none', final
            frames.append((tooled.screenshot(), '⚖️ Jev → 🔌 MCP find'))
            assert errors == [], errors
            recorder = browser.new_page()
            recorder.set_content(ui.gif_recorder_document())
            recorder.evaluate('o => { window.rec = new UiGif.Recorder(o); }', {'width': 640, 'height': 800, 'caption': 32})
            recorder.evaluate('items => rec.add(items)', [{'png': base64.b64encode(png).decode('ascii'), 'caption': caption,
                                                           'ok': True, 'delay': 1200} for png, caption in frames])
            gif = base64.b64decode(recorder.evaluate('() => rec.encodeBase64({})')['gif'])
            browser.close()
    target = ui.gif_targets(ROOT / 'test-results' / 'chat', ['chat-conversation'], run_details=['timestamp'])
    target['chat-conversation'].write_bytes(gif)
    assert gif[:6] == b'GIF89a'

def test_documents_of_the_site_manifest_become_sections_of_the_front_page(tmp_path):
    """📄 site.xml orders built-in sections and reviewed Markdown on the same page."""
    from xml.etree import ElementTree as ET
    front = _front()
    page = front.document()
    assert '<section id="weekly" class="container document" aria-label="🗓️ 週次ノート">' in page and '<h2>🗓️ 週次ノート</h2>' in page
    assert '<h2>📊 日ごと</h2>' in page and '@@DOCUMENTS@@' not in page and 'weekly-markdown' not in page
    two = front.documents_html(ROOT, [{'id': 'weekly', 'title': '🗓️ 週次ノート', 'source': 'docs/weekly-view.md'},
                                      {'id': 'ssot', 'title': '📚 SSOT', 'source': 'docs/ssot.md', 'note': 'a <note>'}])
    assert two.count('<article class="document-markdown">') == 2 and '<section id="ssot" class="container document"' in two
    assert '<p class="section-sub">a &lt;note&gt;</p>' in two and two.count('section-sub') == 1
    assert front.documents_html(ROOT, []) == ''
    for bad in ({'id': 'weekly'}, [{'id': 'Weekly', 'title': 't', 'source': 'docs/ssot.md'}], [{'id': 'a', 'title': 't', 'source': 'docs/ssot.md', 'url': 'x'}],
                [{'id': 'a', 'title': 't', 'source': 'docs/ssot.md'}] * 2, [{'id': 'a', 'title': '', 'source': 'docs/ssot.md'}]):
        with pytest.raises(ValueError):
            front.documents_html(ROOT, bad)
    # Move the document before the built-in sections and intro after them, without changing Python.
    layout = ET.parse(ROOT / 'site.xml').getroot()
    layout[:] = [layout[-1], *layout[1:-1], layout[0]]
    layout.set('defaultViewMode', 'markdown')
    (tmp_path / 'site.xml').write_text(ET.tostring(layout, encoding='unicode'), encoding='utf-8')
    for name in ('profile.json', 'projects.json', 'api/repos.json', 'docs/weekly-view.md', 'docs/intro.md', 'docs/intro.ja.md'):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / name).read_bytes())
    reordered = front.document(tmp_path)
    ids = [node.attrib['id'] for node in layout]
    offsets = [reordered.index(f'<section id="{key}"') for key in ids]
    assert offsets == sorted(offsets)
    config = json.loads(re.search(r'id="page-data">(.*?)</script>', reordered, re.S)[1])
    assert config['defaultViewMode'] == 'markdown'


@pytest.mark.parametrize('change', ['duplicate', 'unknown', 'missing', 'document-id', 'source', 'nested', 'mode', 'too-many'])
def test_site_manifest_rejects_invalid_sections(tmp_path, change):
    from xml.etree import ElementTree as ET
    layout = ET.parse(ROOT / 'site.xml').getroot()
    if change == 'duplicate':
        layout.append(ET.Element('section', id='profile'))
    elif change == 'unknown':
        layout[0].set('id', 'missing-renderer')
    elif change == 'missing':
        layout.remove(layout[0])
    elif change == 'document-id':
        layout[-1].set('id', 'projects')
    elif change == 'source':
        del layout[-1].attrib['source']
    elif change == 'nested':
        ET.SubElement(layout[0], 'section', id='profile')
    elif change == 'mode':
        layout.set('defaultViewMode', 'unknown')
    else:
        for i in range(8):
            layout.append(ET.Element('document', id=f'extra-{i}', title='Extra', source='docs/weekly-view.md'))
    (tmp_path / 'site.xml').write_text(ET.tostring(layout, encoding='unicode'), encoding='utf-8')
    with pytest.raises(ValueError):
        front = _front()
        _mode, entries = front.site_layout(tmp_path)
        front.documents_html(ROOT, [entry for kind, entry in entries if kind == 'document'])


def test_the_front_page_carries_the_shared_header_side_and_foot():
    """🧰 The front page has the parts every tool page has (add_site_chrome): the board reads its description, 🔗 its links, no 🏠
    (it is the home), ☰ ⋯ at the side, and the foot with 🚪 every tool, 🐦 X and 📦 its own size; its old nav, contact and footer are gone."""
    import re
    page = (SITE / 'index.html').read_text(encoding='utf-8')
    body = re.search(r'<body[^>]*>', page)
    assert page[body.end():].startswith('<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome lang="en" data-words="')   # 🌐 an English page: its chrome starts in English
    assert page.count('<div class="ui-chrome') == 1 and page.count('<div class="ui-door-foot">') == 1 and 'class="ui-world-home"' not in page
    board = page[body.end():page.index('<nav class="ui-world-tools">')]
    assert '>MYON<' in board and 'Bioinformatics → Security/Backend engineer.' in board and 'Practical CLI and browser tools in Python' in board
    assert all(href in page for href in ('https://github.com/myon-bioinformatics', 'https://lit.link/myon123', 'https://linktr.ee/myon123'))
    size = re.search(r'<span class="ui-door-size"[^>]*>📦 (\d+) KB</span>', page)
    assert size and abs(int(size[1]) - len(page.encode('utf-8')) / 1024) <= 1 and 'href="https://twitter.com/myonitbusiness"' in page
    assert '<nav class="nav">' not in page and 'site-footer"' not in page and '📬 Contact' not in page
    assert page.count('class="ui-gaze"') == 1 and 'class="ui-gaze"' in page[body.end():page.index('<nav class="ui-world-tools">')]   # 🫧 in the shared header
    assert 'value="./tools/#chat"' in page or './tools/#chat' in page                       # 🚪 the doors lead from the root


def test_a_tool_page_board_reads_its_card():
    """🧰 The board of a page starts with what the page says of itself (PySaiyanWeBoo board_sentences: a sentence per item, up to three,
    120 characters each), then the cards (tools_site); 🏠 leads to them, except on the front page itself."""
    site = PAGES.tools_site('../../')
    assert site['items'][0]['text'] == PAGES.load_module('front_page', 'scripts/front_page.py').PORTAL[0]['title'] and site['home'] == '../../index.html#tools'
    assert PAGES.tools_site('./', home=False)['home'] is False and site['door'][0]['href'] == '../../index.html#tools'
    assert {'emoji': '🗼', 'label': 'パラレル東京', 'href': '../../tools/#tokyo', 'path': ['🧰 Tools', '🪐 仮想・拡張エリア']} in site['door']   # 🚪 the front page's own links
    page = '<!doctype html><html lang="en"><head><meta name="description" content="一つ目。二つ目！ Third one. markdown.py は切らない。五つ目。"><title>T</title></head><body><main></main></body></html>'
    items = re.findall(r'<span class="ui-board-item">([^<]*)</span>', PAGES.add_site_chrome(page, 'tools/index.html', title='MYON'))
    assert items[:3] == ['一つ目。', '二つ目！', 'Third one.'] and items[3].endswith(site['items'][0]['text'].partition(' ')[2]) and len(items) <= 12
    page = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')                     # 🧰 the one screen says what it is
    assert 'myon-bioinformatics の道具を 1 つの画面で。' in page[:page.index('<nav class="ui-world-tools">')]


def test_a_document_table_draws_its_number_columns_as_bars():
    """📊 table_bars: a column of numbers gets a bar per row against the column's largest; the .md itself is an ordinary table, and
    the weekly note's counts add up to what its text says."""
    import markdown as md_market
    front = _front()
    source = (ROOT / 'docs/weekly-view.md').read_text(encoding='utf-8')
    counts = [int(row['PR']) for row in md_market.markdown_table_to_records(source)]           # the first table: a day a row
    assert len(counts) == 7 and sum(counts) == int(re.search(r'マージした PR は (\d+) 本', source)[1]) and 'class=' not in source
    weekly = front.documents_html(ROOT, [{'id': 'weekly', 'title': 't', 'source': 'docs/weekly-view.md'}])
    levels = [int(level) for level in re.findall(r'<td class="document-number">\d+<span class="skill-bar-track" aria-hidden="true">'
                                                 r'<span class="skill-bar-fill" style="--level:(\d+)%"></span></span></td>', weekly)]
    assert levels[:7] == [round(count / max(counts) * 100) for count in counts] and levels.count(100) == weekly.count('<table>') == 2
    assert weekly.count('document-number') == len(levels) and '<td>11-' in weekly                # the dates and labels keep their cells
    body = '<table><tbody>\n<tr><td>a</td><td>1,200</td><td>x</td></tr>\n<tr><td>b</td><td>300</td><td>2</td></tr>\n</tbody></table>'
    drawn = front.table_bars(body)
    assert re.findall(r'--level:(\d+)%', drawn) == ['100', '25'] and '<td>x</td>' in drawn and '<td>2</td>' in drawn   # every cell a number, or none
    for kept in ('<p>no table</p>', '<table><tbody>\n<tr><td>a</td><td>b</td></tr>\n</tbody></table>',
                 '<table><tbody>\n<tr><td>0</td></tr>\n</tbody></table>', '<table><tbody>\n<tr><td align="right">3</td></tr>\n</tbody></table>'):
        assert front.table_bars(kept) == kept


def test_the_front_page_sheet_names_only_what_the_page_can_draw():
    """🧹 Every class and id the front page's own sheet (STYLE) selects is one the page can hold: written by the generator or its
    script, or present in the built page. A rule for something nobody draws any more is dead weight on every visit."""
    front = _front()
    source = (ROOT / 'scripts/front_page.py').read_text(encoding='utf-8')
    assert source.count(front.STYLE) == 1
    drawn = source.replace(front.STYLE, '') + (SITE / 'index.html').read_text(encoding='utf-8').replace(front.STYLE, '')
    selectors = re.findall(r'(?:^|[{};])\s*([^{}@;]+?)\s*\{', re.sub(r'/\*.*?\*/', '', front.STYLE, flags=re.S))
    names = sorted(set(re.findall(r'[.#]([A-Za-z_][\w-]*)', ' '.join(selectors))))
    assert len(names) > 50 and 'portal-card' in names and 'skill-bar-fill' in names
    unused = [name for name in names if not re.search(r'(?<![\w-])' + re.escape(name) + r'(?![\w-])', drawn)]
    assert unused == [], unused


def test_weekly_markdown_fragment_rejects_invalid_paths():
    front = _front()
    with pytest.raises(ValueError):
        front.markdown_fragment(ROOT, '../README.md')
    with pytest.raises(ValueError):
        front.markdown_fragment(ROOT, 'docs/not-found.md')


def test_front_page_renders_intro_and_rich_markdown_documents(tmp_path, monkeypatch):
    front = _front()
    intro = front.intro_section_html()
    assert '<section id="intro" class="container intro">' in intro and '<h2>👋 Hello</h2>' in intro
    (tmp_path / 'docs').mkdir()
    monkeypatch.setattr(front, "site_layout", lambda root: ("modern", [
        ("document", {"id": "rich", "title": "📝 Rich", "source": "docs/rich-markdown.md"})
    ]))
    rendered = front.document(ROOT)
    assert 'class="dragowing-figure"' in rendered
    assert 'figure.dragowing-figure img{display:block;max-width:none!important}' in rendered
    # The top page is not sandboxed like the editor, so only Markdown and the existing fence owners can emit markup.
    (tmp_path / 'docs/rich.md').write_text('<div data-raw-marker="front">plain</div>', encoding='utf-8')
    assert '<div data-raw-marker="front">' not in front.markdown_fragment(tmp_path, 'docs/rich.md')
    with pytest.raises(ValueError, match="Markdown source"):
        front.intro_section_html(tmp_path)


def test_rich_markdown_initializes_only_selected_renderers(monkeypatch, tmp_path):
    rich = _front()._rich_markdown()
    original = rich.importlib.util.spec_from_file_location
    loaded = []

    def observe(name, *args, **kwargs):
        if name in ("rich_markdown_dragowing", "rich_markdown_entry", "makimonolib"):
            loaded.append(name)
        return original(name, *args, **kwargs)

    monkeypatch.setattr(rich.importlib.util, "spec_from_file_location", observe)
    assert "<h1>Plain</h1>" in rich.render_fragment("# Plain", build_time={})
    assert loaded == []
    source = (ROOT / "docs/rich-markdown.md").read_text(encoding="utf-8")
    fence = re.search(r"^```dragowing-figure\n.*?^```$", source, re.S | re.M)[0]
    result = rich.render_fragment(fence + "\n\n" + fence, build_time={})
    assert result.count('class="dragowing-figure"') == 2
    assert loaded == ["rich_markdown_dragowing"]

    lab = tmp_path / ".test-deps/makimono"
    (lab / "modules").mkdir(parents=True)
    (lab / "makimonolib").mkdir()
    for name in ("shiki.mjs", "temml.mjs", "shiki.build.json"):
        (lab / "modules" / name).write_text('{"languages":["python"]}', encoding="utf-8")
    (lab / "makimonolib/esm.py").touch()
    monkeypatch.setattr(rich, "ROOT", tmp_path)
    extras = rich.summoned()
    assert set(extras) == {"latex", "python"}
    assert "<p>Plain</p>" in rich.render_fragment("Plain", build_time=extras)
    assert loaded == ["rich_markdown_dragowing"]
    assert not (lab / "modules/temml-bridge.mjs").exists()


def test_portfolio_worlds_share_one_engine_and_standalone_stays_self_contained():
    import pysaiyanweboo as ui
    world = PAGES._world()
    css, js = PAGES.WORLD_ASSETS
    assert (SITE / js).read_text(encoding='utf-8') == world.WORLD_JS
    assert (SITE / css).read_text(encoding='utf-8') == '@layer components{' + world.world_base_css() + '}'
    css_link = '<link rel="stylesheet" href="./worlds/world.css">'                # 📁 under the panel's own name
    js_link = '<script type="module" src="./worlds/world.js"></script>'
    page = shell_panel('worlds')                                     # 🌍 a #panel of the one screen
    assert not (SITE / 'tools/demos').exists() and not (SITE / 'tools/worlds.html').exists()
    assert page.count(css_link) == page.count(js_link) == 1
    screen = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')
    assert screen.index('css/bundle.css') < screen.index(css_link)
    assert world.world_base_css() not in page and world.WORLD_JS not in page
    assert page.index(js_link) < page.index('export function bindRpgWorlds') < page.index('js/coordinates.js')
    assert page.index('js/coordinates.js') < page.index("getElementById('tokyo-range')")
    assert page.count('class="ui-button map-point-link"') == 21
    assert page.count('id="world-switcher"') == 1 and 'id="world-favorites"' not in page and "'ui-chrome-fav'" in page   # ⭐ the header's
    for route in ('world', 'school', 'tokyo', 'london', 'paris', 'osaka', 'nagoya'):
        assert f'<option value="#{route}' in page and f'id="{route}"' in page
    assert 'id="camera"' not in page and '<option value="#camera' not in page
    assert 'id="demo-shots"' not in page
    assert 'data-world-nav' not in page and '🧰 道具' not in page
    shell = PAGES.load_module('world_shell', 'scripts/world_shell.py')     # 🛗 🚪 one list of the world's places (SPACES and their specs' floors)
    from types import SimpleNamespace

    calls = []

    def read_spec(name):
        calls.append(('read', name))
        return world.example_data(name)

    def validate_spec(data):
        calls.append(('validate', data['id']))
        return world.world_validate(data)

    tree = shell.places(SimpleNamespace(example_data=read_spec, world_validate=validate_spec))
    specs = [spec for spec, _, _ in shell.SPACE_GROUPS]
    assert specs == ['overworld', 'school', 'cities', 'nagoya']
    assert calls == [(action, spec) for spec in specs for action in ('read', 'validate')]
    assert len({id(place['floors']) for place in tree}) == len(tree)
    assert [place['route'] for place in tree] == list(shell.SPACES) and [floor['label'] for floor in tree[0]['floors']][-1] == '📷 実空間×仮想'
    assert not any(place['floors'] for place in tree if place['spec'] == 'cities')                        # a city is an area: a floor of the shared map
    for spec in dict.fromkeys(place['spec'] for place in tree):
        options = re.findall(r'<option value="([^"]+)">([^<]*)</option>', shell.lift_options(tree, spec))
        assert options and len(options) == len({value for value, _ in options}) == len({label for _, label in options}), spec
    lift = shell.lift_options(tree, 'school')
    for row in ('<option value="#world:forest">🌍 村 › 🌲 森</option>', '<option value="classroom">🏫 Quiz School › 教室</option>',     # its own floors: the engine's values
                '<option value="#tokyo">🗼 パラレル東京</option>', '<option value="#world:real">🌍 村 › 📷 実空間×仮想</option>'):
        assert row in lift and page.count(row) >= 1, row
    assert '<option value="london">🎡 Reverse London</option>' in shell.lift_options(tree, 'cities')
    front = PAGES._front_module()
    assert front._places == {place['route']: place['label'] for place in tree} | {'overworld-spot-real-gate': '📷 実空間×仮想'}   # 🪐 the card links the same places
    for name in ('school', 'overworld', 'cities'):
        world_data = world.example_data(name)
        records_url = 'data:text/javascript,' + quote(ui.js_source('records.js'), safe='') if world_data.get('rpg') else ''
        standalone = world.world_document(world_data)
        games = world.world_game_modules([world_data], records_url)
        module = world.WORLD_JS + ('\n' + games if games else '')                # a world with no game module adds no empty line
        assert world.world_base_css() in standalone and ui.module_script(module) in standalone
        assert 'worlds/' not in standalone and './vendor/pswb/' not in standalone


def test_world_catalog_rejects_duplicates_before_rendering(monkeypatch):
    """All areas share one identity contract, including public floor routes."""
    shell = PAGES.load_module('world_shell', 'scripts/world_shell.py')
    groups = shell.SPACE_GROUPS
    for extra, message in (
        ((groups[0],), "duplicate world spec"),
        ((('other', False, (('world', '🧪 Other'),)),), "duplicate world route"),
        ((('other', False, (('other', '🏫️ Other'),)),), "duplicate world emoji"),
        ((('other', False, (('other', '🧪 quiz  school'),)),), "duplicate world name"),
        ((('other', False, (('other', '🧪 Other'), ('second', '🧩 Second'))),), "invalid world group"),
        ((('other', True, ()),), "invalid world group"),
    ):
        with pytest.raises(ValueError, match=message):
            shell._space_index(groups + extra)
    with pytest.raises(ValueError, match="must not be empty"):
        shell._space_index(())

    # Use a small checked provider to isolate the routing contract, without
    # rebuilding the world or launching a browser for these negative cases.
    from types import SimpleNamespace

    for spec, by_floor, areas in groups:
        monkeypatch.setattr(shell, 'SPACE_GROUPS', ((spec, by_floor, areas),))
        provider = SimpleNamespace(
            example_data=lambda name: {'id': name + '-wrong', 'floors': []},
            world_validate=lambda data: data,
        )
        with pytest.raises(ValueError, match="world spec ID mismatch"):
            shell.places(provider)
        if by_floor:
            for floor_ids in (
                [route for route, _ in areas[:-1]],
                [route for route, _ in areas] + ['unregistered'],
            ):
                provider.example_data = lambda name: {
                    'id': name, 'floors': [{'id': fid} for fid in floor_ids],
                }
                with pytest.raises(ValueError, match="world floor routes do not cover"):
                    shell.places(provider)


def test_each_panel_brings_the_rows_it_declares_to_the_screens_header():
    """⚙️ ⋯ A panel that declares rows (PySaiyanWeBoo chrome_rows_script; Ironmate's studios: 📋 the shelf, 💻 ⇄ 📱) gets them in the
    screen's one header while it shows, a panel that declares none gets none, and the screen tells the header which panel shows."""
    import pysaiyanweboo as ui
    shelf = ui.chrome_rows_script({'screen': [{'label': '📋 シェルフ', 'key': 'shelf'}], 'replaces': '#studio-head'})
    page = lambda body, head='': f'<!doctype html><html><head>{head}<title>T</title></head><body>{body}</body></html>'.encode()
    csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'">'                    # 🔒 an app: framed
    shell = PAGES.render_shell(ui, {'tools/app/index.html': (page('<header id="studio-head">🏭</header>' + shelf, csp), 'myon-bioinformatics/App'),
                                    'tools/a/index.html': (page('<p>a</p>'), None)}).decode()
    assert '<template data-chrome-view="app" data-replaces="#studio-head">' in shell and 'data-chrome-view="a"' not in shell
    assert shell.index('<template data-chrome-view="app"') < shell.index('<section id="app"')               # the header's, not the panel's
    assert "document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name:view.id,root:frame?frame.contentDocument:view}}))" in shell   # PySaiyanWeBoo views
    front = PAGES.render_front()['index.html'].decode('utf-8')                                              # 🎛️ the front page declares its own
    assert ui.chrome_rows_of(_front().document())['settings'][0]['key'] == 'mode' and front.count('data-chrome-choice="mode"') >= 1


def test_a_tools_own_formats_are_rows_of_the_headers_save_and_ironmate_writes_office():
    """💾 A card says what its tool also leaves as a file (``saves``); the screen gives that tool those rows of the header's 💾 and
    answers them: TXT and CSV from the blocks PySaiyanWeBoo hands over, Word and Excel by Ironmate's page writer (vendored), which
    takes PySaiyanWeBoo's blocks as they are. No Office XML is written here."""
    import base64, io, random, zipfile
    import pysaiyanweboo as ui
    front = PAGES._front_module()
    saves = {tool['id']: tool['saves'] for tool in front.portal_tools() if 'saves' in tool}
    assert saves == {'html-import': ('txt', 'docx'), 'format-lab': ('txt', 'docx'), 'heatmap': ('csv', 'xlsx')}   # 📝 rich-markdown brings its own rows
    assert PAGES.SAVES == {'txt': '📃 TXT', 'docx': '📄 Word', 'csv': '🧮 CSV', 'xlsx': '📊 Excel'}
    page = lambda body: f'<!doctype html><html><head><title>T</title></head><body><main>{body}</main></body></html>'
    own = ui.chrome_rows_script({'save': [{'label': '📄 Word', 'key': 'docx'}], 'settings': [{'label': '🎚 x', 'key': 'x'}]})
    documents, answered = PAGES.save_rows(ui, {'format-lab': page('<p>a</p>'), 'html-import': page('<p>b</p>' + own), 'gif': page('<p>c</p>')})
    assert answered == {'format-lab': ['txt', 'docx'], 'html-import': ['txt', 'docx']} and documents['gif'] == page('<p>c</p>')   # ⏸ heatmap: no rows
    assert ui.chrome_rows_of(documents['format-lab'])['save'] == [{'label': '📃 TXT', 'key': 'txt'}, {'label': '📄 Word', 'key': 'docx'}]
    kept = ui.chrome_rows_of(documents['html-import'])                         # a view's own declaration stays, and its own Word is not doubled
    assert [row['key'] for row in kept['save']] == ['docx', 'txt'] and kept['settings'][0]['key'] == 'x'
    shell = PAGES.render_shell(ui, {'tools/#format-lab': (page('<h1>原稿</h1>').encode(), None),
                                    'tools/heatmap/index.html': (page('<p id="downloads"></p>').encode(), 'myon-bioinformatics/DRAgoWing'),
                                    'tools/#gif': (page('<p>🎞</p>').encode(), None)}).decode()
    config = json.loads(re.search(r'<script type="application/json" id="save-config">(.*?)</script>', shell)[1])
    assert config == {'saves': {'format-lab': ['txt', 'docx'], 'heatmap': ['csv', 'xlsx']}, 'pyodide': CHAT.RUNTIME['pyodide'], 'sources': 'save/python.json'}
    assert shell.count('const office = async (kind, blocks, title, saved)') == 1 and [shell.count(f'data-chrome-action="{key}"') for key in PAGES.SAVES] == [1, 1, 1, 1]
    plain = PAGES.render_shell(ui, {'tools/#gif': (page('<p>🎞</p>').encode(), None)}).decode()
    assert 'save-config' not in plain and 'ironlib.page_ooxml' not in plain     # a screen with no such tool carries none of it
    assert not any(mark in PAGES.SAVE_JS for mark in ('w:document', 'worksheet', '[Content_Types]')) and '"ironlib.page_ooxml", "page_file"' in PAGES.SAVE_JS
    sources = PAGES.save_sources()                                              # 🐍 the room's files are the vendored bytes
    assert sorted(sources) == ['ironlib/page_ooxml.py', 'ironlib/xlsx_ooxml.py', 'ironlib/xlsx_spec.py', 'ironlib/xml_structure.py', 'makimono_pyodide.py']
    assert all(sources[f'ironlib/{name}.py'] == (ROOT / 'vendor/ironlib' / f'{name}.py').read_text(encoding='utf-8') for name in ('page_ooxml', 'xlsx_ooxml', 'xlsx_spec'))
    locked = {row['destination'] for row in json.loads((ROOT / 'vendor.lock.json').read_text(encoding='utf-8'))['files']}
    assert {f'vendor/{name}' for name in sources if name.startswith('ironlib/')} <= locked
    # 🧱 → 📄 the seam: what PySaiyanWeBoo reads out of its own Markdown is what Ironmate's writer takes, unchanged
    sys.path.insert(0, str(ROOT / 'vendor'))
    try:
        from ironlib import page_ooxml
    finally:
        sys.path.remove(str(ROOT / 'vendor'))
    rng = random.Random(20261209)
    value = f'{rng.randint(1, 9) / 10 ** (digits := rng.randint(1, 9)):.{digits}f}'   # A×10^-N, as a cell shows it
    blocks = ui.markdown_blocks('\n\n'.join(('> https://example.test/tools/#format-lab · 2026-12-09T10:00:00.000Z', '# 巻物 & *Scroll*', 'A **bold** word.',
                                             '- one\n  - inner', f'| 名前 | 値 |\n| --- | --- |\n| a\\|b | {value} |', '```python\nprint(1)\n```')))
    assert [block['kind'] for block in blocks] == ['quote', 'heading', 'text', 'item', 'item', 'table', 'code']
    word = page_ooxml.page_file('docx', blocks, '形式変換・検証', '2026-12-09T10:00:00.000Z')
    assert word['name'] == '形式変換・検証.docx' and word['type'].endswith('wordprocessingml.document')
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(word['base64']))) as package:
        assert package.testzip() is None and '巻物 &amp; Scroll' in (document := package.read('word/document.xml').decode()) and 'a|b' in document
    book = page_ooxml.page_file('xlsx', [{'kind': 'table', 'rows': [['', '0', '1'], ['0', value, 'x']]}], 'ヒートマップ')
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(book['base64']))) as package:
        assert package.testzip() is None and f'<v>{float(value)!r}</v>' in package.read('xl/worksheets/sheet2.xml').decode()
    with pytest.raises(ValueError):
        page_ooxml.page_file('docx', [{'kind': 'picture'}], 't')


def test_a_tools_own_formats_are_saved_from_the_header_in_chromium_and_a_gif():
    """💾 In Chromium: a tool on the screen and a framed one save 📃 TXT from what they show; 📄 Word is written by Ironmate in a real
    Pyodide room (the same parts CPython writes from the blocks the row heard); a tool that offers a CSV of its own saves that as
    🧮 CSV and, through Ironmate, as 📊 Excel. Pyodide comes from jsDelivr; CHAT_MIRROR=DIR serves it from DIR/pyodide/.
    Frames go to test-results/tool-saves/tool-saves-header-<UTC>.gif."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    import io, os, zipfile
    from btk import serve_static
    sys.path.insert(0, str(ROOT / 'vendor'))
    try:
        from ironlib import page_ooxml
    finally:
        sys.path.remove(str(ROOT / 'vendor'))
    mirror = Path(os.environ['CHAT_MIRROR']) if os.environ.get('CHAT_MIRROR') else None
    kinds = {'.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json'}

    def outside(r):
        url = r.request.url
        if not url.startswith(CHAT.RUNTIME['pyodide']):
            return r.abort()
        if not mirror:
            return r.continue_()
        name = url[len(CHAT.RUNTIME['pyodide']):].split('?')[0]
        return r.fulfill(path=str(mirror / 'pyodide' / name), headers={'content-type': kinds.get(Path(name).suffix, 'application/octet-stream'), 'access-control-allow-origin': '*'})

    page_of = lambda body, head='': f'<!doctype html><html lang="ja"><head>{head}<title>T</title></head><body><main>{body}</main></body></html>'.encode()
    csv = ',0,1\r\n0,0.5,"x,y"\r\n'
    offer = ('<h1>🌡️</h1><p id="downloads"></p><script>{const a=document.createElement("a");a.download="heatmap.csv";a.textContent="heatmap.csv";'
             f'a.href=URL.createObjectURL(new Blob([{json.dumps(csv)}],{{type:"text/csv"}}));document.getElementById("downloads").append(a)}}</script>')
    csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
    shell = PAGES.render_shell(ui, {
        'tools/#format-lab': (page_of('<h1>巻物 &amp; <em>Scroll</em></h1><p>A <strong>bold</strong> word.</p><table><thead><tr><th>名前</th><th>値</th></tr></thead>'
                                         '<tbody><tr><td>a|b</td><td>0.5</td></tr></tbody></table>'), None),
        'tools/html-import/index.html': (page_of('<h1>枠の中</h1><p>framed words</p>', csp), None),
        'tools/heatmap/index.html': (page_of(offer), 'myon-bioinformatics/DRAgoWing')})
    assert shell.count(b'class="ui-view-frame"') == 1                           # html-import runs in a frame; the others are on the screen
    saved, errors, gif = {}, [], b''
    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            try:
                browser = ui.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f'Chromium is not installed: {exc}')
            try:
                context = browser.new_context(viewport={'width': 640, 'height': 800})
                context.route(lambda url: url.startswith('https://'), outside)
                context.route(lambda url: url.split('#')[0].split('?')[0] == f'{origin}/tools/', lambda r: r.fulfill(body=shell, content_type='text/html; charset=utf-8'))
                context.add_init_script("addEventListener('ui-chrome-action', e => (window.heard ??= {})[e.detail.key] = e.detail, true)")
                page = context.new_page()
                page.on('pageerror', lambda error: errors.append(str(error)))
                menu, said = '.ui-chrome [data-menu="save"]', '.ui-chrome [data-save-said]'

                def save(view, key, wait=15000):
                    if page.evaluate("document.querySelector('.ui-chrome [data-menu=save]').open") is False:
                        page.click(menu + ' > summary')
                    with page.expect_download(timeout=wait) as download:
                        page.click(f'{menu} [data-chrome-action="{key}"]:visible')
                    saved[view, key] = (download.value.suggested_filename, Path(download.value.path()).read_bytes())
                    assert page.locator(said).text_content() == '💾 ' + download.value.suggested_filename
                    return saved[view, key][1]

                page.goto(f'{origin}/tools/#format-lab')
                page.wait_for_function("uiViews.current === 'format-lab' && document.querySelector('.ui-chrome[data-js]')")
                cam = ui.GifCamera(page)
                page.click(menu + ' > summary')
                assert page.locator(f'{menu} [data-chrome-action]:visible').evaluate_all("rows => rows.map(row => row.textContent.trim())") == ['📃 TXT', '📄 Word']
                cam.hold(500)
                text = save('format-lab', 'txt').decode('utf-8')
                assert saved['format-lab', 'txt'][0] == '形式変換・検証.txt' and '\n\n巻物 & Scroll\n\nA bold word.\n\n名前\t値\na|b\t0.5\n\n' in text and text.startswith(f'{origin}/tools/#format-lab · ')   # then 📜 the site's spell
                cam.hold(500)
                word = save('format-lab', 'docx', wait=180000)                # 🐍 the room starts here: Pyodide, then Ironmate's writer
                heard = page.evaluate("window.heard.docx")
                assert [block['kind'] for block in heard['blocks']][:4] == ['quote', 'heading', 'text', 'table'] and heard['blocks'][3]['rows'] == [['名前', '値'], ['a|b', '0.5']]
                with zipfile.ZipFile(io.BytesIO(word)) as made, zipfile.ZipFile(io.BytesIO(page_ooxml.page_bytes('docx', heard['blocks'], '形式変換・検証', heard['saved']))) as wanted:
                    assert made.testzip() is None and made.namelist() == wanted.namelist()
                    assert all(made.read(name) == wanted.read(name) for name in wanted.namelist())   # Pyodide wrote what CPython writes
                    assert '巻物 &amp; Scroll' in made.read('word/document.xml').decode('utf-8')
                cam.hold(700)
                page.goto(f'{origin}/tools/#html-import')                        # 🖼 a framed tool hears its row inside its frame
                page.wait_for_function("uiViews.current === 'html-import'")
                page.frame_locator('#html-import iframe').locator('h1').wait_for()
                assert 'framed words' in save('html-import', 'txt').decode('utf-8') and saved['html-import', 'txt'][0] == 'HTML文書取込.txt'
                page.goto(f'{origin}/tools/#heatmap')                            # 🧮 a tool with a CSV of its own
                page.wait_for_function("uiViews.current === 'heatmap' && document.querySelector('#heatmap a[download]')")
                page.click(menu + ' > summary') if not page.evaluate("document.querySelector('.ui-chrome [data-menu=save]').open") else None
                assert page.locator(f'{menu} [data-chrome-action]:visible').evaluate_all("rows => rows.map(row => row.textContent.trim())") == ['🧮 CSV', '📊 Excel']
                cam.hold(500)
                assert save('heatmap', 'csv').decode('utf-8') == csv and saved['heatmap', 'csv'][0] == 'ヒートマップ.csv'
                book = save('heatmap', 'xlsx', wait=60000)                       # the room is up: the CSV's rows, as a workbook
                with zipfile.ZipFile(io.BytesIO(book)) as made:
                    assert made.testzip() is None and saved['heatmap', 'xlsx'][0] == 'ヒートマップ.xlsx'
                    sheet = made.read('xl/worksheets/sheet2.xml').decode('utf-8')
                    assert '<v>0.5</v>' in sheet and '>x,y</t>' in sheet and '<f>' not in sheet
                cam.hold(700)
                gif = ui.encode_gif(cam.shots, width=392)
            finally:
                browser.close()
    assert errors == [] and gif[:6] == b'GIF89a'
    target = ui.gif_targets(ROOT / 'test-results' / 'tool-saves', ['tool-saves-header'], run_details=['timestamp'])
    target['tool-saves-header'].write_bytes(gif)


def test_a_tools_own_open_and_save_are_the_headers_in_chromium():
    """📂 💾 A tool's own way in and out is the header's: 📝 リッチMarkdown takes its Markdown or Word file through 📂 (its own
    input is out of sight) and declares its formats as rows of 💾, and 📄 HTML文書取込, a framed tool, takes its file through 📂
    and gives its result through 💾. The tools' scripts are as they were: the header works their controls."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    from btk import serve_static
    opens, saves = '.ui-chrome [data-menu="open"]', '.ui-chrome [data-menu="save"]'
    errors = []
    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            try:
                browser = ui.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f'Chromium is not installed: {exc}')
            try:
                page = browser.new_page(viewport={'width': 640, 'height': 800})
                page.route(lambda url: not url.startswith(origin + '/'), lambda r: r.abort())
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(f'{origin}/tools/#rich-markdown')
                page.wait_for_function("uiViews.current === 'rich-markdown' && document.querySelector('.ui-chrome[data-js]')")
                sync_api.expect(page.locator('#rich-markdown-file')).to_be_hidden()                                 # 📂 its file is the header's to take
                page.click(opens + ' > summary')
                assert page.locator(opens + ' [data-chrome-io-row] label').all_text_contents() == [
                    '📝 文書（.md/.markdown/.txt/.html/.htm/.docx）',
                    '🧾 データ（.csv/.json/.jsonl/.xml/.yaml/.yml/.toml）',
                    '⌨️ コード・数式（.tex/.py/.js/.ts）']
                with page.expect_file_chooser() as chooser:
                    page.locator(opens + ' [data-chrome-io-row] label').filter(has_text='📝 文書').click()
                chooser.value.set_files({'name': 'mine.md', 'mimeType': 'text/markdown', 'buffer': '# 巻物\n\nheader gave this file\n'.encode()})
                sync_api.expect(page.locator('#rich-markdown-source')).to_have_value('# 巻物\n\nheader gave this file\n')
                page.click(saves + ' > summary')                                                                   # 💾 its formats are rows it declares
                assert page.locator(saves + ' [data-chrome-io-row]').count() == 0
                assert page.locator(saves + ' [data-chrome-action]:visible').all_text_contents() == [
                    '📝 Markdown', '📄 Word', '📽 PowerPoint', '📊 Excel', '📃 TXT（原稿）',
                    '🧮 CSV（最初の表）', '🧾 JSON（最初のJSONコード）']
                page.goto(f'{origin}/tools/#html-import')                                                          # 🖼 a framed tool
                page.wait_for_function("uiViews.current === 'html-import'")
                frame = page.frame_locator('#html-import iframe')
                frame.locator('#status').wait_for()
                sync_api.expect(frame.locator('#file-input')).to_be_hidden()
                sync_api.expect(frame.locator('label[for="file-input"]')).to_be_hidden()
                page.click(opens + ' > summary')
                assert page.locator(opens + ' [data-chrome-io-row] label').all_text_contents() == ['📄 HTML']
                page.click(saves + ' > summary')                                                                   # the sample is loaded: its result can be saved
                sync_api.expect(page.locator(saves + ' [data-chrome-io-row] a')).to_have_text(['🧾 結果 JSON'])
                page.click(opens + ' > summary')
                with page.expect_file_chooser() as chooser:
                    page.click(opens + ' [data-chrome-io-row] label')
                chooser.value.set_files({'name': 'mine.html', 'mimeType': 'text/html', 'buffer': '<main><h1>巻物</h1><p>header gave this file</p></main>'.encode()})
                sync_api.expect(frame.locator('#body-result')).to_contain_text('header gave this file')
                page.click(saves + ' > summary')
                with page.expect_download() as download:
                    page.click(saves + ' [data-chrome-io-row] a')
                assert json.loads(Path(download.value.path()).read_text(encoding='utf-8'))['input'] == {'kind': 'file', 'name': 'mine.html'}
            finally:
                browser.close()
    assert errors == []


def test_the_one_screen_keeps_one_owner_per_id():
    """🆔 Two tools of the one screen never share an id (getElementById would hand one the other's element): the portfolio's own
    panels fail the build, a tool of another repository gets ⏸ in its place; a <body> class (ui-elements) holds for its panel."""
    import pysaiyanweboo as ui
    page = lambda body, attrs='', head='': f'<!doctype html><html><head>{head}<title>T</title></head><body{attrs}>{body}</body></html>'.encode()
    with pytest.raises(ValueError, match=r"\['status'\]"):
        PAGES.render_shell(ui, {'tools/a/index.html': (page('<p id="status">'), None), 'tools/b/index.html': (page('<p id="status">'), None)})
    csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'">'                    # 🔒 an app: framed
    shell = PAGES.render_shell(ui, {'tools/a/index.html': (page('<p id="status">'), None),
                                    'tools/heatmap/index.html': (page('<p id="status">'), 'myon-bioinformatics/DRAgoWing'),
                                    'tools/format-lab/index.html': (page('<i id="own">', ' class="ui-elements"'), 'myon-bioinformatics/myon-bioinformatics'),
                                    'tools/app/index.html': (page('<p id="status"><a href="#status">s</a><a href="../a/">a</a>', head=csp), 'myon-bioinformatics/App')}).decode()
    heatmap = re.search(r'<section id="heatmap"[^>]*><template>(.*?)</template>', shell, re.S)[1]
    assert '⏸' in heatmap and 'id がほかとぶつかるので、ここでは開かない（status）' in heatmap and 'id="status"' not in heatmap
    assert '<section id="format-lab" class="ui-elements" data-ui-view' in shell and '<i id="own">' in shell
    assert '<p id="status">' in shell and shell.count('id="status"') == 1
    framed = re.search(r'<section id="app"[^>]*><template><iframe[^>]*\bsrcdoc="([^"]*)"', shell, re.S)   # 🖼️ an app that owns its document: framed,
    assert framed and 'data-routes' not in shell[framed.start() - 200:framed.start()]                    # its own ids (status is the joined panel's)
    from html import unescape
    inner = unescape(framed[1])
    assert '<base href="./app/">' in inner and '<a target="_top" href="/tools/#a">' in inner and '<a href="#status">' in inner


def test_the_skip_link_is_added_once_and_only_to_a_page_with_the_header():
    """⌨️ 本文へ移動 comes with the site's header once: a page that has it keeps it, a page without a header gets nothing."""
    import pysaiyanweboo as ui
    plain = ui.render_document(title='plain', theme='modern', trusted_html='<main>本文</main>')
    assert PAGES.add_skip_link(plain) == plain                                       # no header: nothing to put it in
    built = PAGES.add_site_chrome(plain, 'tools/index.html', title='MYON')
    assert built.count('class="ui-skip-content"') == 1 and built.index('class="ui-skip-content"') < built.index('class="ui-board"')
    assert PAGES.add_skip_link(built) == built                                       # twice: still once


# 🌐 The HTML import in a browser (the tests/html-import.spec.js that was): the framed #html-import of the one screen, from paste
# or file to the download, on a desktop and a phone. HTML_IMPORT_BROWSERS names the engines (Dockerfile.html-import: chromium,
# webkit); HTML_TOOL_BASE_URL points them at the published site, otherwise the staged one is served here. A screenshot per engine
# and device goes to HTML_IMPORT_EVIDENCE.
HTML_IMPORT_ENGINES = __import__('os').environ.get('HTML_IMPORT_BROWSERS', 'chromium').split(',')
HTML_IMPORT_INPUT = '<article class="markdown-body"><h1>見出し</h1><p>本文 <b>日本語</b></p><a href="/ref">参照</a></article>'
HTML_IMPORT_SOURCE = 'https://example.test/dir/page'
DOCUMENT_WORKSHOP_LINK = '.portal-card a[href="./tools/#rich-markdown"]'  # one public entrance
HTML_IMPORT_DEVICES = {'desktop': {'viewport': {'width': 1440, 'height': 900}},
                       'mobile': {'viewport': {'width': 390, 'height': 844}, 'is_mobile': True, 'has_touch': True}}


def _html_import(engine, device='desktop'):
    """🧪 (base, context, page, expect, frame()) for one engine and device; frame() opens the import, where the published front
    page's link points (a move is published after it merges) or the screen's #html-import here, and fills the source URL."""
    import contextlib, os
    from urllib.parse import urljoin
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static

    @contextlib.contextmanager
    def session():
        base = os.environ.get('HTML_TOOL_BASE_URL', '').rstrip('/')
        with serve_static(None if base else SITE) as origin:
            base = base or origin
            with sync_api.sync_playwright() as playwright:
                kind = getattr(playwright, engine)
                try:
                    browser = kind.launch()                                           # the headless shell (Docker installs only it)
                except Exception:
                    if engine != 'chromium':
                        raise
                    browser = kind.launch(channel='chromium')
                try:
                    context = browser.new_context(accept_downloads=True, **HTML_IMPORT_DEVICES[device])
                    page = context.new_page()
                    page.set_default_timeout(30000)
                    sync_api.expect.set_options(timeout=30000)

                    def frame():
                        page.goto(base + '/tools/#html-import')
                        name, framed = 'html-import', page.main_frame
                        if name:
                            page.wait_for_function('n => document.querySelector(`#${n} iframe`)?.dataset.ready', arg=name)
                            framed = page.locator(f'#{name} iframe').element_handle().content_frame()
                        framed.locator('#source-url').fill(HTML_IMPORT_SOURCE)
                        return framed
                    yield base, context, page, sync_api.expect, frame
                finally:
                    browser.close()
    return session()


def _html_import_pasted(expect, f, html=HTML_IMPORT_INPUT):
    f.locator('#html-input').fill(html)
    f.locator('#paste-load').click()
    expect(f.locator('#status')).to_contain_text('抽出しました')


def _html_import_download(page, f):
    """The result JSON, saved the way the page offers it: 💾 in the header (the tool's own button is out of sight there), or the
    tool's button on a site that has not taken that header yet (HTML_TOOL_BASE_URL may name a site published before it)."""
    with page.expect_download() as downloaded:
        if f.locator('#download').is_visible():
            f.locator('#download').click()
        else:
            page.click('.ui-chrome [data-menu="save"] > summary')
            page.click('.ui-chrome [data-menu="save"] [data-chrome-io-row] a:has-text("結果 JSON")')
    return json.loads(Path(downloaded.value.path()).read_text(encoding='utf-8'))


@pytest.mark.parametrize('device', list(HTML_IMPORT_DEVICES))
@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_pastes_extracts_downloads_and_clears(engine, device, tmp_path):
    """📥 paste → extraction → conditions → download → clear: the snapshot keeps no HTML and stays the same when only the
    conditions change; an unsupported selector disables the download; nothing overflows sideways."""
    import os
    with _html_import(engine, device) as (base, context, page, expect, frame):
        f = frame()
        assert f.locator('#profile').evaluate('el => getComputedStyle(el).colorScheme') == 'dark'
        _html_import_pasted(expect, f)
        expect(f.locator('#body-result')).to_have_text('見出し 本文 日本語 参照')
        expect(f.locator('#links-result')).to_contain_text('https://example.test/ref')
        first = _html_import_download(page, f)
        assert first['snapshot']['schema'] == 'html-snapshot/1' and first['snapshot']['fetched_at'] is None and 'html' not in first['snapshot']
        f.locator('#html-input').fill('<p>not loaded</p>')
        f.locator('#source-url').fill('https://changed.test/')
        f.locator('#selector').fill('article > p')
        f.locator('#apply').click()
        expect(f.locator('#body-result')).to_have_text('本文 日本語')
        second = _html_import_download(page, f)
        assert second['snapshot'] == first['snapshot'] and second['extraction']['source_url'] == HTML_IMPORT_SOURCE
        f.locator('#selector').fill('[id]')
        f.locator('#apply').click()
        expect(f.locator('#status')).to_contain_text('unsupported selector syntax')
        expect(f.locator('#download')).to_be_disabled()
        f.locator('#selector').fill('')
        f.locator('#profile').select_option('github-readme')
        f.locator('#apply').click()
        expect(f.locator('#body-result')).to_contain_text('見出し')
        assert f.evaluate('() => document.documentElement.scrollWidth <= innerWidth')
        f.locator('#html-input').fill(HTML_IMPORT_INPUT)
        f.locator('#source-url').fill(HTML_IMPORT_SOURCE)
        evidence = Path(os.environ.get('HTML_IMPORT_EVIDENCE') or tmp_path)
        evidence.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(evidence / f'{engine}-{device}.png'), full_page=True)
        f.locator('#clear').click()
        expect(f.locator('#body-result')).to_be_empty()
        expect(f.locator('#html-input')).to_have_value('')
        expect(f.locator('#download')).to_be_disabled()


@pytest.mark.parametrize('device', list(HTML_IMPORT_DEVICES))
@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_reads_a_file_once(engine, device):
    """📄 A file is read once and never again when only the conditions change."""
    with _html_import(engine, device) as (base, context, page, expect, frame):
        f = frame()
        f.evaluate('() => { window.fileReads = 0; const read = File.prototype.arrayBuffer;'
                   ' File.prototype.arrayBuffer = function () { window.fileReads++; return read.call(this); }; }')
        f.locator('#file-input').set_input_files({'name': 'sample.html', 'mimeType': 'text/html', 'buffer': HTML_IMPORT_INPUT.encode()})
        expect(f.locator('#body-result')).to_contain_text('日本語')
        assert _html_import_download(page, f)['input'] == {'kind': 'file', 'name': 'sample.html'}
        f.evaluate("() => { File.prototype.arrayBuffer = () => { throw Error('must not reread'); }; }")
        f.locator('#selector').fill('h1')
        f.locator('#apply').click()
        expect(f.locator('#body-result')).to_have_text('見出し')
        assert f.evaluate('() => window.fileReads') == 1


@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_matches_the_shared_fixtures(engine):
    """🤝 The browser's extract.mjs gives what tests/fixtures/html-import/cases.json says (the Python side reads the same cases),
    errors included."""
    with _html_import(engine) as (base, context, page, expect, frame):
        f = frame()
        for case in CASES:
            observed = f.evaluate("""async c => { const {parseHTML, extract} = await import('/tools/html-import/extract.mjs');
                try { return {result: extract(parseHTML(c.html), c.url, c.profile, c.selector)}; } catch (e) { return {error: e.message}; } }""", case)
            assert observed == ({'error': case['error']} if case.get('error') else {'result': case['expected']}), case['name']


@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_keeps_the_input_inert(engine):
    """🧯 The input's scripts, handlers, frames and resources stay inert: no request, no dialog, nothing stored."""
    with _html_import(engine) as (base, context, page, expect, frame):
        f = frame()
        page.wait_for_load_state('networkidle')
        requests, dialogs = [], []
        page.on('request', lambda sent: requests.append(sent.url))

        def dismissed(dialog):
            dialogs.append(dialog.message)
            dialog.dismiss()
        page.on('dialog', dismissed)
        f.evaluate("() => { window.inputExecuted = false; for (const key of ['localStorage', 'sessionStorage']) window[key].clear(); }")
        _html_import_pasted(expect, f, '<article><h1>Safe</h1><p onclick="window.inputExecuted=true">Text</p>'
                            '<img src="https://attack.test/img" onerror="window.inputExecuted=true"><iframe src="https://attack.test/frame"></iframe>'
                            '<link rel="stylesheet" href="https://attack.test/style"><script>window.inputExecuted=true;fetch(\'https://attack.test/send\');'
                            "alert('bad')</script><style>@import 'https://attack.test/css';</style><template><p>hidden</p></template>"
                            '<noscript>hidden</noscript><a href="javascript:alert(1)">bad link</a></article>')
        f.locator('#selector').fill('p')
        f.locator('#apply').click()
        expect(f.locator('#body-result')).to_have_text('Text')
        assert f.evaluate('() => window.inputExecuted') is False and dialogs == [] and requests == []
        assert f.evaluate('() => [localStorage.length, sessionStorage.length]') == [0, 0]
        assert f.locator('#body-result script,#body-result img,#body-result iframe').count() == 0


@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_clears_stale_downloads_on_failures(engine):
    """⚠️ Bad UTF-8, over 2 MiB, a non-HTTP(S) URL and nesting deeper than 128 each stop with the download disabled or said why."""
    with _html_import(engine) as (base, context, page, expect, frame):
        f = frame()
        _html_import_pasted(expect, f)
        f.locator('#file-input').set_input_files({'name': 'bad.html', 'mimeType': 'text/html', 'buffer': b'\xff\xfe'})
        expect(f.locator('#download')).to_be_disabled()
        f.locator('#file-input').set_input_files({'name': 'big.html', 'mimeType': 'text/html', 'buffer': b'A' * (2 * 1024 * 1024 + 1)})
        expect(f.locator('#status')).to_contain_text('2 MiB')
        f.locator('#source-url').fill('javascript:alert(1)')
        f.locator('#paste-load').click()
        expect(f.locator('#status')).to_contain_text('HTTP(S)')
        f.locator('#source-url').fill(HTML_IMPORT_SOURCE)
        f.locator('#html-input').fill('<div>' * 129 + 'text' + '</div>' * 129)
        f.locator('#paste-load').click()
        expect(f.locator('#status')).to_contain_text('128')


@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_is_in_the_document_workshop(engine):
    """🏠 One entrance, then the provider's shared tabs; each tab activates its own view."""
    with _html_import(engine) as (base, context, page, expect, frame):
        page.goto(base + '/')
        link = page.locator(DOCUMENT_WORKSHOP_LINK).first
        expect(link).to_be_visible()
        expect(page.locator('.portal-card a[href$="#html-import"], .portal-card a[href$="#format-lab"]')).to_have_count(0)
        expect(page.locator('a[href$="#chat"]').first).to_be_visible()
        expect(page.locator('a[href$="#slide-studio"]').first).to_be_visible()
        link.click()
        group = page.locator('[data-ui-view-group="rich-markdown"]')
        expect(group).to_be_visible()
        for name in ('html-import', 'format-lab', 'rich-markdown'):
            tab = group.locator(f'a[data-ui-nav="{name}"]')
            tab.click()
            expect(tab).to_have_attribute('aria-current', 'page')
            expect(page.locator(f'section[data-ui-view][id="{name}"]')).to_be_visible()
        page.goto(base + '/tools/#maps')
        expect(group).to_be_hidden()


@pytest.mark.parametrize('device', list(HTML_IMPORT_DEVICES))
@pytest.mark.parametrize('engine', HTML_IMPORT_ENGINES)
def test_html_import_in_a_browser_opens_the_source_only_on_a_tap(engine, device):
    """🔗 The chosen source opens only on a tap, in a new tab with no opener and no referrer; an unsafe URL gets no link."""
    with _html_import(engine, device) as (base, context, page, expect, frame):
        f = frame()
        _html_import_pasted(expect, f)
        page.wait_for_load_state('networkidle')
        requests, seen = [], {}
        context.on('request', lambda sent: requests.append(sent.url))

        def fulfilled(route):
            seen['referer'] = route.request.headers.get('referer')
            route.fulfill(content_type='text/html', body='<h1>Selected source</h1>')
        context.route('https://source.example/chosen-source', fulfilled)
        f.locator('#source-url').fill('https://source.example/chosen-source')
        expect(f.locator('#source-open')).to_be_visible()
        assert requests == []
        with context.expect_page() as opened:
            f.locator('#source-open').click()
        popup = opened.value
        popup.wait_for_load_state()
        assert popup.url == 'https://source.example/chosen-source'
        assert popup.evaluate('() => window.opener') is None and seen.get('referer') is None
        popup.close()
        expect(f.locator('#body-result')).to_have_text('見出し 本文 日本語 参照')
        for invalid in ('javascript:alert(1)', 'ftp://example.test/', 'https://user:secret@example.test/', 'https://example.test\\bad'):
            f.locator('#source-url').fill(invalid)
            expect(f.locator('#source-open')).to_be_hidden()
            assert f.locator('#source-open').get_attribute('href') is None, invalid


def test_makimono_is_described_as_capability_integration_not_an_mcp_lab():
    import runpy
    profile = json.loads((ROOT / 'profile.json').read_text(encoding='utf-8'))
    line = next(item for item in profile['currentFocus'] if 'MAKIMONO' in item)
    assert 'Cross-runtime capability integration' in line and 'tool-call experiments' not in line
    lessons = runpy.run_path(str(ROOT / 'scripts/world.py'))['SCHOOL_LESSONS']
    lesson = next(row for rows in lessons.values() for row in rows if row['repo'] == 'MAKIMONO')
    assert '機能統合' in lesson['choices'][lesson['correct']] and '機能統合' in lesson['explanation']
    assert 'MCP' not in lesson['prompt'] + ''.join(lesson['choices'])


def _operations_snapshot():
    return json.dumps({
        'schema': 'integrated-operations/1', 'built_at': '2026-12-09T00:00:00Z',
        'coverage': '取得範囲のみ',
        'integrations': [
            {'repository': 'Aoi', 'open_prs': 0, 'ci': 'FAILED', 'head_sha': 'a' * 40},
            {'repository': 'SSIS', 'open_prs': None, 'ci': 'UNKNOWN'},
        ],
        'counts': [], 'pins': [],
        'queue': [{'id': 'Aoi#1', 'priority': 0, 'title': '観測されたPR', 'open': True,
                   'ci': '失敗', 'flags': ['CI失敗'], 'state': 'ブロッカー', 'next': '証跡確認'}],
        'operations': [{'id': 'ops:01:Aoi', 'repo': 'Aoi', 'title': '確認', 'state': '調査中', 'next': 'CI確認'}],
        'research': {'observed_at': '2026-11-14T00:00:00Z', 'head_sha': 'd' * 40, 'main_sha': 'e' * 40,
                     'scope': '保存済み研究監査。再実行なし。',
                     'cases': [{'id': 'E10', 'registration_status': 'unknown', 'history': [{'at': '2026-11-14', 'state': '調査中'}]}],
                     'sources': {'issue30': {'title': '台帳', 'url': 'https://github.com/myon-bioinformatics/Aoi/issues/30'}},
                     'checks': [{'name': 'CI', 'conclusion': 'success'}]},
        'development_tasks': {'captured_at': '2026-11-24', 'capacity': {'active': 12, 'limit': 15},
                              'tasks': [{'title': '保存済み監査', 'state': '着手中'}],
                              'pr_tracking': [{'repository': 'Aoi', 'number': 1, 'state': '保留'}]},
        'plan': {'order': ['Aoi#1', 'SSIS#2'], 'blocked': ['Aoi#3'],
                 'edges': {'Aoi#1': [], 'SSIS#2': ['Aoi#1'], 'Aoi#3': ['missing#4']},
                 'waiting': {'SSIS#2': ['Aoi#1']}, 'missing': {'Aoi#3': ['missing#4']}, 'cycle': []},
        'comparison': {'available': True, 'previous_at': '2026-12-08T00:00:00Z',
                       'added': [], 'changed': [{'id': 'Aoi#1', 'changes': {'ci': {'before': 'FAILED', 'after': 'SUCCESS'}}}],
                       'absent': [{'id': 'Aoi#5', 'title': 'absence is not closure'}]},
        'history': {'weeks': [{'week': '2026-W49', 'at': '2026-12-04T00:00:00Z'}]},
        'pages_inspections': [{'repository': 'Aoi', 'current_main': False, 'status': 'partial'}],
        'main_workflows': {'runs': [{'repository': 'Aoi', 'run_id': 123, 'attempt': 2,
                                    'current_main': False, 'url': 'https://github.com/myon-bioinformatics/Aoi/actions/runs/123',
                                    'head_sha': 'a' * 40, 'jobs_complete': False,
                                    'jobs': [{'id': 456, 'name': 'test', 'failed_steps': ['pytest']}],
                                    'corpus_ref': {'key': 'myon-bioinformatics/aoi:123', 'exact_cases': []}}]},
        'ci_failure_evidence': {'status': 'available', 'source_sha': 'b' * 40,
                                'runs': {'myon-bioinformatics/aoi:123': {
                                    'repository': 'myon-bioinformatics/Aoi', 'run_id': 123,
                                    'url': 'https://github.com/myon-bioinformatics/Aoi/actions/runs/123',
                                    'cases': [{'id': 'case:1', 'name': 'test_sample', 'attempt': 1,
                                               'head_sha': 'c' * 40, 'historical': True,
                                               'links': {'junit': 'https://github.com/myon-bioinformatics/Err-o-RoadRunner/blob/' + 'b' * 40 + '/case.xml'},
                                               'findings': [{'kind': 'unavailable-endpoint', 'relation': 'has_triage'}]}]}}},
        'records': [{'repository': 'Aoi', 'id': 'Aoi#1', 'title': '<img src=x onerror=alert(1)>',
                     'inventory_absent': True, 'url': 'javascript:alert(1)',
                     'events': [{'type': 'ci', 'run_id': 123, 'attempt': 2,
                                 'corpus_ref': {'key': 'myon-bioinformatics/aoi:123', 'exact_cases': []}}]}],
    }, ensure_ascii=False).encode()


def test_operations_dashboard_reuses_recorded_snapshot(tmp_path):
    import hashlib
    import io
    import pysaiyanweboo as ui

    dashboard = PAGES.load_module('operations_dashboard', 'tools/operations_dashboard.py')
    assert '未取得' in shell_panel('operations')
    raw = _operations_snapshot()
    calls = []

    def read(url, *, timeout):
        calls.append((url, timeout))
        return io.BytesIO(raw)

    dashboard.record(tmp_path, opener=read)
    assert calls == [(dashboard.SOURCE, 30)]
    data = json.loads((tmp_path / dashboard.RECORD).read_text(encoding='utf-8'))
    assert data['source_sha256'] == hashlib.sha256(raw).hexdigest()
    assert data['datasets']['integrations'][0][1] == 0
    assert data['datasets']['integrations'][1][1] is None
    assert data['datasets']['runs'][0][6] is False
    assert data['datasets']['runs'][0][-1]['exact_cases'] == []
    assert data['datasets']['run-jobs'][0][:6] == ['Aoi', 123, 2, 'a' * 40, False, 456]
    assert data['datasets']['record-events'][0][1] == 'Aoi#1'
    assert data['datasets']['record-events'][0][-2]['exact_cases'] == []
    case, = data['datasets']['failure-cases']
    assert case[:7] == ['myon-bioinformatics/Aoi', 123, 'myon-bioinformatics/aoi:123', 'case:1', 'test_sample', 1, 'c' * 40]
    assert case[7] is True and case[10].endswith('/case.xml') and case[11] is None
    assert case[-2] == 'b' * 40
    unavailable = json.loads(raw)
    unavailable['ci_failure_evidence']['status'] = 'unavailable'
    assert dashboard.project(json.dumps(unavailable).encode())['datasets']['failure-cases'] is None
    assert data['datasets']['counts'] == []
    assert data['datasets']['queue'][0][1] == 0
    assert data['datasets']['queue'][0][9:11] == ['ブロッカー', '証跡確認']
    assert data['datasets']['research-cases'][0][3] == 'unknown'
    assert data['datasets']['research-history'][0][:3] == ['E10', '2026-11-14', '調査中']
    assert data['datasets']['research-sources'][0][0] == 'issue30'
    assert data['tasks']['captured_at'] == '2026-11-24'
    assert data['datasets']['development-tasks'][0][0] == '保存済み監査'
    assert data['datasets']['dependency-order'] == [[1, 'Aoi#1', [], None], [2, 'SSIS#2', ['Aoi#1'], ['Aoi#1']]]
    assert data['datasets']['dependency-blocked'] == [['Aoi#3', ['missing#4'], ['missing#4'], []]]
    assert data['datasets']['absent'][0][0] == 'Aoi#5'
    assert data['datasets']['changed'][0][1]['ci']['before'] == 'FAILED'
    assert data['datasets']['weeks'][0][0] == '2026-W49'
    assert data['datasets']['links'] is None
    assert data['datasets']['inspections'][0][3] is False
    absent = json.loads(raw)
    absent['comparison']['available'] = False
    assert dashboard.project(json.dumps(absent).encode())['datasets']['absent'] is None
    del absent['counts']
    assert dashboard.project(json.dumps(absent).encode())['datasets']['counts'] is None
    page = dashboard.panel(ui, tmp_path)
    assert 'operations-integrations-filter' in page and 'operations-runs-filter' in page
    assert 'data-ui-draft="Aoi#1:state"' in page and 'data-ui-draft="Aoi#1:next"' in page
    assert 'data-ui-draft="ops:01:Aoi:next"' in page and 'data-ui-export="ops-records.json"' in page
    assert 'data-ui-export="queue-records.json"' in page and 'data-ui-import' in page
    assert 'ライブ状態ではありません' in page and '2026-11-14T00:00:00Z' in page
    assert 'operations-dependency-order-filter' in page and 'operations-absent-filter' in page
    assert '2026-12-08T00:00:00Z' in page and '一覧からの不在をマージ・クローズとは判定しません' in page
    assert '<td>0</td>' in page and 'data-missing' in page
    assert '観測済みの行: 0件' in page and data['source_sha256'] in page
    assert 'https://github.com/myon-bioinformatics/Aoi/actions/runs/123' in page
    assert '&lt;img src=x onerror=alert(1)&gt;' in page and '<img src=x onerror=alert(1)>' not in page
    assert 'href="javascript:' not in page
    panels = PAGES.card_parts(ui, tmp_path, recorded=True)
    assert 'tools/#operations' in panels
    assert 'operations-integrations-filter' in panels['tools/#operations'].decode()
    with pytest.raises(ValueError, match='invalid audit snapshot'):
        dashboard.record(tmp_path, opener=lambda *args, **kwargs: io.BytesIO(b'{}'))
    assert not (tmp_path / dashboard.RECORD).exists()
    assert 'このビルドでは監査データを取得していません' in dashboard.panel(ui, tmp_path)


def test_operations_dashboard_browser(tmp_path):
    import io
    import pysaiyanweboo as ui

    sync_api = pytest.importorskip('playwright.sync_api')
    dashboard = PAGES.load_module('operations_dashboard', 'tools/operations_dashboard.py')
    dashboard.record(tmp_path, opener=lambda *args, **kwargs: io.BytesIO(_operations_snapshot()))
    document = dashboard.panel(ui, tmp_path).encode()
    shell = PAGES.render_shell(ui, {'tools/#operations': (document, None)})
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel='chromium')
        except Exception as exc:
            pytest.skip(f'Chromium is not installed: {exc}')
        try:
            for width in (320, 1280):
                for theme in ('light', 'dark'):
                    page = browser.new_page(viewport={'width': width, 'height': 840}, color_scheme=theme)
                    page.route('https://**', lambda route: route.abort())

                    def serve(route):
                        path = urlparse(route.request.url).path
                        if path == '/tools/':
                            route.fulfill(body=shell, content_type='text/html')
                        else:
                            local = SITE / path.lstrip('/')
                            if local.is_file():
                                route.fulfill(path=str(local))
                            else:
                                route.abort()

                    page.route('http://portfolio.test/**', serve)
                    page.goto('http://portfolio.test/tools/#operations')
                    table = page.locator('#operations-integrations')
                    sync_api.expect(table).to_be_visible()
                    sync_api.expect(table.locator('tbody tr:visible')).to_have_count(2)
                    page.locator('#operations-integrations-filter').fill('SSIS')
                    sync_api.expect(table.locator('tbody tr:visible')).to_have_count(1)
                    sync_api.expect(table.locator('tbody tr:visible')).to_contain_text('SSIS')
                    page.locator('label[for="ui-tabs-operations-datasets-2"]').click()
                    sync_api.expect(page.locator('#operations-runs')).to_be_visible()
                    sync_api.expect(page.locator('#operations-run-jobs')).to_contain_text('pytest')
                    sync_api.expect(page.locator('#operations-failure-cases')).to_contain_text('test_sample')
                    sync_api.expect(page.locator('#operations-failure-cases a[href$="/case.xml"]')).to_have_count(1)
                    page.locator('label[for="ui-tabs-operations-datasets-5"]').click()
                    sync_api.expect(page.locator('#operations-dependency-order')).to_be_visible()
                    sync_api.expect(page.locator('#operations-dependency-blocked')).to_contain_text('missing#4')
                    page.locator('label[for="ui-tabs-operations-datasets-6"]').click()
                    sync_api.expect(page.locator('#operations-absent')).to_contain_text('Aoi#5')
                    page.locator('label[for="ui-tabs-operations-datasets-4"]').click()
                    sync_api.expect(page.locator('#operations-queue')).to_contain_text('CI失敗')
                    state = page.locator('[data-ui-draft="Aoi#1:state"]')
                    next_action = page.locator('[data-ui-draft="Aoi#1:next"]')
                    sync_api.expect(state).to_have_value('block')
                    next_action.fill('ブラウザ内の記録')
                    next_action.press('Tab')
                    state.select_option('hold')
                    sync_api.expect(page.locator('#operations-queue-drafts-board [data-ui-export]')).to_be_hidden()   # 💾 of the header saves it
                    save = page.locator('#tools-chrome > .ui-world-side [data-menu="save"]')
                    save.locator(':scope > summary').click()
                    with page.expect_download() as download:
                        save.locator('[data-chrome-io-row]').get_by_role('button', name='🔎 優先確認の記録').click()
                    assert download.value.suggested_filename == 'queue-records.json'
                    page.reload()
                    page.locator('label[for="ui-tabs-operations-datasets-4"]').click()
                    sync_api.expect(next_action).to_have_value('ブラウザ内の記録')
                    sync_api.expect(state).to_have_value('hold')
                    page.locator('label[for="ui-tabs-operations-datasets-7"]').click()
                    sync_api.expect(page.locator('#operations-research-cases')).to_contain_text('unknown')
                    sync_api.expect(page.locator('#operations-development-tasks')).to_contain_text('保存済み監査')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.close()
        finally:
            browser.close()



def test_rich_markdown_text_formats_reuse_markdown_provider():
    import base64
    import markdown as md

    rich = _front()._rich_markdown()
    original = "# 日本語\n\n**文字**\n"
    assert rich.opened_text("a.MD", original) == original
    assert rich.opened_text("a.txt", original) == original
    html_source = "<h1>日本語</h1><p><strong>文字</strong></p><script>bad()</script>"
    result = rich.opened_text("a.htm", html_source)
    assert result == md.html_to_markdown(html_source) and "# 日本語" in result and "bad()" not in result
    csv_source = '名前,値\n"東京,横浜",2\n'
    table = rich.opened_text("a.csv", csv_source)
    data = '{"名前":"日本語","値":2}'
    fenced = rich.opened_text("a.JSON", data)
    assert md.markdown_to_json(fenced) == {"名前": "日本語", "値": 2}
    assert rich.opened_text("a.xml", "<script>text</script>") == md.code_block("<script>text</script>", "xml")
    def read(kind, text):
        return base64.b64decode(rich.saved(kind, text, "2026-12-10T00:00:00Z")["base64"]).decode()
    assert read("txt", original) == original
    assert read("csv", table) == csv_source
    assert json.loads(read("json", fenced)) == json.loads(data)
    for kind, source in (("csv", original), ("json", original)):
        with pytest.raises(ValueError):
            read(kind, source)
    with pytest.raises(ValueError, match="未対応"):
        rich.opened_text("a.exe", original)
    with pytest.raises(ValueError, match="2 MiB"):
        rich.opened_text("a.html", "x" * (2 ** 21 + 1))
