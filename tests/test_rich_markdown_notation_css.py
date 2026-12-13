"""Alerts and footnotes get their styles only in the rich Markdown screens whose documents have them."""
import importlib.util
import re
from pathlib import Path

import markdown as md
import pysaiyanweboo as ui
import pytest

ROOT = Path(__file__).resolve().parents[1]
ALERT = "> [!NOTE]\n> 注意の本文\n"
FOOTNOTE = "脚注つき[^1]\n\n[^1]: 補足の本文\n"
PAGE = "tools/#rich-markdown"


def _rich_markdown():
    spec = importlib.util.spec_from_file_location("front_page", ROOT / "scripts/front_page.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._rich_markdown()


RICH = _rich_markdown()


def _drawn(source):
    return RICH.render_fragment(source, with_toc=True)


def _page(monkeypatch, tmp_path, source):
    preset = tmp_path / "notation.md"
    preset.write_text(source, encoding="utf-8")
    monkeypatch.setattr(RICH, "SOURCE", str(preset))
    monkeypatch.setattr(RICH, "preset_entries", lambda: ((str(preset), "notation"),))
    return RICH.panel(ui)[PAGE]


def test_no_catalogue_document_draws_an_alert_or_a_footnote_so_none_gets_the_css():
    for path, _ in RICH.preset_entries():
        shown = _drawn((ROOT / path).read_text(encoding="utf-8"))
        assert RICH.ALERT_MARK not in shown and RICH.FOOTNOTE_MARK not in shown, path
        assert RICH.notation_css(shown, md) == "", path


def test_an_alert_brings_the_alert_styles_and_nothing_else():
    css = RICH.notation_css(_drawn(ALERT), md)
    assert css.startswith(md.alert_stylesheet()) and css.endswith(RICH.ALERT_THEME_CSS)
    assert ".footnotes" not in css and "sup.footnote-ref" not in css


def test_a_footnote_brings_the_footnote_styles_and_nothing_else():
    css = RICH.notation_css(_drawn(FOOTNOTE), md)
    assert css.startswith(".footnotes {") and css.endswith(RICH.FOOTNOTE_THEME_CSS)
    assert "sup.footnote-ref" in css and ".footnote-backref" in css
    assert ".markdown-alert" not in css and "table {" not in css and "blockquote {" not in css


def test_both_notations_bring_both_styles_once():
    css = RICH.notation_css(_drawn(ALERT + "\n" + FOOTNOTE), md)
    assert css.count(".markdown-alert-title {") == 1 and css.count(".footnotes {") == 1


def test_the_alert_follows_the_page_colors_and_wraps_at_any_width():
    assert "currentColor" in RICH.ALERT_THEME_CSS and "overflow-wrap:anywhere" in RICH.ALERT_THEME_CSS
    assert "var(--ui-border," in RICH.FOOTNOTE_THEME_CSS and "overflow-wrap:anywhere" in RICH.FOOTNOTE_THEME_CSS


@pytest.mark.parametrize("source, has_alert, has_footnote", [
    ("通常の本文だけ\n", False, False), (ALERT, True, False), (FOOTNOTE, False, True), (ALERT + "\n" + FOOTNOTE, True, True),
])
def test_the_screen_carries_the_styles_in_the_page_and_in_the_paged_export(monkeypatch, tmp_path, source, has_alert, has_footnote):
    page = _page(monkeypatch, tmp_path, source)
    config = re.search(r'<script type="application/json" id="rich-markdown-config">(.*?)</script>', page, re.S)[1]
    for text in (page, config):
        assert (".markdown-alert-title {" in text) is has_alert
        assert (RICH.FOOTNOTE_THEME_CSS in text) is has_footnote
