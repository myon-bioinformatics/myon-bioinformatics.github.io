"""Generic emoji-driven multi-organ simulator panel (Heart, Kidney, Ear, Eye)."""
from __future__ import annotations

CSS = """
.organ-wrap{max-width:54rem;margin:auto;display:grid;gap:12px}
.organ-tabs{display:flex;flex-wrap:wrap;gap:6px}
.organ-tab{flex:1 1 130px;min-height:44px}
.organ-tab[aria-pressed=true]{background:var(--ui-accent);color:#fff;border-color:var(--ui-accent)}
.organ-grid{display:grid;grid-template-columns:1.2fr 1fr;gap:12px;align-items:start}
@media(max-width:720px){.organ-grid{grid-template-columns:1fr}}
#organ-view{width:100%;height:auto;display:block;background:var(--ui-panel);border:1px solid var(--ui-border);border-radius:var(--ui-radius)}
.organ-card{background:var(--ui-panel);border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:12px;display:grid;gap:10px}
.organ-row{display:grid;gap:4px}
.organ-row-head{display:flex;justify-content:space-between;align-items:baseline;gap:8px}
.organ-row-head label{color:var(--ui-muted)}
.organ-row-head strong{font-variant-numeric:tabular-nums;white-space:nowrap}
.organ-row input[type=range]{width:100%;min-height:44px;accent-color:var(--ui-accent)}
.organ-kv{display:grid;grid-template-columns:1fr auto;gap:4px 8px;font-variant-numeric:tabular-nums}
.organ-kv span{color:var(--ui-muted)}
"""

SCRIPT = r"""
const ORGANS = {
  heart: {
    l1: "心拍数 HR [bpm]", min1: 40, max1: 180, step1: 1, val1: 72, fmt1: v => `${v} bpm`,
    l2: "1回拍出量 SV [mL]", min2: 40, max2: 110, step2: 1, val2: 70, fmt2: v => `${v} mL`,
    note: "心臓は弁で逆流を防ぎ、心拍数 × 1回拍出量で心拍出量を決めます（総血液量は保存）。",
    compute: (hr, sv) => [
      ["心拍出量 CO", `${((hr * sv) / 1000).toFixed(2)} L/分`],
      ["1日拍出量", `${Math.round((hr * sv * 1440) / 1000)} L/日`],
      ["周期 T", `${(60 / hr).toFixed(2)} s`],
      ["循環量保存", "OK (閉鎖系)"],
    ],
  },
  kidney: {
    l1: "糸球体ろ過量 GFR [L/日]", min1: 60, max1: 220, step1: 5, val1: 180, fmt1: v => `${v} L/日`,
    l2: "水 再吸収率 [%]", min2: 85, max2: 99, step2: 1, val2: 99, fmt2: v => `${v}%`,
    note: "糸球体で大量にろ過し、尿細管で水と糖を選択的に再吸収して尿素を排出します（総水量保存）。",
    compute: (gfr, reabs) => [
      ["再吸収水量", `${(gfr * reabs / 100).toFixed(1)} L/日`],
      ["尿量", `${(gfr * (100 - reabs) / 100).toFixed(1)} L/日`],
      ["糖の再吸収", "100% 保持"],
      ["水量保存", "OK"],
    ],
  },
  ear: {
    l1: "音の周波数 f [Hz]", min1: 110, max1: 880, step1: 10, val1: 440, fmt1: v => `${v} Hz`,
    l2: "音圧・振幅 A [%]", min2: 10, max2: 100, step2: 5, val2: 60, fmt2: v => `${v}%`,
    note: "鼓膜の振動が蝸牛の基底膜で周波数ごとの位置へ分解され、神経パルス（波）へ変換されます。",
    compute: (f, a) => [
      ["基本周期 T", `${(1000 / f).toFixed(2)} ms`],
      ["相対強度", `${a}%`],
      ["蝸牛位置", f < 300 ? "頂回転寄り(低音)" : f < 600 ? "中央(中音)" : "基底部寄り(高音)"],
      ["変換形式", "ssis-wave/1"],
    ],
  },
  eye: {
    l1: "周囲の明るさ [%]", min1: 5, max1: 100, step1: 5, val1: 50, fmt1: v => `${v}%`,
    l2: "波長 λ [nm]", min2: 400, max2: 700, step2: 10, val2: 550, fmt2: v => `${v} nm`,
    note: "明るさに応じて瞳孔径を絞って網膜への光量を調整し、波長に応じた視細胞が反応します。",
    compute: (bright, wl) => {
      const pupil = Math.max(2.0, 8.0 - 0.06 * bright);
      const col = wl < 490 ? "青系 (S錐体)" : wl < 580 ? "緑〜黄 (M錐体)" : "赤系 (L錐体)";
      return [
        ["瞳孔径", `${pupil.toFixed(1)} mm`],
        ["網膜到達光量", `${(bright * (pupil / 8) ** 2).toFixed(1)}%`],
        ["主な視細胞", col],
        ["エネルギー保存", "光→電気信号"],
      ];
    },
  },
};

const c = document.getElementById("organ-view"), ctx = c.getContext("2d");
const p1 = document.getElementById("organ-p1"), p2 = document.getElementById("organ-p2");
let organ = "heart", t = 0;

function selectOrgan(name) {
  organ = name;
  const cfg = ORGANS[name];
  document.getElementById("organ-l1").textContent = cfg.l1;
  p1.min = cfg.min1; p1.max = cfg.max1; p1.step = cfg.step1; p1.value = cfg.val1;
  document.getElementById("organ-l2").textContent = cfg.l2;
  p2.min = cfg.min2; p2.max = cfg.max2; p2.step = cfg.step2; p2.value = cfg.val2;
  document.getElementById("organ-note").textContent = cfg.note;
  updateMetrics();
}

function updateMetrics() {
  const cfg = ORGANS[organ];
  const a = Number(p1.value), b = Number(p2.value);
  document.getElementById("organ-v1").textContent = cfg.fmt1(a);
  document.getElementById("organ-v2").textContent = cfg.fmt2(b);
  document.getElementById("organ-metrics").replaceChildren(...cfg.compute(a, b).flatMap(([k, v]) => {
    const s = document.createElement("span"); s.textContent = k;
    const d = document.createElement("strong"); d.textContent = v;
    return [s, d];
  }));
}

function draw() {
  const s = getComputedStyle(document.documentElement);
  const fg = s.getPropertyValue("--ui-fg").trim() || "#1f2328";
  const muted = s.getPropertyValue("--ui-muted").trim() || "#59636e";
  const accent = s.getPropertyValue("--ui-accent").trim() || "#0969da";
  const a = Number(p1.value), b = Number(p2.value);
  t += 0.03;
  ctx.clearRect(0, 0, c.width, c.height);
  ctx.strokeStyle = muted; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.moveTo(110, 120); ctx.lineTo(410, 120); ctx.stroke();

  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  if (organ === "heart") {
    ctx.font = `${Math.round(52 * (1 + 0.18 * Math.sin(t * (a / 35))))}px system-ui`;
    ctx.fillText("🫀", 260, 120);
    ctx.font = "28px system-ui"; ctx.fillText("🩸", 80, 120); ctx.fillText("💪", 440, 120);
    ctx.fillStyle = accent;
    for (let i = 0; i < 6; i++) {
      ctx.beginPath(); ctx.arc(120 + ((t * (a / 2) + i * 48) % 280), 120, 5, 0, Math.PI * 2); ctx.fill();
    }
  } else if (organ === "kidney") {
    ctx.font = "54px system-ui"; ctx.fillText("💧", 260, 120);
    ctx.font = "28px system-ui"; ctx.fillText("🩸", 80, 120); ctx.fillText("🧪", 440, 120);
    ctx.fillStyle = accent;
    for (let i = 0; i < 6; i++) {
      ctx.beginPath(); ctx.arc(120 + ((t * 45 + i * 48) % 280), 120 + (i % 2 === 0 ? -12 : 12), 4.5, 0, Math.PI * 2); ctx.fill();
    }
  } else if (organ === "ear") {
    ctx.font = "50px system-ui"; ctx.fillText("👂", 110, 120); ctx.fillText("🧠", 430, 120);
    ctx.strokeStyle = accent; ctx.lineWidth = 2.5; ctx.beginPath();
    for (let px = 155; px <= 385; px += 3) {
      const y = 120 - Math.sin((px - 155) * (a / 2200) - t * 4) * (b * 0.45);
      if (px === 155) ctx.moveTo(px, y); else ctx.lineTo(px, y);
    }
    ctx.stroke();
  } else {
    const hue = Math.max(0, Math.min(270, (700 - b) * 0.9));
    const pupil = Math.max(6, 22 - a * 0.14);
    ctx.font = "46px system-ui"; ctx.fillText("☀️", 80, 120); ctx.fillText("👁️", 260, 120); ctx.fillText("⚡", 440, 120);
    ctx.strokeStyle = `hsl(${hue}, 85%, 58%)`; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(115, 120); ctx.lineTo(220, 120); ctx.stroke();
    ctx.fillStyle = fg; ctx.beginPath(); ctx.arc(260, 120, pupil, 0, Math.PI * 2); ctx.fill();
  }
  ctx.fillStyle = fg; ctx.font = "12px system-ui"; ctx.textBaseline = "alphabetic";
  ctx.fillText("入力", 80, 265); ctx.fillText("器官（変換・保存）", 260, 265); ctx.fillText("出力", 440, 265);
  requestAnimationFrame(draw);
}

for (const btn of document.querySelectorAll(".organ-tab")) {
  btn.addEventListener("click", () => {
    for (const x of document.querySelectorAll(".organ-tab")) x.setAttribute("aria-pressed", String(x === btn));
    selectOrgan(btn.dataset.organ);
  });
}
p1.addEventListener("input", updateMetrics);
p2.addEventListener("input", updateMetrics);
selectOrgan("heart");
requestAnimationFrame(draw);
"""


def panel(ui) -> dict[str, str]:
    body = (
        '<main class="ui-page organ-wrap"><h1>🫀💧👂👁️ 汎用・器官シミュレータ</h1>'
        '<div class="organ-tabs" role="group" aria-label="器官選択">'
        '<button type="button" class="ui-button organ-tab" data-organ="heart" aria-pressed="true">🫀 心臓</button>'
        '<button type="button" class="ui-button organ-tab" data-organ="kidney" aria-pressed="false">💧 腎臓</button>'
        '<button type="button" class="ui-button organ-tab" data-organ="ear" aria-pressed="false">👂 耳</button>'
        '<button type="button" class="ui-button organ-tab" data-organ="eye" aria-pressed="false">👁️ 目</button>'
        '</div><div class="organ-grid">'
        '<canvas id="organ-view" width="520" height="300"></canvas>'
        '<section class="organ-card">'
        '<div class="organ-row"><div class="organ-row-head"><label for="organ-p1"><span id="organ-l1">入力 1</span></label><strong id="organ-v1">-</strong></div>'
        '<input id="organ-p1" type="range" min="40" max="180" step="1" value="72"></div>'
        '<div class="organ-row"><div class="organ-row-head"><label for="organ-p2"><span id="organ-l2">入力 2</span></label><strong id="organ-v2">-</strong></div>'
        '<input id="organ-p2" type="range" min="40" max="110" step="1" value="70"></div>'
        '<dl class="organ-kv" id="organ-metrics"></dl>'
        '<p class="ui-muted" id="organ-note"></p>'
        '</section></div></main>'
    )
    page = ui.render_document(title="🫀💧👂👁️ 汎用・器官シミュレータ", trusted_html=body + ui.module_script(SCRIPT), css=ui.bundled_css() + CSS)
    return {"tools/#organs": page}
