"""♿ #866: / と /tools/ の aria-label を、そのページの言語にそろえる。"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_built_pages_align_aria_label_language():
    import importlib.util
    import tempfile
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    site = pages.stage_once(Path(tempfile.mkdtemp(prefix='aria-866-')))
    front = (site / 'index.html').read_text(encoding='utf-8')
    tools = (site / 'tools/index.html').read_text(encoding='utf-8')
    japanese = [label for label in re.findall(r'aria-label="([^"]*)"', front)
                if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', label)]
    assert japanese == []
    assert 'aria-label="Close"' in front
    # The font preview deliberately shows Japanese glyphs even on an English page.
    for page in (front, tools):
        sample = re.search(r'<span[^>]*data-ui-font-sample[^>]*>あいう ABC 123</span>', page)
        assert sample and 'lang="ja"' in sample.group(0)

    for english in ('About', 'send', 'done', 'Views', '💬 message'):
        assert f'aria-label="{english}"' not in tools, english
    assert 'aria-label="自己紹介"' in tools
    assert 'aria-label="送る"' in tools


def test_front_table_labels_keep_both_languages_and_scripts_are_not_rewritten():
    import importlib.util
    import json
    import html as html_lib
    import tempfile
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    site = pages.stage_once(Path(tempfile.mkdtemp(prefix='aria-866-labels-')))
    front = (site / 'index.html').read_text(encoding='utf-8')
    for ja, en in pages._FRONT_LABEL_EN.items():
        tag = re.search(rf'<[^>]*aria-label="{re.escape(en)}"[^>]*>', front)
        assert tag, en
        labels = re.search(r' data-labels="([^"]*)"', tag.group(0))
        assert labels, tag.group(0)
        words = json.loads(html_lib.unescape(labels.group(1)))
        assert words['ja'] == ja and words['en'] == en

    scripted = '<script>const sample = \'<i title="done" aria-label="send"></i>\';</script><span aria-label="done"></span>'
    rewritten = pages.japanese_tools_labels(scripted)
    assert 'title="done"' in rewritten and 'aria-label="send"' in rewritten
    assert '<span aria-label="完了"></span>' in rewritten

    for ja, en in (('SI 基本単位での値', 'Value in SI base units'), ('先に温める', 'Warm up ahead')):
        script = f'<script>el.setAttribute("aria-label", "{ja}");</script>'
        front_out = pages.english_front_labels(script + f'<b aria-label="{ja}"></b>')
        assert script in front_out
        assert f'<b aria-label="{en}"' in front_out

    views = sorted((site / 'tools/views').glob('*.html'))
    assert views
    for view in views:
        text = view.read_text(encoding='utf-8')
        markup = re.sub(r'<(script|style)\b[^>]*>.*?</\1\s*>', '', text, flags=re.S | re.I)
        for english in ('About', 'send', 'done', 'Views', '💬 message'):
            assert f'aria-label="{english}"' not in markup, (view.name, english)
            assert f'title="{english}"' not in markup, (view.name, english)


def test_external_chat_scripts_keep_their_own_language_labels():
    """🧺 #853 で外に出したチャット script は、aria-label を言語に合わせて自分で付ける。HTML の書き換え対象ではない。"""
    import importlib.util
    import tempfile
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    site = pages.stage_once(Path(tempfile.mkdtemp(prefix='aria-866-shared-')))
    front = (site / 'index.html').read_text(encoding='utf-8')
    japanese = [label for label in re.findall(r'aria-label="([^"]*)"', front)
                if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', label)]
    assert japanese == []
    assert 'CHROME_TEXT=' not in front
    chrome = (site / pages.CHAT_CHROME_FILE).read_text(encoding='utf-8')
    assert 'CHROME_TEXT=' in chrome
    assert 'named(input,"💬 メッセージ","💬 message")' in chrome
    assert 'named(send,"送信","send")' in chrome
    page_chat = (site / pages.CHAT_PAGE_FILE).read_text(encoding='utf-8')
    assert 'aria-label="send"' not in page_chat and 'aria-label="done"' not in page_chat


def test_tools_restore_label_is_japanese_and_duplicate_once_is_shared():
    """♿ #866: /tools/ の戻すラベルは日本語だけにし、別々の module が持っていた once は ui.js から読む。"""
    import importlib.util
    import tempfile
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    site = pages.stage_once(Path(tempfile.mkdtemp(prefix='aria-866-left-')))
    front = (site / 'index.html').read_text(encoding='utf-8')
    tools = (site / 'tools/index.html').read_text(encoding='utf-8')
    assert 'aria-label="保存した JSON から戻す"' not in tools
    assert 'aria-label="保存した記録から戻す"' in tools
    assert '保存した記録から戻す' in tools
    assert front.count('function once(kind,el)') == 0
    assert front.count('import {once}') == 2
    assert 'import {once} from "./tools/vendor/pswb/js/ui.js"' in front
    assert 'far.innerHTML=text' not in tools
    assert 'far.content.replaceChildren' in tools
    assert 'aria-label="Close"' in front
    assert 'aria-label="Close" title="Close" data-t="close" aria-description="Chat"' in front
    assert 'aria-label="About" aria-description="open"' in front
    assert 'parsed.head.childNodes' in tools


def test_door_and_example_labels_identify_destinations_and_targets(tmp_path):
    from collections import Counter
    from html.parser import HTMLParser
    from scripts import project_pages
    from scripts.cli_support import rich_markdown

    class Labels(HTMLParser):
        def __init__(self):
            super().__init__()
            self.copy_names = []
            self.options = []
            self.in_door = False
            self.option = None

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == 'button' and 'data-example-copy' in attrs:
                self.copy_names.append(attrs['aria-label'])
                assert attrs['title'] == '写す'
            if tag == 'select' and attrs.get('id') == 'door-select':
                self.in_door = True
            if self.in_door and tag == 'option':
                self.option = [attrs['value'], '']

        def handle_data(self, text):
            if self.option is not None:
                self.option[1] += text

        def handle_endtag(self, tag):
            if tag == 'option' and self.option is not None:
                self.options.append(self.option)
                self.option = None
            if tag == 'select':
                self.in_door = False

    site = project_pages.stage_once(tmp_path)
    door = Labels()
    door.feed((site / 'tools/index.html').read_text())
    by_href = dict(door.options)
    for name in ('Aoi', 'QueRyu', 'BlueProbe', 'ONTO', 'TaxOntOy', 'Ironmate'):
        assert by_href[f'https://myon-bioinformatics.github.io/{name}/'].endswith(f'{name} · Pages')
        assert by_href[f'https://github.com/myon-bioinformatics/{name}'].endswith(f'{name} · GitHub')
    assert all(n == 1 for n in Counter(label for _, label in door.options).values())

    # Include controls from lazily fetched markup, not just the initial shell.
    examples = Labels()
    for path in sorted((site / 'tools/views').glob('examples*.html')):
        examples.feed(path.read_text())
    assert len(examples.copy_names) >= 100
    assert len(set(examples.copy_names)) == len(examples.copy_names)
    assert all(name.startswith('写す：') and ('（各工房 ' in name or '（文書見本 ' in name)
               for name in examples.copy_names)
    assert any('単位付き算出' in name for name in examples.copy_names)

    # Escaped code remains intact and does not become markup in the name.
    rendered = rich_markdown.example_buttons(
        '<h2>例 &amp; 条件</h2><pre><code>&lt;a &quot;x&quot;&gt;</code></pre>'
        '<pre><code>&lt;a &quot;x&quot;&gt;</code></pre>', [], {})
    sample = Labels()
    sample.feed(rendered)
    assert len(sample.copy_names) == 2 and len(set(sample.copy_names)) == 2
    assert all('例 & 条件' in n and '<a "x">' in n for n in sample.copy_names)
    assert rendered.count('&lt;a &quot;x&quot;&gt;</code>') == 2


def test_aria_contract_in_page_sources():
    """♿ #1050: a labelled div has a role, a th says its scope, aria-selected only on tabs, a modal dialog keeps Tab inside,
    and the world's invisible radios show their keyboard focus on their labels."""
    sources = {path.name: path.read_text(encoding='utf-8') for path in (ROOT / 'scripts').glob('*.py')}
    for name, text in sources.items():
        for tag in re.findall(r'<div\b[^>]*\baria-label=[^>]*>', text):
            assert 'role=' in tag, (name, tag)
        for tag in re.findall(r'<th\b[^>]*>', text):
            assert 'scope=' in tag, (name, tag)
        if 'aria-selected' in text:
            assert 'role="tab"' in text or "role:'tab'" in text or 'role:"tab"' in text, name
    world = sources['world.py']
    assert world.count("'aria-modal','true'") == 1 and '"aria-modal":' not in world and "e.key==='Tab'" in world   # 🪟 the ask is modal; the game card is not
    import importlib.util
    spec = importlib.util.spec_from_file_location('world', ROOT / 'scripts/world.py')
    W = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(W)
    css = W.world_css(W.example_data('cities'))
    wid = W.world_validate(W.example_data('cities'))['id']
    for radio in re.findall(rf'id="({re.escape(wid)}-(?:floor|cat)-[^"]+)"', W.world_html(W.example_data('cities'))):
        assert f':has(#{radio}:focus-visible) label[for="{radio}"]{{outline:' in css, radio
