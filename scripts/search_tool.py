"""🔎 Search workshop: open a search, keep the screenshot the visitor brings, and write that session as TOON.

The page does not read search-result HTML. The image reader and the line judge load only when the visitor asks.
"""
import html
import json
import re
import runpy
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = 'docs/site.md#search'
_rich = runpy.run_path(str(ROOT / 'tools/rich_markdown.py'))
_WORDS = (
    'query', 'placeholder', 'open', 'paste', 'shot', 'crop', 'show', 'toon', 'accuracy',
    'keep', 'strike', 'drop', 'empty', 'waiting', 'loading', 'failed', 'ready', 'memory', 'judged', 'unjudged',
)


def _https(url):
    parsed = urlparse(url)
    return parsed.scheme == 'https' and bool(parsed.netloc) and not parsed.username


def manuscript(text):
    """🔎 Title, words, search URL, image-reader contract and judge lines from ``app: search``."""
    title = re.match(r'# (.+)\n', text)
    data = _rich['app_data'](text, 'search')
    rows = data.get('words')
    if not isinstance(rows, list) or not all(
            isinstance(row, dict) and set(row) == {'name', 'text'} and isinstance(row['text'], str) and row['text']
            for row in rows) or len({row['name'] for row in rows}) != len(rows):
        raise ValueError(f'{MANUSCRIPT}: app: search carries words[n]{{name,text}}, a name once')
    words = {row['name']: row['text'] for row in rows}
    search, vlm, judge = data.get('search'), data.get('vlm'), data.get('judge')
    if (not title or set(words) != set(_WORDS) or set(data) != {'words', 'search', 'vlm', 'judge'}
            or not isinstance(search, dict) or set(search) != {'open'} or not isinstance(search['open'], str)
            or not search['open'].startswith('https://') or not search['open'].endswith('=')
            or not isinstance(vlm, dict) or set(vlm) != {'runtime', 'weights', 'mmproj', 'quant', 'prompt'}
            or vlm.get('quant') != 'Q8_0' or not all(isinstance(vlm[key], str) and vlm[key] for key in vlm)
            or not all(_https(vlm[key]) for key in ('runtime', 'weights', 'mmproj'))
            or not vlm['weights'].endswith('.gguf') or not vlm['mmproj'].endswith('.gguf')
            or not isinstance(judge, dict) or set(judge) != {'keep', 'drop'}
            or not all(isinstance(judge[key], str) and judge[key] for key in judge)):
        raise ValueError(f'{MANUSCRIPT}: a # title, and words, search, vlm (Q8_0) and judge in app: search')
    return title[1].strip(), words, search, vlm, judge


TITLE, WORDS, SEARCH, VLM, JUDGE = manuscript(_rich['read'](MANUSCRIPT))

SEARCH_CSS = """
#search-workshop{display:grid;gap:12px;max-width:72rem}
#search-workshop .search-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
#search-workshop input[type=search]{flex:1 1 16rem;min-width:0}
#search-shot{position:relative;min-height:8rem;border:1px dashed currentColor;display:grid;place-items:center}
#search-shot img:not([hidden]){max-width:100%;height:auto;display:block}
#search-shot img[hidden]{display:none}
#search-crop{position:absolute;border:2px solid #0969da;background:rgba(9,105,218,.12);pointer-events:none}
#search-lines{display:grid;gap:6px}
#search-lines li{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
#search-lines [data-mark=strike] span{text-decoration:line-through}
#search-lines [data-mark=drop]{opacity:.55}
#search-toon{white-space:pre-wrap;overflow:auto;max-height:20rem}
"""

SEARCH_JS = r"""
const root = document.getElementById("search-workshop");
if (root) {
  const cfg = JSON.parse(document.getElementById("search-config").textContent);
  const $ = id => root.querySelector("#" + id);
  const status = $("search-status"), shot = $("search-shot"), picture = $("search-image"), cropBox = $("search-crop");
  const lines = $("search-lines"), toon = $("search-toon"), accuracy = $("search-accuracy");
  let blob = null, name = "", crop = null, drag = null, markdown = "", marks = [];
  let imageUrl = null, version = 0, outputVersion = 0, capture = null, reader = null, judge = null;
  const shown = () => root.isConnected && !root.closest("[data-ui-view]")?.hidden;
  const stopCapture = stream => stream?.getTracks().forEach(track => track.stop());
  const releaseReader = async model => { if (model) try { await model.exit(); } catch {} };
  const cancelWork = () => {
    version++; outputVersion++; stopCapture(capture); capture = null;
    judge?.close(); judge = null;
    const old = reader; reader = null; void releaseReader(old);
    accuracy.disabled = !blob;
  };
  document.addEventListener("ui-chrome-view", () => { if (!shown()) cancelWork(); });
  addEventListener("pagehide", () => { cancelWork(); if (imageUrl) URL.revokeObjectURL(imageUrl); });
  const say = text => { status.textContent = text; };
  const record = () => ({
    query: $("search-query").value.trim(),
    image: blob ? {name, width: picture.naturalWidth || 0, height: picture.naturalHeight || 0} : null,
    crop,
    markdown,
    lines: marks,
    reader: markdown ? {quant: cfg.vlm.quant, weights: cfg.vlm.weights} : null,
  });
  const askToon = value => new Promise((resolve, reject) => {
    const claim = document.dispatchEvent(new CustomEvent("ui-toon", {cancelable: true, detail: {op: "dump", input: value, resolve, reject}}));
    if (claim) reject(new Error("no TOON host"));
  });
  const writeToon = async () => {
    const token = ++outputVersion;
    try { const text = await askToon(record()); if (token === outputVersion) toon.textContent = text; }
    catch (error) { if (token === outputVersion) toon.textContent = String(error?.message ?? error); }
  };
  const show = file => {
    if (!file || !file.type.startsWith("image/")) return;
    cancelWork();
    blob = file; name = file.name || "screenshot"; crop = null; markdown = ""; marks = [];
    lines.replaceChildren(); accuracy.disabled = true; toon.textContent = "";
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    imageUrl = URL.createObjectURL(file);
    picture.src = imageUrl; picture.hidden = false; cropBox.hidden = true;
    say(cfg.words.waiting);
  };
  picture.addEventListener("load", () => { if (picture.src === imageUrl) { accuracy.disabled = false; say(cfg.words.ready); writeToon(); } });
  picture.addEventListener("error", () => { if (picture.src === imageUrl) { accuracy.disabled = true; say(cfg.words.failed); } });
  const point = event => {
    const box = picture.getBoundingClientRect();
    return {x: Math.min(Math.max(event.clientX - box.left, 0), box.width), y: Math.min(Math.max(event.clientY - box.top, 0), box.height), box};
  };
  $("search-open").addEventListener("click", () => {
    const query = $("search-query").value.trim();
    if (!query) { say(cfg.words.empty); return; }
    window.open(cfg.search.open + encodeURIComponent(query), "_blank", "noopener");
  });
  $("search-file").addEventListener("change", event => show(event.target.files[0]));
  root.addEventListener("paste", event => {
    const file = [...(event.clipboardData?.items || [])].map(item => item.getAsFile()).find(Boolean);
    if (file) { event.preventDefault(); show(file); }
  });
  shot.addEventListener("dragover", event => event.preventDefault());
  shot.addEventListener("drop", event => { event.preventDefault(); show(event.dataTransfer.files[0]); });
  $("search-capture").addEventListener("click", async () => {
    const token = version, button = $("search-capture");
    let stream;
    button.disabled = true;
    try {
      stream = await navigator.mediaDevices.getDisplayMedia({video: true});
      if (token !== version || !shown()) return;
      capture = stream;
      const video = document.createElement("video");
      video.srcObject = stream; await video.play();
      if (token !== version || !shown()) return;
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth; canvas.height = video.videoHeight;
      canvas.getContext("2d").drawImage(video, 0, 0);
      canvas.toBlob(file => {
        if (file && token === version && shown()) show(new File([file], "screenshot.png", {type: "image/png"}));
      }, "image/png");
    } catch (error) { if (token === version) say(String(error?.message ?? error)); }
    finally { stopCapture(stream); if (capture === stream) capture = null; button.disabled = false; }
  });
  picture.addEventListener("dragstart", event => event.preventDefault());
  picture.addEventListener("pointerdown", event => { if (!picture.hidden) { event.preventDefault(); drag = point(event); picture.setPointerCapture(event.pointerId); } });
  picture.addEventListener("pointercancel", () => { drag = null; });
  picture.addEventListener("pointermove", event => {
    if (!drag) return;
    const now = point(event), left = Math.min(drag.x, now.x), top = Math.min(drag.y, now.y);
    const width = Math.abs(now.x - drag.x), height = Math.abs(now.y - drag.y);
    Object.assign(cropBox.style, {left: (picture.offsetLeft + left) + "px", top: (picture.offsetTop + top) + "px", width: width + "px", height: height + "px"});
    cropBox.hidden = width < 2 || height < 2;
  });
  picture.addEventListener("pointerup", event => {
    if (!drag) return;
    const now = point(event), scaleX = picture.naturalWidth / drag.box.width, scaleY = picture.naturalHeight / drag.box.height;
    const x = Math.round(Math.min(drag.x, now.x) * scaleX), y = Math.round(Math.min(drag.y, now.y) * scaleY);
    const width = Math.round(Math.abs(now.x - drag.x) * scaleX), height = Math.round(Math.abs(now.y - drag.y) * scaleY);
    drag = null;
    cancelWork(); markdown = ""; marks = []; lines.replaceChildren();
    crop = width > 1 && height > 1 ? {x, y, width: Math.min(width, picture.naturalWidth - x), height: Math.min(height, picture.naturalHeight - y)} : null;
    cropBox.hidden = !crop;
    writeToon();
  });
  const cropped = async () => {
    if (!crop) return blob;
    const bitmap = await createImageBitmap(blob, crop.x, crop.y, crop.width, crop.height);
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width; canvas.height = bitmap.height;
    canvas.getContext("2d").drawImage(bitmap, 0, 0);
    bitmap.close();
    return await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
  };
  const paint = () => {
    lines.replaceChildren(...marks.map((row, index) => {
      const item = document.createElement("li");
      item.dataset.mark = row.mark;
      const text = document.createElement("span");
      text.textContent = row.text;
      item.append(text);
      for (const mark of ["keep", "strike", "drop"]) {
        const button = document.createElement("button");
        button.type = "button"; button.textContent = cfg.words[mark];
        button.addEventListener("click", () => { marks[index].mark = mark; paint(); writeToon(); });
        item.append(button);
      }
      return item;
    }));
  };
  accuracy.addEventListener("click", async () => {
    if (!blob) { say(cfg.words.waiting); return; }
    accuracy.disabled = true; say(cfg.words.loading);
    const token = ++version, current = () => token === version && shown();
    let ownReader, ownJudge;
    try {
      const {deviceMemoryGb} = await import(new URL("./vendor/pswb/js/local-model.js", location.href).href);
      if (!current()) return;
      if (!(deviceMemoryGb() >= 4)) { say(cfg.words.memory); return; }
      const image = await cropped();
      if (!image || !current()) return;
      const {Wllama} = await import(cfg.vlm.runtime + "index.js");
      const {default: wasm} = await import(cfg.vlm.runtime + "wasm-from-cdn.js");
      if (!current()) return;
      ownReader = reader = new Wllama(wasm);
      await ownReader.loadModelFromUrl({url: cfg.vlm.weights, mmprojUrl: cfg.vlm.mmproj}, {n_threads: 1, n_ctx: 4096});
      if (!current()) return;
      const answer = await ownReader.createChatCompletion({
        messages: [{role: "user", content: [{type: "image", data: await image.arrayBuffer()}, {type: "text", text: cfg.vlm.prompt}]}],
        temperature: 0, max_tokens: 1200,
      });
      if (!current()) return;
      markdown = String(answer.choices?.[0]?.message?.content ?? "").trim();
      const rows = markdown.split(/\n/).map(text => text.trimEnd()).filter(text => text.trim());
      marks = rows.map(text => ({text, mark: "keep", keep: null, drop: null}));
      let judgmentFailed = false;
      try {
        const {createNliJudge} = await import(new URL("./vendor/pswb/js/nli-judge.js", location.href).href);
        if (!current()) return;
        // Release the vision model before loading the second model.
        if (reader === ownReader) { reader = null; await releaseReader(ownReader); ownReader = null; }
        if (!current()) return;
        ownJudge = judge = createNliJudge();
        for (const row of marks) {
          const scores = await ownJudge.score(row.text, {keep: cfg.judge.keep, drop: cfg.judge.drop});
          if (!current()) return;
          row.keep = scores.keep; row.drop = scores.drop;
          row.mark = scores.drop > scores.keep ? "drop" : "keep";
        }
      } catch { judgmentFailed = true; }
      if (current()) {
        paint(); await writeToon();
        if (current()) say(judgmentFailed ? cfg.words.unjudged : cfg.words.judged);
      }
    } catch (error) { if (current()) say(cfg.words.failed + " " + String(error?.message ?? error)); }
    finally {
      if (judge === ownJudge && ownJudge) { judge = null; ownJudge.close(); }
      if (reader === ownReader && ownReader) { reader = null; await releaseReader(ownReader); }
      if (current()) accuracy.disabled = false;
    }
  });
  $("search-toon-button").addEventListener("click", writeToon);
  say(cfg.words.waiting);
}
"""


def search_panel(ui):
    """🔎 The search panel. Manuscript prose around it comes from docs/site.md#search."""
    config = json.dumps({'words': WORDS, 'search': SEARCH, 'vlm': VLM, 'judge': JUDGE}, ensure_ascii=False).replace('<', '\\u003c')
    body = (
        f'<main class="ui-page" id="search-workshop"><h1>{html.escape(TITLE)}</h1>'
        f'<div class="search-row"><label>{html.escape(WORDS["query"])} '
        f'<input id="search-query" type="search" autocomplete="off" placeholder="{html.escape(WORDS["placeholder"], quote=True)}"></label>'
        f'<button type="button" class="ui-button" id="search-open">{html.escape(WORDS["open"])}</button></div>'
        f'<div class="search-row"><label class="ui-button">{html.escape(WORDS["paste"])}'
        f'<input id="search-file" type="file" accept="image/*" hidden></label>'
        f'<button type="button" class="ui-button" id="search-capture">{html.escape(WORDS["shot"])}</button>'
        f'<button type="button" class="ui-button" id="search-accuracy" disabled>{html.escape(WORDS["accuracy"])}</button>'
        f'<button type="button" class="ui-button" id="search-toon-button">{html.escape(WORDS["toon"])}</button></div>'
        f'<p id="search-status" role="status">{html.escape(WORDS["waiting"])}</p>'
        f'<div id="search-shot" aria-label="{html.escape(WORDS["show"])}">'
        f'<img id="search-image" alt="{html.escape(WORDS["show"])}" decoding="async" draggable="false" hidden><div id="search-crop" hidden></div></div>'
        f'<ol id="search-lines"></ol><pre id="search-toon"></pre>'
        f'<script type="application/json" id="search-config">{config}</script></main>'
    )
    return ui.render_document(title=TITLE, trusted_html=body + ui.module_script(SEARCH_JS), css=ui.bundled_css() + SEARCH_CSS)
