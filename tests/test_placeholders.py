"""Every free-text field the generators emit carries a placeholder (numbers with a default value are exempt)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE_READ = __import__('runpy').run_path(str(ROOT / 'tools/rich_markdown.py'))['read']   # 📄 a page of docs/site.md
SKIP = re.compile(r'type="(checkbox|radio|range|hidden|button|file|color|submit)"|\bvalue="')


def test_text_fields_have_placeholders():
    missing = []
    for path in [*(ROOT / "scripts").glob("*.py"), *(ROOT / "tools").glob("*.py")]:
        src = path.read_text(encoding="utf-8")
        for m in re.finditer(r"<(?:input|textarea)\b[^>]*?>", src, re.S):
            tag = m.group(0)
            if "placeholder" not in tag and not SKIP.search(tag):
                missing.append(f"{path.name}:{src[:m.start()].count(chr(10)) + 1} {tag[:80]}")
    assert not missing, missing


def test_rich_markdown_placeholders_follow_the_language():
    src = (ROOT / "tools" / "rich_markdown.py").read_text(encoding="utf-8")
    for field in ("rich-markdown-source", "rich-markdown-html-source"):
        assert f"'{field}': {{ja:" in src and "en:" in src
    assert "addEventListener('ui-lang'" in src


def test_native_html_hints_on_fields_and_images():
    """Prefer attributes the browser already supports (keyboard hints, lazy/async images) over CSS/JS."""
    problems = []
    for path in [*(ROOT / "scripts").glob("*.py"), *(ROOT / "tools").glob("*.py")]:
        src = path.read_text(encoding="utf-8")
        for m in re.finditer(r"<(img|textarea)\b[^>]*?>", src, re.S):
            tag, line = m.group(0), src[:m.start()].count("\n") + 1
            if m.group(1) == "img" and "decoding=" not in tag:
                problems.append(f"{path.name}:{line} img without decoding")
            if m.group(1) == "textarea" and "autocomplete=" not in tag:
                problems.append(f"{path.name}:{line} textarea without autocomplete")
        for m in re.finditer(r'<input\b[^>]*?type="(?:search|number)"[^>]*?>', src, re.S):
            if "autocomplete=" not in m.group(0) and "value=" not in m.group(0):
                problems.append(f"{path.name}:{src[:m.start()].count(chr(10)) + 1} input without autocomplete")
    assert not problems, problems


def test_semantic_elements_replace_generic_ones():
    front = (ROOT / "scripts" / "front_page.py").read_text(encoding="utf-8")
    assert "<time class=\"tl-year\"" in front and "<search" not in front        # 🎮 the shelves replaced the project search
    assert "_marked(" in (ROOT / "scripts" / "publish_composition.py").read_text(encoding="utf-8")   # 📝 <abbr> from the manuscript's abbr


def test_skill_bar_geometry_is_on_the_8px_grid():
    """Bars are measured by the browser tests, so their box sizes and gaps are multiples of 8 (percent widths aside)."""
    css = (ROOT / "scripts" / "front_page.py").read_text(encoding="utf-8")
    blocks = re.findall(r"(?m)^[^\n{]*\.skill-(?:row|bar-track)[^{]*\{([^}]*)\}", css)
    assert len(blocks) >= 3
    off = [px for block in blocks for name, px in re.findall(r"(height|gap|margin-bottom|grid-template-columns)\s*:\s*([^;]*)", block)
           for n in re.findall(r"(\d+)px", px) if int(n) % 8]
    assert not off, off


def test_measured_layout_boxes_are_on_the_8px_grid():
    """World chrome buttons/rails align to multiples of 8px (the front page's 🎮 shelves are PySaiyanWeBoo's, measured there)."""
    world = (ROOT / "scripts" / "world.py").read_text(encoding="utf-8")
    for pattern in (
        r"\.ui-world-side\{[^}]*gap:8px;padding:8px",
        r"\.ui-world-menu>summary\{[^}]*width:48px;height:48px",
        r"\.ui-world-home,\.ui-world-tool\{[^}]*width:48px;height:48px",
        r"\.ui-world-tools \.ui-world-home,\.ui-world-tools \.ui-world-tool,\.ui-world-tools \.ui-world-menu>summary\{width:40px;height:40px\}",
    ):
        assert re.search(pattern, world), pattern


def test_controls_use_datalists_abbr_and_modern_css():
    pages = (ROOT / "scripts" / "project_pages.py").read_text(encoding="utf-8")
    assert 'list="molecule-id-presets"' in pages and '<datalist id="molecule-id-presets">' in pages
    assert 'translate="no"' in pages
    chat_words = SITE_READ('docs/site.md#💬 横断チャットのコマンド')
    assert "abbr_marked(words['page_report_summary'], {'JUnit XML': words['page_junit']})" in pages
    assert '"page_junit"\n    text: "JUnit 形式のテスト結果 XML"' in chat_words
    studio = (ROOT / "scripts" / "publish_composition.py").read_text(encoding="utf-8")
    for list_id in ("song-bpm-presets", "song-order-presets"):
        assert f'list="{list_id}"' in studio and f'<datalist id="{list_id}">' in studio
    assert 'translate="no"' in studio and "_marked(" in studio
    assert "ERB,Equivalent" in SITE_READ("docs/site.md#listen") and "dBFS,decibels" in SITE_READ("docs/site.md#listen")
    assert 'popovertarget="song-syntax-help"' in studio and 'id="song-syntax-help" popover' in studio
    rich = (ROOT / "tools" / "rich_markdown.py").read_text(encoding="utf-8")
    assert '<abbr title="Comma-Separated Values">CSV</abbr>' in rich
    listen = (ROOT / "scripts" / "listen_lab.py").read_text(encoding="utf-8")
    assert "LPF,Low-Pass Filter（低域通過フィルタ）" in SITE_READ("docs/site.md#listen")   # 📝 abbr in its manuscript
    assert 'abbr_marked' in listen and 'def abbr_marked(' in rich   # 📝 the markup is rich_markdown's, shared with ⚛️
    assert 'type="checkbox" switch' in studio
    assert "field-sizing:content" in listen and "accent-color:var(--ui-accent)" in listen
    front = (ROOT / "scripts" / "front_page.py").read_text(encoding="utf-8")
    assert "accent-color:var(--accent)" in front and "scrollbar-gutter:stable" in front and "text-wrap:balance" in front
    assert "overscroll-behavior:contain" in (ROOT / "scripts" / "world.py").read_text(encoding="utf-8")
    assert '<abbr title="HyperText Markup Language">HTML</abbr>' in rich
    assert "field-sizing:content" in rich and "accent-color:var(--ui-accent)" in rich and "text-wrap:balance" in rich

