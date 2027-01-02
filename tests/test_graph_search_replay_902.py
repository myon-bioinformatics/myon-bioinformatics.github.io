"""🕸️ #902: the algorithm visualization workshop shows BFS, DFS, A* and Kruskal step by step beside Dijkstra, from ONTO's own traces.

The canonical route is #pyramid-sort-wave."""
import importlib.util
import json
import re
import tempfile
from pathlib import Path
from html.parser import HTMLParser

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
    return page.split(f'<details id="{identifier}"', 1)[1].split('</details>', 1)[0]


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
    # 🔺 the pyramid is what the workshop opens on; the seven replays follow it as one row of labels, of which one is open at a time
    order = [page.index(f'<details id="pyramid-{name}-replay" name="pyramid-replays"') for name in ("graph", "bfs", "dfs", "astar", "forest", "tasks", "math")]
    assert page.index('data-psw-canvas') < page.index('<div class="fold-tabs"><details id="pyramid-graph-replay"') and order == sorted(order)
    assert page.count(' name="pyramid-replays"') == 7 and ".fold-tabs{display:flex;flex-wrap:wrap" in page
    assert page.count('name="pyramid-math-replay-topic"') == 7 and page.count('name="pyramid-math-replay-topic" open>') == 1
    assert '&lt;span' not in page.split('class="fold-tabs">', 1)[1]      # 🌐 the words of both languages are elements, never shown as markup



def test_task_replay_uses_actual_queryu_claims_and_prerequisite_receipts(view):
    _, page = view
    fragment = section(page, "pyramid-tasks-replay")
    trace = json.loads(re.search(r'<script type="application/json" data-queryu-trace="tasks">(.*?)</script>', fragment, re.S)[1])
    assert trace["schema"] == "queryu-task-replay/1"
    events = trace["events"]
    assert len(events) == len(cards_of(fragment)) == fragment.count("<table") == 17
    assert trace["result"]["order"] == ["audit", "prepare", "preview", "review", "review", "publish"]
    assert trace["result"]["counts"] == {"pending": 1, "leased": 0, "succeeded": 5, "failed": 0, "interrupted": 0, "cancelled": 1}
    held = next(event for event in events if event["kind"] == "blocked")
    assert next(row for row in held["state"] if row["id"] == "publish") == {
        "id": "publish", "priority": 10, "state": "pending", "attempt": 0,
        "dependencies": [{"prerequisite_id": "prepare", "state": "succeeded"}, {"prerequisite_id": "review", "state": "failed"}]}
    assert events[-1]["kind"] == "blocked"
    assert next(row for row in events[-1]["state"] if row["id"] == "followup") == {
        "id": "followup", "priority": 3, "state": "pending", "attempt": 0,
        "dependencies": [{"prerequisite_id": "optional", "state": "cancelled"}]}
    assert "取得済みの作業を停止する機能ではありません" in fragment
    assert [event["task_id"] for event in events if event["kind"] == "retry"] == ["review"]
    assert [event["task_id"] for event in events if event["kind"] == "cancel"] == ["optional"]
    assert all(set(row) == {"id", "priority", "state", "attempt", "dependencies"}
               for event in events for row in event["state"])
    assert "取得順：audit → prepare → preview → review → review → publish" in fragment
    assert "data-onto-trace" not in fragment


def test_algorithm_visualizer_canonical_route_is_registered(view):
    site, _ = view
    shell = (site / 'tools/index.html').read_text(encoding='utf-8')
    assert 'canonicalToolRoute' not in shell
    assert 'id="pyramid-sort-wave"' in shell


def localized_words(fragment):
    class Phrases(HTMLParser):
        def __init__(self):
            super().__init__()
            self.phrases = []

        def handle_starttag(self, tag, attributes):
            values = dict(attributes)
            if "data-texts" in values:
                assert tag == "span"
                self.phrases.append(json.loads(values["data-texts"]))

    parser = Phrases()
    parser.feed(fragment)
    return parser.phrases


def test_the_language_switch_covers_every_line_of_the_five_replays(view):
    _, page = view
    for name in ("graph", "bfs", "dfs", "astar", "forest"):
        fragment = section(page, f"pyramid-{name}-replay")
        said = localized_words(fragment)
        assert len(said) > 2 * len(cards_of(fragment))
        assert all(set(row) == {"ja", "en"} and row["ja"] != row["en"] for row in said)
        assert 'ui-figure-size' not in fragment  # the specialized native replay keeps its own localized controls
        shown = re.sub(r"<span data-texts=.*?</span>|<(style|script|svg)\b.*?</\1>", "", fragment, flags=re.S)
        assert not re.search("[ぁ-んァ-ン一-龥]", shown), name      # 🌐 no Japanese is left outside what the switch changes
    assert {"ja": "1. S から探索を始める", "en": "1. Start the search from S"} in localized_words(section(page, "pyramid-dfs-replay"))


def test_astar_replay_follows_onto_priorities_and_reconstructs_goal(view):
    from scripts.cli_support import rich_markdown as rich
    from scripts.sort_wave_lab import _replay_graph

    _, page = view
    fragment = section(page, 'pyramid-astar-replay')
    trace = trace_of(fragment, 'astar')
    case, algorithms, graph, weights = _replay_graph(rich.read("docs/site.md#pyramid-sort-wave"))
    expected = algorithms.a_star_trace(graph, case["start"], case["goal"],
                                       heuristic=case["heuristic"], weights=weights)
    assert trace == expected
    assert trace["result"] == algorithms.a_star(graph, case["start"], case["goal"],
                                                heuristic=case["heuristic"], weights=weights)
    assert trace["result"] == {"path": ["S", "B", "G"], "distance": 4.0}
    assert [(e["node"], e["cost"], e["priority"]) for e in trace["events"]
            if e["kind"] == "settle"] == [("S", 0, 2), ("B", 1, 3), ("A", 2, 3), ("G", 4, 4)]
    assert [e["kind"] for e in trace["events"]].count("stale") == 0  # goal settles before obsolete A
    cards = cards_of(fragment)
    assert len(cards) == len(trace["events"]) + 1 == 10
    assert all("Z: g=— · h=0" in card for card in cards)
    assert "S: g=0 · h=2" in cards[0] and "A: g=— · h=1" in cards[0]
    assert "A: g=2.0 · h=1" in cards[-1] and "G: g=4.0 · h=0" in cards[-1]
    assert "最短経路：S → B → G · 距離 4.0" in fragment
    assert {"ja": "🕸️ A* 探索", "en": "🕸️ A* search"} in localized_words(fragment)
    assert {"ja": "最短経路：S → B → G · 距離 4.0",
            "en": "Shortest path: S → B → G · distance 4.0"} in localized_words(fragment)
    assert all(set(row) == {"ja", "en"} and row["ja"] != row["en"] for row in localized_words(fragment))


def test_forest_replay_follows_onto_actual_kruskal_decisions(view):
    from scripts.cli_support import rich_markdown as rich
    from scripts.sort_wave_lab import _replay_graph

    _, page = view
    fragment = section(page, "pyramid-forest-replay")
    trace = trace_of(fragment, "forest")
    _, algorithms, graph, weights = _replay_graph(rich.read("docs/site.md#pyramid-sort-wave"))
    expected = algorithms.minimum_spanning_forest_trace(graph, weights=weights)
    assert trace == json.loads(json.dumps(expected))
    assert trace["result"] == json.loads(json.dumps(algorithms.minimum_spanning_forest(graph, weights=weights)))
    assert trace["result"] == {"edges": [["S", "B", 1.0], ["A", "B", 1.0], ["A", "G", 2.0]],
                               "weight": 4.0, "components": 2}
    assert [e["kind"] for e in trace["events"]] == ["accept", "accept", "accept", "skip", "skip"]
    assert [e["components"] for e in trace["events"]] == [4, 3, 2, 2, 2]
    cards = cards_of(fragment)
    assert len(cards) == len(trace["events"]) + 1 == 6
    assert all("Z" in card for card in cards)
    assert "成分数 5" in cards[0] and "閉路になるため見送る" in cards[-1]
    assert "最小全域森の合計重み：4.0 · 成分数 2" in fragment
    assert {"ja": "🕸️ 全域森（Kruskal）",
            "en": "🕸️ Minimum spanning forest (Kruskal)"} in localized_words(fragment)
    assert {"ja": "最小全域森の合計重み：4.0 · 成分数 2",
            "en": "Minimum spanning forest weight: 4.0 · components 2"} in localized_words(fragment)
    assert all(set(row) == {"ja", "en"} and row["ja"] != row["en"] for row in localized_words(fragment))


def test_weighted_replay_distinguishes_unreachable_and_corrupt_result(monkeypatch):
    from scripts.cli_support import rich_markdown as rich
    from scripts import sort_wave_lab as lab

    article = rich.read("docs/site.md#pyramid-sort-wave")
    _, words, _ = rich.app_words(article, "pyramid-sort-wave")
    case, algorithms, graph, weights = lab._replay_graph(article)
    case = dict(case, goal="Z", heuristic=dict.fromkeys(case["nodes"], 0))
    monkeypatch.setattr(lab, "_replay_graph", lambda _: (case, algorithms, graph, weights))
    fragment = lab.graph_replay(article, words, "astar")
    assert trace_of(fragment, "astar")["result"] == {"path": None, "distance": None}
    assert {"ja": "終点 Z に到達できません", "en": "Goal Z is unreachable"} in localized_words(fragment)
    # Corrupt only the claimed result while leaving the actual events intact.
    astar = algorithms.a_star_trace(graph, case["start"], case["goal"],
                                    heuristic=case["heuristic"], weights=weights)
    astar["result"]["distance"] = 99
    monkeypatch.setattr(algorithms, "a_star_trace", lambda *a, **kw: astar)
    with pytest.raises(ValueError, match="reconstruct"):
        lab.graph_replay(article, words, "astar")
    forest = algorithms.minimum_spanning_forest_trace(graph, weights=weights)
    forest["result"]["weight"] = 99
    monkeypatch.setattr(algorithms, "minimum_spanning_forest_trace", lambda *a, **kw: forest)
    with pytest.raises(ValueError, match="reconstruct"):
        lab.forest_replay(article, words)



def test_sort_replay_parameters_are_authored_in_native_toon():
    from dataclasses import asdict
    import runpy

    from pswlib.pyramid_sort_wave import pyramid_sort_wave_html
    from scripts.cli_support import rich_markdown as rich
    from scripts.sort_wave_lab import sort_replay_options

    article = rich.read("docs/site.md#pyramid-sort-wave")
    data = rich.app_data(article, "pyramid-sort-wave")
    ffss = runpy.run_path(str(ROOT / "vendor/pyramid_sort_wave_ffss.py"))["run_experiment"]
    expected = [asdict(trace) for trace in ffss(n=48, checkpoint_every=12)]
    actual = [asdict(trace) for trace in ffss(**sort_replay_options(data))]
    assert actual == expected
    assert len(actual) == 18
    assert pyramid_sort_wave_html(traces=actual) == pyramid_sort_wave_html(traces=expected)
    changed = article.replace("bar_count: 48\n  checkpoint_every: 12",
                              "bar_count: 24\n  checkpoint_every: 8")
    assert changed != article
    options = sort_replay_options(rich.app_data(changed, "pyramid-sort-wave"))
    alternate = [asdict(trace) for trace in ffss(**options)]
    assert len(alternate) == 18 and all(trace["bar_count"] == 24 for trace in alternate)
    assert pyramid_sort_wave_html(traces=alternate) != pyramid_sort_wave_html(traces=actual)
    for bad in ({}, {"bar_count": True, "checkpoint_every": 12},
                {"bar_count": 48.0, "checkpoint_every": 12},
                {"bar_count": 1, "checkpoint_every": 12},
                {"bar_count": 65, "checkpoint_every": 12},
                {"bar_count": 48, "checkpoint_every": 0},
                {"bar_count": 64, "checkpoint_every": 1},
                {"bar_count": 48, "checkpoint_every": 1025},
                {"bar_count": 48, "checkpoint_every": 12, "seed": 1}):
        with pytest.raises(ValueError):
            sort_replay_options({"sort_replay": bad})


def test_task_replay_headers_are_authored_without_changing_queue_receipts():
    from scripts.cli_support import rich_markdown as rich
    from scripts.sort_wave_lab import task_queue_replay, task_replay_headers

    article = rich.read("docs/site.md#pyramid-sort-wave")
    _, words, _ = rich.app_words(article, "pyramid-sort-wave")
    plan = rich.app_data(article, "pyramid-sort-wave")["task_replay"]
    headers = ["Task / 作業", "Priority / 優先度", "State / 状態", "Prerequisites / 前提"]
    assert task_replay_headers(plan) == headers
    actual = task_queue_replay(article, words)
    changed = article.replace("task: Task / 作業", "task: Task id / 作業ID")
    assert changed != article
    alternate = task_queue_replay(changed, words)
    receipt = lambda html: re.search(r'<script type="application/json" data-queryu-trace="tasks">(.*?)</script>', html, re.S)[1]
    assert receipt(alternate) == receipt(actual)
    assert actual.count("Task / 作業") == 17
    assert alternate.count("Task id / 作業ID") == 17
    assert alternate.replace("Task id / 作業ID", "Task / 作業") == actual
    for bad in ({}, {"task": ""}, dict(plan["headers"], task=" "),
                dict(plan["headers"], task="Priority / 優先度"),
                dict(plan["headers"], task=1), dict(plan["headers"], extra="x")):
        with pytest.raises(ValueError):
            task_replay_headers({"headers": bad})
