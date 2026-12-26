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
