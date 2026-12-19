"""🎨 Studio track appearance ``{color, font, size}``: one set per track or layer (never per clip), inherited.

A TOON original writes only what someone set: a track's own ``appearance``, else the song's or plan's ``appearance`` (the
parent), else the defaults (Meiryo, 14 px, the track's palette colour). Shape aligned with PySaiyanWeBoo's element_appearance.
"""
from __future__ import annotations

import re

DEFAULT_FONT = "Meiryo"
DEFAULT_SIZE = 14
KEYS = ("color", "font", "size")
TRACK_DEFAULT_COLORS = (
    "#2563eb", "#16a34a", "#ea580c", "#9333ea", "#0891b2", "#ca8a04",
    "#db2777", "#4f46e5", "#059669", "#dc2626", "#7c3aed", "#0d9488",
    "#c026d3", "#65a30d", "#e11d48", "#0284c7",
)
VIDEO_TRACK_IDS = ("speech", "sfx", "gif")
VIDEO_DEFAULT_COLORS = {"speech": "#2563eb", "sfx": "#ea580c", "gif": "#16a34a"}
VIDEO_DEFAULT_SIZES = {"speech": 36}   # 🗣️ the caption over a 720 × 1280 frame
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_FONT = re.compile(r"^[\w ,.\-]+$")
VENDOR_JS = "tools/vendor/portfolio-studio-appearance.js"


def default_appearance(index: int = 0, *, track_id: str | None = None) -> dict:
    """The defaults a track falls back to: its palette colour (a video track's by id), Meiryo, 14 px (speech 36)."""
    if track_id in VIDEO_DEFAULT_COLORS:
        return {"color": VIDEO_DEFAULT_COLORS[track_id], "font": DEFAULT_FONT,
                "size": VIDEO_DEFAULT_SIZES.get(track_id, DEFAULT_SIZE)}
    return {"color": TRACK_DEFAULT_COLORS[index % len(TRACK_DEFAULT_COLORS)], "font": DEFAULT_FONT, "size": DEFAULT_SIZE}


def explicit_appearance(raw) -> dict:
    """The fields an original sets, checked: ``{}`` for none; a bad or unknown field is refused, not replaced."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("appearance must be a mapping")
    unknown = set(raw) - set(KEYS)
    if unknown:
        raise ValueError(f"appearance takes {', '.join(KEYS)} (not {', '.join(sorted(unknown))})")
    out = {}
    if "color" in raw:
        if not isinstance(raw["color"], str) or not _HEX.fullmatch(raw["color"]):
            raise ValueError("appearance.color must be #RRGGBB")
        out["color"] = raw["color"].lower()
    if "font" in raw:
        font = raw["font"]
        if not isinstance(font, str) or not _FONT.fullmatch(font.strip()):
            raise ValueError("appearance.font must be a font name")
        out["font"] = font.strip()
    if "size" in raw:
        if type(raw["size"]) is not int or not 8 <= raw["size"] <= 96:
            raise ValueError("appearance.size must be an integer from 8 to 96")
        out["size"] = raw["size"]
    return out


def resolve_appearance(own=None, parent=None, *, index: int = 0, track_id: str | None = None) -> dict:
    """What a track shows: its own fields, else the parent's, else the defaults."""
    return {**default_appearance(index, track_id=track_id), **explicit_appearance(parent), **explicit_appearance(own)}


def vendor_js_asset(_root=None) -> dict[str, str]:
    return {VENDOR_JS: STUDIO_APPEARANCE_JS}


STUDIO_APPEARANCE_JS = r"""/** 🎨 Studio track appearance {color, font, size}: one set per track, its own fields over the parent's (the song's or
 the plan's) over the defaults. Only what someone sets is kept, so a TOON original stays as short as what was changed. */
const HEX = /^#[0-9a-fA-F]{6}$/;
const FONT = /^[\p{L}\p{N}_ ,.\-]+$/u;

export function defaultAppearance(index, colors, trackId, sizes = {}) {
  const color = (trackId && colors[trackId]) || colors[index % colors.length] || "#2563eb";
  return { color: color.toLowerCase(), font: "Meiryo", size: sizes[trackId] ?? 14 };
}

/** The fields a record sets, the valid ones only ({} for none). */
export function explicitAppearance(raw) {
  const out = {};
  if (!raw || typeof raw !== "object") return out;
  if (typeof raw.color === "string" && HEX.test(raw.color)) out.color = raw.color.toLowerCase();
  if (typeof raw.font === "string" && FONT.test(raw.font.trim())) out.font = raw.font.trim();
  const size = Number(raw.size);
  if (raw.size !== "" && raw.size != null && Number.isInteger(size) && size >= 8 && size <= 96) out.size = size;
  return out;
}

export function resolveAppearance(own, parent, base) {
  return { ...base, ...explicitAppearance(parent), ...explicitAppearance(own) };
}

/** A record for an original: undefined when it sets nothing, so the key is left out. */
export function keptAppearance(raw) {
  const out = explicitAppearance(raw);
  return Object.keys(out).length ? out : undefined;
}

export function appearanceFontCss(appearance, { weight = "600" } = {}) {
  return `${weight} ${appearance.size}px ${appearance.font},メイリオ,sans-serif`;
}

export function applyTrackChrome(box, appearance, cssVar = "--studio-track-color") {
  if (!box || !appearance) return;
  box.style.setProperty(cssVar, appearance.color);
}

export function paintTimelineAppearances(host, rows) {
  if (!host || !rows?.length) return;
  for (const row of rows) {
    const color = row.appearance?.color;
    if (!color) continue;
    const lane = host.querySelector(`.ui-media-track[data-track="${CSS.escape(row.id)}"]`);
    if (!lane) continue;
    lane.querySelectorAll(".ui-media-clip").forEach(clip => { clip.style.background = color; });
  }
}

/** 🎨 One row: pick 🌐 all (the parent) or a track, then its colour, font and size. A field changed is the only one kept;
 ↺ lets that slot inherit again. readOwn / writeOwn hold a track's own record, readParent / writeParent the parent's. */
export function bindStudioTrackAppearance({ words, host, listTracks, readOwn, writeOwn, readParent, writeParent, baseOf, onChange }) {
  const row = document.createElement("div");
  row.className = "ui-studio-track-appearance";
  row.dataset.studioTrackAppearance = "";
  const slot = document.createElement("select");
  slot.setAttribute("aria-label", words.studio_track_choose);
  const color = document.createElement("input");
  color.type = "color";
  color.setAttribute("aria-label", words.studio_appearance_color);
  const font = document.createElement("input");
  font.type = "text";
  font.className = "ui-input";
  font.setAttribute("aria-label", words.studio_appearance_font);
  font.spellcheck = false;
  const size = document.createElement("input");
  size.type = "number";
  size.className = "ui-input";
  size.min = "8";
  size.max = "96";
  size.step = "1";
  size.setAttribute("aria-label", words.studio_appearance_size);
  const reset = document.createElement("button");
  reset.type = "button";
  reset.className = "ui-button";
  reset.textContent = words.studio_appearance_reset;
  const labeled = (text, control) => {
    const label = document.createElement("label");
    label.append(text, control);
    return label;
  };
  row.append(
    labeled(words.studio_track_choose + " ", slot),
    labeled("🎨 ", color),
    labeled(words.studio_appearance_font + " ", font),
    labeled(words.studio_appearance_size + " ", size),
    reset,
  );
  host.append(row);

  const ALL = "";
  const own = id => explicitAppearance(id === ALL ? readParent() : readOwn(id));
  const shown = id => id === ALL ? resolveAppearance(readParent(), null, baseOf(ALL))
    : resolveAppearance(readOwn(id), readParent(), baseOf(id));
  const keep = (id, record) => {
    if (id === ALL) writeParent(record);
    else writeOwn(id, record);
    onChange(id);
  };

  const refreshOptions = () => {
    const chosen = slot.value;
    const tracks = listTracks();
    slot.replaceChildren(new Option(words.studio_appearance_all, ALL), ...tracks.map(track => new Option(track.label, track.id)));
    slot.value = chosen === ALL || tracks.some(track => track.id === chosen) ? chosen : ALL;
    syncFields();
  };

  const syncFields = () => {
    const appearance = shown(slot.value);
    color.value = appearance.color;
    font.value = appearance.font;
    size.value = String(appearance.size);
  };

  // A field typed is kept only when it is valid; an emptied font or size inherits again.
  const set = (field, value) => {
    const record = { ...own(slot.value), [field]: value };
    keep(slot.value, explicitAppearance(record));
  };

  slot.onchange = syncFields;
  color.oninput = () => set("color", color.value);
  font.oninput = () => set("font", font.value);
  size.oninput = () => set("size", size.value === "" ? "" : Number(size.value));
  reset.onclick = () => { keep(slot.value, {}); syncFields(); };

  refreshOptions();
  return { refreshOptions, syncFields };
}
"""
