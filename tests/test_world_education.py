"""Education is an opt-in behavior of the current map, including its persisted contract."""
import copy
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import world as W
import front_page


def spot(spec, identifier):
    return next(node for floor in spec["floors"] for node in floor["spots"] if node["id"] == identifier)


def test_school_has_five_reachable_learning_floors_and_shared_tools_links():
    spec = W.example_data("school")
    world = W.world_validate(spec)
    assert world == W.world_validate(world)
    assert world["id"] == "school" and world["title"] == "Quiz School"
    assert world["tools"]["🏫"]["label"] == world["tools"]["🏫"]["label_en"] == world["title"]
    assert W.WORLD_TEXT["school"] == ("Quiz School",) * len(W.CHROME_LANGS)
    assert front_page._places["school"] == "🏫 Quiz School"
    assert [f["id"] for f in world["floors"]] == ["classroom", "yard", "lab", "library", "computer-lab"]
    assert len([s for f in world["floors"] for s in f["spots"] if s.get("quiz")]) == 8
    assert sum(bool(s.get("item")) for f in world["floors"] for s in f["spots"]) == 14
    assert len(world["floors"][1]["actors"]) == 3
    for floor in world["floors"]:
        if not floor.get("tile"):
            continue
        tile = floor["tile"]
        grid = W.world_blocked(floor["width"], floor["height"], tile, floor["props"])
        start = floor["player"]["x"] // tile, floor["player"]["y"] // tile
        for node in floor["spots"]:
            if not node.get("item"):
                continue
            target = node["x"] // tile, node["y"] // tile
            assert grid[target[1]][target[0]] == "0", node["id"]
            assert tuple(W.world_path(grid, start, target)[-1]) == target, node["id"]
    routes = {card["id"] for card in front_page.PORTAL}
    links = [node["link"] for floor in world["floors"] for node in floor["spots"] if node.get("link")]
    links.extend(world["tools"]["🧰"]["links"])
    tool_links = [link["href"].split("#")[1] for link in links
                  if link["href"].startswith("https://myon-bioinformatics.github.io/tools/#")]
    assert tool_links and all(route in routes for route in tool_links)


@pytest.mark.parametrize("change", [
    lambda s: s.pop("education"),
    lambda s: s["education"].update(floors=["not-a-floor"]),
    lambda s: s["education"].update(floors=["yard"]),
    lambda s: s["education"].update(ranks=["one"]),
    lambda s: spot(s, "lab-flow-chest")["item"].update(need="not-an-item"),
    lambda s: spot(s, "lab-flow-chest")["item"].update(need="lab-flow-chest"),
    lambda s: spot(s, "classroom-teacher")["talk"].update(if_item="classroom-board"),
    lambda s: spot(s, "classroom-teacher")["talk"].update(contact=1),
    lambda s: spot(s, "classroom-teacher")["talk"].update(after_quiz=["no quiz"]),
    lambda s: spot(s, "classroom-chest")["quiz"].update(choices=["one"]),
    lambda s: spot(s, "classroom-chest")["quiz"].update(choices=["a"] * 5),
    lambda s: spot(s, "classroom-chest")["quiz"].update(choices=["duplicate", "duplicate"]),
    lambda s: spot(s, "classroom-chest")["quiz"].update(answer=3),
    lambda s: spot(s, "classroom-chest")["link"].update(href="javascript:alert(1)"),
])
def test_education_rejects_broken_gates_or_unsafe_content(change):
    spec = W.example_data("school")
    change(spec)
    with pytest.raises(ValueError):
        W.world_validate(spec)


@pytest.mark.parametrize("choices", [["はい", "いいえ"], ["a", "b", "c", "d"]])
def test_education_keeps_two_to_four_choices_and_configurable_words(choices):
    spec = W.example_data("school")
    spot(spec, "classroom-chest")["quiz"].update(choices=choices, answer=len(choices) - 1)
    spec["education"].update(title="治安レポート", ranks=[f"rank {i}" for i in range(6)])
    checked = W.world_validate(spec)
    assert spot(checked, "classroom-chest")["quiz"]["answer"] == len(choices) - 1
    assert checked["education"]["title"] == "治安レポート"
    assert checked["education"]["ranks"] == [f"rank {i}" for i in range(6)]


def test_education_fallback_escapes_content_and_does_not_load_combat():
    spec = W.example_data("school")
    question = spot(spec, "classroom-chest")["quiz"]
    question["question"] = '<img src=x onerror=alert(1)>'
    html = W.world_document(spec)
    assert '<img src=x' not in html and '&lt;img src=x' in html
    assert html.count(' data-ui-study data-study-page-size=') == 8
    class QuizContainers(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "div" and "data-world-quiz-id" in attrs:
                self.ids.append(attrs["data-world-quiz-id"])

    containers = QuizContainers()
    containers.feed(html)
    assert len(containers.ids) == len(set(containers.ids)) == 8
    assert html.count('<details data-study-solution>') == 8
    assert 'data-quiz-choice' not in html
    assert 'data-study-grade' in html and 'ui-study-graded' in html
    assert 'bindWorldEducation' in html and 'bindWorldRpg' not in html
    assert 'ui-rpg-hud' not in html and 'ui-rescue-hud' not in html
    assert 'bindWorldEducation' not in W.world_document(W.example_data("world"))
    modules = W.world_game_modules([spec, copy.deepcopy(spec)], "")
    assert modules.count('function bindWorldEducation(') == 1
    assert modules.count('function bindStudy(') == 1
    assert modules.count('function setProgress(') == 1


def test_long_world_and_spot_ids_map_to_bounded_unique_study_ids():
    """PSWB IDs are bounded independently of a World's fragment lengths."""
    spec = {"schema": W.WORLD_SCHEMA, "id": "w" * 32,
            "education": {"floors": ["room"]},
            "floors": [{"id": "room", "label": "Room", "width": 128, "height": 128,
                        "spots": [{"id": "s" * 32, "label": "Q", "x": 64, "y": 64,
                                   "quiz": {"question": "2+2?", "choices": ["3", "4"],
                                            "answer": 1, "explain": "4"}}]}]}
    html = W.world_document(spec)
    assert 'data-world-quiz-id="' + spec["id"] + '-spot-' + 's' * 32 + '"' in html
    assert 'id="ui-study-world-' in html
    assert html.count('function bindStudy(') == 1
    assert 'data-ui-study' not in W.world_document(W.example_data("world"))
