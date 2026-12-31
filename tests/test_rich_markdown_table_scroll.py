"""The screen's native tables reuse the provider; paged and portable exports do not."""
import re
from pathlib import Path

import markdown as md
from pswlib import render_market as market
from pswlib.coordinate_route import LABEL_ROWS_JS

from scripts.cli_support import rich_markdown as rich

ROOT = Path(__file__).resolve().parents[1]
TABLE = ("| 記号 | 量 | 式 | 数値 | 差 | SI |\n|---|---|---|---|---|---|\n"
         "| p | 圧力 | `n * R_gas * T / p` | 101325 Pa | 24.4654 L/mol | 0.0489308 m³ |")


def test_screen_table_wraps_once_while_paged_and_portable_content_is_identical(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    monkeypatch.setattr(rich, "_drawn", lambda: {})
    source = md.cards([TABLE, "次のカード"], "数値")
    raw = rich.render_fragment(source, build_time={})
    static = rich.render_fragment(source, build_time={}, heading_ids=True)
    live = rich.preview(source)
    paged = rich.preview(source, paged=True)
    wrapped = market.scroll_markdown_tables(raw)
    assert 'data-ui-scroll="table"' not in raw
    assert wrapped.count('data-ui-scroll="table"') == 1
    assert static == live == wrapped
    assert md.html_to_markdown(static) == md.html_to_markdown(raw)
    assert '<section class="markdown-page"' in paged and 'data-ui-scroll="table"' not in paged
    assert '<table>' in paged
    assert "table-layout:fixed" in rich.PAGED_CSS
    assert "table-layout:fixed" not in rich.CSS
    assert "table-layout:fixed" not in rich.MANUSCRIPT_CSS
    assert market.table_scroll_css() in market.fragment_css(static)


def test_existing_ideal_gas_table_is_only_wrapped_at_the_screen_boundary(monkeypatch):
    monkeypatch.setattr(rich, "_drawn", lambda: {})
    text = (ROOT / "docs/site.md").read_text(encoding="utf-8")
    fence = re.search(r"```toon\ncalculation:\n  title: 理想気体の体積.*?```", text, re.S)[0]
    raw = rich.render_fragment(fence, build_time={})
    shown = rich.document_html(fence, rich._fence_renderers(md, ascii_artist=__import__("ascii_artist"), dragowing=rich._dragowing()))
    table = re.search(r"<table>.*?</table>", raw, re.S)[0]
    assert table in shown
    assert shown.count('data-ui-scroll="table"') == 1
    assert "101325" in table and "R_gas" in table and "24.4654" in table
    assert md.html_to_markdown(shown) == md.html_to_markdown(raw)


def test_estimate_transition_preserves_one_table_and_one_chart_region():
    import pysaiyanweboo as ui

    cases = rich.estimate_transition_scroll_projections()
    assert cases
    for source in cases.values():
        shown = rich.estimate_transition_html(source, ui)
        assert shown.count('data-ui-scroll="table"') == 1
        assert shown.count('data-ui-scroll="row"') == 1
        assert market.scroll_markdown_tables(shown) == shown
    assert 'data-ui-scroll="table"' not in rich.ESTIMATE_TRANSITION_CSS


def test_world_uses_the_single_provider_label_spreader():
    from scripts import world
    assert LABEL_ROWS_JS in world.WORLD_JS
    assert world.WORLD_JS.count("export function spreadLabelRows(") == 1
    assert "spreadLabelRows(items,{downOnly:true})" in world.WORLD_JS
    assert "for(let n=0;n<12;n++)" not in world.WORLD_JS
