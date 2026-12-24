"""Replay real E34 CLI records through DRAgoWing and RenderMarket.

Use the same flow checkouts and locked UI/BrowserTestKit dependencies as the
existing Portfolio CI. No generated HTML, SVG or JSONL is published or stored.
"""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FFSS = ROOT / ".test-deps/flow/FluidFullSpeedSimulation"
DRA = ROOT / ".test-deps/flow/DRAgoWing"
BLUE = ROOT / ".test-deps/blueprobe/blueprobe.py"
DOC = ROOT / "docs/daniell-cell.md"
RUNS = ("none", "impermeable", "porous")
FIELDS = ("external_electrons", "step_electrons", "anode_charge", "cathode_charge")
PUBLISHED_FIELDS = ("external_electrons", "anode_charge")
THEMES = ("github-like", "terminal")  # E34 acceptance pair; PSWB owns the full palette registry.

pytestmark = pytest.mark.skipif(
    not all((root / ".git").exists() for root in (FFSS, DRA)),
    reason="requires the existing flow provider checkouts",
)


def _module(name, path, monkeypatch):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    assert Path(module.__file__).resolve() == path.resolve()
    return module


@pytest.fixture(autouse=True)
def _own_dragowing_helpers():
    """The provider checkout and the vendored DRAgoWing load their helpers under the same module names (dragolib,
    dragowing_cli_args, ...), and DRAgoWing refuses a name already bound to another file. So the checkout gets a clean
    set here, and the ones another test loaded are put back afterwards."""
    def helper(name):
        return name.split(".")[0] in ("dragolib", "draglib") or name.startswith("dragowing_")

    kept = {name: sys.modules.pop(name) for name in list(sys.modules) if helper(name)}
    yield
    for name in [name for name in sys.modules if helper(name)]:
        del sys.modules[name]
    sys.modules.update(kept)


def _fences(source):
    # Test only: all producer fences are the canonical complete fence format.
    return re.findall(r"^\x60\x60\x60dragowing-figure\n(.*?)^\x60\x60\x60$", source, re.M | re.S)


def _replay(tmp_path, monkeypatch):
    """Generate CLI JSONL, then compare with the independent simulator history."""
    dw = _module("portfolio_e34_dragowing", DRA / "dragowing.py", monkeypatch)
    assert BLUE.is_file(), "CI must stage its existing pinned BlueProbe"
    bp = _module("portfolio_e34_blueprobe", BLUE, monkeypatch)
    path = tmp_path / "e34.jsonl"
    subprocess.run([sys.executable, "-S", str(FFSS / "ffss.py"),
                    "run", "E34", "--jsonl", str(path)], cwd=FFSS,
                   check=True, capture_output=True, text=True, timeout=60)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    actual = subprocess.run(
        [sys.executable, "-S", "-c",
         "import json; from fluidlib.daniell_cell import simulate_daniell_cell as s; "
         "print(json.dumps({k:s(k) for k in ('none','impermeable','porous')}))"],
        cwd=FFSS, check=True, capture_output=True, text=True, timeout=60,
    )
    simulations = json.loads(actual.stdout)
    records = dw.read_ffss(path)
    assert list(records) == [("E34", run) for run in RUNS]
    assert len(rows) == 60
    assert [row for history in records.values() for row in history] == rows
    for run, final in zip(RUNS, (0, 2, 80), strict=True):
        simulation = simulations[run]
        history = records[("E34", run)]
        assert simulation["conserved"]
        assert history == [{"id": "E34", "slug": "daniell-cell", "run": run, **row}
                           for row in simulation["history"]]
        assert [row["step"] for row in history] == list(range(1, 21))
        cumulative = 0
        for row in history:
            assert all(type(v) is int for k, v in row.items() if k not in ("id", "slug", "run"))
            assert all(v >= 0 for k, v in row.items()
                       if k not in ("id", "slug", "run", "anode_charge", "cathode_charge"))
            cumulative += row["step_electrons"]
            assert row["external_electrons"] == cumulative == 2 * (row["cu_metal"] - 20)
            assert 100 - row["zn_metal"] == row["cu_metal"] - 20 + row["cu_on_zn"]
            assert row["zn_metal"] + row["zn2_anode"] + row["zn2_cathode"] == 140
            assert row["cu_metal"] + row["cu_on_zn"] + row["cu2_anode"] + row["cu2_cathode"] == 60
            assert row["so4_anode"] + row["so4_cathode"] == 80
            for compartment in ("anode", "cathode"):
                assert row[compartment + "_charge"] == 2 * (
                    row["zn2_" + compartment] + row["cu2_" + compartment] - row["so4_" + compartment])
            assert row["anode_charge"] + row["cathode_charge"] == 0
            if run == "porous":
                assert row["anode_charge"] == row["cathode_charge"] == 0
        assert cumulative == simulation["external_electrons"] == final
        assert [r["step_electrons"] for r in history] == {
            "none": [0] * 20, "impermeable": [2] + [0] * 19, "porous": [4] * 20,
        }[run]
    return dw, bp, records


@pytest.fixture
def replay(tmp_path, monkeypatch):
    return _replay(tmp_path, monkeypatch)


def _series(dw, records, field):
    source = dw.ffss_series_markdown(records, "E34", x="step", y=field)
    bodies = _fences(source)
    assert len(bodies) == 3
    for body, run in zip(bodies, RUNS, strict=True):
        spec = dw.figure_fence_spec(body)
        trace, = spec["data"]
        history = records[("E34", run)]
        assert trace["name"] == run
        assert trace["x"] == [row["step"] for row in history]
        assert trace["y"] == [row[field] for row in history]
        assert spec["layout"]["xaxis"]["title"]["text"] == "step"
        assert spec["layout"]["yaxis"]["title"]["text"] == field
    return source


def _images(bp, html):
    return [node.attributes["src"] for node in bp.HtmlTree(html).css("figure.dragowing-figure img")]


def _observe(bp, html, expected):
    report = bp.references.observe(html)
    assert report["complete"], report
    assert not report["counts"].get("duplicate_id", 0), report
    assert not report["counts"].get("invalid_id", 0), report
    assert _images(bp, html) == expected
    assert not bp.HtmlTree(html).css("code.language-dragowing-figure")


def _document(dw, source, theme):
    import ascii_artist
    import markdown
    from pswlib import render_market as market

    return market.render_document(source, markdown=markdown, ascii_artist=ascii_artist,
                                  dragowing=dw, theme=theme, title="E34")


def _assert_external_replay(tmp_path):
    with pytest.MonkeyPatch.context() as monkeypatch:
        dw, bp, records = _replay(tmp_path, monkeypatch)
        _assert_external_document(dw, bp, records)


def _assert_external_document(dw, bp, records):
    # Every numerical column, not only the two displayed in the public note.
    row = records[("E34", RUNS[0])][0]
    fields = sorted(set(row) - {"id", "slug", "run", "step"})
    generated = {field: _series(dw, records, field) for field in fields}
    source = DOC.read_text(encoding="utf-8")
    published = [body for body in _fences(source) if json.loads(body)["kind"] == "series"]
    assert published == [body for field in PUBLISHED_FIELDS for body in _fences(generated[field])]
    # Check both the existing note and the remaining electron/charge projections.
    extra = "\n".join(generated[field] for field in FIELDS if field not in PUBLISHED_FIELDS)
    for text in (source, extra):
        expected = [src for body in _fences(text) for src in _images(bp, dw.figure_fence_html(body))]
        assert len(expected) == len(_fences(text))
        for theme in THEMES:
            _observe(bp, _document(dw, text, theme), expected)


def test_e34_actual_jsonl_and_rich_markdown(tmp_path, monkeypatch):
    # The historical flow checkout and the current Portfolio vendor can bind the
    # same canonical CLI module name to different source files. Run the actual
    # historical replay in a fresh interpreter; keep the vendored projection in
    # this test worker. A failed child still fails this same JUnit testcase.
    result = subprocess.run(
        [sys.executable, "-c",
         "import runpy, sys; from pathlib import Path; "
         "runpy.run_path(sys.argv[1])['_assert_external_replay'](Path(sys.argv[2]))",
         str(Path(__file__).resolve()), str(tmp_path)],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    source = DOC.read_text(encoding="utf-8")
    bp = _module("portfolio_e34_blueprobe", BLUE, monkeypatch)
    # Portfolio's existing static rich Markdown path must also accept the note
    # using its locked vendored renderer, without a special page or converter.
    rich = _module("portfolio_e34_rich_markdown", ROOT / "tools/rich_markdown.py", monkeypatch)
    fragment = rich.render_fragment(source, build_time={})
    assert len(_images(bp, fragment)) == len(_fences(source))
    assert not bp.HtmlTree(fragment).css("code.language-dragowing-figure")


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None,
                    reason="requires the existing browser lane")
@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("width", (320, 1280))
def test_e34_render_market_browser(replay, tmp_path, theme, width):
    # Each combination runs independently even when a different case fails.
    import playwright.sync_api as sync
    from btk import serve_static
    from btklib.platform_adapter import assert_in_view, horizontal_scroll_checkpoint, layout_checkpoint
    import pysaiyanweboo as ui

    assert theme in ui.PARTS_THEMES, theme

    dw, bp, _ = replay
    source = DOC.read_text(encoding="utf-8")
    expected = [src for body in _fences(source) for src in _images(bp, dw.figure_fence_html(body))]
    assert len(expected) == 7  # existing schematic plus six observed series
    (tmp_path / "note.html").write_text(_document(dw, source, theme), encoding="utf-8")
    evidence = ROOT / "test-results" / "e34"
    evidence.mkdir(parents=True, exist_ok=True)
    case = f"{theme}-{width}"
    with serve_static(tmp_path) as origin, sync.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            with browser.new_context(viewport={"width": width, "height": 900}) as context:
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                assert page.goto(origin + "/note.html").ok
                assert page.locator("body").get_attribute("data-ui-theme") == theme
                # This is an existing Markdown document, not a separate public route.
                # Check its authored emoji/title through the actual rendered heading.
                heading = page.get_by_role("heading", level=1,
                                           name=source.splitlines()[0].removeprefix("# "), exact=True)
                sync.expect(heading).to_be_visible()
                assert_in_view(heading, page)
                figures = page.locator("figure.dragowing-figure")
                sync.expect(figures).to_have_count(len(expected))
                page.wait_for_function("""() => [...document.querySelectorAll(
                    'figure.dragowing-figure img')].every(img => img.complete && img.naturalWidth > 0)""")
                _observe(bp, page.content(), expected)
                # Preserve the real layout even on failure; distinguish an
                # intentionally scrolling figure from root-document overflow.
                layout = page.evaluate("""() => ({
                    viewport: innerWidth,
                    documentWidth: document.documentElement.scrollWidth,
                    blocks: [...document.querySelectorAll('main > *')].map(e => ({
                        tag: e.tagName, className: e.getAttribute('class'),
                        right: e.getBoundingClientRect().right,
                        width: e.clientWidth, extent: e.scrollWidth,
                        overflowX: getComputedStyle(e).overflowX
                    }))
                })""")
                # BTK owns the root-overflow and visible geometry verdict.
                layout["checkpoint"] = layout_checkpoint(page, ["main h1"], duration_ms=100, targets=[])
                # BTK's common checkpoint is deliberately horizontal: a long
                # figure may exceed the viewport height without being clipped.
                layout["figures"] = [
                    horizontal_scroll_checkpoint(figure, require_scroll=(width == 320))
                    for figure in figures.all()
                ]
                (evidence / (case + ".json")).write_text(
                    json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                page.screenshot(path=str(evidence / (case + ".png")), full_page=True)
                assert layout["checkpoint"]["ok"], layout
                assert all(state["ok"] for state in layout["figures"]), layout
                assert not errors, errors
        finally:
            browser.close()
