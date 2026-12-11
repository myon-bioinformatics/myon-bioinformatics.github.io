import pysaiyanweboo as ui

from tools.organ_simulator import panel


def test_organ_simulator_panel_renders_four_organs():
    out = panel(ui)
    html = out["tools/#organs"]
    for organ in ("heart", "kidney", "ear", "eye"):
        assert f'data-organ="{organ}"' in html
    assert '<canvas id="organ-view"' in html
    assert "🫀 心臓" in html and "👁️ 目" in html
