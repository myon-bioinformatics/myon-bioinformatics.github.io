"""URL scheme validation and HTML escaping regression tests for procedure_guide and discovery (#1254)."""

from __future__ import annotations

import copy
import sys
import unittest
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = str(ROOT / "vendor")
if VENDOR not in sys.path:
    sys.path.insert(0, VENDOR)

from scripts import discovery, procedure_guide  # noqa: E402

_WORDS = {
    "answers_not_opened": "not opened",
    "answers_opened": "opened",
    "as_of": "as of",
    "as_of_unknown": "unknown",
    "ask_amount": "ask amount",
    "ask_open": "ask open",
    "changed": "changed",
    "check": "check",
    "checked": "checked",
    "confirm": "confirm",
    "count": "count",
    "docs": "docs",
    "done": "done",
    "either": "either",
    "exact": "exact",
    "exact_example": "exact example",
    "first": "first",
    "held": "held",
    "held_stale": "held stale",
    "likely": "likely",
    "local_confirm": "local confirm",
    "matched": "matched",
    "medical_detail": "medical detail",
    "not_read": "not read",
    "observed": "observed",
    "premise": "premise",
    "same": "same",
    "samples": "samples",
    "sources": "sources",
    "start": "start",
    "unknown": "unknown",
    "unmatched": "unmatched",
    "unread": "unread",
    "unverified": "unverified",
    "until": "until",
    "copay": "copay",
    "limit": "limit",
    "apply": "apply",
    "change": "change",
    "waiting": "waiting",
    "why_amount": "why amount {0}",
    "why_decide": "why decide {0}",
    "why_picked": "why picked",
    "skip": "skip",
    "zero": "zero",
}


class _HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.event_attrs: list[tuple[str, str]] = []
        self.anchors: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low_tag = tag.lower()
        self.tags.append(low_tag)
        attr_map = {k.lower(): v for k, v in attrs}
        for k in attr_map:
            if k.startswith("on"):
                self.event_attrs.append((low_tag, k))
        if low_tag == "a":
            self.anchors.append(attr_map)


class ProcedureGuideUrlValidationTests(unittest.TestCase):
    def test_manuscript_and_published_urls_are_all_valid_https(self) -> None:
        data = procedure_guide.tables(ROOT)
        checked = procedure_guide.validate_program_urls(data["programs"])
        self.assertGreaterEqual(len(checked), 500)
        for url in checked:
            self.assertTrue(url.startswith("https://"), url)
            self.assertTrue(discovery._https(url), url)
        guide = procedure_guide.Guide(data)
        self.assertGreaterEqual(len(guide.programs), 1)
        pub = procedure_guide.published(data, {})
        self.assertEqual(len(procedure_guide.validate_program_urls(pub["programs"])), len(checked))

    def test_source_only_receipt_still_validates_urls_without_weakening_full_program(self) -> None:
        source = {"url": "https://example.test/official", "title": "official",
                  "checked": "2026-12-30", "as_of": "", "quotes": ["対象条件"]}
        receipt = {"id": "example", "sources": [source]}
        data = {"programs": [receipt]}
        result = procedure_guide.published(data, {})["programs"][0]
        self.assertEqual(result["sources"][0]["url"], source["url"])
        self.assertFalse(result["held"])
        self.assertEqual(result["sources"][0]["observation"], "unverified")

        # The exception is restricted to this receipt envelope and exact row shape.
        with self.assertRaises(ValueError):
            procedure_guide.validate_program_urls([receipt])
        for invalid in (
            {"events": [], "facts": [], "says": [], **data},
            {"programs": [{**receipt, "name": "full but missing form"}]},
            {"programs": [{**receipt, "form": {}}]},
            {"programs": [{**receipt, "form": {"url": "javascript:alert(1)"}}]},
            {"programs": [{**receipt, "sources": [{**source, "url": "http://example.test/"}]}]},
            {"programs": [{**receipt, "sources": [{**source, "url": "javascript:alert(1)"}]}]},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    procedure_guide.published(invalid, {})
        form = {"url": "https://example.test/form"}
        full = {"programs": [{**receipt, "form": form}]}
        self.assertEqual(procedure_guide.validate_program_urls(full["programs"]), [form["url"], source["url"]])
        self.assertEqual(procedure_guide.published(full, {})["programs"][0]["form"], form)

    def test_rejects_disallowed_schemes_and_malformed_urls(self) -> None:
        bad_urls = (
            "javascript:alert(1)",
            "JAVASCRIPT:alert(1)",
            "data:text/html,<svg/onload=alert(1)>",
            "vbscript:msgbox(1)",
            "http://www.mhlw.go.jp/",
            "ftp://example.go.jp/file",
            "file:///etc/passwd",
            "//example.go.jp/path",
            "/relative/path",
            "relative.html",
            "",
            "   ",
            " https://example.go.jp/",
            "https://example.go.jp/ ",
            "https://example.go.jp/a b",
            "https://example.go.jp/\n",
            "https://example.go.jp/\r\n",
            "https://example.go.jp/\x00",
            "https://example.go.jp/\x1f",
            "https://user@example.go.jp/",
            "https://user:pass@example.go.jp/",
            "https://",
            "https://example.go.jp:99999/",
            None,
            123,
        )
        for bad in bad_urls:
            with self.subTest(url=bad):
                with self.assertRaises(ValueError):
                    procedure_guide.validate_https_url(bad, label="test")
                self.assertFalse(discovery._https(bad))

    def test_accepts_japanese_path_query_ampersand_and_fragment(self) -> None:
        url = "https://www.mhlw.go.jp/手続き/案内?dataId=1&pageNo=2#bsctrl"
        self.assertEqual(procedure_guide.validate_https_url(url), url)
        self.assertTrue(discovery._https(url))

        data = copy.deepcopy(procedure_guide.tables(ROOT))
        target = data["programs"][0]
        target["form"]["url"] = url
        guide = procedure_guide.Guide(data)
        shown = procedure_guide.view(guide, procedure_guide.start(), _WORDS, preview=target["id"], today=date(2027, 1, 2))
        self.assertIn("dataId=1&amp;pageNo=2#bsctrl", shown["selected"])
        self.assertIn('rel="noopener noreferrer"', shown["selected"])

    def test_guide_init_and_published_reject_injected_bad_url(self) -> None:
        base = procedure_guide.tables(ROOT)
        for field in ("form", "online", "sources", "places_sources"):
            with self.subTest(field=field):
                bad = copy.deepcopy(base)
                if field == "form":
                    bad["programs"][0]["form"]["url"] = "javascript:alert(1)"
                elif field == "online":
                    prog = next(p for p in bad["programs"] if p.get("online"))
                    prog["online"]["url"] = "javascript:alert(1)"
                elif field == "sources":
                    bad["programs"][0]["sources"][0]["url"] = "javascript:alert(1)"
                else:
                    prog = next(p for p in bad["programs"] if p.get("places"))
                    prog["places"][0]["sources"][0]["url"] = "javascript:alert(1)"

                with self.assertRaises(ValueError):
                    procedure_guide.Guide(bad)
                with self.assertRaises(ValueError):
                    procedure_guide.published(bad, {})

    def test_view_escapes_html_injection_in_labels_docs_and_user_input(self) -> None:
        data = copy.deepcopy(procedure_guide.tables(ROOT))
        first_event = data["events"][0]["id"]
        target = copy.deepcopy(data["programs"][0])
        xss = '<img src=x onerror=alert(1)><script>alert(1)</script>" onclick="alert(1)'
        target["name"] = xss
        target["plain"] = xss
        target["docs"] = [xss]
        target["where"] = xss
        target["form"]["label"] = xss
        target["sources"][0]["title"] = xss
        data["programs"] = [target]

        guide = procedure_guide.Guide(data)
        state = procedure_guide.step(
            guide,
            procedure_guide.start(),
            {"kind": "consult", "text": "<svg onload=alert(1)>", "events": [first_event]},
        )
        shown = procedure_guide.view(guide, state, _WORDS, today=date(2027, 1, 2))
        preview = procedure_guide.view(guide, procedure_guide.start(), _WORDS, preview=target["id"], today=date(2027, 1, 2))

        forbidden_tags = {"script", "img", "iframe", "svg", "object", "embed"}
        for fragment in [*shown.values(), *preview.values()]:
            inspector = _HtmlInspector()
            inspector.feed(str(fragment))
            self.assertEqual(set(inspector.tags) & forbidden_tags, set(), f"unexpected tag in {fragment!r}")
            self.assertEqual(inspector.event_attrs, [], f"unexpected event attr in {fragment!r}")
            for anchor in inspector.anchors:
                self.assertEqual(anchor.get("rel"), "noopener noreferrer")
                href = anchor.get("href")
                self.assertEqual(procedure_guide.validate_https_url(href), href)


if __name__ == "__main__":
    unittest.main()
