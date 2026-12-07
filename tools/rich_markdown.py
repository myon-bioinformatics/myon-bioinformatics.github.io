"""The rich Markdown tool: publish one document through the existing renderer owners."""
from __future__ import annotations

import html
import importlib.util
from pathlib import Path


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
#rich-markdown-document .dragowing-figure{max-width:100%;margin:16px 0;overflow-x:auto;border:1px solid var(--ui-border);border-radius:8px}
#rich-markdown-document .dragowing-figure img{display:block;max-width:none!important}
#rich-markdown-document math{max-width:100%;overflow-x:auto}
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


def panel(ui):
    """A #view and its exact Markdown source, without another page or runtime."""
    import ascii_artist as aa
    import markdown as md
    from pswlib import render_market as market

    path = ROOT / "vendor/dragowing/dragowing.py"
    spec = importlib.util.spec_from_file_location("rich_markdown_dragowing", path)
    drawing = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drawing)
    source = (ROOT / SOURCE).read_text(encoding="utf-8")
    renderers = market.fence_renderers(ascii_artist=aa, dragowing=drawing)
    # This repository authors the containers; Markdown owns their structure and
    # delegates only the specialist fences. PSWB hosts the resulting HTML.
    fragment = md.markdown_to_html(source, raw_html=True, fence_renderers=renderers)
    providers = md.markdown_to_html(
        '<details markdown="1">\n<summary>この文書を描く部品</summary>\n\n'
        + md.bullet_list(
            md.make_link(name, f"https://github.com/myon-bioinformatics/{name}") + "：" + responsibility
            for name, responsibility in (
                ("markdown", "本文・表・見出し・補足の構成"),
                ("ascii_artist", "状態の一覧"),
                ("DRAgoWing", "関係図・余白・ラベル"),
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
                              css=ui.page_fragment_css(fragment) + aa.flow_fragment_css() + CSS)
    page = ui.add_part(page, {"js": SCRIPT})
    return {"tools/#rich-markdown": page, DOWNLOAD: source}
