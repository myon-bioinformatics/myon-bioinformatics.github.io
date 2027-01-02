import copy
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from scripts.osaka_guide import build, markdown
from scripts.world import example_data
from scripts.cli_support import toon
from scripts import project_pages

parse_toon = toon.parse_toon


def city():
    return copy.deepcopy(example_data("cities"))


def test_generated_files_match_the_game():
    graph = build(city())
    assert not graph["diagnostics"]
    nodes = {n["id"]: n for n in graph["nodes"]}
    assert all(e["source"] in nodes and e["target"] in nodes for e in graph["edges"])
    assert {n["type"] for n in nodes.values()} == {
        "Guide", "Actor", "Task", "State", "Resource", "Goal", "Condition", "Claim", "Evidence"}
    assert sum(n.get("section") == "現場一覧" for n in nodes.values()) == 35
    assert parse_toon(project_pages.guide_documents()["docs/osaka-guide.toon"].decode()) == graph
    assert project_pages.guide_documents()["docs/osaka-guide.md"].decode("utf-8") == markdown(graph)


@pytest.mark.parametrize("observed,expected", [({}, None), ({"clue": 2}, False), ({"clue": 3}, True)])
def test_hat_unlock_evidence(observed, expected):
    graph = build(city(), observed)
    cid, = [e["target"] for e in graph["edges"] if e["source"] == "task/chest-hat" and e["kind"] == "guarded_by"]
    claim = next(n for n in graph["nodes"] if n["id"] == "claim/"+cid)
    assert claim["value"] is expected
    assert any(e["source"] == claim["id"] and e["kind"] == "supported_by" for e in graph["edges"]) == bool(observed)


def test_cases_and_badges_are_boxes_the_observations_tick():
    def boxes(observed):
        rows = re.findall(r"^- \[([ x])\] \*\*(.+?)\*\*", markdown(build(city(), observed)), re.M)
        return {name: mark for mark, name in rows}

    detective = city()["detective"]
    names = {q.get("title") or q["label"] for q in [*detective["quests"], *detective["badges"]]}
    assert boxes({}) == dict.fromkeys(names, " ")                   # not observed is not done
    assert {name for name, mark in boxes({"clue": 3}).items() if mark == "x"} == {"初めての現場解決", "街角の謎解きラッシュ", "初動解決"}


def test_unreachable_and_unknown_are_distinct():
    spec = city()
    badge = spec["detective"]["badges"][0]
    badge.update(kind="quiz", count=99)
    assert "到達不能" in build(spec)["diagnostics"][0]
    badge["kind"] = "rumor"
    graph = build(spec, {"rumor": 99})
    assert "不明" in graph["diagnostics"][0]
    assert next(n["value"] for n in graph["nodes"] if n["id"] == "claim/condition/rumor/99") is None
    with pytest.raises(ValueError, match="impossible observation"):
        build(city(), {"clue": 36})
    hat = next(n for n in spec["detective"]["nodes"] if n["id"] == "chest-hat")
    hat["requires_clues"] = 36
    with pytest.raises(ValueError, match="unreachable clue lock"):
        build(spec)


def test_all_world_guide_covers_every_registered_floor_and_route():
    from scripts.world_guide import build as build_worlds, render
    from scripts.world_shell import SPACES
    from scripts.world import world_validate
    graph = build_worlds()
    assert parse_toon(project_pages.guide_documents()["docs/world-guide.toon"].decode()) == graph
    assert project_pages.guide_documents()["docs/world-guide.md"].decode("utf-8") == render(graph)
    scenes = {scene for scene, _ in SPACES.values()}
    expected = {f'{scene}/{f["id"]}' for scene in scenes
                for f in world_validate(example_data(scene))["floors"]}
    floors = [e for e in graph["edges"] if e["kind"] == "contains"]
    text, names = render(graph), {n["id"]: n["name"] for n in graph["nodes"]}
    folds = re.findall(r"^<details>\n<summary>(.+)（(\d+)）</summary>\n\n((?:- .+\n)+)\n</details>\n", text, re.M)   # 🪗 one a floor
    assert [name for name, _, _ in folds] == [names[e["target"]] for e in floors] and text.count("details>") == 2 * len(folds)
    assert all(int(count) == body.count("\n") for _, count, body in folds)
    assert {e["target"] for e in floors} == expected
    assert {e["source"] for e in floors} == {"#"+route for route in SPACES}
    spec = copy.deepcopy(example_data("overworld"))
    spec["rpg"]["loot"]["meadow-chest-charm"]["requires_enemy"] = "meadow-town"
    with pytest.raises(ValueError, match="identify an enemy"):
        world_validate(spec)


def test_relic_conditions_and_destinations_are_generated_from_the_world():
    from scripts.world import relic_catalogue, world_validate
    from scripts.world_guide import build as build_worlds
    from scripts.world_shell import SPACES

    specs = {scene: example_data(scene) for scene, _ in SPACES.values()}
    catalogue = [relic for spec in specs.values() for relic in relic_catalogue(world_validate(spec))]
    assert len(catalogue) == 14
    assert {relic["floor"] for relic in catalogue} == {"london", "nagoya-map"}
    graph = build_worlds()
    nodes = {node["id"]: node for node in graph["nodes"]}
    resources = {node["href"]: node for node in nodes.values() if node.get("collection")}
    assert set(resources) == {"#" + relic["fragment"] for relic in catalogue}
    for relic in catalogue:
        resource = resources["#" + relic["fragment"]]
        assert resource["name"] == relic["label"]
        task, = [edge["source"] for edge in graph["edges"]
                 if edge["kind"] == "provides" and edge["target"] == resource["id"]]
        condition, = [nodes[edge["target"]]["name"] for edge in graph["edges"]
                      if edge["kind"] == "guarded_by" and edge["source"] == task]
        assert condition == relic["condition"]

    cities = specs["cities"]
    cities["rpg"]["dragons"]["london-rl-dragon-pyth"]["bond_max"] = 37
    cities["rpg"]["loot"]["london-rl-chest-potion"]["kind"] = "drop"
    changed = relic_catalogue(world_validate(cities))
    assert len(changed) == 9
    assert any(relic["condition"].endswith("37 以上") for relic in changed)
    assert not any(relic["spot"] == "london-rl-chest-potion" for relic in changed)


def test_city_guide_includes_each_games_quests_and_shop_prices():
    from scripts.world import world_validate
    from scripts.world_guide import build as build_worlds

    spec = world_validate(example_data("cities"))
    graph = build_worlds()
    offers = {(e["source"], e["target"]) for e in graph["edges"] if e["kind"] == "offers"}
    nodes = {n["id"]: n for n in graph["nodes"]}
    for system, route, currency in (("rpg", "#london", "G"), ("rescue", "#paris", "メダル")):
        for quest in spec[system]["quests"]:
            assert (route, "quest/" + quest["id"]) in offers
        for item in spec[system]["shop"]:
            uid = "buy/" + item["id"]
            assert (route, uid) in offers
            assert nodes["price/" + uid]["name"] == f'{item["cost"]}{currency}以上'


def test_generated_guides_are_indexed_and_validated_not_git_blobs(tmp_path, monkeypatch):
    documents = project_pages.guide_documents()
    assert set(documents) == {f"docs/{city}-guide.{ext}" for city in ("osaka", "world") for ext in ("md", "toon")}
    for path in documents:
        assert not (ROOT / path).exists(), "guide Markdown and TOON are generated, not double-stored"
        assert path not in project_pages.PUBLIC_SOURCE_FILES
    root = tmp_path / "root"
    (root / "api").mkdir(parents=True)
    portfolio = "myon-bioinformatics.github.io"
    (root / "api/repos.json").write_text(json.dumps({"repos": [{"name": portfolio}]}))
    # Remote main may be newer than the exact checkout used for this Pages
    # build, or may still have the previous Git rows during migration.
    monkeypatch.setattr(project_pages, "guide_documents", lambda root: documents)
    monkeypatch.setattr(project_pages, "_checkout_commit", lambda root: "a" * 40)

    def tree(repo, commit):
        assert repo == f"myon-bioinformatics/{portfolio}"
        return [("docs/osaka-guide.toon", 1), ("other.json", 3)], False

    output = tmp_path / "site"
    project_pages.record_chat(output, root, head=lambda _: "b" * 40, tree=tree,
                              raw=lambda *a: pytest.fail(a))
    index = json.loads((output / "media/chat/index.json").read_text())
    assert index["commits"][portfolio] == "b" * 40
    assert index["files"] == [[portfolio, "other.json", 3],
                              [portfolio, "docs/osaka-guide.toon", len(documents["docs/osaka-guide.toon"])],
                              [portfolio, "docs/world-guide.toon", len(documents["docs/world-guide.toon"])]]
    chat = project_pages._chat()
    monkeypatch.setitem(chat._STATE, "base", "")
    origin = f"https://{portfolio}/"
    calls = []

    def fetch(url):
        calls.append(url)
        assert url in {origin + path for path in chat.GUIDE_PATHS}
        return documents[url.removeprefix(origin)].decode()

    for path in chat.GUIDE_PATHS:
        data = documents[path]
        assert index["generated_guides"][path] == {
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "source_commit": "a" * 40,
        }
        assert origin + path in chat.respond("/find " + Path(path).name, index=index)
        for target in (portfolio + "/" + path, origin + path):
            shown = chat.respond("/show " + target, index=index, fetch=fetch)
            assert origin + path in shown and "aaaaaaa" in shown and "`nodes`" in shown
        # An integrity failure must not display a different revision's graph.
        error = chat.respond("/show " + portfolio + "/" + path, index=index,
                             fetch=lambda _: data.decode() + " ")
        assert origin + path in error and "ValueError" in error and "`nodes`" not in error
    calls.clear()
    answer, links = chat._toon_evidence("osaka-guide.toon nodes", index=index, fetch=fetch)
    assert links == [(portfolio + "/docs/osaka-guide.toon", origin + "docs/osaka-guide.toon")]
    assert "nodes" in answer and calls == [origin + "docs/osaka-guide.toon"]
    calls.clear()
    answer, links = chat._toon_evidence("world-guide.toon nodes", index=index, fetch=fetch)
    assert links == [(portfolio + "/docs/world-guide.toon", origin + "docs/world-guide.toon")]
    assert not calls     # bounded /ask returns its source link and size notice instead
    assert answer == chat._say('ask_toon_file_large', file=portfolio + "/docs/world-guide.toon")
    monkeypatch.setitem(chat._STATE, "base", "http://127.0.0.1:8000/media/chat/")
    def preview_fetch(url):
        assert url == "http://127.0.0.1:8000/docs/osaka-guide.toon"
        return documents["docs/osaka-guide.toon"].decode()
    shown = chat.respond("/show " + portfolio + "/docs/osaka-guide.toon", index=index, fetch=preview_fetch)
    assert origin + "docs/osaka-guide.toon" in shown and "`nodes`" in shown
    assert not chat.find(index, ["not-a-guide.toon"])
    chat.respond("/show https://unknown.example/docs/osaka-guide.toon", index=index,
                 fetch=lambda url: pytest.fail(url))
