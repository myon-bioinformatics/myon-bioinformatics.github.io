"""The AI agent design patterns note: a gallery of names, references to the canonical nephron note, static diagrams only."""
import re
from pathlib import Path

from tools import rich_markdown

ROOT = Path(__file__).resolve().parents[1]
NOTE = (ROOT / "docs/ai-agent-design-patterns.md").read_text(encoding="utf-8")
NEPHRON = (ROOT / "docs/nephron-filtration.md").read_text(encoding="utf-8")
FIGURES = [rich_markdown._toon().parse_toon(body) for body in rich_markdown.TOON_FENCE.findall(NOTE)]


def test_the_four_patterns_are_a_term_to_effect_gallery_and_the_chain_is_a_stepper() -> None:
    shown = rich_markdown.render_fragment(NOTE, build_time={})
    assert shown.count('<section class="ui-gallery"') == 1 and "rich-fence-error" not in shown
    cards = re.findall(r'<div class="ui-gallery-card">.*?<b>(.*?)</b><small>[^<]+</small></div>', shown)
    assert cards == ["prompt chain", "evaluation loop", "human confirmation", "HarnessMM"]
    steps, = re.findall(r'<ol class="ui-stepper" aria-label="3 段のチェーン">(.*?)</ol>', shown)
    assert re.findall(r"<li[^>]*>(.*?)</li>", steps) == ["下書きを作る", "要約する", "日本語に整える"]


def test_the_worked_examples_link_to_the_canonical_nephron_source() -> None:
    assert "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/nephron-filtration.md" in NOTE
    assert "\n```toon\ngraph:\n" in NEPHRON and "\n```toon\nffss:\n" in NEPHRON
    assert "todo / doing / done" in NOTE
    assert [list(figure) for figure in FIGURES] == [["blocks"], ["blocks"], ["graph"], ["blocks"], ["blocks"]]  # only the independent HarnessMM diagram
    assert [figure["blocks"][0]["type"] for figure in FIGURES if "blocks" in figure] == ["gallery", "stepper", "search", "pager"]
    assert all(label in NEPHRON and label in NOTE for label in ("混合のみ", "半分が遅延", "すべて遅延"))


def test_the_figures_are_valid_static_toon_and_the_harnessmm_graph_is_a_chain_with_one_model_branch() -> None:
    graphs = [figure["graph"] for figure in FIGURES if "graph" in figure]
    harness = [graph for graph in graphs if "model" in graph["nodes"]]
    assert len(harness) == 1
    edges = harness[0]["edges"]
    assert len(edges) == len(harness[0]["edge_labels"])
    assert [edge for edge in edges if edge[1] == "model"] == [["check", "model"]]
    assert "animat" not in NOTE and "transition" not in NOTE


def test_the_unconfirmed_pattern_can_be_looked_up_where_papers_are() -> None:
    form, = re.findall(r"<form .*?</form>", rich_markdown.render_fragment(NOTE, build_time={}), re.S)
    assert 'action="https://scholar.google.com/scholar"' in form and 'name="q" value="HarnessMM"' in form
    assert 'method="get"' in form and 'target="_blank"' in form and "noopener" in form
    assert NOTE.index("公開された出典は確認できておらず") < NOTE.index("type: search")


def test_the_same_optimization_table_and_cross_links() -> None:
    assert "同じ最適化" in NOTE and "| ネフロン | HarnessMM |" in NOTE
    assert "chat-scene-staging.md" in NOTE
