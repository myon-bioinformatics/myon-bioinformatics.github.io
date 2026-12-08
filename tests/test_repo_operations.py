"""Real pinned provider integration; network observations use explicit offline fixtures."""
import contextlib
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import project_pages as pages
import repo_operations as op

REPO = op.PORTFOLIO
PARENT = op.OWNER + "/" + op.OWNER
A, B = "a" * 40, "b" * 40
CI = ".github/workflows/ci.yml"
COMMON = ".github/workflows/reusable-junit-identity.yml"


@pytest.fixture
def providers():
    nagoya = op.provider(ROOT, "NagoyAction", "nagoyaction.py")
    xprobe = op.provider(ROOT, "xprobe", "xprobe.py")
    # YAML execution starts Node through the locked cli_args of this same fixed checkout.
    checkout = ROOT / ".test-deps" / "operations" / "xprobe"
    helper = checkout / "vendor" / "cli_args.py"
    lock = json.loads((checkout / "vendor.lock.json").read_text(encoding="utf-8"))
    entry = next(row for row in lock["files"] if row["destination"] == "vendor/cli_args.py")
    assert entry["repository"] == op.OWNER + "/cli_args" and entry["source"] == "cli_args.py"
    assert hashlib.sha256(helper.read_bytes()).hexdigest() == entry["sha256"]
    assert Path(xprobe._cli_args_module().__file__).resolve() == helper.resolve()
    ontology, drawing, _ = pages.map_providers(ROOT)
    return nagoya, xprobe.load_yaml, ontology, drawing


class Observations:
    @contextlib.contextmanager
    def operation(self, **kwargs):
        yield

    def workflow_run_discovery(self, repo, path, **kwargs):
        assert kwargs["head_sha"] == A and kwargs["branch"] == "main"
        return {"repository": repo, "workflow_path": CI, "workflow_id": 11,
                "runs": [{"run_id": 12, "attempt": 2, "workflow_id": 11,
                          "head_sha": A, "head_branch": "main", "event": "push",
                          "status": "completed", "conclusion": "failure"}]}

    def jobs(self, repo, run, *, attempt, **kwargs):
        assert (run, attempt) == (12, 2)
        return {"repository": repo, "run_id": run, "attempt": attempt, "complete": True,
                "jobs": [{"job_id": 13, "run_id": run, "attempt": attempt,
                          "head_sha": A, "name": "matrix display name", "conclusion": "failure"}]}

    def artifacts(self, repo, run, **kwargs):
        return {"repository": repo, "run_id": run, "complete": True,
                "artifacts": [{"artifact_id": 14, "head_sha": A, "name": "failure-identity-handoff",
                               "expired": False}]}

    def artifact_file(self, repo, artifact, member, **kwargs):
        text = json.dumps({"schema": "ci-failure-handoff/1", "repository": repo,
                    "run_id": "12", "attempt": "2", "event_sha": A, "status": "partial",
                    "collection_complete": False, "failed_jobs": [{"job_id": 13}, {"job_id": 999}],
                    "next_action": "PRIVATE FIX TEXT"})
        return {"repository": repo, "artifact_id": artifact, "member": member, "run_id": 12,
                "head_sha": A, "complete": True, "sha256": hashlib.sha256(text.encode()).hexdigest(),
                "text": text}


def test_operational_graph_real_yaml_onto_svg_and_handoff(providers, tmp_path):
    nagoya, yaml, onto, drawing = providers
    docs = {(REPO, A, CI): (f"name: CI\non: [push]\njobs:\n"
        "  prepare:\n    runs-on: ubuntu-24.04\n"
        "  test:\n    needs: prepare\n    runs-on: ubuntu-24.04\n"
        "  collect:\n    needs: [test, unknown]\n"
        f"    uses: {PARENT}/{COMMON}@{B}\n"
        "  moving:\n" + f"    uses: {PARENT}/{COMMON}@main\n").encode(),
        (PARENT, B, COMMON): b"name: Shared\non: workflow_call\njobs:\n  collect:\n    runs-on: ubuntu-24.04\n"}
    def tree(repo, commit):
        return [(p, len(v)) for (r, c, p), v in docs.items() if (repo, commit) == (r, c)], False
    def raw(repo, commit, path):
        return docs.get((repo, commit, path))
    def fleet():
        return {"parentRevision": B, "generatedAt": "snapshot-time",
                "@context": {"wp": {"@id": "urn:test#workflow-pin"}},
                "@graph": [{"@id": "edge/1", "@type": "Dependency", "relation": "wp",
                             "source": "parent/workflow", "target": "child/ci",
                             "assertedBy": "child/ci", "value": "PRIVATE LOG"}]}
    graph = op.collect({REPO.split("/")[1]: A, PARENT.split("/")[1]: B},
                       tree=tree, raw=raw, nagoya=nagoya, load_yaml=yaml, ontology=onto,
                       gh=Observations(), fleet=fleet, max_runs=1, provider_root=ROOT)
    wf = op.workflow_id(REPO, A, CI)
    target = op.workflow_id(PARENT, B, COMMON)
    edges = graph["edges"]
    assert graph["schema"] == "repo-operations/1"
    assert graph["providers"] == {
        repo: pages._checkout_commit(ROOT / ".test-deps" / "operations" / repo)
        for repo in op.PROVIDERS}
    assert {(e["source"], e["target"]) for e in edges if e["relation"] == "needs"} == {
        (wf + "#prepare", wf + "#test"), (wf + "#test", wf + "#collect")}
    assert [(e["source"], e["target"]) for e in edges if e["relation"] == "calls"] == [
        (wf + "#collect", target)]
    assert all(e["layer"] == "declaration" for e in edges if e["relation"] in ("needs", "calls"))
    assert any(g["reason"] == "unknown_needs:collect" for g in graph["gaps"])
    assert any(f["code"] == "producer-failed" for f in graph["declarations"][0]["rfp_findings"])
    assert any(c["status"] == "unverifiable" for c in graph["declarations"][0]["calls"])
    obs = graph["observations"][0]
    assert obs["attempt"] == 2 and obs["jobs"][0]["job_id"] == 13
    assert obs["handoffs"][0]["failed_job_ids"] == [13]
    assert len([e for e in edges if e["relation"] == "failed_job_handoff"]) == 1
    assert all("/attempts/" not in e["source"] for e in edges if e["relation"] == "listed_artifact")
    assert graph["fleet"]["statements"][0]["relation"] == "workflow-pin"
    assert not any(e["relation"] == "workflow-pin" for e in edges)
    assert "PRIVATE" not in json.dumps(graph)
    svg = op.figure(graph, onto, drawing)
    assert ET.fromstring(svg).tag.endswith("svg")
    import pysaiyanweboo as ui
    folder = tmp_path / pages.MAP
    folder.mkdir(parents=True)
    (folder / "operations.svg").write_bytes(svg)
    (folder / "graph.json").write_text(json.dumps({"edges": [], "commits": {}, "operations": graph}))
    page = pages.render_map(ui, tmp_path)
    assert set(page) == {"tools/#repo-map"}
    body = page["tools/#repo-map"].decode()
    assert "運用ビュー" in body and "operations.svg" in body and "申し送り" in body
    assert "観測済みの直接関係はありません。" in body


def test_spine_concept_reuses_graph_and_is_separate_from_observations(providers, monkeypatch, tmp_path):
    _, _, _, drawing = providers
    graph_figure = drawing.graph_figure
    calls = []
    def record(*args, **kwargs):
        calls.append((args, kwargs))
        return graph_figure(*args, **kwargs)
    monkeypatch.setattr(drawing, "graph_figure", record)
    svg = op.spine_concept_figure(drawing)
    assert ET.fromstring(svg).tag.endswith("svg")
    assert len(calls) == 1
    (nodes, edges), options = calls[0]
    assert len(nodes) == 12 and len(set(nodes)) == 12
    assert options["directed"] is True
    assert set(edges) == {(f"{a}:{i}", f"{b}:{i}") for i in range(4)
                          for a, b in (("left", "ci"), ("ci", "left"),
                                       ("right", "ci"), ("ci", "right"))}
    assert len(edges) == 16
    assert all(options["positions"][f"ci:{i}"] == (0, -i) for i in range(4))
    assert all(options["node_labels"][f"ci:{i}"] == "CI" for i in range(4))
    assert b"NagoyAction" in svg and b"Err-o-RoadRunner" in svg
    role_svg = op.drawing_concept_figure(drawing)
    assert ET.fromstring(role_svg).tag.endswith("svg")
    assert len(calls) == 2
    (roles, links), options = calls[1]
    expected = {"ascii_artist", "DRAgoWing", "PySaiyanWeBoo", "Ironmate", "FluidFullSpeedSimulation",
                "SciSeqInfSuites"}
    assert set(roles) == expected | {"data"}
    assert set(links) == {(a, b) for name in expected for a, b in ((name, "data"), ("data", name))}
    assert len(links) == 12 and options["directed"] is True
    assert "SciSeqInfSuites (SSIS)" in options["node_labels"]["SciSeqInfSuites"]
    assert all(name.encode() in role_svg for name in expected)
    import pysaiyanweboo as ui
    folder = tmp_path / pages.MAP
    folder.mkdir(parents=True)
    (folder / "operations-spine.svg").write_bytes(svg)
    (folder / "operations-drawing.svg").write_bytes(role_svg)
    page = pages.render_map(ui, tmp_path)["tools/#repo-map"].decode()
    assert "operations-spine.svg" in page and "概念図" in page
    assert "operations-drawing.svg" in page and "描画の責務" in page
    assert "観測済みの依存・実行を意味しない" in page
    assert "運用ビューは未取得" in page
    unpublished = pages.render_map(ui)["tools/#repo-map"].decode()
    assert "operations-spine.svg" not in unpublished and "operations-drawing.svg" not in unpublished


def test_map_classifies_locked_ssis_sources_as_signal():
    lock = json.loads((ROOT / 'vendor.lock.json').read_text(encoding='utf-8'))
    ssis = op.OWNER + '/SciSeqInfSuites'
    sources = {'ssislib/wave.py', 'ssislib/signal.py'}
    rows = [row for row in lock['files'] if row['repository'] == ssis and row['source'] in sources]
    assert {row['source'] for row in rows} == sources
    consumer = REPO.split('/')[1]
    observations = pages.map_observations({consumer: {'files': rows}}, None, {consumer: A})
    graph = pages.map_concept_input({'archived': [], 'repositories': [consumer, 'SciSeqInfSuites'],
                                    'observations': observations})
    assert {row['observation']['source_path'] for row in graph['edges']} == sources
    assert all(row['source'] == 'repo:' + ssis and row['target'] == 'repo:' + REPO
               and row['topics'] == ['topic:signal'] for row in graph['edges'])


def test_operation_graph_reuses_shared_colored_routes(providers, monkeypatch):
    _, _, ontology, drawing = providers
    nodes = [{"id": "w", "kind": "workflow", "name": "CI"},
             {"id": "j", "kind": "job_definition", "name": "Test"},
             {"id": "r", "kind": "run", "name": "Run"}]
    edges = [{"source": "w", "target": "j", "relation": "declares_job", "layer": "declaration"},
             {"source": "w", "target": "j", "relation": "calls", "layer": "declaration"},
             {"source": "w", "target": "r", "relation": "observed_run", "layer": "execution"}]
    graph = {"declarations": [{"source": {"repository": REPO, "path": CI}, "workflow": "w"}]}
    monkeypatch.setattr(ontology, "slice_graph", lambda *a, **kw: {"nodes": nodes, "edges": edges})
    original = drawing.graph_figure
    calls = []
    def record(*a, **kw):
        calls.append((a, kw))
        return original(*a, **kw)
    lane_calls = []
    lane_positions = drawing.graph_lane_positions
    def record_lanes(lanes, **kwargs):
        lane_calls.append(lanes)
        return lane_positions(lanes, **kwargs)
    monkeypatch.setattr(drawing, "graph_lane_positions", record_lanes)
    monkeypatch.setattr(drawing, "graph_figure", record)
    spec = op.operation_graph_spec(graph, ontology, drawing)
    assert len(calls) == 1
    assert lane_calls == [[["w"], ["j"], ["r"], [], [], [], []]]
    assert json.loads(json.dumps(spec, allow_nan=False)) == spec
    marks = next(t for t in spec["data"] if t.get("ids"))
    assert marks["ids"] == ["w", "j", "r"]
    assert marks["marker"]["color"] == ["#8245c4", "#8763c4", "#299bbd"]
    assert list(zip(marks["x"], marks["y"])) == [(0, .5), (1, .5), (2, .5)]
    lines = [t for t in spec["data"] if t.get("mode") == "lines"]
    assert len(lines) == 2
    records = {}
    for trace in lines:
        meta = trace["meta"]
        for i, endpoints, observation in zip(meta["edge_indices"], meta["edges"], meta["observations"], strict=True):
            records[i] = dict(source=endpoints[0], target=endpoints[1], **observation)
    assert [records[i] for i in range(len(edges))] == edges
    assert lines[0]["x"].count(None) == 2
    assert ET.fromstring(drawing.figure_svg(spec)).tag.endswith("svg")
    assert op.operation_graph_spec({"declarations": []}, ontology, drawing) is None


def test_unverified_attempt_and_missing_sources_never_become_success(providers):
    nagoya, yaml, onto, _ = providers
    doc = b"name: CI\non: [push]\njobs:\n  check:\n    needs: missing\n    runs-on: ubuntu-24.04\n"
    class WrongAttempt(Observations):
        def artifact_file(self, repo, artifact, member, **kwargs):
            record = super().artifact_file(repo, artifact, member, **kwargs)
            value = json.loads(record["text"])
            value["attempt"] = "1"
            record["text"] = json.dumps(value)
            record["sha256"] = hashlib.sha256(record["text"].encode()).hexdigest()
            return record
    graph = op.collect({REPO.split("/")[1]: A}, tree=lambda *_: ([(CI, len(doc))], True),
        raw=lambda *_: doc, nagoya=nagoya, load_yaml=yaml, ontology=onto,
        gh=WrongAttempt(), fleet=lambda: None)
    assert graph["observations"][0]["handoffs"] == []
    assert not any(e["relation"] in ("needs", "handoff_receipt", "failed_job_handoff") for e in graph["edges"])
    assert graph["fleet"]["status"] == "unavailable"
    assert any(g["reason"] == "tree_truncated" for g in graph["gaps"])
    assert any(g["layer"] == "handoff" for g in graph["gaps"])
    missing = op.collect({REPO.split("/")[1]: A}, tree=lambda *_: ([(CI, 10)], False),
        raw=lambda *_: None, nagoya=nagoya, load_yaml=yaml, ontology=onto,
        gh=Observations(), fleet=lambda: None)
    assert not missing["declarations"] and not missing["observations"]
    assert not missing["edges"]
    assert missing["gaps"]


def test_receipt_digest_mismatch():
    gh = Observations()
    record = gh.artifact_file(REPO, 14, "handoff.json")
    record["text"] += " "
    with pytest.raises(ValueError, match="digest mismatch"):
        op.verified_handoff(record, {"run_id": 12, "attempt": 2, "head_sha": A}, [], REPO)


class TimedObservations(Observations):
    def workflow_run_discovery(self, repo, path, **kwargs):
        row = super().workflow_run_discovery(repo, path, **kwargs)
        return dict(row, schema="gh-identity-workflow-runs/1", count=1, complete=False,
                    filters={"head_sha": A, "branch": "main", "event": "push"})

    def jobs(self, repo, run, *, attempt, **kwargs):
        obs = super().jobs(repo, run, attempt=attempt, **kwargs)
        obs.update(schema="gh-identity-jobs/1", count=2)
        row = obs["jobs"][0]
        row.update(status="completed", created_at="2026-12-03T00:00:00Z",
                   started_at="2026-12-03T00:00:02Z", completed_at="2026-12-03T00:00:12Z",
                   steps=[{"number": 1, "name": "Set up job", "status": "completed",
                           "conclusion": "success", "started_at": "2026-12-03T00:00:02Z",
                           "completed_at": "2026-12-03T00:00:03Z"},
                          {"number": 2, "name": "pytest", "status": "completed",
                           "conclusion": "failure", "started_at": "2026-12-03T00:00:03Z",
                           "completed_at": "2026-12-03T00:00:11Z"}])
        obs["jobs"].append(dict(row, job_id=16, name="parallel", conclusion="success",
            created_at="2026-12-03T00:00:01Z", started_at="2026-12-03T00:00:04Z",
            steps=[{"number": 1, "name": "lint", "status": "completed",
                    "conclusion": "success", "started_at": "2026-12-03T00:00:04Z",
                    "completed_at": "2026-12-03T00:00:11Z"}]))
        return obs

    def artifacts(self, repo, run, **kwargs):
        obs = super().artifacts(repo, run, **kwargs)
        obs["artifacts"].append({"artifact_id": 15, "head_sha": A, "name": "failure-identity", "expired": False})
        return obs

    def artifact_file(self, repo, artifact, member, **kwargs):
        if member == "handoff.json":
            return super().artifact_file(repo, artifact, member, **kwargs)
        text = json.dumps({"schema": "erroroadrunner-junit-timing/1", "unit": "seconds",
            "scope": "reported_testcase_durations_not_wall_clock", "repository": repo,
            "commit_sha": A, "run_id": "12", "collection_attempt": "2",
            "complete": True, "provider_available": True, "collection_complete": True,
            "producer_attempts_verified": False, "errors": [], "missing_reports": [],
            "reports": [{"report_id": "junit-" + "f" * 64, "cases": 2, "timed_cases": 2,
                         "missing_duration": 0, "invalid_duration": 0, "under_10ms": 1,
                         "case_seconds": 6.25, "complete": True,
                         "slow_cases": [{"case": "PRIVATE CASE LABEL"}]}]})
        return {"repository": repo, "artifact_id": artifact, "member": member, "run_id": 12,
                "head_sha": A, "complete": True, "sha256": hashlib.sha256(text.encode()).hexdigest(),
                "text": text}


def test_real_fleet_timing_provider_and_existing_view(providers, tmp_path):
    nagoya, yaml, onto, drawing = providers
    timing = op.provider(ROOT, "myon-bioinformatics", "tools/fleet_records.py")
    doc = b"name: CI\non: [push]\njobs:\n  check:\n    runs-on: ubuntu-24.04\n"
    graph = op.collect({REPO.split("/")[1]: A}, tree=lambda *_: ([(CI, len(doc))], False),
        raw=lambda *_: doc, nagoya=nagoya, load_yaml=yaml, ontology=onto,
        gh=TimedObservations(), fleet=lambda: None, timing=timing)
    obs = graph["observations"][0]
    assert obs["timing"]["job_span_seconds"] == 10
    assert obs["timing"]["sum_measured_job_seconds"] == 18
    assert obs["timing"]["jobs"][0]["created_to_start_seconds"] == 2
    assert obs["timing_status"] == "observed" and obs["junit_timing_status"] == "recorded"
    assert obs["junit_timing"][0]["reports"][0]["case_seconds"] == 6.25
    assert obs["junit_timing"][0]["producer_attempts_verified"] is False
    assert graph["timing_review"]["step_candidates"][0]["execution_seconds"] == 8
    assert "PRIVATE" not in json.dumps(graph)
    assert ET.fromstring(op.timing_figure(graph, drawing)).tag.endswith("svg")
    assert "operations-timing.svg" in json.dumps(op.blocks(graph, timing_image=True))
    import pysaiyanweboo as ui
    folder = tmp_path / pages.MAP
    folder.mkdir(parents=True)
    (folder / "operations-timing.svg").write_bytes(op.timing_figure(graph, drawing))
    (folder / "graph.json").write_text(json.dumps({"edges": [], "commits": {}, "operations": graph}))
    html = pages.render_map(ui, tmp_path)["tools/#repo-map"].decode()
    assert "CI性能" in html and "operations-timing.svg" in html and "6.25" in html
    assert "ジョブ実経過区間 10.00 秒" in html and "計測済みジョブ合計 18.00 秒" in html
    assert "作成→開始 2.00 秒" in html and "作成→開始 3.00 秒" in html
    assert "依存待機・割当待機の内訳 未計測" in html
    assert "runner環境準備 (Set up job) 1.00 秒" in html
    assert "runner環境準備 (Set up job) 未計測" in html
    assert "個別テスト時間の原本" in html and "/actions/runs/12/artifacts/15" in html
    assert "PRIVATE CASE LABEL" not in html


def test_timing_receipt_wrong_attempt_and_download_cap_are_not_success(providers, monkeypatch):
    nagoya, yaml, onto, _ = providers
    timing = op.provider(ROOT, "myon-bioinformatics", "tools/fleet_records.py")
    doc = b"name: CI\non: [push]\njobs:\n  check:\n    runs-on: ubuntu-24.04\n"
    class WrongTiming(TimedObservations):
        def artifact_file(self, repo, artifact, member, **kwargs):
            obs = super().artifact_file(repo, artifact, member, **kwargs)
            if member == "timing.json":
                value = json.loads(obs["text"])
                value["collection_attempt"] = "1"
                obs["text"] = json.dumps(value)
                obs["sha256"] = hashlib.sha256(obs["text"].encode()).hexdigest()
            return obs
    def collect():
        return op.collect({REPO.split("/")[1]: A}, tree=lambda *_: ([(CI, len(doc))], False),
            raw=lambda *_: doc, nagoya=nagoya, load_yaml=yaml, ontology=onto,
            gh=WrongTiming(), fleet=lambda: None, timing=timing)
    graph = collect()
    assert graph["observations"][0]["junit_timing"] == []
    assert graph["observations"][0]["junit_timing_status"] == "unverifiable"
    monkeypatch.setattr(op, "MAX_TIMING_RECEIPTS", 0)
    graph = collect()
    assert graph["timing_receipts_attempted"] == 0
    assert graph["observations"][0]["junit_timing_omitted"] == 1


def test_tree_projection_uses_canonical_bulk_api(monkeypatch):
    import gh_identity as ghi
    calls = []
    def tree(repo, **kwargs):
        calls.append((repo, kwargs))
        return {"repository": repo, "commit_sha": A, "complete": False, "truncated": True,
                "entries": [{"type": "tree", "path": "docs"},
                            {"type": "blob", "path": "docs/a.json", "size": 7}]}
    monkeypatch.setattr(ghi, "tree", tree)
    assert pages._tree(REPO, A) == ([("docs/a.json", 7)], True)
    assert calls == [(REPO, {"ref": A, "depth": None, "bulk": True, "transport": "urllib"})]
    monkeypatch.setattr(ghi, "tree", lambda *a, **k: {"repository": REPO, "commit_sha": B, "truncated": False})
    with pytest.raises(ValueError, match="unverified tree"):
        pages._tree(REPO, A)


def test_timing_view_does_not_turn_missing_durations_into_zero():
    graph = {"observations": [{"repository": REPO, "run_id": 12, "attempt": 2,
        "timing_status": "partial", "timing": {"job_span_seconds": None,
        "sum_measured_job_seconds": None, "jobs": [{"job_id": 13,
        "execution_seconds": None, "created_to_start_seconds": None, "steps": []}]}}]}
    rendered = json.dumps(op.timing_blocks(graph), ensure_ascii=False)
    assert "ジョブ実経過区間 未計測" in rendered
    assert "計測済みジョブ合計 未計測" in rendered
    assert "作成→開始 未計測" in rendered
    assert "runner環境準備 (Set up job) 未計測" in rendered
    assert "0.00 秒" not in rendered


def test_timing_view_keeps_every_job_when_pswb_kv_limit_is_exceeded():
    graph = {"observations": [{"repository": REPO, "run_id": run, "attempt": 1,
        "timing": {"jobs": [{"job_id": run * 1000 + j} for j in range(count)]}}
        for run, count in ((12, 250), (13, 251))]}
    section = next(b for b in op.timing_blocks(graph)[0]["blocks"] if b["type"] == "section")
    assert "501件" in section["title"]
    assert [len(b["rows"]) for b in section["blocks"]] == [500, 1]
    labels = [label for b in section["blocks"] for label, _ in b["rows"]]
    assert len(set(labels)) == 501
    assert labels[0].endswith("job 12000") and labels[-1].endswith("job 13250")



def test_parallel_source_reads_keep_order_caps_and_failures(providers):
    import threading

    nagoya, yaml, onto, _ = providers
    paths = [CI, ".github/workflows/a.yml", ".github/workflows/b.yml",
             ".github/workflows/c.yml", ".github/workflows/z.yml"]
    doc = b"name: CI\non: [push]\njobs:\n  check:\n    runs-on: ubuntu-24.04\n"
    calling = b"name: CI\non: [push]\njobs:\n  collect:\n    uses: ./.github/workflows/z.yml\n"
    def tree(*_):
        return [(path, len(doc)) for path in reversed(paths)], False

    def run(workers):
        barrier = threading.Barrier(op.SOURCE_BATCH) if workers > 1 else None
        seen = []
        lock = threading.Lock()
        def raw(repo, commit, path):
            assert (repo, commit) == (REPO, A)
            with lock:
                seen.append(path)
            if barrier is not None:
                barrier.wait(timeout=10)
            if path == paths[2]:
                raise OSError("unavailable fixture")
            return calling if path == CI else doc
        graph = op.collect({REPO.split("/")[1]: A}, tree=tree, raw=raw,
                           nagoya=nagoya, load_yaml=yaml, ontology=onto,
                           fleet=lambda: None, max_workflows=4, source_workers=workers)
        assert sorted(seen) == sorted(paths[:4])
        assert len(graph["declarations"]) == 3
        assert any(g["path"] == paths[2] and g["reason"] == "OSError" for g in graph["gaps"])
        assert any(g["path"] == paths[4] and g["reason"] == "workflow_limit" for g in graph["gaps"])
        assert not any(e["relation"] == "calls" for e in graph["edges"])
        return graph

    serial, parallel = run(1), run(op.SOURCE_BATCH)
    for key in ("nodes", "edges", "declarations", "gaps"):
        assert serial[key] == parallel[key]
    with pytest.raises(ValueError, match="worker"):
        op.collect({}, tree=tree, raw=lambda *_: doc, nagoya=nagoya,
                   load_yaml=yaml, ontology=onto, source_workers=5)
