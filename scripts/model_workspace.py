"""Reusable spatial workspace state engine for 3D Studio.

Separates four responsibilities:
1. Local object shape (immutable ``mesh3d`` coordinates).
2. Workspace state (pose, stowed/recall preservation, undo history, single source of truth).
3. Input adapters (a hand on the 3D view and, as a view from above, on the floor pad through PSWB ``hand.js``, PSWB ``dial_html`` knobs and ``rotary_dial_html``,
   text/voice-precursor commands). A hand is a ray into the workspace (``pickObject`` / ``followRay``), on the page's 3D view and in a real room (``roomFrame`` / ``roomSight``) alike.
4. Presentation (SVG floor pad, stowed tray, Plotly ``mesh3d`` host in ``scripts/model_studio.py``).

``WORKSPACE_JS`` keeps its state/math functions pure so
they can be unit-tested in Node without DOM globals and reused by future AR/voice adapters.
"""
from __future__ import annotations

import html

WORKSPACE_CSS = """
.ui-model-workspace-box{display:grid;gap:.5rem;margin-top:.75rem;padding:.65rem;min-width:0;box-sizing:border-box}
.ui-model-voice{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem;margin-top:.5rem;padding:.5rem;min-width:0;box-sizing:border-box}
.ui-model-voice[data-on]{position:sticky;top:8px;bottom:72px;z-index:3;border-color:var(--ui-accent,#c2410c);background:var(--ui-bg,Canvas)}
.ui-model-voice .ui-button{min-height:44px;max-width:100%;white-space:normal;overflow-wrap:anywhere}
.ui-model-voice output{flex:1 1 8rem;min-width:0;overflow-wrap:anywhere}
.ui-model-voice output:empty{display:none}
.ui-model-voice small{flex:1 1 100%;color:var(--ui-muted,inherit)}
.ui-model-ws-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.4rem;min-width:0}
.ui-model-ws-title{font-weight:600;font-size:1.1rem;margin:0}
.ui-model-workspace-box>h3{font-size:1rem;margin:var(--ui-space) 0 0}
/* 📏 What these lines say changes while the pad below them is held, so they keep their height: a line more or less would move the floor under the finger. */
.ui-model-pose-out{flex:1 0 100%;min-width:0;min-height:1.6em;font-family:var(--ui-font-mono);font-size:.82rem;color:var(--ui-muted,inherit);white-space:nowrap;overflow-x:auto;scrollbar-width:none}
.ui-model-ws-actions{display:flex;flex-wrap:wrap;gap:.35rem;min-width:0}
.ui-model-ws-actions[hidden]{display:none}
.ui-model-ws-actions>output{flex:1 0 100%;min-width:0;min-height:3.2em;font-size:.85rem;overflow-wrap:anywhere}
.ui-model-ws-actions .ui-button{min-height:44px;padding:.25rem .55rem;font-size:.85rem;white-space:normal;overflow-wrap:anywhere}
.ui-model-stage-wrap{position:relative;width:100%;max-width:360px;margin-inline:auto;min-width:0}
#model-stage{display:block;width:100%;height:auto;aspect-ratio:1/1;border:1px solid var(--ui-border,#8888);border-radius:var(--ui-radius,8px);background:var(--ui-bg,transparent);touch-action:none;user-select:none;-webkit-user-select:none;cursor:grab}
#model-stage[data-dragging="true"]{cursor:grabbing}
#model-stage[data-stow-armed="true"] .ui-model-stow-rim{stroke:var(--ui-accent,#c2410c);fill:color-mix(in srgb,var(--ui-accent,#c2410c) 14%,transparent)}
.ui-model-stow-rim{fill:color-mix(in srgb,var(--ui-border,#888) 12%,transparent);stroke:var(--ui-border,#888);stroke-width:.12;stroke-dasharray:.4 .3}
.ui-model-floor{fill:var(--ui-panel,transparent);stroke:var(--ui-border,#888);stroke-width:.14}
.ui-model-marker-point{fill:var(--ui-accent,#c2410c);stroke:var(--ui-bg,Canvas);stroke-width:.18;pointer-events:none}
.ui-model-marker-controls{display:flex;flex-wrap:wrap;gap:.35rem;align-items:center;min-width:0}
.ui-model-marker-controls .ui-button{max-width:100%;white-space:normal;overflow-wrap:anywhere}
.ui-model-marker-controls output{flex:1 1 100%;overflow-wrap:anywhere}
.ui-model-marker-note{display:block;margin-block:.35rem;color:var(--ui-muted,inherit)}
#model-room-over{display:grid;align-content:end;gap:.5rem;padding:.75rem;box-sizing:border-box}
#model-room-over[hidden]{display:none}
#model-room-over>*{background:var(--ui-bg,Canvas);color:var(--ui-fg,CanvasText);border-radius:var(--ui-radius,8px);padding:.5rem;margin:0}
#model-room-over .ui-button{min-height:44px}
/* 🕶️ One line for each row of buttons, swiped sideways: the room behind them stays in sight. */
#model-room-over{gap:.25rem}
#model-room-over .ui-model-ws-actions:not([hidden]){display:flex;flex-wrap:nowrap;align-items:center;overflow-x:auto;min-width:0;padding:.25rem .5rem}
#model-room-over .ui-model-ws-actions>*{flex:0 0 auto}
/* Keep the live message visible without consuming another bottom control row.
   A compact mask lives in the existing action row; the room stays visible. */
#model-room-over #model-status{position:absolute;top:max(.75rem,env(safe-area-inset-top));left:.75rem;right:.75rem}
#model-room-over #model-voice{gap:.25rem}
#model-room-over #model-next-how{display:none}
.ui-model-grid{stroke:color-mix(in srgb,var(--ui-border,#888) 45%,transparent);stroke-width:.06}
.ui-model-axis{stroke:color-mix(in srgb,var(--ui-muted,#888) 70%,transparent);stroke-width:.09}
.ui-model-rim-label{font-size:.72px;fill:var(--ui-muted,#666);text-anchor:middle;pointer-events:none}
.ui-model-obj{cursor:grab}
.ui-model-obj polygon,.ui-model-obj polyline{fill:color-mix(in srgb,var(--ui-muted,#64748b) 30%,transparent);stroke:var(--ui-muted,#475569);stroke-width:.18;stroke-linejoin:round}
.ui-model-obj[data-selected="true"] polygon,.ui-model-obj[data-selected="true"] polyline{fill:color-mix(in srgb,var(--ui-accent,#3b82a0) 35%,transparent);stroke:var(--ui-accent,#3b82a0);stroke-width:.26}
.ui-model-was{fill:none;stroke:var(--ui-muted,#475569);stroke-width:.14;stroke-dasharray:.5 .4;stroke-linejoin:round;pointer-events:none}
.ui-model-trim{pointer-events:none}
#model-next{flex:1 0 100%}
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
#model-rotary-panel>[data-dial]{display:grid;justify-items:center;margin-top:.5rem}
#model-rotary-panel>[hidden]{display:none}
@media(max-width:420px){
  .ui-model-stage-wrap{max-width:100%}
  .ui-model-workspace-box .ui-model-ws-actions:not([hidden]){display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.5rem}
  .ui-model-workspace-box .ui-model-ws-actions> :is(output,.ui-model-dial-item,#model-next){grid-column:1/-1}
  .ui-model-workspace-box .ui-model-ws-actions .ui-button{width:100%}
}
"""

WORKSPACE_JS = r"""
const WORKSPACE_SCHEMA = "model-workspace/1";
const WORKSPACE_MAX_OBJECTS = 6;
const WORKSPACE_MAX_ROOM_OBJECTS = 16;
const maxObjects = state => state.room ? WORKSPACE_MAX_ROOM_OBJECTS : WORKSPACE_MAX_OBJECTS;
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

const KINDS = ["pan", "food", "spoon", "bag", "bell", "salt", "oil", "pouch", "bowl", "dish"];   // 🍳 what a thing is for; food changes by the seconds of fire it has had
// What such a thing holds beside its shape, and what may stand there: the heat, 🧂 pinches and 🍳 tosses of food, how far
// a 🥚 is beaten (0: in its shell), the 🔥 level and the 🫗 oil (1 to 3) of a pan, how far a 🤐 pouch is closed,
// and of a 🍽️ plate the meal on it, the colours of its food and how many bites are left.
const SALT_MOST = 9, CRACKED = 0.1, wholeTo = (n, most) => Number.isInteger(n) && n >= 1 && n <= most;
const BITES = 3, HOLDS = {heat: ["food", n => Number.isFinite(n) && n >= 0 && n <= 60], salt: ["food", n => wholeTo(n, SALT_MOST)], toss: ["food", n => wholeTo(n, 9)], beat: ["food", n => Number.isFinite(n) && n >= 0 && n <= 1], flame: ["pan", n => wholeTo(n, 3)], oil: ["pan", n => n === true || wholeTo(n, 3)], zip: ["pouch", n => Number.isFinite(n) && n >= 0 && n <= 1],
  meal: ["dish", name => typeof name === "string" && Boolean(name.trim()) && name.length <= 40], fill: ["dish", all => Array.isArray(all) && all.length > 0 && all.length <= 8 && all.every(one => /^#[0-9a-f]{6}$/i.test(one))], left: ["dish", n => wholeTo(n, BITES)]};
const defaultPose = () => ({position: [0, 0, 0], rotation: [0, 0, 0], scale: 1});
const clonePose = pose => ({
  position: [pose.position[0], pose.position[1], pose.position[2]],
  rotation: [pose.rotation[0], pose.rotation[1], pose.rotation[2]],
  scale: pose.scale,
});
// ☎️ A virtual tool is an object that carries a dial or a capability of its own, never a sound or gesture session. 🎨 A piece of furniture has a colour of its own.
const carried = obj => ({...obj.dial && obj.kind !== "bell" ? {dial: obj.dial, value: obj.value ?? ""} : {}, ...obj.paint ? {paint: obj.paint} : {}, ...KINDS.includes(obj.kind) ? {kind: obj.kind, ...obj.kind === "food" ? {heat: 0} : obj.kind === "pouch" ? {zip: 0} : {}, ...Object.fromEntries(Object.keys(HOLDS).filter(key => HOLDS[key][0] === obj.kind && obj[key] !== undefined).map(key => [key, obj[key] === true ? 2 : obj[key]]))} : {}});
// 🏠 What belongs to the whole floor: walls ``half`` a side away from its middle, in ``unit``, and 🧩 whether what is put down settles on the squares.
const floorOf = state => ({...state.room ? {room: {half: state.room.half, unit: state.room.unit}} : {}, ...state.grid ? {grid: true} : {}, ...state.away && Object.keys(state.away).length ? {away: state.away} : {}});
// 🚪 The other places, each left as it stood: ``away`` holds what a floor holds, by the place's name. It is never changed, only put in or taken out, so every step back may share it.
// What a floor is can be seen on it: no walls is the 🧊 bench, a pan makes the 🍳 kitchen, a hanging bag the 🥊 gym, and any other room is 🏠 home.
const PLACES = ["bench", "home", "kitchen", "gym"];
const placeOf = state => !state.room ? "bench" : state.objects.some(o => o.kind === "pan") ? "kitchen" : state.objects.some(o => o.kind === "bag") ? "gym" : "home";
const floorHalf = state => state.room?.half ?? WORKSPACE_FLOOR_HALF;
const validRoom = room => room && !Array.isArray(room) && typeof room === "object" &&
  Object.keys(room).length === 2 && Number.isFinite(room.half) && room.half >= 0.5 &&
  room.half <= WORKSPACE_POS_LIMIT && ["mm", "cm", "m"].includes(room.unit);
const gridStep = state => roundNum(floorHalf(state) / 14);
const enters = (dial, value) => typeof value === "string" && value.length <= 40 && [...value].every(symbol => dial.includes(symbol));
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
    ...floorOf(state),
    objects: state.objects.map(obj => ({
      id: obj.id,
      label: obj.label,
      shape: cloneShape(obj.shape),
      pose: clonePose(obj.pose),
      stowed: Boolean(obj.stowed),
      ...carried(obj),
    })),
  };
}

function pushHistory(state) {
  const next = state.history.slice(-(WORKSPACE_MAX_HISTORY - 1));
  next.push(snapshotWorkspace(state));
  return next;
}

// One domain stack is the authority for native and common controls. A two-step request is atomic.
function stepWorkspaceHistory(state, type, count = 1) {
  if (!["undo", "redo"].includes(type) || ![1, 2].includes(count)) return {ok: false, state, errorKey: "bad_op"};
  const available = type === "undo" ? state.history.length : (state.future?.length ?? 0);
  if (available < count) return {ok: false, state, errorKey: type === "undo" ? "no_undo" : "no_redo"};
  let result = {state};
  for (let n = 0; n < count; n++) result = applyWorkspaceOp(result.state, {type});
  return result;
}

// The caller owns a single RAM-only checkpoint from snapshotWorkspace, never an imported or saved record.
function restoreWorkspaceSnapshot(state, held) {
  const snap = snapshotWorkspace(held);
  if (JSON.stringify(snap) === JSON.stringify(snapshotWorkspace(state))) return {ok: true, state, messageKey: "restored", detail: {}};
  return {ok: true, state: {schema: WORKSPACE_SCHEMA, ...snap, history: pushHistory(state)}, messageKey: "restored", detail: {}};
}

const findObj = (state, id) => state.objects.find(o => o.id === (id ?? state.selected));

const TOUCH = 0.001;   // closer than positions are rounded: touching, not in each other
const overlap = (a, b) => a.every(([low, high], axis) => low < b[axis][1] - TOUCH && b[axis][0] < high - TOUCH);
const standing = (state, but, kind) => {
  // Food can pass into a pouch or a bowl; unrelated furniture and tools cannot pass through its occupied space.
  const food = but !== undefined && findObj(state, but)?.kind === "food";
  return state.objects.filter(o => !o.stowed && o.id !== but && !(food && (o.kind === "pouch" || o.kind === "bowl")) && (!kind || o.kind !== kind)).map(o => boxOf(applyPoseToMesh(o.shape, o.pose)));
};

// 🪑 A small thing in a room stands on furniture too. Furniture is what is for nothing else; its top bears a thing where it is flat and the highest of it.
const SMALL = 0.45, sizeOf = obj => boxOf(applyPoseToMesh(obj.shape, obj.pose));
const small = obj => (!obj.kind || obj.kind === "dish") && sizeOf(obj).every(([low, high]) => high - low <= SMALL + TOUCH);
const bearers = (state, id) => state.objects.filter(o => !o.kind && !o.stowed && o.id !== id && !small(o));
function bears(under, obj) {
  const box = sizeOf(under), [x, y] = sizeOf(obj).slice(0, 2).map(([low, high]) => (low + high) / 2);
  const met = pickObject({objects: [{...under, stowed: false}]}, [{from: [x, y, box[2][1] + 1], way: [0, 0, -1]}]);
  return Boolean(met) && box[2][1] - met.at[2] < .005;
}
/** What a small thing is above, and how high it has to be there: on top of all it would touch, else on the floor. Only furniture bears it there. */
function perch(state, obj) {
  const box = sizeOf(obj), under = state.objects.filter(o => !o.stowed && o.id !== obj.id).map(one => [one, sizeOf(one)]).filter(([, other]) => [0, 1].every(a => box[a][0] < other[a][1] - TOUCH && other[a][0] < box[a][1] - TOUCH));
  const top = Math.max(0, ...under.map(([, other]) => other[2][1]));
  return {height: roundNum(top + obj.pose.position[2] - box[2][0]), firm: !top || under.some(([one, other]) => !one.kind && !small(one) && other[2][1] === top && bears(one, obj))};
}
const ridersOf = (state, under) => under.kind || small(under) || !state.room ? [] : state.objects.filter(o => o.id !== under.id && o.stowed === under.stowed && small(o) && Math.abs(sizeOf(o)[2][0] - sizeOf(under)[2][1]) < 2 * TOUCH && bears(under, o));
/** Where a thing that is brought in stands: on ``under``, else on the lowest furniture that has room for it, else on the floor. Null on ``under`` when that is full. */
function settleIn(state, obj, under) {
  const around = [[0, 0], ...[.45, .75].flatMap(far => [0, 1, 2, 3, 4, 5, 6, 7].map(n => [far * Math.cos(n * Math.PI / 4), far * Math.sin(n * Math.PI / 4)]))];
  for (const one of under ? [under] : bearers(state, obj.id).sort((a, b) => sizeOf(a)[2][1] - sizeOf(b)[2][1])) {
    const top = sizeOf(one), mine = sizeOf(obj), others = standing(state, obj.id);
    for (const [x, y] of around) {
      const to = [x, y].map((n, a) => (top[a][0] + top[a][1]) / 2 + n * Math.max(0, (top[a][1] - top[a][0] - mine[a][1] + mine[a][0]) / 2)), position = [...to, top[2][1]].map((n, a) => roundNum(obj.pose.position[a] + n - (a < 2 ? (mine[a][0] + mine[a][1]) / 2 : mine[2][0])));
      const there = {...obj, pose: {...obj.pose, position}}, box = sizeOf(there);
      if (bears(one, there) && !others.some(other => overlap(box, other))) return position;
    }
  }
  return under ? null : freeSpot(state, {...obj, pose: {...obj.pose, position: [obj.pose.position[0], obj.pose.position[1], roundNum(obj.pose.position[2] - sizeOf(obj)[2][0])]}});
}

/** Room poses stay inside their authored walls and do not interpenetrate.
 * The existing AABB/TOUCH convention is conservative, not a new mesh collision engine. */
function validRoomLayout(state) {
  const {half} = state.room, pan = panOf(state), bowl = bowlOf(state), mixed = inBowl(state, bowl);
  const all = state.objects.map(obj => ({obj, box: boxOf(applyPoseToMesh(obj.shape, obj.pose))}));
  const active = all.filter(({obj}) => !obj.stowed);
  // Only the active pan and cooking items at that pan may touch. The same
  // food, spoon or pan elsewhere must obey the ordinary room occupancy rule.
  const atPan = obj => pan && (obj.kind === "food" || obj.kind === "spoon") &&
    Math.hypot(obj.pose.position[0] - pan.at[0], obj.pose.position[1] - pan.at[1]) <
      (obj.kind === "spoon" ? 1.3 : 1) * pan.r;
  const cookingContact = (a, b) => a.kind === "pouch" && b.kind === "food" || b.kind === "pouch" && a.kind === "food" || pan && (
    a.id === pan.id && atPan(b) || b.id === pan.id && atPan(a) ||
    atPan(a) && atPan(b) && (a.kind === "food" || b.kind === "food")) ||
    [[a, b], [b, a]].some(([one, other]) => bowl && one.id === bowl.id && (other.kind === "food" || other.kind === "spoon") || mixed.includes(one) && (mixed.includes(other) || other.kind === "spoon")) ||
    a.kind === "food" && b.kind === "food" && pouches(state).some(pouch => { const kept = inPouch(state, pouch); return kept.includes(a) && kept.includes(b); });
  return all.every(({box}) => box.slice(0, 2).every(([lo, hi]) => lo >= -half - TOUCH && hi <= half + TOUCH) &&
    box[2][0] >= -TOUCH) && active.every(({obj, box}, i) => active.slice(i + 1).every(other =>
      !overlap(box, other.box) || cookingContact(obj, other.obj)));
}
function keepInside(state) {
  for (const obj of state.objects) if (!obj.stowed) {
    const box = boxOf(applyPoseToMesh(obj.shape, obj.pose)), {half} = state.room;
    // Reject a shape that cannot fit. Never silently shrink or penetrate the walls.
    if (box.slice(0, 2).some(([lo, hi]) => hi - lo > 2 * half + TOUCH)) return false;
    const by = [0, 1].map(a => Math.max(0, -half - box[a][0]) + Math.min(0, half - box[a][1]));
    obj.pose.position = [...by, Math.max(0, -box[2][0])].map((n, a) => roundNum(obj.pose.position[a] + n));
  }
  return true;
}

/** The free place nearest to where the object stands, in steps of the squares; where there is none it stays. */
function freeSpot(state, obj) {
  const box = boxOf(applyPoseToMesh(obj.shape, obj.pose)), others = standing(state, obj.id), {half} = state.room, step = gridStep(state), steps = [];
  for (let a = -28; a <= 28; a++) for (let b = -28; b <= 28; b++) steps.push([a * step, b * step]);
  const go = steps.sort((a, b) => Math.hypot(...a) - Math.hypot(...b)).find(go => {
    const moved = box.map(([low, high], a) => [low + (go[a] ?? 0), high + (go[a] ?? 0)]);
    return [0, 1].every(a => moved[a][0] >= -half - 1e-6 && moved[a][1] <= half + 1e-6) && !others.some(other => overlap(moved, other));
  }) ?? [0, 0];
  return obj.pose.position.map((n, a) => roundNum(n + (go[a] ?? 0)));
}

// 🍳 The pan on the floor: its middle, the radius food has to be within, and the height of its bottom.
const PAN_R = 0.12, PAN_FLOOR = 0.015, FIRE = {warm: 4, done: 10, burnt: 25};
function panOf(state) {
  const pan = state.objects.find(o => o.kind === "pan" && !o.stowed);
  return pan && {id: pan.id, at: pan.pose.position.slice(0, 2), r: PAN_R * pan.pose.scale, floor: pan.pose.position[2] + PAN_FLOOR * pan.pose.scale};
}
const restsIn = (o, {at, r}) => Math.hypot(o.pose.position[0] - at[0], o.pose.position[1] - at[1]) < r;
const inPan = (state, pan = panOf(state)) => { const mixed = pan ? inBowl(state) : []; return pan ? state.objects.filter(o => o.kind === "food" && !o.stowed && restsIn(o, pan) && !mixed.includes(o)) : []; };   // not what a bowl holds above it
// 🥣 The bowl, the same way. What is in it goes with it; an egg that lands in it, or in the pan, is out of its shell.
const BOWL = {r: 0.08, floor: 0.008};
const vessel = bowl => bowl && {id: bowl.id, at: bowl.pose.position.slice(0, 2), r: BOWL.r * bowl.pose.scale, floor: bowl.pose.position[2] + BOWL.floor * bowl.pose.scale, stowed: bowl.stowed};
const bowlOf = state => vessel(state.objects.find(o => o.kind === "bowl" && !o.stowed));
const inBowl = (state, bowl = bowlOf(state)) => bowl ? state.objects.filter(o => o.kind === "food" && o.stowed === bowl.stowed && restsIn(o, bowl) && Math.abs(o.pose.position[2] - bowl.floor) < 0.006) : [];
const crack = obj => { if (obj.beat !== undefined) obj.beat = Math.max(obj.beat, CRACKED); };
function bowlSpot(state, obj, bowl) {
  const n = inBowl(state, bowl).filter(o => o.id !== obj.id).length, out = n ? .4 * bowl.r : 0;
  return [bowl.at[0] + out * Math.cos(n * 2.4), bowl.at[1] + out * Math.sin(n * 2.4), bowl.floor].map(v => roundNum(v));
}
/** The place in the pan nearest to where it comes from that is not taken; in a full pan, on top of the rest. */
function panSpot(state, obj, pan) {
  const from = obj.pose.position, others = inPan(state, pan).filter(o => o.id !== obj.id), size = o => { const box = boxOf(applyPoseToMesh(o.shape, o.pose)); return Math.max(box[0][1] - box[0][0], box[1][1] - box[1][0]) / 2; };
  const spots = [[0, 0], ...[0, 1, 2, 3, 4, 5, 6, 7].map(n => [Math.cos(n * Math.PI / 4), Math.sin(n * Math.PI / 4)].map(v => v * .6 * pan.r))].map(([x, y]) => [pan.at[0] + x, pan.at[1] + y])
    .sort((a, b) => Math.hypot(a[0] - from[0], a[1] - from[1]) - Math.hypot(b[0] - from[0], b[1] - from[1]));
  const free = spots.find(spot => others.every(o => Math.hypot(o.pose.position[0] - spot[0], o.pose.position[1] - spot[1]) >= size(o) + size(obj) - TOUCH));
  return [...(free ?? pan.at), pan.floor + (free ? 0 : 0.03)].map(n => roundNum(n));
}
/** 🔥 ``seconds`` more of fire for the food in the pan, half as strong on low and twice on high. Stirred food heats twice as fast and does not burn; the more oil, the slower it burns. */
function cookStep(state, seconds, stirred) {
  const pan = panOf(state), ids = new Set(inPan(state, pan).map(o => o.id)), {flame = 2, oil} = pan ? findObj(state, pan.id) : {}, by = seconds * 2 ** (flame - 2);
  const warmed = was => stirred ? Math.max(was, Math.min(FIRE.burnt - 1, was + 2 * by)) : oil ? was + Math.min(by, Math.max(0, FIRE.done - was)) + Math.max(0, by - Math.max(0, FIRE.done - was)) / (1 + oil / 2) : was + by;
  return !ids.size ? state : {...state, objects: state.objects.map(o => !ids.has(o.id) ? o : {...o, heat: roundNum(Math.min(60, warmed(o.heat ?? 0)))})};
}
/** 🥄 The food in the pan goes round with the spoon. */
function swirl(state, degrees) {
  const pan = panOf(state), ids = new Set(inPan(state, pan).map(o => o.id)), c = Math.cos(degrees * Math.PI / 180), s = Math.sin(degrees * Math.PI / 180);
  if (!ids.size) return state;
  const next = {...state, objects: state.objects.map(o => {
    if (!ids.has(o.id)) return o;
    const [x, y] = [0, 1].map(a => o.pose.position[a] - pan.at[a]);
    return {...o, pose: {...o.pose, position: [pan.at[0] + c * x - s * y, pan.at[1] + s * x + c * y, o.pose.position[2]], rotation: [o.pose.rotation[0], o.pose.rotation[1], wrapDeg(o.pose.rotation[2] + degrees)]}};
  })};
  return !state.room || validRoomLayout(next) ? next : state;
}
const fireStage = heat => heat >= FIRE.burnt ? "burnt" : heat >= FIRE.done ? "done" : heat >= FIRE.warm ? "warm" : "raw";
const mixPaint = (a, b, part) => "#" + [1, 3, 5].map(at => Math.round(parseInt(a.slice(at, at + 2), 16) * (1 - part) + parseInt(b.slice(at, at + 2), 16) * part).toString(16).padStart(2, "0")).join("");
/** Its own colour, browner the longer it is on the fire, and dark once it is burnt. */
const cookedPaint = obj => obj.kind !== "food" || !obj.heat ? obj.paint : obj.heat >= FIRE.burnt ? mixPaint("#8a5a2b", "#241a14", Math.min(1, (obj.heat - FIRE.burnt) / 10)) : mixPaint(obj.paint, "#8a5a2b", .6 * Math.min(1, obj.heat / FIRE.done));
const scatter = (n, [x, y], r) => [x + r * Math.sqrt((n * .618) % 1) * Math.cos(n * 2.4), y + r * Math.sqrt((n * .618) % 1) * Math.sin(n * 2.4)];
const slab = ([x, y, z], [w, d, h]) => ({x: [-1, 1, 1, -1, -1, 1, 1, -1].map(n => x + n * w / 2), y: [-1, -1, 1, 1, -1, -1, 1, 1].map(n => y + n * d / 2), z: [0, 0, 0, 0, 1, 1, 1, 1].map(n => z + n * h),
  i: [0, 0, 4, 4, 0, 0, 1, 1, 2, 2, 3, 3], j: [2, 3, 5, 6, 1, 5, 2, 6, 3, 7, 0, 4], k: [1, 2, 6, 7, 5, 4, 6, 5, 7, 6, 4, 7]});
const joined = list => list.reduce((all, one) => { const at = all.x.length; for (const key of ["x", "y", "z"]) all[key].push(...one[key]); for (const key of ["i", "j", "k"]) all[key].push(...one[key].map(n => n + at)); return all; }, {type: "mesh3d", x: [], y: [], z: [], i: [], j: [], k: []});
const coin = (r, h, z = 0) => { const turn = Array.from({length: 24}, (_, n) => n * Math.PI / 12), rim = turn.length, next = n => (n + 1) % rim;
  return {type: "mesh3d", x: [0, 1].flatMap(() => [...turn.map(a => r * Math.cos(a)), 0]), y: [0, 1].flatMap(() => [...turn.map(a => r * Math.sin(a)), 0]), z: [0, 1].flatMap(up => Array(rim + 1).fill(z + up * h)),
    i: turn.flatMap((_, n) => [rim, 2 * rim + 1, n, n]), j: turn.flatMap((_, n) => [next(n), rim + 1 + n, next(n), rim + 1 + next(n)]), k: turn.flatMap((_, n) => [n, rim + 1 + next(n), rim + 1 + next(n), rim + 1 + n])}; };
/** 🥚 How a thing is seen: an egg out of its shell lies flat and grows yellow as it is beaten, and is in pieces once tossed. Its own shape is not changed. */
const dressed = obj => !(obj.beat > 0) ? obj : {...obj, paint: mixPaint("#f6efd9", "#f2c230", obj.beat), shape: obj.toss ? joined(Array.from({length: 18}, (_, n) => slab([...scatter(n + 1, [0, 0], .065), .004 * (n % 3)], [.018, .014, .006]))) : coin(.05, .006)};
const nameOf = obj => obj.label.replace(/ \d+$/, "").split(" ").at(-1);
/** 🍽️ The first of ``recipes`` whose food, and no other, is in the pan and done, and has been tossed as often as it asks. */
function dishOf(state, recipes) {
  const food = inPan(state), names = food.map(nameOf);
  return food.length && food.every(o => fireStage(o.heat ?? 0) === "done") ? recipes.find(({foods, toss = 0}) => { const want = foods.split(" "); return want.length === new Set(names).size && want.every(one => names.includes(one)) && food.every(o => (o.toss ?? 0) >= toss); })?.name ?? null : null;
}
/** 👉 What comes next on the way to the first of ``recipes`` that has a place for all that is in the pan, read off the things themselves: {step, id}, or null when there is none. */
function nextStep(state, recipes, burning) {
  const pan = panOf(state), food = inPan(state, pan), names = food.map(nameOf), recipe = pan && recipes.find(({foods}) => names.every(one => foods.split(" ").includes(one)));
  if (!food.length && state.objects.some(o => o.meal && !o.stowed)) return {step: "carry"};
  if (!recipe) return null;
  if (dishOf(state, recipes)) return {step: food.some(o => !o.salt) ? "salt" : "serve"};   // done before it was salted
  const missing = recipe.foods.split(" ").filter(one => !names.includes(one)).map(one => state.objects.find(o => o.kind === "food" && !o.stowed && nameOf(o) === one)).filter(Boolean), [first] = missing;
  const egg = missing.find(o => o.beat < 1), few = Math.min(...food.map(o => o.toss ?? 0));
  if (!findObj(state, pan.id).oil) return {step: "oil"};
  if (egg && bowlOf(state)) return {step: "beat", id: egg.id};
  if (!burning) return {step: "fire"};
  if (first) return {step: "put", id: first.id};
  return {step: few < (recipe.toss ?? 0) ? "toss" : food.some(o => !o.salt) ? "salt" : "wait"};
}
/** 🚪 What comes next in any place, so that one leads to the other: the bench's solid goes home, home leads to the kitchen, a meal to the table and is eaten, and then 🥊 (once) and back. */
function onward(state, recipes, burning) {
  const place = placeOf(state), plate = state.objects.find(o => o.kind === "dish" && !o.stowed), meal = state.objects.find(o => o.meal && !o.stowed);
  if (place === "kitchen") return nextStep(state, recipes, burning);
  if (place === "bench") return findObj(state).stowed ? null : {step: "show"};
  if (place === "gym") return {step: "home"};
  return meal ? {step: "eat", id: meal.id} : plate ? state.away?.gym ? {step: "clear", id: plate.id} : {step: "gym"} : {step: "cook"};
}
/** 🧂 How the food in the pan is salted, by the least and the most salted of it: none, good or much. */
function tasteOf(state) {
  const pinches = inPan(state).map(o => o.salt ?? 0);
  return Math.max(...pinches) > 3 ? "much" : Math.min(...pinches) ? "good" : "none";
}

// 🤐 A pouch lies flat on the floor: what rests on its sheet is in it. Its zip runs along the far edge, and ``zip`` says how far it is closed, from 0 to 1.
const ZIP = {edge: 0.03, near: 0.05}, LIFT = 0.2;   // 🧂 a shaker in hand is that far above everything
const pouches = state => state.objects.filter(o => o.kind === "pouch");
const flatTurn = ({rotation: [, , turn]}, [x, y], back = 1) => { const c = Math.cos(turn * Math.PI / 180), s = Math.sin(turn * Math.PI / 180) * back; return [c * x - s * y, s * x + c * y]; };
const ontoSheet = (pose, [x, y]) => flatTurn(pose, [x - pose.position[0], y - pose.position[1]], -1).map(n => n / pose.scale);
const offSheet = (pose, at) => flatTurn(pose, at.map(n => n * pose.scale)).map((n, a) => pose.position[a] + n);
/** A straight track for a part that slides along it, whatever the part is: from where it is open to where it is closed. */
const zipTrack = pouch => { const [[left, right], [, far]] = boxOf(pouch.shape), y = far - ZIP.edge; return [[left + ZIP.edge, y], [right - ZIP.edge, y]].map(at => offSheet(pouch.pose, at)); };
function alongTrack([from, to], [x, y]) {   // how far along (0..1 on it), and how far beside it
  const [dx, dy] = [to[0] - from[0], to[1] - from[1]], long = Math.hypot(dx, dy) || 1;
  return {part: ((x - from[0]) * dx + (y - from[1]) * dy) / long ** 2, off: Math.abs((x - from[0]) * dy - (y - from[1]) * dx) / long};
}
function inPouch(state, pouch) {
  const [[left, right], [low, far]] = boxOf(pouch.shape);
  return state.objects.filter(o => o.kind === "food" && o.stowed === pouch.stowed && Math.abs(o.pose.position[2] - pouch.pose.position[2]) < 0.01 && (([x, y]) => x > left && x < right && y > low && y < far)(ontoSheet(pouch.pose, o.pose.position)));
}
const closedPouch = (state, id) => pouches(state).find(pouch => pouch.zip === 1 && inPouch(state, pouch).some(o => o.id === id));
/** The free place in the pouch nearest to where the food comes down, clear of the zip. */
function pouchSpot(state, obj, pouch) {
  const [[left, right], [low, far]] = boxOf(pouch.shape), others = inPouch(state, pouch).filter(o => o.id !== obj.id), from = obj.pose.position, size = o => { const box = boxOf(applyPoseToMesh(o.shape, o.pose)); return Math.max(box[0][1] - box[0][0], box[1][1] - box[1][0]) / 2; };
  const away = ([x, y], [a, b]) => Math.hypot(x - a, y - b), spots = [0, 1, 2, 3, 4].flatMap(a => [0, 1, 2].map(b => offSheet(pouch.pose, [left + .05 + a * (right - left - .1) / 4, low + .05 + b * (far - low - .13) / 2]))).sort((a, b) => away(a, from) - away(b, from));
  return [...spots.find(spot => others.every(o => away(o.pose.position, spot) >= size(o) + size(obj) - TOUCH)) ?? spots[0], pouch.pose.position[2]].map(n => roundNum(n));
}
/** What is in a pan, a bowl or a pouch, or stands on a piece of furniture, goes with it, however it was moved, turned or sized. */
function bringContents(before, next, ids) {
  for (const id of new Set(ids)) {
    const was = findObj(before, id), now = findObj(next, id);
    if (!was || !now || was.stowed || JSON.stringify(was.pose) === JSON.stringify(now.pose)) continue;
    for (const {id: part, pose} of was.kind === "pouch" ? inPouch(before, was) : was.kind === "bowl" ? inBowl(before, vessel(was)) : was.kind === "pan" && was.id === panOf(before)?.id ? inPan(before) : ridersOf(before, was)) if (!ids.includes(part)) {
      const food = findObj(next, part), up = pose.position[2] - was.pose.position[2];
      food.pose = {position: [...offSheet(now.pose, ontoSheet(was.pose, pose.position)), now.pose.position[2] + up * now.pose.scale / was.pose.scale].map(n => roundNum(n)), rotation: [pose.rotation[0], pose.rotation[1], wrapDeg(pose.rotation[2] + now.pose.rotation[2] - was.pose.rotation[2])], scale: pose.scale};
    }
  }
}

/** ✨ What is to be seen on the things and is no thing of its own: the oil, the yolk, the grains of salt, the zip and its slider, and the clear front of a closed pouch. In the floor's
 * own measures; ``flat`` ones are drawn on the pad as well. */
function trimmings(state) {
  const made = [], join = joined;
  const pan = panOf(state);
  if (pan && findObj(state, pan.id).oil) {
    const {oil} = findObj(state, pan.id);
    made.push({of: pan.id, name: "🫗", paint: "#e0a92e", opacity: .3 + .15 * oil, flat: true, shape: applyPoseToMesh(coin((.4 + .17 * oil) * pan.r, .001), {...defaultPose(), position: [...pan.at, pan.floor]})});
  }
  for (const obj of state.objects) if (!obj.stowed) {
    if (obj.salt) {
      const [[x0, x1], [y0, y1], [, top]] = boxOf(applyPoseToMesh(dressed(obj).shape, obj.pose)), mid = [(x0 + x1) / 2, (y0 + y1) / 2], wide = Math.min(x1 - x0, y1 - y0) * .4;
      made.push({of: obj.id, name: "🧂", paint: "#ffffff", opacity: 1, shape: join(Array.from({length: 3 * obj.salt}, (_, n) => slab([...scatter(n, mid, wide), top], [.004, .004, .004])))});
    }
    if (obj.beat > 0 && obj.beat < 1 && !obj.toss) made.push({of: obj.id, name: "🟡", paint: cookedPaint({...obj, paint: "#f0a818"}), opacity: 1, flat: true, shape: applyPoseToMesh(coin(.018 * (1.1 - obj.beat), .008, .006), obj.pose)});
    if (obj.meal) {   // 🍽️ a heap in the colours of what went into it, smaller with every bite
      const on = shape => applyPoseToMesh(shape, obj.pose), part = obj.left / BITES;
      made.push({of: obj.id, name: "🍽️", paint: obj.fill[0], opacity: 1, flat: true, shape: on(coin(.07 * Math.sqrt(part), .012 * part, .008))});
      obj.fill.forEach((paint, at) => made.push({of: obj.id, name: "🍽️", paint, opacity: 1, shape: on(join(Array.from({length: Math.ceil(24 * part / obj.fill.length)}, (_, n) => slab([...scatter(n * obj.fill.length + at + 1, [0, 0], .06 * Math.sqrt(part)), .008 + .012 * part], [.016, .012, .006]))))}));
    }
    if (obj.kind === "pouch") {
      const [[left, right], [low, far]] = boxOf(obj.shape), long = right - left - 2 * ZIP.edge, at = left + ZIP.edge + obj.zip * long, y = far - ZIP.edge, put = (name, paint, opacity, flat, ...part) => made.push({of: obj.id, name, paint, opacity, flat, shape: applyPoseToMesh(join([slab(...part)]), obj.pose)});
      put("🤐", "#94a3b8", 1, true, [(left + right) / 2, y, .001], [long, .004, .002]);
      if (obj.zip) put("🤐", "#2563eb", 1, true, [(left + ZIP.edge + at) / 2, y, .001], [at - left - ZIP.edge, .01, .004]);
      put("🤐", "#dc2626", 1, true, [at, y, .001], [.03, .03, .012]);
      if (obj.zip === 1) put("🤐", "#bcd9ea", .3, false, [(left + right) / 2, (low + far) / 2, .001], [right - left, far - low, .085]);
    }
  }
  return made;
}

// 🥊 A bag hanging HANG above its floor swings like any damped pendulum, in both directions of the floor: in closed form, so how often it is drawn changes nothing.
const HANG = 2, SWING = {turn: Math.sqrt(9.81 / 1.5), fade: 0.6, most: 50, light: 0.05, apart: 150};
function swingAt({angle, speed}, seconds) {   // degrees, and degrees a second
  const {turn, fade} = SWING, c = Math.cos(turn * seconds), s = Math.sin(turn * seconds), left = Math.exp(-fade * seconds);
  const lean = angle.map((a, n) => (speed[n] + fade * a) / turn);
  return {angle: angle.map((a, n) => left * (a * c + lean[n] * s)), speed: angle.map((a, n) => left * (turn * (lean[n] * c - a * s) - fade * (a * c + lean[n] * s)))};
}
/** One blow: ``power`` 0..1 in a direction of the floor. A light touch is none; the bag never leans further than SWING.most. */
function strike(swing, [x, y], power) {
  const long = Math.hypot(x, y) || 1, by = Math.min(1, Math.max(0, power));
  if (by < SWING.light) return {swing, points: 0};
  const push = [x, y].map(n => n / long * by * SWING.most * SWING.turn), speed = swing.speed.map((v, n) => v + push[n]);
  const reach = Math.hypot(...swing.angle, ...speed.map(v => v / SWING.turn)), fit = Math.min(1, SWING.most / reach);
  return {swing: {angle: swing.angle.map(a => a * fit), speed: speed.map(v => v * fit)}, points: Math.round(100 * by)};
}
/** The bag as it hangs at that moment: its top stays where it is fastened. */
function hangPose(pose, [x, y]) {
  const top = HANG * pose.scale, m = rotationMatrixXYZ(y, -x, 0);
  return {position: pose.position.map((n, a) => n + (a === 2 ? top : 0) - m[a][2] * top), rotation: [y, -x, 0], scale: pose.scale};
}

/** 💨 Flicked across the floor: speed fades in proportion to itself, so the way is speed times GLIDE_S, and a wall or what stands in the way ends it. Along a wall it goes on. */
const GLIDE_S = 0.15;
function slideTo(state, id, speed) {
  const obj = findObj(state, id), box = boxOf(applyPoseToMesh(obj.shape, obj.pose)), {half} = state.room;
  const go = [0, 1].map(a => clampNum(speed[a] * GLIDE_S, Math.min(0, -half - box[a][0]), Math.max(0, half - box[a][1])));
  const pan = obj.kind === "food" && panOf(state), bowl = obj.beat === 0 && bowlOf(state);
  for (const [into, spot] of [[bowl, bowlSpot], [pan, panSpot]]) if (into) {   // what is thrown over the pan lands in it, and an egg in the bowl
    const [x, y] = [0, 1].map(a => (box[a][0] + box[a][1]) / 2), long = go[0] ** 2 + go[1] ** 2, along = long && Math.min(1, Math.max(0, ((into.at[0] - x) * go[0] + (into.at[1] - y) * go[1]) / long));
    if (Math.hypot(x + go[0] * along - into.at[0], y + go[1] * along - into.at[1]) < into.r) return spot(state, obj, into);
  }
  let part = 1, wall = null;
  for (const other of standing(state, id, pan ? "pan" : undefined)) {
    if (!(box[2][0] < other[2][1] - TOUCH && other[2][0] < box[2][1] - TOUCH)) continue;   // above or below it
    const gaps = [0, 1].map(a => [other[a][0] - box[a][1], other[a][1] - box[a][0]]), spans = gaps.map(([near, far], a) =>
      go[a] ? [(near + TOUCH) / go[a], (far - TOUCH) / go[a]].sort((x, y) => x - y) : near < -TOUCH && far > TOUCH ? [-Infinity, Infinity] : [Infinity, -Infinity]);
    const axis = spans[0][0] > spans[1][0] ? 0 : 1, enter = spans[axis][0];
    if (enter >= 0 && enter < part && enter < Math.min(spans[0][1], spans[1][1])) { part = enter; wall = [axis, gaps[axis][go[axis] > 0 ? 0 : 1]]; }
  }
  return obj.pose.position.map((n, a) => roundNum(n + (wall?.[0] === a ? wall[1] : (go[a] ?? 0) * part)));   // against it, neither in it nor short of it
}

/** A grid fit after a flick is optional: never extend the intended displacement or jump over a neighbour. */
function settleFlick(state, id, origin, speed) {
  if (!state.grid) return state;
  const fitted = applyWorkspaceOp(state, {type: "fit", id}, {recordHistory: false});
  if (!fitted.ok) return state;
  const from = findObj(state, id).pose.position, to = findObj(fitted.state, id).pose.position;
  if ([0, 1].some(a => Math.abs(to[a] - origin[a]) > Math.abs(speed[a] * GLIDE_S) + TOUCH ||
      (to[a] - origin[a]) * Math.sign(speed[a]) < -TOUCH)) return state;
  const reached = slideTo(state, id, [0, 1].map(a => (to[a] - from[a]) / GLIDE_S));
  if (reached.some((n, a) => Math.abs(n - to[a]) > TOUCH)) return state;
  return fitted.state;
}

/** Every operation, by hand, word or voice. ``rest``: what is put down settles on the squares, when they are on. In a room it ends within the walls.
 * Nothing gets into or out of a closed pouch (as it was ``since``), except that a hand may carry food past it (``passing``). */
function applyWorkspaceOp(state, op, options) {
  const got = operate(state, op, options);
  if (!got.ok) return got;
  const along = [op.id ?? state.selected, op.other].filter(Boolean), follows = ["move", "rotate", "scale", "reset_pose", "swap", "fit"].includes(op.type), since = options?.since ?? state;
  const kept = (state, pouch) => inPouch(state, pouch).map(o => o.id).join();
  const sealed = () => op.passing || ["undo", "redo", "furnish", "go"].includes(op.type) || pouches(since).every(was => { const now = was.zip === 1 && findObj(got.state, was.id); return !now || now.zip < 1 || kept(since, was) === kept(got.state, now); });
  const room = got.state.room, check = room && !["undo", "redo", "select"].includes(op.type);
  const refuseRoom = () => ({ok: false, state, errorKey: "room_space"});
  // Direct movement meets a wall; an exchange must preserve the two exact positions.
  if (check && op.type !== "swap" && !keepInside(got.state)) return refuseRoom();
  const lone = room && op.type === "move" && findObj(got.state, op.id);
  if (lone && small(lone) && (op.passing || op.rest || lone.pose.position[2] === findObj(state, op.id).pose.position[2])) {   // 🪑 over furniture it goes on top, and is put down only where it is borne
    const {height, firm} = perch(got.state, lone);
    if (!op.passing && !firm) return {ok: false, state, errorKey: "no_perch"};
    lone.pose.position[2] = height;
  }
  if (follows) bringContents(state, got.state, along);
  if (!sealed()) return {ok: false, state, errorKey: "zip_shut"};
  if (check && !validRoomLayout(got.state)) return refuseRoom();
  const put = op.rest && findObj(got.state, op.id);
  if (put?.kind === "food") {   // 🍳 in the pan it stands on its bottom, beside it on the table again
    const pan = panOf(got.state), bowl = bowlOf(got.state);
    if (bowl && restsIn(put, bowl)) { put.pose.position = bowlSpot(got.state, put, bowl); crack(put); }
    else if (inPan(got.state, pan).includes(put)) { put.pose.position = panSpot(got.state, put, pan); crack(put); } else if (put.pose.position[2] < .1) put.pose.position[2] = 0;
    const pouch = pouches(got.state).find(one => !one.stowed && one.zip < 1 && inPouch(got.state, one).includes(put));
    if (pouch) put.pose.position = pouchSpot(got.state, put, pouch);
    if (room && !validRoomLayout(got.state)) return refuseRoom();
  } else if (put && got.state.grid && !(room && small(put) && put.pose.position[2] > TOUCH)) {
    const fit = operate(got.state, {type: "fit", id: op.id}, {recordHistory: false});
    if (fit.ok) bringContents(got.state, fit.state, [op.id]);
    if (fit.ok && (!room || validRoomLayout(fit.state))) got.state = fit.state;
  }
  return got;
}

/** 🏠 A room with its pieces as the manuscript has them, in place of what stands there. */
function furnishWith(next, {room, pieces}) {
  next.room = {half: room.half, unit: room.unit};
  next.objects = pieces.map(({name, paint, mesh, x, y, turn, kind, beat}, n) => ({id: `obj-${next.nextId + n}`, label: name, shape: cloneShape(mesh), pose: {position: [x, y, 0], rotation: [0, 0, turn], scale: 1}, stowed: false, ...carried({paint, kind, beat})}));
  next.nextId += pieces.length;
  next.selected = next.objects[0].id;
}

function operate(state, op, {recordHistory = true} = {}) {
  if (!state || !op || typeof op.type !== "string") return {ok: false, state, errorKey: "bad_op"};
  if (op.type === "undo") {
    if (!state.history.length) return {ok: false, state, errorKey: "no_undo"};
    const snap = state.history[state.history.length - 1];
    const next = {
      schema: WORKSPACE_SCHEMA,
      selected: snap.selected,
      nextId: snap.nextId,
      ...floorOf(snap),
      objects: snap.objects,
      history: state.history.slice(0, -1),
      future: [...(state.future ?? []), snapshotWorkspace(state)],
    };
    return {ok: true, state: next, messageKey: "undone", detail: {}};
  }
  if (op.type === "redo") {   // any other operation leaves ``future`` behind
    const snap = state.future?.at(-1);
    if (!snap) return {ok: false, state, errorKey: "no_redo"};
    const next = {schema: WORKSPACE_SCHEMA, selected: snap.selected, nextId: snap.nextId, ...floorOf(snap), objects: snap.objects, history: pushHistory(state), future: state.future.slice(0, -1)};
    return {ok: true, state: next, messageKey: "redone", detail: {}};
  }
  if (op.type === "select") {
    const target = findObj(state, op.id);
    if (!target) return {ok: false, state, errorKey: "not_found"};
    return {ok: true, state: {...state, selected: target.id}, messageKey: "selected", detail: {id: target.id, label: target.label}};
  }

  const base = snapshotWorkspace(state);
  const history = recordHistory ? pushHistory(state) : state.history;
  const next = {schema: WORKSPACE_SCHEMA, selected: base.selected, nextId: base.nextId, ...floorOf(base), objects: base.objects, history};
  const target = () => findObj(next, op.id);

  if (op.type === "furnish") {   // 🏠 a room with its furniture in place of what stood there; ↩️ brings that back
    if (!validRoom(op.room) || !Array.isArray(op.pieces) || !op.pieces.length || op.pieces.length > WORKSPACE_MAX_ROOM_OBJECTS) return {ok: false, state, errorKey: "room_space"};
    furnishWith(next, op);
    return {ok: true, state: next, messageKey: "furnished", detail: {count: op.pieces.length}};
  }
  if (op.type === "go") {   // 🚪 to another place, which stands as it was left, or as it is first furnished; ``id`` goes along
    const here = placeOf(next), taken = op.id && findObj(next, op.id), {away = {}, room, grid, objects, selected} = next;
    if (!PLACES.includes(op.to) || here === op.to) return {ok: false, state, errorKey: op.to === here ? "here" : "bad_op"};
    if (op.to === "bench" ? !away.bench : !away[op.to] && !(validRoom(op.room) && op.pieces?.length)) return {ok: false, state, errorKey: "no_place"};
    if (op.id && (!taken || taken.stowed || op.to === "bench" || here !== "bench" && !small(taken))) return {ok: false, state, errorKey: "carry_not"};
    const stay = here === "bench" || !taken ? objects : objects.filter(o => o !== taken), rest = {...away, [here]: {...room ? {room} : {}, ...grid ? {grid} : {}, objects: stay, selected: stay.some(o => o.id === selected) ? selected : stay[0]?.id}};
    if (!stay.length) return {ok: false, state, errorKey: "carry_not"};
    const there = rest[op.to]; delete rest[op.to];
    delete next.grid; delete next.room;
    if (there) Object.assign(next, snapshotWorkspace({...there, nextId: next.nextId}));
    else furnishWith(next, op);
    next.away = rest;
    if (taken) {
      if (next.objects.length >= maxObjects(next)) return {ok: false, state, errorKey: "too_many_objects"};
      const brought = {...taken, id: `obj-${next.nextId++}`, pose: {...defaultPose(), rotation: taken.pose.rotation, scale: taken.pose.scale}};
      if (here === "bench") {   // the bench keeps its own; a copy a hand or two high comes to stand in the room
        const still = applyPoseToMesh(taken.shape, {...taken.pose, position: [0, 0, 0]}), box = boxOf(still), by = .3 / Math.max(...box.map(([low, high]) => high - low), 1e-9);
        brought.shape = {...still, ...Object.fromEntries(["x", "y", "z"].map((key, a) => [key, still[key].map(n => roundNum((n - (a < 2 ? (box[a][0] + box[a][1]) / 2 : box[a][0])) * by, 5))]))};
        brought.pose = defaultPose();
      }
      next.objects.push(brought);
      brought.pose.position = settleIn(next, brought);
      next.selected = brought.id;
    }
    return {ok: true, state: next, messageKey: taken ? "carried" : there ? "back" : "furnished", detail: {to: op.to, id: next.selected, count: next.objects.length}};
  }
  if (op.type === "on") {   // 🪑 onto a piece of furniture, by name
    const obj = target(), under = findObj(next, op.under);
    if (!next.room || !obj || obj.stowed || !small(obj) || !bearers(next, obj.id).includes(under)) return {ok: false, state, errorKey: "no_perch"};
    const spot = settleIn(next, obj, under);
    if (!spot) return {ok: false, state, errorKey: "no_perch"};
    obj.pose.position = spot;
    return {ok: true, state: next, messageKey: "on_top", detail: {id: obj.id, under: under.id}};
  }
  if (op.type === "grid") {
    if (op.on) next.grid = true; else delete next.grid;
    return {ok: true, state: next, messageKey: op.on ? "grid_on" : "grid_off", detail: {}};
  }
  if (op.type === "swap") {   // 🔀 the two change places; each keeps its direction, size and height
    const one = target(), other = op.other && findObj(next, op.other);
    if (!one || !other || one === other || one.stowed || other.stowed) return {ok: false, state, errorKey: "swap_two"};
    const [a, b] = [one, other].map(obj => obj.pose.position);
    one.pose.position = [b[0], b[1], a[2]]; other.pose.position = [a[0], a[1], b[2]];
    return {ok: true, state: next, messageKey: "swapped", detail: {ids: [one.id, other.id]}};
  }
  if (op.type === "fit") {   // 🧩 onto the nearest square and the nearest 15°
    const obj = target(), step = gridStep(next);
    if (!obj) return {ok: false, state, errorKey: "not_found"};
    const others = standing(next, obj.id), was = clonePose(obj.pose), from = was.position, limit = next.room?.half ?? Infinity;
    const free = () => { const box = boxOf(applyPoseToMesh(obj.shape, obj.pose)); return !others.some(other => overlap(box, other)) && box.slice(0, 2).every(([low, high]) => low >= -limit - TOUCH && high <= limit + TOUCH); };
    const stood = free(), squares = [-1, 0, 1].flatMap(a => [-1, 0, 1].map(b => [(Math.round(from[0] / step) + a) * step, (Math.round(from[1] / step) + b) * step]))
      .sort((a, b) => Math.hypot(a[0] - from[0], a[1] - from[1]) - Math.hypot(b[0] - from[0], b[1] - from[1]));
    const put = ([x, y]) => { obj.pose.position = [roundNum(x), roundNum(y), from[2]]; return free(); };
    obj.pose.rotation = [was.rotation[0], was.rotation[1], wrapDeg(Math.round(was.rotation[2] / 15) * 15)];
    if (!stood || !squares.some(put)) obj.pose = was;   // an unavailable square never moves an object into its neighbour
    return {ok: true, state: next, messageKey: "moved", detail: {id: obj.id}};
  }
  if (op.type === "add_copy") {
    if (next.objects.length >= maxObjects(next)) return {ok: false, state, errorKey: "too_many_objects"};
    const src = target() ?? next.objects[0];
    const id = `obj-${next.nextId}`;
    const label = src.dial || src.paint || src.kind ? `${src.label.replace(/ \d+$/, "")} ${next.nextId}` : `物体 ${next.nextId}`;
    next.nextId += 1;
    const pose = clonePose(src.pose);
    pose.position[0] = clampNum(roundNum(pose.position[0] + 2.5), -WORKSPACE_POS_LIMIT, WORKSPACE_POS_LIMIT);
    next.objects.push({id, label, shape: cloneShape(src.shape), pose, stowed: false, ...carried({dial: src.dial, paint: src.paint, kind: src.kind, beat: src.beat === undefined ? undefined : 0})});
    if (next.room) { const made = next.objects.at(-1); made.pose = clonePose(src.pose); made.pose.position = freeSpot(next, made); }
    next.selected = id;
    return {ok: true, state: next, messageKey: "copied", detail: {id, label}};
  }
  if (op.type === "add_tool") {   // to the right of what stands there
    if (op.kind !== undefined && (op.kind !== "bell" || op.dial !== undefined)) return {ok:false,state,errorKey:"bad_op"};
    if (next.objects.length >= maxObjects(next)) return {ok: false, state, errorKey: "too_many_objects"};
    const id = `obj-${next.nextId}`, label = next.objects.some(o => o.label === op.label) ? `${op.label} ${next.nextId}` : op.label, [low] = boxOf(op.shape)[0];
    const edge = Math.max(...next.objects.filter(o => !o.stowed).map(o => boxOf(applyPoseToMesh(o.shape, o.pose))[0][1])), pose = defaultPose();
    if (Number.isFinite(edge)) pose.position[0] = clampNum(roundNum(edge - low * 1.5), -WORKSPACE_POS_LIMIT, WORKSPACE_POS_LIMIT);
    next.nextId += 1;
    next.objects.push({id, label, shape: cloneShape(op.shape), pose, stowed: false, ...carried(op)});
    if (next.room) { const made = next.objects.at(-1); made.pose = {...defaultPose(), scale: 0.1}; made.pose.position = freeSpot(next, made); }   // a tool two units wide is a hand's breadth in a room
    next.selected = id;
    return {ok: true, state: next, messageKey: "tool_added", detail: {id, label}};
  }
  if (op.type === "enter") {
    const obj = target();
    if (!obj?.dial || !enters(obj.dial, op.value)) return {ok: false, state, errorKey: "bad_op"};
    obj.value = op.value;
    return {ok: true, state: next, messageKey: "entered", detail: {id: obj.id, value: obj.value}};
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
  if (["salt", "oil", "flame", "toss"].includes(op.type)) {   // 🍳 what is done to the pan and to what is in it
    const pan = panOf(next), held = pan && findObj(next, pan.id);
    if (!held) return {ok: false, state, errorKey: "no_pan"};
    if (op.type === "flame") {
      if (!HOLDS.flame[1](op.level)) return {ok: false, state, errorKey: "bad_op"};
      held.flame = op.level;
      return {ok: true, state: next, messageKey: "flame_" + op.level, detail: {id: pan.id, level: op.level}};
    }
    if (op.type === "oil") {
      const was = held.oil ?? 0, to = op.to ?? was + (op.by ?? 1);
      if (!Number.isInteger(to)) return {ok: false, state, errorKey: "bad_op"};
      if (to > 3 || to <= 0 && !was) return {ok: false, state, errorKey: to > 3 ? "oil_full" : "oil_none"};
      if (to > 0) held.oil = to; else delete held.oil;
      return {ok: true, state: next, messageKey: "oil_" + Math.max(0, to), detail: {id: pan.id, oil: Math.max(0, to)}};
    }
    if (op.type === "toss") {   // 🍳 up and over: all of it, and it comes down in another place
      const thrown = inPan(next, pan);
      if (!thrown.length) return {ok: false, state, errorKey: "toss_none"};
      for (const one of thrown) one.toss = Math.min(9, (one.toss ?? 0) + 1);
      return {ok: true, state: swirl(next, 50), messageKey: "tossed", detail: {ids: thrown.map(o => o.id)}};
    }
    const food = inPan(next, pan).filter(o => (o.salt ?? 0) < SALT_MOST);
    if (!food.length) return {ok: false, state, errorKey: inPan(next, pan).length ? "salt_full" : "salt_none"};
    for (const one of food) one.salt = (one.salt ?? 0) + 1;
    return {ok: true, state: next, messageKey: "salted", detail: {ids: food.map(o => o.id)}};
  }
  if (op.type === "serve") {   // 🍽️ the dish that is done goes onto a plate that is free, and fresh food stands where it was first: the next dish can begin
    const pan = panOf(next), name = dishOf(next, op.recipes ?? []), fresh = one => (op.pieces ?? []).find(piece => piece.kind === one.kind && piece.name === one.label.replace(/ \d+$/, "")), food = inPan(next, pan);
    if (!pan) return {ok: false, state, errorKey: "no_pan"};
    if (!name) return {ok: false, state, errorKey: "serve_none"};
    let plate = next.objects.find(o => o.kind === "dish" && !o.stowed && !o.meal && (!op.id || o.id === op.id));
    if (!plate) {
      const piece = (op.pieces ?? []).find(one => one.kind === "dish");
      if (op.id || !piece) return {ok: false, state, errorKey: "no_plate"};
      if (next.objects.length >= maxObjects(next)) return {ok: false, state, errorKey: "too_many_objects"};
      plate = {id: `obj-${next.nextId++}`, label: piece.name, shape: cloneShape(piece.mesh), pose: {...defaultPose(), position: [piece.x, piece.y, 0]}, stowed: false, ...carried(piece)};
      next.objects.push(plate); plate.pose.position = freeSpot(next, plate);
    }
    plate.meal = name; plate.left = BITES; plate.fill = [...new Set(food.map(o => cookedPaint(dressed(o))))].slice(0, 8);
    delete findObj(next, pan.id).oil;
    for (const one of food) {
      const first = fresh(one);
      one.heat = 0; delete one.salt; delete one.toss;
      if (one.beat !== undefined) one.beat = 0;
      one.pose = {...one.pose, rotation: [0, 0, 0], position: [first?.x ?? 0, first?.y ?? 0, 0]};
    }
    for (const one of food) one.pose.position = freeSpot(next, one);
    next.selected = plate.id;
    return {ok: true, state: next, messageKey: "served", detail: {id: plate.id, meal: name}};
  }
  if (op.type === "eat") {   // 😋 one bite; after the last one the plate is free again
    const named = op.id && findObj(next, op.id), plate = named?.meal ? named : op.id ? null : [findObj(next), ...next.objects].find(o => o.meal && !o.stowed);
    if (!plate || plate.stowed) return {ok: false, state, errorKey: "eat_none"};
    plate.left -= 1;
    if (!plate.left) for (const key of ["meal", "fill", "left"]) delete plate[key];
    return {ok: true, state: next, messageKey: plate.meal ? "bite" : "eaten", detail: {id: plate.id, left: plate.left ?? 0}};
  }
  if (op.type === "put") {   // 🥣 a named food into the pan, the bowl or the pouch; unnamed, all that is in the bowl into the pan
    const bowl = bowlOf(next), pan = panOf(next), pouch = pouches(next).find(o => !o.stowed), named = op.id ? findObj(next, op.id) : null, into = op.into ?? "pan";
    if (named && named.kind !== "food") return {ok: false, state, errorKey: "put_which"};
    if (!{pan, bowl, pouch}[into]) return {ok: false, state, errorKey: "no_" + into};
    const food = named ? [named] : inBowl(next, bowl), there = {pan: () => inPan(next, pan), bowl: () => inBowl(next, bowl), pouch: () => inPouch(next, pouch)}[into]();
    if (!food.length) return {ok: false, state, errorKey: "put_which"};
    if (food.every(o => there.includes(o))) return {ok: false, state, errorKey: "put_done"};
    for (const one of food) {
      one.stowed = false;
      one.pose.position = into === "pan" ? panSpot(next, one, pan) : into === "bowl" ? bowlSpot(next, one, bowl) : pouchSpot(next, one, pouch);
      if (into !== "pouch") crack(one);
    }
    return {ok: true, state: next, messageKey: into === "pan" ? "put_in" : into === "bowl" ? "cracked" : "moved", detail: {ids: food.map(o => o.id)}};
  }
  if (op.type === "beat") {   // 🥚 ``by`` a part, as the spoon goes round in the bowl; without it out of the shell and beaten to the end
    const bowl = bowlOf(next), there = inBowl(next, bowl).filter(o => o.beat !== undefined), cooking = inPan(next);
    if (!bowl) return {ok: false, state, errorKey: "no_bowl"};
    const egg = there.find(o => o.beat < 1) ?? (op.by === undefined ? next.objects.find(o => o.beat < 1 && !o.stowed && !cooking.includes(o) && (!op.id || o.id === op.id)) : undefined);
    if (!egg) return {ok: false, state, errorKey: there.length ? "beat_done" : "beat_none"};
    if (!there.includes(egg)) egg.pose.position = bowlSpot(next, egg, bowl);
    egg.beat = op.by === undefined ? 1 : roundNum(Math.min(1, Math.max(CRACKED, egg.beat) + op.by));
    return Number.isFinite(egg.beat) ? {ok: true, state: next, messageKey: egg.beat === 1 ? "beaten" : "beating", detail: {id: egg.id, beat: egg.beat}} : {ok: false, state, errorKey: "bad_op"};
  }
  if (op.type === "zip") {   // 🤐 a named pouch, or the first one that is out
    const pouch = pouches(next).find(o => op.id ? o.id === op.id : !o.stowed);
    if (!pouch) return {ok: false, state, errorKey: "no_pouch"};
    if (!HOLDS.zip[1](op.to)) return {ok: false, state, errorKey: "bad_op"};
    pouch.zip = roundNum(op.to);
    return {ok: true, state: next, messageKey: pouch.zip === 1 ? "zip_closed" : pouch.zip ? "zip_part" : "zip_open", detail: {id: pouch.id, zip: pouch.zip}};
  }
  if (op.type === "stow") {
    const obj = target();
    if (!obj || obj.stowed) return {ok: false, state, errorKey: "already_stowed"};
    for (const one of [...obj.kind === "pouch" ? inPouch(next, obj) : obj.kind === "bowl" ? inBowl(next, vessel(obj)) : ridersOf(next, obj), obj]) one.stowed = true;   // 🤐 with what is in it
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
    for (const one of [...obj.kind === "pouch" ? inPouch(next, obj) : obj.kind === "bowl" ? inBowl(next, vessel(obj)) : ridersOf(next, obj), obj]) one.stowed = false;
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

/** 一二三 (十一 and 四十五 too), 点, マイナス and ° as a recogniser may write them; a word like 一緒 stays a word. */
const spokenNumbers = text => text.replace(/[〇一二三四五六七八九十百]+(?![緒番旦気])/g, run => {
  let sum = 0, n = 0;
  for (const ch of run) { const unit = {十: 10, 百: 100}[ch]; if (unit) { sum += (n || 1) * unit; n = 0; } else n = n * 10 + "〇一二三四五六七八九".indexOf(ch); }
  return String(sum + n);
}).replace(/(\d)点(\d)/g, "$1.$2").replace(/[°˚]/g, "度").replace(/マイナス(?=\d)/g, "-");

/** 💬 Everyday words into the same operations: ``say`` is the manuscript's table of words, read from the top (``=name`` gives other spellings of a name); ``right`` is the axis and sign that points
 * right on the screen. An object named in the text is the one meant, else the selected one. */
function plainCommand(text, state, say, right) {
  let rest = spokenNumbers(text.toLowerCase().replace(/\s+/g, ""));
  for (const {op, words} of say) if (op[0] === "=") for (const word of words.split(" ")) rest = rest.replaceAll(word, op.slice(1));   // another spelling of a name
  const labels = [...state.objects].map(obj => [normalizeCmdText(obj.label).toLowerCase().replace(/[^\p{L}\p{N}-]/gu, ""), obj]).sort((a, b) => b[0].length - a[0].length);
  const named = labels.find(([label]) => rest.includes(label));
  if (named) rest = rest.replaceAll(named[0], "");
  const second = named && labels.find(([label]) => rest.includes(label));
  const obj = named?.[1] ?? findObj(state), id = named?.[1].id, all = /全部|全て|すべて|みんな/.test(rest), numbers = (rest.match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number), [n] = numbers;
  const spots = [...rest.matchAll(/([xyz])(?:=|:|は|を)?(-?\d+(?:\.\d+)?)/g)].map(m => ["xyz".indexOf(m[1]), +m[2]]), op = more => ({ok: true, op: {...more, ...id ? {id} : {}}});
  if (spots.length && !/度|軸/.test(rest)) return op({type: "move", relative: false, position: obj.pose.position.map((v, axis) => spots.findLast(([at]) => at === axis)?.[1] ?? v)});
  let kind = say.find(row => row.words.split(" ").some(word => rest.includes(normalizeCmdText(word))))?.op;
  const food = [named, second].map(one => one?.[1]).find(one => one?.kind === "food"), other = [named, second].map(one => one?.[1]).find(one => one && one !== food);
  if (kind === "stir" && food?.beat < 1 && !inPan(state).includes(food)) kind = "beat";   // 🥚 an egg is mixed in the bowl first
  if (kind === "undo" || kind === "redo" || kind === "hush") return {ok: true, op: {type: kind}};
  const off = /止め|消|オフ/.test(rest);
  if (kind === "flame" && !off) return {ok: true, op: {type: kind, level: /弱|とろ/.test(rest) ? 1 : /強/.test(rest) ? 3 : 2}};
  if (kind === "oil") return {ok: true, op: {type: kind, ...off || /拭|ふき|なし|やめ/.test(rest) ? {to: 0} : /減ら|へら/.test(rest) ? {by: -1} : /多|たっぷり/.test(rest) ? {to: 3} : /少|ちょっと|薄/.test(rest) ? {to: 1} : /ふつう|普通|ほど/.test(rest) ? {to: 2} : {}}};
  if (kind === "beat" || kind === "put") return {ok: true, op: {type: kind, ...food ? {id: food.id} : {}, ...kind === "put" && (other?.kind === "pouch" || other?.kind === "bowl" || /割/.test(rest)) ? {into: other?.kind === "pouch" ? "pouch" : "bowl"} : {}}};
  if (["salt", "toss", "next", "serve", "eat"].includes(kind)) return {ok: true, op: {type: kind}};
  if (kind === "go") return {ok: true, op: {type: kind, to: /台所|キッチン/.test(rest) ? "kitchen" : /ジム/.test(rest) ? "gym" : /作業台/.test(rest) ? "bench" : "home", along: /運|持|飾/.test(rest), ...id ? {id} : {}}};
  if (kind === "floor" && state.room && second) { const [thing, under] = small(named[1]) ? [named[1], second[1]] : [second[1], named[1]]; return {ok: true, op: {type: "on", id: thing.id, under: under.id}}; }
  if (kind === "zip") return {ok: true, op: {type: kind, to: /開|あけ|ひら/.test(rest) ? 0 : 1, ...named?.[1].kind === "pouch" ? {id} : {}}};
  if (kind === "flame") return {ok: true, op: {type: "fire", on: false}};
  if (["furnish", "cook", "fire", "stir", "gym", "punch"].includes(kind)) return {ok: true, op: {type: kind, on: !off}};
  if (kind === "grid") return {ok: true, op: {type: kind, on: !/やめ|なし|オフ|外/.test(rest)}};
  if (kind === "swap") return {ok: true, op: {type: kind, id: id ?? state.selected, other: second?.[1].id ?? (id === state.selected ? undefined : state.selected)}};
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
  if (state.room) return {mid: [0, 0, 0], side: state.room.half / .45, low: 0, high: Math.max(state.room.half, ...standing(state).map(box => box[2][1]))};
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

/** 🔀 Letting go over another piece of the room changes places with it: the partner a drop ray meets, or null. Only room
 * furniture takes part; the bag, the pan and what is cooked in it keep their own gestures. Shapes stay object-local and
 * the swap itself keeps each piece's direction, size and height, so only the two places change. */
function dropSwapTarget(state, id, ray) {
  const held = state?.room && findObj(state, id), play = kind => !["bag", "pan", "food", "spoon", "salt", "oil", "pouch", "bowl", "dish"].includes(kind);
  if (!held || held.stowed || !play(held.kind) || !ray) return null;
  const got = pickObject({...state, objects: state.objects.filter(obj => obj.id !== id)}, [ray]);
  // 🪑 a small thing let go over furniture is put on top of it instead
  return got && play(findObj(state, got.id).kind) && !(small(held) && !small(findObj(state, got.id))) ? got.id : null;   // an excluded object still occludes pieces behind it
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
  return {position: go.map((n, a) => obj.pose.position[a] + n), leaving: Math.max(...off) > (state.room ? 0.9 : 0.45) * space.side};   // 🧱 a wall holds what is only pushed against it
}

/** 🕶️ The workspace standing in a real room: an XR session's metres and upright y. ``at`` is the point of a surface the middle of the floor stands on, ``heading``
 * turns the workspace's front (-y) toward the viewer, ``metres`` is one unit's length. ``matrix`` is column-major; ``ray`` brings a ray of the room back into the workspace. */
function roomFrame(state, {at, heading, metres}) {
  const [mx, my, mz] = viewRoom(state).mid, c = Math.cos(heading), s = Math.sin(heading), k = metres;
  const spin = ([x, y, z]) => [c * x - s * z, -(s * x + c * z), y];   // a direction of the room, in the workspace
  const point = ([x, y, z]) => { const [a, b, up] = [(x - mx) * k, (y - my) * k, (z - mz) * k]; return [at[0] + c * a - s * b, at[1] + up, at[2] - s * a - c * b]; };
  const [ox, oy, oz] = point([0, 0, 0]);
  return {point, spin, matrix: [c * k, 0, -s * k, 0, -s * k, 0, -c * k, 0, 0, k, 0, 0, ox, oy, oz, 1],
    ray: ({from, way}) => ({from: spin(from.map((n, a) => n - at[a])).map((n, a) => n / k + [mx, my, mz][a]), way: spin(way)})};
}

/** A finger on the phone, or a pinch in the air, as the points a hand works with: where a direction of the room stands on a plane that faces the first one.
 * 400 px are about one radian. ``right`` is the viewer's own right, so a turn on the screen stays a turn. */
function roomSight(first, right) {
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], unit = v => { const long = Math.hypot(...v); return v.map(n => n / long); };
  const ahead = unit(first), side = unit(right.map((n, a) => n - dot(right, ahead) * ahead[a]));
  const up = [side[1] * ahead[2] - side[2] * ahead[1], side[2] * ahead[0] - side[0] * ahead[2], side[0] * ahead[1] - side[1] * ahead[0]];
  return {
    point(way) { const deep = dot(way, ahead); return deep > 0.05 ? {x: 400 * dot(way, side) / deep, y: -400 * dot(way, up) / deep} : null; },
    way: ({x, y}) => unit(ahead.map((n, a) => n + side[a] * x / 400 - up[a] * y / 400)),
  };
}

/** 🎚️ A place that trembles less. ``steady`` 0 follows at once; nearer 0.9 a small movement (under a twentieth of the picture) counts less the smaller it is, a large one in full. */
function calmPlace(last, now, steady) {
  if (!last) return now;
  const follow = Math.max(1 - steady, Math.min(1, Math.hypot(now.x - last.x, now.y - last.y) / 0.05));
  return {...now, x: last.x + (now.x - last.x) * follow, y: last.y + (now.y - last.y) * follow};
}

function serializeWorkspace(state) {
  return {
    schema: WORKSPACE_SCHEMA,
    selected: state.selected,
    ...floorOf(state),
    objects: state.objects.map(obj => ({
      id: obj.id,
      label: obj.label,
      shape: cloneShape(obj.shape),
      pose: clonePose(obj.pose),
      stowed: Boolean(obj.stowed),
      ...carried(obj),
    })),
  };
}

function validateWorkspaceData(data, isValidMeshObj) {
  if (data && Object.hasOwn(data, "away")) {   // 🚪 every other place by the same rules, and none of them twice
    const {away, ...here} = data;
    if (!away || typeof away !== "object" || Array.isArray(away) || !validateWorkspaceData(here, isValidMeshObj)) return false;
    return Object.entries(away).every(([name, one]) => PLACES.includes(name) && name !== placeOf(here) && one && typeof one === "object" && !Object.hasOwn(one, "away") &&
      validateWorkspaceData({...one, schema: WORKSPACE_SCHEMA}, isValidMeshObj) && placeOf(one) === name);
  }
  if (!data || typeof data !== "object" || data.schema !== WORKSPACE_SCHEMA) return false;
  if (!Array.isArray(data.objects) || data.objects.length < 1 || data.objects.length > maxObjects(data)) return false;
  if (Object.hasOwn(data, "room") && !validRoom(data.room)) return false;
  if (Object.hasOwn(data, "grid") && data.grid !== true) return false;
  const ids = new Set();
  for (const obj of data.objects) {
    if (!obj || typeof obj !== "object") return false;
    if (typeof obj.id !== "string" || !obj.id.trim() || ids.has(obj.id)) return false;
    if (typeof obj.label !== "string" || !obj.label.trim()) return false;
    if (typeof obj.stowed !== "boolean") return false;
    if (!isValidMeshObj(obj.shape)) return false;
    if (obj.kind === "bell" && (Object.hasOwn(obj,"dial") || Object.hasOwn(obj,"value"))) return false;
    if ((Object.hasOwn(obj, "dial") || Object.hasOwn(obj, "value")) && !(typeof obj.dial === "string" && obj.dial.length >= 2 && obj.dial.length <= 12 && enters(obj.dial, obj.value))) return false;
    if (Object.hasOwn(obj, "paint") && !(typeof obj.paint === "string" && /^#[0-9a-f]{6}$/i.test(obj.paint))) return false;
    if (Object.hasOwn(obj, "kind") && !KINDS.includes(obj.kind) || Object.entries(HOLDS).some(([key, [kind, fits]]) => Object.hasOwn(obj, key) && !(obj.kind === kind && fits(obj[key]))) || new Set(["meal", "fill", "left"].map(key => Object.hasOwn(obj, key))).size > 1) return false;
    const pose = obj.pose;
    if (!pose || typeof pose !== "object") return false;
    if (!Array.isArray(pose.position) || pose.position.length !== 3 || !pose.position.every(Number.isFinite)) return false;
    if (!Array.isArray(pose.rotation) || pose.rotation.length !== 3 || !pose.rotation.every(Number.isFinite)) return false;
    if (!Number.isFinite(pose.scale) || pose.scale < 0.1 || pose.scale > 10) return false;
    ids.add(obj.id);
  }
  return typeof data.selected === "string" && ids.has(data.selected) && (!data.room || validRoomLayout(data));
}

function hydrateWorkspace(data) {
  let maxNum = 0;
  for (const obj of [data, ...Object.values(data.away ?? {})].flatMap(one => one.objects)) {
    const match = String(obj.id).match(/^obj-(\d+)$/);
    if (match) maxNum = Math.max(maxNum, Number(match[1]));
  }
  return {
    schema: WORKSPACE_SCHEMA,
    selected: data.selected,
    nextId: Math.max(maxNum + 1, data.objects.length + 1),
    ...floorOf(data),
    objects: data.objects.map(obj => ({
      id: obj.id,
      label: obj.label,
      shape: cloneShape(obj.shape),
      pose: clonePose(obj.pose),
      stowed: Boolean(obj.stowed),
      ...carried(obj),
    })),
    history: [],
  };
}
"""

DIGITS = "1234567890"


def voice_bar_html(words: dict[str, str]) -> str:
    """🎙️ The voice mode, off until pressed: a button for each place the sound may go (shown when the browser has it), what was heard, and that place in words."""
    esc = {k: html.escape(v, quote=True) for k, v in words.items() if k.startswith("voice_")}
    buttons = "".join(f'<button type="button" class="ui-button" data-voice="{place}" aria-pressed="false" hidden>{esc["voice_" + place]}</button>' for place in ("device", "outside"))
    return f'<div id="model-voice" class="ui-panel ui-model-voice" role="group" aria-label="{esc["voice_label"]}">{buttons}<output id="model-heard" aria-live="off"></output><small id="model-voice-note"></small></div>'


def workspace_stage_html(words: dict[str, str], phrases: list[str], tools: list[dict]) -> str:
    """Render the interactive spatial pad, PSWB dials, command bar, and rotary dial."""
    from pswlib.controls import dial_html
    from pswlib.rotary_dial import rotary_dial_html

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
    knobs = "".join(f'<label class="ui-model-dial-item" for="model-{key}">'
                    + dial_html(f"model-{key}", minimum=0, maximum=3, step=1, value=0, label=words[word], attrs=f'id="model-{key}"')
                    + f'<span>{esc[word]}</span><output id="model-{key}-out" class="ui-model-dial-val"></output></label>'
                    for key, word in (("flame", "cook_flame"), ("oil-level", "cook_oil_level")))
    said = {key.removeprefix("rotary_dial_"): text for key, text in words.items() if key.startswith("rotary_dial_")}
    # ☎️ One dial for each set of symbols: the digits serve the phone and, for a plain solid, its angle.
    rotary = "".join(
        f'<div data-dial="{html.escape(symbols, quote=True)}"{" hidden" if symbols != DIGITS else ""}>'
        + rotary_dial_html(element_id=f"model-rotary-{n}", symbols=symbols, words={**said, "label": words["rotary_summary"]}, include_style=n == 0) + "</div>"
        for n, symbols in enumerate(dict.fromkeys([DIGITS, *(tool["dial"] for tool in tools if tool.get("dial"))]))
    ) + f'<button type="button" class="ui-button" id="model-rotary-apply">{esc["rotary_apply"]}</button>'
    carriers = "".join(f'<button type="button" class="ui-button" data-tool="{n}">{html.escape(tool["name"])}</button>' for n, tool in enumerate(tools))
    bell = (f'<div class="ui-model-ws-actions" role="group" aria-label="{esc["bell_name"]}">'
            f'<button type="button" class="ui-button" id="model-bell-sound" aria-pressed="false">{esc["bell_sound"]}</button>'
            f'<button type="button" class="ui-button" id="model-bell-ring" disabled>{esc["bell_ring"]}</button>'
            f'<output id="model-bell-status" aria-live="polite">{esc["bell_off"]}</output></div>'
            f'<small>{esc["bell_note"]}</small>') if any(tool.get("kind") == "bell" for tool in tools) else ""
    grid_lines = "".join(
        f'<line class="ui-model-grid" x1="{v}" y1="-7" x2="{v}" y2="7"></line>'
        f'<line class="ui-model-grid" x1="-7" y1="{v}" x2="7" y2="{v}"></line>'
        for v in (-4, -2, 2, 4)
    )
    return (
        '<section class="ui-panel ui-model-workspace-box" id="model-workspace-box" aria-labelledby="model-workspace-title">'
        '<div class="ui-model-ws-head">'
        f'<h2 class="ui-model-ws-title" id="model-workspace-title">{esc["ws_title"]}</h2>'
        '<output id="model-pose-summary" class="ui-model-pose-out"></output>'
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
        '<circle class="ui-model-marker-point" id="model-marker-point" r=".45" visibility="hidden" aria-hidden="true"></circle>'
        '</svg>'
        '</div>'
        f'<div class="ui-model-ws-actions" id="model-flow" role="group" aria-label="{esc["ws_flow"]}">'
        '<button type="button" class="ui-button" id="model-next"></button><output id="model-next-how" aria-live="polite"></output></div>'
        f'<h3 id="model-operations-title">{esc["ws_actions_title"]}</h3>'
        '<div class="ui-model-ws-actions" id="model-actions" role="group" aria-labelledby="model-operations-title">'
        f'<button type="button" class="ui-button" id="model-add-obj">{esc["ws_add"]}</button>'
        f'<button type="button" class="ui-button" id="model-stow">{esc["ws_stow"]}</button>'
        f'<button type="button" class="ui-button" id="model-recall" disabled>{esc["ws_recall"]}</button>'
        f'<button type="button" class="ui-button" id="model-undo" data-chrome-history="undo" disabled>{esc["ws_undo"]}</button>'
        f'<button type="button" class="ui-button" id="model-undo-2" data-chrome-history="undo-2" disabled>{esc["ws_undo_2"]}</button>'
        f'<button type="button" class="ui-button" id="model-redo" data-chrome-history="redo" disabled>{esc["ws_redo"]}</button>'
        f'<button type="button" class="ui-button" id="model-redo-2" data-chrome-history="redo-2" disabled>{esc["ws_redo_2"]}</button>'
        f'<button type="button" class="ui-button" id="model-hold" data-chrome-history="hold" disabled>{esc["ws_hold"]}</button>'
        f'<button type="button" class="ui-button" id="model-restore" data-chrome-history="restore" disabled>{esc["ws_restore"]}</button>'
        f'<button type="button" class="ui-button" id="model-reset-pose">{esc["ws_reset"]}</button>{carriers}'
        '</div>' + bell +
        f'<h3 id="model-scene-title">{esc["ws_arrange"]}</h3>'
        f'<div class="ui-model-ws-actions" id="model-places" role="group" aria-labelledby="model-scene-title">'
        f'<button type="button" class="ui-button" id="model-furnish">{esc["ws_furnish"]}</button>'
        f'<button type="button" class="ui-button" id="model-kitchen-set">{esc["ws_cook"]}</button>'
        f'<button type="button" class="ui-button" id="model-gym-set">{esc["ws_gym"]}</button>'
        f'<button type="button" class="ui-button" id="model-bench" hidden>{esc["ws_bench"]}</button>'
        f'<button type="button" class="ui-button" id="model-along" aria-pressed="false">{esc["ws_along"]}</button>'
        f'<button type="button" class="ui-button" id="model-here" aria-pressed="false">{esc["ws_here"]}</button>'
        f'<button type="button" class="ui-button" id="model-grid" aria-pressed="false">{esc["ws_grid"]}</button>'
        '</div>'
        f'<div class="ui-model-ws-actions" id="model-kitchen" role="group" aria-label="{esc["ws_cook"]}" hidden>'
        f'<button type="button" class="ui-button" id="model-fire" aria-pressed="false">{esc["cook_fire"]}</button>'
        f'<button type="button" class="ui-button" id="model-stir">{esc["cook_stir"]}</button>'
        f'<button type="button" class="ui-button" id="model-beat">{esc["cook_beat"]}</button>'
        f'<button type="button" class="ui-button" id="model-toss">{esc["cook_toss"]}</button>'
        f'<button type="button" class="ui-button" id="model-oil" aria-pressed="false">{esc["cook_oil"]}</button>'
        f'<button type="button" class="ui-button" id="model-salt">{esc["cook_salt"]}</button>'
        f'<button type="button" class="ui-button" id="model-zip" aria-pressed="false">{esc["zip_close"]}</button>'
        f'{knobs}'
        f'<button type="button" class="ui-button" id="model-serve">{esc["next_serve"]}</button>'
        '<output id="model-cook" aria-live="polite"></output></div>'
        f'<div class="ui-model-ws-actions" id="model-gym" role="group" aria-label="{esc["ws_gym"]}" hidden>'
        f'<button type="button" class="ui-button" id="model-punch">{esc["gym_punch"]}</button>'
        f'<button type="button" class="ui-button" id="model-round" aria-pressed="false">{esc["gym_round"]}</button>'
        '<output id="model-blows" aria-live="polite"></output></div>'
        f'<details id="model-marker" data-chrome-private><summary>{esc["marker_summary"]}</summary>'
        f'<small class="ui-model-marker-note">{esc["marker_note"]}</small>'
        '<div class="ui-model-marker-controls">'
        f'<button type="button" id="model-marker-make" class="ui-button">{esc["marker_make"]}</button>'
        f'<button type="button" id="model-marker-start" class="ui-button" disabled>{esc["marker_start"]}</button>'
        f'<button type="button" id="model-marker-stop" class="ui-button" disabled>{esc["marker_stop"]}</button>'
        f'<output id="model-marker-status" aria-live="polite">{esc["marker_idle"]}</output>'
        '</div></details>'
        f'<div id="model-stowed" class="ui-model-stowed" role="region" aria-label="{esc["ws_stowed_label"]}" hidden></div>'
        f'<h3 id="model-precision-title">{esc["ws_precision_title"]}</h3>'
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
        '</section>'
    )
