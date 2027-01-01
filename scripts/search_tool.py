"""⚖️ Multifaceted judgment workshop: take text, HTML, images and PDF, judge the lines, write TOON.

Pasted content stays in the browser. The vision model, the PDF reader and the line judge load only when asked.
Every PDF page is prepared the same way: the text layer and the page image are both given to the vision model.
A page that cannot be drawn keeps its text layer and is marked unread instead of losing the whole document.
"""
import html
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = 'docs/site.md#judgment'
from scripts.cli_support import rich_markdown as _rich   # 📝 the site's rich Markdown, one per process (#622)


def _https(url):
    parsed = urlparse(url)
    return parsed.scheme == 'https' and bool(parsed.netloc) and not parsed.username


def manuscript(text):
    """⚖️ Title, words, image-reader contract, PDF reader and judge lines from ``app: judgment``."""
    title, words, _ = _rich.app_words(text, 'judgment')
    data = _rich.app_data(text, 'judgment')
    vlm, pdf, judge = data.get('vlm'), data.get('pdf'), data.get('judge')
    if (set(data) != {'words', 'vlm', 'pdf', 'judge', 'layout', 'design'}
            or not isinstance(vlm, dict) or set(vlm) != {'runtime', 'weights', 'mmproj', 'quant', 'prompt', 'pdf_prompt'}
            or vlm.get('quant') != 'Q8_0' or not all(isinstance(vlm[key], str) and vlm[key] for key in vlm)
            or not all(_https(vlm[key]) for key in ('runtime', 'weights', 'mmproj'))
            or not vlm['weights'].endswith('.gguf') or not vlm['mmproj'].endswith('.gguf')
            or not _rich.valid_pdf_reader(pdf)
            or not isinstance(judge, dict) or set(judge) != {'keep', 'drop'}
            or not all(isinstance(judge[key], str) and judge[key] for key in judge)):
        raise ValueError(f'{MANUSCRIPT}: words, vlm (Q8_0), pdf and judge in app: judgment')
    return title, words, vlm, pdf, judge


TITLE, WORDS, VLM, PDF, JUDGE = manuscript(_rich.read(MANUSCRIPT))

SEARCH_CSS = """
#search-workshop{display:grid;gap:var(--ui-search-gap,12px);--ui-max:72rem}
#search-workshop [data-ui-design-workspace],#search-workshop [data-ui-design-region]{display:grid;gap:var(--ui-search-gap,12px);min-width:0}
#search-workshop :is(p,h1){margin-block:0}
#search-workshop :is(#search-evidence-status,#search-lines,#search-toon):empty{display:none}
#search-workshop .search-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
#search-text{width:100%;min-height:6rem}
#search-workshop textarea{display:block}
@media(min-width:800px){#search-workshop [data-ui-design-region=question],#search-workshop [data-ui-design-region=evidence]{grid-template-columns:repeat(2,minmax(0,1fr));column-gap:16px;align-items:start}
#search-workshop [data-ui-design-region=question]>label{display:grid;grid-row:1;align-self:stretch;grid-template-rows:auto 1fr}
#search-workshop [data-ui-design-region=evidence]>:is(p:nth-child(2),button){grid-column:2}
#search-workshop [data-ui-design-region=evidence]>p:first-child{grid-row:1/span 2}
#search-workshop :is(#search-concept-candidates,#search-evidence-status,#search-evidence-list){grid-column:1/-1}}
#search-concepts{width:100%;line-height:1.5;min-block-size:calc(4lh + 24px);resize:vertical}
#search-workshop :is(button,input,textarea,select,summary,a[href]){scroll-margin-block-end:4rem}
#search-concept-candidates{display:grid;gap:6px;margin:0;padding:0;list-style:none;overflow-wrap:anywhere;min-width:0}
#search-concept-candidates button{display:flex;justify-content:space-between;gap:8px;width:100%;text-align:start}
#search-concept-candidates button[aria-pressed="true"]{font-weight:700}
#search-list [data-read]{margin:0}
#search-evidence-list{overflow-wrap:anywhere;min-width:0}
#search-evidence-list:empty{display:none}
#search-shot{position:relative;min-height:8rem;border:1px dashed currentColor;display:grid;place-items:center}
#search-shot img:not([hidden]){max-width:100%;height:auto;display:block}
#search-shot img[hidden],#search-capture[hidden]{display:none}
#search-crop{position:absolute;border:2px solid #0969da;background:rgba(9,105,218,.12);pointer-events:none}
#search-list{display:grid;gap:var(--ui-search-cards,16px);margin:0;padding:0;list-style:none}
#search-list>li{display:grid;gap:8px;padding:8px;border:1px solid currentColor;border-radius:8px}
#search-list img{max-width:100%;height:auto;display:block;cursor:pointer}
#search-list object{width:100%;height:640px}
#search-list pre{white-space:pre-wrap;margin:0;max-height:16rem;overflow:auto}
#search-lines{display:grid;gap:6px}
#search-lines li{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
#search-lines [data-mark=strike] span{text-decoration:line-through}
#search-lines [data-mark=drop]{opacity:.55}
#search-toon{white-space:pre-wrap;overflow:auto;max-height:20rem}
"""

SEARCH_JS = r"""import {copyText} from "./vendor/pswb/js/ui.js";
const root = document.getElementById("search-workshop");
if (root) {
  const cfg = JSON.parse(document.getElementById("search-config").textContent);
  const $ = id => root.querySelector("#" + id);
  const status = $("search-status"), picture = $("search-image"), cropBox = $("search-crop"), list = $("search-list");
  const lines = $("search-lines"), toon = $("search-toon"), accuracy = $("search-accuracy"), draft = $("search-text");
  // 📌 Each placed text, HTML, image or PDF is one entry, newest first.
  const entries = [];
  let current = null, drag = null, markdown = "", marks = [], prepared = [];
  let version = 0, outputVersion = 0, capture = null, reader = null, judge = null, pdfWork = null;
  let research = null, researchVersion = 0, candidates = null;
  const concepts = $("search-concepts"), evidence = $("search-evidence"), evidenceStatus = $("search-evidence-status");
  const evidenceList = $("search-evidence-list"), conceptCandidates = $("search-concept-candidates");
  const shown = () => root.isConnected && !root.closest("[data-ui-view]")?.hidden;
  // Notify the header even when the source view is detached or its menu is closed.
  const operation = (control, state, progress = control.dataset.uiOperationProgress ?? null) => {
    control.dataset.uiOperationState = state;
    if (progress === null) delete control.dataset.uiOperationProgress;
    else control.dataset.uiOperationProgress = progress;
    document.dispatchEvent(new CustomEvent("ui-operation", {detail:control}));
  };
  const stopCapture = stream => stream?.getTracks().forEach(track => track.stop());
  const releaseReader = async model => { if (model) try { await model.exit(); } catch {} };
  // 📄 One PDF.js loading task belongs to the active entry; cancellation and normal completion share cleanup.
  const releasePdf = work => {
    if (pdfWork === work) pdfWork = null;
    if (!work.cleanup) {
      try { work.render?.cancel(); } catch {}
      work.cleanup = Promise.resolve().then(() => work.task.destroy()).catch(() => {});
    }
    return work.cleanup;
  };
  const release = entry => { if (entry.src) URL.revokeObjectURL(entry.src); if (entry.cut) URL.revokeObjectURL(entry.cut); };
  const cancelWork = () => {
    if (accuracy.dataset.uiOperationState === "doing") operation(accuracy, "cancelled");
    version++; outputVersion++; stopCapture(capture); capture = null;
    judge?.close(); judge = null;
    const old = reader; reader = null; void releaseReader(old);
    if (pdfWork) void releasePdf(pdfWork);
    accuracy.disabled = !current;
  };
  document.addEventListener("ui-chrome-view", () => { if (!shown()) { cancelWork(); researchVersion++; if (evidence.dataset.uiOperationState === "doing") { evidenceStatus.textContent = cfg.words.evidence_failed; operation(evidence, "cancelled"); } evidence.disabled = false; } });
  addEventListener("pagehide", () => { cancelWork(); entries.forEach(release); });
  const say = text => { status.textContent = text; };
  const record = () => ({
    entries: entries.map(entry => ({
      kind: entry.kind, name: entry.name, time: entry.time,
      width: entry.width, height: entry.height, crop: entry.crop,
      text: entry.kind === "text" || entry.kind === "html" ? entry.text : null,
    })),
    // Zero-based index into this record's entries; null when no card is selected.
    source_index: current === null ? null : entries.indexOf(current),
    research,
    prepared,
    markdown,
    lines: marks,
    reader: markdown && prepared.some(page => page.image) ? {quant: cfg.vlm.quant, weights: cfg.vlm.weights} : null,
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
  // Native word boundaries provide editable candidates, not an inferred ontology or factual answer.
  const candidateTerms = question => {
    const locale = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}]/u.test(question) ? "ja" : "en";
    // Dates/times alone are not concept words. Preserve offsets and the actual
    // question; users may still enter a date or identifier into the search box.
    const withoutClockQualifiers = question
      // A qualifier is structural only when attached to an explicit clock.
      // Do not blacklist morning work or AM radio as subject words.
      .replace(/(?:午前|午後)\s*\p{Nd}{1,2}\s*時(?![間限代])(?:\s*\p{Nd}{1,2}\s*分(?![割野析]))?(?:\s*\p{Nd}{1,2}\s*秒)?/gu, part => " ".repeat(part.length))
      .replace(/\b(?:0?[1-9]|1[0-2]):[0-5]\d(?::[0-5]\d)?\s*(?:AM|PM)\b/giu, part => " ".repeat(part.length));
    const text = withoutClockQualifiers.replace(/\p{Nd}{4}[-/]\p{Nd}{1,2}[-/]\p{Nd}{1,2}(?:T\p{Nd}{1,2}:\p{Nd}{2}(?::\p{Nd}{2})?Z?)?|(?:令和|平成|昭和|大正|明治)?\p{Nd}{1,4}\s*(?:年度|年|月|日|時|分|秒)(?!\p{L})(?:\s*\p{Nd}{1,4}\s*(?:年度|年|月|日|時|分|秒)(?!\p{L}))*(?:\s*[（(][月火水木金土日](?:曜(?:日)?)?[）)])?|第\s*\p{Nd}{1,4}\s*(?:回|章|節)(?![\p{Script=Han}\p{Script=Katakana}])/gu, part => " ".repeat(part.length));
    const content = text
      // Remove complete, conventional request phrases rather than rejecting
      // their individual kanji (e.g. 詳) in every subject.
      .replace(/(?:比較して|比べて)?(?:詳しく|具体的に)?(?:教えて|説明して)(?:ください|下さい)?(?=$|[。！？!?、,\s])|おすすめは何ですか/gu, part => " ".repeat(part.length))
      // A complete English date with a year is structural too; month/day
      // words outside that bounded phrase can still be feature candidates.
      .replace(/\b(?:(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),?\s+)?(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*|\s+)\d{4}(?:\s+at\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AP]M)?)?\b/giu, part => " ".repeat(part.length));
    // An isolated Latin letter usually carries no useful search meaning, but
    // a directly named language or explicitly contrasted pair can be subject.
    const labels = new Set(), normalized = text.normalize("NFKC");
    for (const m of normalized.matchAll(/(?<![a-zA-Z0-9])([A-Z])(?=言語|\s+language\b)/gu)) labels.add(m[1]);
    if (/比較|違い|比べ|対比|\b(?:vs|versus|compare|comparison|difference)\b/iu.test(normalized)) {
      for (const m of normalized.matchAll(/(?<![a-zA-Z0-9])([A-Z])(?:言語)?\s*(?:と|や|vs\.?|VS\.?|versus|and)\s*([A-Z])(?![a-zA-Z0-9])/gu)) {
        labels.add(m[1]); labels.add(m[2]);
      }
    }
    const native = typeof Intl.Segmenter === "function";
    const rows = native
      ? [...new Intl.Segmenter(locale, {granularity:"word"}).segment(content)].filter(row => row.isWordLike)
      : [...content.matchAll(/[\p{L}\p{N}]+/gu)].map(match => ({segment:match[0],index:match.index}));
    // Adjacent ideographs often form a single concept (e.g. a metric or a condition).
    // Never join across particles, spaces or punctuation, or guess a synonym.
    const compound = /^[\p{Script=Han}\p{Script=Katakana}]+$/u, number = /^\p{Nd}+$/u;
    const dateCounter = /^(?:年度|年|月|日|時|分|秒)$/u, words = [];
    let previous = null;
    for (const row of rows) {
      const word = row.segment, last = words.at(-1);
      const adjacent = locale === "ja" && previous && Number.isInteger(row.index)
          && previous.index + previous.segment.length === row.index;
      // A separated date counter is not an independent keyword, but do not
      // tear meaningful adjacent words such as 3年生 or 3分割 into fragments.
      if (adjacent && last === previous.segment && number.test(last) && dateCounter.test(word)) {
        previous = null; continue;
      }
      if (adjacent && compound.test(word) && (compound.test(last) ||
          (last === previous.segment && number.test(last) && word.length > 1))) words[words.length - 1] += word;
      else words.push(word);
      previous = row;
    }
    // Lexical eligibility, not a model confidence or a calibrated probability.
    // Keep the spelling from the question and deduplicate by normalized spelling.
    const seen = new Set(), eligible = [];
    for (const word of words) {
      const key = word.normalize("NFKC").toLowerCase();
      const explicitLabel = labels.has(word.normalize("NFKC"));
      if (word.length > 80 || !/[\p{L}]/u.test(key) || (!explicitLabel && fillerTerm(key)) || seen.has(key)) continue;
      if (locale === "ja" && !/[\p{Script=Han}\p{Script=Katakana}a-z]/iu.test(key)) continue;
      if (!native && locale === "ja" && /\p{Script=Hiragana}/u.test(key)) continue; // no dictionary boundary: abstain
      if (word.length === 1 && !/\p{Script=Han}/u.test(key) && !explicitLabel) continue;
      seen.add(key); eligible.push(word);
    }
    // Comparison context can be selected manually, but never displaces a
    // substantive candidate or fills an otherwise empty list.
    const primary = eligible.filter(word => !contextTerm(word));
    if (!primary.length) return [];
    const picked = new Set([...primary, ...eligible.filter(contextTerm)].slice(0, 10));
    return eligible.filter(word => picked.has(word)); // deterministic source order
  };
  const fillerTerm = word => /^(?:why|what|how|who|when|where|which|the|is|are|was|were|be|been|being|do|does|did|have|has|had|a|an|of|to|in|than|and|or|because|that|this|these|those|will|would|should|could|can|may|might|must|not|no|yes|you|your|me|my|we|our|they|their|it|its|he|she|with|for|from|at|on|by|as|about|please|tell|explain|show|thanks|thank|何|何か|誰|どれ|どこ|どちら|これ|それ|あれ|ここ|そこ|お願い|教え|下さい)$/i.test(word);
  const contextTerm = word => /^(?:同じ|他|他の|異なる|違う|違い|比べる|比較|差|same|other|different|more|less|most|least|compare|comparison|versus|vs)$/i.test(word.normalize("NFKC"));
  const suggestedTerms = words => words.filter(word => !contextTerm(word)).slice(0, 4);
  const chosenTerms = () => [...new Set(concepts.value.split(/[\n、,]+/u).map(term => term.trim()).filter(Boolean))];
  const showCandidates = () => {
    // 📚 候補は行で選び、選んだものだけを検索欄へ入れる。未選択の候補は端末内に残す
    conceptCandidates.hidden = !candidates?.length;
    if (!candidates?.length) { conceptCandidates.replaceChildren(); return; }
    const chosen = new Set(chosenTerms());
    const caption = document.createElement("li");
    caption.textContent = cfg.words.concept_candidates;
    conceptCandidates.replaceChildren(caption, ...candidates.map(term => {
      const item = document.createElement("li"), button = document.createElement("button");
      const on = chosen.has(term);
      button.type = "button"; button.className = "ui-button";
      button.setAttribute("aria-pressed", String(on));
      button.textContent = term;
      const note = document.createElement("span");
      note.textContent = on ? cfg.words.concept_selected : cfg.words.concept_idle;
      button.append(note);
      button.addEventListener("click", () => {
        const next = chosenTerms(), index = next.indexOf(term);
        if (index >= 0) next.splice(index, 1);
        else if (next.length >= 4) { evidenceStatus.textContent = cfg.words.evidence_limit; return; }
        else next.push(term);
        concepts.value = next.join("\n");
        showCandidates();
        clearResearch();
      });
      item.append(button);
      return item;
    }));
  };
  const clearResearch = () => {
    if (evidence.dataset.uiOperationState === "doing") operation(evidence, "cancelled");
    researchVersion++; research = null; evidence.disabled = false;
    evidenceList.replaceChildren(); evidenceStatus.textContent = ""; writeToon();
  };
  draft.addEventListener("input", () => { concepts.value = ""; candidates = null; showCandidates(); clearResearch(); });
  concepts.addEventListener("input", () => { showCandidates(); clearResearch(); });
  $("search-concept-extract").addEventListener("click", () => {
    candidates ??= candidateTerms(draft.value.trim());
    if (!chosenTerms().length) concepts.value = suggestedTerms(candidates).join("\n");
    showCandidates(); clearResearch();
    if (!candidates.length) evidenceStatus.textContent = cfg.words.concept_empty;
  });
  const requestEvidence = (term, lang, terms) => new Promise((resolve, reject) => {
    const claimed = !document.dispatchEvent(new CustomEvent("ui-workshop-evidence", {
      cancelable: true, detail: {term, lang, terms, resolve, reject},
    }));
    if (!claimed) reject(new Error("MCP host unavailable"));
  });
  const paintEvidence = () => {
    evidenceList.replaceChildren(...(research?.results ?? []).map(row => {
      const item = document.createElement("li"), heading = document.createElement("p");
      heading.textContent = row.term + " · " + row.tool + " · " + row.status; item.append(heading);
      for (const source of row.sources) {
        const block = document.createElement("p"), link = document.createElement("a");
        link.href = source.url; link.textContent = source.title; link.target = "_blank"; link.rel = "noopener noreferrer";
        const excerpt = document.createElement("span");
        const label = source.kind === "concept" ? cfg.words.evidence_concept
          : source.scope === "term_match" ? cfg.words.evidence_match : cfg.words.evidence_lead;
        excerpt.textContent = " — " + label + "：" + source.excerpt;
        block.append(link, excerpt); item.append(block);
      }
      return item;
    }));
  };
  evidence.addEventListener("click", async () => {
    const terms = chosenTerms();
    if (!terms.length || terms.length > 4 || terms.some(term => term.length > 80)) {
      evidenceStatus.textContent = cfg.words.evidence_limit; return;
    }
    const token = ++researchVersion, live = () => token === researchVersion && shown();
    candidates ??= candidateTerms(draft.value.trim()); showCandidates();
    research = {question: draft.value.trim(), candidates, terms, perspectives: cfg.words.facets, results: [], complete: false};
    operation(evidence, "doing", "0 / " + terms.length);
    evidence.disabled = true; evidenceStatus.textContent = cfg.words.evidence_wait; paintEvidence(); writeToon();
    try {
      for (const [index, term] of terms.entries()) {
        if (!live()) return; // Cancellation can occur while the preceding TOON write is pending.
        const lang = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}]/u.test(term) ? "ja" : "en";
        const rows = await requestEvidence(term, lang, terms);
        if (!live()) return;
        research.results.push(...rows); operation(evidence, "doing", (index+1) + " / " + terms.length); paintEvidence(); await writeToon();
      }
      if (!live()) return;
      research.complete = research.results.every(row => row.status !== "unavailable");
      operation(evidence, research.complete ? "done" : "failed");
      evidenceStatus.textContent = research.results.some(row => row.sources.length)
        ? research.complete ? cfg.words.evidence_done : cfg.words.evidence_failed
        : research.complete ? cfg.words.evidence_empty : cfg.words.evidence_failed;
    } catch (error) { if (live()) { operation(evidence, "failed"); evidenceStatus.textContent = cfg.words.evidence_failed; } }
    finally { if (live()) { evidence.disabled = false; writeToon(); } }
  });
  const visibleText = source => {
    const doc = new DOMParser().parseFromString(source, "text/html");
    doc.querySelectorAll("script,style,noscript,template,[hidden],dialog:not([open])").forEach(node => node.remove());
    doc.querySelectorAll("[style]").forEach(node => {   // 🙈 what the page hides is not read as its words
      if (node.style.display === "none" || ["hidden", "collapse"].includes(node.style.visibility)) node.remove();
    });
    return (doc.body?.innerText || doc.body?.textContent || "").replace(/\n{3,}/g, "\n\n").trim();
  };
  // 🖼️ The image as given, or its cropped region, as a PNG.
  const pngOf = async entry => {
    if (!entry.crop && entry.file.type === "image/png") return entry.file;
    const c = entry.crop, bitmap = c ? await createImageBitmap(entry.file, c.x, c.y, c.width, c.height) : await createImageBitmap(entry.file);
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width; canvas.height = bitmap.height;
    canvas.getContext("2d").drawImage(bitmap, 0, 0);
    bitmap.close();
    return await new Promise((resolve, reject) => canvas.toBlob(png => png ? resolve(png) : reject(new Error("png")), "image/png"));
  };
  const stage = entry => {
    cancelWork(); current = entry; markdown = ""; marks = []; prepared = []; lines.replaceChildren(); cropBox.hidden = true;
    accuracy.disabled = !entry;
    if (entry?.kind === "image") { picture.src = entry.src; picture.hidden = false; }
    else { picture.removeAttribute("src"); picture.hidden = true; }
    say(entry ? cfg.words.ready : cfg.words.waiting);
    toon.textContent = ""; writeToon();
  };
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
  const copyEntry = async entry => {
    const plain = entry.kind === "text" || entry.kind === "html" ? entry.text : entry.name;
    try {
      try {
        const png = entry.kind === "image" ? pngOf(entry) : null;
        const html = (async () => {
          const box = document.createElement("div");
          if (png) { const image = new Image(); image.src = await dataUrl(await png); image.alt = entry.name; box.append(image); }
          else { const pre = document.createElement("pre"); pre.textContent = plain; box.append(pre); }
          return new Blob([box.innerHTML], {type: "text/html"});
        })();
        const items = {"text/plain": new Blob([plain], {type: "text/plain"}), "text/html": html};
        if (png && ClipboardItem.supports?.("image/png") !== false) items["image/png"] = png;
        await navigator.clipboard.write([new ClipboardItem(items)]);
        document.dispatchEvent(new CustomEvent("pswb-copied", {detail: {text: plain}}));
      } catch {
        // Plain fallback is the same PSWB clipboard path as other workshops.
        await copyText(plain);
      }
      say(cfg.words.copied);
    } catch (error) { say(String(error?.message ?? error)); }
  };
  const remove = entry => {
    const index = entries.indexOf(entry);
    if (index < 0) return;
    entries.splice(index, 1); entry.card.remove(); release(entry);
    if (entry === current) stage(entries.find(other => other.kind === "image") ?? entries[0] ?? null);
    else writeToon();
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
      view.decoding = "async"; view.alt = entry.name; view.draggable = false;
      view.addEventListener("load", () => { if (entry.width === null) { entry.width = view.naturalWidth; entry.height = view.naturalHeight; writeToon(); } });
      view.addEventListener("error", () => say(cfg.words.failed));
      view.addEventListener("click", () => { if (current !== entry) stage(entry); });
      view.src = entry.src;
    } else if (entry.kind === "pdf") {
      view = document.createElement("object");
      view.type = "application/pdf"; view.data = entry.src;
      const open = document.createElement("a");
      open.href = entry.src; open.download = entry.name; open.textContent = cfg.words.pdf;
      view.append(open);
      view.addEventListener("click", () => { if (current !== entry) stage(entry); });
    } else {
      view = document.createElement("pre");
      view.textContent = entry.text;
      view.addEventListener("click", () => { if (current !== entry) stage(entry); });
    }
    const read = document.createElement("p");
    read.dataset.read = entry.read || "pending";
    const row = document.createElement("div");
    row.className = "search-row";
    const time = document.createElement("time");
    time.dateTime = entry.time; time.textContent = new Date(entry.time).toLocaleString();
    row.append(time, button("📋", cfg.words.copy, () => copyEntry(entry)), button("🗑️", cfg.words.drop, () => remove(entry)));
    item.append(view, read, row);
    entry.card = item;
    paintRead(entry);
    return item;
  };
  const paintRead = entry => {
    const note = entry?.card?.querySelector("[data-read]");
    if (!note) return;
    const state = entry.read || "pending";
    note.dataset.read = state;
    note.textContent = state === "read" ? cfg.words.material_read : state === "failed" ? cfg.words.material_failed : cfg.words.material_pending;
  };
  const kindOf = file => {
    const name = (file?.name || "").toLowerCase(), type = file?.type || "";
    if (type === "application/pdf" || name.endsWith(".pdf")) return "pdf";
    if (type.startsWith("image/")) return "image";
    if (type === "text/html" || name.endsWith(".html") || name.endsWith(".htm")) return "html";
    if (type.startsWith("text/") || /\.(txt|md|csv|tsv)$/.test(name)) return "text";   // 🧮 a spreadsheet program may call .csv its own
    return "";
  };
  const remember = entry => {
    entries.unshift(entry); list.prepend(card(entry)); stage(entry);
  };
  const addText = (kind, name, text) => {
    const body = kind === "html" ? visibleText(text) : text.replace(/\n{3,}/g, "\n\n").trim();
    if (!body) return;
    remember({kind, file: null, name, text: body, time: new Date().toISOString(), width: null, height: null, crop: null, src: null, cut: null});
  };
  const addFile = async file => {
    const kind = kindOf(file);
    if (!kind) { say(cfg.words.material_unread.replace("{name}", file?.name || file?.type || "?")); return; }
    if (kind === "text" || kind === "html") { addText(kind, file.name || kind, await file.text()); return; }
    remember({
      kind, file, name: file.name || (kind === "pdf" ? "page.pdf" : "image.png"), text: "",
      time: new Date().toISOString(), width: null, height: null, crop: null, src: URL.createObjectURL(file), cut: null,
    });
  };
  const addAll = files => [...files || []].forEach(file => { void addFile(file); });
  const point = event => {
    const box = picture.getBoundingClientRect();
    return {x: Math.min(Math.max(event.clientX - box.left, 0), box.width), y: Math.min(Math.max(event.clientY - box.top, 0), box.height), box};
  };
  $("search-place").addEventListener("click", () => addText("text", cfg.words.text, draft.value));
  $("search-file").addEventListener("change", event => { const files = [...event.target.files]; event.target.value = ""; addAll(files); });
  document.addEventListener("paste", event => {
    if (!shown()) return;
    const files = [...(event.clipboardData?.files || [])];
    if (files.length) { event.preventDefault(); addAll(files); return; }
    if (event.target === draft) return;
    const plain = event.clipboardData?.getData("text/plain") || "";
    if (!plain.trim()) return;
    event.preventDefault(); addText("text", cfg.words.text, plain);
  });
  root.addEventListener("dragover", event => event.preventDefault());
  root.addEventListener("drop", event => {
    event.preventDefault();
    if (event.dataTransfer.files.length) addAll(event.dataTransfer.files);
    else addText("text", cfg.words.text, event.dataTransfer.getData("text/plain"));
  });
  $("search-capture").hidden = !navigator.mediaDevices?.getDisplayMedia;   // 📱 many phones cannot capture the screen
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
        if (file && token === version && shown()) void addFile(new File([file], "screenshot.png", {type: "image/png"}));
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
    cancelWork(); markdown = ""; marks = []; prepared = []; lines.replaceChildren();
    entry.crop = width > 1 && height > 1 ? {x, y, width: Math.min(width, picture.naturalWidth - x), height: Math.min(height, picture.naturalHeight - y)} : null;
    entry.read = "pending"; paintRead(entry);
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
        button.type = "button"; button.className = "ui-button"; button.textContent = cfg.words[mark];
        button.addEventListener("click", () => { marks[index].mark = mark; paint(); writeToon(); });
        item.append(button);
      }
      return item;
    }));
  };
  const layerText = content => {
    let text = "";
    for (const item of content.items || []) {
      text += item.str || "";
      text += item.hasEOL ? "\n" : " ";
    }
    return text.trim();
  };
  // 📄 Every page yields its text layer and, when it can be drawn, its page image, including when
  // the layer is empty. Decoding or drawing one page may fail (a damaged embedded image, say):
  // that page keeps its text layer, is marked unread, and the rest still prepare. Only a document
  // that cannot be opened at all stops the whole preparation, as does a cancellation.
  const preparePdf = async (file, live) => {
    const pdfjs = await import(cfg.pdf.runtime);
    if (!live()) return [];
    const data = new Uint8Array(await file.arrayBuffer());
    if (!live()) return [];
    pdfjs.GlobalWorkerOptions.workerSrc = cfg.pdf.worker;
    const work = pdfWork = {task: pdfjs.getDocument({data}), render: null, cleanup: null};
    const pages = [];
    try {
      const pdf = await work.task.promise;
      if (!(pdf.numPages >= 1)) throw new Error("pdf: no pages");   // 🧩 not a document we can partly read
      for (let number = 1; live() && number <= pdf.numPages; number++) {
        let page = null, textLayer = "", failure = null, image = null, width = null, height = null;
        try { page = await pdf.getPage(number); }
        catch (error) { if (!live()) break; failure = "page"; }
        if (page && live()) {
          try { textLayer = layerText(await page.getTextContent()); }
          catch (error) { if (live()) failure = "text"; }   // 🖼️ the image below is still read instead
        }
        if (!live()) break;
        if (page) {
          let canvas = null;
          try {
            const viewport = page.getViewport({scale: 1.5});
            canvas = document.createElement("canvas");
            canvas.width = width = Math.max(1, Math.round(viewport.width));
            canvas.height = height = Math.max(1, Math.round(viewport.height));
            work.render = page.render({canvasContext: canvas.getContext("2d"), viewport});
            await work.render.promise;
            work.render = null;
            if (live()) image = await new Promise((resolve, reject) => canvas.toBlob(png => png ? resolve(png) : reject(new Error("png")), "image/png"));
          } catch (error) {
            work.render = null;
            if (!live()) break;
            failure = "render";   // 📄 the text layer above survives; this page's image is unread
          } finally { if (canvas) canvas.width = canvas.height = 0; }
        }
        if (!live()) break;
        pages.push({page: number, textLayer, image, width, height, failure});
      }
      return pages;
    } finally { await releasePdf(work); }
  };
  const readImage = async (model, image, prompt) => {
    const answer = await model.createChatCompletion({
      messages: [{role: "user", content: [{type: "image", data: await image.arrayBuffer()}, {type: "text", text: prompt}]}],
      temperature: 0, max_tokens: 1200,
    });
    return String(answer.choices?.[0]?.message?.content ?? "").trim();
  };
  const unjudgedRows = text => text.split(/\n/).map(line => line.trimEnd()).filter(line => line.trim())
    .map(text => ({text, mark: "keep", keep: null, drop: null}));
  const judgeLines = async live => {
    marks = unjudgedRows(markdown);
    let judgmentFailed = false;
    let ownJudge;
    try {
      const {createNliJudge} = await import(new URL("./vendor/pswb/js/nli-judge.js", location.href).href);
      if (!live()) return true;
      ownJudge = judge = createNliJudge();
      for (const row of marks) {
        const scores = await ownJudge.score(row.text, {keep: cfg.judge.keep, drop: cfg.judge.drop});
        if (!live()) return true;
        row.keep = scores.keep; row.drop = scores.drop;
        row.mark = scores.drop > scores.keep ? "drop" : "keep";
      }
    } catch { judgmentFailed = true; }
    finally { if (judge === ownJudge && ownJudge) { judge = null; ownJudge.close(); } }
    return judgmentFailed;
  };
  // ⚖️ Text and HTML are judged as lines. Images go to the vision model. Every PDF page sends its text layer and its page image together.
  accuracy.addEventListener("click", async () => {
    const entry = current;
    if (!entry) { say(cfg.words.waiting); return; }
    accuracy.disabled = true;
    operation(accuracy, "doing", null);
    const token = ++version, live = () => token === version && shown() && entry === current;
    let ownReader;
    try {
      if (entry.kind === "text" || entry.kind === "html") {
        markdown = entry.text; prepared = [];
        const judgmentFailed = await judgeLines(live);
        if (live()) {
          entry.read = judgmentFailed ? "pending" : "read"; paintRead(entry);
          paint(); await writeToon();
          if (live()) { operation(accuracy, judgmentFailed ? "failed" : "done"); say(judgmentFailed ? cfg.words.unjudged : cfg.words.judged); }
        }
        return;
      }
      const {deviceMemoryGb} = await import(new URL("./vendor/pswb/js/local-model.js", location.href).href);
      if (!live()) return;
      if (!(deviceMemoryGb() >= 4)) { operation(accuracy, "blocked"); say(cfg.words.memory); return; }
      say(entry.kind === "pdf" ? cfg.words.preparing : cfg.words.loading);
      const pages = entry.kind === "pdf" ? await preparePdf(entry.file, live) : [{page: 1, textLayer: "", image: await pngOf(entry), width: null, height: null}];
      if (!live()) return;
      operation(accuracy, "doing", "0 / " + pages.length);
      prepared = pages.map(page => ({page: page.page, textLayer: page.textLayer, width: page.width, height: page.height, image: Boolean(page.image), read: page.image ? null : false, failure: page.failure ?? null}));
      const unread = pages.filter(page => !page.image);
      if (pages.some(page => page.image)) {
        say(cfg.words.loading);
        const {Wllama} = await import(cfg.vlm.runtime + "index.js");
        const {default: wasm} = await import(cfg.vlm.runtime + "wasm-from-cdn.js");
        if (!live()) return;
        ownReader = reader = new Wllama(wasm);
        await ownReader.loadModelFromUrl({url: cfg.vlm.weights, mmprojUrl: cfg.vlm.mmproj}, {n_threads: 1, n_ctx: 4096});
        if (!live()) return;
      }
      const parts = [];
      for (const [index, page] of pages.entries()) {
        if (!page.image) {
          // 📄 An undrawn page contributes its text layer alone; it stays unread in the record.
          if (page.textLayer) parts.push(page.textLayer);
          operation(accuracy, "doing", (index+1) + " / " + pages.length);
          continue;
        }
        const prompt = entry.kind === "pdf" ? cfg.vlm.pdf_prompt + "\n文字レイヤー:\n" + page.textLayer : cfg.vlm.prompt;
        try {
          const text = await readImage(ownReader, page.image, prompt);
          if (!live()) return;
          parts.push(text);
          prepared[index].read = true;
          operation(accuracy, "doing", (index+1) + " / " + pages.length);
        } catch (error) {
          if (!live()) return;
          prepared[index].read = false; prepared[index].failure = "read"; operation(accuracy, "failed");
          // A failed later page must not erase the completed prefix or turn missing scores into judgments.
          markdown = parts.filter(Boolean).join("\n");
          marks = unjudgedRows(markdown);
          paint();
          await writeToon();
          if (live()) { entry.read = "failed"; paintRead(entry); say(cfg.words.failed + " " + String(error?.message ?? error)); }
          return;
        }
      }
      markdown = parts.filter(Boolean).join("\n");
      operation(accuracy, "doing", null);
      if (reader === ownReader) { reader = null; await releaseReader(ownReader); ownReader = null; }
      const judgmentFailed = await judgeLines(live);
      if (live()) {
        const partial = unread.length > 0;
        entry.read = judgmentFailed || partial ? "pending" : "read"; paintRead(entry);
        paint(); await writeToon();
        if (live()) {
          operation(accuracy, judgmentFailed || partial ? "failed" : "done");
          const named = rows => rows.map(page => page.page).join("・");
          const kept = unread.filter(page => page.textLayer), lost = unread.filter(page => !page.textLayer);
          const notes = [kept.length ? cfg.words.page_unread.replace("{pages}", named(kept)) : "",
                         lost.length ? cfg.words.page_no_text.replace("{pages}", named(lost)) : ""].filter(Boolean);
          say(partial ? notes.join(" ") : judgmentFailed ? cfg.words.unjudged : cfg.words.judged);
        }
      }
    } catch (error) { if (live()) { entry.read = "failed"; paintRead(entry); operation(accuracy, "failed"); say(cfg.words.failed + " " + String(error?.message ?? error)); } }
    finally {
      if (reader === ownReader && ownReader) { reader = null; await releaseReader(ownReader); }
      if (live()) accuracy.disabled = !current;
    }
  });
  $("search-toon-button").addEventListener("click", writeToon);
  say(cfg.words.waiting);
}
"""


def search_panel(ui):
    """⚖️ The judgment panel. Manuscript prose around it comes from docs/site.md#judgment."""
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import chrome as psw_chrome, page as psw_page
    config = _psw_shared.script_json({'words': WORDS, 'vlm': VLM, 'pdf': PDF, 'judge': JUDGE})
    manuscript_text = _rich.read(MANUSCRIPT)
    layout = _rich.app_layout(manuscript_text, "judgment", "workspace")
    design = _rich.app_design(ui, manuscript_text, "judgment", layout["workspace"], movable=(),
                                 variables=("--ui-search-gap", "--ui-search-cards"))
    def label(name):
        from pswlib import theme as psw_theme
        return psw_theme.design_label_attrs(WORDS[name])

    question = (
        f'<label>{html.escape(WORDS["text"])}<textarea class="ui-input" id="search-text" autocomplete="off" placeholder="{html.escape(WORDS["placeholder"], quote=True)}"></textarea></label>'
        f'<button type="button" class="ui-button" id="search-concept-extract"{label("concepts")}>{html.escape(WORDS["concepts"])}</button>'
        f'<label>{html.escape(WORDS["concept_input"])}<textarea class="ui-input" id="search-concepts" autocomplete="off" rows="4" placeholder="{html.escape(WORDS["concept_input"], quote=True)}"></textarea></label>'
        f'<ol id="search-concept-candidates" hidden></ol>'
    )
    evidence = (
        f'<p>{html.escape(WORDS["facets"])}</p><p>{html.escape(WORDS["evidence_note"])}</p>'
        f'<button type="button" class="ui-button" id="search-evidence" data-ui-operation="多角的判断工房：根拠検索" data-ui-operation-en="Judgment workshop: evidence lookup"{label("evidence")}>{html.escape(WORDS["evidence"])}</button>'
        f'<p id="search-evidence-status" role="status" aria-live="polite"></p><ol id="search-evidence-list"></ol>'
    )
    materials = (
        f'<div class="search-row"><button type="button" class="ui-button" id="search-place"{label("place")}>{html.escape(WORDS["place"])}</button>'
        f'<label class="ui-button">{html.escape(WORDS["paste"])}'
        f'<input id="search-file" type="file" accept="text/plain,text/html,text/markdown,text/csv,text/tab-separated-values,.txt,.md,.csv,.tsv,.html,.htm,image/*,application/pdf" multiple hidden></label>'
        f'<button type="button" class="ui-button" id="search-capture"{label("shot")}>{html.escape(WORDS["shot"])}</button>'
        f'<button type="button" class="ui-button" id="search-accuracy" data-ui-operation="多角的判断工房：資料判定" data-ui-operation-en="Judgment workshop: document judgment" disabled{label("accuracy")}>{html.escape(WORDS["accuracy"])}</button>'
        f'<button type="button" class="ui-button" id="search-toon-button"{label("toon")}>{html.escape(WORDS["toon"])}</button></div>'
        f'<p id="search-status" role="status">{html.escape(WORDS["waiting"])}</p>'
        f'<details id="search-cut"><summary{label("crop")}>{html.escape(WORDS["crop"])}</summary>'
        f'<div id="search-shot" role="group" aria-label="{html.escape(WORDS["show"])}">'
        f'<img id="search-image" alt="{html.escape(WORDS["show"])}" decoding="async" draggable="false" hidden><div id="search-crop" hidden></div></div></details>'
        f'<ol id="search-list" aria-label="{html.escape(WORDS["list"])}"></ol>'
    )
    regions = {key: f'<section data-ui-design-region="{key}" data-ui-design-live>{fragment}</section>'
               for key, fragment in {"question": question, "evidence": evidence, "materials": materials,
                                     "result": '<ol id="search-lines"></ol><pre id="search-toon"></pre>'}.items()}
    body = (f'<main class="ui-page" id="search-workshop"{design["root"]}><h1>{html.escape(TITLE)}</h1>'
            + design["chooser"]
            + '<div data-ui-design-workspace>' + _rich.region_html(layout["workspace"], regions) + '</div>'
            + f'<script type="application/json" id="search-config">{config}</script></main>'
            + psw_chrome.chrome_rows_script({"settings": design["settings"]}))
    binding = _rich.document_design_js(design, "search-workshop")
    return psw_page.render_document(title=TITLE, trusted_html=body + _psw_shared.module_script(SEARCH_JS + binding), css=psw_sources.bundled_css() + SEARCH_CSS + design['css'])
