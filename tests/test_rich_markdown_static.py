"""Every shipped rich Markdown document stays still: nothing moves, plays or runs in what the build draws."""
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


# 🎚️ Animations bound to a scroll timeline move only while the reader scrolls (DRAgoWing's line-chart strip):
# a <style> that names a scroll-timeline, binds animation-timeline to it and gives no duration is still.
STYLE = re.compile(r"<style>(.*?)</style>", re.S)
SCROLL_LINKED = re.compile(r"scroll-timeline\s*:\s*(--[\w-]+)")
KEYFRAMES = re.compile(r"@keyframes\s+([\w-]+)\s*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}")
DURATION = re.compile(r"animation[\w-]*\s*:[^;}]*\d(?:ms|s)\b")


def moving(shown: str) -> list[str]:
    """The distinct motion or media markers in rendered HTML, leaving out what only the reader's scroll moves."""
    linked = set()
    for style in STYLE.findall(shown):
        timelines = SCROLL_LINKED.findall(style)
        if timelines and not DURATION.search(style) and all(
                f"animation-timeline:{name}" in style.replace(" ", "") for name in timelines):
            linked.update(KEYFRAMES.findall(style))
            shown = shown.replace(style, re.sub(r"animation[\w-]*\s*:", "", KEYFRAMES.sub("", style)))
    shown = re.sub(r"animation-name:([\w-]+)", lambda m: "" if m[1] in linked else m[0], shown)
    return sorted({found.group(0).lower() for found in MOTION.finditer(shown)})


@pytest.mark.parametrize("path", [path for path, _ in ENTRIES])
def test_every_catalogue_document_is_still_as_the_build_draws_it(path):
    source = (ROOT / path).read_text(encoding="utf-8")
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
     '<i style="animation-name:spin"></i>', ["animation-name:"]),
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
