"""📄 PDF工房: visible field labels stay Japanese, and the top explanation starts folded (#842)."""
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
