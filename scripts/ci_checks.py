#!/usr/bin/env python3
"""Declarative CI helpers for uncontested myon-bioinformatics.github.io workflows."""

from __future__ import annotations

import argparse
import filecmp
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]

_cli_spec = importlib.util.spec_from_file_location("ghio_ci_cli_args", ROOT / "vendor" / "cli_args.py")
_cli_args = importlib.util.module_from_spec(_cli_spec)
sys.modules[_cli_spec.name] = _cli_args
_cli_spec.loader.exec_module(_cli_args)


def _run(argv: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None,
         check: bool = True, capture: bool = False) -> _cli_args.CommandResult:
    res = _cli_args.run_command(
        _cli_args.Command(argv),
        cwd=cwd,
        env=env,
        capture=capture,
    )
    if check and res.returncode != 0:
        raise subprocess.CalledProcessError(
            res.returncode if res.returncode is not None else 1,
            argv,
            res.stdout,
            res.stderr,
        )
    return res


def _cmd_run_html_import_published(_args: argparse.Namespace) -> int:
    (ROOT / "reports").mkdir(parents=True, exist_ok=True)
    (ROOT / "test-results").mkdir(parents=True, exist_ok=True)
    _run(
        [
            "docker", "run", "--rm", "--ipc=host",
            "-e", "HTML_TOOL_BASE_URL",
            "-v", f"{ROOT / 'reports'}:/app/reports",
            "-v", f"{ROOT / 'test-results'}:/app/test-results",
            "html-import-test",
            "python", "-m", "pytest", "tests/test_site.py", "-q",
            "-k", "html_import_in_a_browser",
            "--junitxml=reports/html-import-browser.xml",
        ],
        cwd=ROOT,
    )
    return 0


def _cmd_run_html_import_docker(_args: argparse.Namespace) -> int:
    (ROOT / "reports").mkdir(parents=True, exist_ok=True)
    (ROOT / "test-results").mkdir(parents=True, exist_ok=True)
    _run(
        [
            "docker", "run", "--rm", "--ipc=host",
            "-v", f"{ROOT / 'reports'}:/app/reports",
            "-v", f"{ROOT / 'test-results'}:/app/test-results",
            "html-import-test",
        ],
        cwd=ROOT,
    )
    return 0


_INSPECT_CONTAINER_SH = """set -eu
out="${OUT:-/app/reports}"
roots="${ROOTS:-$(ls -d /root/.cache/ms-playwright/*/ 2>/dev/null | tr '\\n' ' ')/usr/local/bin/node /opt/tests/bin/python}"
mkdir -p "$out"
dpkg-query -W -f='${Package}\\t${Architecture}\\t${Version}\\t${Installed-Size}\\n' | sort > "$out/html-import-apt-installed.tsv"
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
  libs=$(find -L "$unit" -name '*.so*' -type f 2>/dev/null | sed 's#/[^/]*$##' | sort -u | tr '\\n' ':')
  find -L "$unit" -type f 2>/dev/null | while read -r f; do
    [ "$(od -An -tx1 -N4 "$f" 2>/dev/null | tr -d ' \\n')" = 7f454c46 ] || continue
    LD_LIBRARY_PATH="$libs$(dirname "$f")" ldd "$f" 2>/dev/null | awk -v f="$f" '/=> not found/ {print "NOTFOUND\\t" f "\\t" $1; next} /=> \\// {print "LIB\\t" $3}' >> "$raw"
  done
done
grep '^NOTFOUND' "$raw" | cut -f2- | sort -u > "$out/html-import-apt-notfound.tsv" || true
grep '^LIB' "$raw" | cut -f2 | sort -u | while read -r lib; do
  path=$(readlink -f "$lib")
  pkg=$(dpkg-query -S "$path" 2>/dev/null | head -1 | cut -d: -f1)
  [ -n "$pkg" ] || pkg=$(dpkg-query -S "${path#/usr}" 2>/dev/null | head -1 | cut -d: -f1)
  printf '%s\\t%s\\n' "${pkg:-(not from apt)}" "$lib"
done | sort > "$out/html-import-apt-linked.tsv"
rm -f "$raw"
"""


def _cmd_inspect_html_import_image(_args: argparse.Namespace) -> int:
    reports = ROOT / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    size_res = _run(["docker", "image", "inspect", "html-import-test", "--format", "{{.Size}}"], cwd=ROOT, capture=True)
    (reports / "html-import-image-size.txt").write_text(size_res.stdout, encoding="utf-8")
    layers_res = _run(["docker", "history", "--no-trunc", "--format", "{{.Size}} {{.CreatedBy}}", "html-import-test"], cwd=ROOT, capture=True)
    (reports / "html-import-image-layers.txt").write_text(layers_res.stdout, encoding="utf-8")
    print(f"image size (bytes): {size_res.stdout.strip()}")
    print(layers_res.stdout)
    _cli_args.run_command(
        _cli_args.Command(["docker", "run", "--rm", "-i", "--entrypoint", "sh", "-v", f"{reports}:/app/reports", "html-import-test", "-s"]),
        cwd=ROOT,
        stdin=_INSPECT_CONTAINER_SH,
        capture=True,
    )
    return 0


def _cmd_commit_repos_api(_args: argparse.Namespace) -> int:
    files = ["api/repos.json", ".nojekyll", "docs/weekly-view.md"]
    status_res = _run(["git", "status", "--porcelain", "--", *files], cwd=ROOT, capture=True)
    if not status_res.stdout.strip():
        return 0
    base_sha = _run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture=True).stdout.strip()
    diff_res = _run(["git", "diff", "--quiet", "--", "api/repos.json"], cwd=ROOT, check=False)
    api_changed = "true" if diff_res.returncode != 0 else "false"
    _run(["git", "config", "user.name", "github-actions[bot]"], cwd=ROOT)
    _run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], cwd=ROOT)
    _run(["git", "add", *files], cwd=ROOT)
    _run(["git", "commit", "-m", "chore: refresh repos API"], cwd=ROOT)
    token = os.environ["GITHUB_TOKEN"]
    repo = os.environ["GITHUB_REPOSITORY"]
    _run(["git", "push", f"https://x-access-token:{token}@github.com/{repo}.git", "HEAD:main"], cwd=ROOT)
    target_sha = _run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture=True).stdout.strip()
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with Path(gh_out).open("a", encoding="utf-8") as fh:
            fh.write(f"api_changed={api_changed}\nbase_sha={base_sha}\ntarget_sha={target_sha}\n")
    return 0


def _cmd_prepare_catalog_delta(_args: argparse.Namespace) -> int:
    base_sha = os.environ["BASE_SHA"]
    target_sha = os.environ["TARGET_SHA"]
    repo = os.environ["GITHUB_REPOSITORY"]
    runner_temp = Path(os.environ["RUNNER_TEMP"])
    before_path = runner_temp / "repos-before.json"
    out_path = runner_temp / "repos-api-update.json"
    show_res = _run(["git", "show", f"{base_sha}:api/repos.json"], cwd=ROOT, capture=True)
    before_path.write_text(show_res.stdout, encoding="utf-8")
    delta_res = _run(
        [
            "python", "-S", "scripts/repos_catalog_delta.py", "--mode", "encode",
            "--talkcompress-root", ".test-deps/TalkCompress",
            "--repository", repo, "--base-sha", base_sha, "--target-sha", target_sha,
            "--before", str(before_path), "--input", "api/repos.json",
            "--output", str(out_path),
        ],
        cwd=ROOT,
        capture=True,
    )
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path and delta_res.stdout:
        with Path(summary_path).open("a", encoding="utf-8") as fh:
            fh.write(delta_res.stdout)
    if out_path.is_file():
        gh_out = os.environ.get("GITHUB_OUTPUT")
        if gh_out:
            with Path(gh_out).open("a", encoding="utf-8") as fh:
                fh.write("available=true\n")
    return 0


def _cmd_write_stagehand_meta(_args: argparse.Namespace) -> int:
    res = _run([sys.executable, "scripts/stagehand_tooling_meta.py"], cwd=ROOT, capture=True)
    (ROOT / "stagehand-v4-tooling-meta.json").write_text(res.stdout, encoding="utf-8")
    return 0


def _cmd_capture_stagehand_screenshots(_args: argparse.Namespace) -> int:
    proc = subprocess.Popen(
        [sys.executable, "-m", "http.server", "8000", "--directory", ".generated-site"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        url = "http://127.0.0.1:8000/index.html"
        for attempt in range(50):
            try:
                with urllib.request.urlopen(url, timeout=1) as response:
                    if response.status == 200:
                        break
            except Exception:
                if attempt == 49:
                    raise
                time.sleep(0.1)
        for viewport, filename in (("1440,900", "github-io-desktop-1440x900.png"), ("390,844", "github-io-mobile-390x844.png")):
            _run(["npx", "playwright", "screenshot", "--browser=chromium", f"--viewport-size={viewport}", url, filename], cwd=ROOT)
    finally:
        proc.terminate()
        proc.wait(timeout=10)
    return 0


def _dirs_equal(a: Path, b: Path) -> bool:
    cmp = filecmp.dircmp(a, b)
    if cmp.left_only or cmp.right_only or cmp.diff_files or cmp.funny_files:
        return False
    return all(_dirs_equal(a / sub, b / sub) for sub in cmp.common_dirs)


def _cmd_verify_web_ui_assets(_args: argparse.Namespace) -> int:
    runner_temp = Path(os.environ["RUNNER_TEMP"])
    first = runner_temp / "web-ui-assets"
    second = runner_temp / "web-ui-assets-repeat"
    for target in (first, second):
        if target.exists():
            shutil.rmtree(target)
        _run([sys.executable, "scripts/project_pages.py", "--output", str(target)], cwd=ROOT)
    if not _dirs_equal(first, second):
        raise SystemExit("generated web-ui assets are not deterministic")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run-html-import-published").set_defaults(func=_cmd_run_html_import_published)
    sub.add_parser("run-html-import-docker").set_defaults(func=_cmd_run_html_import_docker)
    sub.add_parser("inspect-html-import-image").set_defaults(func=_cmd_inspect_html_import_image)
    sub.add_parser("commit-repos-api").set_defaults(func=_cmd_commit_repos_api)
    sub.add_parser("prepare-catalog-delta").set_defaults(func=_cmd_prepare_catalog_delta)
    sub.add_parser("write-stagehand-meta").set_defaults(func=_cmd_write_stagehand_meta)
    sub.add_parser("capture-stagehand-screenshots").set_defaults(func=_cmd_capture_stagehand_screenshots)
    sub.add_parser("verify-web-ui-assets").set_defaults(func=_cmd_verify_web_ui_assets)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
