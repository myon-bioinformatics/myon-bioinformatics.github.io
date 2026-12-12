"""Cross-domain FFSS particle-flow simulator panel (Traffic, Network Queue, Supply Chain)."""
from __future__ import annotations

CSS = """
.ffss-dom-wrap{max-width:54rem;margin:auto;display:grid;gap:16px}
.ffss-dom-tabs{display:flex;flex-wrap:wrap;gap:8px}
.ffss-dom-tab{flex:1 1 144px;min-height:48px}
.ffss-dom-tab[aria-pressed=true]{background:var(--ui-accent);color:#fff;border-color:var(--ui-accent)}
.ffss-dom-grid{display:grid;grid-template-columns:1.15fr 1fr;gap:16px;align-items:start}
@media(max-width:720px){.ffss-dom-grid{grid-template-columns:1fr}}
#ffss-dom-view{width:100%;height:auto;display:block;background:var(--ui-panel);border:1px solid var(--ui-border);border-radius:var(--ui-radius)}
.ffss-dom-card{background:var(--ui-panel);border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:16px;display:grid;gap:8px}
.ffss-dom-row{display:grid;gap:8px}
.ffss-dom-head{display:flex;justify-content:space-between;align-items:baseline;gap:8px}
.ffss-dom-head label{color:var(--ui-muted)}
.ffss-dom-head output{font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
.ffss-dom-row input[type=range]{width:100%;min-height:48px;accent-color:var(--ui-accent)}
.ffss-dom-kv{display:grid;grid-template-columns:1fr auto;gap:8px;font-variant-numeric:tabular-nums}
.ffss-dom-kv span{color:var(--ui-muted)}
"""

SCRIPT = r"""
const DOMAINS = {
  traffic: {
    inLabel: "流入車両 [台/s]", capLabel: "ボトルネック通過上限 [台/s]",
    emojiIn: "🚗", emojiMid: "🚧", emojiOut: "🛣️",
    note: "流入がボトルネック容量を超えると、手前に車列が滞留します（総車両数 = 通過 + 滞留）。",
    metrics: (inR, capR, qLen) => [
      ["状態", inR > capR ? "⚠️ 渋滞発生" : "✅ スムーズ"],
      ["滞留台数", `${qLen} 台`],
      ["通過率", `${Math.min(100, Math.round((capR / inR) * 100))}%`],
      ["台数保存", "OK (廃棄なし)"],
    ],
  },
  network: {
    inLabel: "到着パケット [pkt/s]", capLabel: "回線処理速度 [pkt/s]",
    emojiIn: "📦", emojiMid: "🗄️", emojiOut: "⚡",
    note: "到着速度 > 処理速度でバッファ（上限18）が満杯になると、溢れたパケットが廃棄（ドロップ）されます。",
    metrics: (inR, capR, qLen, dropped) => [
      ["状態", dropped > 0 ? "🔴 パケット損失" : qLen > 8 ? "🟡 遅延増加" : "✅ 安定"],
      ["キュー滞留", `${qLen} / 18`],
      ["累計ドロップ", `${dropped} pkt`],
      ["パケット保存", "到着 = 処理 + 滞留 + 廃棄"],
    ],
  },
  supply: {
    inLabel: "工場生産 [個/日]", capLabel: "店舗出荷 [個/日]",
    emojiIn: "🏭", emojiMid: "🏬", emojiOut: "🛒",
    note: "生産と出荷の差が倉庫在庫として蓄積し、出荷が上回ると欠品リスクが出ます（在庫量保存）。",
    metrics: (inR, capR, qLen) => [
      ["需給バランス", inR > capR ? "📈 在庫積み増し" : inR < capR ? "📉 在庫取り崩し" : "⚖️ 均衡"],
      ["倉庫在庫", `${qLen} 個`],
      ["余剰/超過", `${inR - capR} 個/日`],
      ["個数保存", "OK"],
    ],
  },
};

const c = document.getElementById("ffss-dom-view"), ctx = c.getContext("2d");
const inflowEl = document.getElementById("ffss-dom-in"), capEl = document.getElementById("ffss-dom-cap");
let dom = "traffic", particles = [], queue = [], dropped = 0, tick = 0;

function reset() {
  particles = []; queue = []; dropped = 0; tick = 0;
  const d = DOMAINS[dom];
  document.getElementById("ffss-dom-lin").textContent = d.inLabel;
  document.getElementById("ffss-dom-lcap").textContent = d.capLabel;
  document.getElementById("ffss-dom-note").textContent = d.note;
}

function step() {
  tick++;
  const inR = Number(inflowEl.value), capR = Number(capEl.value);
  if (tick % Math.max(4, Math.round(28 / inR)) === 0) {
    particles.push({ x: 36, y: 145 + (Math.random() - 0.5) * 32, vx: 2.3, state: "in" });
  }
  for (const p of particles) {
    if (p.state === "in") {
      p.x += p.vx;
      if (p.x >= 215) {
        if (dom === "network" && queue.length >= 18) { p.state = "drop"; dropped++; }
        else if (queue.length >= 28) { p.state = "queue"; p.x = 215; }
        else { p.state = "queue"; queue.push(p); }
      }
    } else if (p.state === "out") p.x += 2.8;
    else if (p.state === "drop") p.y += 3.0;
  }
  if (tick % Math.max(4, Math.round(28 / capR)) === 0 && queue.length > 0) {
    const out = queue.shift();
    out.state = "out"; out.x = 305; out.y = 145 + (Math.random() - 0.5) * 20;
  }
  queue.forEach((p, idx) => { p.x = 225 + (idx % 6) * 13; p.y = 195 - Math.floor(idx / 6) * 18; });
  particles = particles.filter(p => p.x < c.width + 15 && p.y < c.height + 15);
}

function draw() {
  const s = getComputedStyle(document.documentElement);
  const muted = s.getPropertyValue("--ui-muted").trim() || "#59636e";
  const border = s.getPropertyValue("--ui-border").trim() || "#d0d7de";
  const accent = s.getPropertyValue("--ui-accent").trim() || "#0969da";
  const d = DOMAINS[dom];
  ctx.clearRect(0, 0, c.width, c.height);
  ctx.strokeStyle = border; ctx.lineWidth = 2;
  ctx.strokeRect(20, 110, 185, 70); ctx.strokeRect(212, 85, 92, 130); ctx.strokeRect(310, 110, 210, 70);
  ctx.font = "24px system-ui"; ctx.textAlign = "center";
  ctx.fillText(d.emojiIn, 44, 96); ctx.fillText(d.emojiMid, 258, 72); ctx.fillText(d.emojiOut, 495, 96);
  for (const p of particles) {
    ctx.fillStyle = p.state === "drop" ? "#bf3989" : p.state === "queue" ? "#9a6700" : p.state === "out" ? "#1a7f37" : accent;
    ctx.beginPath(); ctx.arc(p.x, p.y, 5, 0, Math.PI * 2); ctx.fill();
  }
  ctx.fillStyle = muted; ctx.font = "12px system-ui";
  ctx.fillText("流入", 110, 200); ctx.fillText("バッファ / ボトルネック", 258, 236); ctx.fillText("流出", 415, 200);
  const inR = Number(inflowEl.value), capR = Number(capEl.value);
  document.getElementById("ffss-dom-vin").textContent = String(inR);
  document.getElementById("ffss-dom-vcap").textContent = String(capR);
  document.getElementById("ffss-dom-metrics").replaceChildren(...d.metrics(inR, capR, queue.length, dropped).flatMap(([k, v]) => {
    const sp = document.createElement("span"); sp.textContent = k;
    const st = document.createElement("strong"); st.textContent = v;
    return [sp, st];
  }));
}

for (const b of document.querySelectorAll(".ffss-dom-tab")) {
  b.addEventListener("click", () => {
    dom = b.dataset.dom;
    for (const x of document.querySelectorAll(".ffss-dom-tab")) x.setAttribute("aria-pressed", String(x === b));
    reset();
  });
}
reset();
(function loop() { step(); draw(); requestAnimationFrame(loop); })();
"""


def panel(ui) -> dict[str, str]:
    body = (
        '<main class="ui-page ffss-dom-wrap"><h1>🌊 FFSS 異分野・保存則シミュレータ</h1>'
        '<div class="ffss-dom-tabs" role="group" aria-label="分野選択">'
        '<button type="button" class="ui-button ffss-dom-tab" data-dom="traffic" aria-pressed="true">🚗 交通渋滞</button>'
        '<button type="button" class="ui-button ffss-dom-tab" data-dom="network" aria-pressed="false">📦 通信キュー</button>'
        '<button type="button" class="ui-button ffss-dom-tab" data-dom="supply" aria-pressed="false">🏬 在庫フロー</button>'
        '</div><div class="ffss-dom-grid">'
        '<canvas id="ffss-dom-view" width="544" height="320"></canvas>'
        '<section class="ffss-dom-card">'
        '<div class="ffss-dom-row"><div class="ffss-dom-head"><label for="ffss-dom-in"><span id="ffss-dom-lin">流入量</span></label><output id="ffss-dom-vin" for="ffss-dom-in">-</output></div>'
        '<input id="ffss-dom-in" type="range" list="ffss-dom-ticks" min="1" max="10" step="1" value="6"></div>'
        '<div class="ffss-dom-row"><div class="ffss-dom-head"><label for="ffss-dom-cap"><span id="ffss-dom-lcap">出口能力</span></label><output id="ffss-dom-vcap" for="ffss-dom-cap">-</output></div>'
        '<input id="ffss-dom-cap" type="range" list="ffss-dom-ticks" min="1" max="10" step="1" value="4"></div>'
        '<datalist id="ffss-dom-ticks"><option value="1"><option value="2"><option value="3"><option value="4"><option value="5"><option value="6"><option value="7"><option value="8"><option value="9"><option value="10"></datalist>'
        '<dl class="ffss-dom-kv" id="ffss-dom-metrics"></dl>'
        '<p class="ui-muted" id="ffss-dom-note"></p>'
        '</section></div></main>'
    )
    page = ui.render_document(title="🌊 FFSS 異分野・保存則シミュレータ", trusted_html=body + ui.module_script(SCRIPT), css=ui.bundled_css() + CSS)
    return {"tools/#ffss-domains": page}
