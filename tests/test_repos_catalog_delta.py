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
        assert "repository: myon-bioinformatics/TalkCompress\n          ref: main" in text
        assert "sparse-checkout: |\n            talkcompress.py\n            RulePeerCodec/snapshot_delta.py" in text
        assert "repository: myon-bioinformatics/TalkCompress" in text
    assert workflow.index("commit-repos-api") < workflow.index("Prepare verified catalog delta")
    assert '"git", "push"' in (ROOT / "scripts/ci_checks.py").read_text(encoding="utf-8")
    assert "steps.refresh.outputs.api_changed == 'true'" in workflow
    assert "steps.delta.outputs.available == 'true'" in workflow
    assert "name: repos-api-delta" in workflow
    assert "repos-api-update.json" in workflow
    assert "workflow_dispatch:" not in workflow
    assert "scripts/repos_catalog_delta.py" in ci



def test_provider_is_the_public_entry(identity):
    provider = identity["codec"]
    assert Path(provider.__file__).resolve() == (PROVIDER / "talkcompress.py").resolve()
    assert provider.__name__ == "talkcompress"
    assert callable(provider.make_update)
    assert callable(provider.apply_update)
