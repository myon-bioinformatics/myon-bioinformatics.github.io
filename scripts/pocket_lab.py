"""🪄 推定・推移工房: one topic is one picture and its calculation, computed by the same Python at build time and in the page.

A topic is a ``## `` section of the manuscript (docs/site.md#simulation) holding one ``estimate:`` TOON fence: the quantities a
reader moves (``params``), the FFSS simulator that runs (``model``, or none: the first ``values`` are then swept over ``x``), the
``lines`` drawn and the ``values`` worked out step by step. FFSS owns the simulators (``fluidlib``), DRAgoWing the figures, MAKIMONO
the browser modules and the Pyodide room; this file reads the fence, evaluates its formulas and lays the parts out.
"""
import ast
import base64
import csv
import functools
import html
import importlib
import io
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/site.md#simulation"
# SSIS owns stable divided differences. In the checkout use the SHA-locked
# vendor package; the Python room receives those exact sources beside this file.
if (ROOT / "vendor/ssislib/math_primitives.py").is_file() and str(ROOT / "vendor") not in sys.path:
    sys.path.insert(0, str(ROOT / "vendor"))
from ssislib.math_primitives import exp_diff_ratio, log_ratio_over_diff
from ssislib.spherical_dome_membrane_reference import spherical_dome_membrane_from_surface_load
from ssislib.central_force_effective_potential_reference import central_force_effective_potential_curve

AUXILIARY_MODELS = {"central_force_effective_potential_curve": central_force_effective_potential_curve}

TOOL = "simulation"
ROOM = "tools/simulation/python.json"   # 🐍 fetched when a condition is moved (the first figures are drawn from the build's answers)
MODULES = {"plotly": "./vendor/plotly.js", "tone": "./vendor/tone-studio.min.js", "records": "./vendor/pswb/js/records.js",
           "room": "./vendor/pswb/js/async-task.js", "hand": "./vendor/pswb/js/hand.js",
           "history": "./vendor/pswb/js/input.js", "tabs": "./vendor/pswb/js/artifact-tabs.js", "pager": "./vendor/pswb/js/pager.js", "ui": "./vendor/pswb/js/ui.js"}
CSS = """
.pocket-lab{display:grid;gap:16px}
.pocket-history:has(>button[data-chrome-history-adopted]):not(:has(>button:not([data-chrome-history-adopted]))){display:none!important}
.pocket-lab .ui-card{min-width:0;display:grid;gap:var(--ui-pocket-space);align-content:start}
.pocket-lab :is(h2,h3,.pocket-note,.pocket-figure-title,.pocket-check),.pocket-navigation :is(h2,h3){margin:0}
.pocket-lab .pocket-lead,.ui-studio-lead{margin:0 0 12px}
.pocket-lab [role=status]{flex:1 1 128px;text-wrap:balance;overflow-wrap:anywhere;margin:0}
.pocket-params{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,232px),1fr));gap:8px 16px}
.pocket-params label{display:grid;grid-template-columns:minmax(0,1fr) 96px;gap:0 8px;align-items:center;font-size:.875em;min-width:0}
.pocket-params input[type=number]{width:100%;min-width:0;min-height:40px;box-sizing:border-box}
.pocket-params input[type=range]{grid-column:1/-1;width:100%;min-width:0;min-height:32px;margin:0}
.pocket-prose>*{margin:0 0 8px}
.pocket-prose{min-width:0;max-width:100%}   /* 📱 #801: a wide formula scrolls inside its own box instead of widening the page on a phone */
.pocket-prose .ui-math-scroll{max-width:100%}
.pocket-note{font-weight:bold}
.pocket-view{width:100%;height:clamp(320px,40vh,440px);min-width:0;overflow:hidden}
[data-undrawn] .pocket-view:empty{height:16px}   /* 🫥 no drawing came: no room is kept for it */
.pocket-observation [data-pocket-figure-nav][hidden]{display:none}
@media print{.pocket-observation [data-pocket-figure-nav]{display:none!important}}
.pocket-observation .ui-shelf-row{margin:0;padding:0 0 8px}
.pocket-observation .ui-shelf-row>.pocket-figure{flex:0 0 min(92%,640px);min-width:0}
.pocket-scroll{overflow-x:auto;max-width:100%}
/* 🧮 the answer, then each step beside the last, sideways in their own box: a card per value, not a tall table */
.pocket-values,.pocket-values tbody{display:block;margin:0;border:0}
.pocket-values thead{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
.pocket-values tbody{display:flex;gap:8px;padding-bottom:8px}
.pocket-values tbody tr{flex:0 0 auto;width:max-content;max-width:min(88%,400px);min-width:160px;box-sizing:border-box;display:grid;grid-template-rows:auto auto 1fr;gap:4px;padding:8px;border:1px solid #8884;border-radius:var(--ui-radius)}
.pocket-values tbody :is(th,td){display:block;min-width:0;padding:0;border:0;text-align:start;overflow-wrap:anywhere}
.pocket-filled{color:var(--ui-muted)}
.pocket-values tbody tr[data-result]{border:2px solid var(--ui-accent)}
.pocket-values tbody td:last-child{grid-row:2}   /* 👀 what it comes to, right under its name */
.pocket-values [data-result]>td:last-child{font-size:1.25em}
.pocket-navigation{min-width:0;display:grid;gap:var(--ui-pocket-space);margin:0}
/* 🔇 the lead and the buttons say what the two rows are; the headings stay for a screen reader */
.pocket-navigation :is(h2,h3){position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
/* ↔️ fields and topics run sideways in their own box, never down the page */
.pocket-nav-row,.pocket-experiments{display:flex;gap:var(--ui-pocket-space);overflow-x:auto;padding-bottom:8px;scrollbar-width:thin}
.pocket-navigation .ui-button{flex:0 0 auto;max-width:var(--ui-pocket-card);min-height:44px;white-space:normal;text-align:start}
.pocket-navigation button[aria-pressed=true]{background:var(--ui-accent);color:var(--ui-bg)}
.pocket-quiz{display:grid;gap:var(--ui-pocket-space);min-width:0}
:is([data-simulation-library],.pocket-quiz) :is(.ffss-experiment,.dw-scrub,.dw-plot){max-width:100%;min-width:0}
[data-simulation-library] .dw-plot img,.tool-manuscript .dw-plot img{display:block;max-width:100%;height:auto}
[data-simulation-library] .dw-read li{overflow-wrap:normal}
[data-simulation-library] .dw-read li span{white-space:nowrap}
[data-pocket] [data-sim],#simulation-ising-replay{scroll-margin-top:64px}
#simulation-ising-replay .ui-shelf-row>li{width:min(92%,640px);justify-items:stretch}
.pocket-navigation [hidden]{display:none}
.pocket-workspace,.pocket-conditions,.pocket-observation{display:grid;grid-template-columns:minmax(0,1fr);gap:var(--ui-pocket-space);min-width:0;align-content:start}
/* ↔️ on a wide screen the words and conditions stand beside the picture they move, in whichever order the design puts them */
@media(min-width:901px){
  .pocket-workspace{grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:16px;align-items:start}
  .pocket-workspace:has(>.pocket-observation:first-child){grid-template-columns:minmax(0,3fr) minmax(0,2fr)}
  [data-ui-design-scope=simulation][data-ui-design=compact] .pocket-workspace{grid-template-columns:minmax(0,1fr) minmax(0,2fr)}
}
"""

def _power(base, exponent):
    """🧮 0**-1, a power past counting and a root of a negative number have no value here, as 1/0 has none: shown as —."""
    try:
        value = base ** exponent
    except (ZeroDivisionError, OverflowError):
        return math.nan
    return math.nan if isinstance(value, complex) else value


def _dome_ring_tension(phi_rad, radius_m, surface_load_newtons_per_square_meter):
    """Read the canonical SSIS continuous ring tension, not a second force model."""
    return spherical_dome_membrane_from_surface_load(
        phi_rad, radius_m=radius_m,
        surface_load_newtons_per_square_meter=surface_load_newtons_per_square_meter)["ring_tension_n"]


# 🧮 The formulas a manuscript writes: arithmetic, these functions, and readings of the model's run (READINGS).
FUNCTIONS = {"sqrt": math.sqrt, "ln": math.log, "log10": math.log10, "exp": math.exp, "sin": math.sin, "cos": math.cos,
             "abs": abs, "min": min, "max": max, "floor": math.floor, "ceil": math.ceil,
             "exp_diff_ratio": exp_diff_ratio, "log_ratio_over_diff": log_ratio_over_diff,
             "dome_ring_tension": _dome_ring_tension}
OPERATORS = {ast.Add: (1, "+", lambda a, b: a + b), ast.Sub: (1, "−", lambda a, b: a - b), ast.Mult: (2, "×", lambda a, b: a * b),
             ast.Div: (2, "÷", lambda a, b: a / b if b else math.nan), ast.Pow: (4, "^", _power)}
READINGS = {"peak": "{0}の最大", "trough": "{0}の最小", "when_peak": "{0}が最大になる時", "first": "{0}の最初の値", "last": "{0}の最後の値", "at": "{1} のときの{0}",
            "crossing": "{0}が {1} になる時", "gap": "{0}と {1} の差の最大", "result": "{0}"}
SPOKEN = {"sqrt": "√", "log10": "log₁₀", "exp": "e^", "floor": "切り捨て", "ceil": "切り上げ",
          "exp_diff_ratio": "指数差商（連続）", "log_ratio_over_diff": "対数差商（連続）",
          "dome_ring_tension": "連続リング張力"}


class _Units(ast.NodeTransformer):
    """📏 A number written with its unit, as the manuscripts' equations do (60*'min/h'): the unit is only said, never converted."""

    def visit_BinOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Mult) and isinstance(node.right, ast.Constant) and type(node.right.value) is str:
            number = node.left.right if isinstance(node.left, ast.BinOp) else node.left
            if not isinstance(number, ast.Constant) or type(number.value) not in (int, float):
                raise ValueError(f"📏 a unit follows its number: {ast.unparse(node)}")
            number.kind = node.right.value
            return node.left
        return node


@functools.lru_cache(maxsize=None)
def _tree(text):
    return _Units().visit(ast.parse(str(text), mode="eval").body)


def number(text, names, run=None):
    """🧮 One formula's value: names, numbers, + - * / **, FUNCTIONS and, with a ``run``, its READINGS. Nothing else is Python here."""
    def walk(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Name) and (node.id in names or node.id == "pi"):
            return names.get(node.id, math.pi)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)][2](walk(node.left), walk(node.right))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            if node.func.id in FUNCTIONS:
                values = [walk(arg) for arg in node.args]
                try:
                    return FUNCTIONS[node.func.id](*values)
                except (ValueError, OverflowError):   # ln of nothing, a power past counting: no value here, shown as —
                    return math.nan
            if node.func.id in READINGS and run is not None:
                return run.read(node.func.id, [ast.unparse(arg) for arg in node.args], names)
        raise ValueError(f"🧮 a formula takes numbers, names, + - * / ** and {', '.join([*FUNCTIONS, *READINGS])}: {text}")
    return walk(_tree(text))


def figures_of(value):
    """🔢 Four significant figures as a reader writes them: 12,345 / 0.0867 / 1.4×10⁻¹³."""
    if not math.isfinite(value):
        return "—"
    if value == 0 or 1e-3 <= abs(value) < 1e7:
        digits = max(0, 3 - math.floor(math.log10(abs(value)))) if value else 0
        text = f"{value:,.{min(digits, 6)}f}".replace("-", "−")
        return text.rstrip("0").rstrip(".") if "." in text else text
    mantissa, power = f"{value:.2e}".replace("-", "−", value < 0).split("e")
    return f"{mantissa}×10{str(int(power)).translate(str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))}"


def _constant(value):
    """A number the manuscript writes, as it writes it (273.15, not 273.1)."""
    if value == 0 or 1e-3 <= abs(value) < 1e7:
        return f"{value:,}"
    mantissa, power = f"{value:e}".split("e")
    return f"{mantissa.rstrip('0').rstrip('.')}×10{str(int(power)).translate(str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))}"


def written(text, said, lines=None):
    """✍️ A formula as it is read, each name through ``said`` (its symbol, or its number and unit) and each line a READING takes by its
    label: 体重 ÷ (身長 ÷ 100)²."""
    lines = {ast.unparse(_tree(key)): label for key, label in (lines or {}).items()}

    def walk(node, above=0):
        if isinstance(node, ast.Constant):
            word = _constant(node.value) + (f" {node.kind}" if node.kind else "")
            return f"({word})" if above == 5 and node.kind else word
        if isinstance(node, ast.Name):
            word = "π" if node.id == "pi" else said(node.id)
            return f"({word})" if above == 5 and " " in word or above > 1 and word.startswith("−") else word
        if isinstance(node, ast.UnaryOp):
            return f"−{walk(node.operand, 3)}" if above < 3 else f"(−{walk(node.operand, 3)})"
        if isinstance(node, ast.BinOp):
            level, sign, _ = OPERATORS[type(node.op)]
            if level == 4:
                power = walk(node.right)
                return walk(node.left, 5) + ({"2": "²", "3": "³"}.get(power) or (f"^({power})" if " " in power or "−" in power else f"^{power}"))
            line = f"{walk(node.left, level)} {sign} {walk(node.right, level + 1)}"
            return f"({line})" if above > level else line
        name = node.func.id
        args = [lines.get(ast.unparse(arg)) or walk(arg) for arg in node.args] if name in READINGS else [walk(arg) for arg in node.args]
        if name in READINGS:
            return f"「{READINGS[name].format(*args)}」"
        if name == "abs":
            return f"|{args[0]}|"
        return f"√{args[0]}" if name == "sqrt" and " " not in args[0] else f"{SPOKEN.get(name, name)}({', '.join(args)})"
    return walk(_tree(text))


class Run:
    """🌊 One answer to read: the rows along ``x`` (the model's samples, or the swept values) and the model's other results."""

    def __init__(self, x, rows, results):
        self.x, self.rows, self.results = x, rows, results

    def column(self, text, names):
        return [number(text, {**names, **row}) for row in self.rows]

    def read(self, name, args, names):
        if name == "result":
            return math.nan if self.results[args[0]] is None else self.results[args[0]]
        along, line = self.column(self.x, names), self.column(args[0], names)
        if name in ("peak", "when_peak"):
            top = max(range(len(line)), key=line.__getitem__)
            return line[top] if name == "peak" else along[top]
        if name == "trough":
            return min(line)
        if name in ("first", "last"):
            return line[0 if name == "first" else -1]
        if name == "gap":
            gaps = [abs(a - b) for a, b in zip(line, self.column(args[1], names), strict=True)]
            # A non-finite sample is not a successful error bound (max can hide a later NaN).
            return max(gaps) if all(map(math.isfinite, gaps)) else math.nan
        # ``at`` reads the line at an x, ``crossing`` the x where the line first meets a level: both between two rows, by a straight line
        want, base, other = number(args[1], names), *((along, line) if name == "at" else (line, along))
        for a, b, p, q in zip(base, base[1:], other, other[1:]):
            if min(a, b) <= want <= max(a, b):
                return p if a == b else p + (q - p) * (want - a) / (b - a)
        return math.nan   # it never gets there


def _drawing():
    """📈 DRAgoWing: the build's pinned one, or the room's beside this file."""
    if (ROOT / "vendor/dragowing/dragowing.py").is_file():
        return _rich()._dragowing()
    return importlib.import_module("dragowing")


def conditions(spec, given=None):
    """⚙️ The quantities used: each of ``params`` as written or as given, held inside its range."""
    given, used = given or {}, {}
    for row in spec["params"]:
        value = given.get(row["name"], row["value"])
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"⚙️ {row['name']} is a number")
        used[row["name"]] = min(row["max"], max(row["min"], value))
        if all(type(row[key]) is int for key in ("value", "min", "max", "step")):
            used[row["name"]] = round(used[row["name"]])
    return used


def worked(spec, given=None):
    """🧮 One topic worked out: ``(names, run)``. ``values`` go in order, each able to use those above it; the model runs when a value
    first reads it, so ``args`` may use the values above that point. Without a model the values are swept over the quantity ``x``."""
    names, model, x = conditions(spec, given), spec.get("model"), spec["x"]["key"]
    values, held = spec.get("values", []), []

    class Later:
        def read(self, *asked):
            return run().read(*asked)

    def run():
        if held:
            return held[0]
        if model:
            module, _, function = model.partition(".")
            if not re.fullmatch(r"[a-z0-9_]+", module) or not re.fullmatch(r"simulate_[a-z0-9_]+", function):
                raise ValueError(f"🌊 model names one fluidlib module and its simulate_ function: {model}")
            args = {key: number(value[1:], names) if type(value) is str and value.startswith("=") else value
                    for key, value in spec.get("args", {}).items()}   # "=…" is a formula, as in a spreadsheet; the rest goes as written
            answer = getattr(importlib.import_module(f"fluidlib.{module}"), function)(**args)
            held.append(Run(x, answer["samples"], answer))
        else:
            row = next(row for row in spec["params"] if row["name"] == x)
            count = round((row["max"] - row["min"]) / row["step"])
            points = [row["min"] + row["step"] * i for i in range(count + 1)] if count <= 240 else [
                row["min"] + (row["max"] - row["min"]) * i / 120 for i in range(121)]
            held.append(Run(x, [_steps(spec, {**names, x: point}) for point in points], {}))
        return held[0]

    for row in values:
        names[row["name"]] = number(row["formula"], names, Later())
    return names, run()


def _steps(spec, names):
    """🧮 The ``values`` once more, for one point of a sweep."""
    for row in spec["values"]:
        names[row["name"]] = number(row["formula"], names)
    return names


def _short(values):
    """Five significant figures for the drawing; a value that does not exist leaves a gap."""
    return [float(f"{value:.5g}") if math.isfinite(value) else None for value in values]


def line_figures(spec, names, run, before=None):
    """📈 The lines along ``x``, one figure per unit, with the run before this one dotted under it, then ``phase`` (one line against another)."""
    draw, x, figures = _drawing(), spec["x"], []
    runs = [(names, run, "", "solid")] + ([(*before, "前回・", "dot")] if before else [])
    axis = lambda label, unit: {"label": label, "unit": unit or "", "type": "continuous"}
    lines = {row["key"]: row for row in spec["lines"]}

    def add(title, x_axis, y_axis, series, slider=False):
        figure = draw.multi_series_figure(series, axes={"x": x_axis, "y": y_axis})
        figure["layout"].update(margin={"l": 64, "r": 16, "t": 16, "b": 48}, legend={"orientation": "h", "x": 0, "y": 1, "yanchor": "bottom"},
                                showlegend=len(series) > 1)
        if slider:   # ↔️ the time shown is moved by its range, not by buttons
            figure["layout"]["xaxis"]["rangeslider"] = {"visible": True, "thickness": 0.12}
        figures.append({"title": title, "figure": figure})

    colors = draw.SERIES_COLORS
    for unit in dict.fromkeys(row.get("unit", "") for row in lines.values()):
        group, series = [row for row in lines.values() if row.get("unit", "") == unit], []
        for had, one, prefix, dash in reversed(runs):
            for index, row in enumerate(group):
                series.append({"x": _short(one.column(x["key"], had)), "y": _short(one.column(row["key"], had)), "name": prefix + row["label"],
                               "color": colors[index % len(colors)], "dash": dash})
        if not spec.get("model"):   # 📍 where the conditions stand on the swept line
            for index, row in enumerate(group):
                series.append({"x": _short([names[x["key"]]]), "y": _short([number(row["key"], names)]), "name": f"📍 いまの{row['label']}",
                               "mode": "markers", "color": colors[index % len(colors)]})
        label = group[0]["label"] if len(group) == 1 else spec.get("y") or "・".join(row["label"] for row in group)
        add(f"{x['label']}と{label}", axis(x["label"], x.get("unit")), axis(label, unit), series, bool(spec.get("model")))
    if "phase" in spec:
        phase = spec["phase"]
        if isinstance(phase, dict):
            x_axis, y_axis = (axis(phase[key]["label"], phase[key].get("unit")) for key in ("x", "y"))
            pairs = phase["series"]
            if not pairs or phase.get("equal") and x_axis["unit"] != y_axis["unit"]:
                raise ValueError("🔁 phase needs a series, and equal axes need the same unit")
        else:
            across, up = (lines[key] for key in phase)
            x_axis, y_axis = (axis(row["label"], row.get("unit")) for row in (across, up))
            pairs = [{"across": across["key"], "up": up["key"], "label": up["label"]}]
        add(f"{x_axis['label']}と{y_axis['label']}", x_axis, y_axis,
            [{"x": _short(one.column(pair["across"], had)), "y": _short(one.column(pair["up"], had)),
              "name": prefix + pair["label"], "color": colors[index % len(colors)], "dash": dash}
             for had, one, prefix, dash in reversed(runs) for index, pair in enumerate(pairs)])
        if isinstance(phase, dict) and phase.get("equal"):
            layout = figures[-1]["figure"]["layout"]
            layout["xaxis"]["constrain"] = "domain"
            layout["yaxis"].update(scaleanchor="x", scaleratio=1, constrain="domain")
    if "auxiliary" in spec:
        auxiliary = spec["auxiliary"]
        provider = AUXILIARY_MODELS.get(auxiliary["provider"])
        lines, markers = auxiliary["series"], auxiliary.get("markers", [])
        if provider is None or not lines:
            raise ValueError("📈 auxiliary needs a registered provider and series")
        x, y = (auxiliary[key] for key in ("x", "y"))
        series = []
        for had, one, prefix, dash in reversed(runs):
            args = {key: number(value[1:], had, one) if type(value) is str and value.startswith("=") else value
                    for key, value in auxiliary.get("args", {}).items()}
            answer = provider(**args)
            rows = Run(x["key"], answer["samples"], answer)
            for index, row in enumerate(lines):
                series.append({"x": _short(rows.column(x["key"], had)), "y": _short(rows.column(row["key"], had)),
                               "name": prefix + row["label"], "color": colors[index % len(colors)], "dash": dash})
            for index, marker in enumerate(markers, len(lines)):
                positions, level = answer[marker["x"]], answer[marker["y"]]
                if (not isinstance(positions, list) or not all(type(v) in (int, float) and math.isfinite(v) for v in positions)
                        or type(level) not in (int, float) or not math.isfinite(level)):
                    raise ValueError("📈 auxiliary marker needs finite positions and level")
                if positions:
                    series.append({"x": positions, "y": [level] * len(positions), "mode": "markers",
                                   "name": prefix + marker["label"], "color": colors[index % len(colors)], "dash": dash})
        add(f"{x['label']}と{y['label']}", axis(x["label"], x.get("unit")), axis(y["label"], y.get("unit")), series)
    return figures


def _frames(figure, frames, labels, title):
    """🎞️ Plotly's own frames and slider: the page moves through time with no code of its own."""
    figure["frames"] = [{"name": str(index), **frame} for index, frame in enumerate(frames)]
    step = lambda index, label: {"method": "animate", "label": label, "args": [
        [str(index)], {"mode": "immediate", "frame": {"duration": 0, "redraw": True}, "transition": {"duration": 0}}]}
    figure["layout"]["sliders"] = [{"active": len(frames) - 1, "currentvalue": {"prefix": title + " "}, "pad": {"t": 48, "b": 8},
                                    "steps": [step(index, label) for index, label in enumerate(labels)]}]
    return figure


def picture(spec, names, run):
    """🗺️ What the model looked like at each moment (``view``): a ``map`` of its cells, a ``cloud`` of points or 3D ``paths``."""
    view, x, results = spec["view"], spec["x"], run.results
    labels = [f"{figures_of(value)} {x.get('unit', '')}".strip() for value in run.column(x["key"], names)]
    layout = {"margin": {"l": 56, "r": 16, "t": 16, "b": 40}}
    if view["kind"] == "map":
        frames, colors = results["frames"], view["colors"]
        rows, columns = len(frames[0]), len(frames[0][0])
        side = number(view.get("side", columns), names) / columns
        axis = {"label": view["across"], "unit": view.get("across_unit", ""), "type": "continuous"}
        figure = _drawing().matrix_figure([side * (i + 0.5) for i in range(columns)], [side * (i + 0.5) for i in range(rows)], frames[-1],
                                          axes={"x": axis, "y": axis}, colorbar_title=view["label"])
        low, high = colors[0]["at"], number(str(colors[-1]["at"]), names)
        share = [(number(str(row["at"]), names) - low) / (high - low) for row in colors]
        stops, trace = [[at, row["color"]] for at, row in zip(share, colors)], figure["data"][0]
        if "label" in colors[0]:   # 🟩 named states, not a scale: one flat color each
            count = len(colors)
            stops = [[(index + edge) / count, row["color"]] for index, row in enumerate(colors) for edge in (0, 1)]
            low, high = low - 0.5, high + 0.5
            trace.setdefault("colorbar", {}).update(tickvals=[row["at"] for row in colors], ticktext=[row["label"] for row in colors])
        trace.update(zmin=low, zmax=high, zauto=False, colorscale=stops)
        figure["layout"].update(layout)
        figure["layout"]["yaxis"].update(scaleanchor="x", scaleratio=1, constrain="domain")
        figure["layout"]["xaxis"].update(constrain="domain")
        frames = [{"data": [{"z": frame}], "traces": [0]} for frame in frames]
    elif view["kind"] == "cloud":
        frames, reach = results["frames"], number(view["reach"], names, run)
        axis = {"title": {"text": f"{view['across']} (<b>{view['across_unit']}</b>)"}, "range": [-reach, reach], "constrain": "domain"}
        figure = {"data": [{"type": "scatter", "mode": "markers", "x": frames[-1]["x"], "y": frames[-1]["y"],
                            "marker": {"size": 5, "opacity": 0.6, "color": _drawing().SERIES_COLORS[0]}}],
                  "layout": {**layout, "xaxis": axis, "yaxis": {**axis, "scaleanchor": "x", "scaleratio": 1}}}
        frames = [{"data": [{"x": frame["x"], "y": frame["y"]}], "traces": [0]} for frame in frames]
    elif view["kind"] == "paths":
        paths = [[_short(run.column(name + str(k), names)) for name in "xyz"] for k in (1, 2, 3)]
        colors, reach = _drawing().SERIES_COLORS, max(abs(v) for path in paths for line in path for v in line) * 1.08
        axis = {"range": [-reach, reach]}
        dot = lambda path, at: dict(zip("xyz", ([line[at]] for line in path)))
        figure = {"data": [{"type": "scatter3d", "mode": "lines", **dict(zip("xyz", path)), "name": f"⭐ 星{k + 1}", "hoverinfo": "skip",
                            "line": {"color": colors[k], "width": 4}} for k, path in enumerate(paths)]
                  + [{"type": "scatter3d", "mode": "markers", **dot(path, -1), "showlegend": False, "marker": {"color": colors[k], "size": 6}}
                     for k, path in enumerate(paths)],
                  "layout": {"margin": {"l": 0, "r": 0, "t": 8, "b": 8}, "legend": {"x": 0, "y": 1},
                             "scene": {"aspectmode": "cube", "xaxis": axis, "yaxis": axis, "zaxis": axis}}}
        frames = [{"data": [dot(path, at) for path in paths], "traces": [3, 4, 5]} for at in range(len(run.rows))]
    else:
        raise ValueError(f"🗺️ view.kind is map, cloud or paths: {view['kind']}")
    return {"title": view["title"], "figure": _frames(figure, frames, labels, x["label"])}


def _unit(unit, tag=True):
    """🖍️ A unit after its number, marked as in a sentence (Markdown's ``.md-unit``): 1/h is said /h."""
    unit = (unit or "").removeprefix("1") if (unit or "").startswith("1/") else unit
    return "" if not unit else f' <span class="md-unit">{html.escape(unit)}</span>' if tag else f" {unit}"


def calculation_html(spec, names, run):
    """🧮 The calculation beside the picture: each value's formula, the same formula with its numbers and units, and what it comes to."""
    rows = {row["name"]: row for row in [*spec["params"], *spec.get("values", [])]}
    lines = {row["key"]: row["label"] for row in spec["lines"]} | spec.get("counted", {})   # 🔢 what a result(name) is, in words
    symbol = lambda name: name
    # 🔤 k_e as k with a small e, once the words are escaped
    shown = lambda text: re.sub(r"([^\W_]+)_([^\W_]+)", r"\1<sub>\2</sub>", html.escape(text))

    def filled(name):
        return figures_of(names[name]) + _unit(rows[name].get("unit"), tag=False) if name in rows else name

    def steps(row):
        plain, put = (written(row["formula"], said, lines) for said in (symbol, filled))
        return f'<span class="pocket-formula">{shown(row["name"])} = {shown(plain)}</span>' + (
            f'<br><span class="pocket-filled">= {html.escape(put)}</span>' if put != plain else "")

    last = spec["values"][-1]["name"]
    # 🏁 the answer first, then the steps in the order they are worked. Shown as cards in a row, it is still a table: the roles say so
    body = "".join(
        f'<tr role="row"{" data-result" if row["name"] == last else ""}><th scope="row" role="rowheader">{html.escape(row["label"])}</th><td role="cell">{steps(row)}</td>'
        f'<td role="cell"><strong>{html.escape(figures_of(names[row["name"]]))}</strong>{_unit(row.get("unit"))}</td></tr>' for row in [spec["values"][-1], *spec["values"][:-1]])
    check = spec.get("check")
    proof = (f'<p class="pocket-check">🔎 {html.escape(check["label"])}: <strong>{html.escape(figures_of(number(check["formula"], names, run)))}</strong>'
             f'{_unit(check.get("unit"))}</p>') if check else ""
    return (f'<div class="pocket-scroll" tabindex="0" role="group" aria-label="🧮 計算（↔️ 横に送れます）"><table class="pocket-values" role="table">'
            f'<thead role="rowgroup"><tr role="row"><th scope="col" role="columnheader">量</th><th scope="col" role="columnheader">式と代入</th>'
            f'<th scope="col" role="columnheader">結果</th></tr></thead><tbody role="rowgroup">{body}</tbody></table></div>{proof}')


def evaluate(spec, given=None, before=None):
    """🪄 One topic's answer: the conditions used, its figures (the picture first) and its calculation. ``before`` is the last conditions,
    drawn dotted under these. The build writes the first answer; the page asks this same function in its Python room."""
    names, run = worked(spec, given)
    earlier = worked(spec, before) if before and conditions(spec, before) != conditions(spec, given) else None
    figures = [picture(spec, names, run)] if "view" in spec else []
    return {"params": conditions(spec, given), "figures": figures + line_figures(spec, names, run, earlier),
            "html": calculation_html(spec, names, run)}


def csv_text(spec, given=None):
    """💾 The lines as CSV: x, then each line, every head with its unit."""
    names, run = worked(spec, given)
    rows = [{"key": spec["x"]["key"], "label": spec["x"]["label"], "unit": spec["x"].get("unit")}, *spec["lines"]]
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_NONNUMERIC)
    writer.writerow(row["label"] + (f' ({row["unit"]})' if row.get("unit") else "") for row in rows)
    writer.writerows(zip(*(run.column(row["key"], names) for row in rows)))
    return output.getvalue()


def gif_base64(spec, given=None):
    """🎞️ A ``map`` view as DRAgoWing's GIF (Base64): the manuscript's colors, 32 steps of them where they are a scale."""
    names, run = worked(spec, given)
    colors, frames = spec["view"]["colors"], run.results["frames"]
    stops = [(number(str(row["at"]), names), tuple(int(row["color"][k:k + 2], 16) for k in (1, 3, 5))) for row in colors]
    low, high = stops[0][0], stops[-1][0]
    count = len(colors) if "label" in colors[0] else 32

    def color(value):
        (a, p), (b, q) = next(pair for pair in zip(stops, stops[1:]) if value <= pair[1][0] or pair[1] is stops[-1])
        return tuple(round(x + (y - x) * (value - a) / (b - a)) for x, y in zip(p, q))
    palette = tuple(color(low + (high - low) * k / (count - 1)) for k in range(count))
    index = [bytes(min(count - 1, max(0, round((value - low) / (high - low) * (count - 1)))) for row in reversed(frame) for value in row) for frame in frames]
    side = len(frames[0])
    gif = _drawing()._dragolib("dragolib.gif").encode_gif(index, width=side, height=side, delay_cs=10, palette=palette, scale=max(1, 256 // side), diff=True)
    return base64.b64encode(gif).decode()

SCRIPT = r"""
const words = input.words, root = document.querySelector("[data-pocket]");
let room, calls = Promise.resolve();
const loaded = {};
const lib = name => loaded[name] ??= load(name).catch(error => { delete loaded[name]; throw error; });   // a module that did not come is asked for again
const cards = [...root.querySelectorAll("[data-sim]")];
const picker = document.getElementById("simulation-case");
const navigation = document.querySelector("[data-pocket-navigation]");
const groups = [...navigation.querySelectorAll("[data-experiment-group]")];
const categoryButtons = [...navigation.querySelectorAll("[data-pick-category]")];
const experimentButtons = [...navigation.querySelectorAll("[data-pick-experiment]")];
function syncNavigation() {
  // 📚 the current library select is the single selection, even if opened from the shared sidebar.
  const active = experimentButtons.find(button => button.dataset.pickExperiment === picker.value);
  if (!active) return;
  const group = active.closest("[data-experiment-group]");
  for (const button of categoryButtons) button.setAttribute("aria-pressed", String(button.dataset.pickCategory === group.dataset.experimentGroup));
  for (const candidate of groups) candidate.hidden = candidate !== group;
  for (const button of experimentButtons) button.setAttribute("aria-pressed", String(button === active));
  group.scrollTo({left: active.offsetLeft - group.offsetLeft - 16});
}
function chooseExperiment(value) {
  if (picker.value === value) return;
  picker.value = value;
  // The existing library handler switches the real app/library. No second panel state or calculation path.
  picker.dispatchEvent(new Event("change", {bubbles:true}));
}
for (const button of experimentButtons) button.addEventListener("click", () => chooseExperiment(button.dataset.pickExperiment));
for (const button of categoryButtons) button.addEventListener("click", () => {
  const group = groups.find(group => group.dataset.experimentGroup === button.dataset.pickCategory);
  if (!group || !group.hidden) return;
  chooseExperiment(group.querySelector("[data-pick-experiment]").dataset.pickExperiment);
});
// 🔗 A note's link to another note of this library opens it here; read as a file, the same link leads to the note's file.
document.querySelector("[data-simulation-library]")?.addEventListener("click", event => {
  const key = /\/blob\/main\/docs\/([a-z-]+)\.md$/.exec(event.target.closest("a")?.href)?.[1];
  if (event.ctrlKey || event.metaKey || event.shiftKey || !experimentButtons.some(button => button.dataset.pickExperiment === key)) return;
  event.preventDefault();
  chooseExperiment(key);
  document.querySelector(`[data-library-case="${key}"]`).scrollIntoView();
});
const say = (card, text) => { card.querySelector("[role=status]").textContent = text; if (text === words.unavailable) card.dataset.undrawn = ""; };
const fields = card => [...card.querySelectorAll("input[type=number][data-param]")];
const params = card => Object.fromEntries(fields(card).map(el => [el.dataset.param, el.valueAsNumber]));
// Only authored public experiment numbers enter the existing common history. A paired
// range is a control of the same number, not a second independent history value.
async function ensureHistory(card) {
  if (!card || card.inputHistory || card.closest("[hidden],[inert],[aria-hidden=true]")) return;
  try {
    const {bindInputHistory} = await lib("history");
    if (!card.isConnected || card.inputHistory || card.closest("[hidden],[inert],[aria-hidden=true]")) return;
    card.inputHistory = bindInputHistory(card, fields(card), card.querySelector("[data-pocket-history]"));
  } catch {} // calculation and native sliders never depend on the optional history loader
}
const commitHistory = card => card.inputHistory?.commit();
const put = (card, given) => {
  for (const el of card.querySelectorAll("[data-param]")) if (el.dataset.param in given) el.value = given[el.dataset.param];
  card.magsafePose?.();
};
// 🐍 the build's own function (scripts/pocket_lab.py) in MAKIMONO's room, one call at a time
const ask = (card, name, ...args) => calls = calls.catch(() => {}).then(async () => {
  const {pythonRoom} = await lib("room");
  room ??= pythonRoom({runtime: input.pyodide, sources: input.sources, module: "makimono_pyodide"});
  try {
    if (!room.ready) { say(card, words.booting); await room.boot(); }
    return JSON.parse(await room.call("invoke_json", ["pocket_lab", name, JSON.stringify({args})]));
  } catch (error) { if (!room.ready) room = undefined; throw error; }
});
// The existing plots are the completed artifacts. A tab never starts a calculation or draws a second plot.
const blockFigureNavigation=card=>{
  const nav=card.querySelector("[data-pocket-figure-nav]");
  if(nav)nav.hidden=true;
  card.pocket?.figureNavigation?.block();
};
async function acceptFigureNavigation(card,answer,turn) {
  const nav=card.querySelector("[data-pocket-figure-nav]"), state=card.pocket;
  const current=()=>{
    const given=params(card);
    return state===card.pocket&&state.turn===turn&&Object.keys(given).length===Object.keys(answer.params).length
      &&Object.entries(answer.params).every(([key,value])=>given[key]===value);
  };
  if(!nav||!current())return;
  if(!state.figureNavigation){
    const [{bindArtifactTabs},{pagerSet},{bindOperationBar}]=await Promise.all([lib("tabs"),lib("pager"),lib("ui")]);
    if(!current())return;
    const pager=nav.querySelector("[data-ui-pager]"), strip=card.querySelector(".pocket-observation .ui-shelf-row");
    let items=[],selected=null,blocked=true;
    const sync=()=>{
      tabs.render();
      pagerSet(pager,Math.max(0,items.findIndex(item=>item.id===selected)),Math.max(1,items.length));
    };
    const select=id=>{
      if(blocked||nav.hidden)return;
      const index=items.findIndex(item=>item.id===id),row=strip.children[index];
      if(index<0||!row)return;
      selected=id;sync();
      strip.scrollTo({left:strip.scrollLeft+row.getBoundingClientRect().left-strip.getBoundingClientRect().left,behavior:"instant"});
    };
    const tabs=bindArtifactTabs(nav.querySelector("[data-ui-artifact-tabs]"),{read:()=>({items,selected,blocked}),select});
    const bar=bindOperationBar(pager.closest("[data-ui-operation-bar]"));
    pager.addEventListener("ui-pager",event=>{if(event.target===pager&&items[event.detail.index])select(items[event.detail.index].id)});
    state.figureNavigation={
      block(){blocked=true;bar(false);nav.hidden=true;sync()},
      accept(figures){
        const views=[...strip.querySelectorAll("[data-figure]")];
        if(views.length!==figures.length||views.some(view=>!view.classList.contains("js-plotly-plot"))){this.block();return}
        items=figures.map((figure,index)=>({id:"figure-"+(index+1),label:figure.title}));
        if(!items.some(item=>item.id===selected))selected=items[0]?.id??null;
        blocked=false;nav.hidden=false;sync();
      }
    };
  }
  if(current())state.figureNavigation.accept(answer.figures);
}
// The existing turn owns completion. Queue only writes to the same Plotly views so a slow old
// render cannot finish over a newer accepted set; each numerical answer still uses the same room.
function draw(card, answer, turn) {
  const state=card.pocket,current=()=>state===card.pocket&&turn===state.turn;
  const drawn=(state.drawing??Promise.resolve()).catch(()=>{}).then(async()=>{
    if(!current())return false;
    const calculation = card.querySelector("[data-calculation]");
    const parsed = new DOMParser().parseFromString(answer.html, "text/html");
    calculation.replaceChildren(...parsed.body.childNodes);   // our own page's Python, every word in it escaped there
    delete card.dataset.undrawn;   // 📐 a figure is drawn into its full height
    const plotly = await lib("plotly"), views = [...card.querySelectorAll("[data-figure]")];
    for (const [index, view] of views.entries()) {
      if(!current())return false;
      const {figure} = answer.figures[index];
      // 📐 the topic's name keeps the reader's zoom from one answer to the next (uirevision)
      await plotly.renderFigure(view, {data: figure.data, layout: {uirevision: card.dataset.sim, ...figure.layout}}, {inheritTheme:true, config:{responsive:true, displaylogo:false}});
      // 🆔 Plotly tags a 3D plot's container id="scene" (it keeps its own reference); on a screen of views that id repeats, so drop it even for a superseded draw.
      for (const tagged of view.querySelectorAll(".gl-container > [id]")) tagged.removeAttribute("id");
      if(!current())return false;
      if (figure.frames) await plotly.default.addFrames(view, figure.frames);   // same names each time: the new frames take the old ones' place
    }
    if(!current())return false;
    try{await acceptFigureNavigation(card,answer,turn)}catch{blockFigureNavigation(card)} // the plotted answer remains usable
    return current();
  });
  state.drawing=drawn;return drawn;
}
const earlier = card => (document.documentElement.dataset.uiOff || "").split(" ").includes("simulation-before") ? null : card.pocket.before;   // 🔘 on unless switched off
async function open(card) {   // 📖 the build's answer for the manuscript's own conditions: the first figures need no Python
  if (card.pocket) return card.pocket.first;
  card.pocket = {turn: 0};
  return card.pocket.first = (async () => {
    try {
      const {spec, answer} = await (await fetch(card.dataset.answer)).json();
      Object.assign(card.pocket, {spec, shown: answer.params});
      if (!card.pocket.turn) await draw(card, answer, 0);
    } catch (error) {   // no figures here: the calculation still answers
      if (!card.pocket.spec) card.pocket = undefined;
      say(card, words.unavailable);
    }
  })();
}
async function run(card, given = params(card)) {
  blockFigureNavigation(card);
  await open(card);
  const state = card.pocket;
  if (!state || Object.values(given).some(value => !Number.isFinite(value))) return;
  blockFigureNavigation(card);
  const turn = ++state.turn;
  say(card, words.running);
  try {
    if (JSON.stringify(given) !== JSON.stringify(state.shown)) state.before = state.shown;
    const answer = await ask(card, "evaluate", state.spec, given, earlier(card));
    if (turn !== state.turn) return;   // a later condition is on its way
    if (!card.contains(document.activeElement)) put(card, answer.params);
    if(await draw(card,answer,turn)&&turn===state.turn){
      state.shown = answer.params;
      say(card, words.done);
    }
  } catch (error) { if (turn === state.turn) say(card, words.unavailable); }
}
async function save(card, name, type, extension) {
  await open(card);
  try {
    const held = await ask(card, name, card.pocket.spec, params(card));
    const bytes = extension === "gif" ? Uint8Array.from(atob(held), one => one.charCodeAt(0)) : "\ufeff" + held;   // Excel reads the mark as UTF-8
    (await lib("records")).downloadText(`${card.dataset.sim}.${extension}`, bytes, type);
    say(card, words.done);
  } catch (error) { say(card, words.unavailable); }
}
// The SVG is a controlled projection of the native r / θ inputs; only the existing
// run() on release calculates the TOON model. No second magnetic model or clock.
async function bindMagsafe(card, commit) {
  const surface = card.querySelector("[data-magsafe-pose]");
  if (!surface) return;
  const moving = surface.querySelector("[data-magsafe-movable]");
  const r = fields(card).find(el => el.dataset.param === "r");
  const theta = fields(card).find(el => el.dataset.param === "θ");
  const radius = Number(moving.querySelector("circle").getAttribute("r"));
  const {bindHand} = await lib("hand");
  const active = () => card.isConnected && !card.closest("[hidden]") && picker.value === card.dataset.sim
    && /^#simulation(?:$|[-?])/.test(location.hash);
  const pose = (offset, angle) => moving.setAttribute("transform", `translate(${offset} 0) rotate(${-angle})`);
  const valid = () => Number.isFinite(r.valueAsNumber) && Number.isFinite(theta.valueAsNumber);
  const show = () => { if (valid()) pose(r.valueAsNumber, theta.valueAsNumber); };
  const coordinate = point => new DOMPoint(point.x + surface.getBoundingClientRect().left,
    point.y + surface.getBoundingClientRect().top).matrixTransform(surface.getScreenCTM().inverse());
  const snap = (el, value) => Math.max(Number(el.min), Math.min(Number(el.max),
    Number(el.min) + Math.round((value - Number(el.min)) / Number(el.step)) * Number(el.step)));
  let held;
  const clear = () => { held = undefined; show(); };
  const hit = point => {
    const at = coordinate(point);
    return Math.hypot(at.x-r.valueAsNumber, at.y) <= radius;
  };
  const hand = bindHand(surface, {
    grab(point) {
      if (!active() || !valid() || !hit(point)) return false;
      const at = coordinate(point);
      held = {x: at.x, r: r.valueAsNumber, theta: theta.valueAsNumber,
        nextR: r.valueAsNumber, nextTheta: theta.valueAsNumber};
      return true;
    },
    move(point) {
      if (!held || !active()) return;
      held.nextR = snap(r, held.r + coordinate(point).x - held.x);
      pose(held.nextR, held.nextTheta);
    },
    spread({turn}) {
      if (!held || !active()) return;
      held.nextTheta = snap(theta, held.theta - turn);
      pose(held.nextR, held.nextTheta);
    },
    drop() {
      const before = held;
      clear();
      if (!before || !active() || r.valueAsNumber !== before.r || theta.valueAsNumber !== before.theta) return;
      if (before.nextR !== before.r || before.nextTheta !== before.theta)
        commit({r: before.nextR, θ: before.nextTheta});
    },
    cancel: clear
  });
  card.magsafePose = () => { if (held) hand.hand.cancel(); show(); };
  const ending = new Set(); // normal pointerup releases capture after the event
  surface.addEventListener("pointerdown", event => ending.delete(event.pointerId), true);
  surface.addEventListener("pointerup", event => { if (surface.hasPointerCapture(event.pointerId)) ending.add(event.pointerId); }, true);
  surface.addEventListener("lostpointercapture", event => {
    if (!ending.delete(event.pointerId)) hand.hand.cancel();
  });
  const lifetime = new AbortController();
  const release = () => { hand.dispose(); lifetime.abort(); };
  picker.addEventListener("change", () => hand.hand.cancel(), {signal:lifetime.signal});
  window.addEventListener("hashchange", () => {
    if (!card.isConnected || !/^#simulation(?:$|[-?])/.test(location.hash)) release();
    else hand.hand.cancel();
  }, {signal:lifetime.signal});
  window.addEventListener("pagehide", release, {signal:lifetime.signal});
  show();
}
for (const card of cards) {
  let waiting;
  bindMagsafe(card, given => {
    clearTimeout(waiting);
    put(card, given);
    commitHistory(card);
    run(card);
  }).catch(() => {}); // the native numbers still operate if the optional hand module is unavailable
  card.addEventListener("input", event => {
    const name = event.target.dataset?.param;
    if (!name) return;
    for (const el of card.querySelectorAll("[data-param]")) if (el !== event.target && el.dataset.param === name) el.value = event.target.value;
    card.magsafePose?.();
    blockFigureNavigation(card); // stale completed tabs disappear even during the existing debounce
    clearTimeout(waiting);
    waiting = setTimeout(() => run(card), 250);
  });
  card.addEventListener("change", event => {
    if (event.target.matches("input[type=range][data-param]")) commitHistory(card);
  });
  card.querySelector("[data-reset]").addEventListener("click", () => {
    for (const el of card.querySelectorAll("[data-param]")) el.value = el.defaultValue;
    card.magsafePose?.();
    commitHistory(card);
    clearTimeout(waiting);
    run(card);
  });
  card.querySelector("[data-csv]").addEventListener("click", () => save(card, "csv_text", "text/csv", "csv"));
  card.querySelector("[data-gif]")?.addEventListener("click", () => save(card, "gif_base64", "image/gif", "gif"));
  card.querySelector("[data-play]")?.addEventListener("click", async event => {
    const Tone = await lib("tone"), held = params(card);
    await Tone.start();
    for (const name of event.target.closest("[data-play]").dataset.play.split(" ")) new Tone.Synth({volume: -12}).toDestination().triggerAttackRelease(held[name], 2);
  });
}
// 📝 A question's 開く goes to its topic with the question's own numbers in it.
for (const button of root.closest("main").querySelectorAll("[data-quiz-open-case]")) button.addEventListener("click", async () => {
  const card = cards.find(card => card.dataset.sim === button.dataset.quizOpenCase), given = JSON.parse(button.dataset.quizOpenParams);
  chooseExperiment(button.dataset.quizOpenCase);
  if (card && Object.keys(given).length) {
    await new Promise(resolve => setTimeout(resolve));
    await ensureHistory(card);
    if (!card.isConnected || picker.value !== card.dataset.sim) return;
    put(card, given); commitHistory(card); run(card);
  }
  document.querySelector(`[data-library-of][data-library-case="${button.dataset.quizOpenCase}"]`).scrollIntoView();
});
const current = () => cards.filter(card => card.dataset.sim === picker.value);
// the switch shows the topic after this listener: a figure is drawn into a place that already has its width
const drawVisible = () => setTimeout(() => current().forEach(card => { ensureHistory(card); open(card); }));
picker.addEventListener("change", () => { syncNavigation(); drawVisible(); });
document.addEventListener("ui-chrome-view", () => current().forEach(ensureHistory));
document.addEventListener("ui-chrome-action", event => { if (event.detail?.key === "simulation-before") current().filter(card => card.pocket?.before).forEach(card => run(card)); });
syncNavigation();
if (cards.length) drawVisible(); else picker.dispatchEvent(new Event("change", {bubbles:true}));
"""


def _rich():
    from scripts.cli_support import rich_markdown   # 📝 the site's rich Markdown, one per process (#622)
    return rich_markdown


def topics(text=None):
    """🪄 The manuscript's topics, in order: each ``## `` section holding an ``estimate:`` fence as ``{id, title, prose, spec}``."""
    from pswlib.shared import _element_id
    rich, found = _rich(), []
    text = rich.read(SOURCE) if text is None else text
    for section in rich.estimate_sections(text):
        title, _, body = section.partition("\n")
        spec = dict(rich.toon_values(section, "estimate")[0])
        found.append({"id": _element_id(spec["id"]), "title": title[3:].strip(), "spec": spec,
                      "prose": rich._sub_outside_examples(rich.TOON_FENCE, lambda fence: "" if fence[1].startswith("estimate:") else fence[0], body).strip()})
    if len({topic["id"] for topic in found}) != len(found):
        raise ValueError("🪄 each topic has its own id")
    return found


def definitions(text=None):
    """🕸️ Each topic as the record its graph is read from: the fence's own ``params`` and ``values``, what the model's run gives them
    (``readings``), which of them a formula reads (taken from the same tree ``number`` walks), and the library row's field. What the
    columns are is said once, in the manuscript's ``graph:`` beside ``library:``; no topic writes anything for it."""
    rich = _rich()
    text = rich.read(SOURCE) if text is None else text
    data, found, shown = rich.app_data(text, TOOL), {}, rich._equation_unitcalc().shown_unit   # 📏 one spelling of a unit, as in a calculation
    measured = lambda row: {**row, "unit": shown(row.get("unit") or "")}
    rows = {row["case"]: row for row in data["library"]}
    for topic in topics(text):
        spec, row = topic["spec"], rows[topic["id"]]
        own = {one["name"] for one in (*spec["params"], *spec["values"])}
        labels = {line["key"]: line for line in spec["lines"] if line["key"].isidentifier() and line["key"] not in own} if "model" in spec else {}
        values = []
        for value in spec["values"]:
            nodes = list(ast.walk(_tree(value["formula"])))
            called = {id(node.func) for node in nodes if isinstance(node, ast.Call)}
            names = dict.fromkeys(node.id for node in sorted((node for node in nodes if isinstance(node, ast.Name)), key=lambda node: node.col_offset)
                                  if id(node) not in called and node.id != "pi")   # as written, left to right
            values.append({**measured(value), "uses": [name for name in names if name in own], "reads": [name for name in names if name not in own]})
        read = dict.fromkeys([*labels, *(name for value in values for name in value["reads"])])
        found[topic["id"]] = {"tool": TOOL, "title": topic["title"], "note": row["note"], "category": data["categories"][row["category"]], "model": spec.get("model"),
                              "params": [measured(row) for row in spec["params"]], "values": values, "graph": data["graph"],
                              "readings": [{"name": name, "label": labels[name]["label"], "unit": shown(labels[name].get("unit") or "")} if name in labels
                                           else {"name": name, "label": spec.get("counted", {}).get(name)} for name in read]}
    return found


def lab(text=None):
    """🪄 The manuscript's title, the app's words and its topics."""
    rich = _rich()
    text = rich.read(SOURCE) if text is None else text
    title, words, _ = rich.app_words(text, TOOL)
    return title, words, topics(text)


def example_topics():
    """🗃️ Every row of the library as an example to open (例の工房): its case, its title and what it draws, by field."""
    rich = _rich()
    text = rich.read(SOURCE)
    data, names, specs = rich.app_data(text, TOOL), dict(case_options(text)), {topic["id"]: topic["spec"] for topic in topics(text)}
    kinds, groups = {"map": "🗺️", "cloud": "✨", "paths": "🪐"}, []
    for key, label in data["categories"].items():
        rows = []
        for row in (row for row in data["library"] if row["category"] == key):
            spec = specs.get(row["case"])
            drawn = "" if spec is None else "".join(("⏱️" if "model" in spec else "📍", kinds.get(spec.get("view", {}).get("kind"), ""),
                                                     *(icon for part, icon in (("phase", "🔁"), ("check", "🔎"), ("play", "🔊")) if part in spec))) + " "
            rows.append({"write": row["case"], "shows": names[row["case"]], "note": drawn + row["note"]})
        groups += [{"title": label + (f" {at // 6 + 1}" if len(rows) > 6 else ""), "rows": rows[at:at + 6]} for at in range(0, len(rows), 6)]
    return groups


@functools.cache
def example_models():
    """🗃️ Every simulator a topic's ``model`` can name as it stands: those that run on their own defaults (``sample_count`` apart, how
    many points to keep) and give ``samples``, each with the columns ``x`` and ``lines`` read (the first dozen) and the conditions
    ``args`` takes. Asked of the installed simulators, so none is listed by hand."""
    import contextlib
    import inspect
    import io
    from importlib.resources import files

    rows = []
    for module in sorted(one.name.removesuffix(".py") for one in files("fluidlib").iterdir()
                         if one.name.endswith(".py") and "\ndef simulate_" in one.read_text(encoding="utf-8")):
        try:
            held = importlib.import_module(f"fluidlib.{module}")
        except (ImportError, OSError):   # it needs a part of its own repository the package does not carry
            continue
        for name, simulate in vars(held).items():
            if not name.startswith("simulate_") or getattr(simulate, "__module__", "") != held.__name__:
                continue
            takes = list(inspect.signature(simulate).parameters)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    samples = simulate(**({"sample_count": 5} if "sample_count" in takes else {}))["samples"]
                columns = [key for key, value in samples[0].items() if type(value) in (int, float)]
            except (TypeError, KeyError, IndexError, AttributeError, OSError, ValueError):   # no defaults, or nothing kept over time
                continue
            if len(columns) > 1:
                rows.append({"write": f"model: {module}.{name}", "shows": "列 " + "・".join(columns[:12]) + ("・…" if len(columns) > 12 else ""), "note": "⚙️ " + "・".join(takes)})
    return [{"title": f"🌊 {rows[at]['write'][7]}〜 {at // 6 + 1}", "rows": rows[at:at + 6]} for at in range(0, len(rows), 6)]


def python_sources():
    """🐍 The room's files: this file, DRAgoWing, and the FFSS modules the topics' models import."""
    from scripts.cli_support import makimono_room_source
    models = _rich().ffss_files(*(topic["spec"]["model"].partition(".")[0] + ".py" for topic in topics() if "model" in topic["spec"]))
    drawing = {name: path for name, path in _rich().room_paths().items() if name.startswith(("dragowing.py", "dragolib/", "vendor/cli_args/", "vendor/sakanalytics/"))}
    return {"pocket_lab.py": Path(__file__).read_text(encoding="utf-8"), "cli_args.py": drawing["vendor/cli_args/cli_args.py"].read_text(encoding="utf-8"),
            **makimono_room_source(),
            **{name: Path(path).read_text(encoding="utf-8") for name, path in drawing.items()},
            **{f"ssislib/{name}": (ROOT / "vendor/ssislib" / name).read_text(encoding="utf-8")
               for name in ("__init__.py", "math_primitives.py", "vacuum_validation.py",
                            "spherical_dome_membrane_reference.py", "central_force_effective_potential_reference.py")},
            **{name: path.read_text(encoding="utf-8") for name, path in models.items()}}


def category_rows(data, options):
    """The ``categories`` (id: label), each with its ``library`` rows' cases under their canonical option labels.

    Cases are declared by the app's sims or the existing library, never here: a stale, missing or repeated case, or a field
    no case names, fails at build time instead of hiding an experiment."""
    labels, names, rows = dict(options), data.get("categories"), data.get("library")
    if not isinstance(names, dict) or not isinstance(rows, list) or len(labels) != len(options):
        raise ValueError("🪄 categories (id: label) and library rows must cover the existing unique experiment IDs")
    cases = [row["case"] for row in rows]
    if len(set(cases)) != len(cases) or set(cases) != set(labels):
        raise ValueError(f"🪄 unknown, missing or duplicate experiments in library: {sorted(set(cases) ^ set(labels))}")
    if {row["category"] for row in rows} != set(names) or not all(isinstance(text, str) and text for text in names.values()):
        raise ValueError(f"🪄 unknown or empty category: {sorted(names)}")
    return tuple((key, label, tuple((row["case"], labels[row["case"]]) for row in rows if row["category"] == key))
                 for key, label in names.items())


def quiz_payload():
    """FFSS validates and generates this fixed TOON; the host only reads its UI projection."""
    document = _rich()._toon().parse_toon((ROOT / "vendor/quiz-ui.toon").read_text(encoding="utf-8"))
    if set(document) != {"ffss_quiz_ui"}:
        raise ValueError("expected a generated FFSS quiz UI document")
    payload = document["ffss_quiz_ui"]
    if payload.get("schema") != "ffss-quiz/1" or payload.get("category") != "study":
        raise ValueError("unexpected FFSS quiz schema or category")
    return payload


def quiz_source_href():
    """Link to the exact provider revision already in the consumer lock."""
    files = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
    row, = (r for r in files if r["destination"] == "vendor/quiz-ui.toon" and
            r["repository"] == "myon-bioinformatics/FluidFullSpeedSimulation")
    return f'https://github.com/{row["repository"]}/blob/{row["commit"]}/{row["source"]}'


def quiz_spec(payload):
    """Adapt only the field names and choice IDs; the existing PSWB UI owns grading."""
    questions = []
    for item in payload["items"]:
        fmt = item["format"]
        question = {"kind": {"numeric": "number"}.get(fmt, fmt),
                    "question": item["prompt"], "explain": item["explanation"],
                    "answer": item["answer"], "hints": item.get("hints", [])}
        if fmt in ("choice", "multi"):
            ids = [row["id"] for row in item["choices"]]
            question["choices"] = [row["text"] for row in item["choices"]]
            answer = item["answer"]
            question["answer"] = ids.index(answer) if fmt == "choice" else [ids.index(a) for a in answer]
        elif fmt == "numeric":
            question["answer"] = item["answer"]["value"]
            question.update({name: item["answer"][name] for name in ("tolerance", "unit") if name in item["answer"]})
        elif fmt != "text":
            raise ValueError("unknown FFSS quiz answer format")
        if "model" in item:
            question["model"] = item["model"]
        questions.append(question)
    return {"id": payload["id"], "title": payload["title"], "questions": questions}


def quiz_parts(payload, cases):
    """Reuse the PSWB renderer and enrich its explanation slots with source conditions."""
    from pswlib import components as _psw_components
    parts = _psw_components.component_parts("quiz", quiz_spec(payload))
    marker = '<div data-quiz-explain-slot>'
    fragments = parts["html"].split(marker)
    if len(fragments) != len(payload["items"]) + 1:
        raise ValueError("PSWB quiz explanation slots differ from the FFSS questions")
    extras = []
    for item in payload["items"]:
        case, given = item.get("open", {}).get("case", item.get("case")), item.get("open", {}).get("params", item.get("conditions", {}))
        given = {cases[case]["asked"][name]: value for name, value in given.items()} if given and case in cases else {}
        extra = '<p>モデル: <code>' + html.escape(item["model"]) + '</code></p>' if item.get("model") else ""
        if case in cases:   # 🪄 its topic, with the question's own numbers in it
            extra += (f'<button type="button" class="ui-button" data-quiz-open-case="{html.escape(case, quote=True)}" '
                      f'data-quiz-open-params="{html.escape(json.dumps(given, ensure_ascii=False), quote=True)}">🪄 この条件で図と計算を開く</button>')
        extras.append(extra)
    parts["html"] = fragments[0] + "".join(marker + extra + fragment for extra, fragment in zip(extras, fragments[1:]))
    return parts


def case_options(text):
    """The manuscript's topics, its written sections and notes, the Ising chain's record (scripts/math_replay.py), then the quiz: the single authority for the picker's choices."""
    _, words, found = lab(text)
    return [*((topic["id"], topic["title"]) for topic in found),
            *((key, label) for key, label, _ in _rich().simulation_cases(text=text)), ("ising-chain", words["ising_open"]),
            (quiz_payload()["id"], words["quiz"])]


def project_graded_categories(written, graded):
    """Only stage_gradation calls this on a derived manuscript. Validate the original before projecting its library."""
    rich = _rich()
    data = rich.app_data(written, TOOL)
    category_rows(data, case_options(written))
    options = case_options(graded)
    keep, current = dict(options), rich.app_data(graded, TOOL)
    rows = [row for row in data["library"] if row["case"] in keep]
    if rows == current["library"]:
        category_rows(current, options)
        return graded
    fields = {row["category"] for row in rows}
    current.update(library=rows, categories={key: label for key, label in data["categories"].items() if key in fields})
    category_rows(current, options)
    fence, = rich._app_fences(graded, TOOL)
    body = "```toon\napp: simulation\n" + rich._toon().dump_toon(current).rstrip() + "\n```\n"
    return graded.replace(fence[0], body, 1)


def _navigator(categories, words, selected):
    """Real buttons generated from the category mock's layout, bound only to known library IDs."""
    def button(label, attribute, key, pressed):
        # PSWB renders/escapes the native button; the consumer adds its fixed declarative action and state.
        from pswlib import forms as psw_forms
        from pswlib import theme as psw_theme
        return psw_forms.button(label).replace('<button class="ui-button" type="button"',
                                         f'<button class="ui-button" type="button" {attribute}="{html.escape(key, quote=True)}"'
                                         f' aria-pressed="{str(pressed).lower()}"{psw_theme.design_label_attrs(label)}', 1)
    chosen = next(key for key, _, cases in categories if any(value == selected for value, _ in cases))
    selectors = "".join(button(label, "data-pick-category", key, key == chosen) for key, label, _ in categories)
    groups = "".join(
        f'<div class="pocket-experiments" data-experiment-group="{html.escape(key)}"{ "" if key == chosen else " hidden"}>'
        + "".join(button(label, "data-pick-experiment", value, value == selected) for value, label in cases) + "</div>"
        for key, _, cases in categories)
    return (f'<nav class="ui-card pocket-navigation" data-pocket-navigation aria-label="{html.escape(words["categories"], quote=True)}">'
            f'<h2>{html.escape(words["categories"])}</h2><div class="pocket-nav-row">{selectors}</div>'
            f'<h3>{html.escape(words["experiments"])}</h3>{groups}</nav>')


def _card(topic, words, answer, note, shown=True):
    from pswlib import theme as psw_theme, controls as psw_controls
    esc = lambda value: html.escape(str(value), quote=True)
    spec, said = topic["spec"], lambda name: f'<h3{psw_theme.design_label_attrs(words[name])}>{esc(words[name])}</h3>'
    button = lambda name, attribute: f'<button type="button" class="ui-button" {attribute}{psw_theme.design_label_attrs(words[name])}>{esc(words[name])}</button>'
    inputs = "".join(
        f'<label><span><span{psw_theme.design_label_attrs(row["label"])}>{esc(row["label"])}</span>{_unit(row.get("unit"))}</span>'
        + "".join(f'<input {"class=" + chr(34) + "ui-input" + chr(34) + " " if kind == "number" else ""}type="{kind}" data-param="{esc(row["name"])}" value="{esc(row["value"])}" {"data-ui-history-input required " if kind == "number" else ""}'
                  f'min="{esc(row["min"])}" max="{esc(row["max"])}" step="{esc(row["step"])}" aria-label="{esc(row["label"])}{"" if kind == "number" else " ↔️"}">'
                  for kind in ("number", "range")) + "</label>" for row in spec["params"])
    history = ('<div class="ui-studio-row pocket-history" data-pocket-history>' + "".join(
        f'<button type="button" class="ui-button" data-chrome-history="{act}" disabled>{label}</button>'
        for act, label in (("undo", "1つ戻す"), ("undo-2", "2つ戻す"), ("redo", "1つ進む"),
                           ("redo-2", "2つ進む"), ("hold", "一時保持"), ("restore", "呼び戻す"))) + '</div>')
    figures = _rich().figure_strip([
        (f'<p class="pocket-figure-title">📈 {esc(one["title"])}</p><div class="pocket-view" data-figure role="img" aria-label="{esc(topic["title"])}: {esc(one["title"])}"></div>', "pocket-figure")
        for one in answer["figures"]])
    figure_nav = (
        '<nav data-pocket-figure-nav aria-label="完成した観察図" hidden>'
        + psw_controls.artifact_tabs_html(label="完成した観察図", rail_id=f'simulation-{topic["id"]}-figure-tabs', wrap_layout=True)
        + psw_controls.operation_bar_html(psw_controls.pager_html(1, id=f'simulation-{topic["id"]}-figure-pager', label="図の移動",
              words={"prev":"前の図","next":"次の図","page":"図"}), label="図の移動", pin_label="図の移動を浮かせる")
        + '</nav>'
    ) if len(answer["figures"])>1 else ""
    pose = ""
    if topic["id"] == "magsafe":
        from pswlib.magsafe_ui import magsafe_pose_html
        controls = {row["name"]: row for row in spec["params"]}
        pose = magsafe_pose_html(label=topic["title"], offset_mm=answer["params"]["r"],
                                 angle_deg=answer["params"]["θ"],
                                 offset_limit_mm=max(abs(controls["r"]["min"]), abs(controls["r"]["max"])))
    saved = lambda name: button(name, f'data-{name} data-chrome-io="{esc(words[name])}"')   # 💾 the header's save menu lists the topic's own
    extra = ((saved("gif") if spec.get("view", {}).get("kind") == "map" else "")
             + (button("play", f'data-play="{esc(" ".join(spec["play"]))}"') if "play" in spec else ""))
    return (f'<section id="{TOOL}-{esc(topic["id"])}" class="ui-card" data-sim="{esc(topic["id"])}" data-answer="./{TOOL}/{esc(topic["id"])}.json" '
            f'data-library-of="simulation-case" data-library-case="{esc(topic["id"])}"{"" if shown else " hidden"}>'
            f'<h2{psw_theme.design_label_attrs(topic["title"])}>{esc(topic["title"])}</h2><p class="pocket-note">{esc(note)}</p>'
            f'<div class="pocket-workspace" data-ui-design-workspace><div class="pocket-conditions" data-ui-design-region="conditions" data-ui-design-movable>'
            f'<div class="pocket-prose">{_rich().render_fragment(topic["prose"], build_time={})}</div>{said("conditions")}<div class="ui-studio-row pocket-params">{inputs}</div>'
            f'{history}<div class="ui-studio-row">{button("reset", "data-reset")}{saved("csv")}{extra}'
            f'<p class="ui-studio-status" role="status" aria-live="polite"></p></div></div>'
            f'<div class="pocket-observation ui-studio-output" data-ui-studio-output data-ui-design-region="observation">{said("observation")}{pose}{figure_nav}{figures}'
            f'{said("calculation")}<div data-calculation>{answer["html"]}</div></div></div></section>')


def pocket_panel(ui):
    """🪄 The panel (a card per topic, one shown at a time by the 📚 pull-down) and what it fetches: each topic's fence with the
    build's answer for the manuscript's own conditions, and the Python room that answers the reader's."""
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import theme as psw_theme
    from pswlib import chrome as psw_chrome, page as psw_page
    from scripts.cli_support import load_module
    from scripts.math_replay import physical_replay
    import markdown as md
    rich, entry = _rich(), load_module("browser_entry", "vendor/browser_entry.py")
    text = rich.read(SOURCE)
    title, words, found = lab(text)
    options, data = case_options(text), rich.app_data(text, TOOL)
    groups, library = category_rows(data, options), data["library"]
    notes = {row["case"]: row["note"] for row in library}
    answers = {topic["id"]: evaluate(topic["spec"]) for topic in found}
    design = rich.app_design(ui, text, TOOL, rich.app_layout(text, TOOL, "workspace")["workspace"], movable=("conditions",),
                             variables=("--ui-pocket-space", "--ui-pocket-card"))
    chooser = design["chooser"].replace('data-ui-draft="', 'data-ui-draft="portfolio-', 1)   # 💾 the name visitors' saved choice is under
    selected = str(library[0]["case"])   # 🔰 the app fence's first library row is the topic the page opens on
    picker = rich.library_picker(ui, options, id="simulation-case", library=library)
    payload = quiz_payload()
    part = quiz_parts(payload, {topic["id"]: topic["spec"] for topic in found})
    quiz = (f'<section class="ui-card pocket-quiz" data-library-of="simulation-case" '
            f'data-library-case="{html.escape(payload["id"], quote=True)}" hidden>'
            f'<h2{psw_theme.design_label_attrs(words["quiz"])}>{html.escape(words["quiz"])}</h2>'
            f'<p>{html.escape(words["quiz_lead"])}</p>'
            f'<p>{html.escape(payload.get("note", ""))}</p>'
            f'<p><a href="{html.escape(quiz_source_href(), quote=True)}">問題の元の資料</a></p>'
            f'{part["html"]}</section>')
    body = (f'<main class="ui-page" id="simulation-design-panel"{design["root"]}><h1>{html.escape(title, quote=False)}</h1>'
            f'<p class="pocket-lead ui-studio-lead">{html.escape(words["lead"], quote=False)}</p>{picker}<div class="ui-studio-row">{chooser}</div>'
            f'{_navigator(groups, words, selected)}<div class="ui-grid pocket-lab" data-pocket>'
            + "".join(_card(topic, words, answers[topic["id"]], notes[topic["id"]], shown=topic["id"] == selected) for topic in found)
            + f'</div>{quiz}' + physical_replay(words, notes["ising-chain"])
            + f'<noscript><p>{html.escape(words["noscript"])}</p></noscript></main>')
    rooms = rich.room_bundles(python_sources(), ROOM)
    script = entry.entry_module(MODULES, SCRIPT, data={
        "words": words, "sources": ["./" + path.removeprefix("tools/") for path in rooms],
        "pyodide": rich._module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"]})
    chrome = psw_chrome.chrome_rows_script({"settings": [*design["settings"], {"label": words["before"], "key": "simulation-before", "on": True}]})   # 🔘
    fragment = "".join(rich.render_fragment(topic["prose"], build_time={}) for topic in found)
    page = psw_page.render_document(title=title, trusted_html=body + chrome + _psw_shared.module_script(script),
                              css=psw_sources.bundled_css() + rich.notation_css(fragment + body, md) + CSS + design["css"] + rich.LIBRARY_PICKER_CSS)
    page = psw_page.add_part(page, {"css": part["css"], "js": part["js"] + rich.document_design_js(design, "simulation-design-panel")})   # ⚙️ the shared preference binder
    return {"tools/#simulation": psw_page.add_part(page, {"js": rich.LIBRARY_PICKER_JS}), **rich.room_files(rooms),
            **{f"tools/{TOOL}/{topic['id']}.json": json.dumps({"spec": topic["spec"], "answer": answers[topic["id"]]}, ensure_ascii=False,
                                                              allow_nan=False, separators=(",", ":")) for topic in found}}
