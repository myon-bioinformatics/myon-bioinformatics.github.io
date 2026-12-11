"""Replay the existing heat-pump note against the staged FFSS/SSIS model."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FFSS = ROOT / ".test-deps/flow/FluidFullSpeedSimulation"
BLUE = ROOT / ".test-deps/blueprobe/blueprobe.py"

pytestmark = pytest.mark.skipif(not (FFSS / ".git").exists(),
                                reason="requires the existing flow provider checkout")


def test_heat_pump_note_matches_ffss(monkeypatch):
    # Use the actual provider in a separate process, not Portfolio-local math.
    replay = """
import json
from fluidlib.heat_pump import simulate_heat_pump

errors = {}
for name, kwargs in (
    ("first", {"q_hot_w": 3499.0}),
    ("second", {"work_w": 50.0, "q_hot_w": 2850.0}),
    ("temperature", {"t_cond_c": 35.0}),
):
    try:
        simulate_heat_pump(**kwargs)
    except ValueError as error:
        errors[name] = str(error)
print(json.dumps({"default": simulate_heat_pump(), "errors": errors}, allow_nan=False))
"""
    actual = json.loads(subprocess.run(
        [sys.executable, "-S", "-c", replay], cwd=FFSS,
        check=True, capture_output=True, text=True, timeout=60,
    ).stdout)
    result = actual["default"]
    assert result["energy_conserved"] and result["second_law_satisfied"]
    assert "first law" in actual["errors"]["first"]
    assert "second law" in actual["errors"]["second"]
    assert "heat-transfer direction" in actual["errors"]["temperature"]

    source = (ROOT / "docs/heat-pump.md").read_text(encoding="utf-8")
    rows = {
        "冷房能力": f"{result['q_cold_w']:,.0f} W",
        "入力仕事率": f"{result['work_w']:,.0f} W",
        "放熱量": f"{result['q_hot_w']:,.0f} W",
        "冷房COP": f"{result['cop_cooling']:.2f}",
        "暖房COP": f"{result['cop_heating']:.2f}",
        "冷房カルノー上限": f"{result['carnot_cop_limit']:.5f}",
        "暖房カルノー上限": f"{result['carnot_heating_cop_limit']:.5f}",
        "理論最小仕事率": f"{result['q_cold_w'] / result['carnot_cop_limit']:.5f} W",
    }
    for name, value in rows.items():
        assert f"| {name} | {value} |" in source
    assert "冷房COP 56・暖房COP 57" in source
    assert "実測ではない" in source

    # Use the same rich Markdown renderer and staged BlueProbe as E34.
    for name, path in (("portfolio_heat_pump_rich", ROOT / "tools/rich_markdown.py"),
                       ("portfolio_heat_pump_blueprobe", BLUE)):
        assert path.is_file(), path
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
    rich = sys.modules["portfolio_heat_pump_rich"]
    bp = sys.modules["portfolio_heat_pump_blueprobe"]
    fragment = rich.render_fragment(source, build_time={})
    dom = bp.HtmlTree(fragment)
    assert len(dom.css("math")) == 3
    assert len(dom.css("figure.dragowing-figure img")) == 1
    for language in ("mathml", "ascii-figure", "dragowing-figure"):
        assert not dom.css("code.language-" + language)
    for value in rows.values():
        assert value in fragment
    report = bp.references.observe(fragment)
    assert report["complete"], report
    assert not report["counts"].get("duplicate_id", 0), report
