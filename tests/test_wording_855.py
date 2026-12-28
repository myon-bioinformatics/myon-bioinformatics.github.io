"""🔤 #855: 表記揺れのうち、辞書で決められるものをそろえる。

- 「サーバ」は「サーバー」にそろえる。
- 容量の「約491 MB」は「約 560 MB」「約 107 MB」と同じく、約・数字・単位の間に空白を入れる。
"""
import importlib.util
import re
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BARE_SERVER = re.compile(r'サーバ(?!ー)')
TIGHT_SIZE = re.compile(r'約\d+\s*[KMGT]B')


def test_manuscript_and_readme_use_server_and_spaced_sizes():
    for name in ('docs/site.md', 'README.md'):
        text = (ROOT / name).read_text(encoding='utf-8')
        assert not BARE_SERVER.search(text), name
        assert not TIGHT_SIZE.search(text), name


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
