"""Regression tests for Rich Markdown science notes in docs/."""

import importlib.util
from pathlib import Path

import ascii_artist as aa
import markdown as md
import pysaiyanweboo as ui
from pswlib import render_market as market

ROOT = Path(__file__).resolve().parents[1]


def _load_dragowing():
    spec = importlib.util.spec_from_file_location(
        "dw", ROOT / "vendor/dragowing/dragowing.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_science_rich_markdown_docs_render_with_condition_tables_and_figures() -> None:
    dw = _load_dragowing()
    renderers = market.fence_renderers(ascii_artist=aa, dragowing=dw)
    for name, expect_table in (
        ("heat-pump.md", False),
        ("fluidized-filter.md", True),
        ("stacked-spring.md", True),
        ("bottleneck-queue.md", True),
        ("semicircular-rail.md", True),
    ):
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        html = md.markdown_to_html(text, raw_html=True, fence_renderers=renderers)
        assert "dragowing-figure" in html, name
        assert "<math" in html, name
        assert 'class="ui-params"' not in html, name                     # 🗑 no sliders: the values are a TOON table
        if expect_table:
            assert "| 条件 | 値 |" in text and "| 代表値 | 値 |" in text and html.count("<table") >= 2, name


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
