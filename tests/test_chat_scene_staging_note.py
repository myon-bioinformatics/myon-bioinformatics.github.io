"""The chat scene staging note: staging names as a sideways gallery, and one still `chat-scene` per stage (stillness is checked for every document in test_rich_markdown_static.py)."""
import re
from pathlib import Path

from tools import rich_markdown

NOTE = (Path(__file__).resolve().parents[1] / "docs/chat-scene-staging.md").read_text(encoding="utf-8")
SHOWN = rich_markdown.render_fragment(NOTE, build_time={}, raw_html=True)


def test_staging_names_are_a_term_to_effect_gallery() -> None:
    assert SHOWN.count('<section class="ui-gallery"') == 1 and "rich-fence-error" not in SHOWN
    cards = re.findall(r'<div class="ui-gallery-card">.*?<b>(.*?)</b><small>[^<]+</small></div>', SHOWN)
    assert cards == ["dim_others", "darken_others", "gray_others", "bubble_left", "bubble_right"]


def test_each_stage_is_drawn_with_everyone_but_the_speaker_changed() -> None:
    scenes = re.findall(r'<figure class="aa-chat" data-chat-stage="(\w+)">(.*?)</figure>', SHOWN, re.S)
    assert [stage for stage, _ in scenes] == ["dim_others", "darken_others", "gray_others"]
    for stage, scene in scenes:
        cast = re.findall(r'<li data-chat-cast="(\w+)" (aria-current="true"|class="aa-chat-other")>', scene)
        assert cast == [("mina", 'aria-current="true"'), ("taro", 'class="aa-chat-other"'), ("hana", 'class="aa-chat-other"')], stage
        assert re.findall(r'class="aa-chat-msg aa-chat-(left|right)" data-chat-who="(\w+)"', scene) == [("left", "mina"), ("right", "you")]
        effect = re.search(rf'data-chat-stage="{stage}"\] \.aa-chat-other\{{(\w+):([^}}]+)\}}', scene)
        name, note = next((title, text) for title, text in re.findall(r"<b>(\w+_others)</b><small>([^<]+)</small>", SHOWN) if title == stage)
        assert effect[2].replace("0.5", ".5") in note, name   # 🎭 the card says the effect the scene draws


def test_the_note_has_no_raw_html_and_nothing_moves() -> None:
    assert not re.search(r"^<", NOTE, re.M) and "ui-chat" not in NOTE
    assert "animation" not in SHOWN and "@keyframes" not in SHOWN


def test_it_links_to_the_agent_design_patterns_note() -> None:
    assert "docs/ai-agent-design-patterns.md" in NOTE
