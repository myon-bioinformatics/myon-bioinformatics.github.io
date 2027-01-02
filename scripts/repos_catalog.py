#!/usr/bin/env python3
"""Build api/repos.json from public GitHub repositories and their README summaries.

``--honesty`` writes api/honesty.json: open issues, ``bug`` / ``limitation`` labels, stale issues and
pull requests, recent CI failures, whether a tests folder exists, and code-scanning counts when GitHub
exposes them. The portfolio only draws that JSON."""

import argparse, base64, gzip, json, os, re, stat, tempfile
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from http.client import HTTPException
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

import gh_identity
from cli_args import github_links

TIMEOUT_SECONDS = 30
MAX_FAILED_JOB_RUNS = 5
MAX_DEPLOY_JOB_RUNS = 3
SUMMARY_LIMIT = 300
PAGES_ROOT_LIMIT = 16 * 1024 * 1024
PAGES_ROOT_TIMEOUT = 10
PAGES_ROOT_WORKERS = 4
HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$")
HR_RE = re.compile(r"^\s*([-*_])\1{2,}\s*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def get_json(path):
    with gh_identity.operation(timeout=TIMEOUT_SECONDS):
        return gh_identity.request("GET", path, transport="urllib", timeout=TIMEOUT_SECONDS)


def fetch_all_repos(owner):
    repos = []
    page = 1
    while True:
        url = f"users/{owner}/repos?per_page=100&page={page}&type=owner"
        batch = get_json(url)
        if not batch:
            return repos
        repos.extend(batch)
        if len(batch) < 100:
            return repos
        page += 1


def fetch_readme(owner, name):
    """Return (markdown_text, raw_download_url), or (None, None) for no README."""
    url = f"repos/{owner}/{name}/readme"
    try:
        payload = get_json(url)
    except gh_identity.Error as error:
        if error.code == "not_found_or_inaccessible":
            return None, None
        raise

    if payload.get("encoding") != "base64":
        return None, None
    text = base64.b64decode(payload["content"]).decode("utf-8", errors="replace")
    return text, payload.get("download_url")


def _is_noise_line(line):
    stripped = line.strip()
    if HR_RE.match(stripped) or stripped.startswith("|"):
        return True
    without_media = re.sub(r"\[!\[.*?\]\(.*?\)\]\(.*?\)", "", stripped)
    without_media = re.sub(r"!\[.*?\]\(.*?\)", "", without_media)
    without_html = re.sub(r"<[^>]+>", "", without_media)
    return not without_html.strip()


def _outside_fences(lines):
    """Keep original line indices, skipping fenced examples in both title and summary."""
    fence = None
    for index, line in enumerate(lines):
        match = FENCE_RE.match(line)
        if fence is not None:
            if match and match[1][0] == fence[0] and len(match[1]) >= len(fence) and not match[2].strip():
                fence = None
            continue
        if match:
            fence = match[1]
        else:
            yield index, line


def extract_heading_and_summary(readme_text):
    """Extract the first H1-H3 heading and the first meaningful following paragraph."""
    if not readme_text:
        return None, None

    lines = list(_outside_fences(readme_text.splitlines()))
    heading = next(
        ((match.group(2).strip(), index) for index, line in lines
         if (match := HEADING_RE.match(line))),
        None,
    )
    if heading is None:
        return None, None

    title, heading_index = heading
    paragraph = []
    for index, line in lines:
        if index <= heading_index:
            continue
        stripped = line.strip()
        if not stripped:
            if paragraph:
                break
            continue
        if HEADING_RE.match(line):
            break
        if not _is_noise_line(line):
            paragraph.append(stripped.lstrip("> ").strip())

    if not paragraph:
        return title, None

    summary = re.sub(r"\s+", " ", " ".join(paragraph)).strip()
    if len(summary) > SUMMARY_LIMIT:
        summary = summary[:SUMMARY_LIMIT].rstrip() + "…"
    return title, summary or None


def pages_url(owner, repo):
    """The active repository's Pages root; archived projects keep their repository metadata, not a public Pages link."""
    if repo.get("archived") or not repo.get("has_pages"):
        return None
    return github_links(f"{owner}/{repo['name']}")["pages"]


class _PagesRootNoRedirect(HTTPRedirectHandler):
    """Only the discovered canonical GitHub Pages root; never fetch a redirected third-party page."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def observe_pages_root(url):
    """One initial HTML response, independent of its subresources and the browser DOM."""
    row = {"url": url, "observedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    deadline = monotonic() + PAGES_ROOT_TIMEOUT
    request = Request(url, headers={"Accept": "text/html, application/xhtml+xml",
                                    "Accept-Encoding": "identity", "User-Agent": "portfolio-honesty"})
    try:
        with build_opener(_PagesRootNoRedirect()).open(request, timeout=PAGES_ROOT_TIMEOUT) as response:
            if response.status != 200 or response.geturl() != url:
                return {**row, "status": "unexpected_response", "httpStatus": response.status}
            if (response.headers.get_content_type() not in {"text/html", "application/xhtml+xml"}
                    or response.headers.get("Content-Encoding", "identity").lower() != "identity"):
                return {**row, "status": "unexpected_response", "httpStatus": response.status}
            length = response.headers.get("Content-Length")
            if length is not None and length.isdecimal() and int(length) > PAGES_ROOT_LIMIT:
                return {**row, "status": "too_large"}
            data = bytearray()
            while True:
                if monotonic() >= deadline:
                    return {**row, "status": "unavailable"}
                chunk = response.read(min(64 * 1024, PAGES_ROOT_LIMIT + 1 - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
                if len(data) > PAGES_ROOT_LIMIT:
                    return {**row, "status": "too_large"}
            if (not data or (length is not None and (not length.isdecimal() or int(length) != len(data)))
                    or monotonic() >= deadline):
                return {**row, "status": "unexpected_response"}
            return {**row, "status": "ok", "bytes": len(data),
                    "gzipBytes": len(gzip.compress(data, mtime=0))}
    except HTTPError as error:
        error.close()
        return {**row, "status": "redirect" if 300 <= error.code < 400 else "http_error",
                "httpStatus": error.code}
    except (URLError, OSError, ValueError, HTTPException):
        return {**row, "status": "unavailable"}


def build(owner):
    entries = []
    for repo in fetch_all_repos(owner):
        if repo.get("fork"):
            continue
        name = repo["name"]
        readme_text, readme_url = fetch_readme(owner, name)
        heading, summary = extract_heading_and_summary(readme_text)
        entry = {
            "name": name,
            "url": repo.get("html_url"),
            "description": repo.get("description"),
            "language": repo.get("language"),
            "topics": repo.get("topics", []),
            "stars": repo.get("stargazers_count", 0),
            "updatedAt": repo.get("updated_at"),
            "homepage": repo.get("homepage") or None,
            "pages": pages_url(owner, repo),
            "readmeHeading": heading,
            "readmeSummary": summary,
            "readmeUrl": readme_url,
        }
        if repo.get("archived"):
            entry["archived"] = True
        entries.append(entry)

    entries.sort(key=lambda entry: entry["name"].lower())
    return {
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "owner": owner,
        "count": len(entries),
        "repos": entries,
    }


def _search(query):
    """A complete result only; keep the last published observation if GitHub reports partial results."""
    items, seen, total = [], set(), None
    for page in range(1, 11):
        payload = get_json(f"search/issues?q={quote(query)}&per_page=100&page={page}")
        reported = payload.get("total_count")
        if payload.get("incomplete_results") is True or type(reported) is not int or not 0 <= reported <= 1000:
            raise ValueError("GitHub issue search incomplete or outside the 1000-result limit")
        if total is not None and total != reported:
            raise ValueError("GitHub issue search changed while paging")
        total = reported
        batch = payload.get("items")
        if not isinstance(batch, list):
            raise ValueError("GitHub issue search has no item list")
        for item in batch:
            key = (item.get("repository_url"), item.get("number"))
            if key in seen:
                raise ValueError("GitHub issue search repeated an item while paging")
            seen.add(key)
            items.append(item)
        if len(items) == total:
            return items
        if len(batch) < 100 or len(items) > total:
            break
    raise ValueError("GitHub issue search returned only part of its reported total")


def _optional(path):
    try:
        return get_json(path)
    except gh_identity.Error as error:
        if error.code in {"not_found_or_inaccessible", "forbidden", "gone", "permission_or_rate_limit"}:
            return None
        raise


def _age_days(stamp, now):
    if not stamp:
        return 0
    then = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return (now - then).days


def _collect_ci_jobs(owner, name, workflow):
    """Collect bounded job-level failure, failure-identity, and non-PR Pages deploy outcomes."""
    selected = []
    seen = set()
    failed_picked = 0
    deploy_picked = 0
    for run in workflow:
        run_id = run.get("id")
        if not isinstance(run_id, int) or run_id in seen:
            continue
        is_failed = run.get("conclusion") == "failure"
        is_deploy = (
            run.get("name") == "Pages"
            and run.get("event") != "pull_request"
            and run.get("conclusion") is not None
        )
        pick = False
        if is_failed and failed_picked < MAX_FAILED_JOB_RUNS:
            failed_picked += 1
            pick = True
        if is_deploy and deploy_picked < MAX_DEPLOY_JOB_RUNS:
            deploy_picked += 1
            pick = True
        if pick:
            seen.add(run_id)
            selected.append(run)

    observed_runs = 0
    unobserved_runs = 0
    failed_jobs = {}
    failure_identity = {"sampled": 0, "succeeded": 0, "failed": 0, "skipped": 0}
    deploy = {"sampled": 0, "succeeded": 0, "failed": 0, "skipped": 0}
    for run in selected:
        payload = _optional(f"repos/{owner}/{name}/actions/runs/{run['id']}/jobs?per_page=100")
        if not (isinstance(payload, dict) and isinstance(payload.get("jobs"), list)):
            unobserved_runs += 1
            continue
        observed_runs += 1
        for job in payload["jobs"]:
            job_name = job.get("name") or "(名称不明)"
            conclusion = job.get("conclusion")
            if run.get("conclusion") == "failure" and conclusion == "failure":
                failed_jobs[job_name] = failed_jobs.get(job_name, 0) + 1
            if "failure-identity" in job_name.lower():
                failure_identity["sampled"] += 1
                failure_identity["succeeded"] += conclusion == "success"
                failure_identity["failed"] += conclusion == "failure"
                failure_identity["skipped"] += conclusion == "skipped"
            if run.get("name") == "Pages" and job_name.lower() == "deploy":
                deploy["sampled"] += 1
                deploy["succeeded"] += conclusion == "success"
                deploy["failed"] += conclusion == "failure"
                deploy["skipped"] += conclusion == "skipped"
    return {
        "observedRuns": observed_runs,
        "unobservedRuns": unobserved_runs,
        "failedJobs": failed_jobs,
        "failureIdentity": failure_identity,
        "deploy": deploy,
    }


def build_honesty(owner, *, now=None):
    """Open issues, labeled limitations, stale work, CI failures, tests folders and scanning counts."""
    now = now or datetime.now(timezone.utc)
    day14 = (now - timedelta(days=14)).strftime("%Y-%m-%d")
    day30 = (now - timedelta(days=30)).strftime("%Y-%m-%d")
    repos = [repo for repo in fetch_all_repos(owner) if not repo.get("fork") and not repo.get("private")]
    issues = _search(f"user:{owner} is:public is:issue is:open")
    pulls = _search(f"user:{owner} is:public is:pr is:open")
    labeled = []
    by_repo = {repo["name"]: {"name": repo["name"], "archived": bool(repo.get("archived")),
                              "openIssues": 0, "openPulls": 0, "labeled": [], "otherOpen": [],
                              "staleIssues14": 0, "staleIssues30": 0, "stalePulls14": 0, "stalePulls30": 0,
                              "ci": {"sampled": 0, "failed": 0, "latest": None, "observed": False},
                              "tests": None, "codeScanning": None} for repo in repos}
    for item in issues:
        name = (item.get("repository_url") or "").rsplit("/", 1)[-1]
        row = by_repo.get(name)
        if not row:
            continue
        row["openIssues"] += 1
        labels = [label["name"] if isinstance(label, dict) else str(label) for label in item.get("labels") or []]
        if any(label.casefold() in {"bug", "limitation"} for label in labels):
            detail = {"repo": name, "number": item.get("number"), "title": item.get("title") or "",
                      "url": item.get("html_url") or "", "labels": labels, "updatedAt": item.get("updated_at")}
            labeled.append(detail)
            row["labeled"].append(detail)
        else:
            row["otherOpen"].append({"kind": "issue", "number": item.get("number"),
                                     "title": item.get("title") or "", "url": item.get("html_url") or ""})
        age = _age_days(item.get("updated_at"), now)
        row["staleIssues14"] += age >= 14
        row["staleIssues30"] += age >= 30
    for item in pulls:
        name = (item.get("repository_url") or "").rsplit("/", 1)[-1]
        row = by_repo.get(name)
        if not row:
            continue
        row["openPulls"] += 1
        row["otherOpen"].append({"kind": "pr", "number": item.get("number"),
                                 "title": item.get("title") or "", "url": item.get("html_url") or ""})
        age = _age_days(item.get("updated_at"), now)
        row["stalePulls14"] += age >= 14
        row["stalePulls30"] += age >= 30
    for repo in repos:
        if repo.get("archived"):
            continue
        name, row = repo["name"], by_repo[repo["name"]]
        runs = _optional(f"repos/{owner}/{name}/actions/runs?per_page=20")
        if isinstance(runs, dict):
            workflow = runs.get("workflow_runs") or []
            by_workflow = {}
            for run in workflow:
                name_ = run.get("name") or "(名称不明)"
                counts = by_workflow.setdefault(name_, {"sampled": 0, "failed": 0})
                counts["sampled"] += 1
                counts["failed"] += run.get("conclusion") == "failure"
            row["ci"] = {"sampled": len(workflow),
                         "failed": sum(run.get("conclusion") == "failure" for run in workflow),
                         "latest": (workflow[0].get("conclusion") if workflow else None), "observed": True,
                         "byWorkflow": by_workflow,
                         "jobs": _collect_ci_jobs(owner, name, workflow)}
        tests = _optional(f"repos/{owner}/{name}/contents/tests")
        if tests is None:
            tests = _optional(f"repos/{owner}/{name}/contents/test")
        row["tests"] = tests is not None
        alerts = _optional(f"repos/{owner}/{name}/code-scanning/alerts?state=open&per_page=100")
        row["codeScanning"] = len(alerts) if isinstance(alerts, list) else None
    # 🌐 Only public, active repositories with canonical Pages roots. No images,
    # subordinate pages or script requests; unreachable roots remain observable gaps.
    roots = [(repo["name"], url) for repo in repos if (url := pages_url(owner, repo))]
    if roots:
        with ThreadPoolExecutor(max_workers=PAGES_ROOT_WORKERS) as pool:
            for (name, _), observation in zip(roots, pool.map(observe_pages_root, (url for _, url in roots)), strict=True):
                by_repo[name]["pageRoot"] = observation
    rows = [by_repo[repo["name"]] for repo in sorted(repos, key=lambda repo: repo["name"].lower())]
    totals = {key: sum(row[key] for row in rows) for key in
              ("openIssues", "openPulls", "staleIssues14", "staleIssues30", "stalePulls14", "stalePulls30")}
    totals["labeled"] = sum(len(row["labeled"]) for row in rows)
    totals["ciFailed"] = sum(row["ci"]["failed"] for row in rows)
    totals["ciSampled"] = sum(row["ci"]["sampled"] for row in rows)
    totals["missingTests"] = sum(row["tests"] is False for row in rows)
    scanned = [row["codeScanning"] for row in rows if isinstance(row["codeScanning"], int)]
    totals["codeScanning"] = sum(scanned) if scanned else None
    return {"generatedAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "owner": owner, "day14": day14, "day30": day30,
            "count": len(rows), "repos": rows, "totals": totals, "labeled": labeled}


def _write(path, payload):
    output_dir = os.path.dirname(path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=output_dir or ".", delete=False) as output:
            temporary = output.name
            json.dump(payload, output, ensure_ascii=False, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        mode = stat.S_IMODE(os.stat(path).st_mode) if os.path.exists(path) else 0o644
        os.chmod(temporary, mode)
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            os.unlink(temporary)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", default="myon-bioinformatics")
    parser.add_argument("--output", default="api/repos.json")
    parser.add_argument("--honesty", default="", help="write the honesty observation JSON to this path")
    args = parser.parse_args(argv)

    _write(args.output, build(args.owner))
    if args.honesty:
        _write(args.honesty, build_honesty(args.owner))


if __name__ == "__main__":
    main()
