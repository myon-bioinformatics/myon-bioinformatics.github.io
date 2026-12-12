"""The chat scene staging note: staging names as a definition list, and static chat-bubble examples (no animation)."""
import re
from pathlib import Path

import markdown as md

NOTE = (Path(__file__).resolve().parents[1] / "docs/chat-scene-staging.md").read_text(encoding="utf-8")
SHOWN = md.markdown_to_html(NOTE, raw_html=True, definition_lists=True)


def test_staging_names_are_a_term_to_effect_definition_list() -> None:
    assert SHOWN.count("<dl>") == 1 and SHOWN.count("<dt>") == SHOWN.count("<dd>") == 5
    for name in ("dim_others", "darken_others", "gray_others", "bubble_left", "bubble_right"):
        assert f"<dt><strong>{name}</strong></dt>" in SHOWN
    assert "<dl>" not in md.markdown_to_html(NOTE, raw_html=True)


def test_dim_others_halves_everyone_but_the_speaker_with_opacity_only() -> None:
    blocks = re.findall(r'<div class="ui-chat" style="flex-direction:row;flex-wrap:wrap">\n(.*?)\n</div>', SHOWN, re.S)
    plain, dimmed = blocks
    assert "opacity" not in plain
    cards = re.findall(r'<div class="ui-chat-msg ui-chat-bot"( style="opacity:\.5")?>(.*?)</div>', dimmed)
    assert [(style, name) for style, name in cards] == [("", "🧑‍🚀 ミナ"), (' style="opacity:.5"', "🧑‍🔬 タロウ"), (' style="opacity:.5"', "🧑‍🍳 ハナ")]


def test_the_bubbles_use_the_chat_panel_classes_and_nothing_moves() -> None:
    assert 'class="ui-chat-msg ui-chat-bot"' in SHOWN and 'class="ui-chat-msg ui-chat-you"' in SHOWN
    examples = re.findall(r'<div class="ui-chat".*?\n</div>\n(?=<p>|<ul>|$)', SHOWN, re.S)
    assert len(examples) == 3
    assert not re.search(r"animation|transition|@keyframes|<script|<style", "".join(examples), re.I)
    styles = re.findall(r'style="([^"]*)"', SHOWN)
    assert styles and all(re.fullmatch(r"opacity:\.5|filter:[^;]+|flex-direction:row;flex-wrap:wrap", style) for style in styles)


def test_it_links_to_the_agent_design_patterns_note() -> None:
    assert "docs/ai-agent-design-patterns.md" in NOTE
