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
