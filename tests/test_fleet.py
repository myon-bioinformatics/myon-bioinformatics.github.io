"""🚢 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): vendor lock, parent workflow pins and CI job order."""

import unittest
import json
import runpy
import re
import shlex
import tomllib
from pathlib import Path

from scripts.cli_support import cli_args

fleet = cli_args.load_vendored("portfolio_fleet_check", Path(__file__).resolve().parents[1] / "vendor/fleet_check.py")

ROOT = fleet.repo_root(__file__)
# Local rollout contract; adopted vendor locks are deliberately independent.
PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main
PARENT_ACTIONLINT_PIN = "main"  # 🔁 own sources follow main
PARENT_HANDOFF_PIN = "main"  # 🔁 own sources follow main
PARENT_SUITE_SELECTION_PIN = "main"  # 🔁 own sources follow main
PARENT_PARITY_PIN = "main"  # 🔁 own sources follow main
PARENT_CHROMIUM_PIN = "main"  # 🔁 own sources follow main
# 🔒 reviewed write-capable provider (waits out a late read-back; source-guarded when artifact_source_sha is given, #875): one pin (#1049)
PARENT_EVIDENCE_COMMIT_PIN = "aa74a5a052749409c894f935b7ffb45c84a36435"
PARENT_JS_ADOPTION_PIN = "3387c52996e65bc8919a8f9015b790625b592f79 # 📌 canonical JS adoption retry (#837)"  # 📌 reviewed diagnostics provider


def test_vendor_lock_matches_checked_in_bytes_and_accepted_commits():
    rows = fleet.check_lock(ROOT)      # the one lock: tools/vendor/ (HTML import, lab) and vendor/ (parent)
    assert {'tools/vendor/lab/html_snapshot.py', 'vendor/png.py',
            'tools/vendor/pswb/LICENSE', 'vendor/queryu.py'} <= set(rows)
    sources = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["uv"]["sources"]
    assert sources["cli-args-dev"]["branch"] == "main"


def test_every_vendor_locked_destination_is_text_pinned():
    # 🪟 A Windows checkout must not CRLF-rewrite a digest-pinned vendor copy:
    # every vendor.lock.json destination is covered by a `-text` rule.
    import fnmatch
    rules = [line.split() for line in (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.startswith("#")]
    patterns = [pattern for pattern, *attrs in rules if "-text" in attrs]
    destinations = [row["destination"] for row in json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]]
    uncovered = [path for path in destinations
                 if not any(fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(path, pattern.removesuffix("/**") + "/*")
                            for pattern in patterns)]
    assert uncovered == [], uncovered


def test_parent_workflow_references_use_reviewed_rollout_commit():
    pins = fleet.parent_refs(ROOT, skip=(".vendor-sync-tools",))
    assert set(pins) == {"main", PARENT_EVIDENCE_COMMIT_PIN,
                         PARENT_JS_ADOPTION_PIN}, pins  # 🔁 normal providers follow main; write-capable evidence is immutable
    assert f"uses: {fleet.PARENT}/.github/workflows/reusable-actionlint.yml@{PARENT_ACTIONLINT_PIN}" in fleet.workflow_job(ROOT, "actionlint", "ci.yml")
    for job, workflow in (("static", "ci.yml"), ("build", "pages.yml")):
        assert "fleet_records.py" not in fleet.workflow_job(ROOT, job, workflow)      # 🧭 the operations view is retired
    for job, workflow in (("browser", "ci.yml"), ("build", "pages.yml")):
        assert f"uses: {fleet.PARENT}/.github/actions/setup-chromium@{PARENT_CHROMIUM_PIN}" in fleet.workflow_job(ROOT, job, workflow)
    compare = fleet.workflow_job(ROOT, "python-result-parity", "ci.yml")
    assert f"uses: {fleet.PARENT}/.github/actions/compare-python-results@{PARENT_PARITY_PIN}" in compare
    assert 'candidate-versions: "3.12"' in compare
    lint = fleet.workflow_job(ROOT, "actionlint", "ci.yml")
    assert "needs.changes.result != 'success'" in lint
    assert "needs.changes.outputs.workflow_changed != 'false'" in lint
    assert "enforce-rfp: true" in lint
    # 🎞️ One artifact per job: the home screen, the chat, the maps and the README's main GIF (a full run) from the front lane, the tool chrome
    # (a World run) from the levels lane, where those checks run. A glob without a match fails, so each is named only when recorded.
    pages_build = fleet.workflow_job(ROOT, "build", "pages.yml")
    pages_evidence = fleet.workflow_job(ROOT, "evidence", "pages.yml")
    assert "staged_checkout: ${{ steps.checkout.outputs.commit }}" in pages_build
    assert f"uses: {fleet.PARENT}/.github/workflows/reusable-evidence-commit.yml@{PARENT_EVIDENCE_COMMIT_PIN}" in pages_evidence
    assert "artifact_source_sha: ${{ needs.build.outputs.staged_checkout }}" in pages_evidence
    assert "needs.build.outputs.staged_checkout != \'\'" in pages_evidence

    evidence = fleet.workflow_job(ROOT, "evidence", "ci.yml")
    assert f"uses: {fleet.PARENT}/.github/workflows/reusable-evidence-commit.yml@{PARENT_EVIDENCE_COMMIT_PIN}" in evidence
    assert "contents: write" in evidence
    assert "needs: [changes, browser]" in evidence
    assert "    if: github.event_name != 'pull_request' && (needs.changes.outputs.full == 'true' || needs.changes.outputs.world == 'true')" in evidence
    assert "artifact: ${{ needs.changes.outputs.full == 'true' && 'portfolio-browser-evidence-front' || 'portfolio-browser-evidence-levels' }}" in evidence
    assert "artifact_secondary: ${{ needs.changes.outputs.full == 'true' && needs.changes.outputs.world == 'true' && 'portfolio-browser-evidence-levels' || '' }}" in evidence
    assert "needs.changes.outputs.full == 'true' && 'docs/evidence/home-screen.gif=home-screen/home-screen-shortcut-*.gif docs/evidence/chat.gif=chat/chat-conversation-*.gif docs/evidence/chat-gauge.gif=chat-gauge/chat-gauge-*.gif docs/evidence/maps.gif=maps/map-links-pins-*.gif docs/evidence/browser.gif=browser/browser.gif docs/evidence/browser.json=browser/browser.json' || ''" in evidence
    assert ("needs.changes.outputs.world == 'true' && (needs.changes.outputs.full == 'true' && "
            "'docs/evidence/tools-chrome.gif=../evidence-secondary/tools-chrome/tools-chrome-star-and-language-*.gif' || "
            "'docs/evidence/tools-chrome.gif=tools-chrome/tools-chrome-star-and-language-*.gif') || ''" in evidence)
    assert "  evidence-front:" not in (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "  evidence-world:" not in (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")


def test_makimono_browser_builder_checkout_includes_canonical_cache_provider():
    # MAKIMONO's adopted npm assets call js_adopt with its pinned CCCC source.
    # The sparse checkout must stage that exact provider in both build lanes.
    for job, workflow in (("build", "pages.yml"),):
        source = fleet.workflow_job(ROOT, job, workflow)
        assert "repository: myon-bioinformatics/MAKIMONO" in source
        assert "            tools/build/browser-modules\n" in source
        assert "            makimonolib/_cacherecycle.py\n" in source
        assert "            makimonolib/vendor_support.py\n" in source



def test_each_provider_repository_has_one_ref_across_ci_and_pages():
    """📌 ci.yml and pages.yml check a provider out at one ref, so the tests and the deployed build read the same source."""
    import re
    refs = {}
    for workflow in ("ci.yml", "pages.yml"):
        text = (ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8")
        for repository, ref in re.findall(r"repository: myon-bioinformatics/(\S+)\n\s+ref: (\S+)", text):
            refs.setdefault(repository, set()).add(ref)
    assert {"BlueProbe", "FluidFullSpeedSimulation", "NagoyAction", "MAKIMONO", "DRAgoWing"} <= set(refs)
    assert {repository: ref for repository, ref in refs.items() if len(ref) > 1} == {}

def test_portfolio_ci_selects_only_mapped_suites_and_keeps_the_python_baseline():
    changes = fleet.workflow_job(ROOT, "changes")
    assert f"uses: {fleet.PARENT}/.github/actions/classify-changes@{PARENT_SUITE_SELECTION_PIN}" in changes
    assert "select_push: true" in changes
    assert "actions: read" in changes and "fetch-depth: 0" in changes
    assert "GH_TOKEN: ${{ github.event_name == 'push' && github.token || '' }}" in changes
    # 🧭 The plan runs in changes, so browser never waits for static's own checks.
    assert "id: plan" in changes and "python3 -S .github/scripts/test-plan.py" in changes
    assert "SUITE_SELECTION_REASON: ${{ steps.classify.outputs.suite_selection_reason }}" in changes
    assert 'paths: "*"' in fleet.workflow_job(ROOT, "actionlint")
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "github.event_name != 'schedule'" in workflow and "  schedule:" in workflow
    assert "group: ${{ github.workflow }}-${{ github.event_name }}-${{ github.ref }}" in workflow
    mapping, _ = json.JSONDecoder().raw_decode(changes.split("suite_paths: >-", 1)[1].lstrip())
    # Written policy is not a shipped manuscript. Do not give the same
    # exemption to all of docs/, which includes rendered introductions.
    assert "docs/ssot.md" in mapping["smoke"] and "docs/" not in mapping["smoke"]
    assert mapping["ci-plan"] == [".github/scripts/test-plan.py"]
    assert "tests/test_route_hold.py" in mapping["studio"]  # route tests require the levels lane's Ironmate frame
    assert "docs/site.md" not in mapping["smoke"] and "docs/intro.ja.md" not in mapping["smoke"]
    static = fleet.workflow_job(ROOT, "static", setup="astral-sh/setup-uv@", inputs=('python-version: "3.15"',))
    assert "needs: changes" in static and "if: ${{ !cancelled() }}" in static
    assert "python -S .github/scripts/test-plan.py --run-static --junitxml=reports/portal.xml" in static
    blueprobe, = [step for step in static.split('\n      - ')[1:]
                  if 'repository: myon-bioinformatics/BlueProbe' in step]
    assert "if: needs.changes.outputs.full == 'true' || needs.changes.outputs.flow == 'true' || needs.changes.outputs.world == 'true'\n" in blueprobe
    assert "path: .test-deps/blueprobe\n" in blueprobe and "            blueprobe.py\n" in blueprobe
    acceptance, = [step for step in static.split('\n      - ')[1:] if '--run-static --junitxml=' in step]
    assert static.index(blueprobe) < static.index(acceptance)
    assert 'PORTFOLIO_REQUIRE_BLUEPROBE: "1"\n' in acceptance

    plan = runpy.run_path(str(ROOT / ".github/scripts/test-plan.py"))
    def prepare(run_all, selected, event="", reason="matched"):
        return plan["test_plan"](run_all, selected, event, reason)

    from unittest.mock import patch
    from types import SimpleNamespace

    with patch.object(plan["subprocess"], "run", return_value=SimpleNamespace(returncode=7)) as run:
        targets, _, _, _ = prepare("false", '["smoke"]')
        assert plan["run_static"](targets, "reports/portal.xml") == 7
        run.assert_called_once_with(
            ["uv", "run", "--locked", "--only-group", "smoke", "python", "-m", "pytest",
             "tests/test_fleet.py", "--junitxml=reports/portal.xml"], check=False)
        for targets in (["tests"], ["tests/test_fleet.py", "tests/test_world.py"]):
            run.reset_mock()
            assert plan["run_static"](targets, "reports/portal.xml") == 7
            run.assert_called_once_with(
                ["uv", "run", "--locked", "--only-group", "test", "python", "-m", "pytest", "-n", "auto",
                 *targets, "--junitxml=reports/portal.xml"], check=False)
        for invalid in ([], ["--collect-only"], ["tests", "tests/test_fleet.py"]):
            with unittest.TestCase().assertRaises(ValueError):
                plan["run_static"](invalid, "reports/portal.xml")
        assert run.call_count == 1
    for suite, paths in mapping.items():
        assert all((ROOT / path).is_file() for path in paths)
        targets, browser, full, _ = prepare("false", json.dumps([suite]))
        if suite == "ci-plan":
            assert full and targets == ["tests"] and browser == {"front", "flow", "studio", "world"}
            continue
        if suite == "portal":
            assert full and targets == ["tests"] and browser == {"front", "flow", "studio"}
            assert not {"tools/rich_markdown.py", "scripts/project_pages.py", "uv.lock",
                        "docs/world-text.md", "scripts/world.py"}.intersection(paths)
            continue
        assert not full and targets[0] == "tests/test_fleet.py"
        assert all((ROOT / target.split("::", 1)[0]).is_file() for target in targets)
        assert browser == ({suite} if suite in {"flow", "front", "studio", "world"} else set())

    assert prepare("false", '["smoke"]') == (["tests/test_fleet.py"], set(), False, [])
    for suites, expected in ((["portal", "front"], ["everything", "front", "levels"]), (["world"], ["levels"]),
                             (["portal", "world"], ["everything", "front", "levels"]), (["smoke"], []),
                             (["flow", "studio"], ["front", "levels"]), (["studio"], ["levels"]),
                             (["flow"], ["front"]), (["front"], ["everything", "front", "levels"]),
                             (["unknown"], ["everything", "front", "levels"])):
        assert plan["browser_lanes"](prepare("false", json.dumps(suites))[1]) == expected
    # Every browser selection is still covered with no unnecessary everything lane.
    from itertools import combinations
    for count in range(5):
        for subset in combinations(("flow", "front", "studio", "world"), count):
            expected = sorted(({"front"} if {"flow", "front"} & set(subset) else set())
                              | ({"levels"} if {"front", "studio", "world"} & set(subset) else set())
                              | ({"everything"} if "front" in subset else set()))
            assert plan["browser_lanes"](set(subset)) == expected
    assert prepare("false", '["world"]') == (["tests/test_fleet.py", "tests/test_world.py"], {"world"}, False, ["levels"])
    assert prepare("false", '["flow","studio"]') == (
        ["tests/test_fleet.py", "tests/test_daniell_markdown.py", "tests/test_publish_composition.py"], {"flow", "studio"}, False,
        ["front", "levels"],
    )
    assert prepare("false", "[]") == (["tests"], {"flow", "front", "studio", "world"}, True, ["everything", "front", "levels"])
    for run_all, suites in (("true", '["flow"]'), ("", ""), ("false", ""), ("false", '["unknown"]')):
        assert prepare(run_all, suites) == (["tests"], {"flow", "front", "studio", "world"}, True, ["everything", "front", "levels"])
    full_plan = (["tests"], {"flow", "front", "studio", "world"}, True, ["everything", "front", "levels"])
    front_plan = (["tests"], {"front"}, True, ["front"])
    for suites in (["ci-plan"], ["smoke", "ci-plan"]):
        assert prepare("false", json.dumps(suites), "pull_request") == front_plan
        for event in ("push", "schedule", ""):
            assert prepare("false", json.dumps(suites), event) == full_plan
    for suite in ("portal", "world", "studio", "flow", "front", "unknown"):
        assert prepare("false", json.dumps(["ci-plan", suite]), "pull_request") == full_plan
    for reason in ("unmapped_path", "unreliable_diff", "invalid_mapping", "no_paths", "forced_path", ""):
        assert prepare("true", "[]", "pull_request", reason) == full_plan
        # Contradictory classifier outputs must not narrow either.
        assert prepare("false", '["ci-plan"]', "pull_request", reason) == full_plan
    for suites in ('["unknown"]', "[]", "", "{", '[null]', '["ci-plan", null]'):
        assert prepare("false", suites, "pull_request") == full_plan
    assert prepare("true", '["ci-plan"]', "pull_request") == full_plan
    assert prepare("false", '["front"]', "pull_request")[3] == ["everything", "front", "levels"]
    world_plan = prepare("false", '["world"]', "pull_request")
    assert world_plan[3] == ["levels"]
    assert "junit-world-py3.15/world.xml" in plan["expected_reports"](world_plan[1])
    assert "junit-world-py3.15/world.xml" in plan["expected_reports"](full_plan[1])
    assert "junit-world-py3.15/world.xml" not in plan["expected_reports"](front_plan[1])
    for event in ("push", "schedule"):
        assert prepare("true", "[]", event, "unreliable_diff") == full_plan

    # Exercise the real workflow's CLI outputs, not only the tuple API.
    import os
    import tempfile
    for run_all, selected, reason, expected in (
        ("false", '["ci-plan"]', "matched", front_plan),
        ("true", "[]", "unmapped_path", full_plan),
        ("true", "[]", "unreliable_diff", full_plan),
        ("false", '["ci-plan","world"]', "matched", full_plan),
    ):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "outputs"
            with patch.dict(os.environ, RUN_ALL=run_all, SELECTED_SUITES=selected,
                            GITHUB_EVENT_NAME="pull_request", SUITE_SELECTION_REASON=reason,
                            GITHUB_OUTPUT=str(output)):
                plan["main"]([])
            values = dict(line.split("=", 1) for line in output.read_text().splitlines())
            assert values["targets"] == "tests" and values["full"] == "true"
            assert json.loads(values["lanes"]) == expected[3]
            assert json.loads(values["expected_reports"]) == plan["expected_reports"](expected[1])
            assert all(values[name] == str(name in expected[1]).lower()
                       for name in ("front", "world", "studio", "flow"))


def test_browser_lane_installs_locked_python_playwright():
    browser = fleet.workflow_job(ROOT, 'browser')
    assert "    needs: changes\n" in browser and "needs: static" not in browser
    install = 'uv sync --locked --only-group browser'
    front = 'python -m pytest -p nagoyaction -p no:cacheprovider tests/test_front_page.py'
    assert install in browser
    assert browser.index(install) < browser.index(front)
    route_check, = [step for step in browser.split("\n          - ") if "tests/test_route_hold.py" in step]
    assert "matrix.lane == 'levels' && needs.changes.outputs.studio == 'true'" in route_check
    assert "tests/studio_routes_browser.py tests/test_route_hold.py -q -rs --durations=10" in route_check
    assert 'npx ' not in browser
    # Node world parity belongs to the static plan, including a world-only change.
    static = fleet.workflow_job(ROOT, "static")
    static_node, = [step for step in static.split('\n      - ')[1:] if 'uses: actions/setup-node@' in step]
    assert "if: needs.changes.outputs.full == 'true' || needs.changes.outputs.world == 'true'\n" in static_node
    assert 'node-version: "26.15.1"' in static_node
    assert static.index(static_node) < static.index("python -S .github/scripts/test-plan.py --run-static")
    assert 'tests/test_world.py' not in browser
    assert 'tests/world_browser.py' in browser
    steps = browser.split('\n      - ')[1:]
    assert not [step for step in steps if 'uses: actions/setup-node@' in step or 'npm ' in step]   # 🪄 no flow renderer to build
    assert 'activate-environment: true' in browser
    groups = tomllib.loads((ROOT / 'pyproject.toml').read_text())['dependency-groups']
    assert {'include-group': 'samples'} in groups['browser']                         # Playwright comes with the 🎥 samples group
    assert any(isinstance(item, str) and item.startswith('playwright>=') for item in groups['samples'])


def test_world_check_is_one_process_on_the_levels_lane_and_requires_its_report():
    browser = fleet.workflow_job(ROOT, "browser")
    commands = [shlex.split(line.partition("run:")[2]) for line in browser.splitlines()
                if line.lstrip().startswith("run:") and "tests/world_browser.py" in line]
    # 🌍 One process, no rounds and no partitioner: the seven areas open and the tool chrome's GIF is recorded.
    assert commands == [["python", "-m", "pytest", "-p", "no:cacheprovider", "tests/world_browser.py", "-q", "--durations=10",
                         "--junitxml=reports/world.xml"]]
    assert "world-nagoyaction" not in browser and "WORLD_SHOTS" not in browser
    upload = browser.index("name: Preserve World JUnit")
    assert upload < browser.index("name: Preserve screenshots and generated evidence")
    # 🧵 Every check names its lane; World stays on levels, and one lane's failure does not cancel others' evidence or JUnit.
    assert "    strategy:\n      fail-fast: false\n      matrix:\n        lane: ${{ fromJSON(needs.changes.outputs.lanes) }}\n" in browser
    assert "matrix.lane == 'world'" not in browser
    provider = upload
    # 🧵 The front page and the maps are the front lane's own group: each a separate process with its own staged site and
    # no shared pytest cache; all run to the end before the gate and the uploads. 📶 Each manuscript level is its
    # own process of the front page's module, named by explicit nodeid: with the front page's -k complement every test
    # of the module runs exactly once, and the maps run whole. Four levels share the levels runner; everything runs alone.
    # Front selection adds both lanes, unless the existing planner-only fast path explicitly requests just front.
    front = browser.index("- parallel:")
    assert front < provider and browser.count("- parallel:") == 1
    pair = browser[front:provider].partition("\n      - ")[0]
    levels = "every_tool_page_holds_at_each_level"
    graded = f"tests/test_front_page.py::test_{levels}_of_its_manuscript_in_each_language_and_width"
    # 🐺 Err-o-RoadRunner's sentinel wraps the front page's check alone (the lane's longest) and returns pytest's exit code;
    # the propositions are declared on the command and it reads the JUnit file pytest writes.
    sentinel = ["python", "-S", ".test-deps/sentinel/erroroadrunner/erroroadrunner.py", "run", "--timeout", "1200", "--summary",
                "--junit", "reports/front-complement.xml",
                "--report-json", "reports/sentinel/sentinel.json", "--facts-json", "reports/sentinel/sentinel-facts.json",
                "--require", "finishes=timed_out == false", "--require", "not_hung=hung == false",
                "--expect", "keeps_talking=longest_silence_seconds < 300", "--"]
    # 🧵 The front page's complement is three rounds of one seeded partition (the gate's NagoyAction checkout is the plugin).
    rounds = [(["-p", "nagoyaction"], ["-k", f"not {levels}", "--localci-repeat", "3", "--localci-round", str(i), "--localci-seed", "46552",
                                       "--localci-preserve-order", f"--junitxml=reports/front-complement{'' if i == 1 else f'-{i}'}.xml"])
              for i in (1, 2, 3)]
    assert [shlex.split(line.partition("run:")[2]) for line in pair.splitlines() if line.lstrip().startswith("run:")] == [
        [*watch, "python", "-m", "pytest", *plugin, "-p", "no:cacheprovider", module,
         "-q", *(["-s"] if module == f"{graded}[everything]" else []), "--durations=10", *selection]
        for watch, plugin, module, selection in (
            *((watch, plugin, "tests/test_front_page.py", selection)
              for watch, (plugin, selection) in zip((sentinel, [], []), rounds)),
            *(([], [], f"{graded}[{level}]", []) for level in ("bare", "prose", "manual", "as-written")),
            ([], [], f"{graded}[everything]", []),
            ([], [], "tests/test_maps.py", []))] + [
        ["python", "-m", "pytest", "-p", "no:cacheprovider", "tests/test_site.py", "tests/test_rich_markdown_notation_css.py",
         "tests/test_rich_markdown_tone_contrast.py", "-q", "-rs", "-k", "home_screen_in_chromium or chat_in_chromium or (in_chromium and not test_site.py)"],
        ["python", "-m", "scripts.ci_checks", "browser-evidence"],
        ["python", "-m", "pytest", "-p", "no:cacheprovider", "tests/studio_routes_browser.py", "tests/test_route_hold.py",
         "-q", "-rs", "--durations=10"]] + commands
    assert pair.count("PYTHONPATH: ${{ github.workspace }}/.test-deps/sentinel/nagoyaction") == 3
    # 🎭 The parent's shared sentinel action gates that observation right after the group and keeps it (PythDRagoras judges
    # each condition from the checkout the locale propositions already use); its failure fails the lane, and it only runs
    # when the sentinel left its facts. Not junit-*: the collector's expected reports stay as they are.
    shared = "uses: myon-bioinformatics/myon-bioinformatics/.github/actions/sentinel@main\n"
    observed = "if: ${{ !cancelled() && hashFiles('reports/sentinel/sentinel-facts.json') != '' }}\n"
    gate, rest = browser[front:provider].split("\n      - ")[1:]
    assert rest == ""                                                # the World JUnit upload follows directly
    assert gate == ("name: Gate and preserve the front page sentinel observation\n        " + observed + "        " + shared
                    + "        with:\n          stage: gate\n          path: .test-deps/sentinel\n"
                    "          observation: reports/sentinel\n"
                    "          scope: ${{ github.run_id }}/attempt-${{ github.run_attempt }}/front\n"
                    "          artifact: sentinel-front-py3.15\n          pythdragoras-path: .test-deps/pythdragoras")
    fetched = browser[:front]
    for name, path in (("Fetch the sentinel and its gate providers", "path: .test-deps/sentinel\n"),
                       ("Stage the merged PythDRagoras locale propositions", "path: .test-deps/pythdragoras\n")):
        step = fetched[fetched.index(f"name: {name}\n"):].partition("\n      - ")[0]
        assert "if: matrix.lane == 'front' && needs.changes.outputs.front == 'true'\n" in step and path in step
    fetch = fetched[fetched.index("name: Fetch the sentinel and its gate providers\n"):].partition("\n      - ")[0]
    assert shared in fetch and "stage: fetch\n" in fetch and "pythdragoras-path: .test-deps/pythdragoras\n" in fetch
    assert "nagoyaction-ref: 956d394321b50442da450b825b9473aaa279f822" in fetch     # 📌 the one pin shared with pages.yml
    written = (ROOT / "tests/test_front_page.py").read_text(encoding="utf-8")
    assert written.count(f"def test_{levels}") == 1                  # 📶 the name the selections split on is one test of the module
    members = [step for step in pair.split("\n          - ")[1:]]
    assert len(members) == 13 and all(step.count("\n            if: ") == 1 for step in members)
    world = ["tests/world_browser.py" in step for step in members]
    assert world == [False] * 12 + [True]
    studio = ["tests/studio_routes_browser.py" in step for step in members]
    assert studio == [False] * 11 + [True, False]
    chat = ["tests/test_site.py" in step for step in members]
    assert chat == [False] * 9 + [True, False, False, False]
    # 🎞️ The README's main GIF: evidence-gif re-records it from its receipt's plan, beside the chat on the front lane.
    assert ["scripts.ci_checks browser-evidence" in step for step in members] == [False] * 10 + [True, False, False]
    assert ["everything" if "[everything]" in step else "levels" if "::test_" in step or is_world or is_studio else "front"
            for step, is_world, is_studio, is_chat in zip(members, world, studio, chat)] == [
        step.partition("if: matrix.lane == '")[2].partition("' && needs.changes.outputs.")[0] for step in members]
    assert [step.partition("needs.changes.outputs.")[2].partition(" == 'true'\n")[0] for step in members] == [
        "world" if is_world else "studio" if is_studio else "full" if is_chat else "front"
        for step, is_world, is_studio, is_chat in zip(members, world, studio, chat)]
    # 📥 Four level checks, Studio and World share a group; the fifth is alone. The same Ironmate checkout serves both groups.
    # and the World's JUnit upload; the chat, the MAKIMONO checkout it reads and its cached model are the front lane's.
    assert browser.count("matrix.lane == 'levels'") == 8 and pair.count("matrix.lane == 'levels'") == 6
    assert browser.count("matrix.lane == 'everything'") == 2 and pair.count("matrix.lane == 'everything'") == 1
    lab = browser[browser.index("name: Checkout the verified MAKIMONO source\n"):].partition("\n      - ")[0]
    assert "if: matrix.lane == 'front' && (needs.changes.outputs.full == 'true' || needs.changes.outputs.front == 'true')\n" in lab
    assert "path: .test-deps/MAKIMONO\n" in lab
    ironmate = browser[browser.index("name: Checkout current Ironmate Office inputs"):].partition("\n      - ")[0]
    assert ironmate.count("if: (matrix.lane == 'levels' || matrix.lane == 'everything') && (needs.changes.outputs.studio == 'true' || needs.changes.outputs.front == 'true')\n") == 1
    assert "path: .test-deps/Ironmate\n" in ironmate
    assert "continue-on-error" not in pair and pair.count("tests/world_browser.py") == 1
    # 📱💬📝🎨 The home screen, the chat and the rich Markdown pages: one member of the front lane's group (it takes the maps' core
    # when they end), after the checkout its chat reads; /ask reads its model from the Actions cache (CHAT_MIRROR), restored, or downloaded once, before the group.
    alone, = [step for step in members if "tests/test_site.py" in step]
    assert 'PORTFOLIO_REQUIRE_CHROMIUM: "1"' in alone and "CHAT_MIRROR: ${{ github.workspace }}/.test-deps/chat-mirror\n" in alone
    assert browser.index(lab) < browser.index(alone)
    model = browser[browser.index("name: Name the /ask stand-in model\n"):front]
    assert model.count("if: matrix.lane == 'front' && needs.changes.outputs.full == 'true'") == 3
    assert model.count("run: python3 -S -m scripts.ci_checks chat-model") == 2 and "--fetch .test-deps/chat-mirror/model.gguf\n" in model
    assert "key: chat-ask-model-${{ steps.stories.outputs.url }}\n" in model and "path: .test-deps/chat-mirror/model.gguf\n" in model
    assert "steps.stories-cache.outputs.cache-hit != 'true'" in model
    assert browser.count("tests/test_front_page.py") == 8 and browser.count("tests/test_maps.py") == 1
    assert "name: portfolio-browser-evidence-${{ matrix.lane }}\n" in browser[upload:]
    assert "if: ${{ !cancelled() && matrix.lane == 'levels' && needs.changes.outputs.world == 'true' }}" in browser[upload:]
    assert "name: junit-world-py3.15\n" in browser[upload:] and "path: reports/world.xml\n" in browser[upload:]
    assert "if-no-files-found: error" in browser[upload:]
    collector = fleet.workflow_job(ROOT, "failure-identity")
    front_upload = browser[browser.index("name: Preserve Front complement JUnit"):browser.index("name: Preserve screenshots and generated evidence")]
    assert "if: ${{ !cancelled() && matrix.lane == 'front' && needs.changes.outputs.front == 'true' }}" in front_upload
    assert "name: junit-front-py3.15" in front_upload
    assert "path: reports/front-complement*.xml" in front_upload
    assert "if-no-files-found: error" in front_upload
    changes = fleet.workflow_job(ROOT, "changes")
    assert "expected_reports: ${{ steps.plan.outputs.expected_reports }}" in changes
    assert "expected-reports: ${{ needs.changes.outputs.expected_reports || '[\"junit-portal-py3.15/portal.xml\"]' }}" in collector
    assert "browser.result" not in collector  # Missing/failed shards remain expected.


def test_expected_reports_follow_the_plan_not_the_job_result():
    plan = runpy.run_path(str(ROOT / ".github/scripts/test-plan.py"))
    expected_reports = plan["expected_reports"]
    static = ["junit-portal-py3.15/portal.xml"]
    front = [f"junit-front-py3.15/front-complement{suffix}.xml" for suffix in ("", "-2", "-3")]
    world = ["junit-world-py3.15/world.xml"]
    assert expected_reports(set()) == static
    assert expected_reports({"studio", "flow"}) == static
    assert expected_reports({"studio", "front"}) == static + front
    assert expected_reports({"world"}) == static + world
    assert expected_reports({"front", "world", "studio", "flow"}) == static + front + world


def test_pages_browser_modules_use_one_nagoyaction_pipeline():
    plan = tomllib.loads((ROOT / "pipelines/pages-browser-modules.toml").read_text(encoding="utf-8"))
    assert plan["root"] == ".."
    steps = plan["step"]
    names = ["install-builder", "shiki", "temml", "tone", "publish-composition", "3dmol", "plotly", "archify-viewer", "three", "hand-landmarker", "qr", "kome-tts", "mame-tts", "kana-power-number", "kana-power-single", "voice"]
    assert [s["name"] for s in steps] == names
    commands = [[arg.format(**plan["vars"]) for arg in s["run"]] for s in steps]
    assert commands[0] == ["npm", "ci", "--prefix", ".test-deps/makimono/tools/build/browser-modules", "--ignore-scripts"]
    assert sum(cmd[0] == "npm" for cmd in commands) == 1
    assert commands[4] == ["python3", "-S", "scripts/publish_composition.py", "_site"]
    assert commands[-1][:3] == ["python3", "-S", "-c"] and commands[-1][4:] == [".test-deps/makimono", "_site/tools/vendor/voice.mjs"]
    for index, name in enumerate(names):
        if name in {"install-builder", "publish-composition", "voice"}:
            continue
        assert commands[index][3] == name
        assert commands[index][2] == ".test-deps/makimono/tools/build/browser-modules/build.py"
        assert commands[index][4] == (".test-deps/makimono/modules" if index < 3 else "_site/tools/vendor")
        assert commands[index][5:] == ([] if index == 1 else ["--adopt-tool", ".test-deps/js-adopt/tools/js_adopt.py"])
    job = fleet.workflow_job(ROOT, "build", "pages.yml")
    entry = "python3 -S .test-deps/operations/NagoyAction/nagoyaction.py run pipelines/pages-browser-modules.toml"
    assert job.count("repository: myon-bioinformatics/NagoyAction") == 1
    # 🎼 Tone and archify's viewer are built into the per-pin cache only when it misses; the rest of the pipeline runs every time.
    cached = entry + " --only tone archify-viewer three hand-landmarker -v assets=.test-deps/pinned-modules"
    rest = entry + " --only publish-composition 3dmol plotly qr kome-tts mame-tts kana-power-number kana-power-single voice"
    assert job.index(entry + " --until temml") < job.index("Stage the Portfolio preview") < job.index(cached) < job.index(rest)
    assert {name for name in names if name in cached + rest} == set(names[3:])     # every step after temml, once
    assert "path: .test-deps/pinned-modules\n" in job and "cp -R .test-deps/pinned-modules/. _site/tools/vendor/" in job
    assert "ref: 956d394321b50442da450b825b9473aaa279f822" in job
    pages_yaml = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    assert 'pipelines/pages-browser-modules.toml' in pages_yaml
    for entry_path in ("api/**", "docs/**", "services.json"):
        assert f'- "{entry_path}"' in pages_yaml, entry_path
    assert '- "profile.json"' not in pages_yaml and '- "projects.json"' not in pages_yaml
    from scripts import ci_checks
    assert job.count("format('github-pages-{0}', github.run_attempt)") == 2
    assert "pages-artifact.outputs" not in job and "id: pages-artifact" not in job
    assert "artifact_name: ${{ needs.build.outputs.pages_artifact }}" in fleet.workflow_job(ROOT, "deploy", "pages.yml")
    for command in ("pages-build-document-modules", "pages-build-composition-studio", "pages-build-scientific-modules", "pages-artifact-name"):
        with unittest.TestCase().assertRaises(SystemExit):
            ci_checks.build_parser().parse_args([command])


def test_vendor_asset_checks_use_installed_pinned_generator():
    workflow = fleet.workflow_job(ROOT, 'vendor-locked', 'vendor-lock.yml')
    ci_checks = (ROOT / "scripts/ci_checks.py").read_text(encoding="utf-8")
    assert "activate-environment: true" in workflow
    assert "requirements" not in workflow and "pip install" not in workflow
    assert "uv run --locked --only-group pages python -m scripts.ci_checks verify-pswb-assets" in workflow
    assert "scripts/project_pages.py" in ci_checks and "_dirs_equal" in ci_checks
    assert "python -S scripts/project_pages.py" not in workflow
    assert "python -S .vendor-sync-tools/tools/vendor_sync.py check" in workflow
    assert "python -S .vendor-sync-tools/tools/vendor_sync.py recreate" in workflow

    scheduled = fleet.workflow_job(ROOT, "follow-main", "vendor-lock.yml")
    assert "after: uv run --locked --only-group pages python scripts/project_pages.py --refresh-content" in scheduled
    assert "check: uv run --locked python -m scripts.ci_checks verify-pswb-assets --with-suite" in scheduled
    assert "junit-report: true" in scheduled
    assert "vendor_sync.py check" not in scheduled


# 🧰 Scripts: 📝 each one describes itself and ⌨️ one that reads sys.argv declares its arguments (argparse /
# cli_args). Read with ast, never run; the portfolio's script catalog reads the same facts.

class ScriptsDescribeThemselves(unittest.TestCase):
    def test_every_script_has_a_description_and_declared_arguments(self):
        fleet.check_scripts(fleet.repo_root(__file__))

    def test_scripts_are_python(self):
        # 🐍 HTML / CSS / JS are built from Python: the repository keeps no .js / .mjs / .cjs of its own (a page's script is a
        # Python string written out when the site is staged, as publish_composition.audition_js is)
        import subprocess
        listed = subprocess.run(['git', 'ls-files', '--cached', '--', '*.js', '*.mjs', '*.cjs'], cwd=ROOT, capture_output=True, text=True)
        if listed.returncode:
            self.skipTest('needs the git checkout')
        self.assertEqual(listed.stdout.split(), [])

    def test_no_top_level_vendor_package_imports(self):
        # 📦 vendored modules load by path under a repo-unique name (cli_args README: Loading a vendored copy)
        self.assertEqual(fleet.check_no_vendor_package_imports(ROOT), [])

    def test_pull_request_ci_stays_quick(self):
        # ⏱ push limited to branches, superseded PR runs cancelled, every job timed (fleet_check.check_ci)
        fleet.check_ci(fleet.repo_root(__file__))


def test_shared_failure_handoff_preserves_pin_and_producer_outcomes():
    for workflow, needs, gate, ref in (
        ("ci.yml", "[changes, static, browser, actionlint, python-result-parity]", "${{ !cancelled() }}", PARENT_HANDOFF_PIN),
        ("stagehand-v4-reference.yml", "[changes, node, python, metadata, screenshots]", "${{ !cancelled() && (needs.changes.outputs.product_changed == 'true' || contains(needs.*.result, 'failure')) }}", "main"),
    ):
        collector = fleet.workflow_job(ROOT, "failure-identity", workflow)
        assert f"needs: {needs}" in collector
        assert f"if: {gate}" in collector
        assert "producer-failed: ${{ contains(needs.*.result, 'failure') }}" in collector
        assert f"uses: {fleet.PARENT}/.github/workflows/reusable-junit-identity.yml@{ref}" in collector
        assert "contents: read" in collector and "actions: read" in collector
        assert ": write" not in collector


def test_staged_site_readiness_retries_and_fails_closed():
    from unittest.mock import MagicMock, patch

    checks = runpy.run_module("scripts.ci_checks")
    wait = checks["_wait_for_site"]
    url = "http://127.0.0.1:8000/index.html"
    ready, not_ready = MagicMock(), MagicMock()
    ready.__enter__.return_value.status = 200
    not_ready.__enter__.return_value.status = 204
    with patch.object(checks["urllib"].request, "urlopen", side_effect=[OSError("not ready"), not_ready, ready]) as request, \
         patch.object(checks["time"], "sleep") as sleep:
        wait(url)
        assert request.call_count == 3
        assert sleep.call_count == 2
    with patch.object(checks["urllib"].request, "urlopen", return_value=not_ready) as request, \
         patch.object(checks["time"], "sleep") as sleep:
        with unittest.TestCase().assertRaises(RuntimeError):
            wait(url)
        assert request.call_count == 50
        assert sleep.call_count == 49
    with patch.object(checks["urllib"].request, "urlopen", side_effect=OSError("unreachable")) as request, \
         patch.object(checks["time"], "sleep"):
        with unittest.TestCase().assertRaises(OSError):
            wait(url)
        assert request.call_count == 50


def test_pages_studio_install_and_tests_share_one_locked_environment():
    from unittest.mock import call, patch
    from scripts import ci_checks

    environment = ["uv", "run", "--locked", "--only-group", "browser", "python", "-m"]
    with patch.dict(ci_checks.os.environ, {"STUDIO_BROWSERS": "chromium,firefox,webkit", "STUDIO_CHROMIUM_SHARD": "all"}), \
         patch.object(ci_checks, "_run") as run:
        assert ci_checks.cmd_pages_clipboard_install(None) == 0
        assert ci_checks.cmd_pages_clipboard(None) == 0
        assert run.call_args_list == [
            call([*environment, "playwright", "install", "--with-deps", "chromium", "firefox", "webkit"]),
            call([*environment, "pytest", "tests/studio_routes_browser.py", "-q", "-rs", "--durations=0", "--durations-min=0", "-n", "2",
                  "-k", "takes_the_clipboard and not chromium or (tone_composer or read_aloud or restore_spell_code or text_art_box_cells or molecule or model_studio or rich_markdown_live_esm or studio_toon_in_the_manuscript_preview_and_offline_html or reviewed_equations_across_three_workshops or unit_studio_handwriting_and_pc_candidates or workbench_japanese_handwriting or slide_tab_discards_unconfirmed_japanese or video_japanese_handwriting or video_common_voice_assets_restore_without_resynthesis or pdf_studio_application_assistance or procedure_guide_leads_from_words or line_chart_time or spectral_readouts or video_archify or video_artifact_tabs or workshop_draws or magsafe_deep_link or switching_tools or standard_sort_replay or table_artifact_tabs)"
                        " and not (tone_composer_toon or tone_composer_restores_swapped or tone_composer_keeps_whole_draft) or magsafe_webkit or model_studio_pad_coordinates_webkit"]),
        ]


def test_chat_model_names_the_pinned_stand_in_and_fetches_it_on_a_miss(tmp_path, monkeypatch):
    """🤖 The Actions cache key and browser fixture share the same fixed revision; --fetch checks bytes and retries acquisition."""
    import argparse
    from unittest.mock import MagicMock, patch
    from scripts import ci_checks

    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    url = ci_checks.STORIES
    assert re.fullmatch(r"https://huggingface\.co/[^/]+/[^/]+/resolve/[0-9a-f]{40}/.+\.gguf", url)
    assert ci_checks.cmd_chat_model(argparse.Namespace(fetch=None)) == 0
    assert output.read_text() == f"url={url}\n"
    answer = MagicMock()
    answer.__enter__.return_value.read.return_value = b"GGUF"
    import hashlib
    monkeypatch.setattr(ci_checks, "STORIES_BYTES", 4)
    monkeypatch.setattr(ci_checks, "STORIES_SHA256", hashlib.sha256(b"GGUF").hexdigest())
    with patch("urllib.request.urlopen", side_effect=[OSError("reset"), answer]) as fetch, patch("time.sleep"):
        assert ci_checks.cmd_chat_model(argparse.Namespace(fetch=tmp_path / "mirror/model.gguf")) == 0
    assert fetch.call_count == 2 and fetch.call_args.args[0] == url
    assert (tmp_path / "mirror/model.gguf").read_bytes() == b"GGUF"


def test_pages_non_chromium_lanes_run_only_cross_browser_clipboard():
    from unittest.mock import call, patch
    from scripts import ci_checks

    environment = ["uv", "run", "--locked", "--only-group", "browser", "python", "-m"]
    base = "takes_the_clipboard or read_aloud or restore_spell_code or text_art_box_cells or standard_sort_replay or table_artifact_tabs"
    for engine, selection in (("firefox", base), ("webkit", base + " or magsafe_webkit or model_studio_pad_coordinates_webkit")):
        with patch.dict(ci_checks.os.environ, {"STUDIO_BROWSERS": engine, "STUDIO_CHROMIUM_SHARD": "all"}), \
             patch.object(ci_checks, "_run") as run:
            assert ci_checks.cmd_pages_clipboard_install(None) == 0
            assert ci_checks.cmd_pages_clipboard(None) == 0
            assert run.call_args_list == [
                call([*environment, "playwright", "install", "--with-deps", engine]),
                call([*environment, "pytest", "tests/studio_routes_browser.py", "-q", "-rs", "--durations=10",
                      "-k", selection]),
            ]


def test_pages_require_table_studio_rejects_missing_wrong_or_failed_provider(tmp_path, monkeypatch):
    from scripts import ci_checks
    import json
    import re
    import pytest

    monkeypatch.setattr(ci_checks, "ROOT", tmp_path)
    workflow = tmp_path / ".github/workflows/pages.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_bytes((ROOT / ".github/workflows/pages.yml").read_bytes())
    pin = re.search(r"repository: myon-bioinformatics/DRAgoWing\n\s+ref: ([0-9a-f]{40})", workflow.read_text())[1]
    site = tmp_path / "_site"
    receipt = site / "media/tools/receipt.json"
    receipt.parent.mkdir(parents=True)
    view = site / "tools/views/simplex-cells.html"
    view.parent.mkdir(parents=True)
    card, repository = "simplex-cells", "myon-bioinformatics/DRAgoWing"
    good = {"schema": "portfolio-tools/2", "commits": {repository: pin}, "made": [card], "failed": {}}
    def keep(payload):
        receipt.write_text(json.dumps(payload))
    keep(good)
    with pytest.raises(SystemExit, match="missing actual Table Studio view"):
        ci_checks.cmd_pages_require_table_studio(None)
    view.write_text('<main>⏸ unavailable</main>')
    with pytest.raises(SystemExit, match="missing actual Table Studio view"):
        ci_checks.cmd_pages_require_table_studio(None)
    view.write_text('<div id="table-tabs"></div><div id="table-pages-storage"></div><select id="table-page-view"></select>')
    for bad in (good | {"made": []}, good | {"commits": {}}, good | {"commits": {repository: "0" * 40}},
                good | {"failed": {card: "ValueError"}}):
        keep(bad)
        with pytest.raises(SystemExit, match="pinned Table Studio was not generated"):
            ci_checks.cmd_pages_require_table_studio(None)
    keep(good)
    assert ci_checks.cmd_pages_require_table_studio(None) == 0
    with pytest.raises(SystemExit, match="Ironmate Slide Studio was not generated"):
        ci_checks.cmd_pages_require_built_studios(None)
    keep(good | {"made": ["slide-studio", card]})
    assert ci_checks.cmd_pages_require_built_studios(None) == 0
    keep(good | {"made": ["slide-studio"]})
    with pytest.raises(SystemExit, match="pinned Table Studio was not generated"):
        ci_checks.cmd_pages_require_built_studios(None)


def test_pages_chromium_shards_partition_the_same_selection():
    from unittest.mock import patch
    from scripts import ci_checks

    env = ci_checks.os.environ
    with patch.object(ci_checks, "_run") as run:
        def command(shard, browsers="chromium"):
            with patch.dict(env, {"STUDIO_BROWSERS": browsers, "STUDIO_CHROMIUM_SHARD": shard}):
                assert ci_checks.cmd_pages_clipboard(None) == 0
            return run.call_args.args[0]

        baseline = command("all")
        assert baseline[-2] == "-k"
        model, rest = command("model"), command("rest")
        assert model[:-1] == rest[:-1] == baseline[:-1]
        assert model[-1] == f"({baseline[-1]}) and (molecule or model_studio)"
        assert rest[-1] == f"({baseline[-1]}) and not (molecule or model_studio)"
        before = run.call_count
        for shard, browsers in (("bad", "chromium"), ("", "chromium"), ("model", "firefox"),
                                ("rest", "webkit"), ("model", "chromium,firefox")):
            with patch.dict(env, {"STUDIO_BROWSERS": browsers, "STUDIO_CHROMIUM_SHARD": shard}):
                with unittest.TestCase().assertRaises(ValueError):
                    ci_checks.cmd_pages_clipboard(None)
        assert run.call_count == before


def test_pages_clipboard_reuses_build_attempt_artifacts_and_checkout():
    build = fleet.workflow_job(ROOT, "build", "pages.yml")
    clipboard = fleet.workflow_job(ROOT, "clipboard", "pages.yml")
    assert "needs: build" in clipboard
    matrix = clipboard.split("    matrix:", 1)[1].split("    steps:", 1)[0]
    assert "include:" in matrix and "github.event_name == 'pull_request'" in matrix
    preview, production = [json.loads(value) for value in re.findall(r"fromJSON\('([^']+)'\)", matrix)]
    assert production == [{"browser": "chromium", "shard": "model"}, {"browser": "chromium", "shard": "rest"}]
    assert preview == production + [{"browser": "firefox", "shard": "all"}, {"browser": "webkit", "shard": "all"}]
    assert "STUDIO_CHROMIUM_SHARD: ${{ matrix.shard }}" in clipboard
    assert "studio-clipboard-evidence-${{ matrix.browser == 'chromium' && format('{0}-{1}', matrix.browser, matrix.shard) || matrix.browser }}" in clipboard
    assert "fail-fast: false" in clipboard
    deploy = fleet.workflow_job(ROOT, "deploy", "pages.yml")
    assert "needs: [build, clipboard]" in deploy and "needs.clipboard.result == 'success'" in deploy
    assert 'staged_checkout: ${{ steps.checkout.outputs.commit }}' in build
    assert 'ref: ${{ needs.build.outputs.staged_checkout }}' in clipboard
    # The verified heatmap source is required in the PR stage, not just deployment.
    provider = build.split("- name: Checkout verified DRAgoWing for the heatmap build", 1)[1].split("- name:", 1)[0]
    assert "repository: myon-bioinformatics/DRAgoWing" in provider and "path: .test-deps/flow/DRAgoWing" in provider
    assert "if:" not in provider
    assert build.index("Checkout verified DRAgoWing for the heatmap build") < build.index("--stage _site")
    assert build.index("--stage _site") < build.index("pages-require-built-studios") < build.index("Upload the staged site for the clipboard regression")
    gate = build.split("- name: Require the Slide and Table Studios in the Pages artifact", 1)[1].split("- name:", 1)[0]
    assert "run: python3 -S -m scripts.ci_checks pages-require-built-studios" in gate and "run: |" not in gate
    # Adding the PR checkout is a fixture change, not permission to record or deploy.
    for step in ("Record a moving sample of every repository's Pages (best effort)",
                 "Record what the cards record (best effort)"):
        record = build.split("- name: " + step, 1)[1].split("- name:", 1)[0]
        assert "if: github.event_name != 'pull_request'" in record
    assert "github.event_name != 'pull_request'" in fleet.workflow_job(ROOT, "deploy", "pages.yml")
    for key, stem in (("staged_artifact", "staged-site"), ("rich_modules_artifact", "rich-modules")):
        name = "${{ format('" + stem + "-{0}', github.run_attempt) }}"
        assert f"{key}: {name}" in build
        assert f"name: {name}" in build
        assert "name: ${{ needs.build.outputs." + key + " }}" in clipboard
    assert "github.run_attempt" not in clipboard
    dictionary = "_site/tools/vendor/speech/open_jtalk_dic_utf_8-1.11.tar.gz"
    staging = build.split("- name: Upload the staged site for the clipboard regression", 1)[1].split("- name:", 1)[0]
    assert "path: |" in staging and "_site/" in staging and f"!{dictionary}" in staging
    assert build.count(f"!{dictionary}") == 1
    assert "pages-verify-narration-dictionary --scope full" in build
    assert "pages-verify-narration-dictionary --scope clipboard" in clipboard
    deployment = build.split("- name: Upload artifact", 1)[1]
    assert "actions/upload-pages-artifact@" in deployment and dictionary not in deployment
    assert 'node-version: "26.15.1"' in clipboard
    chromium = clipboard.split("- name: Prepare Chromium for the staged-site checks", 1)[1].split("- name:", 1)[0]
    assert "if: matrix.browser == 'chromium'" in chromium
    assert f"uses: {fleet.PARENT}/.github/actions/setup-chromium@{PARENT_CHROMIUM_PIN}" in chromium
    assert "cli: uv run --locked --only-group browser python -m playwright" in chromium
    assert "profile: full" in chromium
    assert 'cache: "true"' in chromium
    other_engines = clipboard.split("- name: Prepare Firefox or WebKit", 1)[1].split("- name:", 1)[0]
    assert "if: matrix.browser != 'chromium'" in other_engines
    assert "pages-clipboard-install" in other_engines
    assert clipboard.index("Prepare Chromium for the staged-site checks") < clipboard.index("timeout-minutes: 16")
    assert clipboard.index("pages-clipboard-install") < clipboard.index("timeout-minutes: 16")
    assert "run: python3 -S -m scripts.ci_checks pages-clipboard" in clipboard


def test_pages_deploys_only_the_checked_sha_with_least_privilege(tmp_path, monkeypatch):
    # 📌 One SHA a run (github.sha, also after the catalog refresh), checked by clipboard before deploy; 🔒 only deploy writes Pages.
    workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    top = workflow.split("\njobs:", 1)[0]
    build, clipboard, deploy = (fleet.workflow_job(ROOT, job, "pages.yml") for job in ("build", "clipboard", "deploy"))
    assert "\npermissions:\n  contents: read\n\n" in top and "pages: write" not in top and "id-token: write" not in top
    assert "pages: write" not in build + clipboard and "id-token" not in build + clipboard
    assert "pages: write" in deploy and "id-token: write" in deploy
    assert "ref: ${{ github.sha }}" in build and "'main'" not in build
    assert "github.event.workflow_run.head_sha != github.sha" in build   # 🗂 an unchanged catalog commits nothing: no rebuild
    group = top.split("concurrency:\n  group: ", 1)[1].split("\n", 1)[0]  # ...and such a run never replaces a pending deploy
    assert "github.event.workflow_run.conclusion != 'success' || github.event.workflow_run.head_sha == github.sha" in group
    assert "format('pages-noop-{0}', github.run_id)" in group and group.endswith("|| 'pages' }}")
    assert "workflow_run" not in clipboard.split("steps:", 1)[0]
    assert "needs.clipboard.result == 'success' }}" in deploy and "workflow_run" not in deploy
    assert "persist-credentials: false" in build.split("- name: Setup Pages", 1)[0]
    assert "persist-credentials: false" in clipboard.split("- uses:", 1)[0]

    from scripts import ci_checks
    (tmp_path / "_site/evidence/latest").mkdir(parents=True)
    summary = tmp_path / "summary.md"
    monkeypatch.setattr(ci_checks, "ROOT", tmp_path)
    for key, value in {"PUBLISHED_SHA": "b" * 40, "GITHUB_RUN_ID": "7", "GITHUB_RUN_ATTEMPT": "2", "TRIGGER_EVENT": "workflow_run",
                       "TRIGGER_SHA": "a" * 40, "TRIGGER_RUN": "https://github.com/o/r/actions/runs/1",
                       "GITHUB_STEP_SUMMARY": str(summary)}.items():
        monkeypatch.setenv(key, value)
    assert ci_checks.cmd_pages_evidence_meta(None) == 0
    meta = json.loads((tmp_path / "_site/evidence/latest/meta.json").read_text(encoding="utf-8"))
    assert meta["sha"] == "b" * 40 and meta["build_run"] == "7/2"
    assert meta["trigger"] == {"event": "workflow_run", "sha": "a" * 40, "run": "https://github.com/o/r/actions/runs/1"}
    assert "b" * 40 in summary.read_text(encoding="utf-8") and "a" * 40 in summary.read_text(encoding="utf-8")


def test_pages_manual_refresh_is_main_only_and_reuses_deploy_gate():
    workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    top = workflow.split("\njobs:", 1)[0]
    build, clipboard, deploy = (fleet.workflow_job(ROOT, job, "pages.yml") for job in ("build", "clipboard", "deploy"))
    assert "  workflow_dispatch:\n" in top
    assert "github.event_name == 'workflow_dispatch' && github.ref != 'refs/heads/main' && format('pages-noop-{0}', github.run_id)" in top
    assert "(github.event_name != 'workflow_dispatch' || github.ref == 'refs/heads/main')" in build
    assert "ref: ${{ github.sha }}" in build
    assert "ref: ${{ needs.build.outputs.staged_checkout }}" in clipboard
    assert "github.ref == 'refs/heads/main' && needs.build.result == 'success' && needs.clipboard.result == 'success'" in deploy
    assert "artifact_name: ${{ needs.build.outputs.pages_artifact }}" in deploy


def test_pages_narration_dictionary_scopes(tmp_path):
    from unittest.mock import patch
    from scripts import ci_checks

    source = tmp_path / "vendor/speech/open_jtalk_dic_utf_8-1.11.tar.gz"
    speech = tmp_path / "_site/tools/vendor/speech"
    staged = speech / source.name
    source.parent.mkdir(parents=True)
    speech.mkdir(parents=True)
    source.write_bytes(b"original")
    staged.write_bytes(b"original")
    for path in (speech / "openjtalk-wasm.wasm", speech / "mei_normal.htsvoice", tmp_path / "_site/tools/index.html"):
        path.write_bytes(b"fixture")

    def run(scope):
        return ci_checks.main(["pages-verify-narration-dictionary", "--scope", scope])

    with patch.object(ci_checks, "ROOT", tmp_path):
        assert run("full") == 0
        with unittest.TestCase().assertRaises(SystemExit):
            run("clipboard")
        staged.write_bytes(b"modified")
        with unittest.TestCase().assertRaises(SystemExit):
            run("full")
        staged.unlink()
        with unittest.TestCase().assertRaises(SystemExit):
            run("full")
        assert run("clipboard") == 0
        (speech / "mei_normal.htsvoice").unlink()
        with unittest.TestCase().assertRaises(SystemExit):
            run("clipboard")


def test_screenshot_lanes_share_capture_policy(tmp_path):
    from unittest.mock import MagicMock, patch, call

    checks = runpy.run_module("scripts.ci_checks")
    stagehand = checks["_cmd_capture_stagehand_screenshots"]
    pages = checks["cmd_pages_screenshots"]
    assert pages.__globals__ is stagehand.__globals__
    run, wait, btk = MagicMock(), MagicMock(), MagicMock()
    origin = "http://127.0.0.1:8000"
    server = btk.serve_static.return_value
    server.__enter__.return_value = origin
    server.__exit__.return_value = False
    url = origin + "/index.html"
    def expected(desktop, mobile):
        return [
            call(["npx", "playwright", "screenshot", "--browser=chromium",
                  f"--viewport-size={viewport}", url, output], cwd=tmp_path)
            for viewport, output in (("1440,900", desktop), ("390,844", mobile))
        ]
    with patch.dict(stagehand.__globals__, {"ROOT": tmp_path, "_run": run, "_wait_for_site": wait}), \
         patch.dict("sys.modules", {"btk": btk}):
        assert stagehand(None) == 0
        btk.serve_static.assert_called_once_with(tmp_path / ".generated-site", port=8000)
        wait.assert_called_once_with(url)
        assert run.call_args_list == expected("github-io-desktop-1440x900.png", "github-io-mobile-390x844.png")
        server.__exit__.assert_called_once_with(None, None, None)
        run.reset_mock()
        wait.side_effect = RuntimeError("not ready")
        with unittest.TestCase().assertRaisesRegex(RuntimeError, "not ready"):
            stagehand(None)
        run.assert_not_called()
        assert server.__exit__.call_count == 2
        wait.side_effect = None
        run.reset_mock()
        assert pages(None) == 0
        assert run.call_args_list == expected("_site/evidence/latest/desktop.png", "_site/evidence/latest/mobile.png")
        assert (tmp_path / "_site/evidence/latest").is_dir()
    job = fleet.workflow_job(ROOT, "screenshots", "stagehand-v4-reference.yml")
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    btk_package, = [package for package in lock["package"] if package["name"] == "browsertestkit"]
    btk_sha = btk_package["source"]["git"].rsplit("#", 1)[1]
    assert len(btk_sha) == 40 and all(ch in "0123456789abcdef" for ch in btk_sha)
    groups = tomllib.loads((ROOT / "pyproject.toml").read_text())["dependency-groups"]
    assert {"include-group": "preview"} in groups["samples"]
    project, = [pkg for pkg in lock["package"] if pkg["name"] == "myon-bioinformatics-github-io-tests"]
    deps = project["dev-dependencies"]
    pages = {item["name"] for item in deps["pages"]}
    assert not pages.intersection({"playwright", "pillow", "browsertestkit"})
    assert {item["name"] for item in deps["preview"]} == pages | {"browsertestkit"}
    assert "npx playwright install" in job
    assert "uv run --locked --only-group preview python scripts/project_pages.py --stage .generated-site" in job
    assert "uv run --locked --only-group preview python -m scripts.ci_checks capture-stagehand-screenshots" in job
    assert "repository: myon-bioinformatics/BrowserTestKit" not in job
    assert ".test-deps/btk-server" not in job


class SharedCLIProviderTests(unittest.TestCase):
    def test_ci_reuses_the_locked_provider_and_rejects_foreign_source(self):
        import sys
        from unittest.mock import patch, Mock
        from scripts import ci_checks

        self.assertIs(ci_checks._cli_args, cli_args)
        self.assertIs(cli_args.load_vendored("portfolio_cli_args", ROOT / "vendor/dragowing/vendor/cli_args/cli_args.py"), cli_args)
        with patch.dict(sys.modules, {"portfolio_foreign_probe": Mock(__file__=__file__)}):
            with self.assertRaises(ImportError):
                cli_args.load_vendored("portfolio_foreign_probe", ROOT / "vendor/dragowing/vendor/cli_args/cli_args.py")

    def test_checked_runner_refuses_nonzero_and_preserves_unchecked_exit(self):
        import subprocess
        import sys
        from scripts import ci_checks

        command = [sys.executable, "-S", "-c", "import sys; print('receipt'); sys.exit(7)"]
        result = ci_checks._run(command, capture=True, check=False)
        self.assertEqual((result.returncode, result.stdout.strip()), (7, "receipt"))
        with self.assertRaises(subprocess.CalledProcessError) as caught:
            ci_checks._run(command, capture=True)
        self.assertEqual(caught.exception.returncode, 7)
        self.assertEqual(caught.exception.output.strip(), "receipt")

    def test_canonical_module_entry(self):
        import sys
        result = cli_args.run_command(
            cli_args.Command([sys.executable, "-S", "-m", "scripts.ci_checks", "--help"]),
            cwd=ROOT, check=True,
        )
        self.assertIn("verify-pswb-assets", result.stdout)

