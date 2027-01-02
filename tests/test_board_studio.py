"""Manual placement uses FFSS's canonical record and ASCII Artist, not chess rules."""
import copy
from xml.etree import ElementTree as ET

import pytest

from scripts import board_studio as board


def authored_start():
    from scripts.cli_support import rich_markdown as rich
    return rich.app_data(rich.read("docs/site.md#model-studio"), "model-studio")["board_start"]


def test_manual_board_projection_and_toon_roundtrip():
    record = board.initial_record(authored_start())
    assert len(record['board']['templates']) == 6
    svg = ET.fromstring(board.shown(record)['svg'])
    ns = {'s': 'http://www.w3.org/2000/svg'}
    assert len(svg.findall('s:rect', ns)) == 64
    assert len(svg.findall('s:text', ns)) == 32
    assert board.restore(board.save(record)) == board.shown(record)
    moved = board.act(record, 'move', 'white-6-0', 4, 0)['record']
    assert moved['turn'] == 'white' and record == board.initial_record(authored_start())
    for row, column in ((1, 0), (8, 0), (-1, 0)):
        with pytest.raises(ValueError):
            board.act(moved, 'move', 'white-6-0', row, column)
    replaced = board.act(moved, 'replace', 'white-6-0', target='black-1-0')['record']
    assert len(replaced['board']['placements']) == 31
    swapped = board.act(replaced, 'swap', 'black-0-0', target='black-0-1')['record']
    by = {p['id']:p for p in swapped['board']['placements']}
    assert by['black-0-0']['column'] == 1 and by['black-0-1']['column'] == 0
    assert board.restore(board.save({**swapped, 'turn':'black'}))['record'] == {**swapped,'turn':'black'}


@pytest.mark.parametrize('change', ['turn', 'width', 'variant', 'orientation', 'template', 'overlap', 'extra'])
def test_manual_board_refuses_invalid_file_records(change):
    from ironlib.json_structure import dump_toon
    record = copy.deepcopy(board.initial_record(authored_start()))
    if change == 'turn': record['turn'] = 'auto'
    elif change == 'width': record['board']['width'] = 9
    elif change == 'variant': record['board']['placements'][0]['variant'] = 'unknown'
    elif change == 'orientation': record['board']['placements'][0]['quarter_turn'] = 1
    elif change == 'template': record['board']['templates'][0]['cells'] = [[0,0],[0,1]]
    elif change == 'overlap': record['board']['placements'][1]['column'] = 0
    else: record['clock'] = 60
    with pytest.raises(ValueError): board.restore(dump_toon(record))


def test_manual_board_timed_record_roundtrip_and_strict_validation():
    record = board.initial_record(authored_start())
    timed = {**record, 'clock': {'initial_ms': 60000, 'white_ms': 59000, 'black_ms': 60000}}
    assert board.restore(board.save(timed)) == board.shown(timed)
    assert board.act(timed, 'move', 'white-6-0', 4, 0)['record']['clock'] == timed['clock']
    ended = {**timed, 'ended': True, 'clock': {**timed['clock'], 'white_ms': 0}}
    assert board.restore(board.save(ended))['record'] == ended
    with pytest.raises(ValueError): board.act(ended, 'move', 'white-6-0', 4, 0)
    with pytest.raises(ValueError): board.save({**timed, 'ended': False})
    for invalid in (
        {**timed['clock'], 'initial_ms': True},
        {**timed['clock'], 'initial_ms': 3600001},
        {**timed['clock'], 'white_ms': 0},
        {**timed['clock'], 'black_ms': -1},
        {**timed['clock'], 'black_ms': 60001},
        {**timed['clock'], 'white_ms': 1.5},
        {**timed['clock'], 'running': True},
    ):
        with pytest.raises(ValueError): board.save({**timed, 'clock': invalid})


def test_board_and_card_use_one_native_shared_tab_group():
    from scripts import model_studio
    from scripts.cli_support import rich_markdown as rich
    manuscript = rich.read(model_studio.SOURCE)
    _, words, _ = rich.app_words(manuscript, "model-studio")
    rig = rich.app_data(manuscript, "model-studio")["rig"]
    html, script, rooms = board.panel(words, rig, authored_start())
    assert html.count("data-ui-tabs") == 1
    assert 'id="ui-tabs-model-board-games-0" checked' in html
    assert 'id="ui-tabs-model-board-games-1"' in html
    assert html.index('id="model-board-match"') < html.index('id="model-card-match"')
    assert 'id="ui-tabs-model-board-games-2"' in html
    assert html.index('id="model-card-match"') < html.index('id="model-rig"')
    assert html.count('class="ui-tab-panel"') == 3
    assert 'data-card-id=' not in html
    assert html.count('accept=".toon"') == 2
    assert board.ROOM in rooms and board.RIG_ROOM in rooms and 'tabs.addEventListener("change"' in script


def test_authored_board_arrangement_changes_only_the_starting_record():
    original = authored_start()
    changed = copy.deepcopy(original)
    first = changed["ranks"][0]["pieces"]
    first[0], first[1] = first[1], first[0]
    changed["turn"] = "black"
    prior, result = board.initial_record(original), board.initial_record(changed)
    expected = copy.deepcopy(prior)
    expected["turn"] = "black"
    expected["board"]["placements"][0]["template"], expected["board"]["placements"][1]["template"] = "knight", "rook"
    assert result == expected
    assert board.restore(board.save(result)) == board.shown(result)
    assert board.initial_record(original) == prior
    assert board.act(result, "move", "white-6-0", 4, 0)["record"]["turn"] == "black"


@pytest.mark.parametrize("bad", ["unknown-turn", "extra", "few-ranks", "duplicate-row", "bad-row",
                                "boolean-row", "bad-piece", "few-pieces", "wrong-side", "unequal-sides"])
def test_authored_board_arrangement_rejects_invalid_ranks(bad):
    start = authored_start()
    rank = start["ranks"][0]
    if bad == "unknown-turn": start["turn"] = "auto"
    elif bad == "extra": start["clock"] = 60
    elif bad == "few-ranks": start["ranks"].pop()
    elif bad == "duplicate-row": rank["row"] = start["ranks"][1]["row"]
    elif bad == "bad-row": rank["row"] = 8
    elif bad == "boolean-row": rank["row"] = True
    elif bad == "bad-piece": rank["pieces"][0] = "unknown"
    elif bad == "few-pieces": rank["pieces"].pop()
    elif bad == "wrong-side": rank["side"] = "auto"
    else: rank["side"] = "white"
    with pytest.raises(ValueError, match="invalid initial board"):
        board.initial_record(start)
