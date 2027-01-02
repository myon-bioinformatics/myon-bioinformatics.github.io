"""📝 Better than Word (#better-than-word): one document typed as Markdown＋TOON, shown through the existing renderer owners, kept as a file.

📝 The Markdown is the document. ✍️ typing shows it again (``preview``, in the page's Python room); 💾 keeps it as Markdown, or
as a Word, PowerPoint or Excel file (``saved``: Ironmate writes Office XML from the Markdown library's blocks); 📂 takes a
Markdown or a Word file back (``opened``); both are the header's rows while this view shows, the same formats under the same
names in both (``INPUT_FORMATS``, ``SAVES``), 🧬 Base64 included (``opened_base64``). 🔍 shows what lies between the manuscript and
the page instead of the page (the authored layer choices, ``layer``). What Word has no words for (a figure, math, a colored fence, a footnote) stays
in the file as the Markdown that was typed, so it opens again as it was. This file is also the room's module."""
from __future__ import annotations

import base64
from contextlib import contextmanager
from contextvars import ContextVar
import functools
import hashlib
import html
import importlib.util
import json
import re
import struct
from time import perf_counter_ns
import urllib.parse
import sys
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SITE = "docs/site.md"                   # 📄 the whole site: the front page, then each page after a --- line, under its # title
SOURCE = f"{SITE}#handbook"
PRESET_MANIFEST = "docs/better-than-word-presets.toon"
DOCUMENT_LIBRARY = f"{SITE}#document-library"
ROOM = "tools/rich-markdown/python.json"     # 🐍 what the page's room loads: this file, its renderers and Ironmate's writer
TOOL = "better-than-word"
MANUSCRIPT_MIB = 16
# 📂 and 💾 list the same formats under the same names, in the same order; 💾 adds what only it writes (PowerPoint, Excel), 📂
# what only it reads (data and code, as fences). A key is the input's id after rich-markdown-.
INPUT_FORMATS = {
    "file": ("📝 Markdown", {".md": "markdown", ".markdown": "markdown"}),
    "file-docx": ("📄 Word", {".docx": "docx"}),
    "file-html": ("🌐 HTML", {".html": "html", ".htm": "html"}),
    "file-txt": ("📃 TXT", {".txt": "markdown"}),
    "file-csv": ("🧮 CSV", {".csv": "csv"}),
    "file-json": ("🧾 JSON", {".json": "json", ".jsonl": "jsonl"}),
    "file-base64": ("🧬 Base64", {".b64": "base64", ".base64": "base64"}),
    "file-data": ("🗂️ データ", {
        ".xml": "xml",
        ".yaml": "yaml", ".yml": "yaml", ".toml": "toml", ".toon": "toon",
        ".graphml": "xml", ".gexf": "xml", ".sbml": "xml", ".cellml": "xml",
        ".phyloxml": "xml", ".musicxml": "xml", ".ssml": "xml", ".kml": "xml",
        ".gpx": "xml", ".svg": "xml", ".jats": "xml", ".xhtml": "xml",
    }),
    "file-code": ("⌨️ コード・数式", {
        ".tex": "latex", ".py": "python", ".js": "javascript", ".ts": "typescript",
        ".mathml": "mathml", ".mml": "mathml",
    }),
}
TEXT_FORMATS = {suffix: kind for _, formats in INPUT_FORMATS.values()
                for suffix, kind in formats.items() if kind not in ("docx", "base64")}
SAVES = {"markdown": "📝 Markdown", "docx": "📄 Word", "paged-html": "🌐 HTML（---で改ページ）", "txt": "📃 TXT（原稿）",
         "csv": "🧮 CSV（最初の表）", "json": "🧾 JSON（最初のJSONコード）", "base64": "🧬 Base64（原稿）",
         "pptx": "📽 PowerPoint", "xlsx": "📊 Excel", "pdf-print": "📄 PDF（印刷）",
         "toon": "📜 現在の原稿TOON", "site-toon": "📜 公開版サイト全原稿TOON（編集中の内容を含まない）"}


# This belongs to the nested scriptless document, not the joined host view.
# Escape it as a srcdoc attribute so the host's metadata stripping cannot
# remove the preview policy from the script or document.
PREVIEW_DOCUMENT = (
    '<!doctype html><meta http-equiv="Content-Security-Policy" '
    'content="default-src \'none\'; img-src \'self\' data: blob:; style-src \'self\' \'unsafe-inline\'; '
    'font-src \'self\' data:; base-uri \'none\'; form-action \'none\'">'
)

FIELD_CSS = """
:is(#pdf-studio-fields,[data-pdf-value-case]) form{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,16rem),1fr));gap:.75rem;align-items:start}
:is(#pdf-studio-fields,[data-pdf-value-case]) :is(label,input){display:block;width:100%;min-width:0}
:is(#pdf-studio-fields,[data-pdf-value-case]) small{display:block;overflow-wrap:anywhere;align-self:start}
/* 📏 every field spans the same three rows (name, its URN, the box): a URN on two lines moves no box beside it, nor 入力をクリア (#808 #810) */
:is(#pdf-studio-fields,[data-pdf-value-case]) form>:is(label,button){grid-row:span 3}
:is(#pdf-studio-fields,[data-pdf-value-case]) form>label{display:grid;grid-template-rows:subgrid;row-gap:4px;align-content:start}
:is(#pdf-studio-fields,[data-pdf-value-case]) form>button{align-self:end}
"""

# Third whole-mock design: real existing disclosures and form labels become
# cards, without moving the editor, fields, iframe or any of their events.
# Only the host view receives this CSS; preview/print CSS remains unchanged.
DOCUMENT_CARD_CSS = """
:is(#rich-markdown-panel,#pdf-studio-panel)[data-ui-design=cards] :is(
  #rich-markdown-workspace>details,
  [data-studio-inspector="rich-markdown-inspector"],#rich-markdown-conversion,#rich-markdown-exchange,
  #pdf-studio-fields,[data-pdf-value-case]>details,#pdf-studio-mode,#pdf-studio-text
){border:1px solid var(--ui-border);border-radius:12px;padding:12px;min-width:0;max-width:100%;box-sizing:border-box;overflow-wrap:anywhere}
:is(#rich-markdown-panel,#pdf-studio-panel)[data-ui-design=cards] :is(
  #pdf-studio-fields,[data-pdf-value-case]
) :is(form,fieldset)>label{border:1px solid var(--ui-border);border-radius:8px;padding:12px;box-sizing:border-box;overflow-wrap:anywhere}
:is(#rich-markdown-panel,#pdf-studio-panel)[data-ui-design=cards] :is(
  #pdf-studio-fields,[data-pdf-value-case]
) form{grid-template-columns:repeat(auto-fit,minmax(min(100%,12rem),1fr))}
#rich-markdown-panel[data-ui-design=cards] [data-studio-inspector="rich-markdown-inspector"] .object-element-appearance{
  display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12rem),1fr));align-items:start
}
#rich-markdown-panel[data-ui-design=cards] [data-studio-inspector="rich-markdown-inspector"] .object-element-appearance label{
  flex-wrap:wrap;min-width:0;overflow-wrap:anywhere
}
#pdf-studio-panel[data-ui-design=cards] :is(#pdf-studio-mode,#pdf-studio-text){margin-bottom:12px}
"""

# The host keeps static figures at their native size inside their own scroll
# region. DRAgoWing still owns SVG layout, labels, margins and validation.
CSS = """
#rich-markdown-panel{min-width:0;--ui-max:72rem}
.ui-studio-lead{margin:0 0 12px}
#rich-markdown-panel *{box-sizing:border-box}
#rich-markdown-workspace{display:grid;grid-template-columns:minmax(0,1fr);gap:var(--ui-document-gap,16px);align-items:start}
#rich-markdown-workspace>*{min-width:0}
@media(min-width:901px){#rich-markdown-workspace:has(>details[open]){grid-template-columns:minmax(min(33%,20rem),1fr) minmax(0,var(--ui-document-preview,2fr))}}
#rich-markdown-document{overflow-wrap:anywhere}
#rich-markdown-html-source{display:block;width:100%;min-height:8rem;max-height:32rem;field-sizing:content;overscroll-behavior:contain;resize:vertical;font-family:var(--ui-font-mono,monospace);color:inherit;background:transparent;border:1px solid var(--ui-border);border-radius:8px;padding:12px}
#rich-markdown-document :is(h1,h2,h3,h4){text-wrap:balance}
#rich-markdown-exchange label{display:block}
#rich-markdown-exchange textarea{display:block;width:100%;min-height:5rem;resize:vertical}
#rich-markdown-document h1{font-size:clamp(1.5rem,5vw,2rem)}
#rich-markdown-document h2{margin-top:2rem}
#rich-markdown-document table{border-collapse:collapse}
#rich-markdown-document th,#rich-markdown-document td{padding:var(--ui-native-table-cell-padding,8px);text-align:left;vertical-align:top;border:1px solid var(--ui-border)}
#rich-markdown-document .rich-markdown-math-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
#rich-markdown-document .rich-markdown-math-grid>.ui-card{min-width:0;margin:0;display:grid;grid-template-rows:auto 1fr auto;gap:.75rem}
#rich-markdown-document .rich-markdown-math-grid>.ui-card>h4,#rich-markdown-document .rich-markdown-math-grid>.ui-card>p{margin:0}
#rich-markdown-document .rich-markdown-math-grid math{font-size:1.25rem;align-self:center}
#rich-markdown-document .ui-math-scroll,.tool-manuscript .ui-math-scroll{width:auto!important;max-width:100%}
@media(max-width:560px){#rich-markdown-document .rich-markdown-math-grid{grid-template-columns:minmax(0,1fr)}}
#rich-markdown-panel :is(button,summary,select,input[type=number]){min-height:48px;box-sizing:border-box}
#rich-markdown-panel input,#rich-markdown-panel select,#rich-markdown-panel textarea{accent-color:var(--ui-accent)}
#rich-markdown-source{display:block;width:100%;min-height:16rem;max-height:32rem;field-sizing:content;overscroll-behavior:contain;resize:vertical;padding:12px;font:inherit;font-family:var(--ui-font-mono,monospace);tab-size:2;color:inherit;background:transparent;border:1px solid var(--ui-border);border-radius:8px}
#rich-markdown-live{width:100%;border:0}
#rich-markdown-live:not([hidden]){display:block}
#rich-markdown-preview[data-layer]>:is(#rich-markdown-document,#rich-markdown-live,#rich-markdown-page-nav){display:none}
#rich-markdown-page-nav[hidden]{display:none}
@media print{#rich-markdown-page-nav{display:none!important}}
#rich-markdown-layer-view{white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%;max-height:48rem;overflow:auto;padding:16px;border:1px solid var(--ui-border);border-radius:8px}
#rich-markdown-layer{min-height:48px;max-width:100%}
#rich-markdown-panel summary{cursor:pointer;padding:12px 0}
#rich-markdown-document pre{overflow:auto;max-width:100%;padding:16px}
#rich-markdown-status{min-height:1.5em}
:is(#rich-markdown-status,#rich-markdown-appearance-note){overflow-wrap:anywhere}
#rich-markdown-document>.markdown-page{min-width:0;padding:1rem;border:1px solid var(--ui-border);margin-bottom:1rem}
#rich-markdown-document>.markdown-page::before{content:attr(aria-label);display:block;font-size:.85rem;font-weight:600}
"""

PREVIEW_CSS = """
.rich-studio-image{display:block;max-width:100%;height:auto;margin:0 auto 1rem}
.rich-fence-error{border-inline-start:3px solid currentColor;padding-inline-start:.75rem;overflow-wrap:anywhere}
"""

# 📏 A manuscript on a tool's page keeps RenderMarket's narrow-page contract (its render_document's ``main.ui-page``): code at
# its native width scrolls in place, and each native table has its own scroll region instead of widening the page.
MANUSCRIPT_CSS = (".manuscript-panel{min-width:0;overflow-wrap:anywhere}.manuscript-panel pre{max-width:100%;overflow-x:auto}"
                  # ✏️ beside the text, not on a line of its own under the screen's corner (#627): a flex row puts the pencil at the
                  # end of the manuscript's first line and the article beside it, so the two never lie on each other
                  ".manuscript-panel:has(>.manuscript-edit){display:flex;align-items:start;gap:8px}"
                  ".manuscript-panel:has(>.manuscript-edit)>article{flex:1;min-width:0}"
                  ".manuscript-edit{order:1;flex:none;margin:0;line-height:32px}.manuscript-edit a{text-decoration:none}"
                  # 📐 no lone "す。" or one-character heading line (#627): the browser balances headings and evens out paragraphs
                  ".manuscript-panel :is(h1,h2,h3,h4,h5,h6){text-wrap:balance}.manuscript-panel :is(p,li,figcaption){text-wrap:pretty}"
                  # ↔️ figures in a row (figure_strip) keep a readable width and move sideways in their own box, never the page:
                  # the next one peeks in at the edge, and the strip shows where the keyboard is. It is the containing block of
                  # what a figure places absolutely (a card diagram's lines), so that is clipped and scrolled with it too
                  ".manuscript-panel .ui-shelf-row{position:relative}"
                  ".manuscript-panel .ui-shelf-row>li{display:block;justify-items:normal;width:min(100% - 32px,720px);min-width:0}"
                  ".manuscript-panel .ui-shelf-row>li>figure{margin-block:0}"
                  ".manuscript-panel .ui-shelf-row:focus-visible{outline:2px solid var(--ui-accent);outline-offset:2px}"
                  # 📐 the prose above and below an app lines up with the app's own main.ui-page (#620: it met the screen's edge)
                  ".tool-manuscript{box-sizing:border-box;max-width:var(--ui-max);margin-inline:auto;padding-inline:var(--ui-space)}"
                  "@media(max-width:600px){.tool-manuscript{padding-inline:.75rem}}"
                  "main .tool-manuscript{max-width:none;margin-inline:0;padding-inline:0}")   # 🏷️ under the title: already in the app's column

# A long, plain app introduction has one source paragraph, not a second summary manuscript.
# Keep the currently spoken block visible during a collapse, and print the full paragraph.
INTRO_TOPICS_CSS = """
.app-intro-topics>p{margin-block:.5rem}
.app-intro-topics>details{display:none;margin:0;font-size:.9em}
.app-intro-topics>details>summary{cursor:pointer;inline-size:fit-content}
.app-intro-topics>details:not([open]) .app-intro-less,.app-intro-topics>details[open] .app-intro-more,.app-intro-topics .app-intro-wait{display:none}
@supports selector(:has(*)){@media screen{
.app-intro-topics>details{display:block}
.app-intro-topics:not(:has(>details[open]))>p:not([data-ui-reading])>.app-intro-sentence:not([data-intro-topic]):not([data-intro-caveat]):not([data-ui-reading]){display:none}
.app-intro-topics:not(:has(>details[open]))>p:not([data-ui-reading])>.app-intro-sentence:is([data-intro-topic],[data-intro-caveat],[data-ui-reading]){display:block;margin-block:.22em}
.app-intro-topics:not(:has(>details[open]))>p:not([data-ui-reading])>.app-intro-sentence[data-intro-topic]::before{content:attr(data-intro-topic) "　";font-weight:600}
.app-intro-topics:not(:has(>details[open]))>p:not([data-ui-reading])>.app-intro-sentence[data-intro-caveat]{margin-block-start:0;padding-inline-start:.5em}
.app-intro-topics:has(>p[data-ui-reading])>details:not([open]) .app-intro-more{display:none}
.app-intro-topics:has(>p[data-ui-reading])>details:not([open]) .app-intro-wait{display:inline}
}}
@media print{.app-intro-topics>details{display:none}}
"""

# Shared styles remain with their drawing providers; this is only page layout.
PAGED_CSS = """
@page{size:A4;margin:14mm}
html{font-family:Meiryo,メイリオ,sans-serif;line-height:1.5}
body{margin:0;padding:1rem}
.markdown-page{max-width:68rem;margin:auto;min-height:1px;min-width:0;overflow-wrap:anywhere}
.markdown-page + .markdown-page{border-top:1px solid #9ca3af;margin-top:1.5rem;padding-top:1rem}
.markdown-page pre,.markdown-page [class$="-scroll"]{max-width:100%;overflow:auto}
.markdown-page table{width:100%;border-collapse:collapse;table-layout:fixed}
.markdown-page th,.markdown-page td{border:1px solid #9ca3af;padding:4px;vertical-align:top;overflow-wrap:anywhere}
.markdown-page [data-document-field]{white-space:pre-wrap;height:1.5em}
@media print{
  body{padding:0}
  .markdown-page + .markdown-page{break-before:page;border:0;margin-top:0;padding-top:0}
}
"""


# Alerts and footnotes are drawn by markdown; its stylesheet is added only when the drawn HTML has them, so a document without
# them keeps the same CSS byte for byte. The light colors of the stylesheet follow the page's own colors here.
ALERT_MARK, FOOTNOTE_MARK = 'class="markdown-alert', 'class="footnotes"'
SPAN_MARK, HIGHLIGHT_MARK = ' class="md-', '<mark>'  # 🖍️ spans, units, and ==text== share Markdown's stylesheet
FIGURE_MARK = "<figure><im"  # a figure that opens with its image: the image_figures / captions markup
ALERT_THEME_CSS = (
    ".markdown-alert[data-alert-flavor]{background:color-mix(in srgb,currentColor 6%,transparent);min-width:0;overflow-wrap:anywhere}"
)
FOOTNOTE_THEME_CSS = ".footnotes{border-top-color:var(--ui-border,#d0d7de);overflow-wrap:anywhere}"

# A captioned image keeps to the page width (the image's own size would push a 320px screen sideways) and its caption wraps.
FIGURE_THEME_CSS = "figure:has(>figcaption)>img{display:block;max-width:100%;height:auto}figure>figcaption{overflow-wrap:anywhere}"

def is_unit(text):
    """📐 Whether a written text is a unit (``mL/kg``, ``m²``, ``回/min``): Aoi's vocabulary, asked by Markdown for sentences and by
    Ironmate for formulas, so a manuscript writes ``5 kg`` or ``5*"kg"`` and the unit stands out by itself."""
    return _equation_unitcalc().is_unit(text)


def unit_si(unit, number, kind=None):
    """🧭 What a unit, with the number written before it, is in SI base units (``60 km/h`` → ``≈ 16.667 m·s⁻¹``): Aoi's conversion,
    asked by Markdown, which writes it small after the unit. ``None`` where there is nothing to add (``kg``, ``回/min``), and for a
    spelling with several meanings (``pt``, ``M``, ``a``, ``C``, ``F``) until the writer says the quantity: ``[12 pt]{単位=長さ}``
    reaches here as ``kind`` (a field or quantity name, or the SI base units it is made of)."""
    return _equation_unitcalc().si_base(unit, number, kind)


def notation_options(si=True, words=None):
    """The Markdown provider's opt-in notations (all off in the provider): the one set every place that renders Markdown passes, so the
    build, the editor and the paged HTML draw the same document. What a sentence reads (``[文]{赤}``, ``==印==``, ruby, ``$…$``, units) is
    RenderMarket's own set, which the page blocks and the terminal share. ``si``: a unit is followed by what it is in SI base units
    (on unless a caller turns it off). ``words``: the document's own readings (:func:`readings`), which its figures keep."""
    from pswlib import render_market as market

    return {"table_alignment": True, "abbreviations": True, "image_figures": True, "captions": True,
            **market.prose_options(is_unit, unit_si=unit_si if si else None), **({"ruby": words} if words else {})}


def readings(text):
    """🈁 The words a manuscript registers with their readings (its ``readings[n]{text,reading}:`` TOON tables): Markdown draws them as
    ruby wherever they stand, and MAKIMONO's voice reads the same table aloud."""
    import markdown as md

    return md.markdown_readings(text, _toon_codec())


def _readings_table(rows):
    """🈁 The table itself shows nothing: it is checked, and its words carry it."""
    readings(toon_fence("readings", rows))
    return ""


# 🧭 The switch "si" under the header's 🔘 button (the site's, kept by PySaiyanWeBoo's chrome and said on <html>): off hides what unit_si wrote after a unit
UNIT_SI_SWITCH_CSS = ':root[data-ui-off~="si"] .md-unit-si{display:none}'


def notation_css(fragment, markdown, typed=False):
    """The alert, footnote, bracketed-span, highlight and captioned-figure styles for the HTML a document drew: empty when it has none.
    ``typed``: the editing page, where a badge, a tone or a captioned figure can be typed into any document (the room draws it
    after the build, so nothing the build drew says whether it will come), always carries the span and figure styles."""
    css = ""
    if ALERT_MARK in fragment:
        css += markdown.alert_stylesheet() + ALERT_THEME_CSS
    if 'class="markdown-cards' in fragment:   # ▦ :::cards — a row of cards to swap sideways
        css += markdown.cards_stylesheet()
    if FOOTNOTE_MARK in fragment:
        css += markdown.footnote_stylesheet() + FOOTNOTE_THEME_CSS
    if typed or SPAN_MARK in fragment or HIGHLIGHT_MARK in fragment:
        css += markdown.span_stylesheet()
    if typed or 'class="md-unit-si"' in fragment:
        css += UNIT_SI_SWITCH_CSS
    if typed or FIGURE_MARK in fragment:
        css += FIGURE_THEME_CSS
    if typed or 'class="reviewed-equation"' in fragment:
        css += EQUATION_CSS
    return css


PDF_FIELD_JS = r"""
// The authored template has exactly one data-document-field per variable.
const fillDocumentFields = (library, fieldForm, fieldsPanel, required = true) => {
  const template = document.createElement('template');
  template.innerHTML = library.paged;
  const values = new FormData(fieldForm);
  for (const field of library.fields) {
    const input = fieldForm.elements.namedItem(field.name), value = values.get(field.name);
    if (typeof value !== 'string' || value.length > 100 || (required && field.required && !value.trim())) {
      fieldsPanel.open = true;
      input.focus();
      throw new Error('入力を確認してください: ' + field.label);
    }
    const cells = template.content.querySelectorAll('[data-document-field="' + field.name + '"]');
    if (cells.length !== 1 || input.dataset.ontology !== field.ontology) throw new Error('文書の変数が一致しません');
    cells[0].textContent = value;  // literal text, never Markdown or HTML
  }
  return template.innerHTML;
};
"""

PAGED_SAVE_JS = r"""
import { downloadText } from './vendor/pswb/js/records.js';
let closePrint;
const printDocument = async bytes => {
  closePrint?.();
  const target = document.createElement('iframe');
  let closed = false, timer, stop;
  const canceled = new Promise(resolve => stop = resolve);
  const cleanup = () => {
    if (closed) return;
    closed = true;
    clearTimeout(timer);
    if (closePrint === cleanup) closePrint = undefined;
    target.remove();
    stop();
  };
  closePrint = cleanup;
  try {
    target.title = 'PDF 印刷';
    target.setAttribute('sandbox', 'allow-same-origin allow-modals');
    target.style.cssText = 'position:fixed;left:0;bottom:0;width:1px;height:1px;opacity:0;pointer-events:none;border:0';
    const ready = new Promise(resolve => target.addEventListener('load', resolve, {once:true}));
    target.srcdoc = bytes;
    document.body.append(target);
    await Promise.race([ready, canceled]);
    if (closed) return;
    const doc = target.contentDocument, win = target.contentWindow;
    await Promise.race([doc.fonts.ready, canceled]);
    if (closed) return;
    // A broken or CSP-blocked image is not a failure of the other printed pages.
    await Promise.race([Promise.allSettled([...doc.images].map(image => Promise.resolve().then(() => image.decode()))), canceled]);
    if (closed) return;
    win.addEventListener('afterprint', cleanup, {once:true});
    win.focus();
    win.print();
    // Some browsers do not emit afterprint on cancel. Do not remove an active print preview.
    const reclaim = () => {
      if (target.isConnected && win.matchMedia('print').matches) timer = setTimeout(reclaim, 60000);
      else cleanup();
    };
    if (!closed) timer = setTimeout(reclaim, 60000);
  } catch (error) {
    cleanup();
    throw error;
  }
};
const pagedDocument = (pages, css) => {
  const lang = document.querySelector('[data-ui-chrome]')?.lang === 'ja' ? 'ja' : 'en';
  const csp = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'";
  return '\x3c!doctype html>\x3chtml lang="' + lang + '">\x3chead>\x3cmeta charset="utf-8">' +
    '\x3cmeta http-equiv="Content-Security-Policy" content="' + csp + '">' +
    '\x3cmeta name="viewport" content="width=device-width, initial-scale=1">' +
    '\x3ctitle>Markdown\x3c/title>\x3cstyle>' + css + '\x3c/style>\x3c/head>\x3cbody>' + pages + '\x3c/body>\x3c/html>';
};
"""

SCRIPT = r"""
import { pythonRoom } from './vendor/pswb/js/async-task.js';
import { bindArtifactTabs } from "./vendor/pswb/js/artifact-tabs.js";
import { pagerSet } from "./vendor/pswb/js/pager.js";
import { bindOperationBar } from "./vendor/pswb/js/ui.js";
const at = name => document.getElementById('rich-markdown-' + name), cfg = JSON.parse(at('config').textContent);
// This view can be parked while its asynchronous preview finishes. Keep the actual status node, not a document lookup.
const box = at('source'), article = at('document'), frame = at('live'), status = at('status');
const say = text => { status.textContent = text; };
const failure = error => '⚠️ ' + String(error?.message ?? error).trim().split('\n').pop();
// The native renderer owns each completed page and its ID. The rail and pager only navigate
// those sections; neither the manuscript, full preview nor print/save uses a second page model.
const pageNav=at('page-nav'), pagePager=at('page-pager');
let paged=false, pagePending=false, pageDoc=null, pageItems=[], pageSelected=null, pageAdding=false, nextPage=null;
const sectionFor=id=>pageDoc?.body.firstElementChild?.querySelector(':scope > section.markdown-page#'+CSS.escape(id));
const currentPages=()=>paged&&!pagePending&&frame.isConnected&&frame.contentDocument===pageDoc&&pageItems.length;
const syncDocumentPages=()=>{
  pageNav.hidden=!currentPages();
  if(pageNav.hidden)pageBar(false);
  pageTabs.render();
  pagerSet(pagePager,Math.max(0,pageItems.findIndex(item=>item.id===pageSelected)),Math.max(1,pageItems.length));
};
const selectDocumentPage=id=>{
  if(!currentPages()||!pageItems.some(item=>item.id===id))return;
  const section=sectionFor(id);if(section)jump(section);
};
const addDocumentPage=async()=>{
  if(!currentPages()||pageAdding||fullSiteDraft)return;
  const version=manuscriptVersion, turn=asked, doc=pageDoc, source=box.value, count=pageItems.length;
  const report=action(), progress=text=>report(text,false);
  pageAdding=true;pageTabs.render();
  try {
    const suffix=await python(progress,'append_document_page',source);
    if(version!==manuscriptVersion||turn!==asked||doc!==pageDoc||box.value!==source||!currentPages()||fullSiteDraft||!box.isConnected||
        box.closest('[hidden],[inert],[aria-hidden=true]')){
      report('原稿または表示が変更されたため頁を追加しませんでした。');return;
    }
    // Insert into the same native text editor, so its ordinary Undo/Redo owns
    // the new separator and heading as a single edit, not a parallel history.
    const editor=box.closest('details'), wasOpen=editor?.open;
    if(editor)editor.open=true;
    box.focus();box.setSelectionRange(source.length,source.length);
    document.execCommand('insertText',false,suffix);
    if(box.value!==source+suffix){
      if(box.value!==source)document.execCommand('undo');
      if(editor&&!wasOpen&&box.value===source)editor.open=false;
      throw Error('このブラウザでは頁を自動追加できません。原稿に --- と見出しを追加してください。');
    }
    nextPage={version:manuscriptVersion,id:'page-'+(count+1)};
    const titleStart=box.value.lastIndexOf('# 新しい頁')+2;
    box.setSelectionRange(titleStart,titleStart+'新しい頁'.length);
    report('');
  }catch(error){report(failure(error))}
  finally{pageAdding=false;pageTabs.render()}
};
const pageTabs=bindArtifactTabs(pageNav.querySelector('[data-ui-artifact-tabs]'),{
  read:()=>({items:pageItems,selected:pageSelected,blocked:pagePending||pageAdding,canAdd:!!currentPages()&&!fullSiteDraft}),
  select:selectDocumentPage,add:addDocumentPage
});
const pageBar=bindOperationBar(pagePager.closest('[data-ui-operation-bar]'));
pagePager.addEventListener('ui-pager',event=>{
  if(event.target===pagePager&&pageItems[event.detail.index])selectDocumentPage(pageItems[event.detail.index].id);
});
const commitDocumentPages=page=>{
  pageDoc=page;pagePending=false;
  const sections=paged?[...page.body.firstElementChild.querySelectorAll(':scope > section.markdown-page[id]')]:[];
  pageItems=sections.every((section,index)=>section.id==='page-'+(index+1))?sections.map((section,index)=>{
    const heading=section.querySelector('h1,h2,h3')?.textContent.trim();
    return {id:section.id,label:(index+1)+'頁'+(heading?' '+heading:'')};
  }):[];
  if(nextPage?.version===manuscriptVersion&&pageItems.some(item=>item.id===nextPage.id))pageSelected=nextPage.id;
  nextPage=null;
  if(!pageItems.some(item=>item.id===pageSelected))pageSelected=pageItems[0]?.id??null;
  syncDocumentPages();
};
const pendingDocumentPages=()=>{pagePending=true;syncDocumentPages()};
const pageFromTarget=target=>{
  if(!currentPages()||target?.ownerDocument!==pageDoc)return;
  const section=target.closest('section.markdown-page[id]');
  if(section&&section.parentElement===pageDoc.body.firstElementChild&&pageItems.some(item=>item.id===section.id)){
    pageSelected=section.id;syncDocumentPages();
  }
};
// Explicit navigation owns the selected tab. The enclosing page also scrolls for editing
// and browser layout changes; those are not requests to select a different completed page.
// 🔗 A link to a heading of the document scrolls to it where it stands (no smooth scrolling); the page's own address stays.
// A heading in a closed fold (📗 a section of the handbook) opens it first: native <details> of one name close the last one.
const jump = target => {
  for (let fold = target?.closest('details:not([open])'); fold; fold = fold.parentElement.closest('details:not([open])')) fold.open = true;
  pageFromTarget(target);
  target?.scrollIntoView({behavior: 'instant', block: 'start'});
};
// 🧰 another page of this screen, or a heading of it (its id opens with the page's: #examples-maps): its route opens it
// Only the native document destinations are eligible for a local jump. The
// wrapper and arbitrary raw HTML IDs are not headings, and must not scroll.
const localLinkTarget = (root, link, target) => {
  if (!target || target === root || !root.contains(target)) return false;
  if (/^h[1-6]$/.test(target.localName)) return true;
  if (target.parentElement === root && target.matches('section.markdown-page[id]') && /^page-[1-9]\d*$/.test(target.id)) return true;
  // Markdown's canonical footnote reference and backreference are reciprocal.
  return (link.matches('sup.footnote-ref > a') && target.matches('section.footnotes > ol > li[id^="fn-"]'))
    || (link.matches('a.footnote-backref') && target.matches('sup.footnote-ref > a[id^="fnref-"]'));
};
const elsewhere = id => [...document.querySelectorAll('[data-ui-view]')].some(view => id.split('?', 1)[0] === view.id || id.startsWith(view.id + '-'));
article.addEventListener('click', event => { const link = event.target.closest?.('a[href^="#"]'); if (!link) return;
  const id = link.getAttribute('href').slice(1);
  // The first element with the id in the page is the link's target only when it is inside the document itself.
  const target = id && document.getElementById(id);
  if (!article.contains(target) && elsewhere(id)) return;
  event.preventDefault();
  if (localLinkTarget(article, link, target)) jump(target);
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
let room, booting, asked = 0, manuscriptVersion = 0, later, fullSiteDraft = false;
const initialPreset = cfg.source, initialFragment = article.innerHTML;   // 📚 the page's pull-down at its top opens the documents
let presetValue = initialPreset, presetText = box.value;
cfg.presets = {[initialPreset]: box.defaultValue, ...cfg.presets};   // 📗 the opened manuscript ships once, in the box
const picker = at('case');
const selectManuscript = value => {
  presetValue = value;
  const note = Object.keys(cfg.note_paths).find(key => cfg.note_paths[key] === value);
  picker.value = note ?? '';   // ✏️ a page's own manuscript is none of them
};
picker.addEventListener('change', () =>
  box.dispatchEvent(new CustomEvent('ui-chrome-action', {bubbles: true, detail: {key: 'note', value: picker.value}})));
const python = async (progress, name, ...args) => {                       // 🐍 this tool's own module, in MAKIMONO's Pyodide room
  room ??= pythonRoom({runtime: cfg.pyodide, sources: cfg.sources, module: 'makimono_pyodide'});   // 📦 the shared bundles, then this tool's own
  if (!room.ready) { progress('⏳ 🐍'); await (booting ??= room.boot().finally(() => { booting = null; })); }
  // Opening the explicitly chosen full site is bounded separately from ordinary editor calls.
  const options = name === 'opened_site_archive' ? {timeoutMs: 180000} : undefined;
  return JSON.parse(await room.call('invoke_json', ['rich_markdown', name, JSON.stringify({args})], undefined, options));
};
// ✍️ What is typed is shown in a frame that runs nothing (sandbox, no scripts): typed or opened HTML can only be looked at.
// The frame wears the screen's own sheets and theme, and is as tall as what it shows.
// ♻️ The view leaves the document while another shows (PSWB views.js, data-ui-reloads, #763): the frame loads again when
// it comes back, so the page is built again and shows what it showed.
let framing, built, shown, watching = [];
const fill = (page, content) => {
  for (const [from, to] of [[document.documentElement, page.documentElement], [document.body, page.body]])
    for (const {name, value} of from.attributes) to.setAttribute(name, value);
  // Parse final markup in the CSP-protected document, not by adopting live nodes.
  // 🧭 The section of a nav that was open stays open while its document is typed (the frame's own, or the build's at the first key);
  // words typed into another section open that one, so what was written is seen. The build ships its drawings slimmer: they are not words.
  const body = page.body.firstElementChild, all = at => [...at.querySelectorAll('.ui-nav-section')];
  const words = at => { const copy = at.cloneNode(true); copy.querySelectorAll('style, svg').forEach(drawn => drawn.remove()); return copy.textContent; };
  const held = [body, article].find(at => all(at).length), was = held ? all(held) : [], read = was.map(words),
    open = was.findIndex(at => at.open), whole = held?.querySelector('.ui-nav-every').checked;
  body.innerHTML = shown = content;
  const now = all(body);
  if (now.length && now.length === was.length) {
    const typed = now.findIndex((at, n) => words(at) !== read[n]);
    now[typed < 0 ? Math.max(open, 0) : typed].open = true; body.querySelector('.ui-nav-every').checked = whole;
  }
};
frame.addEventListener('load', () => {
  if (!built || frame.contentDocument === built) return;
  for (const watch of watching) watch.disconnect();
  watching = []; framing = built = null;
  if (shown !== undefined) framed().then(page => { fill(page, shown); if (!pagePending) commitDocumentPages(page); }).catch(error => say(failure(error)));
});
const framed = () => framing ??= (async () => {
  if (frame.contentDocument?.location.href !== 'about:srcdoc' || frame.contentDocument.readyState !== 'complete')
    await new Promise(done => frame.addEventListener('load', done, {once: true}));
  const page = frame.contentDocument;
  // Never put user markup into the initial about:blank or an unprotected frame.
  if (page?.location.href !== 'about:srcdoc' ||
      !page.head.querySelector('meta[http-equiv="Content-Security-Policy"]'))
    throw new Error('Preview document has no enforced policy');
  // PSWB owns appearance. Reflect display settings without rendering the draft again.
  const reflect = (from, to, name) => {
    const value = from.getAttribute(name);
    if (value === null) to.removeAttribute(name);
    else to.setAttribute(name, value);
  };
  const appearance = () => {
    for (const name of ['data-ui-theme', 'data-ui-labels'])
      reflect(document.body, page.body, name);
    for (const name of ['data-ui-font', 'data-ui-table-spacing', 'data-ui-on', 'data-ui-off'])
      reflect(document.documentElement, page.documentElement, name);
    const font = document.documentElement.style.getPropertyValue('--ui-font');
    if (font) page.documentElement.style.setProperty('--ui-font', font);
    else page.documentElement.style.removeProperty('--ui-font');
  };
  const themed = new MutationObserver(appearance);
  themed.observe(document.body, {attributes: true, attributeFilter: ['data-ui-theme', 'data-ui-labels']});
  themed.observe(document.documentElement, {attributes: true, attributeFilter: ['data-ui-font', 'data-ui-table-spacing', 'data-ui-on', 'data-ui-off', 'style']});
  appearance();
  const bare = page.createElement('style'), live = page.createElement('article');
  bare.textContent = 'html,body{margin:0!important;padding:0!important;height:auto!important;min-height:0!important;'
    + 'overflow:hidden!important}body{display:flow-root!important}';
  live.id = article.id; page.head.append(bare); page.body.append(live);
  for (const sheet of document.querySelectorAll('link[rel~="stylesheet"],style')) bare.before(page.importNode(sheet, true));
  page.addEventListener('click', event => {
    // 🔍 The frame sends no form (sandbox, form-action): a search's button (Enter presses it too) opens the address the form would, as a link does.
    const form = event.target.closest?.('form.ui-search button')?.form, to = form?.getAttribute('action');
    if (to?.startsWith('https://')) { event.preventDefault();
      if (form.reportValidity()) window.open(to + '?' + new URLSearchParams(new FormData(form)), '_blank', 'noopener');
      return; }
    const link = event.target.closest?.('a[href]'); if (!link) return;
    event.preventDefault(); const href = link.getAttribute('href');
    if (href.startsWith('#')) { const id = href.slice(1), target = id && page.getElementById(id);
      const root = page.body.firstElementChild;
      if (target && root.contains(target)) { if (localLinkTarget(root, link, target)) jump(target); }   // a local non-destination is deliberately ignored
      else if (elsewhere(id)) location.hash = href; }
    else if (/^https?:/.test(link.href)) window.open(link.href, '_blank', 'noopener'); });
  const sized = new ResizeObserver(() => { frame.style.height = Math.ceil(page.body.getBoundingClientRect().height) + 'px'; });
  sized.observe(page.body);
  watching = [themed, sized];
  article.hidden = true; frame.hidden = false;
  return built = page;
})();
// Only complete fences delegated by Markdown carry this marker. The template is
// inert; no visitor HTML or generated renderer output is attached to the host.
// Edit only the selected named TOON block through the shared binder.
let refreshAppearance = () => {};
const inspector = document.querySelector('[data-studio-inspector="rich-markdown-inspector"]');
if (inspector) {
  const target = at('element'), add = at('appearance-add'), group = target.closest('[data-object-appearance-scope]');
  const note = at('appearance-note');
  const controls = [...group.querySelectorAll('button,input,select'), add];
  let records = [], sync = () => {}, selected = '', tick = 0, busy = false;
  const refresh = async () => {
    if (!inspector.open || busy) return;
    const turn = ++tick, version = manuscriptVersion;
    const source = box.value;
    records = [];
    sync();
    try {
      const rows = source.includes('document-block')
        ? await python(() => {}, 'appearance_targets', source) : [];
      if (turn !== tick || version !== manuscriptVersion || !inspector.open) return;
      records = rows;
      target.replaceChildren(...records.map(item => new Option(item.label, item.id)));
      if (records.some(item => item.id === selected)) target.value = selected;
      selected = target.value;
      note.textContent = records.length ? '' : '見た目を設定するには文書ブロックを追加します。';
      sync();
    } catch (error) { if (turn === tick) note.textContent = failure(error); }
  };
  const edit = async (operation, ...args) => {
    if (busy) return;
    ++tick;
    busy = true;
    for (const control of controls) control.disabled = true;
    const version = manuscriptVersion, source = box.value;
    let problem;
    try {
      const changed = await python(message => { note.textContent = message; }, operation, source, ...args);
      if (version !== manuscriptVersion || box.value !== source) throw new Error('原稿が変更されたため適用しませんでした。');
      box.value = changed;
      box.dispatchEvent(new Event('input', {bubbles:true}));
      note.textContent = '';
    } catch (error) { problem = failure(error); }
    finally {
      busy = false;
      for (const control of controls) control.disabled = false;
    }
    await refresh();
    if (problem) note.textContent = problem;
  };
  bindObjectElementAppearance('rich-markdown', {
    read: item => item.appearance, elementById: id => records.find(item => item.id === id),
    apply: (item, patch) => edit('edit_block_appearance', item.id, patch),
    resetOne: item => edit('edit_block_appearance', item.id, null),
    showFont: () => true, showSize: () => true, colorCommit: true,
    onReady: repaint => { sync = repaint; },
  });
  target.addEventListener('change', () => { selected = target.value; });
  add.addEventListener('click', () => edit('append_appearance_block'));
  inspector.addEventListener('toggle', refresh);
  refreshAppearance = refresh;
}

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
// 🔍 A layer between the manuscript and the page (``layer`` in Python) shows in the page's place; the page itself stays drawn under it.
const layerSelect = at('layer'), layerView = at('layer-view'), preview = at('preview');
let layerTurn = 0;
const showLayer = async report => {
  const kind = layerSelect.value, turn = ++layerTurn;
  if (!kind || kind === 'paged') { delete preview.dataset.layer; layerView.hidden = true; return; }
  preview.dataset.layer = kind; layerView.hidden = false;
  const text = await python(report, 'layer', kind, box.value);
  if (turn === layerTurn && layerSelect.value === kind) layerView.textContent = text;
};
layerSelect.addEventListener('change', async () => {
  const report = action(), progress = text => report(text, false);
  try {
    const next = layerSelect.value === 'paged';
    if (next !== paged) {
      paged = next;
      clearTimeout(later);
      await show(progress);
    } else await showLayer(progress);
    report('');
  } catch (error) { report(failure(error)); }
});
const show = async (report, prebuilt) => {
  const turn = ++asked;
  pendingDocumentPages();
  if (fullSiteDraft) { frame.hidden = true; article.hidden = true; return false; }
  try {
    let content = paged ? undefined : prebuilt;
    if (content === undefined) {
      const drawn = paged && !box.value.trim() ? '' : await python(report, 'preview', box.value, cfg.languages, paged);
      if (turn !== asked) return;
      content = await enhance(drawn);
    }
    if (turn !== asked) return;                                 // a newer text is on its way
    const page = await framed();
    if (turn !== asked) return;
    fill(page, content);
    article.hidden = true; frame.hidden = false;
    commitDocumentPages(page);
    await showLayer(report);
    refreshAppearance();
    return true;
  } catch (error) {
    if (turn === asked) throw error;
  }
};
box.addEventListener('input', () => {
  ++asked; // invalidate an in-flight preview before the next debounce fires
  pendingDocumentPages();
  ++manuscriptVersion;
  selectManuscript('');
  clearTimeout(later);
  if (fullSiteDraft) { frame.hidden = true; article.hidden = true; return; }
  // A queued preview may finish after a file or clipboard action. Only the current owner may report status.
  const version = statusVersion;
  const report = text => { if (!activeAction && version === statusVersion) say(text); };
  later = setTimeout(async () => {
    try { if (await show(report)) report(''); }
    catch (error) { report(failure(error)); }
  }, 400);
});
document.addEventListener('ui-chrome-action', async event => {
  const {key, value} = event.detail || {};
  if (!event.target.contains?.(box)) return;
  const path = key === 'note'
    ? (Object.hasOwn(cfg.note_paths, value) ? cfg.note_paths[value] : undefined)
    : [...Object.keys(cfg.presets), ...Object.keys(cfg.far)].find(p => p === `docs/${key}.md` || p.endsWith('#' + key));
  if (Object.hasOwn(cfg.far, path || '') && !Object.hasOwn(cfg.presets, path)) {   // 🧺 a heavy document comes when it is chosen
    const report = action();
    try {
      const got = await fetch(new URL(cfg.far[path], location.href));
      if (!got.ok) throw Error('文書を読み込めませんでした。');
      const taken = await got.json();
      cfg.presets[path] = taken.text; cfg.preset_fragments[path] = taken.fragment;
      report('');
    } catch (error) { report(failure(error)); selectManuscript(presetValue); return; }
  }
  const next = cfg.presets[path];
  if (typeof next !== 'string') return;
  const english = document.querySelector('[data-ui-chrome]')?.lang === 'en';
  const replacingDraft = box.value !== presetText && box.value !== next;
  const prompt = english ? 'Replace the current Markdown draft with the selected document?'
      : '編集中のMarkdown原稿を、選んだ文書で置き換えますか？';
  if (replacingDraft && !window.confirm(prompt)) {
    selectManuscript(presetValue);
    return;
  }
  ++manuscriptVersion;
  selectManuscript(path);
  presetText = next;
  fullSiteDraft = false;
  const report = action(), progress = text => report(text, false);
  try {
    clearTimeout(later);
    // 🗂️ a note the size of the site is not shipped drawn: the room draws it as it would a typed manuscript
    const content = path === initialPreset ? initialFragment : cfg.preset_fragments[path];
    box.value = next;
    await show(progress, content);
    report('');
  } catch (error) { report(failure(error)); }
});
// ✏️ a page's own manuscript opens here: #better-than-word?edit=<page> (the ✏️ above each 🧰 page)
const editAsked = () => {
  const name = new URLSearchParams(location.hash.split('?')[1] || '').get('edit');
  if (box.isConnected && location.hash.startsWith('#better-than-word') && ['document-library','pdf-studio'].includes(name)) {
    location.hash = 'pdf-studio-original-edit'; return;
  }
  if (name) box.dispatchEvent(new CustomEvent('ui-chrome-action', {bubbles: true, detail: {key: name}}));
};
addEventListener('hashchange', editAsked);
editAsked();
const applyImported = (version, original, markdown, report) => {
  if (manuscriptVersion !== version || box.value !== original) {
    report('原稿が変更されたため読み込み結果を適用しませんでした。');
    return false;
  }
  clearTimeout(later);
  selectManuscript('');
  box.value = markdown;
  return true;
};
for (const input of document.querySelectorAll('#rich-markdown-panel input[type=file][data-chrome-io]'))
input.addEventListener('change', async event => {          // 📂 all declared groups use the same converters
  const file = event.target.files[0]; event.target.value = '';
  if (!file) return;
  const version = ++manuscriptVersion, original = box.value;
  const report = action(), progress = text => report(text, false);
  try {
    const word = /\.docx$/i.test(file.name), coded = /\.(b64|base64)$/i.test(file.name);
    // Allow the editor's own Base64 output including CRLF. Python bounds the decoded bytes.
    const bytes = cfg.manuscript_mib * 2 ** 20, encoded = 4 * Math.ceil(bytes / 3);
    if (file.size > (coded ? encoded + 2 * Math.ceil(encoded / 76) : bytes)) throw new Error(cfg.manuscript_mib + ' MiB');
    const text = word ? null : new TextDecoder('utf-8', {fatal: true}).decode(await file.arrayBuffer());
    const full = /\.toon$/i.test(file.name) && text?.replace(/^\uFEFF/, '').split(/\r\n|\n|\r/, 1)[0] === 'schema: portfolio-site-archive/1';
    if (full) {
      if (!cfg.site_archive_paths) throw new Error('派生表示ではサイト全原稿を取り込めません');
      const count = cfg.site_archive_paths.length;
      if (!window.confirm('サイト全原稿TOONです。主原稿だけを編集します。他の' + count + 'ファイルは元のTOONに残ります。続けますか？')) {
        report('現在の編集内容を保持しました。'); return;
      }
      const opened = await python(progress, 'opened_site_archive', file.name, text, cfg.site_archive_paths);
      if (!applyImported(version, original, opened.text, report)) return;
      fullSiteDraft = true; ++asked; pendingDocumentPages(); frame.hidden = true; article.hidden = true;
      report('主原稿を読み込みました。他の' + opened.companions + 'ファイルは元のTOONに保持されています。全原稿の自動プレビューは行いません。');
      return;
    }
    // The canonical opened_text() maps these suffixes to unchanged Markdown
    // after the same strict UTF-8 and 16 MiB checks above. Do not wait for a
    // conversion Worker merely to install already-decoded text in its editor.
    // A name such as .md alone has no suffix in pathlib; keep its normal error path.
    const basename = file.name.replace(/\/+$/, '').split('/').at(-1);
    const dot = basename.lastIndexOf('.');
    const plain = dot > 0 && cfg.identity_suffixes.includes(basename.slice(dot).toLowerCase());
    const markdown = plain ? text : word
      ? await python(progress, 'opened', await new Promise((done, lost) => { const reader = new FileReader();
          reader.onload = () => done(reader.result.split(',')[1]); reader.onerror = () => lost(reader.error); reader.readAsDataURL(file); }))
      : await python(progress, coded ? 'opened_base64' : 'opened_text', file.name, text);
    if (plain && (!box.isConnected || box.closest('[hidden],[inert],[aria-hidden=true]'))) {
      report('原稿の表示が変更されたため読み込み結果を適用しませんでした。'); return;
    }
    if (!applyImported(version, original, markdown, report)) return;
    fullSiteDraft = /\.toon$/i.test(file.name) && text?.replace(/^\uFEFF/, '').split(/\r\n|\n|\r/, 1)[0] === 'schema: portfolio-site-toon/1' && new TextEncoder().encode(markdown).length > 512 * 1024;
    await show(progress);
    report(fullSiteDraft ? '主原稿を読み込みました。全原稿の自動プレビューは行いません。' : '📂 ' + file.name);
  } catch (error) { report(failure(error)); }
});
at('html-convert').addEventListener('click', async () => {
  const report = action(), progress = text => report(text, false);
  const source = at('html-source').value, version = ++manuscriptVersion, original = box.value;
  try {
    const markdown = await python(progress, 'opened_text', 'document.html', source);
    if (!applyImported(version, original, markdown, report)) return;
    fullSiteDraft = false;
    await show(progress);
    report('HTML → Markdown');
  } catch (error) { report(failure(error)); }
});
const texInput = at('exchange-tex'), mathInput = at('exchange-mathml');
const exchangeStatus = at('exchange-status');
if (texInput && mathInput) {
  let exchanging = false;
  const convert = async forward => {
    if (exchanging) return;
    exchanging = true;
    const input = forward ? texInput : mathInput, output = forward ? mathInput : texInput;
    const source = input.value, previous = output.value;
    const english = document.querySelector('[data-ui-chrome]')?.lang === 'en';
    const report = text => { exchangeStatus.textContent = text; };
    try {
      if (!source.trim() || source.length > 16384) throw new Error(english ? 'Enter one equation (up to 16 KiB).' : '16 KiB以内で数式を1つ入力してください。');
      const encoder = new TextEncoder();
      if (encoder.encode(source).length > 16384) throw new Error('16 KiB');
      const xml = forward ? (await import(new URL('rich-markdown/temml-bridge.mjs', location.href).href)).exchange(source) : source;
      const tex = await python(report, 'exchange_tex', xml);
      if (input.value !== source || output.value !== previous) {
        report(english ? 'Input changed. Nothing was replaced.' : '入力が変わったため置き換えていません。');
        return;
      }
      if (tex === null) {
        report(english ? 'No original LaTeX annotation. Nothing was replaced.' : 'LaTeX原文の注釈がないため、置き換えていません。');
        return;
      }
      output.value = forward ? xml : tex;
      report(forward ? 'LaTeX → MathML' : (english ? 'Restored supplied LaTeX text.' : '注釈に含まれるLaTeX原文を復元しました。'));
    } catch (error) { report(failure(error)); }
    finally { exchanging = false; }
  };
  at('exchange-forward').addEventListener('click', () => convert(true));
  at('exchange-reverse').addEventListener('click', () => convert(false));
}
document.addEventListener('ui-chrome-action', async event => {  // 💾 the header's rows of this view
  const {key, saved} = event.detail || {};
  if (!cfg.saves.includes(key) || !event.target.contains?.(box)) return;
  const report = action();
  try {
    const original = box.value, progress = text => report(text, false);
    let made, bytes;
    if (key === 'site-toon') {
      const stop = new AbortController(), timer = setTimeout(() => stop.abort(), 15000);
      try {
        const response = await fetch(new URL('../docs/site.toon', location.href), {cache: 'no-store', signal: stop.signal});
        if (!response.ok) throw new Error('公開版サイト全原稿TOONを取得できません');
        const limit = cfg.manuscript_mib * 2 ** 20, length = Number(response.headers.get('content-length'));
        if (length > limit) throw new Error(cfg.manuscript_mib + ' MiB');
        const bytes = new Uint8Array(await response.arrayBuffer());
        if (bytes.length > limit) throw new Error(cfg.manuscript_mib + ' MiB');
        const sha = [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(n => n.toString(16).padStart(2, '0')).join('');
        if (sha !== cfg.site_toon_sha256) throw new Error('公開版サイト全原稿TOONの照合に失敗しました');
        downloadText('site.toon', bytes, 'text/plain;charset=utf-8');
        report('公開版サイト全原稿TOON（現在の編集内容は含みません）'); return;
      } finally { clearTimeout(timer); }
    }
    if (key === 'paged-html' || key === 'pdf-print') {
      const pages = await enhance(await python(progress, 'preview', original, cfg.languages, true));
      bytes = pagedDocument(pages, cfg.paged_css);
      if (key === 'pdf-print') {
        await printDocument(bytes);
        report('📄 印刷');
        return;
      }
      made = {name: 'markdown-pages.html', type: 'text/html;charset=utf-8'};
    } else {
      made = await python(progress, 'saved', key, original, saved);
      bytes = Uint8Array.from(atob(made.base64), c => c.charCodeAt(0));
    }
    downloadText(made.name, bytes, made.type); report('💾 ' + made.name);
  } catch (error) { report(failure(error)); }
});
const hints = {   // PSWB localizes surrounding text but leaves textarea placeholders alone
  'rich-markdown-source': {ja: '# 見出し\nここに Markdown を書く、または 📂 で読み込み', en: '# Heading\nWrite Markdown here, or load a file with 📂'},
  'rich-markdown-html-source': {ja: '<h1>見出し</h1> のような HTML を貼り付け', en: 'Paste HTML such as <h1>Heading</h1>'},
  'rich-markdown-exchange-tex': {ja: 'LaTeX の数式を入力', en: 'Enter a LaTeX equation'},
  'rich-markdown-exchange-mathml': {ja: '注釈付き MathML を入力', en: 'Enter annotated MathML'}
};
const hint = lang => { for (const [id, texts] of Object.entries(hints)) { const field = document.getElementById(id); if (field) field.placeholder = texts[lang === 'ja' ? 'ja' : 'en']; } };
document.addEventListener('ui-lang', event => hint(event.detail?.lang));
hint(document.querySelector('[data-ui-chrome]')?.lang ?? 'ja');
"""


def _module(name, path, *, package_dir=None):
    """A module or package by its file: nothing is installed, and nothing is looked up by name."""
    locations = [str(package_dir)] if package_dir is not None else None
    spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=locations)
    module = importlib.util.module_from_spec(spec)
    if package_dir is not None:
        sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@functools.cache
def _dragowing():
    """📈 DRAgoWing by its vendored file: it draws the charts and names the chart kinds (``FIGURE_KINDS``). 📜 The pinned codec
    is admitted first, so DRAgoWing's Ironmate copy reuses it for a TOON fence (the same bytes) instead of loading its own."""
    _toon_codec()
    return _module("rich_markdown_dragowing", ROOT / "vendor/dragowing/dragowing.py")


def figure_css_once(page, dragowing=None):
    """🧹 One assembled page (a view's whole document) with ascii_artist's and DRAgoWing's shared figure <style> kept once
    each (#620): each owner's ``figure_css_once``, where the pinned one has it. Not across views: each is its own inert
    <template> until opened, so each keeps its first copy. A Python room passes the ``dragowing`` it has."""
    import ascii_artist as aa
    for owner in (aa, dragowing or _dragowing()):
        page = getattr(owner, "figure_css_once", lambda page: page)(page)
    return page


MOCK_STYLE = "<style data-ui-mock></style>"


def fence_key(language, body):
    """🔑 A drawn fence's name in the cache: its language, a line break, then a digest of what was typed, so the cache
    does not carry every manuscript a second time."""
    return f"{language}\n{hashlib.blake2b(body.encode('utf-8'), digest_size=12).hexdigest()}"


@functools.cache
def _drawn():
    """🎨 What the build drew, by what was typed (``fence_key`` → HTML): beside this file in the room. The one stylesheet
    every ui-mock carries is not kept with each of them (``MOCK_STYLE`` stands for it): the room's ascii_artist has it."""
    import ascii_artist as aa
    shared = f"<style>{aa.figure_css('ui-mock')}</style>"
    kept = json.loads(Path(__file__).with_name("rich_markdown_drawn.json").read_text(encoding="utf-8"))
    return {fence: markup.replace(MOCK_STYLE, shared) for fence, markup in kept.items()}


# IDs owned by the surrounding view, including controls after the article.
# The provider reserves them when allocating heading IDs; the view does not
# inspect or rewrite rendered headings.
EXCHANGE_IDS = frozenset({
    "rich-markdown-exchange", "rich-markdown-exchange-tex", "rich-markdown-exchange-mathml",
    "rich-markdown-exchange-forward", "rich-markdown-exchange-reverse", "rich-markdown-exchange-status",
})
RESERVED_IDS = EXCHANGE_IDS | frozenset({
    "tools-chrome", "tools-chat-sheet", "tools-chat-sheet-title", "tools-chat", "tools-chat-log", "tools-chat-input", "tools-read-status", "home",
    "examples",   # 🗃️ the view that stands first on the shelf, ahead of the document (EXAMPLES, below)
    "portfolio-discovery-form", *(f"discovery-{part}" for part in ("heading", "query", "kind", "topic", "status", "results")),
    "chat-command-choice", "chat-command-example", "chat-design-choice", "chat-design-workspace", "judgment-design-choice",
    "better-than-word", "better-than-word-design-choice", "rich-markdown-panel", "rich-markdown-workspace", "rich-markdown-source",
    *(f"rich-markdown-{key}" for key in INPUT_FORMATS), "rich-markdown-preview", "rich-markdown-status",
    "rich-markdown-document", "rich-markdown-live", "rich-markdown-conversion", "rich-markdown-html-source",
    "rich-markdown-html-convert", "rich-markdown-config", "rich-markdown-layer", "rich-markdown-layer-view",
    "rich-markdown-case", "rich-markdown-page-nav", "rich-markdown-page-rail", "rich-markdown-page-pager", "rich-markdown-page-add",
    "pdf-studio", "pdf-studio-design-choice", "pdf-studio-panel", "pdf-studio-fields", "pdf-studio-field-form",
    "pdf-studio-config", "pdf-studio-workspace", "pdf-studio-source", "pdf-studio-status", "pdf-studio-preview", "pdf-studio-case", "pdf-studio-original-edit", "pdf-studio-original-load", "pdf-studio-original-file", "pdf-studio-original-draft", "pdf-studio-original-apply", "pdf-studio-original-status",
    "pdf-studio-text", "pdf-studio-mode", "pdf-studio-text-unlock", "pdf-studio-page-toc", "pdf-studio-text-visible", "pdf-studio-text-choice", "pdf-studio-text-value", "pdf-studio-text-file",
    "pdf-review-add", "pdf-review-apply", "pdf-review-check", "pdf-review-controls", "pdf-review-file", "pdf-review-hash", "pdf-review-kind", "pdf-review-manual", "pdf-review-original-checked", "pdf-review-output", "pdf-review-output-checked", "pdf-review-page", "pdf-review-position", "pdf-review-region", "pdf-review-remove", "pdf-review-source", "pdf-review-status", "pdf-review-summary", "pdf-review-text", "pdf-studio-review",
    "rich-markdown-element", "rich-markdown-appearance-color", "rich-markdown-appearance-font",
    "rich-markdown-appearance-size", "rich-markdown-reset-appearance",
    "rich-markdown-appearance-add", "rich-markdown-appearance-note",
    "home-manual", "home-manual-title", "home-hint",     # ❓ 💡 the top's and 🏠's own help (docs/site.md), in 🏠 before every view
    *(f"home-hint-{step}{part}" for step in (1, 2, 3, 4) for part in ("", "-title", "-steps")),   # its 4 hints
})


def document_html(text, fence_renderers=None, words=None):
    """Render a rich document through Markdown, each heading with an id no view id takes (☰ lists them). A nav with
    ``look: sections`` (📗 the handbook's) shows one of its sections at a time; what 💾 saves or prints is the whole."""
    import markdown as md
    from pswlib import render_market as market

    return market.scroll_markdown_tables(market.nav_sections(md.markdown_to_html(
        text, raw_html=True, reserved_ids=RESERVED_IDS, heading_ids=True, fence_renderers=fence_renderers,
        definition_lists=True, **notation_options(words=readings(text) if words is None else words))))


@functools.cache
def _toon():
    """📜 Ironmate's TOON reader and writer (``parse_toon``, ``dump_toon``): in a checkout the one copy every script shares
    (scripts/cli_support.py), in a Python room the ``ironlib`` it ships beside this file (``toon_sources``)."""
    try:
        from scripts.cli_support import toon
    except ModuleNotFoundError:
        from ironlib import json_structure as toon
    return toon


def _toon_codec():
    """The pinned codec itself (``toon_format``) as Ironmate's reader admits it, for the providers that take a codec rather
    than a reader: Markdown's TOON fence (``loads`` with ``object_hook``) and ascii_artist (which looks it up by name)."""
    return _toon()._toon()


def toon_sources(root=ROOT):
    """📜 Ironmate's TOON reader with the pinned codec beside it, as a Python room lays them out (file → text): the official
    source subset MAKIMONO selects, with its license, then ``ironlib/json_structure.py``. Every room that reads TOON (📝 this
    tool, 💬 the chat, 💾 the save room, 🧊 🎵) ships these (#622)."""
    return {**{f"toon_format/{name}": (Path(root) / "vendor/toon_format" / name).read_text(encoding="utf-8")
               for name in ("__init__.py", "_api.py", "_decoder.py", "_encoder.py", "_errors.py", "_text.py", "LICENSE")},
            "ironlib/json_structure.py": (Path(root) / "vendor/ironlib/json_structure.py").read_text(encoding="utf-8")}


# 📦 What several Python rooms load, each written once (tools/python/<name>.json) instead of once per room: the room that holds
# every file of a row (a name ending in / is a folder) lists that bundle before its own, and MAKIMONO's pythonRoom writes them in order.
SHARED_ROOMS = {"toon": ("toon_format/", "ironlib/json_structure.py"), "words": ("ascii_artist.py", "markdown.py"), "cli": ("cli_args.py",),
                "figure": ("dragowing.py", "dragolib/static_svg.py"), "xml": ("ironlib/xml_structure.py",),
                "ooxml": ("ironlib/page_ooxml.py", "ironlib/xlsx_ooxml.py", "ironlib/xlsx_spec.py"), "room": ("makimono_pyodide.py",),
                "look": ("pswlib/element_appearance.py", "ironlib/html_structure.py"), "cache": ("pswlib/cacherecycle.py",), "unit": ("unitcalc.py",),
                "song": ("song_toon.py", "ssislib/signal.py", "queryu.py"),
                "onto": ("ontolib/knowledgegraph.py",)}


def room_bundles(sources, own):
    """📦 One room's files as the bundles it loads, in order: ``{site path: {file: text}}``, the shared ones (``SHARED_ROOMS``) it
    holds whole first, then ``own`` (its site path) with the rest, if any. A page hands the paths to ``pythonRoom({sources: [...]})``.
    ♻️ In ``own``, a file whose text another file of the room already holds (providers pin the same bytes under their own paths) is
    ``{"same": that file}``: MAKIMONO's room writes it from that text, so both paths import and the bytes ship once."""
    rest, bundles = dict(sources), {}
    for name, rows in SHARED_ROOMS.items():
        held = [[file for file in rest if file == row or (row.endswith("/") and file.startswith(row))] for row in rows]
        if all(held):
            bundles[f"tools/python/{name}.json"] = {file: rest.pop(file) for file in sorted(sum(held, []))}
    first = {}
    for files in bundles.values():
        for file, text in files.items():
            first.setdefault(text, file)
    rest = {file: {"same": first[text]} if text and first.setdefault(text, file) != file else text for file, text in rest.items()}
    return {**bundles, **({own: rest} if rest else {})}                    # a room the shared bundles fill has no file of its own


def room_files(bundles):
    """📦 ``room_bundles``' answer as the site's files (``{site path: JSON text}``)."""
    return {path: json.dumps(files, ensure_ascii=False) for path, files in bundles.items()}


def _manifest(root=ROOT):
    """🗂️ The preset manifest (``PRESET_MANIFEST``), read at build time: presets, simulations, documentFields, requiredFields and pdfForms."""
    return _toon().parse_toon(manuscript_source(PRESET_MANIFEST, root))


def preset_entries(root=ROOT, *, manifest=None, require_files=True):
    """Read the ordered document catalogue at build time, not in the editor worker."""
    data = _manifest(root) if manifest is None else manifest
    extra = set(data) - {"presets", "simulations", "documentFields", "requiredFields", "pdfForms"} if isinstance(data, dict) else {"?"}
    if (not isinstance(data, dict) or "presets" not in data or extra
            or not isinstance(data["presets"], list)):
        raise ValueError("expected a TOON presets table")
    entries = {}
    for row in data["presets"]:
        if (not isinstance(row, dict) or set(row) != {"path", "label"}
                or not isinstance(path := row["path"], str)
                or not re.fullmatch(r"docs/[a-z0-9]+(?:-[a-z0-9]+)*\.md(?:#[a-z0-9]+(?:-[a-z0-9]+)*)?", path)
                or not isinstance(label := row["label"], str) or not label.strip()
                or path in entries):
            raise ValueError(f"invalid or duplicate Markdown preset: {row!r}")
        if require_files and not (Path(root) / path.partition("#")[0]).is_file():
            raise ValueError(f"missing Markdown preset: {path}")
        entries[path] = label
    if SOURCE not in entries:
        raise ValueError(f"missing default Markdown preset: {SOURCE}")
    return tuple(entries.items())


def editable_preset_entries():
    """Application casebook is edited in its own PDF workshop, not the generic editor."""
    return tuple((path, label) for path, label in preset_entries() if path != DOCUMENT_LIBRARY)


def simulation_entries(root=ROOT, *, manifest=None, require_files=True):
    """Science and exam notes opened from the simulation workshop, not from the document library."""
    data = _manifest(root) if manifest is None else manifest
    rows = data.get("simulations") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a TOON simulations table")
    entries = {}
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"path", "label"}
                or not isinstance(path := row["path"], str)
                or not re.fullmatch(r"docs/[a-z0-9]+(?:-[a-z0-9]+)*\.md", path)
                or not isinstance(label := row["label"], str) or not label.strip()
                or path in entries):
            raise ValueError(f"invalid or duplicate simulation note: {row!r}")
        if require_files and not (Path(root) / path).is_file():
            raise ValueError(f"missing simulation note: {path}")
        entries[path] = label
    return tuple(entries.items())


def document_fields():
    """Local ontology identifiers and variables for the authored casebook (not an official schema)."""
    data = _manifest()
    labels, required = data["documentFields"], data["requiredFields"]
    if (not isinstance(labels, dict) or not labels or not isinstance(required, list) or not set(required) <= set(labels)
            or any(not re.fullmatch(r"[a-z][a-zA-Z0-9]*", name) or not isinstance(label, str) or not label.strip()
                   for name, label in labels.items())):
        raise ValueError("documentFields must map each name to its label, and requiredFields must list some of the names")
    return [{"name": name, "label": label, "ontology": f"urn:portfolio:document-field:{name}", "required": name in required}
            for name, label in labels.items()]


def paged_fragment(text, render):
    """The same Markdown page boundaries for build-time library and live preview."""
    import markdown as md

    if not text.strip():
        raise ValueError("原稿が空です / Empty manuscript")
    return paged_sections(render(page["content"]) for page in md.split_slides(text))


def append_document_page(text):
    """A native page break plus an editable heading, preserving every existing page."""
    import markdown as md

    before = md.split_slides(text)
    if not before:
        raise ValueError("先に原稿を書いてください")
    # A trailing native separator already starts the next page; use it rather
    # than turning it into an unintended empty intermediate page.
    heading = "# 新しい頁"
    for suffix in ("\n\n" + heading + "\n", "\n\n---\n\n" + heading + "\n"):
        after = md.split_slides(text + suffix)
        if after[:-1] == before and len(after) == len(before) + 1 and after[-1]["content"] == heading:
            return suffix
    raise ValueError("開いたままのコードブロックなどを閉じてください。原稿は変更していません。")


def paged_sections(pages):
    """The same page wrappers for rendered Markdown and source-coordinate SVGs."""
    return "".join(
        f'<section class="markdown-page" id="page-{number}" aria-label="Page {number}">'
        + content + "</section>\n"
        for number, content in enumerate(pages, 1)
    )


def mark_document_fields(source, fields, fragment):
    """Mark only exact, declared table cells in a trusted rendered manuscript."""
    import markdown as md

    markers = [cell for block in md.markdown_to_blocks(source) if block["kind"] == "table"
               for row in block["rows"][1:] for cell in row
               if cell.startswith("［") and cell.endswith("］")]
    if sorted(markers) != sorted(f'［{field["name"]}］' for field in fields):
        raise ValueError("document field declarations and table cells differ")
    for field in fields:
        name = field["name"]
        marker = f"［{name}］"
        cell = f"<td>{marker}</td>"
        if source.count(marker) != 1 or fragment.count(cell) != 1:
            raise ValueError(f"document field must identify one table cell: {name}")
        fragment = fragment.replace(cell, f'<td data-document-field="{name}">{marker}</td>', 1)
    return fragment


def document_library_template(source, fields, render):
    return mark_document_fields(source, fields, paged_fragment(source, render))


def prepare_application_manuscript(source, fields):
    """Use the same live Markdown/TOON renderer, retaining the existing field contract."""
    if not isinstance(source, str) or not source.strip() or len(source.encode("utf-8")) > 256 * 1024:
        raise ValueError("原稿は256KBまでです")
    rendered = preview(source, paged=True)
    if 'class="rich-fence-error"' in rendered:
        raise ValueError("TOON記法を確認してください")
    return mark_document_fields(source, fields, rendered)


def catalog_notes():
    """📚 🪄 Notes a ``gather:`` may fill from: the document library, then the simulation workshop."""
    documents, simulations = preset_entries(), simulation_entries()
    overlap = {path for path, _ in documents} & {path for path, _ in simulations}
    if overlap:
        raise ValueError(f"document and simulation catalogues share a note: {sorted(overlap)}")
    return [(label, path, read(path)) for path, label in (*documents, *simulations)]


def preset_documents(*, paths=None) -> dict[str, str]:
    """📚 Each selected catalogue document as the editor opens it, by path: a note made of other manuscripts (📗 the handbook, its
    ``gather`` fences) comes already gathered, so what is shown is what can be edited and saved. Omit paths for the whole catalogue."""
    notes = catalog_notes()
    entries = [path for path, _ in preset_entries()]
    if paths is not None:
        selected = set(paths)
        if not selected <= set(entries):
            raise ValueError("unknown Markdown preset")
        entries = [path for path in entries if path in selected]
    return {path: gathered_markdown(read(path), notes) for path in entries}


def site_edits() -> dict[str, str]:
    """✏️ Each 🧰 page of docs/site.md as the editor opens it from that page's ✏️ (drawn when opened, not shipped drawn)."""
    return {f"{SITE}#{row['id']}": read(f"{SITE}#{row['id']}") for row in _site_written()[1]}


def local_manuscript_keys() -> tuple[str, ...]:
    """Explanatory manuscripts only; PDF and document editors own their work already."""
    return tuple(row["id"] for row in _site_written()[1] if row["id"] not in {"pdf-studio", TOOL})


def local_manuscript_edits(edits=None) -> dict[str, str]:
    edits = site_edits() if edits is None else edits
    return {path: text for path, text in edits.items() if page_key(path) in local_manuscript_keys()}


# Like the other workshop scripts, this ESM is built from Python.
LOCAL_MANUSCRIPT_JS = r"""// The workshop's explanatory manuscript, not its live app or user data.
// The build places this module alongside the source JSON. It is imported only
// after an explicit request. The editor shares the document renderer and save
// provider; none of a workshop's operational data is copied or replaced.
import {pythonRoom} from '../vendor/pswb/js/async-task.js';
import {downloadText} from '../vendor/pswb/js/records.js';

let editor, room, booting, selected, initial, revision = 0, loading;
const el = (tag, text, attributes = {}) => {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text) node.textContent = text;
  return node;
};
const button = text => el('button', text, {type:'button', class:'ui-button'});
const render = async text => {
  room ??= pythonRoom({runtime: CONFIG.pyodide, sources: CONFIG.sources, module:'makimono_pyodide'});
  if (!room.ready) await (booting ??= room.boot().finally(() => { booting = undefined; }));
  return JSON.parse(await room.call('invoke_json', ['rich_markdown', 'preview', JSON.stringify({args:[text, CONFIG.languages, false]})]));
};
const check = text => {
  if (new TextEncoder().encode(text).length > CONFIG.manuscript_mib * 2 ** 20)
    throw new Error(CONFIG.manuscript_mib + ' MiB');
};
const draw = async () => {
  const {box, status, frame, dialog} = editor;
  const text = box.value, request = ++revision, tool = selected;
  status.textContent = '原稿を描画中（端末内のみ）';
  try {
    check(text);
    const drawn = await render(text);
    if (revision !== request || selected !== tool || box.value !== text || !dialog.open) return;
    // The existing renderer handles escaped source and refuses unfinished
    // fences. Keep its result in a scriptless, opaque-origin preview. Links
    // are visible as text but cannot navigate or submit input.
    const template = document.createElement('template');
    template.innerHTML = drawn;
    for (const a of template.content.querySelectorAll('a')) a.removeAttribute('href');
    frame.srcdoc = '<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data: blob:; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
      + '<meta name="viewport" content="width=device-width, initial-scale=1"><style>'
      + CONFIG.css + '</style><article>' + template.innerHTML + '</article>';
    frame.hidden = false;
    status.textContent = 'プレビューを更新しました。工房本体への反映は行いません。';
  } catch (error) {
    if (revision === request) status.textContent = '⚠️ ' + String(error?.message ?? error);
  }
};
function create() {
  const dialog = el('dialog', '', {class:'local-manuscript-dialog', 'aria-labelledby':'local-manuscript-title'});
  const title = el('h2', '', {id:'local-manuscript-title'});
  const note = el('p', '公開されている説明原稿の編集・プレビュー・保存です。入力済みの計算式、曲、様式、ゲーム等の操作データには反映しません。変更は送信されません。');
  const box = el('textarea', '', {id:'local-manuscript-source', class:'ui-input', spellcheck:'false', autocomplete:'off',
    autocapitalize:'off', 'aria-label':'説明原稿（Markdown＋TOON）', 'data-chrome-private':''});
  const frame = el('iframe', '', {title:'説明原稿のプレビュー', sandbox:'', referrerpolicy:'no-referrer'});
  frame.hidden = true;
  const actions = el('div', '', {class:'ui-studio-row'});
  const preview = button('プレビュー'), save = button('Markdownを保存'), close = button('閉じる');
  const status = el('p', '', {role:'status', 'aria-live':'polite'});
  actions.append(preview, save, close);
  dialog.append(title, note, box, actions, status, frame);
  document.body.append(dialog);
  box.addEventListener('input', () => {
    ++revision; frame.hidden = true; status.textContent = '編集中。プレビューで確認できます。';
  });
  preview.addEventListener('click', draw);
  save.addEventListener('click', () => {
    try { check(box.value); downloadText(selected + '-manuscript.md', box.value, 'text/markdown;charset=utf-8');
      status.textContent = 'Markdownを保存しました。'; }
    catch (error) { status.textContent = '⚠️ ' + String(error?.message ?? error); }
  });
  close.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    ++revision; frame.hidden = true; frame.removeAttribute('srcdoc');
    loading?.controller.abort();
    loading = undefined;
    box.disabled = preview.disabled = save.disabled = selected === undefined;
  });
  return {dialog,title,box,status,preview,save,frame};
}
export function closeForRoute(tool) {
  if (editor?.dialog.open && (loading?.tool || selected) !== tool) editor.dialog.close();
}
export async function openManuscript(tool) {
  if (!Object.hasOwn(CONFIG.files, tool)) return;
  editor ??= create();
  const {dialog,title,box,status,preview,save,frame} = editor;
  if (loading) return;
  if (selected === tool && initial !== undefined) {
    if (!dialog.open) dialog.showModal();
    return;
  }
  if (selected && box.value !== initial &&
      !confirm('編集中の説明原稿を別の工房の原稿で置き換えますか？')) return;
  const controller = new AbortController();
  const task = loading = {tool, controller};
  const timer = setTimeout(() => controller.abort(), 15000);
  const request = ++revision;
  if (!dialog.open) dialog.showModal();
  box.disabled = preview.disabled = save.disabled = true;
  status.textContent = '公開原稿を読み込み中';
  title.textContent = '工房の説明原稿を編集';
  frame.hidden = true; frame.removeAttribute('srcdoc');
  try {
    const response = await fetch(new URL(CONFIG.files[tool], location.href), {signal: controller.signal});
    if (!response.ok) throw new Error('公開原稿を読み込めませんでした。');
    const {text} = await response.json();
    if (typeof text !== 'string') throw new Error('公開原稿を読み込めませんでした。');
    if (request !== revision || loading !== task || !dialog.open) return;
    check(text);
    initial = text; selected = tool;
    box.value = text;
    title.textContent = text.split('\n', 1)[0].replace(/^#\s+/, '') + '：説明原稿を編集';
    status.textContent = '編集またはプレビューを選択してください。';
  } catch (error) {
    if (request === revision) {
      status.textContent = '⚠️ ' + String(error?.message ?? error) + (selected ? ' 元の原稿を保持しました。' : '');
      if (selected) title.textContent = initial.split('\n', 1)[0].replace(/^#\s+/, '') + '：説明原稿を編集';
    }
  } finally {
    clearTimeout(timer);
    if (loading === task) {
      loading = undefined;
      box.disabled = preview.disabled = save.disabled = selected === undefined;
    }
  }
}
"""


LOCAL_MANUSCRIPT_CSS = """
.local-manuscript-dialog{box-sizing:border-box;width:min(96vw,64rem);max-width:96vw;max-height:90vh;overflow:auto;
  border:1px solid var(--ui-border);border-radius:.6rem;background:var(--ui-bg,#fff);color:var(--ui-fg,#222);padding:1rem}
.local-manuscript-dialog::backdrop{background:#0008}
.local-manuscript-dialog textarea{display:block;width:100%;min-height:15rem;max-width:100%;box-sizing:border-box;resize:vertical}
.local-manuscript-dialog iframe{display:block;width:100%;height:min(48vh,32rem);border:1px solid var(--ui-border);box-sizing:border-box}
.local-manuscript-dialog iframe[hidden]{display:none}
"""


def local_manuscript_open_js():
    """Install one small delegator on the shell; no editor or manuscript transfer on initial display."""
    keys = local_manuscript_keys()
    return "{" + f"const keys=new Set({json.dumps(keys)});" + r"""
let editorModule;
const open = async tool => {
  if (!keys.has(tool)) return;
  editorModule ??= await import(new URL('rich-markdown/local-manuscript.mjs', location.href).href);
  if (globalThis.uiViews?.current === tool) await editorModule.openManuscript(tool);
};
const hooked = new WeakSet();
const bind = doc => {
  if (!doc || hooked.has(doc)) return; hooked.add(doc);
  doc.addEventListener('click', event => {
    const link = event.target.closest?.('a[data-local-manuscript]');
    if (!link || event.button !== 0 || event.altKey || event.metaKey || event.ctrlKey || event.shiftKey) return;
    const tool = link.dataset.localManuscript;
    if (!keys.has(tool)) return;
    event.preventDefault();
    open(tool).catch(error => alert(String(error?.message ?? error)));
  });
};
bind(document);
const frame = element => { try { bind(element.contentDocument); } catch {} };
document.querySelectorAll('iframe.ui-view-frame').forEach(frame);
document.addEventListener('load', event => {
  if (event.target.matches?.('iframe.ui-view-frame')) frame(event.target);
}, true);
let seen;
const route = () => {
  const [view, query] = location.hash.slice(1).split('?'), edit = new URLSearchParams(query || '').get('edit');
  if (view === 'better-than-word' && keys.has(edit)) { location.hash = edit + '?edit=manuscript'; return; }
  if (edit === 'manuscript' && keys.has(view)) {
    if (globalThis.uiViews?.current !== view || seen === location.hash) return;
    seen = location.hash;
    open(view).catch(error => alert(String(error?.message ?? error)));
  } else seen = undefined;
};
document.addEventListener('ui-chrome-view', event => { editorModule?.closeForRoute(event.detail?.name); route(); });
addEventListener('hashchange', route);
route();
}"""


def edit_link(source):
    """✏️ The explanation stays with its workshop; the PDF and full document editors keep their native paths."""
    key = html.escape(urllib.parse.quote(page_key(source)), quote=True)
    tool = source.partition("#")[2]
    samples = (f' <a href="#{EXAMPLES}-{tool}" title="書き方の例" aria-label="書き方の例">🗃️</a>'
               if tool != EXAMPLES and tool in {row["id"] for row in _site_written()[1]} else "")
    local = tool in local_manuscript_keys()
    href = "#pdf-studio-original-edit" if tool == "pdf-studio" else f"#{key}?edit=manuscript" if local else f"#better-than-word?edit={key}"
    data = f' data-local-manuscript="{key}"' if local else ""
    return (f'<p class="manuscript-edit"><a href="{href}"{data} title="この原稿を直す" '
            f'aria-label="この原稿を直す">✏️</a>{samples}</p>')


def studio_css(fragment):
    """Pages without a studio drawing need no extra style."""
    return PREVIEW_CSS if 'class="rich-studio-image"' in fragment or 'class="rich-fence-error"' in fragment else ""


def _studio_renderers(md, render):
    """Inline assets share the manuscript input budget. PSWB checks each scene and deck."""
    return {name: md.ToonValueRenderer(functools.partial(render, name), max_bytes=MANUSCRIPT_MIB * 2 ** 20)
            for name in ("scene", "slides")}


def _studio_scene(scene):
    """Expand the manuscript's optional fields once."""
    if not isinstance(scene, dict) or not isinstance(scene.get("layers"), list):
        raise ValueError("expected a scene with layers")
    layers = []
    for layer in scene["layers"]:
        if not isinstance(layer, dict):
            raise ValueError("expected a layer")
        image = {"cell": 1, "levels": 256} if layer.get("kind") == "image" else {}
        layers.append({"rotation": 0, "opacity": 1, **image, **layer})
    return {"background": "#FFFFFF", **scene, "layers": layers}


def _studio_slides(name, value):
    """The static image and its text alternative share the studio's validated slide order."""
    from pswlib import slide_deck as _psw_slide_deck, studio

    items = [value] if name == "scene" else value
    if not isinstance(items, list):
        raise ValueError("expected an array of slides")
    slides = _psw_slide_deck.slide_deck_validate({"schema": _psw_slide_deck.SLIDE_DECK_SCHEMA, "slides": [
        {"schema": studio.STUDIO_SCHEMA, **_studio_scene(item)} for item in items]})["slides"]
    for index, scene in enumerate(slides, 1):
        labels = [layer.get("text") or layer.get("name") or layer["id"] for layer in scene["layers"]]
        alt = " · ".join([f"{index} / {len(slides)}", *map(str, filter(None, labels))])
        yield scene, "".join(c if c.isprintable() else " " for c in alt)


def _studio_html(name, value):
    """A ``scene`` or ``slides`` value as pictures, the same in the build and in the room: no editor is loaded to show one."""
    from pswlib import cacherecycle, studio

    images = []
    for scene, alt in _studio_slides(name, value):
        for layer in scene["layers"]:
            # studio_render decodes mosaics itself but passes untouched PNGs through: the browser reads their pixels, of any size
            # or depth, so here only the file's chunks are checked (max_pixels=1: no larger picture is worked out in Python).
            if layer["kind"] == "image" and layer["cell"] == 1 and layer["levels"] == 256:
                try:
                    cacherecycle.png_decode(base64.b64decode(layer["src"].split(",", 1)[1], validate=True), max_pixels=1)
                except cacherecycle.UnsupportedPNG:
                    pass
                except ValueError as error:
                    raise studio.StudioError("画像を読み込めません。") from error
        svg = base64.b64encode(studio.studio_render(scene).encode()).decode("ascii")
        images.append(f'<img decoding="async" class="rich-studio-image" alt="{html.escape(alt)}" src="data:image/svg+xml;base64,{svg}">')
    return "".join(images)


# Aoi owns arithmetic and dimensional equality; Ironmate owns formula
# parsing and MathML. This adapter connects a manuscript's claims to their
# exact checks, then renders only successful claims (never a supplied badge).
EQUATION_CSS = """
.reviewed-equation{border:1px solid var(--ui-border,#8888);border-radius:12px;padding:12px;margin:12px 0;min-width:0;overflow-wrap:anywhere}
.reviewed-equation h4,.reviewed-equation p{margin:.35rem 0}
.reviewed-equation .equation-example{border-top:1px solid currentColor;margin-top:12px;padding-top:8px}
.reviewed-equation summary{cursor:pointer;font-weight:bold}
.reviewed-equation .equation-scroll{overflow-x:auto;max-width:100%;padding:.5rem}
.reviewed-equation .eq-symbol{font-weight:bold;text-decoration:underline;text-underline-offset:.18em}
.reviewed-equation .eq-symbol-0{color:light-dark(#164e63,#a5f3fc);text-decoration-style:solid}
.reviewed-equation .eq-symbol-1{color:light-dark(#9a3412,#fdba74);text-decoration-style:double}
.reviewed-equation .eq-symbol-2{color:light-dark(#5b21b6,#ddd6fe);text-decoration-style:dashed}
.reviewed-equation .eq-symbol-3{color:light-dark(#166534,#86efac);text-decoration-style:dotted}
.reviewed-equation .eq-symbol-4{color:light-dark(#9f1239,#fda4af);text-decoration-style:wavy}
.reviewed-equation .eq-symbol-5{color:light-dark(#1e40af,#93c5fd);text-decoration-style:solid}
.reviewed-equation .equation-variables{display:grid;gap:.25rem;list-style:none;padding:0}
.reviewed-equation .equation-variables li{border-inline-start:3px solid currentColor;padding-inline-start:.5rem}
.reviewed-equation .equation-verified{font-weight:bold}
"""

@functools.cache
def _equation_unitcalc():
    # The browser room receives the same pinned Aoi file as unit-studio.
    # At build time read that file, not an environmental package.
    if (ROOT / "vendor/unitcalc.py").is_file():
        return _module("rich_markdown_unitcalc", ROOT / "vendor/unitcalc.py")
    import unitcalc
    return unitcalc


def _equation_review(value):
    """The exact review belongs to Aoi; render only its validated result."""
    return _equation_unitcalc().review_equation(value)


def _equation_math(tokens, specs):
    """Render precisely the checked token stream through Ironmate.
    For direct products in a fraction, identical unit factors may cancel.
    No cancellation across sums, powers or general expressions.
    """
    from ironlib.mathml import formula, mathml_text, parse_formula_line

    source = "".join(t if k != "i" or t in specs or t == "sqrt" else '"' + t + '"' for k,t in tokens)
    spec = parse_formula_line(source, is_unit)
    def cancel(node):
        if isinstance(node, list):
            for child in node:
                cancel(child)
        elif isinstance(node, dict):
            for child in node.values():
                cancel(child)
            if "frac" in node:
                numerator, denominator = node["frac"]
                if (isinstance(numerator, dict) and set(numerator) == {"row"}
                        and isinstance(denominator, dict) and set(denominator) <= {"text", "unit"}):
                    row = numerator["row"]
                    if (len(row) >= 3 and len(row) % 2 and
                            all(x == {"op": "×"} for x in row[1::2]) and
                            all(not isinstance(x, dict) or set(x) <= {"text", "unit"} for x in row[::2]) and
                            denominator in row[::2]):
                        idx = next(i for i in range(0,len(row),2) if row[i] == denominator)
                        row[idx] = {"strike": row[idx]}
                        node["frac"][1] = {"strike": denominator}
    cancel(spec)
    rendered = formula(spec)
    # The drawing, put back on one line, is read by the calculator that checked the equation: reject if a displayed number changed.
    uc = _equation_unitcalc()
    raw = [t for k,t in tokens if k == "n"]
    shown = [t for k,t in uc.tokenize(mathml_text(rendered).replace("~~", "")) if k == "n"]
    if [uc.F(t) for t in raw] != [uc.F(t) for t in shown]:
        raise ValueError("数値を丸めず描画できない")
    roles = {symbol:i for i,symbol in enumerate(specs)}
    # Exact validated <mi> token, not free-form HTML.
    return re.sub(r"<mi>([A-Za-z])</mi>", lambda m:
                  f'<mi class="eq-symbol eq-symbol-{roles[m[1]]}">{m[1]}</mi>' if m[1] in roles else m[0],
                  rendered)


def _reviewed_equation(value, *, terminal=False):
    try:
        tokens, specs, cases = _equation_review(value)
        uc = _equation_unitcalc()
        formula = _equation_math(tokens, specs)
        example_math = [_equation_math(uc.tokenize(e), {}) for item,e,_ in cases if item is not None]
    except (ValueError, TypeError, ArithmeticError, _equation_unitcalc().CalcError):
        # An unreviewable equality is not placed in rendered math, even when
        # typed in the editor. The original remains in the source text.
        return ("⚠️ 数式は非表示：前提・記号・左右の値と次元・検算条件を確認してください。" if terminal else
                '<p class="rich-fence-error" data-equation-review="rejected" role="status">⚠️ 数式は非表示：前提・記号・左右の値と次元・検算条件を確認してください。</p>')
    status = ("記載した検算条件で値と次元が厳密に一致（一般証明ではない）" if specs else "左右の値と次元が厳密に一致")
    if terminal:
        lines = [value["title"], value["condition"], value["equation"], status, "参照: " + value["source"]]
        lines.extend(f"{s}：{r['label']} [{r['unit']}]" for s,r in specs.items())
        for item,e,d in cases:
            if item:
                lines.extend(["例：" + item["label"], item["premise"], e, "次元：" + d])
        return "\n".join(lines)
    esc = html.escape
    def domain(row):
        if row.get("minimum") is None:
            return ""
        return "、下限 " + ("> " if row.get("exclusive") else "≥ ") + esc(row["minimum"])
    def unit(name):   # the same mark a unit has in a sentence
        return f'<span class="md-unit">{esc(name)}</span>'
    rows = "".join(f'<li><span class="eq-symbol eq-symbol-{i}">{esc(s)}</span>：{esc(r["label"])} [{unit(r["unit"]) if r["unit"] != "1" else "無次元"}]{domain(r)}</li>'
                   for i,(s,r) in enumerate(specs.items()))
    example_cards = []
    for (item,_,dim), markup in zip((x for x in cases if x[0] is not None), example_math):
        values = "".join(f'<li><span class="eq-symbol eq-symbol-{i}">{esc(s)}</span>：{esc(item["values"][s])} {unit(r["unit"]) if r["unit"] != "1" else "（無次元）"}</li>'
                         for i,(s,r) in enumerate(specs.items()))
        example_cards.append(f'<details class="equation-example" data-example="true"><summary>例題・検算を開く（{esc(item["label"])}）</summary>'
                             f'<p><strong>前提：</strong>{esc(item["premise"])}</p><ul class="equation-variables">{values}</ul>'
                             f'<div class="equation-scroll">{markup}</div><p>左右の次元：{esc(dim)}、差：0（厳密）</p></details>')
    return (f'<section class="reviewed-equation" data-equation-review="verified" data-equation-scope="{"substitution" if specs else "exact"}"><h4>{esc(value["title"])}</h4>'
            f'<p><strong>成立条件：</strong>{esc(value["condition"])}</p><div class="equation-scroll">{formula}</div>'
            f'<ul class="equation-variables">{rows}</ul><p class="equation-verified">✓ {status}</p>'
            f'<p>左右の次元：{esc(cases[0][2])}。<a href="{esc(value["source"], quote=True)}">参照・出典</a></p>'
            + "".join(example_cards) + '</section>')


def calculation_markdown(value):
    """🧮 One ``calculation`` value as Markdown: Aoi's unitcalc works the rows out exactly and writes the table, so any manuscript
    holds a calculation (its symbols, expressions and units) and both the HTML and the terminal draw the same answers.
    🕸️ With ``graph: true`` the same rows are also drawn as what leads to what, under the table."""
    drawn = isinstance(value, dict) and value.get("graph", False)
    if type(drawn) is not bool:
        raise ValueError("🧮 graph is true or false")
    return _equation_unitcalc().calculation_markdown(_calculation(value)) + ("\n" + _calculation_diagram(value) if drawn else "")


def _calculation(value):   # 🧮 what Aoi works out: the value without the page's own ``graph``
    return {key: item for key, item in value.items() if key != "graph"} if isinstance(value, dict) else value


def calculation_graph(value, scope=""):
    """🕸️ One ``calculation`` value as a graph, with nothing written for it: Aoi's answer says what each column is, ONTO reads it so."""
    return _onto_graphs().table_graph(_equation_unitcalc().calculate(_calculation(value)), scope=scope)


def _calculation_diagram(value):
    """🕸️ The quantities of one calculation, an arrow from each to what is worked out from it."""
    graph = calculation_graph(value)
    shown = {node["id"]: node for node in graph["nodes"] if node["type"] in ("Quantity", "Constant")}
    used = [{"source": edge["target"], "target": edge["source"]} for edge in graph["edges"] if edge["relation"] == "uses"]
    unit = {edge["source"]: edge["target"].partition(":")[2] for edge in graph["edges"] if edge["relation"] == "measuredIn"}
    joined = {end for edge in used for end in edge.values()}

    def answer(ident, node):
        said = node.get("shown") or (f'= {node["value"]} {unit.get(ident, "")}'.rstrip() if "value" in node else "")
        return f'{node.get("symbol", "")} {said}'.strip()
    return onto_markdown({"title": f'{value.get("title") or "計算"}のつながり', "caption": "矢印は、求めるもとの量から、求まる量へ向きます。",
                          "nodes": [{"id": ident, "name": node.get("name") or node.get("symbol") or node.get("expression"), "type": answer(ident, node)}
                                    for ident, node in shown.items() if ident in joined], "edges": used})


def _calculation_notations(options):   # the table has its own 🔒 SI column, so nothing is written after a unit in it (a fence inherits the page's unit_si)
    return options | {"unit_si": lambda unit, number, kind: None}


@functools.cache
def _song_toon():
    """🎼 The song model 🎵 the music studio runs too (scripts/song_toon.py; SSIS's arithmetic, QueRyu's order), or the room's copy."""
    if (ROOT / "scripts/song_toon.py").is_file():
        return _module("rich_markdown_song", ROOT / "scripts/song_toon.py")
    import song_toon
    return song_toon


def example_set(value):
    """🗃️ One ``examples`` value, checked: ``tool`` (the page it is for), where that page takes what is written (``into``, a field's
    or a file input's selector; ``run``, the button pressed after it; ``file``, the name a file input gets it under; ``fence: true``
    for a manuscript, which takes a figure inside its fence), and ``groups`` of one-line examples (``title`` and ``rows`` of
    ``write``, with what it gives in ``shows`` and what it is an example of in ``note``; a group for another field has its own
    ``into`` and ``run``). The longer examples stand below it as fences."""
    refuse = ValueError("🗃️ examples: tool, then into, run, file, fence and groups (title, rows of write, shows, note)")
    if not isinstance(value, dict) or not set(value) <= {"tool", "into", "run", "file", "fence", "groups"}:
        raise refuse
    texts = {key: value.get(key, "") for key in ("tool", "into", "run", "file")}
    if not all(isinstance(text, str) for text in texts.values()) or not re.fullmatch(r"[a-z][a-z0-9-]*", texts["tool"]) \
            or not isinstance(value.get("fence", False), bool) or not isinstance(groups := value.get("groups", []), list):
        raise refuse
    for group in groups:
        rows = group.get("rows") if isinstance(group, dict) else None
        if not isinstance(rows, list) or not rows or set(group) - {"into", "run"} != {"title", "rows"} or not str(group["title"]).strip() \
                or not all(isinstance(group.get(key, ""), str) for key in ("into", "run")) or not all(
                isinstance(row, dict) and "write" in row and set(row) <= {"write", "shows", "note"} and str(row["write"]).strip() for row in rows):
            raise refuse
    return {**texts, "fence": value.get("fence", False),
            "groups": [{"title": str(group["title"]), **{key: group.get(key, texts[key]) for key in ("into", "run")}, "rows": [{key: "" if row.get(key) is None else str(row.get(key, ""))
                        for key in ("write", "shows", "note")} for row in group["rows"]]} for group in groups]}


def examples_markdown(value):
    """🗃️ The one-line examples as Markdown, a card for each group (a terminal and any other manuscript read these)."""
    import markdown as md

    cards = [f"**{group['title']}**\n\n" + md.table(["書く", "出るもの", "例"], [
        [md.inline_code(row["write"]), row["shows"], row["note"]] for row in group["rows"]]) for group in example_set(value)["groups"]]
    return md.cards(cards, label="例") if cards else ""


def examples_html(value):
    """🗃️ The one-line examples as a row of cards to swap sideways, and the mark that says where they and the fences below them go
    (``data-example-set``, read by ``example_buttons`` where the page can open a tool)."""
    given = example_set(value)
    count, cards = len(given["groups"]), []

    def mark(at, inner=""):
        where = {key: held for key in ("tool", "into", "run", "file", "fence") if (held := {**given, **at}[key])}
        return f'<div data-example-set="{html.escape(json.dumps(where, ensure_ascii=False), quote=True)}">{inner}</div>'

    for number, group in enumerate(given["groups"], 1):
        rows = "".join(
            f'<li data-example><code translate="no">{html.escape(row["write"], quote=False).replace("-&gt;", "<span>-&gt;</span>")}</code>'
            + (f'<p>→ {html.escape(row["shows"], quote=False)}</p>' if row["shows"] else "")
            + (f'<small>{html.escape(row["note"], quote=False)}</small>' if row["note"] else "") + "</li>" for row in group["rows"])
        cards.append(f'<section class="markdown-card" aria-label="{number} / {count}"><p><strong>{html.escape(group["title"], quote=False)}</strong></p>'
                     + mark(group, f'<ul class="example-rows">{rows}</ul>') + "</section>")
    row = f'<div class="markdown-cards" role="group" aria-label="1行の例" tabindex="0">{"".join(cards)}</div>' if cards else ""
    return row + mark(given)   # 📍 the last mark is the one the fences below it go by


def _fence_renderers(md, *, ascii_artist, dragowing, blocks=False, ffss_all_axes=False, figure_display="fit"):
    """Use the same small provider composition in the build and editor room."""
    from pswlib import render_market as market

    composed = {}

    def ffss(value):
        def render(source):
            return md.markdown_to_html(source, fence_renderers=composed, **notation_options())

        if not ffss_all_axes:
            return render(ffss_markdown(value))
        charts, table, screens = _ffss_parts(value, both=True)
        unit = html.escape(value["unit"])
        # The author's experiment heading already introduces the group. Keep its axis views
        # and state frames adjacent in document order, with no tab/selection state.
        # ↔️ its axis views side by side in one strip (figure_strip), not one tall column
        plots = figure_strip([(f'<p class="ffss-view-label"><strong>{html.escape(label)}</strong></p>'
                               f"<p>縦軸　{unit}</p>{render(chart)}", "ffss-axis") for label, chart in charts])
        return (f'<div class="ffss-experiment">{plots}{render(table)}<div class="ffss-state">'
                f'<p class="ffss-view-label"><strong>状態と移送</strong></p>{render(screens)}</div></div>')

    def hints(rows):   # 💡 a manuscript's hints where the side can't take them (📝 the editor): their table
        return md.markdown_to_html(hints_markdown(rows), **notation_options())

    def calculation(value):   # 🧮 Aoi's answers, as a Markdown table (and, when asked, ascii_artist's diagram of them)
        return md.markdown_to_html(calculation_markdown(value), fence_renderers=composed, **_calculation_notations(notation_options()))

    def song(value):   # 🎼 its notes as a table, each with the pitch and the time the key and the tempo give it
        return md.markdown_to_html(_song_toon().song_markdown(value), **_calculation_notations(notation_options()))

    def onto(value):   # 🕸️ ONTO checks the graph, ascii_artist draws it through these same renderers
        return md.markdown_to_html(onto_markdown(value), fence_renderers=composed)

    kinds = {"ffss": ffss, "hints": hints, "onto": onto, "checked-equation": _reviewed_equation, "calculation": calculation, "song": song, "examples": examples_html, "readings": _readings_table, **_studio_renderers(md, _studio_html)}
    composed.update(market.fence_renderers(
        markdown=md, toon=_toon_codec(), ascii_artist=ascii_artist, dragowing=dragowing, blocks=blocks,
        kinds=kinds, moods=_emoji_for, units=is_unit, unit_si=unit_si, figure_spacing="narrow", figure_display=figure_display,
    ))
    return composed


def preview(text, languages=(), paged=False):
    """✍️ In the room: the Markdown as HTML. A fence the build drew (🎨 Shiki's colors, 🧮 Temml's math, a figure) is shown as
    it drew it while that fence is as it was; another is drawn by what the room has (ascii_artist, DRAgoWing, PySaiyanWeBoo's
    MathML check), and one nobody here draws, or that its owner refuses, stays a code block. The page shows the result in a
    frame that runs no script. The host may enhance marked, complete fences using its optional ESMs."""
    import ascii_artist as aa
    import dragowing
    import markdown as md

    # 📜 before any figure, as in _dragowing: DRAgoWing's Ironmate copy reuses this same codec, and so does the room's
    # ascii_artist.py, which comes alone (a TOON ascii-figure fence looks for its codec by this name first)
    sys.modules.setdefault(aa._TOON_MODULE, _toon_codec())
    drawn, live = _drawn(), _fence_renderers(md, ascii_artist=aa, dragowing=dragowing, blocks="prose")
    deferred = set(languages) - set(live)

    def owner(language):
        def draw(body):
            key = fence_key(language, body)
            if key in drawn:
                return drawn[key]
            if language in deferred:
                fallback = md.markdown_to_html(md.code_block(body, language))
                return fallback.replace("<pre>", f'<pre data-rich-markdown-language="{html.escape(language)}">', 1)
            try:
                return live[language](body)
            except Exception as error:  # half typed or refused: retain the source, not an executable fragment
                fallback = md.markdown_to_html(md.code_block(body, language))
                if isinstance(error, (ImportError, FileNotFoundError)):
                    reason = "この図に必要な描画機能を読み込めません。"
                elif language == "toon" and str(error) == "live prose blocks allow only text and table":
                    reason = "編集中のブロックは本文（text）と表（table）のみ対応しています。"
                elif language == "toon" and str(error) == "TOON fence byte limit exceeded":
                    reason = f"画像・スライドは原稿の{MANUSCRIPT_MIB} MiB以内、他は1ブロック65,536バイト以内にしてください。"
                elif language == "toon" and isinstance(error, _toon_codec().ToonDecodeError) and error.line:
                    reason = f"ブロック内の{error.line}行目　{html.escape(error.msg[:160])}"
                elif language == "toon" and type(error).__name__ == "StudioError":   # 📽️ the studio says itself what it refuses
                    reason = f"画像・スライド　{html.escape(str(error))}"
                elif language == "toon":
                    reason = "種類・字下げ・配列の件数と値を確認してください。"
                else:
                    reason = "記法と値を確認してください。"
                return f'<p class="rich-fence-error">⚠️ {html.escape(language)}　{reason}</p>' + fallback
        return draw
    renderers = {
        language: owner(language) for language in {key.partition("\n")[0] for key in drawn} | set(live) | deferred
    }
    try:
        words = readings(text)
    except (ValueError, TypeError, KeyError):   # half typed: the table's own fence says what to fix
        words = {}
    if not paged:
        return figure_css_once(document_html(text, renderers, words), dragowing)
    return _search_links(paged_fragment(text, lambda page: md.markdown_to_html(
        page, raw_html=False, fence_renderers=renderers, **notation_options(words=words))))


def _search_links(markup):
    """🔍 A saved or printed page sends no form (its policy says form-action 'none'): each PSWB search there is a link to
    the search the form was filled with, or to the site when it was filled with nothing."""
    from urllib.parse import urlencode

    def link(form):
        fields = [tuple(map(html.unescape, pair)) for pair in re.findall(r' name="([^"]*)"(?: value="([^"]*)")?', form[0])]
        to = html.unescape(form[1]) + ("?" + urlencode(fields) if fields[0][1] else "")
        return f'<p><a href="{html.escape(to)}" target="_blank" rel="noopener noreferrer">🔍 {form[2]}</a></p>'
    return re.sub(r'<form class="ui-search"[^>]*? action="([^"]*)"[^>]*><label><span>(.*?)</span>.*?</form>', link, markup, flags=re.S)


# 🎬 動画・GIF工房: what an owner drew as a picture (DRAgoWing's SVG, its gif-series / gif-chain GIF, a studio scene's image).
# 🖼️ a drawn picture: an image's address (Base64), or DRAgoWing's inline SVG, which becomes one.
# Native DRAgoWing figures keep their semantic class; metadata such as
# data-figure-spacing belongs to the provider and is preserved by both consumers.
_NATIVE_DRAW_FIGURE_START = r'<figure class="dragowing-figure"[^>]*>'
DRAWN_IMAGE = re.compile(r'<[iI]mg\b[^>]*?\bsrc="(data:image/(?:svg\+xml|gif|png|jpeg|webp);base64,[A-Za-z0-9+/=]+)"'
                         r'|' + _NATIVE_DRAW_FIGURE_START + r'(?:(?!</figure>|<[iI]mg\b).)*?(<svg\b.*?</svg>)', re.S)


def drawn_pictures(drawn):
    """Every picture of a drawn page as a ``data:`` address, in order. Outside its page an inline SVG needs its namespace, and
    a video frame is the light drawing on white paper whatever the site's or the device's theme is."""
    return [image or _dragowing().svg_data_uri(
                svg.replace('<svg style="', '<svg xmlns="http://www.w3.org/2000/svg" style="color-scheme:only light;color:#111;', 1).encode("utf-8"))
            for image, svg in DRAWN_IMAGE.findall(drawn)]


def motion(text, draw=None):
    """🎬 A manuscript as scenes, one per ``---`` page (``markdown.split_slides``): its heading is the caption (``見出し|1500``
    holds it 1500 ms; without it ``ms`` is None and the page estimates), every picture its figures draw a frame, in order.
    ``draw`` renders a page's body (the build's ``render_fragment``); in the room it is ✍️ ``preview``."""
    import markdown as md

    draw = draw or preview
    scenes = []
    for page in md.split_slides(_sub_outside_examples(VIDEO_FENCE, lambda _: "", text)):
        caption, cut, ms = page["title"].rpartition("|")
        if not (cut and ms.strip().isdigit()):
            caption, ms = page["title"], ""
        drawn = draw(page["body"]) if page["body"].strip() else ""
        scenes.append({"caption": caption.strip(), "ms": int(ms) if ms.strip() else None,
                       "frames": drawn_pictures(drawn), "mocks": motion_mocks(drawn)})
    return scenes


class _MotionMocks(HTMLParser):
    """🖼️ ui-mock と frames の各コマを、動画工房が絵にできる HTML のまま取り出す。"""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.mocks = []
        self._stack = []
        self._capture = None
        self._depth = 0
        self._frames_style = ""
        self._in_frames_style = False
        self._item = None
        self._item_depth = 0

    def handle_starttag(self, tag, attrs):
        names = dict(attrs)
        classes = names.get("class", "").split()
        raw = self.get_starttag_text()
        if self._capture is not None:
            self._capture.append(raw)
            self._depth += 1
            return
        if tag == "figure" and "aa-frames" in classes:
            self._frames_style = ""
            self._stack.append("frames")
            return
        if self._stack and self._stack[-1] == "frames" and tag == "style" and not self._frames_style:
            self._in_frames_style = True
            return
        if tag == "li" and "aa-frames-item" in classes:
            self._item = []
            self._item_depth = 1
            return
        if self._item is not None:
            self._item.append(raw)
            self._item_depth += 1
            return
        if tag == "figure" and "aa-mock" in classes:
            self._capture = [raw]
            self._depth = 1

    def handle_endtag(self, tag):
        if self._capture is not None:
            self._capture.append(f"</{tag}>")
            self._depth -= 1
            if self._depth == 0:
                self.mocks.append("".join(self._capture))
                self._capture = None
            return
        if self._item is not None:
            self._item_depth -= 1
            if self._item_depth == 0:
                self.mocks.append('<figure class="aa-frames"><style>' + self._frames_style + "</style><ol class=\"aa-frames-list\"><li class=\"aa-frames-item\">"
                                  + "".join(self._item) + "</li></ol></figure>")
                self._item = None
            else:
                self._item.append(f"</{tag}>")
            return
        if self._in_frames_style and tag == "style":
            self._in_frames_style = False
            return
        if tag == "figure" and self._stack and self._stack[-1] == "frames":
            self._stack.pop()

    def handle_data(self, data):
        if self._capture is not None:
            self._capture.append(data)
        elif self._item is not None:
            self._item.append(data)
        elif self._in_frames_style:
            self._frames_style += data

    def handle_entityref(self, name):
        self.handle_data(f"&{name};")

    def handle_charref(self, name):
        self.handle_data(f"&#{name};")


def motion_mocks(markup: str) -> list[str]:
    """🎬 A drawn page's ui-mock figures, and each ui-mock inside a frames figure, as HTML the workshop can rasterize."""
    if "aa-mock" not in markup and "aa-frames-item" not in markup:
        return []
    parser = _MotionMocks()
    parser.feed(markup)
    parser.close()
    return parser.mocks


VIDEO_FENCE = re.compile(r"^```toon\nvideo:\n.*?^```[ \t]*\n?", re.M | re.S)


def motion_look(text):
    """🎨 The tracks' appearance a manuscript writes in its ``video:`` TOON (``{appearance?, tracks?: [{id, appearance}]}``,
    one set per track and 🌐 one for all; a later block adds to an earlier one). The 🎬 page checks the fields."""
    look = {"appearance": {}, "tracks": []}
    for video in toon_values(text, "video"):
        video = video or {}
        if not isinstance(video, dict) or set(video) - {"appearance", "tracks"}:
            raise ValueError("video: takes appearance and tracks")
        look["appearance"] |= video.get("appearance") or {}
        look["tracks"] += video.get("tracks") or []
    return look


def opened_text(name, text):
    """Convert supported UTF-8 files with the pinned Markdown provider; source code stays source."""
    import markdown as md

    kind = TEXT_FORMATS.get(Path(name).suffix.lower())
    if kind is None:
        raise ValueError("未対応の拡張子")
    limit = 2 if kind == "html" else MANUSCRIPT_MIB
    if len(text.encode("utf-8")) > limit * 2 ** 20:
        raise ValueError(f"{limit} MiB")
    if kind == "toon":
        schema = _site_toon_schema(text)
        if schema == SITE_TOON_SCHEMA:
            return import_site_toon(text)
        if schema == SITE_ARCHIVE_SCHEMA:
            raise ValueError("サイト全原稿TOONは明示的な確認が必要です")
    if kind == "markdown":
        return text
    if kind == "html":
        return md.html_to_markdown(text)
    if kind == "csv":
        return md.csv_to_markdown_table(text)
    if kind == "xml":
        # The existing Ironmate source is already in the editor room. Identify
        # by parsed root, not filename; never insert arbitrary XML into HTML.
        from ironlib.xml_structure import xml_profile

        try:
            candidates = xml_profile(text.encode("utf-8"))["candidates"]
        except ValueError:
            # Invalid or disallowed XML remains readable, as inert code.
            return md.code_block(text, "xml")
        if candidates == ["mathml"]:
            return md.code_block(text, "mathml")
        if candidates:
            return ("XML 形式候補（ルートによる識別・スキーマ未検証）: "
                    + ", ".join(candidates) + "\n\n" + md.code_block(text, "xml"))
    return md.code_block(text, kind)


def exchange_tex(source):
    """Read the supplied TeX only after Ironmate validates the presentation."""
    from ironlib.mathml import mathml_exchange

    return mathml_exchange(source)[1]


def _file_name(title):
    """💾 A title as a file name any system takes, as Ironmate names the Office files it writes (``page_ooxml._file``): the
    characters no system takes in a name (``\\ / : * ? " < > |``, controls) become spaces. A title every system already takes
    stays as it is, spaces included."""
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", title).strip() or "文書"


def csv_inert(text):
    """🧮 CSV whose cells a spreadsheet never runs as a formula: a cell led by = + - @ (or a tab / CR) gets a leading ',
    unless it is a plain number such as -5 or +1.5e3 (#1049)."""
    import csv
    import io

    if not text:
        return text
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\n").writerows(
        ["'" + cell if re.match(r"[=+\-@\t\r]", cell) and not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", cell) else cell
         for cell in row] for row in csv.reader(io.StringIO(text, newline="")))
    return out.getvalue()


def saved(kind, text, when):
    """Save the original, first table/JSON fence, or Office blocks through their existing owners."""
    import markdown as md

    blocks = md.markdown_to_blocks(text)
    first = blocks[0] if blocks else {}
    named = first.get("kind") == "heading" and first["level"] == 1 and len(first["text"]) <= 200 and all(set(run) == {"text"} for run in first["runs"])
    title = first["text"].strip() if named else ""
    if kind == "toon":
        text = _site_toon_text_limit(_toon().dump_toon(site_toon_document(text)))
        return {"name": f"{_file_name(title)}.toon", "type": "text/plain;charset=utf-8",
                "base64": base64.b64encode(text.encode("utf-8")).decode("ascii")}
    if kind in ("markdown", "txt", "csv", "json", "base64"):
        suffix, mime = {
            "markdown": ("md", "text/markdown"),
            "txt": ("txt", "text/plain"),
            "csv": ("csv", "text/csv"),
            "json": ("json", "application/json"),
            "base64": ("md.b64", "text/plain"),      # 🧬 the manuscript's bytes as Base64; 📂 opens it as the .md it names
        }[kind]
        if kind == "csv":
            text = csv_inert(md.markdown_table_to_csv(text))
            if not text:
                raise ValueError("CSVにする表がありません")
        elif kind == "json":
            text = json.dumps(md.markdown_to_json(text), ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        elif kind == "base64":
            text = _wrapped(base64.b64encode(text.encode("utf-8")).decode("ascii")) + "\n"
        return {"name": f"{_file_name(title)}.{suffix}", "type": mime + ";charset=utf-8",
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


def _wrapped(text, width=76):
    return "\n".join(text[at:at + width] for at in range(0, len(text), width))


def opened_base64(name, text):
    """🧬 A file given as Base64 (``x.docx.b64``): decoded, then opened as the name under it says (``opened`` / ``opened_text``);
    with no such name, a Word package by its contents, else UTF-8 text as Markdown."""
    try:
        raw = base64.b64decode("".join(text.split()), validate=True)
    except ValueError:
        raise ValueError("Base64 として読めません") from None
    if len(raw) > MANUSCRIPT_MIB * 2 ** 20:
        raise ValueError(f"{MANUSCRIPT_MIB} MiB")
    inner = Path(name).with_suffix("").name if Path(name).suffix.lower() in (".b64", ".base64") else name
    suffix = Path(inner).suffix.lower()
    if suffix == ".docx" or (suffix not in TEXT_FORMATS and raw[:4] == b"PK\x03\x04" and b"word/document.xml" in raw):
        return opened(raw)
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("UTF-8 の文字でも Word でもありません") from None
    return opened_text(inner if suffix in TEXT_FORMATS else "document.md", decoded)


class _Outline(HTMLParser):
    """🔗 The headings and links of an HTML page, in order (what the HTML import listed): a row opens at its tag, words gather, and
    its end tag writes it."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.heading, self.link = [], None, None

    def handle_starttag(self, tag, attrs):
        if re.fullmatch(r"h[1-6]", tag):
            self.heading = ["#" * int(tag[1]), ""]
        elif tag == "a" and dict(attrs).get("href"):
            self.link = [dict(attrs)["href"], ""]

    def handle_data(self, data):
        for row in (self.heading, self.link):
            if row:
                row[1] += data

    def handle_endtag(self, tag):
        if tag == "a" and self.link:
            self.rows.append(f"🔗 {' '.join(self.link[1].split())} → {self.link[0]}")
            self.link = None
        elif re.fullmatch(r"h[1-6]", tag) and self.heading:
            self.rows.append(f"{self.heading[0]} {' '.join(self.heading[1].split())}")
            self.heading = None


def _appearance_blocks(text):
    """Find named prose with the canonical Markdown and Ironmate decoders."""
    import markdown as md
    from pswlib.render_market import document_block

    if not isinstance(text, str) or len(text.encode("utf-8")) > MANUSCRIPT_MIB * 1024 * 1024:
        raise ValueError("原稿が大きすぎます")
    blocks = {}
    for fence in md.extract_code_blocks(text):
        raw = fence["code"]
        if fence["language"] != "toon" or not raw.lstrip().startswith(("document-block:", '"document-block":')):
            continue
        if len(raw.encode("utf-8")) > 65_536:
            raise ValueError("文書ブロックは 65,536 バイトまでです")
        authored = _toon().parse_toon(raw)
        if not isinstance(authored, dict) or set(authored) != {"document-block"}:
            raise ValueError("見た目を編集するには、1ブロックに1つの document-block を指定してください")
        value = authored["document-block"]
        model = document_block(value)
        if model["id"] in blocks:
            raise ValueError("文書ブロックの ID が重複しています")
        blocks[model["id"]] = raw, value, model
    return blocks


def appearance_targets(text):
    return [
        {"id": ident, "label": model.get("label", ident), "appearance": model["appearance"]}
        for ident, (_, _, model) in _appearance_blocks(text).items()
    ]


def edit_block_appearance(text, ident, patch):
    """Rewrite only one uniquely identified TOON body, leaving nearby prose intact."""
    from pswlib.render_market import document_block

    blocks = _appearance_blocks(text)
    if ident not in blocks or (patch is not None and (
        not isinstance(patch, dict) or patch.keys() - {"color", "font", "size"}
    )):
        raise ValueError("編集する文書ブロックの設定が無効です")
    raw, original, _ = blocks[ident]
    # The existing Markdown extractor yields bodies, not offsets. Refuse an
    # ambiguous/non-exact replacement rather than rewriting the manuscript.
    if not raw or text.count(raw) != 1:
        raise ValueError("文書ブロックの位置を一意に特定できません")
    edited = dict(original)
    if patch is None:
        edited.pop("appearance", None)
    else:
        edited["appearance"] = {**original.get("appearance", {}), **patch}
    document_block(edited)
    rewritten = text.replace(raw, _toon().dump_toon({"document-block": edited}).removesuffix("\n"), 1)
    found = _appearance_blocks(rewritten)
    if found.keys() != blocks.keys() or found[ident][1] != edited:
        raise ValueError("原稿内のブロックが変わるため適用しません")
    return rewritten


def append_appearance_block(text):
    import markdown as md

    blocks = _appearance_blocks(text)
    ident = next(f"block-{i}" for i in range(1, len(blocks) + 2) if f"block-{i}" not in blocks)
    body = _toon().dump_toon({"document-block": {"id": ident, "text": "ここに本文を書く"}}).removesuffix("\n")
    if text and not text.endswith("\n"):
        text += "\n"
    appended = text + ("\n" if text else "") + md.code_block(body, "toon")
    if ident not in _appearance_blocks(appended):
        raise ValueError("開いたままのコードブロックを閉じてください")
    return appended


def layer(kind, text):
    """🔍 One of the supported intermediate layers for the manuscript, as text to read and copy: 🧱 the Markdown library's blocks (what 💾 Word, PowerPoint and
    Excel are written from), 🌐 its HTML before figures are drawn, 🔗 the headings and links, 🧬 its bytes as Base64 with their SHA-256
    and the round trip checked."""
    import hashlib

    import markdown as md

    if kind == "blocks":
        return json.dumps(md.markdown_to_blocks(text), ensure_ascii=False, indent=2)
    if kind in ("html", "outline"):
        made = md.markdown_to_html(text, raw_html=False, **notation_options())
        if kind == "html":
            return made
        outline = _Outline()
        outline.feed(made)
        return "\n".join(outline.rows) or "—"
    if kind == "base64":
        raw = text.encode("utf-8")
        coded = base64.b64encode(raw).decode("ascii")
        same = base64.b64decode(coded) == raw
        return (f"SHA-256 {hashlib.sha256(raw).hexdigest()}\n{len(raw)} B → {len(coded)} B\n"
                f"{'✅' if same else '❌'} Base64 → 原稿\n\n{_wrapped(coded)}")
    raise ValueError(f"unknown layer {kind!r}")


def _temml_bridge(temml):
    """The same MAKIMONO entry is called by Node and imported by the editor."""
    entry = _module("rich_markdown_entry", ROOT / "vendor/browser_entry.py")
    bridge = temml.with_name("temml-bridge.mjs")
    source = entry.entry_module({"./temml.mjs": {"default": "temml"}}, (
        "export const mathml = tex => '<div class=\"ui-math-scroll\" tabindex=\"0\" role=\"group\" aria-label=\"数式\" "
        "style=\"min-width:0;max-width:100%;overflow-x:auto\"><div style=\"min-width:max-content\">' + "
        "temml.renderToString(tex.trim(), {displayMode: true, throwOnError: true, trust: false}) + '</div></div>';"
        " export const exchange = tex => temml.renderToString(tex, "
        "{xml: true, annotate: true, throwOnError: true, trust: false});"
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
            _module("makimonolib", package / "__init__.py", package_dir=package)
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


def figure_strip(items):
    """↔️ Figures that follow one another, as one strip that scrolls sideways in its own box (PySaiyanWeBoo's
    ``ui-shelf-row``: flex, ``overflow-x:auto``, scroll-snap), so a tool page never grows into a tall column of charts
    (#809). ``items`` are ``(html, class)``; one item stays as it is. The list is a labelled tab stop, so the keyboard
    (←/→) and a screen reader ("N 枚") reach every figure in it."""
    if len(items) < 2:
        return "".join(f'<div class="{cls}">{item}</div>' if cls else item for item, cls in items)
    rows = "".join(f'<li class="{cls}">{item}</li>' if cls else f"<li>{item}</li>" for item, cls in items)
    return f'<ul class="ui-shelf-row" tabindex="0" aria-label="📊 図 {len(items)} 枚（↔️ 横に送れます）">{rows}</ul>'


def figure_strips(fragment):
    """↔️ Each run of two or more ``<figure>`` of the same kind (its first class) with nothing but space between them,
    in a rendered manuscript of a tool page, put into one ``figure_strip``. Other blocks and lone figures stay put, and so
    do ascii_artist's 🖥️ terminals and frame lists, which already step sideways inside themselves (a strip in a strip
    would catch every swipe)."""
    spans, depth = [], 0
    for tag in _heading_tags(fragment):
        if tag[2].lower() != "figure":
            continue
        if not tag[1]:
            depth += 1
            if depth == 1:
                kind = re.search(r'\sclass="([^"\s]*)', tag[0])
                start = (tag.start(), kind[1] if kind else "")
        elif depth:
            depth -= 1
            if not depth:
                spans.append((*start, tag.end()))
    runs = []
    for begin, kind, end in spans:
        if kind in ("aa-term", "aa-frames"):
            runs.append([])
        elif runs and runs[-1] and runs[-1][-1][1] == kind and not fragment[runs[-1][-1][2]:begin].strip():
            runs[-1].append((begin, kind, end))
        else:
            runs.append([(begin, kind, end)])
    for run in reversed([run for run in runs if len(run) > 1]):
        strip = figure_strip([(fragment[begin:end], "") for begin, _, end in run])
        fragment = fragment[:run[0][0]] + strip + fragment[run[-1][2]:]
    return fragment


def render_fragment(source: str, *, build_time: dict | None = None, raw_html: bool = False,
                    drawn: dict | None = None, heading_ids: bool = False, blocks: bool = True, ffss_all_axes=False,
                    figure_display="fit") -> str:
    """Render Markdown with the existing fence owners, optionally recording output for the live editor."""
    import ascii_artist as aa
    import markdown as md

    extras = summoned() if build_time is None else build_time
    renderers = extras | _fence_renderers(md, ascii_artist=aa, dragowing=_dragowing(), blocks=blocks,
                                         ffss_all_axes=ffss_all_axes, figure_display=figure_display)
    toon = renderers["toon"]

    def published_toon(body):
        try:
            return toon(body)
        except (ValueError, TypeError, struct.error):
            # Keep the original block even if TOON decoding fails before dispatch.
            if not body.lstrip().startswith(("scene:", "slides[", "slides:")):
                raise
            return ('<p class="rich-fence-error">⚠️ 画像・スライドの記法、寸法、レイヤーを確認してください。</p>'
                    + md.markdown_to_html(md.code_block(body, "toon")))

    renderers["toon"] = published_toon
    if drawn is not None:
        def record(language, render):
            def draw(body):
                key = fence_key(language, body)
                if key not in drawn:
                    drawn[key] = render(body)
                return drawn[key]
            return draw

        renderers = {language: record(language, render) for language, render in renderers.items()}
    if heading_ids:
        return document_html(source, renderers)
    return md.markdown_to_html(source, raw_html=raw_html, fence_renderers=renderers, definition_lists=True, **notation_options(words=readings(source)))


def render_terminal(source: str, *, color: bool = True, width: int = 80) -> str:
    """🖥️ The same Markdown＋TOON as ``render_fragment``, drawn for a terminal by the same owners: ascii_artist's figures
    as ANSI (plain text with ``color=False``), and an ``ffss`` circuit as its table and stepped frames. A chart and anything
    else whose owner has no text form yet stays as its source."""
    import ascii_artist as aa
    import markdown as md
    from pswlib import render_market as market

    composed, prose = {}, market.prose_options(is_unit, terminal=True, unit_si=unit_si) | {"ruby": readings(source) or True}

    def ffss(value):   # 🪄 FFSS computes, its Markdown goes back through these same terminal renderers
        return md.markdown_to_terminal(ffss_markdown(value), color=color, width=width, fence_renderers=composed, **prose)
    def hints(rows):   # 💡 the same table as in the editor
        return md.markdown_to_terminal(hints_markdown(rows), color=color, width=width, **prose)
    def calculation(value):   # 🧮 the same table (and diagram) as in the HTML
        return md.markdown_to_terminal(calculation_markdown(value), color=color, width=width, fence_renderers=composed, **_calculation_notations(prose))
    def song(value):   # 🎼 the same table as in the HTML
        return md.markdown_to_terminal(_song_toon().song_markdown(value), color=color, width=width, **_calculation_notations(prose))
    def examples(value):   # 🗃️ the same rows as in the HTML
        return md.markdown_to_terminal(examples_markdown(value), color=color, width=width, **prose)
    def onto(value):   # 🕸️ the same checked graph, as ascii_artist's terminal diagram
        return md.markdown_to_terminal(onto_markdown(value), color=color, width=width, fence_renderers=composed, **prose)
    def illustration(name, value):
        try:
            return "\n".join(alt for _, alt in _studio_slides(name, value))
        except (ValueError, TypeError):
            return None
    composed.update(market.terminal_fence_renderers(
        markdown=md, toon=_toon_codec(), ascii_artist=aa, dragowing=_dragowing(),
        kinds={"ffss": ffss, "hints": hints, "onto": onto, "checked-equation": functools.partial(_reviewed_equation, terminal=True), "calculation": calculation, "song": song, "examples": examples, "readings": _readings_table, **_studio_renderers(md, illustration)},
        color=color, width=width, moods=_emoji_for, units=is_unit, unit_si=unit_si,
    ))
    return md.markdown_to_terminal(source, color=color, width=width, fence_renderers=composed, **prose)


def pdf_geometry_svg(data, label="教員免許様式の枠線のみ（文字なし）", *, values=()):
    """Translate indexed coordinates into a native SVG tree; Ironmate serializes it."""
    xml = _module("pdf_geometry_xml", ROOT / "vendor/ironlib/xml_structure.py")

    keys = {"unit", "page", "x", "y", "rects", "strokes"}
    if not keys <= set(data) <= keys | {"overlays", "texts"} or data["unit"] != "0.01pt":
        raise ValueError("invalid PDF geometry schema")
    page = data["page"]
    if set(page) != {"width", "height"} or any(type(v) is not int or not 0 < v <= 200000 for v in page.values()):
        raise ValueError("invalid PDF geometry page")
    w, h = page["width"], page["height"]
    xs, ys = data["x"], data["y"]
    for axis, limit in ((xs, w), (ys, h)):
        if (not isinstance(axis, list) or not axis or len(axis) > 2048
                or any(type(v) is not int or not 0 <= v <= limit for v in axis)
                or sorted(set(axis)) != axis):
            raise ValueError("invalid PDF geometry axis")
    def element(name, attrs, children=()):
        return {"kind": "element", "name": name, "attributes": {key: str(value) for key, value in attrs.items()},
                "children": list(children)}
    rects, strokes = data["rects"], data["strokes"]
    if not isinstance(rects, list) or len(rects) > 10000 or not isinstance(strokes, list) or len(strokes) > 1024:
        raise ValueError("invalid PDF geometry shape count")
    children = []
    for r in rects:
        if (set(r) != {"l", "t", "r", "b"} or any(type(v) is not int for v in r.values())
                or not 0 <= r["l"] < r["r"] < len(xs) or not 0 <= r["t"] < r["b"] < len(ys)):
            raise ValueError("invalid PDF geometry rectangle")
        a, b, c, d = xs[r["l"]], ys[r["t"]], xs[r["r"]], ys[r["b"]]
        children.append(element("rect", {"x": a, "y": b, "width": c-a, "height": d-b, "fill": "#000000"}))
    for line in strokes:
        if (set(line) != {"x1", "y1", "x2", "y2", "width", "dash"}
                or any(type(line[k]) is not int or not 0 <= line[k] <= limit
                       for k, limit in (("x1", w), ("x2", w), ("y1", h), ("y2", h)))
                or type(line["width"]) is not int or not 0 < line["width"] <= 1000
                or not isinstance(line["dash"], list) or len(line["dash"]) > 16
                or any(type(v) is not int or not 0 < v <= 10000 for v in line["dash"])):
            raise ValueError("invalid PDF geometry stroke")
        attrs = {**{k: line[k] for k in ("x1", "y1", "x2", "y2")},
                 "stroke": "#000000", "stroke-width": line["width"], "stroke-linecap": "butt"}
        if line["dash"]:
            attrs["stroke-dasharray"] = " ".join(map(str, line["dash"]))
        children.append(element("line", attrs))
    # The original drawing order places these annotations AFTER the compressed base geometry.
    # Keep the overlay in native SVG; never inject raw path or SVG text from TOON.
    overlays = data.get("overlays", [])
    if not isinstance(overlays, list) or len(overlays) > 256:
        raise ValueError("invalid PDF geometry overlay count")
    def points(values, count):
        if (not isinstance(values, list) or len(values) != count
                or any(type(v) is not int or not 0 <= v <= (w if i % 2 == 0 else h)
                       for i, v in enumerate(values))):
            raise ValueError("invalid PDF geometry overlay coordinates")
        return values
    overlay_nodes = []
    for row in overlays:
        if (not isinstance(row, dict) or type(row.get("width")) is not int
                or not 0 < row["width"] <= 1000):
            raise ValueError("invalid PDF geometry overlay width")
        stroke = {"stroke": "#000000", "stroke-width": row["width"]}
        if row.get("kind") == "white-rect" and set(row) == {"kind", "bounds", "width"}:
            a, b, c, d = points(row["bounds"], 4)
            if a >= c or b >= d:
                raise ValueError("invalid PDF geometry overlay rectangle")
            overlay_nodes.append(element("rect", {**stroke, "x": a, "y": b, "width": c-a, "height": d-b,
                                                     "fill": "#FFFFFF"}))
        elif row.get("kind") == "cubic" and set(row) == {"kind", "start", "segments", "width"}:
            segments = row["segments"]
            if not isinstance(segments, list) or not 1 <= len(segments) <= 1024:
                raise ValueError("invalid PDF geometry overlay segments")
            # SVG's native absolute move and cubic commands; typed integer inputs only.
            path = "M " + " ".join(map(str, points(row["start"], 2)))
            path += "".join(" C " + " ".join(map(str, points(segment, 6))) for segment in segments)
            overlay_nodes.append(element("path", {**stroke, "d": path, "fill": "none",
                                                    "stroke-linecap": "butt", "stroke-linejoin": "round"}))
        else:
            raise ValueError("invalid PDF geometry overlay kind")
    if overlay_nodes:
        children.append(element("g", {"data-pdf-overlay": "true"}, overlay_nodes))
    texts = data.get("texts", [])
    if not isinstance(texts, list) or len(texts) > 1024:
        raise ValueError("invalid PDF geometry text count")
    text_nodes, seen = [], set()
    for row in texts:
        if (not isinstance(row, dict) or set(row) != {"id", "text", "x", "y", "size", "width", "font", "source"}
                or not isinstance(row["id"], str) or not re.fullmatch(r"p[1-9][0-9]*-t[0-9]{3,4}", row["id"])
                or row["id"] in seen or row["font"] not in {"MS-Mincho", "MS-PGothic", "MS-Gothic", "MeiryoUI"} or row["source"] not in ("pdf-text", "edited")
                or not isinstance(row["text"], str) or len(row["text"]) > 200
                or any(type(row[k]) is not int or not 0 <= row[k] <= limit for k, limit in (("x", w), ("y", h)))
                or type(row["size"]) is not int or not 0 < row["size"] <= 10000
                or type(row["width"]) is not int or not 0 < row["width"] <= w):
            raise ValueError("invalid PDF geometry text")
        seen.add(row["id"])
        attrs = {"x": row["x"], "y": row["y"], "font-size": row["size"],
                 "font-family": ("MS Mincho, Noto Serif CJK JP, Hiragino Mincho ProN, serif" if row["font"] == "MS-Mincho"
                                 else "MS Gothic, Noto Sans CJK JP, Meiryo, sans-serif"), "fill": "#000000",
                 "textLength": row["width"], "lengthAdjust": "spacingAndGlyphs",
                 "xml:space": "preserve", "data-pdf-text-id": row["id"]}
        text_nodes.append(element("text", attrs, [{"kind": "text", "text": row["text"]}] if row["text"] else []))
    if text_nodes:
        children.append(element("g", {"data-pdf-text": "true"}, text_nodes))
    # Values are literal text in a separate group with immutable, validated placements.
    # Empty strings represent empty form cells, not placeholder strings in the PDF.
    if values:
        value_nodes = []
        for name, value, pos in values:
            attrs = {"x": pos["x"], "y": pos["y"], "font-size": pos["size"],
                     "font-family": "MS Mincho, Noto Serif CJK JP, serif", "fill": "#000000",
                     "data-pdf-field-name": name, "data-pdf-field-width": pos["width"],
                     "xml:space": "preserve"}
            if pos.get("direction") == "vertical":
                attrs.update({"writing-mode": "vertical-rl", "text-orientation": "upright"})
            if len(value) * pos["size"] > pos["width"]:
                attrs.update(textLength=pos["width"], lengthAdjust="spacingAndGlyphs")
            value_nodes.append(element("text", attrs, [{"kind": "text", "text": value}] if value else []))
        children.append(element("g", {"data-pdf-values": "true"}, value_nodes))
    return xml.structure_to_xml({"schema": xml.SCHEMA, "children": [element("svg", {
        "xmlns": "http://www.w3.org/2000/svg", "viewBox": f"0 0 {w} {h}",
        "width": f"{w/100:.2f}pt", "height": f"{h/100:.2f}pt", "role": "img",
        "aria-label": label}, children)]}).decode("utf-8")


def pdf_geometry_case(data):
    """All original pages in one TOON document, with source text and optional field placements."""
    if (not isinstance(data, dict) or not {"id", "label", "href", "source_sha256", "pages"} <= set(data) <= {"id", "label", "href", "source_sha256", "pages", "fields"}
            or not isinstance(data["id"], str) or not re.fullmatch(r"[a-z][a-z0-9]*", data["id"])
            or data["id"] == "library" or not isinstance(data["label"], str) or not data["label"].strip()
            or not isinstance(data["href"], str) or not data["href"].startswith("https://www.kyoiku.metro.tokyo.lg.jp/")
            or not isinstance(data["source_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", data["source_sha256"])
            or not isinstance(data["pages"], list) or not 1 <= len(data["pages"]) <= 32):
        raise ValueError("invalid PDF form document")
    # Refer to the existing document-field ontology instead of duplicating field metadata.
    known = {row["name"]: row for row in document_fields()} if data.get("fields") else {}
    fields, seen_fields, placements = [], set(), {}
    authored_fields = data.get("fields", [])
    if not isinstance(authored_fields, list) or len(authored_fields) > 64:
        raise ValueError("invalid PDF form fields")
    for field in authored_fields:
        if (not isinstance(field, dict) or set(field) != {"name", "value", "placements"}
                or not isinstance(field["name"], str) or field["name"] not in known or field["name"] in seen_fields
                or not isinstance(field["value"], str) or len(field["value"]) > 100 or re.search(r"[\x00-\x1f\x7f]", field["value"])
                or not isinstance(field["placements"], list) or not 1 <= len(field["placements"]) <= 32):
            raise ValueError("invalid PDF form field")
        name = field["name"]
        seen_fields.add(name)
        fields.append({**known[name], "required": False, "value": field["value"]})
        for pos in field["placements"]:
            if (not isinstance(pos, dict) or not {"page", "x", "y", "width", "size"} <= set(pos) <= {"page", "x", "y", "width", "size", "direction"}
                    or pos.get("direction", "horizontal") not in ("horizontal", "vertical")
                    or any(type(pos[key]) is not int for key in ("page", "x", "y", "width", "size"))
                    or not 1 <= pos["page"] <= len(data["pages"])):
                raise ValueError("invalid PDF form field placement")
            entry = data["pages"][pos["page"]-1]
            dim = entry.get("geometry", {}).get("page", {}) if isinstance(entry, dict) and isinstance(entry.get("geometry"), dict) else {}
            if not isinstance(dim, dict) or set(dim) != {"width","height"} or any(type(v) is not int for v in dim.values()):
                raise ValueError("invalid PDF form field page")
            vertical = pos.get("direction") == "vertical"
            fits = (pos["size"] <= pos["x"] <= dim["width"] and 0 <= pos["y"] < pos["y"]+pos["width"] <= dim["height"]) if vertical else (
                0 <= pos["x"] < pos["x"]+pos["width"] <= dim["width"] and pos["size"] <= pos["y"] <= dim["height"])
            if not 0 < pos["size"] <= 10000 or not fits:
                raise ValueError("invalid PDF form field placement")
            placements.setdefault(pos["page"], []).append((name, field["value"], pos))
    pages, omissions, sizes, text_rows = [], [], [], []
    for number, row in enumerate(data["pages"], 1):
        if (not isinstance(row, dict) or set(row) != {"number", "omitted_drawings", "omitted_images", "geometry"}
                or type(row["number"]) is not int or row["number"] != number
                or any(type(row[key]) is not int or row[key] < 0 for key in ("omitted_drawings", "omitted_images"))):
            raise ValueError("invalid PDF form page order or omission count")
        geometry = row["geometry"]
        page_texts = geometry.get("texts", [])
        svg = pdf_geometry_svg(geometry, f'{data["label"]} {number}頁の座標表示（学習用）', values=placements.get(number, ()))
        if any(not row["id"].startswith(f"p{number}-") for row in page_texts):
            raise ValueError("invalid PDF form text page")
        text_rows.extend({"id": row["id"], "text": row["text"], "page": number} for row in page_texts)
        sizes.append(geometry["page"])
        # The print projection is frames only. The preview makes omitted objects explicit on each affected page.
        note = (f'{number} / {len(data["pages"])} 頁'
                + (f'（未対応図形 {row["omitted_drawings"]}・画像 {row["omitted_images"]} を省略）'
                   if row["omitted_drawings"] or row["omitted_images"] else ""))
        if row["omitted_drawings"] or row["omitted_images"]:
            omissions.append(note)
        pages.append(f'<p class="pdf-geometry-page-note">{html.escape(note)}</p>' + svg)
    if any(size != sizes[0] for size in sizes):
        # Current library originals have one physical page size per source. Never silently scale mixed sizes.
        raise ValueError("mixed PDF form page sizes")
    w, h = sizes[0]["width"]/100, sizes[0]["height"]/100
    toon = _toon().dump_toon(data)
    title = data["label"] + f'・全{len(pages)}頁の枠線'
    note = "学習用の見本で、提出には使えません。もとは[東京都教育委員会の様式](" + data["href"] + ")。この様式は東京都版の複製で、他県では書式が異なります。"
    if text_rows:
        note += " 配布時の第1頁の横書きの文字は、もとの PDF から読み取りました（別のフォントで代用）。回転した文字と第2頁の文字は配布時には入っていません。端末内で確認して追記した文字は別の編集済みTOONとして扱い、原本全体との照合は別に行います。"
    else:
        note += " 文字なし。"
    if data["id"] == "geometry":
        note += " [1頁目を確かめた記録](https://github.com/myon-bioinformatics/Aoi/blob/ad4567ec433635c204d11d01de47239aaffea907/research/pdf-form-layout/README.md)。"
    if omissions:
        note += " " + "、".join(omissions) + "。"
    return {
        "id": data["id"], "label": title + ("・様式" if text_rows else "（文字なし）") + ("（一部図形省略）" if omissions else ""),
        "texts": text_rows, "fields": fields,
        "official": {"href": data["href"], "sha256": data["source_sha256"],
                     "pages": [{"number": row["number"], **row["geometry"]["page"],
                                "texts": len(row["geometry"].get("texts", [])),
                                "omitted_drawings": row["omitted_drawings"],
                                "omitted_images": row["omitted_images"]} for row in data["pages"]]},
        "source_note": f"# {title}\n\n{note}\n\n```toon\n",
        "source": f"# {title}\n\n{note}\n\n```toon\n" + toon.rstrip() + "\n```\n",
        "toon": toon,
        "paged": paged_sections(pages),
        "css": PAGED_CSS + f"@page{{size:{w:.2f}pt {h:.2f}pt;margin:0}}html,body{{margin:0;padding:0;background:white}}"
               "svg{display:block;width:100%;height:auto;background:white;margin:auto}"
               f"@media screen{{svg{{max-width:{w:.2f}pt}}.pdf-geometry-page-note{{text-align:center;color:#374151;margin:.5rem 0}}}}"
               # Reuse the Markdown page break, but keep the absolutely positioned SVG at the original physical coordinates.
               # The flow box is slightly shorter than the page to avoid Chromium's fractional-pixel extra blank page.
               f"@media print{{.markdown-page{{position:relative;width:100%;max-width:none;height:calc({h:.2f}pt - 1px);margin:0;padding:0}}"
               ".pdf-geometry-page-note{display:none}"
               f"svg{{position:absolute;left:0;top:0;margin:0;width:{w:.2f}pt;height:{h:.2f}pt;max-width:none;max-height:none}}}}",
    }


def pdf_form_documents():
    """The authored ``pdfForms`` as the whole documents people save and open: IDs, page numbers and constants are filled in."""
    forms = _manifest()["pdfForms"]
    if not isinstance(forms, dict) or next(iter(forms), None) != "geometry":
        raise ValueError("invalid PDF form list or order")
    documents = []
    for key, form in forms.items():
        width, height = form.pop("size")
        pages, fields = [], {}
        for number, page in enumerate(form["pages"], 1):
            font, omitted = page.pop("font", None), {name: page.pop(name, 0) for name in ("omitted_drawings", "omitted_images")}
            geometry = {"unit": "0.01pt", "page": {"width": width, "height": height}, **page, "strokes": [
                {**row, "width": row.get("width", 14), "dash": [int(size) for size in str(row.get("dash", "")).split()]}
                for row in page.get("strokes", [])]}
            if "texts" in page:
                geometry["texts"] = [{"id": f"p{number}-t{index:03}", **row, "font": row.get("font", font), "source": "pdf-text"}
                                     for index, row in enumerate(page["texts"], 1)]
            pages.append({"number": number, **omitted, "geometry": geometry})
        for row in form.get("fields", []):
            fields.setdefault(row.pop("name"), []).append({"page": 1, **row})
        documents.append({"id": key, **form, "pages": pages, "fields": [
            {"name": name, "value": "", "placements": placements} for name, placements in fields.items()]})
    return documents


def pdf_form_cases():
    """The ordered original documents, not separate dropdown items per page."""
    return [pdf_geometry_case(document) for document in pdf_form_documents()]


def document_field_groups(source, fields):
    """🗂️ The fields under the heading their table cells stand below in the manuscript, as (heading, fields) in its order."""
    import markdown as md

    marked = {f'［{field["name"]}］': field for field in fields}
    groups, title = {}, ""
    for block in md.markdown_to_blocks(source):
        if block["kind"] == "heading":
            title = block["text"]
        elif block["kind"] == "table":
            for cell in (cell for row in block["rows"][1:] for cell in row if cell in marked):
                groups.setdefault(title, []).append(marked[cell])
    return list(groups.items())


def document_field_form(fields, *, scope, state, geometry=False, groups=None):
    """One field definition and control renderer in the PDF workshop. ``groups`` (``document_field_groups``)
    puts the same fields on one card per group, side by side in a row that scrolls sideways."""
    if not scope.startswith("pdf-studio"):
        raise ValueError("structured application fields belong in the PDF workshop")
    controls = lambda rows: "".join(
        f'<label>{html.escape(row["label"])}'
        + ("（必須）" if row["required"] else "") +
        # 📄 PDF工房の記入欄は日本語ラベルだけを見せる。変数名と URN は data-ontology に残す（#842）
        f'<input class="ui-input" name="{row["name"]}"'
        f' data-ontology="{row["ontology"]}" maxlength="100" autocomplete="off"'
        + f' placeholder="{html.escape(row["label"], quote=True)}"'
        + (f' value="{html.escape(row["value"], quote=True)}"' if geometry else "")
        + (' required' if row["required"] else '') + '></label>'
        for row in rows)
    field_controls = controls(fields) if groups is None else '<div class="field-groups">' + "".join(
        f'<fieldset><legend>{html.escape(title)}</legend>{controls(rows)}</fieldset>' for title, rows in groups) + '</div>'
    return (
        f'<details id="{scope}-fields" {state}><summary>文書の値を入力</summary>'
        + '<p>値はこの端末内だけで使い、自動保存しません。</p>'
        + f'<form id="{scope}-field-form" data-chrome-private>' + field_controls
        + '<button class="ui-button" type="reset">入力をクリア</button></form></details>')


PDF_LOCAL_REVIEW_HELPERS_JS = r"""
const pdfReviewText = value => String(value??"").replace(/\r\n?/g,"\n").normalize("NFC");
const pdfReviewPosition = (item, viewport, dim, Util) => {
  if (!Array.isArray(item.transform) || item.transform.length!==6 || !item.transform.every(Number.isFinite)
      || !(viewport.width>0 && viewport.height>0) || typeof item.width!=="number" || !Number.isFinite(item.width)) return null;
  const m=Util.transform(viewport.transform,item.transform);
  // This slice supports horizontal native text only, not guessed rotated/image geometry.
  if (!m.every(Number.isFinite) || Math.abs(m[1])>1e-6 || Math.abs(m[2])>1e-6 || m[0]<=0 || m[3]>=0
      || Math.abs(viewport.width*100-dim.width)>100 || Math.abs(viewport.height*100-dim.height)>100) return null;
  const x=Math.round(m[4]*100),y=Math.round(m[5]*100),size=Math.round(-m[3]*100),width=Math.round(item.width*100);
  if (x<0 || x+width>dim.width || y<size || y>dim.height || width<1 || size<1 || size>10000) return null;
  return {x,y,size,width,font:"MS-Gothic"};
};
const pdfReviewManualPosition = (values, dim) => {
  if(!dim || !Array.isArray(values) || values.length!==4 || values.some(v=>typeof v!=="string"||!v.trim()||!Number.isFinite(Number(v))))return null;
  const [x,y,size,width]=values.map(v=>Math.round(Number(v)*100));
  if(x<0||width<1||x+width>dim.width||size<1||size>10000||y<size||y>dim.height)return null;
  return {x,y,size,width,font:"MS-Gothic"};
};
const pdfLocalSupplementValid = (row, number, dim) => {
  if (!row || !dim || Object.keys(row).sort().join(",")!=="font,id,size,source,text,width,x,y"
      || typeof row.id!=="string" || !new RegExp("^p"+number+"-t[1-9][0-9]{3}$").test(row.id)
      || row.source!=="edited" || !["MS-Mincho","MS-PGothic","MS-Gothic","MeiryoUI"].includes(row.font)
      || typeof row.text!=="string" || row.text.length>200 || /[\x00-\x1f\x7f]/.test(row.text)
      || !["x","y","size","width"].every(k=>Number.isInteger(row[k]))) return false;
  return row.x>=0 && row.width>0 && row.x+row.width<=dim.width && row.size>0 && row.size<=10000
    && row.y>=row.size && row.y<=dim.height;
};
const pdfLocalSupplementNode = (doc,svg,row) => {
  const ns="http://www.w3.org/2000/svg";
  let group=svg.querySelector('g[data-pdf-text]');
  if (!group) {group=doc.createElementNS(ns,"g"); group.setAttribute("data-pdf-text","true");
    svg.insertBefore(group,svg.querySelector('g[data-pdf-values]'));}
  const node=doc.createElementNS(ns,"text");
  for (const [key,value] of Object.entries({
    x:row.x,y:row.y,"font-size":row.size,
    "font-family":row.font==="MS-Mincho"?"MS Mincho, Noto Serif CJK JP, Hiragino Mincho ProN, serif":
      "MS Gothic, Noto Sans CJK JP, Meiryo, sans-serif",
    fill:"#000000",textLength:row.width,lengthAdjust:"spacingAndGlyphs","data-pdf-text-id":row.id,
  })) node.setAttribute(key,String(value));
  node.setAttributeNS("http://www.w3.org/XML/1998/namespace","xml:space","preserve");
  node.textContent=row.text;group.append(node);
};
const pdfReviewInputs = (item,review,outputs) => {
  const expected={source_sha256:item.official.sha256,pages:[]},observed={source_sha256:item.official.sha256,pages:[]};
  for (const page of review.pages) {
    const rows=outputs.get(page.number);
    expected.pages.push({number:page.number,inventory_verified:page.inventoryVerified,regions:
      page.regions.map(r=>({id:r.id,kind:r.kind,text:r.expected}))});
    if (!rows) continue;
    const mapped=new Set(),regions=[];
    for (const region of page.regions) {
      const id=region.mappedId;
      if (id && mapped.has(id)) throw new Error("一つの出力文字に二つの原本領域を対応できません");
      if(id) mapped.add(id);
      regions.push({id:region.id,native:region.native,ocr_candidates:region.ocr,reviewed_text:region.reviewed,
                    rendered:id&&rows.has(id)?rows.get(id):null});
    }
    let extra=0;
    for (const [id,text] of rows) if(!mapped.has(id))
      regions.push({id:"extra-"+(++extra),native:null,ocr_candidates:[],reviewed_text:null,rendered:text});
    observed.pages.push({number:page.number,inventory_checked:page.outputChecked,regions});
  }
  for (const [number,rows] of outputs) if(!review.pages.some(p=>p.number===number))
    observed.pages.push({number,inventory_checked:false,regions:[]});
  return {expected,observed};
};
const pdfReviewAutoMap = (page,rows) => {
  if(!rows)return;
  const rowCounts=new Map(),nativeCounts=new Map();
  for(const region of page.regions){const k=pdfReviewText(region.expected);nativeCounts.set(k,(nativeCounts.get(k)||0)+1);}
  for(const [id,text] of rows){const k=pdfReviewText(text);const group=rowCounts.get(k)||[];group.push(id);rowCounts.set(k,group);}
  const used=new Set(page.regions.map(r=>r.mappedId).filter(Boolean));
  for(const region of page.regions) {
    if(region.mappedId)continue;
    const key=pdfReviewText(region.expected),matches=rowCounts.get(key)||[];
    if(nativeCounts.get(key)===1&&matches.length===1&&!used.has(matches[0])){
      region.mappedId=matches[0];used.add(matches[0]);
    }
  }
};
"""


PDF_FRAME_HELPERS_JS = r"""
// Work in original 0.01pt coordinates; no second drawing/print engine.
const pdfFrameBounds = geometry => {
  const {page, x, y, rects, strokes} = geometry;
  const axis = (a, max) => Array.isArray(a) && a.length && a.length<=2048 &&
    a.every((v,i)=>Number.isInteger(v)&&v>=0&&v<=max&&(!i||v>a[i-1]));
  if(!Number.isInteger(page.width)||!Number.isInteger(page.height)||page.width<=0||page.height<=0||
     !axis(x,page.width)||!axis(y,page.height)||!Array.isArray(rects)||rects.length>10000||!Array.isArray(strokes)||strokes.length>1024)
    throw new Error("枠線の座標が不正です");
  const out=rects.map(r=>{
    if(Object.keys(r).sort().join(",")!=="b,l,r,t" || !Object.values(r).every(Number.isInteger) ||
       r.l<0||r.r>=x.length||r.l>=r.r||r.t<0||r.b>=y.length||r.t>=r.b)throw new Error("枠線の矩形が不正です");
    return [x[r.l],y[r.t],x[r.r],y[r.b]];
  });
  for(const l of strokes)out.push([l.x1,l.y1,l.x2,l.y2]);
  if(out.some((b,i)=>!pdfFrameValid(b,page,i<rects.length)))throw new Error("枠線が頁の外です");
  return out;
};
const pdfFrameValid=(b,dim,rect)=>Array.isArray(b)&&b.length===4&&
  b.every((v,i)=>Number.isInteger(v)&&v>=0&&v<=(i%2?dim.height:dim.width))&&
  (!rect||(b[0]<b[2]&&b[1]<b[3]));
const pdfFrameKey=(page,index)=>page+"/"+index;
const pdfFrameEqual=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
const pdfFrameOverlay=(geometry,page,edits)=>{
  const bounds=pdfFrameBounds(geometry), count=geometry.rects.length;
  let touched=false;
  for(let i=0;i<bounds.length;i++){
    const b=edits.get(pdfFrameKey(page,i));
    if(!b)continue;
    if(!pdfFrameValid(b,geometry.page,i<count))throw new Error("枠線が頁の外です");
    bounds[i]=b;touched=true;
  }
  if(!touched)return;
  const x=[...new Set([...geometry.x,...bounds.slice(0,count).flatMap(b=>[b[0],b[2]])])].sort((a,b)=>a-b);
  const y=[...new Set([...geometry.y,...bounds.slice(0,count).flatMap(b=>[b[1],b[3]])])].sort((a,b)=>a-b);
  if(x.length>2048||y.length>2048)throw new Error("枠線の座標数が上限です");
  geometry.x=x;geometry.y=y;
  geometry.rects=bounds.slice(0,count).map(b=>({l:x.indexOf(b[0]),t:y.indexOf(b[1]),r:x.indexOf(b[2]),b:y.indexOf(b[3])}));
  geometry.strokes=geometry.strokes.map((l,i)=>({...l,x1:bounds[count+i][0],y1:bounds[count+i][1],x2:bounds[count+i][2],y2:bounds[count+i][3]}));
};
const pdfFrameRead=(original,incoming)=>{
  const edits=new Map();
  for(const page of incoming.pages){
    const prior=original.pages.find(p=>p.number===page.number);
    if(!prior)throw new Error("枠線の頁が一致しません");
    if(!page.geometry?.page||!["x","y","rects","strokes"].every(key=>Object.hasOwn(page.geometry,key)))
      throw new Error("原本の座標または頁が一致しません");
    const a=pdfFrameBounds(prior.geometry), b=pdfFrameBounds(page.geometry);
    if(a.length!==b.length||prior.geometry.rects.length!==page.geometry.rects.length)
      throw new Error("枠線の数が一致しません");
    for(let i=0;i<a.length;i++)if(!pdfFrameEqual(a[i],b[i]))edits.set(pdfFrameKey(page.number,i),b[i]);
    const candidate=structuredClone(prior.geometry);
    pdfFrameOverlay(candidate,page.number,edits);
    for(const key of ["x","y","rects","strokes"]){
      if(JSON.stringify(candidate[key])!==JSON.stringify(page.geometry[key]))throw new Error("枠線の構造が一致しません");
      page.geometry[key]=prior.geometry[key];
    }
  }
  return edits;
};
const pdfFrameNodes=svg=>[...svg.children].filter(n=>["rect","line"].includes(n.localName));
const pdfFrameNodeBounds=n=>n.localName==="rect"?
  [Number(n.getAttribute("x")),Number(n.getAttribute("y")),
   Number(n.getAttribute("x"))+Number(n.getAttribute("width")),Number(n.getAttribute("y"))+Number(n.getAttribute("height"))]:
  ["x1","y1","x2","y2"].map(k=>Number(n.getAttribute(k)));
const pdfFramePaint=(n,b)=>{
  const attrs=n.localName==="rect"?{x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1]}:{x1:b[0],y1:b[1],x2:b[2],y2:b[3]};
  for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));
};
const pdfFrameDrag=(a,dx,dy,mode,dim,rect)=>{
  const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,Math.round(v)));
  if(mode==="move"){
    dx=clamp(dx,-Math.min(a[0],a[2]),dim.width-Math.max(a[0],a[2]));
    dy=clamp(dy,-Math.min(a[1],a[3]),dim.height-Math.max(a[1],a[3]));
    return [a[0]+dx,a[1]+dy,a[2]+dx,a[3]+dy];
  }
  const b=[...a];
  if(!rect){const i=mode==="first"?0:2;b[i]=clamp(a[i]+dx,0,dim.width);b[i+1]=clamp(a[i+1]+dy,0,dim.height);}
  else{
    if(mode.includes("w"))b[0]=clamp(a[0]+dx,0,a[2]-1);
    if(mode.includes("e"))b[2]=clamp(a[2]+dx,a[0]+1,dim.width);
    if(mode.includes("n"))b[1]=clamp(a[1]+dy,0,a[3]-1);
    if(mode.includes("s"))b[3]=clamp(a[3]+dy,a[1]+1,dim.height);
  }
  return b;
};
"""


PDF_STUDIO_JS = r"""
import { pythonRoom } from "./vendor/pswb/js/async-task.js";
import { bindHand } from "./vendor/pswb/js/hand.js";
import { bindArtifactTabs } from "./vendor/pswb/js/artifact-tabs.js";
import { pagerSet } from "./vendor/pswb/js/pager.js";
import { bindOperationBar } from "./vendor/pswb/js/ui.js";
const panel = document.getElementById('pdf-studio-panel');
const config = JSON.parse(panel.querySelector('#pdf-studio-config').textContent);
const fieldsPanel = panel.querySelector('#pdf-studio-fields'), fieldForm = panel.querySelector('#pdf-studio-field-form');
const status = panel.querySelector('#pdf-studio-status'), preview = panel.querySelector('#pdf-studio-preview');
const picker = panel.querySelector('#pdf-studio-case'), source = panel.querySelector('#pdf-studio-source');
const originalEdit = panel.querySelector("#pdf-studio-original-draft");
const originalState = panel.querySelector("#pdf-studio-original-status");
const originalOpen = panel.querySelector("#pdf-studio-original-load");
const originalFile = panel.querySelector("#pdf-studio-original-file");
const originalApply = panel.querySelector("#pdf-studio-original-apply");
let originalDraftCase, originalDraftRevision, manuscriptRoom, originalLoadTicket=0, originalDraftPending=false;
const prepareManuscript = async text => {
  manuscriptRoom ??= pythonRoom({runtime:config.manuscript_runtime, sources:config.manuscript_sources, module:"makimono_pyodide"});
  if (!manuscriptRoom.ready) await manuscriptRoom.boot();
  return JSON.parse(await manuscriptRoom.call("invoke_json",["rich_markdown","prepare_application_manuscript",
    JSON.stringify({args:[text, config.fields]})]));
};
const geometryCase = () => config.geometries.find(item => item.id === picker.value);
const selected = () => geometryCase() || config;
const textPanel = panel.querySelector('#pdf-studio-text'), textVisible = panel.querySelector('#pdf-studio-text-visible');
const viewFrames = panel.querySelector('#pdf-studio-view-frames');
const textChoice = panel.querySelector('#pdf-studio-text-choice'), textValue = panel.querySelector('#pdf-studio-text-value');
const mode = panel.querySelector("#pdf-studio-mode"), unlock = panel.querySelector("#pdf-studio-text-unlock");
const valuePanels = [...panel.querySelectorAll("[data-pdf-value-case]")];
const valuesPanelFor = item => valuePanels.find(node=>node.dataset.pdfValueCase===item.id);
const valuesFor = item => new Map([...(valuesPanelFor(item)?.querySelectorAll("input[name]")||[])].map(input=>[input.name,input.value]));
const textEdits = new Map(); // only in this view; no storage or network access
const frameEdits=new Map(), framesFor=item=>frameEdits.get(item.id)||new Map();
const framePanel=panel.querySelector("#pdf-studio-frame-edit"), frameUnlock=panel.querySelector("#pdf-studio-frame-unlock"),
      frameReset=panel.querySelector("#pdf-studio-frame-reset"), frameNext=panel.querySelector("#pdf-studio-frame-next");
let currentFrame=null, frameBindings=[];
const clearFrameEditor=()=>{
  for(const b of frameBindings)b.dispose();
  frameBindings=[];currentFrame=null;frameReset.disabled=true;frameNext.disabled=true;frameNext.textContent="重なる枠線を選び直す";
};

const localSupplements = new Map(); // verified additions to the local draft; never modify the shipped original
const supplementsFor = item=>localSupplements.get(item.id)||new Map();
const allTextRows = item=>[...item.texts,...Array.from(supplementsFor(item),([page,rows])=>
  rows.map(r=>({id:r.id,text:r.text,page}))).flat()];
let editRevision = 0; // no persistence; prevents an older async import replacing newer edits
const editsFor = item => textEdits.get(item.id) || new Map();
const currentText = () => geometryCase() ? allTextRows(geometryCase()).find(row => row.id === textChoice.value) : undefined;
const readText = () => {
  const row = currentText(), item = geometryCase();
  const edits = row ? editsFor(item) : null;
  textValue.value = row && edits.has(row.id) ? edits.get(row.id) : "";
  textValue.placeholder = row ? (edits.has(row.id) && textValue.value === "" ? "（空文字に修正済み）" : row.text) : "文字を修正";
};
const geometryProjection = item => {
  const template = document.createElement('template');
  template.innerHTML = item.paged;
  for(const [pageIndex,svg] of [...template.content.querySelectorAll(".markdown-page svg")].entries()){
    pdfFrameNodes(svg).forEach((node,index)=>{
      const b=framesFor(item).get(pdfFrameKey(pageIndex+1,index));
      if(b)pdfFramePaint(node,b);
    });
  }

  if(textVisible.checked) for(const [page,rows] of supplementsFor(item)) {
    const svg=template.content.querySelector("#page-"+page+" svg");
    if(!svg)throw new Error("追記する頁が一致しません");
    for(const row of rows)pdfLocalSupplementNode(template.content.ownerDocument,svg,row);
  }
  if (!textVisible.checked) template.content.querySelectorAll('[data-pdf-text],[data-pdf-values]').forEach(node => node.remove());
  else for (const node of template.content.querySelectorAll('[data-pdf-text-id]')) {
    const value = editsFor(item).get(node.dataset.pdfTextId);
    if (value !== undefined) node.textContent = value; // literal text; no markup or arbitrary geometry
  }
  if (textVisible.checked) {
    const values = valuesFor(item);
    for (const node of template.content.querySelectorAll('[data-pdf-field-name]')) {
      const value = values.get(node.dataset.pdfFieldName) || "";
      node.textContent = value;
      const width = Number(node.dataset.pdfFieldWidth), size = Number(node.getAttribute("font-size"));
      if ([...value].length * size > width) {
        node.setAttribute("textLength",String(width));node.setAttribute("lengthAdjust","spacingAndGlyphs");
      } else {node.removeAttribute("textLength");node.removeAttribute("lengthAdjust");}
    }
  }
  return template.innerHTML;
};
const projection = (required = true) => {
  const item = selected();
  return pagedDocument(item !== config ? geometryProjection(item) : fillDocumentFields(config, fieldForm, fieldsPanel, required), item.css);
};
// Use the existing Ironmate room only when exporting edited structured data.
const askToon = (op,input) => new Promise((resolve,reject)=>{
  const local = ["pdf-coverage","application-assess"].includes(op);
  const target = local ? panel : document;
  const claim = target.dispatchEvent(new CustomEvent("ui-toon",{cancelable:true,bubbles:local,detail:{op,input,resolve,reject}}));
  if (claim) reject(new Error("TOON変換を利用できません"));
});
async function editedToon(item) {
  const edits = new Map(editsFor(item));
  const values = valuesFor(item), frameSnapshot=new Map(framesFor(item));
  if (!edits.size && !frameSnapshot.size && !Array.from(supplementsFor(item).values()).some(rows=>rows.length) && !item.fields.some(row=>values.get(row.name)!==row.value)) return item.toon;
  const doc = await askToon("parse",item.toon);
  for(const page of doc.pages){
    pdfFrameOverlay(page.geometry,page.number,frameSnapshot);
    const rows=supplementsFor(item).get(page.number)||[];
    if(rows.length)page.geometry.texts=[...(page.geometry.texts||[]),...rows.map(row=>({...row}))];
  }
  for (const page of doc.pages) for (const row of page.geometry.texts || []) {
    if (edits.has(row.id)) {
      row.text = edits.get(row.id);
      // Retain the origin but distinguish a correction from an unedited extracted value.
      row.source = "edited";
      edits.delete(row.id);
    }
  }
  if (edits.size) throw new Error("文書の文字IDが一致しません");
  for (const field of doc.fields || []) field.value=values.get(field.name)??field.value;
  return (await askToon("dump",doc)).trimEnd() + "\n";
}
const update = () => {
  const item = selected();
  const geometry = item !== config;
  fieldsPanel.hidden = geometry;
  mode.hidden = !geometry;
  framePanel.hidden=!geometry;clearFrameEditor();
  textPanel.hidden = !geometry || !allTextRows(item).length || !textVisible.checked;
  for (const node of valuePanels) node.hidden = !geometry || node.dataset.pdfValueCase!==item.id || !textVisible.checked;
  textValue.disabled = !unlock.checked;
  textChoice.disabled = !unlock.checked;
  textPanel.querySelector("[data-pdf-text-reset]").disabled = !unlock.checked;
  if (!textPanel.hidden) {
    const before = textChoice.value;
    textChoice.replaceChildren(...allTextRows(item).map(row => new Option(row.page + "頁 " + row.id + " " + row.text.slice(0,24),row.id)));
    if (allTextRows(item).some(row=>row.id===before)) textChoice.value=before;
    readText();
  }
  source.value = item.source; // immutable source; edited values are saved as a separate exported TOON
  refreshPreview();
};
textChoice.addEventListener("change",()=>{++editRevision;readText();});
for (const choice of [viewFrames, textVisible]) choice.addEventListener("change",()=>{++editRevision;reviewInvalidateOutput();update();});
unlock.addEventListener("change",()=>{++editRevision;update();});
for (const node of valuePanels) {
  const form = node.querySelector("form");
  form.addEventListener("submit",event=>event.preventDefault());
  form.addEventListener("input",()=>{++editRevision;refreshPreview();status.textContent="プレビューに反映しました。未入力の欄は印刷で空欄です。";});
  form.addEventListener("reset",()=>{++editRevision;setTimeout(()=>{refreshPreview();status.textContent="";},0);});
}
textValue.addEventListener("input",()=>{
  const row=currentText(),item=geometryCase();
  if (!unlock.checked || !row || !item || textValue.value.length>200) return;
  ++editRevision;
  if (!textEdits.has(item.id)) textEdits.set(item.id,new Map());
  const edits=textEdits.get(item.id);
  if (textValue.value===row.text) edits.delete(row.id);else edits.set(row.id,textValue.value);
  textValue.placeholder = edits.has(row.id) && textValue.value === "" ? "（空文字に修正済み）" : row.text;
  // Avoid resetting the selector, input focus or original on each edit.
  reviewInvalidateOutput();refreshPreview();
});
textPanel.querySelector("[data-pdf-text-reset]").addEventListener("click",()=>{
  const row=currentText(),item=geometryCase();if(!unlock.checked||!row||!item)return;
  ++editRevision;
  const edits=editsFor(item);
  edits.delete(row.id);
  if(!edits.size)textEdits.delete(item.id);
  readText();reviewInvalidateOutput();refreshPreview();
});
picker.addEventListener('change', () => {++editRevision;unlock.checked=false;frameUnlock.checked=false;update();});
// A geometry-only manual action is an explicit request to see that control.
// Reveal its existing first sample before the common anchor handler scrolls;
// opening the workshop still starts in the authored casebook, and drafts stay intact.
document.addEventListener('click', event => {
  if (panel.isConnected && event.target.closest?.('a[href="#pdf-studio-original-edit"]'))
    panel.querySelector("#pdf-studio-original-edit").open=true;
  if (!panel.isConnected || !event.target.closest?.('#pdf-studio-manual a[href="#pdf-studio-mode"]') || geometryCase()) return;
  picker.value = config.geometries[0].id;
  picker.dispatchEvent(new Event('change', {bubbles: true}));
}, true);
fieldForm.addEventListener('submit', event => event.preventDefault());
fieldForm.addEventListener('input', () => {++editRevision;update();});
fieldForm.addEventListener('reset', () => {++editRevision;setTimeout(update, 0);});
const bindFrameEditor=()=>{
  clearFrameEditor();
  const item=geometryCase();if(!item||!frameUnlock.checked||!preview.contentDocument)return;
  const doc=preview.contentDocument,ns="http://www.w3.org/2000/svg";
  const base=doc.createElement("template");base.innerHTML=item.paged;
  const make=(tag,attrs)=>{const el=doc.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));return el};
  for(const [pageIndex,svg] of [...doc.querySelectorAll(".markdown-page svg")].entries()){
    const page=pageIndex+1,nodes=pdfFrameNodes(svg),origins=pdfFrameNodes(base.content.querySelectorAll(".markdown-page svg")[pageIndex]).map(pdfFrameNodeBounds), dim={width:svg.viewBox.baseVal.width,height:svg.viewBox.baseVal.height};
    const box=()=>svg.getBoundingClientRect();
    const local=p=>{const r=box();return{x:p.x*dim.width/r.width,y:p.y*dim.height/r.height}};
    const units=()=>Math.max(dim.width/box().width,dim.height/box().height);
    const overlay=make("g",{"data-pdf-frame-editor":"true","pointer-events":"none"});
    svg.append(overlay);
    svg.style.touchAction="none";
    let selected=null,gesture=null,candidates=[];
    const handles=(b,rect)=>{
      if(!rect)return [["first",b[0],b[1]],["last",b[2],b[3]]];
      const [l,t,r,d]=b,x=(l+r)/2,y=(t+d)/2;
      if((d-t)/units()<10)return [["w",l,y],["e",r,y]];
      if((r-l)/units()<10)return [["n",x,t],["s",x,d]];
      return [["nw",l,t],["n",x,t],["ne",r,t],["e",r,y],["se",r,d],["s",x,d],["sw",l,d],["w",l,y]];
    };
    const distance=(p,b,rect)=>{
      if(rect)return Math.hypot(Math.max(b[0]-p.x,0,p.x-b[2]),Math.max(b[1]-p.y,0,p.y-b[3]));
      const vx=b[2]-b[0],vy=b[3]-b[1],n=vx*vx+vy*vy;
      const t=n?Math.max(0,Math.min(1,((p.x-b[0])*vx+(p.y-b[1])*vy)/n)):0;
      return Math.hypot(p.x-b[0]-t*vx,p.y-b[1]-t*vy);
    };
    const paint=()=>{
      overlay.replaceChildren();
      if(selected===null||currentFrame?.page!==page)return;
      const node=nodes[selected],b=pdfFrameNodeBounds(node),rect=node.localName==="rect",u=units();
      overlay.append(make(node.localName,rect?{x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1],fill:"none",stroke:"#1269da","stroke-width":3*u}:
        {x1:b[0],y1:b[1],x2:b[2],y2:b[3],stroke:"#1269da","stroke-width":3*u}));
      for(const [mode,x,y] of handles(b,rect))overlay.append(make("circle",{cx:x,cy:y,r:5*u,fill:"#ffffff",stroke:"#1269da","stroke-width":2*u,"data-pdf-frame-handle":mode}));
    };
    const commit=b=>{
      if(selected===null)return;
      const key=pdfFrameKey(page,selected),draft=new Map(framesFor(item));
      // The authored frame is always obtained from the unmodified existing SVG projection.
      const original=origins[selected];
      if(pdfFrameEqual(b,original))draft.delete(key);else draft.set(key,b);
      frameEdits.set(item.id,draft);++editRevision;reviewInvalidateOutput();
      status.textContent="枠線を変更しました。学習用。座標・文字TOONに保存できます。";
    };
    const selectFrame=()=>{
      currentFrame={page,index:selected,reset:()=>{
        const b=origins[selected];
        pdfFramePaint(nodes[selected],b);commit(b);paint();
      },next:()=>{
        if(gesture||candidates.length<2)return;
        selected=candidates[(candidates.indexOf(selected)+1)%candidates.length];
        selectFrame();
      }};
      for(const g of doc.querySelectorAll("[data-pdf-frame-editor]"))g.replaceChildren();
      frameReset.disabled=false;
      frameNext.disabled=candidates.length<2;
      frameNext.textContent="重なる枠線を選び直す"+(candidates.length>1?
        "（"+(candidates.indexOf(selected)+1)+"/"+candidates.length+" "+(nodes[selected].localName==="line"?"線":"矩形")+"）":"");
      paint();
    };
    const binding=bindHand(svg,{
      grab(point,{turning}){
        if(turning)return false;
        const p=local(point),u=units();
        let mode="move";
        if(currentFrame?.page===page&&selected!==null){
          const b=pdfFrameNodeBounds(nodes[selected]);
          const handle=handles(b,nodes[selected].localName==="rect").find(([,x,y])=>Math.hypot(p.x-x,p.y-y)<=10*u);
          if(handle)mode=handle[0];
          else if(distance(p,b,nodes[selected].localName==="rect")>12*u)selected=null;
        }else selected=null;
        if(mode==="move"){
          // Nearest first; exact overlaps start with the topmost drawn element.
          // Retain the explicit selection for the next drag rather than silently
          // changing the target when several nearby shapes are present.
          candidates=nodes.map((n,i)=>({i,d:distance(p,pdfFrameNodeBounds(n),n.localName==="rect")}))
            .filter(({d})=>d<12*u).sort((a,b)=>a.d-b.d||b.i-a.i).map(({i})=>i);
          if(selected===null)selected=candidates[0]??null;
          else if(!candidates.includes(selected))candidates.unshift(selected);
        }
        if(selected===null){currentFrame=null;frameReset.disabled=true;frameNext.disabled=true;frameNext.textContent="重なる枠線を選び直す";for(const g of doc.querySelectorAll("[data-pdf-frame-editor]"))g.replaceChildren();return false;}
        selectFrame();
        gesture={start:p,bounds:pdfFrameNodeBounds(nodes[selected]),mode};
        return true;
      },
      move(point){
        if(!gesture)return;
        const p=local(point),node=nodes[selected],b=pdfFrameDrag(gesture.bounds,p.x-gesture.start.x,p.y-gesture.start.y,gesture.mode,dim,node.localName==="rect");
        pdfFramePaint(node,b);paint();
      },
      spread(){}, // a frame's explicit endpoints, not a two-finger rotation gesture
      drop(){
        if(!gesture)return;
        const b=pdfFrameNodeBounds(nodes[selected]);if(!pdfFrameEqual(b,gesture.bounds))commit(b);
        gesture=null;paint();
      },
      cancel(){if(gesture)pdfFramePaint(nodes[selected],gesture.bounds);gesture=null;paint();}
    });
    const lost=()=>binding.hand.cancel();
    svg.addEventListener("lostpointercapture",lost);
    frameBindings.push({dispose(){binding.dispose();svg.removeEventListener("lostpointercapture",lost);overlay.remove();svg.style.removeProperty("touch-action")}});
  }
};
frameUnlock.addEventListener("change",()=>{++editRevision;bindFrameEditor();});
frameReset.addEventListener("click",()=>currentFrame?.reset());
frameNext.addEventListener("click",()=>currentFrame?.next());

// The completed artifact rail projects the actual iframe sections. One selected ID follows its viewport;
// the native pager and direct tabs use exactly the same operation, with no second document model.
const pageToc=panel.querySelector("#pdf-studio-page-toc"), pagePager=panel.querySelector("#pdf-studio-page-pager");
let pageDoc=null,pageItems=[],pageSelected=null,pagePending=false;
const pageTarget=id=>{
  const section=pageDoc?.getElementById(id),win=pageDoc?.defaultView,scroller=pageDoc?.scrollingElement;
  return section&&win&&scroller ? Math.max(0,Math.min(scroller.scrollHeight-scroller.clientHeight,section.getBoundingClientRect().top+win.scrollY)) : null;
};
const syncPageControls=()=>{
  pageTabs.render();pagerSet(pagePager,Math.max(0,pageItems.findIndex(item=>item.id===pageSelected)),Math.max(1,pageItems.length));
};
const selectPdfPage=id=>{
  if(pagePending||preview.contentDocument!==pageDoc||!pageItems.some(item=>item.id===id)){syncPageControls();return;}
  const target=pageTarget(id);if(target===null)return;
  const hostX=window.scrollX,hostY=window.scrollY;
  pageSelected=id;pageDoc.defaultView.scrollTo({top:target,behavior:"instant"});
  syncPageControls();window.scrollTo(hostX,hostY);
};
const pageTabs=bindArtifactTabs(pageToc.querySelector("[data-ui-artifact-tabs]"),{
  read:()=>({items:pageItems,selected:pageSelected,blocked:pagePending}),select:selectPdfPage
});
const pageBar=bindOperationBar(pagePager.closest("[data-ui-operation-bar]"));
pagePager.addEventListener("ui-pager",event=>{
  if(event.target===pagePager&&pageItems[event.detail.index])selectPdfPage(pageItems[event.detail.index].id);
});
const followPdfScroll=()=>{
  if(pagePending||preview.contentDocument!==pageDoc||!pageItems.length)return;
  const y=pageDoc.defaultView.scrollY,held=pageTarget(pageSelected);
  if(held!==null&&Math.abs(y-held)<=1)return; // retain an explicit selection when several final pages share the scroll limit
  let nearest=pageSelected,distance=Infinity;
  for(const item of pageItems){const target=pageTarget(item.id);if(target===null)continue;
    const delta=Math.abs(y-target);if(delta<distance){distance=delta;nearest=item.id;}}
  if(nearest!==pageSelected){pageSelected=nearest;syncPageControls();}
};
const refreshPreview=()=>{
  const markup=projection(false);
  pagePending=true;syncPageControls();preview.srcdoc=markup;
};
preview.addEventListener('load', () => {
  bindFrameEditor();
  pageDoc?.defaultView?.removeEventListener("scroll",followPdfScroll);
  pageDoc=preview.contentDocument;pagePending=false;
  const body=pageDoc?.body;
  if(body)preview.style.height=Math.max(320,body.scrollHeight+32)+'px'; // the iframe owns its vertical scroll
  const sections=[...(body?.querySelectorAll(".markdown-page[id]")??[])];
  pageItems=sections.map((section,index)=>{
    const heading=section.querySelector("h1,h2,h3")?.textContent?.trim();
    return {id:section.id,label:(index+1)+"頁"+(heading?" "+heading:"")};
  });
  pageSelected=pageItems[0]?.id??null;
  pageToc.hidden=!pageItems.length;
  if(pageItems.length){syncPageControls();followPdfScroll();pageDoc.defaultView.addEventListener("scroll",followPdfScroll,{passive:true});}
  else {pageBar(false);syncPageControls();}
});
let busy = false;
const textFile = panel.querySelector('#pdf-studio-text-file');
const applyGeometrySource = async (getText, {selectedOnly=false, isCurrent=()=>true}={}) => {
  if (busy) {++editRevision;status.textContent="⚠️ 処理中です。完了後にもう一度開いてください。";return false;}
  busy=true;
  const selectedBefore=picker.value, revisionBefore=editRevision;
  status.textContent="📂 読み込み中";
  try {
    const text = await getText();
    if (new TextEncoder().encode(text).length > 256*1024) throw new Error("TOONは256KBまでです");
    const incoming=await askToon("parse",text);
    if(selectedOnly && incoming?.id!==selectedBefore) throw new Error("編集中の様式IDが一致しません");
    const item=config.geometries.find(row=>row.id===incoming?.id);
    if (!item) throw new Error("文字編集に対応する様式ではありません");
    const original=await askToon("parse",item.toon), edits=new Map(), values=new Map(), supplements=new Map();
    // Validate text and field values first, preserving their specific diagnostics.
    // Validated base frame coordinates, text and provenance may differ.
    // Everything else (page, identifiers, field placement and overlays) must match the original.
    const base=new Map(original.pages.flatMap(page=>page.geometry.texts||[]).map(row=>[row.id,row]));
    const ids=new Set();
    if(!Array.isArray(incoming.pages)) throw new Error("原本の座標または頁が一致しません");
    for (const page of incoming.pages) {
      if(!page?.geometry||typeof page.geometry!=="object") throw new Error("原本の座標または頁が一致しません");
      const originalPage=original.pages.find(p=>p.number===page.number);
      const retained=[],added=[];
      for(const row of page.geometry.texts||[]){
        if(!row||ids.has(row.id))throw new Error("文字データが一致しません");ids.add(row.id);
        const prior=base.get(row.id);
        if(!prior){
          if(!pdfLocalSupplementValid(row,page.number,originalPage?.geometry?.page)||added.length>=128)
            throw new Error("文字データが一致しません");
          added.push({...row});continue;
        }
        if(typeof row.text!=="string"||row.text.length>200||!["pdf-text","edited"].includes(row.source))
          throw new Error("文字データが一致しません");
        if(row.text!==prior.text)edits.set(row.id,row.text);
        row.text=prior.text;row.source=prior.source;retained.push(row);
      }
      if(added.length){
        supplements.set(page.number,added);
        if(originalPage&&Object.hasOwn(originalPage.geometry,"texts"))page.geometry.texts=retained;
        else if(retained.length)throw new Error("文字データが一致しません");
        else delete page.geometry.texts;
      }
    }
    for (const field of incoming.fields || []) {
      const prior=(original.fields||[]).find(row=>row.name===field.name);
      if (!prior || typeof field.value!=="string" || field.value.length>100 || /[\x00-\x1f\x7f]/.test(field.value)) throw new Error("記入欄の値が一致しません");
      values.set(field.name,field.value);field.value=prior.value;
    }
    const changedFrames=pdfFrameRead(original,incoming);
    if (JSON.stringify(incoming)!==JSON.stringify(original)) throw new Error("原本の座標または頁が一致しません");
    if (picker.value!==selectedBefore || editRevision!==revisionBefore || !panel.isConnected || !isCurrent()) {
      status.textContent="⚠️ 読み込み中に新しい入力または選択があったため、置き換えませんでした。";
      return false;
    }
    ++editRevision;
    textEdits.set(item.id,edits);localSupplements.set(item.id,supplements);frameEdits.set(item.id,changedFrames);
    reviewReset();
    for (const input of valuesPanelFor(item)?.querySelectorAll("input[name]")||[]) input.value=values.get(input.name)??"";
    picker.value=item.id;unlock.checked=false;frameUnlock.checked=false;update();reviewSync(); // keep the chosen PDF/HTML projection
    status.textContent=changedFrames.size?"📂 枠線・文字の修正を読み込みました":"📂 文字の修正を読み込みました";
    return true;
  } catch(error) {status.textContent="⚠️ "+String(error?.message??error);return false;}
  finally {busy=false;}
};
textFile.addEventListener("change",async()=>{
  const file=textFile.files[0];textFile.value="";
  if (!file) return;
  if (file.size>256*1024) {status.textContent="⚠️ TOONは256KBまでです";return;}
  await applyGeometrySource(()=>file.text());
});
// Opening a file edits the same private draft; applying always uses the
// existing manuscript/geometry validator. A geometry Markdown export is
// its registered note plus one raw TOON fence, not a second casebook.
const readOriginalManuscript = async (file,item) => {
  const markdown=/\.md$|\.markdown$/i.test(file.name), toon=/\.toon$/i.test(file.name);
  if(!markdown&&!toon)throw new Error("Markdown（.md）または座標・文字TOON（.toon）を選択してください。");
  if(toon&&!item)throw new Error("座標・文字TOONに対応する様式を選択してください。");
  const wrapper=item&&markdown?new TextEncoder().encode(item.source_note+"\n```\n").length:0;
  if(file.size>256*1024+wrapper)throw new Error("原稿は256KBまでです");
  const source=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
  if(!source.trim())throw new Error("原稿が空です");
  if(!item){
    if(config.geometries.some(row=>source.replace(/\r\n/g,"\n").startsWith(row.source_note)))
      throw new Error("座標・文字TOONに対応する様式を選択してください。");
    return source;
  }
  if(toon)return source;
  const normalized=source.replace(/\r\n/g,"\n");
  if(!normalized.startsWith(item.source_note)||!normalized.endsWith("\n```\n"))
    throw new Error("選択した座標様式のMarkdown原稿ではありません。");
  return normalized.slice(item.source_note.length,-4);
};
const loadOriginalDraft = async (read,fromFile=false) => {
  if(busy)return;
  if(originalDraftCase!==undefined&&(originalDraftPending||originalEdit.value!==originalEdit.defaultValue)&&
    !window.confirm("編集中または未反映の原稿を置き換えますか？"))return;
  const ticket=++originalLoadTicket,before=picker.value,revision=editRevision,item=geometryCase(),priorDraft=originalEdit.value;
  originalState.textContent="原稿を準備中";
  try {
    const text=await read(item);
    if(ticket!==originalLoadTicket)return;
    if(before!==picker.value||revision!==editRevision||!panel.isConnected||priorDraft!==originalEdit.value){
      originalState.textContent="⚠️ 読み込み中に入力や様式が変わったため置き換えませんでした。";return;
    }
    originalDraftCase=before;originalDraftRevision=revision;originalDraftPending=fromFile;
    originalEdit.value=originalEdit.defaultValue=text;originalEdit.disabled=false;originalApply.disabled=false;
    originalState.textContent=fromFile?"原稿ファイルを読み込みました。「原稿の検査・反映」で確認してください。":
      item?"座標・頁は固定し、文字と記入値を編集できます。":"Markdown＋TOON原稿を編集できます。記入欄の識別子は保持してください。";
  } catch(error) {if(ticket===originalLoadTicket)originalState.textContent="⚠️ "+String(error?.message??error);}
};
originalOpen.addEventListener("click",()=>loadOriginalDraft(item=>item?editedToon(item):config.source));
originalFile.addEventListener("change",()=>{
  const file=originalFile.files[0];originalFile.value="";
  if(file)return loadOriginalDraft(item=>readOriginalManuscript(file,item),true);
});
originalApply.addEventListener("click",async()=>{
  if (busy) return;
  ++originalLoadTicket;
  if (originalDraftCase!==picker.value || originalDraftRevision!==editRevision) {
    originalState.textContent="⚠️ 様式または記入値が変わっています。現在の原稿を読み込んでください。";return;
  }
  const text=originalEdit.value;
  if (geometryCase()) {
    if (!await applyGeometrySource(()=>Promise.resolve(text),{selectedOnly:true,isCurrent:()=>originalEdit.value===text})) {
      originalState.textContent=status.textContent;return;
    }
  } else {
    busy=true;
    const revision=editRevision;
    originalState.textContent="原稿を検査・描画中（端末内のみ）";
    try {
      const paged=await prepareManuscript(text);
      if(picker.value!==originalDraftCase||revision!==editRevision||originalEdit.value!==text||!panel.isConnected){
        originalState.textContent="⚠️ 処理中に入力が変わったため置き換えませんでした。";return;
      }
      config.source=text;config.paged=paged;++editRevision;update();
      status.textContent="原稿を反映しました";
    } catch(error) {originalState.textContent="⚠️ "+String(error?.message??error);return;}
    finally {busy=false;}
  }
  originalDraftRevision=editRevision;originalEdit.defaultValue=text;originalDraftPending=false;originalState.textContent="原稿を反映しました。記入値の照合・印刷・保存はこの工房でできます。";
});
document.addEventListener('ui-chrome-action', async event => {
  const {key} = event.detail || {};
  if (!event.target.contains?.(panel)) return;
  if (busy || !['pdf-print','paged-html','markdown','geometry-toon'].includes(key)) return;
  busy = true;
  try {
    if (key === 'markdown') {
      const geometry = geometryCase();
      const name = geometry ? geometry.id + '-geometry.md' : 'document-library.md';
      const manuscript = geometry ? geometry.source_note + (await editedToon(geometry)).trimEnd() + "\n```\n" : config.source;
      downloadText(name, manuscript, 'text/markdown;charset=utf-8');
      status.textContent = '💾 ' + name;
    } else if (key === 'geometry-toon') {
      const geometry = geometryCase() || config.geometries[0];
      const name = geometry.id + '-geometry.toon';
      downloadText(name, await editedToon(geometry), 'text/plain;charset=utf-8');
      status.textContent = '💾 ' + name;
    } else {
      const document = projection();
      if (key === 'pdf-print') {
        await printDocument(document);
        status.textContent = '📄 印刷';
      } else {
        downloadText('markdown-pages.html', document, 'text/html;charset=utf-8');
        status.textContent = '💾 markdown-pages.html';
      }
    }
  } catch (error) { status.textContent = '⚠️ ' + error.message; }
  finally { busy = false; }
});

const reviewPanel=panel.querySelector("#pdf-studio-review"), reviewSource=panel.querySelector("#pdf-review-source");
const reviewHash=panel.querySelector("#pdf-review-hash"), reviewSummary=panel.querySelector("#pdf-review-summary");
const reviewFile=panel.querySelector("#pdf-review-file"), reviewStatus=panel.querySelector("#pdf-review-status");
const reviewControls=panel.querySelector("#pdf-review-controls"), reviewPage=panel.querySelector("#pdf-review-page");
const reviewRegion=panel.querySelector("#pdf-review-region"), reviewText=panel.querySelector("#pdf-review-text");
const reviewKind=panel.querySelector("#pdf-review-kind"), reviewOutput=panel.querySelector("#pdf-review-output");
const reviewOriginal=panel.querySelector("#pdf-review-original-checked"), reviewFinal=panel.querySelector("#pdf-review-output-checked");
const reviewPosition=panel.querySelector("#pdf-review-position"), reviewCoordinates=[...reviewPosition.querySelectorAll("input")];
let localReview=null, reviewEpoch=0, reviewLoad=null;
const activeReviewPage=()=>localReview?.pages.find(p=>p.number===Number(reviewPage.value));
const activeReviewRegion=()=>activeReviewPage()?.regions.find(r=>r.id===reviewRegion.value);
const reviewRows=item=>{
  // These are the exact paged-HTML export source nodes, excluding applicant values and placeholders.
  const parsed=new DOMParser().parseFromString(projection(false),"text/html"), pages=new Map();
  for(const section of parsed.querySelectorAll(".markdown-page")) {
    const m=/^page-([1-9][0-9]*)$/.exec(section.id);
    if(!m)continue;
    if(pages.has(Number(m[1]))) throw new Error("出力頁IDが重複しています");
    const rows=new Map();
    for(const node of section.querySelectorAll("[data-pdf-text-id]")) {
      const id=node.dataset.pdfTextId;
      if(rows.has(id)) throw new Error("出力文字IDが重複しています");
      rows.set(id,node.textContent);
    }
    pages.set(Number(m[1]),rows);
  }
  return pages;
};
const reviewReset=()=>{++reviewEpoch;localReview=null;reviewFile.value="";reviewControls.hidden=true;
  reviewStatus.textContent="";reviewText.value="";reviewRegion.replaceChildren();reviewOutput.replaceChildren();
  if(reviewLoad)void reviewLoad.destroy().catch(()=>{});};
const reviewSync=()=>{
  reviewReset();
  const item=geometryCase();reviewPanel.hidden=!item;
  if(!item){reviewSource.removeAttribute("href");return;}
  reviewSource.href=item.official.href;reviewHash.textContent=item.official.sha256;
  reviewSummary.replaceChildren(...item.official.pages.map(p=>{
    const li=document.createElement("li");
    li.textContent=p.number+"頁：登録文字 "+p.texts+"件、未対応図形 "+p.omitted_drawings+"件・画像 "+p.omitted_images+"件"
      +(p.texts===0?"（原本の文字未照合）":"（完全性未照合）");return li;
  }));
};
const showReviewRegion=()=>{
  const r=activeReviewRegion();
  reviewText.value=r?.expected??"";reviewKind.value=r?.kind??"other";
  reviewPosition.hidden=!r||!!r.position;for(const field of reviewCoordinates)field.value="";
  const p=activeReviewPage(),item=geometryCase();
  reviewOutput.replaceChildren(new Option("出力文字と対応づけない",""),
    ...Array.from(reviewRows(item).get(p?.number)||[], ([id,t])=>new Option(id+" "+t.slice(0,40),id)));
  if(r?.mappedId)reviewOutput.value=r.mappedId;
};
const showReviewPage=()=>{
  const p=activeReviewPage();if(!p)return;
  reviewRegion.replaceChildren(...p.regions.map(r=>new Option(r.id+" "+r.expected.slice(0,40),r.id)));
  reviewOriginal.checked=p.inventoryVerified;reviewFinal.checked=p.outputChecked;
  showReviewRegion();
  reviewStatus.textContent=p.number+"頁：原本候補 "+p.regions.length+"件、出力対応 "+p.regions.filter(r=>r.mappedId).length+"件。"
    +(p.regions.length?"原本を目視して、未収録・重複・誤読も確認してください。":"文字層がありません。原本を目視し、OCR候補・手動転記が必要です。");
};
const reviewInvalidateOutput=()=>{
  if(!localReview)return;
  ++reviewEpoch;
  for(const p of localReview.pages)p.outputChecked=false;
  reviewFinal.checked=false;
  reviewStatus.textContent="出力を変更しました。再照合してください。";
};
reviewFile.addEventListener("change",async()=>{
  const file=reviewFile.files[0],item=geometryCase();
  reviewReset();
  if(!file||!item)return;
  if(file.size>16*1024*1024||!file.size) {reviewStatus.textContent="PDFは16MBまでです。";return;}
  const epoch=reviewEpoch;
  const live=()=>reviewEpoch===epoch&&geometryCase()===item&&panel.isConnected;
  let task;
  reviewStatus.textContent="原本照合中（端末内のみ）";
  try {
    const data=new Uint8Array(await file.arrayBuffer());
    const sha=[...new Uint8Array(await crypto.subtle.digest("SHA-256",data))].map(n=>n.toString(16).padStart(2,"0")).join("");
    if(!live())return;
    if(sha!==item.official.sha256)throw new Error("登録した原本のSHA256と一致しません。公式リンクから版を確認してください。");
    const pdfjs=await import(config.pdf.runtime);if(!live())return;
    pdfjs.GlobalWorkerOptions.workerSrc=config.pdf.worker;
    task=reviewLoad=pdfjs.getDocument({data});
    const pdf=await task.promise;if(!live())return;
    if(pdf.numPages!==item.official.pages.length)throw new Error("原本の頁数が一致しません");
    const pages=[];
    for(let number=1;number<=pdf.numPages;number++){
      const page=await pdf.getPage(number);if(!live())return;
      const content=await page.getTextContent();if(!live())return;
      const viewport=page.getViewport({scale:1}),dim=item.official.pages[number-1];
      const regions=[];
      for(const native of content.items||[]) {
        if(typeof native.str!=="string"||!native.str.trim())continue;
        if(regions.length>=1024)throw new Error("1頁の文字領域が多いため、原本を確認してください");
        regions.push({id:"p"+number+"-r"+(regions.length+1),native:native.str,expected:native.str,ocr:[],reviewed:null,kind:"other",
                      mappedId:null,position:pdfReviewPosition(native,viewport,dim,pdfjs.Util)});
      }
      pages.push({number,inventoryVerified:false,outputChecked:false,regions});
    }
    if(!live())return;
    localReview={pages};const outputs=reviewRows(item);
    for(const p of pages)pdfReviewAutoMap(p,outputs.get(p.number));
    reviewPage.replaceChildren(...pages.map(p=>new Option(p.number+"頁",p.number)));
    reviewControls.hidden=false;showReviewPage();
  }catch(error){if(live())reviewStatus.textContent="⚠️ "+String(error?.message??error);}
  finally{if(task){if(reviewLoad===task)reviewLoad=null;try{await task.destroy();}catch{}}}
});
reviewPage.addEventListener("change",()=>{++reviewEpoch;showReviewPage();});
reviewRegion.addEventListener("change",()=>{++reviewEpoch;showReviewRegion();});
reviewOriginal.addEventListener("change",()=>{const p=activeReviewPage();if(p){++reviewEpoch;p.inventoryVerified=reviewOriginal.checked;}});
reviewFinal.addEventListener("change",()=>{const p=activeReviewPage();if(p){++reviewEpoch;p.outputChecked=reviewFinal.checked;}});
const reviewPendingCorrection=()=>{++reviewEpoch;const p=activeReviewPage();
  if(p){p.inventoryVerified=false;reviewOriginal.checked=false;}
  reviewStatus.textContent="候補の変更は未確定です。原本を確認してから記録してください。";};
reviewText.addEventListener("input",reviewPendingCorrection);
reviewKind.addEventListener("change",reviewPendingCorrection);
reviewOutput.addEventListener("change",reviewPendingCorrection);
for(const coord of reviewCoordinates)coord.addEventListener("input",reviewPendingCorrection);
const reviewCorrect=(add=false)=>{
  const item=geometryCase(),p=activeReviewPage(),r=activeReviewRegion();
  if(!item||!p||!r||!unlock.checked||!textVisible.checked){reviewStatus.textContent="枠＋様式で項目名のロックを解除し、確認する原文を選んでください。";return;}
  const value=reviewText.value;
  if(!value.trim()||value.length>200||/[\x00-\x1f\x7f\ufffd]/.test(value)){reviewStatus.textContent="原本を確認した1〜200文字を入力してください。";return;}
  let mapped=reviewOutput.value;
  const output=reviewRows(item).get(p.number);
  if(add){
    const dim=item.official.pages[p.number-1],position=r.position||pdfReviewManualPosition(reviewCoordinates.map(field=>field.value),dim);
    if(!position){reviewStatus.textContent="横書き座標を確認できません。原本を照合して位置を指定するか、既存文字に対応づけてください。";return;}
    if(r.mappedId||mapped){reviewStatus.textContent="対応を外すか、追記せず既存文字を修正してください。";return;}
    const rows=localSupplements.get(item.id)||new Map();
    const pageRows=rows.get(p.number)||[];
    let n=1000;const used=new Set([...item.texts.map(x=>x.id),...pageRows.map(x=>x.id)]);
    while(used.has("p"+p.number+"-t"+n))n++;
    const row={id:"p"+p.number+"-t"+n,text:value,...position,source:"edited"};
    if(pageRows.length>=128||!pdfLocalSupplementValid(row,p.number,dim)) {
      reviewStatus.textContent="文字の座標・数が対応範囲外です。";return;
    }
    mapped=row.id;rows.set(p.number,[...pageRows,row]);localSupplements.set(item.id,rows);
  }else if(mapped){
    if(!output?.has(mapped)){reviewStatus.textContent="対応する出力文字がありません。枠＋様式で確認してください。";return;}
    if(p.regions.some(q=>q!==r&&q.mappedId===mapped)){reviewStatus.textContent="その出力文字には別の原文を対応済みです。";return;}
    const prior=allTextRows(item).find(q=>q.id===mapped);
    if(!prior){reviewStatus.textContent="対応する文字がありません。";return;}
    if(!textEdits.has(item.id))textEdits.set(item.id,new Map());
    if(prior.text===value)editsFor(item).delete(mapped);else editsFor(item).set(mapped,value);
  }
  r.expected=value;r.reviewed=value;r.kind=reviewKind.value;r.mappedId=mapped||null;
  ++editRevision;reviewInvalidateOutput();p.inventoryVerified=false;update();
  showReviewPage();reviewRegion.value=r.id;showReviewRegion();
  reviewStatus.textContent=add?"端末内の確認済み文字を同じ頁の印刷/HTML/TOONに追記しました（原本との全領域照合は未完）。":
    "原文の確認を記録しました。出力・原本の領域を再確認してください。";
};
reviewPanel.querySelector("#pdf-review-apply").addEventListener("click",()=>reviewCorrect(false));
reviewPanel.querySelector("#pdf-review-add").addEventListener("click",()=>reviewCorrect(true));
reviewPanel.querySelector("#pdf-review-remove").addEventListener("click",()=>{
  const item=geometryCase(),p=activeReviewPage(),r=activeReviewRegion();
  if(!item||!p||!r||!unlock.checked||!r.mappedId)return;
  const rows=localSupplements.get(item.id),pageRows=rows?.get(p.number)||[];
  if(!pageRows.some(q=>q.id===r.mappedId)){reviewStatus.textContent="端末で追記した文字だけを取り消せます。";return;}
  rows.set(p.number,pageRows.filter(q=>q.id!==r.mappedId));
  editsFor(item).delete(r.mappedId);r.mappedId=null;
  ++editRevision;reviewInvalidateOutput();update();showReviewPage();reviewRegion.value=r.id;showReviewRegion();
  reviewStatus.textContent="選択した追記文字だけを取り消しました。";
});
reviewPanel.querySelector("#pdf-review-manual").addEventListener("click",()=>{
  const p=activeReviewPage();if(!p)return;
  const value=reviewText.value;
  if(!value.trim()||value.length>200||p.regions.length>=1024)return;
  const newRegion={id:"p"+p.number+"-r"+(p.regions.length+1),native:null,ocr:[value],expected:value,
    reviewed:null,kind:reviewKind.value,mappedId:null,position:null};
  // Pasted OCR is not automatically accepted and has no invented position.
  p.regions.push(newRegion);p.inventoryVerified=false;reviewInvalidateOutput();
  showReviewPage();reviewRegion.value=newRegion.id;showReviewRegion();reviewStatus.textContent="OCRまたは手動転記の候補です。原本で確認するまでは未確定です。";
});
reviewPanel.querySelector("#pdf-review-check").addEventListener("click",async()=>{
  const item=geometryCase();if(!item||!localReview)return;
  const epoch=++reviewEpoch,revision=editRevision;
  if(!textVisible.checked){reviewStatus.textContent="枠＋様式で文字を照合してください。";return;}
  reviewStatus.textContent="文字の完全性を照合中（端末内のみ）";
  try{
    const input=pdfReviewInputs(item,localReview,reviewRows(item));
    const receipt=await askToon("pdf-coverage",input);
    if(epoch!==reviewEpoch||revision!==editRevision||item!==geometryCase()||!panel.isConnected)return;
    const totals=Object.values(receipt.counts_by_kind).reduce((a,b)=>[a[0]+b.expected,a[1]+b.covered],[0,0]);
    reviewStatus.textContent="原本とHTML出力の文字照合 "+totals[1]+"/"+totals[0]+"件。"+
      (receipt.coverage_complete?"確認済み領域の文字一致。実PDFの印刷・提出可否は未確認です。":"未完：不足・余分な文字・未確認頁を確認してください。")+
      " "+receipt.pages.map(p=>p.number+"頁 "+(p.complete?"文字一致":"未完")).join("／");
  }catch(error){if(epoch===reviewEpoch&&revision===editRevision)reviewStatus.textContent="⚠️ "+String(error?.message??error);}
});
picker.addEventListener("change",reviewSync);
reviewSync();

update();
if(location.hash === "#pdf-studio-original-edit") panel.querySelector("#pdf-studio-original-edit").open=true;
"""


def valid_pdf_reader(pdf):
    """The common judgment/PDF reader contract; no credentials or non-HTTPS modules."""
    if not isinstance(pdf, dict) or set(pdf) != {"runtime", "worker"}:
        return False
    for value in pdf.values():
        if not isinstance(value, str) or not value.endswith(".mjs"):
            return False
        try:
            url = urllib.parse.urlsplit(value)
            if url.scheme != "https" or not url.hostname or url.username is not None or url.password is not None:
                return False
        except ValueError:
            return False
    return True


def _authored_choice_rows(data, key, known, scope):
    """A closed list of existing semantic IDs with ordered authored labels."""
    rows = data.get(key)
    if (type(rows) is not list or len(rows) != len(known)
            or any(type(row) is not dict or set(row) != {"id", "label"}
                   or type(row["id"]) is not str or row["id"] not in known
                   or type(row["label"]) is not str or not row["label"].strip()
                   for row in rows)
            or set(row["id"] for row in rows) != set(known)):
        raise ValueError(f"invalid {scope} {key}")
    return rows


def document_layer_choices(data):
    """Authored display choices, with the existing normal preview as default."""
    rows = _authored_choice_rows(data, "layers", ("", "paged", "blocks", "html", "outline", "base64"), "document")
    return "".join(
        f'<option value="{row["id"]}"' + (" selected" if row["id"] == "" and rows[0]["id"] != "" else "")
        + f'>{html.escape(row["label"])}</option>' for row in rows)


def pdf_review_choices(data):
    """Render the manuscript's actual PDF modes and review classifications."""
    modes = {"frames": "pdf-studio-view-frames", "form": "pdf-studio-text-visible"}
    kinds = ("other", "heading", "field-label", "instruction")
    default = data.get("previewDefault")
    if type(default) is not str or default not in modes:
        raise ValueError("invalid PDF previewDefault")
    mode_rows = _authored_choice_rows(data, "previewModes", modes, "PDF")
    kind_rows = _authored_choice_rows(data, "reviewKinds", kinds, "PDF")
    radios = " ".join(
        f'<label><input type="radio" name="pdf-studio-view" id="{modes[row["id"]]}" value="{row["id"]}"'
        + (" checked" if row["id"] == default else "")
        + f'> {html.escape(row["label"])}</label>' for row in mode_rows)
    # Unclassified is the runtime's existing safe default even if the author
    # reorders the classification list; never silently classify an unread region.
    options = "".join(
        f'<option value="{row["id"]}"' + (" selected" if row["id"] == "other" and kind_rows[0]["id"] != "other" else "")
        + f'>{html.escape(row["label"])}</option>' for row in kind_rows)
    return radios, options


def pdf_panel(ui, guide=None):
    """Independent, library-backed PDF workspace. The casebook and print path remain shared."""
    from pswlib import shared as _psw_shared
    from pswlib import forms as psw_forms
    from pswlib import theme as psw_theme
    from pswlib import chrome as psw_chrome, page as psw_page, controls as psw_controls, sources as psw_sources
    import ascii_artist as aa
    import markdown as md
    from pswlib import render_market as market

    from scripts import application_assistance_ui as assistance
    application, _, application_link = assistance.definition()
    source = read(DOCUMENT_LIBRARY)
    fields = document_fields()
    paged = document_library_template(source, fields, render_fragment)
    css = market.fragment_css(paged, ascii_artist=aa) + notation_css(paged, md, typed=True)
    geometries = pdf_form_cases()
    geometry = geometries[0]
    # Share the already registered PDF.js runtime/worker declaration (no OCR/model dependencies here).
    pdf_runtime = app_data(read(f"{SITE}#judgment"), "judgment")["pdf"]
    if not valid_pdf_reader(pdf_runtime):
        raise ValueError("invalid canonical PDF reader configuration")
    config = _psw_shared.script_json({"fields": fields, "paged": paged, "source": source,
                             "geometries": geometries, "css": css + PREVIEW_CSS + PAGED_CSS,
                             "pdf": pdf_runtime, "application": application,
                             "manuscript_runtime": _module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"],
                             "manuscript_sources": room_addresses()})
    manuscript = read(f"{SITE}#pdf-studio")
    layout = app_layout(manuscript, "pdf-studio", "page", "workspace")
    design = app_design(ui, manuscript, "pdf-studio", layout["workspace"], movable=(), variables=("--ui-document-gap","--ui-document-preview"))
    app = app_data(manuscript, "pdf-studio")
    library_rows = app.get("library")
    preview_modes, review_kinds = pdf_review_choices(app)
    library = (
        library_picker(ui, [("library", "文書事例集・記入フォーム"), *((item["id"], item["label"]) for item in geometries)],
                         id="pdf-studio-case", library=library_rows)
        + '<div class="ui-studio-row">' + design["chooser"] + '</div>'
    )
    # Match the same authored first choice used by library_picker, even before the view script runs.
    initial_geometry = next((item for item in geometries if item["id"] == library_rows[0]["case"]), None)
    library_hidden = " hidden" if initial_geometry else ""
    geometry_hidden = "" if initial_geometry else " hidden"
    form = (
        document_field_form(fields, scope="pdf-studio", state="open" + library_hidden, groups=document_field_groups(source, fields))
        + f'<div id="pdf-studio-mode"{geometry_hidden}>'
        + '<div role="radiogroup" aria-label="表示">'
        + preview_modes
        + '</div></div>'
        + "".join(f'<div data-pdf-value-case="{item["id"]}" hidden>'
                  + document_field_form(item["fields"], scope="pdf-studio-value-"+item["id"], state="open", geometry=True)
                  + '</div>' for item in geometries if item["fields"])
        + f'<details id="pdf-studio-text"{geometry_hidden}><summary{psw_theme.design_label_attrs("📝 項目名の修正（任意）")}>📝 項目名の修正（任意）</summary>'
        '<p>読み取った文字を直すときだけ、ロックを外します。別のフォントで代用しているので、提出には使えません。</p>'
        + psw_forms.switch_html("項目名のロックを解除", id="pdf-studio-text-unlock", checked=False)
        + psw_forms.select(tuple((row["id"], row["id"] + " " + row["text"][:24]) for row in geometry["texts"]),
                    id="pdf-studio-text-choice", label="修正する文字")
        + '<label for="pdf-studio-text-value">文字</label><input id="pdf-studio-text-value" class="ui-input" maxlength="200" autocomplete="off" data-chrome-private placeholder="文字を修正">'
        '<button type="button" class="ui-button" data-pdf-text-reset>元の文字に戻す</button>'
        '<p>直した文字はこの端末内だけで使います。💾 の「座標・文字TOON」に保存すると、📂 で続きから直せます。</p></details>'
        '<input class="ui-input" type="file" id="pdf-studio-text-file" data-chrome-io="座標・文字TOON（修正を開く）" aria-label="座標・文字TOONを開く" accept=".toon">'
        + f'<details id="pdf-studio-review" data-chrome-private{geometry_hidden}><summary>📋 原本の文字照合・補足（端末内）</summary>'
        '<p>公式の原本を開き、登録版を確認してください。原本PDFはこの端末から送信しません。原本の文字層を読み取り、必要ならOCR候補を貼り付けて目視確認します。</p>'
        '<p><a id="pdf-review-source" target="_blank" rel="noopener noreferrer">公式の原本PDF</a><br><small id="pdf-review-hash"></small></p>'
        '<ul id="pdf-review-summary"></ul>'
        '<label for="pdf-review-file">同じ版の原本PDFを開く</label><input id="pdf-review-file" type="file" accept="application/pdf,.pdf" class="ui-input" data-chrome-private>'
        '<p id="pdf-review-status" role="status" aria-live="polite"></p>'
        '<div id="pdf-review-controls" hidden>'
        '<label for="pdf-review-page">原本の頁</label><select id="pdf-review-page" class="ui-input"></select>'
        '<label for="pdf-review-region">原文候補</label><select id="pdf-review-region" class="ui-input"></select>'
        '<label for="pdf-review-text">原本で確認した文字／OCR候補</label><textarea id="pdf-review-text" class="ui-input" maxlength="200" autocomplete="off" placeholder="原本で確認した文字" data-chrome-private></textarea>'
        '<label for="pdf-review-kind">文字の種類</label><select id="pdf-review-kind" class="ui-input">'
        + review_kinds + '</select>'
        '<button id="pdf-review-manual" type="button" class="ui-button">OCR・手動転記を候補にする</button>'
        '<label for="pdf-review-output">対応する出力文字</label><select id="pdf-review-output" class="ui-input"></select>'
        '<fieldset id="pdf-review-position" hidden data-chrome-private><legend>原本を見て指定する横書き位置（pt、上端から）</legend>'
        '<label>左から<input class="ui-input" type="number" min="0" step="0.01" aria-label="左からの位置" autocomplete="off" placeholder="左からのpt" /></label>'
        '<label>上からの基線<input class="ui-input" type="number" min="0" step="0.01" aria-label="上からの基線" autocomplete="off" placeholder="上からのpt" /></label>'
        '<label>文字サイズ<input class="ui-input" type="number" min="0.01" step="0.01" aria-label="文字サイズ" autocomplete="off" placeholder="文字サイズpt" /></label>'
        '<label>文字幅<input class="ui-input" type="number" min="0.01" step="0.01" aria-label="文字幅" autocomplete="off" placeholder="文字幅pt" /></label></fieldset>'
        '<p>ロック解除後、原文を目視確認してから反映します。画像・回転文字の位置は推定せず、確認した横書き位置を指定して追記するか、既存文字に対応づけます。</p>'
        '<button id="pdf-review-apply" type="button" class="ui-button">原本で確認して記録・修正</button>'
        '<button id="pdf-review-add" type="button" class="ui-button">原本で確認して同じ頁に追記</button>'
        '<button id="pdf-review-remove" type="button" class="ui-button">対応する追記文字を取り消す</button>'
        '<label><input id="pdf-review-original-checked" type="checkbox"> この頁の原本全領域を目視確認（文字のない頁も含む）</label>'
        '<label><input id="pdf-review-output-checked" type="checkbox"> この頁の出力全領域を確認</label>'
        '<button id="pdf-review-check" type="button" class="ui-button">文字の完全性を照合</button>'
        '<p>文字照合は記入欄・提出可否・実PDFの印刷精度を保証しません。追記は座標・文字TOONに保存できます。再読込み後は未照合です。</p></div></details>'
    )
    preview_region = (
        '<p id="pdf-studio-status" class="ui-studio-status" role="status" aria-live="polite"></p>'
        + f'<div id="pdf-studio-frame-edit"{geometry_hidden}>'
        + psw_forms.switch_html("枠線を直接編集", id="pdf-studio-frame-unlock", checked=False)
        + '<button type="button" class="ui-button" id="pdf-studio-frame-reset" disabled>選んだ枠線を原本位置に戻す</button>'
        + '<button type="button" class="ui-button" id="pdf-studio-frame-next" disabled>重なる枠線を選び直す</button>'
        '<p>枠線を1本ずつ選んでドラッグ、青い丸で端・角を調整。隣の線・項目名・記入欄・頁の実寸は自動で変えません。編集を終了すると通常のスクロールに戻ります。</p></div>'
        f'<h2{psw_theme.design_label_attrs("📑 改ページプレビュー")}>📑 改ページプレビュー</h2><nav id="pdf-studio-page-toc" aria-label="ページ目次" hidden>'
        + psw_controls.artifact_tabs_html(label="完成した頁", rail_id="pdf-studio-page-rail", wrap_layout=True)
        + psw_controls.operation_bar_html(psw_controls.pager_html(1, id="pdf-studio-page-pager", label="ページ移動",
              words={"prev":"前の頁","next":"次の頁","page":"頁"}), label="ページ移動", pin_label="ページ移動を浮かせる")
        + '</nav><div class="ui-studio-output" data-ui-studio-output><iframe id="pdf-studio-preview" title="帳票プレビュー" sandbox="allow-same-origin" data-ui-reloads></iframe></div>'
    )
    original = (
        '<details id="pdf-studio-original-edit"><summary>⋯ 原稿（Markdown＋TOON）の編集</summary>'
        '<textarea id="pdf-studio-source" class="ui-input" readonly aria-label="現在の原稿" data-chrome-private autocomplete="off" placeholder="Markdown＋TOON の原稿">'
        + html.escape(initial_geometry["source"] if initial_geometry else source) + '</textarea>'
        '<p>原稿を明示的に読み込んで編集できます。基礎枠線の座標だけ編集できます。頁・記入欄の識別子や項目名の位置は変えません。</p>'
        '<button id="pdf-studio-original-load" type="button" class="ui-button">編集する原稿を読み込む</button>'
        '<label for="pdf-studio-original-file">保存した原稿を開く（端末内）</label>'
        '<input id="pdf-studio-original-file" class="ui-input" type="file" accept=".md,.markdown,.toon" data-chrome-private>'
        '<small>座標・文字TOONは対応する様式を選択してから開きます。読み込んだだけでは、原稿や記入値を変更しません。</small>'
        '<label for="pdf-studio-original-draft">原稿の編集</label>'
        '<textarea id="pdf-studio-original-draft" class="ui-input" autocomplete="off" data-chrome-private placeholder="Markdown＋TOON または座標・文字TOON" disabled></textarea>'
        '<button id="pdf-studio-original-apply" type="button" class="ui-button" disabled>原稿の検査・反映</button>'
        '<p id="pdf-studio-original-status" role="status"></p></details>'
    )
    # Both form and preview remain fixed; CSS alone changes the PC layout, preserving input focus/IME and the iframe.
    workspace = '<div id="pdf-studio-workspace" data-ui-design-workspace>' + region_html(layout["workspace"], {
        "form": '<div data-ui-design-region="form" data-ui-design-live>' + form + '</div>',
        "preview": '<div data-ui-design-region="preview" data-ui-design-live>' + preview_region + '</div>',
    }) + '</div>'
    body = (
        f'<main class="ui-page" id="pdf-studio-panel"{design["root"]}><h1>📄 申請・PDF工房</h1>'
        + ('<details id="procedure-guide-fold" class="ui-panel"><summary>🧭 行政手続きナビ・制度を探す</summary>' + guide[0] + "</details>" if guide else "")
        + assistance.panel(application, application_link)
        + region_html(layout["page"], {"library": library, "workspace": workspace, "original": original})
        + f'<script type="application/json" id="pdf-studio-config">{config}</script>'
        + psw_chrome.chrome_rows_script({"settings": design["settings"], "save": [{"key": key, "label": SAVES[key]}
                                          for key in ("markdown", "paged-html", "pdf-print")]
                                         + [{"key": "geometry-toon", "label": "🗂️ 座標・文字TOON"}]})
        + '</main>'
    )
    page = psw_page.render_document(title="📄 申請・PDF工房", theme="github-like", trusted_html=body, css=FIELD_CSS + LIBRARY_PICKER_CSS + DOCUMENT_CARD_CSS + assistance.CSS +
                              "\n".join(psw_sources.css_source(name) for name in ("artifact-tabs.css","operation-bar.css","pager.css")) +
                              "#pdf-studio-panel{min-width:0;--ui-max:72rem}"
                              "#pdf-studio-workspace>*{min-width:0}"
                              # 📝 | 📑 the fields beside their preview, and the preview a window of one height that scrolls inside
                              "#pdf-studio-workspace{display:grid;gap:var(--ui-document-gap)}"
                              "@media(min-width:901px){#pdf-studio-workspace{grid-template-columns:minmax(0,1fr) minmax(0,var(--ui-document-preview));align-items:start}}"
                              # 🗂️ one card per group of fields, sent sideways: the next card's edge shows that there is more
                              "#pdf-studio-panel #pdf-studio-fields #pdf-studio-field-form{grid-template-columns:minmax(0,1fr)}#pdf-studio-panel #pdf-studio-fields #pdf-studio-field-form>button{grid-row:auto}"
                              ".field-groups{display:grid;grid-auto-flow:column;grid-auto-columns:calc(100% - 32px);gap:8px;min-width:0;overflow-x:auto;scroll-snap-type:x proximity;padding-bottom:8px}"
                              ".field-groups>fieldset{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,136px),1fr));gap:8px;align-content:start;min-width:0;margin:0;padding:8px 16px 16px;box-sizing:border-box;border:1px solid var(--ui-border);border-radius:8px;scroll-snap-align:start}"
                              "#pdf-studio-fields .field-groups>fieldset>label{display:grid;grid-row:span 2;grid-template-rows:subgrid;row-gap:4px}.field-groups input{box-sizing:border-box}"
                              "@media(min-width:901px){.field-groups{grid-template-rows:auto auto}}"   # 🗂️ beside the tall preview two cards stand in a column
                              + design["css"] +
                              "#pdf-studio-text,#pdf-studio-workspace+details{margin-block-start:8px}#pdf-studio-text{min-width:0;max-width:100%;box-sizing:border-box;overflow-wrap:anywhere}"
                              "#pdf-studio-text :is(select,input:not([type=checkbox])){display:block;width:100%;min-width:0;max-width:100%;box-sizing:border-box}"
                              "#pdf-studio-workspace h2{margin:0}#pdf-studio-status{margin:0}"
                              "#pdf-studio-text-file,#pdf-studio-original-file{min-width:0;max-width:100%;box-sizing:border-box}"
                              "#pdf-studio-review{min-width:0;max-width:100%;overflow-wrap:anywhere}"
                              "#pdf-studio-review :is(select,textarea,input[type=file]){display:block;width:100%;min-width:0;max-width:100%;box-sizing:border-box}"
                              "#pdf-review-controls:not([hidden]){display:grid;gap:8px}"
                              "#pdf-studio-preview{display:block;width:100%;box-sizing:border-box;border:1px solid var(--ui-border);min-height:320px;max-height:640px;overflow:auto}"
                              "#pdf-studio-mode [role=radiogroup]{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}"
                              "#pdf-studio-mode [role=radiogroup] label{display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border:1px solid var(--ui-border);border-radius:8px}"
                              "#pdf-studio-panel textarea{width:100%;min-height:12rem;box-sizing:border-box}"
                              # 📱 #842: on a narrow screen the form alone fills the first view, so 📑 改ページプレビュー
                              # comes first there; the authored DOM order (form, preview) stays for wider screens and readers.
                              "@media(max-width:900px){#pdf-studio-workspace{display:flex;flex-direction:column}#pdf-studio-preview{max-height:480px}"
                              "#pdf-studio-workspace>[data-ui-design-region=preview]{order:-1}}" + ("#procedure-guide-fold:not([open])> :not(summary){display:none}" + guide[1] if guide else ""))
    return psw_page.add_part(page, {"js": PAGED_SAVE_JS + PDF_FIELD_JS + PDF_LOCAL_REVIEW_HELPERS_JS + PDF_FRAME_HELPERS_JS + PDF_STUDIO_JS + assistance.SCRIPT + document_design_js(design, "pdf-studio-panel")})


def pdf_panel_with_guide(ui):
    """One application-workshop panel plus the existing procedure room assets."""
    from scripts import procedure_guide
    guide = procedure_guide.guide_parts()
    return {"tools/#pdf-studio": pdf_panel(ui, guide), **guide[2]}


def ffss_files(*modules):
    """🌊 FFSS's ``modules`` and every fluidlib module they import, as a room's ``fluidlib/`` files: path → where it is read from."""
    from importlib.resources import files
    ffss, held, wanted = files("fluidlib"), {}, {"__init__.py", *modules}
    while wanted:
        name = wanted.pop()
        held[f"fluidlib/{name}"] = ffss / name
        for module, names in re.findall(r"^\s*from (?:fluidlib)?\.?([a-z0-9_]*) import ([^\n]+)", (ffss / name).read_text(encoding="utf-8"), re.M):
            wanted |= {f"{one}.py" for one in ([module] if module else re.findall(r"[a-z0-9_]+", names))
                       if (ffss / f"{one}.py").is_file() and f"fluidlib/{one}.py" not in held}
    return dict(sorted(held.items()))


def waveform_shared_paths():
    """The two already adopted modules shared by video/music waveform rooms."""
    from importlib.resources import files
    return {"cli_args.py": importlib.util.find_spec("cli_args").origin,
            "pswlib/cacherecycle.py": files("pswlib") / "cacherecycle.py"}


def room_paths():
    """🐍 The room's own files and where each is read from (the TOON codec and the drawn cache join them in ``panel``)."""
    from importlib.resources import files
    import ascii_artist as aa
    import markdown as md
    # The locked provider layout is also the room layout; no second list of
    # DRAgoWing's Python files or transitive providers to keep in sync.
    drawing_root = ROOT / "vendor/dragowing"
    drawing_paths = (ROOT / entry["destination"] for entry in
                     json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"])
    drawing_room = {str(path.relative_to(drawing_root).as_posix()): path
                    for path in drawing_paths if path.is_relative_to(drawing_root)}
    room = {**drawing_room, "makimono_pyodide.py": files("pswlib") / "makimono_pyodide.py",
            **{f"pswlib/{name}": files("pswlib") / name for name in (
                "element_appearance.py", "interactive_preview.py", "render_market.py",
                "studio.py", "slide_deck.py", "shared.py", "assets.py", "assets/words.toon")},   # 📽️ a scene typed in the room
            # 🏷 Ironmate's modules PSWB calls (ironlib.*) are installed beside pswlib; this site's own pins below replace the ones it also holds
            **{f"ironlib/{name}": Path(str(files("pswlib"))).parent / "ironlib" / name for name in ("html_structure.py", "mathml.py", "math-notation.toon")},
            "markdown.py": md.__file__, "ascii_artist.py": aa.__file__, "rich_markdown.py": __file__,
            # 📦 the bundle 💬 loads holds cli_args.py: DRAgoWing's own pin of the same bytes (vendor/cli_args/) is written from it
            **waveform_shared_paths(),
            **{f"ironlib/{name}": ROOT / "vendor/ironlib" / name for name in (
                "json_structure.py", "page_ooxml.py", "pptx_mapping.py", "slide_shell.json", "xlsx_ooxml.py", "xlsx_spec.py", "xml_structure.py")}}
    # 🪄 FFSS's circuit engine, so an ffss fence typed in the room is computed there too.
    room.update(ffss_files("moniac_engine.py"))
    room["unitcalc.py"] = ROOT / "vendor/unitcalc.py"
    room |= {"song_toon.py": ROOT / "scripts/song_toon.py", "ssislib/signal.py": ROOT / "vendor/ssislib/signal.py", "queryu.py": ROOT / "vendor/queryu.py"}
    room["ontolib/knowledgegraph.py"] = ROOT / "vendor/ontolib/knowledgegraph.py"   # 🕸️ ONTO checks an onto fence there too
    room.update({f"taxolib/{name}": ROOT / "vendor/taxolib" / name for name in ("emoji_moods.py", "emoji-moods.toon")})   # 💭 a face's mood word
    return room


def waveform_room_bundle() -> str:
    """Exact official waveform bridge in the existing motion PythonRoom; common CCCC/CLI bytes are aliases, not downloads."""
    import hashlib
    root = ROOT / "vendor/talkcompress"
    wanted = {"talkcompress.py", "RulePeerCodec/snapshot_delta.py", "RulePeerCodec/numeric_rows.py",
              "RulePeerCodec/predictive_rows.py", "RulePeerCodec/waveform.py", "RulePeerCodec/waveform_json.py",
              "shared/__init__.py", "LICENSE"}
    files = {}
    locked = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
    for row in locked:
        path = ROOT / row["destination"]
        if not path.is_relative_to(root):
            continue
        rel = path.relative_to(root).as_posix()
        if rel not in wanted or rel in files or row["repository"] != "myon-bioinformatics/TalkCompress" or row["source"] != rel:
            raise ValueError("unexpected waveform-room provider file")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("waveform-room locked source mismatch: " + rel)
        files[rel] = raw.decode("utf-8")
    if set(files) != wanted:
        raise ValueError("waveform-room source closure missing")
    files["talkcompress.LICENSE"] = files.pop("LICENSE")
    existing = waveform_shared_paths()
    aliases = {
        "vendor/cli_args.py": ("cli_args.py", "33060cc21f4e9ab959da532ae6f5ad3c8c6d73fe95cecafbdc9ef6cdca9460cb"),
        "vendor/makimonolib/_cacherecycle.py": ("pswlib/cacherecycle.py", "29452f35fed2d61872111dc9b596c9cbe1b1bf4de7ebcf63b5fed5dac77468e8"),
    }
    for destination, (target, digest) in aliases.items():
        if hashlib.sha256(Path(existing[target]).read_bytes()).hexdigest() != digest:
            raise ValueError("waveform-room shared source differs from official TalkCompress pin: " + target)
        files[destination] = {"same": target}
    return json.dumps(files, ensure_ascii=False)


def room_addresses():
    """📦 What the room loads, in order and from tools/: the shared bundles (``SHARED_ROOMS``), then its own."""
    names = [*room_paths(), *toon_sources(), "rich_markdown_drawn.json"]
    return [path.removeprefix("tools/") for path in room_bundles(dict.fromkeys(names, ""), ROOM)]


def panel(ui):
    """A #view of the one screen: the document as the build draws it, its Markdown to type, and what the room loads."""
    from pswlib import controls as psw_controls
    from pswlib import shared as _psw_shared
    from pswlib import forms as psw_forms
    from pswlib import theme as psw_theme
    from pswlib import chrome as psw_chrome, page as psw_page

    import ascii_artist as aa
    import markdown as md
    from pswlib import render_market as market

    entries = editable_preset_entries()
    presets_map = {path: text for path, text in preset_documents().items() if path in dict(entries)}
    source = presets_map[SOURCE]
    build_time = summoned()
    drawn = {}
    # Cache every shipped document through RenderMarket, including static page
    # blocks. The editor reuses these bytes without loading the full PSWB host.
    fragments = {path: figure_css_once(render_fragment(text, build_time=build_time, drawn=drawn, heading_ids=True))
                 for path, text in presets_map.items()}
    # 🪄 the moved notes stay out of the document pull-down; their named figures still belong in the room's drawing cache.
    for path, _ in simulation_entries():
        render_fragment(read(path), build_time=build_time, drawn=drawn, heading_ids=True)
    # 🧱 and what 🗃️'s catalogue shows of the kinds the room, which holds no page host, can only show as the build drew them
    for body in (body for kind in ("blocks", "hypothesis", "ui-mock") for body in _toon_fences(catalogue(), kind)):
        render_fragment(f"```toon\n{body}```\n", build_time=build_time, drawn=drawn)
    fragment = fragments[SOURCE]
    # The whole-site archive belongs to a real build, not isolated editor previews or derived grades.
    active_archive = _SITE_ARCHIVE_ACTIVE.get()
    archive_root = active_archive[0][0] if active_archive is not None else None
    saves = SAVES if archive_root is not None else {key: label for key, label in SAVES.items() if key != "site-toon"}
    inputs = []
    for key, (name, formats) in INPUT_FORMATS.items():
        label = html.escape(f'{name}（{"/".join(formats)}）', quote=True)
        inputs.append(f'<input class="ui-input" type="file" id="rich-markdown-{key}" data-chrome-io="{label}" '
                      f'aria-label="{label}" accept="{",".join(formats)}">')
    # 📚 every document in the native library pull-down (hosted in the sidebar), opened on 📗 the handbook.
    # The handbook stays a plain note even when a gradation test strips its gather fence.
    matches = {path: GATHER.search(_outside_examples(read(path))) for path, _ in entries}
    gathers = [path for path, match in matches.items() if path != SOURCE and match]
    whole_site = [path for path in gathers if (match := matches[path]) and re.search(r"^\s*pages: site\s*$", match[1], re.M)]
    note_paths = {page_key(path): path for path, _ in entries}
    if len(note_paths) != len(entries):
        raise ValueError("📚 document keys must be unique")
    library = app_data(read(f"{SITE}#{TOOL}"), TOOL).get("library")   # 🔰 its first row (📗 the handbook) is what opens
    picker = library_picker(ui, [(page_key(path), label) for path, label in entries], id="rich-markdown-case",
                            selected=page_key(SOURCE), library=library)
    drawn_html = "".join(fragments.values())
    shared_css = market.fragment_css(drawn_html, ascii_artist=aa, figure_display="fit") + notation_css(drawn_html, md, typed=True)
    # A new table may be typed into a document before any selected preset has one.
    if market.table_scroll_css() not in shared_css:
        shared_css += market.table_scroll_css()
    # 🧺 a document drawn heavier than the one that opens is not shipped with the screen: it is fetched when it is chosen
    far = {path: f"rich-markdown/{page_key(path)}.json" for path, markup in fragments.items()
           if path != SOURCE and path not in whole_site and len(markup) > len(fragments[SOURCE])}
    authored = site_edits()
    local = local_manuscript_edits(authored)
    edits = {path: text for path, text in authored.items()
             if path not in presets_map and path not in local and page_key(path) != "pdf-studio"}
    # 🧰 one source per workshop, fetched only by its own editor.
    local_files = {path: f"rich-markdown/{page_key(path)}.json" for path in local}
    # 📗 the opened manuscript is the textarea's own text: the script puts it back among the presets, so it ships once.
    config = _psw_shared.script_json({"pyodide": _module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"],
                             "sources": room_addresses(), "saves": list(saves),
                             **({"site_toon_sha256": hashlib.sha256(site_toon_bytes(archive_root)).hexdigest(),
                                 "site_archive_paths": site_archive_paths(archive_root)} if archive_root is not None else {}),
                             "languages": list(build_time), "manuscript_mib": MANUSCRIPT_MIB,
                             "identity_suffixes": sorted(suffix for suffix, kind in TEXT_FORMATS.items() if kind == "markdown"),
                             "paged_css": shared_css + PREVIEW_CSS + PAGED_CSS,
                             "presets": {path: text for path, text in (presets_map | edits).items()
                                         if path != SOURCE and path not in far}, "source": SOURCE, "far": far,
                             "note_paths": note_paths,
                             "preset_fragments": {path: markup for path, markup in fragments.items()
                                                  if path != SOURCE and path not in whole_site and path not in far}})
    equation_exchange = (
        '<details id="rich-markdown-exchange"><summary>LaTeX ↔ MathML</summary>'
        '<label for="rich-markdown-exchange-tex">LaTeX</label>'
        '<textarea class="ui-input" id="rich-markdown-exchange-tex" spellcheck="false" autocomplete="off" placeholder="LaTeX の数式を入力"></textarea>'
        '<label for="rich-markdown-exchange-mathml">MathML</label>'
        '<textarea class="ui-input" id="rich-markdown-exchange-mathml" spellcheck="false" autocomplete="off" placeholder="注釈付き MathML を入力"></textarea>'
        + psw_forms.button("LaTeX → MathML", id="rich-markdown-exchange-forward")
        + psw_forms.button("MathML → LaTeX", id="rich-markdown-exchange-reverse")
        + '<p role="status" id="rich-markdown-exchange-status"></p></details>'
    ) if "latex" in build_time else ""
    from pswlib.element_appearance import (
        element_appearance_client_js, element_appearance_controls_css,
        element_appearance_controls_html, studio_inspector_html,
    )

    manuscript = read(f"{SITE}#{TOOL}")
    layers = document_layer_choices(app_data(manuscript, TOOL))
    intermediate = (
        '<p><label for="rich-markdown-layer">🔍 プレビュー・中間データ</label> '
        f'<select class="ui-input" id="rich-markdown-layer">{layers}</select></p>'
    )
    appearance = element_appearance_controls_html(
        scope="rich-markdown", object_label="文書ブロック", elements=[{"id": "block-1"}],
        font_options=(("Meiryo", "メイリオ"), ("Yu Gothic", "游ゴシック"), ("Yu Mincho", "游明朝"), ("monospace", "等幅")),
        reset_all=False,
    )
    # 🎛️ PySaiyanWeBoo's row leaves its select, number and button to the host: give them the screen's own look
    for bare, shared in (('<select ', '<select class="ui-input" '), ('type="number" ', 'class="ui-input" type="number" '),
                         ('class="ctrl-btn"', 'class="ui-button ctrl-btn"')):
        appearance = appearance.replace(bare, shared)
    inspector = studio_inspector_html(scope="rich-markdown-inspector", appearance_html=(
        appearance + psw_forms.button("文書ブロックを追加", id="rich-markdown-appearance-add")
        + '<p id="rich-markdown-appearance-note" role="status"></p>'
    ), intermediate_html=intermediate)
    layout = app_layout(manuscript, TOOL, "page", "workspace")
    design = app_design(ui, manuscript, TOOL, layout["workspace"], movable=(), variables=("--ui-document-gap","--ui-document-preview"))
    editor = (
        f'<details data-ui-design-region="editor" data-ui-design-live><summary{psw_theme.design_label_attrs("✍️ Markdown 原稿を編集")}>✍️ Markdown 原稿を編集</summary>'
        '<textarea id="rich-markdown-source" data-ui-draft="myon-portable-markdown" spellcheck="false" autocomplete="off" autocapitalize="off" aria-label="Markdown 原稿" data-chrome-copy="Markdown 原稿" placeholder="# 見出し&#10;ここに Markdown を書く、または 📂 で読み込み">' + html.escape(source) + '</textarea>'
        + "".join(inputs)
        + '</details>'
    )
    preview_region = (
        '<div id="rich-markdown-preview" class="ui-studio-output" data-ui-studio-output data-ui-design-region="preview" data-ui-design-live><p id="rich-markdown-status" class="ui-studio-status" role="status" aria-live="polite"></p>'
        '<nav id="rich-markdown-page-nav" aria-label="ページ目次" hidden>'
        + psw_controls.artifact_tabs_html(label="完成した頁", rail_id="rich-markdown-page-rail", wrap_layout=True,
                                         add=("rich-markdown-page-add", "頁を追加"))
        + psw_controls.operation_bar_html(psw_controls.pager_html(1, id="rich-markdown-page-pager", label="ページ移動",
              words={"prev":"前の頁","next":"次の頁","page":"頁"}), label="ページ移動", pin_label="ページ移動を浮かせる")
        + '</nav><article id="rich-markdown-document">' + fragment + '</article>'
        '<iframe id="rich-markdown-live" title="プレビュー" sandbox="allow-same-origin" data-ui-reloads hidden srcdoc="'
        + html.escape(PREVIEW_DOCUMENT, quote=True) + '"></iframe>'
        '<pre id="rich-markdown-layer-view" tabindex="0" data-chrome-copy="🔍 中間データ" hidden></pre>'
        '</div>'
    )
    conversion = (
        '<details id="rich-markdown-conversion"><summary>HTML → Markdown</summary>'
        '<label for="rich-markdown-html-source">HTML 原文（2 MiB まで）</label>'
        '<textarea id="rich-markdown-html-source" spellcheck="false" autocomplete="off" autocapitalize="off" placeholder="&lt;h1&gt;見出し&lt;/h1&gt; のような HTML を貼り付け"></textarea>'
        + psw_forms.button("Markdown に変換して原稿を置換", id="rich-markdown-html-convert")
        + '<p>見出し・段落・表・リンクを変換します。見た目（CSS）は引き継ぎません。</p></details>'
    )
    workspace = '<div id="rich-markdown-workspace" data-ui-design-workspace>' + region_html(layout["workspace"], {
        "editor": editor, "preview": preview_region,
    }) + '</div>'
    body = (
        f'<main class="ui-page" id="rich-markdown-panel"{design["root"]}>'
        + region_html(layout["page"], {
            "library": picker + '<div class="ui-studio-row">' + design["chooser"] + '</div>', "workspace": workspace, "inspector": inspector,
            "conversion": conversion, "equation": equation_exchange,
        })
        + f'<script type="application/json" id="rich-markdown-config">{config}</script>'
        + psw_chrome.chrome_rows_script({"settings": design["settings"], "save": [{"label": label, "key": key} for key, label in saves.items()]}) + '</main>'
    )
    page = psw_page.render_document(title="📝 文書生成工房", theme="github-like", trusted_html=body,
                              css=shared_css + PREVIEW_CSS + CSS + LIBRARY_PICKER_CSS + DOCUMENT_CARD_CSS + design["css"]
                              + element_appearance_controls_css(host_selector='[data-studio-inspector="rich-markdown-inspector"]'))
    page = psw_page.add_part(page, {"js": PAGED_SAVE_JS + SCRIPT + element_appearance_client_js() + document_design_js(design, "rich-markdown-panel")})
    room = room_paths()
    local_config = {"pyodide": _module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"],
                    "sources": room_addresses(), "languages": list(build_time), "manuscript_mib": MANUSCRIPT_MIB,
                    "css": shared_css + PREVIEW_CSS,
                    "files": {page_key(path): address for path, address in local_files.items()}}
    assets = {"tools/rich-markdown/local-manuscript.mjs":
              ("const CONFIG=" + _psw_shared.script_json(local_config) + ";\n" +
               LOCAL_MANUSCRIPT_JS).encode()}
    assets.update({f"tools/{address}": json.dumps({"text": local[path]}, ensure_ascii=False).encode()
                   for path, address in local_files.items()})
    if build_time:
        modules = ROOT / ".test-deps/makimono/modules"
        _temml_bridge(modules / "temml.mjs")
        for name in ("shiki.mjs", "temml.mjs", "temml-bridge.mjs",
                     "shiki.LICENSE.txt", "temml.LICENSE.txt", "shiki.build.json", "temml.build.json"):
            assets[f"tools/rich-markdown/{name}"] = (modules / name).read_bytes()
    shared = f"<style>{aa.figure_css('ui-mock')}</style>"
    kept = {fence: markup.replace(shared, MOCK_STYLE) for fence, markup in drawn.items()}
    return {**assets, f"tools/#{TOOL}": page,
            **{f"tools/{address}": json.dumps({"text": (presets_map | edits)[path], **({"fragment": fragments[path]} if path in fragments else {})}, ensure_ascii=False)
               for path, address in far.items()},
            **room_files(room_bundles({name: Path(path).read_text(encoding="utf-8") for name, path in room.items()} | toon_sources()
                                      | {"rich_markdown_drawn.json": json.dumps(kept, ensure_ascii=False)}, ROOM))}


# 🪄 推定・推移工房: a ```toon fence named ``ffss`` is one FFSS circuit and its cases. FFSS computes it
# (``moniac_engine.case_views``, the fluidlib uv.lock pins), DRAgoWing draws it, and RenderMarket routes
# the name beside the other figures (``kinds=``): the same chart in the preview, the 💾 HTML and the 🪄 view.
TOON_FENCE = re.compile(r"^```toon\n(.*?)^```[ \t]*$", re.M | re.S)


@functools.cache
def _markdown_scanner():
    """The existing Markdown scanner, also in the stdlib-only Pages publication step."""
    try:
        import markdown as md
    except ModuleNotFoundError as error:
        if error.name != "markdown":
            raise
        from scripts.cli_support import cli_args
        md = cli_args.load_vendored("portfolio_markdown_scanner", ROOT / "vendor/dragowing/vendor/markdown/markdown.py")
    return md


def _strict_scanned_closer(lines, block):
    """Reject an ambiguous scanner-reported closing line, rather than silently activating its contents."""
    if not block["closed"]:
        return
    mark = re.match(r"[ \t]*(`{3,}|~{3,})", lines[block["line"] - 1])
    closing = lines[block["end_line"] - 1]
    if not mark or not re.fullmatch(r"[ \t]*" + re.escape(mark[1][0]) + "{%d,}" % len(mark[1]) + r"[ \t]*\n?", closing):
        raise ValueError("ambiguous code fence closing line")


def heading_sections(text, level=2):
    """Preserve original sections, splitting only actual headings outside outer code fences."""
    md = _markdown_scanner()

    lines = text.splitlines(keepends=True)
    heading_lines = lines.copy()
    for block in md.extract_code_blocks(text, line_numbers=True):
        _strict_scanned_closer(lines, block)
        a, z = block["line"] - 1, block["end_line"]
        heading_lines[a:z] = [re.sub(r"[^\n]", " ", line) for line in heading_lines[a:z]]
    starts = [0, *(heading["line"] - 1 for heading in md.extract_sections("".join(heading_lines), line_numbers=True)
                    if heading["level"] == level), len(lines)]
    return ["".join(lines[a:z]) for a, z in zip(starts, starts[1:])]


def _outside_examples(text):
    """Mask every outer literal/code fence for raw triple-backtick TOON directives; offsets remain unchanged.

    Other supported fences (including live ~~~toon figures) keep their original Markdown for the actual renderer.
    This projection is only for the strict raw triple-TOON app/gather/table readers.
    """
    md = _markdown_scanner()

    lines = text.splitlines(keepends=True)
    for block in md.extract_code_blocks(text, line_numbers=True):
        a, z = block["line"] - 1, block["end_line"]
        if not (block["closed"] and lines[a] == "```toon\n" and re.fullmatch(r"```[ \t]*\n?", lines[z - 1])):
            lines[a:z] = [re.sub(r"[^\n]", " ", line) for line in lines[a:z]]
    return "".join(lines)


def _sub_outside_examples(pattern, fill, text):
    """``pattern.sub(fill, text)`` for the fences a manuscript uses, leaving the ones it only shows as written."""
    out, at = [], 0
    for match in pattern.finditer(_outside_examples(text)):
        out += [text[at:match.start()], fill(match)]
        at = match.end()
    return "".join(out) + text[at:]


def _toon_body_kind(body, kind):
    return re.match(rf"{re.escape(kind)}(\[\d+\])?:", body)


def _toon_fences(text, kind):
    """The bodies of a manuscript's ```toon fences headed ``<kind>:`` or ``<kind>[n]:``, in order, outside the fences it only shows."""
    return [body for body in TOON_FENCE.findall(_outside_examples(text)) if _toon_body_kind(body, kind)]


def toon_values(text, kind):
    """📜 The values of a manuscript's ``<kind>:`` fences (``ffss``, ``video``, …), in order, each read with Ironmate's
    parse_toon; one that does not decode is refused (its owner checks the rest)."""
    return [_toon().parse_toon(body)[kind] for body in _toon_fences(text, kind)]


def toon_fence(kind, value):
    """📜 A ``<kind>:`` fence holding ``value``, written with Ironmate's dump_toon (what :func:`toon_values` reads back)."""
    return "```toon\n" + _toon().dump_toon({kind: value}) + "```\n"


def toon_block(text, refused):
    """📜 The one ```toon fence of a manuscript (or of one of its sections), read with Ironmate's parse_toon; with none or
    several, ``refused`` is raised with how many it found."""
    blocks = TOON_FENCE.findall(_outside_examples(text))
    if len(blocks) != 1:
        raise ValueError(f"{refused}, not {len(blocks)}")
    return _toon().parse_toon(blocks[0])


def locked_record(destination, schema=None):
    """📌 A vendored Markdown+TOON record and where it came from: (record, sha256, link). The bytes are checked against the lock by fleet_check.check_lock."""
    row, = [row for row in json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"] if row["destination"] == destination]
    record = toon_block((ROOT / destination).read_text(encoding="utf-8"), f"expected one record in {destination}")
    if schema and record.get("schema") != schema:
        raise ValueError(f"{destination} is not {schema}")
    return record, row["sha256"], f'https://github.com/{row["repository"]}/blob/{row["commit"]}/{row["source"]}'


def _toon_tables(text):
    """📜 What a page's ``toon`` tables hold together (``tools``, ``words``, …), each read with Ironmate's parse_toon."""
    data = {}
    for body in TOON_FENCE.findall(_outside_examples(text)):
        data |= _toon().parse_toon(body)
    return data


@functools.cache
def _ffss_engine():
    """FFSS's ``moniac_engine`` from the installed fluidlib (uv.lock), or the room's fluidlib beside this file."""
    import importlib
    return importlib.import_module("fluidlib.moniac_engine")


@functools.cache
def _emoji_moods():
    """💭 TaxOntOy's emoji vocabulary from vendor/taxolib (pinned in vendor.lock.json), or the room's copy beside this file:
    its module and its table, read with the pinned TOON codec."""
    path = ROOT / "vendor/taxolib/emoji_moods.py"
    moods = _module("rich_markdown_emoji_moods", path if path.is_file() else Path(__file__).resolve().with_name("taxolib") / "emoji_moods.py")
    return moods, moods.table(_toon().parse_toon)


@functools.cache
def _emoji_signs():
    """🪧 TaxOntOy's emoji signs from vendor/taxolib (pinned in vendor.lock.json): what an emoji stands for on a control, written
    once as ``name: emoji words``. Its module and its table, read with the pinned TOON codec."""
    signs = _module("rich_markdown_emoji_signs", ROOT / "vendor/taxolib/emoji_signs.py")
    return signs, signs.table(_toon().parse_toon)


def emoji_sign(name, labels="both", lang="ja"):
    """🪧 What a control of the sign ``name`` (``switch.warm``) shows: its emoji, its words or both. The pages take a control's
    emoji and words from here, so a test reads the control back to the same name (``emoji_sign_name``)."""
    signs, table = _emoji_signs()
    return signs.show(name, table, labels, lang)


def emoji_sign_row(name, key, on):
    """🪧 A header switch for the sign ``name``: its emoji and words, and its own picture (TaxOntOy's ``icon``, a Fluent outline, drawn by DRAgoWing) when another meaning keeps the emoji (🔥 is the virtual world's fire, so 先に温める shows a blue flame)."""
    signs, table = _emoji_signs()
    row = {"label": signs.show(name, table, "both"), "key": key, "on": on}
    return row if signs.keeps_emoji(name, table) else {**row, "icon": _dragowing().static_svg().icon_svg(signs.icon(name, table))}


def emoji_sign_name(shown, area=None):
    """🪧 The sign a shown text stands for (an emoji, its words, or both): the way back from ``emoji_sign``."""
    signs, table = _emoji_signs()
    return signs.name_of(shown, table, area)


def _emoji_for(word):
    """💭 The face of a feeling or scene word (a ``face`` block's ``mood``): TaxOntOy's best match, by spelling, reading or stem."""
    moods, table = _emoji_moods()
    return moods.emoji_for(word, table)


@functools.cache
def _onto_graphs():
    """🕸️ ONTO's ``knowledgegraph`` from vendor/ontolib (pinned in vendor.lock.json), or the room's copy beside this file."""
    path = ROOT / "vendor/ontolib/knowledgegraph.py"
    return _module("rich_markdown_onto", path if path.is_file() else Path(__file__).resolve().with_name("ontolib") / "knowledgegraph.py")


def onto_markdown(value):
    """🕸️ One ``onto`` value as Markdown＋TOON. ONTO checks the typed graph (unique ids, no dangling edge) and, with
    ``focus``, keeps that node's neighbourhood (``slice_graph``); ascii_artist draws what is left as its card ``diagram``.
    Nothing is inferred here: a node's card is its name and type, an edge's label its relation, in the order written.
    🗂️ With ``graph``, which says what the columns are, the value's own tables are read as the graph instead of ``nodes`` and ``edges``."""
    said = {"title", "caption", "nodes", "edges", "focus", "depth", "direction", "relations"}
    graphs, tables = _onto_graphs(), isinstance(value, dict) and "graph" in value
    if not isinstance(value, dict) or not tables and set(value) - said:
        raise ValueError("🕸️ onto takes title, caption, nodes, edges, focus, depth, direction and relations, or graph and the tables it names")
    if tables:
        named = {row.get("table") for row in (value["graph"] or {}).get("nodes") or []}
        if stray := set(value) - (said - {"nodes", "edges"}) - named - {"graph"}:
            raise ValueError(f"🕸️ graph names no table called {', '.join(sorted(stray))}")
        graph = graphs.table_graph({key: item for key, item in value.items() if key in named}, value["graph"])
    else:
        graph = graphs.build_graph(value.get("nodes"), value.get("edges"))
    if set(value) & {"depth", "direction", "relations"} and "focus" not in value:
        raise ValueError("🕸️ depth, direction and relations narrow the graph around focus")
    if "focus" in value:
        graph = graphs.slice_graph(graph, value["focus"], depth=value.get("depth", 1),
                                   direction=value.get("direction", "both"), relations=value.get("relations"))
    diagram = {"title": value.get("title") or "onto", "layout": "cards",
               "nodes": [{"id": node["id"], "label": str(node.get("name") or node["id"]),
                          **({"note": str(node["type"])} if node.get("type") else {}),
                          **({"tone": "accent"} if node["id"] == value.get("focus") else {})} for node in graph["nodes"]],
               "edges": [{"source": edge["source"], "target": edge["target"],
                          **({"label": str(edge["relation"])} if edge.get("relation") else {})} for edge in graph["edges"]],
               **({"caption": value["caption"]} if value.get("caption") else {})}
    return toon_fence("diagram", diagram)


def ffss_markdown(value):
    """🪄 One ``ffss`` value as Markdown＋TOON: its cases on the selected axes, the final reading beside
    the engine's conservation error (FFSS counts in integers, so a correct run shows 0), then each case's 🖥️ ``terminal``
    (FFSS's frames of every tank and link, stepped by hand)."""
    charts, table, screens = _ffss_parts(value)
    return charts[0][1] + table + screens


def _ffss_parts(value, *, both=False):
    """Reuse FFSS coordinates in every view, including the exact recorded step."""
    import markdown as md

    if not isinstance(value, dict):
        raise ValueError("ffss requires a circuit block")
    block = value.copy()
    checkpoints = block.pop("checkpoints", [])
    if (not isinstance(checkpoints, list) or ("checkpoints" in value and not checkpoints)
            or any(type(step) is not int or step < 0 for step in checkpoints)
            or sorted(set(checkpoints)) != checkpoints):
        raise ValueError("ffss checkpoints must list distinct nonnegative steps in order")
    selected = block.pop("x_axis", None)  # Original manuscript selector; new ones use x.quantity.
    if "x_axis" in value and selected not in ("time", "step"):
        raise ValueError("x_axis must be time or step")
    views = _ffss_engine().case_views(block)
    run, chart = views["simulation"], views["chart"]
    screens = "".join("\n" + toon_fence("terminal", screen) for screen in views["terminal"])
    requested = block.get("x", {}).get("quantity", "time")
    primary = requested if requested in ("time", "step") else "observation"
    selected = selected or primary
    order = dict.fromkeys((selected, primary, "time", "step")) if both else [selected]
    charts = []
    for key in order:
        projection = chart
        if key != primary:
            step = key == "step"
            axis = {"label": "計算ステップ" if step else "モデル進行座標", "unit": "",
                    "type": "discrete" if step else "continuous"}
            series = []
            for case in run["cases"]:
                series.append({"name": case["label"], "x": case["step" if step else "t"], "y": case["y"]})
            projection = {**chart, "axes": {**chart["axes"], "x": axis}, "series": series}
        charts.append((projection["axes"]["x"]["label"], toon_fence("multi-series", projection) + "\n"))
    table = md.table(["条件", f"最終観測値・{chart['title']} ({run['unit']})", "総量の誤差（整数単位）"],
                     [[c["label"], f"{c['y'][-1]:.12g}", c["conservation_error_q"]] for c in run["cases"]])
    if checkpoints:
        observations = []
        for case in run["cases"]:
            at = dict(zip(case["step"], case["y"], strict=True))
            if not set(checkpoints) <= at.keys():
                raise ValueError("ffss checkpoints must reference observed steps")
            observations.append(at)
        table = md.table(
            ["計算ステップ", f"{chart['title']} ({run['unit']})", "条件"],
            [[step, f"{at[step]:.6g}", case["label"]] for step in checkpoints
             for case, at in zip(run["cases"], observations, strict=True)]
        ) + "\n" + table
    return charts, table, screens


GATHER = re.compile(r"^```toon\ngather:\n(.*?)^```[ \t]*$", re.M | re.S)



def site_split(text):
    """📄 docs/site.md's pages: the front page, then each page that a ``---`` line (outside code fences) puts before its ``# ``
    title. Splitting it is how a page grows into a file of its own, if it ever needs to."""
    return list(_site_pages(text))


@functools.lru_cache(maxsize=2)
def _site_pages(text):
    """The split itself, kept for the text last read: a build reads one page after another from the same manuscript, and
    a ``---`` line (a card's separator, a rule) only looks ahead to the next line that has text, not over a copy of the rest."""
    pages, fence, lines = [[]], None, text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        mark = re.match(r"(`{3,}|~{3,})", line)
        if fence is None and mark:
            fence = mark[1]
        elif fence and re.fullmatch(re.escape(fence[0]) + "{%d,}[ \t]*\n?" % len(fence), line):
            fence = None
        elif fence is None and re.fullmatch(r"---[ \t]*\n", line) and next(
                (lines[j] for j in range(i + 1, len(lines)) if lines[j].strip()), "").startswith("# "):
            pages.append([])
            continue
        pages[-1].append(line)
    return tuple("".join(page).strip("\n") + "\n" for page in pages)


def site_join(pages):
    """📄 The pages of :func:`site_split` back into one docs/site.md."""
    return "\n\n---\n\n".join(page.strip("\n") for page in pages) + "\n"


SITE_TOON_SCHEMA = "portfolio-site-toon/1"


def _site_toon_text_limit(text):
    if type(text) is not str or len(text.encode("utf-8")) > MANUSCRIPT_MIB * 2 ** 20:
        raise ValueError("invalid manuscript size")
    return text


def _site_toon_same(a, b):
    """Preserve key order and numeric types, not Python's loose bool/int equality."""
    return json.dumps(a, ensure_ascii=False, allow_nan=False, separators=(",", ":")) == json.dumps(
        b, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def site_toon_document(text):
    """Compose the existing page/fence readers into native typed TOON, retaining lexical text only where needed."""
    md = _markdown_scanner()

    _site_toon_text_limit(text)
    cursor, pages = 0, []
    for page in site_split(text):
        core = page.rstrip("\n")
        start = text.find(core, cursor)
        if start < 0:
            raise ValueError("site page not found")
        separator, cursor = text[cursor:start], start + len(core)
        lines, parts, offset = core.splitlines(keepends=True), [], 0
        for fence in md.extract_code_blocks(core, line_numbers=True):
            _strict_scanned_closer(lines, fence)
            a, z = fence["line"] - 1, fence["end_line"]
            if a > offset:
                parts.append({"kind": "markdown", "text": "".join(lines[offset:a])})
            raw = "".join(lines[a:z])
            opener, closer = lines[a], lines[z - 1] if fence["closed"] else ""
            body = "".join(lines[a + 1:z - 1]) if fence["closed"] else ""
            native = _site_toon_native(opener, body, closer, fence)
            if native is not None:
                value, canonical = native
                part = {"kind": "toon", "opening": opener, "closing": closer, "value": value}
                if body != canonical:
                    part["original_format"] = body
            else:
                part = {"kind": "literal-fence", "text": raw}
            parts.append(part)
            offset = z
        if offset < len(lines):
            parts.append({"kind": "markdown", "text": "".join(lines[offset:])})
        pages.append({"separator": separator, "parts": parts})
    return {"schema": SITE_TOON_SCHEMA, "pages": pages, "tail": text[cursor:]}


def _site_toon_dispatch(text, value):
    """Actual raw directive dispatch must not differ merely because the lexical spelling changed."""
    masked = _outside_examples(text)
    bodies = TOON_FENCE.findall(masked)
    return (tuple(app_named(text)), tuple(key for key in value if any(_toon_body_kind(body, key) for body in bodies)),
            bool(GATHER.search(masked)), bool(VIDEO_FENCE.search(masked)), len(bodies))


def _site_toon_native(opening, body, closing, fence):
    mark = re.fullmatch(r"(`{3,}|~{3,})toon\n", opening)
    if not (fence["closed"] and mark and _site_archive_closer(mark[1], closing) and fence["info"] == "toon"):
        return None
    try:
        value = _toon().parse_toon(body)
        if type(value) is not dict:
            return None
        canonical = _toon().dump_toon(value)
        if not _site_toon_same(_toon().parse_toon(canonical), value):
            return None
        if _site_toon_dispatch(opening + body + closing, value) != _site_toon_dispatch(opening + canonical + closing, value):
            return None
    except (ValueError, TypeError):
        return None
    return value, canonical


def _site_archive_closer(mark, closing):
    return type(closing) is str and re.fullmatch(re.escape(mark[0]) + "{%d,}" % len(mark) + r"[ \t]*\n?", closing)


def _site_toon_one_fence(text):
    md = _markdown_scanner()

    blocks = md.extract_code_blocks(text, line_numbers=True)
    if len(blocks) != 1 or blocks[0]["line"] != 1 or blocks[0]["end_line"] != len(text.splitlines()):
        raise ValueError("invalid literal fence extent")
    _strict_scanned_closer(text.splitlines(keepends=True), blocks[0])
    return blocks[0]


def _site_toon_part(part):
    md = _markdown_scanner()

    if type(part) is not dict or type(part.get("kind")) is not str:
        raise ValueError("invalid chunk")
    kind = part["kind"]
    if kind in ("markdown", "literal-fence"):
        if set(part) != {"kind", "text"}:
            raise ValueError("ambiguous literal")
        text = _site_toon_text_limit(part["text"])
        if kind == "markdown" and md.extract_code_blocks(text, line_numbers=True):
            raise ValueError("fence hidden in prose")
        if kind == "literal-fence":
            fence = _site_toon_one_fence(text)
            lines = text.splitlines(keepends=True)
            if fence["closed"] and _site_toon_native(lines[0], "".join(lines[1:-1]), lines[-1], fence) is not None:
                raise ValueError("live native fence must use its native object")
            return text, fence
        return text, None
    fields = {"kind", "opening", "closing", "value"}
    if kind != "toon" or set(part) not in (fields, fields | {"original_format"}):
        raise ValueError("unknown chunk")
    opening, closing, value = part["opening"], part["closing"], part["value"]
    mark = re.fullmatch(r"(`{3,}|~{3,})toon\n", opening) if type(opening) is str else None
    if not mark or not _site_archive_closer(mark[1], closing) or type(value) is not dict:
        raise ValueError("invalid native fence")
    canonical = _toon().dump_toon(value)
    if not _site_toon_same(_toon().parse_toon(canonical), value):
        raise ValueError("native value failed strict identity")
    if "original_format" in part:
        original = _site_toon_text_limit(part["original_format"])
        parsed = _toon().parse_toon(original)
        prior = _site_toon_one_fence(opening + original + closing)
        if (not prior["closed"] or prior["language"] != "toon" or type(parsed) is not dict
                or _site_toon_native(opening, original, closing, prior) is None):
            raise ValueError("invalid lexical metadata or changed raw directive dispatch")
        # A stale but valid format never wins over a deliberate native edit.
        if _site_toon_same(parsed, value):
            canonical = original
    result = opening + canonical + closing
    fence = _site_toon_one_fence(result)
    if not fence["closed"] or fence["language"] != "toon" or not _site_toon_same(_toon().parse_toon(fence["code"]), value):
        raise ValueError("native render ambiguity")
    return result, fence


def site_toon_text(document):
    """Return a manuscript only after strict field, fence and existing page-boundary validation."""
    md = _markdown_scanner()

    if (type(document) is not dict or set(document) != {"schema", "pages", "tail"}
            or document["schema"] != SITE_TOON_SCHEMA or type(document["pages"]) is not list
            or not 1 <= len(document["pages"]) <= 10000):
        raise ValueError("invalid document schema")
    if type(document["tail"]) is not str or not re.fullmatch(r"\n*", document["tail"]):
        raise ValueError("invalid tail")
    result, cores, total = [], [], 0
    for i, page in enumerate(document["pages"]):
        if (type(page) is not dict or set(page) != {"separator", "parts"} or type(page["separator"]) is not str
                or type(page["parts"]) is not list):
            raise ValueError("invalid page")
        if not re.fullmatch(r"\n*" if i == 0 else r"\n*---[ \t]*\n+", page["separator"]):
            raise ValueError("invalid separator")
        total += len(page["parts"])
        if total > 100000:
            raise ValueError("too many manuscript chunks")
        parts = [_site_toon_part(part) for part in page["parts"]]
        core = "".join(text for text, _ in parts)
        starts, at = {}, 0
        for number, line in enumerate(core.splitlines(keepends=True)):
            starts[at] = number
            at += len(line)
        expected, at = [], 0
        for text, fence in parts:
            if fence is not None:
                if at not in starts:
                    raise ValueError("fence must start at an exact line boundary")
                expected.append({**fence, "line": fence["line"] + starts[at], "end_line": fence["end_line"] + starts[at]})
            at += len(text)
        if md.extract_code_blocks(core, line_numbers=True) != expected:
            raise ValueError("ambiguous chunk boundaries")
        result.extend((page["separator"], core))
        cores.append(core)
    rebuilt = _site_toon_text_limit("".join(result) + document["tail"])
    if [page.rstrip("\n") for page in site_split(rebuilt)] != cores:
        raise ValueError("ambiguous page boundaries")
    return rebuilt


def _site_toon_schema(text):
    first = _site_toon_text_limit(text).removeprefix("\ufeff").partition("\n")[0].rstrip("\r")
    return first.removeprefix("schema: ") if first.startswith("schema: ") else ""


def import_site_toon(text):
    if _site_toon_schema(text) != SITE_TOON_SCHEMA:
        raise ValueError("expected structured site TOON")
    return site_toon_text(_toon().parse_toon(text.removeprefix("\ufeff")))


SITE_ARCHIVE_SCHEMA = "portfolio-site-archive/1"
_SITE_ARCHIVE_EXTRA = (
    "docs/intro.ja.md", "docs/procedures.md", "docs/icons.md",
    "docs/world-classroom.md", "docs/world-demo.md", "docs/world-school.md", "docs/world-overworld.md",
    "docs/world-cities.md", "docs/world-nagoya.md", "docs/world-lessons.md", "docs/world-text.md",
)
_SITE_ARCHIVE_NATIVE = ("docs/better-than-word-presets.toon", "docs/front-profile-projects.toon", "scripts/london-dragon.toon")
_SITE_ARCHIVE_ACTIVE = ContextVar("site_archive_active", default=None)
_SITE_ARCHIVE_GRADE = ContextVar("site_archive_grade", default=None)


def _site_archive_catalog_scope(root, manifest, *, require_files):
    catalog = {path.partition("#")[0] for path, _ in
               (*preset_entries(root, manifest=manifest, require_files=require_files),
                *simulation_entries(root, manifest=manifest, require_files=require_files))}
    markdown = (catalog - {SITE}) | set(_SITE_ARCHIVE_EXTRA)
    forbidden = {"docs/world-guide.md", "docs/osaka-guide.md"}
    if markdown & forbidden:
        raise ValueError("generated guide is not an authored archive source")
    return tuple(sorted([*( (path, "markdown") for path in markdown),
                         *((path, "toon") for path in _SITE_ARCHIVE_NATIVE)]))


def site_archive_paths(root=ROOT):
    """Trusted authored manuscript scope, not generated guides, evidence, code or machine registries."""
    root = Path(root).resolve()
    manifest = _toon().parse_toon(_archive_file(root, PRESET_MANIFEST).read_text(encoding="utf-8"))
    scope = _archive_scope(_site_archive_catalog_scope(root, manifest, require_files=True))
    for path in (SITE, *(path for path, _ in scope)):
        _archive_file(root, path)
    return scope


def _archive_scope(expected):
    if type(expected) not in (tuple, list) or not expected or len(expected) > 1000:
        raise ValueError("invalid archive scope")
    result = []
    for row in expected:
        if type(row) not in (list, tuple) or len(row) != 2 or any(type(x) is not str for x in row):
            raise ValueError("invalid archive path")
        path, kind = row
        if kind == "markdown":
            if ((path != "docs/intro.ja.md" and not re.fullmatch(r"docs/[a-z0-9]+(?:-[a-z0-9]+)*\.md", path))
                    or path in {SITE, "docs/osaka-guide.md", "docs/world-guide.md"}):
                raise ValueError("non-manuscript archive path")
        elif kind != "toon" or path not in _SITE_ARCHIVE_NATIVE:
            raise ValueError("unknown native archive source")
        result.append((path, kind))
    if result != sorted(result) or len({path for path, _ in result}) != len(result):
        raise ValueError("duplicate or unordered archive scope")
    return tuple(result)


def _archive_file(root, path):
    target = root / path
    if not target.is_file() or target.resolve() != target:
        raise ValueError("archive source must be a regular reviewed file")
    return target


def _native_archive_part(path, source):
    value = _toon().parse_toon(source)
    canonical = _toon().dump_toon(value)
    if not _site_toon_same(_toon().parse_toon(canonical), value):
        raise ValueError("native file changes representation")
    part = {"path": path, "format": "toon", "value": value}
    if canonical != source:
        part["original_format"] = source
    return part


def _native_archive_text(part):
    if set(part) not in ({"path", "format", "value"}, {"path", "format", "value", "original_format"}):
        raise ValueError("invalid native companion")
    value = part["value"]
    canonical = _toon().dump_toon(value)
    if not _site_toon_same(_toon().parse_toon(canonical), value):
        raise ValueError("native file changes representation")
    if "original_format" in part:
        raw = _site_toon_text_limit(part["original_format"])
        if _site_toon_same(_toon().parse_toon(raw), value):
            return raw
    return canonical


def import_site_archive(text, expected):
    """Read only the exact trusted manuscript scope; no path from the archive can expand it."""
    if _site_toon_schema(text) != SITE_ARCHIVE_SCHEMA:
        raise ValueError("expected full site TOON archive")
    scope = _archive_scope(expected)
    doc = _toon().parse_toon(text.removeprefix("\ufeff"))
    if (type(doc) is not dict or set(doc) != {"schema", "main", "companions"} or doc["schema"] != SITE_ARCHIVE_SCHEMA
            or type(doc["companions"]) is not list or len(doc["companions"]) != len(scope)):
        raise ValueError("invalid site archive")
    sources = {SITE: site_toon_text(doc["main"])}
    for part, (path, kind) in zip(doc["companions"], scope, strict=True):
        if type(part) is not dict or part.get("path") != path or part.get("format") != kind:
            raise ValueError("unexpected, missing or duplicate archive path")
        if kind == "markdown":
            if set(part) != {"path", "format", "document"}:
                raise ValueError("ambiguous Markdown companion")
            sources[path] = site_toon_text(part["document"])
        else:
            sources[path] = _native_archive_text(part)
    if PRESET_MANIFEST in sources and _site_archive_catalog_scope(ROOT, _toon().parse_toon(sources[PRESET_MANIFEST]), require_files=False) != scope:
        raise ValueError("archive catalogue changes the trusted source scope")
    if sum(len(source.encode("utf-8")) for source in sources.values()) > MANUSCRIPT_MIB * 2 ** 20:
        raise ValueError("restored archive too large")
    return sources


def opened_site_archive(name, text, expected):
    """The document editor explicitly extracts only the main draft; full companion edits remain in the archive."""
    if Path(name).suffix.lower() != ".toon":
        raise ValueError("expected .toon archive")
    sources = import_site_archive(text, expected)
    return {"text": sources[SITE], "companions": len(sources) - 1}


def _archive_snapshot(root):
    root = Path(root).resolve()
    scope = _archive_scope(site_archive_paths(root))
    signature = tuple((path, _archive_file(root, path).stat().st_mtime_ns, _archive_file(root, path).stat().st_size)
                      for path in (SITE, *(path for path, _ in scope)))
    return root, scope, signature


def _site_archive_build_pair(root, scope, signature):
    sources = {path: _archive_file(root, path).read_bytes().decode("utf-8")
               for path, _, _ in signature}
    if _archive_snapshot(root) != (root, scope, signature):
        raise ValueError("archive sources changed during compilation")
    parts = []
    for path, kind in scope:
        source = sources[path]
        if kind == "markdown":
            parts.append({"path": path, "format": kind, "document": site_toon_document(source)})
        else:
            parts.append(_native_archive_part(path, source))
    doc = {"schema": SITE_ARCHIVE_SCHEMA, "main": site_toon_document(sources[SITE]), "companions": parts}
    encoded = _site_toon_text_limit(_toon().dump_toon(doc))
    restored = import_site_archive(encoded, scope)
    if restored != sources:
        raise ValueError("site archive is not lossless")
    return encoded.encode("utf-8"), restored


@contextmanager
def site_archive_grade_projection(authored):
    """The existing grade-test expansion is a derived view, never an authored public archive."""
    if _SITE_ARCHIVE_ACTIVE.get() is not None:
        raise ValueError("cannot derive a grade during a native archive build")
    token = _SITE_ARCHIVE_GRADE.set(_site_toon_text_limit(authored))
    try:
        yield
    finally:
        _SITE_ARCHIVE_GRADE.reset(token)


def site_archive_is_grade_projection():
    return _SITE_ARCHIVE_GRADE.get() is not None


def site_archive_guide_source(root=ROOT):
    """Canonical guide input even while a temporary grade repeats it for display."""
    authored = _SITE_ARCHIVE_GRADE.get()
    return site_source(root) if authored is None else authored


@contextmanager
def site_archive_build_input(root=ROOT):
    """Immutable source snapshot, shared by nested stages and released on every exit."""
    if site_archive_is_grade_projection():
        yield False
        return
    root = Path(root).resolve()
    active = _SITE_ARCHIVE_ACTIVE.get()
    if active is not None:
        if active[0][0] != root:
            raise ValueError("nested build source must match")
        yield False
        return
    snapshot = _archive_snapshot(root)
    pair = _site_archive_build_pair(*snapshot)
    token = _SITE_ARCHIVE_ACTIVE.set((snapshot, pair))
    try:
        yield True
    finally:
        _SITE_ARCHIVE_ACTIVE.reset(token)


def manuscript_source(path, root=ROOT):
    root = Path(root).resolve()
    active = _SITE_ARCHIVE_ACTIVE.get()
    if active is not None and active[0][0] == root:
        snapshot, pair = active
        signature = next((row for row in snapshot[2] if row[0] == path), None)
        if signature is not None:
            stat = _archive_file(root, path).stat()
            if signature[1:] != (stat.st_mtime_ns, stat.st_size):
                raise ValueError("archive source changed during build")
            return pair[1][path]
    return (root / path).read_text(encoding="utf-8")


def site_source(root=ROOT):
    return manuscript_source(SITE, root)


def site_toon_bytes(root=ROOT):
    """The published archive is the same native input used through the build readers."""
    if site_archive_is_grade_projection():
        raise ValueError("a derived grade projection is not an authored archive")
    root = Path(root).resolve()
    active = _SITE_ARCHIVE_ACTIVE.get()
    if active is not None and active[0][0] == root:
        snapshot, pair = active
    else:
        snapshot = _archive_snapshot(root)
        pair = _site_archive_build_pair(*snapshot)
    if _archive_snapshot(root) != snapshot:
        raise ValueError("archive source scope changed during build")
    encoded, restored = pair
    if any(_archive_file(root, path).read_bytes().decode("utf-8") != source for path, source in restored.items()):
        raise ValueError("archive source changed during build")
    return encoded


@functools.lru_cache(maxsize=8)
def _site_page(text, page):
    pages = site_split(text)
    if not page:
        return pages[0]
    titles = {"document-library": "📚 文書ライブラリ", "handbook": "📗 書き方の手引き"}
    titles |= {row["id"]: row["title"] for row in _toon_tables(pages[0]).get("tools", [])}
    found = [one for one in pages[1:] if one.partition("\n")[0] == f"# {titles.get(page, page)}"]
    if len(found) != 1:
        raise ValueError(f"{SITE}: one page under # {titles.get(page, page)}")
    return found[0]


def page_key(source):
    """🔑 A manuscript's short name: the page of ``docs/site.md#<page>``, a file's stem otherwise."""
    return source.partition("#")[2] or Path(source).stem


def read(source, root=ROOT):
    """📖 A manuscript's text: ``docs/site.md#<tool id or title>`` is that page of the site, ``docs/site.md`` its front page,
    any other path the file itself."""
    path, _, page = source.partition("#")
    text = manuscript_source(path, root)
    return _site_page(text, page) if path == SITE else text


FENCE = re.compile(r"^(`{3,})([^\n`]*)\n(.*?)^\1[ \t]*$", re.M | re.S)


def _site_written():
    """📄 docs/site.md's front page and its ``tools`` rows that are pages (made ``from`` some repository), in the shelf's order."""
    front = read(SITE)
    return front, [row for row in _toon_tables(front)["tools"] if row["from"]]


def _manuscript_map():
    """🗺️ Which manuscript makes which part of the site, read from the manuscripts themselves: docs/site.md's front page
    sections and its other pages (each 🧰 tool's, in ``tools``, and the rest), the worlds' manuscripts and the notes' catalogue."""
    front, tools = _site_written()
    rows = [("🏠 トップ：" + heading.strip(), SITE, "文章と TOON の表")
            for heading in re.findall(r"^## (?![❓💡] )(.+)$", front, re.M)]
    rows += [(f"🧰 道具：{row['title']}", f"{SITE}#{row['id']}",
              "道具（app:）の上と下に文章" if row["id"] in app_named(read(f"{SITE}#{row['id']}")) else "原稿だけのページ") for row in tools]
    titles = {f"# {row['title']}" for row in tools}
    rows += [("📄 ページ：" + page.partition("\n")[0][2:], f"{SITE}#{page.partition(chr(10))[0][2:]}", "TOON の原稿")
             for page in site_split(site_source())[1:] if page.partition("\n")[0] not in titles]
    for path in sorted((ROOT / "docs").glob("world-*.md")):
        text = manuscript_source(path.relative_to(ROOT).as_posix())
        title = re.match(r"# (.+)", text)
        if title and TOON_FENCE.search(_outside_examples(text)):
            rows.append(("🪐 ワールド：" + title[1], f"docs/{path.name}", "TOON の原稿"))
    rows += [(f"📚 ノート：{label}", path, "解説ノート") for path, label in preset_entries()]
    rows += [(f"🪄 ノート：{label}", path, "解説ノート") for path, label in simulation_entries()]
    escape = lambda cell: cell.replace("|", "\\|")
    return ("| どこ | 原稿 | 書き方 |\n| --- | --- | --- |\n"
            + "\n".join(f"| {escape(where)} | `{path}` | {how} |" for where, path, how in rows))


# The desktop stage opts into this one operation boundary. Interactive manuscript editing and other callers
# do not record work; each stage scope is reset even if a render/classification fails.
_SITE_CLASSIFICATION_WORK = ContextVar("site_classification_work", default=None)


@contextmanager
def observe_site_classification(work):
    token = _SITE_CLASSIFICATION_WORK.set((work, []))
    try:
        yield
    finally:
        _SITE_CLASSIFICATION_WORK.reset(token)


def site_pages(notes):
    """🗂️ Every page of the site as one manuscript, a page each (``---``, where 🔍's 改ページ and 💾's HTML break): 🏠 the front
    page, then each 🧰 tool page in docs/site.md's ``tools`` order (all but 🗃️ 例の工房, samples of how to write), each under its
    ``# `` title with the manuscript it is written in, its own ``gather:`` filled in. A ``toon`` fence the editor has no drawing for stays named in a line: an
    ``app:`` is the tool the site runs there, the front page's tables are what the site draws its sections from."""
    pages = [f"{SITE}#{row['id']}" for row in _site_written()[1] if row["id"] != EXAMPLES]
    observed = _SITE_CLASSIFICATION_WORK.get()

    def classify(fence, body):
        if observed is not None:
            work, child_spans = observed
            child_spans.append(0)
            started = perf_counter_ns()
        try:
            try:
                render_fragment(fence, build_time={})
            finally:
                if observed is not None:
                    elapsed = perf_counter_ns() - started
                    own = elapsed - child_spans.pop()
                    if child_spans:
                        child_spans[-1] += elapsed
            return fence
        except (ValueError, TypeError, KeyError):
            key = re.match(r"[^\n:\[{]*", body)[0]
            if key == "app":
                return f"> 🧰 `{body.partition(chr(10))[0].strip()}`：ここで道具が動きます（サイトの画面）"
            # The front's two unrenderable tables now declare one reviewed native
            # original. Keep their existing readable names and identify the source,
            # without copying the data or resolving arbitrary manuscript paths.
            if key in {"profile_source", "projects_source"}:
                native = "docs/front-profile-projects.toon"
                try:
                    pointer = _toon().parse_toon(body)
                except (ValueError, TypeError, KeyError):
                    pointer = None
                # The projects section also retains its own short-name table in
                # the main manuscript. Accept that exact companion, not arbitrary
                # extra keys or a second source pointer.
                labels = pointer.get("project_labels") if isinstance(pointer, dict) else None
                valid_labels = (key == "projects_source" and isinstance(labels, list)
                                and all(isinstance(row, dict) and set(row) == {"name", "label"}
                                        and all(isinstance(row[field], str) and row[field] for field in ("name", "label"))
                                        for row in labels))
                if pointer == {key: native} or (valid_labels and pointer == {key: native, "project_labels": labels}):
                    return f"> 📄 `{key.removesuffix('_source')}`：サイトが表や一覧に描くデータ（原本：`{native}`）"
            return f"> 📄 `{key}`：サイトが表や一覧に描くデータ（原稿にそのまま）"
        finally:
            if observed is not None:
                # The complete render input is the original fence and fixed fresh build_time={} argument,
                # in this stage's context. No memo hits are recorded, and an observation is never a TOON error.
                identity = b"build_time={}\0" + fence.encode("utf-8", "surrogatepass") if own >= 0 else None
                work.record("site_pages.render_fragment", identity, max(0, own))

    # Identical static TOON in multiple source pages has the same classification.
    # Keep only this request's original fence or fallback text, not rendered HTML.
    # Large inline artwork does not occupy the bounded memo of ordinary fences.
    @functools.lru_cache(maxsize=1024)
    def classified(fence):
        return classify(fence, FENCE.fullmatch(fence)[3])

    def drawn(match):
        if match[2].strip() != "toon":
            return match[0]
        return classified(match[0]) if len(match[0]) <= 65536 else classify(match[0], match[3])

    out = []
    for path in [SITE, *pages]:
        text = gathered_markdown(read(path), notes)
        title, _, body = text.partition("\n") if text.startswith("# ") else ("# 🏠 トップ", "", text)
        out.append(f"{title}\n\n原稿：`{path}`\n\n{FENCE.sub(drawn, body).strip()}\n")
    return "\n---\n\n".join(out)


def gathered_markdown(text, notes):
    """🧲 A manuscript's ``gather:`` fences, filled in at build time with what other manuscripts already hold, so a page made of
    them stays a manuscript. ``gather: {kind: <name>}`` stands for every ``<name>:`` fence of the notes ``(title, path, text)``,
    in the catalogue's order, each under its note's title and path, as written there (🪄 the ``ffss`` circuits);
    ``{manuscripts: site}`` for the table of which manuscript makes which part of the site, ``{pages: site}`` for every page of
    the site itself (``site_pages``), ``{examples: <where>}`` for the examples a tool's page holds
    (``example_gathered``). Any other key, a kind no note holds or a note with no fence is refused (a page that would be
    empty is a mistake, not a page)."""
    def fill(match):
        value = _toon().parse_toon("gather:\n" + match[1])["gather"]
        if value == {"manuscripts": "site"}:
            return _manuscript_map()
        if value == {"pages": "site"}:
            return site_pages(notes)
        if isinstance(value, dict) and set(value) == {"examples"}:   # 🗃️ what a tool's page already holds
            return example_gathered(value["examples"])
        if not isinstance(value, dict) or set(value) != {"kind"} or not isinstance(kind := value["kind"], str) \
                or not re.fullmatch(r"[a-z][a-z0-9-]*", kind):
            raise ValueError(f"🧲 gather names one kind or the site's manuscripts: {match[0]!r}")
        found = [(title, path, body) for title, path, note in notes for body in _toon_fences(note, kind)]
        if not found:
            raise ValueError(f"🧲 no note holds a {kind}: fence")
        return "\n\n".join(f"## {title}\n\n原稿：`{path}`\n\n```toon\n{body}```" for title, path, body in found)
    return _sub_outside_examples(GATHER, fill, text)


def _app_fences(text, tool=r"\S*"):
    """🧰 The ``app: <id>`` fences a manuscript places, outside longer fences that only show how one is written: below its
    ``app:`` line a fence may carry the app's own TOON (its words, say), so what the app says is written in the manuscript too."""
    return list(re.finditer(rf"^```toon\napp: ?({tool})\n((?:(?!```).*\n)*?)```[ \t]*$\n?", _outside_examples(text), re.M))


def app_named(text):
    """🧰 The tools a manuscript places (its ``app: <id>`` fences)."""
    return [fence[1] for fence in _app_fences(text)]


def app_data(text, tool):
    """🧰 What an app's fence carries below its ``app: <id>`` line, read as TOON (empty when it carries nothing)."""
    fences = _app_fences(text, re.escape(tool))
    if len(fences) != 1:
        raise ValueError(f"🧰 a manuscript holds one app: {tool} fence")
    body = fences[0][2]
    data = _toon().parse_toon(body) if body.strip() else {}
    if not isinstance(data, dict):
        raise ValueError(f"🧰 app: {tool} carries TOON keys")
    return data


def app_layout(text, tool, *groups):
    """Placement data from an app's existing TOON fence, not another renderer or runtime. ``layout[n]: a,b`` alone is the workspace."""
    layout = app_data(text, tool).get("layout")
    layout = {"workspace": layout} if isinstance(layout, list) else layout
    if not isinstance(layout, dict) or set(layout) != set(groups):
        raise ValueError(f"🧰 app: {tool} layout must name {', '.join(groups)}")
    return layout


def app_designs(ui, text, tool, scope=None):
    """🎨 An app's ``design[n]{id,label,labels,<length>…}`` rows as PySaiyanWeBoo's whole preset: the first row is the default, a length's
    column is its ``--ui-`` variable, and the regions follow ``layout`` (its workspace, 📽️ its deck) unless a row's ``regions`` orders them."""
    from pswlib import theme as psw_theme
    data = app_data(text, tool)
    rows, layout = data.get("design"), data.get("layout")
    if isinstance(layout, dict):
        layout = layout.get("workspace", layout.get("deck"))
    if not isinstance(layout, list) or not isinstance(rows, list) or not rows or not all(isinstance(row, dict) and "id" in row for row in rows):
        raise ValueError(f"🎨 app: {tool} carries layout and design[n]{{id,label,labels,…}}")
    own = ("id", "label", "labels", "regions")
    return {"schema": psw_theme.DESIGN_PRESETS_SCHEMA, "scope": scope or tool, "default": rows[0]["id"], "presets": [
        {**{key: row.get(key) for key in own[:3]}, "regions": str(row.get("regions") or "").split() or list(layout),
         "vars": {"--ui-" + key: value for key, value in row.items() if key not in own}} for row in rows]}


def app_design(ui, manuscript, tool, layout, *, movable, variables, label="画面デザイン", key=None):
    """Build the same provider-owned preference, native selector and scoped CSS for an authored workshop."""
    from pswlib import parts as psw_parts
    from pswlib import theme as psw_theme
    vocabulary = {"regions": tuple(layout), "movable": movable, "variables": variables}
    spec = app_designs(ui, manuscript, tool)
    design = psw_theme.validate_design_presets(spec, **vocabulary)
    if design["scope"] != tool or next(p for p in design["presets"] if p["id"] == design["default"])["regions"] != layout:
        raise ValueError(f"{tool} default design must preserve the authored layout")
    key = key or tool + "-design"
    choices = tuple((p["id"], p["label"]) for p in design["presets"])
    return {
        "data": design, "key": key,
        "root": f' data-ui-design-scope="{tool}" data-ui-design="{design["default"]}"',
        "chooser": '<div data-ui-design-local>' + psw_parts.draft_select(choices, key=key, id=key+"-choice",
                         label=label, selected=design["default"]) + '</div>',
        "settings": [{"label": label, "key": key,
                      "options": [{"value": value, "label": text} for value, text in choices]}],
        "css": psw_theme.design_presets_css(spec, **vocabulary),
    }


def document_design_js(design, panel_id, *, setup_js="null"):
    """Bind the provider design and optional local setup when the authored view is joined."""
    from pswlib import shared as _psw_shared
    import pysaiyanweboo as ui

    encoded = _psw_shared.script_json([panel_id, design["data"], design["key"]])
    return (r"""
;((panelId, spec, key, setup) => {
  import('./vendor/pswb/js/records.js').then(({bindDesignPresets}) => {
    const bind = root => {
      setup?.(root);
      bindDesignPresets(root,spec,{chromeKey:key,view:spec.scope});
    };
    const root = document.getElementById(panelId);
    if(root?.isConnected){bind(root);return}
    // PSWB may park the view while a module is loading, then reattach its
    // existing nodes without running its scripts again. Resume once on the
    // actual view event, not on another screen or from a detached node.
    const resumeDesign = event => {
      if(event.detail?.name!==spec.scope)return;
      const current = document.getElementById(panelId);
      if(!current?.isConnected)return;
      document.removeEventListener('ui-chrome-view',resumeDesign);
      bind(current);
    };
    document.addEventListener('ui-chrome-view',resumeDesign);
  });
})(...""" + encoded + ", " + setup_js + ");")


def region_html(order, fragments):
    """Arrange real, already-built regions exactly once. TOON may only name known slots, never HTML or a handler."""
    if (not isinstance(order, list) or not all(isinstance(key, str) for key in order)
            or len(order) != len(fragments) or set(order) != set(fragments)):
        raise ValueError(f"🧰 layout must use each region once: {', '.join(fragments)}")
    return "".join(fragments[key] for key in order)


def abbr_marked(text, abbr):
    """The text, escaped, with the first use of each ``abbr`` term (from ``app_words``) marked up with what it stands for."""
    text = html.escape(text, quote=False)
    for term, meaning in abbr.items():
        text = re.sub(rf"(?<![A-Za-z]){re.escape(html.escape(term, quote=False))}(?![A-Za-z])",
                      lambda hit: f'<abbr title="{html.escape(meaning, quote=True)}">{hit[0]}</abbr>', text, count=1)
    return text


def said(data, key, tool):
    """🗣️ A map of names to what is said (``words:``, ``abbr:``, 📍 ``tokyo:``) in an app's TOON, each a text with something in it."""
    rows = data.get(key)
    if not isinstance(rows, dict) or not rows or not all(isinstance(text, str) and text for text in rows.values()):
        raise ValueError(f"🧰 app: {tool} carries {key}: a line of name: text for each")
    return rows


def _said_flat(rows, key, tool, prefix=""):
    """🗂️ ``words:`` / ``en:`` as one flat map: a group (a mapping) puts its name and ``_`` before each name below it, at any
    depth; ``_`` inside a group is the group's own word; a group named ``_<topic>`` is a heading that adds nothing to a name."""
    refuse = ValueError(f"🧰 app: {tool} carries {key}: a line of name: text for each, or a group of them (a heading is _<topic>:, a group's own word is _:)")
    if not isinstance(rows, dict) or not rows:
        raise refuse
    flat = {}
    for name, value in rows.items():
        heading = isinstance(name, str) and name.startswith("_")
        if not isinstance(name, str) or not name or (heading and (name == "_") != isinstance(value, str)) or (name == "_" and not prefix):
            raise refuse
        full = prefix[:-1] if name == "_" else prefix if heading else prefix + name
        if not isinstance(value, str):
            found = _said_flat(value, key, tool, full + "_" if full and not heading else prefix)
        elif not value:
            raise refuse
        else:
            found = {full: value}
        if flat.keys() & found.keys():
            raise ValueError(f"🧰 app: {tool} names {', '.join(sorted(flat.keys() & found.keys()))} twice in {key}:")
        flat |= found
    return flat


def app_words(text, tool):
    """🧰 What an app says, from its manuscript: the ``# `` title, and its fence's ``words:`` (``name: text``) with, when there,
    ``en:`` (the same names in English, handed on as ``<name>_en``) and ``abbr:`` (a term the page marks up with what it stands
    for); its other keys are the app's (``app_data``). A word left out raises where it is used, except ``noscript``, said here for every app.

    🗂️ ``words:`` and ``en:`` may be grouped, and the page still asks for the same flat names: ``song:`` holding ``key: キー`` is
    ``song_key`` (names joined with ``_``, at any depth); ``_: text`` inside a group is the group's own word (``song_pad:`` with
    ``_: 仮想パッド`` is ``song_pad``); a group named ``_<topic>:`` only sorts the lines under a heading and adds nothing to their
    names (``_lyrics:`` holding ``song_lyrics: 歌詞メモ`` is ``song_lyrics``). A name said twice, an empty group, and a ``_`` with
    no group to speak for are refused."""
    title = re.match(r"# (.+)\n", text)
    data = app_data(text, tool)
    if not title:
        raise ValueError(f"🧰 a # title above the app: {tool} fence")
    words = _said_flat(data.get("words"), "words", tool)
    english = _said_flat(data["en"], "en", tool) if "en" in data else {}
    if set(english) - set(words) or any(name + "_en" in words for name in english):
        raise ValueError(f"🧰 app: {tool} says in en: only what words: names")
    return title[1].strip(), {"noscript": "この工房には JavaScript が必要です。", **words, **{name + "_en": text for name, text in english.items()}}, said(data, "abbr", tool) if "abbr" in data else {}


HELP_HEADING = re.compile(r"^## (❓|💡) ([^\r\n]+)")



def hints_markdown(rows):
    """💡 A ``hints`` fence read in place (📝 the editor, 🖥️ the terminal) rather than toured from the side: one row each."""
    cell = lambda value: str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")
    return "| 💡 | 場所 | ヒント |\n| --- | --- | --- |\n" + "".join(
        f"| {cell(row.get('title', ''))} | `{cell(row.get('target', ''))}` | {cell(row.get('text', ''))} |\n" for row in rows)


START_TAG = re.compile(r"""<([a-zA-Z][\w:-]*)((?:\s+[^\s"'<>/=]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'<>`]+))?)*)\s*/?>""")
ATTRIBUTE = re.compile(r"""[^\s"'<>/=]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'<>`]+))?""")


def _in_japanese(markup, target):
    """🌐 ``lang="ja"`` on a help's opener (the first button element) and on its sheet or tour (the element whose id is ``target``),
    read as tags and attributes, so another attribute order or quote style still gets it, and an element that already says its
    language keeps it. Where the markup is as PySaiyanWeBoo writes it now, ``lang`` goes where the earlier text replacement put it."""
    tags = list(START_TAG.finditer(markup))
    opener = next((tag for tag in tags if tag[1].lower() == "button"), None)
    edits = []
    for tag in tags:
        attributes = list(ATTRIBUTE.finditer(tag[2]))
        named = {a[0].partition("=")[0].lower(): a for a in attributes}
        if "lang" in named:
            continue
        if tag is opener:
            anchor = named.get("type")
            at = tag.start(2) + anchor.end() if anchor and anchor[0] == 'type="button"' else tag.end(1)
        elif "id" in named and named["id"][0] in (f'id="{target}"', f"id='{target}'", f"id={target}"):
            anchor = named["id"]
            at = tag.start(2) + anchor.end() if anchor[0] == f'id="{target}"' else tag.end(1)
        else:
            continue
        edits.append(at)
    for at in sorted(edits, reverse=True):
        markup = markup[:at] + ' lang="ja"' + markup[at:]
    return markup


def help_parts(ui, text, key):
    """❓ 💡 A manuscript's own help, for the shared side (PySaiyanWeBoo's chrome shows them while their page shows): a ``## ❓ …``
    section is the page's manual (``sheet_html``, its body rendered like the rest), a ``## 💡 …`` section its hints, one ``toon``
    fence of ``hints[n]{target,title,text}`` (``tour_html``: each ``target`` a selector on the page). Returns the manuscript without
    them and the parts to place; without the chrome their openers stay on the page."""
    from pswlib import components as _psw_components
    import markdown as md

    lines = text.splitlines(keepends=True)
    headings = [heading["line"] - 1 for heading in md.extract_sections(text, line_numbers=True) if heading["level"] <= 2]
    remaining = lines[:headings[0]] if headings else lines
    parts = []
    seen = set()
    for start, end in zip(headings, [*headings[1:], len(lines)]):
        if not (match := HELP_HEADING.match(lines[start])):
            remaining.extend(lines[start:end])
            continue
        mark, title = match.groups()
        if mark in seen:
            raise ValueError("a manuscript holds at most one ❓ and one 💡 section")
        seen.add(mark)
        body = "".join(lines[start + 1:end])
        title = title.strip()
        if mark == "❓":
            if key != EXAMPLES and key in {row["id"] for row in _site_written()[1]}:   # 🗃️ the manual says how it is used, that page how it is written
                body = body.rstrip() + "\n\n" + md.make_link("🗃️ 書き方と操作の例", f"#{EXAMPLES}-{key}") + "\n"
            from pswlib import render_market as market
            fragment = market.scroll_markdown_tables(render_fragment(body, build_time={}).strip())
            # Standalone mock sheets may be hosted inside Ironmate's strict-CSP frame.
            # Move only an exact, provider-owned stylesheet into the host part;
            # PSWB add_part registers its hash without allowing inline styles.
            import ascii_artist as aa
            mock_css = aa.figure_css("ui-mock")
            embedded = f"<style>{mock_css}</style>"
            styles = [tag for tag in _heading_tags(fragment) if tag[2].lower() == "style" and not tag[1]]
            shared = [tag for tag in styles if fragment.startswith(embedded, tag.start())]
            shared_mock_css = mock_css if shared else ""
            for tag in reversed(shared):   # 🎨 only the provider's own <style> elements leave, never the same text shown as an example
                fragment = fragment[:tag.start()] + fragment[tag.start() + len(embedded):]
            sheet = _psw_components.component_parts("sheet", fragment, id=f"{key}-manual", title=f"❓ {title}", open_label=f"❓ {title}", close_label="閉じる", chrome_help=True)
            # 🎨 the manual is a rendered fragment like the page around it: its alerts, footnotes, badges and captioned figures bring their styles (#867)
            sheet["css"] += market.fragment_css(fragment, ascii_artist=aa) + notation_css(fragment, md) + studio_css(fragment) + shared_mock_css
            parts.append(sheet)
        else:
            fence = re.fullmatch(r"\s*```toon\n(.*?)\n```\s*", body, re.S)
            steps = _toon().parse_toon(fence[1]).get("hints") if fence else None
            if not isinstance(steps, list) or not steps:
                raise ValueError(f"💡 {title}: one toon fence of hints[n]{{target,title,text}}")
            parts.append(_psw_components.component_parts("tour", [dict(row) for row in steps], id=f"{key}-hint", open=False, open_label=f"💡 {title}", chrome_help=True))
        # 🌐 A Japanese help says so on its opener and its sheet or tour, so it keeps its language on a page of another (the top is lang="en").
        if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", lines[start] + body):
            target = f'{key}-manual' if mark == "❓" else f'{key}-hint'
            parts[-1]["html"] = _in_japanese(parts[-1]["html"], target)
    return "".join(remaining), parts


# 📶 A manuscript's levels, from its least to all of it and more (``gradation``): each one is a manuscript a page is built from.
GRADATION = ("bare", "prose", "manual", "as-written", "everything")


def gradation(text, level):
    """📶 A manuscript cut to one level of its gradation: ``bare`` is its ``# `` title and its ``app:`` fence (with what that
    fence carries), ``prose`` all but its ❓ and 💡 sections, ``manual`` adds its ❓, ``as-written`` is the whole, ``everything``
    the whole and then 📗 the handbook (its prose, its title one level down, no ❓ or 💡; the handbook itself
    stays whole) and every notation of 🗃️'s catalogue. So a
    page can be tried from the least it is built from to more than it holds, each level still a manuscript (headings in fences
    stay code)."""
    import markdown as md

    if level == "everything":
        guide = read(SOURCE)
        return text if text == guide else text.rstrip("\n") + "\n\n#" + gradation(guide, "prose") + "\n" + catalogue()
    keep = {"bare": None, "prose": set(), "manual": {"❓"}, "as-written": {"❓", "💡"}}[level]
    if keep is None:
        title = re.match(r"# [^\n]*\n", text)
        return (title[0] if title else "") + "".join("\n" + fence[0] for fence in _app_fences(text))
    lines = text.splitlines(keepends=True)
    headings = [heading["line"] - 1 for heading in md.extract_sections(text, line_numbers=True) if heading["level"] <= 2]
    kept = lines[:headings[0]] if headings else lines
    for start, end in zip(headings, [*headings[1:], len(lines)]):
        mark = HELP_HEADING.match(lines[start])
        if not mark or mark[1] in keep:
            kept.extend(lines[start:end])
    return "".join(kept)


def _sections(text):
    """✂️ A manuscript's ``## `` sections, each with its heading, cut where no longer fence only shows a heading."""
    cuts = [match.start() for match in re.finditer(r"^## ", _outside_examples(text), re.M)]
    return [text[begin:end] for begin, end in zip(cuts, [*cuts[1:], len(text)])]


def estimate_sections(text):
    """🪄 The sections that hold an ``estimate:`` fence: 推定・推移工房's topics (``scripts/pocket_lab.py`` reads and draws them)."""
    return [section for section in _sections(text) if _toon_fences(section, "estimate")]


def picked_out(text, tool):
    """The manuscript below a tool without the ``## `` sections that the 📚 pull-down at the top of its page opens:
    🪄 the topics, 🎬 the examples."""
    if tool == EXAMPLES:   # 🗃️ its sections are the page
        out = {section for _, section in example_sections(text).values()}
    elif tool == "simulation":
        out = set(estimate_sections(text))
    else:
        out = {section for section in _sections(text) if tool == "motion" and section.startswith("## 📝 原稿の例")}
    for section in out:
        text = text.replace(section, "", 1)
    return text


# 🏷️ Elements whose text is shown as written (or not shown): an ``<h1>`` there is an example or a comment, not a heading.
LITERAL_TAGS = frozenset({"pre", "code", "script", "style", "textarea", "title"})
TAG = re.compile(r"<(/?)([a-zA-Z][\w:-]*)(?:\s[^<>]*?)?/?>")


def _heading_tags(markup):
    """The start and end tags of ``markup`` outside comments and outside elements that show their text as written, in order."""
    literal, at = [], 0
    while (opening := markup.find("<", at)) >= 0:
        if markup.startswith("<!--", opening):
            close = markup.find("-->", opening + 4)
            at = len(markup) if close < 0 else close + 3
            continue
        tag = TAG.match(markup, opening)
        if not tag:
            at = opening + 1
            continue
        closing, name = tag[1] == "/", tag[2].lower()
        if name in LITERAL_TAGS:
            if closing:
                if name in literal:
                    del literal[len(literal) - 1 - literal[::-1].index(name):]
            elif not tag[0].endswith("/>"):
                if not literal:
                    yield tag   # the literal element's own start tag (a <style> to move, say)
                literal.append(name)
        elif not literal:
            yield tag
        at = tag.end()


def _without_note_title(markup):
    """A note's own title is an h1. The workshop view already has its title, so the opened note uses h2. Only the heading
    elements change: an ``<h1>`` written in a code example, a comment or another element's text stays as it is."""
    out, at = [], 0
    for tag in _heading_tags(markup):
        if tag[2].lower() == "h1":
            name = "H2" if tag[2] == "H1" else "h2"
            out += [markup[at:tag.start()], "<" + tag[1] + name + tag[0][len(tag[1]) + 3:]]
            at = tag.end()
    return "".join(out) + markup[at:]


def library_picker(ui, options, *, id, selected=None, library=None):
    """📚 A subpage's samples, picked at its top: PySaiyanWeBoo's labeled native pull-down (``ui.select``) under one label,
    the same in 📝 Better than Word, 📄 PDF工房, 🪄 推定・推移工房 and ⚛️ 分子ビューア (``LIBRARY_PICKER_CSS``).
    Choices that are elements of the page (``data-library-of`` its id, ``data-library-case`` the value) are switched by
    ``LIBRARY_PICKER_JS``, one shown at a time; a page that opens a choice its own way listens to the pull-down's change.
    ``library`` is the app fence's ``library[n]{case,note}`` (``library_marked``): its first row is the one opened."""
    from pswlib import forms as psw_forms
    picker = '<p class="library-picker">' + psw_forms.select(tuple(options), id=id, label="📚 ライブラリから選択", selected=selected) + "</p>"
    return library_marked(picker, library, id=id) if library is not None else picker


def library_marked(markup, library, *, id):
    """🔰 An app fence's ``library[n]{case,note}`` on the ``<select id>`` in ``markup``, as HTML's own option attributes: the
    first row's case is the default (``selected``, what the page opens) and each note is its option's ``title`` (the 📚 list
    shows it under the name). A note for a sample the page does not have waits unused, and a page whose samples the rows
    do not name keeps its own default (tests/test_site.py checks every studio's samples are noted)."""
    if not isinstance(library, list) or not library or not all(isinstance(row, dict) and {"case", "note"} <= set(row) for row in library):
        raise ValueError(f"📚 {id}: library[n]{{case,note}} rows, the first one opened")
    notes = {str(row["case"]): str(row["note"]).strip() for row in library}
    found = re.search(rf'<select\b[^>]*\bid="{re.escape(id)}"[^>]*>(.*?)</select>', markup, re.S)
    if not found or len(notes) != len(library) or not all(notes.values()):
        raise ValueError(f"📚 {id}: one select and one note per case")
    values = [html.unescape(value) for value in re.findall(r'<option value="([^"]*)"', found[1])]
    default = str(library[0]["case"])
    if default not in values:
        return markup

    def option(match):
        value = html.unescape(match[1])
        note = f' title="{html.escape(notes[value], quote=True)}"' if value in notes else ""
        return f'<option value="{match[1]}"{" selected" if value == default else ""}{note}>'

    options = re.sub(r'<option value="([^"]*)"(?: selected)?(?: title="[^"]*")?>', option, found[1])
    return markup[:found.start(1)] + options + markup[found.end(1):]


LIBRARY_PICKER_CSS = (".library-picker select{max-width:100%}"   # 📄 PDF工房's look: the label and the pull-down side by side
                      "[data-library-of][hidden]{display:none}")


def fold_tabs_css():
    """🗂️ ``<div class="fold-tabs">`` of native ``<details>``: their summaries stand side by side as buttons and what is opened stands
    under all of them, instead of a tall column of bars. A shared ``<details name>`` opens one at a time; one without a name stays
    open beside the others. A browser without ``::details-content`` keeps the column."""
    return ("@supports selector(::details-content){"
            ".fold-tabs{display:flex;flex-wrap:wrap;gap:8px;align-items:stretch;margin-block:16px 0}"
            ".fold-tabs>details{display:contents}"
            ".fold-tabs>details>summary{display:flex;align-items:center;gap:.25em;box-sizing:border-box;min-block-size:48px;padding:8px 16px;"
            "border:1px solid var(--ui-border);border-radius:var(--ui-radius);color:var(--ui-muted);cursor:pointer;list-style:none;scroll-margin-block:64px}"
            ".fold-tabs>details>summary::-webkit-details-marker{display:none}"
            ".fold-tabs>details[open]>summary{color:var(--ui-fg);background:var(--ui-panel);border-color:var(--ui-accent);box-shadow:inset 0 -4px var(--ui-accent)}"
            ".fold-tabs::after{content:'';order:1;flex:0 0 100%;margin-block-start:-8px}"
            ".fold-tabs>details::details-content{order:2;flex:1 1 min(100%,384px);min-inline-size:0;box-sizing:border-box;padding:0 16px;"
            "border:1px solid var(--ui-border);border-radius:var(--ui-radius);background:var(--ui-panel)}"
            ".fold-tabs>details:not([open])::details-content{display:none}}")


# 📐 a figure drawn while hidden (Plotly's responsive ones) takes its width again on the resize the switch sends
LIBRARY_PICKER_JS = (   # 🔗 an address inside an entry (another workshop's link to it) picks that entry, once for each address
    "(()=>{for(const pick of document.querySelectorAll('.library-picker select')){if(pick.dataset.libraryBound)continue;"
    "pick.dataset.libraryBound='1';const all='[data-library-of=\"'+pick.id+'\"]',view=pick.closest('[data-ui-view]');"
    "let at='',previous=pick.value,following=false;"
    # Only real, registered card IDs of the current view are shareable; never derive URLs from input values or invent aliases.
    "const anchor=(entries,value)=>entries.find(el=>el.dataset.libraryCase===value&&/^[a-z][a-z0-9_-]*$/i.test(el.id)"
    "&&el.closest('[data-ui-view]')===view&&document.getElementById(el.id)===el&&(view?.dataset.routes||'').split(' ').includes(el.id))?.id;"
    "pick.addEventListener('change',()=>{const entries=[...document.querySelectorAll(all)];"
    "entries.forEach(el=>{el.hidden=el.dataset.libraryCase!==pick.value});"
    # An actual selection replaces that history slot; initial/route-follow, other headings and unknown fragments stay put.
    "if(!following&&previous!==pick.value&&view&&globalThis.uiViews?.current===view.id){"
    "const raw=location.hash.slice(1),before=anchor(entries,previous),next=anchor(entries,pick.value);"
    "if((raw===view.id||raw===before)&&(next||before)){const id=next||view.id;"
    "if(id!==raw){try{history.replaceState(history.state,'','#'+id);at=location.hash}catch{}}}}"
    "previous=pick.value;dispatchEvent(new Event('resize'))});"
    "const follow=()=>{if(at===location.hash||!pick.isConnected)return;at=location.hash;let entry;"
    "try{entry=document.getElementById(decodeURIComponent(at.slice(1)))?.closest(all)}catch{}if(!entry)return;"
    "if(entry.hidden){following=true;try{pick.value=entry.dataset.libraryCase;pick.dispatchEvent(new Event('change',{bubbles:true}))}finally{following=false}}entry.scrollIntoView()};"
    "document.addEventListener('ui-chrome-view',follow);follow()}})()"
)


@functools.cache
def estimate_transition_scroll_projections():
    """One Aoi verified Markdown+TOON projection per existing note; no host recalculation."""
    sections = site_split((ROOT / "vendor/estimate-transition-scrolls.md").read_text(encoding="utf-8"))
    projected = {}
    for section in sections[1:]:
        title, _, fragment = section.partition("\n")
        key = title.removeprefix("# ")
        if key in projected:
            raise ValueError("duplicate estimate-transition projection")
        # 🏷️ the pinned record's own words for its reader: the page says what is drawn, not who checked it
        for theirs, ours in (("## 検算済みの観測図と対応する値", "## 図と対応する値"),
                             ("SSISによる各温度・速度定数、FFSSによる反応量", "各温度・速度定数と反応量")):
            fragment = fragment.replace(theirs, ours)
        projected[key] = fragment.strip() + "\n"
    if set(projected) != {"thin-lens-imaging", "bernoulli-streamline", "arrhenius-ramp"}:
        raise ValueError("estimate-transition projection has unknown or missing cases")
    return projected


def simulation_cases(source=None, *, text=None):
    """🪄 What 推定・推移工房's library opens besides its topics: each science and exam note, as ``(key, title, manuscript)``."""
    text = read(source or f"{SITE}#simulation") if text is None else text
    verified = estimate_transition_scroll_projections()
    def note(path):
        text = read(path)
        key = page_key(path)
        if key not in verified:
            return text
        body, marker, pager = text.rpartition("\n```toon\nblocks[1]:")
        if not marker or "type: pager" not in pager:
            raise ValueError(f"{path}: expected its existing next/previous links")
        return body.rstrip() + "\n\n" + verified[key] + marker + pager

    return [(page_key(path), label, note(path)) for path, label in simulation_entries()]


ESTIMATE_TRANSITION_CSS = (
    '#simulation [data-estimate-transition] [data-ui-scroll="row"] > figure.dragowing-figure{width:max-content;max-width:none;overflow:visible;flex:0 0 auto;margin:0}'
)


def estimate_transition_html(source, ui):
    from pswlib import parts as psw_parts, render_market as market
    # This authored row has one shared, native-width scroll region, not a size control per figure.
    fragment = market.scroll_markdown_tables(render_fragment(source, build_time={}, ffss_all_axes=True,
                                                            figure_display="native"))
    figures = re.compile(r'(?:' + _NATIVE_DRAW_FIGURE_START + r'.*?</figure>\s*)+', re.S)
    fragment, chart_regions = figures.subn(
        lambda match: psw_parts.scroll_html(match[0], label="図（横送り）", kind="row"), fragment)
    if chart_regions != 1 or fragment.count('data-ui-scroll="table"') != 1:
        raise ValueError("expected a single observed figure row and data table")
    return '<section data-estimate-transition>' + fragment + '</section>'


def simulation_library_html(source=None):
    """🪄 Each library entry, rendered as written and hidden until the pull-down at the top of the page picks it
    (``library_picker`` in the app's panel, ``scripts/pocket_lab.py``)."""
    import pysaiyanweboo as ui
    from pswlib import parts as psw_parts

    articles = []
    projections = estimate_transition_scroll_projections()
    for key, _, body in simulation_cases(source):
        if key in projections:
            before, found, after = body.partition(projections[key])
            if not found:
                raise ValueError(f"{key}: verified projection is missing")
            drawn = (figure_strips(render_fragment(before, build_time={}, ffss_all_axes=True))
                     + estimate_transition_html(found, ui)
                     + figure_strips(render_fragment(after, build_time={}, ffss_all_axes=True)))
        else:
            drawn = figure_strips(render_fragment(body, build_time={}, ffss_all_axes=True))
        # 🧮 a calculation's table (the one with 式) runs sideways on a phone: its formulas and δ stay on one line
        drawn = re.sub(r"<table>\s*<thead>\s*<tr>(?:\s*<th>[^<]*</th>)*?\s*<th>式</th>.*?</table>",
                       lambda match: psw_parts.scroll_html(match[0], label="🧮 計算（横送り）", kind="table"), _without_note_title(drawn), flags=re.S)
        articles.append(f'<article data-library-of="simulation-case" data-library-case="{html.escape(key, quote=True)}" hidden>{drawn}</article>')
    return '<section data-simulation-library>' + "".join(articles) + "</section>"


# Explicit terms, not inferred relations: the same candidate/criteria idea as the judgment workshop.
# ONTO ranks only the sentences that actually contain an eligible term.
_INTRO_TOPICS = (
    ("できること", ("変える", "作る", "計算", "比較", "描く", "測る", "見比べ", "確認でき")),
    ("使い方", ("書き換え", "貼れ", "写して", "入力", "選ぶ", "押す", "クリック")),
    ("反映・保存", ("すぐ反映", "保存されません", "保存", "端末", "反映", "既定", "注意", "保持")),
)


def app_intro_topics(source, fragment, tool):
    """A reversible, source-extractive view of a long, single Japanese introduction.

    Render each exact source sentence with the canonical Markdown engine, and refuse the
    compact view unless its constituent HTML rejoins to the original paragraph byte-for-byte.
    Complex manuscripts, short introductions and unmatched topics remain untouched.
    """
    import markdown as md

    source = source.strip()
    if len(source) < 110 or "\n" in source or not re.search(r"[ぁ-ゖァ-ヺ]", source):
        return fragment
    match = re.fullmatch(r"<p>(.*?)</p>", fragment, re.S)
    if match is None or re.search(r"\[|<|>|\$|\*|_", source):
        return fragment
    sentences = [sentence for sentence in re.split(r"(?<=[。！？])", source) if sentence]
    if not 4 <= len(sentences) <= 12:
        return fragment
    rendered = [re.fullmatch(r"<p>(.*?)</p>", md.markdown_to_html(sentence, **notation_options()).strip(), re.S)
                for sentence in sentences]
    if any(part is None for part in rendered) or "".join(part[1] for part in rendered) != match[1]:
        return fragment
    graphs = _onto_graphs()
    texts = {str(i): sentence for i, sentence in enumerate(sentences)}
    index = graphs.vector_index(texts)
    selected = {}
    for label, terms in _INTRO_TOPICS:
        matched = [key for key, sentence in texts.items()
                   if key not in selected and len(sentence) <= 65 and any(term in sentence for term in terms)]
        if not matched:
            continue
        hits = graphs.hybrid_search(index, " ".join(terms), keyword_ids=matched, eligible_ids=matched, k=len(matched))
        # The order is a declared user-facing criterion, not an inferred relation.
        # ONTO's lexical score breaks ties between the explicitly matched sentences.
        key = min(hits, key=lambda hit: (next(i for i, term in enumerate(terms) if term in texts[hit["id"]]),
                                         -(hit["vector_score"] or 0), len(texts[hit["id"]]), int(hit["id"])))["id"]
        selected[key] = label
    # Do not present a storage/reflect topic while concealing its explicit non-persistence.
    # One exact, short caveat may accompany the topic; a longer or more complex caveat
    # leaves the entire source visible rather than weakening the original statement.
    caveats = [key for key, sentence in texts.items() if key not in selected
               and "反映・保存" in selected.values() and any(term in sentence for term in ("保存されません", "保持されません"))]
    visible_length = sum(len(texts[key]) + len(label) for key, label in selected.items()) + sum(len(texts[key]) for key in caveats)
    if (len(selected) < 2 or len(caveats) > 1 or any(len(texts[key]) > 65 for key in caveats)
            or visible_length > len(source) * .65):
        return fragment
    spans = []
    for i, part in enumerate(rendered):
        topic = f' data-intro-topic="{selected[str(i)]}"' if str(i) in selected else ""
        caveat = ' data-intro-caveat=""' if str(i) in caveats else ""
        spans.append(f'<span class="app-intro-sentence" data-source-sentence="{i + 1}"{topic}{caveat}>{part[1]}</span>')
    target = html.escape(tool + "-intro-source", quote=True)
    return (f'<div class="app-intro-topics"><p lang="ja" id="{target}">' + "".join(spans) + '</p>'
            f'<details><summary lang="ja" aria-label="説明全文の表示を切り替え（読み上げ中は終了後に要点へ戻ります）" aria-controls="{target}">'
            '<span class="app-intro-more" aria-hidden="true">説明全文を表示</span>'
            '<span class="app-intro-less" aria-hidden="true">要点に戻す</span>'
            '<span class="app-intro-wait" aria-hidden="true">読み上げ中・終了後に要点へ戻す</span></summary></details></div>')


def around_app(ui, page, source, tool):
    """🧰 A tool's working app inside its manuscript (docs/site.md 🧰 Tools ``pages``): the prose before its ``app: <id>`` fence
    goes under the app's title (above an app that shows none), the rest below (PySaiyanWeBoo's ``add_part``, which also lists their style in a page's own
    Content-Security-Policy), so its words, tables and figures are edited in Markdown＋TOON and the app stays the app.
    The ``# `` line is the card's title, which the app's screen already shows."""
    from pswlib import page as psw_page
    import ascii_artist as aa
    import markdown as md
    from pswlib import render_market as market

    text, helps = help_parts(ui, read(source), tool)
    body = text.partition("\n")[2]
    fences = _app_fences(body, re.escape(tool))
    if len(fences) != 1:
        raise ValueError(f"🧰 {source} holds one app: {tool} fence")
    parts = (body[:fences[0].start()], body[fences[0].end():])
    notes = catalog_notes()
    for where, part in zip(("top", "bottom"), parts):
        if part.strip() or (where == "top" and "".join(parts).strip()):   # ✏️ a written page keeps its edit link above
            shown = picked_out(part, tool) if where == "bottom" else part
            fragment = figure_strips(render_fragment(gathered_markdown(shown, notes), build_time={}, ffss_all_axes=True).strip())
            picker = tool == "simulation" and where == "bottom"
            if picker:
                fragment = simulation_library_html(source) + fragment
            fragment = market.scroll_markdown_tables(fragment)
            if where == "top":
                fragment = app_intro_topics(shown, fragment, tool)
            section = (f'<section class="manuscript-panel tool-manuscript" data-manuscript="{html.escape(source, quote=True)}" '
                       f'data-at="{where}">{edit_link(source) if where == "top" else ""}'
                       + ('<article data-ui-read-source="">' if where == "top" else '<article>') + fragment + '</article></section>')
            headed = where == "top" and re.search(r"<main\b(?:(?!<script|<article|</main>).)*?</h1>", page, re.S)   # 🏷️ the title, then what the tool is
            if headed:
                page = page[:headed.end()] + section + page[headed.end():]
            page = psw_page.add_part(page, {"html": "" if headed else section,
                                      "css": market.fragment_css(fragment, ascii_artist=aa) + notation_css(fragment, md) + MANUSCRIPT_CSS
                                             + studio_css(fragment) + (ESTIMATE_TRANSITION_CSS if picker else '')
                                             + (INTRO_TOPICS_CSS if 'class="app-intro-topics"' in fragment else '')},
                               at=where, scope=".tool-manuscript")   # 🎨 alerts, footnotes, badges (#620)
    for part in (*helps, made_of(tool)):
        page = psw_page.add_part(page, part, at="bottom")
    return page


def manuscript_panel(ui, source):
    """🧰 A tool whose #panel is only a Markdown＋TOON manuscript (docs/site.md 🧰 Tools ``pages``): its ``# `` line is the
    title, its ``gather:`` fences are filled from the catalogue's notes, and the rest renders like any rich document."""
    from pswlib import page as psw_page
    import ascii_artist as aa
    import markdown as md
    from pswlib import render_market as market

    text, helps = help_parts(ui, read(source), page_key(source))
    title = re.match(r"# (.+)\n", text)
    if not title:
        raise ValueError(f"🧰 {source} opens with its # title")
    notes = catalog_notes()
    fragment = market.scroll_markdown_tables(figure_strips(render_fragment(
        gathered_markdown(text, notes), build_time={}, ffss_all_axes=True)))
    page = psw_page.render_document(title=title[1].strip(), theme="github-like",
                              trusted_html='<main class="ui-page manuscript-panel">' + edit_link(source) + '<article>' + fragment + "</article></main>",
                              css=market.fragment_css(fragment, ascii_artist=aa) + notation_css(fragment, md) + MANUSCRIPT_CSS + studio_css(fragment))
    for part in (*helps, made_of(page_key(source))):
        page = psw_page.add_part(page, part, at="bottom")
    return page


EXAMPLES = "examples"   # 🗃️ the page every tool's examples are gathered on (docs/site.md#examples)
EXAMPLES_CSS = """
#examples-panel .example-rows{list-style:none;margin:0;padding:0;display:grid;gap:8px}
#examples-panel .example-rows>li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 8px;align-items:center;padding:0 0 8px;border-bottom:1px solid var(--ui-border)}
#examples-panel .example-rows>li>:is(p:not(.example-do),small){grid-column:1/-1;margin:0;overflow-wrap:anywhere}
#examples-panel .example-rows code{overflow-wrap:anywhere;white-space:pre-wrap}
#examples-panel .example-rows code span{white-space:nowrap}
#examples-panel .example-do{display:flex;gap:8px;justify-content:end;margin:0}
#examples-panel [data-example]>pre+.example-do{position:sticky;bottom:0;padding:8px 0 0}
#examples-panel [data-example]>pre+.example-do .ui-button{background:var(--ui-panel)}
#examples-panel .example-do .ui-button{min-height:40px;min-width:40px;padding:0 8px;text-decoration:none;display:inline-grid;place-items:center}
#examples-panel :is(h2,h3){text-wrap:balance}
#examples-panel .markdown-cards{margin-block-end:32px}
#examples-panel [hidden]{display:none}
#examples-panel .ui-nav-sections .ui-nav-sections h3{scroll-margin-block-start:64px}
/* 🔎 the finder's rows run in columns to swipe, not down the page; its link stays at the strip's start */
#examples-panel .ui-nav-sections .ui-nav-sections>[data-ui-nav-at="1"]>.ui-filter>.ui-list{display:flex;flex-flow:column wrap;align-content:start;block-size:416px;overflow:auto hidden;overscroll-behavior-x:contain;scrollbar-width:thin}
#examples-panel .ui-nav-sections .ui-nav-sections>[data-ui-nav-at="1"]>.ui-filter>.ui-list>li{inline-size:288px}
#examples-panel .ui-nav-sections .ui-nav-sections>.ui-navbar>ul{inline-size:max-content}
#examples-panel .ui-nav-sections .ui-nav-sections>.ui-navbar li:first-child{position:sticky;inset-inline-start:0;z-index:1;background:var(--ui-panel)}
/* 🖥️ on a wide screen a picture and its source stand side by side; on a phone the source is the next card */
@media(min-width:901px){#examples-panel .markdown-card:not(:only-child){flex-basis:calc(50% - 16px);scroll-snap-align:start}}
"""
# 🗃️ 📋 copies the example; ▶ opens the tool it is for (a plain link to it) and, once that view shows, puts the example where the
# tool takes it: a field, a pull-down or a file input, then presses its button. A draft already written there is asked about first.
EXAMPLES_SCRIPT = r"""import {copyText} from "./vendor/pswb/js/ui.js";
const home = document.getElementById("examples-panel"), {sets, words} = JSON.parse(document.getElementById("examples-config").textContent);
const placed = new WeakMap();   // 🔁 what ▶ itself put in a field: the next example may take its place unasked
let asked;
const put = async ({set, text}, root) => {
  const view = document.getElementById(set.tool), framed = root !== view;
  const active = () => view?.isConnected && !view.hidden;
  const until = async ready => {
    for (let n = 0; n < 400 && active() && !ready(); n++) await new Promise(done => setTimeout(done, 50));
    return active() && !!ready();
  };
  let field;   // 💬 the chat's own field is in the site's side panel, not in its view
  if (!await until(() => (framed || view.dataset.uiViewRan !== undefined) && (field = root.querySelector(set.into) ?? document.querySelector(set.into)))) return;
  for (let box = field.closest("details:not([open])"); box; box = box.parentElement.closest("details:not([open])")) box.open = true;
  await new Promise(done => setTimeout(done, 300));   // 📂 what a closed part starts when it opens listens by then
  if (!active() || !field.isConnected) return;
  const {Event, DataTransfer, File} = field.ownerDocument.defaultView;
  if (field.type === "file") {
    // These importers replace a project, not just a field; the file input itself is always empty.
    if (field.matches("#video-open-plan,#song-open-toon,#song-open") && !confirm(words.replace)) return;
    const held = new DataTransfer();
    held.items.add(new File([text], set.file));
    field.files = held.files;
  } else {
    const isDraftField = field.localName === "textarea" || field.matches('input:is([type="text"],[type="search"],[type="email"],[type="tel"],[type="url"],[type="number"],:not([type]))');
    if (isDraftField && field.value.trim() && field.value !== field.defaultValue && field.value !== placed.get(field) && field.value !== text && !confirm(words.replace)) return;
    field.value = text;
    placed.set(field, field.value);
    field.dispatchEvent(new Event("input", {bubbles: true}));
  }
  field.dispatchEvent(new Event("change", {bubbles: true}));
  (field.hidden || field.type === "file" ? root.querySelector("main") ?? field : field).scrollIntoView({block: "nearest"});
  const button = set.run && root.querySelector(set.run);
  if (!button) return;
  if (await until(() => !button.disabled)) button.click();   // ⏳ a tool that is still drawing its own first picture
};
// 🪶 a tool's or a kind's samples are fetched when it is opened, and the strip shows where it stands; one that failed is asked for again next time
const open = async kind => {
  const far = kind.querySelector(":scope>template[data-src]"), strip = kind.parentElement.querySelector(":scope>.ui-navbar");
  const link = strip?.querySelector(`a[href="#${CSS.escape(kind.querySelector("h2,h3")?.id ?? "")}"]`);
  if (link) strip.scrollLeft += link.getBoundingClientRect().left - strip.getBoundingClientRect().left   // (🔎 stays over the strip's start)
    - Math.max(strip.querySelector("li").offsetWidth, (strip.clientWidth - link.clientWidth) / 2);
  if (!far || kind.getAttribute("aria-busy")) return;
  kind.querySelector(":scope>[role=status]")?.remove();
  const said = Object.assign(document.createElement("p"), {textContent: "⏳ " + words.wait, role: "status"});
  kind.setAttribute("aria-busy", "true"); far.before(said);
  try {
    const got = await fetch(new URL(far.dataset.src, document.baseURI));
    if (!got.ok) throw Error(got.status);
    const page = new DOMParser().parseFromString(await got.text(), "text/html");
    said.remove(); far.replaceWith(...page.head.childNodes, ...page.body.childNodes);
    if (link?.hash === location.hash) kind.querySelector("h2,h3").scrollIntoView({behavior: "instant"});   // 🔗 now that the page is long enough to
  } catch { said.textContent = "⚠️ " + words.failed; }
  kind.removeAttribute("aria-busy");
};
home.addEventListener("toggle", event => { if (event.target.open && event.target.matches(".ui-nav-section")) open(event.target); }, true);
for (const kind of home.querySelectorAll(".ui-nav-section[open]")) open(kind);
// 📖 全部開く shows every tool at once: those still in their own files are fetched then
home.addEventListener("change", event => {
  if (event.target.matches(".ui-nav-every:checked")) for (const kind of event.target.parentElement.querySelectorAll(":scope>.ui-nav-section")) open(kind);
});
home.addEventListener("click", async event => {
  const button = event.target.closest("[data-example-copy],[data-example-open]");
  if (!button) return;
  const code = button.closest("[data-example]").querySelector("code"), language = code.dataset.language ?? "";
  const set = sets[button.closest("[data-example]").dataset.example];
  let text = code.textContent.replace(/\n$/, "");
  if (set?.fence && language) text = "```" + language + "\n" + text + "\n```\n";
  if (button.dataset.exampleOpen !== undefined) {
    if (!event.ctrlKey && !event.metaKey && !event.shiftKey) asked = {set, text};
    return;
  }
  const mark = button.textContent;
  try { await copyText(text); button.textContent = "✅"; } catch { button.textContent = "⚠️"; }
  setTimeout(() => { button.textContent = mark; }, 1600);
});
document.addEventListener("ui-chrome-view", event => {
  if (!asked || !event.detail?.name || event.detail.name === "examples") return;
  const one = asked; asked = undefined;
  if (event.detail.name === one.set.tool) put(one, event.detail.root);

});
"""


def _short_rows(value, most=3):
    """✂️ A TOON value with its lists cut to their first rows and its longer maps to their first names, still a value TOON writes."""
    if isinstance(value, list):
        return [_short_rows(item, most) for item in value[:most]]
    if isinstance(value, dict):
        return {key: _short_rows(item, most) for key, item in list(value.items())[:most * 2]}
    return value


def example_page(tool):
    """📄 How a tool's own page is written: its ``app:`` fence as it stands in docs/site.md with every key it holds, the lists cut
    to their first rows, so there is no second copy to keep. Empty for a page that is a manuscript alone."""
    text = read(f"{SITE}#{tool}")
    if tool not in app_named(text):
        return ""
    data = {key: _short_rows(value) for key, value in app_data(text, tool).items()}
    return f"app: {tool}\n" + (_toon().dump_toon(data).rstrip("\n") + "\n" if data else "")


def example_gathered(where):
    """🗃️ The examples ``where`` already holds, as this page shows them: 📐 ``unit-studio`` (its ``calculation``, each with the calculator's own answer),
    💬 ``chat`` (each command's), 🎬 ``motion`` (its 📚 manuscripts), 🪄 ``simulation`` (its topics) and ``simulation-models`` (every
    simulator a ``model`` can name), 📄 ``pdf-studio`` (one form as it is saved)."""
    import markdown as md

    if where == "simulation-models":
        return toon_fence("examples", {"tool": "simulation", "groups": _module("rich_markdown_lab", ROOT / "scripts/pocket_lab.py").example_models()})
    if where == "stick-lights":
        text = read(f"{SITE}#stick-studio")
        return toon_fence("examples", _module("rich_markdown_stick_lights", ROOT / "scripts/stick_studio.py").light_examples(
            app_data(text, "stick-studio"), app_words(text, "stick-studio")[1]))
    data = app_data(read(f"{SITE}#{where}"), where)
    if where == "unit-studio":
        rows = [{"write": row["expression"] + (f" -> {row['unit']}" if row.get("unit") else ""), "shows": row["shown"] or "❌ " + row["error"],
                 "note": row["label"]} for row in _equation_unitcalc().calculate(data["calculation"])["results"]]
        return toon_fence("examples", {"tool": where, "into": "#unit-studio-expr", "run": "#unit-studio-run",
                                       "groups": [{"title": f"📐 電卓の「見本」にある式 {at // 6 + 1}", "rows": rows[at:at + 6]} for at in range(0, len(rows), 6)]})
    if where == "chat":
        books = {}
        for name, command in _toon_tables(read(f"{SITE}#💬 横断チャットのコマンド"))["commands"].items():
            for index, write in enumerate(command["examples"]):
                books.setdefault(command["book"], []).append({"write": write, "note": "" if index else f"{command['icon']} {command['does']}"})
        return toon_fence("examples", {"tool": where, "into": "#tools-chat-input", "groups": [{"title": book, "rows": rows} for book, rows in books.items()]})
    if where == "simulation":
        return toon_fence("examples", {"tool": where, "into": "#simulation-case", "groups": _module("rich_markdown_lab", ROOT / "scripts/pocket_lab.py").example_topics()})
    if where == "pdf-studio":   # 🗂️ one form as 💾 writes it
        return md.code_block(_toon().dump_toon(next(doc for doc in pdf_form_documents() if doc["id"] == "jusho")), "text")
    if where == "motion":
        shown = next(section for section in _sections(read(f"{SITE}#motion")) if section.startswith("## 📝 原稿の例"))
        return md.samples([f"**{name}**\n\n{fence}" for name, fence in re.findall(r"^### ([^\n]+)\n+(````markdown\n.*?\n````)$", shown, re.S | re.M)], label="原稿の例")
    raise ValueError(f"🗃️ no examples are gathered from {where}")


def example_sections(text):
    """🗃️ The examples page's sections by tool, in the shelf's order: ``{tool id: (card title, section)}``."""
    written = {section.partition("\n")[0][3:].strip(): section for section in _sections(text)}
    return {row["id"]: (row["title"], written[row["title"]]) for row in _site_written()[1] if row["title"] in written}


def catalogue():
    """🗃️ Every part a manuscript can hold, each kind with its samples, and the list of their fields: 📝's own section of the examples
    page (the 📗 handbook says how to write, this shows what can be written). Empty where a level of that page (:func:`gradation`) holds none."""
    return example_sections(read(f"{SITE}#{EXAMPLES}")).get(TOOL, ("", ""))[1]


def kind_sections(section, extra=""):
    """🔎 📝's section as one ``### `` heading at a time under a strip of them, 🔎 the finder first (with ``extra`` below it). A kind is
    named in the strip as the finder names it, so a kind without a row there stops the build, and so does a row that leads nowhere."""
    import markdown as md

    heads = [(match.start(), match[1]) for match in re.finditer(r"^### (.+)$", _outside_examples(section), re.M)]
    if len(heads) < 2:
        return section + extra
    finder = next(block for value in toon_values(section, "blocks") for block in value if block["type"] == "filter")
    found = {row["href"]: {"icon": row["icon"], "label": row["text"], "href": row["href"]} for row in finder["items"]}
    items = []
    for _, title in heads:
        href, sign = "#" + md.slugify(title), re.match(r"([^\w\s`]+) (.+?)(?:（|$)", title)
        items.append({"icon": sign[1], "label": sign[2], "href": href} if sign else found.pop(href, None))
    if found or None in items:
        raise ValueError(f"🔎 the finder and the kinds differ: {sorted(found)}, {[title for (_, title), item in zip(heads, items) if not item]}")
    nav = toon_fence("blocks", [{"type": "nav", "look": "sections", "label": "図・部品の種類", "items": items}])
    return section[:heads[0][0]] + nav + "\n" + section[heads[0][0]:heads[1][0]].rstrip("\n") + extra + "\n\n" + section[heads[1][0]:]


SECTION = re.compile(r'<details class="ui-nav-section" name="([^"]+)" data-ui-nav-at="(\d+)"(?: open)?><summary>.*?</summary>\s*<h[23] id="([^"]+)".*?</h[23]>', re.S)


def kinds_apart(fragment, address=lambda at, _: f"views/{EXAMPLES}-{at}.html"):
    """🪶 The sections of the first strip in ``fragment`` (:func:`kind_sections`' kinds, or 🗃️'s tools) with every one but the
    first left for its own file at ``address(at, heading id)``, fetched when it is opened (``EXAMPLES_SCRIPT``): what is left of
    it is its heading, so a link to it still lands. ``(fragment, {address: markup})``."""
    found = list(SECTION.finditer(fragment))
    files, out, at = {}, [], 0
    for one in found[1:]:
        if one[1] != found[0][1]:
            continue
        depth = 0
        for tag in re.finditer(r"<(/?)details\b", fragment[one.start():]):
            depth += -1 if tag[1] else 1
            if not depth:
                end = one.start() + tag.start()
                break
        else:
            raise ValueError(f"🪶 {one[3]} has no end")
        name = address(one[2], html.unescape(one[3]))
        files[name] = figure_css_once(fragment[one.end():end])
        out += [fragment[at:one.end()], f'<template data-src="{name}"></template>']
        at = end
    return "".join(out) + fragment[at:], files


def example_buttons(fragment, sets, names, *, scope="各工房"):
    """🗃️ 📋 and ▶ beside every example of a drawn page: a code block or a one-line example goes where the last ``examples`` above
    it says (``sets`` collects those), and where it says nowhere it is only copied."""
    at = None
    heading, count = scope, 0

    def buttons(markup):
        nonlocal count
        count += 1
        plain = html.unescape(re.sub(r"<[^>]+>", "", markup))
        first = next((line.strip() for line in plain.splitlines() if line.strip()), "")
        label = html.escape(f"写す：{heading}（{scope} {count}）" + (f" {first[:32]}" if first else ""), quote=True)
        opens = at is not None and sets[at].get("into")
        icon, name = names.get(sets[at]["tool"], "▶ ").split(" ", 1) if opens else ("", "")
        return (f'<p class="example-do"><button type="button" class="ui-button" data-example-copy aria-label="{label}" title="写す">📋</button>'
                + (f'<a class="ui-button" href="#{sets[at]["tool"]}" data-example-open aria-label="{html.escape(name, quote=True)}で開く" '
                   f'title="{html.escape(name, quote=True)}で開く">▶ {html.escape(icon, quote=False)}</a>' if opens else "") + "</p>")

    def fill(match):
        nonlocal at, heading
        if match["heading"] is not None:
            heading = " ".join(html.unescape(re.sub(r"<[^>]+>", "", match["heading"])).split())[:48] or scope
            return match[0]
        if match["set"] is not None:
            sets.append(json.loads(html.unescape(match["set"])))
            at = len(sets) - 1
            return "<div>"
        here = f'data-example="{"" if at is None else at}"'
        if match["row"]:
            return f'<li {here}>{match["row"]}{buttons(match["row"])}'
        return f'<div {here}>{match["block"]}{buttons(match["block"])}</div>'

    return re.sub(r'<h[2-6]\b[^>]*>(?P<heading>.*?)</h[2-6]>|<div data-example-set="(?P<set>[^"]*)">|<li data-example>(?P<row><code translate="no">.*?</code>)'
                  r'|(?P<block><pre><code\b[^>]*>.*?</code></pre>)', fill, fragment, flags=re.S)


def examples_panel(ui):
    """🗃️ 例の工房: every tool's examples on one page, one tool at a time (the nav at its top is made from the sections, each named as
    its tool's card). An example is written once: here, or where the tool or 📗 the handbook already holds it (``gather``)."""
    import ascii_artist as aa
    import markdown as md
    from pswlib import page as psw_page, render_market as market, shared as psw_shared

    source = f"{SITE}#{EXAMPLES}"
    text = help_parts(ui, read(source), EXAMPLES)[0]
    title, words, _ = app_words(text, EXAMPLES)
    sections = example_sections(text)
    if not sections:
        # The synthetic bare manuscript level intentionally retains only the app fence and title.
        # A non-bare manuscript without its examples still fails instead of publishing a blank catalogue.
        if text.strip() != gradation(text, "bare").strip():
            raise ValueError(f"🗃️ {source} holds a ## section for each tool, named as its card")
        return psw_page.render_document(title=title, theme="github-like",
                                        trusted_html=f'<main class="ui-page" id="examples-panel"><h1>{html.escape(title, quote=False)}</h1></main>')
    names = {tool: name for tool, (name, _) in sections.items()}
    nav = {"type": "nav", "look": "sticky sections", "label": words["tools"],
           "items": [{"icon": icon, "label": re.sub(r"^バーチャル・?|工房$", "", name), "href": "#" + md.slugify(f"{icon} {name}")}
                     for icon, name in (name.split(" ", 1) for name in names.values())]}
    parts, kinds = [toon_fence("blocks", [nav])], "kinds-of-" + TOOL
    for tool, (_, section) in sections.items():
        page = example_page(tool)
        extra = (f"\n\n```toon\nexamples:\n  tool: {tool}\n```\n\n:::details {words['page']}\n{words['page_note']}\n\n```toon-page\n{page}```\n:::" if page else "")
        if tool == TOOL:   # 📝 its kinds have a strip of their own, so they are drawn as a document and put in below
            heading, section = section.partition("\n")[::2]
            whole, section = kind_sections(section, extra), heading + "\n\n" + kinds
        else:
            section = section.rstrip("\n") + extra
        parts.append(section)
    notes = catalog_notes()
    draw = lambda text: figure_strips(render_fragment(gathered_markdown(text, notes), build_time={}, heading_ids=True))
    fragment = draw("\n\n".join(parts))
    # 🔑 a section's address is its tool's (#examples-maps); the headings inside one keep none, but 📝's kinds (below)
    ids = {md.slugify(name): f"{EXAMPLES}-{tool}" for tool, name in names.items()}
    fragment = re.sub(r'<(h[1-6]) id="([^"]*)"', lambda m: f'<{m[1]} id="{ids[m[2]]}"' if m[2] in ids else f"<{m[1]}", fragment)
    sets, files, looks = [], {}, fragment
    if TOOL in sections:
        drawn = draw(whole)
        looks += drawn
        own = set(re.findall(r'<h[1-6] id="([^"]+)"', drawn))   # a kind's address: the id its manuscript links to, behind this page's name
        drawn = re.sub(r'(<h[1-6] id="|<a [^>]*?href="#)([^"]+)"', lambda m: f'{m[1]}{EXAMPLES}-{m[2]}"' if html.unescape(m[2]) in own else m[0], drawn)
        # one kind at a time, never the whole column: no 📖 全部開く (its box stays, unchecked, for the rule that stills a closed section's figures)
        drawn = re.sub(r'(<input type="checkbox" class="ui-nav-every")([^>]*>)<label.*?</label>', r"\1 hidden\2", drawn, count=1)
        drawn, files = kinds_apart(example_buttons(drawn.replace("language-toon-page", "language-toon"), sets, names, scope="文書見本"))
    fragment = re.sub(r'href="#([^"]*)"', lambda m: f'href="#{ids[html.unescape(m[1])]}"' if html.unescape(m[1]) in ids else m[0], fragment)
    fragment = example_buttons(fragment.replace("language-toon-page", "language-toon"), sets, names)
    if TOOL in sections:
        fragment = fragment.replace(f"<p>{kinds}</p>", drawn, 1)
    # 🪶 one tool at a time: every tool's section but the first is fetched when it is opened, so the page starts small (#1061)
    fragment, tools = kinds_apart(fragment, lambda _, heading: f"views/{heading}.html")
    files |= tools
    config = psw_shared.script_json({"sets": sets, "words": {name: words[name] for name in ("replace", "wait", "failed")}})
    body = (f'<main class="ui-page manuscript-panel" id="examples-panel"><h1>{html.escape(title, quote=False)}</h1>{fragment}</main>'
            f'<script type="application/json" id="examples-config">{config}</script>')
    return {f"tools/#{EXAMPLES}": psw_page.render_document(
        title=title, theme="github-like", trusted_html=body + psw_shared.module_script(EXAMPLES_SCRIPT),
        css=market.fragment_css(looks, ascii_artist=aa) + notation_css(looks, md) + MANUSCRIPT_CSS + studio_css(looks) + EXAMPLES_CSS),
            **{f"tools/{address}": markup for address, markup in files.items()}}


def made_of(tool):
    """📦 The closed list at the end of every tool's page: the repositories in its ``from``, each with what it does here
    (``made_of``, beside ``tools`` in docs/site.md). The page's own words name none of them."""
    import markdown as md

    front, tools = _site_written()
    roles = {row["name"]: row["role"] for row in _toon_tables(front)["made_of"]}
    names = next(row["from"] for row in tools if row["id"] == tool).split()
    return {"html": '<section class="tool-manuscript" data-made-of>' + md.markdown_to_html(
        '<details markdown="1">\n<summary>📦 使っている部品</summary>\n\n'
        + md.bullet_list(md.make_link(name, f"https://github.com/myon-bioinformatics/{name}") + "：" + roles[name] for name in names)
        + "\n</details>\n", raw_html=True) + "</section>"}
