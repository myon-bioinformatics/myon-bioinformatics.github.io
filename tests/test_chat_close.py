"""💬 横断チャット: the input stays in the sheet, the first bubble is short, and /ask before warm-up explains ⏳ (#844)."""
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = runpy.run_path(str(ROOT / "scripts/project_pages.py"))
CHAT = runpy.run_path(str(ROOT / "scripts/chat.py"))


def test_chat_sheet_scrolls_only_the_log_and_keeps_the_composer():
    source = (ROOT / "scripts/project_pages.py").read_text(encoding="utf-8")
    assert '#tools-chat-sheet .ui-sheet-body{min-height:0;overflow:hidden}' in source
    assert '#tools-chat-sheet [data-ui-design-scope="chat"] #tools-chat-log{flex:1 1 0;height:auto;min-height:min(7rem,30%)' in source
    assert '#tools-chat-sheet #tools-chat>[data-ui-design-region]:not([data-ui-design-region=log]){flex:none}' in source


def test_chat_warm_offer_is_short_and_privacy_stays_in_options():
    source = (ROOT / "scripts/project_pages.py").read_text(encoding="utf-8")
    assert 'const offerText = {ja:offer.ja+(frugal?slow.ja:""), en:offer.en+(frugal?slow.en:"")};' in source
    assert "offer.ja+privacy.ja+next.ja" not in source
    assert 'data-chat-model-privacy' in source
    assert '推論サーバーへ送信しません' in CHAT["WORDS"]["script_warm_privacy"]


def test_ask_before_warm_up_explains_the_wait():
    source = (ROOT / "scripts/project_pages.py").read_text(encoding="utf-8")
    assert "noteColdAsk(reply);" in source
    assert "data-chat-cold-ask" in source or "chatColdAsk" in source
    assert "まだ準備（温め）をしていないため" in CHAT["WORDS"]["script_ask_cold"]
    assert "温める" in CHAT["WORDS"]["script_ask_cold_later"]
    assert "not prepared yet" in CHAT["WORDS"]["script_ask_cold_en"]


def test_chat_page_description_is_plain_japanese():
    text = CHAT["WORDS"]["page_description"]
    assert all(f"/{name}" in text for name in ("help", "guide", "mcp", "ask"))
    for jargon in ("llama.cpp", "Jev", "oEmbed", "Wikidata", "UniProt", "OnTautoLogy", "OLNM", "Err-o-RoadRunner", "markdown.py"):
        assert jargon not in text
