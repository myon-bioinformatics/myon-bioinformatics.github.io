"""🧰 Tooling: the module loader, callable entrypoints, the generated PySaiyanWeBoo assets and the repos API builder (fleet contracts: test_fleet.py)."""

import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import unittest
from contextlib import nullcontext
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE_READ = __import__('runpy').run_path(str(ROOT / 'tools/rich_markdown.py'))['read']   # 📄 a page of docs/site.md


from scripts.cli_support import cli_args, load_module as support_load_module


run_cli = cli_args.run_cli


# ═══ 📦 module loader ═════════════════════════════════════════════════════════════════════════════════════

# One bootstrap: the site builder is loaded by path; every other repository file goes through its load_module().
assets = cli_args.load_vendored('portfolio_build_assets', ROOT / 'scripts/project_pages.py')
load_module = assets.load_module


@pytest.mark.parametrize('kind', ['tools', 'shared_tool'])
def test_recording_reuses_test_checkouts_when_upstream_advances(tmp_path, monkeypatch, kind):
    """The recorded bytes and receipt keep the revision the consumer can verify, even if main moves."""
    root, remote = tmp_path / 'consumer', tmp_path / 'remotes'
    repositories = {'studio': 'example/studio'}

    def git(path, *args):
        return subprocess.run(['git', '-C', str(path), *args], check=True, capture_output=True, text=True).stdout.strip()

    for repository in repositories.values():
        source = remote / repository
        source.mkdir(parents=True)
        git(source, 'init', '-q', '-b', 'main')
        git(source, 'config', 'user.name', 'Recording test')
        git(source, 'config', 'user.email', 'recording@example.invalid')
        (source / 'input.txt').write_text('reviewed input')
        git(source, 'add', 'input.txt')
        git(source, 'commit', '-qm', 'Reviewed input')

    captured = []

    def capture(checkouts, commits):
        captured.append((dict(commits), {key: (path / 'input.txt').read_text() for key, path in checkouts.items()}))
        assert all((path / '.git').exists() for path in checkouts.values())

    repository = repositories['studio']
    monkeypatch.setattr(assets, 'tool_builds', lambda: {(repository, ('build',)): 'studio'})

    def collect(output, checkouts, commits):
        capture(checkouts, commits)
        return dict(made=['studio'], failed={})

    monkeypatch.setattr(assets, 'collect_tools', collect)
    record = assets.record_tools

    first_remote = str(remote) + '/'
    if kind == 'shared_tool':
        repository = repositories['studio']
        assets._recording_checkout(root / assets.CHECKOUTS / 'flow' / 'studio', repository, first_remote)
        first_remote = str(tmp_path / 'offline') + '/'
    record(tmp_path / 'first', first_remote, root=root)
    for repository in repositories.values():
        source = remote / repository
        (source / 'input.txt').write_text('new upstream input')
        git(source, 'commit', '-qam', 'Advance upstream main')
        assert git(source, 'rev-parse', 'HEAD') not in captured[0][0].values()
    # No remote is available on the second recording. Existing checkouts are the tested input.
    record(tmp_path / 'second', str(tmp_path / 'offline') + '/', root=root)
    assert len(captured) == 2 and captured[0] == captured[1]
    assert set(captured[1][1].values()) == {'reviewed input'}
    for repository in repositories.values():
        checkout = root / assets.CHECKOUTS / ('flow' if kind != 'tools' else '') / repository.split('/')[1]
        assert checkout.is_dir() and git(checkout, 'rev-parse', 'HEAD') in captured[0][0].values()
    if kind == 'shared_tool':
        assert assets.stage_tools(tmp_path / 'staged', root=root)['made'] == ['studio']
        assert len(captured) == 3 and captured[2] == captured[0]


def test_load_module_relative_path():
    png = load_module('test_png', 'vendor/png.py')
    assert hasattr(png, 'paeth')


def test_load_module_absolute_path():
    abs_path = ROOT / 'tools/vendor/lab/html_snapshot.py'
    html_snapshot = load_module('test_html_snapshot_abs', abs_path)
    assert hasattr(html_snapshot, 'Parser')


def test_page_centrality_keeps_link_ownership_through_nested_and_deferred_markup(monkeypatch):
    from types import SimpleNamespace

    tools = {'alpha', 'beta', 'gamma'}
    monkeypatch.setattr(assets, '_front_module', lambda: SimpleNamespace(
        portal_tools=lambda: [{'id': name} for name in tools]))
    load = assets.load_module
    monkeypatch.setattr(assets, 'load_module', lambda name, path: SimpleNamespace(SPACES={})
                        if name == 'world_shell' else load(name, path))

    front = '<a href="#tools">same front page</a><a href="/tools/">Tools</a>'
    shell = (
        '<section id="alpha" data-ui-view><template><div id="nested"><input>'
        '<a id="link" href="#beta">beta</a><img src="x"/><a href="#gamma">gamma</a>'
        '<a href="https://elsewhere.example/tools/#beta">external</a>'
        '<a href="javascript:/tools/#beta">not navigation</a></div></template></section>'
        '<section id="beta" data-ui-view><a href="#alpha">back</a></section>'
        '<a href="#gamma">shell link</a>'
    )
    assert list(assets._navigation_links(shell)) == [
        ('alpha', '#beta'), ('alpha', '#gamma'),
        ('alpha', 'https://elsewhere.example/tools/#beta'),
        ('alpha', 'javascript:/tools/#beta'), ('beta', '#alpha'), (None, '#gamma'),
    ]
    scores = assets.measure_page_centrality(front, shell)
    assert {name: row['degree'] for name, row in scores.items()} == {
        'front': 1, 'tools': 2, 'alpha': 3, 'beta': 2, 'gamma': 2,
    }
    assert assets._link_subpage('#tools', 'https://myon-bioinformatics.github.io/', tools, set()) == 'front'
    assert assets._link_subpage('javascript:/tools/#beta', 'https://myon-bioinformatics.github.io/tools/', tools, set()) is None
    assert assets._link_subpage('//elsewhere.example/tools/#beta', 'https://myon-bioinformatics.github.io/tools/', tools, set()) is None


def test_page_centrality_counts_example_sections_under_the_examples_panel(monkeypatch):
    from types import SimpleNamespace

    tools = {'unit-studio', 'examples'}
    monkeypatch.setattr(assets, '_front_module', lambda: SimpleNamespace(
        portal_tools=lambda: [{'id': name} for name in tools]))
    load = assets.load_module
    monkeypatch.setattr(assets, 'load_module', lambda name, path: SimpleNamespace(SPACES={})
                        if name == 'world_shell' else load(name, path))
    shell = (
        '<section id="unit-studio" data-ui-view><template>'
        '<a href="#examples-unit-studio">samples</a>'
        '<a href="#examples-unit-studio?edit=sample">same edge</a>'
        '<a href="#examples-typo">unknown section</a>'
        '<a href="https://elsewhere.example/tools/#examples-unit-studio">external</a>'
        '</template></section><section id="examples" data-ui-view>'
        '<a href="#examples-unit-studio">within examples</a>'
        '<a href="#unit-studio">back to the tool</a></section>'
    )
    scores = assets.measure_page_centrality('', shell)
    assert {name: row['degree'] for name, row in scores.items()} == {
        'front': 0, 'tools': 0, 'unit-studio': 2, 'examples': 2,
    }
    base = 'https://myon-bioinformatics.github.io/tools/'
    for href in ('#examples-typo', '#examples-examples', '#examples-',
                 'https://elsewhere.example/tools/#examples-unit-studio'):
        assert assets._link_subpage(href, base, tools, set()) is None
    assert assets._link_subpage('#examples-unit-studio', base, {'unit-studio'}, set()) is None


def test_page_centrality_restores_nested_deferred_examples(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(assets, '_front_module', lambda: SimpleNamespace(
        portal_tools=lambda: [{'id': 'examples'}]))
    load = assets.load_module
    monkeypatch.setattr(assets, 'load_module', lambda name, path: SimpleNamespace(SPACES={})
                        if name == 'world_shell' else load(name, path))
    shell = '<section id="examples" data-ui-view><template data-src="views/examples.html"></template></section>'
    files = {'tools/views/examples.html': b'<template data-src="./views/examples-2.html"></template>' * 2,
             'tools/views/examples-2.html': b'<a href="/">front</a>'}
    restored = assets.published_tools_html(shell, files)
    assert list(assets._navigation_links(restored)) == [('examples', '/'), ('examples', '/')]
    scores = assets.measure_page_centrality('', restored)
    assert {name: row['degree'] for name, row in scores.items()} == {'front': 1, 'tools': 0, 'examples': 1}
    with pytest.raises(KeyError, match='examples-2.html'):
        assets.published_tools_html(shell, {'tools/views/examples.html': files['tools/views/examples.html']})
    with pytest.raises(ValueError, match='cyclic deferred view'):
        assets.published_tools_html(shell, {**files, 'tools/views/examples-2.html':
                                            b'<template data-src="views/examples.html"></template>'})


def test_load_module_not_found():
    with pytest.raises(FileNotFoundError) as exc_info:
        load_module('nonexistent', 'tools/vendor/nonexistent.py')
    assert 'Vendor module file not found' in str(exc_info.value)


def test_load_module_is_the_shared_cli_support_helper():
    assert load_module is support_load_module   # 📦 #622: one sibling loader (project_pages/world/publish_composition delegate)


def test_makimono_room_source_is_the_one_room_module_reading():
    from importlib.resources import files
    from scripts.cli_support import makimono_room_source, rich_markdown as rich
    source = makimono_room_source()
    assert source == {'makimono_pyodide.py': files('pswlib').joinpath('makimono_pyodide.py').read_text(encoding='utf-8')}
    assert source['makimono_pyodide.py'] == Path(rich.room_paths()['makimono_pyodide.py']).read_text(encoding='utf-8')


PARSERS = [
    'scripts/project_pages.py',
    'scripts/chat.py',
    'scripts/repos_catalog.py',
]


def load(path):
    # Deliberately fresh module for the import-side-effect and callable-main checks.
    return support_load_module('entrypoint_under_test', path)


@pytest.mark.parametrize('path', PARSERS)
def test_import_then_named_main_uses_explicit_arguments(path, monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['host', '--invalid-host-argument'])
    module = load(path)
    assert not capsys.readouterr().out
    with pytest.raises(SystemExit) as result:
        getattr(module, 'main')(['--help'])
    assert result.value.code == 0
    assert 'usage:' in capsys.readouterr().out


def test_tooling_metadata_import_is_quiet_and_main_is_callable(monkeypatch, capsys):
    module = load('scripts/ci_checks.py')
    assert not capsys.readouterr().out
    monkeypatch.setattr(module, 'collect_stagehand_tooling_meta', lambda: {'sha': 'verified'})
    getattr(module, 'main')(['stagehand-meta-json'])
    assert '"sha": "verified"' in capsys.readouterr().out


@pytest.mark.parametrize("returncode, stdout, stderr", [
    (1, "private diagnostic", "private diagnostic"),
    (0, "", "private diagnostic"),
])
def test_tooling_metadata_omits_command_diagnostics(monkeypatch, tmp_path, returncode, stdout, stderr):
    import gh_identity
    module = load("scripts/ci_checks.py")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(gh_identity.shutil, "which", lambda name: name)
    monkeypatch.setattr(gh_identity.subprocess, "run", lambda *args, **kwargs:
                        subprocess.CompletedProcess(args, returncode, stdout, stderr))
    result = module.collect_stagehand_tooling_meta()
    assert all(result[key] is None for key in ("sha", "node", "npm", "npx", "git", "gh"))
    assert "private diagnostic" not in json.dumps(result)


@pytest.mark.parametrize(("configured", "expected"), [((), 10.0), ((0.03,), 0.03)])
def test_tooling_metadata_uses_one_timeout(monkeypatch, configured, expected):
    import gh_identity
    module = load("scripts/ci_checks.py")

    def versions(commands, *, include_python, stdout_only, timeout):
        assert timeout == expected
        return {"python": "3.15.2"}

    def unavailable(*, timeout):
        assert timeout == expected
        raise gh_identity.GitInspectionError("private diagnostic")

    monkeypatch.setattr(gh_identity, "tool_versions", versions)
    monkeypatch.setattr(gh_identity, "checkout_sha", unavailable)
    result = module.collect_stagehand_tooling_meta(*configured)
    assert result["sha"] is None and result["python"] == "3.15.2"
    assert "private diagnostic" not in json.dumps(result)


def test_tooling_metadata_reports_detached_head(tmp_path, monkeypatch):
    module = load("scripts/ci_checks.py")
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "", "--allow-empty", "--allow-empty-message"], check=True)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["git", "checkout", "-q", "--detach", sha], check=True)
    result = module.collect_stagehand_tooling_meta()
    assert result["sha"] == sha
    assert set(result) == {"sha", "generated_at_utc", "python", "python_stagehand", "pytest",
                           "node", "npm", "npx", "git", "gh"}


def test_tooling_metadata_writer_keeps_child_process_and_exact_receipt(monkeypatch, tmp_path):
    from types import SimpleNamespace
    module = load("scripts/ci_checks.py")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    receipt = '{"sha":"verified"}\n'
    def execute(argv, *, cwd, capture):
        assert argv == [sys.executable, "-m", "scripts.ci_checks", "stagehand-meta-json"]
        assert cwd == tmp_path and capture is True
        return SimpleNamespace(stdout=receipt)
    monkeypatch.setattr(module, "_run", execute)
    assert module.main(["write-stagehand-meta"]) == 0
    path = tmp_path / "stagehand-v4-tooling-meta.json"
    assert path.read_bytes() == receipt.encode()
    def refused(*args, **kwargs):
        raise RuntimeError("child failed")
    monkeypatch.setattr(module, "_run", refused)
    with pytest.raises(RuntimeError, match="child failed"):
        module.main(["write-stagehand-meta"])
    assert path.read_bytes() == receipt.encode()
    assert not (ROOT / "scripts/stagehand_tooling_meta.py").exists()


def test_tooling_metadata_source_and_license():
    from importlib.metadata import distribution
    import tomllib

    dist = distribution("gh-identity-dev")
    source = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["uv"]["sources"]["gh-identity-dev"]
    installed = json.loads(dist.read_text("direct_url.json"))
    assert installed["url"] == source["git"]
    assert source["branch"] == "main"
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    locked, = [p for p in lock["package"] if p["name"] == "gh-identity-dev"]
    assert locked["source"]["git"].endswith("#" + installed["vcs_info"]["commit_id"])
    license_file, = [f for f in dist.files if f.parts[-2:] == ("licenses", "LICENSE")]
    assert hashlib.sha256(license_file.locate().read_bytes()).hexdigest() == (
        "15f66204c4a6a1ce0c94f0ed4319ff9400f872e85fd32c95f21695c2f231af59")


def test_stagehand_v4_python_surface():
    # The Stagehand v4 reference lane (stagehand-v4-reference.yml) selects this test; the Node side is `npm run stagehand:surface`.
    # Python may expose sync and/or async entry points; this differs intentionally from Node.
    stagehand = pytest.importorskip("stagehand")
    assert hasattr(stagehand, "Stagehand") or hasattr(stagehand, "AsyncStagehand")


# ═══ 🐉 generated PySaiyanWeBoo assets ════════════════════════════════════════════════════════════════════


def test_installed_generator_is_the_locked_commit():
    assert assets.installed_commit() == assets.pinned_commit()


def test_generated_files_match_the_receipt_and_are_not_committed(tmp_path, monkeypatch):
    payload = assets.generate()
    receipt = json.loads(payload[assets.ASSET_RECEIPT])
    assert receipt['schema'] == 'pswb-generated/3'
    assert receipt['commit'] == assets.pinned_commit()
    assert set(receipt['outputs']) == assets.SHARED_ASSET_PATHS
    assert not (ROOT / 'pswb-assets.lock.json').exists()
    ignored = [line for line in (ROOT / '.gitignore').read_text().splitlines() if line.startswith('tools/')]
    assert set(receipt['outputs']) == {name for name in payload if name.startswith(assets.ASSET_BASE) and name != assets.ASSET_RECEIPT}
    for name, data in payload.items():
        assert not (ROOT / name).exists() or name.startswith(tuple(ignored)), name
        if name in receipt['outputs']:
            assert hashlib.sha256(data).hexdigest() == receipt['outputs'][name]
    # Observe the actual locked build, including both HTML entrances. The
    # footer's canonical page_doors parser must see the same front document
    # once, not a second render or a process-global navigation cache.
    load, extract = assets.load_module, assets.front_doors
    rendered, scanned = [], []

    def observe_load(name, path):
        module = load(name, path)
        if name == 'front_page' and path == 'scripts/front_page.py':
            render = module.document

            def observe_render(*args, **kwargs):
                document = render(*args, **kwargs)
                rendered.append(document)
                return document

            module.document = observe_render
        return module

    def observe_doors(document=None, **kwargs):
        scanned.append(document)
        return extract(document, **kwargs)

    # A fresh build deliberately clears the previous front-module cache.
    # Observe the actual newly loaded module instead of a stale cached instance.
    monkeypatch.setattr(assets, 'load_module', observe_load)
    monkeypatch.setattr(assets, 'front_doors', observe_doors)
    assets.build(tmp_path)
    assert len(rendered) == 1
    assert scanned == rendered
    for name, data in payload.items():
        if '#' in name:                                                  # 🧰 a #panel of the one screen, not a page of its own
            assert not (tmp_path / name).exists()
        else:
            assert (tmp_path / name).read_bytes() == data
    assert (tmp_path / assets.SHELL_PAGE).is_file()
    published = json.loads((tmp_path / assets.ASSET_RECEIPT).read_text())
    assert published == receipt
    assert all(hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() == digest
               for name, digest in published['outputs'].items())


def test_stage_reuses_verified_output_without_a_second_generation(tmp_path, monkeypatch):
    root, output = tmp_path / 'source', tmp_path / 'staged'
    payload = {'tools/#demo': b'<p>rendered once</p>'}
    calls = []

    def generate(source):
        calls.append(('validate-and-generate', source))
        return payload

    def write_site(target, source, verified):
        assert verified is payload
        calls.append(('assemble', target, source))

    # This fixture models the staging calls, not a real authored source snapshot.
    monkeypatch.setattr(assets, '_site_build_input', lambda root: nullcontext())
    monkeypatch.setattr(assets, 'generate', generate)
    monkeypatch.setattr(assets, 'copy_source', lambda target, source: calls.append(('copy', target, source)))
    monkeypatch.setattr(assets, 'stage_tools', lambda target, source: calls.append(('stage-tools', target, source)))
    monkeypatch.setattr(assets, '_write_site', write_site)
    assets.stage(output, root)
    assert calls == [('validate-and-generate', root), ('copy', output, root), ('stage-tools', output, root),
                     ('assemble', output, root)]
    receipt, = (root / 'test-results' / 'work').glob('*work-receipt.json')
    assert json.loads(receipt.read_text())['complete'] is False   # this fake build observed nothing


def test_stage_does_not_copy_or_build_when_verification_fails(tmp_path, monkeypatch):
    root, output = tmp_path / 'source', tmp_path / 'staged'

    def reject(_source):
        raise ValueError('asset hash mismatch')

    # This fixture models the staging calls, not a real authored source snapshot.
    monkeypatch.setattr(assets, '_site_build_input', lambda root: nullcontext())
    monkeypatch.setattr(assets, 'generate', reject)
    for name in ('copy_source', 'stage_tools', '_write_site'):
        monkeypatch.setattr(assets, name, lambda *args: pytest.fail('writes started before verification'))
    with pytest.raises(ValueError, match='asset hash mismatch'):
        assets.stage(output, root)
    assert not output.exists()
    receipt, = (root / 'test-results' / 'work').glob('*work-receipt.json')
    assert json.loads(receipt.read_text())['complete'] is False


def test_stage_work_receipt_is_aggregate_once_per_actual_stage_and_not_published(tmp_path, monkeypatch):
    from errlib.vital_monitor import validate_work_receipt
    rich = assets._rich()
    root = tmp_path / 'source'
    root.mkdir()
    manuscript = "# トップ\n\n```toon\nunknown: synthetic-private-marker\n```\n"
    monkeypatch.setattr(rich, '_site_written', lambda: (manuscript, []))
    monkeypatch.setattr(rich, 'read', lambda path: manuscript)
    monkeypatch.setattr(rich, 'render_fragment', lambda *args, **kwargs: '<p>generated</p>')
    builds = []

    def generate(source):
        builds.append(source)
        assert rich.site_pages([]) == rich.site_pages([])
        return {'tools/#demo': b'<p>generated</p>'}

    # This fixture models the staging calls, not a real authored source snapshot.
    monkeypatch.setattr(assets, '_site_build_input', lambda root: nullcontext())
    monkeypatch.setattr(assets, 'generate', generate)
    monkeypatch.setattr(assets, 'copy_source', lambda *args: None)
    monkeypatch.setattr(assets, 'stage_tools', lambda *args: None)
    monkeypatch.setattr(assets, '_write_site', lambda destination, source, generated: destination.mkdir(parents=True))
    monkeypatch.setenv('GITHUB_RUN_ID', 'synthetic-work-activity')
    monkeypatch.setenv('GITHUB_RUN_ATTEMPT', '1')
    monkeypatch.setenv('GITHUB_JOB', 'test')
    monkeypatch.setattr(assets.tempfile, 'gettempdir', lambda: str(tmp_path))
    for target in (tmp_path / 'first', tmp_path / 'second'):
        assets.stage_once(target, root)
        assert not (target / 'test-results').exists()
    assert builds == [root]  # the second test only copied the already-staged site
    receipt_path, = (root / 'test-results' / 'work').glob('*work-receipt.json')
    data = receipt_path.read_bytes()
    receipt = json.loads(data)
    validate_work_receipt(receipt)
    assert b'synthetic-private-marker' not in data and receipt['source_commit_sha'] is None
    row, = receipt['operations']
    assert row['operation'] == 'site_pages.render_fragment'
    assert (row['calls'], row['unique_inputs'], row['repeat_calls']) == (2, 1, 1)
    # A derived level's evidence survives its temporary source cleanup, exactly as measured.
    dest = tmp_path / 'original'
    assets._preserve_level_work(root, dest, 'everything')
    retained, = (dest / 'test-results' / 'work').glob('everything-*work-receipt.json')
    assert retained.read_bytes() == data


def test_stage_work_source_identity_is_actual_clean_checkout_only(tmp_path, monkeypatch):
    import gh_identity
    from errlib.vital_monitor import WorkObservation, validate_work_receipt
    root = tmp_path / 'source'
    root.mkdir()
    assert assets._stage_source_commit(root) is None
    (root / '.git').touch()
    actual = {'sha': 'a' * 40, 'dirty': False, 'source': 'git'}

    def observe(*, cwd, env):
        assert cwd == str(root) and env == {}  # never trust ambient GITHUB_SHA for local checkout
        return actual

    monkeypatch.setattr(gh_identity, 'local_identity', observe)
    assert assets._stage_source_commit(root) == 'a' * 40
    work = WorkObservation(source_commit_sha=assets._stage_source_commit(root))
    work.record('public.operation', b'public example', 1)
    actual['dirty'] = True
    assets._save_stage_work(root, work)
    observed, = (root / 'test-results' / 'work').glob('*work-receipt.json')
    doc = json.loads(observed.read_text())
    validate_work_receipt(doc)
    assert doc['source_commit_sha'] is None and work.receipt()['source_commit_sha'] == 'a' * 40


@pytest.mark.parametrize('tamper', ['missing', 'path', 'empty', 'commit', 'installed', 'collision'])
def test_tampering_fails_before_writing(tmp_path, tamper, monkeypatch):
    root = tmp_path / 'source'
    root.mkdir()
    pin = Path(shutil.copy2(ROOT / 'uv.lock', root))
    import pysaiyanweboo as ui
    rendered = assets.render(ui)
    if tamper == 'missing':
        rendered.pop(assets.ASSET_BASE + 'js/ui.js')
    elif tamper == 'path':
        rendered['../escape.js'] = rendered.pop(assets.ASSET_BASE + 'js/ui.js')
    elif tamper == 'empty':
        rendered[assets.ASSET_BASE + 'js/ui.js'] = b''
    elif tamper == 'commit':
        pin.write_text(pin.read_text().replace(assets.pinned_commit(), '0' * 40))
    elif tamper == 'installed':
        monkeypatch.setattr(assets, 'installed_commit', lambda: '1' * 40)
    else:
        monkeypatch.setattr(assets, 'render_pages', lambda *_: {assets.ASSET_RECEIPT: b'bad'})
    monkeypatch.setattr(assets, 'render', lambda _: rendered)
    output = tmp_path / 'built'
    with pytest.raises(ValueError):
        assets.build(output, root)
    assert not output.exists()


@pytest.mark.parametrize('tamper', ['bytes', 'missing', 'extra'])
def test_repeat_generation_checks_actual_bytes(tmp_path, tamper):
    from scripts.ci_checks import _dirs_equal
    import os
    left, right = tmp_path / 'first', tmp_path / 'second'
    left.mkdir()
    right.mkdir()
    for folder in (left, right):
        target = folder / 'asset.js'
        target.write_bytes(b'first')
        os.utime(target, (1, 1))
    assert _dirs_equal(left, right)
    target = right / 'asset.js'
    if tamper == 'bytes':
        target.write_bytes(b'other')
        os.utime(target, (1, 1))  # equal size and mtime must not hide a changed byte
    elif tamper == 'missing':
        target.unlink()
    else:
        (right / 'extra.js').write_bytes(b'extra')
    assert not _dirs_equal(left, right)


def test_refresh_git_push_uses_only_ephemeral_scoped_credentials(monkeypatch, tmp_path):
    import base64
    from types import SimpleNamespace
    from scripts import ci_checks

    token = "synthetic-test-token"
    repo = "myon-bioinformatics/myon-bioinformatics.github.io"
    monkeypatch.setenv("GITHUB_TOKEN", token)
    monkeypatch.setenv("GITHUB_REPOSITORY", repo)
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.abbrev")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "8")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    monkeypatch.setenv("GITHUB_SHA", "a" * 40)
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        if argv[1] == "status":
            return SimpleNamespace(stdout=" M api/repos.json", returncode=0)
        if argv[1] == "rev-parse":
            sha = "b" if any(call[0][1] == "push" for call in calls) else "a"
            return SimpleNamespace(stdout=sha * 40, returncode=0)
        return SimpleNamespace(stdout="", returncode=1 if argv[1] == "diff" else 0)

    monkeypatch.setattr(ci_checks, "_run", fake_run)
    assert ci_checks._cmd_commit_repos_api(None) == 0
    argv, kwargs = next((argv, kwargs) for argv, kwargs in calls if argv[1] == "push")
    url = f"https://github.com/{repo}.git"
    encoded = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    assert argv == ["git", "push", url, "HEAD:main"]
    assert all(token not in str(argv) and encoded not in str(argv) for argv, _ in calls)
    env = kwargs["env"]
    assert env["GIT_CONFIG_COUNT"] == "2" and env["GIT_CONFIG_KEY_0"] == "core.abbrev"
    assert env["GIT_CONFIG_VALUE_0"] == "8" and "GITHUB_TOKEN" not in env
    # Read-only Git config query with a synthetic credential, never a real push.
    if shutil.which("git"):
        matched = subprocess.run(
            ["git", "config", "--get-urlmatch", "http.extraheader", url],
            env=env, cwd=tmp_path, capture_output=True, text=True, check=True,
        )
        assert matched.stdout.strip() == "Authorization: Basic " + encoded
        other = subprocess.run(
            ["git", "config", "--get-urlmatch", "http.extraheader", "https://github.com/example/other.git"],
            env=env, cwd=tmp_path, capture_output=True, text=True, check=False,
        )
        assert encoded not in other.stdout
    assert "api_changed=true" in (tmp_path / "output").read_text()


def test_chat_model_cache_fetch_checks_pinned_fixture_before_write(monkeypatch, tmp_path):
    import io
    from types import SimpleNamespace
    from scripts import ci_checks

    data = b"synthetic fixture bytes"
    monkeypatch.setattr(ci_checks, "STORIES_BYTES", len(data))
    monkeypatch.setattr(ci_checks, "STORIES_SHA256", hashlib.sha256(data).hexdigest())
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    dest = tmp_path / "fixture.gguf"
    dest.write_bytes(b"unchanged")

    def response(bytes_):
        def open_(url, timeout):
            assert url == ci_checks.STORIES and timeout == 60
            return io.BytesIO(bytes_)
        return open_

    for bad in (b"", b"X" * len(data), data + b"x"):
        monkeypatch.setattr(ci_checks.urllib.request, "urlopen", response(bad))
        with pytest.raises(ValueError, match="size or SHA-256 mismatch"):
            ci_checks.cmd_chat_model(SimpleNamespace(fetch=dest))
        assert dest.read_bytes() == b"unchanged"
    monkeypatch.setattr(ci_checks.urllib.request, "urlopen", response(data))
    assert ci_checks.cmd_chat_model(SimpleNamespace(fetch=dest)) == 0
    assert dest.read_bytes() == data
    assert f"url={ci_checks.STORIES}" in (tmp_path / "output").read_text()


@pytest.mark.parametrize("startup", ["success", "error", "exited"])
def test_pages_server_closes_parent_log_and_cleans_failed_start(monkeypatch, tmp_path, startup):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from scripts import ci_checks

    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    process = Mock()
    process.poll.return_value = 1 if startup == "exited" else None
    captured = []

    def spawn(_argv, **kwargs):
        captured.append(kwargs["stdout"])
        assert not captured[0].closed
        return process

    def wait(url):
        assert url == "http://127.0.0.1:8000/index.html"
        assert captured[0].closed
        if startup == "error":
            raise OSError("synthetic start failure")

    monkeypatch.setattr(ci_checks.subprocess, "Popen", spawn)
    monkeypatch.setattr(ci_checks, "_wait_for_site", wait)
    args = SimpleNamespace(port=8000, site=tmp_path)
    if startup == "success":
        assert ci_checks.cmd_pages_serve(args) == 0
        process.terminate.assert_not_called()
    else:
        with pytest.raises((OSError, RuntimeError)):
            ci_checks.cmd_pages_serve(args)
        if startup == "error":
            process.terminate.assert_called_once()
            process.wait.assert_called_once_with(timeout=5)
        else:
            process.terminate.assert_not_called()


def test_repeat_generation_rejects_unreadable_common_files(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from scripts import ci_checks

    monkeypatch.setattr(ci_checks.filecmp, "dircmp", lambda *_: SimpleNamespace(
        left_only=[], right_only=[], common_funny=[], funny_files=["unreadable"], common_files=[], common_dirs=[]))
    assert not ci_checks._dirs_equal(tmp_path, tmp_path)


def test_missing_or_non_git_install_is_rejected():
    with pytest.raises(ValueError, match='not installed'):
        assets.installed_commit('no-such-distribution-for-this-test')


def test_source_output_is_rejected():
    with pytest.raises(ValueError, match='source snapshot'):
        assets.build(ROOT)


def test_generator_follows_main_through_uv_lock():
    import tomllib
    source = tomllib.loads((ROOT / 'pyproject.toml').read_text())['tool']['uv']['sources'][assets.DISTRIBUTION]
    assert source == {'git': 'https://github.com/myon-bioinformatics/PySaiyanWeBoo', 'branch': 'main'}
    assert re.fullmatch('[0-9a-f]{40}', assets.pinned_commit())   # 🔁 uv.lock resolves main to one commit


def test_malformed_pin_is_rejected(tmp_path):
    (tmp_path / 'uv.lock').write_text('[[package]]\nname = "pysaiyanweboo"\nsource = { git = "https://github.com/myon-bioinformatics/PySaiyanWeBoo?branch=main#abc123" }\n')
    with pytest.raises(ValueError, match='full PySaiyanWeBoo commit in uv.lock'):
        assets.pinned_commit(tmp_path)


def test_explicit_main_ignores_process_arguments(tmp_path, monkeypatch):
    import sys
    monkeypatch.setattr(sys, 'argv', ['host', '--unrelated-host-option'])
    assets.main(['--output', str(tmp_path)])
    assert (tmp_path / assets.ASSET_BASE / 'generated.lock.json').is_file()


@pytest.mark.parametrize('flags', [[], ['--unknown'], ['--refresh-lock']])
def test_invalid_main_arguments_do_not_write(flags, monkeypatch):
    monkeypatch.setattr(assets, 'build', lambda *a: pytest.fail('unexpected build'))
    monkeypatch.setattr(assets, 'refresh_content', lambda *a: pytest.fail('unexpected refresh'))
    with pytest.raises(SystemExit) as error:
        assets.main(flags)
    assert error.value.code == 2


def test_dragon_art_save_is_a_header_row():
    """🐉 Under the 🧰 header the London dragon's 原画 JSON is a 💾 row (PySaiyanWeBoo's data-chrome-io), not a link of its own."""
    import pysaiyanweboo as ui
    page = assets.world_page(ui)
    assert '<a download="london-dragon.json" href="./worlds/london-dragon.json" data-chrome-io="🐉 原画 JSON">' in page


def test_unit_studio_places_aois_calculator_and_its_record_without_restating_units(tmp_path):
    """📐 tools/#unit-studio: the page's words and examples are the manuscript's, the unit list is Aoi's record row for row,
    and the shipped bundle answers through MAKIMONO's room call exactly as the page asks (unitcalc.answer)."""
    from pswlib import chrome as psw_chrome
    import pysaiyanweboo as ui
    studio = assets.load_module('unit_studio', 'scripts/unit_studio.py')
    made = studio.unit_panel(ui)
    assert set(made) == {'tools/#unit-studio', 'tools/python/room.json', 'tools/python/toon.json', studio.SOURCES, studio.EXACT_SOURCES}
    assert studio.EXACT_SOURCES == 'tools/unit-studio/python.json'
    page, record = made['tools/#unit-studio'], studio.units_in_use()
    assert page.count('<h1>') == 1 and '<h1>📐 単位付き算出工房</h1>' in page
    assert [row['unit'] for row in record['units'][:6]] == ['m', 'kg', 's', 'A', 'K', 'mol']       # SI base units lead Aoi's record
    assert page.count('<tr><td>') == len(record['units']) and f"（{len(record['units'])}）" in page
    assert 'data-unit-studio-fill="1 mmHg"' in page and 'data-unit-studio-fill="1 u"' not in page   # a unit unitcalc cannot read is not offered
    assert '<option value="3 kW * 2 h -&gt; kWh"' in page.partition('id="unit-studio-case"')[2].partition('</select>')[0]   # 📚 the examples are its samples
    # 🖍️ a unit looks the same as in a sentence: the list marks every unit and dimension, the page carries Markdown's colors for the mark
    #    and the answer marks unitcalc's own unit and dimension (never a list of units written here)
    import markdown as md
    assert '<span class="md-unit">mmHg</span></button>' in page and '<td><span class="md-unit">u</span></td>' in page
    assert page.count('<td translate="no"><span class="md-unit">') == sum(bool(row['dim']) for row in record['units'])
    assert md.span_stylesheet() in page or re.search(r'\.md-unit\s*\{\s*--md-tone', page)
    assert 'const dim = got.dimensionless ? "" : got.dim;' in page and '...marked(line, [got.unit, dim])' in page
    # 🔁 the prefix pull-downs and 💡 the rewrites are unitcalc's own (parts, try); the page asks for another unit and never scales a number
    assert 'steps: steps(), unit}' in page and 'got.parts.map(prefix)' in page and '(got.try ?? []).map(' in page
    # ⌨️ the keys are the manuscript's, and each one is something unitcalc reads where it belongs
    from scripts.cli_support import rich_markdown as rich
    data = rich.app_data(rich.read('docs/site.md#unit-studio'), 'unit-studio')
    keys = [k for row in data['pad'] for k in str(row).split()] + [k for row in data['drawers'] for k in str(row['keys']).split()]
    assert [html.unescape(k) for k in re.findall(r'data-unit-studio-key="([^"]*)"', page)] == keys
    unitcalc = rich._equation_unitcalc()
    for row in data['drawers']:
        for name in str(row['keys']).split():
            probe = {'接頭語': f'1 {name}m', '関数': f'{name}0.5)'}.get(row['label'], f'1 {name}' if row['label'] != '定数' else name)
            assert unitcalc.answer(probe)['ok'], probe
    # 🐺 Wolfram|Alpha: MAKIMONO's registered addresses only; the visitor's input is copied, never put in an address, and no key is here
    wolfram = rich._module('makimono_wolfram', ROOT / 'vendor/wolfram.py')
    home = re.search(r'<a [^>]*id="unit-studio-wolfram"[^>]*>', page)[0]
    assert f'href="{wolfram.SITE}"' in home and 'rel="noopener noreferrer"' in home and 'copyText(last?.expr === text ? last.ask : text)' in page
    links = re.findall(r'href="(https://www\.wolframalpha\.com/input[^"]*)"', page)
    assert links == [html.escape(wolfram.read('link', {'query': row['question']})['url'], quote=True) for row in data['wolfram']] and links
    assert 'api.wolframalpha.com' not in page and 'appid' not in page.lower()
    assert '["./python/room.json", "./python/unit.json"]' in page and 'cdn.jsdelivr.net/npm/pyodide' in page   # 📦 the shared room module first
    # ⚙️ 画面デザイン through the shared design presets (the same ⚙️ row as every tool, #808), and a loading line that says what it waits for (#810)
    rows = psw_chrome.chrome_rows_of(page)['settings']
    assert [(row['label'], row['key'], [o['value'] for o in row['options']]) for row in rows[:1]] == [
        ('入力モード', 'unit-studio-design', ['standard', 'reading'])]
    # 🔘 🪜 途中式 is on or off, so it is a switch under the shared header's 🔘 button (off to start), not a control of the page
    assert rows[1:] == [{'label': '🪜 途中式', 'key': 'steps', 'on': False}] and __import__('scripts.cli_support', fromlist=['rich_markdown']).rich_markdown.emoji_sign_name(rows[1]['label'], 'switch') == 'switch.steps' and 'unit-studio-steps' not in page and 'type="checkbox"' not in page
    assert 'document.documentElement.dataset.uiOn || "").split(" ").includes("steps")' in page and 'event.detail?.key === "steps"' in page
    assert 'data-ui-design-scope="unit-studio" data-ui-design="standard"' in page and 'bindDesignPresets' in page
    assert 'id="unit-studio-run" title="計算">▶ 計算</button>' in page
    assert 'id="unit-studio-shown" for="unit-studio-expr" data-placeholder="例: 5 mg / 1 mL → ▶ 計算"' in page
    assert '#unit-studio-shown:empty::before{content:attr(data-placeholder)' in page
    assert re.findall(r'data-ui-design-region="(\w+)"', page) == ['answer', 'keys', 'formulas', 'units']
    booting = json.loads(re.search(r'<script type="application/json" id="unit-studio-config">(.*?)</script>', page)[1])['words']['booting']
    assert booting.startswith('⏳ 🐍 ') and 'Pyodide' in booting and len(booting) > len('⏳ 🐍 ') + 8
    sources = json.loads(made['tools/python/room.json']) | json.loads(made[studio.SOURCES])
    assert set(sources) == {'makimono_pyodide.py', 'unitcalc.py'} and set(json.loads(made[studio.SOURCES])) == {'unitcalc.py'}
    assert sources['unitcalc.py'] == (ROOT / 'vendor/unitcalc.py').read_text(encoding='utf-8')
    config = json.loads(re.search(r'<script type="application/json" id="unit-studio-config">(.*?)</script>', page)[1])
    assert config['sources'] == ['./python/room.json', './python/unit.json']
    assert config['exact_sources'] == ['./python/toon.json', './python/room.json', './unit-studio/python.json']
    assert json.loads(made[studio.EXACT_SOURCES]) == {
        'pythdragoras.py': (ROOT / 'vendor/pythdragoras.py').read_text(encoding='utf-8'),
        'unit_studio.py': (ROOT / 'scripts/unit_studio.py').read_text(encoding='utf-8')}
    assert json.loads(made['tools/python/toon.json']) == rich.toon_sources()
    for name, text in sources.items():
        (tmp_path / name).write_text(text, encoding='utf-8')
    code = """import json, sys
sys.path.insert(0, sys.argv[1])
from makimono_pyodide import invoke_json
ask = lambda text, **kw: json.loads(invoke_json('unitcalc', 'answer', json.dumps({'args': [text], 'kwargs': kw})))
exact, cut, wrong, name = ask('3 kW * 2 h -> kWh'), ask('10 J / 3 s -> W', steps=True), ask('6 kWh -> W'), ask('specific_heat_capacity_joules_per_kilogram_per_kelvin')
assert exact['ok'] and exact['exact'] and exact['shown'] == '6' and exact['dim'] == 'kg·m²·s⁻²'
assert cut['ok'] and cut['delta'] != '0' and len(cut['lines']) > 3
assert wrong['ok'] is False and wrong['lines'][0].startswith('❌')
assert not ask('heat_capacity_j_per_kg_k')['ok']
assert name['unit'] == 'J/(kg*K)' and name['dim'] == 'm²·s⁻²·K⁻¹'
# what was missing: ✖️ and a negative power, a current, and a prefix that changes the preview only
for text in ('22.4 L/mol', '22.4 L×mol^-1', '22.4 L✖️mol^-1', '22.4 L mol⁻¹'):
    assert ask(text)['si'] == {'mid': '14/625', 'rad': '0', 'unit': 'm³·mol⁻¹', 'text': '= 0.0224'}, text
assert ask('5 A')['ok'] and ask('I = 2 A; R = 3 ohm; I*R -> V')['shown'] == '6' and ask('5 I')['try'] == ['5 A']
seen = [ask('5 mg/mL', unit=u) for u in ('mg/mL', 'kg/mL', 'g/mL', 'µg/mL', 'mg/mL')]
assert len({json.dumps(got['si']) for got in seen}) == 1 and [seen[0]['shown'], seen[2]['shown'], seen[-1]['shown']] == ['5', '0.005', '5']
"""
    done = subprocess.run([sys.executable, '-I', '-c', code, str(tmp_path)], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-600:]


def test_molecule_way_in_and_out_are_header_rows():
    """⚛️ Under the 🧰 header the viewer's file input is a 📂 row and its PNG a 💾 row (PySaiyanWeBoo's data-chrome-io)."""
    from pswlib import chrome as psw_chrome
    import pysaiyanweboo as ui
    page = ''.join(assets.molecule_panel(ui).values())
    assert 'id="molecule-file" data-chrome-io="⚛️ 分子構造" hidden accept="' in page
    assert '<button type="button" class="ui-button" id="molecule-open">📂 開く</button>' in page
    assert '$("open")?.addEventListener("click", () => $("file")?.click());' in page
    # 🔰 #848: the empty viewer points at the 📂 開く beside the ID box, not only at the menu's 📂
    assert '📂 開く でファイルを選んでください' in page and 'メニューの 📂 でファイルを開いて' not in page
    assert 'id="molecule-png" data-chrome-io="📷 PNG">📷 PNG' in page
    assert ('id="molecule-fetch">⬇️ <abbr title="Research Collaboratory for Structural Bioinformatics">'
            'RCSB</abbr></button>') in page                         # 🔎 a fetch by ID stays in the bar: it is not a file
    # 📚 the IDs to try are the pull-down at the page's top that 📝 📄 🪄 share, not a datalist on the ID box
    assert page.index('<h1>') < page.index('<p class="library-picker"><label for="molecule-case">📚 ライブラリから選択</label>') < page.index('id="molecule-id"')
    assert '<datalist' not in page and '<option value="1CRN" selected title="46残基の小さなタンパク質で、まず形を見る">🧬 1CRN</option>' in page
    assert 'id="molecule-id" value="1CRN"' in page   # 🔰 the default waits in the box; ⬇️ fetches it, nothing downloads before
    assert page.count('data-ui-design-scope="molecule"') >= 1
    assert page.count('id="molecule-design-choice"') == 1
    assert page.count('data-ui-design-region="viewer" data-ui-design-live') == 1
    assert page.count('data-ui-design-region="summary" data-ui-design-live') == 1
    assert 'bindDesignPresets(root,spec,{chromeKey:key,view:spec.scope})' in page
    assert 'data-ui-design-iconic="📏 計測" data-ui-design-words="計測"' in page
    assert psw_chrome.chrome_rows_of(page)['settings'][0]['key'] == 'molecule-design'


def test_molecule_spin_never_queues_a_frame_before_the_last_is_drawn():
    """🔄 The shipped spin against a GPU double: no new frame while the last one's fence is open (they piled up and 📷 waited for them
    all), none while the view is hidden, 40° a second however fast the frames come, and none after the button stops it."""
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    start = assets.MOLECULE_SCRIPT.index("let turning = 0;")
    script = assets.MOLECULE_SCRIPT[start:assets.MOLECULE_SCRIPT.index("// Hand tracking changes", start)]
    done = subprocess.run(["node", "--input-type=module", "-e", r"""
import assert from "node:assert/strict";
let press, spinning = false, frame = null, seen = true, busy = false, turned = [], open = 0, airStops = 0;
const stopAir = () => { airStops++; };
const requestAnimationFrame = fn => { frame = fn; return 7; };
const cancelAnimationFrame = id => { assert.equal(id, 7); frame = null; };
const gl = {TIMEOUT_EXPIRED: 1, SYNC_GPU_COMMANDS_COMPLETE: 2, clientWaitSync: () => busy ? 1 : 0, flush() {},
            fenceSync() { open++; return {}; }, deleteSync() { open--; }};
const viewer = {getRenderer: () => ({getContext: () => gl}), rotate(angle, axis) { assert.equal(axis, "y"); turned.push(Math.round(angle)); }};
const view = {checkVisibility: () => seen}, $ = () => ({addEventListener: (_, fn) => { press = fn; }, setAttribute() {}});
""" + script + r"""
const at = ms => frame(ms);
press(); at(0); at(100);
assert.equal(airStops, 1);
assert.deepEqual(turned, [0, 4]);                                     // 40 degrees a second
busy = true; at(200); at(300); at(400);
assert.deepEqual(turned, [0, 4]); assert.equal(open, 1);              // the last frame is still being drawn
busy = false; at(600);
assert.deepEqual(turned, [0, 4, 20]);                                 // and the angle catches up
seen = false; at(700); at(800); seen = true; at(900);
assert.deepEqual(turned, [0, 4, 20, 4]); assert.equal(open, 1);
gl.fenceSync = undefined; at(1000); at(1100);                         // WebGL 1 has no fence
assert.equal(turned.length, 6); assert.equal(open, 0);
press(); assert.equal(frame, null); assert.equal(spinning, false); assert.equal(airStops, 1);
"""], capture_output=True, text=True, timeout=10)
    assert done.returncode == 0, done.stderr


def test_molecule_measure_runs_the_shipped_bundle_as_the_page_does(tmp_path):
    """The shipped bundle runs the canonical provider calls with no consumer adapter."""
    sources = assets.molecule_python_sources()
    assert set(sources) == {'makimono_pyodide.py', 'dragowing.py', 'dragolib/static_svg.py',
                            'ssislib/__init__.py', 'ssislib/result_summary.py', 'ssislib/centroid.py', 'ssislib/structure_tools.py'}
    for name, text in sources.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding='utf-8')
    pdb = ('HETATM    1  C1  LIG A   1       0.125   1.250   2.500  1.00  0.00           C  \n'
           'HETATM    2  O1  LIG B   1       1.375   1.250   2.500  1.00  0.00           O  \n')
    code = """import json, sys
sys.path.insert(0, sys.argv[1])
from makimono_pyodide import invoke_json
labels = json.loads(sys.argv[4])
from ssislib.structure_tools import CONTACT_LABELS
assert len(labels) == len(CONTACT_LABELS)
assert {key for key, _, _ in labels} == set(CONTACT_LABELS)
analysis = json.loads(invoke_json('ssislib.structure_tools', 'structure_analysis', json.dumps({
    'args': [sys.argv[2]], 'kwargs': {'format': sys.argv[3], 'distance_bin': 0.1,
                                     'labels': [key for key, _, color in labels if color],
                                     'top': 300, 'include_connections': True}})))
composition, report, connections = analysis['composition'], analysis['geometry'], analysis['connections']
figures = json.loads(invoke_json('dragowing', 'contact_report_svgs', json.dumps({
    'args': [{key: report[key] for key in ('schema', 'contact_count', 'distance_histogram', 'contact_types')}, labels]})))
bins = [json.loads(invoke_json('ssislib.structure_tools', 'geometry', json.dumps({
    'args': [sys.argv[2]], 'kwargs': {'format': sys.argv[3], 'distance_bin': 0.1, 'bin_index': int(index), 'top': 300}})))
    for index in sys.argv[5:]]
print(json.dumps({'report': report, 'figures': figures, 'bins': bins, 'composition': composition, 'connections': connections}))
"""
    run = lambda text, fmt, *bins: subprocess.run(
        [sys.executable, '-S', '-c', code, str(tmp_path), text, fmt, json.dumps(assets.molecule_data()["labels"]), *map(str, bins)],
        capture_output=True, text=True, timeout=120)
    done = run(pdb, 'pdb')
    assert done.returncode == 0, done.stderr
    doc = json.loads(done.stdout)
    assert doc['composition']['element_counts'] == {'C': 1, 'O': 1}
    assert doc['composition']['atom_count'] == 2
    assert doc['composition']['source_sha256'] == doc['report']['source_sha256'] == doc['connections']['source_sha256'] == hashlib.sha256(pdb.encode()).hexdigest()
    assert doc['connections']['records'] == []
    deposited = pdb + 'SSBOND  1 CYS A    1    CYS B    2\nCONECT    1    2\n'
    marked = run(deposited, 'pdb')
    assert marked.returncode == 0, marked.stderr
    checked = json.loads(marked.stdout)
    assert checked['report']['contact_count'] == doc['report']['contact_count']
    assert checked['composition']['element_counts'] == doc['composition']['element_counts']
    assert checked['connections']['source_sha256'] == hashlib.sha256(deposited.encode()).hexdigest()
    assert checked['connections']['record_counts'] == {'CONECT': 1, 'SSBOND': 1}
    assert [record['raw'] for record in checked['connections']['records']] == [
        'SSBOND  1 CYS A    1    CYS B    2', 'CONECT    1    2']
    assert doc['report']['contact_count'] == 1 and doc['report']['interfaces'] == [{'chains': ['A', 'B'], 'contacts': 1}]
    distance, kinds = doc['figures']
    assert distance.startswith('<svg') and 'currentColor' in distance
    assert [name in kinds for name in ('📏 すべて', '🧪 HETATM', '🤝 鎖間', '🔗 水素結合')] == [True, True, True, False]
    assert doc['report']['contacts'] == [] and doc['report']['listed_contacts'] == 0                     # no 🔗 ⚡ 🟡 🧲 candidate here
    salt = run('ATOM      1  NZ  LYS A   1       0.000   0.000   0.000  1.00  0.00           N  \n'
               'ATOM      2  OD1 ASP B   2       3.000   0.000   0.000  1.00  0.00           O  \n', 'pdb', 30, 5)
    assert salt.returncode == 0, salt.stderr
    doc = json.loads(salt.stdout)
    report = doc['report']
    assert report['listed_contacts'] == 1
    contact, = report['contacts']
    assert 'salt-bridge-candidate' in contact['labels'] and contact['distance_angstrom'] == 3.0
    assert [[report['atom_references'][str(i)][axis] for axis in 'xyz'] for i in contact['atoms']] == [[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]]
    assert '#db6d28' in doc['figures'][1] and 'tickvals' not in doc['figures'][0]
    hit, empty = doc['bins']
    assert hit['source_sha256'] == empty['source_sha256'] == report['source_sha256'] == doc['composition']['source_sha256']
    assert len(hit['contacts']) <= 300
    assert hit['listed_bin'] == [3.0, 3.1] and hit['listed_contacts'] == len(hit['contacts']) == 1
    assert [[atom[axis] for axis in 'xyz'] for atom in hit['atom_references'].values()] == [[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]]
    assert empty['listed_bin'] == [0.5, 0.6] and empty['listed_contacts'] == 0 and empty['atom_references'] == {}
    assert 'data-point="30"' in doc['figures'][0]
    # Preserve the main branch's intersection of distance and contact kind.
    mixed = ('ATOM      1  NZ  LYS A   1       0.000   0.000   0.000  1.00  0.00           N  \n'
             'ATOM      2  OD1 ASP B   2       3.000   0.000   0.000  1.00  0.00           O  \n'
             'ATOM      3  CB  ALA A   3       0.000   3.050   0.000  1.00  0.00           C  \n')
    filters = """import json,sys
sys.path.insert(0,sys.argv[1])
from makimono_pyodide import invoke_json
for kwargs in ({'bin_index':30},{'bin_index':30,'labels':['salt-bridge-candidate']},{'labels':['salt-bridge-candidate']},{'bin_index':5}):
    kwargs.update(format='pdb',distance_bin=0.1,top=300)
    print(invoke_json('ssislib.structure_tools','geometry',json.dumps({'args':[sys.argv[2]],'kwargs':kwargs})))
"""
    result = subprocess.run([sys.executable, '-S', '-c', filters, str(tmp_path), mixed], capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    both, intersection, label, empty = map(json.loads, result.stdout.splitlines())
    assert [item['listed_contacts'] for item in (both,intersection,label,empty)] == [2,1,1,0]
    assert [len(item['atom_references']) for item in (both,intersection,label,empty)] == [3,2,2,0]

    # A graph pick must query the source: the initial 300 candidates omit a later bin.
    pairs = []
    for index in range(302):
        x, distance = index * 10.0, 3.05 if index == 301 else 2.0
        for serial, name, residue, chain, element, position in (
                (2 * index + 1, 'NZ', 'LYS', 'A', 'N', x),
                (2 * index + 2, 'OD1', 'ASP', 'B', 'O', x + distance)):
            pairs.append(f'ATOM  {serial:5d} {name:>4} {residue} {chain}{index + 1:4d}    '
                         f'{position:8.3f}{1.25:8.3f}{2.5:8.3f}  1.00  0.00          {element:>2}  \n')
    bounded = ('MODEL        1\n' + ''.join(pairs) + 'ENDMDL\nMODEL        2\n'
               'HETATM  605 ZN    ZN C   1       0.000   1.250   2.500  1.00  0.00          ZN  \nENDMDL\n')
    done = run(bounded, 'pdb', 20, 30)
    assert done.returncode == 0, done.stderr
    doc = json.loads(done.stdout)
    initial, crowded, later = doc['report'], *doc['bins']
    assert doc['composition']['element_counts'] == {'N': 302, 'O': 302, 'ZN': 1}
    assert doc['composition']['atom_count'] == 605
    assert doc['composition']['source_sha256'] == hashlib.sha256(bounded.encode()).hexdigest()
    assert [(item['listed_contacts'], len(item['contacts']), item['omitted_contacts'])
            for item in (initial, crowded, later)] == [(302, 300, 2), (301, 300, 1), (1, 1, 0)]
    for report in (initial, crowded, later):
        assert report['source_sha256'] == doc['composition']['source_sha256']
        assert report['atom_count'] == 605 and report['contact_count'] == 302
        assert sum(report['distance_histogram']['counts']) == 302
    assert later['contacts'][0]['atoms'] not in [contact['atoms'] for contact in initial['contacts']]
    assert later['listed_bin'] == [3.0, 3.1]
    assert [[atom[axis] for axis in 'xyz'] for atom in later['atom_references'].values()] == [
        [3010.0, 1.25, 2.5], [3013.05, 1.25, 2.5]]
    assert {atom['model'] for atom in later['atom_references'].values()} == {'1'}

    # Synthetic independent pairs: the canonical SSIS labels and DRAgoWing colors
    # must all be present; no chemistry is inferred by the consumer.
    rna = ("HETATM    1   MG  MG A   1       0.000   0.000   0.000  1.00  0.00          MG  \n"
           "ATOM      2  OP1   G A   2       2.200   0.000   0.000  1.00  0.00           O  \n"
           "ATOM      3   N6   A A   3      10.000   0.000   0.000  1.00  0.00           N  \n"
           "ATOM      4   O4   U A   4      12.900   0.000   0.000  1.00  0.00           O  \n"
           "ATOM      5   N1   G A   5      20.000   0.000   0.000  1.00  0.00           N  \n"
           "ATOM      6   O2   U A   6      22.900   0.000   0.000  1.00  0.00           O  \n"
           "END\n")
    done = run(rna, 'pdb', 22, 29)
    assert done.returncode == 0, done.stderr
    doc = json.loads(done.stdout)
    report = doc['report']
    assert report['contact_count'] == report['listed_contacts'] == len(report['contacts']) == 3
    assert report['source_sha256'] == doc['connections']['source_sha256'] == hashlib.sha256(rna.encode()).hexdigest()
    assert doc['connections']['records'] == []
    for key, label, color in assets.molecule_data()["labels"]:
        if key in ("phosphate-contact-candidate", "ionic-contact-candidate", "metal-coordination-candidate", "rna-wc-edge-candidate", "rna-wobble-edge-candidate"):
            assert report['contact_types'][key] == 1
            assert label in doc['figures'][1] and color in doc['figures'][1]
    assert [hit['listed_contacts'] for hit in doc['bins']] == [1, 2]
    assert [len(hit['atom_references']) for hit in doc['bins']] == [2, 4]

    for text, fmt, message in ((pdb, 'xyz', 'format must be cif or pdb'), (pdb.replace('C  \n', '   \n', 1), 'pdb', 'explicit element')):
        failed = run(text, fmt)
        assert failed.returncode != 0 and message in failed.stderr


def test_refresh_and_cli_output_are_reproducible(tmp_path):
    root = tmp_path / 'source'
    for relative in (
        'pyproject.toml', 'uv.lock', 'vendor.lock.json', 'services.json',
        'api/repos.json', 'api/honesty.json', 'api/procedures.json',
        'scripts/project_pages.py', 'scripts/front_page.py', 'scripts/map_tool.py', 'scripts/search_tool.py', 'scripts/cli_support.py',   # 📦 the sibling-module loader (#622)
        'tools/rich_markdown.py', 'docs/better-than-word-presets.toon', 'docs/front-profile-projects.toon', 'docs/site.md', 'docs/intro.ja.md',
        'assets/spell-dictionary.zlib',                                                    # 🔳 the words 📜 spells are deflated with
        *(path for path, _ in load_module('fixture_rich_markdown_presets', 'tools/rich_markdown.py').preset_entries() if '#' not in path),
        *(path for path, _ in load_module('fixture_rich_markdown_simulations', 'tools/rich_markdown.py').simulation_entries()),
        'scripts/london-dragon.toon', 'scripts/chat.py', 'scripts/discovery.py', 'scripts/honesty.py', 'scripts/publish_composition.py', 'scripts/song_toon.py',
        'tools/vendor/lab/mcp_inprocess.py', 'tools/vendor/lab/html_snapshot.py', 'tools/vendor/lab/LICENSE',                    # the chat's required stdlib provider
        'vendor/xprobe.py', 'vendor/xprobe-LICENSE',                                      # the chat's canonical search provider
        'vendor/fleet_check.py',                                                          # 🔍 the parent's check_imports: which errlib modules the chat's room needs
        'scripts/listen_lab.py', 'vendor/ssislib/__init__.py', 'vendor/ssislib/wave.py', 'vendor/ssislib/result_summary.py', 'vendor/ssislib/signal.py',   # 🎧 the listen card's maker and what it loads
        'scripts/motion_lab.py', 'scripts/handwriting_text.py', 'scripts/model_studio.py', 'scripts/board_studio.py', 'scripts/model_workspace.py', 'scripts/hair_mesh.py', 'scripts/pocket_lab.py', 'scripts/sort_wave_lab.py',                                                               # 🎬 the video & GIF workshop panel
        'vendor/ssislib/math_primitives.py', 'vendor/ssislib/vacuum_validation.py',
        'vendor/ssislib/central_force_effective_potential_reference.py',  # the auxiliary effective-potential plot
        'vendor/ssislib/spherical_dome_membrane_reference.py',  # 🧮 the workshop's exact divided differences and continuous ring force
        'vendor/speech/openjtalk-wasm-wrapper.source', 'vendor/speech/openjtalk-wasm.wasm', 'vendor/speech/open_jtalk_dic_utf_8-1.11.tar.gz',
        'vendor/speech/mei_normal.htsvoice', 'vendor/speech/LICENSE.openjtalkjs', 'vendor/speech/LICENSE.hts_engine',
        'vendor/speech/LICENSE.mei_normal.htsvoice', 'vendor/speech/COPYING.open_jtalk_dic', 'vendor/speech/NOTICE',                         # 🗣️ narration audio the workshop publishes
        *(row['destination'] for row in json.loads((ROOT / 'vendor.lock.json').read_text())['files']
          if row['destination'].startswith('vendor/dragowing/')),  # same locked drawing layout as the editor room
        *(row['destination'] for row in json.loads((ROOT / 'vendor.lock.json').read_text())['files']
          if row['destination'].startswith('vendor/talkcompress/')),  # the same fixed voice-room sources in this isolated build
        'vendor/quiz-ui.toon',  # FFSS's generated quiz UI payload
        'vendor/ontolib/knowledgegraph.py',                                                     # 🕸️ ONTO checks an onto fence
        'vendor/onto.py', 'vendor/ontolib/graph_algorithms.py',                                # 📈 ONTO scores each subpage from the published links
        'vendor/taxolib/emoji_moods.py', 'vendor/taxolib/emoji-moods.toon',                            # 💭 TaxOntOy's emoji vocabulary (a face's mood)
        'vendor/taxolib/emoji_signs.py', 'vendor/taxolib/emoji-signs.toon', 'vendor/taxolib/fluentui-system-icons-LICENSE',   # 🪧 TaxOntOy's emoji signs (the switches' emoji and words)
        'vendor/emoji_names.toon',                                                              # 🔤 QueRyu's emoji names (the knowledge graph)
        'vendor/queryulib/task_queue.py',                                                        # QueRyu's canonical synthetic task-order replay
        'vendor/pyramid_sort_wave_ffss.py',                                                     # 🔺 FFSS's sort traces (sort_wave_lab.py)
        'scripts/stick_studio.py', 'vendor/stick_layout.py', 'vendor/stick-experience.md', 'vendor/ssislib/sound_intensity_reference.py',
        'scripts/math_replay.py', 'vendor/math-replay.md', 'scripts/pixel_toy.py', 'vendor/stick-scene-replay.md',                     # verified replay and virtual toy makers
        'scripts/rotation_lab.py', 'vendor/rotor-replay.md', 'vendor/cyclotomic-replay.md', 'vendor/estimate-transition-scrolls.md',                                  # 🌀 verified Aoi rotor observations
        'vendor/tetris-board-trace.json',                                                      # 🧱 FFSS's board frames (sort_wave_lab.py)
        'scripts/procedure_guide.py', 'docs/procedures.md', 'vendor/pythdragoras_conditions.py', 'vendor/pythdragoras_observable_choice.py',   # 🧭 the procedures guide and PythDRagoras's decisions
        'scripts/unit_studio.py', 'vendor/unitcalc.py', 'vendor/units-in-use.toon', 'vendor/wolfram.py',   # 📐 Aoi's unit calculator, its record of the units in use, 🐺 MAKIMONO's way to Wolfram|Alpha
        'vendor/pythdragoras.py', 'vendor/pythdragoras_joint_kinematics_3d.py',  # exact arithmetic and explicit rig, identical pinned providers
        'vendor/ssislib/centroid.py', 'vendor/ssislib/structure_tools.py',                        # 📏 the molecule viewer's Python (python.json)
        'vendor/browser_entry.py',                                                             # ⚛️ the molecule viewer's entry (MAKIMONO)
        'vendor/queryu.py', 'vendor/ironlib/music_xml.py', 'vendor/ironlib/xml_structure.py',  # 🎵 the composer's row ordering and MusicXML (python.json)
        'vendor/ironlib/page_ooxml.py', 'vendor/ironlib/xlsx_ooxml.py', 'vendor/ironlib/xlsx_spec.py',   # 💾 Ironmate's page writer (tools/save/python.json)
        'scripts/application_assistance_ui.py', 'vendor/aoi_application_assistance.py', 'vendor/aoi_application_assistance.md',
        'vendor/aoi_pdf_text_coverage.py',  # PDF review receipt in the existing save room
        'vendor/aoi_mesh3d.py',  # 🧊 3D Studio inspection and GLB/STL export in the existing save room
        'vendor/ironlib/json_structure.py',                                                    # 📜 Ironmate's TOON reader/writer (🧊 🎬 originals)
        'vendor/ironlib/pptx_mapping.py', 'vendor/ironlib/slide_shell.json',                  # 📝 and its slide writer (tools/rich-markdown/python.json)
        *(source.relative_to(ROOT) for source in sorted((ROOT / 'scripts').glob('world*.py'))), 'scripts/osaka_guide.py',
        *(source.relative_to(ROOT) for source in sorted((ROOT / 'docs').glob('world-*.md'))),   # 📝 the worlds' manuscripts
        'docs/icons.md',                                                                       # 🛖 the world's own icon registry (scripts/world.py)
        *(source.relative_to(ROOT) for source in sorted((ROOT / 'docs').rglob('*.md'))),        # 🪞 every manuscript the honesty page counts TOON fences in (its 見本以外 column)
        'pipelines/pages-browser-modules.toml',                                                # 📜 which modules' OSS the side's 🚪 lists
    ):
        directory = (root / relative).parent
        directory.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, directory)
    # The isolated build must load the same pinned TOON package as the full checkout.
    shutil.copytree(ROOT / 'vendor/toon_format', root / 'vendor/toon_format',
                    ignore=shutil.ignore_patterns('__pycache__'))
    if (ROOT / '.test-deps/makimono').is_dir():        # 🎨🧮 the same build-time renderers for both builds, when this checkout has them
        (root / '.test-deps').mkdir()
        (root / '.test-deps/makimono').symlink_to(ROOT / '.test-deps/makimono', target_is_directory=True)
    output = tmp_path / 'cli-output'
    result = run_cli(root / 'scripts/project_pages.py',
                     '--refresh-content', '--output', str(output))
    assert result.returncode == 0, result.stderr
    chat_sources = json.loads((output / assets.CHAT_SOURCES).read_text(encoding='utf-8'))
    assert chat_sources['mcp_inprocess.py'] == (root / 'tools/vendor/lab/mcp_inprocess.py').read_text(encoding='utf-8')
    assert json.loads(result.stdout) == []
    for name, text in assets._front_module().public_json(root).items():
        assert not (root / name).exists()
        assert (output / name).read_bytes() == text.encode('utf-8')
    assert not (root / 'pswb-assets.lock.json').exists()
    assert json.loads((output / assets.ASSET_RECEIPT).read_text())['commit'] == assets.pinned_commit()
    assets.build(tmp_path / 'function-output', root)
    for name, data in assets.generate(root).items():
        assert not (root / name).exists()                         # refresh rewrites manuscript-derived content only
        if '#' in name:                                           # 🧰 published inside tools/index.html
            continue
        assert (output / name).read_bytes() == data
        assert (tmp_path / 'function-output' / name).read_bytes() == data
    assert (output / assets.SHELL_PAGE).read_bytes() == (tmp_path / 'function-output' / assets.SHELL_PAGE).read_bytes()
    # The old CLI without refresh uses the same validated generation path.
    result = run_cli(root / 'scripts/project_pages.py',
                     '--output', str(output))
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('failure', ['commit', 'manuscript'])
def test_failed_refresh_preserves_previous_snapshot(tmp_path, monkeypatch, failure):
    root = tmp_path / 'source'
    root.mkdir()
    for name in ('uv.lock', 'manifest.webmanifest'):
        shutil.copy2(ROOT / name, root)
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()}
    if failure == 'commit':
        monkeypatch.setattr(assets, 'installed_commit', lambda: '0' * 40)
    else:
        def broken_manuscript(_root):
            raise ValueError('manuscript failure')
        monkeypatch.setattr(assets._front_module(), 'public_json', broken_manuscript)
    with pytest.raises(ValueError):
        assets.refresh_content(root)
    assert {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()} == before


def test_content_refresh_never_renders_shared_assets(tmp_path, monkeypatch):
    shutil.copy2(ROOT / 'uv.lock', tmp_path)
    monkeypatch.setattr(assets._front_module(), 'public_json', lambda _: {'profile.json': '{}', 'projects.json': '[]'})
    monkeypatch.setattr(assets, 'render', lambda _: pytest.fail('unexpected shared asset generation'))
    assert assets.refresh_content(tmp_path) == ()
    assert {p.name for p in tmp_path.iterdir()} == {'uv.lock'}


def test_content_refresh_derives_manifest_description_from_profile(tmp_path, monkeypatch):
    shutil.copy2(ROOT / 'uv.lock', tmp_path)
    manifest = json.loads((ROOT / 'manifest.webmanifest').read_text(encoding='utf-8'))
    assert manifest['description'] == assets._front_module().manuscript(ROOT)['profile']['headline']
    path = tmp_path / 'manifest.webmanifest'
    path.write_text(json.dumps(manifest), encoding='utf-8')
    profile = {'headline': '新しいプロフィール — new headline'}
    monkeypatch.setattr(assets._front_module(), 'public_json',
                        lambda _: {'profile.json': json.dumps(profile), 'projects.json': '[]'})
    monkeypatch.setattr(assets, 'render', lambda _: pytest.fail('unexpected shared asset generation'))
    assert set(assets.refresh_content(tmp_path)) == {'manifest.webmanifest'}
    assert not (tmp_path / 'profile.json').exists() and not (tmp_path / 'projects.json').exists()
    out = json.loads(path.read_text(encoding='utf-8'))
    assert out == {**manifest, 'description': profile['headline']}
    assert '新しいプロフィール' in path.read_text(encoding='utf-8')
    before = path.read_bytes()
    assets.refresh_content(tmp_path)
    assert path.read_bytes() == before


def test_invalid_output_does_not_refresh(monkeypatch):
    monkeypatch.setattr(assets, 'refresh_content', lambda: pytest.fail('unexpected refresh'))
    with pytest.raises(ValueError, match='source snapshot'):
        assets.main(['--refresh-content', '--output', str(ROOT)])


# ═══ ⏱️ repos API timeout ════════════════════════════════════════════════════════════════════════════════
# fetch-guard: GitHub API reads in scripts/repos_catalog.py always pass a timeout.

api = cli_args.load_vendored("portfolio_repos_catalog", ROOT / "scripts/repos_catalog.py")


@pytest.mark.parametrize("fence", ["````", "~~~"])
def test_catalog_ignores_heading_inside_fenced_examples(fence):
    opposite = "~~~" if fence.startswith("`") else "```"
    text = f"{fence}python\n# internal heading\n{opposite}\n# still inside\n{fence}\n# Real title\n\nReal summary."
    assert api.extract_heading_and_summary(text) == ("Real title", "Real summary.")
    assert api.extract_heading_and_summary(f"{fence}\n# not a title\n{fence}") == (None, None)


def test_catalog_atomic_output_preserves_old_bytes_on_failure(tmp_path, monkeypatch):
    path = tmp_path / "api.json"
    path.write_bytes(b"old\n")
    with pytest.raises(TypeError):
        api._write(path, {"invalid": object()})
    assert path.read_bytes() == b"old\n" and list(tmp_path.iterdir()) == [path]
    with monkeypatch.context() as patch:
        def fail_replace(*_args):
            raise OSError("synthetic failure")
        patch.setattr(api.os, "replace", fail_replace)
        with pytest.raises(OSError, match="synthetic failure"):
            api._write(path, {"x": 1})
    assert path.read_bytes() == b"old\n" and list(tmp_path.iterdir()) == [path]
    api._write(path, {"x": 1})
    assert path.read_bytes() == b'{\n  "x": 1\n}\n'


def test_every_api_read_has_a_timeout(monkeypatch):
    seen = []

    def fake_request(method, path, *, transport, timeout):
        assert method == "GET" and transport == "urllib"
        seen.append(timeout)
        if path.endswith("/readme"):
            raise api.gh_identity.Error("not_found_or_inaccessible")
        return []

    monkeypatch.setattr(api.gh_identity, "request", fake_request)
    assert api.fetch_all_repos("o") == []
    assert api.fetch_readme("o", "r") == (None, None)
    assert seen == [api.TIMEOUT_SECONDS, api.TIMEOUT_SECONDS] and api.TIMEOUT_SECONDS > 0


def test_catalog_archived_projects_keep_metadata_but_not_pages(monkeypatch):
    owner = "myon-bioinformatics"
    repos = [
        {"name": "Active", "has_pages": True},
        {"name": "Legacy", "has_pages": True, "archived": True},
        {"name": "NoPages", "has_pages": False},
    ]
    monkeypatch.setattr(api, "fetch_all_repos", lambda _: repos)
    monkeypatch.setattr(api, "fetch_readme", lambda *_: ("# Title\n\nSummary", None))
    result = {row["name"]: row for row in api.build(owner)["repos"]}
    assert result["Active"]["pages"] == f"https://{owner}.github.io/Active/"
    assert result["Legacy"]["archived"] is True
    assert result["Legacy"]["readmeHeading"] == "Title"
    assert result["Legacy"]["pages"] is None
    assert result["NoPages"]["pages"] is None

    snapshot = json.loads((ROOT / "api/repos.json").read_text(encoding="utf-8"))
    assert all(row["pages"] is None for row in snapshot["repos"] if row.get("archived"))


def test_honesty_observation_counts_labeled_stale_ci_and_missing_tests(monkeypatch):
    from datetime import datetime, timezone

    now = datetime(2026, 12, 26, tzinfo=timezone.utc)
    repos = [{"name": "Aoi", "archived": False}, {"name": "Old", "archived": True, "fork": False},
             {"name": "Private", "private": True}]
    issues = [
        {"repository_url": "https://api.github.com/repos/myon-bioinformatics/Aoi", "number": 1, "title": "bug",
         "html_url": "https://github.com/myon-bioinformatics/Aoi/issues/1", "updated_at": "2026-11-01T00:00:00Z",
         "labels": [{"name": "BUG"}, {"name": "limitation"}]},
        {"repository_url": "https://api.github.com/repos/myon-bioinformatics/Aoi", "number": 2, "title": "later",
         "html_url": "https://github.com/myon-bioinformatics/Aoi/issues/2", "updated_at": "2026-12-20T00:00:00Z",
         "labels": [{"name": "documentation"}]},
        {"repository_url": "https://api.github.com/repos/myon-bioinformatics/Private", "number": 9, "title": "private",
         "labels": [{"name": "bug"}]},
    ]
    pulls = [{"repository_url": "https://api.github.com/repos/myon-bioinformatics/Aoi", "number": 3,
              "updated_at": "2026-12-01T00:00:00Z"}]

    searches = []

    def fake_search(query):
        searches.append(query)
        return pulls if "is:pr" in query else issues

    def fake_optional(path):
        if path.endswith("/actions/runs?per_page=20"):
            return {"workflow_runs": [{"conclusion": "failure"}, {"conclusion": "success"}]}
        if path.endswith("/contents/tests") or path.endswith("/contents/test"):
            return None
        if "code-scanning/alerts" in path:
            return [{"number": 1}]
        return None

    monkeypatch.setattr(api, "fetch_all_repos", lambda _: repos)
    monkeypatch.setattr(api, "_search", fake_search)
    monkeypatch.setattr(api, "_optional", fake_optional)
    observed = api.build_honesty("myon-bioinformatics", now=now)
    aoi = next(row for row in observed["repos"] if row["name"] == "Aoi")
    assert (aoi["openIssues"], aoi["openPulls"], aoi["staleIssues30"], aoi["stalePulls14"]) == (2, 1, 1, 1)
    assert aoi["labeled"][0]["title"] == "bug" and aoi["ci"]["failed"] == 1 and aoi["tests"] is False
    assert aoi["labeled"][0]["labels"] == ["BUG", "limitation"]
    assert searches == ["user:myon-bioinformatics is:public is:issue is:open", "user:myon-bioinformatics is:public is:pr is:open"]
    assert observed["labeled"] == aoi["labeled"]
    assert [(item["kind"], item["number"]) for item in aoi["otherOpen"]] == [("issue", 2), ("pr", 3)]
    assert aoi["ci"]["byWorkflow"] == {"(名称不明)": {"sampled": 2, "failed": 1}}
    assert next(row for row in observed["repos"] if row["name"] == "Old")["archived"] is True
    assert aoi["codeScanning"] == 1 and observed["totals"]["labeled"] == 1
    snapshot = json.loads((ROOT / "api/honesty.json").read_text(encoding="utf-8"))
    assert snapshot["owner"] == "myon-bioinformatics" and "totals" in snapshot


# ═══ 🐍 repos API python selection ════════════════════════════════════════════════════════════════════════
# Static guard: keep catalog refresh on provider-latest managed Python 3.

WORKFLOW = ROOT / ".github/workflows/repos-api.yml"


def check_latest_python_setup(workflow):
    # Isolate YAML step blocks so a later step's env cannot satisfy this guard.
    steps = re.split(r"(?m)^      - ", workflow)[1:]
    setups = [step for step in steps if step.startswith("uses: astral-sh/setup-uv@")]
    assert len(setups) == 1, "exactly one setup-uv step is required"
    setup = setups[0]
    assert re.search(r'(?m)^          python-version: "3"$', setup), "preserve latest Python 3"
    assert re.search(r"(?m)^        env:\n          UV_PYTHON_PREFERENCE: only-managed$", setup), (
        "managed-only selection must apply while setup-uv creates the venv"
    )
    assert re.search(r"(?m)^          activate-environment: true$", setup), "activate plain Python"
    consumer = next(step for step in steps if "python scripts/repos_catalog.py" in step)
    assert steps.index(setup) < steps.index(consumer), "set up Python before catalog refresh"


class ReposApiPythonSelectionTests(unittest.TestCase):
    def test_latest_managed_python_is_selected_before_catalog_refresh(self):
        check_latest_python_setup(WORKFLOW.read_text(encoding="utf-8"))

    def test_guard_rejects_fixed_system_or_late_selection(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        setup_env = "        env:\n          UV_PYTHON_PREFERENCE: only-managed\n"
        mutations = {
            "fixed minor": workflow.replace('python-version: "3"', 'python-version: "3.15"'),
            "runner default": workflow.replace(setup_env, ""),
            "preference too late": workflow.replace(setup_env, "").replace(
                "          GITHUB_TOKEN:",
                "          UV_PYTHON_PREFERENCE: only-managed\n          GITHUB_TOKEN:",
            ),
            "inactive venv": workflow.replace("activate-environment: true", "activate-environment: false"),
        }
        steps = re.split(r"(?m)(?=^      - )", workflow)
        setup_index = next(i for i, step in enumerate(steps) if "uses: astral-sh/setup-uv@" in step)
        setup = steps.pop(setup_index)
        steps.append(setup)
        mutations["setup too late"] = "".join(steps)
        for name, mutation in mutations.items():
            with self.subTest(name=name), self.assertRaises(AssertionError):
                check_latest_python_setup(mutation)


if __name__ == "__main__":
    unittest.main()


def test_copy_source_copies_only_public_files_verbatim(tmp_path):
    root = tmp_path / 'checkout'
    development = ('AGENTS.md', 'README.md', '.coverage', 'pyproject.toml', 'uv.lock', '.git/HEAD',
                   '.github/workflows/pages.yml', 'tests/test_sample.py', 'scripts/chat.py', 'tools/rich_markdown.py',
                   '_src/tools/panel.js', 'vendor/png.py', 'tools/vendor/lab/html_snapshot.py', 'tools/vendor/lab/mcp_inprocess.py',
                   'docs/evidence/scratch.gif', 'api/private.json',
                   'assets/brand/.cache/preview.png', 'tools/niconico/__pycache__/sample.pyc')
    for name in (*assets.PUBLIC_SOURCE_FILES, *development):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding='utf-8')

    output = root / '_site'
    generated = output / 'media/chat/index.json'
    generated.parent.mkdir(parents=True)
    generated.write_text('{}', encoding='utf-8')
    assets.copy_source(output, root)

    copied = {path.relative_to(output).as_posix(): path.read_text(encoding='utf-8')
              for path in output.rglob('*') if path.is_file()}
    expected = {name: name for name in assets.PUBLIC_SOURCE_FILES}
    assert expected.keys().isdisjoint(development)
    assert copied == {**expected, 'media/chat/index.json': '{}'}


def test_copy_source_rejects_a_symlink_in_the_public_list(tmp_path):
    root = tmp_path / 'checkout'
    root.mkdir()
    outside = tmp_path / 'outside'
    outside.write_text('outside the checkout', encoding='utf-8')
    (root / '.nojekyll').symlink_to(outside)
    output = tmp_path / 'public'

    with pytest.raises(ValueError, match=r'regular public file: \.nojekyll'):
        assets.copy_source(output, root)

    assert not output.exists()


def test_publish_checks_the_staged_music_view_has_its_player_and_song_model(tmp_path, capsys):
    from scripts.publish_composition import PLAYER, publish
    shell = tmp_path / 'tools/index.html'
    shell.parent.mkdir(parents=True)
    shell.write_text('<section id="listen-compose"><main id="listen-lab"></main></section>', encoding='utf-8')
    assert publish(tmp_path) is False and '⏸' in capsys.readouterr().out          # ⏸ no composer in this build
    shell.write_text('<section id="composition" class="ui-panel" data-music-editor data-ui-records></section>', encoding='utf-8')
    with pytest.raises(ValueError, match='player'):
        publish(tmp_path)
    for name in ('tools/vendor/pswb/js/studio-audio.js', PLAYER):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match=r'pswb/js/element-appearance\.js'):                   # 🎨 PSWB's track appearance
        publish(tmp_path)
    (tmp_path / 'tools/vendor/pswb/js/element-appearance.js').write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match=r'media-timeline\.js'):
        publish(tmp_path)
    (tmp_path / 'tools/vendor/pswb/js/media-timeline.js').write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match=r'pswb/js/sfx\.js'):                                 # 💥 no effects' module
        publish(tmp_path)
    (tmp_path / 'tools/vendor/pswb/js/sfx.js').write_text('', encoding='utf-8')
    for module in ("artifact-tabs", "pager"):
        with pytest.raises(ValueError, match=module + r'\.js'):
            publish(tmp_path)
        (tmp_path / f'tools/vendor/pswb/js/{module}.js').write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match=r'listen/python\.json'):                             # 🐍 no song model for the room
        publish(tmp_path)
    (tmp_path / 'tools/listen/python.json').write_text('', encoding='utf-8')
    for asset in ('tools/audio/python.json', 'tools/python/cache.json', 'tools/python/cli.json'):
        with pytest.raises(ValueError, match=re.escape(asset)):
            publish(tmp_path)
        (tmp_path / asset).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / asset).write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match=r'guitar-acoustic\.LICENSE\.txt'):                  # 🎸 no recordings' credit
        publish(tmp_path)
    (tmp_path / 'tools/vendor/guitar-acoustic.LICENSE.txt').write_text('', encoding='utf-8')
    for folder in ('sonic-pi', 'esc-10'):                                                     # 🥁 🐕 nor the kit's and the effects'
        with pytest.raises(ValueError, match=folder + r'\.LICENSE\.txt'):
            publish(tmp_path)
        (tmp_path / f'tools/vendor/{folder}.LICENSE.txt').write_text('', encoding='utf-8')
    assert PLAYER == 'tools/listen/audition.mjs' and publish(tmp_path) is True
    # The Pages module pipeline deliberately runs publication with -S (no installed modules).
    standalone = subprocess.run([sys.executable, '-S', str(ROOT / 'scripts/publish_composition.py'), str(tmp_path)],
                                cwd=ROOT, capture_output=True, text=True)
    assert standalone.returncode == 0, standalone.stderr


def test_the_composer_mounts_with_the_python_song_model_and_pswb_player(tmp_path):
    """🎵 Tracks play together: QueRyu orders a track's parts, SSIS gives pitch and time (through song_toon, which reads the
    degrees a song keeps), Ironmate keeps the song as MusicXML (Python, in a Pyodide room); PSWB owns playback. No Slide Studio page."""
    from pswlib import sources as psw_sources
    import pysaiyanweboo as ui
    from scripts.publish_composition import audition_js, python_sources
    from scripts.listen_lab import listen_document

    lab = listen_document(ui, {"rate": 8000, "clips": []}).encode()
    lab, panel = lab[lab.index(b'<main'):], b'<details class="ui-panel listen-preview"'
    assert lab.index(b'id="song-play"') < lab.index(panel) < lab.index(b'/tools/listen/audition.mjs') < lab.index(b'</body>')
    transport = re.search(rb'<div class="ui-operation-bar"[^>]*>(.*?)</div>', lab, re.S)[1]
    assert set(re.findall(rb'id="(song-[^"]+)"', transport)) == {b"song-play", b"song-stop", b"song-loop"}
    assert b'id="song-track-tabs"' in lab and b'data-ui-artifact-rail' in lab
    assert b'model.js' not in lab and b'workbench-shell' not in lab and b'data-ui-draft="portfolio-song-' not in lab.replace(b'portfolio-song-octave', b'').replace(b'portfolio-song-mark', b'').replace(b'portfolio-song-loop"', b'')
    player = audition_js('https://runtime.example/pyodide/')
    assert 'import {pythonRoom} from "../vendor/pswb/js/async-task.js";' in player and '.mjs"' not in player.replace('audition.mjs', '')
    assert 'from "../vendor/pswb/js/element-appearance.js";' in player and 'portfolio-studio-appearance' not in player
    assert 'id: track.id || box.dataset.trackId' in player
    assert player.index('const trackTabs=bindArtifactTabs(') < player.index('  syncChannels();', player.index('  const selectedChannel = '))
    assert player.index('const restored = boxes.map(') < player.index('trackAppearances.clear();')
    assert player.index('trackAppearances.set(id, appearance);') < player.index('applyTrack(box, restored[index].track)')
    assert 'id: id || ("track-" + index)' in player
    assert 'pythonRoom({runtime: "https://runtime.example/pyodide/", sources: ["./python.json"].map(source => new URL(source, import.meta.url).href)' in player
    assert 'sources: ["../python/toon.json", "python.json"].map(' in audition_js('https://runtime.example/pyodide/', ('../python/toon.json', 'python.json'))
    assert [call in player for call in ('python("song_toon", "track_plan", ', 'python("song_toon", "degrees", ', 'python("song_toon", "read_document", ',
                                        'python("ironlib.music_xml", "write_score", ', 'python("ironlib.music_xml", "read_score", ')] == [True] * 5
    assert 'python("ssislib.signal", "note_plan"' not in player and "transpose_text" not in player and "data-track-text" not in player   # 🎼 rows, no typed text
    # 🐍 the room's bundle runs as shipped: the generic entry calls song_toon's track_plan (QueRyu's ordering of the parts, SSIS's
    # score of the rows, the track an octave up), then Ironmate's MusicXML with the rows as TOON beside the notes, which opens
    # as it was; a file with note names alone comes in as rows of degrees
    sources = python_sources(ROOT)
    assert {'makimono_pyodide.py', 'queryu.py', 'ssislib/signal.py', 'ironlib/music_xml.py', 'ironlib/xml_structure.py',
            'song_toon.py', 'pswlib/element_appearance.py', 'ironlib/html_structure.py', 'pswlib/__init__.py'} <= set(sources)
    assert any(name.startswith('toon_format/') for name in sources)
    for name, text in sources.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding='utf-8')
    row = lambda degree, octave=4, note_value=8: {'degree': degree, 'octave': octave, 'note_value': note_value}   # noqa: E731
    chords = {'octave_shift': 1, 'chords': True, 'parts': [{'name': 'A', 'notes': [row('I'), row('V')]}, {'name': 'B', 'notes': [row('vi')]}]}
    melody = {'octave_shift': 0, 'chords': False, 'notes': [row('II', 3, 4), row(None, None), row('IV', 3), row('V')]}
    asked = ("import sys, json; sys.path.insert(0, sys.argv[1]); import makimono_pyodide as room; chords, melody = json.loads(sys.argv[2]);"
             " call = lambda module, name, *args: room.invoke_json(module, name, json.dumps({'args': list(args)}));"
             " song = call('song_toon', 'track_plan', chords, 'B♭', 120, '(B A)*1', None, True, 1); print(song);"
             " planned = json.loads(call('song_toon', 'track_plan', melody, 'B♭', 120, '', None, False, 1)); print(json.dumps(planned));"
             " track = {'name': '🎤', 'voice': 'piano', 'transpose': 12, 'chords': False, 'text': planned['text'], 'notes': planned['notes']};"
             " text = call('ironlib.music_xml', 'write_score', {'key': 'B♭', 'bpm': 120, 'order': 'B A', 'lyrics': '', 'tracks': [track]});"
             " opened = call('ironlib.music_xml', 'read_score', json.loads(text)); print(opened);"
             " print(call('song_toon', 'degrees', json.loads(opened), {}));"
             " plain = json.loads(opened); [each.pop('text') for each in plain['tracks']]; print(call('song_toon', 'degrees', plain, {}))")
    ran = subprocess.run([sys.executable, '-S', '-c', asked, str(tmp_path), json.dumps([chords, melody])], capture_output=True, text=True, timeout=120)
    assert ran.returncode == 0, ran.stderr
    song, planned, opened, kept, plain = map(json.loads, ran.stdout.splitlines())
    assert song['sections'] == {'labels': ['B', 'A'], 'starts_us': [0, 750000]}
    assert [(note['note'], note['part'], note['start_us']) for note in song['notes']][2:5] == [('D7', 0, 500000), ('Bb5', 1, 750000), ('D6', 1, 1000000)]   # A's I in B♭ (B♭4), the track an octave up: B♭5
    assert [(note['note'], note['start_us'], note['duration_us']) for note in planned['notes']] == [
        ('C4', 0, 500000), (None, 500000, 250000), ('Eb4', 750000, 250000), ('F5', 1000000, 250000)]   # II an octave down is C4, IV an octave down E♭4, in B♭
    assert planned['sections'] is None and planned['text'].startswith('notes[4]{degree,octave,note_value}:\n  II,3,4\n  null,null,8\n')
    assert (opened['key'], opened['bpm'], opened['order']) == ('B♭', 120, 'B A')
    assert [(each['voice'], each['transpose'], each['chords'], each['text']) for each in opened['tracks']] == [('piano', 12, False, planned['text'].strip())]
    assert [(note['note'], note['value']) for note in opened['tracks'][0]['notes']] == [('C4', 4), (None, 8), ('Eb4', 8), ('F5', 8)]
    for door in (kept, plain):   # 📥 with its rows beside the notes, or from the note names alone: the same rows, the track's octave from its transposition
        assert [(each['octave_shift'], 'transpose' in each, 'text' in each) for each in door['tracks']] == [(1, False, False)]
        assert [(note['degree'], note['octave'], note['note_value']) for note in door['tracks'][0]['notes']] == [('II', 3, 4), (None, None, 8), ('IV', 3, 8), ('V', 4, 8)]
    # Exercise the exact pre-row draft through the shipped Python room without any browser/network dependency.
    legacy = {'key': 'C', 'bpm': 90, 'order': '', 'lyrics': '', 'tracks': [
        {'id': 'm', 'name': 'M', 'chords': False, 'loop': False, 'voice': 'piano', 'transpose': 12, 'text': 'C4 E4 G4 C5'}]}
    command = ("import sys,json;sys.path.insert(0,sys.argv[1]);import makimono_pyodide as room;"
               "print(room.invoke_json('song_toon','degrees',json.dumps({'args':[json.loads(sys.argv[2]),{}]})))")
    recovered = subprocess.run([sys.executable, '-S', '-c', command, str(tmp_path), json.dumps(legacy)],
                               capture_output=True, text=True, timeout=120, check=True)
    restored = json.loads(recovered.stdout)
    assert (restored['key'], restored['bpm'], len(restored['tracks'])) == ('C', 90, 1)
    [track] = restored['tracks']
    assert (track['id'], track['octave_shift'], 'transpose' in track, 'text' in track) == ('m', 1, False, False)
    assert [(note['degree'], note['octave'], note['note_value']) for note in track['notes']] == [
        ('I', 4, 8), ('III', 4, 8), ('V', 4, 8), ('I', 5, 8)]
    assert 'import {createAudioPlayer} from "../vendor/pswb/js/studio-audio.js";' in player
    # 🎚 four tracks to start with, each with its voice (MAKIMONO's name), octave, 🎶, its part controls and its notes (chips the page draws); one keypad for all
    assert [lab.count(mark) for mark in (b'<fieldset class="ui-field" data-song-track="', b' data-track-octave ', b' data-track-chords ', b' data-track-notes ', b' data-track-loop ', b'data-song-appearance-host', b' data-track-part ', b' data-part-name ')] == [4, 4, 4, 4, 4, 1, 4, 4]
    assert b'data-track-transpose' not in lab and b'song-transpose-apply' not in lab and b'data-track-text' not in lab
    assert b'<div class="listen-grid" data-song-tracks role="group"' in lab

    assert lab.count(b' data-track-loop checked aria-label="\xf0\x9f\xa5\x81') == 1 and lab.count(b' data-track-loop ') == 4   # 🔁 the rhythm loops to start with (the manuscript's song)
    assert 'Math.min(64, Math.ceil(length / end(row)))' in player
    assert 'const parameters = [$("song-key").value, Number($("song-bpm").value), $("song-order").value];' in player
    assert '...parameters, track.kit, moved, times);' in player
    assert [voice.decode() in lab.decode() for voice in (b'data-track-voice="piano"', b'data-track-voice="guitar"', b'data-track-voice="drums"', b'data-track-voice="scratch"')] == [True] * 4
    assert lab.count(b' data-note="') == 12 and 'data-note="B♭">B♭</button>'.encode() in lab        # 🎹 one octave, ♭ keys too
    assert lab.count(b' data-token="') == 8 and b'data-token="vii">vii</button>' in lab and b'data-token="null">null</button>' in lab
    assert '<option>D♭</option>'.encode() in lab and b'<option selected>4</option>' in lab
    # ⭕ the keys go round the circle of fifths (each beside its neighbours), then the relative minors; ♬ ♪ ♩ 🎵 🎶 are the note values
    keys = re.findall(r'<option(?: selected)?>([A-G]♭?m?)</option>', lab.decode())
    assert '<option selected>C</option>'.encode() in lab   # 📝 the manuscript's song is in C
    assert keys == 'C G D A E B G♭ D♭ A♭ E♭ B♭ F Am Em Bm G♭m D♭m A♭m E♭m B♭m Fm Cm Gm Dm'.split()
    assert re.findall(r'<option value="(\S+)" data-value="(\d+)"( selected)?>', lab.decode()) == [
        ('🎶', '1', ''), ('🎵', '2', ''), ('♩', '4', ''), ('♪', '8', ' selected'), ('♬', '16', '')]
    assert b'data-track-name' in lab and b'id="song-track-add"' in lab and b'song-save-toon' in lab
    # 🔁 "( … )*N" in the song's order is QueRyu's to open (song_toon's track_plan asks it); the 🔁 box plays the song again when it ends
    assert 'python("queryu"' not in player and b'<input type="checkbox" id="song-loop" data-ui-draft="portfolio-song-loop"' in lab   # song_toon asks QueRyu
    assert 'if (last && home.querySelector("#song-loop")?.checked) document.dispatchEvent(new CustomEvent("studio-audio-play", {detail: last}));' in player
    assert 'id="song-save" data-chrome-io="MusicXML を書き出す"'.encode() in lab
    assert 'id="song-open" accept=".musicxml,.xml" data-chrome-io="MusicXML を読み込む"'.encode() in lab
    assert 'sonic-pi-net/sonic-pi（CC0）'.encode() in lab and 'ESC-10（CC BY 3.0）'.encode() in lab
    assert 'new URL("../vendor/tone-studio.build.json", import.meta.url)' in player
    assert 'await player.play(toneNotes,undefined,prepared)' in player
    assert player.count('createAudioPlayer(') == 1 and 'const started = padContext().currentTime' not in player
    assert 'schedule:(ctx,when,duration)=>schedulePadSample(ctx,note.midi,held,when,duration)' in player
    assert '"[data-song-track]"' in player and '"[data-track]"' not in player             # the timeline owns data-track
    assert 'IronmateComposition' not in player
    assert 'export function createAudioPlayer(' in psw_sources.js_source('studio-audio.js')


