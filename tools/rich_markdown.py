"""The rich Markdown tool: publish one document through the existing renderer owners."""
from __future__ import annotations

import html
import importlib.util
import json
import sys
from functools import cache
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/rich-markdown.md"
DOWNLOAD = "tools/rich-markdown/source.md"

# The host keeps static figures at their native size inside their own scroll
# region. DRAgoWing still owns SVG layout, labels, margins and validation.
CSS = """
#rich-markdown-panel{min-width:0;max-width:72rem;margin:auto;padding:16px}
#rich-markdown-panel *{box-sizing:border-box}
#rich-markdown-document{overflow-wrap:anywhere}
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
#rich-markdown-panel button,#rich-markdown-panel summary,#rich-markdown-download{min-height:44px}
#rich-markdown-panel summary{cursor:pointer;padding:12px 0}
#rich-markdown-panel pre{overflow:auto;max-width:100%;padding:16px}
#rich-markdown-status{min-height:1.5em}
"""

SCRIPT = """
import { copyText } from './vendor/pswb/js/ui.js';
const button = document.getElementById('rich-markdown-copy');
button.addEventListener('click', async () => {
  const status = document.getElementById('rich-markdown-status');
  try {
    await copyText(document.getElementById('rich-markdown-source').textContent);
    status.textContent = 'コピーしました。';
  } catch {
    status.textContent = 'コピーできませんでした。原稿を保存するか、原文から選択してください。';
  }
});
"""


def summoned():
    """🎨🧮 Fences this build can also draw: code colored by Shiki and TeX written as MathML by Temml.

    Both run at build time through MAKIMONO (Python → Node), so the page gets no highlighter and no math JavaScript.
    They need MAKIMONO's checkout (.test-deps/makimono) and the two modules its builder puts in <checkout>/modules
    (``pipelines/pages-browser-modules.toml``; Pages builds them). Without them, these fences stay code blocks.
    """
    lab = ROOT / ".test-deps/makimono"
    shiki, temml, receipt = (lab / "modules" / name for name in ("shiki.mjs", "temml.mjs", "shiki.build.json"))
    package = lab / "makimonolib"
    if not all(path.is_file() for path in (shiki, temml, receipt, package / "esm.py")):
        return {}
    @cache
    def node():
        if "makimonolib" not in sys.modules:                # the checkout's package, by path: nothing is installed
            spec = importlib.util.spec_from_file_location("makimonolib", package / "__init__.py",
                                                          submodule_search_locations=[str(package)])
            sys.modules["makimonolib"] = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(sys.modules["makimonolib"])
        return importlib.import_module("makimonolib.esm").call_node

    @cache
    def math_bridge():
        spec = importlib.util.spec_from_file_location("rich_markdown_entry", ROOT / "vendor/browser_entry.py")
        entry = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(entry)
        bridge = temml.with_name("temml-bridge.mjs")
        bridge.write_text(entry.entry_module({"./temml.mjs": {"default": "temml"}}, (
            "export const mathml = tex => temml.renderToString(tex, {displayMode: true, throwOnError: true});")),
            encoding="utf-8")
        return bridge

    def tex(body):                                          # the same scrolling block PSWB gives its own mathml fence
        return ('<div class="ui-math-scroll" tabindex="0" role="group" aria-label="数式" '
                'style="min-width:0;max-width:100%;overflow-x:auto"><div style="min-width:max-content">'
                + node()(math_bridge(), "mathml", [body.strip()]) + "</div></div>")

    def code(language):
        return lambda body: node()(shiki, "codeToHtml", [body.rstrip("\n"), {"lang": language}])

    languages = json.loads(receipt.read_text(encoding="utf-8"))["languages"]
    return {"latex": tex, **{language: code(language) for language in languages}}


def render_fragment(source: str, *, build_time: dict | None = None) -> str:
    """Render one rich Markdown document through markdown.py, render_market, ascii_artist and DRAgoWing."""
    import ascii_artist as aa
    import markdown as md
    from pswlib import render_market as market

    @cache
    def drawing():
        spec = importlib.util.spec_from_file_location("rich_markdown_dragowing", ROOT / "vendor/dragowing/dragowing.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    extras = summoned() if build_time is None else build_time
    provider = SimpleNamespace(figure_fence_html=lambda body: drawing().figure_fence_html(body))
    renderers = market.fence_renderers(ascii_artist=aa, dragowing=provider) | extras
    return md.markdown_to_html(source, raw_html=True, fence_renderers=renderers)


def fragment_css(fragment: str, ui) -> str:
    """CSS needed by rendered rich Markdown fragments (PSWB components, ascii_artist flows, DRAgoWing figures)."""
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
    """A #view and its exact Markdown source, without another page or runtime."""
    import markdown as md

    source = (ROOT / SOURCE).read_text(encoding="utf-8")
    build_time = summoned()
    fragment = render_fragment(source, build_time=build_time)
    providers = md.markdown_to_html(
        '<details markdown="1">\n<summary>この文書を描く部品</summary>\n\n'
        + md.bullet_list(
            md.make_link(name, f"https://github.com/myon-bioinformatics/{name}") + "：" + responsibility
            for name, responsibility in (
                ("markdown", "本文・表・見出し・補足の構成"),
                ("ascii_artist", "状態の一覧"),
                ("DRAgoWing", "関係図・余白・ラベル"),
                *((("MAKIMONO", "コードの色付け（Shiki）と TeX の数式（Temml）をビルド時に呼ぶ"),) if build_time else ()),
                ("PySaiyanWeBoo", "生成済み HTML の組み込み・画面の操作"),
            )
        ) + '\n</details>\n',
        raw_html=True,
    )
    body = (
        '<main id="rich-markdown-panel">'
        '<div class="rich-markdown-actions">'
        + ui.button("原稿をコピー", id="rich-markdown-copy")
        + '<a id="rich-markdown-download" href="./rich-markdown/source.md" download="rich-markdown.md">原稿を保存</a>'
        '</div><p id="rich-markdown-status" role="status" aria-live="polite"></p>'
        '<article id="rich-markdown-document">' + fragment + '</article>'
        '<details><summary>Markdown 原稿を見る</summary><pre><code id="rich-markdown-source">'
        + html.escape(source) + '</code></pre></details>'
        + providers + '</main>'
    )
    page = ui.render_document(title="📝 リッチMarkdown", theme="github-like", trusted_html=body,
                              css=fragment_css(fragment, ui) + CSS)
    page = ui.add_part(page, {"js": SCRIPT})
    return {"tools/#rich-markdown": page, DOWNLOAD: source}
