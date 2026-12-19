"""Studio track appearance record ``{color, font, size}`` — shape aligned with PySaiyanWeBoo #555 for a later vendor pin."""
from __future__ import annotations

import re

DEFAULT_FONT = "Meiryo"
DEFAULT_SIZE = 14
TRACK_DEFAULT_COLORS = (
    "#2563eb", "#16a34a", "#ea580c", "#9333ea", "#0891b2", "#ca8a04",
    "#db2777", "#4f46e5", "#059669", "#dc2626", "#7c3aed", "#0d9488",
    "#c026d3", "#65a30d", "#e11d48", "#0284c7",
)
VIDEO_TRACK_IDS = ("speech", "sfx", "gif")
VIDEO_DEFAULT_COLORS = {"speech": "#2563eb", "sfx": "#ea580c", "gif": "#16a34a"}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_FONT = re.compile(r"^[\w ,.\-]+$")
VENDOR_JS = "tools/vendor/portfolio-studio-appearance.js"


def default_color(index: int) -> str:
    return TRACK_DEFAULT_COLORS[index % len(TRACK_DEFAULT_COLORS)].lower()


def video_default_color(track_id: str) -> str:
    return VIDEO_DEFAULT_COLORS.get(track_id, default_color(0)).lower()


def default_appearance(index: int = 0, *, track_id: str | None = None) -> dict:
    color = video_default_color(track_id) if track_id else default_color(index)
    return {"color": color, "font": DEFAULT_FONT, "size": DEFAULT_SIZE}


def normalize_appearance(
    raw,
    *,
    index: int = 0,
    track_id: str | None = None,
    legacy_color: str | None = None,
) -> dict:
    """Return a full appearance dict; accept legacy top-level ``color`` or partial mappings."""
    base = default_appearance(index, track_id=track_id)
    if legacy_color and isinstance(legacy_color, str):
        raw = {**(raw if isinstance(raw, dict) else {}), "color": legacy_color}
    if not isinstance(raw, dict):
        return base
    color = raw.get("color", base["color"])
    if not isinstance(color, str) or not _HEX.fullmatch(color):
        color = base["color"]
    else:
        color = color.lower()
    font = raw.get("font", base["font"])
    if not isinstance(font, str) or not font.strip() or not _FONT.fullmatch(font.strip()):
        font = base["font"]
    else:
        font = font.strip()
    size = raw.get("size", base["size"])
    try:
        size = int(size)
    except (TypeError, ValueError):
        size = base["size"]
    if not 8 <= size <= 96:
        size = base["size"]
    return {"color": color, "font": font, "size": size}


def vendor_js_asset(root) -> dict[str, str]:
    from pathlib import Path

    text = (Path(root) / "scripts/studio_appearance.js").read_text(encoding="utf-8")
    return {VENDOR_JS: text}