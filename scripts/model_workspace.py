"""Reusable spatial workspace state engine and spring-return rotary dial for 3D Studio.

Separates four responsibilities:
1. Local object shape (immutable ``mesh3d`` coordinates).
2. Workspace state (pose, stowed/recall preservation, undo history, single source of truth).
3. Input adapters (a hand on the 3D view through PSWB ``hand.js``, pointer drag on the floor pad, PSWB ``dial_html`` knobs, SVG rotary dial,
   text/voice-precursor commands). A hand is a ray into the workspace (``pickObject`` / ``followRay``), so a tracked AR hand fits the same place.
4. Presentation (SVG floor pad, stowed tray, Plotly ``mesh3d`` host in ``scripts/model_studio.py``).

Both ``WORKSPACE_JS`` and ``ROTARY_DIAL_JS`` keep their state/math functions pure so
they can be unit-tested in Node without DOM globals and reused by future AR/voice adapters.
"""
from __future__ import annotations

import html
import math

ROTARY_DIAL_DIGITS = ("1", "2", "3", "4", "5", "6", "7", "8", "9", "0")
ROTARY_STOPPER_DEG = 35
ROTARY_BASE_SWEEP_DEG = 55
ROTARY_STEP_DEG = 25

WORKSPACE_CSS = """
.ui-model-workspace-box{display:grid;gap:.5rem;margin-top:.75rem;padding:.65rem;border:1px solid var(--ui-border,#8888);border-radius:var(--ui-radius,8px);background:var(--ui-panel,transparent);min-width:0;box-sizing:border-box}
.ui-model-ws-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.4rem;min-width:0}
.ui-model-ws-title{font-weight:600;font-size:.95rem}
.ui-model-pose-out{font-family:var(--ui-font-mono);font-size:.82rem;color:var(--ui-muted,inherit);overflow-wrap:anywhere}
.ui-model-ws-actions{display:flex;flex-wrap:wrap;gap:.35rem;min-width:0}
.ui-model-ws-actions .ui-button{min-height:36px;padding:.25rem .55rem;font-size:.85rem;white-space:normal;overflow-wrap:anywhere}
.ui-model-stage-wrap{position:relative;width:100%;max-width:360px;margin-inline:auto;min-width:0}
#model-stage{display:block;width:100%;height:auto;aspect-ratio:1/1;border:1px solid var(--ui-border,#8888);border-radius:var(--ui-radius,8px);background:var(--ui-bg,transparent);touch-action:none;user-select:none;-webkit-user-select:none;cursor:grab}
#model-stage[data-dragging="true"]{cursor:grabbing}
#model-stage[data-stow-armed="true"] .ui-model-stow-rim{stroke:var(--ui-accent,#c2410c);fill:color-mix(in srgb,var(--ui-accent,#c2410c) 14%,transparent)}
.ui-model-stow-rim{fill:color-mix(in srgb,var(--ui-border,#888) 12%,transparent);stroke:var(--ui-border,#888);stroke-width:.12;stroke-dasharray:.4 .3}
.ui-model-floor{fill:var(--ui-panel,transparent);stroke:var(--ui-border,#888);stroke-width:.14}
.ui-model-grid{stroke:color-mix(in srgb,var(--ui-border,#888) 45%,transparent);stroke-width:.06}
.ui-model-axis{stroke:color-mix(in srgb,var(--ui-muted,#888) 70%,transparent);stroke-width:.09}
.ui-model-rim-label{font-size:.72px;fill:var(--ui-muted,#666);text-anchor:middle;pointer-events:none}
.ui-model-obj{cursor:grab}
.ui-model-obj polygon,.ui-model-obj polyline{fill:color-mix(in srgb,var(--ui-muted,#64748b) 30%,transparent);stroke:var(--ui-muted,#475569);stroke-width:.18;stroke-linejoin:round}
.ui-model-obj[data-selected="true"] polygon,.ui-model-obj[data-selected="true"] polyline{fill:color-mix(in srgb,var(--ui-accent,#3b82a0) 35%,transparent);stroke:var(--ui-accent,#3b82a0);stroke-width:.26}
.ui-model-obj text{font-size:.78px;fill:var(--ui-fg,currentColor);text-anchor:middle;dominant-baseline:central;pointer-events:none}
.ui-model-stowed{display:flex;flex-wrap:wrap;align-items:center;gap:.35rem;padding:.4rem .5rem;border:1px dashed var(--ui-border,#888);border-radius:var(--ui-radius,8px);font-size:.85rem}
.ui-model-stowed[hidden]{display:none}
.ui-model-stowed .ui-button{min-height:32px;padding:.15rem .5rem;font-size:.82rem}
.ui-model-dials{display:flex;flex-wrap:wrap;align-items:center;gap:.75rem 1.25rem;min-width:0}
.ui-model-dial-item{display:inline-flex;align-items:center;gap:.45rem;min-width:0}
.ui-model-dial-val{font-family:var(--ui-font-mono);font-size:.85rem;min-width:3.2rem}
.ui-model-cmd-form{display:flex;flex-wrap:wrap;gap:.4rem;align-items:stretch;min-width:0}
.ui-model-cmd-form label{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.ui-model-cmd-form .ui-input{flex:1 1 11rem;min-width:0;max-width:100%}
.ui-model-cmd-form .ui-button{flex:0 0 auto;min-height:38px}
#model-rotary-panel{border:1px solid var(--ui-border,#8888);border-radius:var(--ui-radius,8px);padding:.45rem .6rem;min-width:0}
#model-rotary-panel>summary{cursor:pointer;font-weight:600;font-size:.9rem}
@media(max-width:420px){
  .ui-model-stage-wrap{max-width:100%}
  .ui-model-ws-actions .ui-button{flex:1 1 auto}
}
"""

ROTARY_DIAL_CSS = """
.ui-rotary-dial{display:grid;justify-items:center;gap:.5rem;margin-top:.5rem;min-width:0}
.ui-rotary-svg{width:min(100%,220px);height:auto;display:block;touch-action:none;user-select:none;-webkit-user-select:none}
.ui-rotary-plate{fill:var(--ui-bg,#f8fafc);stroke:var(--ui-border,#64748b);stroke-width:3}
.ui-rotary-hub{fill:var(--ui-panel,#e2e8f0);stroke:var(--ui-border,#64748b);stroke-width:2}
.ui-rotary-number{font-family:var(--ui-font-mono);font-size:15px;font-weight:700;fill:var(--ui-fg,currentColor);text-anchor:middle;dominant-baseline:central;pointer-events:none}
.ui-rotary-wheel{transform-origin:110px 110px;transform:rotate(var(--ui-rotary-angle,0deg))}
.ui-rotary-dial[data-rotary-returning="true"] .ui-rotary-wheel{transition:transform 360ms cubic-bezier(.22,1.2,.36,1)}
@media(prefers-reduced-motion:reduce){
  .ui-rotary-dial[data-rotary-returning="true"] .ui-rotary-wheel{transition:none}
}
.ui-rotary-hole{cursor:grab}
.ui-rotary-hole:focus-visible circle{stroke:var(--ui-accent,#3b82a0);stroke-width:3.5}
.ui-rotary-hole circle{fill:color-mix(in srgb,var(--ui-panel,#94a3b8) 38%,transparent);stroke:var(--ui-fg,currentColor);stroke-width:1.8}
.ui-rotary-dial[data-rotary-hit="true"] .ui-rotary-hole[data-active="true"] circle{fill:color-mix(in srgb,var(--ui-accent,#3b82a0) 40%,transparent);stroke:var(--ui-accent,#3b82a0);stroke-width:2.8}
.ui-rotary-stopper{fill:var(--ui-accent,#3b82a0);stroke:var(--ui-bg,#fff);stroke-width:1.5;pointer-events:none}
.ui-rotary-bar{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:.4rem;width:100%}
.ui-rotary-out{font-family:var(--ui-font-mono);font-size:.95rem;min-width:4ch;padding:.2rem .55rem;border:1px solid var(--ui-border,#888);border-radius:var(--ui-radius,6px);text-align:center;background:var(--ui-bg,transparent)}
.ui-rotary-hint{margin:0;font-size:.8rem;color:var(--ui-muted,inherit);text-align:center;overflow-wrap:anywhere}
"""

WORKSPACE_JS = r"""
const WORKSPACE_SCHEMA = "model-workspace/1";
const WORKSPACE_MAX_OBJECTS = 6;
const WORKSPACE_MAX_HISTORY = 40;
const WORKSPACE_POS_LIMIT = 50;
const WORKSPACE_FLOOR_HALF = 7;

const cloneShape = shape => ({
  type: "mesh3d",
  x: shape.x.slice(),
  y: shape.y.slice(),
  z: shape.z.slice(),
  i: shape.i.slice(),
  j: shape.j.slice(),
  k: shape.k.slice(),
});

const defaultPose = () => ({position: [0, 0, 0], rotation: [0, 0, 0], scale: 1});
const clonePose = pose => ({
  position: [pose.position[0], pose.position[1], pose.position[2]],
  rotation: [pose.rotation[0], pose.rotation[1], pose.rotation[2]],
  scale: pose.scale,
});
const normZero = v => v === 0 ? 0 : v;
const clampNum = (v, lo, hi) => normZero(Math.min(hi, Math.max(lo, v)));
const wrapDeg = d => {
  if (!Number.isFinite(d)) return 0;
  let a = ((d + 180) % 360 + 360) % 360 - 180;
  if (a === -180 && d > 0) a = 180;
  return normZero(Number(a.toFixed(4)));
};
const roundNum = (v, digits = 3) => normZero(Number(v.toFixed(digits)));

const isIdentityPose = pose => (
  pose.scale === 1 &&
  pose.position[0] === 0 && pose.position[1] === 0 && pose.position[2] === 0 &&
  pose.rotation[0] === 0 && pose.rotation[1] === 0 && pose.rotation[2] === 0
);

function rotationMatrixXYZ(rxDeg, ryDeg, rzDeg) {
  const rad = Math.PI / 180;
  const rx = rxDeg * rad, ry = ryDeg * rad, rz = rzDeg * rad;
  const cx = Math.cos(rx), sx = Math.sin(rx);
  const cy = Math.cos(ry), sy = Math.sin(ry);
  const cz = Math.cos(rz), sz = Math.sin(rz);
  // R = Rz @ Ry @ Rx (matches Aoi/triglib/mesh3d.py:transform_mesh3d)
  return [
    [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
    [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
    [-sy, cy * sx, cy * cx],
  ];
}

function applyPoseToMesh(shape, pose) {
  if (!pose || isIdentityPose(pose)) return cloneShape(shape);
  const s = pose.scale;
  const [tx, ty, tz] = pose.position;
  const [rx, ry, rz] = pose.rotation;
  const hasRot = rx !== 0 || ry !== 0 || rz !== 0;
  const m = hasRot ? rotationMatrixXYZ(rx, ry, rz) : null;
  const n = shape.x.length;
  const x = new Array(n), y = new Array(n), z = new Array(n);
  for (let p = 0; p < n; p++) {
    let px = shape.x[p] * s, py = shape.y[p] * s, pz = shape.z[p] * s;
    if (m) {
      const qx = m[0][0] * px + m[0][1] * py + m[0][2] * pz;
      const qy = m[1][0] * px + m[1][1] * py + m[1][2] * pz;
      const qz = m[2][0] * px + m[2][1] * py + m[2][2] * pz;
      px = qx; py = qy; pz = qz;
    }
    x[p] = normZero(px + tx);
    y[p] = normZero(py + ty);
    z[p] = normZero(pz + tz);
  }
  return {type: "mesh3d", x, y, z, i: shape.i.slice(), j: shape.j.slice(), k: shape.k.slice()};
}

function convexHull2d(pts) {
  const unique = [];
  const seen = new Set();
  for (const [x, y] of pts) {
    const key = `${x.toFixed(4)},${y.toFixed(4)}`;
    if (!seen.has(key)) { seen.add(key); unique.push([x, y]); }
  }
  if (unique.length <= 2) return unique;
  unique.sort((a, b) => a[0] === b[0] ? a[1] - b[1] : a[0] - b[0]);
  const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const lower = [];
  for (const p of unique) {
    while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p) <= 0) lower.pop();
    lower.push(p);
  }
  const upper = [];
  for (let idx = unique.length - 1; idx >= 0; idx--) {
    const p = unique[idx];
    while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p) <= 0) upper.pop();
    upper.push(p);
  }
  lower.pop();
  upper.pop();
  return lower.concat(upper);
}

function meshFootprint2d(shape, pose) {
  const transformed = applyPoseToMesh(shape, pose);
  const pts = transformed.x.map((x, idx) => [x, transformed.y[idx]]);
  const hull = convexHull2d(pts);
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  for (const [x, y] of pts) {
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  return {points: pts, hull, center: [normZero((minX + maxX) / 2), normZero((minY + maxY) / 2)]};
}

function createWorkspace(shape, label = "物体 1") {
  return {
    schema: WORKSPACE_SCHEMA,
    selected: "obj-1",
    nextId: 2,
    objects: [{id: "obj-1", label, shape: cloneShape(shape), pose: defaultPose(), stowed: false}],
    history: [],
  };
}

function snapshotWorkspace(state) {
  return {
    selected: state.selected,
    nextId: state.nextId,
    objects: state.objects.map(obj => ({
      id: obj.id,
      label: obj.label,
      shape: cloneShape(obj.shape),
      pose: clonePose(obj.pose),
      stowed: Boolean(obj.stowed),
    })),
  };
}

function pushHistory(state) {
  const next = state.history.slice(-(WORKSPACE_MAX_HISTORY - 1));
  next.push(snapshotWorkspace(state));
  return next;
}

const findObj = (state, id) => state.objects.find(o => o.id === (id ?? state.selected));

function applyWorkspaceOp(state, op, {recordHistory = true} = {}) {
  if (!state || !op || typeof op.type !== "string") return {ok: false, state, errorKey: "bad_op"};
  if (op.type === "undo") {
    if (!state.history.length) return {ok: false, state, errorKey: "no_undo"};
    const snap = state.history[state.history.length - 1];
    const next = {
      schema: WORKSPACE_SCHEMA,
      selected: snap.selected,
      nextId: snap.nextId,
      objects: snap.objects,
      history: state.history.slice(0, -1),
      future: [...(state.future ?? []), snapshotWorkspace(state)],
    };
    return {ok: true, state: next, messageKey: "undone", detail: {}};
  }
  if (op.type === "redo") {   // any other operation leaves ``future`` behind
    const snap = state.future?.at(-1);
    if (!snap) return {ok: false, state, errorKey: "no_redo"};
    const next = {schema: WORKSPACE_SCHEMA, selected: snap.selected, nextId: snap.nextId, objects: snap.objects, history: pushHistory(state), future: state.future.slice(0, -1)};
    return {ok: true, state: next, messageKey: "redone", detail: {}};
  }
  if (op.type === "select") {
    const target = findObj(state, op.id);
    if (!target) return {ok: false, state, errorKey: "not_found"};
    return {ok: true, state: {...state, selected: target.id}, messageKey: "selected", detail: {id: target.id, label: target.label}};
  }

  const base = snapshotWorkspace(state);
  const history = recordHistory ? pushHistory(state) : state.history;
  const next = {schema: WORKSPACE_SCHEMA, selected: base.selected, nextId: base.nextId, objects: base.objects, history};
  const target = () => findObj(next, op.id);

  if (op.type === "add_copy") {
    if (next.objects.length >= WORKSPACE_MAX_OBJECTS) return {ok: false, state, errorKey: "too_many_objects"};
    const src = target() ?? next.objects[0];
    const id = `obj-${next.nextId}`;
    const label = `物体 ${next.nextId}`;
    next.nextId += 1;
    const pose = clonePose(src.pose);
    pose.position[0] = clampNum(roundNum(pose.position[0] + 2.5), -WORKSPACE_POS_LIMIT, WORKSPACE_POS_LIMIT);
    next.objects.push({id, label, shape: cloneShape(src.shape), pose, stowed: false});
    next.selected = id;
    return {ok: true, state: next, messageKey: "copied", detail: {id, label}};
  }
  if (op.type === "move") {
    const obj = target();
    if (!obj || !Array.isArray(op.position) || op.position.length < 2) return {ok: false, state, errorKey: "bad_op"};
    const [dx, dy, dz = op.relative ? 0 : obj.pose.position[2]] = op.position;
    if (![dx, dy, dz].every(Number.isFinite)) return {ok: false, state, errorKey: "bad_op"};
    obj.pose.position = op.relative
      ? [
          clampNum(roundNum(obj.pose.position[0] + dx), -WORKSPACE_POS_LIMIT, WORKSPACE_POS_LIMIT),
          clampNum(roundNum(obj.pose.position[1] + dy), -WORKSPACE_POS_LIMIT, WORKSPACE_POS_LIMIT),
          clampNum(roundNum(obj.pose.position[2] + dz), -WORKSPACE_POS_LIMIT, WORKSPACE_POS_LIMIT),
        ]
      : [
          clampNum(roundNum(dx), -WORKSPACE_POS_LIMIT, WORKSPACE_POS_LIMIT),
          clampNum(roundNum(dy), -WORKSPACE_POS_LIMIT, WORKSPACE_POS_LIMIT),
          clampNum(roundNum(dz), -WORKSPACE_POS_LIMIT, WORKSPACE_POS_LIMIT),
        ];
    return {ok: true, state: next, messageKey: "moved", detail: {id: obj.id, position: obj.pose.position}};
  }
  if (op.type === "rotate") {
    const obj = target();
    if (!obj || !Array.isArray(op.rotation) || op.rotation.length !== 3) return {ok: false, state, errorKey: "bad_op"};
    if (!op.rotation.every(Number.isFinite)) return {ok: false, state, errorKey: "bad_op"};
    obj.pose.rotation = op.relative
      ? obj.pose.rotation.map((v, idx) => wrapDeg(v + op.rotation[idx]))
      : op.rotation.map(wrapDeg);
    return {ok: true, state: next, messageKey: "rotated", detail: {id: obj.id, rotation: obj.pose.rotation}};
  }
  if (op.type === "scale") {
    const obj = target();
    if (!obj || !Number.isFinite(op.scale)) return {ok: false, state, errorKey: "bad_op"};
    obj.pose.scale = clampNum(roundNum(op.relative ? obj.pose.scale * op.scale : op.scale, 3), 0.1, 10);
    return {ok: true, state: next, messageKey: "scaled", detail: {id: obj.id, scale: obj.pose.scale}};
  }
  if (op.type === "stow") {
    const obj = target();
    if (!obj || obj.stowed) return {ok: false, state, errorKey: "already_stowed"};
    obj.stowed = true;
    const active = next.objects.find(o => !o.stowed);
    if (active && next.selected === obj.id) next.selected = active.id;
    return {ok: true, state: next, messageKey: "stowed", detail: {id: obj.id, label: obj.label}};
  }
  if (op.type === "stow_all") {
    const active = next.objects.filter(o => !o.stowed);
    if (!active.length) return {ok: false, state, errorKey: "none_active"};
    for (const obj of active) obj.stowed = true;
    return {ok: true, state: next, messageKey: "stowed", detail: {count: active.length}};
  }
  if (op.type === "recall") {
    const stowedList = next.objects.filter(o => o.stowed);
    if (!stowedList.length) return {ok: false, state, errorKey: "none_stowed"};
    const obj = op.id ? stowedList.find(o => o.id === op.id) : stowedList[stowedList.length - 1];
    if (!obj) return {ok: false, state, errorKey: "not_found"};
    obj.stowed = false;
    next.selected = obj.id;
    return {ok: true, state: next, messageKey: "recalled", detail: {id: obj.id, label: obj.label, count: 1}};
  }
  if (op.type === "recall_all") {
    const stowedList = next.objects.filter(o => o.stowed);
    if (!stowedList.length) return {ok: false, state, errorKey: "none_stowed"};
    for (const obj of stowedList) obj.stowed = false;
    next.selected = stowedList[0].id;
    return {ok: true, state: next, messageKey: "recalled_all", detail: {recalledCount: stowedList.length}};
  }
  if (op.type === "reset_pose") {
    const obj = target();
    if (!obj) return {ok: false, state, errorKey: "not_found"};
    obj.pose = defaultPose();
    obj.stowed = false;
    next.selected = obj.id;
    return {ok: true, state: next, messageKey: "reset", detail: {id: obj.id, label: obj.label}};
  }
  if (op.type === "align") {
    const spacing = clampNum(Number.isFinite(op.spacing) ? op.spacing : 3, 0.5, 20);
    const active = next.objects.filter(o => !o.stowed);
    if (!active.length) return {ok: false, state, errorKey: "none_active"};
    const mid = (active.length - 1) / 2;
    active.forEach((obj, idx) => {
      const place = roundNum((idx - mid) * spacing);
      obj.pose.position = op.axis === 1 ? [0, place, 0] : [place, 0, 0];
    });
    return {ok: true, state: next, messageKey: "aligned", detail: {count: active.length, spacing: roundNum(spacing)}};
  }
  if (op.type === "update_shape") {
    const obj = target();
    if (!obj || !op.shape) return {ok: false, state, errorKey: "bad_op"};
    obj.shape = cloneShape(op.shape);
    if (typeof op.label === "string" && op.label.trim()) obj.label = op.label.trim();
    return {ok: true, state: next, messageKey: "shape_updated", detail: {id: obj.id, label: obj.label}};
  }
  return {ok: false, state, errorKey: "bad_op"};
}

function normalizeCmdText(raw) {
  return String(raw ?? "")
    .replace(/[\uFF01-\uFF5E]/g, ch => String.fromCharCode(ch.charCodeAt(0) - 0xFEE0))
    .replace(/\u3000/g, " ")
    .replace(/[\u2212\u30FC]/g, "-")
    .replace(/[、，,]/g, " ")
    .trim();
}

const numToken = s => {
  if (!/^[+-]?(?:\d+\.?\d*|\.\d+)$/.test(s)) return NaN;
  const n = Number(s);
  return Number.isFinite(n) ? n : NaN;
};

/** 💬 Everyday words into the same operations: ``say`` is the manuscript's table of words, read from the top; ``right`` is the axis and sign that points
 * right on the screen. An object named in the text is the one meant, else the selected one. */
function plainCommand(text, state, say, right) {
  let rest = text.toLowerCase().replace(/\s+/g, "");
  const named = [...state.objects].map(obj => [normalizeCmdText(obj.label).toLowerCase().replace(/\s+/g, ""), obj]).sort((a, b) => b[0].length - a[0].length).find(([label]) => rest.includes(label));
  if (named) rest = rest.replaceAll(named[0], "");
  const obj = named?.[1] ?? findObj(state), id = named?.[1].id, all = /全部|全て|すべて|みんな/.test(rest), numbers = (rest.match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number), [n] = numbers;
  const spots = [...rest.matchAll(/([xyz])(?:=|:|は|を)?(-?\d+(?:\.\d+)?)/g)].map(m => ["xyz".indexOf(m[1]), +m[2]]), op = more => ({ok: true, op: {...more, ...id ? {id} : {}}});
  if (spots.length && !/度|軸/.test(rest)) return op({type: "move", relative: false, position: obj.pose.position.map((v, axis) => spots.findLast(([at]) => at === axis)?.[1] ?? v)});
  const kind = say.find(row => row.words.split(" ").some(word => rest.includes(word)))?.op;
  if (kind === "undo" || kind === "redo") return {ok: true, op: {type: kind}};
  if (kind === "reset") return op({type: "reset_pose"});
  if (kind === "recall") return op({type: id ? "recall" : "recall_all"});
  if (kind === "stow") return op({type: all ? "stow_all" : "stow"});
  if (kind === "copy") return op({type: "add_copy"});
  if (kind === "align") return n <= 0 ? {ok: false, reason: "unknown"} : {ok: true, op: {type: "align", spacing: n ?? 3, axis: /縦|奥/.test(rest) ? 1 - right[0] : right[0]}};
  if (kind === "floor") return op({type: "move", relative: false, position: [obj.pose.position[0], obj.pose.position[1], 0]});
  if (kind === "turn") {   // from above, clockwise unless told
    const axis = Math.max("xyz".indexOf(/([xyz])軸/.exec(rest)?.[1] ?? "z"), 0), aim = /向き|角度/.test(rest) && n !== undefined;
    const by = aim ? n : (n ?? 45) * (/左|反時計/.test(rest) || axis < 2 ? 1 : -1);
    return op({type: "rotate", relative: !aim, rotation: aim ? obj.pose.rotation.map((v, a) => a === axis ? by : v) : [0, 0, 0].map((v, a) => a === axis ? by : v)});
  }
  if (kind === "scale") {
    const by = n ?? (/半分/.test(rest) ? 0.5 : /小さ/.test(rest) ? 0.8 : 1.25);
    return by > 0 ? op({type: "scale", relative: !/倍率/.test(rest), scale: by}) : {ok: false, reason: "unknown"};
  }
  if (kind !== "move") return {ok: false, reason: "unknown"};
  const [axis, sign] = right, back = axis === 0 ? [1, sign] : [0, -sign];   // back: a quarter turn left of right, seen from above
  const [on, way] = /上/.test(rest) ? [2, 1] : /下/.test(rest) ? [2, -1] : /右/.test(rest) ? [axis, sign] : /左/.test(rest) ? [axis, -sign] : /奥/.test(rest) ? back : [back[0], -back[1]];
  return op({type: "move", relative: true, position: [0, 1, 2].map(a => a === on ? way * (n ?? 1) : 0)});
}

function parseWorkspaceCommand(rawText, state, say, right = [0, 1]) {
  const text = normalizeCmdText(rawText);
  if (!text) return {ok: false, reason: "empty"};
  const low = text.toLowerCase();
  if (/^(戻ってきて|戻って|呼び戻す|呼び戻して|全部戻して|復帰|recall)$/.test(low)) {
    return {ok: true, op: {type: "recall_all"}};
  }
  if (/^(退避|しまって|片付けて|よけて|隠して|stow)$/.test(low)) {
    return {ok: true, op: {type: "stow"}};
  }
  if (/^(元に戻す|戻す|取り消し|undo)$/.test(low)) {
    return {ok: true, op: {type: "undo"}};
  }
  if (/^(原点|リセット|初期位置|reset)$/.test(low)) {
    return {ok: true, op: {type: "reset_pose"}};
  }
  if (/^(複製|増やす|追加|copy|duplicate)$/.test(low)) {
    return {ok: true, op: {type: "add_copy"}};
  }
  const alignMatch = low.match(/^(?:並べて|等間隔|整列|align)(?:\s+([+-]?\d+(?:\.\d+)?))?$/);
  if (alignMatch) {
    const spacing = alignMatch[1] === undefined ? 3 : numToken(alignMatch[1]);
    if (!Number.isFinite(spacing) || spacing <= 0) return {ok: false, reason: "unknown"};
    return {ok: true, op: {type: "align", spacing}};
  }
  const scaleMatch = low.match(/^(?:倍率|拡大|縮小|scale)\s+([+-]?\d+(?:\.\d+)?)$/);
  if (scaleMatch) {
    const scale = numToken(scaleMatch[1]);
    if (!Number.isFinite(scale) || scale <= 0) return {ok: false, reason: "unknown"};
    return {ok: true, op: {type: "scale", scale}};
  }
  const rotMatch = low.match(/^(?:回転|rot)\s+(.+)$/);
  if (rotMatch) {
    const parts = rotMatch[1].trim().split(/\s+/).map(numToken);
    if (parts.length === 1 && Number.isFinite(parts[0])) {
      return {ok: true, op: {type: "rotate", rotation: [0, 0, parts[0]], relative: false}};
    }
    if (parts.length === 3 && parts.every(Number.isFinite)) {
      return {ok: true, op: {type: "rotate", rotation: parts, relative: false}};
    }
    return {ok: false, reason: "unknown"};
  }
  const posMatch = low.match(/^(位置|pos|移動|move)\s+(.+)$/);
  if (posMatch) {
    const relative = posMatch[1] === "移動" || posMatch[1] === "move";
    const parts = posMatch[2].trim().split(/\s+/).map(numToken);
    if ((parts.length === 2 || parts.length === 3) && parts.every(Number.isFinite)) {
      return {ok: true, op: {type: "move", position: parts, relative}};
    }
    return {ok: false, reason: "unknown"};
  }
  // Axis-keyed shorthand: "x 2 y -1 [z 0.5]"
  const axisPairs = [...low.matchAll(/([xyz])\s*([+-]?(?:\d+\.?\d*|\.\d+))/g)];
  if (axisPairs.length >= 1 && low.replace(/([xyz])\s*[+-]?(?:\d+\.?\d*|\.\d+)/g, "").trim() === "") {
    const pos = [NaN, NaN, NaN];
    for (const [, axis, rawNum] of axisPairs) {
      const idx = axis === "x" ? 0 : axis === "y" ? 1 : 2;
      pos[idx] = numToken(rawNum);
    }
    if (pos.some(Number.isFinite)) {
      const filled = [Number.isFinite(pos[0]) ? pos[0] : 0, Number.isFinite(pos[1]) ? pos[1] : 0];
      if (Number.isFinite(pos[2])) filled.push(pos[2]);
      return {ok: true, op: {type: "move", position: filled, relative: false}};
    }
  }
  return state && say ? plainCommand(text, state, say, right) : {ok: false, reason: "unknown"};
}

// ✋ A hand on the 3D view, as rays: no DOM and no Plotly here.
const boxOf = mesh => [mesh.x, mesh.y, mesh.z].map(axis => [axis.reduce((a, b) => Math.min(a, b)), axis.reduce((a, b) => Math.max(a, b))]);

/** The part of space the 3D view shows: a square around the first shape's middle, three of the widest shape across, larger only when something stands further out. */
function viewRoom(state) {
  const [[ax, bx], [ay, by], [low]] = boxOf(state.objects[0].shape), mid = [(ax + bx) / 2, (ay + by) / 2, low];
  const wide = Math.max(...state.objects.map(obj => Math.max(...boxOf(obj.shape).map(([a, b]) => b - a))), 1e-6);
  const shown = state.objects.filter(obj => !obj.stowed).map(obj => boxOf(applyPoseToMesh(obj.shape, obj.pose)));
  const side = Math.max(3 * wide, ...shown.flatMap(box => [0, 1].flatMap(a => [2.6 * Math.abs((box[a][0] + box[a][1]) / 2 - mid[a]), 2.1 * Math.max(...box[a].map(v => Math.abs(v - mid[a])))])));
  return {mid, side, low: Math.min(low, ...shown.map(box => box[2][0])), high: Math.max(low + 0.6 * side, ...shown.map(box => box[2][1]))};
}

/** 📐 A ray through a point of the view, from the drawn view's own matrix (column-major 4×4); nx and ny run -1..1, ny up. An XR hand's ray has the same form. */
function viewRay(matrix, nx, ny) {
  const rows = [0, 1, 2, 3].map(r => [0, 1, 2, 3].map(c => matrix[c * 4 + r])), solve = goal => {
    const m = rows.map((row, n) => [...row, goal[n]]);
    for (let c = 0; c < 4; c++) {
      const best = [0, 1, 2, 3].slice(c).reduce((a, b) => Math.abs(m[b][c]) > Math.abs(m[a][c]) ? b : a, c); [m[c], m[best]] = [m[best], m[c]];
      for (let n = 0; n < 4; n++) if (n !== c) { const by = m[n][c] / m[c][c]; for (let k = c; k < 5; k++) m[n][k] -= by * m[c][k]; }
    }
    const [x, y, z, w] = m.map((row, n) => row[4] / row[n]); return [x / w, y / w, z / w];
  };
  const from = solve([nx, ny, -1, 1]), to = solve([nx, ny, 1, 1]), way = to.map((n, a) => n - from[a]), long = Math.hypot(...way);
  return {from, way: way.map(n => n / long)};
}

/** The nearest object on the floor that a ray meets: {id, at}, or null. The first of ``rays`` that meets one decides, so a ring of rays around a finger forgives a near miss. */
function pickObject(state, rays) {
  const shown = state.objects.filter(obj => !obj.stowed).map(obj => [obj.id, applyPoseToMesh(obj.shape, obj.pose)]);
  for (const {from, way} of rays) {
    let best = null;
    for (const [id, {x, y, z, i, j, k}] of shown) i.forEach((a, n) => {   // Möller–Trumbore
      const b = j[n], c = k[n], u = [x[b] - x[a], y[b] - y[a], z[b] - z[a]], v = [x[c] - x[a], y[c] - y[a], z[c] - z[a]];
      const h = [way[1] * v[2] - way[2] * v[1], way[2] * v[0] - way[0] * v[2], way[0] * v[1] - way[1] * v[0]], det = u[0] * h[0] + u[1] * h[1] + u[2] * h[2];
      if (Math.abs(det) < 1e-12) return;
      const s = [from[0] - x[a], from[1] - y[a], from[2] - z[a]], p = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / det;
      const q = [s[1] * u[2] - s[2] * u[1], s[2] * u[0] - s[0] * u[2], s[0] * u[1] - s[1] * u[0]];
      const w = (way[0] * q[0] + way[1] * q[1] + way[2] * q[2]) / det, t = (v[0] * q[0] + v[1] * q[1] + v[2] * q[2]) / det;
      if (p >= 0 && w >= 0 && p + w <= 1 && t > 0 && t < (best?.t ?? Infinity)) best = {id, t, at: from.map((o, axis) => o + way[axis] * t)};
    });
    if (best) return {id: best.id, at: best.at};
  }
  return null;
}

/** Holding: from the state and the point it was taken at, where a ray carries the object. Seen from above it slides at the height it was taken; seen from
 * the side, in the upright plane that faces the viewer. ``leaving`` says that letting go here puts it away. */
function followRay(state, {id, at}, {from, way}, first) {
  const obj = findObj(state, id), space = viewRoom(state), flat = Math.abs(first.way[2]) > 0.2, box = boxOf(applyPoseToMesh(obj.shape, obj.pose));
  const normal = flat ? [0, 0, 1] : [first.way[0], first.way[1], 0], toward = normal.reduce((sum, n, a) => sum + n * way[a], 0);
  const t = normal.reduce((sum, n, a) => sum + n * (at[a] - from[a]), 0) / toward;
  if (!(t > 0) || !Number.isFinite(t)) return {position: null, leaving: true};
  const go = at.map((n, a) => from[a] + way[a] * t - n);
  if (!flat) go[2] = Math.max(go[2], space.low - box[2][0]);
  const off = [0, 1].map(a => Math.abs((box[a][0] + box[a][1]) / 2 + go[a] - space.mid[a]));
  return {position: go.map((n, a) => obj.pose.position[a] + n), leaving: Math.max(...off) > 0.45 * space.side};
}

function serializeWorkspace(state) {
  return {
    schema: WORKSPACE_SCHEMA,
    selected: state.selected,
    objects: state.objects.map(obj => ({
      id: obj.id,
      label: obj.label,
      shape: cloneShape(obj.shape),
      pose: clonePose(obj.pose),
      stowed: Boolean(obj.stowed),
    })),
  };
}

function validateWorkspaceData(data, isValidMeshObj) {
  if (!data || typeof data !== "object" || data.schema !== WORKSPACE_SCHEMA) return false;
  if (!Array.isArray(data.objects) || data.objects.length < 1 || data.objects.length > WORKSPACE_MAX_OBJECTS) return false;
  const ids = new Set();
  for (const obj of data.objects) {
    if (!obj || typeof obj !== "object") return false;
    if (typeof obj.id !== "string" || !obj.id.trim() || ids.has(obj.id)) return false;
    if (typeof obj.label !== "string" || !obj.label.trim()) return false;
    if (typeof obj.stowed !== "boolean") return false;
    if (!isValidMeshObj(obj.shape)) return false;
    const pose = obj.pose;
    if (!pose || typeof pose !== "object") return false;
    if (!Array.isArray(pose.position) || pose.position.length !== 3 || !pose.position.every(Number.isFinite)) return false;
    if (!Array.isArray(pose.rotation) || pose.rotation.length !== 3 || !pose.rotation.every(Number.isFinite)) return false;
    if (!Number.isFinite(pose.scale) || pose.scale < 0.1 || pose.scale > 10) return false;
    ids.add(obj.id);
  }
  return typeof data.selected === "string" && ids.has(data.selected);
}

function hydrateWorkspace(data) {
  let maxNum = 0;
  for (const obj of data.objects) {
    const match = String(obj.id).match(/^obj-(\d+)$/);
    if (match) maxNum = Math.max(maxNum, Number(match[1]));
  }
  return {
    schema: WORKSPACE_SCHEMA,
    selected: data.selected,
    nextId: Math.max(maxNum + 1, data.objects.length + 1),
    objects: data.objects.map(obj => ({
      id: obj.id,
      label: obj.label,
      shape: cloneShape(obj.shape),
      pose: clonePose(obj.pose),
      stowed: Boolean(obj.stowed),
    })),
    history: [],
  };
}
"""

ROTARY_DIAL_JS = r"""
const ROTARY_DIGITS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"];
const ROTARY_STOPPER_DEG = 35;
const ROTARY_HIT_RATIO = 0.85;

function rotaryTargetSweep(digit) {
  const idx = ROTARY_DIGITS.indexOf(String(digit));
  if (idx < 0) return 0;
  return 55 + idx * 25;
}

function rotaryRestAngle(digit) {
  return ROTARY_STOPPER_DEG - rotaryTargetSweep(digit);
}

function rotaryClampProgress(rawDeltaDeg, targetDeg) {
  if (!Number.isFinite(targetDeg) || targetDeg <= 0) return {angle: 0, ratio: 0, hit: false};
  const safe = Number.isFinite(rawDeltaDeg) ? rawDeltaDeg : 0;
  const angle = Math.max(0, Math.min(targetDeg, safe));
  const ratio = angle / targetDeg;
  return {angle, ratio, hit: ratio >= ROTARY_HIT_RATIO};
}

function unwrapDeltaDeg(prevDeg, curDeg) {
  let delta = curDeg - prevDeg;
  if (delta > 180) delta -= 360;
  if (delta < -180) delta += 360;
  return delta;
}

function bindRotaryDial(root = document) {
  for (const box of root.querySelectorAll("[data-ui-rotary-dial]")) {
    if (box.dataset.uiRotaryBound) continue;
    box.dataset.uiRotaryBound = "true";
    const svg = box.querySelector(".ui-rotary-svg");
    const wheel = box.querySelector("[data-rotary-wheel]");
    const out = box.querySelector("[data-rotary-output]");
    const clearBtn = box.querySelector("[data-rotary-clear]");
    let sequence = "";
    let active = null;

    const showSeq = () => { if (out) out.textContent = sequence || "—"; };
    const commitDigit = digit => {
      sequence = (sequence + String(digit)).slice(-4);
      showSeq();
      box.dispatchEvent(new CustomEvent("ui-rotary-commit", {
        bubbles: true,
        detail: {digit: String(digit), sequence},
      }));
    };
    const angleAt = (clientX, clientY) => {
      const r = svg.getBoundingClientRect();
      return Math.atan2(clientY - (r.top + r.height / 2), clientX - (r.left + r.width / 2)) * 180 / Math.PI;
    };
    const paintAngle = (angle, hit) => {
      if (wheel) wheel.style.setProperty("--ui-rotary-angle", `${angle}deg`);
      box.dataset.rotaryHit = hit ? "true" : "false";
    };
    const release = () => {
      if (!active) return;
      const done = active;
      active = null;
      done.hole.removeAttribute("data-active");
      box.dataset.rotaryReturning = "true";
      paintAngle(0, false);
      if (done.hit) commitDigit(done.digit);
    };

    for (const hole of box.querySelectorAll("[data-rotary-digit]")) {
      hole.addEventListener("pointerdown", event => {
        if (event.button) return;
        event.preventDefault();
        const digit = hole.dataset.rotaryDigit;
        const target = rotaryTargetSweep(digit);
        active = {
          pointerId: event.pointerId,
          hole,
          digit,
          target,
          lastDeg: angleAt(event.clientX, event.clientY),
          accum: 0,
          hit: false,
        };
        delete box.dataset.rotaryReturning;
        hole.dataset.active = "true";
        svg.setPointerCapture?.(event.pointerId);
        paintAngle(0, false);
      });
      hole.addEventListener("keydown", event => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        const digit = hole.dataset.rotaryDigit;
        const target = rotaryTargetSweep(digit);
        delete box.dataset.rotaryReturning;
        hole.dataset.active = "true";
        paintAngle(target, true);
        setTimeout(() => {
          hole.removeAttribute("data-active");
          box.dataset.rotaryReturning = "true";
          paintAngle(0, false);
          commitDigit(digit);
        }, 90);
      });
    }
    svg.addEventListener("pointermove", event => {
      if (!active || event.pointerId !== active.pointerId) return;
      const cur = angleAt(event.clientX, event.clientY);
      active.accum += unwrapDeltaDeg(active.lastDeg, cur);
      active.lastDeg = cur;
      const progress = rotaryClampProgress(active.accum, active.target);
      active.hit = progress.hit;
      paintAngle(progress.angle, progress.hit);
    });
    for (const kind of ["pointerup", "pointercancel", "lostpointercapture"]) {
      svg.addEventListener(kind, event => {
        if (active && event.pointerId === active.pointerId) release();
      });
    }
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        sequence = "";
        showSeq();
      });
    }
    showSeq();
  }
}
"""


def rotary_dial_html(
    id_prefix: str = "model-rotary",
    *,
    label: str = "黒電話式 回転ダイヤル",
    apply_label: str = "角度へ適用 (°)",
    clear_label: str = "クリア",
    hint: str = "数字の穴をストッパーまで時計回りに回して離すと確定します。",
) -> str:
    """Render an accessible inline-SVG rotary dial with spring return and stopper hit detection."""
    cx, cy, radius, hole_r = 110.0, 110.0, 74.0, 15.0
    printed = []
    holes = []
    for idx, digit in enumerate(ROTARY_DIAL_DIGITS):
        sweep = ROTARY_BASE_SWEEP_DEG + idx * ROTARY_STEP_DEG
        rest_deg = ROTARY_STOPPER_DEG - sweep
        rad = math.radians(rest_deg)
        hx = cx + radius * math.cos(rad)
        hy = cy + radius * math.sin(rad)
        printed.append(
            f'<text class="ui-rotary-number" x="{hx:.2f}" y="{hy:.2f}">{digit}</text>'
        )
        aria = html.escape(f"ダイヤル {digit}", quote=True)
        holes.append(
            f'<g class="ui-rotary-hole" role="button" tabindex="0" data-rotary-digit="{digit}" aria-label="{aria}">'
            f'<circle cx="{hx:.2f}" cy="{hy:.2f}" r="{hole_r:.1f}"></circle></g>'
        )
    stop_rad = math.radians(ROTARY_STOPPER_DEG - 10)
    sx0 = cx + 52.0 * math.cos(stop_rad)
    sy0 = cy + 52.0 * math.sin(stop_rad)
    sx1 = cx + 98.0 * math.cos(stop_rad)
    sy1 = cy + 98.0 * math.sin(stop_rad)
    stop_rad2 = math.radians(ROTARY_STOPPER_DEG - 3)
    sx2 = cx + 98.0 * math.cos(stop_rad2)
    sy2 = cy + 98.0 * math.sin(stop_rad2)
    sx3 = cx + 52.0 * math.cos(stop_rad2)
    sy3 = cy + 52.0 * math.sin(stop_rad2)
    esc_label = html.escape(label, quote=True)
    esc_apply = html.escape(apply_label, quote=True)
    esc_clear = html.escape(clear_label, quote=True)
    esc_hint = html.escape(hint, quote=False)
    esc_prefix = html.escape(id_prefix, quote=True)
    return (
        f'<div class="ui-rotary-dial" data-ui-rotary-dial id="{esc_prefix}">'
        f'<svg class="ui-rotary-svg" viewBox="0 0 220 220" role="group" aria-label="{esc_label}">'
        f'<circle class="ui-rotary-plate" cx="110" cy="110" r="102"></circle>'
        f'<circle class="ui-rotary-hub" cx="110" cy="110" r="44"></circle>'
        f'{"".join(printed)}'
        f'<g class="ui-rotary-wheel" data-rotary-wheel>{"".join(holes)}</g>'
        f'<path class="ui-rotary-stopper" data-rotary-stopper '
        f'd="M{sx0:.2f},{sy0:.2f} L{sx1:.2f},{sy1:.2f} L{sx2:.2f},{sy2:.2f} L{sx3:.2f},{sy3:.2f} Z"></path>'
        f'</svg>'
        f'<div class="ui-rotary-bar">'
        f'<output class="ui-rotary-out" id="{esc_prefix}-out" data-rotary-output>—</output>'
        f'<button type="button" class="ui-button" id="{esc_prefix}-apply" data-rotary-apply>{esc_apply}</button>'
        f'<button type="button" class="ui-button" id="{esc_prefix}-clear" data-rotary-clear>{esc_clear}</button>'
        f'</div>'
        f'<p class="ui-rotary-hint">{esc_hint}</p>'
        f'</div>'
    )


def workspace_stage_html(words: dict[str, str], phrases: list[str]) -> str:
    """Render the interactive spatial pad, PSWB dials, command bar, and rotary dial."""
    from pswlib.controls import dial_html

    esc = {k: html.escape(v, quote=True) for k, v in words.items()}
    yaw_dial = dial_html(
        "model-yaw",
        minimum=-180,
        maximum=180,
        step=5,
        value=0,
        label=words["dial_yaw"],
        attrs='id="model-yaw"',
    )
    scale_dial = dial_html(
        "model-scale",
        minimum=0.25,
        maximum=3,
        step=0.05,
        value=1,
        label=words["dial_scale"],
        attrs='id="model-scale"',
    )
    rotary = rotary_dial_html(
        "model-rotary",
        label=words["rotary_summary"],
        apply_label=words["rotary_apply"],
        clear_label=words["rotary_clear"],
        hint=words["rotary_hint"],
    )
    grid_lines = "".join(
        f'<line class="ui-model-grid" x1="{v}" y1="-7" x2="{v}" y2="7"></line>'
        f'<line class="ui-model-grid" x1="-7" y1="{v}" x2="7" y2="{v}"></line>'
        for v in (-4, -2, 2, 4)
    )
    return (
        '<div class="ui-model-workspace-box" id="model-workspace-box">'
        '<div class="ui-model-ws-head">'
        f'<span class="ui-model-ws-title">{esc["ws_title"]}</span>'
        '<output id="model-pose-summary" class="ui-model-pose-out"></output>'
        '</div>'
        '<div class="ui-model-ws-actions">'
        f'<button type="button" class="ui-button" id="model-add-obj">{esc["ws_add"]}</button>'
        f'<button type="button" class="ui-button" id="model-stow">{esc["ws_stow"]}</button>'
        f'<button type="button" class="ui-button" id="model-recall" disabled>{esc["ws_recall"]}</button>'
        f'<button type="button" class="ui-button" id="model-undo" disabled>{esc["ws_undo"]}</button>'
        f'<button type="button" class="ui-button" id="model-redo" disabled>{esc["ws_redo"]}</button>'
        f'<button type="button" class="ui-button" id="model-reset-pose">{esc["ws_reset"]}</button>'
        '</div>'
        '<div class="ui-model-stage-wrap">'
        f'<svg id="model-stage" viewBox="-10 -10 20 20" role="group" aria-label="{esc["ws_stage_label"]}">'
        '<rect class="ui-model-stow-rim" x="-9.6" y="-9.6" width="19.2" height="19.2" rx="1.2"></rect>'
        f'<text class="ui-model-rim-label" x="0" y="-8.2">{esc["ws_rim_label"]}</text>'
        '<rect class="ui-model-floor" x="-7" y="-7" width="14" height="14" rx=".4"></rect>'
        f'{grid_lines}'
        '<line class="ui-model-axis" x1="-7" y1="0" x2="7" y2="0"></line>'
        '<line class="ui-model-axis" x1="0" y1="-7" x2="0" y2="7"></line>'
        '<g id="model-stage-objects"></g>'
        '</svg>'
        '</div>'
        f'<div id="model-stowed" class="ui-model-stowed" role="region" aria-label="{esc["ws_stowed_label"]}" hidden></div>'
        '<div class="ui-model-dials">'
        f'<label class="ui-model-dial-item" for="model-yaw">{yaw_dial}'
        f'<span>{esc["dial_yaw"]}</span><output id="model-yaw-out" class="ui-model-dial-val">0°</output></label>'
        f'<label class="ui-model-dial-item" for="model-scale">{scale_dial}'
        f'<span>{esc["dial_scale"]}</span><output id="model-scale-out" class="ui-model-dial-val">1×</output></label>'
        '</div>'
        '<form id="model-cmd-form" class="ui-model-cmd-form">'
        f'<label for="model-cmd">{esc["cmd_label"]}</label>'
        f'<input id="model-cmd" class="ui-input" type="text" placeholder="{esc["cmd_placeholder"]}" autocomplete="off" enterkeyhint="send" list="model-phrases">'
        '<datalist id="model-phrases">' + "".join(f'<option value="{html.escape(phrase, quote=True)}">' for phrase in phrases) + '</datalist>'
        f'<button type="submit" class="ui-button" id="model-cmd-run">{esc["cmd_run"]}</button>'
        '</form>'
        f'<details id="model-rotary-panel"><summary>{esc["rotary_summary"]}</summary>{rotary}</details>'
        '</div>'
    )
