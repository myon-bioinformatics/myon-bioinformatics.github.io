"""Concept map adapter and actual ONTO/DRAgoWing provider integration."""
import importlib.util
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("repo_concept_pages", ROOT / "scripts/project_pages.py")
PAGES = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PAGES)


def snapshot():
    return {"@id": "fleet", "generatedAt": "2026-12-03T02:00:00Z", "parentRevision": "a" * 40,
            "@graph": [
                {"@id": "urn:fleet#vendor", "@type": "rdf:Property", "code": "vd", "group": "code", "label": "copies"},
                {"@id": "urn:fleet#tested_by", "@type": "rdf:Property", "code": "tb", "group": "test", "label": "tested by"},
                *[{"@id": n + "/", "@type": "Repository", "repository": n, "revision": "b" * 40}
                  for n in ("cli_args", "Aoi", "PSWB", "isolated")],
                {"@id": "cli_args/cli_args.py", "@type": "File", "repository": "cli_args"},
                {"@id": "Aoi/vendor/cli_args.py", "@type": "File", "repository": "Aoi"},
                {"@id": "PSWB/tests/test_cli.py", "@type": "File", "repository": "PSWB"},
                {"@id": "edge/1", "@type": "Dependency", "source": "cli_args/cli_args.py",
                 "target": "Aoi/vendor/cli_args.py", "relation": "vd", "assertedBy": "Aoi/vendor.lock.json"},
                {"@id": "relation/1", "@type": "Evidence", "source": "cli_args/cli_args.py",
                 "target": "PSWB/tests/test_cli.py", "relation": "tb", "basis": "observed", "state": "not_collected",
                 "assertedBy": "PSWB/.github/workflows/ci.yml"},
            ]}


def test_concept_input_preserves_original_relation_and_all_repositories():
    document = snapshot()
    graph = PAGES.concept_map_input(document)
    assert [e["record"] for e in graph["edges"]] == document["@graph"][-2:]
    assert graph["edges"][0]["source"] == "repo:cli_args"
    assert graph["edges"][1]["target"] == "repo:PSWB"
    assert graph["edges"][0]["topics"][1] == graph["edges"][1]["topics"][1]
    assert any(n["id"] == "repo:isolated" for n in graph["nodes"])
    assert not any(e["source"] == "repo:Aoi" and e["target"] == "repo:PSWB" for e in graph["edges"])
    bad = snapshot()
    bad["@graph"][-1]["target"] = "unknown/file"
    with pytest.raises(ValueError, match="unknown endpoint"):
        PAGES.concept_map_input(bad)
    bad = snapshot()
    bad["@graph"].append(bad["@graph"][0])
    with pytest.raises(ValueError, match="duplicate"):
        PAGES.concept_map_input(bad)


def test_actual_concept_map_providers(tmp_path):
    from pysaiyanweboo import page_document
    import pysaiyanweboo as ui
    base = ROOT / PAGES.CHECKOUTS / "flow"
    onto, dragowing = base / "ONTO", base / "DRAgoWing"
    if not (onto / ".git").exists() or not (dragowing / ".git").exists():
        if os.environ.get("REPO_MAP_REQUIRE_PROVIDERS") == "1":
            pytest.fail("required concept provider checkouts were not staged")
        pytest.skip("explicit provider checkouts required")
    commits = {"onto": PAGES._checkout_commit(onto), "dragowing": PAGES._checkout_commit(dragowing)}
    raw = json.dumps(snapshot(), ensure_ascii=False).encode()
    receipt = PAGES.collect_concept_map(tmp_path, raw, onto, dragowing, commits)
    assert receipt["statements"] == 2
    view = receipt["memberships"]
    assert len(view["statements"]) == 2
    assert view["statements"][1]["statement"]["record"]["state"] == "not_collected"
    assert all(e["relation"] == "view:membership" for e in view["edges"])
    artifact = "topic:artifact:cli_args/cli_args.py"
    related = {e["target"] for e in view["edges"] if e["source"] == artifact}
    assert related == {"repo:cli_args", "repo:Aoi", "repo:PSWB"}
    assert len(receipt["repositories"]) == 4
    assert PAGES.concept_map_overview(view, limit=1)["total_topics"] == 3
    folder = tmp_path / PAGES.MAP
    assert ET.fromstring((folder / "concepts.svg").read_bytes()).tag.endswith("}svg")
    assert json.loads((folder / "concepts.json").read_text()) == receipt
    page = PAGES.render_map(ui, tmp_path)["tools/#repo-map"].decode()
    assert "概念からたどる" in page and "../media/map/concepts.svg" in page
    assert "../media/map/concepts.json" in page and "全概念" in page
