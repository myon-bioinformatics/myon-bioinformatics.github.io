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

from pswlib import theme as psw_theme
ROOT = Path(__file__).resolve().parents[1]
AA = 4.5
MARGIN = 5.0  # what each declared color keeps on the theme palettes themselves: the room for a tinted ground (an alert) and for the next palette
# (light, dark) of each word, as the pinned Markdown's stylesheet declares them; "unit" is the look of 5 kg
COLORS = {tone or "unit": pair for tone, *pair in re.findall(r"\.md-(?:tone-(\w+)|unit) \{ --md-tone: light-dark\((#\w+), (#\w+)\)", md.span_stylesheet())}
TONES = ("neutral", "accent", "info", "success", "warning", "danger")
THEMES = (*psw_theme.THEMES, *psw_theme.CANDIDATE_THEMES, psw_theme.AUTO_THEME)  # every theme the pinned PySaiyanWeBoo offers the editing page's theme switch
SCHEMES = ("light", "dark")  # the browser's preference: `auto` and `terminal` follow it, and a page with no theme of its own does



BADGES = " ".join(f"[{tone}]{{札 {tone}}}" for tone in TONES) + " [plain]{札}"
TONED = " ".join(f"[{tone}]{{{tone}}}" for tone in TONES) + " 5 kg"
SOURCE = (
    "# 色\n\n" + BADGES + "\n\n" + TONED + "\n\n"
    "| 項目 | 値 |\n|:--|--:|\n| " + BADGES + " | " + TONED + " |\n\n"
    "> " + BADGES + "\n> " + TONED + "\n\n"
    "> [!NOTE]\n> " + BADGES + " " + TONED + "\n\n"
    "> [!WARNING]\n> " + BADGES + " " + TONED + "\n"
)
CONTEXTS = {"p", "td", "blockquote", "alert"}
ELEMENTS = len(re.findall(r"\{|5 kg", SOURCE))  # every badge, tone and unit the source types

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
    for (const el of document.querySelectorAll('#rich-markdown-document :is([class*="md-tone-"], .md-badge, .md-unit, mark, .md-marker)')) {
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
      const name = [...el.classList].find(c => c.startsWith('md-tone-'))?.slice(8) ?? (el.classList.contains('md-unit') ? 'unit' : 'none');
      rows.push({theme, kind: el.matches('mark,.md-marker') ? 'marker' : el.classList.contains('md-badge') ? 'badge' : 'tone', tone: name, context, ratio: ratio(text, bg),
                 text, bg, own, flat: opaque === 1 && !image});
    }
  }
  probe.remove();
  return rows; }"""


def _fragment():
    return RICH.preview(SOURCE)


def _page(monkeypatch, tmp_path):
    from pswlib import sources as psw_sources
    preset = tmp_path / "tones.md"
    preset.write_text("通常の本文だけ\n", encoding="utf-8")
    monkeypatch.setattr(RICH, "SOURCE", str(preset))
    monkeypatch.setattr(RICH, "preset_entries", lambda: ((str(preset), "tones"),))
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    monkeypatch.setattr(RICH, "_drawn", lambda: {})
    page = re.sub(r"<script\b.*?</script>", "", RICH.panel(ui)["tools/#better-than-word"], flags=re.S)
    page = page.replace("<style>", "<style>" + psw_sources.bundled_css() + "</style><style>", 1)  # the shared sheet the Tools screen links (css/bundle.css): every theme
    return re.sub(r'(<article id="rich-markdown-document">).*?(</article>)', lambda m: m[1] + _fragment() + m[2], page, count=1, flags=re.S)


def _unavailable(reason):
    """The browser job sets PORTFOLIO_REQUIRE_CHROMIUM: there, a missing Playwright or Chromium is a failure, never a skip."""
    if os.environ.get("PORTFOLIO_REQUIRE_CHROMIUM") == "1":
        pytest.fail(reason)
    pytest.skip(reason)


def _measured(document, themes, scheme, width=800):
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
        context = browser.new_context(viewport={"width": width, "height": 800}, color_scheme=scheme)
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
    assert {row["context"] for row in rows} == CONTEXTS and {row["tone"] for row in rows} == {*TONES, "unit", "none"}
    assert {row["kind"] for row in rows} == {"badge", "tone"} and all(row["flat"] for row in rows)  # no image or fading under the text
    return [row for row in rows if row["ratio"] < AA]


def _rgb(color):
    return [int(color[i:i + 2], 16) for i in (1, 3, 5)]


def _dark(theme, scheme):
    """Whether a theme's grounds are dark: its own palette says, and `auto` is dark exactly where the browser prefers dark."""
    from pswlib import theme as psw_theme
    from pswlib import shared as psw_shared
    return scheme == "dark" if theme in (psw_theme.AUTO_THEME, "terminal") else psw_shared._luminance(_palettes()[theme]["--ui-bg"]) < 0.18


@pytest.mark.parametrize("scheme", SCHEMES)
def test_every_tone_reads_at_aa_on_every_theme_in_chromium(monkeypatch, tmp_path, scheme):
    rows = _measured(_page(monkeypatch, tmp_path), THEMES, scheme)
    failing = _check(rows, THEMES)
    assert failing == [], [(r["theme"], r["context"], r["kind"], r["tone"], round(r["ratio"], 2)) for r in failing][:12]
    assert min(row["ratio"] for row in rows) >= AA
    # Each text is the declared color of its tone for the theme's ground (a plain badge keeps the text's own), so they stay apart.
    for row in rows:
        if row["tone"] != "none":
            assert row["text"] == _rgb(COLORS[row["tone"]][_dark(row["theme"], scheme)]), (row["theme"], row["kind"], row["tone"], row["text"])


def test_the_paged_export_has_no_theme_and_reads_at_aa_in_chromium(monkeypatch, tmp_path):
    """The exported HTML carries the page's own stylesheet but no theme: it is light even where the browser prefers dark."""
    page = _page(monkeypatch, tmp_path)
    config = json.loads(re.search(r'id="rich-markdown-config">(.*?)</script>', RICH.panel(ui)["tools/#better-than-word"], re.S)[1])
    assert md.span_stylesheet() in config["paged_css"] and page
    document = ('<!doctype html><html><head><meta charset="utf-8"><style>' + config["paged_css"] + '</style></head><body><article id="rich-markdown-document">'
                + RICH.preview(SOURCE, paged=True) + "</article></body></html>")
    assert "data-ui-theme" not in document
    for scheme in SCHEMES:
        assert _check(_measured(document, ("none",), scheme), ("none",)) == [], scheme


def _tokens(css, selector):
    return dict(re.findall(r"(--ui-[\w-]+):\s*([^;}\s]+)", re.search(re.escape(selector) + r"\{([^}]*)\}", css)[1]))


def _palettes():
    """Every theme's grounds as the pinned PySaiyanWeBoo declares them: the dark root (modern), github-like and the token-only palettes."""
    from pswlib import bundles as psw_bundles
    from pswlib import theme as psw_theme
    palettes = dict(psw_theme.theme_palettes())
    palettes["modern"] = _tokens(psw_bundles.bundle_css(theme="modern"), ":root")
    palettes["github-like"] = _tokens(psw_bundles.bundle_css(theme="github-like"), 'body[data-ui-theme="github-like"]')
    return palettes


def test_the_declared_tone_pairs_read_at_aa_on_each_themes_own_grounds():
    """No browser: each (light, dark) pair keeps 5:1, above AA, against the background and panel of every theme (chosen by its own color-scheme)."""
    from pswlib import theme as psw_theme
    from pswlib import shared as psw_shared
    from pswlib import theme as psw_theme
    assert set(COLORS) == {*TONES, "unit"}
    palettes = _palettes()
    assert set(palettes) == set(THEMES) - {psw_theme.AUTO_THEME}
    for theme, tokens in palettes.items():
        dark = psw_shared._luminance(tokens["--ui-bg"]) < 0.18
        for tone, colors in COLORS.items():
            for ground in (tokens["--ui-bg"], tokens["--ui-panel"]):
                assert psw_shared.contrast_ratio(colors[dark], ground) >= MARGIN, (theme, tone, colors[dark], ground)
    # The fixed-palette table above has the default terminal ground; the provider also
    # exposes both adaptive palettes. Check the declared light and dark colors separately.
    for theme in (psw_theme.AUTO_THEME, "terminal"):
        for scheme, tokens in psw_theme.auto_theme_tokens(theme).items():
            for tone, colors in COLORS.items():
                for ground in (tokens["--ui-bg"], tokens["--ui-panel"]):
                    assert psw_shared.contrast_ratio(colors[scheme == "dark"], ground) >= MARGIN, (theme, scheme, tone, ground)


def test_the_check_can_fail_with_the_light_colors_alone_in_chromium(monkeypatch, tmp_path):
    """The light half of each pair alone does not reach AA on the dark themes: the measurement sees it."""
    css = md.span_stylesheet()
    light = re.sub(r"light-dark\((#\w+), #\w+\)", r"\1", css)
    page = _page(monkeypatch, tmp_path)
    assert css in page and light != css
    assert min(row["ratio"] for row in _check(_measured(page.replace(css, light), THEMES, "dark"), THEMES)) < AA


def test_the_stylesheet_comes_only_with_a_marked_text_and_its_colors_are_told_apart():
    draw = lambda text: RICH.notation_css(RICH.render_fragment(text, build_time={}), md)
    assert draw("[注意]{札 黄}\n") == draw("水 5 kg\n") == draw('```toon\n5*"kg"\n```\n') == md.span_stylesheet()
    assert draw("==確認==\n") == md.span_stylesheet()
    assert draw("通常の本文\n") == draw('```toon\n5*"個"\n```\n') == ""
    assert all(len({pair[ground] for pair in COLORS.values()}) == len(COLORS) for ground in (0, 1))   # seven looks, seven colors on each ground


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("width", (320, 1280))
def test_table_markers_and_nested_units_read_at_aa_on_every_theme(monkeypatch, tmp_path, scheme, width):
    native = ("\n" + "```toon\nblocks[1]:\n  - type: table\n    headers[2]: 量,値\n    rows[3]:\n"
              '      - [2]: 圧力,"[101325 Pa]{黄 マーカー}"\n'
              '      - [2]: 周波数,"==261.63 Hz=="\n'
              '      - [2]: 時間,"[0.5 s]{緑 マーカー}"\n```\n')
    source = ("| 量 | 値 |\n|---|---|\n| 圧力 | [101325 Pa]{黄 マーカー} |\n"
              "| 周波数 | ==261.63 Hz== |\n| 時間 | [0.5 s]{緑 マーカー} |\n" + native)
    shown = RICH.render_fragment(source, build_time={})
    assert shown.count("<table") == 2 and shown.count("<mark>") == 2
    monkeypatch.setitem(globals(), "_fragment", lambda: shown)
    rows = _measured(_page(monkeypatch, tmp_path), THEMES, scheme, width=width)
    assert len(rows) == 12 * len(THEMES)
    assert all(row["ratio"] >= AA and row["flat"] for row in rows), [row for row in rows if row["ratio"] < AA]
    assert all(row["own"] for row in rows if row["kind"] == "marker")
    units = [row for row in rows if row["tone"] == "unit"]
    assert len(units) == 6 * len(THEMES)
    for row in units:
        assert row["text"] == _rgb(COLORS["unit"][_dark(row["theme"], scheme)])
