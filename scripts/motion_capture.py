"""Record the staged Motion workshop in Chromium, using its own export controls."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import sys


def capture(page, origin, plan, output, visuals=(), effects=(), *, assets=(), timeout_ms=90_000):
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
    if plan.suffix in (".toon", ".fcpxml"):
        from vendor.ironlib.json_structure import dump_toon, parse_toon

        if plan.suffix == ".fcpxml":
            from vendor.ironlib.xml_structure import fcpxml_to_structure

            source = dump_toon(fcpxml_to_structure(source)).encode()
        data = parse_toon(source.decode("utf-8"))
    else:
        data = json.loads(source)
    xml = isinstance(data, dict) and data.get("schema") == "ironmate-xml-structure/1"
    if xml:
        from scripts.motion_fcpxml import project

        if visuals or effects:
            raise ValueError("Use --asset only with FCPXML")
        data, visuals, effects = project(data, assets)
        if effects and output.suffix == ".mp4":
            raise ValueError("Use WebM for FCPXML audio")
    elif assets:
        raise ValueError("--asset requires an FCPXML tree")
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
        for index, (_, start) in enumerate(effects if not xml else ()):
            page.locator("#video-sfx-list li").nth(index).locator('input[type=number]').fill(str(start))

    # The inspector is the workshop's canonical projection, not a second timeline.
    page.locator("#video-layer").select_option("plan")
    inspector = page.locator("#video-layer-view")
    page.wait_for_function(
        """([visuals,sfx]) => {
          try {
            const p=JSON.parse(document.querySelector('#video-layer-view').textContent);
            return p.visuals.length === visuals && p.sfx.length === sfx;
          } catch { return false; }
        }""", arg=[len(visuals), len(effects)], timeout=timeout_ms,
    )
    projection = json.loads(inspector.text_content())
    if xml:
        for lane in ("visuals", "sfx"):
            for expected, actual in zip(data[lane], projection[lane], strict=True):
                if not expected.items() <= actual.items():
                    raise ValueError(f"Motion changed {lane} timing or asset")
        if projection["duration_us"] != data["duration_us"] or projection.get("fcpxml") != data["fcpxml"]:
            raise ValueError("Motion changed FCPXML timing")
        for lane, track in (("visuals", "gif"), ("sfx", "sfx")):
            clips = page.locator(f'#video-timeline [data-track="{track}"] [data-clip]')
            actual = clips.evaluate_all("els => els.map(e => [+e.dataset.startUs, +e.dataset.durationUs])")
            if actual != [[c["start_us"], c["duration_us"]] for c in data[lane]]:
                raise ValueError(f"PSWB timeline rejected {lane}")
        page.locator("#video-clips img").evaluate_all("imgs => Promise.all(imgs.map(i => i.decode()))")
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
    return projection


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True, help="local staged Portfolio directory")
    parser.add_argument("--plan", type=Path, required=True, help="Motion .toon, .json or .fcpxml edit plan")
    parser.add_argument("--output", type=Path, required=True, help="new .webm or .mp4 file")
    parser.add_argument("--asset", nargs=2, action="append", default=[], metavar=("ID", "FILE"))
    parser.add_argument("--visual", type=Path, action="append", default=[])
    parser.add_argument("--effect", nargs=2, action="append", default=[], metavar=("FILE", "START_SECONDS"))
    parser.add_argument("--chromium", help="existing Chromium executable")
    parser.add_argument("--width", type=int, choices=(320, 1280), default=1280)
    parser.add_argument("--timeout", type=int, default=90, help="seconds per browser operation (3–300)")
    args = parser.parse_args(argv)
    try:
        if not (args.site / "tools" / "index.html").is_file():
            raise ValueError("--site must contain tools/index.html from the Portfolio build")
        if args.plan.suffix not in (".toon", ".json", ".fcpxml") or not args.plan.is_file():
            raise ValueError("--plan must be a Motion .toon, .json or .fcpxml file")
        if args.output.suffix not in (".webm", ".mp4") or args.output.exists():
            raise ValueError("--output must be a new .webm or .mp4 file")
        if not 3 <= args.timeout <= 300:
            raise ValueError("--timeout must be between 3 and 300 seconds")
        effects = [(Path(path), float(start)) for path, start in args.effect]
        if any(not path.is_file() or not math.isfinite(start) or start < 0 for path, start in effects):
            raise ValueError("Each effect needs an existing file and a nonnegative finite time")
        if any(not Path(path).is_file() for _, path in args.asset):
            raise ValueError("Each asset needs an existing file")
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
                                             args.visual, effects, assets=args.asset, timeout_ms=args.timeout * 1000)
                        print(json.dumps({"output": str(args.output), "duration_us": projection["duration_us"],
                                          "effects": len(projection["sfx"]), "chromium": browser.version}))
        except BrowserError as exc:
            raise ValueError(str(exc)) from exc
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"motion-capture: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
