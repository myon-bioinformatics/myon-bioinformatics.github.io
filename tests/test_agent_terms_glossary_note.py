"""The agent terms glossary: twelve terms narrowed by chips and one static DRAgoWing graph of arrows."""
import re
from pathlib import Path

from tools import rich_markdown

NOTE = (Path(__file__).resolve().parents[1] / "docs/agent-terms-glossary.md").read_text(encoding="utf-8")


def test_twelve_terms_are_a_term_to_effect_list_with_chips() -> None:
    shown = rich_markdown.render_fragment(NOTE, build_time={})
    assert shown.count('<div class="ui-filter"') == 1 and "rich-fence-error" not in shown
    rows = re.findall(r'<li data-ui-tags="([\d ]+)"><div class="ui-list-row">(.*?)</div></li>', shown)
    assert len(rows) == 12 and all(re.search(r"<small>[^<]+</small>", row) for _, row in rows)
    terms = [re.search(r"</b><span>(.*?)</span>", row)[1] for _, row in rows]
    chips = re.findall(r'<label><input type="checkbox" value="(\d)">(.*?)</label>', shown)
    kinds = {name: [term for (tags, _), term in zip(rows, terms, strict=True) if value in tags.split()] for value, name in chips}
    assert kinds == {"呼ぶ": ["Invoke", "Spawn", "Fork", "Callback", "Dispatch"], "出来事": ["Hook", "Webhook", "Trigger", "Poll", "Callback"],
                     "試す・戻す": ["Dry-run", "Retry", "Rollback"]}
    assert terms == ["Invoke", "Spawn", "Fork", "Hook", "Webhook", "Dry-run", "Trigger", "Poll", "Callback", "Dispatch", "Retry", "Rollback"]


def test_one_static_graph_whose_arrows_are_the_terms_it_compares() -> None:
    figures = [rich_markdown._toon().parse_toon(body) for body in rich_markdown.TOON_FENCE.findall(NOTE)]
    assert [list(figure) for figure in figures] == [["blocks"], ["graph"], ["blocks"]]   # the terms, their arrows, the pager
    graph = figures[1]["graph"]
    assert graph["directed"] is True and len(graph["edges"]) == len(graph["edge_labels"]) == 5
    assert graph["edge_labels"] == ["Invoke", "Spawn", "Fork", "Hook", "Webhook"]
    assert set(graph["node_labels"]) == set(graph["nodes"]) == set(graph["positions"])
    assert all(source in graph["nodes"] and target in graph["nodes"] for source, target in graph["edges"])
    assert "animat" not in NOTE and "transition" not in NOTE
