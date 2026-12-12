"""🌊 flow_lab.py（4次元ポケットの流体・循環専門部品）を CPython で: FFSS の moniac_engine と DRAgoWing の graph_figure の隣で、ページと同じ呼び方。

🏛️ 実験台も 🧠 概念も同じ槽と管: 総量は ⚖️ ±0、🎛 つまみで変えても、2D / 3D でも同じ。CI は .test-deps/flow/ に checkout する。
"""
import hashlib
import importlib
import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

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
    for name in ("flow_lab", "fluidlib.moniac_engine", "fluidlib.fixedq", "fluidlib.fluids", "fluidlib", "dragowing"):
        sys.modules.pop(name, None)
    return importlib.import_module("flow_lab")


def presets():
    """The page's own presets, as render_flow writes them into the page."""
    import pysaiyanweboo as ui
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pages as pages
    page = pages.render_flow(ui)["tools/#simulation"].decode()
    config = page.partition('<script type="application/json" data-pylab-config>')[2].partition("</script>")[0]
    return json.loads(config)


def tries(seed, n=3):
    """試す値は A×10^-N（A・N は乱数）。"""
    rng = random.Random(seed)
    return [round(rng.uniform(1, 9.9), 2) * 10 ** -rng.randint(-1, 1) for _ in range(n)]


BANK_TTL = """
@prefix f: <urn:ffss:field:> .
@prefix t: <urn:ffss:tank:> .
@prefix l: <urn:ffss:link:> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<urn:ffss:spec> f:dt 1 ; f:title "銀行" ; f:unit "円" .
t:central f:volume 12 ; rdfs:label "Central bank"@en, "中央銀行"@ja .
t:a f:volume 0 ; rdfs:label "メガバンクA" .
t:b f:volume 0 ; rdfs:label "メガバンクB" .
t:c f:volume 0 ; rdfs:label "メガバンクC" .
l:1 f:law "pump" ; f:src t:central ; f:dst t:a ; f:rate 2 .
l:2 f:law "pump" ; f:src t:central ; f:dst t:b ; f:rate 0 .
l:3 f:law "pump" ; f:src t:b ; f:dst t:c ; f:rate 3 .
"""
BANK_LABELS = ["中央銀行", "メガバンクA", "メガバンクB", "メガバンクC"]


def node_trace(view):
    return next(trace for trace in view["figures"][0]["data"] if "ids" in trace)


def edge_colors(view):
    return {i: trace["line"]["color"]
            for trace in view["figures"][0]["data"] if trace["mode"] == "lines"
            for i in trace["meta"]["edge_indices"]}


def test_nephron_markdown_curves_replay_in_the_flow_lab(lab):
    from fluidlib.moniac_engine import spec_ttl
    from markdown import extract_code_blocks
    from project_pages import _front_module, nephron_flow_cases

    source = (ROOT / "docs/nephron-filtration.md").read_text(encoding="utf-8")
    codec = _front_module()._rich_markdown()._toon_codec()
    figures = [codec.loads(block["code"], strict=True) for block in extract_code_blocks(source) if block["info"] == "toon"]
    comparison, = (figure["multi-series"] for figure in figures if "multi-series" in figure)
    traces = []
    for case, published in zip(nephron_flow_cases(), comparison["series"], strict=True):
        spec = case["spec"] | {"title": case["label"], "unit": case["unit"]}
        view = json.loads(lab.load(spec_ttl(spec, node_labels=case["node_labels"])))
        assert published["name"] == case["label"]
        assert view["status"].endswith("⚖️ ±0")
        for _ in published["x"][1:]:
            view = json.loads(lab.tick())
            assert view["status"].endswith("⚖️ ±0")
        series, = (trace for trace in view["figures"][1]["data"] if trace["name"] == case["node_labels"]["outlet"])
        assert series["x"] == published["x"]
        assert [round(value, 3) for value in series["y"]] == published["y"]
        traces.append(series["y"])
    immediate, half, delayed = traces
    assert immediate[1] > 0 and delayed[:4] == [0, 0, 0, 0]
    assert delayed[3:] == pytest.approx(immediate[:-3], abs=1e-10)
    assert half == pytest.approx([(a + b) / 2 for a, b in zip(immediate, delayed, strict=True)], abs=1e-10)


def test_declared_bank_labels_and_actual_flow_are_independent(lab):
    initial = json.loads(lab.load(BANK_TTL))
    assert node_trace(initial)["ids"] == ["central", "a", "b", "c"]
    assert node_trace(initial)["text"] == BANK_LABELS
    assert [row[1] for row in initial["items"]] == BANK_LABELS
    assert edge_colors(initial) == {0: "#64748b", 1: "#64748b", 2: "#64748b"}
    moved = json.loads(lab.tick())
    assert node_trace(moved)["customdata"] == [10, 2, 0, 0]
    assert edge_colors(moved) == {0: "#2f81f7", 1: "#64748b", 2: "#64748b"}
    assert moved["status"].endswith("⚖️ ±0")
    # Even the declared rate 3 cannot flow from the empty source.
    assert "中央銀行→メガバンクA" in moved["knobs"][0]["label"]
    deep = json.loads(lab.view(3, "a"))
    assert node_trace(deep)["ids"] == node_trace(initial)["ids"]
    assert edge_colors(deep) == edge_colors(moved)
    assert "メガバンクA · a" in deep["details"]
    assert "メガバンクB" in deep["text"]
    assert edge_colors(json.loads(lab.reset())) == edge_colors(initial)
    # Equal display names must not collapse two distinct tanks.
    same = json.loads(lab.load(BANK_TTL.replace("メガバンクB", "メガバンクA")))
    assert node_trace(same)["ids"] == node_trace(initial)["ids"]
    assert node_trace(same)["text"].count("メガバンクA") == 2
    lab.view(2)
    # Change the declared tank IRIs, including all known link references,
    # without changing their labels, order, rates or initial quantities.
    # This is a domain-specific fixture, not a generic mutation engine.
    for renamed in (
        {"central": "source_01"},
        {"central": "source_01", "a": "bank_alpha", "b": "bank_beta", "c": "bank_gamma"},
    ):
        text = BANK_TTL
        for old, new in renamed.items():
            text = re.sub(r"\bt:" + re.escape(old) + r"\b", "t:" + new, text)
        assert text != BANK_TTL
        renamed_start = json.loads(lab.load(text))
        expected_ids = [renamed.get(name, name) for name in node_trace(initial)["ids"]]
        assert node_trace(renamed_start)["ids"] == expected_ids
        assert node_trace(renamed_start)["text"] == BANK_LABELS
        assert node_trace(renamed_start)["customdata"] == node_trace(initial)["customdata"]
        assert edge_colors(renamed_start) == edge_colors(initial)
        renamed_step = json.loads(lab.tick())
        assert node_trace(renamed_step)["customdata"] == node_trace(moved)["customdata"]
        assert edge_colors(renamed_step) == edge_colors(moved)
        assert renamed_step["status"] == moved["status"]
        assert [row[1] for row in renamed_step["items"]] == BANK_LABELS
        chosen = expected_ids[1]
        assert f"メガバンクA · {chosen}" in json.loads(lab.view(2, chosen))["details"]


def test_the_bench_keeps_every_drop(lab):
    bench = presets()["presets"][0]
    assert bench["label"] == "💧 水"
    view = json.loads(lab.load(bench["text"]))
    assert view["items"] == [[n, n, held] for n, held in (("供給槽", "100 L"), ("観察槽", "0 L"), ("回収槽", "0 L"))]   # 📊 槽 1 つに 1 つ
    assert view["status"].endswith("⚖️ ±0")
    assert [(k["label"], k["value"]) for k in view["knobs"]] == [("入口 rate", 5), ("出口 rate", 2)]                 # 🎛 管 1 本に 1 つ
    for _ in range(3):
        view = json.loads(lab.tick())
    assert "⏱ 3 " in view["status"] and "Σ 100 L" in view["status"]
    assert node_trace(view)["customdata"] == [85.0, 11.0, 4.0]   # 🚰 出口はステップの初めの観察槽から（FFSS のポンプ）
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
    assert [label for _, label, _held in view["items"]] == ["雨", "川", "海", "田", "雲"]
    pipes = [(lab._short(ln["src"]), lab._short(ln["dst"])) for ln in lab._lab["spec"]["links"]]
    assert [(k["label"], k["value"]) for k in view["knobs"]] == [(f"{a}→{b} tau", 2) for a, b in pipes] and len(pipes) == 10   # 🎛 管 1 本に 1 つ
    for tau in tries(4):                                                            # 🎛 雨→川 だけ: その管だけの文が TTL に足される
        view = json.loads(lab.retune(view["knobs"][0]["index"], tau))
        assert [k["value"] for k in view["knobs"]] == [tau] + [2] * 9 and view["text"].count("<urn:ffss:link:雨→川> f:tau ") == 1
        assert view["status"].endswith("⚖️ ±0")
    assert json.loads(lab.load(view["text"]))["knobs"][0]["value"] == tau           # 📜 書き出した TTL を読み直しても同じ
    view = json.loads(lab.load(concepts["text"]))
    flat = node_trace(view)
    deep = node_trace(json.loads(lab.view(3)))
    assert flat["type"] == "scatter" and deep["type"] == "scatter3d"
    view = json.loads(lab.tick(30))
    assert node_trace(json.loads(lab.view()))["type"] == "scatter3d"        # 👀 3D のまま
    values = node_trace(view)["customdata"]
    assert abs(sum(values) - 1) < 1e-12 and max(values) - min(values) < 0.05 and view["status"].endswith("⚖️ ±0")
    assert json.loads(lab.pick(7)) == json.loads(lab.pick(7))
    assert "📌 label = あめ" in json.loads(lab.view(2, "urn:example:雨"))["details"]


def test_onto_turtle_as_it_is(lab):
    """A semantic predicate only carries volume after an explicit declaration."""
    text = FIXTURE.read_text(encoding="utf-8")
    inert = json.loads(lab.load(text))
    assert [label for _, label, _held in inert["items"]] == ["A"] and "0 管" in inert["status"] and inert["knobs"] == []
    assert "urn:example:related" in inert["details"]
    view = json.loads(lab.load(text + '\nex:related f:direction "forward" ; f:tau 2 .'))
    assert [label for _, label, _held in view["items"]] == ["A", "B", "C"] and "3 管" in view["status"] and len(view["knobs"]) == 3
    details = view["details"]
    assert "概念A@ja" in details and "二行の\nノート" in details
    assert "12.5^^<http://www.w3.org/2001/XMLSchema#decimal>" in details
    view = json.loads(lab.tick(40))
    assert view["status"].endswith("⚖️ ±0")
    assert node_trace(view)["customdata"][2] > 3.9


def test_onto_exchange_roundtrip(lab, monkeypatch, tmp_path):
    """Replay ONTO's named RDF data through its own reader and the published lab API."""
    onto = ROOT / ".test-deps/flow/ONTO"
    if not onto.is_dir():
        pytest.skip("requires ONTO exchange checkout")
    rdf = pytest.importorskip("rdflib")
    monkeypatch.syspath_prepend(str(onto))
    from ontolib import ontology
    assert Path(ontology.__file__).resolve() == (onto / "ontolib/ontology.py").resolve()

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
    assert {value for value, *_ in view["items"]} == {"urn:a", "urn:c"} and "1 管" in view["status"]
    assert ontology.statements(rdf.Graph().parse(data=view["text"], format="turtle")) == ontology.statements(graph)
    tuned = json.loads(lab.retune(view["knobs"][0]["index"], .25))                    # 🎛 a→c の管だけ: 既定の τ はそのまま
    saved = rdf.Graph().parse(data=tuned["text"], format="turtle")
    tau = saved.value(rdf.URIRef("urn:ffss:link:a→c"), rdf.URIRef("urn:ffss:field:tau"))
    assert tau.datatype == rdf.XSD.decimal and float(tau) == .25
    assert float(saved.value(rdf.URIRef("urn:ffss:link"), rdf.URIRef("urn:ffss:field:tau"))) == 2.0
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
    assert {value for value, *_ in view["items"]} == {endpoint for edge in edges for endpoint in edge} and len(view["knobs"]) == len(edges)
    assert "@ja" in view["details"] and "supported_by" in view["details"]
    assert "⚖️ ±0" in json.loads(lab.tick(40))["status"]


def test_ffss_circuits_as_recorded(lab):
    """🏛️ 💴🪙⛏️ は公開時と同じく FFSS の export_ttl から。番号だけの管のつまみは 槽→槽 で名乗り、遅れの管があっても ⚖️ ±0。"""
    import fluidfullspeedsimulation as ffss
    for kind, hub in ffss.HUB_FLOWS.items():
        view = json.loads(lab.load(ffss.export_ttl(kind) + f'<urn:ffss:spec> <urn:ffss:field:unit> "{hub["unit"]}" .\n'))
        labels = [k["label"] for k in view["knobs"]]
        assert labels and all("→" in label for label in labels) and len(set(labels)) == len(labels), labels
        assert len(labels) == len(lab._lab["spec"]["links"]) and len(view["items"]) == len(lab._lab["spec"]["tanks"])   # 🎛 管ごと・📊 槽ごと
        for value in tries(5):
            view = json.loads(lab.retune(view["knobs"][1]["index"], value))
            view = json.loads(lab.tick(2))
        assert view["status"].endswith("⚖️ ±0") and f' {hub["unit"]} ' in view["status"], view["status"]


REGISTRY = ROOT / ".test-deps/flow/ONTO/examples/variables.ttl"   # 🎚 ONTO's registered variables (ε)


def test_onto_epsilon_moves_inside_its_range(lab):
    """🎚 ONTO に登録した ε をそのまま読み、弁の τ に名指しする。その管のつまみが ε を値域の中で動かし、外は断る。中継に残る量 = 入口 × ε。
    値域そのものは TTL で書く（管ではないのでつまみはない）。"""
    if not REGISTRY.is_file():
        pytest.skip("requires ONTO's registered variables")
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pages as pages
    view = json.loads(lab.load(REGISTRY.read_text(encoding="utf-8") + pages.FLOW_EPSILON))
    assert [k["label"] for k in view["knobs"]] == ["入口 rate", "すぐ流す tau = ε (0, 0.01]"]           # 🎛 管 2 本に 2 つ
    knob = view["knobs"][-1]
    assert (knob["value"], knob["max"]) == (1e-9, 0.01) and "min" not in knob                          # 0 は含まない: Python が断る
    assert [label for _, label, _held in view["items"]] == ["供給槽", "中継", "回収槽"]
    rng = random.Random(7)
    for eps in [round(rng.uniform(1, 9.99), 2) * 10.0 ** -rng.randint(3, 307) for _ in range(5)] + [5e-324, 1e-2]:   # A×10^-N、最小の正数、上の端
        view = json.loads(lab.retune(knob["index"], eps))
        assert view["status"].endswith("⚖️ ±0")
        lab.reset()  # Each steady-flow comparison needs a supply tank that has not run dry.
        view = json.loads(lab.tick(3))
        relay = node_trace(view)["customdata"][1]
        assert abs(relay - 5 * eps) <= 1e-13 + 5e-6 * eps, (eps, relay)                 # ⏳ 滞留 = 流量 × τ
        assert view["status"].endswith("⚖️ ±0") and "Σ 100 L" in view["status"] and view["knobs"][-1]["value"] == eps
    for outside in (0, 0.5, -1e-3):
        with pytest.raises(ValueError, match="値域"):
            lab.retune(knob["index"], outside)
    assert json.loads(lab.view())["knobs"][-1]["value"] == 1e-2                         # 断られた値は入らない
    assert '"0.01"^^<http://www.w3.org/2001/XMLSchema#double>' in json.loads(lab.view())["text"]
    narrow = json.loads(lab.load(json.loads(lab.view())["text"].replace("0.01", "2e-4", 1)))   # 📜 値域は TTL で: 上限 → 値ごと
    assert narrow["knobs"][-1]["label"].startswith("すぐ流す tau = ε ") and narrow["knobs"][-1]["value"] <= narrow["knobs"][-1]["max"]

def test_any_variable_is_a_symbol_the_coefficients_share(lab):
    """🎚 ε に限らない: 任意の変数 x を下限・上限つきで宣言し、2 本の管の rate が名指しする。つまみは管 1 本に 1 つで、どちらを動かしても
    x が動き、名指している 2 本とも変わる。"""
    view = json.loads(lab.load(
        "@prefix f: <urn:ffss:field:> .\n@prefix sh: <http://www.w3.org/ns/shacl#> .\n@prefix ex: <urn:example:> .\n"
        "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n@prefix tank: <urn:ffss:tank:> .\n@prefix link: <urn:ffss:link:> .\n"
        "ex:x rdf:value 2 ; sh:minInclusive 1 ; sh:maxInclusive 8 .\n<urn:ffss:spec> f:dt 1 ; f:unit \"L\" .\ntank:源 f:volume 100 .\n"
        "link:左 f:law \"pump\" ; f:src tank:源 ; f:dst tank:左槽 ; f:rate ex:x .\n"
        "link:右 f:law \"pump\" ; f:src tank:源 ; f:dst tank:右槽 ; f:rate ex:x .\n"))
    assert view["knobs"] == [{"index": 0, "label": "左 rate = x [1, 8]", "value": 2, "min": 1, "max": 8},
                             {"index": 1, "label": "右 rate = x [1, 8]", "value": 2, "min": 1, "max": 8}]
    assert node_trace(json.loads(lab.tick(3)))["customdata"] == [88.0, 6.0, 6.0]
    view = json.loads(lab.retune(view["knobs"][1]["index"], 4.5))                     # 右を動かしても x: 名指している 2 本とも
    assert [k["value"] for k in view["knobs"]] == [4.5, 4.5]
    view = json.loads(lab.tick(2))
    assert node_trace(view)["customdata"] == [70.0, 15.0, 15.0] and view["status"].endswith("⚖️ ±0")
    for outside in (0.5, 9):
        with pytest.raises(ValueError, match=r"値域 \[1, 8\] の外"):
            lab.retune(view["knobs"][0]["index"], outside)

@pytest.mark.parametrize("used", [True, False])
def test_invalid_registered_variable_edits_preserve_the_experiment(lab, used):
    """An invalid knob keeps the definition, knobs, time and conserved volumes: a non-finite value on any pipe, and a value outside
    the registered variable's range on the pipe that names it (an unused registered variable names no pipe: no knob of its own)."""
    if not REGISTRY.is_file():
        pytest.skip("requires ONTO's registered variables")
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pages as pages
    circuit = pages.FLOW_EPSILON if used else presets()["presets"][0]["text"]
    lab.load(REGISTRY.read_text(encoding="utf-8") + circuit)
    before = json.loads(lab.tick(3))
    assert len(before["knobs"]) == len(lab._lab["spec"]["links"]) == 2
    for knob in before["knobs"]:
        for nonfinite in (float("nan"), float("inf"), -float("inf")):
            with pytest.raises(ValueError, match="有限"):
                lab.retune(knob["index"], nonfinite)
            assert json.loads(lab.view()) == before
    if used:
        for outside in (0, 0.02, -1):
            with pytest.raises(ValueError, match="値域"):
                lab.retune(before["knobs"][-1]["index"], outside)
            assert json.loads(lab.view()) == before
    else:
        assert all("=" not in knob["label"] for knob in before["knobs"])
    after = json.loads(lab.tick())
    assert after["status"].startswith("⏱ 4 ") and after["status"].endswith("⚖️ ±0")

def test_unreadable_definitions_say_why(lab):
    for text, why in (("<urn:a> <urn:r> [ <urn:p> 1 ] .", "空白ノード"), ("ex:A ex:r ex:B .", "未定義の接頭辞"),
                      ("<urn:ffss:link:x> <urn:ffss:field:law> \"pump\" .", "law・src・dst")):
        with pytest.raises(ValueError, match=why):
            lab.load(text)


@pytest.mark.parametrize('changed', ('vendor/ssislib/wave.py', 'tools/vendor/lab/wave_lab.py'))
def test_wave_vendor_rejects_tampered_bytes(tmp_path, monkeypatch, changed):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import project_pages as pages
    lock = ROOT / "vendor.lock.json"
    (tmp_path / "vendor.lock.json").write_bytes(lock.read_bytes())
    for rel in [*(Path('vendor/ssislib') / name for name in ('__init__.py', 'wave.py', 'result_summary.py')),
                Path('tools/vendor/lab/wave_lab.py')]:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / rel).read_bytes())
    pages._locked_wave_sources(tmp_path)
    (tmp_path / changed).write_text("# tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="wave vendor bytes differ"):
        pages._locked_wave_sources(tmp_path)


def test_wave_lab_uses_exact_provider_bundle(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import project_pages as pages
    sources, commits = pages.wave_python_sources(DEPS[1])
    assert set(sources) == {"ssislib/__init__.py", "ssislib/wave.py",
                            "ssislib/result_summary.py", "dragowing.py", "wave_lab.py"}
    lock = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))
    pin = next(row["commit"] for row in lock["files"] if row["destination"] == "vendor/ssislib/wave.py")
    tools_pin = next(row["commit"] for row in lock["files"] if row["destination"] == "tools/vendor/lab/wave_lab.py")
    assert commits == {"ssis": pin,
                       "tools": tools_pin,
                       "dragowing": pages._checkout_commit(DEPS[1])}
    assert sources['wave_lab.py'] == (ROOT / 'tools/vendor/lab/wave_lab.py').read_text(encoding='utf-8')
    assert not (ROOT / 'scripts/wave_lab.py').exists()
    for name, source in sources.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    script = '''
import json
import math
import sys
from wave_lab import load, retune, reset, view
from ssislib.wave import sample_wave
from dragowing import series_figure

initial = json.loads(load(sys.argv[1]))
trace = initial["figures"][0]["data"][0]
record = sample_wave([{"frequency_hz": 2, "amplitude": 0.9, "phase_rad": 0}],
                     sample_rate_hz=200, samples=201)
expected = series_figure(record["times_s"], record["values"], name="y(t)",
                         title="波形", x_title="時刻 (s)", y_title="振幅", mode="lines")
assert trace == expected["data"][0]
assert len(trace["x"]) == 201 and trace["x"][0] == 0 and trace["x"][-1] == 1
assert math.isclose(trace["y"][25], 0.9, abs_tol=1e-12)
assert math.isclose(trace["y"][75], -0.9, abs_tol=1e-12)
assert [k["control"] for k in initial["knobs"]] == ["range"] * 3
changed = json.loads(retune(2, 90))
assert math.isclose(changed["figures"][0]["data"][0]["y"][0], .9, abs_tol=1e-12)
for index, value in ((0, 11), (1, float("nan")), (1, .93), (2, True), (3, 0)):
    try:
        retune(index, value)
    except ValueError:
        pass
    else:
        raise AssertionError((index, value))
    assert json.loads(view()) == changed
try:
    load('{"schema":"wave-lab/1","frequency_hz":2,"frequency_hz":3,"amplitude":1,"phase_deg":0}')
except ValueError:
    pass
else:
    raise AssertionError("duplicate definition accepted")
assert json.loads(view()) == changed
assert json.loads(reset()) == initial
'''
    result = subprocess.run([sys.executable, "-S", "-c", script, pages.WAVE_PRESET],
                            cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


def test_lab_in_chromium_with_pyodide_and_a_gif(tmp_path):
    """🌊 In Chromium, Pyodide runs flow_lab.py beside FFSS's engine and DRAgoWing (as the page does at deploy): ⏭ the bench,
    🎛 a knob while it flows, ⚡, 🧊 3D, then 🧠 concepts flowing on ▶️. Plotly is the verified local MAKIMONO module.
    CHAT_MIRROR=DIR serves Pyodide from DIR/pyodide/. Frames go to test-results/flow/flow-lab-<UTC>.gif."""
    sync_api = pytest.importorskip("playwright.sync_api")
    ui = pytest.importorskip("pysaiyanweboo")
    import base64, os
    from btk import serve_static
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pages as pages

    site = tmp_path / "site"
    (site / "tools").mkdir(parents=True)
    (site / pages.FLOW).mkdir(parents=True)
    assets = ROOT / "_site/tools/vendor"
    built = json.loads((assets / "plotly.build.json").read_text(encoding="utf-8"))
    module_bytes = (assets / "plotly.min.mjs").read_bytes()
    assert built["bundle"]["sha256"] == hashlib.sha256(module_bytes).hexdigest()
    assert built["bundle"]["bytes"] == len(module_bytes) and "renderFigure" in built["exports"]
    (site / "tools/vendor").mkdir()
    for name in ("plotly.min.mjs", "plotly.build.json", "plotly.LICENSE.txt"):
        shutil.copyfile(assets / name, site / "tools/vendor" / name)
    python = pages.flow_python_sources(*DEPS)
    (site / pages.FLOW / pages.FLOW_PYTHON).write_text(json.dumps(python, ensure_ascii=False), encoding="utf-8")
    procedure = REGISTRY.parent / "procedure-guide/housing-contract.json"
    recorded = []
    if procedure.is_file():
        result = subprocess.run([sys.executable, "-S", str(ROOT / "scripts/onto_flow.py"), str(DEPS[0]), str(procedure)],
                                check=True, capture_output=True, text=True)
        recorded.append({"label": "📋 ONTO 手続きの順序", "ttl": result.stdout})
    if REGISTRY.is_file():
        recorded.append({"label": "🎚 ONTO ε の弁", "ttl": REGISTRY.read_text(encoding="utf-8") + pages.FLOW_EPSILON})
    (site / pages.FLOW / "receipt.json").write_text(json.dumps({"schema": "flow-lab/4", "python": sorted(python), "presets": recorded}), encoding="utf-8")
    (site / "tools/flow.html").write_bytes(pages.render_flow(ui, site)["tools/#simulation"])
    wave_sources, _wave_commits = pages.wave_python_sources(DEPS[1])
    (site / pages.FLOW / "wave-python.json").write_text(json.dumps(wave_sources, ensure_ascii=False), encoding="utf-8")
    (site / "tools/wave-test.html").write_text(ui.component_document(
        "pylab", sources="../media/flow/wave-python.json", module="wave_lab",
        pyodide=pages._chat().RUNTIME["pyodide"], actions=("reset",),
        renderer=pages.FLOW_RENDERER, renderer_options=pages.FLOW_RENDERER_OPTIONS,
        presets=[{"label": "正弦波", "text": pages.WAVE_PRESET}],
    ), encoding="utf-8")
    ui.write_js(site / "tools/vendor/pswb")                                  # 🧵 workerClient, as the shell serves it
    config = presets()
    mirror = Path(os.environ["CHAT_MIRROR"]) if os.environ.get("CHAT_MIRROR") else None
    kinds = {".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm", ".json": "application/json"}
    plotly_requests = 0

    def route(r):
        nonlocal plotly_requests
        url = r.request.url
        if urlsplit(url).path.endswith("/vendor/plotly.min.mjs"):
            plotly_requests += 1
            if plotly_requests == 1:
                return r.abort("failed")  # First load fails before Pyodide starts. Explicit Apply must fetch again.
            return r.continue_()
        if not mirror:
            return r.continue_()
        if url.startswith(config["pyodide"]):
            name = url[len(config["pyodide"]):].split("?")[0]
            return r.fulfill(path=str(mirror / "pyodide" / name), headers={"content-type": kinds.get(Path(name).suffix, "application/octet-stream"),
                                                                           "access-control-allow-origin": "*"})   # 🧵 fetched from the worker
        return r.abort()

    frames, errors = [], []
    with serve_static(site) as origin:
        with sync_api.sync_playwright() as playwright:
            try:
                browser = ui.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f"Chromium is not installed: {exc}")
            context = browser.new_context(viewport={"width": 640, "height": 960})
            context.route(lambda url: url.startswith("https://"), route)
            context.route("**/vendor/plotly.min.mjs*", route)
            context.route(f"**/{pages.FLOW_PYTHON}", lambda r: r.abort("failed"), times=1)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"{origin}/tools/flow.html")
            root = page.locator("[data-ui-pylab]")
            apply = page.locator("[data-pylab-load]")
            notice = page.locator("[data-pylab-status]")
            sync_api.expect(notice).to_contain_text("plotly.min.mjs")
            assert root.get_attribute("data-pylab-ready") is None and not page.workers
            page.locator("details").filter(has=page.locator("[data-pylab-text]")).locator("summary").click()
            sync_api.expect(apply).to_be_enabled()
            apply.click()
            # The first Python source fetch fails inside a real Worker. No controls may advance that experiment.
            # The previous ESM error also starts with "Failed to fetch"; wait for the Python fetch failure itself.
            sync_api.expect(notice).to_contain_text("Failed to fetch。", timeout=60_000)
            assert root.get_attribute("data-pylab-ready") is None
            sync_api.expect(page.locator("[data-pylab-step]")).to_be_disabled()
            apply.click()
            page.wait_for_selector("[data-ui-pylab][data-pylab-ready]", state="attached", timeout=180_000)
            assert plotly_requests == 2
            assert page.evaluate("typeof globalThis.Plotly") == "undefined"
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
            page.wait_for_function('() => document.querySelector("[data-pylab-figures]").firstChild?.data?.find(t => t.ids)?.type === "scatter3d"')
            shot("⚡ 観察槽 · 🧊 3D · " + status())
            page.select_option("[data-pylab-preset]", label="🧠 概念")
            page.wait_for_function('() => document.querySelector("[data-pylab-status]").textContent.includes("5 槽")')
            page.click("[data-pylab-run]")
            page.wait_for_function('() => document.querySelector("[data-pylab-status]").textContent.startsWith("⏱ 2 ")', timeout=10_000)
            page.click("[data-pylab-run]")
            assert status().endswith("⚖️ ±0") and page.locator("[data-pylab-run]").text_content() == "▶️ 開始", status()
            shot("🧠 ▶️ · " + status())
            page.click("[data-pylab-dims]")
            page.wait_for_function('() => document.querySelector("[data-pylab-figures]").firstChild?.data?.find(t => t.ids)?.type === "scatter"')
            shot("🧠 🗺 2D · " + status())
            ttl = FIXTURE.read_text(encoding="utf-8") + '\nex:related f:direction "forward" ; f:tau 2 .'
            page.locator("details").filter(has=page.locator("[data-pylab-text]")).locator("summary").click()
            page.fill("[data-pylab-text]", ttl)
            page.click("[data-pylab-load]")
            assert "3 管" in status()
            assert "@ja" in page.input_value("[data-pylab-text]")
            page.click("[data-pylab-step]")
            assert status().endswith("⚖️ ±0")
            if procedure.is_file():
                page.select_option("[data-pylab-preset]", label="📋 ONTO 手続きの順序")
                sync_api.expect(notice).to_contain_text("⏱ 0 · 9 槽")
                assert "@ja" in page.input_value("[data-pylab-text]")
                page.click("[data-pylab-step]")
                assert status().startswith("⏱ 1 ") and status().endswith("⚖️ ±0")
            if REGISTRY.is_file():                                                     # 🎚 ε: a knob with a range
                page.select_option("[data-pylab-preset]", label="🎚 ONTO ε の弁")
                page.wait_for_function('() => document.querySelector("[data-pylab-status]").textContent.includes("Σ 100 L")')
                assert status().startswith("⏱ 0 ")
                epsilon = page.locator("[data-pylab-knobs] label").filter(has_text="すぐ流す tau = ε (0, 0.01]").locator("input")   # 🎛 the pipe that names ε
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
                page.click("[data-pylab-step]")
                assert status().startswith("⏱ 2 ") and status().endswith("⚖️ ±0")
                shot("🎚 ε 0.001 · " + status())
            page.click("[data-pylab-dims]")
            page.wait_for_function('() => document.querySelector("[data-pylab-figures]").firstChild?.data?.find(t => t.ids)?.type === "scatter3d"')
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
            assert page.evaluate('document.querySelector("[data-pylab-figures]").firstChild.data.find(t => t.ids).type') == "scatter"
            page.click("[data-pylab-step]")
            assert status().startswith("⏱ 1 ") and status().endswith("⚖️ ±0")
            # Reuse the same real Worker and browser; no additional launch.
            editor = page.locator("[data-pylab-text]")
            if not editor.is_visible():
                page.locator("details").filter(has=editor).locator("summary").click()
            editor.fill(BANK_TTL)
            apply.click()
            sync_api.expect(notice).to_contain_text("⏱ 0 · 4 槽")
            plot = page.locator("[data-pylab-figures] > div").first
            text_selector = "[data-pylab-figures] > div:first-child .scatterlayer .textpoint text"
            labels = page.locator(text_selector)
            sync_api.expect(labels).to_have_text(BANK_LABELS)
            page.click("[data-pylab-step]")
            assert status().startswith("⏱ 1 ") and status().endswith("⚖️ ±0")
            assert plot.evaluate("e => e.data.filter(t => t.mode === 'lines').map(t => t.line.color)") == [
                "#2f81f7", "#64748b"]
            # BTK checks the actual SVG label geometry, independently of the
            # Plotly data and the semantic assertions above.
            from btklib.platform_adapter import layout_checkpoint, evaluate_layout_checkpoint
            selectors = [f"[data-pylab-figures] > div:first-child .scatterlayer .textpoint:nth-of-type({i}) text"
                         for i in range(1, len(BANK_LABELS) + 1)]
            # Do not lose the wide-screen evidence when the narrow layout fails.
            # The existing browser artifact upload preserves the complete receipts.
            evidence = ROOT / "test-results" / "flow" / "bank-label-layout.json"
            evidence.parent.mkdir(parents=True, exist_ok=True)
            report = {"complete": False, "cases": []}

            def record(width, phase):
                receipt = layout_checkpoint(page, selectors, targets=[], duration_ms=100)
                result = evaluate_layout_checkpoint(receipt)
                report["cases"].append({"width": width, "phase": phase,
                                        "receipt": receipt, "result": result})
                evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                return receipt, result

            checks = []
            for width in (1280, 320):
                page.set_viewport_size({"width": width, "height": 960})
                plot.scroll_into_view_if_needed()
                sync_api.expect(labels).to_have_text(BANK_LABELS)
                # Plotly's responsive resize is asynchronous. Use the same
                # renderer-ready condition as PSWB's pylab regression (#425).
                # Do not classify the resize transition as a settled layout.
                ready = True
                try:
                    page.wait_for_function("""selector => {
                        const el = document.querySelector(selector);
                        const svgs = el?.querySelectorAll('svg.main-svg');
                        return svgs?.length > 0 && [...svgs].every(svg =>
                            Math.abs(svg.getBoundingClientRect().width -
                                     el.getBoundingClientRect().width) <= 2);
                    }""", arg="[data-pylab-figures] > div:first-child", timeout=10_000)
                except sync_api.TimeoutError:
                    ready = False
                # Even on a readiness timeout, preserve the actual geometry.
                plot.scroll_into_view_if_needed()
                receipt, result = record(width, "baseline")
                report["cases"][-1]["renderer_ready"] = ready
                evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                checks.append((width, "baseline", ready and result["ok"]))
                if width != 1280 or not (ready and result["ok"]):
                    continue
                # One actual SVG fault, independent of the simulation data.
                # Require both specific BTK witnesses, not just any failure.
                label = labels.first
                original = label.get_attribute("x")
                owner_style = label.evaluate('e => e.ownerSVGElement.getAttribute("style")')
                data = plot.evaluate("e => e.data")
                try:
                    label.evaluate('e => {e.ownerSVGElement.style.overflow="hidden";e.setAttribute("x","-10000")}')
                    broken, failure = record(width, "clipped-outside")
                    checks.append((width, "clipped-outside", broken["complete"] and not failure["ok"]
                                   and {"outside:" + selectors[0], "clipped:" + selectors[0]}
                                   <= set(broken["failed"])))
                finally:
                    label.evaluate('(e, a) => {const svg=e.ownerSVGElement;'
                                   'a[0] === null ? e.removeAttribute("x") : e.setAttribute("x", a[0]);'
                                   'a[1] === null ? svg.removeAttribute("style") : svg.setAttribute("style", a[1])}',
                                   [original, owner_style])
                _, restored = record(width, "restored")
                checks.append((width, "restored", restored["ok"]))
                checks.append((width, "data-preserved", plot.evaluate("e => e.data") == data))
            report["complete"] = len(checks) == 5
            report["checks"] = checks
            evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            assert report["complete"] and all(ok for _, _, ok in checks), checks

            # Find the real Plotly paint surface before declaring an opaque
            # background to BTK. A CSS ancestor is not necessarily the surface
            # underneath text: Plotly may paint a rect in a separate SVG.
            long_labels = ["中央銀行決済センターA01", "メガバンク支店・資金管理B12",
                           "メガバンク共同清算部C23", "メガバンク振替ネットD34"]
            bank_ids = plot.evaluate("e => e.data.find(t => t.ids).ids")
            long_ttl = BANK_TTL
            for short, long in zip(BANK_LABELS, long_labels, strict=True):
                token = f'"{short}"'
                assert long_ttl.count(token) == 1
                long_ttl = long_ttl.replace(token, f'"{long}"')
            paint_evidence = evidence.with_name("bank-label-paint-surfaces.json")
            paint_cases = []
            for scheme in ("light", "dark"):
                page.emulate_media(color_scheme=scheme)
                # Redraw in the selected theme rather than sampling the previous Plotly render.
                if scheme == "dark":
                    editor.fill(BANK_TTL)
                    apply.click()
                    sync_api.expect(labels).to_have_text(BANK_LABELS)
                editor.fill(long_ttl)
                apply.click()
                sync_api.expect(labels).to_have_text(long_labels)
                assert plot.evaluate("e => e.data.find(t => t.ids).ids") == bank_ids
                for width in (320, 1280):
                    page.set_viewport_size({"width": width, "height": 960})
                    plot.scroll_into_view_if_needed()
                    page.evaluate("() => document.fonts.ready.then(() => true)")
                    page.wait_for_function("""selector => {
                        const el = document.querySelector(selector);
                        const svgs = el?.querySelectorAll('svg.main-svg');
                        return svgs?.length > 0 && [...svgs].every(svg =>
                            Math.abs(svg.getBoundingClientRect().width -
                                     el.getBoundingClientRect().width) <= 2);
                    }""", arg="[data-pylab-figures] > div:first-child", timeout=10_000)
                    sync_api.expect(labels).to_have_text(long_labels)
                    surface = plot.evaluate("""el => {
                        const paint = node => {
                            const s = getComputedStyle(node);
                            return {name: node.localName, id: node.id,
                                class: node.getAttribute('class'),
                                background: s.backgroundColor, backgroundImage: s.backgroundImage,
                                fill: s.fill, fillOpacity: s.fillOpacity, opacity: s.opacity,
                                box: node.getBoundingClientRect().toJSON()};
                        };
                        const ancestors = [];
                        for (let n = el; n; n = n.parentElement) ancestors.push(paint(n));
                        const layers = [...el.querySelectorAll('svg.main-svg')].map(svg => ({
                            ...paint(svg), rects: [...svg.querySelectorAll('rect.bg')].map(paint)
                        }));
                        const labels = [...el.querySelectorAll('.scatterlayer .textpoint text')].map(n => ({
                            ...paint(n), value: n.textContent, owner: n.ownerSVGElement.getAttribute('class'),
                            font: getComputedStyle(n).fontSize,
                            matrix: ((m) => m ? [m.a, m.b, m.c, m.d, m.e, m.f] : null)(n.getScreenCTM())
                        }));
                        const panel = el.closest('[data-ui-pylab]');
                        return {theme: document.body.dataset.uiTheme,
                            panelBackground: panel && getComputedStyle(panel).backgroundColor,
                            scheme: getComputedStyle(el).colorScheme,
                            darkMedia: matchMedia('(prefers-color-scheme: dark)').matches,
                            ancestors, layers, labels};
                    }""")
                    paint_cases.append({"width": width, "scheme": scheme, "ids": bank_ids,
                                        "rendered": surface})
                    paint_evidence.write_text(json.dumps(paint_cases, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")
            assert len(paint_cases) == 4
            for width in (320, 1280):
                light, dark = (case["rendered"] for case in paint_cases if case["width"] == width)
                assert all(case["theme"] == "auto" for case in (light, dark))
                assert light["darkMedia"] is False and dark["darkMedia"] is True
                assert light["panelBackground"] and dark["panelBackground"]
                assert light["panelBackground"] != dark["panelBackground"]
            page.emulate_media(color_scheme=None)
            assert errors == [], errors
            recorder = browser.new_page()
            recorder.set_content(ui.gif_recorder_document())
            recorder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 640, "height": 960, "caption": 32})
            recorder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption,
                                                           "ok": True, "delay": 1200} for png, caption in frames])
            gif = base64.b64decode(recorder.evaluate("() => rec.encodeBase64({})")["gif"])
            recorder.close()
            page.close()
            # Same Worker/Plotly contract; no public page or eager second lab.
            wave_page = context.new_page()
            wave_page.on("pageerror", lambda error: errors.append(str(error)))
            wave_page.goto(f"{origin}/tools/wave-test.html")
            wave_page.wait_for_selector("[data-ui-pylab][data-pylab-ready]", state="attached", timeout=180_000)
            controls = wave_page.locator("[data-pylab-knobs] input")
            sync_api.expect(controls).to_have_count(3)
            wave_plot = wave_page.locator("[data-pylab-figures] > div")
            wave_page.wait_for_function('() => document.querySelector("[data-pylab-figures] > div")?.data?.[0]?.y?.length === 201')
            assert abs(wave_plot.evaluate("el => el.data[0].y[25]") - .9) < 1e-12
            controls.nth(2).evaluate("(el) => {el.value='90';el.dispatchEvent(new Event('change',{bubbles:true}));}")
            sync_api.expect(wave_page.locator("[data-pylab-status]")).to_contain_text("φ=90°")
            wave_page.wait_for_function('() => Math.abs(document.querySelector("[data-pylab-figures] > div").data[0].y[0] - .9) < 1e-12')
            assert len(wave_page.workers) == 1
            wave_page.locator("[data-pylab-reset]").click()
            sync_api.expect(wave_page.locator("[data-pylab-status]")).to_contain_text("φ=0°")
            wave_page.close()
            assert errors == [], errors
            browser.close()
    target = ui.gif_targets(ROOT / "test-results" / "flow", ["flow-lab"], run_details=["timestamp"])
    target["flow-lab"].write_bytes(gif)
    assert gif[:6] == b"GIF89a"


def test_every_case_lies_on_one_frame_and_nothing_lies_on_anything(tmp_path):
    """🧪 The lab's cases, laid on each other: CPython runs flow_lab beside FFSS and DRAgoWing in place of Pyodide's room (a stand-in
    Worker asks it); a served renderer stub retains figure data while this test measures the desk, not Plotly. At 360 and 1280 px:
    ③ 📊 one per tank and 🎛 one per pipe (as the circuit is built),
    ② the desk's rows on the same edges in every case and every cell on one grid of equal cells, ① nothing lying on anything
    (PSWB's overlay_frame and BrowserTestKit's overlay_collisions). Frames, with the cells boxed, go to test-results/overlay/flow-cases-<UTC>.gif."""
    sync_api = pytest.importorskip("playwright.sync_api")
    ui = pytest.importorskip("pysaiyanweboo")
    from btklib.element_overlay import overlay_collisions
    import base64
    from btk import serve_static
    for path in (ROOT / "scripts", *DEPS):
        sys.path.insert(0, str(path))
    for name in ("flow_lab", "fluidlib.moniac_engine", "fluidlib.fixedq", "fluidlib.fluids", "fluidlib", "dragowing"):
        sys.modules.pop(name, None)
    import fluidfullspeedsimulation as ffss
    import flow_lab as lab
    import project_pages as pages
    recorded = [{"label": f"🏛️ {hub['icon']} {kind}", "ttl": ffss.export_ttl(kind) + f'<urn:ffss:spec> <urn:ffss:field:unit> "{hub["unit"]}" .\n'}
                for kind, hub in ffss.HUB_FLOWS.items()]
    procedure = ROOT / ".test-deps/flow/ONTO/examples/procedure-guide/housing-contract.json"
    if procedure.is_file():                                                     # 📋 as collect_flow records it
        recorded.append({"label": "📋 ONTO 手続きの順序", "ttl": subprocess.run([sys.executable, "-S", str(ROOT / "scripts/onto_flow.py"), str(DEPS[0]),
                                                                                str(procedure)], check=True, capture_output=True, text=True).stdout})
    if REGISTRY.is_file():
        recorded.append({"label": "🎚 ONTO ε の弁", "ttl": REGISTRY.read_text(encoding="utf-8") + pages.FLOW_EPSILON})
    site = tmp_path / "site"
    (site / "tools").mkdir(parents=True)
    (site / pages.FLOW).mkdir(parents=True)
    (site / pages.FLOW / "receipt.json").write_text(json.dumps({"schema": "flow-lab/4", "python": ["flow_lab.py"], "presets": recorded}), encoding="utf-8")
    (site / "tools/flow.html").write_text(pages.render_flow(ui, site)["tools/#simulation"].decode().replace(
        pages.FLOW_RENDERER, "./layout-renderer.mjs"), encoding="utf-8")
    (site / "tools/layout-renderer.mjs").write_text(
        "export function renderFigure(el, figure) { el.data = figure.data; }\n", encoding="utf-8")
    ui.write_js(site / "tools/vendor/pswb")
    cases = json.loads(re.search(r'data-pylab-config>(.*?)</script>', (site / "tools/flow.html").read_text(encoding="utf-8"), re.S)[1])["presets"]
    assert len(cases) == 5 + len(recorded)
    counts = {}
    for case in cases:                                                          # ③ what the circuit says: tanks and pipes as built
        lab.load(case["text"])
        counts[case["label"]] = (len(lab._lab["spec"].get("tanks", [])), len(lab._lab["spec"].get("links", [])))
    stand_in = """globalThis.Worker = class { constructor() { this.l = {}; } addEventListener(t, f) { (this.l[t] ??= []).push(f); }
        removeEventListener() {} terminate() {}
        postMessage([n, name, args]) { (name === "boot" ? Promise.resolve("🐍 CPython") : window.flowLab(name, args))
          .then(value => [n, null, value], error => [n, String(error)]).then(data => (this.l.message || []).forEach(f => f({data}))); } };"""
    read = """() => { const desk = document.querySelector("[data-ui-pylab]"), at = e => { const r = e.getBoundingClientRect(); return [r.left, r.right]; };
        return {rows: [...desk.children].filter(e => e.getClientRects().length).map(e => [e.tagName + (e.className ? "." + e.className.split(" ")[0] : ""), ...at(e)]),
                cells: ["gauges", "knobs"].map(k => [...desk.querySelectorAll(`[data-pylab-${k}] > *`)].map(e => { const r = e.getBoundingClientRect();
                  return [r.left, r.top + scrollY, r.width, r.height, e.lastElementChild.getBoundingClientRect().top + scrollY]; }))}; }"""

    frames, said = [], []
    with serve_static(site) as origin:
        with sync_api.sync_playwright() as playwright:
            try:
                browser = ui.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f"Chromium is not installed: {exc}")
            for width in (360, 1280):
                context = browser.new_context(viewport={"width": width, "height": 960})
                context.add_init_script(stand_in)
                context.expose_function("flowLab", lambda name, args: getattr(lab, name)(*args))
                context.route(lambda url: url.startswith("https://"), lambda r: r.abort())
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"{origin}/tools/flow.html")
                page.wait_for_selector("[data-ui-pylab][data-pylab-ready]", state="attached")
                first = None
                for n, case in enumerate(cases):
                    tanks, pipes = counts[case["label"]]
                    if n:                                                                             # 📚 the first is loaded already
                        page.select_option("[data-pylab-preset]", label=case["label"])
                    page.wait_for_function(f'() => document.querySelector("[data-pylab-status]").textContent.includes("{tanks} 槽 · {pipes} 管")')
                    page.wait_for_function('() => document.querySelector("[data-ui-pylab]").getAttribute("aria-busy") === "false"')
                    got = page.evaluate(read)
                    gauges, knobs = got["cells"]
                    if (len(gauges), len(knobs)) != (tanks, pipes):                                   # ③
                        said.append(f"{width}px {case['label']} ③ 📊 {len(gauges)}/{tanks} 🎛 {len(knobs)}/{pipes}")
                    first = first or got
                    for (key, left, right), (_, l0, r0) in zip(got["rows"], first["rows"]):           # ② the desk's rows, the same edges
                        if abs(left - l0) > 1 or abs(right - r0) > 1:
                            said.append(f"{width}px {case['label']} ② {key} {round(left)}–{round(right)} · 型 {round(l0)}–{round(r0)}")
                    cell, left = (first["cells"][0] or first["cells"][1])[0][2], (first["cells"][0] or first["cells"][1])[0][0]
                    for row in (gauges, knobs):                                                       # ② one row's fields at one height
                        for top in {round(c[1]) for c in row}:
                            if len({round(c[4]) for c in row if round(c[1]) == top}) > 1:
                                said.append(f"{width}px {case['label']} ② 欄の高さ {top}")
                    for x, _y, w, _h, _f in gauges + knobs:                                           # ② one grid of equal cells (gap 8 px)
                        step = (x - left) % (cell + 8)
                        if abs(w - cell) > 1 or min(step, cell + 8 - step) > 1:
                            said.append(f"{width}px {case['label']} ② マス {round(x)} 幅 {round(w)} · 型 {round(left)} + n × {round(cell + 8)}")
                            break
                    bumped, _ = overlay_collisions(ui.overlay_frame(page)["groups"])                # ①
                    said += [f"{width}px {case['label']} ① {line}" for line in bumped]
                    if width == 1280:
                        page.evaluate("""cells => { document.querySelectorAll("[data-overlay-mark]").forEach(e => e.remove());
                          for (const [x, y, w, h] of cells.flat()) { const d = document.createElement("div"); d.setAttribute("data-overlay-mark", "");
                            d.style.cssText = `position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px;`
                              + "box-sizing:border-box;border:2px dashed #2e7d32;pointer-events:none;z-index:2147483647"; document.body.append(d); } }""", got["cells"])
                        frames.append((page.locator("#workbench").screenshot(), f"{case['label']} · 📊 {tanks} 🎛 {pipes}"))
                assert errors == [], errors
                context.close()
            recorder = browser.new_page()
            recorder.set_content(ui.gif_recorder_document())
            recorder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 640, "height": 960, "caption": 32})
            recorder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption,
                                                           "ok": True, "delay": 1200} for png, caption in frames])
            gif = base64.b64decode(recorder.evaluate("() => rec.encodeBase64({})")["gif"])
            browser.close()
    target = ui.gif_targets(ROOT / "test-results" / "overlay", ["flow-cases"], run_details=["timestamp"])
    target["flow-cases"].write_bytes(gif)
    assert said == [], "\n".join(said)



def test_repo_map_uses_real_onto_memberships_and_dragowing_layers(tmp_path, monkeypatch):
    """The exact retained checkouts produce the same view as Pages; no mocked graph renderer."""
    import xml.etree.ElementTree as ET
    import pysaiyanweboo as ui
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import project_pages as pages
    catalog = tmp_path / "api"
    catalog.mkdir()
    (catalog / "repos.json").write_text(json.dumps({"repos": [
        {"name": name} for name in ("cli_args", "Aoi", "PSWB", "xprobe", "QueRyu", "Broken")
    ]}))
    # Share a concept between two different providers without inventing a
    # Cartesian product of dependencies (the license topic is explicitly common).
    def row(repo, source, destination):
        return {"repository": f"myon-bioinformatics/{repo}", "source": source,
                "destination": destination, "commit": "b" * 40}
    locks = {
        "Aoi": {"files": [row("cli_args", "cli_args.py", "vendor/cli_args.py"),
                          row("cli_args", "LICENSE", "vendor/cli-LICENSE")]},
        "PSWB": {"files": [row("cli_args", "cli_args.py", "vendor/cli_args.py"),
                           row("xprobe", "LICENSE", "vendor/xprobe-LICENSE")]},
        "QueRyu": {"files": [row("xprobe", "xprobe.py", "vendor/xprobe.py")]},
        "cli_args": {"files": [row("xprobe", "xprobe.py", "vendor/xprobe.py")]},
    }
    def head(repository):
        if repository.endswith("/Broken"):
            raise OSError("offline fixture")
        return "a" * 40
    def raw(repository, commit, path):
        if path == "vendor.lock.json" and repository.rsplit("/", 1)[-1] in locks:
            return json.dumps(locks[repository.rsplit("/", 1)[-1]]).encode()
        return None
    # Reuse the exact production provider directories; fixture contains only observed inputs.
    (tmp_path / ".test-deps").symlink_to(ROOT / ".test-deps", target_is_directory=True)
    out = tmp_path / "site"
    lines = pages.record_map(out, tmp_path, head=head, raw=raw, operations=False)
    graph = json.loads((out / pages.MAP / "graph.json").read_text())
    assert graph["concept_status"] == "recorded", lines
    assert graph["concept_providers"] == {
        key: pages._checkout_commit(ROOT / pages.CHECKOUTS / "flow" / pages.FLOW_REPOSITORIES[key].split("/")[1])
        for key in ("onto", "dragowing")
    }
    ontology, _, providers = pages.map_providers(ROOT)
    expected_source = ROOT / ".test-deps/flow/ONTO/ontolib/knowledgegraph.py"
    assert Path(ontology.__file__).resolve() == expected_source.resolve()
    assert not (expected_source.parents[1] / "knowledgegraph.py").exists()
    assert providers == graph["concept_providers"]
    view = graph["concept_view"]
    assert view["view_only"] and view["schema"] == "onto-concept-memberships/1"
    assert {"topic:command", "topic:validation", "topic:environment", "topic:search", "topic:license"} == set(view["spine"])
    statements = [n["statement"] for n in view["statements"]]
    assert [s["observation"] for s in statements] == graph["observations"]
    assert len(statements) == 6
    assert not any(s["source"] == "repo:myon-bioinformatics/xprobe" and s["target"] == "repo:myon-bioinformatics/Aoi"
                   for s in statements)
    assert all(e["source"] in view["spine"] and e["target"] not in view["spine"] for e in view["edges"])
    assert not any("Broken" in e["source"] or "Broken" in e["target"] for e in view["edges"])
    by_topic = {(e["source"], e["target"]): e for e in view["edges"]}
    cli = "repo:myon-bioinformatics/cli_args"
    assert len(by_topic[("topic:command", cli)]["roles"]["source"]) == 2
    assert len(by_topic[("topic:validation", cli)]["roles"]["target"]) == 1
    assert ("topic:command", "repo:myon-bioinformatics/xprobe") not in by_topic
    assert ("topic:validation", "repo:myon-bioinformatics/Aoi") not in by_topic
    draw = pages.load_module("map_test_drawing", ROOT / ".test-deps/flow/DRAgoWing/dragowing.py")
    # Observe the real shared constructor rather than mock its geometry.
    graph_calls = []
    graph_figure = draw.graph_figure

    def record_graph(nodes, edges, *args, **kwargs):
        edges = list(edges)
        figure = graph_figure(nodes, edges, *args, **kwargs)
        graph_calls.append((edges, figure))
        return figure

    lane_calls = []
    lane_positions = draw.graph_lane_positions
    def record_lanes(lanes, **kwargs):
        lane_calls.append((lanes, kwargs))
        return lane_positions(lanes, **kwargs)
    monkeypatch.setattr(draw, "graph_lane_positions", record_lanes)
    monkeypatch.setattr(draw, "graph_figure", record_graph)
    spec = pages.map_membership_figure(view, draw)
    assert len(lane_calls) == 1
    assert lane_calls[0][1] == {"x_coordinates": [-1, 0, 1]}
    expected_edges = [(role + ":" + edge["target"], "topic:" + edge["source"])
                      for edge in view["edges"] for role in ("source", "target")
                      if edge["roles"][role]]
    assert len(graph_calls) == 1
    assert graph_calls[0][0] == expected_edges
    routed = graph_calls[0][1]
    assert spec is routed
    lines = [tr for tr in spec["data"] if tr["mode"] == "lines"]
    marks = next(tr for tr in spec["data"] if tr["mode"] == "markers+text")
    assert len(lines) == 2
    positions = dict(zip(marks["ids"], zip(marks["x"], marks["y"], strict=True), strict=True))
    assert "source:" + cli in positions and "target:" + cli in positions
    assert {role: {xy[0] for node, xy in positions.items() if node.startswith(role + ":")}
            for role in ("source", "topic", "target")} == {"source": {-1}, "topic": {0}, "target": {1}}
    assert marks["marker"]["color"] == [
        {"source": "#8763c4", "topic": "#8245c4", "target": "#299bbd"}[node.split(":", 1)[0]]
        for node in marks["ids"]]
    seen = {}
    for tr in lines:
        meta = tr["meta"]
        for i, endpoints, membership in zip(meta["edge_indices"], meta["edges"],
                                            meta["memberships"], strict=True):
            assert i not in seen
            seen[i] = tuple(endpoints)
            role, participant, topic = membership["role"], membership["participant"], membership["topic"]
            assert tuple(endpoints) == (role + ":" + participant, "topic:" + topic)
            assert membership["statements"] == by_topic[(topic, participant)]["roles"][role]
            assert tr["line"]["color"] == {"source": "#ad91d9", "target": "#79bed5"}[role]
        assert tr["x"].count(None) == len(meta["edge_indices"])
    assert [seen[i] for i in range(len(expected_edges))] == expected_edges
    svg = ET.fromstring((out / pages.MAP / "map.svg").read_bytes())
    assert svg.tag.endswith("svg")
    ns = "{http://www.w3.org/2000/svg}"
    paths = [el for el in svg.iter(ns + "path") if el.get("stroke") in ("#ad91d9", "#79bed5")]
    assert len(paths) == len(expected_edges) and all(path.get("d", "").count(" L") == 1 for path in paths)
    page = pages.render_map(ui, out)["tools/#repo-map"].decode()
    assert 'src="../media/map/map.svg"' in page and "コマンド実行" in page
    assert "取得不能: Broken" in page and "観測・概念・根拠のJSON" in page
    # A missing provider never leaves a previously generated picture looking current.
    (tmp_path / ".test-deps").unlink()
    pages.record_map(out, tmp_path, head=head, raw=raw, operations=False)
    assert not (out / pages.MAP / "map.svg").exists()
    assert json.loads((out / pages.MAP / "graph.json").read_text())["concept_status"] == "unavailable"
