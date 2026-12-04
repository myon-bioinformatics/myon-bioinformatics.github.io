"""Declarative CI entry points for myon-bioinformatics.github.io workflows.

Each subcommand replaces an inline multi-line shell, redirect, or heredoc step
so workflows invoke one canonical CLI (NagoyAction ``rfp_workflow_check``).

* ``html-import-published`` -- run published browser pytest inside Docker.
* ``html-import-test``      -- run offline fixture and browser tests inside Docker.
* ``html-import-audit``     -- record Docker image size, layers, and linked apt libs.
* ``repos-api-build``       -- touch ``.nojekyll`` and build ``api/repos.json``.
* ``repos-api-commit``      -- commit and push refreshed catalog files when changed.
* ``repos-api-delta``       -- encode verified catalog delta and update outputs.
* ``stagehand-meta``        -- write ``stagehand-v4-tooling-meta.json``.
* ``wait-http``             -- poll a local HTTP URL until it returns HTTP 200.
* ``capture-screenshots``   -- capture desktop and mobile Playwright screenshots.
* ``verify-vendor``         -- check and recreate ``vendor.lock.json`` snapshot.
* ``verify-assets``         -- verify deterministic ``project_pages.py`` output.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_DOCKER_APT_AUDIT_SCRIPT = r"""set -eu
out="${OUT:-/app/reports}"
roots="${ROOTS:-$(ls -d /root/.cache/ms-playwright/*/ 2>/dev/null | tr '\n' ' ')/usr/local/bin/node /opt/tests/bin/python}"
mkdir -p "$out"
dpkg-query -W -f='${Package}\t${Architecture}\t${Version}\t${Installed-Size}\n' | sort > "$out/html-import-apt-installed.tsv"
apt-mark showmanual | sort > "$out/html-import-apt-manual.txt"
{
  echo "node $(node --version)"
  echo "npm $(npm --version)"
  echo "python $(python --version 2>&1)"
  ls /root/.cache/ms-playwright 2>/dev/null || true
} > "$out/html-import-runtime.txt"
raw="$out/html-import-apt-linked.raw"
: > "$raw"
for unit in $roots; do
  libs=$(find -L "$unit" -name '*.so*' -type f 2>/dev/null | sed 's#/[^/]*$##' | sort -u | tr '\n' ':')
  find -L "$unit" -type f 2>/dev/null | while read -r f; do
    [ "$(od -An -tx1 -N4 "$f" 2>/dev/null | tr -d ' \n')" = 7f454c46 ] || continue
    LD_LIBRARY_PATH="$libs$(dirname "$f")" ldd "$f" 2>/dev/null | awk -v f="$f" '/=> not found/ {print "NOTFOUND\t" f "\t" $1; next} /=> \// {print "LIB\t" $3}' >> "$raw"
  done
done
grep '^NOTFOUND' "$raw" | cut -f2- | sort -u > "$out/html-import-apt-notfound.tsv" || true
grep '^LIB' "$raw" | cut -f2 | sort -u | while read -r lib; do
  path=$(readlink -f "$lib")
  pkg=$(dpkg-query -S "$path" 2>/dev/null | head -1 | cut -d: -f1)
  [ -n "$pkg" ] || pkg=$(dpkg-query -S "${path#/usr}" 2>/dev/null | head -1 | cut -d: -f1)
  printf '%s\t%s\n' "${pkg:-(not from apt)}" "$lib"
done | sort > "$out/html-import-apt-linked.tsv"
rm -f "$raw"
echo "installed packages: $(wc -l < "$out/html-import-apt-installed.tsv")"
echo "manually installed: $(wc -l < "$out/html-import-apt-manual.txt")"
echo "libraries not found: $(wc -l < "$out/html-import-apt-notfound.tsv")"
echo "apt packages that provide a loaded library: $(cut -f1 "$out/html-import-apt-linked.tsv" | sort -u | wc -l)"
cut -f1 "$out/html-import-apt-linked.tsv" | sort -u
echo "--- manually installed (apt-mark showmanual) ---"
cat "$out/html-import-apt-manual.txt"
echo "--- libraries ldd could not resolve (binary, library) ---"
cat "$out/html-import-apt-notfound.tsv"
"""


def _run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT, check=True, **kwargs)


def _append_file(env_name: str, text: str) -> None:
    target = os.environ.get(env_name)
    if target:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(text)


def cmd_html_import_published() -> int:
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "test-results").mkdir(exist_ok=True)
    _run([
        "docker", "run", "--rm", "--ipc=host",
        "-e", "HTML_TOOL_BASE_URL",
        "-v", f"{ROOT}/reports:/app/reports",
        "-v", f"{ROOT}/test-results:/app/test-results",
        "html-import-test",
        "python", "-m", "pytest", "tests/test_site.py", "-q",
        "-k", "html_import_in_a_browser", "--junitxml=reports/html-import-browser.xml",
    ])
    return 0


def cmd_html_import_test() -> int:
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "test-results").mkdir(exist_ok=True)
    _run([
        "docker", "run", "--rm", "--ipc=host",
        "-v", f"{ROOT}/reports:/app/reports",
        "-v", f"{ROOT}/test-results:/app/test-results",
        "html-import-test",
    ])
    return 0


def cmd_html_import_audit() -> int:
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    size = _run(["docker", "image", "inspect", "html-import-test", "--format", "{{.Size}}"],
                capture_output=True, text=True).stdout
    (reports / "html-import-image-size.txt").write_text(size, encoding="utf-8")
    layers = _run(["docker", "history", "--no-trunc", "--format", "{{.Size}} {{.CreatedBy}}", "html-import-test"],
                  capture_output=True, text=True).stdout
    (reports / "html-import-image-layers.txt").write_text(layers, encoding="utf-8")
    print(f"image size (bytes): {size.strip()}")
    print(layers, end="")
    _run([
        "docker", "run", "--rm", "-i", "--entrypoint", "sh",
        "-v", f"{reports}:/app/reports",
        "html-import-test", "-s",
    ], input=_DOCKER_APT_AUDIT_SCRIPT, text=True)
    return 0


def cmd_repos_api_build() -> int:
    (ROOT / ".nojekyll").touch()
    _run([
        "uv", "run", "--locked", "--only-group", "catalog",
        "python", "scripts/repos_catalog.py",
        "--owner", "myon-bioinformatics",
        "--output", "api/repos.json",
        "--weekly", "docs/weekly-view.md",
    ])
    return 0


def cmd_repos_api_commit() -> int:
    files = ["api/repos.json", ".nojekyll", "docs/weekly-view.md"]
    status = _run(["git", "status", "--porcelain", "--", *files],
                  capture_output=True, text=True).stdout.strip()
    if not status:
        return 0
    base_sha = _run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    diff = subprocess.run(["git", "diff", "--quiet", "--", "api/repos.json"], cwd=ROOT)
    api_changed = "true" if diff.returncode != 0 else "false"
    _run(["git", "config", "user.name", "github-actions[bot]"])
    _run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"])
    _run(["git", "add", *files])
    _run(["git", "commit", "-m", "chore: refresh repos API"])
    token = os.environ["GITHUB_TOKEN"]
    repo = os.environ["GITHUB_REPOSITORY"]
    subprocess.run(
        ["git", "push", f"https://x-access-token:{token}@github.com/{repo}.git", "HEAD:main"],
        cwd=ROOT, check=True,
    )
    target_sha = _run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    _append_file("GITHUB_OUTPUT", f"api_changed={api_changed}\nbase_sha={base_sha}\ntarget_sha={target_sha}\n")
    return 0


def cmd_repos_api_delta(base_sha: str, target_sha: str, runner_temp: Path) -> int:
    before = runner_temp / "repos-before.json"
    out = runner_temp / "repos-api-update.json"
    raw = _run(["git", "show", f"{base_sha}:api/repos.json"], capture_output=True).stdout
    before.write_bytes(raw)
    res = _run([
        sys.executable, "-S", "scripts/repos_catalog_delta.py", "--mode", "encode",
        "--talkcompress-root", ".test-deps/TalkCompress",
        "--repository", os.environ["GITHUB_REPOSITORY"],
        "--base-sha", base_sha, "--target-sha", target_sha,
        "--before", str(before), "--input", "api/repos.json",
        "--output", str(out),
    ], capture_output=True, text=True)
    _append_file("GITHUB_STEP_SUMMARY", res.stdout)
    if out.is_file():
        _append_file("GITHUB_OUTPUT", "available=true\n")
    return 0


def cmd_stagehand_meta() -> int:
    res = _run(["uv", "run", "--locked", "--only-group", "test", "python", "scripts/stagehand_tooling_meta.py"],
               capture_output=True)
    (ROOT / "stagehand-v4-tooling-meta.json").write_bytes(res.stdout)
    return 0


def cmd_wait_http(url: str) -> int:
    for attempt in range(50):
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return 0
        except Exception:
            if attempt == 49:
                raise
            time.sleep(0.1)
    return 0


def cmd_capture_screenshots(site_dir: Path, port: int) -> int:
    url = f"http://127.0.0.1:{port}/index.html"
    log = Path("/tmp/github-io-http.log").open("w", encoding="utf-8")
    server = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "--directory", str(site_dir)],
        cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
    )
    try:
        cmd_wait_http(url)
        for viewport, name in (("1440,900", "github-io-desktop-1440x900.png"),
                               ("390,844", "github-io-mobile-390x844.png")):
            _run(["npx", "playwright", "screenshot", "--browser=chromium", f"--viewport-size={viewport}", url, name])
    finally:
        server.terminate()
        server.wait(timeout=5)
        log.close()
    return 0


def cmd_verify_vendor() -> int:
    _run([sys.executable, "-S", ".vendor-sync-tools/vendor_sync.py", "check", "--manifest", "vendor.lock.json"])
    _run([sys.executable, "-S", ".vendor-sync-tools/vendor_sync.py", "recreate", "--manifest", "vendor.lock.json"])
    return 0


def cmd_verify_assets(runner_temp: Path) -> int:
    first = runner_temp / "web-ui-assets"
    second = runner_temp / "web-ui-assets-repeat"
    _run(["uv", "run", "--locked", "--only-group", "pages", "python", "scripts/project_pages.py", "--output", str(first)])
    _run(["uv", "run", "--locked", "--only-group", "pages", "python", "scripts/project_pages.py", "--output", str(second)])
    _run(["diff", "-r", str(first), str(second)])
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("html-import-published", help="Run published browser pytest inside Docker.")
    sub.add_parser("html-import-test", help="Run offline fixture and browser tests inside Docker.")
    sub.add_parser("html-import-audit", help="Record Docker image size, layers, and linked apt libs.")
    sub.add_parser("repos-api-build", help="Touch .nojekyll and build api/repos.json.")
    sub.add_parser("repos-api-commit", help="Commit and push refreshed catalog files when changed.")
    delta = sub.add_parser("repos-api-delta", help="Encode verified catalog delta.")
    delta.add_argument("--base-sha", default=os.environ.get("BASE_SHA", ""))
    delta.add_argument("--target-sha", default=os.environ.get("TARGET_SHA", ""))
    delta.add_argument("--runner-temp", type=Path, default=Path(os.environ.get("RUNNER_TEMP", "/tmp")))
    sub.add_parser("stagehand-meta", help="Write stagehand-v4-tooling-meta.json.")
    wait = sub.add_parser("wait-http", help="Poll a local HTTP URL until HTTP 200.")
    wait.add_argument("--url", required=True)
    shots = sub.add_parser("capture-screenshots", help="Capture desktop and mobile Playwright screenshots.")
    shots.add_argument("--site", type=Path, default=ROOT / ".generated-site")
    shots.add_argument("--port", type=int, default=8000)
    sub.add_parser("verify-vendor", help="Check and recreate vendor.lock.json snapshot.")
    assets = sub.add_parser("verify-assets", help="Verify deterministic project_pages.py output.")
    assets.add_argument("--runner-temp", type=Path, default=Path(os.environ.get("RUNNER_TEMP", "/tmp")))
    args = parser.parse_args(argv)
    handlers = {
        "html-import-published": cmd_html_import_published,
        "html-import-test": cmd_html_import_test,
        "html-import-audit": cmd_html_import_audit,
        "repos-api-build": cmd_repos_api_build,
        "repos-api-commit": cmd_repos_api_commit,
        "stagehand-meta": cmd_stagehand_meta,
        "verify-vendor": cmd_verify_vendor,
    }
    if args.command in handlers:
        return handlers[args.command]()
    if args.command == "repos-api-delta":
        return cmd_repos_api_delta(args.base_sha, args.target_sha, args.runner_temp)
    if args.command == "wait-http":
        return cmd_wait_http(args.url)
    if args.command == "capture-screenshots":
        return cmd_capture_screenshots(args.site, args.port)
    return cmd_verify_assets(args.runner_temp)


if __name__ == "__main__":
    raise SystemExit(main())
