"""🔤 #855: 表記揺れのうち、辞書で決められるものをそろえる。

- 「サーバ」は「サーバー」にそろえる。
- 容量の「約491 MB」は「約 560 MB」「約 107 MB」と同じく、約・数字・単位の間に空白を入れる。小数（約 2.28 GB）も見る。
- 「初回だけ」は「初回のみ」に、「端末の中」は「端末内」にそろえる。
- 「モデルを読む」は「モデルを読み込む」にそろえる。
"""
import importlib.util
import re
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BARE_SERVER = re.compile(r'サーバ(?!ー)')
TIGHT_SIZE = re.compile(r'約\d+(?:\.\d+)?\s*[KMGT]B|約 \d+(?:\.\d+)?[KMGT]B|約\d+(?:\.\d+)? [KMGT]B')
SOURCES = ('docs/site.md', 'README.md', 'docs/pre-publish-landmines.md', 'scripts/world.py', 'tools/rich_markdown.py')


def test_sources_use_server_and_spaced_sizes():
    for name in SOURCES:
        text = (ROOT / name).read_text(encoding='utf-8')
        assert not BARE_SERVER.search(text), name
        assert not TIGHT_SIZE.search(text), name


def test_sources_use_one_wording_for_first_load_and_device():
    for name in SOURCES:
        text = (ROOT / name).read_text(encoding='utf-8')
        assert '初回だけ' not in text, name
        assert '端末の中' not in text, name
        assert 'モデルを読む' not in text, name
    site = (ROOT / 'docs/site.md').read_text(encoding='utf-8')
    assert 'llama.cpp をページの中で' not in site
    assert 'ブラウザの中の判定モデル' not in site
    assert 'ページの中の MCP サーバー' not in site


def test_ask_help_is_not_the_long_repeated_explanation():
    text = (ROOT / 'docs/site.md').read_text(encoding='utf-8')
    line = next(line for line in text.splitlines() if line.startswith('  page_expect_ask:'))
    assert len(line) < 320, len(line)
    assert '107 MB' in line and '428 MB' not in line
    assert '単位の質問はモデルを読み込まずに単位計算機が答えます' in line
    assert '初回のみ約 560 MB' in line and '`--no-nli`' in line and '`--lite`' in line
    does = next(line for line in text.splitlines() if line.strip().startswith('does:') and 'llama.cpp' in line)
    assert len(does) < 260, len(does)
    for token in ('560 MB', '107 MB', '491 MB', '--nli', '--no-nli', '--lite'):
        assert token in does, token
    world = (ROOT / 'scripts/world.py').read_text(encoding='utf-8')
    assert '約 560 MB のモデル' in world
    assert 'MBの' not in world


@pytest.fixture(scope='module')
def site():
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    return pages.stage_once(Path(tempfile.mkdtemp(prefix='wording-855-')))


def test_built_pages_use_server_and_spaced_sizes(site):
    for name in ('index.html', 'tools/index.html'):
        text = (site / name).read_text(encoding='utf-8')
        assert not BARE_SERVER.search(text), name
        assert not TIGHT_SIZE.search(text), name
        assert 'サーバー' in text
        assert '初回だけ' not in text, name
        assert '端末の中' not in text, name
        assert 'モデルを読む' not in text, name


def test_document_privacy_wording_in_published_views(site):
    from scripts.project_pages import view_markup

    field_message = '値はこの端末内だけで使い、自動保存しません。'
    edit_message = '直した文字はこの端末内だけで使います。'
    for name in ('better-than-word', 'pdf-studio'):
        text = view_markup(site, name)
        assert text is not None, name
        assert field_message.replace('端末内', '端末の中') not in text, name
        if name == 'pdf-studio':
            assert field_message in text
            assert edit_message in text
            assert edit_message.replace('端末内', '端末の中') not in text
        else:
            assert field_message not in text
            assert 'data-document-fields' not in text
