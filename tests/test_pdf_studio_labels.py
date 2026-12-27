"""📄 PDF工房: visible field labels stay Japanese, and the top explanation starts folded (#842)."""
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
    library = RICH["document_field_form"](fields, scope="rich-markdown", state="hidden")
    assert "<small>applicantName · urn:portfolio:document-field:applicantName</small>" in library


def test_pdf_studio_drops_the_repeated_tokyo_lead_and_folds_the_top_explanation():
    panel = RICH["pdf_panel"](ui)
    assert "この工房の様式は東京都版の複製です。" not in panel
    page = RICH["around_app"](ui, panel, "docs/site.md#pdf-studio", "pdf-studio")
    assert 'class="tool-manuscript-fold"' in page
    assert "<summary>説明と規定</summary>" in page
    assert "この工房の様式は東京都版の複製です。" in page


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
    assert "@media(max-width:900px){#pdf-studio-workspace{display:flex;flex-direction:column;gap:12px}" in panel
    assert "#pdf-studio-workspace>[data-ui-design-region=preview]{order:-1}}" in panel
    # The authored order stays form, preview in the markup.
    assert panel.index('data-ui-design-region="form"') < panel.index('data-ui-design-region="preview"')


def test_pdf_studio_keeps_the_side_icons_while_it_loads():
    pages = runpy.run_path(str(ROOT / "scripts/project_pages.py"))
    css = pages["LIBRARY_CHROME_CSS"]
    assert "html[data-ui-view-loading=pdf-studio] #tools-chrome .ui-world-side>details[hidden]{display:block}" in css
    assert "html[data-ui-view-loading=pdf-studio] #tools-chrome[data-ui-view-loading] .ui-world-side [data-menu=tool]{visibility:visible}" in css
    assert "html[data-ui-view-loading=pdf-studio]{overflow-y:scroll}" in css
