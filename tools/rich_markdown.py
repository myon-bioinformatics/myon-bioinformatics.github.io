"""The rich Markdown tool: one document typed as Markdown, shown through the existing renderer owners, kept as a file.

📝 The Markdown is the document. ✍️ typing shows it again (``preview``, in the page's Python room); 💾 keeps it as Markdown, or
as a Word, PowerPoint or Excel file (``saved``: Ironmate writes Office XML from the Markdown library's blocks); 📂 takes a
Markdown or a Word file back (``opened``); both are the header's rows while this view shows. What Word has no words for (a figure, math, a colored fence, a footnote) stays
in the file as the Markdown that was typed, so it opens again as it was. This file is also the room's module."""
from __future__ import annotations

import base64
import functools
import html
import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/rich-markdown.md"
ROOM = "tools/rich-markdown/python.json"     # 🐍 what the page's room loads: this file, its renderers and Ironmate's writer
INPUT_FORMATS = {
    "file": ("📝 文書", {
        ".md": "markdown", ".markdown": "markdown", ".txt": "markdown",
        ".html": "html", ".htm": "html", ".docx": "docx",
    }),
    "file-data": ("🧾 データ", {
        ".csv": "csv", ".json": "json", ".jsonl": "jsonl", ".xml": "xml",
        ".yaml": "yaml", ".yml": "yaml", ".toml": "toml",
    }),
    "file-code": ("⌨️ コード・数式", {
        ".tex": "latex", ".py": "python", ".js": "javascript", ".ts": "typescript",
    }),
}
TEXT_FORMATS = {suffix: kind for _, formats in INPUT_FORMATS.values()
                for suffix, kind in formats.items() if kind != "docx"}

# This belongs to the nested scriptless document, not the joined host view.
# Escape it as a srcdoc attribute so the host's metadata stripping cannot
# remove the preview policy from the script or document.
PREVIEW_DOCUMENT = (
    '<!doctype html><meta http-equiv="Content-Security-Policy" '
    'content="default-src \'none\'; img-src \'self\' data: blob:; style-src \'self\' \'unsafe-inline\'; '
    'font-src \'self\' data:; base-uri \'none\'; form-action \'none\'">'
)

# The host keeps static figures at their native size inside their own scroll
# region. DRAgoWing still owns SVG layout, labels, margins and validation.
CSS = """
#rich-markdown-panel{min-width:0;max-width:72rem;margin:auto;padding:16px}
#rich-markdown-panel *{box-sizing:border-box}
#rich-markdown-workspace{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:16px;align-items:start}
#rich-markdown-workspace>*{min-width:0}
@media(max-width:900px){#rich-markdown-workspace{grid-template-columns:minmax(0,1fr)}}
#rich-markdown-document{overflow-wrap:anywhere}
#rich-markdown-html-source{display:block;width:100%;min-height:8rem;resize:vertical;font-family:ui-monospace,monospace;color:inherit;background:transparent;border:1px solid var(--ui-border);border-radius:8px;padding:12px}
#rich-markdown-document h1{font-size:clamp(1.5rem,5vw,2rem)}
#rich-markdown-document h2{margin-top:2rem}
#rich-markdown-document table{width:100%;border-collapse:collapse;table-layout:fixed}
#rich-markdown-document th,#rich-markdown-document td{padding:8px;text-align:left;vertical-align:top;border:1px solid var(--ui-border)}
#rich-markdown-document .rich-markdown-math-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
#rich-markdown-document .rich-markdown-math-grid>.ui-card{min-width:0;margin:0;display:grid;grid-template-rows:auto 1fr auto;gap:.75rem}
#rich-markdown-document .rich-markdown-math-grid>.ui-card>h3,#rich-markdown-document .rich-markdown-math-grid>.ui-card>p{margin:0}
#rich-markdown-document .rich-markdown-math-grid math{font-size:1.25rem;align-self:center}
@media(max-width:560px){#rich-markdown-document .rich-markdown-math-grid{grid-template-columns:minmax(0,1fr)}}
#rich-markdown-panel .rich-markdown-actions{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin:16px 0}
#rich-markdown-panel button,#rich-markdown-panel summary{min-height:44px}
#rich-markdown-source{display:block;width:100%;min-height:16rem;resize:vertical;padding:16px;font:inherit;font-family:ui-monospace,monospace;tab-size:2;color:inherit;background:transparent;border:1px solid var(--ui-border);border-radius:8px}
#rich-markdown-live{width:100%;border:0}
#rich-markdown-live:not([hidden]){display:block}
#rich-markdown-panel summary{cursor:pointer;padding:12px 0}
#rich-markdown-document pre{overflow:auto;max-width:100%;padding:16px}
#rich-markdown-status{min-height:1.5em}
#rich-markdown-document .rich-markdown-contents{margin:0 0 16px}
#rich-markdown-document .rich-markdown-contents ul{margin:0;padding-left:1.25rem}
#rich-markdown-document .rich-markdown-contents a{display:inline-block;padding:10px 0}
"""

SCRIPT = r"""
import { copyText } from './vendor/pswb/js/ui.js';
import { pythonRoom } from './vendor/pswb/js/async-task.js';
const at = name => document.getElementById('rich-markdown-' + name), cfg = JSON.parse(at('config').textContent);
const box = at('source'), article = at('document'), frame = at('live'), say = text => { at('status').textContent = text; };
const failure = error => '⚠️ ' + String(error?.message ?? error).trim().split('\n').pop();
// 📑 A link to a heading of the document scrolls to it where it stands (no smooth scrolling); the page's own address stays.
const jump = target => target?.scrollIntoView({behavior: 'instant', block: 'start'});
article.addEventListener('click', event => { const link = event.target.closest?.('a[href^="#"]'); if (!link) return;
  event.preventDefault(); const id = link.getAttribute('href').slice(1);
  // The first element with the id in the page is the link's target only when it is inside the document itself.
  const target = id && document.getElementById(id);
  if (target && article.contains(target)) jump(target);
});
let statusVersion = 0, activeAction = false;
const action = () => {
  const version = ++statusVersion;
  activeAction = true;
  return (text, done = true) => {
    if (version !== statusVersion) return;
    if (done) { activeAction = false; ++statusVersion; }
    say(text);
  };
};
at('copy').addEventListener('click', async () => {
  const report = action();
  try {
    await copyText(box.value);
    report('コピーしました。');
  } catch {
    report('コピーできませんでした。原稿を保存するか、原文から選択してください。');
  }
});
let room, booting, asked = 0, later;
const python = async (progress, name, ...args) => {                       // 🐍 this tool's own module, in MAKIMONO's Pyodide room
  room ??= pythonRoom({runtime: cfg.pyodide, sources: new URL(cfg.sources, location.href).href, module: 'makimono_pyodide'});
  if (!room.ready) { progress('⏳ 🐍'); await (booting ??= room.boot().finally(() => { booting = null; })); }
  return JSON.parse(await room.call('invoke_json', ['rich_markdown', name, JSON.stringify({args})]));
};
// ✍️ What is typed is shown in a frame that runs nothing (sandbox, no scripts): typed or opened HTML can only be looked at.
// The frame wears the screen's own sheets and theme, and is as tall as what it shows.
let framing;
const framed = () => framing ??= (async () => {
  if (frame.contentDocument?.location.href !== 'about:srcdoc' || frame.contentDocument.readyState !== 'complete')
    await new Promise(done => frame.addEventListener('load', done, {once: true}));
  const page = frame.contentDocument;
  // Never put user markup into the initial about:blank or an unprotected frame.
  if (page?.location.href !== 'about:srcdoc' ||
      !page.head.querySelector('meta[http-equiv="Content-Security-Policy"]'))
    throw new Error('Preview document has no enforced policy');
  const bare = page.createElement('style'), live = page.createElement('article');
  bare.textContent = 'html,body{margin:0!important;padding:0!important;height:auto!important;min-height:0!important;'
    + 'overflow:hidden!important}body{display:flow-root!important}';
  live.id = article.id; page.head.append(bare); page.body.append(live);
  for (const sheet of document.querySelectorAll('link[rel~="stylesheet"],style')) bare.before(page.importNode(sheet, true));
  page.addEventListener('click', event => { const link = event.target.closest?.('a[href]'); if (!link) return;
    event.preventDefault(); const href = link.getAttribute('href');
    if (href.startsWith('#')) { const id = href.slice(1), target = id && page.getElementById(id);
      if (target && page.body.firstElementChild.contains(target)) jump(target); }   // within this document only
    else if (/^https?:/.test(link.href)) window.open(link.href, '_blank', 'noopener'); });
  new ResizeObserver(() => { frame.style.height = Math.ceil(page.body.getBoundingClientRect().height) + 'px'; }).observe(page.body);
  article.hidden = true; frame.hidden = false;
  return page;
})();
// Only complete fences delegated by Markdown carry this marker. The template is
// inert; no visitor HTML or generated renderer output is attached to the host.
const enhance = async drawn => {
  const template = document.createElement('template');
  template.innerHTML = drawn;
  for (const pre of template.content.querySelectorAll('pre[data-rich-markdown-language]')) {
    const language = pre.dataset.richMarkdownLanguage, code = pre.firstElementChild;
    if (!cfg.languages.includes(language) || code?.localName !== 'code') continue;
    const source = code.textContent.replace(/\n+$/, '');
    if (source.length > 65536) continue; // leave very large interactive fences as text
    try {
      const module = language === 'latex' ? 'temml-bridge.mjs' : 'shiki.mjs';
      const renderer = await import(new URL('rich-markdown/' + module, location.href).href);
      const output = language === 'latex' ? renderer.mathml(source) : renderer.codeToHtml(source, {lang: language});
      const fragment = document.createElement('template');
      fragment.innerHTML = output;
      pre.replaceWith(fragment.content);
    } catch { /* malformed or unavailable renderer: retain escaped code */ }
  }
  return template.innerHTML;
};
const show = async report => {
  const turn = ++asked;
  try {
    const drawn = await python(report, 'preview', box.value, cfg.languages);
    if (turn !== asked) return;
    const content = await enhance(drawn);
    if (turn !== asked) return;                                 // a newer text is on its way
    const page = await framed();
    if (turn !== asked) return;
    for (const [from, to] of [[document.documentElement, page.documentElement], [document.body, page.body]])
      for (const {name, value} of from.attributes) to.setAttribute(name, value);
    // Parse final markup in the CSP-protected document, not by adopting live nodes.
    page.body.firstElementChild.innerHTML = content;
    return true;
  } catch (error) {
    if (turn === asked) throw error;
  }
};
box.addEventListener('input', () => {
  ++asked; // invalidate an in-flight preview before the next debounce fires
  clearTimeout(later);
  // A queued preview may finish after a file or clipboard action. Only the current owner may report status.
  const version = statusVersion;
  const report = text => { if (!activeAction && version === statusVersion) say(text); };
  later = setTimeout(async () => {
    try { if (await show(report)) report(''); }
    catch (error) { report(failure(error)); }
  }, 400);
});
for (const input of document.querySelectorAll('#rich-markdown-panel input[type=file][data-chrome-io]'))
input.addEventListener('change', async event => {          // 📂 all declared groups use the same converters
  const file = event.target.files[0]; event.target.value = '';
  if (!file) return;
  const report = action(), progress = text => report(text, false);
  try {
    if (file.size > 16 * 2 ** 20) throw new Error('16 MiB');
    const word = /\.docx$/i.test(file.name);
    const markdown = word
      ? await python(progress, 'opened', await new Promise((done, lost) => { const reader = new FileReader();
          reader.onload = () => done(reader.result.split(',')[1]); reader.onerror = () => lost(reader.error); reader.readAsDataURL(file); }))
      : await python(progress, 'opened_text', file.name, new TextDecoder('utf-8', {fatal: true}).decode(await file.arrayBuffer()));
    clearTimeout(later);
    box.value = markdown;
    await show(progress);
    report('📂 ' + file.name);
  } catch (error) { report(failure(error)); }
});
at('html-convert').addEventListener('click', async () => {
  const report = action(), progress = text => report(text, false);
  const source = at('html-source').value, version = asked, original = box.value;
  try {
    const markdown = await python(progress, 'opened_text', 'document.html', source);
    if (asked !== version || box.value !== original) { report('原稿が変更されたため変換結果を適用しませんでした。'); return; }
    clearTimeout(later);
    box.value = markdown;
    await show(progress);
    report('HTML → Markdown');
  } catch (error) { report(failure(error)); }
});
document.addEventListener('ui-chrome-action', async event => {  // 💾 the header's rows of this view
  const {key, saved} = event.detail || {};
  if (!cfg.saves.includes(key) || !event.target.contains?.(box)) return;
  const report = action();
  try {
    const made = await python(text => report(text, false), 'saved', key, box.value, saved), link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([Uint8Array.from(atob(made.base64), c => c.charCodeAt(0))], {type: made.type}));
    link.download = made.name; link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 1000); report('💾 ' + made.name);
  } catch (error) { report(failure(error)); }
});
"""


def _module(name, path):
    """A module by its file: nothing is installed, and nothing is looked up by name."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def _drawn():
    """🎨 What the build drew, by what was typed (``language\\nbody`` → HTML): beside this file in the room."""
    return json.loads(Path(__file__).with_name("rich_markdown_drawn.json").read_text(encoding="utf-8"))


# 📑 Ids that stand before the document on the published page, so an element with one of them comes before any heading in
# document order and ``getElementById`` would find it first: the header (``tools-chrome``), the 💬 chat sheet, 🏠, the view's
# section (``rich-markdown``), the panel and its inputs. The article itself (``rich-markdown-document``) is one of them, and the
# live frame's wrapper takes the same id (``live.id = article.id``), before the document it holds. Ids after the document
# (the frame, the HTML conversion, the configs) come later, so a heading with such an id is found first.
# A click on a link whose first element with that id is outside the document does nothing (SCRIPT), on the page and in the frame.
AROUND = frozenset({
    "tools-chrome", "tools-chat-sheet", "tools-chat-sheet-title", "tools-chat", "tools-chat-log", "tools-chat-input", "home",
    "rich-markdown", "rich-markdown-panel", "rich-markdown-workspace", "rich-markdown-source", "rich-markdown-file",
    "rich-markdown-file-data", "rich-markdown-file-code", "rich-markdown-copy", "rich-markdown-preview", "rich-markdown-status",
    "rich-markdown-document",
})


_HEADING = re.compile(r'<h([1-6])(?: id="([^"]*)")?>(.*?)</h\1>', re.S)


class _Markup(HTMLParser):
    """Reads a piece of HTML the way a browser does (entities decoded, any quoting): the words, and every id an element carries."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.ids = [], []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        self.ids.extend(value for name, value in attrs if name == "id" and value is not None)

    handle_startendtag = handle_starttag


def _read(markup):
    reader = _Markup()
    reader.feed(markup)
    reader.close()
    return reader


def _words(inner):
    """The words of a piece of HTML, as a table-of-contents label (no tag, so no link inside a link)."""
    return " ".join("".join(_read(inner).parts).split())


def _contents(entries):
    """📑 ``(level, id, label)`` entries as one closed ``<details>``: nested lists by heading level, every link a ``#id``."""
    out, levels = [], []                  # the level of the item now open in each list, outermost first
    for level, ident, label in entries:
        if not levels or level > levels[-1]:
            out.append("<ul>")
            levels.append(level)
        else:                             # as the Markdown library's own table of contents: a skipped level shares its list
            while len(levels) > 1 and levels[-2] >= level:
                out.append("</li></ul>")
                levels.pop()
            out.append("</li>")
            levels[-1] = level
        out.append(f'<li><a href="#{html.escape(ident)}">{html.escape(label)}</a>')
    out.extend("</li></ul>" for _ in levels)
    return ('<details class="rich-markdown-contents"><summary>📑 目次</summary><nav aria-label="目次">'
            + "".join(out) + "</nav></details>")


def with_contents(text, shown):
    """📑 ``shown`` (``text`` drawn as the page shows it, raw HTML on) with a static 目次 above it and an ``id`` on each heading it lists.

    The ids are the Markdown library's own: ``markdown_to_html(heading_ids=True)``. That mode refuses raw HTML (``ValueError``)
    and the page's document needs raw HTML, so the two are never combined: ``text`` is drawn once more without raw HTML, only
    for its headings, and each heading of ``shown`` takes the id of the same heading there. The two must agree heading for
    heading (level and content), else ``shown`` comes back as it is with no 目次: a heading is never given an id it does not own.
    A heading with no letter or number (``# !!!``, ``# 😀``) has an empty slug, or a ``-1`` counted from it: it is left out of
    the list and gets no id. Nor is an id listed that something in ``shown`` already carries (read by ``html.parser``, so ``id='foo'``, ``id=foo``,
    ``id = "foo"`` and ``id="fo&#111;"`` all count), or that stands around the document (``AROUND``)."""
    import markdown as md

    shown_headings = list(_HEADING.finditer(shown))
    anchors = _HEADING.findall(md.markdown_to_html(text, heading_ids=True))
    if [(found[1], found[3]) for found in shown_headings] != [(level, inner) for level, _, inner in anchors]:
        return shown
    taken = set(_read(shown).ids) | AROUND
    out, entries, last = [], [], 0
    for found, (level, ident, inner) in zip(shown_headings, anchors):
        out.append(shown[last:found.start()])
        last = found.end()
        label = _words(inner)
        if ident and md.slugify(label) and ident not in taken:
            entries.append((int(level), ident, label))
            out.append(f'<h{level} id="{html.escape(ident)}">{inner}</h{level}>')
        else:
            out.append(found.group())
    out.append(shown[last:])
    return _contents(entries) + "".join(out) if entries else shown


def preview(text, languages=()):
    """✍️ In the room: the Markdown as HTML. A fence the build drew (🎨 Shiki's colors, 🧮 Temml's math, a figure) is shown as
    it drew it while that fence is as it was; another is drawn by what the room has (ascii_artist, DRAgoWing, PySaiyanWeBoo's
    MathML check), and one nobody here draws, or that its owner refuses, stays a code block. The page shows the result in a
    frame that runs no script. The host may enhance marked, complete fences using its optional ESMs."""
    import ascii_artist as aa
    import dragowing
    import markdown as md
    from pswlib.mathml import mathml_fence_html

    drawn, live = _drawn(), {"ascii-figure": aa.figure_fence_html, "dragowing-figure": dragowing.figure_fence_html, "mathml": mathml_fence_html}
    deferred = set(languages)

    def owner(language):
        def draw(body):
            key = f"{language}\n{body}"
            if key in drawn:
                return drawn[key]
            if language in deferred:
                fallback = md.markdown_to_html(md.code_block(body, language))
                return fallback.replace("<pre>", f'<pre data-rich-markdown-language="{html.escape(language)}">', 1)
            try:
                return live[language](body)
            except Exception:  # half typed or refused: retain the source, not an executable fragment
                return md.markdown_to_html(md.code_block(body, language))
        return draw
    return with_contents(text, md.markdown_to_html(text, raw_html=True, fence_renderers={
        language: owner(language) for language in {key.partition("\n")[0] for key in drawn} | set(live) | deferred
    }))


def opened_text(name, text):
    """Convert supported UTF-8 files with the pinned Markdown provider; source code stays source."""
    import markdown as md

    kind = TEXT_FORMATS.get(Path(name).suffix.lower())
    if kind is None:
        raise ValueError("未対応の拡張子")
    limit = 2 if kind == "html" else 16
    if len(text.encode("utf-8")) > limit * 2 ** 20:
        raise ValueError(f"{limit} MiB")
    if kind == "markdown":
        return text
    if kind == "html":
        return md.html_to_markdown(text)
    if kind == "csv":
        return md.csv_to_markdown_table(text)
    return md.code_block(text, kind)


def saved(kind, text, when):
    """Save the original, first table/JSON fence, or Office blocks through their existing owners."""
    import markdown as md

    blocks = md.markdown_to_blocks(text)
    first = blocks[0] if blocks else {}
    named = first.get("kind") == "heading" and first["level"] == 1 and len(first["text"]) <= 200 and all(set(run) == {"text"} for run in first["runs"])
    title = first["text"].strip() if named else ""
    if kind in ("markdown", "txt", "csv", "json"):
        suffix, mime = {
            "markdown": ("md", "text/markdown"),
            "txt": ("txt", "text/plain"),
            "csv": ("csv", "text/csv"),
            "json": ("json", "application/json"),
        }[kind]
        if kind == "csv":
            text = md.markdown_table_to_csv(text)
            if not text:
                raise ValueError("CSVにする表がありません")
        elif kind == "json":
            text = json.dumps(md.markdown_to_json(text), ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        return {"name": f"{title or '文書'}.{suffix}", "type": mime + ";charset=utf-8",
                "base64": base64.b64encode(text.encode("utf-8")).decode("ascii")}
    from ironlib import page_ooxml

    made = page_ooxml.page_file(kind, blocks[1:] if title else blocks, title if title or kind == "docx" else "文書", when)
    return made if title else {**made, "name": f"文書.{kind}"}


def opened(data):
    """📂 A Word file (its bytes as base64) as Markdown: Ironmate reads it into blocks (``page_ooxml.file_blocks``), the Markdown
    library writes them. Its title line is the first heading, as ``saved`` wrote it."""
    import markdown as md
    from ironlib import page_ooxml

    read = page_ooxml.file_blocks("docx", data)
    return md.blocks_to_markdown([*([{"kind": "heading", "level": 1, "text": read["title"]}] if read["title"] else []), *read["blocks"]])


def _temml_bridge(temml):
    """The same MAKIMONO entry is called by Node and imported by the editor."""
    entry = _module("rich_markdown_entry", ROOT / "vendor/browser_entry.py")
    bridge = temml.with_name("temml-bridge.mjs")
    source = entry.entry_module({"./temml.mjs": {"default": "temml"}}, (
        "export const mathml = tex => '<div class=\"ui-math-scroll\" tabindex=\"0\" role=\"group\" aria-label=\"数式\" "
        "style=\"min-width:0;max-width:100%;overflow-x:auto\"><div style=\"min-width:max-content\">' + "
        "temml.renderToString(tex.trim(), {displayMode: true, throwOnError: true, trust: false}) + '</div></div>';"
    ))
    if not bridge.is_file() or bridge.read_text(encoding="utf-8") != source:
        bridge.write_text(source, encoding="utf-8")
    return bridge


def summoned():
    """🎨🧮 Fences this build can also draw: code colored by Shiki and TeX written as MathML by Temml.

    Both run at build time through MAKIMONO (Python → Node); only a newly edited fence needs its browser module.
    They need MAKIMONO's checkout (.test-deps/makimono) and the two modules its builder puts in <checkout>/modules
    (``pipelines/pages-browser-modules.toml``; Pages builds them). Without them, these fences stay code blocks.
    """
    lab = ROOT / ".test-deps/makimono"
    shiki, temml, receipt = (lab / "modules" / name for name in ("shiki.mjs", "temml.mjs", "shiki.build.json"))
    package = lab / "makimonolib"
    if not all(path.is_file() for path in (shiki, temml, receipt, package / "esm.py")):
        return {}
    @functools.cache
    def node():
        if "makimonolib" not in sys.modules:
            spec = importlib.util.spec_from_file_location(
                "makimonolib", package / "__init__.py", submodule_search_locations=[str(package)]
            )
            sys.modules["makimonolib"] = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(sys.modules["makimonolib"])
        return importlib.import_module("makimonolib.esm").call_node

    @functools.cache
    def math_bridge():
        return _temml_bridge(temml)

    def tex(body):
        return node()(math_bridge(), "mathml", [body])

    def code(language):
        return lambda body: node()(shiki, "codeToHtml", [body.rstrip("\n"), {"lang": language}])

    languages = json.loads(receipt.read_text(encoding="utf-8"))["languages"]
    return {"latex": tex, **{language: code(language) for language in languages}}


def render_fragment(source: str, *, build_time: dict | None = None, raw_html: bool = False,
                    drawn: dict | None = None) -> str:
    """Render Markdown with the existing fence owners, optionally recording output for the live editor."""
    import ascii_artist as aa
    import markdown as md
    from pswlib import render_market as market

    @functools.cache
    def drawing():
        return _module("rich_markdown_dragowing", ROOT / "vendor/dragowing/dragowing.py")

    provider = SimpleNamespace(figure_fence_html=lambda body: drawing().figure_fence_html(body))
    extras = summoned() if build_time is None else build_time
    renderers = market.fence_renderers(ascii_artist=aa, dragowing=provider) | extras
    if drawn is not None:
        def record(language, render):
            def draw(body):
                key = f"{language}\n{body}"
                if key not in drawn:
                    drawn[key] = render(body)
                return drawn[key]
            return draw

        renderers = {language: record(language, render) for language, render in renderers.items()}
    return md.markdown_to_html(source, raw_html=raw_html, fence_renderers=renderers)


def fragment_css(fragment: str, ui) -> str:
    """Style the supported components in a generated Markdown fragment."""
    import ascii_artist as aa

    css = ui.page_fragment_css(fragment)
    if "ui-flow" in fragment:
        css += aa.flow_fragment_css()
    if "dragowing-figure" in fragment:
        css += (
            ":is(.document-markdown,#rich-markdown-document) .dragowing-figure{max-width:100%;margin:16px 0;overflow-x:auto;"
            "border:1px solid var(--ui-border);border-radius:8px}"
            ":is(.document-markdown,#rich-markdown-document) .dragowing-figure img{display:block;max-width:none!important}"
        )
    return css


def panel(ui):
    """A #view of the one screen: the document as the build draws it, its Markdown to type, and what the room loads."""
    from importlib.resources import files

    import ascii_artist as aa
    import markdown as md

    figures = ROOT / "vendor/dragowing/dragowing.py"
    source = (ROOT / SOURCE).read_text(encoding="utf-8")
    build_time = summoned()
    drawn = {}
    fragment = with_contents(source, render_fragment(source, build_time=build_time, raw_html=True, drawn=drawn))
    providers = md.markdown_to_html(
        '<details markdown="1">\n<summary>この文書を描く部品</summary>\n\n'
        + md.bullet_list(
            md.make_link(name, f"https://github.com/myon-bioinformatics/{name}") + "：" + responsibility
            for name, responsibility in (
                ("markdown", "本文・表・見出し・補足の構成、Word などへ渡すブロック"),
                ("ascii_artist", "状態の一覧"),
                ("DRAgoWing", "関係図・余白・ラベル"),
                *((("MAKIMONO", "コードの色付け（Shiki）と TeX の数式（Temml）をビルド時・編集時に呼ぶ"),) if build_time else ()),
                ("Ironmate", "Word・PowerPoint・Excel の書き出しと Word の読み込み"),
                ("PySaiyanWeBoo", "生成済み HTML の組み込み・画面の操作"),
            )
        ) + '\n</details>\n',
        raw_html=True,
    )
    saves = {"markdown": "📝 Markdown", "docx": "📄 Word", "pptx": "📽 PowerPoint", "xlsx": "📊 Excel",
             "txt": "📃 TXT（原稿）", "csv": "🧮 CSV（最初の表）", "json": "🧾 JSON（最初のJSONコード）"}
    inputs = []
    for key, (name, formats) in INPUT_FORMATS.items():
        label = html.escape(f'{name}（{"/".join(formats)}）', quote=True)
        inputs.append(f'<input class="ui-input" type="file" id="rich-markdown-{key}" data-chrome-io="{label}" '
                      f'aria-label="{label}" accept="{",".join(formats)}">')
    config = json.dumps({"pyodide": _module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"],
                         "sources": "rich-markdown/python.json", "saves": list(saves),
                         "languages": list(build_time)}).replace("<", "\\u003c")
    body = (
        '<main id="rich-markdown-panel">'
        '<div id="rich-markdown-workspace">'
        '<details open><summary>✍️ Markdown 原稿（📂 入力・💾 出力）</summary>'
        '<textarea id="rich-markdown-source" spellcheck="false" aria-label="Markdown 原稿">' + html.escape(source) + '</textarea>'
        '<div class="rich-markdown-actions">'
        + "".join(inputs)
        + ui.button("原稿をコピー", id="rich-markdown-copy")
        + '</div></details><div id="rich-markdown-preview"><p id="rich-markdown-status" role="status" aria-live="polite"></p>'
        '<article id="rich-markdown-document">' + fragment + '</article>'
        '<iframe id="rich-markdown-live" title="プレビュー" sandbox="allow-same-origin" hidden srcdoc="'
        + html.escape(PREVIEW_DOCUMENT, quote=True) + '"></iframe>'
        '</div></div><details id="rich-markdown-conversion"><summary>HTML → Markdown</summary>'
        '<label for="rich-markdown-html-source">HTML 原文（2 MiB まで）</label>'
        '<textarea id="rich-markdown-html-source" spellcheck="false"></textarea>'
        + ui.button("Markdown に変換して原稿を置換", id="rich-markdown-html-convert")
        + '<p>一般的な見出し・段落・表・リンクを変換します。完全なHTML・CSSの再現ではありません。'
        'CSVは最初の表、JSONは最初のJSONコードを出力し、TXTは原稿をそのまま保存します。</p></details>'
        + providers + f'<script type="application/json" id="rich-markdown-config">{config}</script>'
        + ui.chrome_rows_script({"save": [{"label": label, "key": key} for key, label in saves.items()]}) + '</main>'
    )
    page = ui.render_document(title="📝 リッチMarkdown", theme="github-like", trusted_html=body,
                              css=fragment_css(fragment, ui) + CSS)
    page = ui.add_part(page, {"js": SCRIPT})
    room = {"makimono_pyodide.py": files("pswlib") / "makimono_pyodide.py", "pswlib/mathml.py": files("pswlib") / "mathml.py",
            "markdown.py": md.__file__, "ascii_artist.py": aa.__file__, "dragowing.py": figures, "rich_markdown.py": __file__,
            **{f"ironlib/{name}": ROOT / "vendor/ironlib" / name for name in (
                "page_ooxml.py", "pptx_mapping.py", "slide_shell.json", "xlsx_ooxml.py", "xlsx_spec.py", "xml_structure.py")}}
    assets = {}
    if build_time:
        modules = ROOT / ".test-deps/makimono/modules"
        _temml_bridge(modules / "temml.mjs")
        for name in ("shiki.mjs", "temml.mjs", "temml-bridge.mjs",
                     "shiki.LICENSE.txt", "temml.LICENSE.txt", "shiki.build.json", "temml.build.json"):
            assets[f"tools/rich-markdown/{name}"] = (modules / name).read_bytes()
    return {**assets, "tools/#rich-markdown": page,
            ROOM: json.dumps({name: Path(path).read_text(encoding="utf-8") for name, path in room.items()}
                             | {"rich_markdown_drawn.json": json.dumps(drawn, ensure_ascii=False)}, ensure_ascii=False)}
