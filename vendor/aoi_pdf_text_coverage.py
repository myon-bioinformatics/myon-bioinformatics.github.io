"""Audit text completeness of a blank-form reconstruction, not submission eligibility.

Callers supply the independently reviewed original region inventory and actual
native/OCR/reviewed text plus final-output text. Extraction, region assignment,
OCR, rendering and visual inspection belong to their existing providers.
No expected, candidate, corrected or rendered text is returned in the receipt.
"""
from __future__ import annotations

from collections import Counter
import re
import unicodedata

SCHEMA = "pdf-text-coverage/1"
KINDS = ("heading", "field-label", "instruction", "other")
_VERIFIED = frozenset(("native-match", "reviewed-ocr-match", "manual-transcription"))


def _record(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError(f"invalid {label} fields")
    return value


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("invalid source SHA256")
    return value


def _id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", value):
        raise ValueError("invalid region ID")
    return value


def _number(value):
    if type(value) is not int or value < 1:
        raise ValueError("invalid page number")
    return value


def _bool(value):
    if type(value) is not bool:
        raise ValueError("invalid review flag")
    return value


def _rows(value, label):
    if not isinstance(value, list):
        raise ValueError(f"invalid {label} list")
    return value


def _text(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("invalid text")
    # NFC and line-ending equivalence only. Preserve spaces, width variants,
    # case, numeric punctuation, and all wording rather than guessing meaning.
    return unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))


def _readable(value):
    return bool(value and "\ufffd" not in value
                and any(not c.isspace() and unicodedata.category(c) not in ("Cf", "Cc", "Cs") for c in value)
                and not any(unicodedata.category(c) in ("Cc", "Cs") and c not in "\n\t" for c in value))


def _unique(rows, key, label):
    result = {}
    for row in rows:
        index = key(row)
        if index in result:
            raise ValueError(f"duplicate {label}")
        result[index] = row
    return result


def _expected_page(row):
    _record(row, ("number", "inventory_verified", "regions"), "expected page")
    _bool(row["inventory_verified"])
    return _number(row["number"])


def _observed_page(row):
    _record(row, ("number", "inventory_checked", "regions"), "observed page")
    _bool(row["inventory_checked"])
    return _number(row["number"])


def _expected_region(row):
    _record(row, ("id", "kind", "text"), "expected region")
    if row["kind"] not in KINDS or not _readable(_text(row["text"])):
        raise ValueError("invalid expected region kind or text")
    return _id(row["id"])


def _observed_region(row):
    _record(row, ("id", "native", "ocr_candidates", "reviewed_text", "rendered"), "observed region")
    for key in ("native", "reviewed_text", "rendered"):
        _text(row[key])
    for candidate in _rows(row["ocr_candidates"], "OCR candidate"):
        if not isinstance(candidate, str):
            raise ValueError("invalid OCR candidate")
        _text(candidate)
    return _id(row["id"])


def _match(expected, observation):
    if observation is None:
        return "missing", "missing"
    native = _text(observation["native"])
    reviewed = _text(observation["reviewed_text"])
    candidates = [_text(value) for value in observation["ocr_candidates"]]
    rendered = _text(observation["rendered"])
    if reviewed is not None:
        if reviewed != expected:
            source_status = "review-conflict"
        elif native == expected:
            source_status = "native-match"
        elif expected in candidates:
            source_status = "reviewed-ocr-match"
        else:
            source_status = "manual-transcription"
    elif native == expected:
        source_status = "native-match"
    elif expected in candidates:
        source_status = "ocr-review-needed"
    elif any(value and value.strip() for value in [native, *candidates]):
        source_status = "mismatch"
    else:
        source_status = "missing"
    output_status = ("match" if rendered == expected else "mismatch"
                     if rendered and rendered.strip() else "missing")
    return source_status, output_status


def audit_text_coverage(expected, observed):
    """Return ID-only per-page/region evidence for the same original SHA256.

    A manifest needs independent visual inventory review of every original
    page, including intentionally blank pages. The observation needs an
    independent output inventory check too. A reviewer may correct OCR by
    transcribing from the original; an unreviewed OCR match is only a candidate.
    The rendered value must be read from the actual final output, not populated
    from a candidate or copied from the expected manifest.
    """
    _record(expected, ("source_sha256", "pages"), "expected document")
    _record(observed, ("source_sha256", "pages"), "observed document")
    sha = _sha(expected["source_sha256"])
    if _sha(observed["source_sha256"]) != sha:
        raise ValueError("source revision mismatch")
    gold = _unique(_rows(expected["pages"], "expected page"), _expected_page, "expected page")
    actual = _unique(_rows(observed["pages"], "observed page"), _observed_page, "observed page")
    if not gold or sorted(gold) != list(range(1, len(gold) + 1)):
        raise ValueError("expected pages must cover the original page sequence")
    # Validate every row, even an unexpected page; don't hide malformed data.
    indexed = {n: _unique(_rows(row["regions"], "observed region"), _observed_region, "observed region")
               for n, row in actual.items()}
    pages, kinds = [], {kind: Counter(expected=0, source_verified=0, output_matched=0, covered=0) for kind in KINDS}
    source_counts, output_counts = Counter(), Counter()
    for number, page in sorted(gold.items()):
        required = _unique(_rows(page["regions"], "expected region"), _expected_region, "expected region")
        got = indexed.get(number, {})
        exists = number in actual
        extra = sorted(set(got) - set(required))
        regions = []
        for key, region in required.items():
            source, output = _match(_text(region["text"]), got.get(key))
            covered = source in _VERIFIED and output == "match"
            regions.append({"id": key, "kind": region["kind"], "source": source, "output": output, "covered": covered})
            source_counts[source] += 1
            output_counts[output] += 1
            count = kinds[region["kind"]]
            count.update(expected=1, source_verified=int(source in _VERIFIED),
                         output_matched=int(output == "match"), covered=int(covered))
        inventory_checked = exists and actual[number]["inventory_checked"]
        complete = (page["inventory_verified"] and inventory_checked and not extra
                    and all(row["covered"] for row in regions))
        pages.append({"number": number, "present": exists, "original_inventory_verified": page["inventory_verified"],
                      "output_inventory_checked": inventory_checked, "extra_region_ids": extra,
                      "complete": complete, "regions": regions})
    extra_pages = sorted(set(actual) - set(gold))
    return {"schema": SCHEMA, "source_sha256": sha, "pages": pages, "extra_page_numbers": extra_pages,
            "counts_by_kind": {kind: dict(count) for kind, count in kinds.items()},
            "source_counts": dict(source_counts), "output_counts": dict(output_counts),
            "coverage_complete": not extra_pages and all(page["complete"] for page in pages)}
