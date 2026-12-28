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
    for english in ('About', 'send', 'done', 'Views', '💬 message'):
        assert f'aria-label="{english}"' not in tools, english
    assert 'aria-label="自己紹介"' in tools
    assert 'aria-label="送る"' in tools
