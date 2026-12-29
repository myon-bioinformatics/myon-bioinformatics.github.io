"""Record the staged Motion workshop in Chromium, using its own export controls."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil


def capture(page, origin, plan, output, visuals=(), effects=(), *, timeout_ms=90_000):
    """Use the UI's plan import and actual browser download; never rename another container."""
    page.goto(origin + "/tools/#motion")
    page.wait_for_function("globalThis.uiViews?.current === 'motion'")
    editor = page.locator("[data-video-editor]")
    words = editor.evaluate("element => JSON.parse(element.dataset.words)")
    status = page.locator("#video-status")
    # Ironmate decodes native TOON on the CLI host; no browser Python boot is needed.
    with plan.open("rb") as handle:
        source = handle.read(4 * 1024 * 1024 + 1)
    if len(source) > 4 * 1024 * 1024:
        raise ValueError("Motion plan exceeds 4 MiB")
    if plan.suffix == ".toon":
        from scripts.cli_support import toon

        data = toon.parse_toon(source.decode("utf-8"))
        source = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
    page.locator("#video-open-plan").set_input_files(
        {"name": "motion-plan.json", "mimeType": "application/json", "buffer": source}
    )
    page.wait_for_function(
        "([ok,bad]) => [ok,bad].includes(document.querySelector('#video-status')?.textContent)",
        arg=[words["restored"], words["unreadable_plan"]], timeout=timeout_ms,
    )
    if status.text_content() != words["restored"]:
        raise ValueError("Motion rejected the edit plan")
    if visuals:
        page.locator("#video-gif-files").set_input_files([str(path) for path in visuals])
    if effects:
        page.locator("#video-sfx-files").set_input_files([str(path) for path, _ in effects])
        for index, (_, start) in enumerate(effects):
            page.locator("#video-sfx-list li").nth(index).locator('input[type=number]').fill(str(start))

    # The drawn timeline is the plan as written until a voice is made.
    timeline = page.locator("#video-timeline [data-ui-media-timeline]")
    page.wait_for_function(
        """([visuals,sfx]) => {
          const clips = track => document.querySelectorAll(`#video-timeline [data-track="${track}"] [data-clip]`).length;
          return document.querySelector('#video-timeline [data-ui-media-timeline]')
            && clips('gif') === visuals && clips('sfx') === sfx;
        }""", arg=[len(visuals), len(effects)], timeout=timeout_ms,
    )
    projection = {"duration_us": int(timeline.get_attribute("data-duration-us")),
                  "sfx": timeline.locator('[data-track="sfx"] [data-clip]').evaluate_all(
                      "clips => clips.map(clip => ({start_us: Number(clip.dataset.startUs)}))")}
    if not 0 < projection["duration_us"] <= (timeout_ms - 2000) * 1000:
        raise ValueError("Timeline is empty or too long for the requested timeout")
    if any(row["start_us"] != round(start * 1_000_000)
           for row, (_, start) in zip(projection["sfx"], effects, strict=True)):
        raise ValueError("Motion did not accept an effect start time")

    mp4 = output.suffix == ".mp4"
    control = page.locator("#video-export-mp4" if mp4 else "#video-export")
    if mp4 and (not control.count() or control.evaluate("button => button.hidden")):
        raise ValueError("Native MP4 is unavailable for this browser/timeline; use .webm")
    label = control.get_attribute("data-chrome-io")
    menu = page.locator('#tools-chrome [data-menu="save"]')
    with page.expect_download(timeout=timeout_ms) as info:
        menu.locator(":scope > summary").click()
        menu.locator("[data-chrome-io-row]").get_by_role("button", name=label, exact=True).click()
    download = info.value
    with download.path().open("rb") as src:
        header = src.read(12)
        if (Path(download.suggested_filename).suffix != output.suffix
                or not (header[4:8] == b"ftyp" if mp4 else header.startswith(b"\x1a\x45\xdf\xa3"))):
            raise ValueError("Browser download does not match the requested container")
        src.seek(0)
        with output.open("xb") as dest:
            shutil.copyfileobj(src, dest)
    # A line lasts until its voice ends, so the exported timeline can be longer than the written plan.
    projection["duration_us"] = int(timeline.get_attribute("data-duration-us"))
    return projection


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True, help="local staged Portfolio directory")
    parser.add_argument("--plan", type=Path, required=True, help="Motion .toon or .json edit plan")
    parser.add_argument("--output", type=Path, required=True, help="new .webm or .mp4 file")
    parser.add_argument("--visual", type=Path, action="append", default=[])
    parser.add_argument("--effect", nargs=2, action="append", default=[], metavar=("FILE", "START_SECONDS"))
    parser.add_argument("--chromium", help="existing Chromium executable")
    parser.add_argument("--width", type=int, choices=(320, 1280), default=1280, help="viewport width in px")
    parser.add_argument("--timeout", type=int, default=90, help="seconds per browser operation (3–300)")
    args = parser.parse_args(argv)
    try:
        if not (args.site / "tools" / "index.html").is_file():
            raise ValueError("--site must contain tools/index.html from the Portfolio build")
        if args.plan.suffix not in (".toon", ".json") or not args.plan.is_file():
            raise ValueError("--plan must be a Motion .toon or .json file")
        if args.output.suffix not in (".webm", ".mp4") or args.output.exists():
            raise ValueError("--output must be a new .webm or .mp4 file")
        if not 3 <= args.timeout <= 300:
            raise ValueError("--timeout must be between 3 and 300 seconds")
        effects = [(Path(path), float(start)) for path, start in args.effect]
        if any(not path.is_file() or not math.isfinite(start) or start < 0 for path, start in effects):
            raise ValueError("Each effect needs an existing file and a nonnegative finite time")
        if any(not path.is_file() for path in args.visual):
            raise ValueError("Each visual needs an existing file")
        if effects and args.output.suffix == ".mp4":
            raise ValueError("Motion's native MP4 is video-only; use .webm with effects")

        from btk import find_browser, serve_static
        from playwright.sync_api import Error as BrowserError, sync_playwright

        try:
            with serve_static(args.site.resolve()) as origin, sync_playwright() as playwright:
                engine = playwright.chromium
                executable = args.chromium or find_browser("chromium", engine.executable_path)["path"]
                with engine.launch(**({"executable_path": executable} if executable else {})) as browser:
                    with browser.new_context(viewport={"width": args.width, "height": 800},
                                             accept_downloads=True) as context:
                        context.set_default_timeout(args.timeout * 1000)
                        projection = capture(context.new_page(), origin, args.plan, args.output,
                                             args.visual, effects, timeout_ms=args.timeout * 1000)
                        print(json.dumps({"output": str(args.output), "duration_us": projection["duration_us"],
                                          "effects": len(projection["sfx"]), "chromium": browser.version}))
        except BrowserError as exc:
            raise ValueError(str(exc)) from exc
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"motion-capture: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
