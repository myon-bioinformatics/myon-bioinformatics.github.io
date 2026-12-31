"""Portfolio mesh editor and its desk: native Plotly mesh3d data, not a second 3D engine.

Four parts that do not know each other's insides, so a tracked hand or a voice can join later without a second state:
shape (``shapes``: meshes in their own coordinates, never rewritten), state (``DESK``: where each object stands, pure functions
over plain data), input (PySaiyanWeBoo's ``hand.js`` gives points, a point becomes a ray, buttons and words become the same
operations) and drawing (Plotly, handed the shape with its place applied just before each frame)."""
import html
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/site.md#model-studio"
SAMPLE = {"type": "mesh3d", "x": [-1, 1, 1, -1, 0], "y": [-1, -1, 1, 1, 0],
          "z": [0, 0, 0, 0, 1.5], "i": [0, 0, 0, 1, 2, 3], "j": [2, 3, 1, 2, 3, 0],
          "k": [1, 2, 4, 4, 4, 4]}
CSS = """
[data-model-workspace]{gap:var(--ui-model-gap)}
@media(min-width:901px){[data-ui-design-scope=model-studio][data-ui-design=editing] [data-model-workspace]{grid-template-columns:minmax(0,1fr) minmax(0,var(--ui-model-source))}}
[data-model-workspace]>*{min-width:0}
#model-view{width:100%;height:clamp(240px,48vh,480px);min-height:240px;min-width:0;overflow:hidden}
#model-view[data-state]{display:grid;place-items:center;box-sizing:border-box;padding:16px;text-align:center;border:1px dashed var(--ui-border,#8888);border-radius:8px}
#model-status,#model-said{text-wrap:balance}
#model-view:not([data-state]){touch-action:none}
#model-tools,#model-objects,#model-words{display:flex;gap:.5rem;min-width:0;margin-top:.5rem}
#model-tools,#model-objects{overflow-x:auto;padding:2px}
#model-tools .ui-button,#model-objects .ui-button{flex:none;min-width:44px;min-height:44px;white-space:nowrap}
#model-objects .ui-button[aria-pressed=true]{outline:2px solid var(--ui-accent);outline-offset:-2px}
#model-objects .ui-button[data-away]{border-style:dashed}
#model-words .ui-input{flex:1;min-width:0;min-height:44px;box-sizing:border-box}
#model-words .ui-button{min-width:44px;min-height:44px}
#model-view[data-leaving]{opacity:.6}
#model-said{margin:.5rem 0 0;min-height:1.5em}
#model-format:empty{display:none}
#model-source{width:100%;box-sizing:border-box;resize:vertical;font-family:var(--ui-font-mono)}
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
.ui-model-check{cursor:pointer}
#model-metrics{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:.25rem .75rem;margin:.5rem 0 0;padding:.5rem .75rem;border:1px solid var(--ui-border,#8888);border-radius:var(--ui-radius,8px);font-size:.9em}
#model-metrics[hidden]{display:none}
#model-metrics dt{color:var(--ui-muted,inherit);font-weight:600}
#model-metrics dd{margin:0;overflow-wrap:anywhere}
"""
# The validation is just the accepted subset of mesh3d input; geometry/rendering
# (including orbit controls, lighting, projection, export) belongs to Plotly.
VALIDATE = r"""
const format = text => /^[{[]/.test(text.trimStart()) ? "json" : "toon";
async function readText(text) {
  if (new TextEncoder().encode(text).length > limit) throw Error(words.too_large);
  if (format(text) === "json") { try { return JSON.parse(text); } catch { throw Error(words.invalid); } }
  const decoded = await decodeToon(text);
  if (decoded === null) throw Error(words.invalid);
  return decoded;
}
function checkMesh(data) {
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
const mesh = async text => checkMesh(await readText(text));
"""
# 🧰 The desk's state and rules, with no DOM, Plotly or clock: a desk is {objects, shapes, picked}; every operation gives a new desk and leaves the old
# one as it was, so undo is the list of desks. An object is {id, name, shape, at, turn, scale, away}: its mesh stays in ``shapes`` untouched.
DESK = r"""
const tidy = n => +n.toFixed(4) || 0;
const NEW = {at: [0, 0, 0], turn: [0, 0, 0], scale: 1, away: false};
const MOST = 24;
/** The extent of a mesh and its foot: the middle of its base, which it turns and grows about, so it stays standing. */
const extents = new WeakMap();
function extent(mesh) {
  if (!extents.has(mesh)) {
    const low = [mesh.x, mesh.y, mesh.z].map(list => Math.min(...list)), high = [mesh.x, mesh.y, mesh.z].map(list => Math.max(...list));
    extents.set(mesh, {size: high.map((n, a) => n - low[a]), foot: [(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]]});
  }
  return extents.get(mesh);
}
function spin([x, y, z], turn) {   // degrees about x, then y, then z
  const [[ca, sa], [cb, sb], [cc, sc]] = turn.map(d => [Math.cos(d * Math.PI / 180), Math.sin(d * Math.PI / 180)]);
  [y, z] = [y * ca - z * sa, y * sa + z * ca]; [x, z] = [x * cb + z * sb, z * cb - x * sb];
  return [x * cc - y * sc, x * sc + y * cc, z];
}
/** The mesh where the object stands: new x, y, z; the shape's own arrays when it was never moved. */
const stood = new WeakMap();   // an object's record never changes, so its corners are worked out once
function placed(mesh, one) {
  if (one.scale === 1 && ![...one.at, ...one.turn].some(Boolean)) return mesh;
  if (stood.has(one)) return stood.get(one);
  const {foot} = extent(mesh), out = {x: [], y: [], z: []};
  mesh.x.forEach((_, n) => { const p = spin([mesh.x[n] - foot[0], mesh.y[n] - foot[1], mesh.z[n] - foot[2]].map(v => v * one.scale), one.turn);
    out.x.push(p[0] + foot[0] + one.at[0]); out.y.push(p[1] + foot[1] + one.at[1]); out.z.push(p[2] + foot[2] + one.at[2]); });
  stood.set(one, out);
  return out;
}
const stand = (desk, one) => extent(desk.shapes[one.shape]).foot.map((n, a) => n + one.at[a]);   // where its foot is now
const here = desk => desk.objects.filter(one => !one.away);
const change = (desk, ids, how) => ({...desk, objects: desk.objects.map(one => ids.includes(one.id) ? {...one, ...how(one)} : one)});
/** The part of space the desk shows: a square around the first object's foot, three of the widest shape across, larger only when something stands further out. */
function room(desk) {
  const all = desk.objects.map(one => ({one, ...extent(desk.shapes[one.shape])}));
  const mid = all[0]?.foot ?? [0, 0, 0], wide = Math.max(...all.map(({size}) => Math.max(...size)), 1e-6);
  const far = Math.max(...here(desk).flatMap(one => { const at = stand(desk, one); return [Math.abs(at[0] - mid[0]), Math.abs(at[1] - mid[1])]; }), 0);
  const side = Math.max(3 * wide, 2.2 * far), feet = here(desk).map(one => stand(desk, one)[2]);
  const top = Math.max(...here(desk).map(one => stand(desk, one)[2] + Math.max(...extent(desk.shapes[one.shape]).size) * one.scale), mid[2]);
  return {mid, side, low: Math.min(mid[2], ...feet), high: Math.max(mid[2] + .6 * side, top)};
}
const inside = ({mid, side}, at) => Math.max(Math.abs(at[0] - mid[0]), Math.abs(at[1] - mid[1])) <= side * .45;
/** 📐 A ray through a point of the view, from the drawn view's own matrix (column-major 4×4); nx and ny run -1..1, ny up. An XR hand's ray has the same form. */
function ray(matrix, nx, ny) {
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
/** ✋ The nearest object that a ray meets: {id, at}, or null. The first of ``rays`` that meets one decides, so a ring of rays around a finger forgives a near miss. */
function pick(desk, rays) {
  for (const {from, way} of rays) {
    let best = null;
    for (const one of here(desk)) {
      const mesh = desk.shapes[one.shape], {x, y, z} = placed(mesh, one);
      mesh.i.forEach((a, n) => {   // Möller–Trumbore
        const b = mesh.j[n], c = mesh.k[n], u = [x[b] - x[a], y[b] - y[a], z[b] - z[a]], v = [x[c] - x[a], y[c] - y[a], z[c] - z[a]];
        const h = [way[1] * v[2] - way[2] * v[1], way[2] * v[0] - way[0] * v[2], way[0] * v[1] - way[1] * v[0]], det = u[0] * h[0] + u[1] * h[1] + u[2] * h[2];
        if (Math.abs(det) < 1e-12) return;
        const s = [from[0] - x[a], from[1] - y[a], from[2] - z[a]], p = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / det;
        const q = [s[1] * u[2] - s[2] * u[1], s[2] * u[0] - s[0] * u[2], s[0] * u[1] - s[1] * u[0]];
        const w = (way[0] * q[0] + way[1] * q[1] + way[2] * q[2]) / det, t = (v[0] * q[0] + v[1] * q[1] + v[2] * q[2]) / det;
        if (p >= 0 && w >= 0 && p + w <= 1 && t > 0 && t < (best?.t ?? Infinity)) best = {id: one.id, t, at: from.map((o, axis) => o + way[axis] * t)};
      });
    }
    if (best) return {id: best.id, at: best.at};
  }
  return null;
}
/** ✋ Holding: from the desk and the point it was taken at, follow a ray. Seen from above it slides at the height it was taken; seen from the side, in the
 * upright plane that faces the viewer. ``leaving`` says that letting go here puts it away. */
function follow(desk, {id, at}, {from, way}, first) {
  const one = desk.objects.find(o => o.id === id), space = room(desk), flat = Math.abs(first.way[2]) > .2;
  const normal = flat ? [0, 0, 1] : [first.way[0], first.way[1], 0], toward = normal.reduce((sum, n, a) => sum + n * way[a], 0);
  const t = normal.reduce((sum, n, a) => sum + n * (at[a] - from[a]), 0) / toward;
  if (!(t > 0) || !Number.isFinite(t)) return {desk: null, leaving: true};
  const go = at.map((n, a) => one.at[a] + from[a] + way[a] * t - n);
  if (!flat) go[2] = Math.max(go[2], space.low - extent(desk.shapes[one.shape]).foot[2]);
  const next = change(desk, [id], () => ({at: go.map(tidy)}));
  return {desk: next, leaving: !inside(space, stand(next, next.objects.find(o => o.id === id)))};
}
const stow = (desk, ids) => change(desk, ids, () => ({away: true}));
const recall = (desk, ids) => ({...change(desk, ids, () => ({away: false})), picked: ids.at(-1) ?? desk.picked});
const grow = (desk, id, by, from = 1) => change(desk, [id], () => ({scale: Math.min(1000, Math.max(.001, +(from * by).toPrecision(4)))}));
const face = (desk, id, axis, degrees) => change(desk, [id], one => ({turn: one.turn.map((n, a) => a === axis ? tidy(((degrees + 180) % 360 + 360) % 360 - 180) : n)}));
function unique(names, name) { let said = name; for (let n = 2; names.includes(said); n++) said = `${name} ${n}`; return said; }
function add(desk, name, mesh, more = {}) {
  const id = Math.max(0, ...desk.objects.map(one => one.id)) + 1, had = Object.keys(desk.shapes).find(key => desk.shapes[key] === mesh);
  const shape = had ?? "s" + (Math.max(0, ...Object.keys(desk.shapes).map(key => +key.slice(1))) + 1);
  return {objects: [...desk.objects, {...NEW, ...more, id, name: unique(desk.objects.map(one => one.name), name), shape}], shapes: {...desk.shapes, [shape]: mesh}, picked: id};
}
/** A new shape for one object: its place, turn and size stay, and an object that shared the old shape keeps it. */
function reshape(desk, id, mesh, name) {
  const shape = "s" + (Math.max(0, ...Object.keys(desk.shapes).map(key => +key.slice(1))) + 1);
  const objects = desk.objects.map(one => one.id === id ? {...one, shape, name: name ? unique(desk.objects.filter(o => o !== one).map(o => o.name), name) : one.name} : one);
  return {...desk, objects, shapes: Object.fromEntries(Object.entries({...desk.shapes, [shape]: mesh}).filter(([key]) => objects.some(one => one.shape === key)))};
}
function double(desk, id) {
  const one = desk.objects.find(o => o.id === id), mesh = desk.shapes[one.shape], step = Math.max(...extent(mesh).size) * one.scale * 1.25;
  return add(desk, one.name.replace(/ \d+$/, ""), mesh, {turn: one.turn, scale: one.scale, at: [tidy(one.at[0] + step), one.at[1], one.at[2]]});
}
/** Side by side at one even gap, in the order they stand, about their middle. */
function line(desk, ids, axis, gap) {
  const row = desk.objects.filter(one => ids.includes(one.id)).map(one => ({id: one.id, at: stand(desk, one), wide: Math.max(...extent(desk.shapes[one.shape]).size) * one.scale}))
    .sort((a, b) => a.at[axis] - b.at[axis]), step = gap ?? Math.max(...row.map(one => one.wide)) * 1.25, across = 1 - axis;
  const mean = a => row.reduce((sum, one) => sum + one.at[a], 0) / row.length, mid = [mean(0), mean(1)];
  return change(desk, ids, one => { const n = row.findIndex(o => o.id === one.id), at = [...one.at];
    at[axis] = tidy(at[axis] + mid[axis] + (n - (row.length - 1) / 2) * step - row[n].at[axis]); at[across] = tidy(at[across] + mid[across] - row[n].at[across]); return {at}; });
}
/** 💬 Words into the same operations: {op, desk} (undo and redo are the caller's), or {op: null} when they are not understood. ``say`` is the manuscript's table of
 * words, read from the top; ``right`` is the desk's axis and sign that points right on the screen. A name takes the objects it names, else the picked one. */
function told(desk, text, say, right = [0, 1]) {
  let rest = text.normalize("NFKC").toLowerCase().trim();
  const named = [], plain = one => one.name.normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N} ]/gu, "").trim();
  for (const one of [...desk.objects].sort((a, b) => plain(b).length - plain(a).length)) if (plain(one) && rest.includes(plain(one))) { named.push(one.id); rest = rest.replaceAll(plain(one), " "); }
  const all = /全部|全て|すべて|みんな/.test(rest), numbers = (rest.match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number), [n] = numbers;
  const spots = [...rest.matchAll(/([xyz])\s*(?:=|:|は|を)?\s*(-?\d+(?:\.\d+)?)/g)].map(m => ["xyz".indexOf(m[1]), +m[2]]);
  const op = spots.length && !/度|軸/.test(rest) ? "place" : say.find(row => row.words.split(" ").some(word => rest.includes(word)))?.op ?? null;
  const present = here(desk).map(one => one.id), away = desk.objects.filter(one => one.away).map(one => one.id), picked = present.includes(desk.picked) ? [desk.picked] : present.slice(-1);
  const ids = named.length ? named.filter(id => present.includes(id)) : all ? present : picked, done = next => ({op, desk: next, count: ids.length});
  if (op === "undo" || op === "redo" || op === null) return {op};
  if (op === "recall") { const back = named.length ? named.filter(id => away.includes(id)) : away; return {op, desk: recall(desk, back), count: back.length}; }
  if (op === "line") { const row = named.length > 1 ? ids : present, axis = /縦|奥/.test(rest) ? 1 - right[0] : right[0]; return row.length > 1 && !(n <= 0) ? {op, desk: line(desk, row, axis, n), count: row.length} : {op, desk, count: 0}; }
  if (!ids.length) return {op, desk, count: 0};
  if (op === "stow") return done(stow(desk, ids));
  if (op === "reset") return done(change(desk, ids, () => ({at: [0, 0, 0], turn: [0, 0, 0], scale: 1})));
  if (op === "copy") return desk.objects.length < MOST ? {op, desk: double(desk, ids[0]), count: 1} : {op, desk, count: 0};
  if (op === "floor") return done(change(desk, ids, one => ({at: [one.at[0], one.at[1], tidy(room(desk).mid[2] - extent(desk.shapes[one.shape]).foot[2])]})));
  if (op === "place") return done(change(desk, ids, one => { const at = [...one.at], {foot} = extent(desk.shapes[one.shape]); for (const [axis, to] of spots) at[axis] = tidy(to - foot[axis]); return {at}; }));
  if (op === "turn") {
    const axis = Math.max("xyz".indexOf(/([xyz])\s*軸/.exec(rest)?.[1] ?? "z"), 0), by = (n ?? 45) * (/左|反時計/.test(rest) || axis < 2 ? 1 : -1);   // from above, clockwise unless told
    return done(ids.reduce((next, id) => face(next, id, axis, /向き|角度/.test(rest) && n !== undefined ? n : desk.objects.find(one => one.id === id).turn[axis] + by), desk));
  }
  if (op === "scale") {
    const by = n ?? (/半分/.test(rest) ? .5 : /小さ/.test(rest) ? .8 : 1.25);
    return by > 0 ? done(ids.reduce((next, id) => grow(next, id, by, /倍率/.test(rest) ? 1 : desk.objects.find(one => one.id === id).scale), desk)) : {op, desk, count: 0};
  }
  const step = n ?? room(desk).side / 10, [axis, sign] = right, back = axis === 0 ? [1, sign] : [0, -sign];   // back: a quarter turn left of right, seen from above
  const [on, way] = /上/.test(rest) ? [2, 1] : /下/.test(rest) ? [2, -1] : /右/.test(rest) ? [axis, sign] : /左/.test(rest) ? [axis, -sign] : /奥/.test(rest) ? back : [back[0], -back[1]];
  return done(change(desk, ids, one => ({at: one.at.map((v, a) => a === on ? tidy(v + way * step) : v)})));
}
/** 📜 The desk as a file: shapes as they are, one row an object; and back, checked. */
const filed = desk => ({type: "desk", objects: desk.objects.map(({name, shape, at, turn, scale, away}) => ({name, shape, x: at[0], y: at[1], z: at[2],
  turn_x: turn[0], turn_y: turn[1], turn_z: turn[2], scale, away})), shapes: desk.shapes});
function opened(data, checkMesh) {
  const fields = ["name", "shape", "x", "y", "z", "turn_x", "turn_y", "turn_z", "scale", "away"], {objects, shapes} = data;
  if (Object.keys(data).length !== 3 || !Array.isArray(objects) || !objects.length || objects.length > MOST || !shapes || typeof shapes !== "object" || Array.isArray(shapes)) return null;
  for (const [key, mesh] of Object.entries(shapes)) { if (!/^s\d{1,6}$/.test(key) || !objects.some(one => one?.shape === key)) return null; checkMesh(mesh); }
  for (const one of objects) if (!one || typeof one !== "object" || Object.keys(one).length !== fields.length || !fields.every(key => Object.hasOwn(one, key)) || !Object.hasOwn(shapes, one.shape) ||
      typeof one.name !== "string" || !one.name.trim() || one.name.length > 40 || typeof one.away !== "boolean" || !fields.slice(2, 9).every(key => Number.isFinite(one[key])) || !(one.scale > 0)) return null;
  if (new Set(objects.map(one => one.name)).size !== objects.length) return null;
  return {objects: objects.map((one, n) => ({id: n + 1, name: one.name, shape: one.shape, at: [one.x, one.y, one.z], turn: [one.turn_x, one.turn_y, one.turn_z], scale: one.scale, away: one.away})),
          shapes, picked: objects.findIndex(one => !one.away) + 1 || 1};
}
"""
SCRIPT = r"""
import {downloadText} from "./vendor/pswb/js/records.js";
import {bindHand} from "./vendor/pswb/js/hand.js";
import {keeper} from "./vendor/pswb/js/ui.js";
const home = document.getElementById("model-source").closest("main") ?? document;   // ♻️ the view's own nodes, in the page or held out of it while another view shows
const $ = id => home.querySelector("#model-" + id);
const source = $("source"), view = $("view"), status = $("status"), save = $("save");
const words = input.words, picker = $("case");
const currentSample = () => Object.keys(input.samples).find(key => input.samples[key] === source.value) ?? "";
const syncSample = () => { picker.value = currentSample(); };
const say = key => { status.textContent = words[key]; };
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
""" + VALIDATE + DESK + r"""
let saved, plotly, webgl, revision = 0;
const unit = $("unit"), ground = $("ground"), inspectBtn = $("inspect");
const saveGlb = $("save-glb"), saveStl = $("save-stl"), metrics = $("metrics");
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
function clearSave() {
  saved = undefined;
  save.hidden = inspectBtn.hidden = saveGlb.hidden = saveStl.hidden = true;
  clearMetrics();
}
function prepareSave(data) {
  saved = data;
  save.hidden = inspectBtn.hidden = saveGlb.hidden = saveStl.hidden = false;
}
unit.addEventListener("change", clearMetrics);
inspectBtn.addEventListener("click", async () => {
  const data = saved;
  if (!data || inspectBtn.disabled) return;
  inspectBtn.disabled = true;
  say("inspecting");
  try {
    const info = await askMesh("mesh-inspect", {mesh: data, unit: unit.value});
    if (saved !== data) return;
    showMetrics(info);
    say("inspected");
  } catch (error) {
    if (saved === data) sayMeshError(error);
  } finally {
    inspectBtn.disabled = false;
  }
});
async function exportMesh(fmt, button, doneKey) {
  const data = saved;
  if (!data || button.disabled) return;
  button.disabled = true;
  try {
    const made = await askMesh("mesh-export", {mesh: data, format: fmt, unit: unit.value, ground: ground.checked});
    if (saved !== data) return;
    const raw = Uint8Array.from(atob(made.base64), ch => ch.charCodeAt(0));
    downloadText(made.filename, raw, made.type);
    if (made.inspection) showMetrics(made.inspection);
    say(doneKey);
  } catch (error) {
    if (saved === data) sayMeshError(error);
  } finally {
    button.disabled = false;
  }
}
saveGlb.addEventListener("click", event => {
  event.preventDefault();
  exportMesh("glb", saveGlb, "exported_glb");
});
saveStl.addEventListener("click", event => {
  event.preventDefault();
  exportMesh("stl", saveStl, "exported_stl");
});
// 💾 The mesh is kept as a TOON original; if the room cannot start, the same mesh is kept as JSON instead.
save.addEventListener("click", async event => {
  event.preventDefault();
  const data = saved;
  if (!data) return;
  const text = await askToon("dump", data).catch(() => null);
  if (saved !== data) return;
  if (text === null) say("toon_unavailable");
  downloadText(...text === null ? ["mesh3d.json", JSON.stringify(data, null, 2) + "\n"] : ["mesh3d.toon", text, "text/plain"]);
});
// 🧰 One state for the finger, the buttons and the words: ``past[now]`` is the desk, and every operation adds the next one.
let past = [], now = -1, editing = 0, drawn, held = null, loose = null, settling;
const [keptDesk, keepDesk] = keeper("pswb-drafts:myon-portable-model-desk"), said = $("said"), list = $("objects"), ask = $("say");
const desk = () => past[now], find = id => desk().objects.find(one => one.id === id), shapeOf = id => desk().shapes[find(id).shape];
const tell = (key, count = "") => { said.textContent = words[key].replace("{0}", count); };
const texts = new WeakMap();   // the text each mesh was written in (TOON or JSON)
function setSource(text) {     // the editor shows what is drawn: not an edit, but the draft and the 📚 mark follow
  drawn = source.value = text;
  source.dispatchEvent(new Event("input", {bubbles: true}));
}
function edit(id) {
  editing = id;
  const mesh = shapeOf(id), text = texts.get(mesh) ?? JSON.stringify(mesh, null, 2);
  if (text === source.value) drawn = text;
  else setSource(text);
  formatLabel.textContent = format(text).toUpperCase();
  if (saved !== mesh) { clearSave(); prepareSave(mesh); }
}
function refresh() {
  keepDesk(JSON.stringify({desk: filed(desk()), picked: desk().objects.findIndex(one => one.id === desk().picked), text: drawn}));
  $("save-desk").hidden = false;
  list.replaceChildren(...desk().objects.map(one => {
    const chip = document.createElement("button");
    chip.type = "button"; chip.className = "ui-button"; chip.dataset.object = one.id;
    chip.textContent = (one.away ? "🎒 " : "") + one.name;
    chip.toggleAttribute("data-away", one.away);
    chip.title = one.away ? words.call_back : words.choose;
    chip.setAttribute("aria-label", `${one.name} ${chip.title}`);
    if (!one.away) chip.setAttribute("aria-pressed", String(one.id === desk().picked));
    return chip;
  }));
  for (const [step, off] of [[-1, now <= 0], [1, now >= past.length - 1]]) for (const button of home.querySelectorAll(`#model-tools [data-step="${step}"]`)) button.disabled = off;
}
function commit(next, show = true) {
  if (now < 0 || next !== desk()) { past = [...past.slice(Math.max(0, now - 38), now + 1), next]; now = past.length - 1; }
  refresh();
  if (show) return paint(desk());
}
function select(id) {
  past[now] = {...desk(), picked: id};
  if (source.value === drawn) edit(id);   // unapplied text stays, and stays its own object's
  refresh();
  return paint(desk());
}
function step(by) {
  if (!past[now + by]) return tell("nothing");
  now += by;
  if (source.value === drawn && desk().objects.length) edit(find(desk().picked) ? desk().picked : desk().objects[0].id);
  refresh(); paint(desk()); tell(by < 0 ? "did_undo" : "did_redo");
}
// 🎨 Plotly draws the shapes where they stand; one frame at a time, always the newest desk.
const lens = () => view._fullLayout?.scene?._scene;
let wanted = null, painting = null;
const paint = (state, space = room(state)) => { wanted = [state, space]; return painting ??= (async () => {
  try { while (wanted) { const next = wanted; wanted = null; await draw(...next); } return null; }
  catch (error) { wanted = null; return error?.message || "unavailable"; }
  finally { painting = null; }
})(); };
async function draw(state, {mid, side, low, high}) {
  let failure = "webgl_unavailable";
  try {
    if (!hasWebgl()) throw Error();
    failure = "plotly_unavailable";
    plotly ??= await load();
    failure = "unavailable";
    if (view.dataset.state) { view.replaceChildren(); delete view.dataset.state; view.setAttribute("aria-label", words.preview); }
    const meshes = here(state).map(one => { const {i, j, k} = state.shapes[one.shape], {x, y, z} = placed(state.shapes[one.shape], one);
      return {type: "mesh3d", x, y, z, i, j, k, name: one.name, color: input.colors[(one.id - 1) % input.colors.length], flatshading: true}; });
    // 🟩 the edge of the desk, and under the picked object the square it stands on
    const square = ([x, y], half) => [[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]].map(([a, b]) => [x + a * half, y + b * half, low]);
    const one = here(state).find(o => o.id === state.picked), edge = square(mid, side * .45);
    if (one) edge.push([null, null, null], ...square(stand(state, one), Math.max(...extent(state.shapes[one.shape]).size.slice(0, 2)) * one.scale * .6));
    const axis = range => ({range, showspikes: false});
    await plotly.renderFigure(view, {data: [...meshes, {type: "scatter3d", mode: "lines", x: edge.map(p => p[0]), y: edge.map(p => p[1]), z: edge.map(p => p[2]),
        line: {color: "#888888", width: 4}, hoverinfo: "skip", showlegend: false}],
      layout: {autosize: true, margin: {l: 0, r: 0, b: 0, t: 0}, showlegend: false, uirevision: "model-studio",
        scene: {aspectmode: "data", xaxis: axis([mid[0] - side / 2, mid[0] + side / 2]), yaxis: axis([mid[1] - side / 2, mid[1] + side / 2]), zaxis: axis([low, high]),
          camera: lens()?.getCamera() ?? {eye: {x: .3, y: -1.5, z: .9}}}},   // a finger's turn of the view is not in Plotly's layout yet: hand it over as it is
      config: {responsive: true, displaylogo: false}}, {inheritTheme: true});
    for (const tagged of view.querySelectorAll(".gl-container > [id]")) tagged.removeAttribute("id");   // 🆔 Plotly's id="scene", as 🪄 does
  } catch {
    // The failed current preview is not the old mesh; keep the validated source and export.
    try { plotly?.purge(view); } catch {}
    view.dataset.state = "unavailable"; view.textContent = words[failure]; view.setAttribute("aria-label", words[failure]);
    throw Error(failure);
  }
}
// ✋ A point of the view becomes rays into the desk: the point itself, then a ring around it, so a rough touch still takes what is beside it.
function sight() {
  const scene = lens(), camera = scene?.glplot?.cameraParams;
  if (!camera?.view || view.dataset.state) return null;
  const times = (a, b) => Array.from({length: 16}, (_, n) => [0, 1, 2, 3].reduce((sum, k) => sum + a[k * 4 + n % 4] * b[(n >> 2) * 4 + k], 0));
  const scaled = Array.from(camera.model, (n, at) => at < 12 ? n * scene.dataScale[at >> 2] : n), matrix = times(camera.projection, times(camera.view, scaled));
  const box = scene.container.getBoundingClientRect(), own = view.getBoundingClientRect();
  return ({x, y}, dx = 0, dy = 0) => ray(matrix, (x + dx + own.left - box.left) / box.width * 2 - 1, 1 - (y + dy + own.top - box.top) / box.height * 2);
}
const ring = [[0, 0], ...[0, 1, 2, 3, 4, 5, 6, 7].map(n => [16 * Math.cos(n * Math.PI / 4), 16 * Math.sin(n * Math.PI / 4)])];
const under = (state, look, point) => look && pick(state, ring.map(([dx, dy]) => look(point, dx, dy)));
const settle = () => { clearTimeout(settling); if (loose) { const next = loose; loose = null; commit(next, false); } };
const above = () => (lens()?.getCamera().eye.z ?? 1) >= 0 ? -1 : 1;   // clockwise on the screen, seen from above, is a turn below zero
bindHand(view, {
  grab(point) {
    settle();
    const look = now >= 0 ? sight() : null, got = under(desk(), look, point);
    if (!got) return false;
    const base = {...desk(), picked: got.id};
    held = {...got, look, base, first: look(point), space: room(base), next: base, leaving: false};
    return true;
  },
  move(point) {
    const {desk: next, leaving} = follow(held.base, held, held.look(point), held.first), {width, height} = view.getBoundingClientRect();
    held.next = next ?? held.next;
    held.leaving = leaving || point.x < 0 || point.y < 0 || point.x > width || point.y > height;
    if (view.hasAttribute("data-leaving") !== held.leaving) {
      view.toggleAttribute("data-leaving", held.leaving);
      if (held.leaving) tell("let_go"); else said.textContent = "";
    }
    paint(held.next, held.space);
  },
  spread({scale, turn}) {
    const one = held.base.objects.find(o => o.id === held.id);
    held.next = face(grow(held.base, held.id, scale, one.scale), held.id, 2, one.turn[2] + turn * above());
    paint(held.next, held.space);
  },
  drop({vx, vy, tap}) {
    const {id, base, next, leaving} = held; held = null;
    view.removeAttribute("data-leaving");
    if (tap) return select(id);
    const thrown = leaving || Math.hypot(vx, vy) > Math.max(1000, 2.5 * view.clientWidth);
    past[now] = {...desk(), picked: id};
    if (source.value === drawn) edit(id);
    commit(thrown ? stow(base, [id]) : next);
    tell(thrown ? "did_stow" : "did_hand", 1);
  },
  cancel() { held = null; view.removeAttribute("data-leaving"); paint(desk()); },
  over(point) { const got = now >= 0 && under(loose ?? desk(), sight(), point); if (got && got.id !== over) { settle(); over = got.id; } return Boolean(got); },
  nudge({scale, turn}) {
    const one = (loose ?? desk()).objects.find(o => o.id === over);
    loose = {...face(grow(loose ?? desk(), over, scale, one.scale), over, 2, one.turn[2] + turn * above()), picked: over};
    paint(loose);
    clearTimeout(settling); settling = setTimeout(settle, 300);   // one turn of the wheel is one step back
  },
});
let over = 0;
// 💬 Words: the box, and the buttons, which only say the same words for you. (🎙️ A voice could call run() with what it heard.)
const right = () => { const camera = lens()?.getCamera(); if (!camera) return [0, 1];
  const [fx, fy] = [camera.center.x - camera.eye.x, camera.center.y - camera.eye.y]; return Math.abs(fy) >= Math.abs(fx) ? [0, Math.sign(fy) || 1] : [1, -Math.sign(fx)]; };
function run(text) {
  if (now < 0) return false;
  settle();
  const got = told(desk(), text, input.say, right());
  if (got.op === null) { tell("unheard"); return false; }
  if (got.op === "undo" || got.op === "redo") { step(got.op === "undo" ? -1 : 1); return true; }
  if (!got.count) { tell("nothing"); return true; }
  commit(got.desk);
  if (got.op === "copy") select(desk().picked);
  tell("did_" + got.op, got.count);
  return true;
}
$("tools").addEventListener("click", event => { const button = event.target.closest("[data-say]"); if (button) run(button.dataset.say); });
$("words").addEventListener("submit", event => { event.preventDefault(); if (ask.value.trim() && run(ask.value)) ask.value = ""; });
list.addEventListener("click", event => {
  const chip = event.target.closest("[data-object]"), id = Number(chip?.dataset.object);
  if (!chip) return;
  settle();
  if (!find(id).away) return select(id);
  commit(recall(desk(), [id])); tell("did_recall", 1);
});
$("save-desk").addEventListener("click", async event => {
  event.preventDefault(); settle();
  const data = filed(desk()), text = await askToon("dump", data).catch(() => null);
  downloadText(...text === null ? ["desk.json", JSON.stringify(data, null, 2) + "\n"] : ["desk.toon", text, "text/plain"]);
});
source.addEventListener("input", () => {
  syncSample();
  if (source.value === drawn) { if (now >= 0 && !saved && !$("apply").disabled) { prepareSave(shapeOf(editing)); formatLabel.textContent = format(drawn).toUpperCase(); say("rendered"); } return; }
  revision++; clearSave(); formatLabel.textContent = ""; say("changed");
});
const finish = async startedAt => { const failure = await paint(desk()); if (revision === startedAt) say(failure ? "editable" : "rendered"); };
/** 📐 The text becomes the shape of the object it is shown for (its place stays), or, when it is a desk, the whole desk; ↩️ goes back either way. */
async function render(imported, name) {
  if ($("apply").disabled) return;
  clearSave(); settle();
  const startedAt = revision, text = imported ?? source.value;
  $("apply").disabled = $("case").disabled = $("file").disabled = true;
  formatLabel.textContent = "";
  say("ready");
  try {
    let next, id;
    try {
      const data = await readText(text);
      if (data?.type === "desk") {
        next = opened(data, checkMesh); id = next?.picked;
        if (!next) throw Error(words.invalid_desk);
      } else {
        checkMesh(data);
        if (now >= 0) id = find(editing) ? editing : desk().objects[0].id;
        next = now < 0 ? add({objects: [], shapes: {}, picked: 0}, name ?? words.solid, data)
          : JSON.stringify(shapeOf(id)) === JSON.stringify(data) ? desk() : reshape(desk(), id, data, name);
        id ??= next.picked;
        texts.set(next.shapes[next.objects.find(one => one.id === id).shape], text);
      }
    } catch (error) {
      if (revision === startedAt) status.textContent = error.message;
      return;
    }
    if (revision !== startedAt) return;
    commit(next, false); edit(id); refresh();
    await finish(startedAt);
  } finally {
    $("apply").disabled = $("case").disabled = $("file").disabled = false;
  }
}
$("apply").addEventListener("click", () => render());
picker.addEventListener("change", () => {   // 📚 the pull-down at the top: the existing pyramid and generated hair specimens.
  const next = input.samples[picker.value], name = picker.selectedOptions[0]?.text.replace(/（.*$/, "");
  if (next === undefined || (!currentSample() && !window.confirm(words.replace_sample))) {
    syncSample();
    return;
  }
  source.value = next;
  source.dispatchEvent(new Event("input", {bubbles:true}));
  render(undefined, name);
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
// 💾 The desk as this browser last had it; a first visit, or a record that no longer reads, starts from the text.
const kept = (() => { try { const {desk: data, picked, text} = JSON.parse(keptDesk()), next = opened(data, checkMesh);
  return next && typeof text === "string" ? {next: {...next, picked: next.objects[picked]?.id ?? next.picked}, text} : null; } catch { return null; } })();
if (kept) {
  past = [kept.next]; now = 0; editing = kept.next.picked;
  if (kept.text) texts.set(shapeOf(editing), kept.text);
  edit(editing); refresh(); say("ready"); finish(revision);
} else render(undefined, picker.selectedOptions[0]?.text.replace(/（.*$/, ""));
"""


def desk_panel(data, words):
    """✋ Under the preview: the buttons (each says its ``say`` for the reader), the desk's objects and the box for words, all from the manuscript."""
    attr = lambda value: html.escape(str(value), quote=True)   # noqa: E731
    steps = {"undo": ' data-step="-1" disabled', "redo": ' data-step="1" disabled'}
    known = {row["op"]: row["words"].split(" ") for row in data["say"]}
    op_of = lambda said: next((op for op, words in known.items() if any(word in said for word in words)), None)   # noqa: E731
    buttons = "".join(f'<button type="button" class="ui-button" data-say="{attr(row["say"])}" title="{attr(row["title"])}" '
                      f'aria-label="{attr(row["title"])}"{steps.get(op_of(row["say"]), "")}>{attr(row["icon"])}</button>' for row in data["buttons"])
    phrases = "".join(f'<option value="{attr(phrase)}">' for phrase in data["phrases"])
    return (f'<div id="model-tools" role="toolbar" aria-label="{attr(words["tools"])}">{buttons}</div>'
            f'<div id="model-objects" role="group" aria-label="{attr(words["objects"])}"></div>'
            f'<form id="model-words"><input class="ui-input" type="text" id="model-say" list="model-phrases" autocomplete="off" enterkeyhint="send" '
            f'aria-label="{attr(words["say_label"])}" placeholder="{attr(words["say_label"])}"><datalist id="model-phrases">{phrases}</datalist>'
            f'<button type="submit" class="ui-button" id="model-send" title="{attr(words["send"])}" aria-label="{attr(words["send"])}">📨</button></form>'
            f'<p id="model-said" role="status" aria-live="polite">{attr(words["hand_ready"])}</p>')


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
    values["apply_attrs"] = psw_theme.design_label_attrs(words["apply"])
    values.update(title=html.escape(title, quote=True),
                  specimen=html.escape(json.dumps(SAMPLE, indent=2), quote=False))
    from scripts.hair_mesh import hair_mesh
    data = rich.app_data(manuscript, "model-studio")
    hair = data["hair"]
    samples = {"json": json.dumps(SAMPLE, indent=2), "toon": rich._toon().dump_toon(SAMPLE).rstrip("\n"),
               "hair-original": json.dumps(hair_mesh(hair), indent=2),
               "hair-cut": json.dumps(hair_mesh(hair, cut=True), indent=2)}
    values["picker"] = rich.library_picker(ui, [("json", words["sample"] + "（JSON）"), ("toon", words["sample"] + "（TOON）"),
                                               ("hair-original", words["hair_original"]), ("hair-cut", words["hair_cut"])],
                                              id="model-case", library=data.get("library"))   # 📚 as 📄 PDF工房's, at the top of the page
    preview = '<section data-ui-design-region="preview" data-ui-design-live aria-label="{preview}"><div id="model-view" data-state="pending" role="img" aria-label="{preview}">{ready}</div>'.format_map(values) + desk_panel(data, words) + '</section>'
    editor = """<section data-ui-design-region="source" data-ui-design-live aria-label="{source}">
<label for="model-source">{source} <output id="model-format" class="ui-tag" for="model-source"></output>
<textarea class="ui-input" id="model-source" data-ui-draft="myon-portable-model" rows="15" spellcheck="false" autocomplete="off" placeholder="{source}">{specimen}</textarea></label>
<div class="ui-studio-row">
<button type="button" class="ui-button" id="model-apply"{apply_attrs}>{apply}</button>
<label class="ui-button">{open}<input type="file" id="model-file" accept=".json,.toon,application/json" data-chrome-io="{open}" hidden></label>
<button type="button" class="ui-button" id="model-save" data-chrome-io="{save}" hidden>{save}</button>
<button type="button" class="ui-button" id="model-save-desk" data-chrome-io="{save_desk}" hidden>{save_desk}</button>
</div>
<div class="ui-model-ar-bar">
<label for="model-unit">{unit_label} <select id="model-unit" class="ui-input"><option value="mm" selected>mm</option><option value="cm">cm</option><option value="m">m</option></select></label>
<label class="ui-model-check"><input type="checkbox" id="model-ground" checked> {ground_label}</label>
<button type="button" class="ui-button" id="model-inspect" hidden>{inspect}</button>
<button type="button" class="ui-button" id="model-save-glb" data-chrome-io="{save_glb}" hidden>{save_glb}</button>
<button type="button" class="ui-button" id="model-save-stl" data-chrome-io="{save_stl}" hidden>{save_stl}</button>
</div>
<p id="model-status" role="status" aria-live="polite">{ready}</p>
<dl id="model-metrics" class="ui-model-metrics" hidden></dl>
</section>""".format_map(values)
    workspace = '<div class="ui-grid" data-model-workspace data-ui-design-workspace>' + rich.region_html(layout["workspace"], {
        "preview": preview, "source": editor,
    }) + '</div>'
    body = ('<main class="ui-page" id="model-design-panel"' + design["root"] + '><h1>{title}</h1>').format_map(values) + rich.region_html(layout["page"], {
        "library": values["picker"] + design["chooser"], "workspace": workspace,
    }) + '<noscript><p>{noscript}</p></noscript></main>'.format_map(values)
    entry = runpy.run_path(str(ROOT / "vendor/browser_entry.py"))["entry_module"](
        "./vendor/plotly.js", SCRIPT, data={"words": words, "samples": samples, "say": data["say"], "colors": data["colors"]})
    chrome = psw_chrome.chrome_rows_script({"settings": design["settings"]})
    page = psw_page.render_document(title=title, trusted_html=body + chrome + _psw_shared.module_script(entry),
                              css=psw_sources.bundled_css() + CSS + design["css"] + rich.LIBRARY_PICKER_CSS)
    return {"tools/#model-studio": psw_page.add_part(page, {"js": rich.document_design_js(design, "model-design-panel")})}   # ⚙️ the shared preference binder
