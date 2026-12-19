"""Shared studio track appearance record."""
from scripts.studio_appearance import default_appearance, normalize_appearance


def test_normalize_accepts_legacy_color():
    app = normalize_appearance(None, index=1, legacy_color="#aabbcc")
    assert app["color"] == "#aabbcc"
    assert app["font"] == "Meiryo"
    assert app["size"] == 14


def test_video_default_colors():
    speech = default_appearance(track_id="speech")
    assert speech["color"] == "#2563eb"