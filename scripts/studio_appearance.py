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


def vendor_js_asset(_root=None) -> dict[str, str]:
    return {VENDOR_JS: STUDIO_APPEARANCE_JS}


STUDIO_APPEARANCE_JS = r"""/** Portfolio studio track appearance — data shape matches PSWB #555 ``{color, font, size}`` for a later pin swap. */
const HEX = /^#[0-9a-fA-F]{6}$/;

export function defaultAppearance(index, colors, trackId) {
  const color = (trackId && colors[trackId]) || colors[index % colors.length];
  return { color, font: "Meiryo", size: 14 };
}

export function normalizeAppearance(raw, index, colors, trackId, legacyColor) {
  const base = defaultAppearance(index, colors, trackId);
  if (legacyColor) raw = { ...(raw && typeof raw === "object" ? raw : {}), color: legacyColor };
  if (!raw || typeof raw !== "object") return base;
  const color = typeof raw.color === "string" && HEX.test(raw.color) ? raw.color.toLowerCase() : base.color;
  const font = typeof raw.font === "string" && raw.font.trim() ? raw.font.trim() : base.font;
  const size = Number.isFinite(Number(raw.size)) && Number(raw.size) >= 8 && Number(raw.size) <= 96
    ? Number(raw.size) : base.size;
  return { color, font, size };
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
    const color = row.appearance?.color ?? row.color;
    if (!color) continue;
    const lane = host.querySelector(`.ui-media-track[data-track="${CSS.escape(row.id)}"]`);
    if (!lane) continue;
    lane.querySelectorAll(".ui-media-clip").forEach(clip => { clip.style.background = color; });
  }
}

export function bindStudioTrackAppearance({ words, colors, host, listTracks, readAppearance, writeAppearance, resetAppearance, onChange}) {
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
  row.append(
    Object.assign(document.createElement("label"), { textContent: words.studio_track_choose + " " }, slot),
    Object.assign(document.createElement("label"), { textContent: "🎨 " }, color),
    Object.assign(document.createElement("label"), { textContent: words.studio_appearance_font + " " }, font),
    Object.assign(document.createElement("label"), { textContent: words.studio_appearance_size + " " }, size),
    reset,
  );
  host.append(row);

  const refreshOptions = () => {
    const tracks = listTracks();
    const chosen = slot.value;
    slot.replaceChildren(...tracks.map(track => new Option(track.label, track.id)));
    if (tracks.some(track => track.id === chosen)) slot.value = chosen;
    else if (tracks.length) slot.value = tracks[0].id;
    syncFields();
  };

  const syncFields = () => {
    const id = slot.value;
    if (!id) return;
    const index = listTracks().findIndex(track => track.id === id);
    const appearance = normalizeAppearance(readAppearance(id), Math.max(0, index), colors, undefined);
    color.value = appearance.color;
    font.value = appearance.font;
    size.value = String(appearance.size);
  };

  const push = () => {
    const id = slot.value;
    if (!id) return;
    const index = listTracks().findIndex(track => track.id === id);
    const next = normalizeAppearance({
      color: color.value,
      font: font.value,
      size: Number(size.value),
    }, Math.max(0, index), colors, undefined);
    writeAppearance(id, next);
    onChange(id, next);
  };

  slot.onchange = syncFields;
  color.oninput = push;
  font.oninput = push;
  size.oninput = push;
  reset.onclick = () => {
    const id = slot.value;
    if (!id) return;
    resetAppearance(id);
    syncFields();
    onChange(id, readAppearance(id));
  };

  refreshOptions();
  return { refreshOptions, syncFields };
}
"""