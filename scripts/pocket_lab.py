"""🪄 Simulations that run in the page, made from MAKIMONO's browser modules (Plotly, numpy-ts, gifenc, Tone).

The manuscript (docs/site.md#simulation, its ``app: simulation`` fence) holds what each one is called, what it shows and the
numbers it starts from (``sims`` and ``params``) and the actual experiment selection (``categories``); each engine below is pure (``compute`` the frames once, then ``figure`` /
``pixels`` / ``sound`` for one frame), so Node runs it without a browser. The page loads only the modules a simulation uses.
"""
import html
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/site.md#simulation"
TOOL = "simulation"
MODULES = {"plotly": "./vendor/plotly.js", "np": "./vendor/numpy-ts.mjs", "gifenc": "./vendor/gifenc.mjs",
           "tone": "./vendor/tone-studio.min.js", "records": "./vendor/pswb/js/records.js"}
CSS = """
.pocket-lab{display:grid;gap:16px}
.pocket-lab .ui-card{min-width:0;display:grid;gap:var(--ui-pocket-space);align-content:start}
.pocket-lab .ui-studio-row{display:flex;flex-wrap:wrap;gap:12px 16px;align-items:end}
.pocket-lab .ui-studio-row label{display:inline-grid;gap:4px;font-size:.875em;min-width:0}
.pocket-lab .ui-studio-row input[type=number]{width:12ch;min-width:12ch;box-sizing:border-box}
.pocket-lab [role=status]{text-wrap:balance;overflow-wrap:anywhere}
.pocket-view{width:100%;height:clamp(240px,40vh,400px);min-width:0;overflow:hidden}
canvas.pocket-view{height:auto;aspect-ratio:1;max-height:400px;object-fit:contain;image-rendering:pixelated}
.pocket-lab input[type=range]{width:100%;min-height:44px}
.pocket-lab .pocket-lead,.ui-studio-lead{margin:0 0 12px}
.ui-studio-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:8px 0}
.ui-studio-output{min-width:0}
.ui-studio-details{margin:8px 0}
.pocket-navigation{min-width:0;display:grid;gap:var(--ui-pocket-space);margin-bottom:16px}
.pocket-navigation h2,.pocket-navigation h3,.pocket-lab h3{margin:0}
.pocket-nav-row{display:flex;flex-wrap:wrap;gap:var(--ui-pocket-space)}
.pocket-navigation .ui-button{white-space:normal;overflow-wrap:anywhere;min-width:0;min-height:44px}
.pocket-navigation button[aria-pressed=true]{background:var(--ui-accent);color:var(--ui-bg)}
.pocket-experiments{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,var(--ui-pocket-card)),1fr));gap:var(--ui-pocket-space);align-items:stretch}
.pocket-experiments button{text-align:start;height:100%;display:flex;align-items:center}
.pocket-quiz{display:grid;gap:var(--ui-pocket-space);min-width:0}
:is([data-simulation-library],.pocket-quiz) :is(.ffss-experiment,.dw-scrub,.dw-plot){max-width:100%;min-width:0}
.pocket-quiz .dw-plot img,[data-simulation-library] .dw-plot img,.tool-manuscript .dw-plot img{display:block;max-width:100%;height:auto}
:is([data-simulation-library],.pocket-quiz) .dw-read li{overflow-wrap:normal}
:is([data-simulation-library],.pocket-quiz) .dw-read li span{white-space:nowrap}
.pocket-navigation [hidden]{display:none}
.pocket-workspace,.pocket-conditions,.pocket-observation{display:grid;gap:var(--ui-pocket-space);min-width:0}
/* The compact desk changes only geometry of the existing controls. Fixed live
   Plotly/canvas, range and readout nodes remain in the observation region. */
[data-ui-design-scope=simulation][data-ui-design=compact] .pocket-conditions .ui-studio-row{
  display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--ui-pocket-space);align-items:end}
[data-ui-design-scope=simulation][data-ui-design=compact] .pocket-conditions .ui-studio-row label{
  min-width:0;overflow-wrap:anywhere}
[data-ui-design-scope=simulation][data-ui-design=compact] .pocket-conditions .ui-studio-row input[type=number]{
  width:100%;min-width:0;min-height:44px;box-sizing:border-box}
[data-ui-design-scope=simulation][data-ui-design=compact] .pocket-conditions .ui-studio-row .ui-button{
  min-width:0;min-height:44px;white-space:normal;overflow-wrap:anywhere}
@media(min-width:901px){
  [data-ui-design-scope=simulation][data-ui-design=compact] .pocket-workspace{
    grid-template-columns:minmax(0,1fr) minmax(0,2fr);align-items:start}
}
"""
# 🧩 Each engine: compute(p, lib) → {frames, ...} once; then, for frame t, figure(r, t, p) → a Plotly figure, or
# pixels(r, t, p) → {width, height, palette, index} (gifenc's indexed frame), and readout(r, t, p) → a short line;
# sound(r, p) → {notes:[{freq, seconds}]} for ▶. ``uses`` names the modules (MODULES) it needs.
ENGINES = {}
ENGINES["heat"] = {"uses": ('plotly', 'np'), "js": r'''
({
  compute(p, lib) {
    const np = lib.np;
    const n = Math.round(Math.min(64, Math.max(16, p.n)));
    const a = Math.min(0.25, Math.max(0.01, p.alpha));
    const hot = p.hot;
    const frames = Math.round(Math.min(120, Math.max(10, p.frames)));
    const sub = Math.round(Math.min(16, Math.max(1, p.substeps)));
    const c = Math.floor(n / 2), h = Math.max(1, Math.round(n / 16));
    const init = new Float64Array(n * n);
    for (let i = c - h; i < c + h; i++) for (let j = c - h; j < c + h; j++) init[i * n + j] = hot;
    const mask = np.pad(np.ones([n - 2, n - 2]), 1);
    let u = np.reshape(np.array(Array.from(init)), [n, n]);
    const snap = (x) => Float64Array.from(np.ravel(x).data);
    const grids = [snap(u)], maxT = [np.max(u)], total = [np.sum(u)];
    for (let f = 1; f < frames; f++) {
      for (let s = 0; s < sub; s++) {
        const nb = np.add(np.add(np.roll(u, 1, 0), np.roll(u, -1, 0)), np.add(np.roll(u, 1, 1), np.roll(u, -1, 1)));
        const lap = np.subtract(nb, np.multiply(u, 4));
        u = np.multiply(np.add(u, np.multiply(lap, a)), mask);
      }
      grids.push(snap(u)); maxT.push(np.max(u)); total.push(np.sum(u));
    }
    return { frames, n, alpha: a, grids, maxT, total };
  },
  figure(r, t, p) {
    const n = r.n, g = r.grids[t], z = [];
    for (let i = 0; i < n; i++) z.push(Array.from(g.subarray(i * n, (i + 1) * n)));
    const ax = { range: [-0.5, n - 0.5], showticklabels: false, ticks: "", showgrid: false, zeroline: false };
    return {
      // 🌡️ The range stays fixed across frames. More stops near the cold edge make the last few degrees visible.
      data: [{ type: "heatmap", z, zmin: 0, zmax: p.hot,
        colorscale: [[0, "#D6EAF8"], [0.01, "#A7D2F0"], [0.03, "#5A9DD8"], [0.1, "#2166AC"],
          [0.25, "#38B8C0"], [0.5, "#FDE68A"], [0.75, "#F97316"], [1, "#B91C1C"]],
        colorbar: { title: { text: "℃" } } }],
      layout: {
        xaxis: { ...ax, title: { text: "🧱 金属板" }, constrain: "domain" },
        yaxis: { ...ax, scaleanchor: "x", scaleratio: 1, constrain: "domain" },
      },
    };
  },
  readout(r, t, p) {
    return `⏱️ ${t + 1} / ${r.frames}　🔥 最高 ${r.maxT[t].toFixed(1)} ℃　♨️ 熱の合計 ${Math.round(r.total[t])}`;
  },
})
'''}
ENGINES["orbit"] = {"uses": ('plotly',), "js": r'''
({
  compute(p) {
    const m = [1, 1, p.mass3], G = 1, eps = 0.05, eps2 = eps * eps, dt = 0.002, K = 4, h = dt / K;
    const F = Math.max(1, Math.min(120, Math.round(p.frames))), S = Math.max(1, Math.round(p.substeps));
    const M = m[0] + m[1] + m[2], tilt = p.tilt * Math.PI / 180;
    // 🔺 Lagrange triangle (side 1) in the xy plane, centred on the centre of mass
    const x = new Float64Array(9), v = new Float64Array(9), a = new Float64Array(9);
    for (let i = 0; i < 3; i++) {
      const th = Math.PI / 2 + 2 * Math.PI * i / 3, R = 1 / Math.sqrt(3);
      x[3 * i] = R * Math.cos(th); x[3 * i + 1] = R * Math.sin(th);
    }
    let c = [0, 0, 0];
    for (let i = 0; i < 3; i++) for (let k = 0; k < 3; k++) c[k] += m[i] * x[3 * i + k] / M;
    for (let i = 0; i < 3; i++) for (let k = 0; k < 3; k++) x[3 * i + k] -= c[k];
    // 🌀 rigid rotation ω (circular for speed=1), each velocity tipped about its radius by `tilt`
    const w = Math.sqrt(G * M) * p.speed;
    for (let i = 0; i < 3; i++) {
      const rx = x[3 * i], ry = x[3 * i + 1], r = Math.hypot(rx, ry);
      v[3 * i] = Math.cos(tilt) * -w * ry; v[3 * i + 1] = Math.cos(tilt) * w * rx;
      v[3 * i + 2] = Math.sin(tilt) * w * r * (i === 1 ? -1 : 1);
    }
    c = [0, 0, 0];
    for (let i = 0; i < 3; i++) for (let k = 0; k < 3; k++) c[k] += m[i] * v[3 * i + k] / M;
    for (let i = 0; i < 3; i++) for (let k = 0; k < 3; k++) v[3 * i + k] -= c[k];
    const accel = () => {
      a.fill(0);
      for (let i = 0; i < 3; i++) for (let j = i + 1; j < 3; j++) {
        const dx = x[3 * j] - x[3 * i], dy = x[3 * j + 1] - x[3 * i + 1], dz = x[3 * j + 2] - x[3 * i + 2];
        const r2 = dx * dx + dy * dy + dz * dz + eps2, f = G / (r2 * Math.sqrt(r2));
        a[3 * i] += f * m[j] * dx; a[3 * i + 1] += f * m[j] * dy; a[3 * i + 2] += f * m[j] * dz;
        a[3 * j] -= f * m[i] * dx; a[3 * j + 1] -= f * m[i] * dy; a[3 * j + 2] -= f * m[i] * dz;
      }
    };
    const energy = () => {
      let e = 0;
      for (let i = 0; i < 3; i++) e += 0.5 * m[i] * (v[3 * i] ** 2 + v[3 * i + 1] ** 2 + v[3 * i + 2] ** 2);
      for (let i = 0; i < 3; i++) for (let j = i + 1; j < 3; j++) {
        const dx = x[3 * j] - x[3 * i], dy = x[3 * j + 1] - x[3 * i + 1], dz = x[3 * j + 2] - x[3 * i + 2];
        e -= G * m[i] * m[j] / Math.sqrt(dx * dx + dy * dy + dz * dz + eps2);
      }
      return e;
    };
    const mom = () => [0, 1, 2].map(k => m[0] * v[k] + m[1] * v[3 + k] + m[2] * v[6 + k]);
    const pos = new Float64Array(F * 9), E = new Float64Array(F), P = new Float64Array(F * 3);
    let pScale = 0;
    for (let i = 0; i < 3; i++) pScale += m[i] * Math.hypot(v[3 * i], v[3 * i + 1], v[3 * i + 2]);
    const store = f => { pos.set(x, f * 9); E[f] = energy(); P.set(mom(), f * 3); };
    accel(); store(0);
    for (let f = 1; f < F; f++) {
      for (let s = 0; s < S * K; s++) { // 🐸 leapfrog: kick-drift-kick, K micro-steps per step
        for (let q = 0; q < 9; q++) v[q] += 0.5 * h * a[q];
        for (let q = 0; q < 9; q++) x[q] += h * v[q];
        accel();
        for (let q = 0; q < 9; q++) v[q] += 0.5 * h * a[q];
      }
      store(f);
    }
    let lo = Infinity, hi = -Infinity;
    for (let q = 0; q < pos.length; q++) { lo = Math.min(lo, pos[q]); hi = Math.max(hi, pos[q]); }
    const mid = (lo + hi) / 2, half = (hi - lo) / 2 * 1.08 + 0.08;
    return { frames: F, pos, E, P, pScale, range: [mid - half, mid + half], dt: dt * S };
  },
  figure(r, t) {
    const col = ['#e4572e', '#2e86de', '#f2c14e'], data = [];
    for (let i = 0; i < 3; i++) {
      const X = [], Y = [], Z = [];
      for (let f = 0; f <= t; f++) { X.push(r.pos[f * 9 + 3 * i]); Y.push(r.pos[f * 9 + 3 * i + 1]); Z.push(r.pos[f * 9 + 3 * i + 2]); }
      data.push({ type: 'scatter3d', mode: 'lines', x: X, y: Y, z: Z, name: '⭐ 星' + (i + 1), line: { color: col[i], width: 4 }, hoverinfo: 'skip' });
    }
    for (let i = 0; i < 3; i++) {
      const o = t * 9 + 3 * i;
      data.push({ type: 'scatter3d', mode: 'markers', x: [r.pos[o]], y: [r.pos[o + 1]], z: [r.pos[o + 2]], showlegend: false, marker: { color: col[i], size: 8 } });
    }
    const ax = s => ({ range: r.range.slice(), title: { text: s }, autorange: false });
    return {
      data,
      layout: {
        margin: { l: 0, r: 0, t: 32, b: 0 }, font: { family: 'Meiryo, sans-serif' },
        title: { text: '🪐 三体の軌道' }, legend: { x: 0, y: 1 },
        scene: { aspectmode: 'cube', xaxis: ax('x'), yaxis: ax('y'), zaxis: ax('z') },
      },
    };
  },
  readout(r, t) {
    const d = Math.abs(r.E[t] - r.E[0]) / Math.abs(r.E[0]) * 100;
    return `⏱️ ${t + 1} / ${r.frames}　⚖️ ΔE ${d < 0.001 ? d.toExponential(1) : d.toFixed(3)} %`;
  },
})
'''}
ENGINES["brown"] = {"uses": ('plotly',), "js": r'''
({
  compute(p) {
    const cl = (v, a, b, d) => (Number.isFinite(+v) ? Math.min(b, Math.max(a, +v)) : d);
    const N = Math.round(cl(p.particles, 10, 2000, 300));
    const D = cl(p.D, 0.01, 10, 1);
    const dt = cl(p.dt, 0.001, 1, 0.05);
    const F = Math.round(cl(p.frames, 10, 120, 60));
    let s = Math.round(cl(p.seed, 1, 9999, 11)) >>> 0;
    const rnd = () => {
      s = (s + 0x6d2b79f5) >>> 0;
      let z = s;
      z = Math.imul(z ^ (z >>> 15), z | 1);
      z ^= z + Math.imul(z ^ (z >>> 7), z | 61);
      return ((z ^ (z >>> 14)) >>> 0) / 4294967296;
    };
    let spare = null;
    const gauss = () => {
      if (spare !== null) { const g = spare; spare = null; return g; }
      const u = 1 - rnd(), v = rnd();
      const m = Math.sqrt(-2 * Math.log(u)), a = 2 * Math.PI * v;
      spare = m * Math.sin(a);
      return m * Math.cos(a);
    };
    const step = Math.sqrt(2 * D * dt);
    const x = new Float64Array(N), y = new Float64Array(N);
    const px = [], py = [], time = [], msd = [];
    let lim = 0;
    for (let f = 0; f < F; f++) {
      if (f > 0) for (let i = 0; i < N; i++) { x[i] += step * gauss(); y[i] += step * gauss(); }
      let sq = 0;
      for (let i = 0; i < N; i++) {
        sq += x[i] * x[i] + y[i] * y[i];
        lim = Math.max(lim, Math.abs(x[i]), Math.abs(y[i]));
      }
      px.push(Float32Array.from(x)); py.push(Float32Array.from(y));
      time.push(f * dt); msd.push(sq / N);
    }
    const T = (F - 1) * dt;
    const range = Math.max(4 * Math.sqrt(2 * D * T), lim) * 1.05;
    const msdMax = Math.max(4 * D * T, ...msd) * 1.1;
    return { frames: F, N, D, dt, T, px, py, time, msd, range, msdMax };
  },
  figure(r, t) {
    const f = Math.max(0, Math.min(r.frames - 1, t | 0));
    const R = r.range;
    const ax = (title, range, domain, extra) => Object.assign({ title: { text: title }, range: [range[0], range[1]], domain, zeroline: false }, extra || {});
    return {
      data: [
        { type: "scatter", mode: "markers", x: Array.from(r.px[f]), y: Array.from(r.py[f]),
          marker: { size: 4, opacity: 0.6 }, name: "🎲 粒", xaxis: "x", yaxis: "y", showlegend: false },
        { type: "scatter", mode: "lines", x: r.time.slice(0, f + 1), y: r.msd.slice(0, f + 1),
          name: "📏 実測", xaxis: "x2", yaxis: "y2" },
        { type: "scatter", mode: "lines", x: [0, r.T], y: [0, 4 * r.D * r.T],
          line: { dash: "dash" }, name: "📐 4Dt", xaxis: "x2", yaxis: "y2" },
      ],
      layout: {
        font: { family: "Meiryo, メイリオ, sans-serif" },
        legend: { x: 0.56, y: 1, bgcolor: "rgba(0,0,0,0)" },
        xaxis: ax("🎲 x", [-R, R], [0, 0.44]),
        yaxis: ax("🎲 y", [-R, R], [0, 1], { anchor: "x", scaleanchor: "x", scaleratio: 1 }),
        xaxis2: ax("⏱️ 時間 t", [0, r.T], [0.56, 1], { anchor: "y2" }),
        yaxis2: ax("📏 MSD", [0, r.msdMax], [0, 1], { anchor: "x2" }),
      },
    };
  },
  readout(r, t) {
    const f = Math.max(0, Math.min(r.frames - 1, t | 0));
    const tt = r.time[f], g = (v) => (Math.abs(v) >= 100 ? v.toFixed(1) : v.toPrecision(3));
    return `🎞️ ${f + 1} / ${r.frames}　⏱️ t ${g(tt)}　📏 MSD ${g(r.msd[f])}　📐 4Dt ${g(4 * r.D * tt)}`;
  },
})
'''}
ENGINES["forest"] = {"uses": ('canvas', 'gifenc'), "js": r'''
({
  compute(p) {
    const n = Math.round(p.size), N = n * n, F = Math.max(1, Math.min(120, Math.round(p.frames)));
    let s = Math.round(p.seed) >>> 0;
    const rnd = () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    let cur = new Uint8Array(N);
    for (let i = 0; i < N; i++) cur[i] = rnd() < p.density ? 1 : 0;
    cur[(n >> 1) * n + (n >> 1)] = 2;
    const grids = [], trees = [], fires = [];
    const count = (g) => { let a = 0, b = 0; for (let i = 0; i < N; i++) { if (g[i] === 1) a++; else if (g[i] === 2) b++; } trees.push(a); fires.push(b); };
    grids.push(cur); count(cur);
    for (let f = 1; f < F; f++) {
      const nx = new Uint8Array(N);
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
        const i = y * n + x, c = cur[i], r = rnd();
        if (c === 2) nx[i] = 0;
        else if (c === 1) {
          const lit = (x > 0 && cur[i - 1] === 2) || (x < n - 1 && cur[i + 1] === 2) ||
                      (y > 0 && cur[i - n] === 2) || (y < n - 1 && cur[i + n] === 2);
          nx[i] = lit || r < p.lightning ? 2 : 1;
        } else nx[i] = r < p.grow ? 1 : 0;
      }
      cur = nx; grids.push(cur); count(cur);
    }
    return { frames: F, n, grids, trees, fires };
  },
  pixels(r, t) {
    return { width: r.n, height: r.n, palette: [[48, 36, 24], [40, 152, 64], [248, 136, 24]], index: r.grids[t] };
  },
  readout(r, t) {
    return `🎞️ ${t + 1} / ${r.frames}　🌲 ${r.trees[t]}　🔥 ${r.fires[t]}`;
  }
})
'''}
ENGINES["beat"] = {"uses": ('plotly', 'tone'), "js": r'''
({
  compute(p) {
    const f1 = +p.f1, f2 = +p.f2;
    const seconds = Math.max(0.05, +p.seconds);
    const win = Math.min(Math.max(0.01, +p.window), seconds);
    const frames = Math.min(120, Math.max(1, Math.round(+p.frames)));
    const sr = Math.min(40000, Math.floor(19999 / seconds));
    const n = Math.floor(seconds * sr) + 1;
    const t = new Float64Array(n), s = new Float64Array(n), env = new Float64Array(n);
    const w1 = 2 * Math.PI * f1, w2 = 2 * Math.PI * f2, wd = Math.PI * (f1 - f2);
    for (let i = 0; i < n; i++) {
      const x = i / sr;
      t[i] = x;
      s[i] = Math.cos(w1 * x) + Math.cos(w2 * x);
      env[i] = 2 * Math.abs(Math.cos(wd * x));
    }
    const starts = Array.from({ length: frames }, (_, k) => (frames > 1 ? k * (seconds - win) / (frames - 1) : 0));
    return { f1, f2, seconds, win, frames, sr, t, s, env, starts, df: Math.abs(f1 - f2) };
  },
  figure(r, k, p) {
    const a = r.starts[k], b = a + r.win;
    const i0 = Math.max(0, Math.floor(a * r.sr)), i1 = Math.min(r.t.length - 1, Math.ceil(b * r.sr));
    const buckets = 800, step = Math.max(1, Math.ceil((i1 - i0 + 1) / buckets));
    const x = [], y = [], ex = [], eu = [], ed = [];
    for (let i = i0; i <= i1; i += step) {
      const j1 = Math.min(i1, i + step - 1);
      let lo = i, hi = i;
      for (let j = i; j <= j1; j++) {
        if (r.s[j] < r.s[lo]) lo = j;
        if (r.s[j] > r.s[hi]) hi = j;
      }
      for (const j of lo < hi ? [lo, hi] : lo > hi ? [hi, lo] : [lo]) { x.push(r.t[j]); y.push(r.s[j]); }
      ex.push(r.t[i]); eu.push(r.env[i]); ed.push(-r.env[i]);
    }
    ex.push(r.t[i1]); eu.push(r.env[i1]); ed.push(-r.env[i1]);
    const dash = { width: 1.5, dash: "dash", color: "#d62728" };
    return {
      data: [
        { x, y, type: "scatter", mode: "lines", name: "🔊 合成音", line: { width: 1, color: "#1f77b4" } },
        { x: ex, y: eu, type: "scatter", mode: "lines", name: "〰️ 包絡線", line: dash },
        { x: ex, y: ed, type: "scatter", mode: "lines", name: "〰️ 包絡線", line: dash, showlegend: false },
      ],
      layout: {
        font: { family: "Meiryo, sans-serif" },
        xaxis: { range: [a, b], title: { text: "⏱️ 時間 (秒)" } },
        yaxis: { range: [-2.2, 2.2], title: { text: "🔊 振幅" } },
        legend: { orientation: "h", x: 0, y: 1 },
      },
    };
  },
  readout(r, k) {
    const a = r.starts[k].toFixed(2);
    if (r.df === 0) return `⏱️ ${a} 秒〜　🔊 うなりなし（同じ音）`;
    return `⏱️ ${a} 秒〜　🔊 うなり ${+r.df.toFixed(2)} 回/秒（周期 ${(1 / r.df).toFixed(3)} 秒）`;
  },
  sound(r) {
    return { notes: [{ freq: r.f1, seconds: r.seconds }, { freq: r.f2, seconds: r.seconds }] };
  },
})
'''}
SCRIPT = r"""
const words = input.words, root = document.querySelector("[data-pocket]");
let disposed = false;
const loaded = {};
const lib = name => loaded[name] ??= load(name);
const cards = [...root.querySelectorAll("[data-sim]")];
const picker = document.getElementById("simulation-case");
const navigation = document.querySelector("[data-pocket-navigation]");
const groups = [...navigation.querySelectorAll("[data-experiment-group]")];
const categoryButtons = [...navigation.querySelectorAll("[data-pick-category]")];
const experimentButtons = [...navigation.querySelectorAll("[data-pick-experiment]")];
function syncNavigation() {
  // 📚 the current library select is the single selection, even if opened from the shared sidebar.
  const active = experimentButtons.find(button => button.dataset.pickExperiment === picker.value);
  if (!active) return;
  const group = active.closest("[data-experiment-group]");
  for (const button of categoryButtons) button.setAttribute("aria-pressed", String(button.dataset.pickCategory === group.dataset.experimentGroup));
  for (const candidate of groups) candidate.hidden = candidate !== group;
  for (const button of experimentButtons) button.setAttribute("aria-pressed", String(button === active));
}
function chooseExperiment(value) {
  if (picker.value === value) return;
  picker.value = value;
  // The existing library handler switches the real app/library. No second panel state or calculation path.
  picker.dispatchEvent(new Event("change", {bubbles:true}));
}
for (const button of experimentButtons) button.addEventListener("click", () => chooseExperiment(button.dataset.pickExperiment));
for (const button of root.closest("main").querySelectorAll("[data-quiz-open-case]")) {
  button.addEventListener("click", () => chooseExperiment(button.dataset.quizOpenCase));
}
for (const button of categoryButtons) button.addEventListener("click", () => {
  const group = groups.find(group => group.dataset.experimentGroup === button.dataset.pickCategory);
  if (!group || !group.hidden) return;
  chooseExperiment(group.querySelector("[data-pick-experiment]").dataset.pickExperiment);
});
picker.addEventListener("change", () => { syncNavigation(); drawVisible(); });
syncNavigation();
// One authored design, bound by PSWB over the already-mounted live workshop controls.
let disposeDesign = null;
lib("records").then(({bindDesignPresets}) => {
  if (!disposed) disposeDesign = bindDesignPresets(root.closest("main"), input.design, {chromeKey:"simulation-design", view:"simulation"});
}).catch(() => {});
const urls = new Set();
function params(card) {
  return Object.fromEntries([...card.querySelectorAll("[data-param]")].map(el => [el.dataset.param, Number(el.value)]));
}
async function show(card, state) {
  const {engine, result, p} = state, t = Number(card.querySelector("[data-t]").value);
  const view = card.querySelector(".pocket-view");
  if (engine.figure) {
    const plotly = await lib("plotly");
    if (disposed) return;
    // 📐 Every figure's base: its engine's name keeps the zoom across frames (uirevision), and the lab's margin unless it sets one (🪐 orbit's 3D scene).
    const figure = engine.figure(result, t, p);
    figure.layout = {uirevision: card.dataset.engine, margin: {l: 48, r: 16, t: 16, b: 40}, ...figure.layout};
    await plotly.renderFigure(view, figure, {inheritTheme:true, config:{responsive:true, displaylogo:false}});
    // 🆔 Plotly tags a 3D plot's container id="scene" (it keeps its own reference); on a screen of views that id repeats, so drop it
    for (const tagged of view.querySelectorAll(".gl-container > [id]")) tagged.removeAttribute("id");
  } else {
    const frame = engine.pixels(result, t, p), context = view.getContext("2d");
    view.width = frame.width; view.height = frame.height;
    const image = context.createImageData(frame.width, frame.height);
    frame.index.forEach((k, i) => { const [r, g, b] = frame.palette[k]; image.data.set([r, g, b, 255], i * 4); });
    context.putImageData(image, 0, 0);
  }
  card.querySelector("[data-readout]").textContent = engine.readout(result, t, p);
}
async function gif(card, state, link) {
  const {GIFEncoder} = await lib("gifenc");
  const {engine, result, p} = state, encoder = GIFEncoder();
  for (let t = 0; t < result.frames; t++) {
    const frame = engine.pixels(result, t, p);
    encoder.writeFrame(frame.index, frame.width, frame.height, {palette: frame.palette, delay: 100});
  }
  encoder.finish();
  if (link.href) { URL.revokeObjectURL(link.href); urls.delete(link.href); }
  link.href = URL.createObjectURL(new Blob([encoder.bytes()], {type: "image/gif"}));
  urls.add(link.href);
  link.hidden = false;
}
async function run(card) {
  const engine = engines[card.dataset.engine], status = card.querySelector("[role=status]");
  const range = card.querySelector("[data-t]"), save = card.querySelector("[data-gif]");
  status.textContent = words.running;
  try {
    const p = params(card), result = engine.compute(p, {np: engine.uses.includes("np") ? await lib("np") : undefined});
    if (disposed) return;
    const state = card.pocket = {engine, result, p};
    range.max = result.frames - 1;
    range.value = result.frames - 1;
    if (card.hidden) card.querySelector("[data-readout]").textContent = engine.readout(result, result.frames - 1, p);
    else await show(card, state);
    if (save) await gif(card, state, save);
    if (!disposed) status.textContent = words.done;
  } catch (error) {
    if (!disposed) status.textContent = words.unavailable;
  }
}
for (const card of cards) {
  card.querySelector("[data-run]").addEventListener("click", () => run(card));
  card.querySelector("[data-t]").addEventListener("input", () => card.pocket && show(card, card.pocket));
  card.querySelector("[data-play]")?.addEventListener("click", async () => {
    if (!card.pocket) return;
    const Tone = await lib("tone");
    await Tone.start();
    const {notes} = card.pocket.engine.sound(card.pocket.result, card.pocket.p);
    for (const note of notes) new Tone.Synth({volume: -12}).toDestination().triggerAttackRelease(note.freq, note.seconds);
  });
}
const shown = root.closest("[data-ui-view]") ?? root;   // ♻️ a view held out of the page while another shows comes back: gone only with its section
function leave(event) {
  if (event.detail?.name === "simulation" || shown.isConnected) return;
  disposed = true;
  urls.forEach(url => URL.revokeObjectURL(url));
  if (loaded.plotly) loaded.plotly.then(plotly => cards.forEach(card => plotly.purge(card.querySelector(".pocket-view"))));
  document.removeEventListener("ui-chrome-view", leave);
  disposeDesign?.();
}
document.addEventListener("ui-chrome-view", leave);
async function drawVisible() {
  if (disposed) return;
  for (const card of cards) {
    if (!card.pocket) continue;
    if (card.hidden) card.querySelector("[data-readout]").textContent = card.pocket.engine.readout(card.pocket.result, Number(card.querySelector("[data-t]").value), card.pocket.p);
    else await show(card, card.pocket);
  }
}
cards.forEach(run);
"""


def _rich():
    return runpy.run_path(str(ROOT / "tools/rich_markdown.py"))


def lab(text=None, rich=None):
    """🪄 The manuscript's simulations: its ``sims`` rows, each with its ``params`` rows, and the app's words."""
    rich = rich or _rich()
    text = rich["read"](SOURCE) if text is None else text
    title, words, _ = rich["app_words"](text, TOOL)
    data = rich["app_data"](text, TOOL)
    sims = [{**sim, "params": [row for row in data.get("params", []) if row["sim"] == sim["id"]]}
            for sim in data.get("sims", [])]
    unknown = [sim["engine"] for sim in sims if sim["engine"] not in ENGINES]
    if unknown or len({sim["id"] for sim in sims}) != len(sims):
        raise ValueError(f"🪄 app: {TOOL} names known engines, each sim once: {unknown}")
    return title, words, sims


def category_rows(data, options):
    """Resolve an authored partition of existing case IDs to their canonical option labels.

    Cases are declared by the app's sims or the existing library, never by the category picker.
    A stale, missing or repeated assignment fails at build time instead of hiding an experiment.
    """
    import re

    labels = dict(options)
    rows = data.get("categories")
    if not isinstance(rows, list) or not rows or len(labels) != len(options):
        raise ValueError("🪄 categories must partition the existing unique experiment IDs")
    slug = lambda value: isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9-]*", value)
    seen, members, resolved = set(), set(), []
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"id", "label", "members"}
                or not slug(row["id"]) or row["id"] in seen
                or not isinstance(row["label"], str) or not row["label"].strip()
                or not isinstance(row["members"], str) or not row["members"].split()):
            raise ValueError(f"🪄 invalid category: {row!r}")
        choices = []
        for key in row["members"].split():
            if not slug(key) or key not in labels or key in members:
                raise ValueError(f"🪄 unknown or duplicate experiment in categories: {key!r}")
            members.add(key)
            choices.append((key, labels[key]))
        seen.add(row["id"])
        resolved.append((row["id"], row["label"], tuple(choices)))
    if members != set(labels):
        raise ValueError(f"🪄 missing experiments in categories: {sorted(set(labels) - members)}")
    return tuple(resolved)


def quiz_payload(rich):
    """FFSS validates and generates this fixed TOON; the host only reads its UI projection."""
    document = rich["_toon"]().parse_toon((ROOT / "vendor/quiz-ui.toon").read_text(encoding="utf-8"))
    if set(document) != {"ffss_quiz_ui"}:
        raise ValueError("expected a generated FFSS quiz UI document")
    payload = document["ffss_quiz_ui"]
    if payload.get("schema") != "ffss-quiz/1" or payload.get("category") != "study":
        raise ValueError("unexpected FFSS quiz schema or category")
    return payload


def quiz_source_href():
    """Link to the exact provider revision already in the consumer lock."""
    files = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
    row, = (r for r in files if r["destination"] == "vendor/quiz-ui.toon" and
            r["repository"] == "myon-bioinformatics/FluidFullSpeedSimulation")
    return f'https://github.com/{row["repository"]}/blob/{row["commit"]}/{row["source"]}'


def quiz_spec(payload):
    """Adapt only the field names and choice IDs; the existing PSWB UI owns grading."""
    questions = []
    for item in payload["items"]:
        fmt = item["format"]
        question = {"kind": {"numeric": "number"}.get(fmt, fmt),
                    "question": item["prompt"], "explain": item["explanation"],
                    "answer": item["answer"], "hints": item.get("hints", [])}
        if fmt in ("choice", "multi"):
            ids = [row["id"] for row in item["choices"]]
            question["choices"] = [row["text"] for row in item["choices"]]
            answer = item["answer"]
            question["answer"] = ids.index(answer) if fmt == "choice" else [ids.index(a) for a in answer]
        elif fmt == "numeric":
            question["answer"] = item["answer"]["value"]
            question.update({name: item["answer"][name] for name in ("tolerance", "unit") if name in item["answer"]})
        elif fmt != "text":
            raise ValueError("unknown FFSS quiz answer format")
        if "model" in item:
            question["model"] = item["model"]
        questions.append(question)
    return {"id": payload["id"], "title": payload["title"], "questions": questions}


def quiz_parts(ui, rich, payload, case_ids):
    """Reuse the PSWB renderer and enrich its explanation slots with source conditions."""
    parts = ui.component_parts("quiz", quiz_spec(payload))
    marker = '<div data-quiz-explain-slot>'
    fragments = parts["html"].split(marker)
    if len(fragments) != len(payload["items"]) + 1:
        raise ValueError("PSWB quiz explanation slots differ from the FFSS questions")
    extras = []
    for item in payload["items"]:
        opened = item.get("open", {})
        conditions = opened.get("params", {})
        extra = ""
        if item.get("model"):
            extra += '<p>モデル: <code>' + html.escape(item["model"]) + '</code></p>'
        if conditions:
            extra += '<p>原典の参照条件: <code>' + html.escape(json.dumps(conditions, ensure_ascii=False)) + '</code></p>'
        # The existing library picker selects actual cases. It does not claim to apply arbitrary model parameters.
        if opened.get("case") in case_ids:
            case = html.escape(opened["case"], quote=True)
            extra += f'<button type="button" class="ui-button" data-quiz-open-case="{case}">関連解説を開く</button>'
        if "circuit" in opened:
            extra += rich["render_fragment"](rich["toon_fence"]("ffss", opened["circuit"]), build_time={}, ffss_all_axes=True)
        extras.append(extra)
    parts["html"] = fragments[0] + "".join(marker + extra + fragment for extra, fragment in zip(extras, fragments[1:]))
    return parts


def case_options(sims, rich, text):
    """The existing app and library are the single authority for the picker choices."""
    _, words, _ = lab(text, rich)
    payload = quiz_payload(rich)
    return [*((sim["id"], sim["title"]) for sim in sims),
            *((key, label) for key, label, _ in rich["simulation_cases"](text=text)),
            (payload["id"], words["quiz"])]


def project_graded_categories(written, graded):
    """Only stage_gradation calls this on a derived manuscript. Validate the original before projecting its categories."""
    rich = _rich()
    data = rich["app_data"](written, TOOL)
    _, _, sims = lab(written, rich)
    category_rows(data, case_options(sims, rich, written))
    _, _, graded_sims = lab(graded, rich)
    options = case_options(graded_sims, rich, graded)
    keep = dict(options)
    current = rich["app_data"](graded, TOOL)
    projected = [dict(row, members=" ".join(key for key in row["members"].split() if key in keep)) for row in data["categories"]]
    projected = [row for row in projected if row["members"]]
    if projected == current["categories"]:
        category_rows(current, options)
        return graded
    current["categories"] = projected
    category_rows(current, options)
    fence, = rich["_app_fences"](graded, TOOL)
    body = "```toon\napp: simulation\n" + rich["_toon"]().dump_toon(current).rstrip() + "\n```\n"
    return graded.replace(fence[0], body, 1)


# The workshop owns only its closed vocabulary, not the preset validation, CSS or controller.
DESIGN_VOCABULARY = dict(regions=("conditions", "observation"), movable=("conditions",),
                         variables=("--ui-pocket-space", "--ui-pocket-card"))


def _navigator(ui, categories, words, selected):
    """Real buttons generated from the category mock's layout, bound only to known library IDs."""
    def button(label, attribute, key, pressed):
        # PSWB renders/escapes the native button; the consumer adds its fixed declarative action and state.
        return ui.button(label).replace('<button class="ui-button" type="button"',
                                         f'<button class="ui-button" type="button" {attribute}="{html.escape(key, quote=True)}"'
                                         f' aria-pressed="{str(pressed).lower()}"{ui.design_label_attrs(label)}', 1)
    chosen = next(key for key, _, cases in categories if any(value == selected for value, _ in cases))
    selectors = "".join(button(label, "data-pick-category", key, key == chosen) for key, label, _ in categories)
    groups = "".join(
        f'<div class="pocket-experiments" data-experiment-group="{html.escape(key)}"{ "" if key == chosen else " hidden"}>'
        + "".join(button(label, "data-pick-experiment", value, value == selected) for value, label in cases) + "</div>"
        for key, _, cases in categories)
    return (f'<nav class="ui-card pocket-navigation" data-pocket-navigation aria-label="{html.escape(words["categories"], quote=True)}">'
            f'<h2>{html.escape(words["categories"])}</h2><div class="pocket-nav-row">{selectors}</div>'
            f'<h3>{html.escape(words["experiments"])}</h3>{groups}</nav>')


def _card(ui, sim, words, shown=True):
    esc = lambda value: html.escape(str(value), quote=True)
    uses = ENGINES[sim["engine"]]["uses"]
    inputs = "".join(f'<label><span{ui.design_label_attrs(row["label"])}>{esc(row["label"])}</span><input class="ui-input" type="number" data-param="{esc(row["name"])}" '
                     f'value="{esc(row["value"])}" min="{esc(row["min"])}" max="{esc(row["max"])}" step="{esc(row["step"])}"></label>'
                     for row in sim["params"])
    canvas = "canvas" in uses
    view = (f'<canvas class="pocket-view" role="img" aria-label="{esc(sim["title"])}"></canvas>' if canvas else
            f'<div class="pocket-view" role="img" aria-label="{esc(sim["title"])}"></div>')
    extra = (f'<a class="ui-button" data-gif download="{esc(sim["id"])}.gif" data-chrome-io="{esc(words["gif"])}" hidden>{esc(words["gif"])}</a>'
             if canvas else "") + (f'<button type="button" class="ui-button" data-play{ui.design_label_attrs(words["play"])}>{esc(words["play"])}</button>' if "tone" in uses else "")
    return (f'<section class="ui-card" data-sim="{esc(sim["id"])}" data-engine="{esc(sim["engine"])}" '
            f'data-library-of="simulation-case" data-library-case="{esc(sim["id"])}"{"" if shown else " hidden"}>'
            f'<h2{ui.design_label_attrs(sim["title"])}>{esc(sim["title"])}</h2><p>{esc(sim["text"])}</p>'
            f'<div class="pocket-workspace" data-ui-design-workspace><div class="pocket-conditions" data-ui-design-region="conditions" data-ui-design-movable>'
            f'<h3{ui.design_label_attrs(words["conditions"])}>{esc(words["conditions"])}</h3>'
            f'<div class="ui-studio-row">{inputs}<button type="button" class="ui-button" data-run{ui.design_label_attrs(words["run"])}>{esc(words["run"])}</button>{extra}</div>'
            f'<p class="ui-studio-status" role="status" aria-live="polite">{esc(words["running"])}</p></div>'
            f'<div class="pocket-observation ui-studio-output" data-ui-studio-output data-ui-design-region="observation"><h3{ui.design_label_attrs(words["observation"])}>{esc(words["observation"])}</h3>{view}'
            f'<input type="range" data-t min="0" max="0" value="0" aria-label="{esc(words["time"])}"><output data-readout></output></div></div>'
            f'</section>')


def engines_source():
    """The engines the page uses, as one JS object (Node's tests evaluate the same text)."""
    return "{" + ",".join(f"{name}:Object.assign({engine['js']},{{uses:{json.dumps(list(engine['uses']))}}})"
                          for name, engine in ENGINES.items()) + "}"


def pocket_panel(ui):
    """🪄 One panel: a card per simulation (PySaiyanWeBoo's ui-grid and ui-card), its numbers, ▶ and a time slider.
    📚 The pull-down at its top shows one at a time: each simulation, then each circuit and note of the library
    (``rich_markdown.simulation_cases``, drawn below the cards by ``around_app``)."""
    entry = runpy.run_path(str(ROOT / "vendor/browser_entry.py"))
    rich = _rich()
    text = rich["read"](SOURCE)
    title, words, sims = lab(text, rich)
    lead = html.escape(words["lead"], quote=False)
    options = case_options(sims, rich, text)
    data = rich["app_data"](text, TOOL)
    groups = category_rows(data, options)
    designs = rich["app_designs"](ui, text, TOOL)
    design = ui.validate_design_presets(designs, **DESIGN_VOCABULARY)
    design_options = tuple((row["id"], row["label"]) for row in design["presets"])
    design_picker = ('<p data-ui-design-local>' + ui.draft_select(design_options, key="portfolio-simulation-design",
                       id="simulation-design-choice", label=words["design"], selected=design["default"]) + '</p>')
    library = data.get("library")   # 🔰 the app fence's first library row is the experiment the page opens on
    selected = str(library[0]["case"]) if library else options[0][0]
    if selected not in {sim["id"] for sim in sims}:
        raise ValueError(f"🪄 the opened experiment {selected} is one of the cards")
    picker = rich["library_picker"](ui, options, id="simulation-case", library=library)
    navigator = _navigator(ui, groups, words, selected)
    payload = quiz_payload(rich)
    part = quiz_parts(ui, rich, payload, {key for key, _ in options if key != payload["id"]})
    quiz = (f'<section class="ui-card pocket-quiz" data-simulation-slot="quiz" data-library-of="simulation-case" '
            f'data-library-case="{html.escape(payload["id"], quote=True)}" hidden>'
            f'<h2{ui.design_label_attrs(words["quiz"])}>{html.escape(words["quiz"])}</h2>'
            f'<p>{html.escape(words["quiz_lead"])}</p>'
            f'<p>{html.escape(payload.get("note", ""))}</p>'
            f'<p><a href="{html.escape(quiz_source_href(), quote=True)}">FFSS 正規クイズ資料</a></p>'
            f'<div data-quiz-mount>{part["html"]}</div>'
            f'<p>{html.escape(words["quiz_notes"])}</p></section>')
    body = (f'<main class="ui-page" data-ui-design-scope="{design["scope"]}" data-ui-design="{design["default"]}" data-simulation-modes="workshop quiz"><h1>{html.escape(title, quote=False)}</h1><p class="pocket-lead ui-studio-lead">{lead}</p>{picker}<div class="ui-studio-row">{design_picker}</div>{navigator}'   # one h1 (#620); picker then the shared control row
            '<div class="ui-grid pocket-lab" data-pocket data-simulation-slot="workshop">'
            + "".join(_card(ui, sim, words, shown=sim["id"] == selected) for sim in sims)
            + f'</div>{quiz}<noscript><p>{html.escape(words["noscript"])}</p></noscript></main>')
    script = entry["entry_module"](MODULES, SCRIPT, data={"words": words, "design": design},
                                   consts={"engines": entry["JSExpr"](engines_source())})
    chrome = ui.chrome_rows_script({"settings": [{"label": words["design"], "key": "simulation-design",
                                                  "options": [{"value": key, "label": label} for key, label in design_options]}]})
    page = ui.render_document(title=title, trusted_html=body + chrome + ui.module_script(script),
                              css=ui.bundled_css() + CSS + ui.design_presets_css(designs, **DESIGN_VOCABULARY) + rich["LIBRARY_PICKER_CSS"])
    page = ui.add_part(page, {"css": part["css"], "js": part["js"]})
    return ui.add_part(page, {"js": rich["LIBRARY_PICKER_JS"]})
