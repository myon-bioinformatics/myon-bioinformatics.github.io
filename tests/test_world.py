"""🌍 Worlds (scripts/world.py): the classroom, motion, real places and the shared board (browser behaviour: ``tests/world_browser.py``)."""

import copy
import json
import math
import os
import random
import re
import subprocess
import sys
import shutil
import unittest
from pathlib import Path

import pytest

import pysaiyanweboo as ui
from pswlib import chrome as psw_chrome
from pswlib import coordinates

ROOT = Path(__file__).resolve().parents[1]


from scripts.cli_support import cli_args


run_cli = cli_args.run_cli

sys.path.insert(0, str(ROOT / "scripts"))
import world as W  # noqa: E402  (scripts/world.py: the engine and the specs)


def node26():
    """An existing Node 26 or newer, else None (the fleet's one lookup: ``$NODE``, then PATH); nothing is installed."""
    return cli_args.load_vendored("portfolio_fleet_check", ROOT / "vendor/fleet_check.py").node()


def node_js(source, *argv, timeout=60):
    """Run ``source`` (an ES module kept as a string here) in Node 26+, PySaiyanWeBoo's modules written beside it under ./js/."""
    from pswlib import sources as psw_sources
    import tempfile
    with tempfile.TemporaryDirectory(prefix="world-node-") as tmp:
        psw_sources.write_js(tmp)
        script = Path(tmp) / "check.mjs"
        script.write_text('import {createRequire} from "node:module";const require=createRequire(import.meta.url);'
                          f"const REPO={json.dumps(str(ROOT))};\n" + source, encoding="utf-8")
        done = cli_args.run_node(script, *argv, timeout=timeout)
    if done.returncode != 0:
        raise AssertionError(f"node exited with {done.returncode}\n{done.stderr}")
    return done


def node_value(source, expression, data=None, *, timeout=60):
    """The JSON value of ``expression`` in Node after ``source``, with ``data`` bound to ``data``."""
    script = f"{source}\nconst data={json.dumps(data, ensure_ascii=False)};\nconsole.log(JSON.stringify({expression}));"
    return json.loads(node_js(script, timeout=timeout).stdout)


def world_js():
    """world.js without ``bindWorlds();``: its inner functions (gridRoute, motionSample, ...) for node_value and node_js."""
    return W.WORLD_JS.removesuffix("bindWorlds();\n")


# ═══ 🏫 classroom ═════════════════════════════════════════════════════════════════════════════════════════
# School world: the walking grid oracle, validation, the classroom generator, the emitted HTML, and Node parity.
#
# Browser behaviour (picker, keys, pad, taps, collisions) is in tests/integration/worlds_browser.py.


GRID = ["00000",
        "01110",
        "00010",
        "01000",
        "00000"]


def classroom(**kw):
    return W.world_validate({"schema": W.WORLD_SCHEMA, "id": "school", "floors": [W.classroom_floor(**kw)]})["floors"][0]


def test_world_prop_catalogue_is_the_authored_walking_and_appearance_table():
    from scripts.cli_support import toon

    source = (ROOT / "docs/world-classroom.md").read_text(encoding="utf-8")
    props, ground, look = W.world_prop_catalogue(source)
    assert props == W.WORLD_PROPS and ground == W.WORLD_GROUND and look == W.WORLD_LOOK
    assert W.world_blocked(32, 32, 32, [{"kind": kind, "x": 0, "y": 0, "w": 32, "h": 32}
                                       for kind in ("water", "bridge")]) == ["0"]
    assert props["desk"] is True and "desk" not in look
    assert look["castle"][1:] == ("🏰", True)
    # Only the TOON row defines a kind: no separate Python registry to update.
    changed = {"props": [{"kind": "test-kind", "blocks": False, "opens": True,
                          "colour": "#112233", "glyph": "🌱", "once": False}]}
    assert W.world_prop_catalogue("\n".join(("```toon", toon.dump_toon(changed).rstrip(), "```"))) == (
        {"test-kind": False}, frozenset({"test-kind"}), {"test-kind": ("#112233", "🌱", False)})


def test_world_prop_catalogue_is_native_in_the_site_archive():
    from scripts.cli_support import rich_markdown as rich

    path = "docs/world-classroom.md"
    assert (path, "markdown") in rich.site_archive_paths(ROOT)
    source = (ROOT / path).read_bytes().decode("utf-8")
    document = rich.site_toon_document(source)
    assert rich.site_toon_text(document) == source
    native, = [part for page in document["pages"] for part in page["parts"]
               if part["kind"] == "toon" and "props" in part["value"]]
    rows = native["value"]["props"]
    assert len(rows) == len(W.WORLD_PROPS) == 23
    before = W.world_prop_catalogue(source)
    grass = next(row for row in rows if row["kind"] == "grass")
    grass["colour"] = "#112233"
    after = W.world_prop_catalogue(rich.site_toon_text(document))
    assert after[:2] == before[:2]
    assert after[2] == {**before[2], "grass": ("#112233", "", False)}
    assert (ROOT / path).read_bytes() == source.encode("utf-8")


@pytest.mark.parametrize("change", [
    {"kind": "INVALID"}, {"blocks": 1}, {"opens": "false"}, {"opens": True, "blocks": True},
    {"colour": "red"}, {"glyph": "<tag>"}, {"once": 0}, {"once": True, "glyph": ""},
    {"once": "", "colour": "#112233"}, {"extra": True},
])
def test_world_prop_catalogue_refuses_bad_rows(change):
    from scripts.cli_support import toon

    row = {"kind": "test-kind", "blocks": False, "opens": False,
           "colour": "#112233", "glyph": "🌱", "once": False}
    manuscript = "```toon\n" + toon.dump_toon({"props": [{**row, **change}]}) + "```"
    with pytest.raises(ValueError):
        W.world_prop_catalogue(manuscript)


def test_world_prop_catalogue_ignores_literal_toon_examples_in_the_manuscript():
    from scripts.cli_support import toon

    source = (ROOT / "docs/world-classroom.md").read_text(encoding="utf-8")
    row = {"kind": "example", "blocks": False, "opens": False, "colour": "", "glyph": "", "once": ""}
    notation = "```toon\n" + toon.dump_toon({"props": [row]}) + "```"
    example = "\n````markdown\n" + notation + "\n````\n"
    expected = W.world_prop_catalogue(source)
    assert W.world_prop_catalogue(source + example) == expected
    assert W.world_prop_catalogue(example + source) == expected
    with pytest.raises(ValueError, match="not 2"):
        W.world_prop_catalogue(source + "\n" + notation + "\n" + example)
    with pytest.raises(ValueError, match="not 0"):
        W.world_prop_catalogue(example)


def test_world_prop_catalogue_refuses_missing_duplicate_or_multiple_tables():
    from scripts.cli_support import toon

    row = {"kind": "test-kind", "blocks": False, "opens": False, "colour": "", "glyph": "", "once": ""}
    one = "```toon\n" + toon.dump_toon({"props": [row]}) + "```"
    for manuscript in ("none", one + "\n" + one,
                       "```toon\n" + toon.dump_toon({"props": [row, row]}) + "```",
                       "```toon\n" + toon.dump_toon({"props": []}) + "```"):
        with pytest.raises(ValueError):
            W.world_prop_catalogue(manuscript)


def test_path_is_shortest_and_avoids_solid_tiles():
    path = W.world_path(GRID, [0, 0], [4, 4])
    assert path[0] == [0, 0] and path[-1] == [4, 4] and len(path) == 9
    assert all(GRID[y][x] == "0" for x, y in path)
    assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(path, path[1:]))
    assert W.world_path(GRID, [3, 3], [3, 3]) == [[3, 3]]
    assert W.world_path(GRID, [0, 0], [0, 0]) == [[0, 0]]


def test_solid_or_cut_off_or_outside_goal_ends_at_the_nearest_reachable_tile():
    assert W.world_path(GRID, [0, 0], [2, 1])[-1] == [2, 0]                # solid goal: the first nearest tile in search order
    walled = ["0100", "0100", "0100"]
    assert W.world_path(walled, [0, 0], [3, 1])[-1] == [0, 1]              # the other side is cut off: nearest on this side
    assert W.world_path(GRID, [0, 0], [-9, 99])[-1] == [0, 4]              # outside clamps into the grid
    assert W.world_path(["1"], [0, 0], [0, 0]) == [[0, 0]]                 # the start always counts as free


def test_route_points_end_at_the_target_when_reachable_and_at_a_tile_centre_otherwise():
    blocked = ["00000", "01110", "00000"]
    points = W.world_route_points(blocked, 32, [16, 16], [144, 80])        # reachable: ends exactly at the tapped point
    assert points[0] == [16, 16] and points[-1] == [144, 80]
    assert points[1] in ([48, 16], [16, 48])                                # around the block, through tile centres
    assert all(blocked[int(y // 32)][int(x // 32)] == "0" for x, y in points)
    points = W.world_route_points(blocked, 32, [16, 16], [80, 48])         # a solid tile: ends at a free neighbour's centre
    assert points[-1] in ([80, 16], [80, 80]) and blocked[int(points[-1][1] // 32)][int(points[-1][0] // 32)] == "0"
    assert W.world_route_points(blocked, 32, [20, 20], [20, 20]) == [[20, 20], [20, 20]]


def test_route_is_constant_speed_and_stays_on_free_tiles():
    floor = classroom()
    blocked = W.world_blocked(floor["width"], floor["height"], floor["tile"], floor["props"])
    rng = random.Random(7)
    free = [(x, y) for y, row in enumerate(blocked) for x, v in enumerate(row) if v == "0"]
    for _ in range(60):
        (ax, ay), (bx, by) = rng.sample(free, 2)
        a = [ax * 32 + rng.uniform(1, 31), ay * 32 + rng.uniform(1, 31)]
        b = [bx * 32 + rng.uniform(1, 31), by * 32 + rng.uniform(1, 31)]
        points = W.world_route_points(blocked, 32, a, b)
        route = W.world_route(points, at=2, speed=96, width=floor["width"], height=floor["height"])
        length = sum(math.dist(p, q) for p, q in zip(points, points[1:]))
        end = route[-1]["at"] + route[-1]["duration"]
        assert end - 2 == pytest.approx(length / 96)
        assert W.world_route_sample(route, 2) == pytest.approx(a)
        assert W.world_route_sample(route, 1e9) == pytest.approx(b)
        for i in range(int((end - 2) / .05) + 1):
            x, y = W.world_route_sample(route, 2 + i * .05)
            assert blocked[int(y // 32)][int(x // 32)] == "0", (a, b, x, y)
        # retargeting samples the old route first, then starts a new one from there
        here = W.world_route_sample(route, 2 + (end - 2) / 2)
        assert W.world_route(W.world_route_points(blocked, 32, here, a), at=5, speed=96)[0]["from"] == pytest.approx(here)


def test_a_route_with_nowhere_to_go_is_one_still_segment():
    route = W.world_route([[10, 20]], at=3, speed=50)
    assert len(route) == 1 and route[0]["duration"] == 0
    assert W.world_route_sample(route, 0) == [10, 20] and W.world_route_sample(route, 9) == [10, 20]


@pytest.mark.parametrize("rows,groups,per_group,tile", [(1, 1, 1, 16), (4, 3, 2, 32), (8, 6, 4, 32), (3, 2, 3, 64), (5, 4, 1, 128)])
def test_classroom_generator_is_valid_aligned_and_fully_walkable(rows, groups, per_group, tile):
    floor = classroom(rows=rows, groups=groups, per_group=per_group, tile=tile)
    blocked = W.world_blocked(floor["width"], floor["height"], tile, floor["props"])
    assert floor["width"] % tile == 0 and floor["height"] % tile == 0 and tile % 8 == 0
    desks = [p for p in floor["props"] if p["kind"] == "desk"]
    chairs = [p for p in floor["props"] if p["kind"] == "chair"]
    assert len(chairs) == rows * groups * per_group and len(desks) == len(chairs) + 1   # one chair per student desk, plus the teacher's desk
    start = [floor["player"]["x"] // tile, floor["player"]["y"] // tile]
    seen = {tuple(start)}
    frontier = [tuple(start)]
    for x, y in frontier:                                                    # every free tile can be reached from the door
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if 0 <= n[0] < len(blocked[0]) and 0 <= n[1] < len(blocked) and blocked[n[1]][n[0]] == "0" and n not in seen:
                seen.add(n)
                frontier.append(n)
    free = {(x, y) for y, row in enumerate(blocked) for x, v in enumerate(row) if v == "0"}
    assert seen == free
    assert all((c["x"] // tile, c["y"] // tile) in free for c in chairs)


def test_default_classroom_sizes_are_multiples_of_eight():
    floor = classroom()
    numbers = [floor["width"], floor["height"], floor["tile"], floor["player"]["x"] - 16, floor["player"]["y"] - 16]
    for p in floor["props"]:
        numbers += [p["x"], p["y"], p["w"], p["h"]]
    assert all(n % 8 == 0 for n in numbers)


def test_a_world_without_a_grid_or_avatars_has_none_of_their_markup():
    value = W.world_validate(W.example_data("world"))
    assert "avatars" not in value and all("tile" not in f and "props" not in f for f in value["floors"])
    html = W.world_html(W.example_data("world"))
    for marker in ("ui-prop", "data-blocked", "data-grid", "ui-world-pick", " data-me ", "ui-world-grid-only"):
        assert marker not in html


def test_school_html_has_props_grid_and_picker_and_escapes_text():
    school = W.example_data("school")
    school["floors"][0]["spots"][0]["label"] = "<b>黒板</b>"
    html = W.world_html(school)
    assert html.count('class="ui-prop"') == sum(len(f.get("props", [])) for f in W.world_validate(school)["floors"])
    assert 'data-grid' in html and 'ui-world-dpad' not in html and 'data-step' not in html and 'data-me' in html and 'data-pick-open' in html
    assert html.count('data-emoji="') == len(school["avatars"]) and 'name="emoji"' in html and 'maxlength="32"' in html
    assert "<b>黒板</b>" not in html and "&lt;b&gt;" in html
    rows = html.split('data-blocked="')[1].split('"')[0].split(",")
    floor = W.world_validate(school)["floors"][0]
    assert len(rows) == floor["height"] // floor["tile"] and all(len(r) == floor["width"] // floor["tile"] for r in rows)
    assert set("".join(rows)) <= {"0", "1"}
    assert 'hidden' in html.split('class="ui-world-pick"')[1].split(">")[0]       # opened by the script only
    assert "[data-kind=desk]" in W.world_css(school) and "[data-kind=desk]" not in W.world_css(school, base=False)


@pytest.mark.parametrize("change", [
    lambda f: f.update(tile=12),                                              # not a multiple of 8
    lambda f: f.update(tile=7),
    lambda f: f.update(tile=48),                                              # does not divide the floor
    lambda f: f.update(tile=True),
    lambda f: f["props"].append({"kind": "sofa", "x": 0, "y": 0, "w": 32, "h": 32}),
    lambda f: f["props"].append({"kind": "desk", "x": 8, "y": 0, "w": 32, "h": 32}),   # off the tiles
    lambda f: f["props"].append({"kind": "desk", "x": 352, "y": 0, "w": 64, "h": 32}),  # outside the floor
    lambda f: f["props"].append({"kind": "desk", "x": 0, "y": 0, "w": 0, "h": 32}),
    lambda f: f["props"].append({"kind": "desk", "x": 0, "y": 0, "w": 32}),
    lambda f: f["props"].append({"kind": ["desk"], "x": 0, "y": 0, "w": 32, "h": 32}),
    lambda f: f.update(props=f["props"] * 11),                                 # too many
    lambda f: f["player"].update(x=80, y=176),                                # starts on a desk
    lambda f: f.update(extra=1),
])
def test_floor_validation_refuses(change):
    floor = W.classroom_floor()
    change(floor)
    with pytest.raises(ValueError):
        W.world_validate({"schema": W.WORLD_SCHEMA, "floors": [floor]})


def test_props_need_a_tile_grid_and_avatars_are_bounded():
    floor = W.classroom_floor()
    del floor["tile"]
    with pytest.raises(ValueError):
        W.world_validate({"schema": W.WORLD_SCHEMA, "floors": [floor]})
    base = {"schema": W.WORLD_SCHEMA, "floors": [W.classroom_floor()]}
    for bad in (["🙂", "🙂"], ["a", "a"], [f"{chr(0x1f600 + i)}" for i in range(25)], "🙂", [1], [""], ["x" * 17], [" a"], ["a "], ["a\nb"],
                ["a\u202eb"], ["a\u2028b"], ["\u3000a"]):
        with pytest.raises(ValueError):
            W.world_validate({**base, "avatars": bad})
    mixed = ["🙂", "A", "先生", "🐱たろう", "a b", "👨‍👩‍👧‍👦", "x" * 16, "<b>"]       # emoji, text or both: any one label
    assert W.world_validate({**base, "avatars": mixed})["avatars"] == mixed
    html = W.world_html({**base, "avatars": mixed})
    assert 'data-emoji="先生"' in html and 'data-emoji="&lt;b&gt;"' in html and 'data-emoji="<b>"' not in html
    floor = W.classroom_floor()
    floor["player"] = {**floor["player"], "emoji": "ねこ"}
    assert W.world_validate({**base, "floors": [floor]})["floors"][0]["player"]["emoji"] == "ねこ"
    for bad in ({"rows": 0}, {"groups": 7}, {"per_group": 5}, {"tile": 12}, {"tile": 8}):
        with pytest.raises(ValueError):
            W.classroom_floor(**bad)


def test_validation_is_idempotent_for_the_school_example():
    once = W.world_validate(W.example_data("school"))
    assert W.world_validate(once) == once


def _node26():
    return node26() or pytest.skip('existing Node 26+ required; no installation')


def test_node26_grid_route_matches_python_oracle():
    _node26()
    floor = classroom()
    blocked = W.world_blocked(floor["width"], floor["height"], floor["tile"], floor["props"])
    rng = random.Random(11)
    routes = [[[rng.uniform(-40, 420), rng.uniform(-40, 560)], [rng.uniform(-40, 420), rng.uniform(-40, 560)]] for _ in range(150)]
    routes += [[[16, 16], [16, 16]], [[176, 496], [80, 176]], [[176, 496], [80, 272]], [[0, 0], [383.9, 511.9]]]
    cases = [[GRID, 32, [10, 10], [140, 140]], [GRID, 32, [10, 10], [80, 48]], [["1"], 32, [5, 5], [20, 20]]]
    cases += [[blocked, 32, a, b] for a, b in routes]
    glyphs = ["🐱", " 🦖x ", "先生", "A", "", "   ", "x" * 16, "x" * 17, "a\nb", "a\u202eb", "a\u2028b", "🐱たろう", "👨‍👩‍👧‍👦", "a b", "\u3000a\u3000"]
    result = node_value(world_js(), '{routes:data.cases.map(([r,t,a,b])=>gridRoute(r,t,a,b)),'
                        'samples:data.cases.map(([r,t,a,b])=>{const route=motionRoute(gridRoute(r,t,a,b),2,96,384,512);return [0,0.4,1,2.5,7,1e6].map(x=>routeSample(route,2+x))}),'
                        'glyphs:data.glyphs.map(cleanAvatar)}', {'cases': cases, 'glyphs': glyphs})
    for (rows, tile, a, b), actual, samples in zip(cases, result['routes'], result['samples']):
        expected = W.world_route_points(rows, tile, a, b)
        assert len(actual) == len(expected)
        for got, want in zip(actual, expected):
            assert got == pytest.approx(want, abs=1e-9)
        route = W.world_route(expected, at=2, speed=96, width=384, height=512)
        for t, point in zip([0, 0.4, 1, 2.5, 7, 1e6], samples):
            assert point == pytest.approx(W.world_route_sample(route, 2 + t), abs=1e-9)
    assert result['glyphs'] == ['🐱', '🦖x', '先生', 'A', None, None, 'x' * 16, None, None, None, None, '🐱たろう', '👨‍👩‍👧‍👦', 'a b', 'a']
    for text in glyphs:                                                  # the page and the oracle accept the same labels
        try:
            W._world_avatar(text.strip())
            ok = True
        except ValueError:
            ok = False
        assert ok == (result['glyphs'][glyphs.index(text)] is not None), text


def test_direction_is_the_arrow_from_the_first_point_to_the_second():
    here = [100, 100]
    assert [W.world_direction(here, p) for p in ([200, 100], [200, 200], [100, 200], [0, 200], [0, 100], [0, 0], [100, 0], [200, 0])] == \
        ["➡️", "↘️", "⬇️", "↙️", "⬅️", "↖️", "⬆️", "↗️"]                         # screen y grows downward: a target below is ⬇️
    assert W.world_direction(here, [104, 96]) == W.WORLD_HERE == "📍"       # both axes within eps (8)
    assert W.world_direction(here, [104, 96], eps=0) == "↗️" and W.world_direction(here, [100, 100], eps=0) == "📍"
    assert W.world_direction([0, 0], [240, 99]) == "➡️" and W.world_direction([0, 0], [240, 101]) == "↘️"      # the 5/12 slope edge
    assert W.world_direction([5, 5], [5, 5]) == "📍"
    for a, b in ((here, [180, 7]), (here, [3, 250]), ([9, 8], [90, 100])):    # swapping the points turns the arrow around
        turned = {"➡️": "⬅️", "↘️": "↖️", "⬇️": "⬆️", "↙️": "↗️", "⬅️": "➡️", "↖️": "↘️", "⬆️": "⬇️", "↗️": "↙️"}
        assert W.world_direction(b, a) == turned[W.world_direction(a, b)]


def test_points_come_from_the_centre_or_an_edge_of_each_object():
    desk = {"x": 64, "y": 32, "w": 96, "h": 32}
    assert W.world_point(desk) == (112, 48) and W.world_point(desk, "center") == (112, 48)
    assert [W.world_point(desk, at) for at in ("left", "right", "top", "bottom")] == [(64, 48), (160, 48), (112, 32), (112, 64)]
    assert [W.world_point((0, 0, 8, 8), at) for at in ("top-left", "top-right", "bottom-left", "bottom-right")] == [(0, 0), (8, 0), (0, 8), (8, 8)]
    assert W.world_point((50, 60, 0, 0)) == (50, 60)                          # a spot or a person: a rect with no size
    with pytest.raises(ValueError):
        W.world_point(desk, "middle")
    # a chair centred under the desk: its top edge meets the desk's bottom edge (here), and from the chair's centre the desk is straight up
    chair = (96, 64, 32, 32)
    assert W.world_direction(W.world_point(chair, "top"), W.world_point(desk, "bottom"), eps=0) == "📍"
    assert W.world_direction(W.world_point(chair), W.world_point(desk)) == "⬆️"


def test_node26_direction_matches_python_oracle():
    _node26()
    rng = random.Random(23)
    cases = [[[rng.randint(-300, 300), rng.randint(-300, 300)], [rng.randint(-300, 300), rng.randint(-300, 300)], rng.choice([0, 8, 16, 32])] for _ in range(400)]
    cases += [[[rng.uniform(-300, 300), rng.uniform(-300, 300)], [rng.uniform(-300, 300), rng.uniform(-300, 300)], rng.choice([0.5, 8, 24])] for _ in range(400)]
    cases += [[[0, 0], [240, 99], 8], [[0, 0], [240, 101], 8], [[0, 0], [99, 240], 8], [[0, 0], [101, 240], 8], [[3, 3], [3, 3], 0], [[0, 0], [8, 8], 8], [[0, 0], [9, 8], 8]]
    got = node_value(world_js(), 'data.map(([a,b,e])=>direction(a,b,e))', cases)
    assert got == [W.world_direction(a, b, e) for a, b, e in cases]
    assert {"➡️", "↘️", "⬇️", "↙️", "⬅️", "↖️", "⬆️", "↗️", "📍"} == set(got)


def _world(**extra):
    spec = W.example_data("school")
    spec.pop("tools", None)
    return {**spec, **extra}


def test_tools_map_an_emoji_to_one_feature_and_are_checked():
    world = W.world_validate(_world(tools={"🏫": {"label": "学校", "body": "ここは学校です。"}, "🛝": {"floor": "yard", "slot": "side"},
                                            "🗺️": {"label": "地図", "label_en": "Map", "spots": ["classroom-board", "flowers"]}}))
    assert list(world["tools"]) == ["🏫", "🛝", "🗺️"]
    assert world["tools"]["🛝"] == {"label": "🛝", "label_en": "🛝", "slot": "side", "floor": "yard"}       # the emoji is the default name
    assert world["tools"]["🗺️"]["spots"] == ["classroom-board", "flowers"] and world["tools"]["🏫"]["slot"] == "head"
    assert W.world_validate(world) == world                                                              # the expanded form is ordinary data
    assert "tools" not in W.world_validate(_world())
    bad = [{"🏠": {"body": "x"}}, {"⚙️": {"body": "x"}}, {"🌐": {"body": "x"}}, {"a": {"body": "x"}},                # the page's own icons; plain ASCII
           {"🏫": {}}, {"🏫": {"body": "x", "floor": "yard"}}, {"🏫": {"floor": "roof"}}, {"🏫": {"spots": []}}, {"🏫": {"spots": ["nope"]}},
           {"🏫": {"body": "x", "slot": "top"}}, {"🏫": {"body": "x", "icon": "y"}}, {"🏫": "x"}, {f"{chr(0x1F600 + i)}": {"body": "x"} for i in range(9)}]
    bad += [{glyph: {"body": "x"}} for glyph in ("🛖", "🕹️", "⁝", "📍")]
    bad += [{"🗺️": {"body": "first"}, "🗺": {"body": "second"}},
            {"🗺︎": {"body": "first"}, "🗺️": {"body": "second"}}]
    for tools in bad:
        with pytest.raises(ValueError):
            W.world_validate(_world(tools=tools))
    with pytest.raises(ValueError):
        W.world_validate({"schema": W.WORLD_SCHEMA, "shots": [{"id": "a", "label": "a", "title": "a"}], "tools": {"🏫": {"body": "x"}}})
    with pytest.raises(ValueError):
        W.world_validate(_world(shell=True))


def test_a_shell_world_is_icons_in_a_header_a_side_and_a_footer():
    html = W.world_html(_world(tools={"🗺️": {"label": "地図", "label_en": "Map", "spots": ["classroom-board", "flowers"]},
                                       "🏫": {"label": "学校", "body": "ここは学校です。"}, "🛝": {"label": "校庭", "floor": "yard", "slot": "side"}}))
    head = html[html.index('<header class="ui-world-head">'):html.index("</header>")]
    side = html[html.index('<div class="ui-world-side">'):html.index('<footer class="ui-world-foot">')]
    assert [m for m in ("🛖", "🗺️", "🏫", "⭐", "🕹️") if m in head] == ["🛖", "🗺️", "🏫", "⭐", "🕹️"] and head.index("🛖") < head.index("🗺️") < head.index("⭐") < head.index("🕹️")   # 🛖 🕹️ are the world's own; 🏠 ⚙️ stay the site header's (docs/icons.md)
    assert W.registered_icon("site.places") in side and "⁝" in side and "🛝" in side and 'for="school-floor-yard"' in side and "🛗" in html[html.index("<footer"):]
    assert 'aria-label="ホーム" title="ホーム" data-t="home"' in head and 'aria-label="地図" title="地図" data-labels="{&quot;ja&quot;:&quot;地図&quot;,&quot;en&quot;:&quot;Map&quot;}"' in head
    assert "<select data-lang" in head and head.count("<option ") == 11 + 3 and "<select data-names-pick" in head and "data-pick-open" in head and "data-pick-open" in head and 'ui-world-pause"' in head and " data-me " in side         # global in the header, local in the side
    assert 'ui-world-pause"' not in side and "data-pick-open" not in side
    assert '<a href="#school-spot-flowers" data-x="480" data-y="96" data-floor="yard">' in html                                  # a place on another floor shows 🛗, not an arrow
    assert html.count("ui-world-star") >= 5 and 'class="ui-world-rows ui-world-favs"' in head
    from html.parser import HTMLParser
    class Stars(HTMLParser):
        def __init__(self):
            super().__init__()
            self.rows = []
        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "button" and a.get("class") == "ui-world-star":
                self.rows.append(a)
    stars = Stars()
    stars.feed(html)
    expected = [spot["label"] for floor in W.world_validate(_world())["floors"] for spot in floor["spots"]]
    assert [a["data-label-target"] for a in stars.rows] == expected
    assert [a["aria-label"] for a in stars.rows] == ["お気に入り：" + name for name in expected]
    assert all(a["title"] == a["aria-label"] and a["aria-pressed"] == "false" for a in stars.rows)
    escaped = Stars()
    escaped.feed('<button class="ui-world-star" ' + W._wt("star", target='A & "B"') + '>☆</button>')
    assert escaped.rows[0]["data-label-target"] == 'A & "B"'
    assert escaped.rows[0]["aria-label"] == 'お気に入り：A & "B"'
    assert "✖️" in html   and ">Close<" not in html and "ほかの絵文字・文字 <input" not in html                                   # icons, with the words in aria-label
    assert 'data-grid data-shell' in html and ' data-shell' in html


def test_a_world_without_a_grid_has_the_same_layout():
    spot = {"id": "s", "x": 8, "y": 8, "label": "S"}
    cat = {"schema": W.WORLD_SCHEMA, "tools": {"💡": {"label": "ヒント", "body": "押すと詳しく出ます。"}}, "floors": [
        {"id": f, "label": f, "width": 128, "height": 128, "spots": [{**spot, "id": f"s{f}"}]} for f in ("f1", "f2")]}
    html = W.world_html(cat)
    assert " data-shell" in html and "ui-world-head" in html and "data-grid" not in html and " data-me " not in html and "💡" in html
    assert 'class="ui-world-goto"' in html and 'data-floor="f1"' in html and 'data-floor="f2"' in html
    one = W.world_html({**cat, "floors": cat["floors"][:1]})
    assert "ui-world-head" in one and "ui-world-foot" not in one                                                 # one floor: nowhere to move, no 🛗
    css = W.world_css(cat)
    assert '.ui-world-spots[data-floor="f1"]{display:block}' in css


def test_a_floor_can_ask_for_a_classroom_in_plain_json():
    params = {"rows": 3, "groups": 2, "per_group": 3, "tile": 32}
    world = {"schema": W.WORLD_SCHEMA, "avatars": ["🙂"], "floors": [{"id": "room", "label": "教室A", "classroom": params}]}
    floor = W.world_validate(world)["floors"][0]
    built = W.world_validate({"schema": W.WORLD_SCHEMA, "floors": [W.classroom_floor(**params, id="room", label="教室A")]})["floors"][0]
    assert floor == built and "classroom" not in floor
    assert W.world_validate(W.world_validate(world)) == W.world_validate(world)            # the expanded form is ordinary data
    default = W.world_validate({"schema": W.WORLD_SCHEMA, "floors": [{"classroom": {}}]})["floors"][0]
    assert default["id"] == "classroom" and default["label"] == "教室" and default["tile"] == 32


def test_classroom_floor_keeps_what_is_given_beside_it_and_mixes_with_ordinary_floors():
    spot = {"id": "clock", "x": 192, "y": 64, "label": "時計", "body": "あと5分"}
    mixed = {"schema": W.WORLD_SCHEMA, "floors": [
        {"id": "room", "label": "教室", "classroom": {}, "spots": [spot], "player": {"emoji": "🐱", "x": 176, "y": 496, "speed": 64}},
        {"id": "yard", "label": "校庭", "width": 128, "height": 128, "spots": [{"id": "bar", "x": 64, "y": 64, "label": "鉄棒", "body": "-"}]}]}
    room, yard = W.world_validate(mixed)["floors"]
    assert [s["id"] for s in room["spots"]] == ["clock"] and room["player"]["emoji"] == "🐱" and room["player"]["speed"] == 64
    assert room["props"] and "tile" not in yard and "props" not in yard


@pytest.mark.parametrize("floor", [
    {"id": "r", "label": "x", "classroom": {"rows": 0}},
    {"id": "r", "label": "x", "classroom": {"tile": 12}},
    {"id": "r", "label": "x", "classroom": {"depth": 3}},
    {"id": "r", "label": "x", "classroom": "big"},
    {"id": "r", "label": "x", "classroom": [4, 3]},
    {"id": "r", "label": "x", "classroom": {}, "width": 640},                 # sizes come from the generator
    {"id": "r", "label": "x", "classroom": {}, "props": []},
    {"id": 7, "label": "x", "classroom": {}},
    {"id": "R!", "label": "x", "classroom": {}},
    {"id": "r", "label": ["x"], "classroom": {}},
    {"id": "r", "label": "x", "classroom": {"rows": True}},
])
def test_classroom_directive_refuses_bad_data(floor):
    with pytest.raises(ValueError):
        W.world_validate({"schema": W.WORLD_SCHEMA, "floors": [floor]})


ONE_LINER = {"schema": W.WORLD_SCHEMA, "avatars": ["🙂", "🐱"], "floors": [{"id": "room", "label": "教室", "classroom": {"rows": 5, "groups": 3}}]}


def _cli(*args, stdin):
    return subprocess.run([sys.executable, "scripts/world.py", *args], input=stdin.encode("utf-8"), capture_output=True, cwd=ROOT, timeout=60)


def test_world_page_from_stdin_equals_the_page_from_a_file(tmp_path):
    expected = W.world_document(ONE_LINER)
    result = _cli("page", "-", stdin=json.dumps(ONE_LINER, ensure_ascii=False))
    assert result.returncode == 0 and result.stdout.decode("utf-8") == expected
    (tmp_path / "w.json").write_text(json.dumps(ONE_LINER, ensure_ascii=False), encoding="utf-8")
    assert _cli("page", str(tmp_path / "w.json"), stdin="").stdout.decode("utf-8") == expected
    piped = _cli("page", "-", stdin=_cli("example", "school", stdin="").stdout.decode("utf-8"))   # the pipe in one line
    assert piped.returncode == 0 and piped.stdout.decode("utf-8") == W.world_document(W.example_data("school"))
    # 📜 The same spec written as TOON (Ironmate's writer) is the same page, from stdin and from a file.
    toon = W._toon.dump_toon(ONE_LINER)
    assert not toon.lstrip().startswith("{")
    assert _cli("page", "-", stdin=toon).stdout.decode("utf-8") == expected
    (tmp_path / "w.toon").write_text(toon, encoding="utf-8")
    assert _cli("page", str(tmp_path / "w.toon"), stdin="").stdout.decode("utf-8") == expected


@pytest.mark.parametrize("bad", ["not json", "", "[]", json.dumps({**ONE_LINER, "floors": [{"id": "r", "label": "x", "classroom": {"rows": 99}}]})])
def test_world_from_stdin_reports_bad_specs_without_a_traceback(bad):
    result = _cli("page", "-", stdin=bad)
    assert result.returncode == 2 and result.stdout == b"" and b"Traceback" not in result.stderr and b"error" in result.stderr


def test_world_from_stdin_is_bounded():
    result = _cli("page", "-", stdin=" " * (W.WORLD_MAX_INPUT + 10))
    assert result.returncode == 2 and b"larger than" in result.stderr


def test_a_world_takes_link_tools_too():
    """``href`` and ``links`` are tool kinds of a world as well: one validator (tools_validate) and one markup (_tool_html)."""
    spec = W.example_data("school")
    spec = {**spec, "tools": {"🧰": {"label": "Tools", "href": "../../index.html#tools"},
                              "🗼": {"label": "街", "slot": "side", "links": [{"label": "東京", "href": "../demos/cities.html"}]}}}
    html = W.world_html(spec)
    assert '<a class="ui-world-tool" href="../../index.html#tools"' in html and '<li><a href="../demos/cities.html">東京</a></li>' in html
    with pytest.raises(ValueError, match="exactly one of floor, spots, href, links, body"):
        W.world_validate({**spec, "tools": {"🧰": {"label": "Tools"}}})


def test_the_shell_asks_the_network_for_nothing():
    module = W.SHELL_JS
    for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "sessionStorage", "indexedDB", "cookie", "navigator.", "import("):
        assert word not in module, word
    keep = re.search(r"function keeper\(key\)\{.*?\]\}", W.WORLD_JS, re.S)       # 💾 it keeps through PSWB's keeper, the one way to
    assert keep and "keeper(" in module and not re.search(r"localStorage|\b(?:get|set|remove)Item\(", module.replace(keep[0], ""))   # keep a value
    assert W.WORLD_JS.count(module) == 1                                       # every world runs the very same shell


def test_node26_board_clock_has_seconds():
    from pswlib import shared as psw_shared
    _node26()
    harness = r"""
import assert from 'node:assert/strict';
assert.deepEqual(data.map(([n,o])=>boardClock(n,o).clock),data.map(c=>c[2]));
console.log('ok');
"""
    cases = [[0, 0, "00:00:00"], [86399, 540, "08:59:59"], [1800000000.7, -210, psw_shared.board_clock(1800000000.7, -210)["clock"]], [59, 0, "00:00:59"]]
    assert [psw_shared.board_clock(n, o)["clock"] for n, o, _ in cases] == [c[2] for c in cases]
    script = f"{W.SHELL_JS}\nconst data={json.dumps(cases)};\n{harness}"
    assert node_js(script).stdout.strip() == "ok"


def test_the_chrome_speaks_the_eleven_languages_of_flutter_navigation_basic():
    import pysaiyanweboo as ui                                                   # 🌐 PySaiyanWeBoo's languages and catalogue, the world's words on top
    assert [code for code, _ in W.CHROME_LANGS] == ["ja", "en", "fr", "es", "pt", "ar", "zh", "ru", "id", "de", "sw"]
    for key, words in W.WORLD_TEXT.items():                                   # every word in every language, none left as a stand-in
        assert len(words) == 11 and all(w.strip() for w in words), key
        assert len(set(words)) >= 6, key                                       # a few are the same word in several languages (Hotel-like), not all
    shared = json.loads(psw_chrome.shell_js(page="").split("CHROME_TEXT=")[1].split(";\n")[0])
    assert not set(W.WORLD_TEXT) & set(shared)                                 # a word is written once: 🏠 ⭐ ⚙️ 🫧 🚪 📦 "in N min" are PySaiyanWeBoo's
    assert not {w[0] for w in W.WORLD_TEXT.values()} & {w[0] for w in shared.values()}
    runtime = ("invalid", "photo", "clear")           # said by the script (a validity message, the ask() choices), not in the markup
    overworld = W.world_html(W.EXAMPLES["overworld"])
    # 🌐 the rest sayIn finds by their words: the scenes' buttons and labels, the shell's (world_shell.py); each is in one of them, in Japanese
    by_words = [k for k in W.WORLD_TEXT if f'data-t="{k}"' not in overworld and k not in runtime]
    scenes = "".join(W.world_html(W.example_data(name)) for name in W.EXAMPLES) + "".join(
        path.read_text(encoding="utf-8") for path in (ROOT / "scripts").glob("*.py")) + WORLD_TEXT_MANUSCRIPT
    assert all(W.WORLD_TEXT[k][0] in scenes for k in by_words), [k for k in by_words if W.WORLD_TEXT[k][0] not in scenes]
    assert all(f"'{k}'" in W.WORLD_JS for k in runtime)
    assert W.WORLD_JS.startswith(W.WORLD_MOTION_JS + W.ISSUE_BULLETIN_JS + psw_chrome.shell_js(W.WORLD_TEXT, page=""))   # the shell a tool page's chrome is made of
    assert "sayAround(to,around)" in W.WORLD_JS and "WORLD_TEXT" not in W.WORLD_JS                # the site's foot and 🚪 follow, the way a chrome does it
    assert 'lang="ar">العربية</option>' in W.world_html(_world())


def test_a_tool_can_name_itself_in_the_other_languages():
    world = W.world_validate(_world(tools={"🗺️": {"label": "地図", "label_en": "Map", "labels": {"fr": "Carte", "de": "Karte"}, "spots": ["flowers"]}}))
    assert world["tools"]["🗺️"]["labels"] == {"fr": "Carte", "de": "Karte"}
    html = W.world_html(world)
    assert "&quot;fr&quot;:&quot;Carte&quot;" in html and "&quot;de&quot;:&quot;Karte&quot;" in html
    assert "labels" not in W.world_validate(_world(tools={"🗺️": {"spots": ["flowers"]}}))["tools"]["🗺️"]
    for bad in ({"ja": "x"}, {"en": "x"}, {"xx": "x"}, {"fr": ""}, {"fr": "x" * 25}, ["fr"], "fr"):
        with pytest.raises(ValueError):
            W.world_validate(_world(tools={"🗺️": {"labels": bad, "spots": ["flowers"]}}))


# ---- lands: the same grid, other objects --------------------------------------------------------------------------------------------

def _reach(floor):
    """Tiles the player can walk to, and the walking grid they were found on."""
    blocked = W.world_blocked(floor["width"], floor["height"], floor["tile"], floor["props"])
    return set(W.world_reach(blocked, (floor["player"]["x"] // floor["tile"], floor["player"]["y"] // floor["tile"]))), blocked


@pytest.mark.parametrize("theme", sorted(W.LAND_THEMES))
@pytest.mark.parametrize("size", [(24, 16, 32), (12, 12, 32), (48, 32, 64), (30, 20, 16)])
def test_every_land_is_valid_and_its_town_and_landmark_can_be_walked_to(theme, size):
    cols, rows, tile = size
    for seed in (0, 1, 7, 12345):
        floor = W.land_floor(theme, cols, rows, seed=seed, tile=tile, id=theme)
        checked = W.world_validate({"schema": W.WORLD_SCHEMA, "id": "w", "floors": [floor]})["floors"][0]
        assert checked["props"] == floor["props"] and checked["player"] == floor["player"] and len(floor["props"]) <= 512 and floor["width"] == cols * tile and floor["height"] == rows * tile
        assert all(v % 8 == 0 for q in floor["props"] for v in (q["x"], q["y"], q["w"], q["h"]))
        reach, blocked = _reach(floor)
        for spot in floor["spots"]:
            cell = (spot["x"] // tile, spot["y"] // tile)
            assert cell in reach and blocked[cell[1]][cell[0]] == "0", (theme, seed, spot["id"])
        assert [s["id"] for s in floor["spots"]] == [f"{theme}-town", f"{theme}-landmark"]


def test_a_land_is_the_same_every_time_and_the_seed_makes_another():
    assert W.land_floor("forest", seed=4) == W.land_floor("forest", seed=4)
    assert W.land_floor("forest", seed=4) != W.land_floor("forest", seed=5)
    assert W.land_floor("meadow", seed=4)["props"] != W.land_floor("forest", seed=4)["props"]
    assert W.land_floor("meadow")["label"] == W.LAND_THEMES["meadow"]["label"] and W.land_floor("meadow", label="北")["label"] == "北"
    for bad in (dict(theme="moon"), dict(cols=11), dict(rows=11), dict(cols=49), dict(tile=20), dict(tile=128, cols=40), dict(seed=-1), dict(seed=2**31)):
        with pytest.raises(ValueError):
            W.land_floor(**bad)


def test_ground_opens_the_tiles_it_covers_and_the_other_kinds_only_block():
    props = [{"kind": "water", "x": 0, "y": 0, "w": 128, "h": 32}, {"kind": "bridge", "x": 32, "y": 0, "w": 32, "h": 32},
             {"kind": "tree", "x": 0, "y": 32, "w": 64, "h": 32}, {"kind": "road", "x": 0, "y": 32, "w": 32, "h": 32}]
    assert W.world_blocked(128, 64, 32, props) == ["1011", "0100"]                 # a bridge through water, a road through trees
    desk_then_rug = [{"kind": "desk", "x": 0, "y": 0, "w": 32, "h": 32}, {"kind": "rug", "x": 0, "y": 0, "w": 32, "h": 32}]
    assert W.world_blocked(32, 32, 32, desk_then_rug) == ["1"]                     # chairs and rugs never open anything: the classroom is as it was
    assert set(W.WORLD_GROUND) == {"grass", "sand", "road", "bridge"} and all(k in W.WORLD_PROPS for k in W.WORLD_LOOK)


def test_a_land_is_one_line_of_json_and_the_school_is_untouched():
    spec = {"schema": W.WORLD_SCHEMA, "id": "w", "floors": [{"id": "n", "label": "北", "land": {"theme": "coast", "seed": 3}}]}
    floor = W.world_validate(spec)["floors"][0]
    assert {k: v for k, v in floor.items() if k != "spots"} == {k: v for k, v in W.land_floor("coast", seed=3, id="n", label="北").items() if k != "spots"}
    assert [(s["id"], s["x"], s["y"]) for s in floor["spots"]] == [(s["id"], s["x"], s["y"]) for s in W.land_floor("coast", seed=3, id="n")["spots"]]
    own = W.world_validate({**spec, "floors": [{"id": "n", "land": {"theme": "desert"}, "spots": [{"id": "x", "x": 64, "y": 64, "label": "x"}]}]})["floors"][0]
    assert [s["id"] for s in own["spots"]] == ["x"] and own["props"] == W.land_floor("desert", id="n")["props"]
    for bad in ({"land": {"theme": "meadow", "color": "red"}}, {"land": "meadow"}, {"land": {}, "classroom": {}}, {"land": {}, "width": 64}):
        with pytest.raises(ValueError):
            W.world_validate({**spec, "floors": [{"id": "n", **bad}]})
    school = W.world_css(W.example_data("school"))
    assert all(f"data-kind={kind}" not in school for kind in W.WORLD_GROUND | {"water", "tree", "cactus", "mountain"})  # no terrain rules leak into school props


def test_the_overworld_example_swaps_objects_and_ships_only_the_kinds_it_uses():
    spec = W.example_data("overworld")
    world = W.world_validate(spec)
    assert [f["id"] for f in world["floors"]] == ["meadow", "forest", "mountain", "desert", "coast", "castle", "real"] and W.world_validate(world) == world
    css = W.world_css(spec, base=False)                                             # only this world's rules, not the fixed ones
    for kind in ("grass", "sand", "road", "water", "tree", "cactus", "mountain", "house", "castle"):
        assert f".ui-prop[data-kind={kind}]" in css, kind
    assert ".ui-prop[data-kind=bridge]" not in css and ".ui-prop[data-kind=desk]" not in css
    assert "center/contain no-repeat" in css and css.count("0 0/var(--tile) var(--tile)") >= 5       # the castle once, the rest once per tile
    html = W.world_html(spec)
    assert html.count('class="ui-floor"') == 7 and 'data-real style="width:384px;height:384px' in html and world["floors"][-1]["real"] is True and "ui-world-goto" in html and "🧭" in html and 'data-t="home"' in html
    assert '<strong>TOOLS</strong>' in html                                         # 📟 the board's name is the screen's, as on every 🧰 page (#808)
    assert W.world_document(spec) == W.world_document(W.example_data("overworld"))
    assert W.example_data("overworld") == json.loads(json.dumps(W.EXAMPLES["overworld"]))


def test_a_real_floor_asks_for_a_chosen_photo_and_other_worlds_do_not():
    floor = {"id": "r", "label": "R", "width": 128, "height": 128, "tile": 32, "real": True, "player": {"emoji": "🙂", "x": 48, "y": 48},
             "spots": [{"id": "a", "label": "A", "x": 64, "y": 64, "body": "b"}]}
    spec = {"schema": "world/1", "id": "w", "floors": [floor]}
    world = W.world_validate(spec)
    assert world["floors"][0]["real"] is True and W.world_validate(world) == world
    assert "real" not in W.world_validate({**spec, "floors": [{k: v for k, v in floor.items() if k != "real"}]})["floors"][0]
    html = W.world_html(spec)
    assert 'data-real style="width:128px' in html and 'ui-world-real" data-real hidden' in html and 'data-t="backdrop"' in html
    plain = W.world_html({**spec, "floors": [{k: v for k, v in floor.items() if k != "real"}]})
    assert 'data-real style=' not in plain and 'ui-world-real"' not in plain                 # no button where no floor is real
    land = W.world_validate({"schema": "world/1", "id": "l", "floors": [{"id": "x", "land": {"theme": "meadow"}, "real": True}]})
    assert land["floors"][0]["real"] is True and land["floors"][0]["props"]                          # a land can be real too: props over the picture
    for bad in ("yes", 1, None, []):
        with pytest.raises(ValueError):
            W.world_validate({**spec, "floors": [{**floor, "real": bad}]})


def test_node26_walks_a_land_like_python():
    _node26()
    floor = W.land_floor("forest", seed=9)
    blocked = W.world_blocked(floor["width"], floor["height"], floor["tile"], floor["props"])
    cases = [[blocked, floor["tile"], [floor["player"]["x"], floor["player"]["y"]], [s["x"], s["y"]]] for s in floor["spots"]]
    cases.append([blocked, floor["tile"], [floor["player"]["x"], floor["player"]["y"]], [48, 48]])
    for (rows, tile, a, b), actual in zip(cases, node_value(world_js(), "data.map(([r,t,a,b])=>gridRoute(r,t,a,b))", cases)):
        want = W.world_route_points(rows, tile, a, b)
        assert len(actual) == len(want) and all(g == pytest.approx(w, abs=1e-9) for g, w in zip(actual, want))


def test_floor_selection_updates_footer_before_animation_or_change_event():
    """The actual floor setter keeps the footer in sync, including favourite/hash jumps."""
    _node26()
    setter = W.WORLD_JS.split('setFloor=', 1)[1].split(';\nconst floor=', 1)[0]
    node_js('''const assert = require('node:assert/strict');
const select = {value: 'yard'};
const events = [];
const radios = Object.fromEntries(['classroom', 'yard'].map(value => [value, {
  value, checked: false,
  dispatchEvent(event) { events.push([value, select.value, event.type, event.bubbles]); }
}]));
const radio = (kind, value) => radios[value];
let hasFooter = true;
const el = {querySelector(selector) {
  assert.equal(selector, '.ui-world-goto');
  return hasFooter ? select : null;
}};
const setFloor = ''' + setter + ''';
setFloor('classroom');
assert.equal(radios.classroom.checked, true);
assert.equal(select.value, 'classroom');
assert.deepEqual(events, []);
setFloor('yard', true);
assert.equal(select.value, 'yard');
assert.deepEqual(events, [['yard', 'yard', 'change', true]]);
setFloor('missing', true);
assert.equal(select.value, 'yard');
assert.equal(events.length, 1);
hasFooter = false;
setFloor('classroom', true);
assert.equal(radios.classroom.checked, true);
assert.equal(events.length, 2);
''')


def test_the_name_layer_is_names_dots_or_off_and_switches_in_the_header():
    """Layers like a slide's z-order: ground < names < marks < player < sheet. data-names picks where plain spots sit."""
    spec = W.example_data("school")
    assert W.world_validate(spec)["names"] == "names"
    assert W.world_validate(W.example_data("cities"))["names"] == "dots"
    with pytest.raises(ValueError, match="names is names"):
        W.world_validate({**spec, "names": "pills"})
    html = W.world_html({**spec, "names": "dots"})
    assert 'data-names="dots"' in html
    assert '<option value="dots" selected>●</option>' in html
    css = W.world_css(spec)
    assert "--ui-layer-ground:0;--ui-layer-name:1;--ui-layer-mark:2;--ui-layer-player:3;--ui-layer-sheet:4" in css
    assert ".ui-world[data-names=dots] .ui-spot:not([data-sign]):not([data-near]):not(:hover):not(:focus-visible)" in css
    assert "--name-shift" in css   # 🏷️ #809: names that share a row can slide apart


def test_an_always_named_spot_keeps_its_name_in_the_name_layer_in_every_mode():
    """always_named: the name stays faint in the name layer (like a village's name on a land) whatever data-names says; left / right hang it beside the mark."""
    tokyo = W.world_validate(W.example_data("cities"))["floors"][0]
    sides = {s["id"].removeprefix("tokyo-"): s.get("always_named") for s in tokyo["spots"]}
    assert {k: v for k, v in sides.items() if v} == {"marunouchi-n": "left", "marunouchi-c": "left", "marunouchi-s": "left",
                                                     "yaesu-n": "right", "yaesu-c": "right", "yaesu-s": "right"}   # away from the middle of the station
    html = W.world_html(W.example_data("cities"))
    assert html.count(' data-named="left"') == html.count(' data-named="right"') == 3 and html.count(" data-named") == 6   # Tokyo's exits only
    css = W.world_css(W.example_data("cities"))
    assert css.count(":not(:focus-visible):not([data-named])") == 4                        # no dot rule (dots, off; the pill and its ::before) takes them
    assert ".ui-spot[data-named]::before," in css and ".ui-spot[data-named=left]{display:flex;flex-direction:row-reverse;transform-origin:right center" in css
    pt = lambda i, lon, category: {"id": i, "label": i.upper(), "lat": 35.0, "lon": lon, "category": category}   # noqa: E731
    floor = W.place_floor([pt("w", 139.0, "gate"), pt("m", 139.01, "gate"), pt("e", 139.02, "gate"), pt("s", 139.03, "shop")], meters=100, always_named=["gate"])
    assert [s.get("always_named") for s in floor["spots"]] == ["left", True, "right", None]   # the middle one is centred; another category keeps its dot
    assert [s.get("always_named") for s in W.place_floor([pt("a", 139.0, "gate")], meters=100, always_named=["gate"])["spots"]] == [True]
    for bad in ("gate", ["Bad Key"], [1]):
        with pytest.raises(ValueError, match="always_named is a list"):
            W.place_floor([pt("a", 139.0, "gate")], meters=100, always_named=bad)
    spec = W.example_data("school")
    spot = spec["floors"][0]["spots"][0]
    one = W.world_html({**spec, "floors": [{**spec["floors"][0], "spots": [{**spot, "always_named": True}, *spec["floors"][0]["spots"][1:]]}, *spec["floors"][1:]]})
    assert one.count(' data-named=""') == 1
    for bad, why in (("up", "always_named is true, left or right"), (1, "always_named is true, left or right")):
        with pytest.raises(ValueError, match=why):
            W.world_validate({**spec, "floors": [{**spec["floors"][0], "spots": [{**spot, "always_named": bad}]}, *spec["floors"][1:]]})
    with pytest.raises(ValueError, match="a sign keeps its own dot"):
        W.world_validate({**spec, "floors": [{**spec["floors"][0], "spots": [{**spot, "always_named": True, "sign": "led"}]}, *spec["floors"][1:]]})


def test_a_mark_is_an_emoji_in_place_of_the_dot_scaled_by_the_world():
    """A spot's mark (or its category's, through place_floor marks=) replaces the dot and leads the name; mark_scale sets every mark's width and height."""
    cities = W.world_validate(W.example_data("cities"))
    assert cities["mark_scale"] == [1.5, 1.5]
    assert {s["category"]: s.get("mark") for f in cities["floors"] for s in f["spots"]} == {
        "exit": "🎫", "station": "🚉", "terminus": "🚆", "sign": None,
        "npc": "💬", "item": "✨", "dragon": "🐲", "battle": "⚔️",
    }
    html = W.world_html(W.example_data("cities"))
    assert 'style="--mark-x:1.5;--mark-y:1.5"' in html
    assert "top:1232px;--mark:'🎫'\"" in html and "--mark:'🛗'" not in html           # 🛗 is the footer's: an exit is a ticket gate
    assert re.search(r"--mark:'🐱'\"[^>]*>案内猫ミョン</a>", W.world_html(W.example_data("overworld")))   # the mark leads the name once: the label's own copy is dropped on the map
    css = W.world_css(W.example_data("cities"))
    assert 'content:var(--mark,"●")' in css and "transform:scale(var(--mark-x,1),var(--mark-y,1))" in css
    spec = W.example_data("school")
    assert W.world_validate(spec)["mark_scale"] == [1, 1] and ' style="--mark-x' not in W.world_html(spec)
    with pytest.raises(ValueError, match="mark_scale is"):
        W.world_validate({**spec, "mark_scale": [1, 9]})
    floor = {**spec["floors"][0], "spots": [{**spec["floors"][0]["spots"][0], "mark": "🪑"}, {**spec["floors"][0]["spots"][1], "mark": "a b"}]}
    with pytest.raises(ValueError, match="a mark is"):
        W.world_validate({**spec, "floors": [floor]})
    with pytest.raises(ValueError, match="marks is"):
        W.place_floor([{"id": "a", "label": "A", "lat": 35.0, "lon": 139.0}], marks={"Bad Key": "x"})
    own = W.place_floor([{"id": "a", "label": "A", "lat": 35.0, "lon": 139.0, "category": "cafe", "mark": "☕"}, {"id": "b", "label": "B", "lat": 35.001, "lon": 139.0, "category": "cafe"}],
                         marks={"cafe": "🍰"})
    assert [s.get("mark") for s in own["spots"]] == ["☕", "🍰"]                                   # a point's own mark wins over its category's


# ═══ 🏃 motion ════════════════════════════════════════════════════════════════════════════════════════════
# Python oracle and emitted browser projection: no browser/Python runtime dependency.

def test_walk_constant_velocity_clamp_and_hold():
    s = W.world_walk([10, 20], [70, 100], speed=10, at=5)
    assert s['duration'] == 10
    assert W.world_motion_sample(s, 0) == [10, 20]
    assert W.world_motion_sample(s, 10) == [40, 60]
    assert W.world_motion_sample(s, 1e9) == [70, 100]
    assert W.world_walk([0, 0], [-20, 2000], width=64, height=128)['to'] == [0, 128]
    still = W.world_walk([3, 4], [3, 4])
    assert W.world_motion_sample(still, 0) == [3, 4]


def test_retarget_pause_resume_and_frame_rate_independence():
    original = W.world_walk([0, 0], [100, 0], speed=10)
    point = W.world_motion_sample(original, 3)
    retarget = W.world_walk(point, [30, 100], at=3, speed=10)
    assert W.world_motion_sample(retarget, 3) == point
    # A pause is a frozen simulation clock. Resume uses elapsed, not wall time.
    for _ in range(60):
        assert W.world_motion_sample(retarget, 3) == point
    assert W.world_motion_sample(retarget, 5) == [30, 20]
    for fps in (24, 60, 144):
        for i in range(fps * 5):
            W.world_motion_sample(retarget, i / fps)
        assert W.world_motion_sample(retarget, 8) == [30, 50]


def test_seeded_villagers_continuous_bounded_and_exact_speed():
    for seed in range(20):
        path = W.villager_path(seed, 128, 64, speed=17, stops=64)
        assert path == W.villager_path(seed, 128, 64, speed=17, stops=64)
        assert path['keys'][0][1:] == path['keys'][-1][1:]
        assert len(path['keys']) == 130
        for a, b in zip(path['keys'], path['keys'][1:]):
            assert 0 <= b[1] <= 128 and 0 <= b[2] <= 64
            distance = math.dist(a[1:], b[1:])
            if distance:
                duration = (b[0] - a[0]) / 100 * path['duration']
                assert distance / duration == pytest.approx(17, abs=1e-9)


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), -float('inf'), 10**1000, True, '3', None])
def test_nonfinite_or_non_numeric_inputs(bad):
    from pswlib import shared as psw_shared
    for call in (lambda: W.world_walk([bad, 0], [1, 2]),
                 lambda: W.world_walk([0, 0], [1, 2], speed=bad),
                 lambda: W.world_motion_sample(W.world_walk([0, 0], [1, 2]), bad),
                 lambda: psw_shared.board_clock(bad, 0),
                 lambda: W.travel_seconds(0, 0, 10, 10, bad)):
        with pytest.raises(ValueError):
            call()


@pytest.mark.parametrize('kwargs', [{'stops': 65}, {'seed': -1}, {'speed': 0}, {'width': 4097}, {'margin': 100}])
def test_plan_resource_bounds(kwargs):
    with pytest.raises(ValueError):
        W.villager_path(**{'seed': 1, 'width': 128, 'height': 64, **kwargs})


@pytest.mark.parametrize('now,at,expected', [(600,630,30),(600.1,630,30), (629.999,630,1), (630,630,0), (630.001,630,1440), (1439.5,0,1)])
def test_daily_countdown_seconds_ceil_exact_target_and_tomorrow(now, at, expected):
    assert W.minutes_until(now, at) == expected


@pytest.mark.parametrize('now,offset,clock,minutes', [(0,0,'00:00:00',0), (0,-60,'23:00:00',1380), (86399,540,'08:59:59',539+59/60)])
def test_clock_explicit_seconds_offset_and_day_rollover(now, offset, clock, minutes):
    from pswlib import shared as psw_shared
    result = psw_shared.board_clock(now, offset)
    assert result['clock'] == clock
    assert result['minutes'] == pytest.approx(minutes)


def test_html_safe_accessible_and_offset_opt_in():
    value = W.example_data('world')
    value['board']['offset_minutes'] = 540
    html = W.world_html(value)
    assert 'data-offset="540"' in html and 'aria-live="off"' in html
    assert 'aria-label="自分"' in html
    assert 'type="number"' in html and 'ここへ歩く' in html and 'aria-pressed="false"' in html
    assert W.world_validate(W.world_validate(value)) == W.world_validate(value)
    assert 'animation-play-state:paused' in W.world_css(value)


def test_node26_projection_matches_python_oracle():
    from pswlib import shared as psw_shared
    node26() or pytest.skip('existing Node 26+ required; no installation')
    segments = [W.world_walk([i, i*2], [100-i, 70-i], at=i/3, speed=10+i) for i in range(20)]
    segments += [W.world_walk([0, 0], [0, 0], at=2)]
    cases = [[s, t] for s in segments for t in (0, s['at'], s['at'] + s['duration']/2, s['at']+s['duration'], 1e9)]
    boards = [[0,-60], [86399.9,540], [1800000001,0]]
    countdowns = [[600,630], [629.999,630], [630,630], [630.001,630], [1439.5,0]]
    result = node_value(world_js(), '{samples:data.cases.map(([s,t])=>motionSample(s,t)),boards:data.boards.map(([n,o])=>boardClock(n,o)),'
                        'countdowns:data.countdowns.map(([n,a])=>minutesUntil(n,a)),walk:motionWalk([10,20],[70,100],5,10,1024,768)}',
                        {'cases': cases, 'boards': boards, 'countdowns': countdowns})
    for actual, (s, t) in zip(result['samples'], cases):
        assert actual == pytest.approx(W.world_motion_sample(s, t), abs=1e-10)
    for actual, (n,o) in zip(result['boards'], boards):
        expected = psw_shared.board_clock(n,o)
        assert actual['clock'] == expected['clock']
        assert actual['minutes'] == pytest.approx(expected['minutes'])
    assert result['countdowns'] == [W.minutes_until(n,a) for n,a in countdowns]
    assert result['walk'] == W.world_walk([10,20], [70,100], at=5, speed=10)


def test_node26_interaction_harness():
    # Appended to world.js (whose inner bindMap it drives): a fake DOM, clock and pointer, not a real-browser rendering test.
    motion_harness = r"""// Deterministic DOM/clock harness, NOT a real-browser rendering test.
import assert from 'node:assert/strict';
let now=0, frame, globalEvents={};
globalThis.performance={now:()=>now*1000};
let wall=1800000000000;
const RealDate=Date;globalThis.Date=class extends RealDate{constructor(...args){super(...(args.length?args:[wall+now*1000]))}getTimezoneOffset(){return 0}};
globalThis.setInterval=()=>0;globalThis.clearInterval=()=>{};
globalThis.requestAnimationFrame=f=>{frame=f};
globalThis.addEventListener=(name,f)=>{globalEvents[name]=f};
globalThis.location={hash:'',pathname:'/',search:''};
globalThis.history={replaceState(){}};
const reduced={matches:false,addEventListener(name,f){this.change=f}};
globalThis.matchMedia=()=>reduced;
function node(){return {dataset:{},style:{setProperty(k,v){this[k]=String(v)},getPropertyValue(k){return this[k]??""}},events:{},addEventListener(n,f){this.events[n]=f},setAttribute(n,v){this[n]=v},hasAttribute(n){return Object.hasOwn(this,n)},removeAttribute(n){delete this[n]},toggleAttribute(n,v){this[n]=v}}}
const actor=node(), avatar=node(), button=node(), board=node(), form=node();
form.elements={x:{value:'100'},y:{value:'32'}};form.reportValidity=()=>true;
const controls=node();controls.querySelector=s=>s==='form'?form:s==='output'?board:button;
avatar.dataset={x:'64',y:'32',speed:'10'};
const clock=node(), countdown=node();countdown.dataset.at='10:30';board.dataset.offset='0';board.closest=()=>({lang:'ja'});
board.querySelector=s=>s==='[data-clock]'?clock:null;board.querySelectorAll=s=>s==='[data-at]'?[countdown]:[];   // the board also has gauges now: answer by selector
const f=node();f.dataset={w:'128',h:'64',floor:'one'};f.querySelector=()=>avatar;f.getBoundingClientRect=()=>({left:0,top:0,width:128,height:64});
const other=node();other.dataset={w:'128',h:'64',floor:'two'};other.querySelector=()=>null;other.getBoundingClientRect=f.getBoundingClientRect;
// Model the label nodes queried by near(), including attribute removal.
const startSpot=node(), nextSpot=node();startSpot.dataset={x:'64',y:'32'};nextSpot.dataset={x:'104',y:'32'};
f.querySelectorAll=s=>s==='.ui-spot[data-x]'?[startSpot,nextSpot]:s==='.ui-spot[data-near]'?[startSpot,nextSpot].filter(a=>a.hasAttribute('data-near')):[];
other.querySelectorAll=()=>[];
const radio={value:'one'}, view=node(),cam=node();view.clientWidth=128;view.clientHeight=64;view.contains=t=>t===view;view.closest=()=>null;view.hasPointerCapture=()=>false;view.setPointerCapture=()=>{};
const el=node();el.isConnected=true;el.dataset.zoomMax=4;el.closest=()=>null;
el.querySelector=s=>s==='.ui-world-pause'?button:s==='.ui-world-view'?view:s==='.ui-world-cam'?cam:s==='.ui-world-motion-controls'?controls:s==='.ui-board'?board:s.includes('input[name$="-floor"]')?radio:s.includes('data-floor="two"')?other:s==='.ui-floor'||s.includes('data-floor="one"')?f:null;
el.querySelectorAll=s=>s==='.ui-floor'?[f,other]:[];
bindMap(el);
const tick=t=>{now=t;const cb=frame;frame=null;cb()};
const pos=()=>[parseFloat(avatar.style['--px']),parseFloat(avatar.style['--py'])];
const event=(id,x,y,type='pointerup')=>({button:0,pointerId:id,clientX:x,clientY:y,target:view,type});
const tap=(x,y)=>{view.events.pointerdown(event(1,x,y,'pointerdown'));globalEvents.pointerup(event(1,x,y))};
tick(0);assert.deepEqual(pos(),[64,32]);assert.equal(startSpot.hasAttribute('data-near'),true);assert.equal(nextSpot.hasAttribute('data-near'),false);assert.equal(countdown.textContent.includes('あと'),true);
tap(104,32);tick(2);assert.deepEqual(pos(),[84,32]);
tap(84,52);tick(3);assert.deepEqual(pos(),[84,42]);
button.events.click();tick(8);assert.deepEqual(pos(),[84,42]);assert.equal(button['aria-pressed'],'true');
button.events.click();tick(9);assert.deepEqual(pos(),[84,52]);
// Drags, a motionless pinch, and cancellation must never create a destination.
view.events.pointerdown(event(1,10,10));view.events.pointermove(event(1,50,10));globalEvents.pointerup(event(1,50,10));tick(10);assert.deepEqual(pos(),[84,52]);
view.events.pointerdown(event(1,10,10));view.events.pointerdown(event(2,20,20));globalEvents.pointerup(event(2,20,20));globalEvents.pointerup(event(1,10,10));tick(11);assert.deepEqual(pos(),[84,52]);
view.events.pointerdown(event(1,10,10));globalEvents.pointercancel(event(1,10,10,'pointercancel'));tick(12);assert.deepEqual(pos(),[84,52]);
// Keyboard form uses exactly the same destination path.
form.elements.x.value='104';form.elements.y.value='52';form.events.submit({preventDefault(){}});tick(13);assert.deepEqual(pos(),[94,52]);assert.equal(startSpot.hasAttribute('data-near'),false);assert.equal(nextSpot.hasAttribute('data-near'),true);
reduced.matches=true;reduced.change();tick(20);assert.deepEqual(pos(),[94,52]);
form.elements.x.value='12';form.elements.y.value='10';form.events.submit({preventDefault(){}});assert.deepEqual(pos(),[12,10]);
reduced.matches=false;reduced.change();tick(21);assert.deepEqual(pos(),[12,10]);
// No board/form leakage into a floor without motion; return keeps avatar state.
radio.value='two';el.events.change({target:{name:'demo-floor'}});tick(22);assert.equal(form.hidden,true);tap(1,1);
radio.value='one';el.events.change({target:{name:'demo-floor'}});tick(23);assert.equal(form.hidden,false);assert.deepEqual(pos(),[12,10]);
// Wall clock can jump without changing monotonic motion.
wall=0;tick(23);assert.deepEqual(pos(),[12,10]);
el.isConnected=false;tick(24);assert.equal(frame,null);
console.log('motion interaction harness passed');"""
    node26() or pytest.skip('existing Node 26+ required; no installation')
    assert 'motion interaction harness passed' in node_js(world_js() + motion_harness).stdout


# ═══ 🗺️ places ═══════════════════════════════════════════════════════════════════════════════════════════
# Real places in miniature: the ``place`` floor turns latitude/longitude points into a tile grid (``W.place_floor``), and the ``cities`` example
# (Parallel Tokyo, Reverse London and Fake Paris) is built from it. The coordinates are approximate, so the checks are about relative positions and walking, not metres.

def pt(id, lat, lon, **over):
    return {"id": id, "label": id.upper(), "lat": lat, "lon": lon, **over}


# Two points 1 km apart on a meridian (about 0.00899 degrees of latitude), at 100 m per tile.
NORTH, SOUTH = pt("a", 35.0090, 139.0), pt("b", 35.0000, 139.0)


def cell(floor, spot_id):
    spot = next(s for s in floor["spots"] if s["id"] == f"{floor['id']}-{spot_id}")
    return spot["x"] // floor["tile"], spot["y"] // floor["tile"]


def walkable(floor):
    blocked = W.world_blocked(floor["width"], floor["height"], floor["tile"], floor["props"])
    start = (floor["player"]["x"] // floor["tile"], floor["player"]["y"] // floor["tile"])
    return W.world_reach(blocked, start)


def test_points_land_on_tiles_from_their_distance():
    floor = W.place_floor([NORTH, SOUTH], meters=100)
    (ax, ay), (bx, by) = cell(floor, "a"), cell(floor, "b")
    assert ax == bx
    assert by - ay == 10                                         # 1 km at 100 m per tile; north is up
    assert floor["width"] % floor["tile"] == 0 and floor["height"] % floor["tile"] == 0
    assert floor["spots"][0]["x"] == int((ax + .5) * floor["tile"])   # a spot stands in the middle of its tile


def test_east_is_right_and_longitude_shrinks_with_latitude():
    equator = W.place_floor([pt("w", 0.0, 10.0), pt("e", 0.0, 10.0090)], meters=100)
    north = W.place_floor([pt("w", 60.0, 10.0), pt("e", 60.0, 10.0090)], meters=100)
    assert cell(equator, "e")[0] - cell(equator, "w")[0] == 10   # 0.009 degrees of longitude is about 1 km at the equator ...
    assert cell(north, "e")[0] - cell(north, "w")[0] == 5        # ... and half of that at 60 degrees north


def test_same_arguments_give_the_same_floor_and_it_validates():
    one = W.place_floor([NORTH, SOUTH], meters=100, links=[["a", "b"]], id="p", label="P")
    assert one == W.place_floor([NORTH, SOUTH], meters=100, links=[["a", "b"]], id="p", label="P")
    W.world_validate({"schema": W.WORLD_SCHEMA, "id": "w", "floors": [one]})


def test_two_points_on_one_tile_take_two_tiles_and_the_earlier_one_keeps_its_own():
    a, b = pt("a", 35.0, 139.0), pt("b", 35.00001, 139.00001)                                  # a few metres apart: the same tile at 500 m
    far = pt("far", 35.1, 139.0)
    one, other = W.place_floor([a, b, far], meters=500), W.place_floor([b, a, far], meters=500)
    assert cell(one, "a") == cell(other, "b")                                                 # whoever comes first keeps the tile
    assert cell(one, "b") != cell(one, "a") and cell(other, "a") != cell(other, "b")
    assert max(abs(cell(one, "a")[i] - cell(one, "b")[i]) for i in (0, 1)) == 1                # and the other is one tile away
    assert len({cell(one, k) for k in ("a", "b", "far")}) == 3


def test_a_maps_url_is_a_point_like_any_other():
    a = W.place_floor([pt("a", 35.0090, 139.0), pt("b", 35.0, 139.0)], meters=100)
    b = W.place_floor([{"id": "a", "label": "A", "maps": "https://www.google.com/maps/@35.0090,139.0,17z"}, pt("b", 35.0, 139.0)], meters=100)
    assert a["spots"] == b["spots"]
    with pytest.raises(ValueError, match="no coordinates"):
        W.place_floor([{"id": "a", "label": "A", "maps": "https://example.test/"}], meters=100)


def test_an_area_is_the_box_tolerance_area_gives():
    centre = (35.0, 139.0)
    floor = W.place_floor([pt("c", *centre)], meters=100, area={"center": list(centre), "radius": 1000})
    box = coordinates.tolerance_area(*centre, 1000)
    height_m = (box["north"] - box["south"]) * math.pi / 180 * coordinates.EARTH_RADIUS_M
    assert floor["height"] // floor["tile"] == int(height_m // 100) + 1          # the map is the box, with no margin
    assert abs(cell(floor, "c")[1] - floor["height"] // floor["tile"] // 2) <= 1  # the centre is in the middle
    with pytest.raises(ValueError, match="outside the area"):
        W.place_floor([pt("far", 36.0, 139.0)], meters=100, area={"center": list(centre), "radius": 1000})
    with pytest.raises(ValueError, match="date line"):
        W.place_floor([pt("x", 0.0, 179.9999)], meters=100, area={"center": [0.0, 179.9999], "radius": 50000})


RIVER = {"line": [[35.0045, 138.99], [35.0045, 139.01]], "width": 2}         # between a (north) and b (south), all the way across


def test_a_river_cuts_the_place_until_a_link_makes_a_bridge():
    with pytest.raises(ValueError, match="cut off by water from a: b"):
        W.place_floor([NORTH, SOUTH], meters=100, rivers=[RIVER])
    floor = W.place_floor([NORTH, SOUTH], meters=100, rivers=[RIVER], links=[["a", "b"]])
    kinds = {p["kind"] for p in floor["props"]}
    assert {"water", "bridge", "road"} <= kinds
    assert cell(floor, "b") in walkable(floor)
    bridge = next(p for p in floor["props"] if p["kind"] == "bridge")
    tile = floor["tile"]
    assert all(floor["props"].index(bridge) > floor["props"].index(w) for w in floor["props"] if w["kind"] == "water")   # laid after the water
    assert bridge["w"] % tile == 0 and bridge["h"] % tile == 0


def test_no_spot_stands_in_the_water():
    floor = W.place_floor([pt("a", 35.0045, 139.0), pt("b", 35.0090, 139.0)], meters=100, rivers=[RIVER], links=[["a", "b"]])   # a is on the river
    blocked = W.world_blocked(floor["width"], floor["height"], floor["tile"], floor["props"])
    for spot in floor["spots"]:
        x, y = spot["x"] // floor["tile"], spot["y"] // floor["tile"]
        assert blocked[y][x] == "0"


def test_roads_are_few_props_not_one_per_tile():
    pts = [pt("a", 35.0090, 139.0), pt("b", 35.0, 139.0), pt("c", 35.0, 139.0090)]
    floor = W.place_floor(pts, meters=50, links=[["a", "b"], ["b", "c"]])
    assert len(floor["props"]) <= 4                              # grass, and the two roads (the corner is shared)


def test_mistakes_say_what_is_wrong():
    ok = [NORTH, SOUTH]
    for bad, message in [
        (dict(points=[]), "1..64 points"),
        (dict(points=[NORTH, NORTH]), "unique"),
        (dict(points=[pt("A", 1, 1)]), "unique lowercase token"),
        (dict(points=[pt("a", 91, 0)]), "between -90 and 90"),
        (dict(points=[{"id": "a", "label": "A", "lat": 1}]), "either lat and lon or maps"),
        (dict(points=[pt("a", 1, 1, color="red")]), "a point has"),
        (dict(points=[pt("a", 1, 1, flip="")]), "flip must"),
        (dict(points=[pt("a", 1, 1, sign="neon")]), "sign is one of led, wood"),
        (dict(points=[pt("a", 1, 1, sign="led")]), "needs a point that is not a sign"),
        (dict(points=[NORTH, pt("s", 35.0045, 139.0, sign="led")], start="s"), "start is the id"),
        (dict(points=[NORTH, pt("s", 35.0045, 139.0, sign="led")], links=[["a", "s"]]), "two different point ids"),
        (dict(points=ok, scatter={"kind": "tree", "every": 4, "seed": 1}), "scatter is"),
        (dict(points=ok, scatter={"kind": "road", "every": 4, "seed": 1}), "scatter is"),
        (dict(points=ok, scatter={"kind": "fire", "every": 1, "seed": 1}), "every must be an integer from 2 to 64"),
        (dict(points=ok, scatter={"kind": "fire", "every": 4}), "scatter is"),
        (dict(points=[pt("a", 1, 1, category="Big")]), "lowercase token"),
        (dict(points=ok, links=[["a", "zzz"]]), "two different point ids"),
        (dict(points=ok, links=[["a", "a"]]), "two different point ids"),
        (dict(points=ok, start="zzz"), "start is the id"),
        (dict(points=ok, rivers=[{"line": [[1, 1]], "width": 1}]), "a river is"),
        (dict(points=ok, rivers=[{"line": [[35, 139], [35.1, 139]], "width": 9}]), "width must be an integer from 1 to 8"),
        (dict(points=ok, meters=7), "meters must be an integer from 8 to 2000"),
        (dict(points=ok, meters=8), "4096 units"),
        (dict(points=ok, tile=20), "multiple of 8"),
    ]:
        with pytest.raises(ValueError, match=message):
            W.place_floor(**bad)


def test_scatter_puts_one_decoration_in_each_block_on_a_free_tile_and_is_repeatable():
    pts = [pt("a", 35.0090, 139.0), pt("b", 35.0, 139.0)]
    scatter = {"kind": "fire", "every": 4, "seed": 7}
    floor = W.place_floor(pts, meters=100, rivers=[RIVER], links=[["a", "b"]], scatter=scatter)
    assert floor == W.place_floor(pts, meters=100, rivers=[RIVER], links=[["a", "b"]], scatter=scatter)
    assert floor != W.place_floor(pts, meters=100, rivers=[RIVER], links=[["a", "b"]], scatter={**scatter, "seed": 8})
    tile = floor["tile"]
    fires = [(p["x"] // tile, p["y"] // tile) for p in floor["props"] if p["kind"] == "fire"]
    assert all(p["w"] == p["h"] == tile for p in floor["props"] if p["kind"] == "fire")
    cols, rows = floor["width"] // tile, floor["height"] // tile
    blocks = {(x // 4, y // 4) for x, y in fires}
    assert len(blocks) == len(fires)                                              # at most one in a block ...
    assert len(fires) >= (cols // 4) * (rows // 4) - 2                           # ... and nearly every block has one (a block may be all water)
    others = {(p["x"] // tile + i, p["y"] // tile + j) for p in floor["props"] if p["kind"] in ("water", "road", "bridge")
              for i in range(p["w"] // tile) for j in range(p["h"] // tile)}
    spots = {(s["x"] // tile, s["y"] // tile) for s in floor["spots"]}
    assert not set(fires) & (others | spots)                                      # never on a road, the river or a spot
    assert cell(floor, "b") in walkable(floor)                                    # and a fire is only a decoration


def test_a_flip_is_kept_through_validation_and_written_as_a_second_face():
    floor = W.place_floor([pt("a", 35.0, 139.0, flip="🐉"), pt("b", 35.1, 139.0)], meters=500, id="p")
    assert [s.get("flip") for s in floor["spots"]] == ["🐉", None]
    world = W.world_validate({"schema": W.WORLD_SCHEMA, "id": "w", "floors": [floor]})
    assert world["floors"][0]["spots"][0]["flip"] == "🐉" and "flip" not in world["floors"][0]["spots"][1]
    html = W.world_html({"schema": W.WORLD_SCHEMA, "id": "w", "floors": [floor]})
    assert 'data-flip="🐉"' in html and html.count("data-flip=") == 1


def test_a_sign_is_a_small_board_on_the_nearest_tile_corner_and_takes_no_tile():
    floor = W.place_floor([NORTH, SOUTH, pt("board", 35.0045, 139.0, category="sign", sign="led", label="◀ A | B ▶")], meters=100, id="p")
    tile = floor["tile"]
    board = next(s for s in floor["spots"] if s["id"] == "p-board")
    assert board["sign"] == "led" and board["x"] % tile == 0 and board["y"] % tile == 0
    (ax, ay), (bx, by) = cell(floor, "a"), cell(floor, "b")
    assert ay < board["y"] // tile <= by and abs(board["y"] // tile - (ay + by + 1) / 2) <= 1          # half way between the two stations
    assert [s["id"] for s in floor["spots"]] == ["p-a", "p-b", "p-board"]                                  # tile points first, then the corners
    taken = {(s["x"] // tile, s["y"] // tile) for s in floor["spots"] if "sign" not in s}
    assert len(taken) == 2                                                                                  # a sign does not use up a tile
    one = W.place_floor([NORTH, pt("s1", 35.0045, 139.0, sign="led"), pt("s2", 35.0045, 139.0, sign="wood")], meters=100)
    corners = {(s["x"], s["y"]) for s in one["spots"] if "sign" in s}
    assert len(corners) == 2                                                                                # two signs never share a corner


def test_a_sign_in_the_middle_of_a_river_moves_to_the_bank_and_is_walkable():
    wide = {"line": [[35.0045, 138.99], [35.0045, 139.01]], "width": 4}
    floor = W.place_floor([NORTH, SOUTH, pt("s", 35.0045, 139.0, sign="wood")], meters=100, rivers=[wide], links=[["a", "b"]])
    tile = floor["tile"]
    sign = next(s for s in floor["spots"] if "sign" in s)
    blocked = W.world_blocked(floor["width"], floor["height"], tile, floor["props"])
    around = [(sign["x"] // tile + dx, sign["y"] // tile + dy) for dx in (-1, 0) for dy in (-1, 0)]
    assert any(blocked[y][x] == "0" for x, y in around)                                                     # it touches dry land


def test_any_spot_may_be_a_sign_and_the_page_draws_it_as_a_board_on_a_dot():
    from pswlib import sources as psw_sources
    def world(sign):
        return {"schema": W.WORLD_SCHEMA, "id": "w", "floors": [{"id": "f", "label": "F", "width": 128, "height": 128,
                "spots": [{"id": "s", "x": 64, "y": 64, "label": "◀ 出口", "sign": sign}]}]}
    html = W.world_html(world("led"))
    assert 'data-sign="led"' in html and "ui-spot[data-sign=led]" in W.world_css(world("led")) + psw_sources.bundled_css()
    assert 'data-sign="wood"' in W.world_html(world("wood"))
    with pytest.raises(ValueError, match="sign is one of led, wood"):
        W.world_validate(world("neon"))


def test_json_alone_asks_for_a_place_and_unknown_keys_are_refused():
    spec = {"schema": W.WORLD_SCHEMA, "id": "w", "floors": [{"id": "here", "label": "Here", "place": {"points": [NORTH, SOUTH], "meters": 100}}]}
    world = W.world_validate(spec)
    assert world["floors"][0]["spots"][0]["id"] == "here-a"
    bad = copy.deepcopy(spec)
    bad["floors"][0]["place"]["zoom"] = 3
    with pytest.raises(ValueError, match="a place floor has"):
        W.world_validate(bad)


# --- the two cities ---------------------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def cities():
    world = W.world_validate(W.example_data("cities"))
    return {f["id"]: f for f in world["floors"]}


def by_id(floor):
    return {s["id"].split("-", 1)[1]: s for s in floor["spots"]}


def test_the_city_floors_with_every_spot_walkable(cities):
    assert list(cities) == ["tokyo", "osaka", "london", "paris"]
    for floor in cities.values():
        reach = walkable(floor)
        assert len(floor["props"]) <= 512 and len(floor["spots"]) <= 64
        tile = floor["tile"]
        for spot in floor["spots"]:
            if "sign" in spot:                                                                   # a sign sits on a corner: it touches four tiles
                assert spot["x"] % tile == 0 and spot["y"] % tile == 0, spot["id"]
                around = [(spot["x"] // tile + dx, spot["y"] // tile + dy) for dx in (-1, 0) for dy in (-1, 0)]
                assert any(c in reach for c in around), spot["id"]
            else:
                assert (spot["x"] // tile, spot["y"] // tile) in reach, spot["id"]
        assert len({(s["x"], s["y"]) for s in floor["spots"]}) == len(floor["spots"])          # no two spots on one tile or corner


def test_tokyo_station_has_six_exits_laid_out_like_the_building(cities):
    spots = by_id(cities["tokyo"])
    exits = {k: v for k, v in spots.items() if v["category"] == "exit"}
    assert sorted(exits) == ["marunouchi-c", "marunouchi-n", "marunouchi-s", "yaesu-c", "yaesu-n", "yaesu-s"]
    for side in ("marunouchi", "yaesu"):
        assert exits[f"{side}-n"]["y"] < exits[f"{side}-c"]["y"] < exits[f"{side}-s"]["y"]     # north above south
    for part in "ncs":
        assert exits[f"marunouchi-{part}"]["x"] < exits[f"yaesu-{part}"]["x"]                   # Marunouchi is the west side
    assert cities["tokyo"]["player"]["x"] // 32 == exits["marunouchi-c"]["x"] // 32


def test_tokyo_has_no_facility_names_and_the_stations_are_where_they_are(cities):
    spots = by_id(cities["tokyo"])
    assert {v["category"] for v in spots.values()} == {"exit", "station", "sign"}
    stations = {k: v for k, v in spots.items() if v["category"] == "station"}
    assert len(stations) == 13
    centre = spots["marunouchi-c"]
    tile = cities["tokyo"]["tile"]
    for key, spot in stations.items():                           # every one is within two kilometres of the station (the floor is 32 m a tile)
        metres = math.hypot(spot["x"] - centre["x"], spot["y"] - centre["y"]) / tile * 32
        assert metres < 2000, key
    assert stations["shimbashi"]["y"] > stations["yurakucho"]["y"] > stations["otemachi"]["y"]   # Shimbashi is south of Yurakucho, south of Otemachi
    assert stations["kanda"]["y"] < stations["otemachi"]["y"]                                      # Kanda is north of Otemachi
    assert stations["nihombashi"]["x"] > centre["x"] > stations["nijubashimae"]["x"]               # east of the station, and west of it


def test_london_is_its_main_termini_and_the_stations_beside_them(cities):
    floor = cities["london"]
    spots = by_id(floor)
    kinds = {}
    for key, spot in spots.items():
        kinds.setdefault(spot["category"], []).append(key)
    assert sorted(kinds) == ["battle", "dragon", "item", "npc", "sign", "station", "terminus"]
    assert len(kinds["terminus"]) == 13
    for key in ("kings-cross", "paddington", "waterloo", "victoria", "liverpool-street", "london-bridge", "euston", "charing-cross"):
        assert key in kinds["terminus"]
    assert spots["paddington"]["x"] < spots["kings-cross"]["x"] < spots["liverpool-street"]["x"]   # west to east
    assert spots["waterloo"]["y"] > spots["charing-cross"]["y"]                                    # south of the river
    assert spots["london-bridge"]["y"] > spots["cannon-street"]["y"]


def test_the_thames_is_between_waterloo_and_charing_cross_with_a_bridge(cities):
    floor = cities["london"]
    kinds = {p["kind"] for p in floor["props"]}
    assert {"water", "bridge"} <= kinds
    blocked = W.world_blocked(floor["width"], floor["height"], floor["tile"], floor["props"])
    spots = by_id(floor)
    tile = floor["tile"]
    (x0, x1), (y0, y1) = (sorted(spots[k]["x"] // tile for k in ("waterloo", "charing-cross")), sorted(spots[k]["y"] // tile for k in ("waterloo", "charing-cross")))
    assert any(blocked[y][x] == "1" for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)), "water lies between them"
    assert cell(floor, "charing-cross") in walkable(floor) and cell(floor, "waterloo") in walkable(floor)    # and a bridge joins them


def test_fake_paris_has_its_stations_a_seine_with_bridges_and_a_fire_in_each_block(cities):
    floor = cities["paris"]
    spots = by_id(floor)
    kinds = {}
    for key, spot in spots.items():
        kinds.setdefault(spot["category"], []).append(key)
    assert sorted(kinds) == ["sign", "station", "terminus"] and len(kinds["terminus"]) == 6                    # transport only
    assert spots["gare-du-nord"]["y"] < spots["gare-de-lyon"]["y"] < spots["montparnasse"]["y"] + 1              # north to south
    assert spots["saint-lazare"]["x"] < spots["gare-du-nord"]["x"] < spots["gare-de-lyon"]["x"]                  # west to east
    assert spots["montparnasse"]["x"] < spots["jussieu"]["x"] < spots["bastille"]["x"]                          # west to east, south of the river
    assert {"water", "bridge", "fire"} <= {p["kind"] for p in floor["props"]}
    fires = [p for p in floor["props"] if p["kind"] == "fire"]
    assert 20 <= len(fires) <= 40
    tile = floor["tile"]
    assert len({(p["x"] // tile // 8, p["y"] // tile // 8) for p in fires}) == len(fires)                         # one per block of eight tiles


def test_osaka_has_its_stations_a_yodo_river_with_bridges_and_a_shadow_in_each_block(cities):
    floor = cities["osaka"]
    spots = by_id(floor)
    kinds = {}
    for key, spot in spots.items():
        kinds.setdefault(spot["category"], []).append(key)
    assert sorted(kinds) == ["sign", "station", "terminus"] and len(kinds["terminus"]) == 6
    assert spots["shin-osaka"]["y"] < spots["osaka-umeda"]["y"] < spots["namba"]["y"] < spots["abeno"]["y"]
    assert spots["nishikujo"]["x"] < spots["osaka-umeda"]["x"] < spots["kyobashi"]["x"]
    assert {"water", "bridge", "shadow"} <= {p["kind"] for p in floor["props"]}
    shadows = [p for p in floor["props"] if p["kind"] == "shadow"]
    assert 20 <= len(shadows) <= 45
    tile = floor["tile"]
    assert len({(p["x"] // tile // 8, p["y"] // tile // 8) for p in shadows}) == len(shadows)


def test_no_city_lists_a_religious_building(cities):
    words = ("大聖堂", "寺院", "教会", "聖堂", "神社", "寺", "モスク", "霊廟")
    assert not [s["id"] for floor in cities.values() for s in floor["spots"] if any(w in s["label"] + s["body"] for w in words)]


def test_the_nogard_sign_stands_by_a_station_and_turns_into_a_dragon(cities):
    floor = cities["london"]
    sign = by_id(floor)["nogard"]
    assert (sign["label"], sign["flip"], sign["category"], sign["sign"]) == ("nogard", "🐉", "sign", "wood")
    assert sign["label"][::-1] == "dragon"                                                                        # dragon, backwards
    stations = [s for s in floor["spots"] if s["category"] in ("terminus", "station")]            # the stations, not the other signs
    tile = floor["tile"]
    nearest = min(math.hypot(s["x"] - sign["x"], s["y"] - sign["y"]) for s in stations) / tile
    assert nearest <= 3                                                                                           # within three tiles (450 m)
    assert len([s for s in floor["spots"] if "flip" in s]) == 1
    assert sign["x"] % tile == 0 and sign["y"] % tile == 0                                                        # on a corner of the grid


def test_the_demo_page_and_the_cli_carry_the_cities():
    import project_pages
    import pysaiyanweboo as ui
    page = project_pages.world_page(ui)                            # 🌍 tools/#tokyo
    for text in ("丸の内中央口", "リバースロンドン", "Fake Paris", "Parallel Tokyo", 'data-category="exit"', 'data-category="terminus"',
                 'data-flip="🐉"'):
        assert text in page
    spec_result = run_cli(ROOT / "scripts/world.py", "example", "cities")
    assert spec_result.returncode == 0, spec_result.stderr
    spec = spec_result.stdout
    assert json.loads(spec)["floors"][0]["place"]["points"][0]["id"] == "marunouchi-c"
    html_result = run_cli(ROOT / "scripts/world.py", "page", "-", stdin=spec)
    assert html_result.returncode == 0, html_result.stderr
    html = html_result.stdout
    assert "八重洲北口" in html and "ウォータールー" in html and "サン・ラザール駅" in html          # a spot of each city from the CLI
    assert "タワー・ブリッジ" not in html and "エッフェル塔" not in html                               # transport only


# ═══ 🤝 shared board ══════════════════════════════════════════════════════════════════════════════════════
# Opt-in shared board contract; no network calls or public writes.

def spec():
    value = W.example_data('world')
    value['board']['shared_issue'] = 'myon-bioinformatics/PySaiyanWeBoo/123'
    return value


def test_opt_in_and_local_form():
    value = spec()
    html = W.world_html(value)
    assert 'ui-board-post' in html and 'ui-board-shared' in html
    assert 'issues/123#new_comment_field' in html
    assert 'credentials' not in html  # secrets are never embedded in HTML
    assert 'target="_blank" rel="noopener noreferrer"' in html
    assert W.world_validate(W.world_validate(value)) == W.world_validate(value)
    del value['board']['shared_issue']
    assert 'data-shared-refresh' not in W.world_html(value)


@pytest.mark.parametrize('bad', ['', 'https://github.com/a/b/1', 'a/b/0', 'a/b/-1', 'a/b/1?token=x', 'a/b/1/extra', True, {}, 'a/../../1', 'a/../1', 'a/./1'])
def test_invalid_target(bad):
    value = spec()
    value['board']['shared_issue'] = bad
    with pytest.raises(ValueError):
        W.world_validate(value)


def test_shared_node():
    # Appended to world.js: sharedLines, sharedWait and bindIssueBulletin with a fake fetch, clock and panel.
    shared_harness = r"""const assert = (await import('node:assert/strict')).default;
assert.equal(sharedLines([{body:'<img src=x onerror=alert(1)>',user:{login:'alice'},created_at:'today'}])[0].text,'<img src=x onerror=alert(1)>');
assert.throws(()=>sharedLines({}));
assert.deepEqual(sharedLines([{body:'  \n\t',user:{login:'a'}},{body:'\u0000',user:{login:'b'}}]),[]);
assert.equal(sharedLines([{body:'valid',user:{login:'a'}},{body:' ',user:{login:'b'}}])[0].text,'valid');
assert.equal(sharedLines(Array.from({length:110},(_,i)=>({body:String(i),user:{login:'a'}})))[0].text,'99');
assert.equal(sharedLines([{body:'x',user:null}]).length,0);
assert.equal(sharedWait({headers:new Headers({'retry-after':'300'})},1000),301000);
assert.equal(sharedWait({headers:new Headers({'x-ratelimit-remaining':'0','x-ratelimit-reset':'999'})},1000),999000);
let now=1000,calls=0,listener,fail=false;
Date.now=()=>now;
const status={},list={replaceChildren(...nodes){this.nodes=nodes}},button={addEventListener(type,cb){listener=cb}},panel={isConnected:true,dataset:{api:'https://api.github.com/repos/a/b/issues/1/comments?per_page=100'},querySelector(s){return s.includes('refresh')?button:s.includes('status')?status:list}};
globalThis.document={createElement(){return {}}};
globalThis.fetch=async(url,options)=>{calls++;assert.equal(options.credentials,'omit');assert.equal(options.method,'GET');if(fail)throw Error('offline');return {ok:true,headers:new Headers(),json:async()=>[{body:'hello',user:{login:'alice'},created_at:'today'}]}};
bindIssueBulletin(panel);
assert.equal(calls,0);
await listener();assert.equal(calls,1);assert.match(list.nodes[0].textContent,/alice.*hello/);
await listener();assert.equal(calls,1);assert.match(status.textContent,/待機/);
now+=120001;fail=true;await listener();assert.equal(calls,2);assert.match(status.textContent,/前回/);assert.match(list.nodes[0].textContent,/hello/);
console.log('shared board harness passed');"""
    node26() or pytest.skip('Node 26+ required')
    assert 'shared board harness passed' in node_js(world_js() + shared_harness).stdout


def test_approved_example_destination():
    value = W.example_data('world')
    assert value['board']['shared_issue'] == 'myon-bioinformatics/PySaiyanWeBoo/110'
    html = W.world_document(value)
    assert 'https://github.com/myon-bioinformatics/PySaiyanWeBoo/issues/110#new_comment_field' in html
    assert 'issues/123#new_comment_field' not in html


def test_spot_item_validates_and_renders_bag_menu():
    spec = {"schema": W.WORLD_SCHEMA, "id": "plain", "floors": [W.classroom_floor()]}
    assert 'ui-world-bag' not in W.world_html(spec) and 'ui-world-take' not in W.world_html(spec)
    spec["floors"][0]["spots"][0]["item"] = {"emoji": "🍠", "label": "サツマイモ", "body": "ヒルガオ科のいも。"}
    checked = W.world_validate(spec)
    assert checked["floors"][0]["spots"][0]["item"] == {"emoji": "🍠", "label": "サツマイモ", "body": "ヒルガオ科のいも。"}
    html = W.world_html(checked)
    assert 'data-menu="bag"' in html and 'class="ui-world-rows ui-world-bag"' in html
    assert 'class="ui-world-take"' in html and 'data-item-emoji="🍠"' in html and 'data-item-label="サツマイモ"' in html
    unnamed = _world()                                              # an item with no name of its own is what its spot shows
    unnamed["floors"][0]["spots"][0]["item"] = {"emoji": "🍠"}
    named = W.world_validate(unnamed)["floors"][0]["spots"][0]
    assert named["item"] == {"emoji": "🍠", "label": named["label"], "body": named["body"]}
    for bad in ({}, {"label": "x"}, {"emoji": "x", "label": "y"}, {"emoji": "🍠", "label": "y", "extra": 1}, "🍠"):
        bad_spec = _world()
        bad_spec["floors"][0]["spots"][0]["item"] = bad
        with pytest.raises(ValueError):
            W.world_validate(bad_spec)


def test_overworld_meadow_has_hirugaoka_and_sweet_potato_item():
    world = W.world_validate(W.example_data("overworld"))
    meadow = next(f for f in world["floors"] if f["id"] == "meadow")
    hirugaoka = next(s for s in meadow["spots"] if s["id"] == "meadow-hirugaoka")
    assert "昼ヶ丘" in hirugaoka["label"] and hirugaoka["item"]["emoji"] == "🍠" and "サツマイモ" in hirugaoka["item"]["label"]
    reach, blocked = _reach(meadow)
    cell = (hirugaoka["x"] // meadow["tile"], hirugaoka["y"] // meadow["tile"])
    assert cell in reach and blocked[cell[1]][cell[0]] == "0"


def test_move_confirm_and_blended_spot_labels():
    spec = _world()
    assert W.world_validate(spec)["move"] == "direct"
    assert 'data-move=' not in W.world_html(spec) and 'class="ui-world-go"' not in W.world_html(spec)
    spec["move"] = "confirm"
    assert W.world_validate(spec)["move"] == "confirm"
    html = W.world_html(spec)
    assert 'data-move="confirm"' in html and 'class="ui-world-go"' in html
    bad = _world()
    bad["move"] = "teleport"
    with pytest.raises(ValueError):
        W.world_validate(bad)
    css = W.world_css(_world())
    assert "background:transparent" in css and "text-shadow:" in css and "[data-selected]" in css




def test_standalone_bulletin_markup():
    project = "myon-bioinformatics/PySaiyanWeBoo/110"
    api, post = W.issue_bulletin_urls(project)
    assert api == "https://api.github.com/repos/myon-bioinformatics/PySaiyanWeBoo/issues/110/comments?per_page=100"
    assert post == "https://github.com/myon-bioinformatics/PySaiyanWeBoo/issues/110#new_comment_field"
    issue_html = W.issue_bulletin_html(project)
    assert api in issue_html and post in issue_html and "ページ内Post" not in issue_html


def test_standalone_bulletin_reader_and_issue_transport():
    node26() or pytest.skip("Node 26+ required")
    harness = r"""
      const assert=(await import('node:assert/strict')).default;
      let now=1000;Date.now=()=>now;
      globalThis.document={createElement(){return {}}};
      function makePanel(api){
       const refs={refresh:{addEventListener(type,cb){this.click=cb}},status:{},comments:{replaceChildren(...nodes){this.nodes=nodes}}};
       return {isConnected:true,dataset:{api},refs,querySelector(s){return refs[s.slice(13,-1)]}};
      }
      const generic=makePanel(),trustedRead=async(signal,observe)=>{
       assert.equal(signal.aborted,false);
       observe(new Headers());
       return {lines:[{author:'fixture',time:'today',text:'<b>plain text</b>'}],more:true};
      };
      bindBulletin(generic,trustedRead,{moreText:'external continuation'});
      assert.equal(generic.refs.comments.nodes,undefined);
      await generic.refs.refresh.click();
      assert.equal(generic.refs.comments.nodes[0].textContent,'fixture · today — <b>plain text</b>');
      assert.match(generic.refs.status.textContent,/external continuation/);
      for(const api of ['https://example.test/comments','https://api.github.com/repos/a/../issues/2/comments?per_page=100',
                        'https://api.github.com/repos/a/b/issues/2/comments?per_page=100&token=test','https://api.github.com/repos/a/b/issues/2/comments?per_page=100\n']){
       const rogue=makePanel(api);bindIssueBulletin(rogue);assert.equal(rogue.refs.refresh.click,undefined);
      }
      const api='https://api.github.com/repos/myon-bioinformatics/PySaiyanWeBoo/issues/110/comments?per_page=100';
      const issue=makePanel(api);let count=0,ok=true;
      globalThis.fetch=async(url,options)=>{
       count++;assert.equal(url,api);assert.equal(options.method,'GET');assert.equal(options.credentials,'omit');
       assert.equal(options.redirect,'error');assert.equal(options.referrerPolicy,'no-referrer');
       return {ok,status:ok?200:404,headers:new Headers(),
        json:async()=>[{body:'a comment on a closed issue',user:{login:'fixture'},created_at:'2030-01-01T00:00:00Z'}]};
      };
      bindIssueBulletin(issue);assert.equal(count,0);
      await issue.refs.refresh.click();assert.equal(count,1);
      assert.match(issue.refs.comments.nodes[0].textContent,/a comment on a closed issue/);
      now+=120001;ok=false;
      await issue.refs.refresh.click();assert.equal(count,2);
      assert.match(issue.refs.status.textContent,/前回/);
      assert.match(issue.refs.comments.nodes[0].textContent,/a comment on a closed issue/);
      console.log('standalone bulletin passed');
    """
    assert 'standalone bulletin passed' in node_js(W.ISSUE_BULLETIN_JS + harness).stdout


# ═══ 🎥 the camera page, the board and the catalogue (from PySaiyanWeBoo's tests/test_pages.py) ═══
WORLD = W.example_data("world")


@pytest.fixture(scope="module")
def html_tree():
    """Use CI's pinned BlueProbe source; follow-main/local suites may omit it."""
    source = ROOT / ".test-deps/blueprobe/blueprobe.py"
    if not source.is_file():
        reason = "BlueProbe standalone source is required for static HTML attribute acceptance"
        if os.environ.get("PORTFOLIO_REQUIRE_BLUEPROBE") == "1":
            pytest.fail(reason, pytrace=False)
        pytest.skip(reason + " (not staged in this optional local/follow-main suite)")
    return cli_args.load_vendored("portfolio_world_blueprobe", source).HtmlTree


@pytest.mark.parametrize("example", tuple(W.EXAMPLES))
@pytest.mark.parametrize("embedded", [False, True])
def test_world_html_has_no_duplicate_attributes(html_tree, example, embedded):
    tree = html_tree(W.world_html(W.example_data(example), embedded=embedded))
    assert not tree.duplicate_attributes, tree.duplicate_attributes


@pytest.mark.parametrize("post", [False, True])
@pytest.mark.parametrize("timed", [False, True])
def test_board_html_has_unique_attributes_and_preserves_input_hints(html_tree, post, timed):
    board = W.world_validate({**WORLD, "board": {**WORLD["board"], "post": post}})["board"]
    tree = html_tree(W._board_html(board, timed=timed))
    assert not tree.duplicate_attributes, tree.duplicate_attributes
    inputs = tree.css(".ui-board-post input[name=message]")
    assert len(inputs) == int(post)
    if post:
        assert inputs[0].attributes["autocomplete"] == "off"
        assert inputs[0].attributes["enterkeyhint"] == "send"
        assert inputs[0].attributes["maxlength"] == "60"


def test_board_html_duplicate_attribute_regression_is_observable(html_tree):
    board = W.world_validate({**WORLD, "board": {**WORLD["board"], "post": True}})["board"]
    html = W._board_html(board)
    # Reintroduce #465's identical-value duplicate in the actual generated input.
    assert 'autocomplete="off"' in html
    broken = html.replace('autocomplete="off"', 'autocomplete="off" autocomplete="off"', 1)
    finding, = html_tree(broken).duplicate_attributes
    assert (finding["tag"], finding["attribute"], finding["values"]) == (
        "input", "autocomplete", ["off", "off"],
    )


def _has_tzdata() -> bool:
    try:
        import zoneinfo
        zoneinfo.ZoneInfo("Europe/London")
        return True
    except Exception:
        return False


class WorldPageTests(unittest.TestCase):
    """One page, a camera: Python validates, does the arithmetic and writes HTML, CSS and a thin JS module."""

    def test_demo_world_is_valid_and_validation_is_idempotent(self):
        world = W.world_validate(WORLD)
        self.assertEqual(W.world_validate(world), world)
        self.assertEqual([f["id"] for f in world["floors"]], ["1f", "2f"])

    def test_invalid_worlds_are_rejected(self):
        spot = {"id": "a", "x": 8, "y": 8, "label": "A"}
        floor = {"id": "f", "label": "F", "width": 64, "height": 64, "spots": [spot]}
        bad = [
            {"schema": "other"}, {**WORLD, "extra": 1}, {"schema": W.WORLD_SCHEMA},
            {**WORLD, "id": "1bad"}, {**WORLD, "zoom_max": 9},
            {**WORLD, "shots": [{"id": "A", "label": "x", "title": "t"}]},
            {**WORLD, "shots": [{"id": "a", "label": "x", "title": "t", "bg": "red"}]},
            {**WORLD, "shots": [{"id": "a", "label": "x", "title": ""}]},
            {**WORLD, "floors": [{**floor, "spots": [{**spot, "x": 65}]}]},
            {**WORLD, "floors": [{**floor, "spots": [{**spot, "x": 1.5}]}]},
            {**WORLD, "floors": [{**floor, "spots": [spot, spot]}]},
            {**WORLD, "floors": [{**floor, "spots": []}]},
            {**WORLD, "floors": [{**floor, "width": 63}]},
            {**WORLD, "floors": [{**floor, "spots": [{**spot, "category": "Bad Cat"}]}]},
        ]
        for spec in bad:
            with self.subTest(spec=str(spec)[:80]), self.assertRaises(ValueError):
                W.world_validate(spec)

    def test_camera_math(self):
        self.assertAlmostEqual(W.fit_zoom(960, 640, 400, 300), 0.41666, places=4)
        self.assertEqual(W.clamp_focus(10, 10, 2, 960, 640, 400, 300), (100, 75))          # held inside the map
        self.assertEqual(W.clamp_focus(950, 630, 2, 960, 640, 400, 300), (860, 565))
        self.assertEqual(W.clamp_focus(0, 0, 0.25, 960, 640, 400, 300), (480, 320))        # smaller than the view: centered
        self.assertEqual(W.clamp_focus(480, 320, 1, 960, 640, 400, 300), (480, 320))

    def test_html_is_semantic_escaped_and_works_without_js(self):
        hostile = {**WORLD, "title": '<img src=x onerror=1>', "floors": [{**WORLD["floors"][0], "spots": [
            {"id": "a", "x": 8, "y": 8, "label": "<b>x</b>", "category": "info", "body": "<script>1</script>"}]}]}
        html = W.world_html(hostile)
        for raw in ("<b>x</b>", "<script>", "<img src=x"):
            self.assertNotIn(raw, html)
        self.assertEqual(html.count('class="ui-spot"'), 1)
        self.assertIn('href="#demo-spot-a"', html)
        self.assertIn('id="demo-spot-a"', html)
        full = W.world_html(WORLD)
        self.assertEqual(full.count('type="radio" name="demo-floor"'), 2)
        self.assertEqual(full.count('class="ui-spot"'), 6)
        self.assertEqual(full.count('class="ui-shot-mark"'), 4)
        self.assertEqual(full.count('class="ui-actor"'), 5)
        self.assertEqual(full.count('class="ui-sheet-item"'), 11)  # a sheet for every spot and every villager

    def test_css_has_one_rule_per_floor_category_and_shot(self):
        from pswlib import shared as psw_shared
        css = W.world_css(WORLD)
        world_only = W.world_css(WORLD, base=False)
        layer = "@layer components{"
        assert world_only.startswith(layer)
        assert world_only.endswith("}}")  # close the final rule and the layer
        self.assertNotIn(W.world_base_css(), world_only)
        self.assertEqual(css, layer + W.world_base_css() + world_only.removeprefix(layer))
        for fragment in ('#demo-floor-2f:checked) .ui-floor[data-floor="2f"]{display:block}',
                         '#demo-cat-value-food:checked) .ui-spot:not([data-category="food"]){display:none}',
                         '.ui-shot-mark[data-i="3"][data-lit])'):
            self.assertIn(fragment, css)
        for shot in WORLD["shots"]:
            self.assertGreaterEqual(psw_shared.contrast_ratio(W.ink_for(shot["bg"]), shot["bg"]), 4.5)
            self.assertIn(shot["bg"], css)

    def test_single_file_world_page(self):
        from pswlib import sources as psw_sources
        html = W.world_document(WORLD, theme="github-like")
        self.assertNotIn('rel="stylesheet"', html)
        self.assertEqual(html.count('<script type="module">'), 1)
        self.assertIn("globalThis.webUiWorld", html)
        self.assertIn(W.WORLD_JS, html)                       # 🌍 world.js is this repository's (scripts/world.py), inline
        with self.assertRaises(ValueError):
            psw_sources.module_asset("world.js")                         # PySaiyanWeBoo no longer carries it

    def test_villagers_walk_straight_at_constant_speed_pause_at_random_and_loop_seamlessly(self):
        for seed in range(60):
            for width, height, speed in ((960, 640, 48), (640, 640, 32), (320, 480, 64)):
                path = W.villager_path(seed, width, height, speed=speed)
                keys = path["keys"]
                self.assertEqual((keys[0][0], keys[-1][0]), (0.0, 100.0))
                self.assertEqual(keys[0][1:], keys[-1][1:])                       # the loop closes
                self.assertEqual(path, W.villager_path(seed, width, height, speed=speed))
                pauses = moves = 0
                for (p0, x0, y0), (p1, x1, y1) in zip(keys, keys[1:]):
                    self.assertGreaterEqual(p1, p0)
                    self.assertTrue(32 <= x1 <= width - 32 and 32 <= y1 <= height - 32, (seed, x1, y1))
                    seconds, dist = (p1 - p0) / 100 * path["duration"], math.hypot(x1 - x0, y1 - y0)
                    if dist == 0:
                        pauses += 1
                        self.assertTrue(0.9 <= seconds <= 4.1, (seed, seconds))   # a random stop of 1..4 s
                    else:
                        moves += 1
                        self.assertAlmostEqual(dist / seconds, speed, delta=speed * 0.02)   # constant speed
                self.assertEqual((moves, pauses), (5, 4))
        self.assertNotEqual(W.villager_path(1, 960, 640), W.villager_path(2, 960, 640))

    def test_travel_clock_and_board_math(self):
        self.assertEqual(W.travel_seconds(0, 0, 3, 4, 5), 1.0)
        self.assertEqual(W.travel_seconds(10, 10, 10, 10, 96), 0.0)
        self.assertEqual([W.minutes_until(*case) for case in ((600, 630), (600, 600), (1430, 10), (0, 1439))], [30, 0, 20, 1439])
        self.assertEqual([W.board_seconds(n) for n in (1, 64, 160, 400)], [8.0, 8.0, 20.0, 50.0])

    def test_gauge_clock_and_zone_rules(self):
        # 09:00..18:00 in ten cells at 10:00: one hour of nine has passed.
        self.assertEqual(W.gauge_state(600, 540, 1080, 10), (1, 11, "active"))
        self.assertEqual(W.gauge_state(540, 540, 1080, 10), (0, 0, "active"))              # the first minute is empty, not "before"
        self.assertEqual(W.gauge_state(1080, 540, 1080, 10), (10, 100, "after"))           # the end is full
        self.assertEqual(W.gauge_state(180, 540, 1080, 10), (0, 0, "before"))              # 03:00: the start is nearer than the end
        self.assertEqual(W.gauge_state(1260, 540, 1080, 10), (10, 100, "after"))           # 21:00: the end is nearer
        self.assertEqual(W.gauge_state(180, 540, 1260, 10)[2], "before")                   # equidistant: a tie counts as before
        self.assertEqual(W.gauge_state(60, 1320, 120, 8), (6, 75, "active"))               # 22:00..02:00 runs past midnight: 01:00 is 3 h of 4
        for start, end, cells in ((540, 1080, 10), (1320, 120, 8), (0, 1439, 20), (1439, 0, 3)):
            seen = [W.gauge_state(now, start, end, cells) for now in range(1440)]
            for filled, percent, phase in seen:
                self.assertTrue(0 <= filled <= cells and 0 <= percent <= 100 and phase in ("before", "active", "after"))
            active = [s for s in seen if s[2] == "active"]
            self.assertEqual(len(active), (end - start) % 1440)                                  # exactly the window is active
        self.assertEqual(W.gauge_cells(3, 5, ("A", "b")), "AAAbb")
        self.assertEqual(W.gauge_cells(0, 3, W.GAUGE_GLYPHS["hourglass"]), "⏳⏳⏳")
        self.assertEqual([W.clock_label(m) for m in (0, 9, 600, 1439)], ["00:00", "00:09", "10:00", "23:59"])
        self.assertEqual([W.utc_offset_label(m) for m in (0, 540, 330, -300, -210, 765, -720)],
                         ["UTC", "UTC+9", "UTC+5:30", "UTC-5", "UTC-3:30", "UTC+12:45", "UTC-12"])

    def test_gauge_is_validated_normalized_and_escaped(self):
        def board(*items, **flags):
            return {**WORLD, "board": {"title": "T", "items": list(items), **flags}}
        window = {"from": "09:00", "to": "18:00"}
        for bad in (
            {"text": "x", "gauge": {**window, "from": "9:00"}}, {"text": "x", "gauge": {**window, "to": "24:00"}},
            {"text": "x", "gauge": {"from": "09:00", "to": "09:00"}},                              # no window
            {"text": "x", "gauge": {**window, "cells": 2}}, {"text": "x", "gauge": {**window, "cells": 21}},
            {"text": "x", "gauge": {**window, "cells": True}}, {"text": "x", "gauge": {**window, "cells": "10"}},
            {"text": "x", "gauge": {**window, "glyphs": "sand"}},                                  # unknown preset
            {"text": "x", "gauge": {**window, "glyphs": ["A"]}}, {"text": "x", "gauge": {**window, "glyphs": ["A", "B", "C"]}},
            {"text": "x", "gauge": {**window, "glyphs": ["A", " "]}}, {"text": "x", "gauge": {**window, "glyphs": ["A", ""]}},
            {"text": "x", "gauge": {**window, "glyphs": ["A", "\x07"]}}, {"text": "x", "gauge": {**window, "glyphs": ["A", "B" * 9]}},
            {"text": "x", "gauge": {**window, "glyphs": ["A", 5]}}, {"text": "x", "gauge": {**window, "extra": 1}},
            {"text": "x", "gauge": "09:00-18:00"}, {"text": "x", "at": "10:00", "gauge": window},  # at and gauge are exclusive
        ):
            with self.subTest(bad=str(bad)[-70:]), self.assertRaises(ValueError):
                W.world_validate(board(bad))
        with self.assertRaises(ValueError):
            W.world_validate(board({"text": "x"}, offset_label="yes"))
        # Every preset works, defaults are filled in, and a custom pair keeps its own glyphs.
        for name, pair in W.GAUGE_GLYPHS.items():
            got = W.world_validate(board({"text": "x", "gauge": {**window, "glyphs": name}}))["board"]["items"][0]["gauge"]
            self.assertEqual(got["glyphs"], list(pair), name)
        plain = W.world_validate(board({"text": "x", "gauge": window}))
        self.assertEqual(plain["board"]["items"][0]["gauge"], {**window, "cells": 10, "glyphs": ["⌛", "⏳"]})
        self.assertEqual((plain["board"]["offset_label"], plain["board"]["zones"]), (False, []))
        self.assertEqual(W.world_validate(plain), plain)                                      # normalizing twice changes nothing
        custom = W.world_validate(board({"text": "x", "gauge": {**window, "glyphs": ["🔥", "🪵"], "cells": 5}}))
        self.assertEqual(custom["board"]["items"][0]["gauge"]["glyphs"], ["🔥", "🪵"])
        # Markup: the window and glyphs are data attributes (escaped), the cells start empty so the page works before its script runs.
        html = W.world_html(board({"text": "<b>Open</b>", "gauge": {**window, "glyphs": ['"<', "&>"], "cells": 3}}, offset_label=True))
        for raw in ("<b>Open</b>", 'data-done=""<"', 'data-todo="&>"'):
            self.assertNotIn(raw, html)
        self.assertIn('data-done="&quot;&lt;" data-todo="&amp;&gt;"', html)
        self.assertIn('data-from="09:00" data-to="18:00" data-cells="3"', html)
        self.assertIn('<span class="ui-board-cells" aria-hidden="true">&amp;&gt;&amp;&gt;&amp;&gt;</span> <span class="ui-board-pct">0%</span>', html)
        self.assertIn(" data-offset-label>", html)
        self.assertNotIn("data-offset-label", W.world_html(board({"text": "x"})))

    def test_gauge_unicode_visibility_and_scroll_budget(self):
        for glyph in ("\u200d", "\ufe0f", "\u0301", "\u200d\ufe0f", "\u3164", "\uffa0"):
            with self.subTest(glyph=repr(glyph)), self.assertRaises(ValueError):
                W._gauge_glyph(glyph)
        for glyph in ("👩\u200d💻", "🇯🇵", "1️⃣", "ABCDEFGH"):
            self.assertEqual(W._gauge_glyph(glyph), glyph)
        with self.assertRaisesRegex(ValueError, "requires from and to; cells and glyphs are optional"):
            W._world_gauge({"extra": 1})
        gauge = W._world_gauge({"from": "09:00", "to": "18:00", "cells": 3,
                                     "glyphs": ["ABCDEFGH", "👩\u200d💻"]})
        html = W._board_html({"title": "test", "items": [{"text": "x", "at": None, "zone": None, "gauge": gauge}],
                                   "post": False, "offset_label": False, "offset_minutes": None, "zones": []})
        self.assertIn('data-chars="31"', html)  # text + space + longest cells + " 100%"

    @unittest.skipUnless(_has_tzdata(), "needs the system tz database")
    def test_zone_table_follows_the_tz_database_and_known_transitions(self):
        import datetime as dt
        import zoneinfo
        utc = lambda *a: int(dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp())
        # Golden instants written down by hand (the first second of the new offset), not read back from zoneinfo.
        golden = {"Europe/London": [(utc(2026, 3, 29, 1), 0, 60), (utc(2026, 10, 25, 1), 60, 0)],
                  "America/New_York": [(utc(2026, 3, 8, 7), -300, -240), (utc(2026, 11, 1, 6), -240, -300)],
                  "Australia/Sydney": [(utc(2026, 4, 4, 16), 660, 600), (utc(2026, 10, 3, 16), 600, 660)]}
        for tz, cases in golden.items():
            rows = W.zone_rows(tz)
            for at, before, after in cases:
                with self.subTest(tz=tz, at=at):
                    self.assertEqual((W.zone_offset(rows, at - 1), W.zone_offset(rows, at)), (before, after))
        self.assertEqual(W.zone_rows("Asia/Tokyo"), (utc(2020, 1, 1), 540))               # no changes: the start row only
        self.assertEqual(W.zone_offset(W.zone_rows("Asia/Kathmandu"), utc(2026, 6, 1)), 345)
        # Every row is exact against the database, and so are thousands of random instants (reproducible seed).
        rng = random.Random(20261103)
        lo, hi = utc(2020, 1, 1), utc(2040, 1, 1)
        for tz in ("Europe/London", "America/New_York", "Australia/Sydney", "Asia/Kolkata", "America/Sao_Paulo", "Pacific/Auckland", "Africa/Cairo"):
            rows, zone = W.zone_rows(tz), zoneinfo.ZoneInfo(tz)
            oracle = lambda t: int(dt.datetime.fromtimestamp(t, dt.timezone.utc).astimezone(zone).utcoffset().total_seconds() // 60)
            for t, offset in zip(rows[2::2], rows[3::2]):
                self.assertEqual((oracle(t - 1) == offset, oracle(t) == offset), (False, True), (tz, t))
            for _ in range(1500):
                t = rng.randrange(lo, hi)
                self.assertEqual(W.zone_offset(rows, t), oracle(t), (tz, t))
        london = W.zone_rows("Europe/London")
        self.assertEqual((W.zone_offset(london, 0), W.zone_offset(london, 4_000_000_000)), (0, 0))   # outside the window: nearest end
        for bad in ("Mars/Base", "../etc/passwd", "Asia//Tokyo", "", "Asia/Tokyo ", 5, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                W.zone_rows(bad)

    @unittest.skipUnless(_has_tzdata(), "needs the system tz database")
    def test_board_zones_are_validated_and_rendered_with_their_tables(self):
        zones = [{"id": "tokyo", "label": "Tokyo", "tz": "Asia/Tokyo"}, {"id": "london", "label": "<b>London</b>", "tz": "Europe/London"}]
        def board(*items, zones=zones):
            return {**WORLD, "board": {"title": "T", "items": list(items), "zones": zones}}
        for bad in (board({"text": "x"}, zones=[{**zones[0], "tz": "Mars/Base"}]), board({"text": "x"}, zones=[zones[0], zones[0]]),
                    board({"text": "x"}, zones=[{**zones[0], "id": "Tokyo"}]), board({"text": "x"}, zones=[{**zones[0], "extra": 1}]),
                    board({"text": "x"}, zones=[{**zones[0], "id": f"z{i}"} for i in range(7)]), board({"text": "x"}, zones="Asia/Tokyo"),
                    board({"text": "x", "at": "10:00", "zone": "paris"}),                        # a zone the board does not have
                    board({"text": "x", "zone": "tokyo"}),                                       # a zone needs at or gauge
                    board({"text": "x", "at": "10:00", "zone": 5})):
            with self.subTest(bad=str(bad["board"])[-70:]), self.assertRaises(ValueError):
                W.world_validate(bad)
        spec = board({"text": "Opens", "at": "09:00", "zone": "tokyo"}, {"text": "Open", "gauge": {"from": "09:00", "to": "18:00"}, "zone": "london"},
                     {"text": "Local", "at": "09:00"})
        world = W.world_validate(spec)
        self.assertEqual(W.world_validate(world), world)
        self.assertEqual([i["zone"] for i in world["board"]["items"]], ["tokyo", "london", None])
        html = W.world_html(spec)
        self.assertNotIn("<b>London</b>", html)
        for z in world["board"]["zones"]:
            match = re.search(rf'data-zone-id="{z["id"]}" data-rows="([^"]*)"', html)
            self.assertEqual(json.loads(match.group(1)), list(W.zone_rows(z["tz"])))
        self.assertEqual(html.count('data-at="09:00" data-zone="tokyo"'), 2)                    # the visible line and its twin
        self.assertEqual(html.count('data-cells="10" data-zone="london"'), 2)
        self.assertEqual(html.count('data-at="09:00"></span>'), 2)                              # no zone: the viewer's own clock
        self.assertEqual(html.count('class="ui-board-zones"'), 1)                                # the clocks share one row
        self.assertNotIn("ui-board-zone", W.world_html({**WORLD, "board": {"title": "T", "items": [{"text": "x"}]}}))

    def test_world_script_caches_only_display_preferences_favorites_and_item_ids_and_requests_only_for_the_opt_in_shared_section(self):
        # What a visitor writes stays in the page: no cookies, beacons or sockets, no place names. The one thing kept is a small cache of the
        # chosen language, name-layer preference, starred places, collected item IDs and the chosen emoji (#848: a reload does not ask again) in this browser
        # (localStorage, key "ui-world:<id>"; board messages are never written).
        # The one network call is the shared section's refresh button (opt in with shared_issue): an anonymous GET without credentials, cache or referrer.
        # The board may read the browser zone for its clock display. Allow only the shared
        # observation expression. The persistence and network checks below cover the full script.
        clock_zone = "Intl.DateTimeFormat().resolvedOptions().timeZone"
        self.assertEqual(W.WORLD_JS.count(clock_zone), 1)
        remaining = W.WORLD_JS.replace(clock_zone, "", 1)
        for word in ("sessionStorage", "indexedDB", "cookie", "XMLHttpRequest", "sendBeacon", "WebSocket",
                     "caches", "Intl", "timeZone", "geolocation", "pushState", "postMessage", "Worker"):
            self.assertNotIn(word, remaining, word)  # replaceState only edits the #spot fragment
        # Only an explicitly chosen photo is an object URL on an img. No video
        # camera request or frame extraction, display, recording or export.
        self.assertEqual(re.findall(r"navigator\.(\w+)", W.WORLD_JS), [])
        self.assertNotIn("getUserMedia", W.WORLD_JS)
        self.assertNotIn("srcObject", W.WORLD_JS)
        self.assertNotIn("createElement('video')", W.WORLD_JS)
        self.assertIn("file.accept='image/*'", W.WORLD_JS)
        self.assertIn("URL.revokeObjectURL(url)", W.WORLD_JS)
        for word in ("canvas", "drawImage", "FileReader", "ImageCapture", "MediaRecorder", "toDataURL", "toBlob", "createImageBitmap", "arrayBuffer", "readAsDataURL"):
            self.assertTrue(word not in W.WORLD_JS, word)
        keep = re.search(r"function keeper\(key\)\{.*?\]\}", W.WORLD_JS, re.S)   # 💾 only through PSWB's keeper (one copy of it)
        self.assertEqual(len(re.findall(r"function keeper\(key\)", W.WORLD_JS)), 1)
        self.assertFalse(re.search(r"localStorage\.|\b(?:get|set|remove)Item\(", W.WORLD_JS.replace(keep[0], "").replace(W.WORLD_RPG_JS, "")))
        self.assertEqual(sorted(set(re.findall(r"save\(\{(\w+)", W.WORLD_JS))), ["alpha", "avatar", "bag", "fav", "lang", "names"])  # only these six fields are written
        self.assertIn("'ui-world:'+el.id", W.WORLD_JS)
        self.assertEqual(W.WORLD_JS.count("fetch("), 1)
        for needle in ('method:"GET"', 'credentials:"omit"', 'cache:"no-store"', 'referrerPolicy:"no-referrer"'):
            self.assertIn(needle, W.ISSUE_BULLETIN_JS)
        self.assertIn("fetch(", W.ISSUE_BULLETIN_JS)
        plain = {**WORLD, "board": {**WORLD["board"], "shared_issue": None}}
        for needle in ("api.github.com", "data-shared-refresh", "ui-board-shared"):
            self.assertNotIn(needle, W.world_html(plain))
            self.assertIn(needle, W.world_html(WORLD))

    def test_actors_player_and_board_are_validated_and_escaped(self):
        floor = WORLD["floors"][0]
        actor = {"id": "x", "emoji": "🐈", "label": "L"}
        bad = [
            {**WORLD, "floors": [{**floor, "actors": [{**actor, "emoji": "A"}]}]},                     # plain text is not a character
            {**WORLD, "floors": [{**floor, "actors": [{**actor, "emoji": "<b>"}]}]},
            {**WORLD, "floors": [{**floor, "actors": [{**actor, "speed": 1}]}]},
            {**WORLD, "floors": [{**floor, "actors": [{**actor, "id": "gate"}]}]},                     # ids are shared with spots
            {**WORLD, "floors": [{**floor, "actors": [{**actor, "id": f"a{i}"} for i in range(17)]}]},
            {**WORLD, "floors": [{**floor, "player": {"emoji": "🧙", "x": 9999, "y": 0}}]},
            {**WORLD, "floors": [{**floor, "player": {"emoji": "x" * 17, "x": 0, "y": 0}}]},                # a visitor's label is at most 16 characters
            {**WORLD, "board": {"title": "T", "items": []}},
            {**WORLD, "board": {"title": "T", "items": [{"text": "x", "at": "25:00"}]}},
            {**WORLD, "board": {"title": "T", "items": [{"text": "x", "at": "9:00"}]}},
        ]
        for spec in bad:
            with self.subTest(spec=str(spec)[-80:]), self.assertRaises(ValueError):
                W.world_validate(spec)
        hostile = {**WORLD, "board": {"title": "<i>", "items": [{"text": "<script>1</script>", "at": "10:30"}]},
                   "floors": [{**floor, "actors": [{**actor, "label": "<b>x</b>", "body": "<img src=x>"}]}]}
        html = W.world_html(hostile)
        for raw in ("<script>", "<b>x</b>", "<img src=x>", "<i>"):
            self.assertNotIn(raw, html)
        css = W.world_css(hostile)
        self.assertIn("@keyframes ui-walk-demo-x{0.0%{transform:translate(", css)
        self.assertIn("#demo-actor-x{animation:ui-walk-demo-x ", css)
        self.assertIn("prefers-reduced-motion", css)

    def test_visitor_lines_are_cleaned_to_plain_text_and_the_form_is_opt_in(self):
        cases = {"  hello   world  ": "hello world", "a\tb\nc": "a b c", "\x00\x07x": "x", "": None, "   ": None, 5: None,
                 "x" * 100: "x" * 60, "\U0001f600 ok": "\U0001f600 ok", "\U0001f9d1\u200d\U0001f33e hi": "\U0001f9d1\u200d\U0001f33e hi",
                 "a\u3000b\u00a0c": "a b c", "z\u200bz": "zz", "p\x85q": "pq", "<b>x</b>": "<b>x</b>"}
        for raw, expected in cases.items():
            self.assertEqual(W.clean_message(raw), expected, repr(raw))
        self.assertEqual(W.clean_message("abcdef", limit=3), "abc")
        self.assertIn('class="ui-board-post"', W.world_html(WORLD))
        quiet = {**WORLD, "board": {**WORLD["board"], "post": False}}
        self.assertNotIn("ui-board-post", W.world_html(quiet))
        with self.assertRaises(ValueError):
            W.world_validate({**WORLD, "board": {**WORLD["board"], "post": "yes"}})


class WorldRepairTests(unittest.TestCase):
    def test_all_category_has_unique_ids(self):
        import copy
        from html.parser import HTMLParser
        spec = copy.deepcopy(WORLD)
        spec['floors'][0]['spots'][0]['category'] = 'all'
        class Ids(HTMLParser):
            def __init__(self):
                super().__init__(); self.ids = []
            def handle_starttag(self, tag, attrs):
                self.ids.extend(v for k, v in attrs if k == 'id')
        parser = Ids(); parser.feed(W.world_html(spec))
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertIn('demo-cat-value-all', parser.ids)
        self.assertIn('#demo-cat-value-all:checked', W.world_css(spec))


def test_shot_color_rules_are_scoped_to_each_world():
    one = {'schema': 'world/1', 'id': 'one', 'shots': [{'id': 'a', 'label': 'A', 'title': 'A', 'bg': '#112233'}]}
    two = {**one, 'id': 'two', 'shots': [{**one['shots'][0], 'bg': '#334455'}]}
    css_one, css_two = W.world_css(one), W.world_css(two)
    assert '#one-shots:has' in css_one
    assert '#two-shots:has' in css_two
    assert '.ui-world-shots:has' not in css_one + css_two


def test_board_duration_rounding_matches_browser_half_up():
    assert W.board_seconds(66) == 8.3


class OverworldRpgTests(unittest.TestCase):
    """Overworld RPG spec validation, PSWB/Node parity, walkability, and script privacy checks."""

    def test_rpg_validate_round_trips_and_rejects_bad_refs(self):
        spec = W.example_data("overworld")
        validated = W.world_validate(spec)
        self.assertEqual(W.world_validate(validated)["rpg"], validated["rpg"])
        for label, mutate in (
            ("unknown rpg floor", lambda r: r.__setitem__("floors", ["no-such-floor"])),
            ("invalid rpg floor", lambda r: r.__setitem__("floors", [["meadow"]])),
            ("unknown npc spot", lambda r: r["npcs"].__setitem__("missing-npc", r["npcs"]["meadow-npc-cat"])),
            ("unknown loot spot", lambda r: r["loot"].__setitem__("missing-loot", r["loot"]["meadow-drop-herb"])),
            ("unknown enemy spot", lambda r: r["enemies"].__setitem__("missing-enemy", r["enemies"]["meadow-enemy-slime"])),
            ("underscore quest id", lambda r: r["quests"][0].__setitem__("id", "bad_id")),
            ("unknown quest floor", lambda r: r["quests"].__setitem__(0, {**r["quests"][-1], "target": "no-such-floor"})),
            ("bad quiz choice count", lambda r: r["quizzes"][0].__setitem__("choices", ["a", "b"])),
            ("bad quiz correct index", lambda r: r["quizzes"][0].__setitem__("correct", 3)),
            ("bad item_type", lambda r: r["loot"]["meadow-drop-herb"].__setitem__("item_type", "laser")),
        ):
            bad = W.example_data("overworld")
            mutate(bad["rpg"])
            with self.subTest(label=label), self.assertRaises(ValueError):
                W.world_validate(bad)

    def test_rpg_oracles_match_pysaiyanweboo_and_node(self):
        import shutil
        import subprocess
        for seed in (0, 1, 20261126, 0xFFFFFFFF):
            self.assertEqual(W.next_seed(seed), W.play_random(seed))
        self.assertTrue(W.rpg_orb_effect(0)["idle"])
        self.assertEqual(W.rpg_orb_effect(10)["orbs"], list(W.COUNTER_ATTACK_ORBS) + [W.COUNTER_ATTACK_ORBS[0]])
        self.assertEqual(W.rpg_orb_effect(4, heal=True)["label"], "💚 Heal 4")
        self.assertEqual(W.rpg_level_for_exp(0)["level"], 1)
        self.assertEqual(W.rpg_level_for_exp(30)["level"], 2)
        self.assertEqual(W.rpg_level_for_exp(9999)["level"], 10)
        node = shutil.which("node")
        if not node:
            self.skipTest("node binary unavailable")
        pure_js = W.radar_module() + W.WORLD_RPG_JS.replace("bindRpgWorlds();\n", "")
        probe = (
            pure_js
            + "\nconsole.log(JSON.stringify({"
            + "seeds: [0, 1, 20261126, 4294967295].map(worldRandomWord),"
            + "orbs: [rpgOrbEffect(0), rpgOrbEffect(10), rpgOrbEffect(4, true)],"
            + "levels: [0, 29, 30, 75, 9999].map(rpgLevelForExp),"
            + "dmg: [rpgDamage(10, 2, 123456), rpgDamage(10, 2, 123456, {multPct: 160, guarding: true})]"
            + "}));\n"
        )
        res = subprocess.run([node, "--input-type=module", "-e", probe], capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        self.assertEqual(data["seeds"], [W.next_seed(s) for s in (0, 1, 20261126, 0xFFFFFFFF)])
        self.assertEqual(data["orbs"], [W.rpg_orb_effect(0), W.rpg_orb_effect(10), W.rpg_orb_effect(4, heal=True)])
        self.assertEqual(data["levels"], [W.rpg_level_for_exp(e) for e in (0, 29, 30, 75, 9999)])
        self.assertEqual(data["dmg"], [W.rpg_damage(10, 2, 123456), W.rpg_damage(10, 2, 123456, mult_pct=160, guarding=True)])

    def test_overworld_all_lands_spots_are_walkable_and_reachable(self):
        spec = W.world_validate(W.example_data("overworld"))
        for floor in spec["floors"]:
            if not floor.get("tile"):
                continue
            rows = W.world_blocked(floor["width"], floor["height"], floor["tile"], floor["props"])
            px, py = floor["player"]["x"] // floor["tile"], floor["player"]["y"] // floor["tile"]
            reach = W.world_reach(rows, (px, py))
            for spot in floor["spots"]:
                sx, sy = spot["x"] // floor["tile"], spot["y"] // floor["tile"]
                with self.subTest(floor=floor["id"], spot=spot["id"]):
                    self.assertEqual(rows[sy][sx], "0")
                    self.assertIn((sx, sy), reach)

    def test_world_rpg_script_has_no_network_or_inner_html_keeps_one_key_and_non_rpg_is_untouched(self):
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "fetch(",
                          "XMLHttpRequest", "WebSocket", "sendBeacon", "sessionStorage", "indexedDB", "document.cookie", "<canvas"):
            self.assertNotIn(forbidden, W.WORLD_RPG_JS)
        # 🧙 the adventure's one key per world (the journal's save line): read once where the world starts, written when it changes
        self.assertIn('const keep="ui-world-rpg:"+el.id', W.WORLD_RPG_JS)
        self.assertEqual(re.findall(r"localStorage\.\w+\(\w+", W.WORLD_RPG_JS), ["localStorage.setItem(keep", "localStorage.getItem(keep"])
        school_doc = W.world_document(W.example_data("school"))
        self.assertNotIn("ui-rpg-", school_doc)
        self.assertNotIn("bindWorldRpg", school_doc)
        overworld_doc = W.world_document(W.example_data("overworld"))
        self.assertIn("ui-rpg-hud", overworld_doc)
        self.assertIn("bindWorldRpg", overworld_doc)


class ReverseLondonRpgTests(unittest.TestCase):
    def test_the_game_bar_stays_on_the_floors_it_is_played_on(self):
        """rpg.floors: Reverse London's 🎮 bar and its shorter map are London's; Tokyo keeps the shell's map height, Paris and Osaka their own bars."""
        spec = W.example_data("cities")
        self.assertEqual(W.world_validate(spec)["rpg"]["floors"], ["london"])
        css = W.world_css(spec)
        self.assertIn('.ui-world[data-shell][data-rpg-active]{--ui-world-h:min(50vh,464px)}', css)
        self.assertNotIn('.ui-world[data-shell][data-rpg]{--ui-world-h:', css)
        for own in ("paris", "osaka"):
            self.assertIn(f"#cities-map[data-shell]:has(#cities-floor-{own}:checked){{--ui-world-h:min(44vh,452px)}}", css)
        for kind in ("overworld", "nagoya"):                                      # omitted floors keeps the whole world active
            self.assertNotIn("floors", W.world_validate(W.example_data(kind))["rpg"])
        selected = ["tokyo", "london"]
        checked = W.world_validate({**spec, "rpg": {**spec["rpg"], "floors": selected}})
        self.assertEqual(checked["rpg"]["floors"], selected)
        self.assertIsNot(checked["rpg"]["floors"], selected)
        self.assertEqual(W.world_validate(checked)["rpg"], checked["rpg"])
        for floors in ([], ["nowhere"], ["london", "london"], "london", [["london"]], [{}], [7]):
            with self.subTest(floors=floors), self.assertRaises(ValueError):
                W.world_validate({**spec, "rpg": {**spec["rpg"], "floors": floors}})

    def test_reverse_london_rpg_structure(self):
        cities = W.world_validate(W.example_data("cities"))
        self.assertIn("rpg", cities)
        rpg = cities["rpg"]
        self.assertEqual(rpg["floors"], ["london"])
        self.assertEqual(W.world_validate(cities)["rpg"], rpg)
        self.assertEqual(len(rpg["dragons"]), 6)
        for sid in ("london-rl-dragon-pyth", "london-rl-dragon-wing", "london-rl-dragon-queryu",
                    "london-rl-dragon-cachere", "london-rl-dragon-nogard", "london-rl-dragon-dragoon"):
            self.assertIn(sid, rpg["dragons"])
            d = rpg["dragons"][sid]
            self.assertEqual(d["bond_max"], 30)
            self.assertTrue(d["relic_label"])
            self.assertIn("cross_effect", d)
            stats_sum = d["cross_effect"].get("atk", 0) + d["cross_effect"].get("def", 0) + d["cross_effect"].get("hp", 0)
            self.assertGreater(stats_sum, 0)

        # 5 NPCs, 5 drops, 4 chests, 2 enemies
        london = next(f for f in cities["floors"] if f["id"] == "london")
        self.assertEqual(len(london["spots"]), 58)
        self.assertEqual([a["id"] for a in london["actors"]], ["owl"])
        by_category = {}
        for s in london["spots"]:
            by_category.setdefault(s["category"], []).append(s["id"])
        self.assertEqual(len(by_category["npc"]), 5)
        self.assertEqual(len(by_category["item"]), 9)
        self.assertEqual(set(by_category["dragon"]), set(rpg["dragons"]))
        self.assertEqual(len(by_category["battle"]), 2)

    def test_rpg_dragon_stage_thresholds(self):
        self.assertEqual(W.rpg_dragon_stage(0)["stage"], 0)
        self.assertEqual(W.rpg_dragon_stage(0)["emoji"], "🥚")
        self.assertEqual(W.rpg_dragon_stage(5)["stage"], 1)
        self.assertEqual(W.rpg_dragon_stage(5)["emoji"], "🐣")
        self.assertEqual(W.rpg_dragon_stage(15)["stage"], 2)
        self.assertEqual(W.rpg_dragon_stage(15)["emoji"], "🐲")
        self.assertEqual(W.rpg_dragon_stage(30)["stage"], 3)
        self.assertEqual(W.rpg_dragon_stage(30)["emoji"], "🐉")

    def test_cross_world_synergy_and_nogard_relic(self):
        overworld = W.world_validate(W.example_data("overworld"))
        synergy = overworld["rpg"]["synergy"]
        self.assertIn("cities-spot-london-rl-dragon-nogard", synergy)
        nogard = synergy["cities-spot-london-rl-dragon-nogard"]
        self.assertEqual(nogard["atk"], 22)
        self.assertEqual(nogard["skill"]["label"], "リバース・ドラグーン")
        self.assertEqual(nogard["skill"]["mult_pct"], 320)


class NagoyaRpgTests(unittest.TestCase):
    def test_nagoya_spec_validation(self):
        nagoya = W.world_validate(W.example_data("nagoya"))
        self.assertIn("rpg", nagoya)
        rpg = nagoya["rpg"]
        self.assertEqual([f["id"] for f in nagoya["floors"]], ["nagoya-map", "nagoya-city"])
        self.assertEqual(len(nagoya["floors"][0]["spots"]), 33)
        self.assertEqual(len(nagoya["floors"][0]["actors"]), 0)

        # Fame and Deeds
        self.assertEqual(rpg["fame"]["target"], 95)
        self.assertEqual(len(rpg["deeds"]), 7)
        deed_ids = {d["id"] for d in rpg["deeds"]}
        self.assertEqual(deed_ids, {"clean-trash", "cheer-call", "give-ball", "morning-prep", "history-quiz", "dome-sponsor", "mall-shopping"})
        total_fame = sum(d["fame"] for d in rpg["deeds"])
        self.assertEqual(total_fame, 125)

        # NPCs and help
        self.assertEqual(len(rpg["npcs"]), 8)
        ouendan = rpg["npcs"]["nagoya-npc-ouendan"]
        self.assertTrue(ouendan["on_contact"])
        self.assertEqual(ouendan["help"]["deed_id"], "cheer-call")
        self.assertEqual(ouendan["help"]["fame"], 15)

        boy = rpg["npcs"]["nagoya-npc-boy"]
        self.assertEqual(boy["help"]["req_item"], "nagoya-drop-ball")

        craftsman = rpg["npcs"]["nagoya-npc-craftsman"]
        self.assertEqual(craftsman["help"]["req_item"], "nagoya-drop-trash")

        self.assertNotIn("nagoya-dome", rpg["npcs"])
        dome = rpg["npcs"]["nagoya-farm-ballpark"]
        self.assertEqual(dome["speaker"], "ナゴヤ球場")
        self.assertEqual(dome["emoji"], "⚾")
        self.assertTrue(dome["on_contact"])
        self.assertEqual(dome["help"]["deed_id"], "dome-sponsor")
        self.assertEqual(dome["help"]["cost"], 30)
        self.assertEqual(dome["help"]["fame"], 25)
        self.assertTrue(dome["help"]["repeatable"])

        dome_spot = next(s for s in nagoya["floors"][0]["spots"] if s["id"] == "nagoya-dome")
        self.assertEqual(dome_spot.get("mark"), "🏟️")

        aeon = rpg["npcs"]["nagoya-aeon-mall"]
        self.assertTrue(aeon["on_contact"])
        self.assertTrue(aeon["shop"])
        shopping = next(d for d in rpg["deeds"] if d["id"] == "mall-shopping")
        self.assertEqual(shopping["npc_id"], "nagoya-aeon-mall")
        self.assertTrue(shopping["on_purchase"])

        # Shop: 3 cafe + 5 aeon = 8 items
        self.assertEqual(len(rpg["shop"]), 8)
        cafe_items = [s for s in rpg["shop"] if s.get("spot_id") == "nagoya-npc-cafe"]
        aeon_items = [s for s in rpg["shop"] if s.get("spot_id") == "nagoya-aeon-mall"]
        self.assertEqual(len(cafe_items), 3)
        self.assertEqual(len(aeon_items), 5)

        # Enemies: boss at hisaya
        self.assertIn("nagoya-hisaya", rpg["enemies"])
        self.assertTrue(rpg["enemies"]["nagoya-hisaya"]["boss"])

        # Loot: 5 drops + 4 chests = 9 items
        self.assertEqual(len(rpg["loot"]), 9)
        drops = [k for k, v in rpg["loot"].items() if v["kind"] == "drop"]
        chests = [k for k, v in rpg["loot"].items() if v["kind"] == "chest"]
        self.assertEqual(len(drops), 5)
        self.assertEqual(len(chests), 4)

        self.assertFalse(rpg.get("dragons"))

        # Quests and Badges
        self.assertEqual(len(rpg["quests"]), 7)
        self.assertEqual(len(rpg["badges"]), 7)
        badge_ids = {b["id"] for b in rpg["badges"]}
        self.assertIn("dome-patron", badge_ids)
        self.assertIn("aeon-shopper", badge_ids)

    def test_every_deed_the_game_can_complete_is_a_save_field(self):
        """state.helpedDeeds is filled by an NPC's help action (npc.help.deed_id) and by a purchase deed that only rpg.deeds declares
        (on_purchase); the save layout must name every one of them or a save made after that deed is refused on restore."""
        rpg = W.world_validate(W.example_data("nagoya"))["rpg"]
        declared = [d["id"] for d in rpg["deeds"]]
        helped = {n["help"]["deed_id"] for n in rpg["npcs"].values() if "help" in n}
        purchased = {d["id"] for d in rpg["deeds"] if d.get("on_purchase")}
        self.assertEqual(len(declared), len(set(declared)))
        self.assertEqual(purchased, {"mall-shopping"})
        self.assertFalse(purchased & helped, "a purchase deed has no help action: only rpg.deeds names it")
        self.assertLessEqual(helped, set(declared))
        self.assertEqual(set(declared), helped | purchased)
        self.assertIn("...(rpg.deeds||[]).map(d=>d.id)", W.rpg_module())

    def test_fan_fame_rank_thresholds(self):
        self.assertEqual(W.rpg_fan_fame_rank(0)["rank"], "見習いファン")
        self.assertEqual(W.rpg_fan_fame_rank(0)["emoji"], "🥉")
        self.assertEqual(W.rpg_fan_fame_rank(19)["rank"], "見習いファン")
        self.assertEqual(W.rpg_fan_fame_rank(20)["rank"], "熱心な応援団員")
        self.assertEqual(W.rpg_fan_fame_rank(20)["emoji"], "🥈")
        self.assertEqual(W.rpg_fan_fame_rank(44)["rank"], "熱心な応援団員")
        self.assertEqual(W.rpg_fan_fame_rank(45)["rank"], "聖地ナゴヤの名物ファン")
        self.assertEqual(W.rpg_fan_fame_rank(45)["emoji"], "🥇")
        self.assertEqual(W.rpg_fan_fame_rank(69)["rank"], "聖地ナゴヤの名物ファン")
        self.assertEqual(W.rpg_fan_fame_rank(70)["rank"], "全国に轟くファンの鑑")
        self.assertEqual(W.rpg_fan_fame_rank(70)["emoji"], "💎")
        self.assertEqual(W.rpg_fan_fame_rank(94)["rank"], "全国に轟くファンの鑑")
        self.assertEqual(W.rpg_fan_fame_rank(95)["rank"], "世界一のファンの鑑")
        self.assertEqual(W.rpg_fan_fame_rank(95)["emoji"], "👑")
        self.assertEqual(W.rpg_fan_fame_rank(120)["rank"], "世界一のファンの鑑")

    def test_no_forbidden_religious_words_in_nagoya_spec(self):
        forbidden = ("大聖堂", "寺院", "教会", "聖堂", "神社", "寺", "モスク", "霊廟")
        nagoya = W.example_data("nagoya")
        import json
        dumped = json.dumps(nagoya, ensure_ascii=False)
        for word in forbidden:
            self.assertNotIn(word, dumped)

    def test_cross_world_synergy_has_nagoya_relics(self):
        overworld = W.world_validate(W.example_data("overworld"))
        cities = W.world_validate(W.example_data("cities"))
        for world_data in (overworld, cities):
            synergy = world_data["rpg"]["synergy"]
            self.assertIn("nagoya-spot-nagoya-chest-bat", synergy)
        for world_data in (overworld, W.world_validate(W.example_data("nagoya"))):
            relic = world_data["rpg"]["synergy"]["cities-spot-london-rl-dragon-dragoon"]
            self.assertEqual(relic["skill"]["label"], "ドラグーンスカイバースト")


class FakeParisRescueTests(unittest.TestCase):
    """Fake Paris Firefighting Hero & Gamification: pure Python oracles, Node parity, and data invariants."""

    def test_cities_spec_has_rescue_and_validation_is_idempotent(self):
        cities = W.example_data("cities")
        world = W.world_validate(cities)
        self.assertEqual(W.world_validate(world), world)
        rescue = world["rescue"]
        self.assertEqual(rescue["floor"], "paris")
        self.assertEqual(rescue["boss_cell"], [21, 31])
        self.assertEqual(len(rescue["nodes"]), 19)
        self.assertEqual(len(rescue["jets"]), 3)
        self.assertEqual(len(rescue["shop"]), 3)
        self.assertEqual(len(rescue["quests"]), 8)
        self.assertEqual(len(rescue["badges"]), 7)
        self.assertEqual(len(rescue["quizzes"]), 0)

    def test_rescue_nodes_and_fires_are_walkable_and_reachable_from_start(self):
        world = W.world_validate(W.example_data("cities"))
        floor = next(f for f in world["floors"] if f["id"] == "paris")
        tile = floor["tile"]
        blocked = W.world_blocked(floor["width"], floor["height"], tile, floor["props"])
        start = (floor["player"]["x"] // tile, floor["player"]["y"] // tile)
        reach = W.world_reach(blocked, start)
        self.assertEqual(start, (24, 4))
        for nd in world["rescue"]["nodes"]:
            with self.subTest(node=nd["id"]):
                self.assertEqual(blocked[nd["ty"]][nd["tx"]], "0")
                self.assertIn((nd["tx"], nd["ty"]), reach)
        # Verify 25 scattered fires exist and boss cell sits on a fire
        fires = [(p["x"] // tile, p["y"] // tile) for p in floor["props"] if p["kind"] == "fire"]
        self.assertEqual(len(fires), 25)
        self.assertIn(tuple(world["rescue"]["boss_cell"]), fires)

    def test_rescue_texts_contain_no_religious_or_forbidden_words(self):
        forbidden = ("大聖堂", "寺院", "教会", "聖堂", "神社", "寺", "モスク", "霊廟", "エッフェル塔", "タワー・ブリッジ")
        rescue_str = json.dumps(W.example_data("cities")["rescue"], ensure_ascii=False)
        for word in forbidden:
            self.assertNotIn(word, rescue_str)

    def test_node_rescue_parity_matches_python_and_pysaiyanweboo_oracles(self):
        for seed in (0, 1, 20261127, 0xFFFFFFFF):
            self.assertEqual(W.next_seed(seed), W.play_random(seed))
        self.assertTrue(W.rescue_orb_effect(0)["idle"])
        self.assertEqual(W.rescue_orb_effect(8, cool=True)["label"], "💦 冷却 8")
        self.assertEqual(W.rescue_rank_for_exp(0)["level"], 1)
        self.assertEqual(W.rescue_rank_for_exp(35)["level"], 2)
        self.assertEqual(W.rescue_rank_for_exp(600)["level"], 7)
        node = shutil.which("node")
        if not node:
            self.skipTest("node binary unavailable")
        pure_js = W.radar_module() + W.WORLD_RESCUE_JS.replace("bindRescueWorlds();\n", "")
        probe = (
            pure_js
            + '\nconst seeds = [0, 1, 20261127, 4294967295].map(s => worldRandomWord(s));\n'
            + 'const orbs = [rescueOrbEffect(0), rescueOrbEffect(8, true), rescueOrbEffect(6, false)];\n'
            + 'const ranks = [0, 34, 35, 90, 600, 9999].map(e => rescueRankForExp(e));\n'
            + 'const fires = [rescueFireProfile(0, 20, 4), rescueFireProfile(24, 21, 31)];\n'
            + 'const splash = [rescueSplash(8, 123456), rescueSplash(14, 654321, {multPct: 180})];\n'
            + 'const flare = [rescueFlareHit(7, 2, 112233), rescueFlareHit(11, 4, 334455, {guarding: true})];\n'
            + 'const garden = worldGarden(20261127, [5, 5, 5, 5, 5]);\n'
            + 'console.log(JSON.stringify({seeds, orbs, ranks, fires, splash, flare, garden}));\n'
        )
        res = subprocess.run([node, "--input-type=module", "-e", probe], capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        self.assertEqual(data["seeds"], [W.next_seed(s) for s in (0, 1, 20261127, 0xFFFFFFFF)])
        self.assertEqual(data["orbs"], [W.rescue_orb_effect(0), W.rescue_orb_effect(8, cool=True), W.rescue_orb_effect(6, cool=False)])
        self.assertEqual(data["ranks"], [W.rescue_rank_for_exp(e) for e in (0, 34, 35, 90, 600, 9999)])
        self.assertEqual(data["fires"], [W.rescue_fire_profile(0, 20, 4), W.rescue_fire_profile(24, 21, 31)])
        self.assertEqual(data["splash"], [W.rescue_splash(8, 123456), W.rescue_splash(14, 654321, mult_pct=180)])
        self.assertEqual(data["flare"], [W.rescue_flare_hit(7, 2, 112233), W.rescue_flare_hit(11, 4, 334455, guarding=True)])
        self.assertEqual(data["garden"], W.counter_garden(20261127, [5, 5, 5, 5, 5]))

    def test_world_rescue_script_has_no_forbidden_tokens_and_school_is_untouched(self):
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "fetch(",
                          "XMLHttpRequest", "WebSocket", "sendBeacon", "localStorage", "sessionStorage", "indexedDB", "document.cookie", "<canvas"):
            self.assertNotIn(forbidden, W.WORLD_RESCUE_JS)
        cities_doc = W.world_document(W.example_data("cities"))
        self.assertIn("ui-rescue-hud", cities_doc)
        self.assertIn("bindWorldRescue", cities_doc)
        school_doc = W.world_document(W.example_data("school"))
        self.assertNotIn("ui-rescue-hud", school_doc)
        self.assertNotIn("bindWorldRescue", school_doc)

    def test_rescue_validation_rejects_malformed_specs(self):
        floors = W.world_validate(W.example_data("cities"))["floors"]
        valid = W.example_data("cities")["rescue"]
        bad_specs = [
            "not-a-dict",
            {**valid, "floor": "nonexistent"},
            {**valid, "boss_cell": [99, 99]},
            {**valid, "hero": {"hp": -1}},
            {**valid, "nodes": []},
            {**valid, "nodes": [{**valid["nodes"][0], "tx": 0, "ty": 0}]},  # out-of-bounds or blocked
            {**valid, "quizzes": [{"prompt": "Q", "correct": 0, "explanation": "A", "choices": ["only two"]}]},
            {**valid, "unknown_key": True},
        ]
        for bad in bad_specs:
            with self.subTest(bad=bad if isinstance(bad, str) else list(bad)):
                with self.assertRaises(ValueError):
                    W.rescue_validate(bad, floors=floors)


class OsakaDetectiveTests(unittest.TestCase):
    def test_cities_spec_has_detective_and_validation_is_idempotent(self):
        cities = W.example_data("cities")
        world = W.world_validate(cities)
        self.assertEqual(W.world_validate(world), world)
        detective = world["detective"]
        self.assertEqual(detective["floor"], "osaka")
        self.assertEqual(detective["boss_cell"], [32, 33])
        self.assertEqual(len(detective["nodes"]), 20)
        self.assertEqual(len(detective["tactics"]), 3)
        self.assertEqual(len(detective["shop"]), 3)
        self.assertEqual(len(detective["quests"]), 8)
        self.assertEqual(len(detective["badges"]), 7)
        self.assertEqual(len(detective["quizzes"]), 1)

    def test_shared_radar_module_and_half_tile_rounding(self):
        specs = [W.example_data("cities")] * 2
        modules = W.world_game_modules(specs, "")
        self.assertEqual(modules.count("function nearestWorldTarget("), 1)
        self.assertNotIn("nearestWorldTarget", W.world_game_modules([W.example_data("school")], ""))
        self.assertIn("bindWorldEducation", W.world_game_modules([W.example_data("school")], ""))
        target = {"id": "target", "x": 80, "y": 0}
        self.assertEqual(W.nearest_target(0, 0, [target], 32)["tiles"], 3)

    @unittest.skipUnless(shutil.which("node"), "node binary unavailable")
    def test_the_radar_points_where_python_points(self):
        """🧭 Every offset of a 31 × 31 tile field, and random ones between: the page's arrow and distance are ``nearest_target``'s."""
        rng = random.Random(20261229)
        spots = [[32 * x, 32 * y] for x in range(-15, 16) for y in range(-15, 16)] + [[rng.randint(-600, 600), rng.randint(-600, 600)] for _ in range(400)]
        direction = re.search(r"^export (function direction\(.+)$", W.WORLD_MOTION_JS, re.M)[1]
        probe = (W.radar_module() + direction + "\nglobalThis.webUiWorld={direction};\n"
                 + f"console.log(JSON.stringify({json.dumps(spots)}.map(([x,y])=>nearestWorldTarget(0,0,[{{id:'t',x,y}}],32))))")
        got = json.loads(subprocess.run(["node", "--input-type=module"], input=probe, capture_output=True, text=True, check=True).stdout)
        self.assertEqual(got, [W.nearest_target(0, 0, [{"id": "t", "x": x, "y": y}], 32) for x, y in spots])
        self.assertEqual([W.nearest_target(0, 0, [{"id": "t", "x": x, "y": 32}], 32)["arrow"] for x in (320, 64, 32)], ["➡️", "↘️", "📍"])

    def test_local_dogs_have_distinct_icons_and_areas(self):
        dogs = {}
        for scene in ("school", "overworld", "cities"):
            spec = W.world_validate(W.example_data(scene))
            for floor in spec["floors"]:
                actors = list(floor["actors"])
                if floor["id"] == "osaka":
                    actors.extend(spec["detective"]["nodes"])
                for actor in actors:
                    if actor["emoji"] in {"🐕", "🐕‍🦺", "🦮", "🐩"}:
                        dogs[scene, floor["id"], actor["id"]] = actor["emoji"]
                        if actor["id"] == "meadow-dog":
                            npc = spec["rpg"]["npcs"][actor["id"]]
                            self.assertEqual((npc["emoji"], npc["speaker"]), (actor["emoji"], actor["label"]))
        self.assertEqual(dogs, {("school", "yard", "dog"): "🐩",
                                ("overworld", "meadow", "meadow-dog"): "🦮",
                                ("cities", "tokyo", "patrol-dog"): "🐕",
                                ("cities", "osaka", "npc-trail-dog"): "🐕‍🦺"})

    def test_detective_nodes_and_shadows_are_walkable_and_reachable_from_start(self):
        world = W.world_validate(W.example_data("cities"))
        floor = next(f for f in world["floors"] if f["id"] == "osaka")
        tile = floor["tile"]
        blocked = W.world_blocked(floor["width"], floor["height"], tile, floor["props"])
        start = (floor["player"]["x"] // tile, floor["player"]["y"] // tile)
        reach = W.world_reach(blocked, start)
        station = next(s for s in floor["spots"] if s["id"] == "osaka-osaka-umeda")
        self.assertEqual(start, (station["x"] // tile, station["y"] // tile))
        for nd in world["detective"]["nodes"]:
            with self.subTest(node=nd["id"]):
                self.assertEqual(blocked[nd["ty"]][nd["tx"]], "0")
                self.assertIn((nd["tx"], nd["ty"]), reach)
        shadows = [(p["x"] // tile, p["y"] // tile) for p in floor["props"] if p["kind"] == "shadow"]
        self.assertGreaterEqual(len(shadows), 30)
        self.assertIn(tuple(world["detective"]["boss_cell"]), shadows)
        for sh in shadows:
            self.assertIn(sh, reach)

    def test_detective_texts_contain_no_religious_or_forbidden_words(self):
        forbidden = ("大聖堂", "寺院", "教会", "聖堂", "神社", "寺", "モスク", "霊廟", "エッフェル塔", "タワー・ブリッジ")
        detective_str = json.dumps(W.example_data("cities")["detective"], ensure_ascii=False)
        for word in forbidden:
            self.assertNotIn(word, detective_str)

    def test_node_detective_parity_matches_python_and_pysaiyanweboo_oracles(self):
        for seed in (0, 1, 20261127, 0xFFFFFFFF):
            self.assertEqual(W.next_seed(seed), W.play_random(seed))
        self.assertTrue(W.detective_orb_effect(0)["idle"])
        self.assertEqual(W.detective_orb_effect(8, logic=True)["label"], "🔍 閃き 8")
        self.assertEqual(W.detective_rank_for_exp(0)["level"], 1)
        self.assertEqual(W.detective_rank_for_exp(35)["level"], 2)
        self.assertEqual(W.detective_rank_for_exp(600)["level"], 7)
        node = shutil.which("node")
        if not node:
            self.skipTest("node binary unavailable")
        pure_js = W.radar_module() + W.WORLD_DETECTIVE_JS.replace("bindDetectiveWorlds();\n", "")
        probe = (
            pure_js
            + '\nconst seeds = [0, 1, 20261127, 4294967295].map(s => worldRandomWord(s));\n'
            + 'const orbs = [detectiveOrbEffect(0), detectiveOrbEffect(8, true), detectiveOrbEffect(6, false)];\n'
            + 'const ranks = [0, 34, 35, 90, 600, 9999].map(e => detectiveRankForExp(e));\n'
            + 'const clues = [detectiveClueProfile(0, 15, 4, 20261127), detectiveClueProfile(34, 32, 33, 20261127, {bossCell: [32, 33]} )];\n'
            + 'const strike = [detectiveStrike(8, 123456), detectiveStrike(14, 654321, {multPct: 180})];\n'
            + 'const hit = [detectiveContradictionHit(7, 2, 112233), detectiveContradictionHit(11, 4, 334455, {guarding: true})];\n'
            + 'const garden = worldGarden(20261127, [5, 5, 5, 5, 5]);\n'
            + 'console.log(JSON.stringify({seeds, orbs, ranks, clues, strike, hit, garden}));\n'
        )
        res = subprocess.run([node, "--input-type=module", "-e", probe], capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        self.assertEqual(data["seeds"], [W.next_seed(s) for s in (0, 1, 20261127, 0xFFFFFFFF)])
        self.assertEqual(data["orbs"], [W.detective_orb_effect(0), W.detective_orb_effect(8, logic=True), W.detective_orb_effect(6, logic=False)])
        self.assertEqual(data["ranks"], [W.detective_rank_for_exp(e) for e in (0, 34, 35, 90, 600, 9999)])
        self.assertEqual(data["clues"], [W.detective_clue_profile(0, 15, 4, 20261127), W.detective_clue_profile(34, 32, 33, 20261127, boss_cell=[32, 33])])
        self.assertEqual(data["strike"], [W.detective_strike(8, 123456), W.detective_strike(14, 654321, mult_pct=180)])
        self.assertEqual(data["hit"], [W.detective_contradiction_hit(7, 2, 112233), W.detective_contradiction_hit(11, 4, 334455, guarding=True)])
        self.assertEqual(data["garden"], W.counter_garden(20261127, [5, 5, 5, 5, 5]))

    def test_world_detective_script_has_no_forbidden_tokens_and_school_is_untouched(self):
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "fetch(",
                          "XMLHttpRequest", "WebSocket", "sendBeacon", "localStorage", "sessionStorage", "indexedDB", "document.cookie", "<canvas"):
            self.assertNotIn(forbidden, W.WORLD_DETECTIVE_JS)
        cities_doc = W.world_document(W.example_data("cities"))
        self.assertIn("ui-detective-hud", cities_doc)
        self.assertIn("bindWorldDetective", cities_doc)
        school_doc = W.world_document(W.example_data("school"))
        self.assertNotIn("ui-detective-hud", school_doc)
        self.assertNotIn("bindWorldDetective", school_doc)

    def test_detective_validation_rejects_malformed_specs(self):
        floors = W.world_validate(W.example_data("cities"))["floors"]
        valid = W.example_data("cities")["detective"]
        bad_specs = [
            "not-a-dict",
            {**valid, "floor": "nonexistent"},
            {**valid, "boss_cell": [99, 99]},
            {**valid, "hero": {"hp": -1}},
            {**valid, "nodes": []},
            {**valid, "nodes": [{**valid["nodes"][0], "tx": 0, "ty": 0}]},  # out-of-bounds or blocked
            {**valid, "quizzes": [{"prompt": "Q", "correct": 0, "explanation": "A", "choices": ["only two"]}]},
            {**valid, "unknown_key": True},
        ]
        for bad in bad_specs:
            with self.subTest(bad=bad if isinstance(bad, str) else list(bad)):
                with self.assertRaises(ValueError):
                    W.detective_validate(bad, floors=floors)
        for node in valid["nodes"]:   # 🔑 a misspelt key of any kind of node is named, not dropped
            with self.subTest(kind=node["kind"]), self.assertRaisesRegex(ValueError, f"{node['id']}.* has no greetings"):
                W.detective_validate({**valid, "nodes": [{**node, "greetings": "a"}]}, floors=floors)


# 📝 Worlds written as Markdown＋TOON: each variant of a manuscript, from as written to broken, is a world or is refused.
SCHOOL_TEXT = (ROOT / "docs/world-school.md").read_text(encoding="utf-8")


def _school_sections():
    head, *sections = re.split(r"^(?=## )", SCHOOL_TEXT, flags=re.M)
    return head, sections


def _school_variant(name):
    head, sections = _school_sections()
    if name.startswith("random-lines-seed-"):                    # 🎲 a talk line with TOON's delimiters and other scripts
        pick = random.Random(int(name.rsplit("-", 1)[1]))
        pool = 'abcXYZ019 :,-"\'[]{}#|日本語　🧬'
        line = "".join(pick.choice(pool) for _ in range(pick.randint(1, 60))).strip() or "x"
        quoted = W._toon.dump_toon({"k": [line]}).removeprefix("k[1]: ").removesuffix("\n")
        first = re.search(r"^( *)lines\[(\d+)\]: ", SCHOOL_TEXT, re.M)
        text = SCHOOL_TEXT.replace(first[0], f"{first[1]}lines[{int(first[2]) + 1}]: {quoted},", 1)
        return text, line
    gym = sections[1].replace("## 校庭", "## 体育館").replace("\n  id: yard\n", "\n  id: gym\n").replace("\n  label: 校庭\n", "\n  label: 体育館\n")
    gym = re.sub(r"(- id: |if_item: |\n {6}- id: )(?!gym)([a-z-]+)", lambda m: m[1] + "gym-" + m[2], gym)
    added_head = head.replace("floors[5]: classroom,yard,lab,library,computer-lab", "floors[6]: classroom,yard,lab,library,computer-lab,gym")
    return {
        "as-written": SCHOOL_TEXT,
        "prose-rewritten": re.sub(r"^(?!```|#|  |-|[a-z])(.+)$", "書き直した説明。", SCHOOL_TEXT, flags=re.M),
        "floor-added": added_head + "".join(sections) + "\n" + gym,
        "floors-reordered": head + "".join([sections[1], sections[0], *sections[2:]]),
        "no-world-block": re.sub(r"```toon\nworld:.*?```\n", "", head, flags=re.S) + "".join(sections),
        "two-world-blocks": head + head[head.index("```toon"):] + "".join(sections),
        "floor-without-block": head + "".join(sections) + "\n## 屋上\n\n屋上の説明だけ。\n",
        "floor-with-two-blocks": head + sections[0] + sections[1][sections[1].index("```toon"):] + "".join(sections[1:]),
        "key-beside-floor": head + sections[0].replace("```toon\nfloor:", "```toon\nnote: extra\nfloor:", 1) + "".join(sections[1:]),
        "world-holds-floors": head.replace("```toon\nworld:\n", "```toon\nworld:\n  floors[0]:\n", 1) + "".join(sections),
        "no-floors": head,
        "unknown-floor-in-order": head.replace("floors[5]: classroom,yard,lab,library,computer-lab", "floors[5]: classroom,yard,lab,library,gym") + "".join(sections),
        "item-from-nowhere": SCHOOL_TEXT.replace("if_item: classroom-note", "if_item: lost-note", 1),
        "answer-past-choices": SCHOOL_TEXT.replace("answer: 0", "answer: 3", 1),
        "spot-twice": head + "".join(sections) + "\n" + sections[0].replace("id: classroom\n", "id: classroom2\n", 1).replace("## 教室", "## 教室2", 1),
    }[name], None


SCHOOL_READ = ["as-written", "prose-rewritten", "floor-added", "floors-reordered", *(f"random-lines-seed-{seed}" for seed in range(6))]
SCHOOL_REFUSED = ["no-world-block", "two-world-blocks", "floor-without-block", "floor-with-two-blocks", "key-beside-floor",
                  "world-holds-floors", "no-floors", "unknown-floor-in-order", "item-from-nowhere", "answer-past-choices", "spot-twice"]


@pytest.mark.parametrize("name", SCHOOL_READ + SCHOOL_REFUSED)
def test_school_manuscript_variants_are_a_world_or_refused(name):
    text, line = _school_variant(name)
    if name in SCHOOL_REFUSED:
        assert text != SCHOOL_TEXT, name
        with pytest.raises(ValueError):
            W.world_validate(W.world_manuscript(text))
        return
    world = W.world_validate(W.world_manuscript(text))
    written = W.world_validate(W.example_data("school"))
    floors = [floor["id"] for floor in world["floors"]]
    assert world["id"] == "school" and set(floors) >= {"classroom", "yard", "lab", "library", "computer-lab"}
    if name in ("as-written", "prose-rewritten"):
        assert world == written                                     # prose is for the reader: the world is only its blocks
    if name == "floor-added":
        assert floors[-1] == "gym" and world["education"]["floors"][-1] == "gym"
        assert len(world["floors"][-1]["spots"]) == len(world["floors"][1]["spots"])
    if name == "floors-reordered":
        assert floors[:2] == ["yard", "classroom"]
    if line is not None:                                            # the line comes back exactly, delimiters and all
        assert line == world["floors"][0]["spots"][0]["talk"]["lines"][0]


def test_the_school_example_is_its_manuscript():
    assert W.example_data("school") == W.manuscript_world("school")
    once = W.world_validate(W.example_data("school"))
    assert [floor["id"] for floor in once["floors"]] == once["education"]["floors"]
    assert [heading[3:] for heading in re.findall(r"^## .+$", SCHOOL_TEXT, re.M)] == [floor["label"] for floor in once["floors"]]


WORLD_TEXT_MANUSCRIPT = (ROOT / "docs/world-text.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["as-written", "no-block", "two-blocks", "key-twice", "word-missing"])
def test_world_text_manuscript_variants_are_the_words_or_refused(name):
    text = {
        "as-written": WORLD_TEXT_MANUSCRIPT,
        "no-block": re.sub(r"```toon\ntext\[.*?```\n", "", WORLD_TEXT_MANUSCRIPT, flags=re.S),
        "two-blocks": re.sub(r"(```toon\ntext\[.*?```\n)", r"\1\1", WORLD_TEXT_MANUSCRIPT, flags=re.S),
        "key-twice": WORLD_TEXT_MANUSCRIPT.replace("\n  zoom,", "\n  avatar,", 1),
        "word-missing": WORLD_TEXT_MANUSCRIPT.replace("Badilisha emoji", '""', 1),
    }[name]
    if name != "as-written":
        assert text != WORLD_TEXT_MANUSCRIPT, name
        with pytest.raises(ValueError):
            W.world_text(text)
        return
    assert W.world_text(text) == W.WORLD_TEXT                 # 🌐 the chrome's words are only their manuscript


def test_the_talk_knowledge_is_its_manuscript_and_keeps_the_saved_topic_numbers():
    from scripts import world_shell
    graph = world_shell.dialogue_graph(W)
    assert list(graph["terms"])[:16] == ["昼ヶ丘", "サツマイモ", "ドラゴン", "木の看板", "リバースロンドン", "癒しの水", "火", "パリ", "MP", "設定",
                                         "復活の呪文", "竜の巻物", "探索の巻物", "敵", "未取得のどうぐ", "やくそう"]   # topic1..3 of a kept adventure are places in this list
    for fact in graph["facts"]:
        assert fact["text"] and all((ROOT / url.removeprefix(world_shell.MANUSCRIPTS)).is_file() for url in fact["urls"]), fact
    assert [fact.get("mode") for fact in graph["facts"][1:3]] == ["field", "battle"]


LESSONS_TEXT = (ROOT / "docs/world-lessons.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["as-written", "no-block", "two-blocks", "answer-past-choices", "choice-missing"])
def test_lessons_manuscript_variants_are_lessons_or_refused(name):
    text = {
        "as-written": LESSONS_TEXT,
        "no-block": re.sub(r"```toon\nlessons:.*?```\n", "", LESSONS_TEXT, flags=re.S),
        "two-blocks": LESSONS_TEXT + LESSONS_TEXT[LESSONS_TEXT.index("```toon"):],
        "answer-past-choices": LESSONS_TEXT.replace("correct: 0", "correct: 3", 1),
        "choice-missing": re.sub(r"\n *choices\[3\]:.*", "", LESSONS_TEXT, count=1),
    }[name]
    if name != "as-written":
        assert text != LESSONS_TEXT, name
        with pytest.raises(ValueError):
            W.school_lessons(text)
        return
    assert W.school_lessons(text) == W.SCHOOL_LESSONS                 # 🏫 the bank is only its manuscript


NAGOYA_TEXT = (ROOT / "docs/world-nagoya.md").read_text(encoding="utf-8")


def _nagoya_variant(name):
    """🏯 世界の尾張: two floors, then the RPG written as ``rpg:`` parts under their own ``##``."""
    head, *sections = re.split(r"^(?=## )", NAGOYA_TEXT, flags=re.M)
    floors, parts = sections[:2], sections[2:]
    if name.startswith("random-fame-seed-"):                       # 🎲 a deed's fame, read back as written
        fame = random.Random(int(name.rsplit("-", 1)[1])).randint(1, 999)
        return NAGOYA_TEXT.replace(",15,nagoya-npc-craftsman,", f",{fame},nagoya-npc-craftsman,", 1), fame
    npcs = next(part for part in parts if "\n  npcs:\n" in part)
    return {
        "as-written": NAGOYA_TEXT,
        "prose-rewritten": re.sub(r"^(?!```|#|  |-|[a-z])(.+)$", "書き直した説明。", NAGOYA_TEXT, flags=re.M),
        "parts-reordered": head + "".join(floors) + "".join(reversed(parts)),
        "parts-before-floors": head + "".join(parts) + "".join(floors),
        "part-twice": NAGOYA_TEXT + "\n" + npcs,
        "unknown-quiz-topic": NAGOYA_TEXT.replace("quizzes: 名古屋の文化", "quizzes: 火星の文化", 1),
        "part-not-a-game": NAGOYA_TEXT + "\n## 名前\n\n```toon\nnames:\n  style: dots\n```\n",
        "world-as-a-part": NAGOYA_TEXT + "\n## もう1つ\n\n```toon\nworld:\n  id: nagoya\n```\n",
        "rpg-only": head + "".join(parts),
        "deed-for-nobody": NAGOYA_TEXT.replace(",15,nagoya-npc-craftsman,", ",15,nagoya-npc-nobody,", 1),
        "map-spot-twice": NAGOYA_TEXT.replace("    nagoya-meieki-sky,", "    nagoya-station,", 1),
    }[name], None


NAGOYA_READ = ["as-written", "prose-rewritten", "parts-reordered", "parts-before-floors", *(f"random-fame-seed-{seed}" for seed in range(6))]
NAGOYA_REFUSED = ["part-twice", "unknown-quiz-topic", "part-not-a-game", "world-as-a-part", "rpg-only", "deed-for-nobody", "map-spot-twice"]


@pytest.mark.parametrize("name", NAGOYA_READ + NAGOYA_REFUSED)
def test_nagoya_manuscript_variants_are_a_world_or_refused(name):
    text, fame = _nagoya_variant(name)
    if name in NAGOYA_REFUSED:
        assert text != NAGOYA_TEXT, name
        with pytest.raises(ValueError):
            W.world_validate(W.world_manuscript(text))
        return
    world = W.world_validate(W.world_manuscript(text))
    written = W.world_validate(W.example_data("nagoya"))
    if fame is None:
        assert world == written                                     # the parts' order and the prose do not change the world
    else:
        assert next(deed["fame"] for deed in world["rpg"]["deeds"] if deed["id"] == "clean-trash") == fame
        assert world["floors"] == written["floors"]
    assert world["rpg"]["quizzes"] == W.SCHOOL_LESSONS["名古屋の文化"]   # 🏫 the blackboard topic, not a copy


@pytest.mark.parametrize("cell", ["count", "group", "needed"])
def test_an_empty_cell_of_a_manuscript_table_is_a_field_left_out(cell):
    row = re.search(r"^    nagoya-drop-toast,(.*),(gourmet|drop),(.*)$", NAGOYA_TEXT, re.M)[0]
    if cell == "needed":                                            # a spot has to have a label
        with pytest.raises(ValueError):
            W.world_validate(W.world_manuscript(NAGOYA_TEXT.replace(row, row.replace("名物小倉トースト", '""', 1), 1)))
        return
    spots = {spot["id"]: spot for spot in W.world_manuscript(NAGOYA_TEXT)["floors"][0]["spots"]}
    assert "" not in {value for spot in spots.values() for value in spot.values() if isinstance(value, str)}
    assert "mark" not in spots["nagoya-station"] and "item" not in spots["nagoya-station"]
    assert set(spots["nagoya-drop-toast"]["item"]) == {"emoji"}
    if cell == "group":                                             # item{emoji}: every cell empty, so there is no item
        bare = W.world_manuscript(NAGOYA_TEXT.replace(row, row.rsplit(",", 1)[0] + ',""', 1))["floors"][0]["spots"]
        assert "item" not in next(spot for spot in bare if spot["id"] == "nagoya-drop-toast")
        return
    quests = {quest["id"]: quest for quest in W.manuscript_world("nagoya")["rpg"]["quests"]}
    assert "count" not in quests["q-talk-ryuji"] and quests["q-fame-starter"]["count"] == 20


@pytest.mark.parametrize("name", ["overworld", "nagoya", "cities"])
def test_every_weakness_is_a_word_some_skill_of_the_world_says(name):
    rpg = W.world_validate(W.example_data(name))["rpg"]             # ✨ the page looks for foe.weakness in skill.desc
    said = [skill["desc"] for skill in rpg["skills"]] + [dragon["cross_effect"].get("skill_desc", "") for dragon in rpg.get("dragons", {}).values()]
    assert [foe["name"] for foe in rpg["enemies"].values() if not any(foe["weakness"] in desc for desc in said)] == []


def test_a_world_without_one_of_its_fields_is_a_world_or_refused():
    """🕳️ Any one kind of field left out (of the first row that has it): still a world, or a ValueError, never another error."""
    tried = set()

    def fields(value, kind=()):
        by_id = kind == ("tools",) or len(kind) == 2 and kind[1] in ("npcs", "loot", "enemies", "dragons", "synergy")   # rows by their id
        for key, cell in list(value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()):
            keyed = by_id or isinstance(value, list)
            yield from fields(cell, (*kind, "*" if keyed else key))
            if not keyed and (*kind, key) not in tried:
                tried.add((*kind, key))
                yield value, key

    for name in ("world", "school", "nagoya", "overworld", "cities"):   # the largest last: only what the others do not have
        spec = W.example_data(name)
        for row, key in fields(spec):
            kept = dict(row)
            del row[key]
            try:
                W.world_validate(spec)
            except ValueError:
                pass
            row.clear()
            row.update(kept)
        assert spec == W.example_data(name)
    assert {("rpg", "synergy", "*", "skill", "label"), ("rpg", "npcs", "*", "help", "deed_id"), ("floors", "*", "place", "points")} <= tried


def test_the_nagoya_example_is_its_manuscript():
    assert W.example_data("nagoya") == W.manuscript_world("nagoya")


def test_one_concept_one_emoji_and_no_visible_duplicates():
    from pswlib import shared as psw_shared
    icons = W.icon_registry((ROOT / "docs/icons.md").read_text(encoding="utf-8"))["icons"]
    assert len({icon["id"] for icon in icons}) == len(icons)
    assert {icon["scope"] for icon in icons} == {"site", "world"}
    by_emoji = {}
    for icon in icons:
        by_emoji.setdefault(psw_shared.emoji_key(icon["emoji"]), []).append(icon)
    for emoji, sharing in by_emoji.items():
        visible = [icon for icon in sharing if not icon["hidden_when"]]
        assert len(visible) <= 1, (emoji, [icon["id"] for icon in sharing])
    site = psw_chrome.chrome_html({"id": "site", "home": "/"})
    world = W.world_html(_world(), embedded=True)

    def rendered(markup, key):
        pattern = (r'<a class="ui-world-home"[^>]*>([^<]+)</a>' if key == "home" else
                   rf'<details class="ui-world-menu"[^>]*data-menu="{key}"[^>]*><summary[^>]*>([^<]+)</summary>')
        match = re.search(pattern, markup)
        assert match is not None, key
        return match.group(1)

    pairs = (("home", "home", "home"), ("settings", "settings", "settings"),
             ("more", "menu", "more"), ("spots", "places", "places"))
    actual_site, actual_world = set(), set()
    for action, site_key, world_key in pairs:
        site_glyph, world_glyph = rendered(site, action), rendered(world, action)
        assert site_glyph == W.registered_icon("site." + site_key)
        assert world_glyph == W.registered_icon("world." + world_key)
        actual_site.add(psw_shared.emoji_key(site_glyph))
        actual_world.add(psw_shared.emoji_key(world_glyph))
    assert len(actual_site) == len(actual_world) == len(pairs)
    assert actual_site.isdisjoint(actual_world)
    # 🌐 one 🌐, the screen's: an embedded world has none, and its 🛖 🕹️ are "this world's" in every language
    assert "data-lang" not in world and 'data-t="ownHome">' in world and 'data-t="ownSettings">' in world
    assert "data-lang" in W.world_html(_world()) and 'data-t="ownHome"' not in W.world_html(_world())


def test_icon_manuscript_is_the_renderer_and_queryu_input(monkeypatch):
    text = (ROOT / "docs/icons.md").read_text(encoding="utf-8")
    data = W.icon_registry(text)
    result = run_cli(ROOT / "scripts/world.py", "icons")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == data
    rows = {row["id"]: dict(row) for row in data["icons"]}
    rows["world.home"]["emoji"] = "🏡"
    monkeypatch.setattr(W, "_registered_icons", lambda: rows)
    html = W.world_html(_world(), embedded=True)
    assert re.search(r'<a class="ui-world-home"[^>]*>🏡</a>', html)
    with pytest.raises(ValueError, match="already used"):
        W.world_validate(_world(tools={"🏡": {"body": "x"}}))
    duplicate = text.replace("world.home,🛖,world,", "world.settings,🛖,world,")
    with pytest.raises(ValueError, match="duplicate icon concept"):
        W.icon_registry(duplicate)


VILLAGE_TEXT = (ROOT / "docs/world-overworld.md").read_text(encoding="utf-8")


def _village_variant(name):
    """🌍 村: six lands written as ``land:`` (theme and seed) with their spots, a real floor, then the RPG as ``rpg:`` parts."""
    head, *sections = re.split(r"^(?=## )", VILLAGE_TEXT, flags=re.M)
    floors, parts = sections[:7], sections[7:]
    if name.startswith("land-added-seed-"):                        # 🎲 a new land: only its theme and seed are written
        seed = random.Random(int(name.rsplit("-", 1)[1])).randint(1, 10 ** 6)
        return VILLAGE_TEXT + (f"\n## 🌲 森の奥\n\n```toon\nfloor:\n  id: grove\n  label: 🌲 森の奥\n  land:\n    theme: forest\n    seed: {seed}\n"
                               "  spots[1]:\n    - id: grove-town\n      x: 48\n      y: 48\n      label: 🏡 森の奥の家\n      body: 森の奥の家です。\n```\n"), seed
    return {
        "as-written": VILLAGE_TEXT,
        "prose-rewritten": re.sub(r"^(?!```|#|  |-|[a-z])(.+)$", "書き直した説明。", VILLAGE_TEXT, flags=re.M),
        "parts-reordered": head + "".join(floors) + "".join(reversed(parts)),
        "land-unknown-theme": VILLAGE_TEXT.replace("theme: forest", "theme: volcano", 1),
        "land-extra-key": VILLAGE_TEXT.replace("theme: forest\n", "theme: forest\n    size: 3\n", 1),
        "part-twice": VILLAGE_TEXT + "\n" + parts[0],
        "unknown-quiz-topic": VILLAGE_TEXT.replace("quizzes: 村の研究室", "quizzes: 海底の研究室", 1),
        "spot-twice": VILLAGE_TEXT.replace("    forest-landmark,", "    forest-town,", 1),
        "lands-only": head + "".join(floors[:6]),
    }[name], None


VILLAGE_READ = ["as-written", "prose-rewritten", "parts-reordered", "lands-only", *(f"land-added-seed-{seed}" for seed in range(6))]
VILLAGE_REFUSED = ["land-unknown-theme", "land-extra-key", "part-twice", "unknown-quiz-topic", "spot-twice"]


@pytest.mark.parametrize("name", VILLAGE_READ + VILLAGE_REFUSED)
def test_village_manuscript_variants_are_a_world_or_refused(name):
    text, seed = _village_variant(name)
    if name in VILLAGE_REFUSED:
        assert text != VILLAGE_TEXT, name
        with pytest.raises(ValueError):
            W.world_validate(W.world_manuscript(text))
        return
    world = W.world_validate(W.world_manuscript(text))
    written = W.world_validate(W.example_data("overworld"))
    if name == "lands-only":                                        # no rpg: parts: still a world to walk, with no adventure
        assert "rpg" not in world and world["floors"] == written["floors"][:6]
        return
    if seed is None:
        assert world == written                                     # the parts' order and the prose do not change the world
    else:                                                           # the terrain is the theme and seed's, the spot is as written
        grove = W.land_floor("forest", seed=seed, id="grove", label="🌲 森の奥")
        assert world["floors"][:-1] == written["floors"] and world["floors"][-1]["id"] == "grove"
        assert world["floors"][-1]["props"] == grove["props"] and [s["id"] for s in world["floors"][-1]["spots"]] == ["grove-town"]
    assert world["rpg"]["quizzes"] == W.SCHOOL_LESSONS["村の研究室"]


def test_the_village_example_is_its_manuscript():
    assert W.example_data("overworld") == W.manuscript_world("overworld")


CITIES_TEXT = (ROOT / "docs/world-cities.md").read_text(encoding="utf-8")


def _cities_variant(name):
    """🌆 Four cities, each a ``floor:`` with its own game (``education:``, ``rpg:``, ``rescue:``, ``detective:``) under its own ``##``."""
    head, *sections = re.split(r"^(?=## )", CITIES_TEXT, flags=re.M)
    floors = [s for s in sections if "```toon\nfloor:" in s]
    games = [s for s in sections if s not in floors]
    if name.startswith("random-exit-seed-"):                       # 🎲 a new exit A×10^-N degrees from Marunouchi Central, linked to it
        pick = random.Random(int(name.rsplit("-", 1)[1]))
        offset = pick.randint(1, 9) * 10 ** -pick.choice((3, 4))
        point = ("        - id: new-exit\n          label: 新しい出口\n          lat: " + repr(round(35.68134 + offset, 6)) +
                 "\n          lon: 139.7665\n          body: 新しくできた出口です。\n")
        text = CITIES_TEXT.replace("      exit[6]:\n", "      exit[7]:\n" + point, 1)
        return text.replace("    links[18]{from,to}:\n", "    links[19]{from,to}:\n      new-exit,marunouchi-c\n", 1), offset
    rescue = next(s for s in games if "```toon\nrescue:" in s)
    paris = next(s for s in floors if "\n  id: paris\n" in s)
    return {
        "as-written": CITIES_TEXT,
        "prose-rewritten": re.sub(r"^(?!```|#|  |-|[a-z])(.+)$", "書き直した説明。", CITIES_TEXT, flags=re.M),
        "games-after-cities": head + "".join(floors) + "".join(games),
        "game-twice": CITIES_TEXT + "\n" + rescue,
        "unknown-quiz-topic": CITIES_TEXT.replace("quizzes: ロンドンの研究室", "quizzes: ローマの研究室", 1),
        "fire-in-a-city-not-written": CITIES_TEXT.replace("\n  floor: paris\n", "\n  floor: rome\n", 1),
        "paris-left-out": CITIES_TEXT.replace(paris, ""),
        "exit-twice": CITIES_TEXT.replace("- id: marunouchi-n\n", "- id: marunouchi-c\n", 1),
        "road-to-nowhere": CITIES_TEXT.replace("      marunouchi-n,marunouchi-c\n", "      marunouchi-n,nowhere\n", 1),
    }[name], None


CITIES_READ = ["as-written", "prose-rewritten", "games-after-cities", *(f"random-exit-seed-{seed}" for seed in range(6))]
CITIES_REFUSED = ["game-twice", "unknown-quiz-topic", "fire-in-a-city-not-written", "paris-left-out", "exit-twice", "road-to-nowhere"]


@pytest.mark.parametrize("name", CITIES_READ + CITIES_REFUSED)
def test_cities_manuscript_variants_are_a_world_or_refused(name):
    text, offset = _cities_variant(name)
    if name in CITIES_REFUSED:
        assert text != CITIES_TEXT, name
        with pytest.raises(ValueError):
            W.world_validate(W.world_manuscript(text))
        return
    world = W.world_validate(W.world_manuscript(text))
    written = W.world_validate(W.example_data("cities"))
    if offset is None:
        assert world == written                                     # the games' order and the prose do not change the world
    else:                                                           # the new exit is a spot of Tokyo; the other cities stay as written
        tokyo = world["floors"][0]
        assert "tokyo-new-exit" in {spot["id"] for spot in tokyo["spots"]}
        assert world["floors"][1:] == written["floors"][1:] and len(tokyo["spots"]) == len(written["floors"][0]["spots"]) + 1
    assert world["rpg"]["quizzes"] == W.SCHOOL_LESSONS["ロンドンの研究室"]
    assert (world["education"]["floors"], world["rpg"]["floors"], world["rescue"]["floor"], world["detective"]["floor"]) == (["tokyo"], ["london"], "paris", "osaka")


def test_the_cities_example_is_its_manuscript():
    assert W.example_data("cities") == W.manuscript_world("cities")
    paris = next(floor["place"] for floor in W.example_data("cities")["floors"] if floor["id"] == "paris")
    assert [point["category"] for point in paris["points"]] == ["terminus"] * 6 + ["station"] * 13 + ["sign"] * 2   # a table per category
    assert paris["links"][0] == ["gare-du-nord", "poissonniere"] and paris["rivers"][0]["line"][0] == [48.833, 2.38]   # tables of pairs


@pytest.mark.parametrize("points", [" 東京駅", "\n      exit: 東口", "\n      exit[1]: 東口"])
def test_points_that_are_not_tables_of_points_are_refused(points):
    text = re.sub(r"^    points:\n(?:      .*\n)+", f"    points:{points}\n", CITIES_TEXT, count=1, flags=re.M)
    assert text != CITIES_TEXT
    with pytest.raises(ValueError):
        W.world_validate(W.world_manuscript(text))

def test_education_sheet_and_progress_escape_attribute_values():
    from html.parser import HTMLParser
    from scripts.world_education import education_sheet, education_progress

    class Attributes(HTMLParser):
        def __init__(self, value):
            super().__init__(convert_charrefs=True)
            self.elements = []
            self.feed(value)

        def handle_starttag(self, tag, attrs):
            self.elements.append((tag, dict(attrs)))

    wid = 'world"&'
    node_id = 'lesson" data-injected="x'
    floor_id = 'floor"&'
    coord = '1" data-injected="x'
    quiz = {"question": "Q", "choices": ["a", "b"], "answer": 0, "explain": "E"}
    node = {"id": node_id, "label": "lesson", "quiz": quiz, "talk": {"lines": ["hello"]}, "x": coord, "y": 2}
    expected = wid + "-spot-" + node_id
    sheet = Attributes(education_sheet(wid, node))
    assert next(attrs["data-world-quiz-id"] for _, attrs in sheet.elements if "data-world-quiz-id" in attrs) == expected
    assert next(attrs["data-study-talk"] for _, attrs in sheet.elements if "data-study-talk" in attrs) == expected
    world = {"id": wid, "education": {"title": "Learning", "floors": [floor_id]},
             "floors": [{"id": floor_id, "spots": [node], "actors": []}]}
    progress = Attributes(education_progress(world))
    attrs = next(attrs for _, attrs in progress.elements if "data-study-id" in attrs)
    assert attrs["data-study-id"] == expected and attrs["href"] == "#" + expected
    assert attrs["data-floor"] == floor_id and attrs["data-x"] == coord and attrs["data-y"] == "2"
    assert not any("data-injected" in attrs for _, attrs in sheet.elements + progress.elements)
