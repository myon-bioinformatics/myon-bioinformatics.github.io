"""Shared studio track appearance record."""
from scripts.studio_appearance import STUDIO_APPEARANCE_JS, default_appearance, normalize_appearance


def test_normalize_accepts_legacy_color():
    app = normalize_appearance(None, index=1, legacy_color="#aabbcc")
    assert app["color"] == "#aabbcc"
    assert app["font"] == "Meiryo"
    assert app["size"] == 14


def test_video_default_colors():
    speech = default_appearance(track_id="speech")
    assert speech["color"] == "#2563eb"


def test_appearance_controls_are_appended_into_labels():
    """Object.assign copies properties; the picker must append the select and inputs."""
    assert "label.append(text, control)" in STUDIO_APPEARANCE_JS
    assert "Object.assign(document.createElement(\"label\")" not in STUDIO_APPEARANCE_JS