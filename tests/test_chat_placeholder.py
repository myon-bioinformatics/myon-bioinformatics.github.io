"""💬 The shared chat input asks in plain Japanese instead of command syntax (#844)."""
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = runpy.run_path(str(ROOT / "scripts/project_pages.py"))


def test_chat_placeholder_is_plain_japanese():
    placeholder = PAGES["chat_tool"]()["💬"]["chat"]["placeholder"]
    assert placeholder == "質問か、/help でコマンド一覧"
    assert "/flow" not in placeholder
