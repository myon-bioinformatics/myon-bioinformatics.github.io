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


def test_science_rich_markdown_docs_render_with_params_and_figures() -> None:
    dw = _load_dragowing()
    renderers = market.fence_renderers(ascii_artist=aa, dragowing=dw)
    for name, expect_params in (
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
        if expect_params:
            assert 'class="ui-params"' in html, name
            assert ui.parameter_controls_css() in market.fragment_css(
                html, ascii_artist=aa
            ), name
