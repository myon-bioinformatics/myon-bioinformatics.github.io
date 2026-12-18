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


