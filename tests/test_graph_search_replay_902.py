"""🕸️ #902: the algorithm visualization workshop shows BFS and DFS step by step beside Dijkstra, from ONTO's own traces.

The old route name #pyramid-sort-wave stays; #algorithm-visualizer opens the same view."""
import importlib.util
import json
import re
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def pages():
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def view(pages):
    site = pages.stage_once(Path(tempfile.mkdtemp(prefix='graph-search-902-')))
    return site, (site / 'tools/views/pyramid-sort-wave.html').read_text(encoding='utf-8')


def section(page, identifier):
    return page.split(f'<details id="{identifier}">', 1)[1].split('</details>', 1)[0]


def trace_of(fragment, algorithm):
    return json.loads(re.search(r'<script type="application/json" data-onto-trace="%s">(.*?)</script>' % algorithm,
                                fragment, re.S)[1])


def cards_of(fragment):
    return [re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', card))
            for card in re.findall(r'<section class="markdown-card"[^>]*>(.*?)</section>', fragment, re.S)]


def test_bfs_replay_follows_onto_queue_events(view):
    _, page = view
    fragment = section(page, 'pyramid-bfs-replay')
    trace = trace_of(fragment, 'bfs')
    assert trace['result']['order'] == ['S', 'A', 'B', 'G']
    assert [e['kind'] for e in trace['events']] == ['visit', 'discover', 'discover', 'visit', 'discover',
                                                    'visit', 'seen', 'seen', 'visit']
    cards = cards_of(fragment)
    assert len(cards) == len(trace['events']) + 1
    assert fragment.count('dragowing-figure') >= len(cards)
    assert '訪問順：まだなし' in cards[0]
    assert 'S から探索を始める' in cards[1]
    assert 'A の隣 G を見つけてキューに入れる（深さ 2）' in cards[5]
    assert 'B の隣 G は発見済みなので入れない' in cards[8]
    assert '訪問順：S → A → B → G' in cards[-1]
    assert 'G: A' in cards[-1]          # G was discovered from A, not from B
    assert '訪問順：S → A → B → G' in fragment
    assert 'Z' in cards[-1]             # the isolated node stays, never visited


def test_dfs_replay_follows_onto_stack_events(view):
    _, page = view
    fragment = section(page, 'pyramid-dfs-replay')
    trace = trace_of(fragment, 'dfs')
    assert trace['result']['order'] == ['S', 'A', 'G', 'B']
    assert [e['kind'] for e in trace['events']] == ['visit', 'visit', 'visit', 'visit', 'seen', 'seen']
    cards = cards_of(fragment)
    assert len(cards) == len(trace['events']) + 1
    assert 'A から G を訪れる（深さ 2）' in cards[3]
    assert 'B から積んだ A は訪問済みなので飛ばす' in cards[5]
    assert '訪問順：S → A → G → B' in cards[-1]


def test_replays_match_onto_search_order_and_keep_dijkstra(view):
    from scripts.cli_support import onto_graph
    _, page = view
    Graph, algorithms = onto_graph()
    graph = Graph()
    for node in 'SABGZ':
        graph.add(node, 'Concept')
    for s, r, t in [('S', 'heavy', 'A'), ('S', 'light', 'A'), ('S', 'link', 'B'),
                    ('B', 'link', 'A'), ('B', 'link', 'G'), ('A', 'link', 'G')]:
        graph.link(s, r, t)
    for algorithm, plain in (('bfs', algorithms.breadth_first), ('dfs', algorithms.depth_first)):
        trace = trace_of(section(page, f'pyramid-{algorithm}-replay'), algorithm)
        assert trace['result']['order'] == ['S', *plain(graph, 'S')]
        assert [e['node'] for e in trace['events'] if e['kind'] == 'visit'] == trace['result']['order']
    assert '<details id="pyramid-graph-replay">' in page
    order = [page.index(f'<details id="pyramid-{name}-replay">') for name in ("graph", "bfs", "dfs")]
    assert order == sorted(order)
    assert order[-1] < page.index('<details id="pyramid-math-replay"')


def test_algorithm_visualizer_hash_opens_the_existing_workshop(view):
    site, _ = view
    shell = (site / 'tools/index.html').read_text(encoding='utf-8')
    assert '"#algorithm-visualizer":"#pyramid-sort-wave"' in shell
    assert '"#search":"#judgment"' in shell
    assert 'id="pyramid-sort-wave"' in shell or 'pyramid-sort-wave' in shell
