"""The AI agent design patterns note: a definition list, its worked examples reused from the nephron note, static diagrams only."""
import json
import re
from pathlib import Path

import markdown as md

ROOT = Path(__file__).resolve().parents[1]
NOTE = (ROOT / "docs/ai-agent-design-patterns.md").read_text(encoding="utf-8")
NEPHRON = (ROOT / "docs/nephron-filtration.md").read_text(encoding="utf-8")
FENCE = re.compile(r"^```(ascii-figure|dragowing-figure)\n(.*?)\n```$", re.M | re.S)


def test_the_four_patterns_are_a_term_to_effect_definition_list() -> None:
    shown = md.markdown_to_html(NOTE, raw_html=True, definition_lists=True)
    assert shown.count("<dl>") == 1 and shown.count("<dt>") == shown.count("<dd>") == 4
    for term in ("prompt chain", "evaluation loop", "human confirmation", "HarnessMM"):
        assert f"<dt><strong>{term}</strong></dt>" in shown
    assert "<dl>" not in md.markdown_to_html(NOTE, raw_html=True)


def test_the_worked_examples_reuse_the_nephron_figures_verbatim() -> None:
    reused = {language: body for language, body in FENCE.findall(NEPHRON)}
    mine = FENCE.findall(NOTE)
    assert any(language == "dragowing-figure" and body == reused["dragowing-figure"] for language, body in mine)
    assert any(language == "ascii-figure" and body == reused["ascii-figure"] for language, body in mine)
    assert "state\": \"todo\"" in NOTE and "state\": \"done\"" in NOTE
    assert "nephron-filtration.md" in NOTE


def test_the_figures_are_valid_static_json_and_the_harnessmm_graph_is_a_chain_with_one_model_branch() -> None:
    graphs = [json.loads(body)["args"] for language, body in FENCE.findall(NOTE) if language == "dragowing-figure"]
    harness = [graph for graph in graphs if "model" in graph["nodes"]]
    assert len(harness) == 1
    edges = harness[0]["edges"]
    assert len(edges) == len(harness[0]["edge_labels"])
    assert [edge for edge in edges if edge[1] == "model"] == [["check", "model"]]
    assert "animat" not in NOTE and "transition" not in NOTE


def test_the_same_optimization_table_and_cross_links() -> None:
    assert "同じ最適化" in NOTE and "| ネフロン | HarnessMM |" in NOTE
    assert "chat-scene-staging.md" in NOTE
