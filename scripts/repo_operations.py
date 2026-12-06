"""Portfolio's read-only operational map adapter. No workflow execution or diagnosis.

The parent owns fleet records, NagoyAction owns policy, xprobe owns YAML,
gh_identity owns Actions observations, ONTO owns graph validation and
DRAgoWing owns figures. The adapter only selects public identity fields.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

OWNER = "myon-bioinformatics"
PORTFOLIO = OWNER + "/" + OWNER + ".github.io"
PLATFORM = "platform:github-actions"
PROVIDERS = ("NagoyAction", "xprobe", "myon-bioinformatics")  # checked out at main by CI
FLEET_URL = "https://myon-bioinformatics.github.io/myon-bioinformatics/fleet.jsonld"
SHA = re.compile(r"[0-9a-f]{40}")
WORKFLOW = re.compile(r"\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml")
JOB = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
CALL = re.compile(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/(\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml)@([0-9a-f]{40})")
OUTCOMES = {"success", "failure", "cancelled", "skipped", "neutral", "timed_out",
            "action_required", "startup_failure", "stale", "in_progress", "queued",
            "completed", "requested", "waiting", "pending"}
MAX_WORKFLOWS = 240
MAX_RUNS = 24
SOURCE_BATCH = 4
MAX_TIMING_RECEIPTS = 12


def _provider_head(root, repo):
    """Commit of the provider checkout that actually ran (None when absent)."""
    directory = Path(root) / ".test-deps" / "operations" / repo
    try:
        return subprocess.run(["git", "-C", str(directory), "rev-parse", "HEAD"], check=True,
                              capture_output=True, timeout=30).stdout.decode().strip()
    except (OSError, subprocess.SubprocessError):
        return None


def provider(root, repo, filename):
    """Load only the explicitly reviewed checkout, not arbitrary referenced code."""
    directory = Path(root) / ".test-deps" / "operations" / repo
    def git(*args):
        return subprocess.run(["git", "-C", str(directory), *args], check=True,
                              capture_output=True, timeout=30).stdout
    if repo not in PROVIDERS:
        raise ValueError("unknown operations provider")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("modified operations provider")
    path = directory / filename
    if path.read_bytes() != git("show", "HEAD:" + filename):
        raise ValueError("modified operations provider source")
    name = "_portfolio_operations_" + repo.lower()
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(repo)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(name, None)
        raise
    return module


def _sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def _id(value):
    return type(value) is int and value > 0


def _outcome(value):
    return value if isinstance(value, str) and value in OUTCOMES else None


def workflow_id(repo, commit, path):
    return f"{repo}@{commit}:{path}"


def _source(repo, commit, path, data):
    return {"repository": repo, "revision": commit, "path": path,
            "sha256": hashlib.sha256(data).hexdigest()}


def _fleet_document():
    # This is the parent's already published snapshot, not a new collector.
    with urlopen(FLEET_URL, timeout=15) as response:
        data = response.read(12_000_001)
    if len(data) > 12_000_000:
        raise ValueError("fleet snapshot too large")
    return json.loads(data)


def fleet_view(document):
    """Select existing fleet statements without interpreting them as execution edges."""
    if not isinstance(document, dict) or not isinstance(document.get("@graph"), list):
        raise ValueError("invalid fleet document")
    context = document.get("@context", {})
    allowed = {"workflow-pin", "tested_by", "produced_by", "verified_by", "observed_in"}
    codes = {key: value["@id"].rsplit("#", 1)[-1]
             for key, value in context.items() if isinstance(value, dict)
             and isinstance(value.get("@id"), str)
             and value["@id"].rsplit("#", 1)[-1] in allowed}
    rows = []
    for row in document["@graph"]:
        if not isinstance(row, dict) or row.get("@type") not in ("Dependency", "Evidence"):
            continue
        relation = codes.get(row.get("relation"))
        if not relation or not all(isinstance(row.get(k), str) for k in ("@id", "source", "target", "assertedBy")):
            continue
        # Keep the original evidence identity and time, not the arbitrary value/log payload.
        rows.append({**{k: row[k] for k in ("@id", "source", "target", "assertedBy",
                     "observedAt", "checkedAt", "basis", "method", "compare", "state",
                     "pin", "blob", "sha256") if isinstance(row.get(k), str)},
                     "relation": relation})
    return {"status": "recorded", "url": FLEET_URL,
            "parentRevision": document.get("parentRevision"),
            "generatedAt": document.get("generatedAt"), "statements": rows}


def verified_handoff(artifact, run, jobs, repo):
    """Accept a parent ci-failure-handoff/1 only at its exact run/attempt.

    Artifact listing is run-scoped; never infer an attempt from a name.
    Do not publish diagnosis contents, paths, raw logs, or next-action text.
    """
    if (artifact.get("complete") is not True or artifact.get("repository") != repo
            or artifact.get("run_id") != run["run_id"] or artifact.get("head_sha") != run["head_sha"]
            or artifact.get("member") != "handoff.json"
            or not _id(artifact.get("artifact_id"))
            or not isinstance(artifact.get("sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", artifact["sha256"])):
        raise ValueError("unverified artifact")
    text = artifact.get("text")
    if not isinstance(text, str) or hashlib.sha256(text.encode("utf-8")).hexdigest() != artifact["sha256"]:
        raise ValueError("handoff digest mismatch")
    doc = json.loads(text)
    if (not isinstance(doc, dict) or doc.get("schema") != "ci-failure-handoff/1"
            or doc.get("repository") != repo or doc.get("run_id") != str(run["run_id"])
            or doc.get("attempt") != str(run["attempt"]) or doc.get("event_sha") != run["head_sha"]
            or doc.get("status") not in ("ready", "partial", "needs_evidence")):
        raise ValueError("handoff identity mismatch")
    failed = {row["job_id"] for row in jobs if row.get("conclusion") in
              ("failure", "timed_out", "startup_failure")}
    reported = doc.get("failed_jobs", [])
    if not isinstance(reported, list):
        raise ValueError("invalid failed jobs")
    linked = sorted({row["job_id"] for row in reported
                     if isinstance(row, dict) and _id(row.get("job_id")) and row["job_id"] in failed})
    return {"artifact_id": artifact["artifact_id"], "sha256": artifact["sha256"],
            "status": doc["status"], "collection_complete": doc.get("collection_complete") is True,
            "producer_failed": doc.get("producer_failed") is True,
            "tested_commit_sha": doc.get("tested_commit_sha") if _sha(doc.get("tested_commit_sha")) else None,
            "failed_job_ids": linked, "reported_job_count": len(reported),
            "observed_at": artifact.get("observed_at")}


def collect(commits, *, tree, raw, nagoya, load_yaml, ontology, gh=None, fleet=_fleet_document,
            max_workflows=MAX_WORKFLOWS, max_runs=MAX_RUNS, source_workers=SOURCE_BATCH, timing=None,
            provider_root=Path(__file__).resolve().parents[1]):
    """Read declarations at exact commits; sample latest main/push run per selected workflow.

    Limits and failures are coverage records, never evidence of no run or success.
    All executable provider code was independently pinned by the caller.
    Exact-SHA raw source reads are batched independently of worker count.
    Discovered calls are prioritized for the next batch; no speculative reads
    exceed the workflow limit. YAML parsing and Actions API observations stay serial.
    """
    if type(source_workers) is not int or not 1 <= source_workers <= SOURCE_BATCH:
        raise ValueError("invalid source worker count")
    nodes = {PLATFORM: {"id": PLATFORM, "name": "GitHub Actions", "kind": "platform"}}
    edges, gaps, declarations, observations = [], [], [], []
    docs, pending, attempted, inventories = {}, [], set(), {}
    repos = {f"{OWNER}/{name}": sha for name, sha in commits.items() if _sha(sha)}

    def node(identity, label, kind, **fields):
        nodes.setdefault(identity, {"id": identity, "name": label, "kind": kind, **fields})
        return identity

    def edge(source, target, relation, layer, **fields):
        edges.append({"source": source, "target": target, "relation": relation,
                      "layer": layer, **fields})

    def gap(repo, path, reason, layer):
        gaps.append({"repository": repo, "path": path, "reason": reason, "layer": layer})

    for repo, commit in sorted(repos.items(), key=lambda item: (item[0] != PORTFOLIO, item[0])):
        try:
            entries, truncated = tree(repo, commit)
            paths = sorted({p for p, size in entries if WORKFLOW.fullmatch(p)
                            and type(size) is int and 0 <= size <= 500_000},
                           key=lambda p: (p != ".github/workflows/ci.yml", p))
            inventories[(repo, commit)] = not truncated and not any(
                WORKFLOW.fullmatch(p) and (type(size) is not int or not 0 <= size <= 500_000)
                for p, size in entries)
            if truncated:
                gap(repo, "", "tree_truncated", "declaration")
            pending.extend((repo, commit, path) for path in paths)
        except Exception as exc:
            gap(repo, "", type(exc).__name__, "declaration")

    pending.sort(key=lambda k: (k[2] != ".github/workflows/ci.yml", k[0] != PORTFOLIO, k[0], k[2]))

    # Direct declarations and discovered pinned calls share one bounded queue.
    # The batch width is independent of worker count so serial and parallel
    # execution select exactly the same sources, even at the coverage limit.
    def fetch_source(key):
        try:
            return raw(*key), None
        except Exception as exc:
            return None, exc

    index = 0
    with ThreadPoolExecutor(max_workers=source_workers) as pool:
        while index < len(pending) and len(attempted) < max_workflows:
            batch = []
            while (index < len(pending) and len(batch) < SOURCE_BATCH
                   and len(attempted) < max_workflows):
                key = pending[index]
                index += 1
                if key not in attempted:
                    attempted.add(key)
                    batch.append(key)
            for key, (data, error) in zip(batch, pool.map(fetch_source, batch), strict=True):
                repo, commit, path = key
                try:
                    if error is not None:
                        raise error
                    if not isinstance(data, bytes) or len(data) > 500_000:
                        raise ValueError("source unavailable")
                    text = data.decode("utf-8")
                    doc = load_yaml(text)
                    if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict):
                        raise ValueError("invalid jobs mapping")
                    if not doc["jobs"] or any(not isinstance(j, str) or not JOB.fullmatch(j)
                                             or not isinstance(v, dict) for j, v in doc["jobs"].items()):
                        raise ValueError("invalid job declaration")
                    docs[key] = (data, text, doc)
                except Exception as exc:
                    gap(repo, path, type(exc).__name__, "declaration")
                    continue
                for job in doc["jobs"].values():
                    uses = job.get("uses")
                    if isinstance(uses, str) and uses.startswith("./") and WORKFLOW.fullmatch(uses[2:]):
                        pending.insert(index, (repo, commit, uses[2:]))
                    elif isinstance(uses, str) and (m := CALL.fullmatch(uses)) and m[1] in repos:
                        pending.insert(index, (m[1], m[3], m[2]))
    for repo, commit, path in dict.fromkeys(pending[index:]):
        if (repo, commit, path) not in attempted:
            gap(repo, path, "workflow_limit", "declaration")

    # Invoke the actual RFP API once per source revision, using the same
    # xprobe-parsed mapping. Keep only identifiers/codes in the public view.
    findings = {}
    for repo, commit in sorted({key[:2] for key in docs}):
        group = {k[2]: v for k, v in docs.items() if k[:2] == (repo, commit)}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            parsed = {}
            for path, (data, text, doc) in group.items():
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                parsed[target.read_text(encoding="utf-8")] = doc
            rows = nagoya.rfp_workflow_check(root, load_yaml=lambda text: parsed[text],
                                             paths=sorted(group))
            for row in rows:
                path = row.get("path")
                if not isinstance(path, str):
                    continue
                if path not in group:
                    # NagoyAction may use an absolute path for an unverified file.
                    try:
                        path = Path(path).relative_to(root).as_posix()
                    except ValueError:
                        continue
                if path not in group or (row.get("code") == "primary-ci-name"
                         and not inventories.get((repo, commit))):
                    continue
                findings.setdefault((repo, commit, path), []).append({
                    "code": row.get("code"), "location": row.get("location")})

    for key, (data, _, doc) in docs.items():
        repo, commit, path = key
        source = _source(repo, commit, path, data)
        wf = node(workflow_id(*key), repo.split("/")[1] + "/" + Path(path).name,
                  "workflow", source=source)
        edge(PLATFORM, wf, "hosts_definition", "declaration", source_record=source)
        jobs = doc["jobs"]
        for job in jobs:
            jid = node(wf + "#" + job, job, "job_definition", source=source)
            edge(wf, jid, "declares_job", "declaration", source_record=source)
        record = {"workflow": wf, "source": source, "jobs": list(jobs),
                  "needs": [], "calls": [], "rfp_findings": findings.get(key, []),
                  "execution": "not_collected"}
        for job, config in jobs.items():
            jid = wf + "#" + job
            needs = config.get("needs", [])
            needs = [needs] if isinstance(needs, str) else needs
            if not isinstance(needs, list) or any(not isinstance(n, str) for n in needs):
                gap(repo, path, "invalid_needs:" + job, "declaration")
                needs = []
            for upstream in dict.fromkeys(needs):
                if upstream not in jobs:
                    gap(repo, path, "unknown_needs:" + job, "declaration")
                    continue
                edge(wf + "#" + upstream, jid, "needs", "declaration", source_record=source)
                record["needs"].append([upstream, job])
            if "uses" not in config:
                continue
            uses = config["uses"]
            target = None
            if isinstance(uses, str) and uses.startswith("./") and WORKFLOW.fullmatch(uses[2:]):
                target = (repo, commit, uses[2:])
            elif isinstance(uses, str) and (m := CALL.fullmatch(uses)) and m[1] in repos:
                target = (m[1], m[3], m[2])
            target_doc = docs.get(target)
            triggers = target_doc[2].get("on") if target_doc else None
            callable_workflow = (triggers == "workflow_call" or
                                  isinstance(triggers, (dict, list)) and "workflow_call" in triggers)
            if target_doc and callable_workflow:
                target_id = workflow_id(*target)
                # Target node may be inserted later; ONTO validates all endpoints.
                edge(jid, target_id, "calls", "declaration", source_record=source,
                     target_record=_source(*target, target_doc[0]))
                record["calls"].append({"job": job, "target": target_id, "status": "verified_definition"})
            else:
                # Record a candidate only; no graph edge or inferred provider.
                candidate = uses if isinstance(uses, str) and re.fullmatch(r"[A-Za-z0-9_./@-]{1,400}", uses) else None
                record["calls"].append({"job": job, "status": "unverifiable", "reference": candidate})
                gap(repo, path, "unverified_call:" + job, "declaration")
        declarations.append(record)

    timing_reads = 0

    def observe(row):
        nonlocal timing_reads
        source = row["source"]
        repo, commit, path = source["repository"], source["revision"], source["path"]
        with gh.operation(timeout=20):
            result = gh.workflow_run_discovery(repo, Path(path).name, branch="main",
                head_sha=commit, event="push", max_items=1, max_pages=1, page_size=10,
                transport="urllib", timeout=12)
        if (result.get("repository") != repo or result.get("workflow_path") != path
                or not _id(result.get("workflow_id"))):
            raise ValueError("workflow identity mismatch")
        if not result.get("runs"):
            row["execution"] = "not_collected"
            gap(repo, path, "no_observed_matching_run", "execution")
            return
        run = result["runs"][0]
        if (not _id(run.get("run_id")) or not _id(run.get("attempt"))
                or run.get("workflow_id") != result["workflow_id"] or run.get("head_sha") != commit
                or run.get("head_branch") != "main" or run.get("event") != "push"):
            raise ValueError("run identity mismatch")
        run_id, attempt = run["run_id"], run["attempt"]
        base = f"{repo}:actions/runs/{run_id}"
        aid = f"{base}/attempts/{attempt}"
        url = f"https://github.com/{repo}/actions/runs/{run_id}"
        node(base, f"run {run_id}", "run", url=url, head_sha=commit)
        node(aid, f"attempt {attempt}", "attempt", url=f"{url}/attempts/{attempt}",
             status=_outcome(run.get("status")), conclusion=_outcome(run.get("conclusion")))
        edge(row["workflow"], base, "observed_run", "execution", source_record=source,
             workflow_id=result["workflow_id"])
        edge(base, aid, "observed_attempt", "execution")
        row["execution"] = "recorded"
        obs = {"workflow": row["workflow"], "workflow_id": result["workflow_id"],
               "repository": repo, "head_sha": commit, "run_id": run_id, "attempt": attempt,
               "status": _outcome(run.get("status")), "conclusion": _outcome(run.get("conclusion")),
               "created_at": run.get("created_at"), "jobs": [], "artifacts": [], "handoffs": [],
               "jobs_status": "not_collected", "artifacts_status": "not_collected",
               "handoff_status": "not_collected", "timing_status": "not_collected",
               "junit_timing_status": "not_collected", "junit_timing": []}
        observations.append(obs)
        try:
            with gh.operation(timeout=20):
                info = gh.jobs(repo, run_id, attempt=attempt, transport="urllib", timeout=12)
            if (info.get("repository") != repo or info.get("run_id") != run_id
                    or info.get("attempt") != attempt or info.get("complete") is not True):
                raise ValueError("job listing identity mismatch")
            found = info["jobs"]
            ids = set()
            for j in found:
                if (not _id(j.get("job_id")) or j["job_id"] in ids or j.get("run_id") != run_id
                        or j.get("attempt") != attempt or j.get("head_sha") != commit):
                    raise ValueError("job identity mismatch")
                ids.add(j["job_id"])
            for j in found:
                job_id = j["job_id"]
                job = {"job_id": job_id, "name": str(j.get("name") or job_id)[:180],
                       "status": _outcome(j.get("status")), "conclusion": _outcome(j.get("conclusion"))}
                obs["jobs"].append(job)
                n = node(f"{aid}/jobs/{job_id}", job["name"], "observed_job",
                         url=f"{url}/job/{job_id}", conclusion=job["conclusion"])
                edge(aid, n, "observed_job", "execution")
            obs["jobs_status"] = "recorded"
            obs["jobs_observed_at"] = info.get("observed_at")
            if timing is not None:
                try:
                    report = timing.ci_timing(repo, commit, "push", run_id, attempt, result, info)
                    obs["timing"] = report
                    obs["timing_status"] = report["state"]
                    if report["state"] != "observed":
                        gap(repo, path, report.get("reason") or "timing_incomplete", "timing")
                except Exception as exc:
                    obs["timing_status"] = "unverifiable"
                    gap(repo, path, type(exc).__name__, "timing")
        except Exception as exc:
            gap(repo, path, type(exc).__name__, "jobs")
        try:
            with gh.operation(timeout=20):
                listing = gh.artifacts(repo, run_id, max_items=100, max_pages=1,
                                       transport="urllib", timeout=12)
            if listing.get("repository") != repo or listing.get("run_id") != run_id:
                raise ValueError("artifact listing identity mismatch")
            obs["artifacts_status"] = "recorded" if listing.get("complete") is True else "partial"
            obs["artifacts_observed_at"] = listing.get("observed_at")
            handoffs = 0
            for a in listing["artifacts"]:
                if not _id(a.get("artifact_id")) or a.get("head_sha") != commit:
                    continue
                artifact_id = a["artifact_id"]
                an = node(f"{base}/artifacts/{artifact_id}", f"artifact {artifact_id}", "artifact",
                          url=f"https://github.com/{repo}/actions/runs/{run_id}/artifacts/{artifact_id}")
                edge(base, an, "listed_artifact", "evidence")
                obs["artifacts"].append({"artifact_id": artifact_id, "expired": a.get("expired") is True,
                                         "created_at": a.get("created_at")})
                if not (isinstance(a.get("name"), str) and a["name"].endswith("-handoff")
                        and a.get("expired") is False and handoffs < 2):
                    continue
                handoffs += 1
                try:
                    with gh.operation(timeout=20):
                        artifact = gh.artifact_file(repo, artifact_id, "handoff.json",
                            max_bytes=512_000, transport="urllib", timeout=12)
                    if artifact.get("artifact_id") != artifact_id:
                        raise ValueError("artifact identity mismatch")
                    handoff = verified_handoff(artifact, run, obs["jobs"], repo)
                    obs["handoffs"].append(handoff)
                    hn = node(f"{an}/handoff.json", "Err-o-RoadRunner 申し送り", "handoff",
                              status=handoff["status"])
                    edge(an, hn, "contains_receipt", "evidence")
                    edge(aid, hn, "handoff_receipt", "evidence", sha256=handoff["sha256"])
                    for job_id in handoff["failed_job_ids"]:
                        edge(f"{aid}/jobs/{job_id}", hn, "failed_job_handoff", "evidence")
                    obs["handoff_status"] = "recorded"
                except Exception as exc:
                    gap(repo, path, type(exc).__name__, "handoff")
            if timing is not None:
                # Names only select candidates. The parent verifies the actual
                # receipt, including its collection attempt and source digest.
                # Reuse this listing; bound extra downloads across the whole build.
                candidates = [a for a in listing["artifacts"] if _id(a.get("artifact_id"))
                              and a.get("head_sha") == commit and isinstance(a.get("name"), str)
                              and a["name"].endswith("-identity")]
                candidates.sort(key=lambda a: (a["name"] != "failure-identity", a["artifact_id"]))
                attempted, omitted = 0, 0
                for a in candidates:
                    if a.get("expired") is not False or attempted >= 2 or timing_reads >= MAX_TIMING_RECEIPTS:
                        omitted += 1
                        continue
                    attempted += 1
                    timing_reads += 1
                    try:
                        with gh.operation(timeout=20):
                            artifact = gh.artifact_file(repo, a["artifact_id"], "timing.json",
                                max_bytes=512_000, transport="urllib", timeout=12)
                        if artifact.get("artifact_id") != a["artifact_id"]:
                            raise ValueError("artifact identity mismatch")
                        receipt = timing.ci_junit_timing_receipt(
                            artifact, repository=repo, head_sha=commit, run_id=run_id, attempt=attempt)
                        obs["junit_timing"].append(receipt)
                    except Exception as exc:
                        gap(repo, path, type(exc).__name__, "junit_timing")
                obs["junit_timing_candidates"] = len(candidates)
                obs["junit_timing_omitted"] = omitted
                if candidates:
                    obs["junit_timing_status"] = (
                        "recorded" if listing.get("complete") is True and not omitted
                        and len(obs["junit_timing"]) == len(candidates)
                        and all(r["state"] == "recorded" for r in obs["junit_timing"])
                        else "partial" if obs["junit_timing"] else "unverifiable")
                if omitted:
                    gap(repo, path, "timing_receipt_limit_or_expiry", "junit_timing")
        except Exception as exc:
            gap(repo, path, type(exc).__name__, "artifacts")

    # Prefer each repository's primary CI; other declarations are still retained.
    current = [d for d in declarations
               if repos.get(d["source"]["repository"]) == d["source"]["revision"]]
    current.sort(key=lambda d: (d["source"]["path"] != ".github/workflows/ci.yml",
                              d["source"]["repository"] != PORTFOLIO,
                              d["source"]["repository"], d["source"]["path"]))
    if gh is not None:
        for row in current[:max_runs]:
            try:
                observe(row)
            except Exception as exc:
                row["execution"] = "unverifiable"
                gap(row["source"]["repository"], row["source"]["path"], type(exc).__name__, "execution")
        for row in current[max_runs:]:
            gap(row["source"]["repository"], row["source"]["path"], "run_sample_limit", "execution")

    try:
        parent = fleet_view(fleet())
    except Exception as exc:
        parent = {"status": "unavailable", "url": FLEET_URL, "reason": type(exc).__name__,
                  "statements": []}
    graph = ontology.build_graph(list(nodes.values()), edges, schema="repo-operations/1")
    graph.update(status="recorded" if declarations else "not_collected",
                 declarations=declarations, observations=observations, gaps=gaps, fleet=parent,
                 limits={"workflows": max_workflows, "run_samples": max_runs},
                 providers={repo: _provider_head(provider_root, repo) for repo in PROVIDERS})
    if timing is not None:
        try:
            graph["timing_review"] = timing.parallel_review(
                [o["timing"] for o in observations if "timing" in o],
                allowed_repositories=set(repos), min_seconds=1)
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            graph["timing_review"] = {"state": "unverifiable", "reason": type(exc).__name__}
    graph["limits"]["junit_timing_receipts"] = MAX_TIMING_RECEIPTS
    graph["timing_receipts_attempted"] = timing_reads
    return graph


def spine_concept_figure(drawing):
    """Illustrative role exchange, not observed workflow dependencies."""
    rows = (
        ("cli_args — 実行", "NagoyAction — 計画・制御"),
        ("QueRyu / CCCC — 取得・保持", "gh_identity — 実行・ソース証跡"),
        ("xprobe / BlueProbe — 検査・観測", "Err-o-RoadRunner — 障害・修正伝達"),
        ("ONTO / PythDRagoras — 関係・条件・推論", "DRAgoWing / PSWB — 可視化・操作"),
    )
    positions, names, edges = {}, {}, []
    for i, (left, right) in enumerate(rows):
        ids = (f"left:{i}", f"ci:{i}", f"right:{i}")
        for node, x, label in zip(ids, (-1.4, 0, 1.4), (left, "CI", right), strict=True):
            positions[node] = (x, -i)
            names[node] = label
        for tool in (ids[0], ids[2]):
            edges.extend(((tool, ids[1]), (ids[1], tool)))
    return _concept_svg(drawing, positions, names, edges,
                        "GitHub Actions — CIを脊椎とした双方向の構成（概念図）",
                        [n for n in positions if n.startswith("ci:")])


def drawing_concept_figure(drawing):
    """Shared exchange of data, not a new data format or execution engine."""
    roles = {
        "ascii_artist": "文字・模式図・構造化カード",
        "DRAgoWing": "グラフ・行列・2D / 3D",
        "PySaiyanWeBoo": "画面・操作・表示部品",
        "Ironmate": "Office形式固有の描画・出力",
        "FluidFullSpeedSimulation": "流体・温度などの固有表現",
        "SciSeqInfSuites": "波形・信号データ",
    }
    hub = "data"
    positions = {node: (-1.4, -i) for i, node in enumerate(roles)}
    positions[hub] = (1.4, -(len(roles) - 1) / 2)
    names = {node: f"{node} — {role}" for node, role in roles.items()}
    names["SciSeqInfSuites"] = f"SciSeqInfSuites (SSIS) — {roles['SciSeqInfSuites']}"
    names[hub] = "共通データ — 変換・連携・CIで検証"
    edges = [(a, b) for node in roles for a, b in ((node, hub), (hub, node))]
    return _concept_svg(drawing, positions, names, edges, "描画の責務（概念図）", [hub])


def _concept_svg(drawing, positions, names, edges, title, hubs):
    spec = drawing.graph_figure(list(positions), edges, positions=positions,
                                node_labels=names, directed=True,
                                node_colors=["#64748b" if n in hubs else "#7794a0"
                                             for n in positions], title=title)
    spec["layout"].update(width=1280, height=600,
                          xaxis={"visible": False, "range": [-3.2, 3.2]},
                          yaxis={"visible": False, "range": [min(y for _, y in positions.values()) - .65, .65]})
    return drawing.figure_svg(spec)


def operation_graph_spec(graph, ontology, drawing):
    """A bounded, explicitly labelled focus view; all statements remain in JSON."""
    declarations = graph["declarations"]
    if not declarations:
        return None
    target = next((row for row in declarations if row["source"]["repository"] == PORTFOLIO
                   and row["source"]["path"] == ".github/workflows/ci.yml"), declarations[0])
    view = ontology.slice_graph(graph, target["workflow"], depth=3,
        relations=["declares_job", "needs", "calls", "observed_run", "observed_attempt",
                   "observed_job", "listed_artifact", "handoff_receipt",
                   "contains_receipt", "failed_job_handoff"])
    kinds = ("workflow", "job_definition", "run", "attempt", "observed_job", "artifact", "handoff")
    colors = ("#8245c4", "#8763c4", "#299bbd", "#299bbd", "#299bbd", "#d0923b", "#d0923b")
    columns = [[n for n in view["nodes"] if n["kind"] == kind] for kind in kinds]
    lanes = [[n["id"] for n in column] for column in columns]
    positions = drawing.graph_lane_positions(lanes)
    names = {n["id"]: n["name"] for column in columns for n in column}
    node_colors = [color for column, color in zip(columns, colors) for n in column]
    palette = {"declaration": "#ad91d9", "execution": "#79bed5", "evidence": "#d0923b"}
    edges = [(e["source"], e["target"]) for e in view["edges"]]
    spec = drawing.graph_figure(list(positions), edges, positions=positions,
                                node_labels=names, node_colors=node_colors,
                                edge_colors=[palette[e["layer"]] for e in view["edges"]],
                                title="GitHub Actions | " + names[target["workflow"]])
    # Reattach each observed relation to the canonical route index; color
    # grouping is presentation, not a new assertion or a deduplication.
    for trace in spec["data"]:
        if trace.get("ids"):
            trace["marker"]["size"] = 9
        elif trace.get("mode") == "lines":
            trace["line"]["width"] = 1
            meta = trace["meta"]
            meta["observations"] = [
                {"relation": view["edges"][i]["relation"], "layer": view["edges"][i]["layer"]}
                for i in meta.get("edge_indices", [])]
    spec["layout"].update(width=1440, height=max(540, 34 * max(map(len, columns)) + 100),
                          xaxis={"visible": False, "range": [-.5, 6.5]},
                          yaxis={"visible": False, "range": [-.04, 1.04]})
    return spec


def figure(graph, ontology, drawing):
    spec = operation_graph_spec(graph, ontology, drawing)
    return None if spec is None else drawing.figure_svg(spec)


def timing_figure(graph, drawing):
    """Display only ranked observed durations using the shared DRAgoWing bar."""
    rows = graph.get("timing_review", {}).get("job_candidates", [])[:8]
    if not rows:
        return None
    labels = [f"{r['repository'].split('/')[1]} {r['run_id']}#{r['attempt']} / {r['job_id']}"
              for r in reversed(rows)]
    values = [r["execution_seconds"] for r in reversed(rows)]
    spec = drawing.bar_figure(labels, values, title="Observed long jobs (seconds)",
                              x_title="seconds", value_suffix=" s", value_format=".1f", orientation="h")
    spec["layout"].update(width=1100, height=420)
    return drawing.figure_svg(spec)


def timing_blocks(graph, image=False):
    def secs(value):
        return f"{value:.2f} 秒" if type(value) in (int, float) else "未計測"

    blocks = [{"type": "text", "text":
               "ジョブ実経過区間（最初の開始→最後の完了）と並列ジョブの合計処理時間は別の量。"
               "workflow全体の経過時間とは区別する。作成→開始には依存待機・割当待機が含まれ得るが、"
               "依存準備完了の時刻が未証明なので内訳は未計測。"
               "環境準備は観測された Set up job の時間だけを明示し、その他の準備はステップ名で確認する。"
               "JUnitは収集attemptの証跡であり、producer attemptは未検証。"
               "個別テスト時間は検証済みartifactの原本で確認する（公開ビューは集計のみ）。"}]
    if image:
        blocks.append({"type": "image", "src": "../media/map/operations-timing.svg",
                       "alt": "観測済みの長時間ジョブ（秒・最大8件）"})
    rows, jobs, receipts = [], [], []
    for o in graph.get("observations", []):
        name = f"{o['repository'].split('/')[1]} / {o['run_id']} #{o['attempt']}"
        report = o.get("timing", {})
        rows.append([name, f"計測 {o.get('timing_status', 'not_collected')} · "
                     f"ジョブ実経過区間 {secs(report.get('job_span_seconds'))} · "
                     f"計測済みジョブ合計 {secs(report.get('sum_measured_job_seconds'))} · "
                     f"計測ジョブ {report.get('measured_jobs', '不明')}/{report.get('actual_jobs', '不明')} · "
                     f"JUnit証跡 {o.get('junit_timing_status', 'not_collected')}"])
        for job in report.get("jobs", []):
            setup = [step.get("execution_seconds") for step in job.get("steps", [])
                     if step.get("name") == "Set up job"]
            setup_seconds = setup[0] if len(setup) == 1 else None
            jobs.append([f"{name} / job {job['job_id']}",
                         f"実行 {secs(job.get('execution_seconds'))} · "
                         f"作成→開始 {secs(job.get('created_to_start_seconds'))} · "
                         f"依存待機・割当待機の内訳 未計測 · "
                         f"runner環境準備 (Set up job) {secs(setup_seconds)}"])
        for receipt in o.get("junit_timing", []):
            receipts.append({"label": f"{name} / artifact {receipt['artifact_id']} — 個別テスト時間の原本",
                             "href": f"https://github.com/{o['repository']}/actions/runs/{o['run_id']}/artifacts/{receipt['artifact_id']}"})
            for item in receipt["reports"]:
                rows.append([f"artifact {receipt['artifact_id']} / {item['report_id'][-12:]}",
                             f"{item['timed_cases']}/{item['cases']} 件計測 · "
                             f"テスト時間合計 {secs(item['case_seconds'])} · "
                             f"欠落 {item['missing_duration']} · 不正 {item['invalid_duration']}"])
    # PSWB accepts at most 500 rows per kv block. Retain every verified row.
    def kv_blocks(values):
        return [{"type": "kv", "rows": values[i:i + 500]} for i in range(0, len(values), 500)]

    blocks.extend(kv_blocks(rows))
    if jobs:
        blocks.append({"type": "section", "title": f"ジョブ実行・待機・runner環境準備（{len(jobs)}件）",
                       "blocks": kv_blocks(jobs)})
    if receipts:
        blocks.append({"type": "links", "items": receipts})
    review = graph.get("timing_review", {})
    steps = review.get("step_candidates", [])[:8]
    if steps:
        blocks.append({"type": "kv", "rows": [
            [f"{s['repository'].split('/')[1]} / {s['run_id']}#{s['attempt']} / "
             f"{s['job_id']} step {s['step_number']} / {s.get('step_name') or '名称不明'}",
             f"{secs(s['execution_seconds'])} · {s.get('conclusion') or '不明'}"] for s in steps]})
    return [{"type": "section", "title": "CI性能 — 計測証跡・長時間処理", "blocks": blocks}]


def blocks(graph, image=False, timing_image=False, spine_image=False, drawing_image=False):
    result = []
    if spine_image:
        result.append({"type": "section", "title": "CIを脊椎とした双方向の構成（概念図）",
                       "blocks": [
                           {"type": "image", "src": "../media/map/operations-spine.svg",
                            "alt": "CIを中央に並べた各ツールの双方向の役割"},
                           {"type": "text", "text": "GitHub Actionsが実行基盤。各ツールは必要に応じて処理や証跡を相互に受け渡す。"
                            "固定的な上下関係ではない。矢印は概念上の受け渡しで、観測済みの依存・実行を意味しない。"}]})
    if drawing_image:
        result.append({"type": "section", "title": "描画の責務（概念図）",
                       "blocks": [
                           {"type": "image", "src": "../media/map/operations-drawing.svg",
                            "alt": "5つの描画責務と共通データの双方向の受け渡し"},
                           {"type": "text", "text": "出力形式が違っても、共通化可能な計算・変換処理は共有する。"
                            "既存の形式を利用し、新しい共通基盤・互換層は作らない。"
                            "概念上の連携であり、観測済みの依存・実行を意味しない。"}]})
    if not graph or not graph.get("declarations"):
        return result + [{"type": "text", "text": "⏸ 運用ビューは未取得・検証不能。実行停止や成功を意味しない。"}]
    result.append({"type": "text", "text": "GitHub Actions が実行基盤。紫＝YAML宣言、青＝実行観測、橙＝証跡・申し送り。"
               "needsは先行ジョブ→待機ジョブ。実行ジョブ名と宣言IDの推測結合はしない。"
               "NagoyActionはRFP検査を提供し、親は共通workflow・fleet証跡を提供する。診断はErr-o-RoadRunnerの申し送りを参照する。"
               "実行は現行HEADのmain/pushの限定サンプルで、未取得は成功でも停止確定でもない。"})
    if image:
        result.append({"type": "image", "src": "../media/map/operations.svg",
                       "alt": "GitHub Actions の運用ビュー（1ワークフロー周辺、全件はJSON）"})
    result.append({"type": "kv", "rows": [
        ["宣言", f"{len(graph['declarations'])} workflows"],
        ["実行観測", f"{len(graph['observations'])} runs/attempts"],
        ["未取得・候補", str(len(graph["gaps"]))],
        ["親の別時点の証跡", f"{graph['fleet']['status']} · {graph['fleet'].get('generatedAt') or '未取得'} · {len(graph['fleet']['statements'])} relations"]]})
    result.append({"type": "links", "items": [{"label": "親のfleet証跡（別時点の原本）", "href": FLEET_URL}]})
    if graph["fleet"]["statements"]:
        from collections import Counter
        counts = Counter(row["relation"] for row in graph["fleet"]["statements"])
        result.append({"type": "kv", "rows": [[relation, str(count)] for relation, count in sorted(counts.items())]})
    result.append({"type": "section", "title": "宣言されたworkflow・job・needs・共通workflow",
        "blocks": [{"type": "kv", "rows": [
            [d["source"]["repository"].split("/")[1] + "/" + Path(d["source"]["path"]).name
             + "@" + d["source"]["revision"][:8],
             "jobs: " + ", ".join(d["jobs"]) + " · needs: " +
             (", ".join(a + " → " + b for a, b in d["needs"]) or "なし") +
             " · calls: " + (", ".join(c["job"] + " → " + c.get("target", "検証不能" + (" (" + c["reference"] + ")" if c.get("reference") else ""))
                                       for c in d["calls"]) or "なし") +
             f" · RFP指摘 {len(d['rfp_findings'])} · 実行 {d['execution']}"]
            for d in graph["declarations"]]}]})
    if graph["observations"]:
        result.append({"type": "section", "title": "観測済みrun・attempt・job・証跡・申し送り",
            "blocks": [{"type": "kv", "rows": [[
                f"{o['repository']} / {o['run_id']} #{o['attempt']}",
                f"{o['conclusion'] or o['status'] or '不明'} · jobs {o['jobs_status']} " +
                ", ".join(str(j["job_id"]) + ":" + str(j["conclusion"] or j["status"])
                          for j in o["jobs"]) +
                f" · artifacts {o['artifacts_status']} {len(o['artifacts'])}件（run単位）" +
                " · handoff " + (", ".join(h["status"] + ":" + str(h["artifact_id"])
                                            for h in o["handoffs"]) or "未取得")]
                for o in graph["observations"]]}]})
        result.append({"type": "links", "items": [
            {"label": f"{o['repository'].split('/')[1]} run {o['run_id']} #{o['attempt']}",
             "href": f"https://github.com/{o['repository']}/actions/runs/{o['run_id']}/attempts/{o['attempt']}"}
            for o in graph["observations"]]})
    if graph["observations"]:
        result.extend(timing_blocks(graph, image=timing_image))
    if graph["gaps"]:
        result.append({"type": "section", "title": "未取得・検証不能（理由はJSONに全件）",
                       "blocks": [{"type": "text", "text": "取得範囲の不足を成功・停止とは扱わない。"}]})
    return result
