#!/usr/bin/env python3
"""Declarative CI helpers for uncontested myon-bioinformatics.github.io workflows."""

from __future__ import annotations

import argparse
import filecmp
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request

from scripts.cli_support import cli_args as _cli_args

ROOT = Path(__file__).resolve().parents[1]




def _run(argv: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None,
         check: bool = True, capture: bool = False,
         stdin: str | None = None) -> _cli_args.CommandResult:
    return _cli_args.run_command(
        _cli_args.Command(argv),
        cwd=cwd or ROOT,
        env=env,
        capture=True if stdin is not None else capture,
        stdin=stdin,
        check=check,
    )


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


_PAGES_AUDIO_CLIPBOARD_JS = 'import { chromium } from \'playwright\';\nimport assert from \'node:assert/strict\';\nimport { readFileSync } from \'node:fs\';\nimport { createHash } from \'node:crypto\';\nconst dir = \'_site/tools/vendor/\';\nconst receipt = JSON.parse(readFileSync(dir + \'tone-studio.build.json\'));\nassert.equal(createHash(\'sha256\').update(readFileSync(dir + \'tone-studio.min.js\')).digest(\'hex\'), receipt.subset.sha256);\nassert.ok(readFileSync(dir + \'tone-studio.LICENSE.txt\', \'utf8\').includes(\'tone@\'));\nconst browser = await chromium.launch();\ntry {\n  const page = await browser.newPage();\n  await page.addInitScript(() => {\n    window.compositionPolicyViolations = [];\n    document.addEventListener(\'securitypolicyviolation\', event =>\n      window.compositionPolicyViolations.push(event.effectiveDirective + \': \' + event.blockedURI));\n  });\n  const studioOf = async page => {\n    await page.goto(\'http://127.0.0.1:8000/tools/#composition\');\n    await page.locator(\'#listen [data-music-editor]\').waitFor();\n    return page;\n  };\n  const studio = await studioOf(page);\n  await page.waitForFunction(() => document.title === \'🎵 音楽スタジオ\');\n  assert.equal(await studio.locator(\'#listen-lab > h1\').innerText(), \'🎵 音楽スタジオ\');\n  // 🎚 one track sounds here (🎶 コード on the plain sine voice); the others are emptied, so the count is its notes\n  const text = studio.locator(\'[data-track-text]\'), voice = studio.locator(\'[data-track-voice]\');\n  for (const index of [0, 2, 3]) await text.nth(index).fill(\'\');\n  await voice.nth(1).selectOption(\'sine\');\n  await text.nth(1).fill(\'A = I\\nB = V\');\n  await studio.locator(\'#song-order\').fill(\'B A B\');\n  const response = page.waitForResponse(r => r.url().endsWith(\'/tools/vendor/tone-studio.min.js\'), { timeout: 180000 });\n  await studio.locator(\'#song-play\').click();\n  assert.ok((await response).ok());   // 🐍 the first press boots the Pyodide room, then Tone loads\n  await studio.waitForFunction(() => document.querySelector(\'#song-status\')?.textContent === \'9音を再生します。\', null, { timeout: 180000 });\n  const parts = studio.locator(\'#song-sections li\');\n  assert.deepEqual(await parts.allTextContents(), [\'B\', \'A\', \'B\']);\n  await studio.waitForFunction(() => document.querySelector(\'#song-sections li:first-child[aria-current="step"]\'));\n  await studio.waitForFunction(() => document.querySelector(\'#song-sections li:last-child[aria-current="step"]\'));\n  await studio.locator(\'#song-stop\').click();\n  assert.equal(await studio.locator(\'#song-sections [aria-current]\').count(), 0);\n  assert.equal(await studio.locator(\'#song-status\').innerText(), \'停止しました。\');\n  await studio.evaluate(async () => {\n    const { Synth } = await import(\'/tools/vendor/tone-studio.min.js\');\n    const toDestination = Synth.prototype.toDestination;\n    Synth.prototype.toDestination = function () {\n      const voice = toDestination.call(this);\n      const ctx = voice.context.rawContext;\n      const tap = ctx.createAnalyser();\n      tap.fftSize = 4096;\n      const mute = ctx.createGain();\n      mute.gain.value = 0;\n      voice.connect(tap);\n      tap.connect(mute);\n      mute.connect(ctx.destination);\n      window.songSignal = tap;\n      return voice;\n    };\n  });\n  await text.nth(1).fill(\'A = I\');\n  await studio.locator(\'#song-order\').fill(\'A\');\n  await studio.locator(\'#song-key\').selectOption(\'D\');\n  await studio.locator(\'#song-bpm\').fill(\'30\');\n  await studio.locator(\'#song-play\').click();\n  await studio.waitForFunction(() => {\n    const tap = window.songSignal;\n    if (!tap) return false;\n    const signal = new Float32Array(tap.fftSize);\n    tap.getFloatTimeDomainData(signal);\n    if (!signal.some(sample => Math.abs(sample) > 0.0001)) return false;\n    let risingEdges = 0;\n    for (let i = 1; i < signal.length; i++)\n      if (signal[i - 1] <= 0 && signal[i] > 0) risingEdges++;\n    const hz = risingEdges * tap.context.sampleRate / signal.length;\n    return Math.abs(hz - 293.665) < 15;\n  }, null, { timeout: 6000 });\n  await studio.locator(\'#song-stop\').click();\n  assert.deepEqual(await studio.evaluate(() => window.compositionPolicyViolations), []);\n\n  const stalled = await browser.newPage();\n  await stalled.route(\'**/tone-studio.min.js\', route => route.fulfill({\n    contentType: \'text/javascript\',\n    body: \'export const start = () => new Promise(() => {});\',\n  }));\n  const stalledStudio = await studioOf(stalled);\n  await stalledStudio.locator(\'#song-play\').click();\n  await stalledStudio.waitForFunction(() =>\n    document.querySelector(\'#song-status\')?.textContent.includes(\'タイムアウト\'),\n    null, { timeout: 180000 });   // this page boots its own Pyodide room first\n  await stalledStudio.locator(\'#song-play\').click();\n  await stalledStudio.locator(\'#song-stop\').click();\n  assert.equal(await stalledStudio.locator(\'#song-status\').innerText(), \'停止しました。\');\n\n  const map = await browser.newPage({permissions: [\'clipboard-read\', \'clipboard-write\']});\n  await map.goto(\'http://127.0.0.1:8000/tools/?lat=0&lon=0#maps\');   // 🧰 the one screen\'s map panel\n  await map.locator(\'#map [data-copy="apple"]\').click();\n  await map.waitForFunction(() => document.querySelector(\'#map [data-note]\')?.textContent === \'コピーしました。\');\n  assert.equal(await map.evaluate(() => navigator.clipboard.readText()),\n    await map.locator(\'#map [data-open="apple"]\').getAttribute(\'href\'));\n} finally {\n  await browser.close();\n}'

_PAGES_LISTEN_PANEL_JS = 'import { chromium } from \'playwright\';\nimport assert from \'node:assert/strict\';\nimport { existsSync, readFileSync } from \'node:fs\';\nconst dir = \'_site/media/listen/\';\nconst doc = JSON.parse(readFileSync(dir + \'clips.json\'));\nassert.equal(doc.clips.length, 16);\nfor (const clip of doc.clips) {\n  assert.ok(existsSync(dir + clip.wav), clip.wav);\n  for (const scheme of [\'light\', \'dark\']) assert.ok(existsSync(`${dir}spectrum/${clip.id}-${scheme}.svg`), clip.id + scheme);\n}\nconst browser = await chromium.launch();\ntry {\n  const page = await browser.newPage();\n  // 🔇 a sound that cannot load: play() rejects and its button is ▶ again\n  await page.route(\'**/media/listen/noise-bandpass.wav\', route => route.fulfill({ status: 404, body: \'\' }));\n  await page.goto(\'http://127.0.0.1:8000/tools/#listen\');\n  const lab = page.locator(\'#listen-lab\');\n  await lab.waitFor();\n  const initialHash = new URL(page.url()).hash;\n  assert.ok([\'#composition\', \'#listen\'].includes(initialHash));\n  const summary = lab.locator(\'[data-listen-preview] > summary\');\n  const playing = () => page.evaluate(() =>\n    [...document.querySelectorAll(\'#listen-lab audio\')].filter(audio => !audio.paused).map(audio => new URL(audio.src).pathname));\n  const pressed = (id, state) => page.waitForFunction(([id, state]) =>\n    document.querySelector(`#listen-lab [data-clip="${id}"] [data-play]`)?.getAttribute(\'aria-pressed\') === state, [id, state], { timeout: 5000 });\n  const button = id => lab.locator(`[data-clip="${id}"] [data-play]`);\n  assert.equal(await lab.locator(\'audio\').count(), 16);\n  assert.equal(await lab.locator(\'audio[autoplay]\').count(), 0);\n  await page.waitForTimeout(500);\n  assert.deepEqual(await playing(), []);                                    // ▶ nothing plays by itself\n  assert.equal(await button(\'sine\').isHidden(), true);                    // closed by default\n  assert.match(await summary.innerText(), /試聴する/);\n  await summary.focus();\n  await summary.press(\'Enter\');                                             // native keyboard disclosure\n  await button(\'sine\').waitFor();\n  assert.equal(new URL(page.url()).hash, initialHash);\n  assert.deepEqual(await playing(), []);                                    // opening the panel never plays\n  await button(\'sine\').click();\n  await pressed(\'sine\', \'true\');\n  assert.deepEqual(await playing(), [\'/media/listen/sine.wav\']);\n  assert.equal(await button(\'sine\').innerText(), \'⏹ 停止\');\n  await button(\'chord\').click();                                            // one sound at a time\n  await pressed(\'chord\', \'true\');\n  await pressed(\'sine\', \'false\');\n  assert.deepEqual(await playing(), [\'/media/listen/chord.wav\']);\n  await button(\'chord\').click();                                            // ⏹ stops it\n  await pressed(\'chord\', \'false\');\n  assert.deepEqual(await playing(), []);\n  await button(\'sine\').click();\n  await pressed(\'sine\', \'true\');\n  await summary.click();                                                   // closing stops audio and hides clips\n  await pressed(\'sine\', \'false\');\n  assert.equal(await button(\'sine\').isHidden(), true);\n  assert.deepEqual(await playing(), []);\n  await summary.click();                                                   // reopening stays silent\n  await button(\'sine\').waitFor();\n  assert.deepEqual(await playing(), []);\n  await button(\'padded\').click();                                           // 0.8 s: ends by itself, ▶ again\n  await pressed(\'padded\', \'true\');\n  await pressed(\'padded\', \'false\');\n  assert.equal(await button(\'padded\').innerText(), \'▶ 再生\');\n  await button(\'noise-bandpass\').click();\n  await page.waitForFunction(() => document.querySelector(\'#listen-lab [data-clip="noise-bandpass"] audio\').error !== null, null, { timeout: 5000 });\n  await pressed(\'noise-bandpass\', \'false\');\n  assert.equal(await button(\'noise-bandpass\').innerText(), \'▶ 再生\');\n  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });\n  await mobile.goto(\'http://127.0.0.1:8000/tools/#listen\');\n  const mobileLab = mobile.locator(\'#listen-lab\');\n  const mobilePlay = mobileLab.locator(\'[data-clip="sine"] [data-play]\');\n  await mobileLab.waitFor();\n  assert.equal(await mobilePlay.isHidden(), true);\n  await mobileLab.locator(\'[data-listen-preview] > summary\').tap();\n  await mobilePlay.waitFor();\n  assert.equal(new URL(mobile.url()).hash, initialHash);\n  assert.equal(await mobilePlay.getAttribute(\'aria-pressed\'), \'false\');\n  await mobile.close();\n  const image = lab.locator(\'[data-clip="sine"] img\');\n  await image.evaluate(element => { element.loading = \'eager\'; element.scrollIntoView(); });\n  const spectrum = (scheme, follows) => page.waitForFunction(([scheme, follows]) => {\n    const element = document.querySelector(\'#listen-lab [data-clip="sine"] img\');\n    return document.getElementById(\'listen-lab\').dataset.spectrumScheme === follows && element.complete && element.naturalWidth > 0\n      && element.currentSrc.endsWith(`/media/listen/spectrum/sine-${scheme}.svg`);\n  }, [scheme, follows], { timeout: 5000 });\n  for (const colorScheme of [\'light\', \'dark\']) {                           // 🌗 no pswb-theme: the OS colour scheme decides\n    await page.emulateMedia({ colorScheme });\n    await spectrum(colorScheme, \'system\');\n  }\n  // 🎨 a theme chosen in ⚙️ (pswb-theme) wins over the OS: on reload, and when it changes on the page\n  await page.evaluate(() => localStorage.setItem(\'pswb-theme\', \'github-like\'));\n  await page.reload();\n  await lab.waitFor();\n  assert.equal(await button(\'sine\').isHidden(), true);\n  await summary.click();\n  await image.evaluate(element => { element.loading = \'eager\'; element.scrollIntoView(); });\n  await spectrum(\'light\', \'light\');                                         // a white page, the OS still dark\n  await page.emulateMedia({ colorScheme: \'light\' });\n  await page.locator(\'[data-ui-theme-switch]\').first().evaluate(select => {\n    select.value = \'terminal\';\n    select.dispatchEvent(new Event(\'change\'));\n  });\n  await spectrum(\'dark\', \'dark\');                                           // a dark page, the OS light\n  assert.equal(await page.evaluate(() => localStorage.getItem(\'pswb-theme\')), \'terminal\');\n  await page.evaluate(() => { document.body.style.backgroundColor = \'transparent\'; });\n  await spectrum(\'light\', \'system\');                                        // no readable background: the OS again\n  await page.evaluate(() => { document.body.style.backgroundColor = \'\'; });\n  await spectrum(\'dark\', \'dark\');\n  await page.locator(\'[data-ui-theme-switch]\').first().evaluate(select => {\n    select.value = \'\';\n    select.dispatchEvent(new Event(\'change\'));\n  });\n  await spectrum(\'light\', \'system\');                                        // 🎨 back to the page\'s own: the OS decides\n  assert.equal(await page.evaluate(() => localStorage.getItem(\'pswb-theme\')), null);\n} finally {\n  await browser.close();\n}\nconsole.log(\'🎧 listen panel: ok\');'


def _append_file(env_name: str, text: str) -> None:
    target = os.environ.get(env_name)
    if target:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(text)


def _cmd_inspect_html_import_image(_args: argparse.Namespace) -> int:
    reports = ROOT / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    size_res = _run(["docker", "image", "inspect", "html-import-test", "--format", "{{.Size}}"], cwd=ROOT, capture=True)
    (reports / "html-import-image-size.txt").write_text(size_res.stdout, encoding="utf-8")
    layers_res = _run(["docker", "history", "--no-trunc", "--format", "{{.Size}} {{.CreatedBy}}", "html-import-test"], cwd=ROOT, capture=True)
    (reports / "html-import-image-layers.txt").write_text(layers_res.stdout, encoding="utf-8")
    print(f"image size (bytes): {size_res.stdout.strip()}")
    print(layers_res.stdout)
    _run(
        ["docker", "run", "--rm", "-i", "--entrypoint", "sh", "-v", f"{reports}:/app/reports", "html-import-test", "-s"],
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
    _append_file("GITHUB_OUTPUT", f"api_changed={api_changed}\nbase_sha={base_sha}\ntarget_sha={target_sha}\n")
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
    if delta_res.stdout:
        _append_file("GITHUB_STEP_SUMMARY", delta_res.stdout)
    if out_path.is_file():
        _append_file("GITHUB_OUTPUT", "available=true\n")
    return 0


def _cmd_write_stagehand_meta(_args: argparse.Namespace) -> int:
    res = _run([sys.executable, "scripts/stagehand_tooling_meta.py"], cwd=ROOT, capture=True)
    (ROOT / "stagehand-v4-tooling-meta.json").write_text(res.stdout, encoding="utf-8")
    return 0


def _wait_for_site(url: str) -> None:
    """Require HTTP 200 before running browser checks, with the same bounded retry for every staged site."""
    for attempt in range(50):
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            if attempt == 49:
                raise
        if attempt < 49:
            time.sleep(0.1)
    raise RuntimeError(f"site did not return HTTP 200: {url}")


def _capture_site_screenshots(url: str, desktop: str, mobile: str) -> None:
    """Capture the Portfolio's standard desktop and mobile viewports."""
    for viewport, filename in (("1440,900", desktop), ("390,844", mobile)):
        _run(["npx", "playwright", "screenshot", "--browser=chromium", f"--viewport-size={viewport}", url, filename], cwd=ROOT)


def _cmd_capture_stagehand_screenshots(_args: argparse.Namespace) -> int:
    proc = subprocess.Popen(
        [sys.executable, "-m", "http.server", "8000", "--directory", ".generated-site"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        url = "http://127.0.0.1:8000/index.html"
        _wait_for_site(url)
        _capture_site_screenshots(url, "github-io-desktop-1440x900.png", "github-io-mobile-390x844.png")
    finally:
        proc.terminate()
        proc.wait(timeout=10)
    return 0


def _dirs_equal(a: Path, b: Path) -> bool:
    cmp = filecmp.dircmp(a, b)
    if cmp.left_only or cmp.right_only or cmp.diff_files or cmp.funny_files:
        return False
    return all(_dirs_equal(a / sub, b / sub) for sub in cmp.common_dirs)


def _cmd_verify_pswb_assets(args: argparse.Namespace) -> int:
    runner_temp = Path(os.environ["RUNNER_TEMP"])
    first = runner_temp / "pswb-assets"
    second = runner_temp / "pswb-assets-repeat"
    for target in (first, second):
        if target.exists():
            shutil.rmtree(target)
        _run([sys.executable, "scripts/project_pages.py", "--output", str(target)], cwd=ROOT)
    if not _dirs_equal(first, second):
        raise SystemExit("generated PSWB assets are not deterministic")
    if args.with_suite:  # 🔁 follow-main: the suite runs the vendored code (the composer runs QueRyu/SSIS);
        # the operations map reads sibling checkouts (the static job's), not vendored bytes.
        return _run([sys.executable, "-m", "pytest", "-q", "tests", "--ignore=tests/test_repo_operations.py"],
                    cwd=ROOT, check=False).returncode
    return 0


def cmd_pages_record_samples(_args: argparse.Namespace) -> int:
    _run(["uv", "run", "--locked", "--only-group", "samples", "python", "-m", "playwright", "install", "--with-deps", "chromium"])
    res = _run(["uv", "run", "--locked", "--only-group", "samples", "python", "scripts/project_pages.py", "--record-samples", "_site"], capture=True)
    print(res.stdout, end="")
    _append_file("GITHUB_STEP_SUMMARY", res.stdout)
    return 0


def cmd_pages_record_cards(_args: argparse.Namespace) -> int:
    res = _run(["uv", "run", "--locked", "--only-group", "pages", "python", "scripts/project_pages.py", "--record", "_site"], capture=True)
    print(res.stdout, end="")
    _append_file("GITHUB_STEP_SUMMARY", res.stdout)
    return 0


def cmd_pages_require_slide_studio(_args: argparse.Namespace) -> int:
    import json
    receipt = json.loads((ROOT / "_site/media/tools/receipt.json").read_text(encoding="utf-8"))
    if "slide-studio" not in receipt["made"]:
        raise SystemExit(f'Ironmate Slide Studio was not generated ({receipt["failed"]})')
    return 0


def cmd_pages_build_composition_studio(_args: argparse.Namespace) -> int:
    builder = ROOT / ".test-deps/makimono/tools/build/browser-modules"
    _run(["npm", "ci", "--prefix", str(builder), "--ignore-scripts"])
    # 🎼 the Tone module and, beside it, every sampled voice's recordings (MAKIMONO adopts them with js_adopt)
    _run([sys.executable, "-S", str(builder / "build.py"), "tone", "_site/tools/vendor",
          "--adopt-tool", str(ROOT / ".test-deps/js-adopt/tools/js_adopt.py")])
    _run([sys.executable, "-S", "scripts/publish_composition.py", "_site"])
    return 0


def cmd_pages_build_scientific_modules(_args: argparse.Namespace) -> int:
    """Deliver the molecule viewer and flow lab modules through MAKIMONO's canonical builder."""
    builder = ROOT / ".test-deps/makimono/tools/build/browser-modules/build.py"
    for name in ("3dmol", "plotly"):
        _run([sys.executable, "-S", str(builder), name, "_site/tools/vendor", "--adopt-tool", str(ROOT / ".test-deps/js-adopt/tools/js_adopt.py")])
    return 0


def cmd_pages_build_document_modules(_args: argparse.Namespace) -> int:
    """🎨🧮 Shiki and Temml for 📝 rich Markdown: built before the pages, because they color code and write MathML at build time."""
    builder = ROOT / ".test-deps/makimono/tools/build/browser-modules"
    out = ROOT / ".test-deps/makimono/modules"
    _run(["npm", "ci", "--prefix", str(builder), "--ignore-scripts"])
    _run([sys.executable, "-S", str(builder / "build.py"), "shiki", str(out)])
    _run([sys.executable, "-S", str(builder / "build.py"), "temml", str(out),
          "--adopt-tool", str(ROOT / ".test-deps/js-adopt/tools/js_adopt.py")])
    return 0


def cmd_pages_require_rich_markdown(_args: argparse.Namespace) -> int:
    """The published 📝 rich Markdown really carries Shiki's colors and Temml's MathML (not the code-block fallback)."""
    import re
    shell = (ROOT / "_site/tools/index.html").read_text(encoding="utf-8")
    panel = re.search(r'<section id="rich-markdown"[^>]*><template>(.*?)</template>', shell, re.S)[1]
    missing = [name for name, mark in (("Shiki", '<pre class="shiki'), ("Temml", "<msqrt>")) if mark not in panel]
    if missing or "language-latex" in panel or "language-python" in panel:
        raise SystemExit(f"rich Markdown was published without {missing or 'its build-time renderers'}")
    return 0


def cmd_pages_verify_flow(args: argparse.Namespace) -> int:
    import xml.etree.ElementTree as ET
    for req in ("_site/media/flow/receipt.json", "_site/media/flow/python.json"):
        path = ROOT / req
        if not path.is_file() or path.stat().st_size == 0:
            raise SystemExit(f"missing or empty {req}")
    report = args.runner_temp / "recorded-flow.xml"
    _run([
        "uv", "run", "--locked", "--only-group", "docker-test", "--only-group", "samples",
        "--with", "rdflib==7.6.0",
        "python", "-m", "pytest", "tests/test_flow_lab.py", "tests/test_repo_operations.py",
        "-q", "-rs", f"--junitxml={report}",
    ])
    cases = ET.parse(report).getroot().findall(".//testcase")
    if not cases or any(case.find(tag) is not None for case in cases for tag in ("skipped", "failure", "error")):
        raise SystemExit("Publication requires passing Flow checks, including the real Pyodide browser test; skips are not accepted.")
    return 0


def cmd_pages_serve(args: argparse.Namespace) -> int:
    log = Path("/tmp/github-io-pages-http.log").open("w", encoding="utf-8")
    subprocess.Popen(
        [sys.executable, "-m", "http.server", str(args.port), "--directory", str(args.site)],
        cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
    )
    _wait_for_site(f"http://127.0.0.1:{args.port}/index.html")
    return 0


def cmd_pages_clipboard(_args: argparse.Namespace) -> int:
    browsers = [b for b in os.environ.get("STUDIO_BROWSERS", "chromium").split(",") if b]
    _run(["uv", "run", "--locked", "--only-group", "docker-test", "--only-group", "samples",
          "python", "-m", "playwright", "install", "--with-deps", *browsers])
    _run(["uv", "run", "--locked", "--only-group", "docker-test", "--only-group", "browser",
          "python", "-m", "pytest", "tests/studio_routes_browser.py", "-q", "-rs",
          "-k", "takes_the_clipboard or tone_composer or world_styles or molecule"])
    return 0


def cmd_pages_audio_clipboard(_args: argparse.Namespace) -> int:
    _run(["node", "--input-type=module"], stdin=_PAGES_AUDIO_CLIPBOARD_JS)
    return 0


def cmd_pages_listen_panel(_args: argparse.Namespace) -> int:
    _run(["node", "--input-type=module"], stdin=_PAGES_LISTEN_PANEL_JS)
    return 0


def cmd_pages_screenshots(_args: argparse.Namespace) -> int:
    (ROOT / "_site/evidence/latest").mkdir(parents=True, exist_ok=True)
    _capture_site_screenshots(
        "http://127.0.0.1:8000/index.html",
        "_site/evidence/latest/desktop.png", "_site/evidence/latest/mobile.png",
    )
    return 0


def cmd_pages_evidence_meta(_args: argparse.Namespace) -> int:
    import json
    from datetime import datetime, timezone
    data = {
        "sha": os.environ["PUBLISHED_SHA"],
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "desktop": {"path": "desktop.png", "viewport": "1440x900"},
        "mobile": {"path": "mobile.png", "viewport": "390x844"},
        "source": "GitHub Pages deployment",
    }
    (ROOT / "_site/evidence/latest/meta.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8",
    )
    return 0


def cmd_pages_artifact_name(_args: argparse.Namespace) -> int:
    _append_file("GITHUB_OUTPUT", f"name=github-pages-{os.environ['GITHUB_RUN_ATTEMPT']}\n")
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
    pswb = sub.add_parser("verify-pswb-assets")
    pswb.add_argument("--with-suite", action="store_true", help="Then run the test suite (the follow-main check).")
    pswb.set_defaults(func=_cmd_verify_pswb_assets)
    for name, fn, h in (
        ("pages-record-samples", cmd_pages_record_samples, "Record moving sample GIFs of repository Pages."),
        ("pages-record-cards", cmd_pages_record_cards, "Record card metadata for Pages."),
        ("pages-require-slide-studio", cmd_pages_require_slide_studio, "Require Slide Studio in the Pages receipt."),
        ("pages-build-composition-studio", cmd_pages_build_composition_studio, "Build Composition Studio and Tone.js subset."),
        ("pages-build-scientific-modules", cmd_pages_build_scientific_modules, "Deliver molecule and flow modules through MAKIMONO's builder."),
        ("pages-build-document-modules", cmd_pages_build_document_modules, "Build Shiki and Temml for rich Markdown, before the pages."),
        ("pages-require-rich-markdown", cmd_pages_require_rich_markdown, "Require Shiki and Temml output in the published rich Markdown."),
        ("pages-clipboard", cmd_pages_clipboard, "Install Playwright engines and run studio clipboard pytest."),
        ("pages-audio-clipboard", cmd_pages_audio_clipboard, "Exercise audio and map clipboard in Chromium."),
        ("pages-listen-panel", cmd_pages_listen_panel, "Exercise listen panel in Chromium."),
        ("pages-screenshots", cmd_pages_screenshots, "Capture latest desktop and mobile screenshots."),
        ("pages-evidence-meta", cmd_pages_evidence_meta, "Write _site/evidence/latest/meta.json."),
        ("pages-artifact-name", cmd_pages_artifact_name, "Write Pages artifact name to GITHUB_OUTPUT."),
    ):
        sub.add_parser(name, help=h).set_defaults(func=fn)
    pflow = sub.add_parser("pages-verify-flow", help="Verify recorded flow inputs via pytest.")
    pflow.add_argument("--runner-temp", type=Path, default=Path(os.environ.get("RUNNER_TEMP", "/tmp")))
    pflow.set_defaults(func=cmd_pages_verify_flow)
    pserve = sub.add_parser("pages-serve", help="Serve _site in background and wait until HTTP 200.")
    pserve.add_argument("--site", type=Path, default=ROOT / "_site")
    pserve.add_argument("--port", type=int, default=8000)
    pserve.set_defaults(func=cmd_pages_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
