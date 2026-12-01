"""🌊 flow_lab.py（流れの実験室の 🐍）を CPython で: FFSS の moniac_engine と DRAgoWing の graph_figure の隣で、ページと同じ呼び方。

🏛️ 実験台も 🧠 概念も同じ槽と管: 総量は ⚖️ ±0、🎛 つまみで変えても、2D / 3D でも同じ。CI は .test-deps/flow/ に checkout する。
"""
import importlib
import json
import random
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPS = [ROOT / ".test-deps" / "flow" / name for name in ("FluidFullSpeedSimulation", "DRAgoWing")]   # shared with recording and tool staging
pytestmark = pytest.mark.skipif(not all((d / ".git").exists() for d in DEPS),
                                reason="🌊 needs the FFSS and DRAgoWing checkouts CI makes in .test-deps/flow")
FIXTURE = Path(__file__).parent / "fixtures" / "onto_knowledge_flow.ttl"


@pytest.fixture()
def lab(monkeypatch):
    for path in (ROOT / "scripts", *DEPS):
        monkeypatch.syspath_prepend(str(path))
    for name in ("flow_lab", "moniac_engine", "fixedq", "fluids", "dragowing"):
        sys.modules.pop(name, None)
    return importlib.import_module("flow_lab")


def presets():
    """The page's own presets, as render_flow writes them into the page."""
    import pysaiyanweboo as ui
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pages as pages
    page = pages.render_flow(ui)["tools/#flow"].decode()
    config = page.partition('<script type="application/json" data-pylab-config>')[2].partition("</script>")[0]
    return json.loads(config)


def tries(seed, n=3):
    """試す値は A×10^-N（A・N は乱数）。"""
    rng = random.Random(seed)
    return [round(rng.uniform(1, 9.9), 2) * 10 ** -rng.randint(-1, 1) for _ in range(n)]


def test_the_bench_keeps_every_drop(lab):
    bench = presets()["presets"][0]
    assert bench["label"] == "💧 水"
    view = json.loads(lab.load(bench["text"]))
    assert [label for _, label in view["items"]] == ["供給槽", "観察槽", "回収槽"] and view["status"].endswith("⚖️ ±0")
    assert [(k["label"], k["value"]) for k in view["knobs"]] == [("入口 rate", 5), ("出口 rate", 2)]
    for _ in range(3):
        view = json.loads(lab.tick())
    assert "⏱ 3 " in view["status"] and "Σ 100 L" in view["status"]
    assert view["figures"][0]["data"][1]["customdata"] == [85.0, 11.0, 4.0]   # 🚰 出口はステップの初めの観察槽から（FFSS のポンプ）
    for rate in tries(1):                                                           # 🎛 流しながら変えても ⚖️ ±0
        view = json.loads(lab.retune(view["knobs"][1]["index"], rate))
        view = json.loads(lab.tick(5))
        assert view["status"].endswith("⚖️ ±0") and "Σ 100 L" in view["status"]
    view = json.loads(lab.stimulate("観察槽"))
    assert "Σ 101 L" in view["status"] and view["status"].endswith("⚖️ ±0")          # ⚡ 足した分だけ
    assert "f:rate" in view["text"] and json.loads(lab.reset())["status"].startswith("⏱ 0 ")


def test_concepts_diffuse_in_2d_and_3d(lab):
    concepts = next(p for p in presets()["presets"] if p["label"] == "🧠 概念")
    view = json.loads(lab.load(concepts["text"]))
    assert [label for _, label in view["items"]] == ["雨", "川", "海", "田", "雲"] and [k["label"] for k in view["knobs"]] == ["関連 tau"]
    flat = view["figures"][0]["data"][1]
    deep = json.loads(lab.view(3))["figures"][0]["data"][1]
    assert flat["type"] == "scatter" and deep["type"] == "scatter3d"
    view = json.loads(lab.tick(30))
    assert json.loads(lab.view())["figures"][0]["data"][1]["type"] == "scatter3d"        # 👀 3D のまま
    values = view["figures"][0]["data"][1]["customdata"]
    assert abs(sum(values) - 1) < 1e-12 and max(values) - min(values) < 0.05 and view["status"].endswith("⚖️ ±0")
    assert json.loads(lab.pick(7)) == json.loads(lab.pick(7))
    assert "📌 label = あめ" in json.loads(lab.view(2, "urn:example:雨"))["details"]


def test_onto_turtle_as_it_is(lab):
    """A semantic predicate only carries volume after an explicit declaration."""
    text = FIXTURE.read_text(encoding="utf-8")
    inert = json.loads(lab.load(text))
    assert [label for _, label in inert["items"]] == ["A"] and "0 管" in inert["status"]
    assert "urn:example:related" in inert["details"]
    view = json.loads(lab.load(text + '\nex:related f:direction "forward" ; f:tau 2 .'))
    assert [label for _, label in view["items"]] == ["A", "B", "C"] and "3 管" in view["status"]
    details = view["details"]
    assert "概念A@ja" in details and "二行の\nノート" in details
    assert "12.5^^<http://www.w3.org/2001/XMLSchema#decimal>" in details
    view = json.loads(lab.tick(40))
    assert view["status"].endswith("⚖️ ±0")
    assert view["figures"][0]["data"][1]["customdata"][2] > 3.9


def test_onto_exchange_roundtrip(lab, monkeypatch, tmp_path):
    """Replay ONTO's named RDF data through its own reader and the published lab API."""
    onto = ROOT / ".test-deps/flow/ONTO"
    if not onto.is_dir():
        pytest.skip("requires ONTO exchange checkout")
    rdf = pytest.importorskip("rdflib")
    monkeypatch.syspath_prepend(str(onto))
    import ontology

    corpus = json.loads((onto / "examples/rdf-statements.json").read_text(encoding="utf-8"))["triples"]
    ttl = tmp_path / "corpus.ttl"
    ttl.write_text("\n".join(" ".join(row) + " ." for row in corpus) + """
<urn:a> a <urn:Class> ; <urn:ffss:field:volume> 3 .
<urn:ffss:link> <urn:ffss:field:tau> "2.0"^^<http://www.w3.org/2001/XMLSchema#decimal> .
<urn:forward> <urn:ffss:field:direction> "forward" .
<urn:a> <urn:forward> <urn:c> .
""", encoding="utf-8")
    graph = ontology.read_graph(ttl)
    view = json.loads(lab.load(graph.serialize(format="turtle")))
    assert {value for value, _ in view["items"]} == {"urn:a", "urn:c"} and "1 管" in view["status"]
    assert ontology.statements(rdf.Graph().parse(data=view["text"], format="turtle")) == ontology.statements(graph)
    tuned = json.loads(lab.retune(view["knobs"][0]["index"], .25))
    saved = rdf.Graph().parse(data=tuned["text"], format="turtle")
    tau = saved.value(rdf.URIRef("urn:ffss:link"), rdf.URIRef("urn:ffss:field:tau"))
    assert tau.datatype == rdf.XSD.decimal and float(tau) == .25
    for dims in (2, 3):
        assert json.loads(lab.view(dims))["figures"][0]["data"][0]["type"] == ("scatter" if dims == 2 else "scatter3d")
    net = lab._lab["net"]
    total = net.total_q()
    for _ in range(20):
        lab.tick()
        assert net.total_q() == total
    assert net.nodes["urn:c"]["v"] > 0
    lab.stimulate("urn:c")
    upstream = net.nodes["urn:a"]["v"]
    lab.tick()
    assert lab._lab["net"].nodes["urn:a"]["v"] <= upstream


def test_procedure_preset_uses_only_declared_flow(lab):
    path = ROOT / ".test-deps/flow/ONTO/examples/procedure-guide/housing-contract.json"
    if not path.exists():
        pytest.skip("requires ONTO procedure-guide checkout")
    case = json.loads(path.read_text(encoding="utf-8"))
    result = subprocess.run([sys.executable, "-S", str(ROOT / "scripts/onto_flow.py"), str(DEPS[0]), str(path)],
                            check=True, capture_output=True, text=True)
    view = json.loads(lab.load(result.stdout))
    net = lab._lab["net"]
    base = "urn:onto:procedure:" + case["case_id"] + ":"
    edges = [(base + e["source"], base + e["target"]) for e in case["edges"] if e["relation"] == "precedes"]
    assert [(link["src"], link["dst"]) for link in net.links] == edges
    assert {value for value, _ in view["items"]} == {endpoint for edge in edges for endpoint in edge}
    assert "@ja" in view["details"] and "supported_by" in view["details"]
    assert "⚖️ ±0" in json.loads(lab.tick(40))["status"]


def test_ffss_circuits_as_recorded(lab):
    """🏛️ 💴🪙⛏️ は公開時と同じく FFSS の export_ttl から。番号だけの管のつまみは 槽→槽 で名乗り、遅れの管があっても ⚖️ ±0。"""
    import fluidfullspeedsimulation as ffss
    for kind, hub in ffss.HUB_FLOWS.items():
        view = json.loads(lab.load(ffss.export_ttl(kind) + f'<urn:ffss:spec> <urn:ffss:field:unit> "{hub["unit"]}" .\n'))
        labels = [k["label"] for k in view["knobs"]]
        assert labels and all("→" in label for label in labels) and len(set(labels)) == len(labels), labels
        for value in tries(5):
            view = json.loads(lab.retune(view["knobs"][1]["index"], value))
            view = json.loads(lab.tick(2))
        assert view["status"].endswith("⚖️ ±0") and f' {hub["unit"]} ' in view["status"], view["status"]


REGISTRY = ROOT / ".test-deps/flow/ONTO/examples/variables.ttl"   # 🎚 ONTO's registered variables (ε)


def test_onto_epsilon_moves_inside_its_range(lab):
    """🎚 ONTO に登録した ε をそのまま読み、弁の τ に名指しする。つまみ 1 つで値域の中を動かせ、外は断る。中継に残る量 = 入口 × ε。"""
    if not REGISTRY.is_file():
        pytest.skip("requires ONTO's registered variables")
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pages as pages
    view = json.loads(lab.load(REGISTRY.read_text(encoding="utf-8") + pages.FLOW_EPSILON))
    knob, low, high = view["knobs"][-3:]                                              # 🎚 値・下限・上限
    assert (knob["label"], knob["value"], knob["max"]) == ("ε (0, 0.01]", 1e-9, 0.01) and "min" not in knob   # 0 は含まない: Python が断る
    assert [(k["label"], k["value"]) for k in (low, high)] == [("ε ⬇ 下限（含まない）", 0), ("ε ⬆ 上限", 0.01)]
    assert [label for _, label in view["items"]] == ["供給槽", "中継", "回収槽"]
    rng = random.Random(7)
    for eps in [round(rng.uniform(1, 9.99), 2) * 10.0 ** -rng.randint(3, 307) for _ in range(5)] + [5e-324, 1e-2]:   # A×10^-N、最小の正数、上の端
        view = json.loads(lab.retune(knob["index"], eps))
        assert view["status"].endswith("⚖️ ±0")
        lab.reset()  # Each steady-flow comparison needs a supply tank that has not run dry.
        view = json.loads(lab.tick(3))
        relay = view["figures"][0]["data"][1]["customdata"][1]
        assert abs(relay - 5 * eps) <= 1e-13 + 5e-6 * eps, (eps, relay)                 # ⏳ 滞留 = 流量 × τ
        assert view["status"].endswith("⚖️ ±0") and "Σ 100 L" in view["status"] and view["knobs"][-3]["value"] == eps
    for outside in (0, 0.5, -1e-3):
        with pytest.raises(ValueError, match="値域"):
            lab.retune(knob["index"], outside)
    assert json.loads(lab.view())["knobs"][-3]["value"] == 1e-2                         # 断られた値は入らない
    assert '"0.01"^^<http://www.w3.org/2001/XMLSchema#double>' in json.loads(lab.view())["text"]
    with pytest.raises(ValueError, match=r"値域 \(0, 0\.001\] の外"):                    # ⬆ 上限を下げると今の値（0.01）が外に出る: 断る
        lab.retune(high["index"], 1e-3)
    json.loads(lab.retune(knob["index"], 2e-4))
    view = json.loads(lab.retune(high["index"], 1e-3))                                  # 🎚 値域そのものも動かせる: 上限、下限
    view = json.loads(lab.retune(low["index"], 1e-6))
    assert [(k["label"], k["value"]) for k in view["knobs"][-3:]] == [("ε (1e-06, 0.001]", 2e-4), ("ε ⬇ 下限（含まない）", 1e-6), ("ε ⬆ 上限", 1e-3)]
    assert view["knobs"][-3]["max"] == 1e-3 and view["status"].endswith("⚖️ ±0")
    for outside in (1e-6, 5e-3):
        with pytest.raises(ValueError, match="値域"):
            lab.retune(knob["index"], outside)


def test_any_variable_is_a_symbol_the_coefficients_share(lab):
    """🎚 ε に限らない: 任意の変数 x を下限・上限つきで宣言し、2 本の管の rate が名指しすると、つまみ 1 つで両方が動く。"""
    view = json.loads(lab.load(
        "@prefix f: <urn:ffss:field:> .\n@prefix sh: <http://www.w3.org/ns/shacl#> .\n@prefix ex: <urn:example:> .\n"
        "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n@prefix tank: <urn:ffss:tank:> .\n@prefix link: <urn:ffss:link:> .\n"
        "ex:x rdf:value 2 ; sh:minInclusive 1 ; sh:maxInclusive 8 .\n<urn:ffss:spec> f:dt 1 ; f:unit \"L\" .\ntank:源 f:volume 100 .\n"
        "link:左 f:law \"pump\" ; f:src tank:源 ; f:dst tank:左槽 ; f:rate ex:x .\n"
        "link:右 f:law \"pump\" ; f:src tank:源 ; f:dst tank:右槽 ; f:rate ex:x .\n"))
    assert view["knobs"] == [{"index": view["knobs"][0]["index"], "label": "x [1, 8]", "value": 2, "min": 1, "max": 8},
                             {"index": view["knobs"][1]["index"], "label": "x ⬇ 下限", "value": 1},
                             {"index": view["knobs"][2]["index"], "label": "x ⬆ 上限", "value": 8}]      # 管の rate は変数の名指しなので、つまみは x だけ
    assert json.loads(lab.tick(3))["figures"][0]["data"][1]["customdata"] == [88.0, 6.0, 6.0]
    json.loads(lab.retune(view["knobs"][0]["index"], 4.5))                               # 1 か所を動かすと、名指ししている 2 本とも
    view = json.loads(lab.tick(2))
    assert view["figures"][0]["data"][1]["customdata"] == [70.0, 15.0, 15.0] and view["status"].endswith("⚖️ ±0")
    for outside in (0.5, 9):
        with pytest.raises(ValueError, match=r"値域 \[1, 8\] の外"):
            lab.retune(view["knobs"][0]["index"], outside)


@pytest.mark.parametrize("used", [True, False])
def test_invalid_registered_variable_edits_preserve_the_experiment(lab, used):
    """An invalid edit keeps the definition, knobs, time and conserved volumes, even for an unused registered variable."""
    if not REGISTRY.is_file():
        pytest.skip("requires ONTO's registered variables")
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pages as pages
    circuit = pages.FLOW_EPSILON if used else presets()["presets"][0]["text"]
    lab.load(REGISTRY.read_text(encoding="utf-8") + circuit)
    before = json.loads(lab.tick(3))
    value, lower, upper = before["knobs"][-3:]
    for knob in (value, lower, upper):
        for nonfinite in (float("nan"), float("inf"), -float("inf")):
            with pytest.raises(ValueError, match="有限"):
                lab.retune(knob["index"], nonfinite)
            assert json.loads(lab.view()) == before
    for knob, outside in ((value, 0), (lower, 0.02), (upper, 0), (upper, -1)):
        with pytest.raises(ValueError, match="値域"):
            lab.retune(knob["index"], outside)
        assert json.loads(lab.view()) == before
    after = json.loads(lab.tick())
    assert after["status"].startswith("⏱ 4 ") and after["status"].endswith("⚖️ ±0")


def test_unreadable_definitions_say_why(lab):
    for text, why in (("<urn:a> <urn:r> [ <urn:p> 1 ] .", "空白ノード"), ("ex:A ex:r ex:B .", "未定義の接頭辞"),
                      ("<urn:ffss:link:x> <urn:ffss:field:law> \"pump\" .", "law・src・dst")):
        with pytest.raises(ValueError, match=why):
            lab.load(text)


def test_lab_in_chromium_with_pyodide_and_a_gif(tmp_path):
    """🌊 In Chromium, Pyodide runs flow_lab.py beside FFSS's engine and DRAgoWing (as the page does at deploy): ⏭ the bench,
    🎛 a knob while it flows, ⚡, 🧊 3D, then 🧠 concepts flowing on ▶️. Pyodide and plotly.js come from jsDelivr; CHAT_MIRROR=DIR
    serves them from DIR/pyodide/ and DIR/plotly/plotly.min.js. Frames go to test-results/flow/flow-lab-<UTC>.gif."""
    sync_api = pytest.importorskip("playwright.sync_api")
    ui = pytest.importorskip("pysaiyanweboo")
    import base64, functools, os, threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pages as pages

    site = tmp_path / "site"
    (site / "tools").mkdir(parents=True)
    (site / pages.FLOW).mkdir(parents=True)
    python = {name: (DEPS[0] / name).read_text(encoding="utf-8") for name in ("moniac_engine.py", "fixedq.py", "fluids.py")}
    python |= {"dragowing.py": (DEPS[1] / "dragowing.py").read_text(encoding="utf-8"),
               "flow_lab.py": (ROOT / "scripts/flow_lab.py").read_text(encoding="utf-8")}
    (site / pages.FLOW / pages.FLOW_PYTHON).write_text(json.dumps(python, ensure_ascii=False), encoding="utf-8")
    recorded = [{"label": "🎚 ONTO ε の弁", "ttl": REGISTRY.read_text(encoding="utf-8") + pages.FLOW_EPSILON}] if REGISTRY.is_file() else []
    (site / pages.FLOW / "receipt.json").write_text(json.dumps({"schema": "flow-lab/3", "python": sorted(python), "presets": recorded}), encoding="utf-8")
    (site / "tools/flow.html").write_bytes(pages.render_flow(ui, site)["tools/#flow"])
    ui.write_js(site / "tools/vendor/web-ui")                                  # 🧵 workerClient, as the shell serves it
    config = presets()
    mirror = Path(os.environ["CHAT_MIRROR"]) if os.environ.get("CHAT_MIRROR") else None
    kinds = {".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm", ".json": "application/json"}
    plotly_requests = 0

    def route(r):
        nonlocal plotly_requests
        url = r.request.url
        if url == config["plotly"]:
            plotly_requests += 1
            if plotly_requests == 1:
                return r.abort("failed")  # First load fails before Pyodide starts. Explicit Apply must fetch again.
        if not mirror:
            return r.continue_()
        if url.startswith(config["pyodide"]):
            name = url[len(config["pyodide"]):].split("?")[0]
            return r.fulfill(path=str(mirror / "pyodide" / name), headers={"content-type": kinds.get(Path(name).suffix, "application/octet-stream"),
                                                                           "access-control-allow-origin": "*"})   # 🧵 fetched from the worker
        if url == config["plotly"]:
            return r.fulfill(path=str(mirror / "plotly" / "plotly.min.js"), headers={"content-type": "text/javascript"})
        return r.abort()

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    frames, errors = [], []
    try:
        with sync_api.sync_playwright() as playwright:
            try:
                browser = ui.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f"Chromium is not installed: {exc}")
            context = browser.new_context(viewport={"width": 640, "height": 960})
            context.route(lambda url: url.startswith("https://"), route)
            context.route(f"**/{pages.FLOW_PYTHON}", lambda r: r.abort("failed"), times=1)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{server.server_port}/tools/flow.html")
            root = page.locator("[data-ui-pylab]")
            apply = page.locator("[data-pylab-load]")
            notice = page.locator("[data-pylab-status]")
            sync_api.expect(notice).to_contain_text("plotly.js")
            assert root.get_attribute("data-pylab-ready") is None and not page.workers
            page.locator("details").filter(has=page.locator("[data-pylab-text]")).locator("summary").click()
            sync_api.expect(apply).to_be_enabled()
            apply.click()
            # The first Python source fetch fails inside a real Worker. No controls may advance that experiment.
            sync_api.expect(notice).to_contain_text("Failed to fetch", timeout=60_000)
            assert root.get_attribute("data-pylab-ready") is None
            sync_api.expect(page.locator("[data-pylab-step]")).to_be_disabled()
            apply.click()
            page.wait_for_selector("[data-ui-pylab][data-pylab-ready]", state="attached", timeout=180_000)
            assert plotly_requests == 2
            page.locator("details").filter(has=page.locator("[data-pylab-text]")).locator("summary").click()
            idle = lambda: page.wait_for_selector('[data-ui-pylab][aria-busy="false"]', state="attached", timeout=30_000)
            status = lambda: idle() and page.locator("[data-pylab-status]").text_content()           # 🧵 after the worker answered
            shot = lambda caption: frames.append((page.locator("#workbench").screenshot(), caption))
            assert status().startswith("⏱ 0 ") and "Σ 100 L" in status() and status().endswith("⚖️ ±0"), status()
            shot("🏛️ 💧 " + status())
            for _ in range(3):
                page.click("[data-pylab-step]")
            assert status().startswith("⏱ 3 "), status()
            shot("⏭ ×3 · " + status())
            knob = page.locator("[data-pylab-knobs] input").nth(1)                       # 🎛 出口 rate
            knob.fill("4")
            knob.dispatch_event("change")
            page.click("[data-pylab-step]")
            assert status().startswith("⏱ 4 ") and "Σ 100 L" in status() and status().endswith("⚖️ ±0"), status()
            assert "f:rate 4" in page.input_value("[data-pylab-text]")                     # 📜 the definition follows the knob
            shot("🎛 出口 rate 4 · " + status())
            page.select_option("[data-pylab-item]", label="観察槽")
            page.click("[data-pylab-stimulate]")
            assert "Σ 101 L" in status(), status()
            page.click("[data-pylab-dims]")
            page.wait_for_function('() => document.querySelector("[data-pylab-figures]").firstChild?.data?.[1]?.type === "scatter3d"')
            shot("⚡ 観察槽 · 🧊 3D · " + status())
            page.select_option("[data-pylab-preset]", label="🧠 概念")
            page.wait_for_function('() => document.querySelector("[data-pylab-status]").textContent.includes("5 槽")')
            page.click("[data-pylab-run]")
            page.wait_for_function('() => document.querySelector("[data-pylab-status]").textContent.startsWith("⏱ 2 ")', timeout=10_000)
            page.click("[data-pylab-run]")
            assert status().endswith("⚖️ ±0") and page.locator("[data-pylab-run]").text_content() == "▶️ 開始", status()
            shot("🧠 ▶️ · " + status())
            page.click("[data-pylab-dims]")
            page.wait_for_function('() => document.querySelector("[data-pylab-figures]").firstChild?.data?.[1]?.type === "scatter"')
            shot("🧠 🗺 2D · " + status())
            ttl = FIXTURE.read_text(encoding="utf-8") + '\nex:related f:direction "forward" ; f:tau 2 .'
            page.locator("details").filter(has=page.locator("[data-pylab-text]")).locator("summary").click()
            page.fill("[data-pylab-text]", ttl)
            page.click("[data-pylab-load]")
            assert "3 管" in status()
            assert "@ja" in page.input_value("[data-pylab-text]")
            page.click("[data-pylab-step]")
            assert status().endswith("⚖️ ±0")
            if recorded:                                                              # 🎚 ε: a knob with a range
                page.select_option("[data-pylab-preset]", label="🎚 ONTO ε の弁")
                page.wait_for_function('() => document.querySelector("[data-pylab-status]").textContent.includes("Σ 100 L")')
                assert status().startswith("⏱ 0 ")
                epsilon = page.locator("[data-pylab-knobs] label").filter(has_text="ε (0, 0.01]").locator("input")
                assert epsilon.get_attribute("max") == "0.01" and epsilon.get_attribute("min") is None and epsilon.input_value() == "1e-9"
                epsilon.fill("5e-324")  # The smallest positive float also crosses the real JS/Pyodide boundary unchanged.
                epsilon.dispatch_event("change")
                page.click("[data-pylab-step]")
                assert status().startswith("⏱ 1 ") and "Σ 100 L" in status() and status().endswith("⚖️ ±0")
                assert epsilon.input_value() == "5e-324" and '"5e-324"' in page.input_value("[data-pylab-text]")
                page.click("[data-pylab-reset]")
                assert status().startswith("⏱ 0 ")
                epsilon.fill("0.001")
                epsilon.dispatch_event("change")
                page.click("[data-pylab-step]")
                assert status().startswith("⏱ 1 ") and status().endswith("⚖️ ±0") and '"0.001"' in page.input_value("[data-pylab-text]")
                epsilon.fill("0.5")                                                   # above the range: the browser refuses, nothing is asked
                epsilon.dispatch_event("change")
                assert status().startswith("⏱ 1 ") and '"0.001"' in page.input_value("[data-pylab-text]")
                epsilon.fill("0")                                                     # the open end: Python refuses, the knob goes back
                epsilon.dispatch_event("change")
                assert "値域 (0, 0.01] の外" in status() and epsilon.input_value() == "0.001"
                upper = page.locator("[data-pylab-knobs] label").filter(has_text="ε ⬆ 上限").locator("input")
                upper.fill("0.005")                                                   # ⬆ the range itself moves: the value's knob follows
                upper.dispatch_event("change")
                page.wait_for_function('() => [...document.querySelectorAll("[data-pylab-knobs] label")].some(l => l.textContent.includes("ε (0, 0.005]"))')
                epsilon = page.locator("[data-pylab-knobs] label").filter(has_text="ε (0, 0.005]").locator("input")
                assert epsilon.get_attribute("max") == "0.005" and epsilon.input_value() == "0.001"
                lower = page.locator("[data-pylab-knobs] label").filter(has_text="ε ⬇ 下限（含まない）").locator("input")
                lower.fill("0.0005")
                lower.dispatch_event("change")
                page.wait_for_function('() => [...document.querySelectorAll("[data-pylab-knobs] label")].some(l => l.textContent.includes("ε (0.0005, 0.005]"))')
                epsilon = page.locator("[data-pylab-knobs] label").filter(has_text="ε (0.0005, 0.005]").locator("input")
                epsilon.fill("0.0005")
                epsilon.dispatch_event("change")
                assert "値域 (0.0005, 0.005] の外" in status() and epsilon.input_value() == "0.001"
                upper.fill("0.0004")  # An upper bound below the lower bound is rejected without replacing the range.
                upper.dispatch_event("change")
                assert "値域" in status() and upper.input_value() == "0.005" and epsilon.input_value() == "0.001"
                page.click("[data-pylab-step]")
                assert status().startswith("⏱ 2 ") and status().endswith("⚖️ ±0")
                shot("🎚 ε 0.001 · ⬇ 0.0005 · ⬆ 0.005 · " + status())
            page.click("[data-pylab-dims]")
            page.wait_for_function('() => document.querySelector("[data-pylab-figures]").firstChild?.data?.[1]?.type === "scatter3d"')
            # The browser's page lifecycle loses the Python state. Returning needs an explicit new experiment.
            page.evaluate('dispatchEvent(new PageTransitionEvent("pagehide", {persisted: true}))')
            page.evaluate('dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true}))')
            assert page.locator("[data-pylab-step]").is_disabled() and page.locator("[data-pylab-item]").is_disabled()
            assert page.locator("[data-pylab-knobs] input").first.is_disabled()
            assert "「適用」" in status() and "最初から" in status()
            assert page.locator("[data-ui-pylab]").get_attribute("data-pylab-ready") is None
            page.click("[data-pylab-load]")
            page.wait_for_selector("[data-ui-pylab][data-pylab-ready]", state="attached", timeout=180_000)
            assert status().startswith("⏱ 0 ") and page.locator("[data-pylab-dims]").get_attribute("aria-pressed") == "false"
            assert page.evaluate('document.querySelector("[data-pylab-figures]").firstChild.data[1].type') == "scatter"
            page.click("[data-pylab-step]")
            assert status().startswith("⏱ 1 ") and status().endswith("⚖️ ±0")
            assert errors == [], errors
            recorder = browser.new_page()
            recorder.set_content(ui.gif_recorder_document())
            recorder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 640, "height": 960, "caption": 32})
            recorder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption,
                                                           "ok": True, "delay": 1200} for png, caption in frames])
            gif = base64.b64decode(recorder.evaluate("() => rec.encodeBase64({})")["gif"])
            browser.close()
    finally:
        server.shutdown()
    target = ui.gif_targets(ROOT / "test-results" / "flow", ["flow-lab"], run_details=["timestamp"])
    target["flow-lab"].write_bytes(gif)
    assert gif[:6] == b"GIF89a"
