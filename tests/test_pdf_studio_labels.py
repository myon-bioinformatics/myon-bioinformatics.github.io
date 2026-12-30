"""📄 PDF工房: visible field labels stay Japanese, and the explanation above the app is two sentences, its details folded below (#842)."""
import html
import re
import runpy
from pathlib import Path

import pysaiyanweboo as ui

ROOT = Path(__file__).resolve().parents[1]
RICH = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))


def test_pdf_studio_fields_hide_variable_names_and_urns():
    fields = [{"name": "applicantName", "label": "氏名・読み", "ontology": "urn:portfolio:document-field:applicantName", "required": False, "value": ""}]
    pdf = RICH["document_field_form"](fields, scope="pdf-studio-value-geometry", state="open", geometry=True)
    assert "<small>" not in pdf
    assert "urn:portfolio:document-field:applicantName" in pdf
    assert 'data-ontology="urn:portfolio:document-field:applicantName"' in pdf
    assert "氏名・読み" in pdf
    assert 'placeholder="氏名・読み"' in pdf and 'value=""' in pdf
    assert "概念ID" not in pdf + RICH["document_field_form"](fields, scope="pdf-studio", state="open")
    library = RICH["document_field_form"](fields, scope="rich-markdown", state="hidden")
    assert "<small>applicantName · urn:portfolio:document-field:applicantName</small>" in library


def test_pdf_studio_says_the_tokyo_limits_once_above_and_folds_the_details_in_its_manual():
    panel = RICH["pdf_panel"](ui)
    assert "この工房の様式は東京都版の複製です。" not in panel
    page = RICH["around_app"](ui, panel, "docs/site.md#pdf-studio", "pdf-studio")
    top = re.search(r'data-at="top">(.*?)</section>', page, re.S)[1]
    manual = re.search(r'<dialog\b[^>]*id="pdf-studio-manual".*?</dialog>', page, re.S)[0]
    assert 'data-at="bottom"' not in page
    # Above the app: two short sentences, shown (not folded), with the limit a person must know before filling anything in.
    said = re.sub(r"<[^>]+>|\s|✏️", "", top)
    assert "東京都の様式などをもとにした学習用の見本で、提出には使えません。" in said and "<details" not in top
    assert said.count("。") == 2 and len(said) <= 80
    # In ❓: the whole note, closed.
    assert page.count("この工房の様式は東京都版の複製です。") == 1 and "この工房の様式は東京都版の複製です。" in manual and "他県では書式が異なります。" in manual
    assert "銃砲刀剣類の登録は都道府県ごとに行い" in manual and "m_shinsei_11_r0404" in manual
    assert manual.count("<details") == 5 and not re.search(r"<details[^>]*\sopen", manual)
    assert "https://www.kensetsu.metro.tokyo.lg.jp/jimusho/ichiken/doro-kasen-kanri/senyo" in manual
    assert "research/tokyo_pdf_text_layer.md" in manual and "編集・印刷の対象には含みません" in manual

    # A procedure group is not a ninth printable case. The official navigation
    # contains only static, exact public links, never values from the form.
    # Isolate the actual last accordion item independently of markup around it.
    npo_item = re.findall(r'<details\b[^>]*>.*?</details>', manual, re.S)[-1]
    assert "NPO法人の設立認証（公式手続き・参照のみ）" in npo_item
    prefix = "https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/"
    expected = [prefix + path for path in (
        "establishment/0000001148.html", "documents/form/0000001161.html",
        "documents/form/files/0000001161/011-shoshiki9-keisan.xlsx",
        "documents/form/files/0000001161/012-shoshiki10-keisan.xlsx",
    )]
    assert re.findall(r'href="([^"]+)"', npo_item) == expected
    assert "オンライン・郵送・窓口" in npo_item and "Excelの計算内容は未検証" in npo_item
    assert "工房で編集・印刷する様式には含まれません" in npo_item
    assert not re.search(r'<(?:form|input|script)\b|\son\w+=', npo_item)
    assert all(url not in panel and url not in top for url in expected)


def test_pdf_studio_opens_the_shared_casebook_before_view_script_runs():
    panel = RICH["pdf_panel"](ui)
    manuscript = RICH["read"](RICH["SITE"] + "#pdf-studio")
    rows = RICH["app_data"](manuscript, "pdf-studio")["library"]
    expected = ["library", *(item["id"] for item in RICH["pdf_form_cases"]())]
    assert [row["case"] for row in rows] == expected
    options = re.search(r'<select\b[^>]*id="pdf-studio-case"[^>]*>(.*?)</select>', panel, re.S)[1]
    assert re.findall(r'<option value="([^"]+)"', options) == expected
    assert re.findall(r'<option value="([^"]+)" selected', options) == ["library"]
    source = re.search(r'<textarea id="pdf-studio-source"[^>]*>(.*?)</textarea>', panel, re.S)[1]
    assert html.unescape(source) == RICH["read"](RICH["DOCUMENT_LIBRARY"])
    assert '<details id="pdf-studio-fields" open>' in panel
    assert '<div id="pdf-studio-mode" hidden>' in panel
    assert '<details id="pdf-studio-text" hidden>' in panel
    assert '<p id="pdf-studio-edit-library">' in panel


def test_pdf_studio_puts_the_page_preview_first_on_narrow_screens():
    panel = RICH["pdf_panel"](ui)
    assert "@media(max-width:900px){#pdf-studio-workspace{display:flex;flex-direction:column}#pdf-studio-preview{max-height:480px}" in panel
    assert "#pdf-studio-workspace>[data-ui-design-region=preview]{order:-1}}" in panel
    # The authored order stays form, preview in the markup.
    assert panel.index('data-ui-design-region="form"') < panel.index('data-ui-design-region="preview"')


def test_pdf_studio_keeps_the_side_icons_while_it_loads():
    pages = runpy.run_path(str(ROOT / "scripts/project_pages.py"))
    css = pages["LIBRARY_CHROME_CSS"]
    assert "html[data-ui-view-loading=pdf-studio] #tools-chrome .ui-world-side>details[hidden]{display:block}" in css
    assert "html[data-ui-view-loading=pdf-studio] #tools-chrome[data-ui-view-loading] .ui-world-side [data-menu=tool]{visibility:visible}" in css
    assert "html[data-ui-view-loading=pdf-studio]{overflow-y:scroll}" in css
