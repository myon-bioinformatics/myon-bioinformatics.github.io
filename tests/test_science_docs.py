"""Regression tests for Rich Markdown science notes in docs/."""

import re
from pathlib import Path

import markdown as md

from tools import rich_markdown

ROOT = Path(__file__).resolve().parents[1]
FIGURES = ("ascii-figure", "dragowing-figure", "toon")


def test_every_preset_note_draws_its_figures_without_scripts_and_its_links_resolve() -> None:
    """📚 One check over the catalog, not one test per note: each figure fence is drawn (a TOON fence is named, so a
    typo leaves a code block), the page has no <script>, and each link into this repository points at a file in it."""
    for path, _ in rich_markdown.preset_entries():
        text = (ROOT / path).read_text(encoding="utf-8")
        html = rich_markdown.render_fragment(text, build_time={}, raw_html=True)
        assert not any(f"language-{fence}" in html for fence in FIGURES), path
        assert "<script" not in html, path
        for target in re.findall(r"\]\(https://github\.com/myon-bioinformatics/myon-bioinformatics\.github\.io/blob/main/([^)\s#]+)", text):
            assert (ROOT / target).is_file(), (path, target)


def test_science_rich_markdown_docs_render_with_condition_tables_and_figures() -> None:
    for name, expect_table in (
        ("heat-pump.md", False),
        ("fluidized-filter.md", True),
        ("stacked-spring.md", True),
        ("bottleneck-queue.md", True),
        ("semicircular-rail.md", True),
    ):
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        html = rich_markdown.render_fragment(text, build_time={}, raw_html=True)
        assert "dragowing-figure" in html, name
        assert "<math" in html, name
        assert 'class="ui-params"' not in html, name                     # 🗑 no sliders: the values are a TOON table
        if expect_table:
            assert "| 条件 | 値 |" in text and "| 代表値 | 値 |" in text and html.count("<table") >= 2, name


def test_time_is_moved_by_scrolling_not_by_buttons_on_the_page_and_in_the_terminal() -> None:
    """🎚️ The nephron note's time: one scroll strip per line chart and per stepped window, no radios; the
    terminal reads the chart as one exact table, a row per time."""
    text = (ROOT / "docs/nephron-filtration.md").read_text(encoding="utf-8")
    html = rich_markdown.render_fragment(text, build_time={}, raw_html=True)
    assert html.count('class="dw-read"') >= 1 and 'class="aa-term-frames"' in html
    assert 'type="radio"' not in html and "@supports" not in html
    terminal = rich_markdown.render_terminal(text, color=False, width=80)
    assert "系列1:" not in terminal                                     # one table per chart, not a second copy
    assert "3 | 63.212 | 31.606 | 0" in terminal


def test_git_merge_strategies_note_is_a_definition_list_with_static_diagrams() -> None:
    text = (ROOT / "docs/git-merge-strategies.md").read_text(encoding="utf-8")
    plain = md.markdown_to_html(text, raw_html=True)
    shown = md.markdown_to_html(text, raw_html=True, definition_lists=True)
    assert "<dl>" not in plain and plain != shown
    # One <dt> for every "**term**" line that is followed by a ": effect" line, in one <dl>.
    terms = [line for index, line in enumerate(text.splitlines()[:-1])
             if line.startswith("**") and text.splitlines()[index + 1].startswith(": ")]
    assert len(terms) == shown.count("<dt>") == 8 and shown.count("<dl>") == 1
    assert all(f"<dt><strong>{line.strip('*')}</strong></dt>" in shown for line in terms)
    # Diagrams are static: plain code blocks (no Mermaid, script or animation), one per strategy plus the pin rule.
    assert shown.count('<pre><code class="language-text">') == 6
    assert "language-mermaid" not in shown and "<script" not in shown and "animation" not in shown
    assert "squash の SHA は pin にできない" in shown
    # The cheat sheet blocks keep each documented command.
    for command in ("git merge --no-ff", "git merge --squash", "git rebase origin/main", "git reset --hard origin/main",
                    "git worktree add", "git merge-base --is-ancestor", "--match-head-commit $HEAD"):
        assert command in shown, command
