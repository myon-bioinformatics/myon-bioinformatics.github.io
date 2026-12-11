import pysaiyanweboo as ui

from tools.organ_simulator import panel


def test_organ_simulator_panel_renders_six_organs():
    out = panel(ui)
    html = out["tools/#organs"]
    for organ in ("heart", "kidney", "ear", "eye", "lungs", "liver"):
        assert f'data-organ="{organ}"' in html
    assert '<canvas id="organ-view"' in html
    assert "🫀 心臓" in html and "🫁 肺" in html and "🍽️ 消化・肝臓" in html
