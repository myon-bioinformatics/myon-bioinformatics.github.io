"""The agent terms glossary: twelve terms as a sideways gallery and one static DRAgoWing graph of arrows."""
import re
from pathlib import Path

from tools import rich_markdown

NOTE = (Path(__file__).resolve().parents[1] / "docs/agent-terms-glossary.md").read_text(encoding="utf-8")


def test_twelve_terms_are_a_term_to_effect_gallery() -> None:
    shown = rich_markdown.render_fragment(NOTE, build_time={})
    assert shown.count('<section class="ui-gallery"') == 1 and "rich-fence-error" not in shown
    cards = re.findall(r'<div class="ui-gallery-card">(.*?)</div>', shown)
    assert len(cards) == 12 and all(re.search(r"<small>[^<]+</small>", card) for card in cards)
    terms = [re.search(r"<b>(.*?)</b>", card)[1] for card in cards]
    assert terms == ["Invoke", "Spawn", "Fork", "Hook", "Webhook", "Dry-run", "Trigger", "Poll", "Callback", "Dispatch", "Retry", "Rollback"]


def test_one_static_graph_whose_arrows_are_the_terms_it_compares() -> None:
    figures = [rich_markdown._toon().parse_toon(body) for body in rich_markdown.TOON_FENCE.findall(NOTE)]
    assert [list(figure) for figure in figures] == [["blocks"], ["graph"]]
    graph = figures[1]["graph"]
    assert graph["directed"] is True and len(graph["edges"]) == len(graph["edge_labels"]) == 5
    assert graph["edge_labels"] == ["Invoke", "Spawn", "Fork", "Hook", "Webhook"]
    assert set(graph["node_labels"]) == set(graph["nodes"]) == set(graph["positions"])
    assert all(source in graph["nodes"] and target in graph["nodes"] for source, target in graph["edges"])
    assert "animat" not in NOTE and "transition" not in NOTE
