"""Portfolio mesh editor: native Plotly mesh3d data, not a second 3D engine."""
import html
import json
import math
from pathlib import Path
import runpy
from urllib.parse import quote

from scripts.model_workspace import (
    WORKSPACE_CSS,
    WORKSPACE_JS,
    voice_bar_html,
    workspace_stage_html,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/site.md#model-studio"
CSS = """
[data-model-workspace]{gap:var(--ui-model-gap)}
@media(min-width:901px){[data-ui-design-scope=model-studio] [data-model-workspace]{grid-template-columns:minmax(0,1fr) minmax(0,var(--ui-model-source));align-items:start}}
[data-model-workspace]>*{min-width:0}
#model-view{width:100%;height:clamp(240px,48vh,480px);min-height:240px;min-width:0;overflow:hidden;
  border-radius:var(--ui-radius,8px);outline:1px solid var(--ui-border);outline-offset:-1px}
@media(max-width:600px){#model-view{height:clamp(240px,36vh,360px)}}
[data-model-workspace]>[data-ui-design-region=source]{margin:0}
#model-interaction-title{margin-block:var(--ui-space) 0}
#model-view[data-state]{display:grid;place-items:center;box-sizing:border-box;padding:16px;text-align:center;border:1px dashed var(--ui-border,#8888);border-radius:8px}
#model-status{text-wrap:balance}
/* Keep two lines of workspace feedback above the held floor pad. A refused move may wrap while the finger is still down. */
#model-view+#model-status{margin:.5rem 0 0;min-height:3.2em}
#model-format:empty{display:none}
#model-view:not([data-state]){touch-action:none}
#model-view[data-leaving]{opacity:.6}
[data-ui-design-region=preview]:has(.ui-model-air-dot){position:relative}
#model-air-tune{flex:1 1 100%;min-width:0}
#model-air-tune label{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem;min-height:44px}
#model-air-tune :is(input,select){flex:1 1 10rem;min-width:0;max-width:20rem}
#model-air[data-on]{top:72px;bottom:136px}
.ui-model-air-dot{position:absolute;width:24px;height:24px;margin:-12px 0 0 -12px;box-sizing:border-box;border:4px solid var(--ui-accent,#c2410c);border-radius:50%;pointer-events:none;z-index:2}
.ui-model-air-dot[data-holding]{background:var(--ui-accent,#c2410c);scale:.7}
.ui-model-air-dot[data-pinch]{border-style:dotted}
.ui-model-air-dot[data-pinch]::after{content:"🧂";position:absolute;inset:-4px;display:grid;place-items:center;font-size:16px}
.ui-model-air-dot[hidden]{display:none}
#model-source{width:100%;box-sizing:border-box;field-sizing:fixed;resize:vertical;font-family:var(--ui-font-mono)}
#model-editor-title{font-size:1.1rem;margin:0 0 .5rem}
/* Observation desk: the existing input, toolbar and status form one card.
   Both live regions retain their native nodes and DOM order. */
[data-ui-design-scope=model-studio][data-ui-design=inspection] [data-ui-design-region=source]{
  display:grid;align-content:start;gap:var(--ui-model-gap);min-width:0;box-sizing:border-box;
  padding:.75rem;border:1px solid var(--ui-border);border-radius:var(--ui-radius,8px)}
[data-ui-design-scope=model-studio][data-ui-design=inspection] [data-ui-design-region=source] .ui-studio-row{
  display:flex;flex-wrap:wrap;gap:.5rem;min-width:0;padding:.5rem;
  border:1px solid var(--ui-border);border-radius:var(--ui-radius,8px)}
[data-ui-design-scope=model-studio][data-ui-design=inspection] [data-ui-design-region=source] .ui-button{
  min-width:0;min-height:44px;max-width:100%;white-space:normal;overflow-wrap:anywhere}
[data-ui-design-scope=model-studio][data-ui-design=inspection] #model-status{margin:0;overflow-wrap:anywhere}
@media(min-width:901px){
  [data-ui-design-scope=model-studio][data-ui-design=inspection] [data-model-workspace]{
    grid-template-columns:minmax(0,1fr) minmax(0,var(--ui-model-source));align-items:start}
  [data-ui-design-scope=model-studio][data-ui-design=inspection] #model-view{height:clamp(280px,55vh,520px)}
}
.ui-model-ar-bar{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem;margin-top:.5rem;min-width:0}
.ui-model-ar-bar label{display:inline-flex;align-items:center;gap:.35rem;min-width:0;max-width:100%}
.ui-model-ar-bar .ui-input{width:auto;min-width:4.5rem}
.ui-model-ar-bar small{flex:1 1 100%;color:var(--ui-muted,inherit)}
.ui-model-ar-bar a[hidden]{display:none}
.ui-model-check{cursor:pointer}
#model-metrics{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:.25rem .75rem;margin:.5rem 0 0;padding:.5rem .75rem;border:1px solid var(--ui-border,#8888);border-radius:var(--ui-radius,8px);font-size:.9em}
#model-metrics[hidden]{display:none}
#model-metrics dt{color:var(--ui-muted,inherit);font-weight:600}
#model-metrics dd{margin:0;overflow-wrap:anywhere}
"""
# 🧊 The one child the AR viewer's link may have is a picture: a cube.
ROOM_ICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" stroke="#fff" stroke-linejoin="round"><path fill="#8cb8c8" d="M20 4 34 12 20 20 6 12z"/>'
             '<path fill="#3b82a0" d="M6 12 20 20V36L6 28z"/><path fill="#285d73" d="M34 12 20 20V36l14-8z"/></svg>')
# The validation is just the accepted subset of mesh3d input; geometry/rendering
# (including orbit controls, lighting, projection, export) belongs to Plotly.
VALIDATE = r"""
const format = text => /^[{[]/.test(text.trimStart()) ? "json" : "toon";
async function mesh(text) {
  if (new TextEncoder().encode(text).length > limit) throw Error(words.too_large);
  let data;
  if (format(text) === "json") {
    try { data = JSON.parse(text); } catch { throw Error(words.invalid); }
  } else {
    const decoded = await decodeToon(text);
    if (decoded === null) throw Error(words.invalid);
    data = decoded;
  }
  if (!data || typeof data !== "object" || Object.keys(data).length !== keys.length ||
      !keys.every(key => Object.hasOwn(data, key)) || data.type !== "mesh3d") throw Error(words.invalid);
  const axes = ["x", "y", "z"], faces = ["i", "j", "k"];
  if (!axes.every(key => Array.isArray(data[key]) && data[key].length === data.x.length &&
      data[key].every(Number.isFinite)) || data.x.length < 3 || data.x.length > 1000 ||
      !faces.every(key => Array.isArray(data[key]) && data[key].length === data.i.length &&
        data[key].every(n => Number.isInteger(n) && n >= 0 && n < data.x.length)) ||
      !data.i.length || data.i.length > 2000 || data.i.some((n, p) =>
        new Set([n, data.j[p], data.k[p]]).size !== 3)) throw Error(words.invalid);
  return data;
}
"""
SCRIPT = r"""
import {downloadText, bindDrafts} from "./vendor/pswb/js/records.js";
import {bindDial, dialAngle} from "./vendor/pswb/js/dial.js";
import {bindHand, trackedHand, shakeMotion} from "./vendor/pswb/js/hand.js";
import {Sfx} from "./vendor/pswb/js/sfx.js";
import {handCamera, markerCamera, localHandDetector} from "./vendor/pswb/js/marker-camera.js";
import {voiceSession} from "./vendor/pswb/js/voice.js";
import {keeper} from "./vendor/pswb/js/ui.js";
const home = document.getElementById("model-source").closest("main") ?? document;   // ♻️ the view's own nodes, in the page or held out of it while another view shows
const $ = id => home.querySelector("#model-" + id);
const source = $("source"), view = $("view"), status = $("status"), save = $("save");
// The deferred view and its shared draft binder may arrive in either order.
// Restore the source before interpreting it, using the same once-bound provider.
const [keptSource] = keeper("pswb-drafts:" + source.dataset.uiDraft);
bindDrafts(home);
const words = input.words, picker = $("case");
const currentSample = () => Object.keys(input.samples).find(key => input.samples[key] === source.value) ?? "";
const syncSample = () => { picker.value = currentSample(); };
// 🗨️ One status line, beside what was just touched: under the solid for a hand or a word, under the editor for its own buttons.
const say = key => {
  // Seasoning and a pouch's zipper are workspace actions too: keep their feedback at the solid while the hand holds an object.
  const by = /^(ws_|cmd_|rotary_|room_|cook_|zip_)/.test(key) ? view : home.querySelector("[data-ui-design-region=source] .ui-model-ar-bar");
  if (!inRoom && by.nextElementSibling !== status) by.after(status);
  status.textContent = words[key];
};
let inRoom = null;   // 🕶️ while the workspace stands in a real room: {look, spin}
const limit = 256 * 1024;
const formatLabel = $("format");
// 📜 Ironmate's TOON reader and writer, in the screen's own Python room (ui-toon), which starts on the first TOON read or 💾.
const askToon = (op, input) => new Promise((resolve, reject) => {
  if (document.dispatchEvent(new CustomEvent("ui-toon", {cancelable: true, detail: {op, input, resolve, reject}}))) reject(Error("no TOON host"));
});
async function decodeToon(text) {
  try { return await askToon("parse", text); }
  catch (error) {   // 🔎 a room that can still write could not read this text (null); one that did not start is said, with the reason
    return askToon("dump", {}).then(() => null, () => {
      throw Error(`${words.toon_unavailable} ⚠️ ${String(error?.message ?? error).trim().split("\n").at(-1)}`); });
  }
}
const keys = ["type", "x", "y", "z", "i", "j", "k"];
""" + VALIDATE + r"""
""" + WORKSPACE_JS + r"""
let saved, workspace, plotly, webgl, revision = 0, syncingDials = false, resetWorkspaceOnRender = false, drawn, held = null, loose = null, gliding = null, here = false, roomUnit = null;
const [keptWorkspace, keepWorkspace] = keeper("pswb-drafts:myon-portable-model-desk");   // ♻️ the workspace as this browser last had it
const [keptDial, keepDial] = keeper("pswb-drafts:myon-portable-model-dial");   // ☎️ plain-solid rotary dial value across reload
const unit = $("unit"), ground = $("ground"), inspectBtn = $("inspect");
const saveGlb = $("save-glb"), saveStl = $("save-stl"), saveWs = $("save-workspace"), metrics = $("metrics");
const stage = $("stage"), stageObjects = $("stage-objects"), stowedTray = $("stowed");
const poseOut = $("pose-summary"), addObjBtn = $("add-obj"), stowBtn = $("stow");
const recallBtn = $("recall"), undoBtn = $("undo"), redoBtn = $("redo"), resetBtn = $("reset-pose");
const hereBtn = $("here"), gridBtn = $("grid");
const undo2Btn = $("undo-2"), redo2Btn = $("redo-2"), holdBtn = $("hold"), restoreBtn = $("restore");
let workspaceCheckpoint = null;
const historyBlocked = () => !workspace || !!(held || gliding) || $("apply").disabled || !home.isConnected || !!home.closest("[hidden],[inert],[aria-hidden=true]") || document.hidden;
function refreshHistoryButtons() {
  const blocked = historyBlocked();
  const undo = workspace?.history.length ?? 0, redo = workspace?.future?.length ?? 0;
  // The common header observes disabled changes. During a live hand move only write actual transitions,
  // not six identical attributes on every freshly painted view.
  for (const [button, disabled] of [[undoBtn, blocked || undo < 1], [undo2Btn, blocked || undo < 2],
    [redoBtn, blocked || redo < 1], [redo2Btn, blocked || redo < 2], [holdBtn, blocked], [restoreBtn, blocked || !workspaceCheckpoint]]) {
    if (button.disabled !== disabled) button.disabled = disabled;
  }
  // The immersive AR overlay cannot show the top-level chrome. Lend its own controls back while inside it.
  for (const [button, key] of [[undoBtn, "undo"], [undo2Btn, "undo-2"], [redoBtn, "redo"], [redo2Btn, "redo-2"], [holdBtn, "hold"], [restoreBtn, "restore"]]) {
    // Keep the original immersive spatial view unobstructed: only its pre-existing local undo/redo travel.
    // The other four are available again from the common header on exit.
    const advanced = !["undo", "redo"].includes(key);
    const hidden = !!inRoom && advanced;
    if (button.hidden !== hidden) button.hidden = hidden;
    if (inRoom) button.removeAttribute("data-chrome-history");
    else if (button.dataset.chromeHistory !== key) button.dataset.chromeHistory = key;
  }
}
const yawInput = $("yaw"), yawOut = $("yaw-out"), scaleInput = $("scale"), scaleOut = $("scale-out");
const cmdForm = $("cmd-form"), cmdInput = $("cmd"), rotaryPanel = $("rotary-panel");
const rotaryApply = $("rotary-apply"), dials = [...rotaryPanel.querySelectorAll("[data-dial]")];
const askMesh = (op, input) => new Promise((resolve, reject) => {
  if (home.dispatchEvent(new CustomEvent("ui-toon", {bubbles: true, cancelable: true, detail: {op, input, resolve, reject}}))) reject(Error("no mesh host"));
});
const fmtNum = (value, digits = 3) => {
  const text = Number(value).toFixed(digits);
  return text.includes(".") ? text.replace(/\.?0+$/, "") : text;
};
const sayMeshError = error => {
  status.textContent = `${words.python_unavailable} ⚠️ ${String(error?.message ?? error).trim().split("\n").at(-1)}`;
};
function clearMetrics() {
  metrics.replaceChildren();
  metrics.hidden = true;
}
function showMetrics(info) {
  const rows = [
    [words.metric_size, `${info.bounds.size.map(v => fmtNum(v)).join(" × ")} ${info.unit}`],
    [words.metric_ar_size, `${info.size_m.map(v => fmtNum(v, 4)).join(" × ")} m`],
    [words.metric_area, `${fmtNum(info.surface_area)} ${info.unit}²`],
    [words.metric_volume, fmtNum(info.volume_cm3)],
    [words.metric_printable, info.printable_watertight ? words.state_ok : words.state_open],
    [words.metric_ar, info.ar_ready ? words.state_ok : words.state_not_ready],
  ];
  const nodes = [];
  for (const [label, value] of rows) {
    const dt = document.createElement("dt");
    dt.textContent = label;
    const dd = document.createElement("dd");
    dd.textContent = value;
    nodes.push(dt, dd);
  }
  metrics.replaceChildren(...nodes);
  metrics.hidden = false;
}
// 🧊 Plotly's mesh3d needs WebGL; without it Plotly writes its own notice in the frame and does not throw, so ask the browser once.
const hasWebgl = () => webgl ??= (() => { const gl = document.createElement("canvas").getContext("webgl");
  gl?.getExtension("WEBGL_lose_context")?.loseContext(); return Boolean(gl); })();
const isValidMeshObj = data => Boolean(
  data && typeof data === "object" && Object.keys(data).length === keys.length &&
  keys.every(key => Object.hasOwn(data, key)) && data.type === "mesh3d" &&
  ["x", "y", "z"].every(key => Array.isArray(data[key]) && data[key].length === data.x.length && data[key].every(Number.isFinite)) &&
  data.x.length >= 3 && data.x.length <= 1000 &&
  ["i", "j", "k"].every(key => Array.isArray(data[key]) && data[key].length === data.i.length &&
    data[key].every(n => Number.isInteger(n) && n >= 0 && n < data.x.length)) &&
  data.i.length > 0 && data.i.length <= 2000 &&
  data.i.every((n, p) => new Set([n, data.j[p], data.k[p]]).size === 3)
);
const titleOf = obj => obj.meal ?? obj.label;   // 🍽️ a plate goes by what is on it
const selectedObj = () => workspace ? workspace.objects.find(o => o.id === workspace.selected) ?? workspace.objects[0] : undefined;
const currentExportMesh = () => {
  const obj = selectedObj();
  return obj ? applyPoseToMesh(obj.shape, obj.pose) : saved;
};
const sayWsMessage = key => {
  const map = {
    copied: "ws_copied", tool_added: "ws_tool_added", entered: "ws_entered", moved: "ws_moved", rotated: "ws_rotated", scaled: "ws_scaled",
    stowed: "ws_stowed", recalled: "ws_recalled", recalled_all: "ws_recalled_all",
    aligned: "ws_aligned", reset: "ws_reset_done", undone: "ws_undone",
    redone: "ws_redone", restored: "ws_restored", selected: "ws_selected", shape_updated: "ws_shape_updated",
    no_undo: "ws_err_no_undo", no_redo: "ws_err_no_redo", none_stowed: "ws_err_none_stowed",
    already_stowed: "ws_err_already_stowed", too_many_objects: "ws_err_too_many", room_space: "ws_err_room_space",
    none_active: "ws_err_none_active", furnished: "ws_furnished", back: "ws_back", carried: "ws_carried", here: "ws_err_here", no_place: "ws_err_no_bench", carry_not: "ws_err_carry", on_top: "ws_on_top", no_perch: "ws_err_perch", served: "cook_served", serve_none: "cook_serve_none", no_plate: "cook_no_plate", bite: "eat_bite", eaten: "eat_done", eat_none: "eat_none", swapped: "ws_swapped", swap_two: "ws_err_swap", salted: "cook_salted", tossed: "cook_tossed", beating: "cook_beating", beaten: "cook_beaten", cracked: "cook_cracked", put_in: "cook_put", oil_0: "cook_oil_0", oil_1: "cook_oil_1", oil_2: "cook_oil_2", oil_3: "cook_oil_3", flame_1: "cook_flame_1", flame_2: "cook_flame_2", flame_3: "cook_flame_3", zip_closed: "zip_closed", zip_open: "zip_opened", zip_part: "zip_part",
    no_pan: "ws_err_no_pan", salt_none: "cook_salt_none", salt_full: "cook_salt_full", oil_full: "cook_oil_full", oil_none: "cook_oil_none", toss_none: "cook_toss_none", beat_done: "cook_beat_done", beat_none: "cook_beat_none", put_which: "cook_put_which", put_done: "cook_put_done", no_bowl: "ws_err_no_bowl", no_pouch: "ws_err_no_pouch", zip_shut: "zip_shut", grid_on: "ws_grid_on", grid_off: "ws_grid_off",
  };
  if (map[key]) say(map[key]);
};
function clearSave() {
  saved = undefined;
  save.hidden = inspectBtn.hidden = saveGlb.hidden = saveStl.hidden = saveWs.hidden = true;
  clearMetrics();
}
function prepareSave(data) {
  saved = data;
  save.hidden = inspectBtn.hidden = saveGlb.hidden = saveStl.hidden = saveWs.hidden = false;
}
function syncSourceFromSelected() {
  const obj = selectedObj();
  if (!obj) return;
  const text = JSON.stringify(obj.shape, null, 2);
  prepareSave(obj.shape);
  drawn = source.value = text;
  source.dispatchEvent(new Event("input", {bubbles: true}));   // the kept draft follows what is shown
  formatLabel.textContent = "JSON";
}
// ☎️ The selected tool's own dial, showing what the tool holds; a plain solid gets the digits, for its angle.
let dialled;
function showDial(sel) {
  const symbols = sel.dial ?? dials[0].dataset.dial, initial = dialled === undefined, changed = dialled !== sel.id;
  dialled = sel.id;
  if (!sel.dial && changed && !initial) keepDial("");
  const savedDial = !sel.dial && initial ? (keptDial() ?? "") : "";
  rotaryApply.hidden = Boolean(sel.dial);
  if (changed && sel.dial) rotaryPanel.open = true;
  for (const panel of dials) {
    const field = panel.querySelector("[data-rotary-value]");
    const value = sel.dial ? sel.value : (initial && /^\d+$/.test(savedDial) ? savedDial : (changed ? "" : field.value));
    panel.hidden = panel.dataset.dial !== symbols;
    if (!panel.hidden && field.value !== value) { field.value = value; field.dispatchEvent(new Event("input", {bubbles: true})); }
  }
}
const SVG_NS = "http://www.w3.org/2000/svg";
// 👻 Where the object in hand was, whoever holds it (a finger, a mouse, a hand, the room, the wheel or the floor pad); nothing until it has changed.
function past() {
  const from = held?.base ? held : loose, now = from && workspace?.objects.find(o => o.id === from.id);
  const pose = now && from.base.objects.find(o => o.id === from.id).pose;
  return pose && !now.stowed && JSON.stringify(pose) !== JSON.stringify(now.pose) ? dressed({...now, pose}) : null;
}
const zoom = () => WORKSPACE_FLOOR_HALF / floorHalf(workspace);   // the pad's floor is always as wide as the pad shows it
function outline(obj) {   // seen from above
  const {hull, center} = meshFootprint2d(obj.shape, obj.pose), line = hull.length && document.createElementNS(SVG_NS, hull.length >= 3 ? "polygon" : "polyline");
  line && line.setAttribute("points", hull.map(([x, y]) => `${roundNum(x * zoom(), 3)},${roundNum(-y * zoom(), 3)}`).join(" "));
  return [line, center.map(n => n * zoom())];
}
const trimLine = ({shape, paint, opacity}) => {   // ✨ what is to be seen on a thing
  const [line] = outline({shape, pose: defaultPose()});
  line.setAttribute("class", "ui-model-trim"); line.style.fill = paint; line.style.stroke = "none"; line.style.opacity = opacity;
  return line;
};
function paintStage() {
  if (!workspace || !stageObjects) return;
  leaveRoom();
  refreshBellRing();
  const active = workspace.objects.filter(o => !o.stowed).map(dressed);
  const stowed = workspace.objects.filter(o => o.stowed);
  const groups = [], trims = trimmings(workspace).filter(one => one.flat), was = past(), trace = was && outline(was)[0];
  if (trace) { trace.setAttribute("class", "ui-model-was"); groups.push(trace); }
  for (const obj of active) {
    const [line, center] = outline(obj);
    const g = document.createElementNS(SVG_NS, "g");
    g.setAttribute("class", "ui-model-obj");
    g.setAttribute("data-model-obj", obj.id);
    g.setAttribute("data-selected", obj.id === workspace.selected ? "true" : "false");
    g.setAttribute("role", "button");
    g.setAttribute("tabindex", "0");
    g.setAttribute("aria-label", titleOf(obj));
    if (line) { if (obj.paint && obj.id !== workspace.selected) line.style.stroke = cookedPaint(obj); g.appendChild(line); }
    const label = document.createElementNS(SVG_NS, "text");
    label.setAttribute("x", String(roundNum(center[0], 3)));
    label.setAttribute("y", String(roundNum(-center[1], 3)));
    label.textContent = /^\p{Extended_Pictographic}/u.test(titleOf(obj)) ? titleOf(obj).split(" ")[0] : obj.id.replace("obj-", "#");   // 🛋️ its own sign where it has one
    g.appendChild(label);
    groups.push(g, ...trims.filter(({of}) => of === obj.id).map(trimLine));
  }
  stageObjects.replaceChildren(...groups);
  stowedTray.hidden = stowed.length === 0;
  if (stowed.length) {
    const title = document.createElement("span");
    title.textContent = words.ws_stowed_label + ":";
    const pills = stowed.map(obj => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ui-button";
      btn.textContent = `🧲 ${obj.label}`;
      btn.addEventListener("click", () => runOp({type: "recall", id: obj.id}));
      return btn;
    });
    stowedTray.replaceChildren(title, ...pills);
  } else {
    stowedTray.replaceChildren();
  }
  recallBtn.disabled = stowed.length === 0;
  refreshHistoryButtons();
  gridBtn.setAttribute("aria-pressed", String(Boolean(workspace.grid)));
  showKitchen(); showGym(); showFlow();
  if ((workspace.room?.unit ?? null) !== roomUnit) { roomUnit = workspace.room?.unit ?? null; unit.value = roomUnit ?? "mm"; }   // 📏 a room is in metres, for its size in AR
  if (!held && !gliding) keepWorkspace(JSON.stringify(serializeWorkspace(workspace)));
  const sel = selectedObj();
  if (sel) {
    const [px, py, pz] = sel.pose.position;
    const [, , rz] = sel.pose.rotation;
    stowBtn.disabled = sel.stowed;
    showDial(sel);
    poseOut.textContent = `${titleOf(sel)}${sel.meal ? ` ${"🟠".repeat(sel.left)}` : ""}${sel.value ? `「${sel.value}」` : ""} · (${roundNum(px, 2)}, ${roundNum(py, 2)}, ${roundNum(pz, 2)}) · ${roundNum(rz, 1)}° · ${roundNum(sel.pose.scale, 2)}×${sel.stowed ? " [退避中]" : ""}`;
    syncingDials = true;
    yawInput.value = String(rz);
    yawInput.closest("[data-ui-dial]")?.style.setProperty("--ui-dial-angle", dialAngle(rz, -180, 180) + "deg");
    yawOut.textContent = `${roundNum(rz, 1)}°`;
    scaleInput.value = String(sel.pose.scale);
    scaleInput.closest("[data-ui-dial]")?.style.setProperty("--ui-dial-angle", dialAngle(sel.pose.scale, 0.25, 3) + "deg");
    scaleOut.textContent = `${roundNum(sel.pose.scale, 2)}×`;
    syncingDials = false;
  }
}
// 🎨 One drawing at a time, always of the newest state; ``space`` stays the same while an object is held.
let painting = null, wanted = null;
function drawWorkspace3d(startedAt = revision, space) {
  wanted = [startedAt, space];
  return painting ??= (async () => {
    try {
      let outcome;
      while (wanted) { const next = wanted; wanted = null; outcome = await drawOnce(...next); }
      return outcome;
    } finally { painting = wanted = null; }
  })();
}
const lens = () => view._fullLayout?.scene?._scene;
const paintOf = obj => obj.id === workspace.selected && !obj.heat && !obj.beat ? "#3b82a0" : cookedPaint(obj) ?? "#6b7280";   // food shows how far it is
let eye;
async function drawOnce(startedAt, space) {
  if (!workspace) return "unavailable";
  if (inRoom) return "room";   // it draws itself there
  const active = workspace.objects.filter(o => !o.stowed);
  eye = lens()?.getCamera() ?? eye;   // a finger's turn of the view is not in Plotly's layout: hand it over as it is
  if (!active.length) {
    try { plotly?.purge(view); } catch {}
    view.dataset.state = "stowed";
    view.textContent = words.ws_all_stowed;
    view.setAttribute("aria-label", words.ws_all_stowed);
    return "stowed";
  }
  if (!hasWebgl()) {
    view.dataset.state = "unavailable";
    view.textContent = words.webgl_unavailable;
    view.setAttribute("aria-label", words.webgl_unavailable);
    throw Error("webgl_unavailable");
  }
  try {
    plotly ??= await load();
  } catch {
    view.dataset.state = "unavailable";
    view.textContent = words.plotly_unavailable;
    view.setAttribute("aria-label", words.plotly_unavailable);
    throw Error("plotly_unavailable");
  }
  if (revision !== startedAt) return "stale";
  if (view.dataset.state) {
    view.replaceChildren();
    delete view.dataset.state;
    view.setAttribute("aria-label", words.preview);
  }
  const traces = active.map(seenAs).map(obj => ({
    ...applyPoseToMesh(obj.shape, obj.pose),
    name: obj.label,
    color: paintOf(obj),
    flatshading: true,
  }));
  for (const {shape, paint, opacity, name} of trimmings(seenNow())) traces.push({...shape, name, color: paint, opacity, flatshading: true, hoverinfo: "skip"});
  const {mid, side, low, high} = space ?? viewRoom(workspace), half = side * .45, axis = range => ({range, showspikes: false});
  const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]];   // 🟩 the edge of the floor: beyond it a held object is put away
  traces.push({type: "scatter3d", mode: "lines", x: corners.map(([a]) => mid[0] + a * half), y: corners.map(([, b]) => mid[1] + b * half), z: corners.map(() => low),
    line: {color: "#888888", width: 4}, hoverinfo: "skip", showlegend: false});
  const was = past();
  if (was) traces.push({...applyPoseToMesh(was.shape, was.pose), name: "👻", color: paintOf(was), opacity: .25, flatshading: true, hoverinfo: "skip"});
  await plotly.renderFigure(view, {
    data: traces,
    layout: {autosize: true, margin: {l: 0, r: 0, b: 0, t: 0}, showlegend: false, uirevision: "model-studio", scene: {aspectmode: "data",
      xaxis: axis([mid[0] - side / 2, mid[0] + side / 2]), yaxis: axis([mid[1] - side / 2, mid[1] + side / 2]), zaxis: axis([low, high]), camera: eye ?? {eye: {x: .3, y: -1.5, z: .9}}}},
    config: {responsive: true, displaylogo: false},
  }, {inheritTheme: true});
  for (const tagged of view.querySelectorAll(".gl-container > [id]")) tagged.removeAttribute("id");   // 🆔 Plotly's id="scene", as 🪄 does
  return "rendered";
}
function runOp(op, {syncSource = false, recordHistory = true} = {}) {
  if (!workspace) return;
  settle();
  return commitWorkspaceResult(applyWorkspaceOp(workspace, op, {recordHistory}), op, syncSource);
}
function commitWorkspaceResult(result, op, syncSource = false) {
  if (!result.ok) {
    sayWsMessage(result.errorKey);
    return result;
  }
  workspace = result.state;
  clearMetrics();
  if (syncSource || op.type === "select" || op.type === "undo" || op.type === "redo" || op.type === "add_copy" || op.type === "recall" || op.type === "recall_all") {
    syncSourceFromSelected();
  }
  paintStage();
  const startedAt = revision;
  drawWorkspace3d(startedAt).catch(() => {});
  sayWsMessage(result.messageKey);
  return result;
}
unit.addEventListener("change", clearMetrics);
inspectBtn.addEventListener("click", async () => {
  const data = currentExportMesh();
  if (!data || inspectBtn.disabled) return;
  const token = saved;
  inspectBtn.disabled = true;
  say("inspecting");
  try {
    const info = await askMesh("mesh-inspect", {mesh: data, unit: unit.value});
    if (saved !== token) return;
    showMetrics(info);
    say("inspected");
  } catch (error) {
    if (saved === token) sayMeshError(error);
  } finally {
    inspectBtn.disabled = false;
  }
});
async function exportMesh(fmt, button, doneKey) {
  const data = currentExportMesh();
  if (!data || button.disabled) return;
  const token = saved;
  button.disabled = true;
  try {
    const made = await askMesh("mesh-export", {mesh: data, format: fmt, unit: unit.value, ground: ground.checked});
    if (saved !== token) return;
    const raw = Uint8Array.from(atob(made.base64), ch => ch.charCodeAt(0));
    downloadText(made.filename, raw, made.type);
    if (made.inspection) showMetrics(made.inspection);
    say(doneKey);
  } catch (error) {
    if (saved === token) sayMeshError(error);
  } finally {
    button.disabled = false;
  }
}
// 🕶️ The objects on the floor, as they stand, go to the AR viewer of iPhone and iPad as one file. That viewer is the system's: this page opens no camera and sees no
// room. What is moved there stays there; the workspace is not changed. Where the browser itself has AR (enterRoom), the workspace is held there. Any other device keeps the file.
const room = $("room"), roomSize = $("room-size"), roomLink = $("room-link"), roomMask = $("room-mask"), quickLook = document.createElement("a").relList?.supports?.("ar") === true;
let roomMasked = true, roomEpoch = 0, roomSession = null, roomEnding = false;
const roomActive = () => home.isConnected && !home.closest("[hidden]");
function paintRoomMask() {
  const label = words[roomMasked ? "room_mask_on" : "room_mask_off"];
  roomMask.setAttribute("aria-pressed", String(roomMasked));
  roomMask.setAttribute("aria-label", label); roomMask.title = label;
  roomMask.textContent = roomMask.closest("#model-room-over") ? words[roomMasked ? "room_mask_on_short" : "room_mask_off_short"] : label;
}
function setRoomMask(on) {
  roomMasked = on; if (on) roomEpoch++;
  paintRoomMask();
}
// An immersive session may show the real room before this page can render. The
// virtual room is the masked mode; never promise a camera mask inside an OS viewer.
function stopSystemRoom() {
  setRoomMask(true);
  const session = roomSession;
  if (session && !roomEnding) {
    roomEnding = true;
    session.end().catch(() => { if (roomSession === session) { roomEnding = false; setRoomMask(false); if (roomActive()) say("room_mask_failed"); } });
  }
}
roomMask.hidden = !quickLook; setRoomMask(true);
roomMask.addEventListener("click", event => {
  if (!event.isTrusted || roomEnding) return;
  if (roomMasked) setRoomMask(false); else stopSystemRoom();
});
roomLink.addEventListener("click", event => {
  if (roomMasked) { event.preventDefault(); say("room_mask_blocked"); return; }
  // The URL still belongs to Quick Look until it has consumed it; only reset consent.
  setRoomMask(true);
});
room.textContent = words[quickLook ? "room_place" : "room_save"];
$("room-note").textContent = words[quickLook ? "room_note_place" : "room_note_save"];
const leaveRoom = () => { roomLink.hidden = true; if (roomLink.href) URL.revokeObjectURL(roomLink.href); roomLink.removeAttribute("href"); };
room.addEventListener("click", async event => {
  const shown = workspace?.objects.filter(obj => !obj.stowed) ?? [];
  if (!shown.length) { setRoomMask(true); return say("ws_err_none_active"); }
  if ((quickLook || hasRoom) && (roomMasked || !event.isTrusted)) return say("room_mask_blocked");
  if (roomSession || roomEnding) return;
  if (hasRoom) return enterRoom(shown);
  const mine = roomEpoch;
  const light = hex => [1, 3, 5].map(at => (parseInt(hex.slice(at, at + 2), 16) / 255) ** 2.2);   // a surface's colour is linear there
  leaveRoom(); room.disabled = true; say("room_making");
  try {
    const made = await askMesh("mesh-export", {mesh: shown.map(dressed).map(obj => ({mesh: applyPoseToMesh(obj.shape, obj.pose), color_rgba: [...light(paintOf(obj)), 1]}))
      .concat(trimmings(workspace).map(({shape, paint, opacity}) => ({mesh: shape, color_rgba: [...light(paint), opacity]}))),   // ✨ and the oil, the salt, the zip and the meal
      format: "usdz", unit: unit.value, ground: true, name: "workspace", fit: Number(roomSize.value) || null});
    const raw = Uint8Array.from(atob(made.base64), ch => ch.charCodeAt(0));
    if (!quickLook) { downloadText(made.filename, raw, made.type); return say("room_saved"); }
    if (roomMasked || mine !== roomEpoch || !roomActive()) return say("room_mask_blocked");
    roomLink.href = URL.createObjectURL(new Blob([raw], {type: made.type})); roomLink.download = made.filename; roomLink.hidden = false;
    say("room_ready"); roomLink.click();
  } catch (error) { setRoomMask(true); sayMeshError(error); }
  finally { room.disabled = false; }
});
for (const from of [roomSize, unit]) from.addEventListener("change", leaveRoom);
let hasRoom = false;
if (!quickLook) navigator.xr?.isSessionSupported?.("immersive-ar").then(yes => {
  hasRoom = yes;
  if (yes) { room.textContent = words.room_place; $("room-note").textContent = words.room_note_live; roomMask.hidden = false; }
}, () => {});
for (const name of ["ui-view-loading", "ui-chrome-view"]) document.addEventListener(name, event => {
  if ((event.detail?.name && event.detail.name !== "model-studio") || !roomActive()) stopSystemRoom();
});
window.addEventListener("pagehide", stopSystemRoom);
// 🕶️ The browser's own AR: the system shows the room and keeps its picture to itself; the page gets where the viewer is, surfaces and rays. A ray is a hand like any other:
// it holds the same objects through the same hand, so undo, words, voice and what is kept are the page's own.
async function enterRoom(shown) {
  const over = $("room-over"), again = $("room-again"), leave = $("room-leave"), fingers = new Set(), lent = [];
  room.disabled = true; say("room_making");
  const mine = roomEpoch;
  let session, renderer, frame = null, spot = null, aim, eyes, drawnState, drawnSpace, ahead = null;
  const close = () => {
    if (roomSession !== session) return;
    roomSession = null; roomEnding = false; setRoomMask(true);
    if (!inRoom) return;
    boundHand.hand.cancel(); settle(); inRoom = null;
    refreshBellRing();
    refreshHistoryButtons();
    for (const back of lent) back();
    paintRoomMask();
    over.hidden = true; again.onclick = leave.onclick = over.onbeforexrselect = null;
    renderer?.setAnimationLoop(null); renderer?.dispose();
    drawWorkspace3d(revision).catch(() => {}); say("room_left");
  };
  try {
    session = await navigator.xr.requestSession("immersive-ar", {optionalFeatures: ["hit-test", "dom-overlay"], domOverlay: {root: over}});
    roomSession = session; session.addEventListener("end", close);
    if (roomMasked || mine !== roomEpoch || !roomActive()) { stopSystemRoom(); return; }
    inRoom = {look: null, right: () => [1, 0], refit: () => {}};
    refreshBellRing();
    refreshHistoryButtons();
    const maskMark = document.createComment(""); roomMask.before(maskMark);
    again.parentElement.append(roomMask); lent.push(() => maskMark.replaceWith(roomMask)); paintRoomMask();
    for (const node of [status, voiceBar, $("actions"), $("places"), $("flow"), kitchen, gym]) { const mark = document.createComment(""); node.before(mark); over.append(node); lent.push(() => mark.replaceWith(node)); }   // the page's own words, voice and buttons come along
    over.hidden = false;
    over.onbeforexrselect = event => { if (event.target !== over) event.preventDefault(); };   // a press on a button is not a hand in the room
    leave.onclick = stopSystemRoom;
    again.onclick = () => { boundHand.hand.cancel(); fingers.clear(); frame = null; say("room_aim"); };
    const three = await import("./vendor/three.mjs");
    renderer = new three.WebGLRenderer({alpha: true, antialias: true});
    renderer.xr.enabled = true; renderer.xr.setReferenceSpaceType("local");
    await renderer.xr.setSession(session);
    if (!inRoom) return;   // already left
    const space = renderer.xr.getReferenceSpace(), scene = new three.Scene(), camera = new three.PerspectiveCamera(), desk = new three.Group(), sun = new three.DirectionalLight("#ffffff", 2);
    const ring = new three.Mesh(new three.RingGeometry(.064, .08, 32).rotateX(-Math.PI / 2), new three.MeshBasicMaterial({color: "#ffffff", side: three.DoubleSide}));
    sun.position.set(1, 3, 2); desk.matrixAutoUpdate = false; scene.add(new three.HemisphereLight("#ffffff", "#888888", 2), sun, desk, ring);
    const probe = await session.requestReferenceSpace("viewer").then(from => session.requestHitTestSource({space: from})).catch(() => null);   // without it: a step ahead, at table height
    const fitted = shown => {   // how long one unit is there
      const boxes = shown.map(obj => boxOf(applyPoseToMesh(obj.shape, obj.pose))), longest = Math.max(...[0, 1, 2].map(a => Math.max(...boxes.map(box => box[a][1])) - Math.min(...boxes.map(box => box[a][0]))));
      return Number(roomSize.value) / longest || {mm: .001, cm: .01, m: 1}[unit.value];
    };
    let metres = fitted(shown), stood = null;
    const lay = () => { frame = roomFrame(workspace, {...stood, metres}); desk.matrix.fromArray(frame.matrix); desk.matrixWorldNeedsUpdate = true; };
    inRoom.refit = () => { const there = workspace.objects.filter(obj => !obj.stowed); if (there.length) metres = fitted(there); if (frame) lay(); };   // 🚪 another place of the workspace, on the same spot of the room
    const pointed = (now, source, begin) => {   // a source's ray as a point of the hand
      const m = now.getPose(source.targetRaySpace, space)?.transform.matrix;
      if (!m) return null;
      const way = [-m[8], -m[9], -m[10]];
      if (begin) ahead = roomSight(way, eyes ? [eyes[0], eyes[1], eyes[2]] : [m[0], m[1], m[2]]);
      const point = ahead?.point(way);
      return point && {...point, from: [m[12], m[13], m[14]]};
    };
    inRoom.look = ({x, y, from = [eyes[12], eyes[13], eyes[14]]}, dx = 0, dy = 0) => frame.ray({from, way: ahead.way({x: x + dx, y: y + dy})});
    inRoom.right = () => frame && eyes ? frame.spin([eyes[0], eyes[1], eyes[2]]) : [1, 0];
    const draw = () => {
      const floor = held?.space ?? viewRoom(workspace), leaving = Boolean(held?.leaving);
      const was = past(), drawing = [floor.side, leaving, Boolean(was), (swinging || flying) && performance.now()].join();
      if (drawnState === workspace && drawnSpace === drawing) return;
      drawnState = workspace; drawnSpace = drawing;
      for (const old of desk.children.splice(0)) { old.geometry.dispose(); old.material.dispose(); }
      const solid = points => new three.BufferGeometry().setAttribute("position", new three.Float32BufferAttribute(points, 3));
      const put = ({x, y, z, i, j, k}, color, opacity, depthWrite) => desk.add(new three.Mesh(solid(x.flatMap((n, at) => [n, y[at], z[at]])).setIndex(i.flatMap((n, at) => [n, j[at], k[at]])),
        new three.MeshLambertMaterial({color, flatShading: true, side: three.DoubleSide, transparent: opacity < 1, opacity, depthWrite})));
      for (const obj of [...workspace.objects.map(seenAs), ...was ? [was] : []]) if (!obj.stowed) {
        const faint = obj === was ? .25 : leaving && obj.id === held.id ? .5 : 1;
        put(applyPoseToMesh(obj.shape, obj.pose), paintOf(obj), faint, obj !== was);
      }
      for (const {shape, paint, opacity} of trimmings(seenNow())) put(shape, paint, opacity, opacity === 1);
      const half = floor.side * .45, [mx, my] = floor.mid;
      desk.add(new three.LineLoop(solid([[-1, -1], [1, -1], [1, 1], [-1, 1]].flatMap(([a, b]) => [mx + a * half, my + b * half, floor.low])), new three.LineBasicMaterial({color: "#cccccc"})));
    };
    session.addEventListener("selectstart", ({frame: now, inputSource}) => {
      const point = frame && fingers.size < 2 && pointed(now, inputSource, !fingers.size);
      if (point) { fingers.add(inputSource); boundHand.hand.down(inputSource, point, performance.now()); }
    });
    session.addEventListener("selectend", ({frame: now, inputSource}) => { if (fingers.delete(inputSource)) boundHand.hand.up(inputSource, pointed(now, inputSource) ?? undefined, performance.now()); });
    session.addEventListener("select", () => {
      if (frame || !spot) return;
      stood = {at: spot, heading: Math.atan2(eyes[12] - spot[0], eyes[14] - spot[2])};
      lay(); say("room_placed");
    });
    const lost = () => { if (fingers.size) { fingers.clear(); boundHand.hand.cancel(); } };   // ✋ a hand that is no longer seen puts the object back
    session.addEventListener("inputsourceschange", ({removed}) => { if (removed.some(source => fingers.has(source))) lost(); });
    session.addEventListener("visibilitychange", () => { if (session.visibilityState !== "visible") lost(); });
    renderer.setAnimationLoop((time, now) => {
      if (!now || !inRoom) return;
      eyes = now.getViewerPose(space)?.transform.matrix ?? eyes;
      if (!frame && eyes) {
        const hit = probe && now.getHitTestResults(probe)[0]?.getPose(space)?.transform.matrix;
        spot = hit?.[5] > .8 ? [hit[12], hit[13], hit[14]] : probe ? null : [eyes[12] - eyes[8], eyes[13] - .5, eyes[14] - eyes[10]];   // only what lies flat
        if (spot) ring.position.set(...spot);
      }
      if (frame) for (const source of fingers) { const point = pointed(now, source); if (point) boundHand.hand.move(source, point, performance.now()); }
      ring.visible = !frame && Boolean(spot); desk.visible = Boolean(frame);
      if (frame) draw();
      renderer.render(scene, camera);
    });
    say("room_aim");
  } catch (error) {
    const failed = inRoom || !session;
    if (session && roomSession === session) {
      try { await session.end(); close(); } catch { roomEnding = false; setRoomMask(false); say("room_mask_failed"); return; }
    } else setRoomMask(true);
    if (failed) say("room_failed");
  } finally { room.disabled = false; }
}
saveGlb.addEventListener("click", event => {
  event.preventDefault();
  exportMesh("glb", saveGlb, "exported_glb");
});
saveStl.addEventListener("click", event => {
  event.preventDefault();
  exportMesh("stl", saveStl, "exported_stl");
});
saveWs.addEventListener("click", async event => {
  event.preventDefault();
  if (!workspace || saveWs.disabled) return;
  saveWs.disabled = true;
  try {
    const payload = serializeWorkspace(workspace);
    const text = await askToon("dump", payload).catch(() => null);
    if (text === null) say("toon_unavailable");
    downloadText(...text === null ? ["model-workspace.json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8"] : ["model-workspace.toon", text, "text/plain;charset=utf-8"]);
  } finally {
    saveWs.disabled = false;
  }
});
// 💾 The mesh is kept as a TOON original; if the room cannot start, the same mesh is kept as JSON instead.
save.addEventListener("click", async event => {
  event.preventDefault();
  const data = saved;
  if (!data || save.disabled) return;
  save.disabled = true;
  try {
    const text = await askToon("dump", data).catch(() => null);
    if (saved !== data) return;
    if (text === null) say("toon_unavailable");
    downloadText(...text === null ? ["mesh3d.json", JSON.stringify(data, null, 2) + "\n", "application/json;charset=utf-8"] : ["mesh3d.toon", text, "text/plain;charset=utf-8"]);
  } finally {
    save.disabled = false;
  }
});
addObjBtn.addEventListener("click", () => runOp({type: "add_copy"}));
// 🚪 The places: each keeps what was done there while another is shown. The button of the place that is shown furnishes it as the manuscript has it once more.
const doors = {home: $("furnish"), kitchen: $("kitchen-set"), gym: $("gym-set"), bench: $("bench")}, alongBtn = $("along");
const arrived = {kitchen: "ws_cook_ready", gym: "ws_gym_ready"};
let along = false;   // 🧺 the selected thing goes through the next door as well
function go(to, id, asked) {   // ``asked`` in words: to be there already changes nothing
  boundHand.hand.cancel(); settle();
  const before = workspace, again = placeOf(before) === to;
  const got = runOp(again && !id && !asked ? {type: "furnish", ...input.rooms[to]} : {type: "go", to, id, ...input.rooms[to]}, {syncSource: true});
  if (!got?.ok) return got;
  setAlong(false); inRoom?.refit();
  if (!id && got.messageKey === "furnished" && arrived[to]) say(arrived[to]);
  return got;
}
const setAlong = on => { along = on; alongBtn.setAttribute("aria-pressed", String(on)); };
alongBtn.addEventListener("click", () => { if (workspace) { setAlong(!along); say(along ? "ws_along_on" : "ws_along_off"); } });
for (const [to, door] of Object.entries(doors)) door.addEventListener("click", () => workspace && go(to, along ? workspace.selected : undefined));
function showFlow() {
  const here = placeOf(workspace), next = onward(workspace, input.recipes, Boolean(burning));
  for (const [to, door] of Object.entries(doors)) {
    if (to === here) door.setAttribute("aria-current", "true"); else door.removeAttribute("aria-current");
    const text = to === here && to !== "bench" ? words.ws_afresh.replace("{place}", () => words["place_" + to]) : words[{home: "ws_furnish", kitchen: "ws_cook", gym: "ws_gym", bench: "ws_bench"}[to]];
    if (door.textContent !== text) door.textContent = text;
  }
  doors.bench.hidden = here === "bench" || !workspace.away?.bench;
  const ahead = next ? "👉 " + words["next_" + next.step].replace("{food}", () => next.id ? titleOf(findObj(workspace, next.id)) : "") : words.next_none;   // always a line, so the pad below stays where it is
  nextBtn.disabled = !next || next.step === "wait";
  if (nextBtn.textContent !== ahead) { nextBtn.textContent = ahead; nextHow.textContent = next ? words["next_how_" + next.step] : ""; }
}
// 🥊 The bag: a flick at it is a blow as strong as it is fast, and ends in a swing that is only drawn. What it did is a number for this visit, kept nowhere.
const gym = $("gym"), roundBtn = $("round"), blowsOut = $("blows"), still = {angle: [0, 0], speed: [0, 0]};
let swinging = null, blows = null, lastBlow = -Infinity, side = 1, restOnReturn=false;
const activityVisible=el=>el.isConnected&&!document.hidden&&!el.closest("[hidden]");
const bagOf = state => state.objects.find(o => o.kind === "bag" && !o.stowed);
const swingNow = () => swinging ? swingAt(swinging.from, (performance.now() - swinging.begun) / 1000) : still;
const seenAs = obj => swinging && obj.kind === "bag" ? {...obj, pose: hangPose(obj.pose, swingNow().angle)} : flying?.ids.includes(obj.id) ? aloft(dressed(obj)) : dressed(obj);
const seenNow = () => ({...workspace, objects: workspace.objects.map(seenAs)});
// 🍳 Tossed food goes up out of the pan, over once, and down again. Only drawn: where it lies is settled from the start.
let flying = null;
const aloft = obj => { const part = Math.min(1, (performance.now() - flying.begun) / 450), up = flying.high * 4 * part * (1 - part), {position: [x, y, z], rotation: [a, b, c]} = obj.pose; return {...obj, pose: {...obj.pose, position: [x, y, z + up], rotation: [wrapDeg(a + 360 * part), b, c]}}; };
function hop(ids) {
  stirredAt = performance.now();   // what has just been in the air does not burn
  clearTimeout(flying?.timer); flying = null;
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  flying = {ids, begun: performance.now(), high: .12 * (findObj(workspace, panOf(workspace)?.id)?.pose.scale ?? 1)};
  const fly = () => {
    if (performance.now() - flying.begun > 450 || !activityVisible(kitchen)) flying = null; else flying.timer = setTimeout(fly, 33);
    drawWorkspace3d(revision, held?.space).catch(() => {});
  };
  fly();
}
function rest() { clearTimeout(swinging?.timer); swinging = null; if(!activityVisible(gym)){restOnReturn=true;return;} restOnReturn=false;if (workspace) drawWorkspace3d(revision).catch(() => {}); }
function hit(way, power) {
  if(!workspace||!bagOf(workspace)||!activityVisible(gym))return;
  const now = performance.now();
  if (now - lastBlow < SWING.apart) return;
  const {swing, points} = strike(swingNow(), way, power);
  if (!points) return tallyBlows(words.gym_light);
  lastBlow = now;
  if (blows) { blows.count++; blows.sum += points; blows.best = Math.max(blows.best, points); }
  clearTimeout(swinging?.timer);
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
    swinging = {from: swing, begun: now};
    const sway = () => {
      const {angle, speed} = swingNow();
      if (Math.hypot(...angle, ...speed.map(v => v / SWING.turn)) < 0.5 || !activityVisible(gym) || !bagOf(workspace)) return rest();
      drawWorkspace3d(revision, held?.space).catch(() => {});
      swinging.timer = setTimeout(sway, 33);
    };
    sway();
  }
  tallyBlows(words.gym_blow.replace("{n}", points));
}
function tallyBlows(text = "") {
  const left = blows && Math.max(0, Math.ceil((blows.end - performance.now()) / 1000));
  blowsOut.textContent = blows ? words.gym_tally.replace("{count}", blows.count).replace("{sum}", blows.sum).replace("{best}", blows.best).replace("{left}", left) : text;
}
function round30(on) {
  clearInterval(blows?.timer);
  const was = blows; blows = null;
  if (on && activityVisible(gym)) {
    blows = {count: 0, sum: 0, best: 0, end: performance.now() + 30000, timer: setInterval(() => {
      if (!activityVisible(gym)) return round30(false);
      if (performance.now() >= blows.end) return round30(false);
      tallyBlows();
    }, 250)};
    tallyBlows();
  } else if (was) blowsOut.textContent = words.gym_over.replace("{count}", was.count).replace("{sum}", was.sum).replace("{best}", was.best);
  roundBtn.setAttribute("aria-pressed", String(Boolean(blows))); roundBtn.textContent = words[blows ? "gym_stop" : "gym_round"];
}
roundBtn.addEventListener("click", () => round30(!blows));
const punch = () => { side = -side; hit([side, .6], .6); };   // 👊 the same bag without a flick
$("punch").addEventListener("click", punch);
function showGym() {
  gym.hidden = !bagOf(workspace);
  if (gym.hidden) { if(swinging||blows){round30(false);clearTimeout(swinging?.timer);swinging=null;}restOnReturn=false; }
}
// 🍳 The kitchen: a fire that is on only while it is pressed on and seen, a spoon that goes round, and the food's own colour for how far it is.
const kitchen = $("kitchen"), fireBtn = $("fire"), cookOut = $("cook"), oilBtn = $("oil"), zipBtn = $("zip"), flameInput = $("flame"), flameOut = $("flame-out"), oilInput = $("oil-level"), oilOut = $("oil-level-out"), nextBtn = $("next"), nextHow = $("next-how");
let burning = null, stirredAt = -Infinity, round = null, dish = null;
const aside = change => {   // ⏳ what time does, in the state and in the one a held object is laid over; no step of its own for ↩️
  for (const one of [held, loose]) if (one?.base) one.base = change(one.base);
  if (gliding) gliding.end = change(gliding.end);
  workspace = change(workspace);
};
function fire(on) {
  clearInterval(burning?.timer); burning = null;
  if (on && workspace && panOf(workspace) && activityVisible(kitchen)) {
    let last = performance.now();
    burning = {timer: setInterval(() => {
      if (!workspace || !panOf(workspace) || !activityVisible(kitchen)) return fire(false);
      const now = performance.now(), seconds = Math.min(1, (now - last) / 1000), before = workspace; last = now;
      aside(state => cookStep(state, seconds, now - stirredAt < 3000));
      if (workspace !== before) { paintStage(); drawWorkspace3d(revision, held?.space).catch(() => {}); }
    }, 500)};
  }
  fireBtn.setAttribute("aria-pressed", String(Boolean(burning)));
  fireBtn.textContent = words[burning ? "cook_fire_on" : "cook_fire"];
  showFlame();
  if (workspace) { showKitchen(); showFlow(); }   // 👉 whether it burns is part of what comes next
}
// 🎚️ The knob of the stove: off at its left stop, and how strong the fire is beyond it. The level is the pan's; whether it burns is this page's alone.
function showFlame() {
  const level = burning && workspace && panOf(workspace) ? findObj(workspace, panOf(workspace).id).flame ?? 2 : 0;
  turned(flameInput, level, flameOut, words["flame_" + level]);
}
function turned(knob, level, out, text) {
  if (knob.value !== String(level)) knob.value = String(level);
  knob.closest("[data-ui-dial]")?.style.setProperty("--ui-dial-angle", dialAngle(level, 0, 3) + "deg");
  knob.setAttribute("aria-valuetext", out.textContent = text);
}
function setFlame(level) {
  if (!level) { fire(false); return {ok: true}; }
  const got = runOp({type: "flame", level}, firstTurn());
  if (got?.ok) fire(true);
  return got;
}
flameInput.addEventListener("input", () => { if (workspace) setFlame(Number(flameInput.value)); });
oilBtn.addEventListener("click", () => runOp({type: "oil"}));
oilInput.addEventListener("input", () => { if (workspace) { const to = Number(oilInput.value); runOp({type: "oil", to}, firstTurn()); showKitchen(); } });
$("beat").addEventListener("click", () => runOp({type: "beat"}));
const flip = () => { const got = runOp({type: "toss"}); if (got?.ok) hop(got.detail.ids); return got; };
$("toss").addEventListener("click", flip);
// 👉 One button, or the word, for whatever comes next: the same operations as by hand.
function advance() {
  const next = workspace && onward(workspace, input.recipes, Boolean(burning));
  if (!next || next.step === "wait") { say(next ? "next_how_wait" : "next_none"); return {ok: Boolean(next)}; }
  const door = {show: ["home", workspace.selected], cook: ["kitchen"], gym: ["gym"], home: ["home"], clear: ["kitchen", next.id], carry: ["home", workspace.objects.find(o => o.meal && !o.stowed)?.id]}[next.step];
  if (door) return go(...door);
  if (next.step === "serve") return serve();
  if (next.step === "fire") { fire(true); return {ok: true}; }
  return next.step === "toss" ? flip() : runOp({type: next.step, ...next.id ? {id: next.id} : {}, ...next.step === "oil" ? {to: 2} : {}});
}
nextBtn.addEventListener("click", advance);
const serving = id => ({type: "serve", ...id ? {id} : {}, recipes: input.recipes, pieces: input.rooms.kitchen.pieces});
const serve = () => { const got = runOp(serving()); if (got?.ok) fire(false); return got; };
$("serve").addEventListener("click", serve);
$("salt").addEventListener("click", () => runOp({type: "salt"}));
zipBtn.addEventListener("click", () => { const pouch = workspace && pouches(workspace).find(o => !o.stowed); runOp({type: "zip", to: pouch?.zip === 1 ? 0 : 1}); });
const stir = degrees => { stirredAt = performance.now(); aside(state => swirl(state, degrees)); };
fireBtn.addEventListener("click", () => fire(!burning));
$("stir").addEventListener("click", () => { settle(); stir(60); paintStage(); drawWorkspace3d(revision).catch(() => {}); });
function showKitchen() {
  kitchen.hidden = !panOf(workspace);
  if (kitchen.hidden) { if (burning) fire(false); dish = null; return; }
  const food = inPan(workspace), made = dishOf(workspace, input.recipes), {oil = 0} = findObj(workspace, panOf(workspace).id), pouch = pouches(workspace).find(o => !o.stowed);
  const text = made ? words.cook_made.replace("{dish}", () => made).replace("{taste}", () => words["taste_" + tasteOf(workspace)] + (oil === 3 ? words.taste_oily : ""))
    : food.length ? food.map(o => `${o.label} ${words["cook_" + fireStage(o.heat ?? 0)]}${o.toss ? ` 🍳${o.toss}` : ""}${o.salt ? ` 🧂${o.salt}` : ""}`).join("　") : words.cook_empty;
  oilBtn.setAttribute("aria-pressed", String(Boolean(oil)));
  turned(oilInput, oil, oilOut, words["oil_" + oil]);
  zipBtn.hidden = !pouch; zipBtn.setAttribute("aria-pressed", String(pouch?.zip === 1)); zipBtn.textContent = words[pouch?.zip === 1 ? "zip_release" : "zip_close"];
  showFlame();
  if (cookOut.textContent !== text) cookOut.textContent = text;
  const ready = made && made !== dish;
  dish = made;
  if (ready) fire(false);   // 🍽️ it is ready: the fire goes out by itself
}
// Leave immediately; do not rely on a timer noticing a hidden or detached view.
function stopActivities(){
  if(burning)fire(false);if(blows)round30(false);
  if(swinging){clearTimeout(swinging.timer);swinging=null;restOnReturn=true;}
  stirredAt=-Infinity;round=null;lastBlow=-Infinity;side=1;blowsOut.textContent="";
}
function showActivities(){if(restOnReturn&&activityVisible(gym)&&workspace){restOnReturn=false;drawWorkspace3d(revision).catch(()=>{});}}
for(const name of ["ui-view-loading","ui-chrome-view"])document.addEventListener(name,event=>{
  if(event.detail?.name!=="model-studio"||!activityVisible(view))stopActivities();else showActivities();
});
document.addEventListener("visibilitychange",()=>{if(document.hidden)stopActivities();else showActivities();});
window.addEventListener("pagehide",stopActivities);
/** 🥄 The spoon held in the pan: how far it has gone round since the last point, in degrees; a tenth of a turn stirs. In the bowl three turns beat an egg. */
function goRound([x, y]) {
  const bowl = bowlOf(workspace), inside = Boolean(bowl) && Math.hypot(x - bowl.at[0], y - bowl.at[1]) < 1.3 * bowl.r, pan = inside ? bowl : panOf(workspace), [dx, dy] = pan ? [x - pan.at[0], y - pan.at[1]] : [9, 9], far = Math.hypot(dx, dy);
  if (!pan || far > 1.3 * pan.r || far < .1 * pan.r) { round = null; return; }
  const angle = Math.atan2(dy, dx) * 180 / Math.PI, by = round ? wrapDeg(angle - round.angle) : 0;
  round = {angle, sum: (round?.sum ?? 0) + by};
  if (Math.abs(round.sum) >= 36 && inside) { if (inBowl(workspace).some(o => o.beat < 1)) season({type: "beat", by: Math.abs(round.sum) / 1080}); round.sum = 0; }
  if (Math.abs(round.sum) >= 36) { stir(round.sum / 2); round.sum = 0; }
}
gridBtn.addEventListener("click", () => workspace && runOp({type: "grid", on: !workspace.grid}));
// 👆 A place in two taps, without dragging: the selected object goes to the spot of the pad touched next, or changes places with the object touched next.
const arm = on => { here = on; hereBtn.setAttribute("aria-pressed", String(on)); };
hereBtn.addEventListener("click", () => { if (!workspace) return; settle(); arm(!here); say(here ? "ws_here_on" : "ws_here_off"); });
function chosen(id) {
  if (!here && id === workspace.selected && findObj(workspace, id).meal) return runOp({type: "eat", id});   // 😋 touched once more, a bite of it
  if (!here || id === workspace.selected) return runOp({type: "select", id});
  arm(false);
  return runOp({type: "swap", id: workspace.selected, other: id});
}
stowBtn.addEventListener("click", () => runOp({type: "stow"}));
recallBtn.addEventListener("click", () => runOp({type: "recall_all"}));
const moveHistory = (type, count) => {
  if (historyBlocked()) return;
  const button = type === "undo" ? (count === 2 ? undo2Btn : undoBtn) : (count === 2 ? redo2Btn : redoBtn);
  if (button.disabled) return;
  commitWorkspaceResult(stepWorkspaceHistory(workspace, type, count), {type}, true);
  if (count === 2) say(type === "undo" ? "ws_undone_2" : "ws_redone_2");
};
undoBtn.addEventListener("click", () => moveHistory("undo", 1));
undo2Btn.addEventListener("click", () => moveHistory("undo", 2));
redoBtn.addEventListener("click", () => moveHistory("redo", 1));
redo2Btn.addEventListener("click", () => moveHistory("redo", 2));
holdBtn.addEventListener("click", () => {
  if (historyBlocked() || holdBtn.disabled) return;
  workspaceCheckpoint = snapshotWorkspace(workspace);
  refreshHistoryButtons(); say("ws_checkpoint");
});
restoreBtn.addEventListener("click", () => {
  if (historyBlocked() || restoreBtn.disabled || !workspaceCheckpoint) return;
  commitWorkspaceResult(restoreWorkspaceSnapshot(workspace, workspaceCheckpoint), {type: "restore"}, true);
});
for (const name of ["ui-view-loading", "ui-chrome-view"]) document.addEventListener(name, event => {
  if ((event.detail?.name && event.detail.name !== "model-studio") || !home.isConnected || home.closest("[hidden]")) workspaceCheckpoint = null;
  refreshHistoryButtons();
});
document.addEventListener("visibilitychange", refreshHistoryButtons);
resetBtn.addEventListener("click", () => runOp({type: "reset_pose"}));
let knob = 0;
const firstTurn = () => { const now = Date.now(), first = now - knob > 500; knob = now; return {recordHistory: first}; };   // one turn of a knob is one step back
yawInput.addEventListener("input", () => {
  if (syncingDials || !workspace) return;
  const sel = selectedObj();
  if (!sel) return;
  const val = Number(yawInput.value);
  if (!Number.isFinite(val)) return;
  runOp({type: "rotate", rotation: [sel.pose.rotation[0], sel.pose.rotation[1], val]}, firstTurn());
});
scaleInput.addEventListener("input", () => {
  if (syncingDials || !workspace) return;
  const val = Number(scaleInput.value);
  if (!Number.isFinite(val)) return;
  runOp({type: "scale", scale: val}, firstTurn());
});
// 💬 One entrance for words, typed or heard: what came of them, or null when they mean nothing here.
function tell(text) {
  if (!workspace) return null;
  const bare = text => text.replace(/[^\p{L}\p{N}]/gu, ""), tool = input.tools.find(({name}) => { const asked = bare(text), rest = asked.replace(bare(name), ""); return rest !== asked && /^(を?(出|置|追加|持).*)?$/.test(rest); });
  if (tool && !workspace.objects.some(({label}) => label.startsWith(tool.name))) {   // a tool that is not there yet comes when it is named
    return bringTool(tool);
  }
  const {ok, op} = parseWorkspaceCommand(text, workspace, input.say, rightward());
  if (!ok) return null;
  if (op.type === "hush") { voice.stop(); return {ok}; }
  if (["furnish", "cook", "gym"].includes(op.type)) return go({furnish: "home", cook: "kitchen", gym: "gym"}[op.type]) ?? null;
  if (op.type === "go") return go(op.to, op.id ?? (op.along ? (workspace.objects.find(o => o.meal && !o.stowed) ?? selectedObj()).id : undefined), true) ?? null;
  if (op.type === "serve") return serve() ?? null;
  if (op.type === "punch") { if (bagOf(workspace)) punch(); else say("ws_err_no_bag"); return {ok: Boolean(bagOf(workspace))}; }
  if (op.type === "flame") return setFlame(op.level) ?? null;
  if (op.type === "toss") return flip() ?? null;
  if (op.type === "next") return advance();
  if (op.type === "fire" || op.type === "stir") {
    if (!panOf(workspace)) { say("ws_err_no_pan"); return {ok: false}; }
    if (op.type === "fire") fire(op.on); else $("stir").click();
    return {ok: true};
  }
  return runOp(op);
}
cmdForm.addEventListener("submit", event => {
  event.preventDefault();
  if (!workspace) return;
  const result = tell(cmdInput.value);
  if (!result) say("cmd_hint");
  else if (result.ok) cmdInput.value = "";
});
// 🎙️ Voice: off until one of its buttons is pressed, and each says where the sound goes. What is settled goes through tell() at once, with no send button.
const voiceBar = $("voice"), heardOut = $("heard"), ears = [...voiceBar.querySelectorAll("[data-voice]")];
let ear, voiceGeneration = 0;
const showVoice = state => {
  if (state !== "live") voiceGeneration++;
  const on = ["preparing", "fetching", "live"].includes(state);
  voiceBar.toggleAttribute("data-on", on);
  for (const button of ears) {
    const mine = on && button === ear;
    button.setAttribute("aria-pressed", String(mine));
    button.textContent = words["voice_" + (mine ? state : button.dataset.voice)];
    button.hidden = on ? !mine : !voice.places.includes(button.dataset.voice);
  }
  heardOut.textContent = on ? "" : words["voice_" + state] ?? "";
  $("voice-note").textContent = words["voice_note_" + (voice.places[0] ?? "none")];
};
const quote = (key, text) => { heardOut.textContent = words[key].replace("{text}", () => text); };
function obey(texts, generation) {
  if (generation !== voiceGeneration || voice.state !== "live" || !voiceBar.isConnected || voiceBar.ownerDocument.hidden || voiceBar.closest("[hidden]")) return;
  if (held) { setTimeout(obey, 200, texts, generation); return; }   // ✋ the hand finishes first
  if (!texts.some(text => [...text].length <= 24 && tell(text))) quote("voice_lost", texts[0]);   // a long sentence is talk, not a command
}
const voice = voiceSession({root: voiceBar, changed: showVoice, heard(texts, final, origin) { quote("voice_heard", texts[0]); if (final && origin === "final") obey(texts, voiceGeneration); }});
for (const button of ears) button.addEventListener("click", () => {
  if (button.getAttribute("aria-pressed") === "true") return voice.stop();
  ear = button; voice.start(button.dataset.voice);
});
showVoice(voice.state);
// The shared dial turns, springs back and edits its field; whatever the field then holds becomes the tool's value, one step back each time.
for (const kind of ["ui-rotary-dial", "input", "click", "pointerup"]) rotaryPanel.addEventListener(kind, event => {
  const sel = selectedObj(), panel = event.target.closest("[data-dial]"), field = panel?.querySelector("[data-rotary-value]");
  if (!field) return;
  if (!sel?.dial) {
    if (panel === dials[0]) keepDial(/^\d*$/.test(field.value) ? field.value : "");
    return;
  }
  if (field.value === sel.value) return;
  if (!enters(sel.dial, field.value)) { field.value = sel.value; return; }
  runOp({type: "enter", id: sel.id, value: field.value});
});
for (const button of home.querySelectorAll("#model-workspace-box [data-tool]")) button.addEventListener("click", () => bringTool(input.tools[button.dataset.tool]));
const bringTool = ({name, dial, kind, mesh}) => {
  const result = runOp({type:"add_tool",label:name,dial,kind,shape:mesh},{syncSource:true});
  if (result?.ok && kind === "bell") say("bell_added");
  return result;
};
rotaryApply.addEventListener("click", () => {
  if (!workspace) return;
  const raw = dials[0].querySelector("[data-rotary-value]").value;
  if (!/^\d+$/.test(raw)) {
    say("rotary_empty");
    return;
  }
  const sel = selectedObj();
  if (!sel) return;
  runOp({type: "rotate", rotation: [sel.pose.rotation[0], sel.pose.rotation[1], Number(raw)]});
});
// 🗺️ The floor pad is the same desk seen from straight above: a point of it is a ray downwards, for the same hand as the 3D view's (below).
let padStood = null;   // 📏 where on the screen the pad was when it was taken: words above it that grow or shrink a line do not move what is held
const padDown = () => stage.getBoundingClientRect().top;   // on the screen, not on the page: most browsers scroll along with such a line, and then nothing has moved
const padAt = ({x, y}, heldTop = padStood) => {
  const {width, height} = stage.getBoundingClientRect();
  if (heldTop !== null) y += padDown() - heldTop;
  return [(x / width * 20 - 10) / zoom(), (10 - y / height * 20) / zoom()];
};
// The marker and the hand on the pad use the same forgiving floor hit test.
function floorHit(wx, wy) {
  let id, best = 2.6 / zoom();
  for (const obj of workspace?.objects ?? []) {
    if (obj.stowed) continue;
    const [cx, cy] = meshFootprint2d(obj.shape, obj.pose).center;
    const dist = Math.hypot(wx - cx, wy - cy);
    if (dist <= best) { best = dist; id = obj.id; }
  }
  return id;
}
stage.addEventListener("click", event => {   // 👆 an empty spot: what was held or tapped is the hand's
  if (!here || padHand.took) return;
  const box = stage.getBoundingClientRect(), to = padAt({x: event.clientX - box.left, y: event.clientY - box.top}), sel = selectedObj();
  if (to.some(n => Math.abs(n) > floorHalf(workspace))) return;
  const {center} = meshFootprint2d(sel.shape, sel.pose);
  arm(false); runOp({type: "move", position: to.map((n, a) => sel.pose.position[a] + n - center[a]), rest: true});
});
stage.addEventListener("keydown", event => {
  const id = event.target.closest?.("[data-model-obj]")?.dataset.modelObj;
  if (!id || !workspace) return;
  const way = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1]}[event.key];
  if (event.key === "Escape") { if (here) { arm(false); say("ws_here_off"); } return; }
  if (!way && !["Enter", " ", "Delete", "Backspace"].includes(event.key)) return;
  event.preventDefault();
  if (way) { choose(id); runOp({type: "move", id, relative: true, position: way.map(n => n * gridStep(workspace))}); }
  else if (event.key === "Enter" || event.key === " ") chosen(id);
  else runOp({type: "stow", id}, {syncSource: true});
  (stageObjects.querySelector(`[data-model-obj="${CSS.escape(id)}"]`) ?? recallBtn).focus();   // the pad was drawn anew
});
// ✋ A point of the 3D view becomes rays into the workspace: the point itself, then a ring around it, so a rough touch still takes what is beside it.
function sight() {
  const scene = lens(), camera = scene?.glplot?.cameraParams;
  if (!camera?.view || view.dataset.state) return null;
  const times = (a, b) => Array.from({length: 16}, (_, n) => [0, 1, 2, 3].reduce((sum, k) => sum + a[k * 4 + n % 4] * b[(n >> 2) * 4 + k], 0));
  const scaled = Array.from(camera.model, (n, at) => at < 12 ? n * scene.dataScale[at >> 2] : n), matrix = times(camera.projection, times(camera.view, scaled));
  const box = scene.container.getBoundingClientRect(), own = view.getBoundingClientRect();
  return ({x, y}, dx = 0, dy = 0) => viewRay(matrix, (x + dx + own.left - box.left) / box.width * 2 - 1, 1 - (y + dy + own.top - box.top) / box.height * 2);
}
const ring = [[0, 0], ...[0, 1, 2, 3, 4, 5, 6, 7].map(n => [16 * Math.cos(n * Math.PI / 4), 16 * Math.sin(n * Math.PI / 4)])];
const under = (look, point) => workspace && look && pickObject({...workspace, objects: workspace.objects.map(seenAs)}, ring.map(([dx, dy]) => look(point, dx, dy)));
const above = () => inRoom || (lens()?.getCamera().eye.z ?? 1) >= 0 ? -1 : 1;   // clockwise on the screen, seen from above, is a turn below zero
const rightward = () => {   // the axis and sign that points right on the screen
  if (inRoom) { const [x, y] = inRoom.right(); return Math.abs(x) >= Math.abs(y) ? [0, Math.sign(x) || 1] : [1, Math.sign(y)]; }
  const camera = lens()?.getCamera(); if (!camera) return [0, 1];
  const [fx, fy] = [camera.center.x - camera.eye.x, camera.center.y - camera.eye.y];
  return Math.abs(fy) >= Math.abs(fx) ? [0, Math.sign(fy) || 1] : [1, -Math.sign(fx)];
};
const live = (next, space) => { workspace = next; clearMetrics(); paintStage(); drawWorkspace3d(revision, space).catch(() => {}); };
const resized = (base, id, scale, turn) => {   // one step back for both; reject the complete transform rather than applying only half
  const grown = applyWorkspaceOp(base, {type: "scale", id, scale, relative: true});
  if (!grown.ok) return grown;
  return applyWorkspaceOp(grown.state, {type: "rotate", id, rotation: [0, 0, turn * above()], relative: true}, {recordHistory: false});
};
function choose(id) {   // the held object becomes the selected one, and its shape the one in the editor
  if (workspace.selected === id) return;
  workspace = {...workspace, selected: id};
  syncSourceFromSelected();
}
// 💨 Where a flicked object comes to rest is settled before it starts, so whatever is done next finds it there.
const land = () => { if (!gliding) return; clearTimeout(gliding.timer); const {end} = gliding; gliding = null; live(end); };
function glide(id, end, settled = end) {
  const [from, to] = [workspace, end].map(state => state.objects.find(o => o.id === id).pose.position), begun = performance.now(), space = viewRoom(end);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches || Math.hypot(to[0] - from[0], to[1] - from[1]) < 0.01) return live(settled);
  const step = () => {
    const part = 1 - Math.exp((begun - performance.now()) / (1000 * GLIDE_S));
    if (part > 0.99) return land();
    gliding = {end: settled, timer: setTimeout(step, 16)};
    const frame = {...end, objects: end.objects.map(o => o.id === id ? {...o, pose: {...o.pose, position: from.map((n, a) => n + (to[a] - n) * part)}} : o)};
    if (frame.room && !validRoomLayout(frame)) return land();
    live(frame, space);
  };
  step();
}
let over = null, settling;
const settle = () => { land(); clearTimeout(settling); if (!loose) return; const {id, scale, blocked} = loose; loose = held = null; choose(id); paintStage(); drawWorkspace3d(revision).catch(() => {}); if (blocked) sayWsMessage(blocked); else say(scale ? "ws_scaled" : "ws_rotated"); };
// The bell is a procedural sound effect, not a physical simulation. A tap explicitly arms the existing Sfx engine.
// The held bell may contribute motion; the native button also rings once without a gesture or camera.
const bellButton = $("bell-sound"), bellRing = $("bell-ring"), bellStatus = $("bell-status"), bellAudio = new Sfx(), bellMotion = shakeMotion();
let bellArmed = false, bellEpoch = 0;
const bellActive = () => home.isConnected && !home.closest("[hidden]") && !document.hidden;
const hasActiveBell = () => Boolean(workspace?.objects.some(obj => obj.kind === "bell" && !obj.stowed));
const bellReady = () => bellArmed && bellActive() && bellAudio.live && !inRoom && !held?.leaving && hasActiveBell();
function refreshBellRing() {
  bellRing.disabled = !(bellReady() && !held && !gliding);
  if (bellArmed && bellAudio.live) {
    if (hasActiveBell() && bellStatus.textContent === words.bell_need) bellStatus.textContent = words.bell_on;
    else if (!hasActiveBell() && bellStatus.textContent === words.bell_on) bellStatus.textContent = words.bell_need;
  }
}
function stopBell() {
  bellEpoch++; bellArmed = false; bellMotion.reset();
  bellButton.disabled = false; bellButton.setAttribute("aria-pressed","false");
  bellStatus.textContent = words.bell_off;
  refreshBellRing();
  void bellAudio.dispose();
}
bellButton.addEventListener("click", async () => {
  if (bellArmed) return stopBell();
  const epoch = ++bellEpoch;
  bellButton.disabled = true;
  let ready = false;
  try { ready = await bellAudio.ready(); } catch {}
  if (epoch !== bellEpoch) return;
  if (!bellActive()) return stopBell();
  bellButton.disabled = false; bellArmed = ready;
  bellButton.setAttribute("aria-pressed", String(ready));
  bellStatus.textContent = words[!ready ? "bell_unavailable" : hasActiveBell() ? "bell_on" : "bell_need"];
  if (!ready) void bellAudio.dispose();
  refreshBellRing();
});
bellRing.addEventListener("click", () => {
  refreshBellRing();
  if (!bellRing.disabled) ringBell();
});
for (const name of ["ui-view-loading","ui-chrome-view"]) document.addEventListener(name, event => {
  if (event.detail?.name !== "model-studio" || !bellActive()) stopBell();
  else refreshBellRing();
});
document.addEventListener("visibilitychange", () => { if (document.hidden) stopBell(); });
window.addEventListener("pagehide", stopBell);
function ringBell() {
  if (!bellReady()) return;
  for (const {frequency_hz,duration_s,volume} of input.bellTones)
    bellAudio.tone({f:frequency_hz,dur:duration_s,vol:volume,a:.004,wet:.12});
  bellStatus.textContent = words.bell_rung;
}

// 🧂 🫗 🥣 A shaker, a bottle, a bowl or a pan with food in it is held above everything. Over the pan the first three tip: oil runs, more the longer it is held there, the bowl
// is emptied, salt falls when it is shaken. Food is tossed when its pan is shaken. One hold is one step for ↩️, and what was used stands where it stood again.
const pours = kind => ["salt", "oil", "bowl", "full"].includes(kind), overPan = ([x, y], reach) => { const pan = workspace && panOf(workspace); return Boolean(pan) && Math.hypot(x - pan.at[0], y - pan.at[1]) < reach * pan.r; };
const floorUnder = ({from, way}) => { const t = -from[2] / way[2]; return t > 0 && Number.isFinite(t) ? [from[0] + way[0] * t, from[1] + way[1] * t] : null; };
function season(op, first = true) {   // by whichever hand: laid under what is held, or a step of its own
  if (!held?.base) return runOp(op, {recordHistory: first});
  const got = applyWorkspaceOp(held.base, op, {recordHistory: !held.used});
  sayWsMessage(got.ok ? got.messageKey : got.errorKey);
  if (!got.ok) return got;
  held.base = got.state; held.used = true;
  const laid = applyWorkspaceOp(workspace, op, {recordHistory: false});
  if (laid.ok) live(laid.state, held.space);
  return got;
}
function pour([x, y, z]) {
  const plate = held.kind === "full" && workspace.objects.find(o => o.kind === "dish" && !o.stowed && !o.meal && Math.hypot(x - o.pose.position[0], y - o.pose.position[1]) < .6 * PAN_R);
  const over = held.kind !== "full" && overPan([x, y], 1.5), first = over && !held.over;
  const up = applyWorkspaceOp(held.base, {type: "move", id: held.id, position: [x, y, z + LIFT]}, {recordHistory: !held.used});
  if (held.kind !== "full") held.over = over;
  held.blocked = up.ok ? null : up.errorKey;
  if (!up.ok) return sayWsMessage(up.errorKey);
  const tipped = over ? applyWorkspaceOp(up.state, {type: "rotate", id: held.id, rotation: [0, held.kind === "bowl" ? 70 : 120, 0]}, {recordHistory: false}) : up;
  live((tipped.ok ? tipped : up).state, held.space);
  if (plate && held.plate !== plate.id) { if (season(serving(plate.id)).ok) { held.over = true; fire(false); } }   // 🍽️ the pan tipped out over a plate
  if (held.kind === "full") held.plate = plate?.id;
  if (first && held.kind === "salt") say("cook_shake");
  else if (first && held.kind === "bowl" && inBowl(held.base).length) season({type: "put"});
  else if (first && held.kind === "oil") {
    const mine = held, drip = () => { if (held === mine && mine.over && season({type: "oil"}).ok) mine.drip = setTimeout(drip, 900); };
    clearTimeout(mine.drip); drip();
  }
}

// ✋ One way of holding for every surface. A surface says how a point becomes a ray (look), what a rough touch means (near), what lies outside it (out), how it shows
// that something is held (taken) or that letting go puts it away (mark), and whether a throw does the same (throws).
const holding = ({look: seen, near = () => null, out, mark, taken = () => {}, throws, surface}) => ({
  took: false,
  grab(point) {
    this.took = false;
    if (!workspace || held?.base) return false;   // the other surface's hand has it
    settle();
    const look = seen(), got = look && (under(look, point) ?? near(point));
    if (!got) return false;
    bellMotion.reset();
    const pouch = closedPouch(workspace, got.id) ?? findObj(workspace, inBowl(workspace).some(o => o.id === got.id) ? bowlOf(workspace).id : got.id), first = look(point), spot = floorUnder(first);   // 🤐 what is in a closed pouch is held by the pouch, 🥣 and what is in the bowl by the bowl
    held = {...got, id: pouch.id, look, base: workspace, first, space: viewRoom(workspace), leaving: false, kind: pouch.kind === "pan" && pouch.id === panOf(workspace).id && inPan(workspace).length ? "full" : pouch.kind};
    const pull = pouch.kind === "pouch" && spot && alongTrack(zipTrack(pouch), spot);
    if (pull && pull.off < ZIP.near * pouch.pose.scale && pull.part > -.1 && pull.part < 1.1) held.zip = {from: pouch.zip, part: pull.part, to: pouch.zip};
    refreshBellRing();
    refreshHistoryButtons();
    taken(true);
    return this.took = true;
  },
  move(point) {
    if (held.kind === "bag") return;   // it hangs where it hangs: only how fast it is let go counts
    if (held.zip) {   // 🤐 only along its track, as far as the finger has come
      const spot = floorUnder(held.look(point));
      if (!spot) return;
      held.zip.to = clampNum(held.zip.from + alongTrack(zipTrack(findObj(held.base, held.id)), spot).part - held.zip.part, 0, 1);
      const got = applyWorkspaceOp(held.base, {type: "zip", id: held.id, to: held.zip.to});
      if (got.ok) { live(got.state, held.space); sayWsMessage(got.messageKey); }
      return;
    }
    const {position, leaving} = followRay(held.base, held, held.look(point), held.first), away = out(point, position, leaving);
    if (held.leaving !== away) { held.leaving = away; mark(away); say(away ? "ws_let_go" : "ws_held"); }
    if (position && pours(held.kind)) pour(position);
    else if (position) {
      if (held.kind === "spoon") goRound(held.at.map((n, a) => n + position[a] - held.base.objects.find(o => o.id === held.id).pose.position[a]));
      const got = applyWorkspaceOp(held.base, {type: "move", id: held.id, position, passing: true}, {recordHistory: !held.used});
      held.blocked = got.ok ? null : got.errorKey;
      if (got.ok) live(got.state, held.space); else sayWsMessage(got.errorKey);
    }
  },
  spread({scale, turn}) {
    if (held.kind === "bag" || held.zip || pours(held.kind) && held.kind !== "full") return;
    bellMotion.reset();
    const got = resized(held.base, held.id, scale, turn);
    held.blocked = got.ok ? null : got.errorKey;
    if (got.ok) live(got.state, held.space); else sayWsMessage(got.errorKey);
  },
  motion(point,timestamp) {
    const salting = held?.kind === "salt" && held.over, tossing = held?.kind === "full";
    if (!this.took || held?.blocked && !tossing || !salting && !tossing && (!bellReady() || held.kind !== "bell")) { bellMotion.reset(); return; }
    const {width,height} = surface.getBoundingClientRect(), size = Math.min(width,height);
    if (!(size > 0)) { bellMotion.reset(); return; }
    if (bellMotion.sample({x:point.x/size,y:point.y/size},timestamp)) {
      if (salting) season({type: "salt"});
      else if (!tossing) ringBell();
      else { const got = season({type: "toss"}); if (got.ok) { held.over = true; hop(got.detail.ids); } }   // its pan goes back to the stove
    }
  },
  drop({vx, vy, tap, ...point}) {
    bellMotion.reset();
    const last = held, {id, base, leaving} = held; held = null;
    refreshBellRing();
    refreshHistoryButtons();
    mark(false); taken(false);
    if (last.kind === "bag" && !(tap && here)) {
      if (tap) runOp({type: "select", id});
      const at = back => followRay(base, last, last.look({...point, x: point.x - vx * back, y: point.y - vy * back}), last.first).position, [to, from] = [at(0), at(.02)];
      hit(to && from ? [to[0] - from[0], to[1] - from[1]] : [0, 1], tap ? .1 : Math.hypot(vx, vy) / (8 * Math.min(surface.clientWidth, surface.clientHeight)));
      return;
    }
    if (tap) { workspace = base; chosen(id); return; }
    if (last.zip) {   // nearly shut is shut, nearly open is open
      const to = last.zip.to > .9 ? 1 : last.zip.to < .1 ? 0 : last.zip.to, got = applyWorkspaceOp(base, {type: "zip", id, to});
      workspace = base; choose(id); live(got.ok && to !== last.zip.from ? got.state : base);
      return sayWsMessage(got.ok ? got.messageKey : got.errorKey);
    }
    if (pours(last.kind) && !leaving) {   // put down beside the pan it stays there; over the pan it goes back to its place
      const {position} = followRay(base, last, last.look(point), last.first), back = last.over || !position;
      const got = back ? {ok: true, state: base} : applyWorkspaceOp(base, {type: "move", id, position, rest: true}, {recordHistory: !last.used});
      workspace = base; choose(id); live(got.ok ? got.state : base);
      return got.ok ? back || say("ws_moved") : sayWsMessage(got.errorKey);
    }
    if (leaving || !base.room && throws(Math.hypot(vx, vy))) { workspace = base; choose(id); runOp({type: "stow", id}, {syncSource: true}); return; }   // it is kept where it stood
    // 🔀 Pinched or flicked onto another piece and let go there: the two change places, each keeping its shape,
    // direction, size and height. A pair that cannot fit in each other's place stays as it stood, with the reason.
    const partner = dropSwapTarget(base, id, last.look(point));
    if (partner) {
      workspace = base; choose(id);
      if (!runOp({type: "swap", id, other: partner})?.ok) live(workspace);   // restore the last committed view as well as its state
      return;
    }
    choose(id);
    const at = back => followRay(base, last, last.look({...point, x: point.x - vx * back, y: point.y - vy * back}), last.first).position;
    const [now, before] = base.room && !small(findObj(base, id)) && Math.hypot(vx, vy) > 200 ? [at(0), at(.05)] : [], put = (position, rest = true) => applyWorkspaceOp(workspace, {type: "move", id, position, rest}, {recordHistory: false, since: base});
    const stood = workspace.objects.find(o => o.id === id).pose.position;
    if (now && before) {
      // Keep the collision-tested sweep, then fit to a free square only at rest.
      // Interpolating directly to a snapped endpoint can pass through another piece.
      const speed = now.map((n, a) => (n - before[a]) / .05), got = put(slideTo(workspace, id, speed), last.kind === "food");   // what lands in the pan is settled there
      if (got.ok) { glide(id, got.state, settleFlick(got.state, id, stood, speed)); say("ws_slid"); }
      else { live(["zip_shut", "no_perch"].includes(got.errorKey) ? base : workspace); sayWsMessage(got.errorKey); }
      return;
    }
    if (last.blocked) { live(workspace); sayWsMessage(last.blocked); return; }
    const got = put(stood);
    if (got.ok) { live(got.state); say(findObj(base, id).beat === 0 && findObj(got.state, id).beat ? "cook_cracked" : small(findObj(got.state, id)) && findObj(got.state, id).pose.position[2] > TOUCH && base.room ? "ws_on_top" : "ws_moved"); }
    else { live(["zip_shut", "no_perch"].includes(got.errorKey) ? base : workspace); sayWsMessage(got.errorKey); }
  },
  cancel() { bellMotion.reset(); const {base} = held; held = null; mark(false); taken(false); live(base); },
});
const boundHand = bindHand(view, Object.assign(holding({
  surface: view,
  look: () => inRoom?.look ?? sight(),
  out(point, position, leaving) { const {width, height} = view.getBoundingClientRect(); return leaving || !inRoom && (point.x < 0 || point.y < 0 || point.x > width || point.y > height); },
  mark: on => view.toggleAttribute("data-leaving", on),
  throws: speed => speed > Math.max(1000, 2.5 * view.clientWidth),
}), {
  over(point) { const got = !held?.look && under(sight(), point); if (got && got.id !== over) { settle(); over = got.id; } return Boolean(got); },
  nudge({scale, turn}) {   // one turn of the wheel is one step back
    loose ??= {id: over, base: workspace, scale: 1, turn: 0}; held = {}; refreshHistoryButtons(); loose.scale *= scale; loose.turn += turn;
    const got = resized(loose.base, loose.id, loose.scale, loose.turn);
    loose.blocked = got.ok ? null : got.errorKey;
    if (got.ok) live(got.state); else sayWsMessage(got.errorKey);
    clearTimeout(settling); settling = setTimeout(settle, 300);
  },
}));
const padHand = holding({
  surface: stage,
  // Keep the held screen origin in its ray closure through release: taken(false) ends the pad gesture before the drop/throw ray is evaluated.
  look: () => { const top = padDown(); return ({x, y}, dx = 0, dy = 0) => ({from: [...padAt({x: x + dx, y: y + dy}, top), 1000], way: [0, 0, -1]}); },
  near(point) { const at = padAt(point), id = !here && floorHit(...at); return id ? {id, at: [...at, 0]} : null; },
  out(point, position) { const half = floorHalf(workspace); return [...padAt(point), ...workspace.room ? [] : position.slice(0, 2)].some(n => Math.abs(n) > half); },
  mark: on => { stage.dataset.stowArmed = String(on); },
  taken: on => { padStood = on ? padDown() : null; if (on) stage.dataset.dragging = "true"; else delete stage.dataset.dragging; },
  throws: () => false,
});
bindHand(stage, padHand);

// The optional camera contributes only an explicitly paired marker position.
// It never presents a video or stores a marker/frame in the workspace or share history.
const markerBox = $("marker"), markerMake = $("marker-make"), markerStart = $("marker-start"), markerStop = $("marker-stop");
const markerStatus = $("marker-status"), markerDot = $("marker-point");
let markerToken = null, markerTarget = null, markerLocate = null, markerEpoch = 0, markerTimer, markerSeen = false;
const markerTracker = trackedHand(boundHand.hand, {project: p => { const {width, height} = stage.getBoundingClientRect(), [x, y] = padAt({x: p.x * width, y: p.y * height}); return {x, y}; }});
const targetActive = () => markerBox.open && markerBox.isConnected && !document.hidden && Boolean(markerTarget &&
  workspace === markerTarget.state && selectedObj()?.id === markerTarget.id && !selectedObj()?.stowed);
function markerUI(message) {
  markerStatus.textContent = words[message];
  markerStart.disabled = !markerToken || Boolean(markerTarget);
  markerMake.disabled = Boolean(markerTarget);
  markerStop.disabled = !markerToken && !markerTarget;
}
function finishMarker(message, alreadyStopped = false) {
  markerEpoch++;
  clearTimeout(markerTimer);
  markerTarget = markerToken = markerLocate = null;
  markerSeen = false;
  markerTracker.stop(); markerDot.setAttribute("visibility", "hidden");
  if (!alreadyStopped) markerCapture.stop();
  markerUI(message);
}
const markerCapture = markerCamera({
  root: markerBox, view: "model-studio", active: targetActive,
  locate: frame => markerLocate?.(frame, markerToken) ?? null,
  point(timestamp, point) {
    if (!targetActive()) return finishMarker("marker_stopped");
    if (!point) {
      if (markerSeen) finishMarker("marker_lost");
      return;
    }
    markerSeen = true;
    markerDot.setAttribute("cx", point.x * 20 - 10);
    markerDot.setAttribute("cy", point.y * 20 - 10);
    markerDot.setAttribute("visibility", "visible");
    markerTracker.sampleMarker(timestamp, point);
    if (markerTarget && !markerTracker.sweepArmed) finishMarker("marker_lost");
  },
  changed(state) {
    if (!markerTarget) return;
    if (state === "live") markerUI("marker_live");
    else if (state === "requesting") markerUI("marker_requesting");
    else if (state === "unavailable") finishMarker("marker_unavailable", true);
    else if (state === "idle") finishMarker("marker_stopped", true);
  },
});
markerMake.addEventListener("click", async () => {
  finishMarker("marker_idle");
  const mine = markerEpoch;
  markerMake.disabled = true;
  try {
    const mod = await import("./spell.mjs");
    if (mine !== markerEpoch || !markerBox.open || !markerBox.isConnected || document.hidden) return;
    const token = "local-marker:" + Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, "0")).join("");
    const svg = mod.drawQR([[token, "Byte"]]);
    if (!svg || typeof mod.locateQR !== "function") throw Error("marker");
    markerLocate = mod.locateQR; markerToken = token;
    downloadText("local-marker.svg", svg, "image/svg+xml;charset=utf-8");
    markerUI("marker_ready");
  } catch {
    if (mine === markerEpoch) finishMarker("marker_unavailable");
  } finally {
    if (mine === markerEpoch) markerMake.disabled = false;
  }
});
markerStart.addEventListener("click", async () => {
  const selected = selectedObj();
  if (!markerToken || !selected || selected.stowed || held || markerTarget) return markerUI("marker_select");
  markerTarget = {state: workspace, id: selected.id}; markerSeen = false;
  markerTracker.start();
  if (!markerTracker.armSweep({
    active: targetActive,
    hit: p => floorHit(p.x, p.y) === markerTarget?.id,
    complete() {
      if (!targetActive()) return finishMarker("marker_stopped");
      const id = markerTarget.id;
      finishMarker("marker_done");
      runOp({type: "stow", id});
    },
  })) return finishMarker("marker_stopped");
  const mine = markerEpoch;
  markerUI("marker_requesting");
  markerTimer = setTimeout(() => { if (mine === markerEpoch) finishMarker("marker_stopped"); }, 10000);
  const ok = await markerCapture.start();
  if (!ok && mine === markerEpoch) finishMarker("marker_unavailable");
});
markerStop.addEventListener("click", () => finishMarker("marker_stopped"));
markerBox.addEventListener("toggle", () => {if (!markerBox.open) finishMarker("marker_stopped");});
// A paired token prepared before asking permission must also leave on navigation.
for (const name of ["ui-view-loading", "ui-chrome-view"]) document.addEventListener(name, event => {
  if (event.detail?.name !== "model-studio" || !markerBox.isConnected) finishMarker("marker_stopped");
});
document.addEventListener("visibilitychange", () => {if (document.hidden) finishMarker("marker_stopped");});
window.addEventListener("pagehide", () => finishMarker("marker_stopped"));
markerUI("marker_idle");

// ✋ A bare hand before the camera, off until pressed: thumb and index finger closed hold what is under the mark, like a finger on the glass, and the other hand is the second
// finger: apart is larger, round is a turn. The detector is this site's own
// copy and comes with the press; the picture is read on the device. The separate opt-in preview is masked on each start and nothing is kept or sent.
const airBar = $("air"), airPress = $("air-press"), airOut = $("air-out"), airDots = [$("air-dot"), $("air-dot-2")];
let airWanted = false, airEpoch=0, airController, airCamera;
function showAir(state) {
  const on = ["loading", "requesting", "live"].includes(state);
  if (!on) {
    airWanted = false; airController?.abort(); airController=null;
    const gone=airCamera;airCamera=null;gone?.dispose();resetAir();
  }
  airBar.toggleAttribute("data-on", on); airPress.setAttribute("aria-pressed", String(on));
  airPress.textContent = words["air_" + (on ? state : "start")];
  airOut.textContent = words["air_" + {live: "how", unavailable: "unavailable", failed: "failed"}[state]] ?? "";
}
// 🎚️ The reader's own fit, kept with the page's other fields: how much of the picture reaches the edges, how much trembling is taken out, and which camera looks.
const airTune = Object.fromEntries(["reach", "steady", "side"].map(key => [key, $("air-" + key)])), airCalm = airDots.map(() => null), airShakes = airDots.map(() => ({motion: shakeMotion(), used: false}));
function resetAir(){airCalm.fill(null);for(const shake of airShakes){shake.motion.reset();shake.used=false;}for(const dot of airDots){dot.hidden=true;dot.removeAttribute("data-holding");dot.removeAttribute("data-pinch");}}
// 👌 The thumb on the middle or ring finger holds nothing: it is a pinch of salt. Shaken over the pan it falls, whatever the other hand holds; one 👌 is one step for ↩️.
function airSalt(shake, p, at) {
  if (!p?.other || !workspace || !panOf(workspace) || kitchen.hidden) { shake.motion.reset(); shake.used = false; return; }
  if (!shake.motion.sample({x: p.x, y: p.y}, performance.now())) return;
  const look = inRoom?.look ?? sight(), spot = look && floorUnder(look(at));
  if (!spot || !overPan(spot, 2)) return say("cook_salt_where");
  if (season({type: "salt"}, !shake.used)?.ok) shake.used = true;
}
const airAt = p => {   // the middle of the picture reaches every edge, so no arm has to
  const {width, height} = view.getBoundingClientRect(), wide = n => (n - .5) / airTune.reach.value + .5;
  return {x: wide(p.x) * width, y: wide(p.y) * height};
};
const airHands = airDots.map((_, n) => trackedHand(boundHand.hand, {project: p => airAt(airCalm[n] ?? p), joins: true}));
function chosenAir(side,detector,mine){
 const camera=handCamera({   // selected side is mandatory; only the front faces the person like a mirror
  root: airBar, view: "model-studio", mirror:side==="user",strictFacing:true,
  active: () => mine===airEpoch&&airWanted&&side===airTune.side.value, tracker: airHands,
  preview: {button: $("air-mask"), mount: $("air-preview")},
  detect: (picture, at) => detector.detectForVideo(picture, at),
  seen(p, n) {
    if(mine!==airEpoch||camera!==airCamera)return;
    const airDot = airDots[n];
    airDot.hidden = !p;
    airCalm[n] = p && calmPlace(airCalm[n], p, Number(airTune.steady.value));
    airDot.toggleAttribute("data-pinch", Boolean(p?.other));
    airSalt(airShakes[n], p, p && airAt(airCalm[n]));
    if (!p) return;
    const {x, y} = airAt(airCalm[n]);
    airDot.style.left = view.offsetLeft + Math.min(view.clientWidth, Math.max(0, x)) + "px"; airDot.style.top = view.offsetTop + Math.min(view.clientHeight, Math.max(0, y)) + "px";
    airDot.toggleAttribute("data-holding", p.holding);
  },
  changed:state=>{if(mine===airEpoch&&camera===airCamera)showAir(state);},
 });return camera;
}
function stopAir(){ ++airEpoch; showAir("idle"); }
airTune.side.addEventListener("input", () => { if (airWanted) stopAir();else resetAir(); });   // the other camera is another press, and its own permission
airPress.addEventListener("click", async () => {
  if (airWanted) { stopAir(); return; }
  const side=airTune.side.value,mine=++airEpoch,controller=new AbortController();resetAir();airController=controller;airWanted=true;showAir("loading");
  let next;
  try { next=await localHandDetector(new URL("./vendor/hand-landmarker/",import.meta.url),{numHands:2,signal:controller.signal}); }
  catch { if(mine===airEpoch&&airWanted)showAir("failed"); return; }
  if(mine!==airEpoch||!airWanted||!airBar.isConnected||airBar.closest("[hidden]")||document.hidden){controller.abort();if(mine===airEpoch)stopAir();return;}
  if(side!==airTune.side.value){stopAir();return;}
  try {
    const camera=airCamera=chosenAir(side,next,mine);
    if(!await camera.start()&&mine===airEpoch&&airWanted)showAir("unavailable");
  }catch{if(mine===airEpoch&&airWanted)showAir("unavailable");}
});
for(const name of ["ui-view-loading","ui-chrome-view"])document.addEventListener(name,event=>{
  if(airWanted&&((event.detail?.name&&event.detail.name!=="model-studio")||!airBar.isConnected||airBar.closest("[hidden]")))stopAir();
});   // also while it is still loading
document.addEventListener("visibilitychange",()=>{if(document.hidden&&airWanted)stopAir();});
window.addEventListener("pagehide",()=>{if(airWanted)stopAir();});
showAir("idle");

source.addEventListener("input", () => {
  if (source.value === drawn && saved) return syncSample();   // what is shown is what is drawn
  revision++; clearSave(); formatLabel.textContent = ""; syncSample(); say("changed");
});
async function parseWorkspaceOrMesh(text) {
  if (new TextEncoder().encode(text).length > limit) throw Error(words.too_large);
  let raw;
  if (format(text) === "json") {
    try { raw = JSON.parse(text); } catch { throw Error(words.invalid); }
  } else {
    const decoded = await decodeToon(text);
    if (decoded === null) throw Error(words.invalid);
    raw = decoded;
  }
  if (raw && typeof raw === "object" && raw.schema === WORKSPACE_SCHEMA) {
    if (!validateWorkspaceData(raw, isValidMeshObj)) throw Error(Object.hasOwn(raw, "room") ? words.ws_err_room_file : words.invalid);
    return {kind: "workspace", data: raw};
  }
  return {kind: "mesh", data: await mesh(text)};
}
const startOver = next => {
  if (!workspace) return next;
  const {away: kept, ...here} = serializeWorkspace(workspace), place = placeOf(workspace), {bench, ...others} = {...kept, ...place === "bench" ? {} : {[place]: {...floorOf({room: here.room, grid: here.grid}), objects: here.objects, selected: here.selected}}};
  return {...next, ...next.away || next.room || !Object.keys(others).length ? {} : {away: others}, history: pushHistory(workspace)};   // 🚪 a new solid is for the bench: the rooms stay as they are
};   // ↩️ brings back what was there
async function render(imported, resumeWorkspace = false) {
  if ($("apply").disabled) return;
  clearSave();
  let data, failure = "webgl_unavailable", loadedWorkspace = false, pendingDraft = false;
  const startedAt = revision, text = imported ?? source.value;
  const resetWs = resetWorkspaceOnRender;
  resetWorkspaceOnRender = false;
  $("apply").disabled = $("case").disabled = $("file").disabled = true;
  refreshHistoryButtons();
  formatLabel.textContent = "";
  say("ready");
  try {
    try {
      const parsed = resumeWorkspace ? {kind: "mesh", data: selectedObj().shape} :
        imported !== undefined ? await parseWorkspaceOrMesh(text) : {kind: "mesh", data: await mesh(text)};
      if (parsed.kind === "workspace") {
        workspace = startOver(hydrateWorkspace(parsed.data));
        data = selectedObj().shape;
        loadedWorkspace = true;
      } else {
        data = parsed.data;
      }
    } catch (error) {
      if (revision === startedAt) status.textContent = error.message;
      return;
    }
    if (revision !== startedAt) return;
    drawn = text;
    if (resumeWorkspace) {
      // The committed workspace is authoritative on reload; the source is a separately
      // editable draft. A valid or invalid pending draft is not an implicit shape update.
      // JSON that already describes this shape is ready; other drafts stay unapplied.
      let current = null;
      try { if (new TextEncoder().encode(text).length <= limit) current = JSON.parse(text); } catch {}
      pendingDraft = !isValidMeshObj(current) || !keys.every(key => JSON.stringify(current[key]) === JSON.stringify(data[key]));
      if (pendingDraft) drawn = JSON.stringify(data, null, 2);
      else { formatLabel.textContent = "JSON"; prepareSave(data); }
    } else if (loadedWorkspace) {
      syncSourceFromSelected();
      formatLabel.textContent = format(text).toUpperCase();
      prepareSave(data);
    } else {
      if (imported !== undefined) { source.value = text; syncSample(); }
      formatLabel.textContent = format(text).toUpperCase();
      if (!workspace || resetWs || imported !== undefined) {
        workspace = startOver(createWorkspace(data));
      } else if (JSON.stringify(selectedObj().shape) !== JSON.stringify(data)) {
        const res = applyWorkspaceOp(workspace, {type: "update_shape", shape: data});
        if (res.ok) workspace = res.state;
      }
      prepareSave(data);
    }
    paintStage();
    failure = "webgl_unavailable";
    if (!hasWebgl()) throw Error();
    failure = "plotly_unavailable";
    plotly ??= await load();
    if (revision !== startedAt) return;
    failure = "unavailable";
    const outcome = await drawWorkspace3d(startedAt);
    if (revision === startedAt && outcome === "rendered") {
      say(loadedWorkspace ? "ws_workspace_loaded" : pendingDraft ? "changed" : "rendered");
    }
  } catch {
    if (revision === startedAt) {
      say(failure === "webgl_unavailable" ? "webgl_unavailable" : "editable");
      if (failure === "webgl_unavailable") status.append(" ", words.editable);
      // The failed current preview is not the old mesh; keep the validated source and export.
      try { plotly?.purge(view); } catch {}
      view.dataset.state = "unavailable"; view.textContent = words[failure]; view.setAttribute("aria-label", words[failure]);
    }
  } finally {
    $("apply").disabled = $("case").disabled = $("file").disabled = false;
    refreshHistoryButtons();
  }
}
$("apply").addEventListener("click", () => render());
picker.addEventListener("change", () => {   // 📚 the pull-down at the top: the existing pyramid and generated hair specimens.
  const next = input.samples[picker.value];
  if (next === undefined || (!currentSample() && !window.confirm(words.replace_sample))) {
    syncSample();
    return;
  }
  resetWorkspaceOnRender = true;
  keepDial("");
  source.value = next;
  source.dispatchEvent(new Event("input", {bubbles:true}));
  render();
});
syncSample();
$("file").addEventListener("change", async event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  const startedAt = ++revision;
  try {
    if (file.size > limit) throw Error(words.too_large);
    const text = await file.text();
    if (revision !== startedAt) return;
    render(text);
  } catch (error) { if (revision === startedAt) status.textContent = error.message; }
});
bindDial(home);
try {
  const data = JSON.parse(keptWorkspace());
  if (validateWorkspaceData(data, isValidMeshObj)) workspace = hydrateWorkspace(data);
} catch {}
if (workspace) {
  // A missing separate text draft must use the selected committed shape, not the default sample.
  if (keptSource() === null) syncSourceFromSelected();
  render(undefined, true);
} else render();
"""


def tool_mesh(size, face, around=16):
    """☎️ A virtual tool's solid, closed and wound outward: a box ``size`` [x, y, z] whose top leans back, and the round ``face`` (its radius) on the slope."""
    x, y, z = (value / 2 for value in size)
    box = [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0), (-x, -y, z), (x, -y, z), (x, y, 2 * z), (-x, y, 2 * z)]
    quads = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    long = math.hypot(2 * y, z)
    along, out = (0, 2 * y / long, z / long), (0, -z / long, 2 * y / long)   # up the slope, and off it
    rim = lambda lift: [tuple(centre + face * (math.cos(turn) * side + math.sin(turn) * up) + lift * off for centre, side, up, off in zip((0, 0, 1.5 * z), (1, 0, 0), along, out))   # noqa: E731
                        for turn in (math.tau * n / around for n in range(around))]
    points = box + rim(0) + rim(face / 5)
    low, high = range(8, 8 + around), range(8 + around, 8 + 2 * around)
    faces = [part for a, b, c, d in quads for part in ((a, b, c), (a, c, d))]
    faces += [(high[0], high[n], high[n + 1]) for n in range(1, around - 1)] + [(low[0], low[n + 1], low[n]) for n in range(1, around - 1)]
    for n in range(around):
        after = (n + 1) % around
        faces += [(low[n], low[after], high[after]), (low[n], high[after], high[n])]
    return {"type": "mesh3d", **{axis: [round(point[n], 4) for point in points] for n, axis in enumerate("xyz")}, **{key: [one[n] for one in faces] for n, key in enumerate("ijk")}}


def parts_mesh(parts, around=12):
    """🪑 Furniture from the manuscript's plain parts, each a closed solid of its own standing on ``z``: a box ``w`` × ``d`` × ``h``, a round one of that width and depth, or a ring of it."""
    points, faces = [], []
    for part in parts:
        if min(part["w"], part["d"], part["h"]) <= 0 or part["shape"] not in ("box", "round", "ring"):
            raise ValueError("invalid part")
        edge = ([(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)] if part["shape"] == "box"
                else [(math.cos(math.tau * n / around) / 2, math.sin(math.tau * n / around) / 2) for n in range(around)])
        start, count = len(points), len(edge)
        if part["shape"] == "ring":   # the wall of a pan: outer and inner edge, below and above
            points += [(part["x"] + by * a * part["w"], part["y"] + by * b * part["d"], part["z"] + up) for up in (0, part["h"]) for by in (1, .94) for a, b in edge]
            for n in range(count):
                after, low_in, high, high_in = (n + 1) % count, count, 2 * count, 3 * count
                for a, b, c, d in ((n, after, high + after, high + n), (low_in + after, low_in + n, high_in + n, high_in + after), (high + n, high + after, high_in + after, high_in + n), (after, n, low_in + n, low_in + after)):
                    faces += [(start + a, start + b, start + c), (start + a, start + c, start + d)]
            continue
        points += [(part["x"] + a * part["w"], part["y"] + b * part["d"], part["z"] + up) for up in (0, part["h"]) for a, b in edge]
        for n in range(count):
            after = (n + 1) % count
            faces += [(start + n, start + after, start + count + after), (start + n, start + count + after, start + count + n)]
        faces += [face for n in range(1, count - 1) for face in ((start, start + n + 1, start + n), (start + count, start + count + n, start + count + n + 1))]
    return {"type": "mesh3d", **{axis: [round(point[n], 4) for point in points] for n, axis in enumerate("xyz")}, **{key: [one[n] for one in faces] for n, key in enumerate("ijk")}}


def furnished_rooms(data):
    """🏠 The rooms and their pieces as the page takes them: the manuscript's ``rooms``, ``furniture`` (where each stands, and what it is for) and ``parts`` (what it is made of)."""
    if {part["of"] for part in data["parts"]} != {piece["id"] for piece in data["furniture"]}:
        raise ValueError("every part belongs to a piece, and every piece has parts")
    return {room["id"]: {"room": {"half": room["half"], "unit": room["unit"]}, "pieces": [
        {**{key: piece[key] for key in ("name", "paint", "x", "y", "turn")}, **({"egg": {"kind": "food", "beat": 0}}.get(piece["kind"], {"kind": piece["kind"]}) if piece["kind"] else {}), "mesh": parts_mesh([part for part in data["parts"] if part["of"] == piece["id"]])}
        for piece in data["furniture"] if piece["room"] == room["id"]]} for room in data["rooms"]}


def bell_mesh(profile, around=16):
    """Closed schematic bell silhouette using the existing mesh3d representation."""
    if type(around) is not int or not 8 <= around <= 64 or not 3 <= len(profile) <= 32:
        raise ValueError("invalid bell profile")
    rings = [(row["r"], row["z"]) for row in profile]
    if any(not all(math.isfinite(value) for value in pair) or pair[0] <= 0 for pair in rings) or any(
        previous[1] >= current[1] for previous, current in zip(rings, rings[1:])
    ):
        raise ValueError("invalid bell rings")
    points = [(radius * math.cos(math.tau * n / around), radius * math.sin(math.tau * n / around), height)
              for radius, height in rings for n in range(around)]
    faces = []
    for level in range(len(rings) - 1):
        low, high = level * around, (level + 1) * around
        for n in range(around):
            following = (n + 1) % around
            faces.extend(((low + n, low + following, high + following), (low + n, high + following, high + n)))
    high = (len(rings) - 1) * around
    for n in range(1, around - 1):
        faces.extend(((0, n + 1, n), (high, high + n, high + n + 1)))
    return {"type":"mesh3d", **{axis:[round(point[n],4) for point in points] for n,axis in enumerate("xyz")},
            **{axis:[face[n] for face in faces] for n,axis in enumerate("ijk")}}


def model_panel(ui):
    """One joined panel: the manuscript orders real regions; Plotly and the editor keep their existing behavior."""
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import theme as psw_theme
    from pswlib import chrome as psw_chrome, page as psw_page
    from scripts.cli_support import rich_markdown as rich   # 📝 the site's rich Markdown, one per process (#622)
    manuscript = rich.read(SOURCE)
    title, words, _ = rich.app_words(manuscript, "model-studio")
    layout = rich.app_layout(manuscript, "model-studio", "page", "workspace")
    design = rich.app_design(ui, manuscript, "model-studio", layout["workspace"],
                                movable=(), variables=("--ui-model-gap","--ui-model-source"), key="model-design")
    values = {key: html.escape(value, quote=True) for key, value in words.items()}
    values["room_icon"] = "data:image/svg+xml," + quote(ROOM_ICON)
    values["apply_attrs"] = psw_theme.design_label_attrs(words["apply"])
    data = rich.app_data(manuscript, "model-studio")
    sample = data["sample"]  # 📜 the mesh's single TOON original in the app fence
    # Keep the immediate JSON initial view: no Python room is needed until a TOON read/save.
    sample_json = json.dumps(sample, indent=2)
    values.update(title=html.escape(title, quote=True), specimen=html.escape(sample_json, quote=False))
    from scripts.hair_mesh import hair_mesh
    hair = data["hair"]
    bell = data["bell"]
    tools = [{"name": tool["name"], "dial": tool["dial"], "mesh": tool_mesh([tool[axis] for axis in "xyz"], tool["face"])} for tool in data["tools"]]
    tools.append({"name":words["bell_name"],"kind":"bell","mesh":bell_mesh(bell["profile"], bell["around"])})
    samples = {"json": sample_json, "toon": rich._toon().dump_toon(sample).rstrip("\n"),
               "hair-original": json.dumps(hair_mesh(hair), indent=2),
               "hair-cut": json.dumps(hair_mesh(hair, cut=True), indent=2)}
    values["picker"] = rich.library_picker(ui, [("json", words["sample"] + "（JSON）"), ("toon", words["sample"] + "（TOON）"),
                                               ("hair-original", words["hair_original"]), ("hair-cut", words["hair_cut"])],
                                              id="model-case", library=data.get("library"))   # 📚 as 📄 PDF工房's, at the top of the page
    preview = (
        '<section data-ui-design-region="preview" data-ui-design-live aria-label="{preview}">'
        '<div id="model-view" data-state="pending" role="img" aria-label="{preview}">{ready}</div>'
    ).format_map(values) + """<span id="model-air-dot" class="ui-model-air-dot" aria-hidden="true" hidden></span><span id="model-air-dot-2" class="ui-model-air-dot" aria-hidden="true" hidden></span>
<div id="model-room-over" hidden><div class="ui-model-ws-actions"><button type="button" class="ui-button" id="model-room-again">{room_move}</button><button type="button" class="ui-button" id="model-room-leave">{room_leave}</button></div></div>""".format_map(values) + workspace_stage_html(words, data["phrases"], tools) + '</section>'
    interaction = '<h2 id="model-interaction-title">{interaction_title}</h2>'.format_map(values) + voice_bar_html(words) + """<div id="model-air" class="ui-panel ui-model-voice" role="group" aria-label="{air_start}">
<button type="button" class="ui-button" id="model-air-press" aria-pressed="false"></button><button type="button" class="ui-button" id="model-air-mask" aria-pressed="true" disabled>{air_mask}</button><output id="model-air-out" aria-live="polite"></output><small>{air_note}</small><div id="model-air-preview" role="group" aria-label="{air_preview}" hidden></div>
<details id="model-air-tune"><summary>{air_tune}</summary>
<label>{air_reach} <input type="range" id="model-air-reach" min="0.4" max="1" step="0.05" value="0.7" data-ui-draft="portfolio-hand-reach"></label>
<label>{air_steady} <input type="range" id="model-air-steady" min="0" max="0.9" step="0.1" value="0.5" data-ui-draft="portfolio-hand-steady"></label>
<label>{air_side} <select class="ui-input" id="model-air-side" data-ui-draft="portfolio-hand-side"><option value="user">{air_front}</option><option value="environment">{air_back}</option></select></label>
<small>{air_tune_note}</small></details></div>
""".format_map(values) + """<div class="ui-panel ui-model-ar-bar">
<button type="button" class="ui-button" id="model-room"></button>
<button type="button" class="ui-button" id="model-room-mask" aria-pressed="true" hidden>{room_mask_on}</button>
<label for="model-room-size">{room_size} <select id="model-room-size" class="ui-input"><option value="0.4" selected>{room_desk}</option><option value="0">{room_real}</option></select></label>
<a id="model-room-link" class="ui-button" rel="ar" aria-label="{room_again}" hidden><img src="{room_icon}" alt="{room_again}" width="40" height="40" decoding="async"></a>
<small id="model-room-note"></small>
</div>""".format_map(values)
    editor = """<section class="ui-panel" data-ui-design-region="source" data-ui-design-live aria-labelledby="model-editor-title">
<h2 id="model-editor-title">{editor_title}</h2>
<label for="model-source">{source} <output id="model-format" class="ui-tag" for="model-source"></output>
<textarea class="ui-input" id="model-source" data-ui-draft="myon-portable-model" rows="10" spellcheck="false" autocomplete="off" placeholder="{source}">{specimen}</textarea></label>
<div class="ui-studio-row">
<button type="button" class="ui-button" id="model-apply"{apply_attrs}>{apply}</button>
<label class="ui-button">{open}<input type="file" id="model-file" accept=".json,.toon,application/json" data-chrome-io="{open}" hidden></label>
<button type="button" class="ui-button" id="model-save" data-chrome-io="{save}" hidden>{save}</button>
</div>
<div class="ui-model-ar-bar">
<label for="model-unit">{unit_label} <select id="model-unit" class="ui-input"><option value="mm" selected>mm</option><option value="cm">cm</option><option value="m">m</option></select></label>
<label class="ui-model-check"><input type="checkbox" id="model-ground" checked> {ground_label}</label>
<button type="button" class="ui-button" id="model-inspect" hidden>{inspect}</button>
<button type="button" class="ui-button" id="model-save-glb" data-chrome-io="{save_glb}" hidden>{save_glb}</button>
<button type="button" class="ui-button" id="model-save-stl" data-chrome-io="{save_stl}" hidden>{save_stl}</button>
<button type="button" class="ui-button" id="model-save-workspace" data-chrome-io="{save_workspace}" hidden>{save_workspace}</button>
</div>
<p id="model-status" role="status" aria-live="polite">{ready}</p>
<dl id="model-metrics" class="ui-model-metrics" hidden></dl>
</section>""".format_map(values)
    workspace = '<div class="ui-grid" data-model-workspace data-ui-design-workspace>' + rich.region_html(layout["workspace"], {
        "preview": preview, "source": editor,
    }) + '</div>'
    from scripts import board_studio
    board, board_script, board_rooms = board_studio.panel(words, data["rig"], data["board_start"])
    body = ('<main class="ui-page" id="model-design-panel"' + design["root"] + '><h1>{title}</h1>').format_map(values) + rich.region_html(layout["page"], {
        "library": values["picker"] + design["chooser"], "workspace": workspace,
        "board": board, "interaction": interaction,
    }) + '<noscript><p>{noscript}</p></noscript></main>'.format_map(values)
    entry = runpy.run_path(str(ROOT / "vendor/browser_entry.py"))["entry_module"](
        "./vendor/plotly.js", SCRIPT, data={"words": words, "samples": samples, "say": data["say"],
              "tools": tools, "bellTones": bell["partials"], "rooms": furnished_rooms(data), "recipes": data["recipes"]})
    chrome = psw_chrome.chrome_rows_script({"settings": design["settings"]})
    page = psw_page.render_document(
        title=title,
        trusted_html=body + chrome + _psw_shared.module_script(entry) + board_script,
        css=psw_sources.bundled_css() + psw_page.tabs_css() + psw_sources.DIAL_CSS + CSS + WORKSPACE_CSS + design["css"] + rich.LIBRARY_PICKER_CSS + board_studio.CSS,
    )
    return {"tools/#model-studio": psw_page.add_part(page, {"js": rich.document_design_js(design, "model-design-panel")}), **board_rooms}   # ⚙️ the shared preference binder
