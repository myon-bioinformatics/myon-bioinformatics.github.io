"""Every shipped rich Markdown document stays still: nothing moves, plays or runs in what the build draws."""
import re
from pathlib import Path

import pytest

from scripts.cli_support import rich_markdown as RICH

ROOT = Path(__file__).resolve().parents[1]

# 🛑 What would move, play or run. The patterns are the parts of the HTML and CSS that start motion or media.
MOTION = re.compile(
    r"@keyframes|animation[\w-]*\s*:|transition[\w-]*\s*:|<script|image/gif|<video|<audio", re.IGNORECASE)
# 🛑 Source that makes DRAgoWing draw an animated GIF: the gif-series or gif-chain figure, or a figure whose layout meta carries gif.
ANIMATED_SOURCE = re.compile(r'gif-(?:series|chain)|"gif"\s*:', re.IGNORECASE)


ENTRIES = RICH.preset_entries()


# 🎚️ Animations bound to a scroll timeline move only while the reader scrolls (DRAgoWing's line-chart strip).
# Exempt only the provider's canonical final shorthand/timeline pair, an inline animation-name on an element
# of such a rule's class, and keyframes used nowhere else. This is a conservative source guard, not a CSS cascade
# evaluator or proof of runtime motion. Other syntax must not inherit the exemption.
STYLE = re.compile(r"<style>(.*?)</style>", re.S)
SCROLL_LINKED = re.compile(r"scroll-timeline\s*:\s*(--[\w-]+)")
KEYFRAMES = re.compile(r"@keyframes\s+([\w-]+)\s*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}")
RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")
SCROLL_ANIMATION = re.compile(
    r"(?:^|;)\s*animation\s*:\s*linear\s+both\s*;"
    r"\s*animation-timeline\s*:\s*(--[\w-]+)\s*;?\s*$")
ANIMATION = re.compile(r"animation[\w-]*\s*:[^;}\"]*;?", re.IGNORECASE)
TAG = re.compile(r"<[a-zA-Z][^>]*>")


def moving(shown: str) -> list[str]:
    """The distinct motion or media markers in rendered HTML, leaving out what only the reader's scroll moves."""
    styles = STYLE.findall(shown)
    rules = [(sel, body, set(SCROLL_LINKED.findall(style)))
             for style in styles for sel, body in RULE.findall(KEYFRAMES.sub("", style))]
    def bound(body, timelines):
        # Only the provider's simple, final shorthand/timeline pair is exempt.
        # CSS escapes, comments, strings or extra declarations need a real browser.
        match = SCROLL_ANIMATION.search(body)
        return (match is not None and match[1] in timelines
                and len(ANIMATION.findall(body)) == 2
                and not any(token in body for token in ("/*", "\\", "'", '"')))
    classes = {name for sel, body, t in rules if bound(body, t)
               if all(re.fullmatch(r"\s*\.[\w-]+\s*", part) for part in sel.split(","))
               for name in re.findall(r"\.([\w-]+)", sel)}
    on_bound = lambda tag: bool(classes & set((re.search(r'class="([^"]*)"', tag) or ["", ""])[1].split()))
    used, elsewhere = set(), set()
    for sel, body, t in rules:
        names = set(re.findall(r"[\w-]+", " ".join(re.findall(r"animation(?:-name)?\s*:([^;}]*)", body))))
        (used if bound(body, t) else elsewhere).update(names)
    for tag in TAG.findall(shown):
        (used if on_bound(tag) else elsewhere).update(re.findall(r"animation-name\s*:\s*([\w-]+)", tag))
    still = (used - elsewhere) & {m[1] for style in styles for m in KEYFRAMES.finditer(style)}
    for style in styles:
        kept = KEYFRAMES.sub(lambda m: "" if m[1] in still else m[0], style)
        kept = RULE.sub(lambda m: m[1] + "{" + (ANIMATION.sub("", m[2]) if bound(m[2], set(SCROLL_LINKED.findall(style)))
                                                else m[2]) + "}", kept)
        shown = shown.replace(style, kept)
    shown = TAG.sub(lambda m: re.sub(r"animation-name\s*:\s*([\w-]+);?",
                                     lambda n: "" if n[1] in still else n[0], m[0]) if on_bound(m[0]) else m[0], shown)
    return sorted({found.group(0).lower() for found in MOTION.finditer(shown)})


@pytest.mark.parametrize("path", [*(path for path, _ in ENTRIES), "docs/site.md#examples"])
def test_every_catalogue_document_is_still_as_the_build_draws_it(path):
    source = RICH.preset_documents().get(path) or RICH.catalogue()      # 🧲 as shown; 🗃️ and every kind's samples
    import markdown as md

    # 📗 the fences that are drawn: a GIF part named in prose, or shown as written in a ````markdown fence, draws nothing
    # (🔎 the finder of 🗃️ names them too, as rows that lead to their notation)
    drawn = [block["code"] for block in md.extract_code_blocks(source) if block["language"] != "markdown" and "  - type: filter\n    label: 何を見せる？" not in block["code"]]
    assert not any(ANIMATED_SOURCE.search(code) for code in drawn), path
    assert moving(RICH.render_fragment(source, heading_ids=True)) == [], path


@pytest.mark.parametrize("markup, found", [
    ("<style>@keyframes spin{to{opacity:0}}</style>", ["@keyframes"]),
    ('<p style="animation: spin 1s">x</p>', ["animation:"]),
    ('<p style="animation-name:spin">x</p>', ["animation-name:"]),
    ('<p style="transition : opacity 1s">x</p>', ["transition :"]),
    ('<p style="transition-duration:1s">x</p>', ["transition-duration:"]),
    ("<script>run()</script>", ["<script"]),
    ('<img alt="" src="data:image/gif;base64,R0lGODlh">', ["image/gif"]),
    ("<VIDEO src=x></VIDEO><audio src=y></audio>", ["<audio", "<video"]),
    ("<p>still text with a transition word and an animation word</p>", []),
    # 🎚️ moved only by the reader's scroll: still
    ("<style>.s{scroll-timeline:--t x}.c{animation:linear both;animation-timeline:--t}@keyframes k{0%{left:0}100%{left:9%}}"
     '</style><i class="c" style="animation-name:k"></i>', []),
    # the same keyframes on a clock, or another animation beside them, still move
    ("<style>.s{scroll-timeline:--t x}.c{animation:linear 2s both;animation-timeline:--t}@keyframes k{0%{left:0}}</style>",
     ["@keyframes", "animation-timeline:", "animation:"]),
    ("<style>.s{scroll-timeline:--t x}.c{animation:linear both;animation-timeline:--t}@keyframes k{0%{left:0}}</style>"
     '<i style="animation-name:spin"></i>', ["@keyframes", "animation-name:"]),
    # a clock animation beside a scroll-bound one, with its time in a variable, still moves
    ("<style>.s{scroll-timeline:--t x}.c{animation:linear both;animation-timeline:--t}@keyframes k{0%{left:0}100%{left:9%}}"
     ":root{--d:2s}.clock{animation:spin var(--d) linear infinite}@keyframes spin{to{opacity:0}}</style>"
     '<div class="s"><i class="c" style="animation-name:k">scroll</i></div><i class="clock">clock</i>',
     ["@keyframes", "animation:"]),
    # the scroll-bound keyframes reused on the default timeline: not still
    ("<style>.s{scroll-timeline:--t x}.c{animation:linear both;animation-timeline:--t}@keyframes k{0%{left:0}}</style>"
     '<i class="c" style="animation-name:k"></i><i style="animation-name:k"></i>', ["@keyframes", "animation-name:"]),
    # Only the provider's exact binding is exempt: overrides, comments and a later
    # shorthand can leave the animation on the document timeline. CSS units are case-insensitive.
    ("<style>.s{scroll-timeline:--t x}.c{animation:k 2S linear infinite;animation-timeline:--t;animation-timeline:auto}@keyframes k{from{opacity:1}to{opacity:0}}</style><div class=\"c\">clock</div>",
     ["@keyframes","animation-timeline:","animation:"]),
    ("<style>.s{scroll-timeline:--t x}.c{animation:k 2S linear infinite;/*animation-timeline:--t*/}@keyframes k{from{opacity:1}to{opacity:0}}</style><div class=\"c\">clock</div>",
     ["@keyframes","animation-timeline:","animation:"]),
    ("<style>.s{scroll-timeline:--t x}.c{animation-timeline:--t;animation:k 2S linear infinite}@keyframes k{from{opacity:1}to{opacity:0}}</style><div class=\"c\">clock</div>",
     ["@keyframes","animation-timeline:","animation:"]),
    ("<style>.s{scroll-timeline:--t x}.c{animation:linear both;animation-timeline:--t-other}@keyframes k{to{opacity:0}}</style><i class=\"c\" style=\"animation-name:k\"></i>",
     ["@keyframes","animation-name:","animation-timeline:","animation:"]),
    ("<style>.s{scroll-timeline:--t x}.c{animation:linear both;animation-timeline:--t;animation-timeline:auto}@keyframes k{to{opacity:0}}</style><i class=\"c\" style=\"animation-name:k\"></i>",
     ["@keyframes","animation-name:","animation-timeline:","animation:"]),
    ("<style>.s{scroll-timeline:--t x}.c{animation:linear both;animation-timeline:--t;ANIMATION:k 2s linear infinite}@keyframes k{to{opacity:0}}</style><i class=\"c\"></i>",
     ["@keyframes","animation-timeline:","animation:"]),
])
def test_the_guard_names_what_moves(markup, found):
    assert moving(markup) == found


def test_a_gif_series_fence_is_refused_before_it_is_drawn():
    gif_series = '{"kind": "gif-series", "args": {"series": [{"name": "a", "x": [0, 1], "y": [0, 1]}]}}'
    with_meta = '{"kind": "series", "layout": {"meta": {"gif": {"frames": 2}}}}'
    still = '{"kind": "series", "args": {"series": [{"name": "a", "x": [0, 1], "y": [0, 1]}]}}'
    for body in (gif_series, '"gif-chain":', with_meta):
        assert ANIMATED_SOURCE.search("```dragowing-figure\n" + body + "\n```")
    assert not ANIMATED_SOURCE.search("```dragowing-figure\n" + still + "\n```")


def test_explicit_gif_demo_input_is_rendered_without_changing_the_static_guide():
    source = """```toon
gif-series:
  title: 急変ステップ（smear: true / 8 フレーム）
  width: 280
  height: 140
  frames: 8
  delay_cs: 8
  smear: true
  series[1]:
    - name: step
      color: "#38bdf8"
      x[5]: 0,0.25,0.5,0.75,1
      y[5]: 0,0.1,1,1,1
```
"""
    shown = RICH.render_fragment(source, heading_ids=True)
    assert moving(shown) == ["image/gif"]
    assert shown.count('src="data:image/gif;base64,R0lGOD') == 1
    assert shown.lower().count("image/gif") == 1


def test_clock_observation_uses_existing_toon_html_and_terminal_owners():
    stamp = "2026-12-16T00:05:59+05:45"
    source = (' ```toon\nclock:\n  local_time: "' + stamp
              + '"\n  timezone: Asia/Kathmandu\n```').lstrip()
    html = RICH.render_fragment(source, build_time={})
    assert 'class="dragowing-figure"' in html
    assert re.search(r'<figure class="dragowing-figure"[^>]*data-figure-display="fit"[^>]*><label class="ui-figure-size">.*?</label><svg ', html, re.S)
    native = RICH.render_fragment(source, build_time={}, figure_display="native")
    assert re.search(r'<figure class="dragowing-figure"[^>]*><svg ', native) and 'ui-figure-size' not in native
    assert re.search(r"<svg .*?</svg>", html, re.S).group() == re.search(r"<svg .*?</svg>", native, re.S).group()
    assert stamp + ' Asia/Kathmandu' in html
    assert moving(html) == []
    plain = RICH.render_terminal(source, color=False, width=24)
    assert "2026-12-16\n00:05:59+05:45" in plain
    assert "Asia/Kathmandu" in plain
    assert "\x1b" not in plain and "┌─ toon" not in plain


def test_document_block_appearance_roundtrip_keeps_other_prose_and_blocks(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "vendor"))
    authored = RICH.append_appearance_block("before\n\nafter\n")
    authored = RICH.append_appearance_block(authored)
    styled = RICH.edit_block_appearance(authored, "block-2", {
        "color": "#6a297d", "font": "Yu Mincho", "size": 22,
    })
    original, changed = RICH.appearance_targets(styled)
    assert original["id"] == "block-1" and "color" not in original["appearance"]
    assert changed["id"] == "block-2" and changed["appearance"] == {
        "color": "#6a297d", "font": "Yu Mincho", "size": 22,
    }
    assert styled.startswith("before\n\nafter\n")
    html = RICH.render_fragment(styled, build_time={})
    assert '<p>before</p>' in html and 'font-size:22px;color:#6a297d' in html
    assert RICH.render_terminal(styled, color=False).count("ここに本文を書く") == 2
    assert RICH.edit_block_appearance(styled, "block-2", None) == authored
    with pytest.raises(ValueError, match="重複"):
        RICH.appearance_targets(authored + authored)
    with pytest.raises(ValueError, match="開いたまま"):
        RICH.append_appearance_block("~~~\nunclosed")
