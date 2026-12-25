"""Test-only shared contract for DRAgoWing and studio SVG data images."""
import base64
import re
from urllib.parse import unquote_to_bytes
from xml.etree import ElementTree


def svg_image_bytes(address):
    """Read either shipped SVG image encoding, never HTML, an external URL or raw markup."""
    header, comma, payload = address.partition(",")
    assert comma and header in ("data:image/svg+xml", "data:image/svg+xml;base64"), header
    if header.endswith(";base64"):
        drawn = base64.b64decode(payload, validate=True)
    else:
        assert not set("\"'<>&#") & set(payload), header
        assert not re.search(r"%(?![0-9a-fA-F]{2})|[\x00-\x1f\x7f]", payload), header
        drawn = unquote_to_bytes(payload)
    assert ElementTree.fromstring(drawn).tag == "{http://www.w3.org/2000/svg}svg"
    return drawn
