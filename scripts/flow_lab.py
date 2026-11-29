#!/usr/bin/env python3
"""🌊 流れの実験室の 🐍: 📜 TTL → 🏛️ FFSS の moniac_engine が流す → 📊 DRAgoWing の graph_figure が描く。

🏛️ モニアック式の実験台も 🧠 知識の流れも同じ回路: 槽（節点）と管（辺）、値・係数は TTL。流路の指定は述語ごと。
ページ（tools/#flow）では別室（Web Worker）の Pyodide が、その公開時に記録した moniac_engine.py・fixedq.py・fluids.py・dragowing.py の隣で
動かす（media/flow/python.json）。テストでは CPython が FFSS と DRAgoWing の checkout の隣で同じものを動かす。

``load(ttl)`` → 図と状態の JSON。あとは ``tick()``・``reset()``・``stimulate(槽)``・``retune(番号, 値)``・``pick(seed)``・
``view(dims, focus)``。どれも PySaiyanWeBoo の pylab の約束の JSON（figures・status・details・items・focus・knobs・text）を返し、
ページはそれを描くだけ（実験台の HTML・JS・CSS は pylab の部品）。
"""
from __future__ import annotations

import json
import random
import re
from decimal import Decimal

from dragowing import graph_figure, series_figure
from fixedq import ONE, from_q, to_q
from moniac_engine import FFSS, FIELD, RDF_VALUE, SHACL, SPEC_KEYS, Iri, Literal, field_value, build, read_ttl, ttl_spec, ttl_variables, write_ttl

_lab: dict = {}
_seen = {"dims": 2, "focus": None}   # 👀 what the page shows: 2D / 3D and the chosen tank (kept across loads)


def _short(name: str) -> str:
    """🏷 IRI の最後のひと区切り（urn:example:水 → 水）。"""
    return re.split(r"[#/:]", name.rstrip("#/:"))[-1] or name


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
                per=max(1, round(1 / net.dt)))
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


def knobs() -> list[dict]:
    """🎛 動かせる係数: 管・道（述語）・全部の道の既定の数（槽の量・断面、全体の dt、遅れの段は除く）と、🎚 変数の値・下限・上限。"""
    ends: dict[str, dict] = {}                                 # 🚰 番号だけの管（FFSS の spec_ttl）は 槽→槽 で名乗る
    for s, p, o in _lab["triples"]:
        if p in (FIELD + "src", FIELD + "dst"):
            ends.setdefault(s, {})[p[len(FIELD):]] = _short(str(o))
    rows = []
    for i, (s, p, o) in enumerate(_lab["triples"]):
        o = field_value(o) if p.startswith(FIELD) else o
        key = p[len(FIELD):] if p.startswith(FIELD) else ""
        if (key and type(o) in (int, float) and key not in ("delay", "stages", "volume", "area", "head")
                and not s.startswith((FFSS + "tank:", FFSS + "spec"))):
            name = _short(s)
            if name.isdigit() and len(ends.get(s, {})) == 2:
                name = f"{ends[s]['src']}→{ends[s]['dst']}"
            rows.append({"index": i, "label": f"{name} {key}", "value": o})
    for name, variable in ttl_variables(_lab["triples"]).items():      # 🎚 値域つきの変数（ONTO の ε など）: 値・下限・上限を 1 か所で動かす
        at = {p: i for i, (s, p, _o) in enumerate(_lab["triples"]) if s == name}
        label = next((o.lexical for s, p, o in _lab["triples"] if s == name and p.endswith("rdf-schema#label") and isinstance(o, Literal)),
                     _short(name))                                          # 🏷 登録した名前（ε）があればそれで
        rows.append({"index": at[RDF_VALUE], "label": f"{label} {variable['range']}", "value": variable["value"],
                     **{key: variable[bound] for key, bound in (("min", "minInclusive"), ("max", "maxInclusive")) if bound in variable}})
        rows += [{"index": at[SHACL + bound], "label": f"{label} {words}", "value": variable[bound]}
                 for bound, words in (("minInclusive", "⬇ 下限"), ("minExclusive", "⬇ 下限（含まない）"),
                                      ("maxInclusive", "⬆ 上限"), ("maxExclusive", "⬆ 上限（含まない）")) if bound in variable]
    return rows


def retune(index: int, value: float) -> str:
    """🎛 つまみ（knobs の index）を value に。中身は 📦 carry で引き継ぐので、流しながら変えても総量は変わらない。"""
    s, p, o = _lab["triples"][index]
    value = int(value) if type(field_value(o)) is int and float(value).is_integer() else float(value)
    triples = _lab["triples"].copy()
    if isinstance(o, Literal):
        datatype = o.datatype
        if type(field_value(o)) is int and type(value) is float:
            if p.startswith(FIELD):
                raise ValueError("整数の係数には整数を指定してください")
            datatype = "http://www.w3.org/2001/XMLSchema#double"       # 🎚 変数の値・値域（0 と書いた下限など）は小数にしてよい
        lexical = format(Decimal(str(value)), "f") if datatype == "http://www.w3.org/2001/XMLSchema#decimal" else str(value)
        value = Literal(lexical, datatype=datatype)
    triples[index] = (s, p, value)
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
    lines = [f"🏷 {_short(name)}" + (f" · {name}" if _short(name) != name else ""), f"💧 量 {from_q(net.nodes[name]['v']):.6g} {unit}"]
    def display(term):
        if isinstance(term, Literal):
            return term.lexical + ("@" + term.language if term.language else "^^<" + term.datatype + ">")
        return str(term)

    lines += [f"📖 {s} → {o} ({p})" for s, p, o in _lab["triples"]
              if name in (s, o) and isinstance(o, Iri) and not p.startswith(FIELD)]
    lines += [f"📌 {_short(p)} = {display(o)}" for s, p, o in _lab["triples"]
              if s == name and not p.startswith(FIELD) and not isinstance(o, Iri)]
    lines += [f"{'→' if ln['src'] == name else '←'} {_short(ln['dst'] if ln['src'] == name else ln['src'])} · {ln['kind']}"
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
    short = [_short(n) for n in names]
    label = short if len(set(short)) == len(short) else names
    labels = dict(zip(names, label))
    edges = [(labels[ln["src"]], labels[ln["dst"]]) for ln in net.links]
    volumes = _lab["history"][-1][1]
    title = f"{marks.get('icon', '🌊')} {marks.get('title', '')}".strip()
    graph = graph_figure(label, edges, volumes, dims=_seen["dims"], title=title, directed=True)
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
    return json.dumps({"figures": [graph, chart], "status": status, "items": [[n, shown] for n, shown in zip(names, label)],   # 🐍 PSWB pylab
                       "focus": focus, "details": _details(focus), "knobs": knobs(), "text": write_ttl(_lab["triples"])}, ensure_ascii=False)


if __name__ == "__main__":
    import sys
    print(load(sys.stdin.read()))
