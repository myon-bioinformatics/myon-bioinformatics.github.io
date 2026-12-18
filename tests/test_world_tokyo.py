"""Tokyo content uses the same educational contract as the school, on the existing map."""

from collections import Counter
import copy
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import world as W


def test_generator_loads_world_support_by_path_from_another_directory(tmp_path):
    """Project pages loads scripts by filename without putting their directory on sys.path."""
    script = """
import importlib.util
from pathlib import Path
import sys
spec = importlib.util.spec_from_file_location('portfolio_pages', Path(sys.argv[1]) / 'scripts/project_pages.py')
pages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pages)
world = pages._world()
assert len(world.world_validate(world.example_data('school'))['floors']) == 5
assert '治安レポート' in world.world_document(world.example_data('cities'))
"""
    result = subprocess.run([sys.executable, "-I", "-c", script, str(Path(__file__).resolve().parents[1])],
                            cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


def test_tokyo_is_written_once_in_the_cities_manuscript_and_each_read_is_its_own_copy():
    """🗼 The points, their talk and the three actors are one floor of docs/world-cities.md; a caller's change stays its own."""
    place = W.manuscript_world("cities")["floors"][0]["place"]
    assert len(place["points"]) == 21 and all(isinstance(p["lat"], float) and isinstance(p["lon"], float) for p in place["points"])
    assert [actor["id"] for actor in place["actors"]] == ["patrol-car", "patrol-dog", "city-train"]
    first = W.example_data("cities")
    first["floors"][0]["place"]["points"][0]["talk"]["lines"][0] = "changed by a caller"
    first["floors"][0]["place"]["actors"][0]["talk"]["lines"].clear()
    again = W.example_data("cities")["floors"][0]["place"]
    assert again["points"][0]["talk"]["lines"][0] != "changed by a caller" and again["actors"][0]["talk"]["lines"]


def test_tokyo_retains_all_five_keyed_cases_and_stable_progress_ids():
    cities = W.world_validate(W.example_data("cities"))
    tokyo = next(floor for floor in cities["floors"] if floor["id"] == "tokyo")
    nodes = {node["id"]: node for node in tokyo["spots"]}
    items = {ident: node["item"] for ident, node in nodes.items() if "item" in node}
    quizzes = {ident: node["quiz"] for ident, node in nodes.items() if "quiz" in node}
    assert Counter(item["kind"] for item in items.values()) == {"drop": 8, "chest": 5, "take": 1}
    assert {ident: item["need"] for ident, item in items.items() if item["kind"] == "chest"} == {
        "tokyo-otemachi": "tokyo-takebashi",
        "tokyo-nijubashimae": "tokyo-yurakucho",
        "tokyo-ginza": "tokyo-yaesu-n",
        "tokyo-nihombashi": "tokyo-shin-nihombashi",
        "tokyo-kanda": "tokyo-hibiya",
    }
    assert set(quizzes) == {ident for ident, item in items.items() if item["kind"] == "chest"}
    for ident, item in items.items():
        if item.get("need"):
            assert items[item["need"]]["kind"] == "drop", ident
    assert len(quizzes["tokyo-kanda"]["choices"]) == 4
    assert all(2 <= len(quiz["choices"]) <= 4 and 0 <= quiz["answer"] < len(quiz["choices"])
               and quiz["hint"] and quiz["explain"] for quiz in quizzes.values())
    assert sum(item["xp"] for item in items.values()) + sum(quiz["xp"] for quiz in quizzes.values()) == 730
    assert {actor["id"] for actor in tokyo["actors"]} == {"patrol-car", "patrol-dog", "city-train"}
    assert W.world_validate(cities) == cities


def test_tokyo_profile_stays_inside_tokyo_and_preserves_the_other_games():
    cities = W.world_validate(W.example_data("cities"))
    assert {key: cities["education"][key] for key in ("floors", "title")} == {"floors": ["tokyo"], "title": "治安レポート"}
    assert cities["rpg"]["floors"] == ["london"]
    assert cities["rescue"]["floor"] == "paris"
    assert cities["detective"]["floor"] == "osaka"
    assert len(cities["education"]["ranks"]) == 6
    for floor in cities["floors"]:
        if floor["id"] != "tokyo":
            assert not any("quiz" in node or "talk" in node for node in floor["spots"] + floor["actors"])


def test_tokyo_tool_links_work_in_standalone_and_embedded_worlds():
    import project_pages as pages
    import pysaiyanweboo as ui

    class Destinations(HTMLParser):
        def __init__(self):
            super().__init__()
            self.links, self.ids = set(), set()

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if "id" in attrs:
                self.ids.add(attrs["id"])
            if tag == "a" and "href" in attrs:
                self.links.add(attrs["href"])

    tools = "https://myon-bioinformatics.github.io/tools/"
    tokyo = W.world_validate(W.example_data("cities"))["floors"][0]
    links = {node["id"]: node["link"]["href"] for node in tokyo["spots"] if "link" in node}
    assert links["tokyo-hibiya"] == tools + "#chat"
    assert links["tokyo-kyobashi"] == tools + "#motion"
    assert links["tokyo-marunouchi-c"] == "#cities-spot-tokyo-marunouchi-c"
    for name in ("school", "cities"):
        standalone = Destinations()
        standalone.feed(W.world_document(W.example_data(name)))
        assert tools + "#chat" in standalone.links
        assert not any(href.startswith("/tools/") for href in standalone.links)
        assert all(href[1:] in standalone.ids for href in standalone.links if href.startswith("#"))

    embedded = Destinations()
    embedded.feed(pages.world_page(ui))
    routes = {place["href"].partition("#")[2] for place in pages.tools_places()}
    assert {"chat", "motion", "home"} <= routes | {"home"}
    assert {"#chat", "#motion", "#home"} <= embedded.links
    assert not any(href.startswith(tools) for href in embedded.links)
