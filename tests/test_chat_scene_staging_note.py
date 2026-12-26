"""The chat scene staging note: staging names as a sideways gallery, and static chat-bubble examples (stillness is checked for every document in test_rich_markdown_static.py)."""
import re
from pathlib import Path

from tools import rich_markdown

NOTE = (Path(__file__).resolve().parents[1] / "docs/chat-scene-staging.md").read_text(encoding="utf-8")
SHOWN = rich_markdown.render_fragment(NOTE, build_time={}, raw_html=True)


def test_staging_names_are_a_term_to_effect_gallery() -> None:
    assert SHOWN.count('<section class="ui-gallery"') == 1 and "rich-fence-error" not in SHOWN
    cards = re.findall(r'<div class="ui-gallery-card">.*?<b>(.*?)</b><small>[^<]+</small></div>', SHOWN)
    assert cards == ["dim_others", "darken_others", "gray_others", "bubble_left", "bubble_right"]


def test_dim_others_halves_everyone_but_the_speaker_with_opacity_only() -> None:
    blocks = re.findall(r'<div class="ui-chat" style="flex-direction:row;flex-wrap:wrap">\n(.*?)\n</div>', SHOWN, re.S)
    plain, dimmed = blocks
    assert "opacity" not in plain
    cards = re.findall(r'<div class="ui-chat-msg ui-chat-bot"( style="opacity:\.5")?>(.*?)</div>', dimmed)
    assert [(style, name) for style, name in cards] == [("", "🧑‍🚀 ミナ"), (' style="opacity:.5"', "🧑‍🔬 タロウ"), (' style="opacity:.5"', "🧑‍🍳 ハナ")]


def test_the_cards_use_the_chat_panel_class_the_bubbles_take_sides_and_nothing_moves() -> None:
    bubbles, = re.findall(r'<ol class="ui-bubbles">(.*?)</ol>', SHOWN)
    assert re.findall(r"<li( data-ui-mine)?><small>(.*?)</small><p>[^<]+</p></li>", bubbles) == [("", "ミナ"), (" data-ui-mine", "あなた")]
    examples = re.findall(r'<div class="ui-chat".*?\n</div>\n(?=<p>|<ul>|$)', SHOWN, re.S)
    assert len(examples) == 2
    styles = re.findall(r'style="([^"]*)"', SHOWN)
    assert styles and all(re.fullmatch(r"opacity:\.5|filter:[^;]+|flex-direction:row;flex-wrap:wrap", style) for style in styles)


def test_it_links_to_the_agent_design_patterns_note() -> None:
    assert "docs/ai-agent-design-patterns.md" in NOTE
