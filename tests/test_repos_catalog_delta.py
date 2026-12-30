"""Test the real TalkCompress codec (main) rather than a generated stand-in."""
import json
import os
from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).resolve().parents[1]
delta = runpy.run_path(str(ROOT / "scripts/repos_catalog_delta.py"))
PROVIDER = ROOT / ".test-deps/TalkCompress"
REPOSITORY = "myon-bioinformatics/myon-bioinformatics.github.io"
BASE, TARGET = "a" * 40, "b" * 40


@pytest.fixture
def identity():
    if not (PROVIDER / "talkcompress.py").is_file():
        if os.getenv("GITHUB_ACTIONS") == "true":
            pytest.fail("CI must provide the TalkCompress checkout (main)")
        pytest.skip("explicit TalkCompress checkout (main) required")
    return {"repository": REPOSITORY, "base_sha": BASE, "target_sha": TARGET,
            "codec": delta["load_codec"](PROVIDER)}


def test_catalog_update_is_smaller_even_after_envelope_and_zlib(identity):
    before = (ROOT / "api/repos.json").read_bytes()
    # Controlled mutation of the real catalog, not historical measurement.
    stamp = json.loads(before)["generatedAt"]
    after = before.replace(stamp.encode(), b"2099-01-01T00:00:00Z", 1)
    assert before != after
    report, packet = delta["prepare_delta"](before, after, **identity, codec_commit=delta["codec_commit"](PROVIDER))
    assert report["status"] == "verified_delta"
    assert report["envelope_utf8_bytes"] < report["original_utf8_bytes"]
    assert report["envelope_zlib_bytes"] < report["original_zlib_bytes"]
    assert delta["restore_delta"](before, packet, **identity) == after
    metadata = json.loads(packet)
    assert metadata["base_commit"] == BASE and metadata["target_commit"] == TARGET
    assert metadata["path"] == "api/repos.json"
    for wrong in (dict(identity, base_sha="c" * 40), dict(identity, target_sha="d" * 40)):
        with pytest.raises(ValueError, match="identity"):
            delta["restore_delta"](before, packet, **wrong)
    with pytest.raises(ValueError, match="base hash"):
        delta["restore_delta"](before + b"x", packet, **identity)


def test_no_artifact_for_no_change_small_update_or_oversized_snapshot(identity):
    for before, after, status in (
        (b'{}', b'{}', "unchanged"),
        (b'{}', b'{"x":1}', "no_saving"),
        (b'{}', b'x' * (identity["codec"].MAX_SNAPSHOT_BYTES + 1), "over_limit"),
    ):
        report, packet = delta["prepare_delta"](before, after, **identity, codec_commit=delta["codec_commit"](PROVIDER))
        assert report["status"] == status
        assert packet is None


def test_cli_exact_restore_and_no_overwrite(tmp_path, identity, capsys):
    before, after, packet, restored = (tmp_path / name for name in ("before", "after", "packet", "restored"))
    raw = (ROOT / "api/repos.json").read_bytes()
    before.write_bytes(raw)
    target = raw + b"\r\n"
    after.write_bytes(target)
    common = ["--talkcompress-root", str(PROVIDER), "--repository", REPOSITORY, "--base-sha", BASE,
              "--target-sha", TARGET, "--before", str(before)]
    main = delta["main"]
    assert main(common + ["--mode", "encode", "--input", str(after), "--output", str(packet)]) == 0
    assert packet.is_file()
    assert main(common + ["--mode", "decode", "--input", str(packet), "--output", str(restored)]) == 0
    assert restored.read_bytes() == target
    with pytest.raises(SystemExit):
        main(common + ["--mode", "decode", "--input", str(packet), "--output", str(before)])
    assert before.read_bytes() == raw


def test_envelope_records_a_full_codec_commit(tmp_path):
    with pytest.raises(ValueError, match="git checkout required"):
        delta["codec_commit"](tmp_path)


def test_workflows_use_the_same_codec_and_preserve_original_publication():
    workflow = (ROOT / ".github/workflows/repos-api.yml").read_text()
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    for text in (workflow, ci):
        assert text.count("python -S -m scripts.ci_checks prepare-catalog-codec") == 1
        assert "repository: myon-bioinformatics/TalkCompress" not in text
    assert "needs.changes.outputs.full == 'true' || needs.changes.outputs.catalog == 'true'" in ci
    assert workflow.index("commit-repos-api") < workflow.index("prepare-catalog-codec")
    assert workflow.index("commit-repos-api") < workflow.index("Preserve catalog refresh receipt") < workflow.index("prepare-catalog-codec")
    assert "name: repos-api-refresh-${{ github.run_attempt }}" in workflow
    assert "${{ runner.temp }}/repos-api-refresh.json" in workflow
    assert workflow.index("commit-repos-api") < workflow.index("Prepare verified catalog delta")
    assert '"git", "push"' in (ROOT / "scripts/ci_checks.py").read_text(encoding="utf-8")
    assert "steps.refresh.outputs.api_changed == 'true'" in workflow
    assert "steps.delta.outputs.available == 'true'" in workflow
    assert "name: repos-api-delta" in workflow
    assert "repos-api-update.json" in workflow
    assert "workflow_dispatch:" not in workflow
    assert "scripts/repos_catalog_delta.py" in ci



def test_prepare_catalog_codec_uses_one_clean_checkout(tmp_path, monkeypatch):
    from scripts import ci_checks

    origin = tmp_path / "origin"
    origin.mkdir()
    git = ["git", "-C", str(origin)]
    ci_checks._run([*git, "init", "-b", "main"])
    ci_checks._run([*git, "config", "uploadpack.allowFilter", "true"])
    (origin / "RulePeerCodec").mkdir()
    for path in (*ci_checks._CATALOG_CODEC_FILES, "unrelated.txt"):
        (origin / path).write_text("fixture\n", encoding="utf-8")
    ci_checks._run([*git, "add", "."])
    ci_checks._run([*git, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "-m", "fixture"])
    expected = ci_checks._run([*git, "rev-parse", "HEAD"], capture=True).stdout.strip()
    root = tmp_path / "consumer"
    root.mkdir()
    monkeypatch.setattr(ci_checks, "ROOT", root)
    monkeypatch.setattr(ci_checks, "_CATALOG_CODEC_URL", origin.as_uri())
    target = root / ".test-deps/TalkCompress"
    assert ci_checks._cmd_prepare_catalog_codec(None) == 0
    assert delta["codec_commit"](target) == expected
    assert not (target / "unrelated.txt").exists()
    real_run = ci_checks._run
    calls = []

    def record(argv, **kwargs):
        calls.append(argv)
        return real_run(argv, **kwargs)

    monkeypatch.setattr(ci_checks, "_run", record)
    assert ci_checks._cmd_prepare_catalog_codec(None) == 0
    assert not any("clone" in argv or "fetch" in argv for argv in calls)
    with pytest.raises(ValueError, match="git checkout required"):
        delta["codec_commit"](target / "RulePeerCodec")
    (target / "talkcompress.py").write_text("edited\n", encoding="utf-8")
    with pytest.raises(ValueError, match="clean captured main"):
        ci_checks._cmd_prepare_catalog_codec(None)


def test_follow_main_prepares_codec_before_suite_and_preserves_junit(tmp_path, monkeypatch):
    from scripts import ci_checks
    from types import SimpleNamespace
    from unittest.mock import Mock

    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    run = Mock(return_value=SimpleNamespace(returncode=0))
    prepare = Mock(return_value=0)
    monkeypatch.setattr(ci_checks, "_run", run)
    monkeypatch.setattr(ci_checks, "_dirs_equal", lambda *_: True)
    monkeypatch.setattr(ci_checks, "_cmd_prepare_catalog_codec", prepare)
    assert ci_checks._cmd_verify_pswb_assets(SimpleNamespace(with_suite=True)) == 0
    prepare.assert_called_once()
    argv = run.call_args.args[0]
    assert argv[1:4] == ["-B", "-m", "pytest"]
    assert str(tmp_path / "follow-main-junit.xml") in argv[-1]
    prepare.side_effect = ValueError("unavailable checkout")
    run.reset_mock()
    with pytest.raises(ValueError, match="unavailable checkout"):
        ci_checks._cmd_verify_pswb_assets(SimpleNamespace(with_suite=True))
    assert not any("pytest" in call.args[0] for call in run.call_args_list)


def test_provider_is_the_public_entry(identity):
    provider = identity["codec"]
    assert Path(provider.__file__).resolve() == (PROVIDER / "talkcompress.py").resolve()
    assert provider.__name__ == "talkcompress"
    assert callable(provider.make_update)
    assert callable(provider.apply_update)


@pytest.mark.parametrize("scenario", ["unchanged", "honesty-only", "marker-only", "failed-push"])
def test_catalog_refresh_receipt_binds_producer_not_later_main(tmp_path, monkeypatch, scenario):
    """Exercise actual Git status/add/commit, with external push replaced by local Git."""
    import subprocess
    from scripts import ci_checks

    repo = tmp_path / "producer"
    repo.mkdir()
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    (repo / "api").mkdir()
    (repo / "api/repos.json").write_text('{"generatedAt":"before"}', encoding="utf-8")
    (repo / "api/honesty.json").write_text('{"open":4}', encoding="utf-8")
    (repo / "api/procedures.json").write_text("{}", encoding="utf-8")
    if scenario != "marker-only":
        (repo / ".nojekyll").touch()
    git("add", ".")
    git("commit", "-qm", "baseline")
    base = git("rev-parse", "HEAD")
    git("push", "-q", str(remote), "HEAD:main")
    if scenario in {"honesty-only", "failed-push"}:
        (repo / "api/honesty.json").write_text('{"open":15}', encoding="utf-8")
    elif scenario == "marker-only":
        (repo / ".nojekyll").touch()
    env = {"GITHUB_REPOSITORY": REPOSITORY, "GITHUB_SHA": base,
           "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2",
           "RUNNER_TEMP": str(tmp_path), "GITHUB_TOKEN": "synthetic-token",
           "GITHUB_OUTPUT": str(tmp_path / "output")}
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(ci_checks, "ROOT", repo)
    actual_run = ci_checks._run
    pushes = []

    def local_run(argv, **kwargs):
        if argv[:2] == ["git", "push"]:
            pushes.append(argv)
            if scenario == "failed-push":
                raise RuntimeError("synthetic push failure")
            # Do not use a real credential or send data to a network service.
            return actual_run(["git", "push", str(remote), "HEAD:main"], cwd=repo)
        return actual_run(argv, **kwargs)

    monkeypatch.setattr(ci_checks, "_run", local_run)
    receipt_path = tmp_path / "repos-api-refresh.json"
    if scenario == "failed-push":
        with pytest.raises(RuntimeError, match="synthetic push failure"):
            ci_checks._cmd_commit_repos_api(None)
        assert not receipt_path.exists() and not (tmp_path / "output").exists()
        return
    assert ci_checks._cmd_commit_repos_api(None) == 0
    receipt = json.loads(receipt_path.read_text())
    target = git("rev-parse", "HEAD")
    assert receipt == {
        "schema": "repos-api-refresh/1", "repository": REPOSITORY,
        "run_id": "123", "run_attempt": "2", "producer_head_sha": base,
        "base_sha": base, "target_sha": target,
        "state": "unchanged" if scenario == "unchanged" else "changed",
        "api_changed": scenario == "honesty-only",
    }
    assert bool(pushes) == (scenario != "unchanged")
    assert subprocess.check_output(["git", "-C", str(remote), "rev-parse", "main"], text=True).strip() == target
    assert f"target_sha={target}" in (tmp_path / "output").read_text()
    assert "receipt_available=true" in (tmp_path / "output").read_text()

    # A later default-branch update does not turn this no-op into a refresh or
    # erase a genuine earlier update. The event SHA alone cannot identify either.
    (repo / "unrelated.txt").write_text("later main", encoding="utf-8")
    git("add", "unrelated.txt")
    git("commit", "-qm", "unrelated descendant")
    later = git("rev-parse", "HEAD")
    git("push", "-q", str(remote), "HEAD:main")
    assert later != base and later != target
    assert json.loads(receipt_path.read_text()) == receipt
    git("merge-base", "--is-ancestor", target, later)

def test_procedure_sources_land_on_main_as_it_is_by_then(tmp_path, monkeypatch):
    """🔁 Main moves while the official pages are read, and once more under the first push: both commits stay, and the file lands."""
    import subprocess
    from scripts import ci_checks, procedure_guide
    remote, repo, other = tmp_path / "remote.git", tmp_path / "producer", tmp_path / "other"
    git = lambda where, *args: subprocess.check_output(["git", "-C", str(where), *args], text=True).strip()
    subprocess.run(["git", "init", "--bare", "-q", "-b", "main", str(remote)], check=True)
    subprocess.run(["git", "clone", "-q", str(remote), str(other)], check=True, capture_output=True)
    for key, value in (("user.name", "Test"), ("user.email", "test@example.invalid")):
        git(other, "config", key, value)
    (other / "api").mkdir()
    def moves(name, text):
        (other / name).write_text(text, encoding="utf-8")
        git(other, "add", ".")
        git(other, "commit", "-qm", name)
        git(other, "push", "-q", "origin", "HEAD:main")
    moves("api/procedures.json", "{}\n")
    subprocess.run(["git", "clone", "-q", str(remote), str(repo)], check=True)
    for key, value in {"GITHUB_REPOSITORY": REPOSITORY, "GITHUB_TOKEN": "synthetic-token"}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(ci_checks, "ROOT", repo)
    def reads(path):
        moves("evidence.txt", "one")
        path.write_text('{"https://a.example/": {"state": "same"}}\n', encoding="utf-8")
        return json.loads(path.read_text(encoding="utf-8"))
    monkeypatch.setattr(procedure_guide, "refresh_sources", reads)
    actual_run, pushes = ci_checks._run, []
    def local_run(argv, **kwargs):                                             # the address is replaced by the local repository, never the network
        if argv[:2] == ["git", "push"]:
            pushes.append(argv)
            if len(pushes) == 1:
                moves("later.txt", "two")
        return actual_run([str(remote) if str(part).startswith("https://github.com/") else part for part in argv], **kwargs)
    monkeypatch.setattr(ci_checks, "_run", local_run)
    assert ci_checks._cmd_refresh_procedure_sources(None) == 0 and len(pushes) == 2
    assert set(git(remote, "ls-tree", "-r", "--name-only", "main").splitlines()) == {"api/procedures.json", "evidence.txt", "later.txt"}
    assert "a.example" in git(remote, "show", "main:api/procedures.json")
    head = git(remote, "rev-parse", "main")
    monkeypatch.setattr(procedure_guide, "refresh_sources", lambda path: json.loads(path.read_text(encoding="utf-8")))
    assert ci_checks._cmd_refresh_procedure_sources(None) == 0 and git(remote, "rev-parse", "main") == head     # nothing new: no commit


def test_catalog_receipt_existing_file_never_claimed_as_current(tmp_path, monkeypatch):
    from scripts import ci_checks
    path = tmp_path / "repos-api-refresh.json"
    path.write_text("old receipt")
    for key, value in {"GITHUB_REPOSITORY": REPOSITORY, "GITHUB_SHA": BASE,
                       "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2",
                       "RUNNER_TEMP": str(tmp_path), "GITHUB_OUTPUT": str(tmp_path / "output")}.items():
        monkeypatch.setenv(key, value)
    ci_checks._record_catalog_refresh(BASE, TARGET, "true")
    assert path.read_text() == "old receipt"
    assert "api_changed=true" in (tmp_path / "output").read_text()
    assert "receipt_available" not in (tmp_path / "output").read_text()
