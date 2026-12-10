#!/usr/bin/env python3
"""🌊 4次元ポケットの流体・循環専門部品の 🐍: 📜 TTL → 🏛️ FFSS の moniac_engine が流す → 📊 DRAgoWing の graph_figure が描く。

🏛️ モニアック式の実験台も 🧠 知識の流れも同じ回路: 槽（節点）と管（辺）、値・係数は TTL。流路の指定は述語ごと。
ページ（tools/#simulation）では別室（Web Worker）の Pyodide が、その公開時に記録した FFSS の fluidlib/ と DRAgoWing の dragowing.py の隣で
動かす（media/flow/python.json）。テストでは CPython が FFSS と DRAgoWing の checkout の隣で同じものを動かす。

``load(ttl)`` → 図と状態の JSON。あとは ``tick()``・``reset()``・``stimulate(槽)``・``retune(番号, 値)``・``pick(seed)``・
``view(dims, focus)``。どれも PySaiyanWeBoo の pylab の約束の JSON（figures・status・details・items・focus・knobs・text）を返す。
数は回路から機械的に決まる: 🎛 knobs は管 1 本に 1 つ（``_pipes``）、📊 items は槽 1 つに 1 つ（[値, 名前, 今の量]）。
ページはそれを描くだけ（実験台の HTML・JS・CSS は pylab の部品）。
"""
from __future__ import annotations

import json
import math
import random
import re
from decimal import Decimal

from dragowing import graph_figure, series_figure
from fluidlib.fixedq import ONE, from_q, to_q
from fluidlib.moniac_engine import FFSS, FIELD, RDF_VALUE, SPEC_KEYS, Iri, Literal, field_value, build, read_ttl, ttl_spec, ttl_variables, write_ttl

RDFS_LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
FLOW_ACTIVE = "#2f81f7"
FLOW_IDLE = "#64748b"

_lab: dict = {}
_seen = {"dims": 2, "focus": None}   # 👀 what the page shows: 2D / 3D and the chosen tank (kept across loads)


def _short(name: str) -> str:
    """🏷 IRI の最後のひと区切り（urn:example:水 → 水）。"""
    return re.split(r"[#/:]", name.rstrip("#/:"))[-1] or name


def _display_names(names: list[str], triples: list) -> dict[str, str]:
    """Use explicit RDF labels without changing the FFSS tank identities."""
    short = [_short(name) for name in names]
    labels = dict(zip(names, short if len(set(short)) == len(short) else names))
    chosen = {}
    for subject, predicate, term in triples:
        if predicate != RDFS_LABEL:
            continue
        name = subject.removeprefix(FFSS + "tank:")
        if name not in labels:
            continue
        if isinstance(term, Literal):
            if term.datatype not in (None, "http://www.w3.org/2001/XMLSchema#string"):
                continue
            value, language = term.lexical, (term.language or "").lower()
        elif type(term) is str:
            value, language = term, ""
        else:
            continue
        if value.strip():
            rank = 0 if language.split("-")[0] == "ja" else 1 if not language else 2
            candidate = (rank, value)
            if name not in chosen or candidate < chosen[name]:
                chosen[name] = candidate
    labels.update({name: value for name, (_, value) in chosen.items()})
    return labels


def _spec(triples: list) -> tuple[dict, dict]:
    """Extract display fields before building the FFSS circuit."""
    spec = ttl_spec(triples)
    if not any(spec.get(key) for key in ("tanks", "channels", "flumes")):
        raise ValueError("流路か槽を指定してください（述語に f:direction と f:tau、または槽に f:volume）")
    marks = {key: spec.pop(key) for key in list(spec) if key not in SPEC_KEYS}   # 🏷 unit・icon などは回路に入れない
    return spec, marks


def load(text: str) -> str:
    """📜 TTL を読んで組み直す（時刻 0）。"""
    triples = read_ttl(text)
    spec, marks = _spec(triples)
    return _start(spec, marks, triples)


def _start(spec: dict, marks: dict, triples: list) -> str:
    net = build(spec)
    _lab.update(triples=triples, spec=spec, marks=marks, net=net, n=0, history=[], expected=net.total_q(),
                labels=_display_names(list(net.nodes), triples), per=max(1, round(1 / net.dt)))
    _record()
    return view()


def _record() -> None:
    net = _lab["net"]
    _lab["history"] = (_lab["history"] + [(_lab["n"] * net.dt, [from_q(nd["v"]) for nd in net.nodes.values()])])[-61:]


def tick(times: int = 1) -> str:
    """▶️ 1 刻み = 時刻 1 ぶん（dt が 0.25 なら 4 ステップ）。"""
    net = _lab["net"]
    for _ in range(times * _lab["per"]):
        net.step(_lab["n"])
        _lab["n"] += 1
    _record()
    return view()


def reset() -> str:
    """🔄 今の TTL（つまみの値を含む）の初めの量へ。"""
    spec, marks = _spec(_lab["triples"])
    return _start(spec, marks, _lab["triples"])


def stimulate(name: str, amount: float = 1.0) -> str:
    """⚡ 槽に足す（総量はその分だけ増える。⚖️ の期待値も足す）。"""
    _lab["net"] = build(_lab["spec"]).carry(_lab["net"], add={name: amount})
    _lab["expected"] += to_q(amount)
    _record()
    return view(focus=name)


def _pipes() -> list[dict]:
    """🚰 組んだ回路の管ごとに 1 つ: 🎛 つまみが動かす係数（ポンプは rate、弁は tau、ほかはその管の最初の数）と、TTL のどこにあるか。
    自前の管（f:law のある <urn:ffss:link:…>）はその文。述語の管は、その管だけの 🎛 文（f:law なしの <urn:ffss:link:…>）、なければ述語の文を
    もとに足す（``at`` は None）。係数が 🎚 変数（ONTO の ε など）の名指しなら、変数の rdf:value（同じ変数の管はみな動く）。"""
    triples, links, labels = _lab["triples"], _lab["spec"].get("links", []), _lab["labels"]
    said = {(s, p): (i, o) for i, (s, p, o) in enumerate(triples)}
    law = {s for s, p, _o in triples if p == FIELD + "law"}
    own = [s for s in dict.fromkeys(s for s, p, _o in triples if p.startswith(FIELD)) if s.startswith(FFSS + "link:") and s in law]   # 📜 ttl_spec の順
    tuned = {(said.get((s, FIELD + "src"), (0, None))[1], said.get((s, FIELD + "dst"), (0, None))[1]): s
             for s in dict.fromkeys(s for s, _p, _o in triples) if s.startswith(FFSS + "link:") and s not in law}
    variables = ttl_variables(triples)
    rows = []
    for n, link in enumerate(links):
        key = next((k for k in (("rate",) if link["law"] == "pump" else ("tau",)) + tuple(link) if k not in
                    ("law", "src", "dst", "sensor", "delay", "stages", "volume", "area", "head") and type(link.get(k)) in (int, float)), None)
        if key is None:
            continue
        src, dst = link["src"], link["dst"]
        if n < len(own):                                                    # 🚰 自前の管: 名前（番号だけなら 槽→槽）
            subject, name = own[n], _short(own[n])
            name = f"{labels[src]}→{labels[dst]}" if name.isdigit() else name
        else:                                                               # 🧠 述語の管: その管だけの文、なければ述語（か既定）の文
            subject, name = tuned.get((src, dst)), f"{labels[src]}→{labels[dst]}"
        if subject is None or (subject, FIELD + key) not in said:
            template = next((said[(q, FIELD + key)] for q in [p for s, p, o in triples if (s, o) in ((src, dst), (dst, src))] + [FFSS + "link"]
                             if (q, FIELD + key) in said), None)
            at, value = None, template[1] if template else None
        else:
            at, value = said[(subject, FIELD + key)]
        row = {"src": src, "dst": dst, "key": key, "at": at, "template": value, "label": f"{name} {key}", "value": link[key]}
        if isinstance(value, Iri) and value in variables:                 # 🎚 変数の名指し: 変数の値を動かす（値域つき）
            variable = variables[value]
            word = next((o.lexical for s, p, o in triples if s == value and p == RDFS_LABEL and isinstance(o, Literal)),
                        _short(value))
            row.update(at=said[(value, RDF_VALUE)][0], label=f"{name} {key} = {word} {variable['range']}", value=variable["value"],
                       **{lim: variable[bound] for lim, bound in (("min", "minInclusive"), ("max", "maxInclusive")) if bound in variable})
        rows.append(row)
    return rows


def knobs() -> list[dict]:
    """🎛 管 1 本に 1 つ（組んだ回路の管の順）: 名前（槽→槽）と係数の今の値。🎚 変数を名指す管は、その変数の値と値域。"""
    return [{"index": n, "label": row["label"], "value": row["value"], **{k: row[k] for k in ("min", "max") if k in row}}
            for n, row in enumerate(_pipes())]


def retune(index: int, value: float) -> str:
    """🎛 つまみ（knobs の index）を value に。述語の管ははじめてなら、その管だけの文を足す（述語の係数はほかの管のまま）。
    中身は 📦 carry で引き継ぐので、流しながら変えても総量は変わらない。"""
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("つまみの値は有限の数で")
    row = _pipes()[index]
    triples = _lab["triples"].copy()
    if row["at"] is None:                                                   # 🧠 述語の管: <urn:ffss:link:src→dst> を足す
        subject = Iri(f"{FFSS}link:{_short(row['src'])}→{_short(row['dst'])}")
        old = row["template"] if isinstance(row["template"], Literal) else Literal(str(row["value"]), datatype="http://www.w3.org/2001/XMLSchema#decimal")
        integer = float(value).is_integer() and type(field_value(old)) is int
        lexical = str(int(value)) if integer else format(Decimal(str(float(value))), "f")
        datatype = old.datatype if integer or type(field_value(old)) is not int else "http://www.w3.org/2001/XMLSchema#decimal"
        triples += [(subject, FIELD + "src", Iri(row["src"])), (subject, FIELD + "dst", Iri(row["dst"])),
                    (subject, FIELD + row["key"], Literal(lexical, datatype=datatype))]
    else:
        s, p, o = triples[row["at"]]
        value = int(value) if type(field_value(o)) is int and float(value).is_integer() else float(value)
        if isinstance(o, Literal):
            datatype = o.datatype
            if type(field_value(o)) is int and type(value) is float:
                if p.startswith(FIELD):
                    raise ValueError("整数の係数には整数を指定してください")
                datatype = "http://www.w3.org/2001/XMLSchema#double"       # 🎚 変数の値（0 と書いたものなど）は小数にしてよい
            lexical = format(Decimal(str(value)), "f") if datatype == "http://www.w3.org/2001/XMLSchema#decimal" else str(value)
            value = Literal(lexical, datatype=datatype)
        triples[row["at"]] = (s, p, value)
    spec, marks = _spec(triples)
    _lab["net"] = build(spec).carry(_lab["net"])
    _lab.update(spec=spec, marks=marks, triples=triples)
    return view()


def pick(seed: int) -> str:
    """🎲 seed で槽を 1 つ選ぶ（同じ seed なら同じ槽）。"""
    names = list(_lab["net"].nodes)
    return view(focus=names[random.Random(seed).randrange(len(names))])


def _details(name: str) -> str:
    net, unit = _lab["net"], _lab["marks"].get("unit", "")
    labels = _lab["labels"]
    lines = [f"🏷 {labels[name]}" + (f" · {name}" if labels[name] != name else ""),
             f"💧 量 {from_q(net.nodes[name]['v']):.6g} {unit}",
             "🔵 青: 直近の計算ステップに移動 · 灰: 初期または移動なし"]
    def display(term):
        if isinstance(term, Literal):
            return term.lexical + ("@" + term.language if term.language else "^^<" + term.datatype + ">")
        return str(term)

    lines += [f"📖 {s} → {o} ({p})" for s, p, o in _lab["triples"]
              if name in (s, o) and isinstance(o, Iri) and not p.startswith(FIELD)]
    lines += [f"📌 {_short(p)} = {display(o)}" for s, p, o in _lab["triples"]
              if s == name and not p.startswith(FIELD) and not isinstance(o, Iri)]
    lines += [f"{'→' if ln['src'] == name else '←'} {labels[ln['dst'] if ln['src'] == name else ln['src']]} · {ln['kind']}"
              + "".join(f" {k} {ln[k]:g}" for k in ("rate", "tau") if isinstance(ln.get(k), (int, float)))
              for ln in net.links if name in (ln["src"], ln["dst"])]
    return "\n".join(lines)


def view(dims: int | None = None, focus: str | None = None) -> str:
    """📊 2D / 3D の回路図・量の推移・状態・選んだ槽のこと・つまみ・今の TTL（JSON の文字列）。dims・focus は次の呼び出しまで覚える。"""
    if dims is not None:
        if dims not in (2, 3):
            raise ValueError("dims は 2 か 3")
        _seen["dims"] = dims
    if focus is not None:
        _seen["focus"] = focus
    net, marks = _lab["net"], _lab["marks"]
    names = list(net.nodes)
    labels = _lab["labels"]
    label = [labels[name] for name in names]
    edges = [(ln["src"], ln["dst"]) for ln in net.links]
    # FFSS records actual moved fixed-point quantities, not requested rates.
    # A fresh network has no previous step; a delayed transfer is not arrival.
    flows = net.last_flow if net.last_flow else [0] * len(edges)
    if len(flows) != len(edges):
        raise ValueError("flow observation does not match the declared links")
    volumes = _lab["history"][-1][1]
    title = f"{marks.get('icon', '🌊')} {marks.get('title', '')}".strip()
    graph = graph_figure(names, edges, volumes, dims=_seen["dims"], title=title, directed=True,
                         node_labels=labels, edge_colors=[FLOW_ACTIVE if amount else FLOW_IDLE for amount in flows])
    times = [t for t, _ in _lab["history"]]
    chart = {"data": [], "layout": None}
    for i, name in enumerate(label):
        part = series_figure(times, [row[i] for _t, row in _lab["history"]], name=name, x_title="⏱ 時刻",
                             y_title=f"量 {marks.get('unit', '')}".strip(), mode="lines")
        chart["data"] += part["data"]
        chart["layout"] = chart["layout"] or part["layout"]
    error = net.total_q() - _lab["expected"]
    unit = marks.get("unit", "")
    status = (f"⏱ {_lab['n'] * net.dt:g} · {len(names)} 槽 · {len(net.links)} 管 · Σ {from_q(net.total_q()):.6g} {unit} · "
              + ("⚖️ ±0" if error == 0 else f"⚠️ {error:+d} ulp"))
    focus = _seen["focus"] if _seen["focus"] in net.nodes else names[0]
    amounts = [f"{v:.6g} {unit}".strip() for v in volumes]                              # 📊 槽 1 つに 1 つ: 今の量
    return json.dumps({"figures": [graph, chart], "status": status, "items": [[n, shown, held] for n, shown, held in zip(names, label, amounts)],   # 🐍 PSWB pylab
                       "focus": focus, "details": _details(focus), "knobs": knobs(), "text": write_ttl(_lab["triples"])}, ensure_ascii=False)


if __name__ == "__main__":
    import sys
    print(load(sys.stdin.read()))
