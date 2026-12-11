import pysaiyanweboo as ui

from tools.ffss_domains import panel


def test_ffss_domains_panel_renders_three_domains():
    out = panel(ui)
    html = out["tools/#ffss-domains"]
    for dom in ("traffic", "network", "supply"):
        assert f'data-dom="{dom}"' in html
    assert '<canvas id="ffss-dom-view"' in html
    assert "🚗 交通渋滞" in html and "📦 通信キュー" in html and "🏬 在庫フロー" in html
