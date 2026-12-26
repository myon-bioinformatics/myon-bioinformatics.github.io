"""🌐 The English front page names its centrality measures in English, and favorites say they are empty (#834)."""
import html
import json
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = runpy.run_path(str(ROOT / "scripts/project_pages.py"))
SCORES = {
    "degree": 16,
    "closeness": 0.864,
    "harmonic": 17.5,
    "betweenness": 30.08,
    "pagerank": 0.139,
    "eigenvector": 0.401,
}


def test_front_centrality_labels_start_in_english_and_keep_japanese():
    markup = PAGES["centrality_markup"](SCORES, localized=True)
    assert ">degree</span>" in markup
    assert ">次数</span>" not in markup
    texts = html.unescape(markup)
    assert '"ja": "次数"' in texts
    assert '"en": "degree"' in texts
    tools = PAGES["centrality_markup"](SCORES, localized=True, initial="ja")
    assert ">次数</span>" in tools
    assert ">degree</span>" not in tools
    plain = PAGES["centrality_markup"](SCORES)
    assert "次数 16" in plain
    assert "data-texts" not in plain


def test_front_favorites_empty_state_is_words_not_a_star():
    page = PAGES["render_front"]()["index.html"].decode("utf-8")
    assert '<p class="ui-world-empty" aria-hidden="true">☆</p>' not in page
    assert "No favorites yet" in page
    assert "お気に入りはまだありません" in page
    assert 'data-texts="{"en"' not in page


JP = __import__('re').compile(r'[\u3040-\u30ff\u3400-\u9fff]')


def _front():
    return PAGES["render_front"]()["index.html"].decode("utf-8")


def test_front_manual_and_hints_start_in_english_and_keep_japanese():
    """❓ 💡 #834: the English top page's manual and hints read in English, with the Japanese kept for 🌐."""
    page = _front()
    start = page.index('<button type="button" lang="ja" class="ui-button ui-sheet-open" data-ui-sheet-open="home-manual"')
    end = page.index('</dialog></div></div>', page.index('id="home-hint-4-steps"'))
    help_html = page[start:end]
    for ja, en in (("トップと 🧰 Tools の 🏠 の使い方です。", "How to use the top page and 🏠 in 🧰 Tools."),
                   ("ページの目次（見出し）が並び、押すとそこへ移ります。", "Lists the page contents (its headings); press one to go there."),
                   ("スキップ", "Skip")):
        assert f'>{html.escape(en, quote=False)}</span>' in help_html, en
        assert f'">{ja}<' not in help_html, ja
        assert f'"ja": "{ja}"' in html.unescape(help_html), ja
    assert 'aria-label="最初"' not in help_html and 'aria-label="First"' in help_html
    # every visible wording of the manual and hints is English or an emoji now
    visible = [t.strip() for t in __import__('re').findall(r'>([^<>]+)<', __import__('re').sub(r'<script.*?</script>', '', help_html, flags=__import__('re').S))]
    assert not [t for t in visible if JP.search(t)], [t for t in visible if JP.search(t)]


def test_front_chat_controls_start_in_english_and_keep_japanese():
    """💬 #834: the chat's design choice and command picker labels on the English top page."""
    page = _front()
    for ja, en in (("標準（アイコン）", "Standard (icons)"), ("読書（文字ラベル）", "Reading (text labels)"),
                   ("調査（根拠・判定カード）", "Investigation (evidence and verdict cards)")):
        assert f'>{en}</option>' in page and f'>{ja}</option>' not in page
    assert '>Screen design</span>' in page and '>画面デザイン<' not in page
    assert 'placeholder="Ask a question, or type /help for commands"' in page
    summary = __import__('re').search(r'<summary data-front-words="[^"]*"[^>]*>([^<]*)</summary>', page)
    assert summary and summary.group(1) == '🧰 Functions &amp; options'
    assert '<span' not in summary.group(0)   # the design binder needs a text-only summary
    assert '>🗂 Compression · 🔌 MCP</span>' in page
    tools = PAGES  # /tools/ keeps its Japanese chat controls


def test_front_filter_says_when_nothing_matches_and_offers_to_clear():
    """🈳 #834: 0 matches shows a localized message and a clear button."""
    page = _front()
    assert 'id="projects-empty" hidden' in page and 'id="projects-clear"' in page
    assert "No repositories match this search or topic." in page and "Clear filters" in page
    assert "検索・トピックに合うリポジトリはありません。" in page and "絞り込みを解除" in page
    assert "shelf.scrollLeft = 0" in page   # ⏮ #887: a changed filter starts at the first card
