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

    front_script = '<script>el.setAttribute("aria-label", "部位");</script><b aria-label="部位"></b>'
    front_out = pages.english_front_labels(front_script)
    assert 'aria-label", "部位"' in front_out
    assert 'aria-label="Part"' in front_out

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
