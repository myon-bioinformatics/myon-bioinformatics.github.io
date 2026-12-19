"""🎨 One appearance per track: its own fields over the parent's over the defaults, and only what was set is kept."""
import pytest

from scripts.studio_appearance import STUDIO_APPEARANCE_JS, default_appearance, explicit_appearance, resolve_appearance


def test_unset_fields_inherit_the_parent_then_the_defaults():
    assert resolve_appearance(None, None, index=1) == {"color": "#16a34a", "font": "Meiryo", "size": 14}
    assert resolve_appearance({"size": 20}, {"font": "Yu Gothic", "color": "#000000"}, index=1) == {
        "color": "#000000", "font": "Yu Gothic", "size": 20}
    assert resolve_appearance({"color": "#AABBCC"}, {"color": "#000000"})["color"] == "#aabbcc"


def test_video_defaults_by_track():
    assert default_appearance(track_id="speech") == {"color": "#2563eb", "font": "Meiryo", "size": 36}
    assert default_appearance(track_id="gif")["size"] == 14


def test_an_original_keeps_only_what_it_sets_and_refuses_bad_fields():
    assert explicit_appearance(None) == {} and explicit_appearance({}) == {}
    assert explicit_appearance({"font": " メイリオ "}) == {"font": "メイリオ"}
    for bad in ({"color": "#bad"}, {"size": 7}, {"size": 14.5}, {"size": True}, {"font": ""}, {"weight": 600}, ["#000000"]):
        with pytest.raises(ValueError):
            explicit_appearance(bad)


def test_the_picker_offers_all_tracks_first_and_lets_a_slot_inherit_again():
    assert "label.append(text, control)" in STUDIO_APPEARANCE_JS
    assert "new Option(words.studio_appearance_all, ALL)" in STUDIO_APPEARANCE_JS
    assert "keep(slot.value, {})" in STUDIO_APPEARANCE_JS
