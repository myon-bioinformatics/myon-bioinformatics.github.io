"""🧰 #867: local bugs and brittle text replacements in tools/rich_markdown.py, each fixed without changing what the site draws today."""
from types import SimpleNamespace

import markdown as md
import pysaiyanweboo as ui
import pytest

from scripts.cli_support import rich_markdown as RICH

TOPIC = "## 🧪 Topic\n\nprose\n\n```toon\nestimate:\n  id: one\n```\n\n"


def test_a_topic_leaves_the_manuscript_for_its_card_and_one_shown_in_an_example_stays():
    shown = "## How\n\n````markdown\n" + TOPIC + "````\n\n"
    text = "intro\n\n" + TOPIC + shown + "## After\n\ny\n"
    assert RICH.estimate_sections(text) == [TOPIC]
    assert RICH.picked_out(text, "simulation") == "intro\n\n" + shown + "## After\n\ny\n"
    assert RICH.picked_out(text, "motion") == text


def test_a_note_title_becomes_h2_but_an_h1_in_an_example_or_comment_stays():
    markup = ('<h1 id="top">Note</h1>\n<pre><code class="language-html">&lt;h1&gt;x&lt;/h1&gt;\n<h1>raw</h1>\n</code></pre>\n'
              '<!-- <h1>comment</h1> -->\n<code><h1>inline</h1></code>\n<script type="text/plain"><h1>s</h1></script>\n'
              '<h1 class="again">Second</h1></h1>')
    assert RICH._without_note_title(markup) == markup.replace('<h1 id="top">Note</h1>', '<h2 id="top">Note</h2>').replace(
        '<h1 class="again">Second</h1></h1>', '<h2 class="again">Second</h2></h2>')


def test_the_simulation_library_notes_keep_their_titles_as_h2():
    library = RICH.simulation_library_html()
    assert "<h1" not in library and library.count("<h2") >= len(RICH.simulation_entries())


def test_the_footnote_styles_come_directly_from_markdown_footnote_stylesheet():
    fragment = RICH.render_fragment("脚注つき[^1]\n\n[^1]: 補足\n", build_time={})
    assert RICH.notation_css(fragment, md) == md.footnote_stylesheet() + RICH.FOOTNOTE_THEME_CSS
    custom = SimpleNamespace(footnote_stylesheet=lambda: ".footnotes{color:inherit}")
    assert RICH.notation_css(fragment, custom) == ".footnotes{color:inherit}" + RICH.FOOTNOTE_THEME_CSS


def test_a_saved_text_file_is_named_as_a_file_name_any_system_takes():
    assert RICH.saved("markdown", '# a/b:c*d?"e<f>g|h\n\nbody\n', None)["name"] == "a b c d e f g h.md"
    assert RICH.saved("txt", "# ../secret\n\nbody\n", None)["name"] == ".. secret.txt"
    assert RICH.saved("base64", "# ///\n\nbody\n", None)["name"] == "文書.md.b64"
    assert RICH.saved("markdown", "# Title with spaces\n\nbody\n", None)["name"] == "Title with spaces.md"
    assert RICH.saved("markdown", "# 目次の確認\n\nbody\n", None)["name"] == "目次の確認.md"


def test_a_japanese_help_says_its_language_whatever_the_attribute_order():
    markup = ('<button class="ui-button" type="button" data-chrome-help="manual">❓ 使い方</button>'
              '<dialog class="ui-sheet" id="k-manual" data-ui-sheet></dialog><button type="button">✖️</button>')
    marked = RICH._in_japanese(markup, "k-manual")
    assert marked.count('lang="ja"') == 2 and '<dialog class="ui-sheet" id="k-manual" lang="ja"' in marked
    assert '<button type="button">✖️</button>' in marked
    assert RICH._in_japanese(marked, "k-manual") == marked   # already said: not said twice
    # as PySaiyanWeBoo writes it today, lang goes where the earlier replacement put it
    today = '<button type="button" class="ui-button">❓</button><dialog class="ui-sheet" id="k-manual">'
    assert RICH._in_japanese(today, "k-manual") == (
        '<button type="button" lang="ja" class="ui-button">❓</button><dialog class="ui-sheet" id="k-manual" lang="ja">')


def test_every_manuscript_help_is_unchanged_and_a_manual_carries_its_notation_styles():
    for tool in ("better-than-word", "pdf-studio", "slide-studio", "simulation", "motion", "molecule"):
        _, parts = RICH.help_parts(ui, RICH.read(f"docs/site.md#{tool}"), tool)
        for part in parts:
            assert part["html"].startswith('<button type="button" lang="ja" '), tool
    styled = RICH.help_parts(ui, "# t\n\n## ❓ 使い方\n\n> [!NOTE]\n> 確認します。\n\n脚注[^a]。\n\n[^a]: 注です。\n", "x")[1][0]
    assert ".markdown-alert" in styled["css"] and ".footnotes" in styled["css"]


def test_the_mock_stylesheet_leaves_the_manual_only_as_its_own_style_element():
    import ascii_artist as aa

    embedded = "<style>" + aa.figure_css("ui-mock") + "</style>"
    sketch = "# t\n\n## ❓ 使い方\n\n```toon\nui-mock:\n  title: 案\n  parts[1]{kind,text}:\n    text,保存\n```\n"
    assert embedded in RICH.render_fragment(sketch, build_time={})
    manual = RICH.help_parts(ui, sketch, "x")[1][0]
    assert embedded not in manual["html"] and aa.figure_css("ui-mock") in manual["css"]
    shown = "## ❓ 使い方\n\n```html\n" + embedded + "\n```\n"
    fragment = RICH.render_fragment(shown.split("\n", 1)[1], build_time={}).strip()
    if embedded in fragment:   # the example shows the text escaped, so nothing to move
        pytest.fail("a code example kept a raw style element")


def test_figure_strips_ignores_figures_in_code_and_comments_and_skips_nested_strips():
    markup = (
        '<figure class="demo">one</figure>\n<figure class="demo">two</figure>'
        '<!-- <figure class="demo">c1</figure><figure class="demo">c2</figure> -->'
        '<pre><code><figure class="demo">p1</figure><figure class="demo">p2</figure></code></pre>'
        '<figure class="aa-term">t1</figure>\n<figure class="aa-term">t2</figure>'
    )
    out = RICH.figure_strips(markup)
    assert out.count('class="ui-shelf-row"') == 1
    assert '<li><figure class="demo">one</figure></li><li><figure class="demo">two</figure></li>' in out
    assert '<!-- <figure class="demo">c1</figure><figure class="demo">c2</figure> -->' in out
    assert '<pre><code><figure class="demo">p1</figure><figure class="demo">p2</figure></code></pre>' in out
    assert '<figure class="aa-term">t1</figure>\n<figure class="aa-term">t2</figure>' in out


def test_module_loads_package_dir_and_registers_submodule_imports(tmp_path, monkeypatch):
    import importlib
    import sys

    pkg = tmp_path / "tmp_pkg_867"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("VALUE = 1\n", encoding="utf-8")
    (pkg / "sub.py").write_text("from . import VALUE\nDOUBLE = VALUE * 2\n", encoding="utf-8")
    monkeypatch.delitem(sys.modules, "tmp_pkg_867", raising=False)
    monkeypatch.delitem(sys.modules, "tmp_pkg_867.sub", raising=False)
    try:
        loaded = RICH._module("tmp_pkg_867", pkg / "__init__.py", package_dir=pkg)
        assert sys.modules["tmp_pkg_867"] is loaded
        assert importlib.import_module("tmp_pkg_867.sub").DOUBLE == 2
    finally:
        sys.modules.pop("tmp_pkg_867.sub", None)
        sys.modules.pop("tmp_pkg_867", None)



def test_long_workshop_introduction_has_one_exact_source_and_explicit_topics():
    import re

    def intro(tool):
        page = RICH.read("docs/site.md#" + tool).partition("\n")[2]
        fence, = RICH._app_fences(page, re.escape(tool))
        source = page[:fence.start()].strip()
        full = RICH.render_fragment(source, build_time={}).strip()
        return source, full, RICH.app_intro_topics(source, full, tool)

    source, full, compact = intro("round-face-studio")
    assert len(source) == 246
    selected = re.findall(r'data-source-sentence="(\d+)" data-intro-topic="([^"]+)"', compact)
    assert selected == [("1", "できること"), ("2", "使い方"), ("4", "反映・保存")]
    assert re.findall(r'data-source-sentence="(\d+)" data-intro-caveat=""', compact) == ["6"]
    assert '読み上げ中・終了後に要点へ戻す' in compact
    sentences = re.findall(r'<span class="app-intro-sentence"[^>]*>(.*?)</span>', compact)
    assert len(sentences) == 7 and "<p>" + "".join(sentences) + "</p>" == full
    assert '<code>face</code>' in sentences[2]
    assert "保存されません" in sentences[5]
    assert 'aria-controls="round-face-studio-intro-source"' in compact
    assert 'id="round-face-studio-intro-source"' in compact
    for tool in ("rotation-studio", "pdf-studio"):
        short, original, shown = intro(tool)
        assert len(short) < 110 and shown == original
    for other in (source.replace("。", "。\n\n", 1), "English text. " * 25, source.replace("顔", "[顔](#face)", 1),
                  "これは説明です。" * 20):
        fragment = RICH.render_fragment(other, build_time={}).strip()
        assert RICH.app_intro_topics(other, fragment, "probe") == fragment
    assert RICH.app_intro_topics(source, full.replace("丸顔", "別の顔", 1), "probe") != compact
    assert RICH.app_intro_topics(source, full.replace("丸顔", "別の顔", 1), "probe") == full.replace("丸顔", "別の顔", 1)
