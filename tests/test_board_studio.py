"""Manual placement uses FFSS's canonical record and ASCII Artist, not chess rules."""
import copy
from xml.etree import ElementTree as ET

import pytest

from scripts import board_studio as board


def test_manual_board_projection_and_toon_roundtrip():
    record = board.initial_record()
    assert len(record['board']['templates']) == 6
    svg = ET.fromstring(board.shown(record)['svg'])
    ns = {'s': 'http://www.w3.org/2000/svg'}
    assert len(svg.findall('s:rect', ns)) == 64
    assert len(svg.findall('s:text', ns)) == 32
    assert board.restore(board.save(record)) == board.shown(record)
    moved = board.act(record, 'move', 'white-6-0', 4, 0)['record']
    assert moved['turn'] == 'white' and record == board.initial_record()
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
    record = copy.deepcopy(board.initial_record())
    if change == 'turn': record['turn'] = 'auto'
    elif change == 'width': record['board']['width'] = 9
    elif change == 'variant': record['board']['placements'][0]['variant'] = 'unknown'
    elif change == 'orientation': record['board']['placements'][0]['quarter_turn'] = 1
    elif change == 'template': record['board']['templates'][0]['cells'] = [[0,0],[0,1]]
    elif change == 'overlap': record['board']['placements'][1]['column'] = 0
    else: record['clock'] = 60
    with pytest.raises(ValueError): board.restore(dump_toon(record))


def test_manual_board_timed_record_roundtrip_and_strict_validation():
    record = board.initial_record()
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
