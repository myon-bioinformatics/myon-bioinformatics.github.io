"""Every free-text field the generators emit carries a placeholder (numbers with a default value are exempt)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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
    assert '<search class="project-search-wrap">' in front and "<time class=\"tl-year\"" in front
    assert "<abbr " in (ROOT / "scripts" / "publish_composition.py").read_text(encoding="utf-8")


def test_skill_bar_geometry_is_on_the_8px_grid():
    """Bars are measured by the browser tests, so their box sizes and gaps are multiples of 8 (percent widths aside)."""
    css = (ROOT / "scripts" / "front_page.py").read_text(encoding="utf-8")
    blocks = re.findall(r"(?m)^[^\n{]*\.skill-(?:row|bar-track)[^{]*\{([^}]*)\}", css)
    assert len(blocks) >= 3
    off = [px for block in blocks for name, px in re.findall(r"(height|gap|margin-bottom|grid-template-columns)\s*:\s*([^;]*)", block)
           for n in re.findall(r"(\d+)px", px) if int(n) % 8]
    assert not off, off


def test_measured_layout_boxes_are_on_the_8px_grid():
    """Portal grid, project controls, and world chrome buttons/rails align to multiples of 8px."""
    front = (ROOT / "scripts" / "front_page.py").read_text(encoding="utf-8")
    for pattern in (
        r"\.projects-controls\s*\{[^}]*\bgap:\s*8px;",
        r"#projects \.ui-button,\s*#projects \.ui-input\s*\{\s*min-height:\s*48px;\s*\}",
        r"\.portal-grid\s*\{[^}]*minmax\(224px,\s*1fr\)[^}]*\bgap:\s*16px;",
    ):
        assert re.search(pattern, front, re.S), pattern
    world = (ROOT / "scripts" / "world.py").read_text(encoding="utf-8")
    for pattern in (
        r"\.ui-world-side\{[^}]*gap:8px;padding:8px",
        r"\.ui-world-menu>summary\{[^}]*width:48px;height:48px",
        r"\.ui-world-home,\.ui-world-tool\{[^}]*width:48px;height:48px",
        r"\.ui-world-tools \.ui-world-home,\.ui-world-tools \.ui-world-tool,\.ui-world-tools \.ui-world-menu>summary\{width:40px;height:40px\}",
    ):
        assert re.search(pattern, world), pattern


def test_simulators_use_output_and_8px_grid_and_molecule_has_datalist():
    for name in ("ffss_domains.py", "organ_simulator.py"):
        src = (ROOT / "tools" / name).read_text(encoding="utf-8")
        assert "<output " in src
        for prop in ("gap", "padding", "min-height"):
            for m in re.finditer(rf"{prop}:(\d+)px", src):
                assert int(m.group(1)) % 8 == 0, (name, m.group(0))
        canvas = re.search(r'<canvas [^>]*width="(\d+)" height="(\d+)"', src)
        assert canvas and int(canvas.group(1)) % 8 == 0 and int(canvas.group(2)) % 8 == 0
    pages = (ROOT / "scripts" / "project_pages.py").read_text(encoding="utf-8")
    assert 'list="molecule-id-presets"' in pages and '<datalist id="molecule-id-presets">' in pages
    assert 'translate="no"' in pages and '<abbr title="Terse RDF Triple Language">TTL</abbr>' in pages
    assert '<abbr title="JUnit 形式のテスト結果 XML">JUnit XML</abbr>' in pages
    studio = (ROOT / "scripts" / "publish_composition.py").read_text(encoding="utf-8")
    for list_id in ("song-bpm-presets", "song-order-presets"):
        assert f'list="{list_id}"' in studio and f'<datalist id="{list_id}">' in studio
    assert 'translate="no"' in studio and '<abbr ' in studio and "ERB" in studio and "dBFS" in studio
    assert 'popovertarget="song-syntax-help"' in studio and 'id="song-syntax-help" popover' in studio
    rich = (ROOT / "tools" / "rich_markdown.py").read_text(encoding="utf-8")
    assert '<abbr title="Comma-Separated Values">CSV</abbr>' in rich
    listen = (ROOT / "scripts" / "listen_lab.py").read_text(encoding="utf-8")
    assert '<abbr title="Low-Pass Filter（低域通過フィルタ）">LPF</abbr>' in listen
    assert '<datalist id="ffss-dom-ticks">' in (ROOT / "tools" / "ffss_domains.py").read_text(encoding="utf-8")
    assert '<details name="flow-notes">' in pages and '<code translate="no">' in pages
    assert 'type="checkbox" switch' in studio
    assert "field-sizing:content" in listen and "accent-color:var(--ui-accent)" in listen
    front = (ROOT / "scripts" / "front_page.py").read_text(encoding="utf-8")
    assert "accent-color:var(--accent)" in front and "scrollbar-gutter:stable" in front and "text-wrap:balance" in front
    assert "overscroll-behavior: contain" in front
    assert "overscroll-behavior:contain" in (ROOT / "scripts" / "world.py").read_text(encoding="utf-8")
    assert '<abbr title="HyperText Markup Language">HTML</abbr>' in rich
    assert "field-sizing:content" in rich and "accent-color:var(--ui-accent)" in rich and "text-wrap:balance" in rich

