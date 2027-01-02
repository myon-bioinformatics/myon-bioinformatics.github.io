#!/usr/bin/env python3
"""Declarative CI helpers for uncontested myon-bioinformatics.github.io workflows."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import filecmp
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request

from scripts.cli_support import cli_args as _cli_args, load_module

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


_PAGES_AUDIO_CLIPBOARD_JS = 'import { chromium } from \'playwright\';\nimport assert from \'node:assert/strict\';\nimport { readFileSync } from \'node:fs\';\nimport { createHash } from \'node:crypto\';\nconst dir = \'_site/tools/vendor/\';\nconst receipt = JSON.parse(readFileSync(dir + \'tone-studio.build.json\'));\nassert.equal(createHash(\'sha256\').update(readFileSync(dir + \'tone-studio.min.js\')).digest(\'hex\'), receipt.subset.sha256);\nassert.ok(readFileSync(dir + \'tone-studio.LICENSE.txt\', \'utf8\').includes(\'tone@\'));\nconst browser = await chromium.launch();\ntry {\n  const page = await browser.newPage();\n  await page.addInitScript(() => {\n    window.compositionPolicyViolations = [];\n    document.addEventListener(\'securitypolicyviolation\', event =>\n      window.compositionPolicyViolations.push(event.effectiveDirective + \': \' + event.blockedURI));\n  });\n  const studioOf = async page => {\n    await page.goto(\'http://127.0.0.1:8000/tools/#composition\');\n    await page.locator(\'#listen-compose [data-music-editor]\').waitFor();\n    return page;\n  };\n  const studio = await studioOf(page);\n  await page.waitForFunction(() => document.title === \'🎵 音楽工房\');\n  assert.equal(await studio.locator(\'#listen-lab > h1\').innerText(), \'🎵 音楽工房\');\n  // 🎚 one track sounds here (🎶 コード on the plain sine voice); the others are empty, so the count is its notes.\n  // 🎼 A track has no text to type: its notes come from the keypad or from an opened song. This opens one in the older\n  // text form, which song_toon turns into rows (a degree, an octave and a note value each) at the door.\n  const openSong = async (order, chords) => {\n    const toon = [\'song:\', \'  key: C\', \'  bpm: 120\', \'  order: \' + order, \'  lyrics: ""\', \'  tracks[4]{id,name,voice,chords,loop,text}:\',\n      \'    melody,m,piano,no,no,""\', \'    chords,c,sine,yes,no,\' + JSON.stringify(chords), \'    rhythm,r,drums,no,no,""\', \'    sfx,s,scratch,no,no,""\', \'\'].join(\'\\n\');\n    await studio.locator(\'#song-open-toon\').setInputFiles({name: \'ci.toon\', mimeType: \'text/plain\', buffer: Buffer.from(toon)});\n    await studio.waitForFunction(() => document.querySelector(\'#song-status\')?.textContent.includes(\'ci.toon\'), null, { timeout: 180000 });   // 🐍 opening boots the Pyodide room\n  };\n  await openSong(\'B A B\', \'A = I\\nB = V\');\n  const response = page.waitForResponse(r => r.url().endsWith(\'/tools/vendor/tone-studio.min.js\'));\n  await studio.locator(\'#song-play\').click();\n  assert.ok((await response).ok());   // 🐍 the first press boots the Pyodide room, then Tone loads\n  await studio.waitForFunction(() => document.querySelector(\'#song-status\')?.textContent === \'9音を再生します。\');\n  const parts = studio.locator(\'#song-sections li\');\n  assert.deepEqual(await parts.allTextContents(), [\'B\', \'A\', \'B\']);\n  await studio.waitForFunction(() => document.querySelector(\'#song-sections li:first-child[aria-current="step"]\'));\n  await studio.waitForFunction(() => document.querySelector(\'#song-sections li:last-child[aria-current="step"]\'));\n  await studio.locator(\'#song-stop\').click();\n  assert.equal(await studio.locator(\'#song-sections [aria-current]\').count(), 0);\n  assert.equal(await studio.locator(\'#song-status\').innerText(), \'停止しました。\');\n  await studio.evaluate(async () => {\n    const { Synth } = await import(\'/tools/vendor/tone-studio.min.js\');\n    const toDestination = Synth.prototype.toDestination;\n    Synth.prototype.toDestination = function () {\n      const voice = toDestination.call(this);\n      const ctx = voice.context.rawContext;\n      const tap = ctx.createAnalyser();\n      tap.fftSize = 4096;\n      const mute = ctx.createGain();\n      mute.gain.value = 0;\n      voice.connect(tap);\n      tap.connect(mute);\n      mute.connect(ctx.destination);\n      window.songSignal = tap;\n      return voice;\n    };\n  });\n  await openSong(\'A\', \'A = I\');\n  await studio.locator(\'#song-key\').selectOption(\'D\');\n  await studio.locator(\'#song-bpm\').fill(\'30\');\n  await studio.locator(\'#song-play\').click();\n  await studio.waitForFunction(() => {\n    const tap = window.songSignal;\n    if (!tap) return false;\n    const signal = new Float32Array(tap.fftSize);\n    tap.getFloatTimeDomainData(signal);\n    if (!signal.some(sample => Math.abs(sample) > 0.0001)) return false;\n    let risingEdges = 0;\n    for (let i = 1; i < signal.length; i++)\n      if (signal[i - 1] <= 0 && signal[i] > 0) risingEdges++;\n    const hz = risingEdges * tap.context.sampleRate / signal.length;\n    return Math.abs(hz - 293.665) < 15;\n  }, null, { timeout: 6000 });\n  await studio.locator(\'#song-stop\').click();\n  assert.deepEqual(await studio.evaluate(() => window.compositionPolicyViolations), []);\n\n  const stalled = await browser.newPage();\n  await stalled.route(\'**/tone-studio.min.js\', route => route.fulfill({\n    contentType: \'text/javascript\',\n    body: \'export const start = () => new Promise(() => {});\',\n  }));\n  const stalledStudio = await studioOf(stalled);\n  await stalledStudio.locator(\'#song-play\').click();\n  await stalledStudio.waitForFunction(() =>\n    document.querySelector(\'#song-status\')?.textContent.includes(\'タイムアウト\'),\n    null, { timeout: 180000 });   // this page boots its own Pyodide room first\n  await stalledStudio.locator(\'#song-play\').click();\n  await stalledStudio.locator(\'#song-stop\').click();\n  assert.equal(await stalledStudio.locator(\'#song-status\').innerText(), \'停止しました。\');\n\n  const map = await browser.newPage({permissions: [\'clipboard-read\', \'clipboard-write\']});\n  await map.goto(\'http://127.0.0.1:8000/tools/?lat=0&lon=0#maps\');   // 🧰 the one screen\'s map panel\n  const legacy = map.locator(\'#map-legacy\');\n  await legacy.waitFor();\n  assert.equal(await legacy.getAttribute(\'open\'), null);                    // the reference map never shares by default\n  assert.equal(await map.locator(\'#map\').isHidden(), true);\n  const clip = map.locator(\'#tools-chrome [data-menu="more"]\');   // ⋯ the map\'s point link and open links are its rows\n  await clip.locator(\':scope > summary\').click();\n  assert.equal(await clip.locator(\'[data-chrome-share-action]\').count(), 0);\n  await clip.locator(\':scope > summary\').click();\n  await legacy.locator(\':scope > summary\').click();                          // optional point tools are an explicit action\n  await map.locator(\'#map\').waitFor();\n  await clip.locator(\':scope > summary\').click();\n  await clip.getByRole(\'button\', { name: \'📋 Apple Mapsを開く\', exact: true }).click();\n  await map.waitForFunction(() => document.querySelector(\'#tools-chrome [data-share-said]\')?.textContent === \'📋 ✅\');\n  assert.equal(await map.evaluate(() => navigator.clipboard.readText()),\n    await map.locator(\'#map [data-open="apple"]\').getAttribute(\'href\'));\n} finally {\n  await browser.close();\n}'

_PAGES_LISTEN_PANEL_JS = 'import { chromium } from \'playwright\';\nimport assert from \'node:assert/strict\';\nimport { existsSync, readFileSync } from \'node:fs\';\nconst dir = \'_site/media/listen/\';\nconst doc = JSON.parse(readFileSync(dir + \'clips.json\'));\nassert.equal(doc.clips.length, 16);\nfor (const clip of doc.clips) assert.ok(existsSync(dir + clip.wav), clip.wav);\nconst browser = await chromium.launch();\ntry {\n  const page = await browser.newPage();\n  // 🔇 a sound that cannot load: play() rejects and its button is ▶ again\n  await page.route(\'**/media/listen/noise-bandpass.wav\', route => route.fulfill({ status: 404, body: \'\' }));\n  await page.goto(\'http://127.0.0.1:8000/tools/#listen-compose\');\n  const lab = page.locator(\'#listen-lab\');\n  await lab.waitFor();\n  const initialHash = new URL(page.url()).hash;\n  assert.ok([\'#composition\', \'#listen-compose\'].includes(initialHash));\n  const summary = lab.locator(\'[data-listen-preview] > summary\');\n  const playing = () => page.evaluate(() =>\n    [...document.querySelectorAll(\'#listen-lab audio\')].filter(audio => !audio.paused).map(audio => new URL(audio.src).pathname));\n  const pressed = (id, state) => page.waitForFunction(([id, state]) =>\n    document.querySelector(`#listen-lab [data-clip="${id}"] [data-play]`)?.getAttribute(\'aria-pressed\') === state, [id, state], { timeout: 5000 });\n  const button = id => lab.locator(`[data-clip="${id}"] [data-play]`);\n  const press = async id => {                                              // 🗂️ its kind\'s tab first, when another one is open\n    if (await button(id).isHidden()) await lab.locator(\'[data-listen-preview] .fold-tabs > details\').filter({ has: page.locator(`[data-clip="${id}"]`) }).locator(\':scope > summary\').click();\n    await button(id).click();\n  };\n  assert.equal(await lab.locator(\'audio\').count(), 16);\n  assert.equal(await lab.locator(\'audio[autoplay]\').count(), 0);\n  await page.waitForTimeout(500);\n  assert.deepEqual(await playing(), []);                                    // ▶ nothing plays by itself\n  assert.equal(await button(\'sine\').isHidden(), true);                    // closed by default\n  assert.match(await summary.innerText(), /試聴する/);\n  await summary.focus();\n  await summary.press(\'Enter\');                                             // native keyboard disclosure\n  await button(\'sine\').waitFor();\n  assert.equal(new URL(page.url()).hash, initialHash);\n  assert.deepEqual(await playing(), []);                                    // opening the panel never plays\n  await press(\'sine\');\n  await pressed(\'sine\', \'true\');\n  assert.deepEqual(await playing(), [\'/media/listen/sine.wav\']);\n  assert.equal(await button(\'sine\').innerText(), \'■ 停止\');\n  await press(\'chord\');                                            // one sound at a time\n  await pressed(\'chord\', \'true\');\n  await pressed(\'sine\', \'false\');\n  assert.deepEqual(await playing(), [\'/media/listen/chord.wav\']);\n  await press(\'chord\');                                            // ⏹ stops it\n  await pressed(\'chord\', \'false\');\n  assert.deepEqual(await playing(), []);\n  await press(\'sine\');\n  await pressed(\'sine\', \'true\');\n  await summary.click();                                                   // closing stops audio and hides clips\n  await pressed(\'sine\', \'false\');\n  assert.equal(await button(\'sine\').isHidden(), true);\n  assert.deepEqual(await playing(), []);\n  await summary.click();                                                   // reopening stays silent\n  await button(\'sine\').waitFor();\n  assert.deepEqual(await playing(), []);\n  await press(\'padded\');                                           // 0.8 s: ends by itself, ▶ again\n  await pressed(\'padded\', \'true\');\n  await pressed(\'padded\', \'false\');\n  assert.equal(await button(\'padded\').innerText(), \'▶ 再生\');\n  await press(\'noise-bandpass\');\n  await page.waitForFunction(() => document.querySelector(\'#listen-lab [data-clip="noise-bandpass"] audio\').error !== null, null, { timeout: 5000 });\n  await pressed(\'noise-bandpass\', \'false\');\n  assert.equal(await button(\'noise-bandpass\').innerText(), \'▶ 再生\');\n  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });\n  await mobile.goto(\'http://127.0.0.1:8000/tools/#listen-compose\');\n  const mobileLab = mobile.locator(\'#listen-lab\');\n  const mobilePlay = mobileLab.locator(\'[data-clip="sine"] [data-play]\');\n  await mobileLab.waitFor();\n  assert.equal(await mobilePlay.isHidden(), true);\n  await mobileLab.locator(\'[data-listen-preview] > summary\').tap();\n  await mobilePlay.waitFor();\n  assert.equal(new URL(mobile.url()).hash, initialHash);\n  assert.equal(await mobilePlay.getAttribute(\'aria-pressed\'), \'false\');\n  await mobile.close();\n  assert.equal(await lab.locator(\'[data-clip] svg[role="img"][aria-label]\').count(), 16);\n  // 🌗 one inline spectrum a clip: its words take the page\'s own text colour, light on a dark page and dark on a light one (4.5:1)\n  const spectrum = scheme => page.waitForFunction(scheme => {\n    const light = color => {\n      const [r, g, b] = color.match(/[\\d.]+/g).map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });\n      return 0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05;\n    };\n    const ink = light(getComputedStyle(document.querySelector(\'#listen-lab [data-clip="sine"] svg text\')).fill);\n    const paper = light(getComputedStyle(document.body).backgroundColor);\n    return (scheme === \'dark\' ? ink / paper : paper / ink) >= 4.5;\n  }, scheme, { timeout: 5000 });\n  for (const colorScheme of [\'light\', \'dark\']) {                           // 🌗 no pswb-theme: the page\'s own default is dark on every device\n    await page.emulateMedia({ colorScheme });\n    await spectrum(\'dark\');\n  }\n  // 🎨 a theme chosen in ⚙️ (pswb-theme) wins over the OS: on reload, and when it changes on the page\n  await page.evaluate(() => localStorage.setItem(\'pswb-theme\', \'github-like\'));\n  await page.reload();\n  await lab.waitFor();\n  assert.equal(await button(\'sine\').isHidden(), true);\n  await summary.click();\n  await spectrum(\'light\');                                         // a white page, the OS still dark\n  await page.emulateMedia({ colorScheme: \'light\' });\n  await page.locator(\'[data-ui-theme-switch]\').first().evaluate(select => {\n    select.value = \'modern\';\n    select.dispatchEvent(new Event(\'change\'));\n  });\n  await spectrum(\'dark\');                                           // a fixed dark page, the OS light\n  assert.equal(await page.evaluate(() => localStorage.getItem(\'pswb-theme\')), \'modern\');\n  await page.locator(\'[data-ui-theme-switch]\').first().evaluate(select => {\n    select.value = \'terminal\';\n    select.dispatchEvent(new Event(\'change\'));\n  });\n  await spectrum(\'light\');   // terminal follows light and dark device preferences\n  await page.emulateMedia({ colorScheme: \'dark\' });\n  await spectrum(\'dark\');\n  await page.emulateMedia({ colorScheme: \'light\' });\n  await spectrum(\'light\');\n  assert.equal(await page.evaluate(() => localStorage.getItem(\'pswb-theme\')), \'terminal\');\n  await page.locator(\'[data-ui-theme-switch]\').first().evaluate(select => {\n    select.value = \'\';\n    select.dispatchEvent(new Event(\'change\'));\n  });\n  await spectrum(\'dark\');                                           // 🎨 back to the page\'s own dark default, the OS light\n  assert.equal(await page.evaluate(() => localStorage.getItem(\'pswb-theme\')), null);\n} finally {\n  await browser.close();\n}\nconsole.log(\'🎧 listen panel: ok\');'


def _append_file(env_name: str, text: str) -> None:
    target = os.environ.get(env_name)
    if target:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(text)


def _record_catalog_refresh(base_sha: str, target_sha: str, api_changed: str) -> None:
    """Record this producer attempt, not the default branch at a later event."""
    state = "unchanged" if base_sha == target_sha else "changed"
    if state == "unchanged" and api_changed != "false":
        raise ValueError("catalog changed without a committed target")
    receipt = {
        "schema": "repos-api-refresh/1",
        "repository": os.environ["GITHUB_REPOSITORY"],
        "run_id": os.environ["GITHUB_RUN_ID"],
        "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "producer_head_sha": os.environ["GITHUB_SHA"],
        "base_sha": base_sha,
        "target_sha": target_sha,
        "state": state,
        "api_changed": api_changed == "true",
    }
    if receipt["producer_head_sha"] != base_sha:
        raise ValueError("catalog checkout differs from its triggering SHA")
    _append_file("GITHUB_OUTPUT", f"api_changed={api_changed}\nbase_sha={base_sha}\ntarget_sha={target_sha}\n")
    path = Path(os.environ["RUNNER_TEMP"]) / "repos-api-refresh.json"
    try:
        with path.open("x", encoding="utf-8") as fh:
            json.dump(receipt, fh, indent=2)
            fh.write("\n")
    except OSError:
        # A successful push must still reach the existing Pages trigger. Do not
        # upload an incomplete or pre-existing receipt as proof of this attempt.
        print("::warning::Catalog refresh receipt unavailable", flush=True)
        return
    _append_file("GITHUB_OUTPUT", "receipt_available=true\n")
    _append_file("GITHUB_STEP_SUMMARY", f"Catalog refresh {state}: {base_sha} → {target_sha} "
                 f"(run {receipt['run_id']}/{receipt['run_attempt']})\n")


def _github_writer() -> tuple[str, dict[str, str]]:
    """Who a refresh commits as, the repository's address, and the environment that lets git write to it."""
    _run(["git", "config", "user.name", "github-actions[bot]"], cwd=ROOT)
    _run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], cwd=ROOT)
    token = os.environ["GITHUB_TOKEN"]
    repo = os.environ["GITHUB_REPOSITORY"]
    url = f"https://github.com/{repo}.git"
    # Git receives the scoped authorization header only in its process environment:
    # never put a token (including its encoded form) in argv or persistent Git config.
    env = os.environ.copy()
    env.pop("GITHUB_TOKEN", None)
    index = int(env.get("GIT_CONFIG_COUNT", "0"))
    env[f"GIT_CONFIG_KEY_{index}"] = f"http.{url}.extraheader"
    env[f"GIT_CONFIG_VALUE_{index}"] = "Authorization: Basic " + base64.b64encode(
        f"x-access-token:{token}".encode("utf-8")).decode("ascii")
    env["GIT_CONFIG_COUNT"] = str(index + 1)
    return url, env


def _cmd_commit_repos_api(_args: argparse.Namespace) -> int:
    files = ["api/repos.json", "api/honesty.json", ".nojekyll"]
    base_sha = _run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture=True).stdout.strip()
    if base_sha != os.environ["GITHUB_SHA"]:
        raise ValueError("catalog checkout differs from its triggering SHA")
    status_res = _run(["git", "status", "--porcelain", "--", *files], cwd=ROOT, capture=True)
    if not status_res.stdout.strip():
        _record_catalog_refresh(base_sha, base_sha, "false")
        return 0
    diff_res = _run(["git", "diff", "--quiet", "--", "api/repos.json", "api/honesty.json"], cwd=ROOT, check=False)
    api_changed = "true" if diff_res.returncode != 0 else "false"
    url, env = _github_writer()
    _run(["git", "add", *files], cwd=ROOT)
    _run(["git", "commit", "-m", "chore: refresh repos API"], cwd=ROOT)
    _run(["git", "push", url, "HEAD:main"], cwd=ROOT, env=env)
    target_sha = _run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture=True).stdout.strip()
    _record_catalog_refresh(base_sha, target_sha, api_changed)
    return 0


def _cmd_refresh_procedure_sources(_args: argparse.Namespace) -> int:
    """🔁 Look the sentences behind 🧭 行政手続きナビ up in the official pages again (api/procedures.json)."""
    from collections import Counter
    from scripts.procedure_guide import refresh_sources
    path = ROOT / "api/procedures.json"
    got = refresh_sources(path)
    _append_file("GITHUB_STEP_SUMMARY", "🧭 " + ", ".join(f"{state} {count}" for state, count in sorted(Counter(row["state"] for row in got.values()).items()))
                 + "\n" + "".join(f"\n- {row['state']}: {url}" for url, row in got.items() if row["state"] != "same") + "\n")
    # The pages take minutes to read and main moves meanwhile (browser evidence, a merge): the file goes on top of main as it is now.
    found, (url, env) = path.read_text(encoding="utf-8"), _github_writer()
    for _ in range(5):
        _run(["git", "fetch", "--depth=1", url, "main"], cwd=ROOT, env=env)
        _run(["git", "checkout", "--force", "--detach", "FETCH_HEAD"], cwd=ROOT)
        path.write_text(found, encoding="utf-8")
        if not _run(["git", "status", "--porcelain", "--", "api/procedures.json"], cwd=ROOT, capture=True).stdout.strip():
            return 0
        _run(["git", "add", "api/procedures.json"], cwd=ROOT)
        _run(["git", "commit", "-m", "chore: refresh the procedures' sources"], cwd=ROOT)
        if _run(["git", "push", url, "HEAD:main"], cwd=ROOT, env=env, check=False).returncode == 0:
            return 0
    raise RuntimeError("main moved under every push of api/procedures.json")


_CATALOG_CODEC_URL = "https://github.com/myon-bioinformatics/TalkCompress"
_CATALOG_CODEC_FILES = ("talkcompress.py", "RulePeerCodec/snapshot_delta.py")


def _cmd_prepare_catalog_codec(_args: argparse.Namespace) -> int:
    """Prepare one real sparse main checkout for the catalog consumer tests and transport."""
    target = ROOT / ".test-deps/TalkCompress"
    if target.parent.is_symlink() or target.is_symlink():
        raise ValueError("unsafe TalkCompress checkout path")
    git = ["git", "-C", str(target)]
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        _run(["git", "clone", "--depth=1", "--no-tags", "--filter=blob:none",
              "--no-checkout", "--single-branch", "--branch", "main", _CATALOG_CODEC_URL, str(target)])
        _run([*git, "sparse-checkout", "set", "--no-cone", *("/" + path for path in _CATALOG_CODEC_FILES)])
        _run([*git, "checkout", "--detach", "HEAD"])
    if not (target / ".git").is_dir() or (target / ".git").is_symlink():
        raise ValueError("TalkCompress git checkout required")
    actual = _run([*git, "rev-parse", "--verify", "HEAD^{commit}"], capture=True).stdout.strip()
    expected = _run([*git, "rev-parse", "--verify", "refs/remotes/origin/main^{commit}"], capture=True).stdout.strip()
    remote = _run([*git, "remote", "get-url", "origin"], capture=True).stdout.strip()
    status = _run([*git, "status", "--porcelain", "--untracked-files=all"], capture=True).stdout
    if actual != expected or remote != _CATALOG_CODEC_URL or status or not all(
        (target / path).is_file() and not (target / path).is_symlink() for path in _CATALOG_CODEC_FILES
    ):
        raise ValueError("TalkCompress checkout does not match the clean captured main source")
    print(f"TalkCompress checkout: {actual}", flush=True)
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


def collect_stagehand_tooling_meta(timeout=10.0):
    """Advisory dual-SDK tooling metadata; timeout seconds per fixed command probe."""
    import importlib.metadata
    import gh_identity

    def package(name):
        try:
            return importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            return None

    commands = ("node", "npm", "npx", "git", "gh")
    versions = gh_identity.tool_versions(commands, include_python=True, stdout_only=True,
                                         timeout=timeout)
    try:
        sha = gh_identity.checkout_sha(timeout=timeout)
    except (OSError, ValueError, gh_identity.GitInspectionError):
        sha = None
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sha": sha,
        "python": versions.get("python"),
        "python_stagehand": package("stagehand"),
        "pytest": package("pytest"),
        **{name: versions.get(name) for name in commands},
    }


def _cmd_stagehand_meta_json(_args: argparse.Namespace) -> int:
    print(json.dumps(collect_stagehand_tooling_meta(), indent=2))
    return 0


def _cmd_write_stagehand_meta(_args: argparse.Namespace) -> int:
    # Keep advisory probe execution and failure in its child process, rooted at the checkout.
    res = _run([sys.executable, "-m", "scripts.ci_checks", "stagehand-meta-json"], cwd=ROOT, capture=True)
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
    import btk

    with btk.serve_static(ROOT / ".generated-site", port=8000) as origin:
        url = origin + "/index.html"
        _wait_for_site(url)
        _capture_site_screenshots(url, "github-io-desktop-1440x900.png", "github-io-mobile-390x844.png")
    return 0


def _dirs_equal(a: Path, b: Path) -> bool:
    cmp = filecmp.dircmp(a, b)
    if cmp.left_only or cmp.right_only or cmp.common_funny or cmp.funny_files:
        return False
    # filecmp defaults to shallow metadata comparison and caches matching stats.
    if any((a / name).read_bytes() != (b / name).read_bytes() for name in cmp.common_files):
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
        _cmd_prepare_catalog_codec(args)
        return _run([sys.executable, "-B", "-m", "pytest", "-q", "tests",
                     f"--junitxml={runner_temp / 'follow-main-junit.xml'}"], cwd=ROOT, check=False).returncode
    return 0


def cmd_pages_record_samples(_args: argparse.Namespace) -> int:
    _run(["uv", "run", "--locked", "--only-group", "samples", "python", "-m", "playwright", "install", "--with-deps", "chromium"])
    res = _run(["uv", "run", "--locked", "--only-group", "samples", "python", "scripts/project_pages.py", "--record-samples", "_site"], capture=True)
    print(res.stdout, end="")
    _append_file("GITHUB_STEP_SUMMARY", res.stdout)
    return 0


def cmd_browser_evidence(_args: argparse.Namespace) -> int:
    """🎞️ Stage the site as the tests do, then re-record the README's GIF from its receipt's plan (BrowserTestKit's evidence-gif):
    test-results/browser/browser.gif and its new receipt browser.json, for the evidence commit on main. Its exit code is evidence-gif's."""
    _run([sys.executable, "scripts/project_pages.py", "--stage", ".generated-site"])
    return _run([sys.executable, "-m", "btklib.evidence_gif", "test-results/browser/browser.gif", "--plan", "docs/evidence/browser.json",
                 "--serve", ".generated-site", "--force"], check=False).returncode


def cmd_pages_record_cards(_args: argparse.Namespace) -> int:
    res = _run(["uv", "run", "--locked", "--only-group", "pages", "python", "scripts/project_pages.py", "--record", "_site"], capture=True)
    print(res.stdout, end="")
    _append_file("GITHUB_STEP_SUMMARY", res.stdout)
    return 0


def cmd_pages_require_slide_studio(_args: argparse.Namespace) -> int:
    receipt = json.loads((ROOT / "_site/media/tools/receipt.json").read_text(encoding="utf-8"))
    if "slide-studio" not in receipt["made"]:
        raise SystemExit(f'Ironmate Slide Studio was not generated ({receipt["failed"]})')
    return 0


def cmd_pages_require_table_studio(_args: argparse.Namespace) -> int:
    """Require the pinned table provider's real staged view before browser jobs."""
    import re
    site = ROOT / "_site"
    receipt = json.loads((site / "media/tools/receipt.json").read_text(encoding="utf-8"))
    workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    refs = re.findall(r"repository: myon-bioinformatics/DRAgoWing\n\s+ref: ([0-9a-f]{40})\b", workflow)
    repository, card = "myon-bioinformatics/DRAgoWing", "simplex-cells"
    if (len(refs) != 1 or receipt["commits"].get(repository) != refs[0]
            or card not in receipt["made"] or card in receipt["failed"]):
        raise SystemExit(f"pinned Table Studio was not generated: {receipt}")
    view = site / "tools/views/simplex-cells.html"
    content = view.read_text(encoding="utf-8") if view.is_file() else ""
    if not all(marker in content for marker in ('id="table-tabs"', 'id="table-pages-storage"', 'id="table-page-view"')):
        raise SystemExit(f"missing actual Table Studio view: {view}")
    return 0


def cmd_pages_require_built_studios(args: argparse.Namespace) -> int:
    """One canonical stage gate for the two required built workshop receipts."""
    return cmd_pages_require_slide_studio(args) or cmd_pages_require_table_studio(args)


def cmd_pages_require_rich_markdown(_args: argparse.Namespace) -> int:
    """The published 📝 rich Markdown really carries Shiki's colors and Temml's MathML (not the code-block fallback)."""
    panel = load_module("project_pages", "scripts/project_pages.py").view_markup(ROOT / "_site", "better-than-word")
    missing = [name for name, mark in (("Shiki", '<pre class="shiki'), ("Temml", "<msqrt>")) if mark not in panel]
    if missing or "language-latex" in panel or "language-python" in panel:
        raise SystemExit(f"rich Markdown was published without {missing or 'its build-time renderers'}")
    return 0


def cmd_pages_verify_narration_dictionary(args: argparse.Namespace) -> int:
    """Keep the production dictionary intact and assert the clipboard-only omission."""
    speech = ROOT / "_site/tools/vendor/speech"
    dictionary = speech / "open_jtalk_dic_utf_8-1.11.tar.gz"
    if args.scope == "full":
        source = ROOT / "vendor/speech" / dictionary.name
        for path in (source, dictionary):
            if not path.is_file() or not path.stat().st_size:
                raise SystemExit(f"missing narration dictionary: {path}")
        with source.open("rb") as original, dictionary.open("rb") as staged:
            if hashlib.file_digest(original, "sha256").digest() != hashlib.file_digest(staged, "sha256").digest():
                raise SystemExit("staged narration dictionary differs from source")
    else:
        if dictionary.exists() or dictionary.is_symlink():
            raise SystemExit("clipboard-only artifact contains the unused narration dictionary")
        for path in (speech / "openjtalk-wasm.wasm", speech / "mei_normal.htsvoice", ROOT / "_site/tools/index.html"):
            if not path.is_file() or not path.stat().st_size:
                raise SystemExit(f"clipboard artifact missing required file: {path}")
    return 0


def cmd_pages_serve(args: argparse.Namespace) -> int:
    """Serve across the following Actions steps; the runner owns successful job-end cleanup."""
    path = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "github-io-pages-http.log"
    with path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "http.server", str(args.port), "--directory", str(args.site)],
            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
        )
    try:
        _wait_for_site(f"http://127.0.0.1:{args.port}/index.html")
        if process.poll() is not None:
            raise RuntimeError("Pages HTTP server exited during startup")
    except BaseException:
        # A failed startup must not leave our child running, or mistake another server for it.
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        raise
    return 0


def _pages_clipboard_environment():
    browsers = [b for b in os.environ.get("STUDIO_BROWSERS", "chromium").split(",") if b]
    return browsers, ["uv", "run", "--locked", "--only-group", "browser", "python", "-m"]


def cmd_pages_clipboard_install(_args: argparse.Namespace) -> int:
    browsers, environment = _pages_clipboard_environment()
    _run([*environment, "playwright", "install", "--with-deps", *browsers])
    return 0


def cmd_pages_clipboard(_args: argparse.Namespace) -> int:
    """📋 Firefox / WebKit: the smaller existing selection; WebKit also checks the MagSafe and 3D pad pointer and scroll paths. Chromium: what only the staged Pages artifact can run (the built Tone, 3Dmol,
    Plotly, MAKIMONO's modules and archify); the clipboard, the world styles, the composer's TOON round trips, ✏️ the etch sketch
    and 🎬 the Video Studio's controls, tracks, annotations and exports run in Chromium on CI's levels lane (studio_origin), so not twice."""
    browsers, environment = _pages_clipboard_environment()
    selection, workers = "takes_the_clipboard or read_aloud or restore_spell_code or text_art_box_cells or standard_sort_replay or table_artifact_tabs", []
    durations = ["--durations=10"]
    if "chromium" in browsers:
        # All per-node setup/call/teardown timings at pytest's log precision, including sub-0.005 s, for shard balancing.
        durations = ["--durations=0", "--durations-min=0"]
        workers = ["-n", "2"]   # 🧵 two processes (pytest-xdist): the 3Dmol, Tone and live ESM checks were one 160 s queue
        others = "takes_the_clipboard and not chromium" if set(browsers) - {"chromium"} else ""
        selection = " or ".join(filter(None, [others, ("(tone_composer or read_aloud or restore_spell_code or text_art_box_cells or molecule or model_studio or rich_markdown_live_esm or studio_toon_in_the_manuscript_preview_and_offline_html or reviewed_equations_across_three_workshops or unit_studio_handwriting_and_pc_candidates or workbench_japanese_handwriting or slide_tab_discards_unconfirmed_japanese or video_japanese_handwriting or video_common_voice_assets_restore_without_resynthesis or pdf_studio_application_assistance or procedure_guide_leads_from_words or line_chart_time or spectral_readouts or video_archify or video_artifact_tabs or workshop_draws or magsafe_deep_link or switching_tools or standard_sort_replay or table_artifact_tabs)"
                     " and not (tone_composer_toon or tone_composer_restores_swapped or tone_composer_keeps_whole_draft)")]))
    if "webkit" in browsers:
        selection += " or magsafe_webkit or model_studio_pad_coordinates_webkit"  # same staged Pages, actual WebKit layout and pointer path
    shard = os.environ.get("STUDIO_CHROMIUM_SHARD", "all")
    if shard not in ("all", "model", "rest") or (shard != "all" and browsers != ["chromium"]):
        raise ValueError("Chromium shard must select model/rest on Chromium only")
    if shard != "all":
        # One existing collection split by complementary predicates, not two maintained test lists.
        predicate = "(molecule or model_studio)"
        selection = f"({selection}) and {'not ' if shard == 'rest' else ''}{predicate}"
    _run([*environment, "pytest", "tests/studio_routes_browser.py", "-q", "-rs", *durations, *workers, "-k", selection])
    return 0


# One fixed test-model contract for the CI cache and the browser fixture.
STORIES = 'https://huggingface.co/ggml-org/models-moved/resolve/96f460f9c1e2ca43d0adc1c682b832525a2c0ea3/tinyllamas/stories260K.gguf'
STORIES_BYTES = 1_185_376
STORIES_SHA256 = '270cba1bd5109f42d03350f60406024560464db173c0e387d91f0426d3bd256d'


def verify_chat_story_fixture(data: bytes, *, expected_bytes: int, expected_sha256: str) -> bytes:
    if len(data) != expected_bytes or hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError("stories260K.gguf test fixture size or SHA-256 mismatch")
    return data


def cmd_chat_model(args: argparse.Namespace) -> int:
    """🤖 /ask's stand-in model in CI: the fixed address is the cache key; a cache miss is checked before writing."""
    url = STORIES
    _append_file("GITHUB_OUTPUT", f"url={url}\n")
    if args.fetch:
        args.fetch.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(5):
            try:
                with urllib.request.urlopen(url, timeout=60) as response:
                    data = response.read(STORIES_BYTES + 1)
                args.fetch.write_bytes(verify_chat_story_fixture(data, expected_bytes=STORIES_BYTES,
                                                                expected_sha256=STORIES_SHA256))
                break
            except OSError:
                if attempt == 4:
                    raise
                time.sleep(5 * (attempt + 1))
        print(f"🤖 {url} → {args.fetch} ({args.fetch.stat().st_size} B)")
    return 0


def cmd_pages_audio_clipboard(_args: argparse.Namespace) -> int:
    try:
        _run(["node", "--input-type=module"], stdin=_PAGES_AUDIO_CLIPBOARD_JS)
    except subprocess.CalledProcessError as exc:
        print(exc.stderr or "audio and map clipboard browser failed without stderr", file=sys.stderr)
        raise
    return 0


def cmd_pages_listen_panel(_args: argparse.Namespace) -> int:
    try:
        _run(["node", "--input-type=module"], stdin=_PAGES_LISTEN_PANEL_JS)
    except subprocess.CalledProcessError as exc:
        print(exc.stderr or "listen panel browser failed without stderr", file=sys.stderr)
        raise
    return 0


def cmd_pages_screenshots(_args: argparse.Namespace) -> int:
    (ROOT / "_site/evidence/latest").mkdir(parents=True, exist_ok=True)
    _capture_site_screenshots(
        "http://127.0.0.1:8000/index.html",
        "_site/evidence/latest/desktop.png", "_site/evidence/latest/mobile.png",
    )
    return 0


def cmd_pages_evidence_meta(_args: argparse.Namespace) -> int:
    # 🧾 What this deployment publishes and what started it (a push, or the catalog refresh's own run and SHA).
    trigger = {"event": os.environ.get("TRIGGER_EVENT", ""), "sha": os.environ.get("TRIGGER_SHA", ""),
               "run": os.environ.get("TRIGGER_RUN", "")}
    data = {
        "sha": os.environ["PUBLISHED_SHA"],
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "desktop": {"path": "desktop.png", "viewport": "1440x900"},
        "mobile": {"path": "mobile.png", "viewport": "390x844"},
        "source": "GitHub Pages deployment",
        # 📦 This run and attempt: its github-pages-<attempt> artifact is what deploy publishes.
        "build_run": f"{os.environ.get('GITHUB_RUN_ID', '')}/{os.environ.get('GITHUB_RUN_ATTEMPT', '')}",
        "trigger": trigger,
    }
    (ROOT / "_site/evidence/latest/meta.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8",
    )
    _append_file("GITHUB_STEP_SUMMARY", f"🧾 📌 {data['sha']} · 📦 {data['build_run']} · ⚡ {trigger['event']} {trigger['sha']} {trigger['run']}\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("commit-repos-api").set_defaults(func=_cmd_commit_repos_api)
    sub.add_parser("refresh-procedure-sources").set_defaults(func=_cmd_refresh_procedure_sources)
    sub.add_parser("prepare-catalog-codec").set_defaults(func=_cmd_prepare_catalog_codec)
    sub.add_parser("prepare-catalog-delta").set_defaults(func=_cmd_prepare_catalog_delta)
    sub.add_parser("write-stagehand-meta").set_defaults(func=_cmd_write_stagehand_meta)
    sub.add_parser("stagehand-meta-json").set_defaults(func=_cmd_stagehand_meta_json)
    sub.add_parser("capture-stagehand-screenshots").set_defaults(func=_cmd_capture_stagehand_screenshots)
    pswb = sub.add_parser("verify-pswb-assets")
    pswb.add_argument("--with-suite", action="store_true", help="Then run the test suite (the follow-main check).")
    pswb.set_defaults(func=_cmd_verify_pswb_assets)
    for name, fn, h in (
        ("browser-evidence", cmd_browser_evidence, "Stage the site and re-record the README's browser GIF from its receipt's plan."),
        ("pages-record-samples", cmd_pages_record_samples, "Record moving sample GIFs of repository Pages and 🧰 Tools cards."),
        ("pages-record-cards", cmd_pages_record_cards, "Record guide demos and the chat index, and build tools from other repositories."),
        ("pages-require-built-studios", cmd_pages_require_built_studios, "Require the Slide Studio and pinned Table Studio in the Pages artifact."),
        ("pages-require-rich-markdown", cmd_pages_require_rich_markdown, "Require Shiki and Temml output in the published rich Markdown."),
        ("pages-clipboard-install", cmd_pages_clipboard_install, "Install the requested Playwright engines."),
        ("pages-clipboard", cmd_pages_clipboard, "Run staged studio browser pytest (clipboard and related tool checks)."),
        ("pages-audio-clipboard", cmd_pages_audio_clipboard, "Exercise audio and map clipboard in Chromium."),
        ("pages-listen-panel", cmd_pages_listen_panel, "Exercise listen panel in Chromium."),
        ("pages-screenshots", cmd_pages_screenshots, "Capture latest desktop and mobile screenshots."),
        ("pages-evidence-meta", cmd_pages_evidence_meta, "Write _site/evidence/latest/meta.json."),
    ):
        sub.add_parser(name, help=h).set_defaults(func=fn)
    narration = sub.add_parser("pages-verify-narration-dictionary", help="Verify the full or clipboard-only Pages artifact.")
    narration.add_argument("--scope", choices=("full", "clipboard"), required=True)
    narration.set_defaults(func=cmd_pages_verify_narration_dictionary)
    model = sub.add_parser("chat-model", help="Name /ask's stand-in model for the Actions cache, and with --fetch download it.")
    model.add_argument("--fetch", type=Path, metavar="PATH", help="download the model to PATH")
    model.set_defaults(func=cmd_chat_model)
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
