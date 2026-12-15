"""Rich Markdown is still except for the tools guide’s explicit GIF demonstration; no scripts or media players."""
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# 🛑 What would move, play or run. The patterns are the parts of the HTML and CSS that start motion or media.
MOTION = re.compile(
    r"@keyframes|animation[\w-]*\s*:|transition[\w-]*\s*:|<script|image/gif|<video|<audio", re.IGNORECASE)
# 🛑 Source that makes DRAgoWing draw an animated GIF: the gif-series figure, or a figure whose layout meta carries gif.
ANIMATED_SOURCE = re.compile(r'gif-series|"gif"\s*:', re.IGNORECASE)


def _rich_markdown():
    spec = importlib.util.spec_from_file_location("front_page", ROOT / "scripts/front_page.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._rich_markdown()


RICH = _rich_markdown()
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


@pytest.mark.parametrize("path", [path for path, _ in ENTRIES])
def test_every_catalogue_document_is_still_as_the_build_draws_it(path):
    source = (ROOT / path).read_text(encoding="utf-8")
    if path == "docs/tools-rich-markdown.md":
        # The guide deliberately demonstrates the pinned DRAgoWing GIF renderer.
        # Check exactly that fence and permit only its self-contained GIF image.
        bodies = re.findall(r"^```toon\n(gif-series:\n.*?)^```$", source, re.M | re.S)
        assert len(bodies) == 1
        spec = RICH._toon_codec().loads(bodies[0], strict=True)
        assert set(spec) == {"gif-series"} and spec["gif-series"]["smear"] is True
        shown = RICH.render_fragment(source, with_toc=True)
        assert moving(shown) == ["image/gif"]
        assert shown.count('src="data:image/gif;base64,R0lGOD') == 1
        assert shown.lower().count("image/gif") == 1
        return
    assert not ANIMATED_SOURCE.search(source), path
    assert moving(RICH.render_fragment(source, with_toc=True)) == [], path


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
    for body in (gif_series, with_meta):
        assert ANIMATED_SOURCE.search("```dragowing-figure\n" + body + "\n```")
    assert not ANIMATED_SOURCE.search("```dragowing-figure\n" + still + "\n```")
