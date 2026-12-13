"""The agent terms glossary: twelve terms as a definition list and one static DRAgoWing graph of arrows."""
import re
from pathlib import Path

import markdown as md

from tools import rich_markdown

NOTE = (Path(__file__).resolve().parents[1] / "docs/agent-terms-glossary.md").read_text(encoding="utf-8")


def test_twelve_terms_are_a_term_to_effect_definition_list() -> None:
    shown = md.markdown_to_html(NOTE, raw_html=True, definition_lists=True)
    assert shown.count("<dl>") == 1 and shown.count("<dt>") == shown.count("<dd>") == 12
    terms = re.findall(r"<dt><strong>(.*?)</strong></dt>", shown)
    assert terms == ["Invoke", "Spawn", "Fork", "Hook", "Webhook", "Dry-run", "Trigger", "Poll", "Callback", "Dispatch", "Retry", "Rollback"]
    assert "<dl>" not in md.markdown_to_html(NOTE, raw_html=True)


def test_one_static_graph_whose_arrows_are_the_terms_it_compares() -> None:
    figures = re.findall(r"^```toon\n(.*?)\n```$", NOTE, re.M | re.S)
    assert len(figures) == 1
    graph = rich_markdown._toon_codec().loads(figures[0], strict=True)["graph"]
    assert graph["directed"] is True and len(graph["edges"]) == len(graph["edge_labels"]) == 5
    assert graph["edge_labels"] == ["Invoke", "Spawn", "Fork", "Hook", "Webhook"]
    assert set(graph["node_labels"]) == set(graph["nodes"]) == set(graph["positions"])
    assert all(source in graph["nodes"] and target in graph["nodes"] for source, target in graph["edges"])
    assert "animat" not in NOTE and "transition" not in NOTE
