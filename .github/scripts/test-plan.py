"""Select the Portfolio CI test targets and execute the declared static plan."""

import argparse
import json
import os
import subprocess
from pathlib import Path


SMOKE = "tests/test_fleet.py"
STATIC = {
    "assets": ("tests/test_assets.py",),
    "catalog": ("tests/test_repos_catalog_delta.py",),
    "ci-plan": (),  # Explicit CI-plan path: safe to narrow only on a matched PR.
    "flow": ("tests/test_daniell_markdown.py",),
    "front": (),  # These modules need the browser environment.
    "guides": ("tests/test_osaka_guide.py", "tests/test_world_education.py", "tests/test_world_tokyo.py"),
    "listen": ("tests/test_listen_lab.py",),
    "portal": (),
    "smoke": (),
    "studio": ("tests/test_publish_composition.py",),
    "tooling": ("tests/test_tooling.py",),
    "world": ("tests/test_world.py",),
}
BROWSER = {"flow", "front", "studio", "world"}


def test_plan(run_all, selected, event="", reason=""):
    if run_all == "false" and reason == "matched":
        try:
            names = json.loads(selected)
        except ValueError:
            names = None
        if isinstance(names, list) and names and all(isinstance(name, str) and name in STATIC for name in names):
            names = set(names)
            # Only the explicitly mapped planner change (optionally its existing
            # smoke test/documentation paths) receives the PR-only fast path.
            # Mixed product changes and non-PR runs keep the full browser gate.
            if "ci-plan" in names:
                if event == "pull_request" and names <= {"ci-plan", "smoke"}:
                    return ["tests"], {"front"}, True, ["front"]
                return ["tests"], BROWSER, True, browser_lanes(BROWSER)
            # Keep all static checks and front browser checks for portal content.
            # Shared inputs remain unmapped. Explicit World changes retain both lanes.
            if "portal" in names:
                browser = BROWSER if "world" in names else BROWSER - {"world"}
                return ["tests"], browser, True, browser_lanes(browser)
            browser = BROWSER & names
            return [SMOKE, *(target for name in sorted(names) for target in STATIC[name])], browser, False, browser_lanes(browser)
    return ["tests"], BROWSER, True, browser_lanes(BROWSER)


def run_static(targets, junitxml):
    allowed = {"tests", SMOKE, *(target for suite in STATIC.values() for target in suite)}
    if not targets or any(target not in allowed for target in targets):
        raise ValueError("expected a nonempty declared static test plan")
    if "tests" in targets and targets != ["tests"]:
        raise ValueError("full test plan must be the sole target")
    # 🧵 The test group spreads the plan over the runner's cores (pytest-xdist); the smoke file alone stays one process.
    group, workers = ("smoke", []) if targets == [SMOKE] else ("test", ["-n", "auto"])
    return subprocess.run(
        ["uv", "run", "--locked", "--only-group", group, "python", "-m", "pytest",
         *workers, *targets, "--junitxml=" + junitxml], check=False,
    ).returncode


def browser_lanes(browser):
    # 📶 Four manuscript levels share Studio/World; the full everything stress case has its own runner.
    lanes = {"world": "levels", "studio": "levels"}
    lanes = {lanes.get(name, "front") for name in browser}
    return sorted(lanes | {"levels", "everything"} if "front" in browser else lanes)


def expected_reports(browser):
    reports = ["junit-portal-py3.15/portal.xml"]
    if "front" in browser:
        reports.extend(f"junit-front-py3.15/{name}.xml" for name in ("front-complement", "front-complement-2", "front-complement-3"))
    if "world" in browser:
        reports.append("junit-world-py3.15/world.xml")
    return reports


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-static", action="store_true")
    parser.add_argument("--junitxml")
    args = parser.parse_args(argv)
    if args.run_static:
        if not args.junitxml:
            parser.error("--run-static requires --junitxml")
        return run_static(os.environ["PYTEST_TARGETS"].split(), args.junitxml)
    if args.junitxml:
        parser.error("--junitxml requires --run-static")
    targets, browser, full, lanes = test_plan(
        os.environ["RUN_ALL"], os.environ["SELECTED_SUITES"],
        os.environ.get("GITHUB_EVENT_NAME", ""), os.environ.get("SUITE_SELECTION_REASON", ""))
    outputs = {
        "targets": " ".join(targets),
        "full": str(full).lower(),
        "catalog": str(full or "tests/test_repos_catalog_delta.py" in targets).lower(),
        "browser": str(bool(browser)).lower(),
        "lanes": json.dumps(lanes),
        "expected_reports": json.dumps(expected_reports(browser), separators=(",", ":")),
        **{name: str(name in browser).lower() for name in sorted(BROWSER)},
    }
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        for key, value in outputs.items():
            print(f"{key}={value}", file=stream)


if __name__ == "__main__":
    raise SystemExit(main())
