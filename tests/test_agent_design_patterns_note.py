"""The AI agent design patterns note: a definition list, references to the canonical nephron note, static diagrams only."""
import re
from pathlib import Path

import markdown as md

from tools import rich_markdown

ROOT = Path(__file__).resolve().parents[1]
NOTE = (ROOT / "docs/ai-agent-design-patterns.md").read_text(encoding="utf-8")
NEPHRON = (ROOT / "docs/nephron-filtration.md").read_text(encoding="utf-8")
FENCE = re.compile(r"^```toon\n(.*?)\n```$", re.M | re.S)

FIGURES = [rich_markdown._toon_codec().loads(body, strict=True) for body in FENCE.findall(NOTE)]


def test_the_four_patterns_are_a_term_to_effect_definition_list() -> None:
    shown = md.markdown_to_html(NOTE, raw_html=True, definition_lists=True)
    assert shown.count("<dl>") == 1 and shown.count("<dt>") == shown.count("<dd>") == 4
    for term in ("prompt chain", "evaluation loop", "human confirmation", "HarnessMM"):
        assert f"<dt><strong>{term}</strong></dt>" in shown
    assert "<dl>" not in md.markdown_to_html(NOTE, raw_html=True)


def test_the_worked_examples_link_to_the_canonical_nephron_source() -> None:
    assert "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/nephron-filtration.md" in NOTE
    assert "\n```toon\ngraph:\n" in NEPHRON and "\n```toon\nffss:\n" in NEPHRON
    assert "todo / doing / done" in NOTE
    assert len(FIGURES) == 1  # only the independent HarnessMM diagram
    assert all(label in NEPHRON and label in NOTE for label in ("混合のみ", "半分が遅延", "すべて遅延"))


def test_the_figures_are_valid_static_toon_and_the_harnessmm_graph_is_a_chain_with_one_model_branch() -> None:
    graphs = [figure["graph"] for figure in FIGURES if "graph" in figure]
    harness = [graph for graph in graphs if "model" in graph["nodes"]]
    assert len(harness) == 1
    edges = harness[0]["edges"]
    assert len(edges) == len(harness[0]["edge_labels"])
    assert [edge for edge in edges if edge[1] == "model"] == [["check", "model"]]
    assert "animat" not in NOTE and "transition" not in NOTE


def test_the_same_optimization_table_and_cross_links() -> None:
    assert "同じ最適化" in NOTE and "| ネフロン | HarnessMM |" in NOTE
    assert "chat-scene-staging.md" in NOTE
