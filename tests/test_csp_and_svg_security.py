"""CSP, external-origin allowlist, vendor-pin, and studio SVG safety regression tests (#1256)."""

from __future__ import annotations

import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = str(ROOT / "vendor")
if VENDOR not in sys.path:
    sys.path.insert(0, VENDOR)

_ALLOWED_ORIGINS = frozenset(
    {
        "https://api.github.com",
        "https://cdn.jsdelivr.net",
        "https://files.rcsb.org",
        "https://github.com",
        "https://huggingface.co",
        "https://mmcif.wwpdb.org",
        "https://myon-bioinformatics.github.io",
        "https://raw.githubusercontent.com",
        "https://schema.org",
        "https://www.kyoiku.metro.tokyo.lg.jp",
        "https://www.nta.go.jp",
        "https://www.rcsb.org",
        "https://www.wikidata.org",
    }
)
_ALLOWED_XML_OR_LOCAL_HTTP = frozenset(
    {
        "http://127.0.0.1",
        "http://www.sitemaps.org",
        "http://www.w3.org",
    }
)
_ORIGIN_RE = re.compile(r"https?://[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")
_CSP_META_RE = re.compile(r'Content-Security-Policy["\']\s*content=["\']([^"\']+)["\']', re.I)
_HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _local_attr(attr: str) -> str:
    return attr.rsplit("}", 1)[-1].lower()


class CspAndSvgSecurityTests(unittest.TestCase):
    def test_rich_markdown_csp_stays_restrictive(self) -> None:
        src = (ROOT / "tools/rich_markdown.py").read_text(encoding="utf-8")
        # pagedDocument() and iframe srcdoc must retain default-src 'none' with no wildcard or script-src.
        self.assertIn(
            "default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'",
            src,
        )
        self.assertIn(
            "default-src \\'none\\'; img-src data: blob:; style-src \\'unsafe-inline\\'; base-uri \\'none\\'; form-action \\'none\\'",
            src,
        )
        for match in _CSP_META_RE.finditer(src):
            policy = match.group(1)
            self.assertNotIn(" *", policy, policy)
            self.assertNotIn("http:", policy, policy)
            self.assertNotIn("script-src", policy, policy)

    def test_scripts_and_tools_external_origins_are_allowlisted(self) -> None:
        found: set[str] = set()
        for folder in ("scripts", "tools"):
            for path in sorted((ROOT / folder).glob("*.py")):
                text = path.read_text(encoding="utf-8")
                for origin in _ORIGIN_RE.findall(text):
                    if origin == "https://github":
                        continue  # truncated prefix before .com string interpolation
                    found.add(origin)

        for origin in sorted(found):
            with self.subTest(origin=origin):
                if origin.startswith("http://"):
                    self.assertIn(origin, _ALLOWED_XML_OR_LOCAL_HTTP)
                else:
                    self.assertIn(origin, _ALLOWED_ORIGINS)

    def test_board_studio_svg_is_valid_xml_without_dangerous_elements_or_refs(self) -> None:
        from scripts import board_studio
        from scripts.cli_support import rich_markdown as rich

        start = rich.app_data(rich.read("docs/site.md#model-studio"), "model-studio")["board_start"]
        svg = board_studio.shown(board_studio.initial_record(start))["svg"]
        root = ET.fromstring(svg)
        self.assertEqual(_local_tag(root.tag), "svg")
        forbidden_tags = {"script", "foreignobject", "iframe", "a", "object", "embed"}
        for elem in root.iter():
            tag = _local_tag(elem.tag)
            self.assertNotIn(tag, forbidden_tags, f"forbidden tag {tag} in board_studio SVG")
            for attr, value in elem.attrib.items():
                name = _local_attr(attr)
                self.assertFalse(name.startswith("on"), f"event handler {name} in board_studio SVG")
                if name in {"href", "src"}:
                    self.assertFalse(
                        value.strip().lower().startswith(("http:", "https:", "javascript:", "data:")),
                        f"external/active {name}={value!r} in board_studio SVG",
                    )

    def test_stick_studio_svg_is_valid_xml_without_dangerous_elements_or_refs(self) -> None:
        from scripts import stick_studio

        svg_bundle = stick_studio.initial_result()["svg"]
        wrapper = ET.fromstring(f"<root>{svg_bundle}</root>")
        svgs = [elem for elem in wrapper.iter() if _local_tag(elem.tag) == "svg"]
        self.assertGreaterEqual(len(svgs), 1)
        forbidden_tags = {"script", "foreignobject", "iframe", "object", "embed"}
        for elem in wrapper.iter():
            tag = _local_tag(elem.tag)
            self.assertNotIn(tag, forbidden_tags, f"forbidden tag {tag} in stick_studio SVG")
            for attr, value in elem.attrib.items():
                name = _local_attr(attr)
                self.assertFalse(name.startswith("on"), f"event handler {name} in stick_studio SVG")
                if name in {"href", "src"}:
                    self.assertFalse(
                        value.strip().lower().startswith(("http:", "https:", "javascript:", "data:")),
                        f"external/active {name}={value!r} in stick_studio SVG",
                    )

    def test_vendor_lock_entries_are_commit_and_sha256_pinned(self) -> None:
        self.assertTrue((ROOT / "uv.lock").is_file())
        lock = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))
        files = lock.get("files", [])
        self.assertGreater(len(files), 0)
        for row in files:
            with self.subTest(destination=row.get("destination")):
                ref = row.get("sha") or row.get("commit") or row.get("ref")
                if ref is not None:
                    self.assertRegex(str(ref), _HEX40_RE)
                digest = row.get("sha256")
                if digest is not None:
                    self.assertRegex(str(digest), _HEX64_RE)


if __name__ == "__main__":
    unittest.main()
