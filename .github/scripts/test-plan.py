"""Write the Portfolio CI test targets and browser groups to GitHub step outputs."""

import json
import os
from pathlib import Path


SMOKE = "tests/test_fleet.py"
STATIC = {
    "assets": ("tests/test_assets.py",),
    "catalog": ("tests/test_repos_catalog_delta.py",),
    "flow": ("tests/test_flow_lab.py", "tests/test_repo_operations.py", "tests/test_site.py::test_flow_lab_shows_every_ffss_scene_and_every_dragowing_figure"),
    "front": (),  # These modules need the browser environment.
    "guides": ("tests/test_osaka_guide.py", "tests/test_world_education.py", "tests/test_world_tokyo.py"),
    "listen": ("tests/test_listen_lab.py",),
    "smoke": (),
    "studio": ("tests/test_publish_composition.py",),
    "tooling": ("tests/test_tooling.py",),
    "world": ("tests/test_world.py",),
}
BROWSER = {"flow", "front", "studio", "world"}


def test_plan(run_all, selected):
    if run_all == "false":
        try:
            names = json.loads(selected)
        except ValueError:
            names = None
        if isinstance(names, list) and names and all(isinstance(name, str) and name in STATIC for name in names):
            names = set(names)
            return [SMOKE, *(target for name in sorted(names) for target in STATIC[name])], BROWSER & names, False
    return ["tests"], BROWSER, True


def main():
    targets, browser, full = test_plan(os.environ["RUN_ALL"], os.environ["SELECTED_SUITES"])
    outputs = {
        "targets": " ".join(targets),
        "full": str(full).lower(),
        "catalog": str(full or "tests/test_repos_catalog_delta.py" in targets).lower(),
        "browser": str(bool(browser)).lower(),
        **{name: str(name in browser).lower() for name in sorted(BROWSER)},
    }
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        for key, value in outputs.items():
            print(f"{key}={value}", file=stream)


if __name__ == "__main__":
    main()
