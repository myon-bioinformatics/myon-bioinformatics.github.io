"""A badge or a tone is text in its own color: on every theme of the site, in the light and the dark preference, it reads at WCAG AA (4.5:1)
against whatever is painted under it (the page, a table cell, a quote, an alert, and the badge's own background). The browser checks measure
Chromium's computed styles; the unit checks read the same pairs against each theme's palette without a browser."""
import json
import os
import re
import sys
from pathlib import Path

import markdown as md
import pysaiyanweboo as ui
import pytest

from scripts.cli_support import rich_markdown as RICH

ROOT = Path(__file__).resolve().parents[1]
AA = 4.5
MARGIN = 5.0  # what each declared color keeps on the theme palettes themselves: the room for a tinted ground (an alert) and for the next palette
TONES = ("neutral", "accent", "info", "success", "warning", "danger")
THEMES = (*ui.THEMES, *ui.CANDIDATE_THEMES, ui.AUTO_THEME)  # every theme the pinned PySaiyanWeBoo offers the editing page's theme switch
SCHEMES = ("light", "dark")  # the browser's preference: `auto` and `terminal` follow it, and a page with no theme of its own does



BADGES = " ".join(f"[{tone}]{{.badge .{tone}}}" for tone in TONES) + " [plain]{.badge}"
TONED = " ".join(f"[{tone}]{{.{tone}}}" for tone in TONES)
SOURCE = (
    "# 色\n\n" + BADGES + "\n\n" + TONED + "\n\n"
    "| 項目 | 値 |\n|:--|--:|\n| " + BADGES + " | " + TONED + " |\n\n"
    "> " + BADGES + "\n> " + TONED + "\n\n"
    "> [!NOTE]\n> " + BADGES + " " + TONED + "\n\n"
    "> [!WARNING]\n> " + BADGES + " " + TONED + "\n"
)
CONTEXTS = {"p", "td", "blockquote", "alert"}
ELEMENTS = len(re.findall(r"\{\.", SOURCE))  # every badge and tone the source types

MEASURE = """themes => {
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = 1;
  const pen = canvas.getContext('2d', {willReadFrequently: true});
  const paint = css => { pen.fillStyle = css; pen.fillRect(0, 0, 1, 1); };
  const read = () => Array.from(pen.getImageData(0, 0, 1, 1).data.slice(0, 3));
  const light = ([r, g, b]) => 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  const f = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const ratio = (a, b) => { const [x, y] = [light(a), light(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const probe = document.createElement('div'); probe.style.backgroundColor = 'Canvas'; document.documentElement.append(probe);
  const rows = [];
  for (const theme of themes) {
    document.body.dataset.uiTheme = theme;
    paint(getComputedStyle(probe).backgroundColor);
    const ground = read();
    for (const el of document.querySelectorAll('#rich-markdown-document .md-tone, #rich-markdown-document .md-badge')) {
      const chain = []; let opaque = 1, image = false;
      for (let up = el; up; up = up.parentElement) {
        const style = getComputedStyle(up);
        chain.push(style.backgroundColor); opaque *= Number(style.opacity); image ||= style.backgroundImage !== 'none';
      }
      paint('rgb(' + ground.join(',') + ')');
      for (const layer of chain.reverse()) paint(layer);
      const bg = read(); paint(getComputedStyle(el).color); const text = read();
      const own = getComputedStyle(el).backgroundColor !== 'rgba(0, 0, 0, 0)';
      const context = el.closest('.markdown-alert') ? 'alert' : el.closest('blockquote') ? 'blockquote' : el.closest('td') ? 'td' : 'p';
      const name = [...el.classList].find(c => c.startsWith('md-tone-'))?.slice(8) ?? 'none';
      rows.push({theme, kind: el.classList.contains('md-badge') ? 'badge' : 'tone', tone: name, context, ratio: ratio(text, bg),
                 text, bg, own, flat: opaque === 1 && !image});
    }
  }
  probe.remove();
  return rows; }"""


def _fragment():
    return RICH.preview(SOURCE)


def _page(monkeypatch, tmp_path):
    preset = tmp_path / "tones.md"
    preset.write_text("通常の本文だけ\n", encoding="utf-8")
    monkeypatch.setattr(RICH, "SOURCE", str(preset))
    monkeypatch.setattr(RICH, "preset_entries", lambda: ((str(preset), "tones"),))
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    monkeypatch.setattr(RICH, "_drawn", lambda: {})
    page = re.sub(r"<script\b.*?</script>", "", RICH.panel(ui)["tools/#better-than-word"], flags=re.S)
    page = page.replace("<style>", "<style>" + ui.bundled_css() + "</style><style>", 1)  # the shared sheet the Tools screen links (css/bundle.css): every theme
    return re.sub(r'(<article id="rich-markdown-document">).*?(</article>)', lambda m: m[1] + _fragment() + m[2], page, count=1, flags=re.S)


def _unavailable(reason):
    """The browser job sets PORTFOLIO_REQUIRE_CHROMIUM: there, a missing Playwright or Chromium is a failure, never a skip."""
    if os.environ.get("PORTFOLIO_REQUIRE_CHROMIUM") == "1":
        pytest.fail(reason)
    pytest.skip(reason)


def _measured(document, themes, scheme):
    try:
        from playwright import sync_api
    except ImportError as exc:
        _unavailable(f"Playwright is not installed: {exc}")
    with sync_api.sync_playwright() as playwright:
        try:
            from btklib import gif_recorder
            browser = gif_recorder.launch_chromium(playwright)
        except Exception as exc:  # noqa: BLE001 - no browser on this machine
            _unavailable(f"Chromium is not installed: {exc}")
        context = browser.new_context(viewport={"width": 800, "height": 800}, color_scheme=scheme)
        tab = context.new_page()
        tab.set_content(document)
        rows = tab.evaluate(MEASURE, list(themes))
        browser.close()
    return rows


def test_a_missing_browser_fails_where_ci_requires_it_and_skips_elsewhere(monkeypatch):
    def refuse(_playwright):
        raise RuntimeError("no Chromium")

    for required, outcome in (("1", pytest.fail.Exception), ("", pytest.skip.Exception)):
        monkeypatch.setenv("PORTFOLIO_REQUIRE_CHROMIUM", required)
        monkeypatch.setitem(sys.modules, "playwright", None)  # importing it fails
        with pytest.raises(outcome, match="Playwright is not installed"):
            _measured("", (), "light")
        monkeypatch.delitem(sys.modules, "playwright")
        pytest.importorskip("playwright.sync_api")
        from btklib import gif_recorder
        monkeypatch.setattr(gif_recorder, "launch_chromium", refuse)
        with pytest.raises(outcome, match="Chromium is not installed"):
            _measured("", (), "light")


def _check(rows, themes):
    assert len(rows) == len(themes) * ELEMENTS, (len(rows), len(themes), ELEMENTS)  # every badge and tone of every theme was measured
    assert {row["context"] for row in rows} == CONTEXTS and {row["tone"] for row in rows} == {*TONES, "none"}
    assert {row["kind"] for row in rows} == {"badge", "tone"} and all(row["flat"] for row in rows)  # no image or fading under the text
    return [row for row in rows if row["ratio"] < AA]


def _rgb(color):
    return [int(color[i:i + 2], 16) for i in (1, 3, 5)]


def _dark(theme, scheme):
    """Whether a theme's grounds are dark: its own palette says, and `auto` is dark exactly where the browser prefers dark."""
    return scheme == "dark" if theme in (ui.AUTO_THEME, "terminal") else ui._luminance(_palettes()[theme]["--ui-bg"]) < 0.18


@pytest.mark.parametrize("scheme", SCHEMES)
def test_every_tone_reads_at_aa_on_every_theme_in_chromium(monkeypatch, tmp_path, scheme):
    rows = _measured(_page(monkeypatch, tmp_path), THEMES, scheme)
    failing = _check(rows, THEMES)
    assert failing == [], [(r["theme"], r["context"], r["kind"], r["tone"], round(r["ratio"], 2)) for r in failing][:12]
    assert min(row["ratio"] for row in rows) >= AA
    # Each text is the declared color of its tone for the theme's ground (a plain badge is neutral), so the six tones stay six colors.
    for row in rows:
        tone = "neutral" if row["tone"] == "none" else row["tone"]
        assert row["text"] == _rgb(RICH.SPAN_TONES[tone][_dark(row["theme"], scheme)]), (row["theme"], row["kind"], row["tone"], row["text"])


def test_the_check_can_fail_without_the_theme_colors_in_chromium(monkeypatch, tmp_path):
    """The provider's own colors, fixed for a light ground, do not reach AA on the pale themes: the measurement sees it."""
    bare = _page(monkeypatch, tmp_path).replace(RICH.SPAN_THEME_CSS, "")
    assert RICH.SPAN_THEME_CSS not in bare and md.span_stylesheet() in bare
    failing = _check(_measured(bare, THEMES, "dark"), THEMES)
    assert {row["theme"] for row in failing} >= {"green", "blue", "red"}
    assert min(row["ratio"] for row in failing) < AA


def test_the_paged_export_has_no_theme_and_reads_at_aa_in_chromium(monkeypatch, tmp_path):
    """The exported HTML carries the page's own stylesheet but no theme: it is light even where the browser prefers dark."""
    page = _page(monkeypatch, tmp_path)
    config = json.loads(re.search(r'id="rich-markdown-config">(.*?)</script>', RICH.panel(ui)["tools/#better-than-word"], re.S)[1])
    assert RICH.SPAN_THEME_CSS in config["paged_css"] and page
    document = ('<!doctype html><html><head><meta charset="utf-8"><style>' + config["paged_css"] + '</style></head><body><article id="rich-markdown-document">'
                + RICH.preview(SOURCE, paged=True) + "</article></body></html>")
    assert "data-ui-theme" not in document
    for scheme in SCHEMES:
        assert _check(_measured(document, ("none",), scheme), ("none",)) == [], scheme


def _tokens(css, selector):
    return dict(re.findall(r"(--ui-[\w-]+):\s*([^;}\s]+)", re.search(re.escape(selector) + r"\{([^}]*)\}", css)[1]))


def _palettes():
    """Every theme's grounds as the pinned PySaiyanWeBoo declares them: the dark root (modern), github-like and the token-only palettes."""
    palettes = dict(ui.theme_palettes())
    palettes["modern"] = _tokens(ui.bundle_css(theme="modern"), ":root")
    palettes["github-like"] = _tokens(ui.bundle_css(theme="github-like"), 'body[data-ui-theme="github-like"]')
    return palettes


def test_the_declared_tone_pairs_read_at_aa_on_each_themes_own_grounds():
    """No browser: each (light, dark) pair keeps 5:1, above AA, against the background and panel of every theme (chosen by its own color-scheme)."""
    assert set(re.findall(r"\.md-tone-(\w+)\s*\{", md.span_stylesheet())) == set(RICH.SPAN_TONES) == set(TONES)  # the provider's tones are the ones overridden
    palettes = _palettes()
    assert set(palettes) == set(THEMES) - {ui.AUTO_THEME}
    for theme, tokens in palettes.items():
        dark = ui._luminance(tokens["--ui-bg"]) < 0.18
        for tone, colors in RICH.SPAN_TONES.items():
            for ground in (tokens["--ui-bg"], tokens["--ui-panel"]):
                assert ui.contrast_ratio(colors[dark], ground) >= MARGIN, (theme, tone, colors[dark], ground)
    # The fixed-palette table above has the default terminal ground; the provider also
    # exposes both adaptive palettes. Check the declared light and dark colors separately.
    for theme in (ui.AUTO_THEME, "terminal"):
        for scheme, tokens in ui.auto_theme_tokens(theme).items():
            for tone, colors in RICH.SPAN_TONES.items():
                for ground in (tokens["--ui-bg"], tokens["--ui-panel"]):
                    assert ui.contrast_ratio(colors[scheme == "dark"], ground) >= MARGIN, (theme, scheme, tone, ground)


def test_the_theme_colors_follow_the_provider_stylesheet_and_leave_other_documents_alone():
    css = RICH.notation_css(RICH.render_fragment("[注意]{.badge .warning}\n", build_time={}), md)
    assert css == md.span_stylesheet() + RICH.SPAN_THEME_CSS  # after the provider's own, so it wins at equal weight
    assert RICH.SPAN_THEME_CSS.startswith(".md-tone,.md-badge{--md-tone:light-dark(") and RICH.SPAN_THEME_CSS.count("light-dark(") == len(TONES) + 1
    assert RICH.notation_css(RICH.render_fragment("通常の本文\n", build_time={}), md) == ""
    assert all(re.fullmatch(r"#[0-9a-f]{6}", color) for pair in RICH.SPAN_TONES.values() for color in pair)
    assert all(len({colors[ground] for colors in RICH.SPAN_TONES.values()}) == len(TONES) for ground in (0, 1))  # six tones, six colors on each ground
