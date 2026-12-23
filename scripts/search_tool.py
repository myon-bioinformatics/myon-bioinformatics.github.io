"""🔎 Search workshop: open a Google search, paste its AI summary as-is (a screenshot or a PDF) with that search's link, write it as TOON.

The page does not read search-result HTML (cross-origin): the visitor brings the picture or PDF. Each paste is one entry with the link
of the search open at that time; 📋 copies an entry with its link. The image reader and the line judge load only when asked.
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
    'query', 'placeholder', 'open', 'opened', 'paste', 'shot', 'crop', 'show', 'list', 'pdf', 'copy', 'copied', 'toon', 'accuracy',
    'keep', 'strike', 'drop', 'empty', 'waiting', 'loading', 'failed', 'ready', 'nolink', 'memory', 'judged', 'unjudged',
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
#search-list{display:grid;gap:16px;margin:0;padding:0;list-style:none}
#search-list>li{display:grid;gap:8px;padding:8px;border:1px solid currentColor;border-radius:8px}
#search-list img{max-width:100%;height:auto;display:block;cursor:pointer}
#search-list object{width:100%;height:640px}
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
  const status = $("search-status"), picture = $("search-image"), cropBox = $("search-crop"), list = $("search-list");
  const lines = $("search-lines"), toon = $("search-toon"), accuracy = $("search-accuracy");
  // 📌 Each pasted image or PDF is one entry, newest first, tied to the search that was open when it came.
  const entries = [];
  let search = null, current = null, drag = null, markdown = "", marks = [];
  let version = 0, outputVersion = 0, capture = null, reader = null, judge = null;
  const shown = () => root.isConnected && !root.closest("[data-ui-view]")?.hidden;
  const stopCapture = stream => stream?.getTracks().forEach(track => track.stop());
  const releaseReader = async model => { if (model) try { await model.exit(); } catch {} };
  const release = entry => { URL.revokeObjectURL(entry.src); if (entry.cut) URL.revokeObjectURL(entry.cut); };
  const cancelWork = () => {
    version++; outputVersion++; stopCapture(capture); capture = null;
    judge?.close(); judge = null;
    const old = reader; reader = null; void releaseReader(old);
    accuracy.disabled = !current;
  };
  document.addEventListener("ui-chrome-view", () => { if (!shown()) cancelWork(); });
  addEventListener("pagehide", () => { cancelWork(); entries.forEach(release); });
  const say = text => { status.textContent = text; };
  const record = () => ({
    query: $("search-query").value.trim(),
    entries: entries.map(entry => ({
      kind: entry.kind, name: entry.name, query: entry.query, url: entry.link, time: entry.time,
      width: entry.width, height: entry.height, crop: entry.crop,
    })),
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
  // 🖼️ The image as given, or its cropped region, as a PNG (the clipboard and the reader take PNG).
  const pngOf = async entry => {
    if (!entry.crop && entry.file.type === "image/png") return entry.file;
    const c = entry.crop, bitmap = c ? await createImageBitmap(entry.file, c.x, c.y, c.width, c.height) : await createImageBitmap(entry.file);
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width; canvas.height = bitmap.height;
    canvas.getContext("2d").drawImage(bitmap, 0, 0);
    bitmap.close();
    return await new Promise((resolve, reject) => canvas.toBlob(png => png ? resolve(png) : reject(new Error("png")), "image/png"));
  };
  // ✂️ The crop stage shows the chosen image entry whole; a crop shows on its card.
  const stage = entry => {
    cancelWork(); current = entry; markdown = ""; marks = []; lines.replaceChildren(); cropBox.hidden = true;
    accuracy.disabled = true;
    if (entry) { picture.src = entry.src; picture.hidden = false; } else { picture.removeAttribute("src"); picture.hidden = true; }
    say(entry ? (entry.link ? cfg.words.ready : cfg.words.nolink) : cfg.words.waiting);
    toon.textContent = ""; writeToon();
  };
  picture.addEventListener("load", () => { if (current && picture.src === current.src) accuracy.disabled = false; });
  picture.addEventListener("error", () => { if (current && picture.src === current.src) { accuracy.disabled = true; say(cfg.words.failed); } });
  const showCut = async entry => {
    const token = entry.cutToken = (entry.cutToken || 0) + 1;
    let cut = null;
    try { if (entry.crop) cut = URL.createObjectURL(await pngOf(entry)); } catch (error) { say(String(error?.message ?? error)); }
    if (token !== entry.cutToken || !entries.includes(entry)) { if (cut) URL.revokeObjectURL(cut); return; }
    if (entry.cut) URL.revokeObjectURL(entry.cut);
    entry.cut = cut; entry.img.src = cut || entry.src;
  };
  const dataUrl = blob => new Promise((resolve, reject) => {
    const file = new FileReader();
    file.onload = () => resolve(file.result); file.onerror = () => reject(file.error);
    file.readAsDataURL(blob);
  });
  // 📋 The entry with its link: text/html (the image inline and the <a>), text/plain (a Markdown link) and image/png.
  const copyEntry = async entry => {
    const label = entry.link ? "🔎 " + entry.query : entry.name, plain = entry.link ? `[${label}](${entry.link})` : label;
    try {
      try {
        const png = entry.kind === "image" ? pngOf(entry) : null;
        const html = (async () => {
          const box = document.createElement("div");
          if (png) { const image = new Image(); image.src = await dataUrl(await png); image.alt = label; box.append(image); }
          if (entry.link) { const line = document.createElement("p"), link = document.createElement("a"); link.href = entry.link; link.textContent = label; line.append(link); box.append(line); }
          return new Blob([box.innerHTML], {type: "text/html"});
        })();
        const items = {"text/plain": new Blob([plain], {type: "text/plain"}), "text/html": html};
        if (png && ClipboardItem.supports?.("image/png") !== false) items["image/png"] = png;
        await navigator.clipboard.write([new ClipboardItem(items)]);
        document.dispatchEvent(new CustomEvent("pswb-copied", {detail: {text: plain}}));
      } catch {
        const {copyText} = await import(new URL("./vendor/pswb/js/ui.js", location.href).href);
        await copyText(plain);
      }
      say(cfg.words.copied);
    } catch (error) { say(String(error?.message ?? error)); }
  };
  const remove = entry => {
    const at = entries.indexOf(entry);
    if (at < 0) return;
    entries.splice(at, 1); entry.card.remove();
    if (entry === current) stage(entries.find(other => other.kind === "image") ?? null);
    else writeToon();
    release(entry);
  };
  const button = (icon, title, act) => {
    const own = document.createElement("button");
    own.type = "button"; own.className = "ui-button"; own.textContent = icon; own.title = title; own.setAttribute("aria-label", title);
    own.addEventListener("click", act);
    return own;
  };
  const card = entry => {
    const item = document.createElement("li");
    item.dataset.kind = entry.kind;
    let view;
    if (entry.kind === "image") {
      view = entry.img = new Image();
      view.decoding = "async"; view.alt = entry.link ? "🔎 " + entry.query : entry.name; view.draggable = false;
      view.addEventListener("load", () => { if (entry.width === null) { entry.width = view.naturalWidth; entry.height = view.naturalHeight; writeToon(); } });
      view.addEventListener("error", () => say(cfg.words.failed));
      view.addEventListener("click", () => { if (current !== entry) stage(entry); });
      view.src = entry.src;
    } else {
      view = document.createElement("object");
      view.type = "application/pdf"; view.data = entry.src;
      const open = document.createElement("a");
      open.href = entry.src; open.download = entry.name; open.textContent = cfg.words.pdf;
      view.append(open);
    }
    const row = document.createElement("div");
    row.className = "search-row";
    if (entry.link) {
      const link = document.createElement("a");
      link.href = entry.link; link.target = "_blank"; link.rel = "noopener noreferrer"; link.textContent = "🔎 " + entry.query;
      row.append(link);
    }
    const time = document.createElement("time");
    time.dateTime = entry.time; time.textContent = new Date(entry.time).toLocaleString();
    row.append(time, button("📋", cfg.words.copy, () => copyEntry(entry)), button("🗑️", cfg.words.drop, () => remove(entry)));
    item.append(view, row);
    entry.card = item;
    return item;
  };
  const add = file => {
    const kind = file?.type === "application/pdf" ? "pdf" : file?.type.startsWith("image/") ? "image" : "";
    if (!kind) return;
    const entry = {
      kind, file, name: file.name || (kind === "pdf" ? "result.pdf" : "screenshot.png"), query: search?.query ?? null, link: search?.url ?? null,
      time: new Date().toISOString(), width: null, height: null, crop: null, src: URL.createObjectURL(file), cut: null,
    };
    entries.unshift(entry); list.prepend(card(entry));
    if (kind === "image") stage(entry); else writeToon();
    say(entry.link ? cfg.words.ready : cfg.words.nolink);
  };
  const addAll = files => [...files || []].forEach(add);
  const point = event => {
    const box = picture.getBoundingClientRect();
    return {x: Math.min(Math.max(event.clientX - box.left, 0), box.width), y: Math.min(Math.max(event.clientY - box.top, 0), box.height), box};
  };
  $("search-open").addEventListener("click", () => {
    const query = $("search-query").value.trim();
    if (!query) { say(cfg.words.empty); return; }
    search = {query, url: cfg.search.open + encodeURIComponent(query)};
    window.open(search.url, "_blank", "noopener");
    say(cfg.words.opened);
  });
  $("search-file").addEventListener("change", event => { const files = [...event.target.files]; event.target.value = ""; addAll(files); });
  document.addEventListener("paste", event => {
    const files = [...(event.clipboardData?.files || [])];
    if (!shown() || !files.some(file => file.type === "application/pdf" || file.type.startsWith("image/"))) return;
    event.preventDefault(); addAll(files);
  });
  root.addEventListener("dragover", event => event.preventDefault());
  root.addEventListener("drop", event => { event.preventDefault(); addAll(event.dataTransfer.files); });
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
        if (file && token === version && shown()) add(new File([file], "screenshot.png", {type: "image/png"}));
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
    if (!drag || !current) return;
    const now = point(event), scaleX = picture.naturalWidth / drag.box.width, scaleY = picture.naturalHeight / drag.box.height;
    const x = Math.round(Math.min(drag.x, now.x) * scaleX), y = Math.round(Math.min(drag.y, now.y) * scaleY);
    const width = Math.round(Math.abs(now.x - drag.x) * scaleX), height = Math.round(Math.abs(now.y - drag.y) * scaleY);
    const entry = current;
    drag = null;
    cancelWork(); markdown = ""; marks = []; lines.replaceChildren();
    entry.crop = width > 1 && height > 1 ? {x, y, width: Math.min(width, picture.naturalWidth - x), height: Math.min(height, picture.naturalHeight - y)} : null;
    cropBox.hidden = !entry.crop;
    void showCut(entry);
    writeToon();
  });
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
  // 🔤 Optional: read the chosen image entry's text with the 8-bit reader, then judge each line.
  accuracy.addEventListener("click", async () => {
    const entry = current;
    if (!entry) { say(cfg.words.waiting); return; }
    accuracy.disabled = true; say(cfg.words.loading);
    const token = ++version, live = () => token === version && shown() && entry === current;
    let ownReader, ownJudge;
    try {
      const {deviceMemoryGb} = await import(new URL("./vendor/pswb/js/local-model.js", location.href).href);
      if (!live()) return;
      if (!(deviceMemoryGb() >= 4)) { say(cfg.words.memory); return; }
      const image = await pngOf(entry);
      if (!image || !live()) return;
      const {Wllama} = await import(cfg.vlm.runtime + "index.js");
      const {default: wasm} = await import(cfg.vlm.runtime + "wasm-from-cdn.js");
      if (!live()) return;
      ownReader = reader = new Wllama(wasm);
      await ownReader.loadModelFromUrl({url: cfg.vlm.weights, mmprojUrl: cfg.vlm.mmproj}, {n_threads: 1, n_ctx: 4096});
      if (!live()) return;
      const answer = await ownReader.createChatCompletion({
        messages: [{role: "user", content: [{type: "image", data: await image.arrayBuffer()}, {type: "text", text: cfg.vlm.prompt}]}],
        temperature: 0, max_tokens: 1200,
      });
      if (!live()) return;
      markdown = String(answer.choices?.[0]?.message?.content ?? "").trim();
      const rows = markdown.split(/\n/).map(text => text.trimEnd()).filter(text => text.trim());
      marks = rows.map(text => ({text, mark: "keep", keep: null, drop: null}));
      let judgmentFailed = false;
      try {
        const {createNliJudge} = await import(new URL("./vendor/pswb/js/nli-judge.js", location.href).href);
        if (!live()) return;
        // Release the vision model before loading the second model.
        if (reader === ownReader) { reader = null; await releaseReader(ownReader); ownReader = null; }
        if (!live()) return;
        ownJudge = judge = createNliJudge();
        for (const row of marks) {
          const scores = await ownJudge.score(row.text, {keep: cfg.judge.keep, drop: cfg.judge.drop});
          if (!live()) return;
          row.keep = scores.keep; row.drop = scores.drop;
          row.mark = scores.drop > scores.keep ? "drop" : "keep";
        }
      } catch { judgmentFailed = true; }
      if (live()) {
        paint(); await writeToon();
        if (live()) say(judgmentFailed ? cfg.words.unjudged : cfg.words.judged);
      }
    } catch (error) { if (live()) say(cfg.words.failed + " " + String(error?.message ?? error)); }
    finally {
      if (judge === ownJudge && ownJudge) { judge = null; ownJudge.close(); }
      if (reader === ownReader && ownReader) { reader = null; await releaseReader(ownReader); }
      if (live()) accuracy.disabled = false;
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
        f'<input id="search-file" type="file" accept="image/*,application/pdf" multiple hidden></label>'
        f'<button type="button" class="ui-button" id="search-capture">{html.escape(WORDS["shot"])}</button>'
        f'<button type="button" class="ui-button" id="search-accuracy" disabled>{html.escape(WORDS["accuracy"])}</button>'
        f'<button type="button" class="ui-button" id="search-toon-button">{html.escape(WORDS["toon"])}</button></div>'
        f'<p id="search-status" role="status">{html.escape(WORDS["waiting"])}</p>'
        f'<details id="search-cut"><summary>{html.escape(WORDS["crop"])}</summary>'
        f'<div id="search-shot" aria-label="{html.escape(WORDS["show"])}">'
        f'<img id="search-image" alt="{html.escape(WORDS["show"])}" decoding="async" draggable="false" hidden><div id="search-crop" hidden></div></div></details>'
        f'<ol id="search-list" aria-label="{html.escape(WORDS["list"])}"></ol>'
        f'<ol id="search-lines"></ol><pre id="search-toon"></pre>'
        f'<script type="application/json" id="search-config">{config}</script></main>'
    )
    return ui.render_document(title=TITLE, trusted_html=body + ui.module_script(SEARCH_JS), css=ui.bundled_css() + SEARCH_CSS)
