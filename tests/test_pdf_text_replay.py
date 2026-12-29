"""Portable, self-authored PDF geometry/text fixture: no original PDF, model or network."""
import hashlib
import runpy
import zlib
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/pdf-text-replay.toon.zlib"
RICH = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))
RAW_SHA = "c31d6b74858bef698fdc27acc675e9a69b1a3e5d19818a7945c413d75fb734b0"
PACKET_SHA = "c16a0d9823a56355044e30d18a8992ef13e580c80ce9b0a99114d34b25c9b352"


def test_pdf_text_replay_is_exact_and_uses_existing_renderer():
    packet = FIXTURE.read_bytes()
    raw = zlib.decompress(packet)
    assert (len(raw), len(packet)) == (907, 475)
    assert hashlib.sha256(packet).hexdigest() == PACKET_SHA
    assert hashlib.sha256(raw).hexdigest() == RAW_SHA
    doc = RICH["_toon"]().parse_toon(raw)
    assert RICH["_toon"]().dump_toon(doc).encode() == raw
    assert doc["source"] == "synthetic-no-personal-data"
    assert doc["field"] == {"name": "applicantName", "label": "氏名", "value": "", "placeholder": "氏名"}
    svg = ElementTree.fromstring(RICH["pdf_geometry_svg"](doc["geometry"], "合成検査"))
    ns = {"s": "http://www.w3.org/2000/svg"}
    texts = svg.findall(".//s:g[@data-pdf-text='true']/s:text", ns)
    assert [node.text for node in texts] == ["漢字", "ひらがな", "カタカナ", "Latin ABC", "0123456789", "全角Ａ９", "<訂正>&"]
    assert [node.attrib["data-pdf-text-id"] for node in texts] == [f"p1-t{n:03d}" for n in range(1, 8)]
    assert [int(node.attrib["y"]) for node in texts] == list(range(4000, 16001, 2000))
    assert all(node.attrib["x"] == "2400" for node in texts)
    assert svg.attrib["viewBox"] == "0 0 59500 84200"
    assert svg.find(".//s:line", ns).attrib["stroke-dasharray"] == "200 100"


def test_pdf_text_replay_detects_corrupt_packet():
    packet = FIXTURE.read_bytes()
    broken = packet[:-1] + bytes([packet[-1] ^ 1])
    try:
        zlib.decompress(broken)
    except zlib.error:
        pass
    else:
        raise AssertionError("corrupted zlib checksum accepted")
