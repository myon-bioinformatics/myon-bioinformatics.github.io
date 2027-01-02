"""🧰 PySaiyanWeBoo's Canvas demos, each hosted as a 🧰 Tools panel: 🔺 Pyramid Sort Wave (#607), 🧱 Tetris-style board, and ✏️ Etch A Sketch (#685).

Each demo is its canonical owner's module (``pswlib.pyramid_sort_wave.pyramid_sort_wave_html``, PySaiyanWeBoo #552/#568,
replaying the sort traces of FFSS's ``pyramid_sort_wave_ffss.run_experiment`` vendored at ``vendor/`` (#684);
``pswlib.etch_sketch_ui.etch_sketch_html``, PySaiyanWeBoo #553); this site only places it on the one screen, with its
manuscript (``docs/site.md#<id>``) around it linking the owner repositories. No sorting, dial or powder logic is
duplicated here.
"""
import dataclasses
import html
import json
import math
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _own_words(words, *skip):
    """🔤 What a provider's demo takes: the manuscript's own words, without the site's (``skip``) and without their English (``_in_english``)."""
    return {name: said for name, said in words.items()
            if name not in ("noscript", *skip) and not (name.endswith("_en") and name.removesuffix("_en") in words)}


def _in_english(markup, words):
    """🌐 Each word the manuscript also says in ``en:``, where the demo wrote it as an element's text or its name, with PySaiyanWeBoo's
    locale contract (``data-texts``, ``data-labels``): the page's language switch shows it. A word a demo's script writes stays as it is."""
    for name, said in _own_words(words).items():
        if name + "_en" not in words:
            continue
        shown, both = html.escape(said, quote=True), html.escape(json.dumps({"ja": said, "en": words[name + "_en"]}, ensure_ascii=False), quote=True)
        text = re.escape(html.escape(said, quote=False))
        markup = re.sub(rf"<(\w+)([^<>]*)>({text})</\1>", lambda m: f'<{m[1]}{m[2]} data-texts="{both}">{m[3]}</{m[1]}>', markup)
        markup = re.sub(rf"(?<=>)({text})(?=\s*<(?!/))", lambda m: f'<span data-texts="{both}">{m[1]}</span>', markup)
        markup = markup.replace(f' aria-label="{shown}"', f' aria-label="{shown}" data-labels="{both}"')
    return markup


def _panel(ui, app, make, regions=("head", "stage", "controls")):
    """🧰 The view of ``app``: its manuscript's title as the one h1, the provider's demo (``make(title, words)``), its noscript words;
    ``regions``: the demo's head, stage and controls in the order ``make`` leaves them (the default design keeps it)."""
    from pswlib import sources as psw_sources
    from pswlib import chrome as psw_chrome, page as psw_page
    from scripts.cli_support import rich_markdown as rich   # 📝 the site's rich Markdown, one per process (#622)
    manuscript = rich.read(f"docs/site.md#{app}")
    title, words, _ = rich.app_words(manuscript, app)
    panel_id = app + "-panel"
    design = rich.app_design(ui, manuscript, app, list(regions),
                                movable=() if app in ("etch-sketch", "rotation-studio") else ("controls",),
                                variables=("--ui-game-control-gap", "--ui-game-control-padding", "--ui-game-status-size"))
    body = (
        f'<main class="ui-page" id="{panel_id}"{design["root"]}><h1>{html.escape(title, quote=False)}</h1>'
        + design["chooser"]
        + make(title, words)
        + f'<noscript><p>{html.escape(words["noscript"], quote=False)}</p></noscript></main>'
    )
    page = psw_page.render_document(title=title, trusted_html=body + psw_chrome.chrome_rows_script({"settings": design["settings"]}),
                              css=psw_sources.bundled_css() + design["css"])
    return psw_page.add_part(page, {"js": rich.document_design_js(design, panel_id)})


def _replay_graph(manuscript):
    """One manuscript graph is the input to every existing ONTO replay."""
    from scripts.cli_support import onto_graph, rich_markdown as rich

    case = rich.app_data(manuscript, "pyramid-sort-wave")["graph_replay"]
    Graph, algorithms = onto_graph()
    graph = Graph()
    for node in case["nodes"]:
        graph.add(node, "Concept")
    if not case.get("edges"):
        raise ValueError("🕸️ graph_replay の edges には、矢印を1本以上書きます")
    weights = {}
    for row in case["edges"]:
        edge = (row["source"], row["relation"], row["target"])
        if edge in weights:      # 🛣️ the same name twice would leave only the later weight
            raise ValueError(f"🕸️ {edge[0]} から {edge[2]} への「{edge[1]}」が2回あります。道の名前を変えて書きます")
        graph.link(*edge)
        weights[edge] = row["weight"]
    return case, algorithms, graph, weights


def _replay_word(words, name, *, prefix="", **slots):
    """PSWB's existing locale-switch contract, only escaped manuscript words."""
    texts = {lang: prefix + words[name + suffix].format(**slots)
             for lang, suffix in (("ja", ""), ("en", "_en"))}
    encoded = html.escape(json.dumps(texts, ensure_ascii=False), quote=True)
    return f'<span data-texts="{encoded}">{html.escape(texts["ja"])}</span>'


def _trace_receipt(trace):
    from pswlib import shared as _psw_shared
    return _psw_shared.script_json(trace, allow_nan=False)


def _replay_section(identifier, algorithm, words, cards, trace, result, *, provider="onto"):
    """One fold of the 🕸️ replays: the ordinary Markdown card strip, with only the generated locale spans trusted."""
    import markdown
    from scripts.cli_support import rich_markdown as rich

    source = ":::cards " + algorithm + "\n" + "\n---\n".join(cards) + "\n:::"
    # The replay owns an already-localized native-width card strip; leave its existing controls and geometry unchanged.
    fragment = rich.figure_css_once(rich.render_fragment(source, build_time={}, raw_html=True, figure_display="native"))
    # 🌐 the renderer shows an inline tag as text; those _replay_word wrote (their words escaped there) become elements again
    fragment = re.sub(r'&lt;span (data-texts="[^"<>]*")&gt;(.*?)&lt;/span&gt;', r'<span \1>\2</span>', fragment)
    return (f'<details id="pyramid-{identifier}-replay" name="pyramid-replays"><summary>{_replay_word(words, identifier + "_open")}</summary>'
            f'<p>{_replay_word(words, identifier + "_help")}</p><style>{rich.notation_css(fragment, markdown)}</style>'
            f'{fragment}<p><strong>{result}</strong></p>'
            f'<script type="application/json" data-{provider}-trace="{identifier}">{_trace_receipt(trace)}</script></details>')


def _step(words, cards, trace, name, event, node_colors, lines=(), *, included=(), directed=True, **labels):
    """One card more: what the event did, the recorded state as a graph (the event's arrow orange, ``included`` ones green), its ``lines``."""
    from scripts.cli_support import rich_markdown as rich

    event = event or {}
    active = event.get("source", event.get("parent")), event.get("target", event.get("node"))
    arcs = [(e["source"], e["target"]) for e in trace["edges"]]
    if weights := [str(e["weight"]) for e in trace["edges"] if "weight" in e]:
        labels["edge_labels"] = weights
    figure = rich.toon_fence("graph", {
        "nodes": trace["nodes"], "edges": [list(edge) for edge in arcs], "directed": directed, "node_colors": node_colors,
        "edge_colors": ["#B45309" if edge == active else "#26834A" if edge in included else "#667784" for edge in arcs],
        "width": 480, "height": 360, "font_size": 18, "margin": {"l": 54, "r": 54, "t": 48, "b": 36}, **labels})
    cards.append("\n\n".join([f"**{_replay_word(words, name, prefix=f'{len(cards)}. ', **event)}**", figure.rstrip(), *lines]))


def _parent_line(words, parents):
    said = " · ".join(f"{n}: {p}" for n, p in parents.items() if p is not None)
    return [_replay_word(words, "graph_parent", predecessor=said)] if said else []


def graph_replay(manuscript, words, algorithm="graph"):
    """Place ONTO's Dijkstra ("graph") or A* ("astar") event trace in Markdown and DRAW cards."""
    case, algorithms, graph, weights = _replay_graph(manuscript)
    start, goal, astar = case["start"], case["goal"], algorithm == "astar"
    trace = (algorithms.a_star_trace(graph, start, goal, weights=weights, heuristic=case["heuristic"]) if astar else
             algorithms.dijkstra_trace(graph, start, weights=weights))
    # Each card displays the recorded state; it does not calculate a shortest path.
    distances, parents = dict.fromkeys(trace["nodes"]) | {start: 0}, dict.fromkeys(trace["nodes"])
    settled, cards = set(), []

    def card(name, event=None):
        reached = {n: "—" if distances[n] is None else distances[n] for n in trace["nodes"]}
        _step(words, cards, trace, name, event, ["#26834A" if n in settled else "#A0A0A0" for n in trace["nodes"]],
              _parent_line(words, parents), node_labels={
                  n: f"{n}: g={cost} · h={trace['heuristic'][n]:g}" if astar else f"{n}: {cost}" for n, cost in reached.items()})

    card("graph_initial")
    for event in trace["events"]:
        kind = event["kind"]
        if kind == "settle":
            settled.add(event["node"])
        elif kind == "relax" and event["improved"]:
            distances[event["target"]], parents[event["target"]] = event["candidate"], event["source"]
        elif kind not in ("relax", "stale"):
            raise ValueError(f"unknown ONTO trace event {kind!r}")
        card("graph_relax_" + ("yes" if event["improved"] else "no") if kind == "relax" else f"{algorithm}_{kind}", event)
    path = [goal] if goal in settled else None
    while path and path[0] != start:
        if parents[path[0]] in (None, *path):
            raise ValueError("the trace has no complete predecessor chain")
        path.insert(0, parents[path[0]])
    if astar and path and trace["events"][-1].get("node") != goal:
        raise ValueError("A* trace does not end at the settled goal")
    if ({"path": path, "distance": distances[goal]} if astar else {"distance": distances, "predecessor": parents}) != trace["result"]:
        raise ValueError("displayed trace does not reconstruct the provider result")
    result = (_replay_word(words, algorithm + "_result", goal=goal, path=" → ".join(path), cost=distances[goal]) if path else
              _replay_word(words, "graph_unreachable", goal=goal))
    return _replay_section(algorithm, "A*" if astar else "Dijkstra", words, cards, trace, result)


SEARCH_COLORS = {"unseen": "#A0A0A0", "waiting": "#3B82F6", "current": "#B45309", "visited": "#26834A"}


def search_replay(manuscript, words, algorithm):
    """Place ONTO's actual BFS or DFS events in the same cards and graphs.

    ``algorithm`` is "bfs" or "dfs". Each card shows the recorded state after one event; it does not search."""
    case, algorithms, graph, _ = _replay_graph(manuscript)
    search = "breadth_first" if algorithm == "bfs" else "depth_first"
    trace = getattr(algorithms, search + "_trace")(graph, case["start"])
    state, parents = dict.fromkeys(trace["nodes"], "unseen"), dict.fromkeys(trace["nodes"])
    order, cards = [], []

    def card(name, event=None, current=None):
        _step(words, cards, trace, name, event, [SEARCH_COLORS["current" if n == current else state[n]] for n in trace["nodes"]], [
            _replay_word(words, "search_result", order=" → ".join(order)) if order else _replay_word(words, "search_none"),
            *_parent_line(words, parents)])

    card("graph_initial")
    for event in trace["events"]:
        kind, node, parent = event["kind"], event["node"], event["parent"]
        if kind == "visit":
            state[node], parents[node] = "visited", parent
            order.append(node)
            card("search_visit" if parent is not None else "search_start", event, node)
        elif kind == "discover":
            state[node], parents[node] = "waiting", parent
            card("search_discover", event)
        elif kind == "seen":
            card("search_seen_" + algorithm, event)
        else:
            raise ValueError(f"unknown ONTO trace event {kind!r}")
    if not order == trace["result"]["order"] == [case["start"], *getattr(algorithms, search)(graph, case["start"])]:
        raise ValueError("displayed trace does not reconstruct the provider result")
    return _replay_section(algorithm, algorithm.upper(), words, cards, trace, _replay_word(words, "search_result", order=" → ".join(order)))


def forest_replay(manuscript, words):
    """Show actual Kruskal decisions; no local connectivity or spanning-tree solver."""
    _, algorithms, graph, weights = _replay_graph(manuscript)
    trace = algorithms.minimum_spanning_forest_trace(graph, weights=weights)
    accepted, cards = [], []

    def result():
        return {"edges": accepted, "weight": math.fsum(w for _, _, w in accepted), "components": len(trace["nodes"]) - len(accepted)}

    def card(name, event=None):
        included = {(s, t) for s, t, _ in accepted}
        members = {n for edge in included for n in edge}
        _step(words, cards, trace, name, event, ["#26834A" if n in members else "#A0A0A0" for n in trace["nodes"]],
              [_replay_word(words, "forest_state", **result())], included=included, directed=False)

    card("graph_initial")
    for event in trace["events"]:
        kind = event["kind"]
        if kind == "accept":
            accepted.append((event["source"], event["target"], event["weight"]))
        elif kind != "skip":
            raise ValueError(f"unknown ONTO forest event {kind!r}")
        if event["components"] != result()["components"]:
            raise ValueError("displayed forest decision has inconsistent component count")
        card("forest_" + kind, event)
    if result() != trace["result"]:
        raise ValueError("displayed forest trace does not reconstruct the provider result")
    return _replay_section("forest", "Kruskal", words, cards, trace, _replay_word(words, "forest_result", **result()))



def sort_replay_options(data):
    """Bound the authored Canvas demonstration; FFSS still owns every trace."""
    options = data.get("sort_replay")
    if (type(options) is not dict or set(options) != {"bar_count", "checkpoint_every"}
            or type(bars := options["bar_count"]) is not int or not 2 <= bars <= 64
            or type(every := options["checkpoint_every"]) is not int or not 1 <= every <= 1024
            or bars * bars > 512 * every):
        raise ValueError("sort_replay requires 2..64 bars and a bounded positive checkpoint interval")
    return {"n": bars, "checkpoint_every": every}


def task_replay_headers(plan):
    """Author the four column labels without changing their semantic order."""
    fields = ("task", "priority", "state", "prerequisites")
    headers = plan.get("headers") if type(plan) is dict else None
    if (type(headers) is not dict or set(headers) != set(fields)
            or any(type(text) is not str or not text.strip() or len(text) > 80
                   or any(ord(char) < 32 or ord(char) == 127 for char in text) for text in headers.values())
            or len(set(headers.values())) != len(fields)):
        raise ValueError("task_replay headers must name four distinct nonempty columns")
    return [headers[field] for field in fields]


def task_queue_replay(manuscript, words):
    """Display the canonical QueRyu queue's observed states of an authored, synthetic plan.

    Only an isolated temporary SQLite file is used at build time. No task is executed;
    finishes are explicitly authored demonstration receipts. Browser cards are read-only.
    """
    from tempfile import TemporaryDirectory
    from scripts.cli_support import load_module, rich_markdown as rich

    task_plan = rich.app_data(manuscript, "pyramid-sort-wave")["task_replay"]
    tasks, actions = task_plan["tasks"], task_plan["actions"]
    headers = task_replay_headers(task_plan)
    if not 1 <= len(tasks) <= 8 or not 1 <= len(actions) <= 24:
        raise ValueError("task replay must be a small synthetic demonstration")
    TaskQueue = load_module("portfolio_task_queue", ROOT / "vendor/queryulib/task_queue.py").TaskQueue
    events, cards, order = [], [], []
    with TemporaryDirectory(prefix="portfolio-task-replay-") as folder:
        queue = TaskQueue(Path(folder) / "queue.sqlite", clock=lambda: 1.0)
        for task in tasks:
            if set(task) != {"id", "priority", "depends_on"}:
                raise ValueError("task replay contains only identity, priority and prerequisites")
            queue.enqueue(task["id"], {"example": True}, priority=task["priority"], depends_on=task["depends_on"])
        ids = [task["id"] for task in tasks]

        def record(kind, task_id="", **slots):
            # The provider owns the state and prerequisite observations; do not publish
            # leases, timestamps, payloads or an independent reconstruction of eligibility.
            state = []
            for identity in ids:
                status = queue.status(identity)
                state.append({key: status[key] for key in ("id", "priority", "state", "attempt")} |
                             {"dependencies": queue.dependencies(identity)})
            events.append({"kind": kind, "task_id": task_id, "state": state})
            table = {"type": "table", "headers": headers,
                     "rows": [[task_state["id"], str(task_state["priority"]), task_state["state"] + " #" + str(task_state["attempt"]),
                               ", ".join(dep["prerequisite_id"] + ":" + dep["state"] for dep in task_state["dependencies"]) or "—"]
                              for task_state in state]}
            cards.append("**" + _replay_word(words, "task_" + kind, prefix=f"{len(cards)}. ", task_id=task_id, **slots)
                         + "**\n\n" + rich.toon_fence("blocks", [table]).rstrip())

        record("initial")
        for action in actions:
            if set(action) != {"kind", "task_id", "receipt"}:
                raise ValueError("invalid synthetic task action")
            kind, identity, receipt = (action[name] for name in ("kind", "task_id", "receipt"))
            if kind == "cancel" and receipt == "":
                if not queue.cancel(identity):
                    raise ValueError("expected pending cancellation")
                record("cancel", identity)
            elif kind == "claim_finish" and receipt in ("succeeded", "failed"):
                claimed = queue.claim("demonstration")
                if len(claimed) != 1 or claimed[0]["task_id"] != identity:
                    raise ValueError("canonical task claim differs from the authored example")
                claim, = claimed
                order.append(identity)
                record("claim", identity)
                queue.finish(identity, claim["token"], state=receipt, result={"example": True})
                record(receipt, identity)
            elif kind == "claim_none" and identity == "" and receipt == "":
                if queue.claim("demonstration"):
                    raise ValueError("expected no eligible task")
                record("blocked")
            elif kind == "retry" and receipt == "":
                queue.retry(identity, expected_attempt=queue.status(identity)["attempt"])
                record("retry", identity)
            else:
                raise ValueError("unknown or invalid synthetic task action")
        counts = queue.counts()
    trace = {"schema": "queryu-task-replay/1", "events": events, "result": {"order": order, "counts": counts}}
    return _replay_section("tasks", "QueRyu", words, cards, trace,
                           _replay_word(words, "task_result", order=" → ".join(order)), provider="queryu")


def pyramid_panel(ui):
    """🧰 The 🔺 card's maker (project_pages.py card_parts): its #panel of the one screen."""
    from pswlib.pyramid_sort_wave import pyramid_sort_wave_html

    def make(title, words):
        # FFSS records comparable authored traces at build time; Canvas replays only recorded states.
        from scripts.cli_support import rich_markdown as rich
        manuscript = rich.read("docs/site.md#pyramid-sort-wave")
        options = sort_replay_options(rich.app_data(manuscript, "pyramid-sort-wave"))
        ffss = runpy.run_path(str(ROOT / "vendor/pyramid_sort_wave_ffss.py"))   # 📦 vendor.lock.json pins it
        traces = [dataclasses.asdict(trace) for trace in ffss["run_experiment"](**options)]
        # 🔤 PSWB draws it in its own UI_FONT (Meiryo first, as the Pages font check asks); 🔢 its algorithm name is a heading under the view's h1 (#620)
        own = {name: words[name] for name in ("play", "next", "speed", "algorithm", "controls", "ops", "status", "done", "capped")}
        demo = _in_english(pyramid_sort_wave_html(title=title, element_id="pyramid-sort-wave-demo", traces=traces, design=True,
                                                  show_title=False, words=own), words)
        from scripts.math_replay import algorithm_replay
        # 🔺 the common sort chart first, then the seven replays: their names side by side, the picked one's steps below them (one at a time)
        replays = "".join((graph_replay(manuscript, words), search_replay(manuscript, words, "bfs"), search_replay(manuscript, words, "dfs"),
                           graph_replay(manuscript, words, "astar"), forest_replay(manuscript, words), task_queue_replay(manuscript, words),
                           algorithm_replay(words)))
        return f'{demo}<div class="fold-tabs">{replays}</div><style>{rich.fold_tabs_css()}</style>'

    return _panel(ui, "pyramid-sort-wave", make, ("head", "controls", "stage"))


def tetris_panel(ui):
    """🧰 The 🧱 card's maker: PSWB replays the FFSS tetris-board/v1 record vendored at vendor/."""
    import json
    from pswlib.tetris_board import tetris_board_html

    def make(title, words):
        # 🧱 FFSS records the frames; the Canvas only draws them and loops.
        trace = json.loads((ROOT / "vendor/tetris-board-trace.json").read_text(encoding="utf-8"))
        # 🧱 The provider owns heading, controls, labels and replay; the host only fits the canvas above its fixed footer.
        return (_in_english(tetris_board_html(title=title, element_id="tetris-board-demo", trace=trace, design=True,
                                              show_title=False, words=_own_words(words)), words)
                + '<style>#tetris-board-demo canvas{width:auto;max-width:100%;'
                  'max-height:max(256px,100dvh - 464px);margin-inline:auto}</style>')

    return _panel(ui, "tetris-board", make)


def face_panel(ui):
    """🧰 The 🙂 card's maker: PSWB's round-face editor (controls ⇄ TOON, the TOON host is the screen's ui-toon room)."""
    from pswlib.round_face import round_face_editor_html

    def make(title, words):
        # Fit the provider's intrinsic form controls to the host's narrow content column.
        return (round_face_editor_html(label=title, show_title=False, preference_scope="myon-portfolio", appearance_history=True)
                + '<style>#round-face-studio-panel .ui-face-editor{min-inline-size:0;max-inline-size:100%}'
                  '#round-face-studio-panel .ui-face-editor fieldset{min-inline-size:0;max-inline-size:100%;box-sizing:border-box}'
                  '#round-face-studio-panel .ui-face-editor :is(input,select,svg){max-inline-size:100%;box-sizing:border-box}'
                  '#round-face-studio-panel [data-face-toon]{display:block;inline-size:100%;max-inline-size:100%;min-inline-size:0;box-sizing:border-box}</style>')

    return _panel(ui, "round-face-studio", make)


def etch_canvas_options(data):
    """Author the host's bounded canvas size; PSWB owns its live drawing."""
    canvas = data.get("canvas")
    if (type(canvas) is not dict or set(canvas) != {"width", "height"}
            or any(type(size) is not int or not 8 <= size <= 1024 or size % 8 for size in canvas.values())):
        raise ValueError("etch canvas dimensions must be multiples of 8 between 8 and 1024")
    return canvas


def etch_panel(ui):
    """🧰 The ✏️ card's maker: PSWB's 2-dial Etch A Sketch (FFSS's backlash / clamp / shake model, live in the browser)."""
    from pswlib.etch_sketch_ui import etch_sketch_html

    def make(title, words):
        # 📐 the manuscript's canvas size; PSWB supplies font, dial, powder and localized controls.
        from scripts.cli_support import rich_markdown as rich
        canvas = etch_canvas_options(rich.app_data(rich.read("docs/site.md#etch-sketch"), "etch-sketch"))
        return (_in_english(etch_sketch_html(title=title, element_id="etch-sketch-demo", **canvas,
                                             design=True, show_title=False, words=_own_words(words)), words)
                + '<style>#etch-sketch-demo{display:flex;width:fit-content;margin-inline:auto}</style>')   # 🎯 in the middle, as 🧱 is

    return _panel(ui, "etch-sketch", make)
