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
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _say(demo, swaps):
    """🔤 The provider's fixed English, each found exactly once, in the manuscript's words; a changed provider fails loudly."""
    for before, after in swaps:
        if demo.count(before) != 1:
            raise ValueError(f"PySaiyanWeBoo changed its text {before!r}")
        demo = demo.replace(before, after)
    return demo


def _js(word, **slots):
    """🔤 A manuscript word inside the provider's JS template literal: its {slots} become ${...}; nothing else is code."""
    if any(c in word for c in "`$\\<"):
        raise ValueError(f"a word shown from JS has no ` $ \\ <: {word!r}")
    return word.format(**{name: "${" + code + "}" for name, code in slots.items()})


def _labels(ui, words, buttons):
    """🔤 Each provider button's fixed English label (its design attributes and text) as the manuscript's word."""
    from pswlib import theme as psw_theme
    return [(f"{psw_theme.design_label_attrs(english)}>{english.split(' ', 1)[1]}</button>",
             f"{psw_theme.design_label_attrs(words[name])}>{html.escape(words[name], quote=False)}</button>") for name, english in buttons]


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


def graph_replay(manuscript, words):
    """Place ONTO's actual event trace in existing Markdown cards and DRAW graphs."""
    import markdown
    from scripts.cli_support import onto_graph, rich_markdown as rich

    case = rich.app_data(manuscript, "pyramid-sort-wave")["graph_replay"]
    Graph, algorithms = onto_graph()
    graph = Graph()
    for node in case["nodes"]:
        graph.add(node, "Concept")
    weights = {}
    for row in case["edges"]:
        edge = (row["source"], row["relation"], row["target"])
        graph.link(*edge)
        weights[edge] = row["weight"]
    trace = algorithms.dijkstra_trace(graph, case["start"], weights=weights)
    # Each card displays the recorded state; it does not calculate a shortest path.
    distances = dict.fromkeys(trace["nodes"])
    distances[trace["start"]] = 0
    parents = dict.fromkeys(trace["nodes"])
    settled = set()
    arcs = [(e["source"], e["target"]) for e in trace["edges"]]
    cards = []

    def card(label, active=None):
        args = {
            "nodes": trace["nodes"], "edges": [list(edge) for edge in arcs], "directed": True,
            "node_labels": {n: f"{n}: {distances[n] if distances[n] is not None else words['graph_unknown']}"
                            for n in trace["nodes"]},
            "node_colors": ["#26834A" if n in settled else "#A0A0A0" for n in trace["nodes"]],
            "edge_labels": [str(e["weight"]) for e in trace["edges"]],
            "edge_colors": ["#B45309" if edge == active else "#667784" for edge in arcs],
            "width": 480, "height": 360, "font_size": 18,
            "margin": {"l": 54, "r": 54, "t": 48, "b": 36},
        }
        predecessor = " · ".join(f"{n}: {p}" for n, p in parents.items() if p is not None)
        cards.append(f"**{len(cards)}. {label}**\n\n" + rich.toon_fence("graph", args)
                     + (f"\n\n{words['graph_parent']}：{predecessor}" if predecessor else ""))

    card(words["graph_initial"])
    for event in trace["events"]:
        kind = event["kind"]
        active = None
        if kind == "settle":
            settled.add(event["node"])
            label = words["graph_settle"].format(**event)
        elif kind == "stale":
            label = words["graph_stale"].format(**event)
        elif kind == "relax":
            active = event["source"], event["target"]
            if event["improved"]:
                distances[active[1]], parents[active[1]] = event["candidate"], active[0]
            label = words["graph_relax_yes" if event["improved"] else "graph_relax_no"].format(**event)
        else:
            raise ValueError(f"unknown ONTO trace event {kind!r}")
        card(label, active)
    if {"distance": distances, "predecessor": parents} != trace["result"]:
        raise ValueError("displayed ONTO trace does not reconstruct the provider result")
    source = ":::cards " + words["graph_open"] + "\n" + "\n---\n".join(cards) + "\n:::"
    fragment = rich.figure_css_once(rich.render_fragment(source, build_time={}))
    cost = distances[case["goal"]]
    result = words["graph_result"].format(goal=case["goal"], cost=words["graph_unknown"] if cost is None else cost)
    receipt = json.dumps(trace, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    return (f'<details id="pyramid-graph-replay"><summary>{html.escape(words["graph_open"])}</summary>'
            f'<p>{html.escape(words["graph_help"])}</p><style>{rich.notation_css(fragment, markdown)}</style>'
            f'{fragment}<p><strong>{html.escape(result)}</strong></p>'
            f'<script type="application/json" data-onto-trace>{receipt}</script></details>')


SEARCH_COLORS = {"unseen": "#A0A0A0", "waiting": "#3B82F6", "current": "#B45309", "visited": "#26834A"}


def search_replay(manuscript, words, algorithm):
    """Place ONTO's actual BFS or DFS events in the same Markdown cards and DRAW graphs as the Dijkstra replay.

    ``algorithm`` is "bfs" or "dfs". Each card shows the recorded state after one event; it does not search."""
    import markdown
    from scripts.cli_support import onto_graph, rich_markdown as rich

    case = rich.app_data(manuscript, "pyramid-sort-wave")["graph_replay"]
    Graph, algorithms = onto_graph()
    graph = Graph()
    for node in case["nodes"]:
        graph.add(node, "Concept")
    for row in case["edges"]:
        graph.link(row["source"], row["relation"], row["target"])
    trace = getattr(algorithms, "breadth_first_trace" if algorithm == "bfs" else "depth_first_trace")(graph, case["start"])
    nodes = trace["nodes"]
    arcs = [(e["source"], e["target"]) for e in trace["edges"]]
    state = dict.fromkeys(nodes, "unseen")
    parents = dict.fromkeys(nodes)
    order = []
    cards = []

    def card(label, active=None, current=None):
        colors = [SEARCH_COLORS["current"] if n == current else SEARCH_COLORS[state[n]] for n in nodes]
        args = {
            "nodes": nodes, "edges": [list(edge) for edge in arcs], "directed": True,
            "node_colors": colors,
            "edge_colors": ["#B45309" if edge == active else "#667784" for edge in arcs],
            "width": 480, "height": 360, "font_size": 18,
            "margin": {"l": 54, "r": 54, "t": 48, "b": 36},
        }
        visited = " → ".join(order) if order else words["search_none"]
        predecessor = " · ".join(f"{n}: {p}" for n, p in parents.items() if p is not None)
        cards.append(f"**{len(cards)}. {label}**\n\n" + rich.toon_fence("graph", args)
                     + f"\n\n{words['search_order']}：{visited}"
                     + (f"\n\n{words['graph_parent']}：{predecessor}" if predecessor else ""))

    card(words["graph_initial"])
    for event in trace["events"]:
        kind, node, parent = event["kind"], event["node"], event["parent"]
        active = (parent, node) if parent is not None else None
        current = None
        if kind == "visit":
            state[node] = "visited"
            order.append(node)
            if parent is not None:
                parents[node] = parent
            current = node
            label = (words["search_start"] if parent is None else words["search_visit"]).format(**event)
        elif kind == "discover":
            state[node] = "waiting"
            parents[node] = parent
            label = words["search_discover"].format(**event)
        elif kind == "seen":
            label = words["search_seen_bfs" if algorithm == "bfs" else "search_seen_dfs"].format(**event)
        else:
            raise ValueError(f"unknown ONTO trace event {kind!r}")
        card(label, active, current)
    if order != trace["result"]["order"]:
        raise ValueError("displayed ONTO trace does not reconstruct the provider result")
    plain = getattr(algorithms, "breadth_first" if algorithm == "bfs" else "depth_first")(graph, case["start"])
    if order != [case["start"], *plain]:
        raise ValueError("displayed ONTO trace differs from the provider's search order")
    source = ":::cards " + words[f"{algorithm}_open"] + "\n" + "\n---\n".join(cards) + "\n:::"
    fragment = rich.figure_css_once(rich.render_fragment(source, build_time={}))
    receipt = json.dumps(trace, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    result = words["search_result"].format(order=" → ".join(order))
    return (f'<details id="pyramid-{algorithm}-replay"><summary>{html.escape(words[f"{algorithm}_open"])}</summary>'
            f'<p>{html.escape(words[f"{algorithm}_help"])}</p><style>{rich.notation_css(fragment, markdown)}</style>'
            f'{fragment}<p><strong>{html.escape(result)}</strong></p>'
            f'<script type="application/json" data-onto-trace="{algorithm}">{receipt}</script></details>')


def pyramid_panel(ui):
    """🧰 The 🔺 card's maker (project_pages.py card_parts): its #panel of the one screen."""
    from pswlib.pyramid_sort_wave import pyramid_sort_wave_html

    def make(title, words):
        # 🌊 FFSS sorts at build time (its defaults: 280 bars, seed 42, Bogo capped at 1000); the Canvas only replays them.
        ffss = runpy.run_path(str(ROOT / "vendor/pyramid_sort_wave_ffss.py"))   # 📦 vendor.lock.json pins it
        traces = [dataclasses.asdict(trace) for trace in ffss["run_experiment"]()]
        # 🔤 PSWB draws it in its own UI_FONT (Meiryo first, as the Pages font check asks); nothing restated here
        demo = pyramid_sort_wave_html(title=title, element_id="pyramid-sort-wave-demo", traces=traces, design=True)
        # 🔢 The view's h1 is its title; the module's algorithm name is a heading under it (#620: one h1 per view).
        heading = '<h1 class="psw-title" data-psw-title>'
        if demo.count(heading) != 1:
            raise ValueError("PySaiyanWeBoo's pyramid_sort_wave_html changed its algorithm heading")
        start = demo.index(heading)
        end = demo.index("</h1>", start)
        demo = demo[:start] + '<h2 class="psw-title" data-psw-title>' + demo[start + len(heading):end] + "</h2>" + demo[end + 5:]
        # 🔤 Japanese, emoji-first (#808): the static controls, then the replay's status lines in its script
        bars = traces[0]["bar_count"]
        say = lambda name, **slots: html.escape(words[name].format(**slots), quote=True)
        demo = _say(demo, (
            *_labels(ui, words, (("play", "▶️ Play / Restart"), ("next", "⏭️ Next"), ("wave", "🌊 Wave Sweep"))),
            ('<label class="psw-speed">Speed ', f'<label class="psw-speed">{say("speed")} '),
            ('aria-label="Algorithm"', f'aria-label="{say("algorithm")}"'),
            ('aria-label="Controls"', f'aria-label="{say("controls")}"'),
            (">0 operations</p>", f">{say('ops', n=0)}</p>"),
            (f"Shape: Pyramid · {bars} bars · shuffled start</p>", f"{say('status', n=bars)}</p>"),
            ("`${op.toLocaleString()} operations`", f"`{_js(words['ops'], n='op.toLocaleString()')}`"),
            ("`${trace.operations.toLocaleString()} operations`", f"`{_js(words['ops'], n='trace.operations.toLocaleString()')}`"),
            ("`Capped cleanly at ${trace.step_cap} — ${trace.name} never finished`",
             f"`{_js(words['capped'], n='trace.step_cap', name='trace.name')}`"),
            ('statusLabel.textContent = "Complete";', f"statusLabel.textContent = `{_js(words['done'])}`;"),
            ('statusLabel.textContent = "Sorted — running white wave sweep";', f"statusLabel.textContent = `{_js(words['sorted'])}`;"),
            ('statusLabel.textContent = "Completion wave sweep";', f"statusLabel.textContent = `{_js(words['sweep'])}`;"),
            ('opsLabel.textContent = "0 operations";', f"opsLabel.textContent = `{_js(words['ops'], n='0')}`;"),
            ("`Shape: Pyramid · ${N} bars · shuffled start`", f"`{_js(words['status'], n='N')}`"),
            # 🎛️ the controls sit under the algorithm's name, above the tall pyramid, so they show at 1280×937 too (#810)
            ("</style>", "#pyramid-sort-wave-demo .psw-controls{margin-block:0 16px}</style>"),
        ))
        start = demo.index('<section class="psw-controls"')
        end = demo.index("</section>", start) + len("</section>")
        controls, demo = demo[start:end], demo[:start] + demo[end:]
        stage = '<div class="psw-stage"'
        if demo.count(stage) != 1:
            raise ValueError("PySaiyanWeBoo's pyramid_sort_wave_html changed its stage")
        from scripts.cli_support import rich_markdown as rich
        manuscript = rich.read("docs/site.md#pyramid-sort-wave")
        from scripts.math_replay import algorithm_replay
        # 🪗 PSWB's accordion look around the four replays; their bodies are not in a <div>, so they get its 16px here
        return ('<div class="ui-accordion">' + graph_replay(manuscript, words) + search_replay(manuscript, words, "bfs")
                + search_replay(manuscript, words, "dfs") + algorithm_replay(words) + "</div>"
                + "<style>#pyramid-sort-wave-panel .ui-accordion>details>:not(summary){margin-inline:16px}</style>" + demo.replace(stage, controls + stage, 1))

    return _panel(ui, "pyramid-sort-wave", make, ("head", "controls", "stage"))


def tetris_panel(ui):
    """🧰 The 🧱 card's maker: PSWB replays the FFSS tetris-board/v1 record vendored at vendor/."""
    import json
    from pswlib.tetris_board import tetris_board_html

    def make(title, words):
        # 🧱 FFSS records the frames; the Canvas only draws them and loops.
        trace = json.loads((ROOT / "vendor/tetris-board-trace.json").read_text(encoding="utf-8"))
        # 🧱 The provider owns heading, controls, labels and replay; the host only fits the canvas above its fixed footer.
        return (tetris_board_html(title=title, element_id="tetris-board-demo", trace=trace, design=True,
                                  show_title=False, words={name: said for name, said in words.items() if name != "noscript"})
                + '<style>#tetris-board-demo canvas{width:auto;max-width:100%;'
                  'max-height:max(256px,100dvh - 464px);margin-inline:auto}</style>')

    return _panel(ui, "tetris-board", make)


def etch_panel(ui):
    """🧰 The ✏️ card's maker: PSWB's 2-dial Etch A Sketch (FFSS's backlash / clamp / shake model, live in the browser)."""
    from pswlib.etch_sketch_ui import etch_sketch_html

    def make(title, words):
        # 📐 multiples of 8; 🔤 PSWB's UI_FONT by default; 🌐 the manuscript's icons and words (PSWB escapes them)
        return etch_sketch_html(title=title, element_id="etch-sketch-demo", width=480, height=320,
                                design=True, show_title=False, words={name: said for name, said in words.items() if name != "noscript"})

    return _panel(ui, "etch-sketch", make)
