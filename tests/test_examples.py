"""🗃️ 例の工房 (docs/site.md#examples): every example goes through the code of the tool it is for, what it says it gives is what comes
out, and what a tool takes (its kinds, keys, functions, choices, read from its own code) has an example. A new one without an example
fails here."""

from __future__ import annotations

import argparse
import ast
import functools
import html
import importlib
import inspect
import json
import math
import re
import shutil
import subprocess
import sys
from functools import cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pysaiyanweboo as ui
from pswlib import coordinate_route, coordinates, interactive_preview, page as psw_page, pixel_grid, theme
from pswlib.parts import save_state
from pswlib.sources import js_source
from scripts import (chat, map_tool, model_studio, motion_lab, pixel_toy, pocket_lab as lab, project_pages, publish_composition, rotation_lab,
                     search_tool, song_toon, sort_wave_lab, stick_studio, world, world_shell)
from scripts.cli_support import load_module, rich_markdown
from scripts.hair_mesh import hair_mesh

unitcalc = rich_markdown._equation_unitcalc()


@cache
def example_section(tool: str, *, gathered: bool = False) -> str:
    """A tool's section as it is written; ``gathered``, with the examples its ``gather`` fences bring in."""
    text = rich_markdown.help_parts(ui, rich_markdown.read("docs/site.md#examples"), "examples")[0]
    section = rich_markdown.example_sections(text)[tool][1]
    return rich_markdown.gathered_markdown(section, rich_markdown.catalog_notes()) if gathered else section


def example_entries(tool: str, within: str = "", *, gathered: bool = True) -> list[dict]:
    """Every example of a tool, in order: a one-line row has ``write``, ``shows`` and ``note``, a longer one its fence's ``language`` and
    the prose above it (``said``); both have the ``title`` of their card or row of cards (``within`` keeps those that hold it) and
    where the page says they go (``into``, ``run``, ``file``)."""
    text, found, at, title, end, above = example_section(tool, gathered=gathered), [], {}, "", 0, 0
    for fence in rich_markdown.FENCE.finditer(text):
        for row in re.findall(r"^:::+(?:samples|cards) ([^\n]+)$", text[end:fence.start()], re.M):
            title = row
        end, (_, language, body) = fence.end(), fence.groups()
        if language.strip() == "toon" and body.startswith("examples:"):
            value = rich_markdown.example_set(rich_markdown._toon().parse_toon(body)["examples"])
            assert value["tool"] == tool
            at = {key: value[key] for key in ("into", "run", "file")}
            found += [{**row, **at, "into": group["into"], "run": group["run"], "title": group["title"], "language": "", "said": ""}
                      for group in value["groups"] for row in group["rows"]]
        elif not body.startswith("gather:"):
            found.append({"write": body.rstrip("\n"), "shows": "", "note": "", "language": language.strip(), "title": title,
                          "said": text[above:fence.start()], **at})
            above = end
    return [entry for entry in found if within in entry["title"]]


def test_every_tool_has_a_section_in_the_shelf_s_order_and_its_examples_go_where_its_view_takes_them() -> None:
    """A tool without a section or an example, a section no tool shows, or an address (``into``, ``run``) its view lacks fails here."""
    from scripts import project_pages

    text = rich_markdown.help_parts(ui, rich_markdown.read("docs/site.md#examples"), "examples")[0]
    tools = [row["id"] for row in rich_markdown._site_written()[1] if row["id"] != rich_markdown.EXAMPLES]
    assert list(rich_markdown.example_sections(text)) == tools
    assert len(re.findall(r"^## ", rich_markdown._outside_examples(text), re.M)) == len(tools)
    for tool in tools:
        assert example_entries(tool), tool


def test_a_folded_row_of_examples_has_as_many_as_its_name_says() -> None:
    """🔢 「…（37）」 is the number of examples in the fold (an example ``gather`` counts the examples it supplies; other gathers count as one), or of its cards (📄: the fields they are for)."""
    counted = 0
    for tool in rich_markdown.example_sections(rich_markdown.read("docs/site.md#examples")):
        section = example_section(tool)
        for colons, name, said, body in re.findall(r"^(:{3,})details ([^\n]*)（(\d+)組?）\n(.*?)^\1$", section, re.M | re.S):
            fences = []
            for _, _, fence in rich_markdown.FENCE.findall(body):
                if fence.startswith("gather:"):
                    value = toon(fence)["gather"]
                    if isinstance(value, dict) and set(value) == {"examples"}:
                        # Count the actual generated rows/cards, not the reference that gathers them.
                        expanded = rich_markdown.example_gathered(value["examples"])
                        fences.extend(item for _, _, item in rich_markdown.FENCE.findall(expanded))
                        continue
                fences.append(fence)
            sizes = [[len(group["rows"]) for group in rich_markdown.example_set(toon(fence)["examples"])["groups"]] if fence.startswith("examples:")
                     else [1] for fence in fences]
            assert int(said) in (sum(map(sum, sizes)), sum(map(len, sizes))), f"{tool}: {name}"
            counted += 1
    assert counted > 60


def test_what_the_procedure_guide_reads_of_its_examples_is_what_they_say() -> None:
    """🧭 The events each sentence ticks, in the page's order, and one answer it takes from the words."""
    sys.path.insert(0, str(ROOT / "vendor"))
    from scripts import procedure_guide

    guide = procedure_guide.Guide(procedure_guide.tables(ROOT))
    rows = [row for row in example_entries("pdf-studio") if row["into"] == "#procedure-guide-text"]
    for row in rows:
        facts = procedure_guide.step(guide, procedure_guide.start(), {"kind": "consult", "text": row["write"]})["facts"]
        assert row["shows"] == "／".join(event["label"] for name, event in guide.events.items() if name in facts), row["write"]
        answers = [procedure_guide.said_value(guide, name, value) for name, value in facts.items() if name not in guide.events]
        quoted = re.findall("「(.+?)」", row["note"])
        assert any(answer in row["note"] or any(word in answer for word in quoted) or answer == "はい" for answer in answers), (row["write"], answers)
    assert len(rows) >= 9


def test_the_catalogue_shows_one_kind_at_a_time_with_every_sample_it_took_over_from_the_handbook() -> None:
    """📝 The handbook's list of parts moved here whole (2026-12-29: 58 kinds of 394 samples, 21 notations, each once): a kind says how many
    samples it has and has them, its samples are fences written once (the handbook keeps none of the list), each kind is a row of the 🔎
    finder and a section of the strip, and everything but the finder is a file of its own the page fetches when it is opened."""
    text = rich_markdown.catalogue()
    kinds = {title: body for title, body in re.findall(r"^### ([^\n]+)\n(.*?)(?=^### |\Z)", rich_markdown._outside_examples(text), re.M | re.S)}
    counts = {}
    for title, body in kinds.items():
        body = re.sub(r"^```[^\n]*\n.*?^```$", "", body, flags=re.M | re.S)
        for colons, said, row in re.findall(r"^(:{3,})samples 見本（(\d+)）\n(.*?)^\1$", body, re.M | re.S):
            row = re.sub(r"^(:{3,})cards .*?^\1$", "", row, flags=re.M | re.S)
            counts[title] = len(re.findall(r"^---$", row, re.M)) + 1
            assert counts[title] == int(said), title
    notations = counts.pop("🔤 Markdown の記法")
    assert (len(counts), notations) >= (58, 21) and sum(counts.values()) >= 394, (len(counts), sum(counts.values()), notations)
    assert all(re.match(r"`[a-z-]+`：|[^\W_]", title) for title in counts)
    fences = [body for _, language, body in rich_markdown.FENCE.findall(text) if not body.startswith("examples:")]
    assert len(set(fences)) == len(fences) >= 423
    guide = rich_markdown.read(rich_markdown.SOURCE)
    assert not set(fences) & {body for _, _, body in rich_markdown.FENCE.findall(guide)} and "](#examples-better-than-word)" in guide

    made = rich_markdown.examples_panel(ui)
    page = made.pop("tools/#examples")
    # 🪶 #1061: every tool but the first (📝) is a file of its own too, behind its heading, so the page starts with one tool
    tools = list(rich_markdown.example_sections(rich_markdown.read("docs/site.md#examples")))
    assert tools[0] == rich_markdown.TOOL and [name for name in made if not re.search(r"-\d+\.html$", name)] == [
        f"tools/views/examples-{tool}.html" for tool in tools[1:]]
    assert all(re.search(rf'<h2 id="examples-{tool}">[^<]*</h2><template data-src="views/examples-{tool}.html">', page) for tool in tools[1:])
    strip = next(nav for nav in re.findall(r'<nav class="ui-navbar".*?</nav>', page, re.S) if "図・部品の種類" in nav)
    leads = [html.unescape(href) for href in re.findall(r'href="#([^"]+)"', strip)]
    assert len(leads) == len(kinds) == len(made) - len(tools) + 2 and len(set(leads)) == len(leads)
    assert all(f'<h3 id="{lead}"' in page for lead in leads) and re.findall(r'<template data-src="([^"]+)"></template>', page) == [
        name.removeprefix("tools/") for name in made]
    whole = page + "".join(made.values())
    assert "rich-fence-error" not in re.sub(r"<style.*?</style>", "", whole, flags=re.S)
    assert sum(one.count("data-example-open") for one in made.values()) >= 420 and max(map(len, made.values())) < 200_000
    inside = {html.unescape(href) for one in made.values() for href in re.findall(r'href="#(examples-[^"]+)"', one)}
    assert inside and inside <= set(re.findall(r'<h[1-6] id="([^"]+)"', whole))

    section = text.replace('"#bar棒グラフ"\n', '"#nowhere"\n', 1)
    with pytest.raises(ValueError, match="the finder and the kinds differ"):
        rich_markdown.kind_sections(section)


# ── 📐 単位付き算出工房・🧮 表作成工房


DRAW = ROOT / ".test-deps/flow/DRAgoWing"


# ---- 📐 単位付き算出工房 ----
def unit_shown(got: dict) -> str:
    """👀 The line the calculator puts first: an equation leads with its verdict, anything else with its first line."""
    return got["lines"][1 if got.get("kind") == "eq" else 0]


def unit_words(reg, text: str) -> set[str]:
    """Every symbol a written expression uses, each prefix (``k-``) and unit of a compound name apart, a word also by its symbol."""
    out = set()

    def add(name):
        out.add(name)
        name = unitcalc.SYN.get(name, name)
        out.add(name)
        if name in reg.t:
            return
        for size in (2, 1):
            prefix, rest = name[:size], unitcalc.SYN.get(name[size:], name[size:])
            if prefix in unitcalc.PREFIX and rest in reg.t and reg.t[rest][1]:
                out.update((f"10^{unitcalc.PREFIX[prefix]}", rest))
                return
        if said := reg.spoken(name):
            out.add("said " + (said if said in unitcalc._SPOKEN.values() else said[1:]))   # 🗣️ kilometer → km → m
            add(said)

    for kind, word in unitcalc.tokenize(text.replace(";", " + ").replace("；", " + ")):
        if kind == "i":
            add(word)
        elif kind == "o":
            out.add("sign " + word)
    return out


@pytest.fixture(scope="module")
def units():
    entries = example_entries("unit-studio")
    return entries, [unitcalc.answer(entry["write"]) for entry in entries]


def test_every_unit_example_gives_what_it_says(units) -> None:
    entries = example_entries("unit-studio", gathered=False)   # 🗃️ the gathered ones are the calculator's own page's, checked where that is built
    assert {(entry["into"], entry["run"]) for entry in entries} == {("#unit-studio-expr", "#unit-studio-run")}
    said = [(entry["write"], entry["shows"]) for entry in entries]
    assert said == [(write, unit_shown(unitcalc.answer(write))) for write, _ in said]
    entries, _ = units
    assert len({entry["write"] for entry in entries}) == len(entries), "the same example twice"


def test_every_unit_function_constant_and_sign_has_an_example(units) -> None:
    entries, answers = units
    reg = unitcalc.Reg()
    good = [entry["write"] for entry, got in zip(entries, answers) if got["ok"] and "name" not in got]
    used = set().union(*(unit_words(reg, text) for text in good))
    letters = "".join(good)
    # 📏 units and constants are one table; ƒ; 🔁 each power of ten; 🗣️ each unit and each prefix that can be said in words
    assert not set(reg.t) - used
    assert not set(unitcalc.FUNCS) - used
    assert not {f"10^{power}" for power in unitcalc.PREFIX.values()} - used
    assert not {"said " + symbol for symbol in unitcalc._SPOKEN.values()} - used
    spoken = {word.lower() for text in good for word in re.findall(r"[^\W\d_]+", text)}
    for symbol in set(unitcalc._SPOKEN_PREFIX.values()):
        heads = [head for head, prefix in unitcalc._SPOKEN_PREFIX.items() if prefix == symbol]
        assert any(word.startswith(head) and reg.spoken(word) for word in spoken for head in heads), heads
    # ✍️ every sign of the grammar (a comma alone is none), and one spelling at least of each that is read as another
    words, signs = re.search(r"\(\?P<o>(.*?)\|\[(.*?)\]\)", unitcalc._TOK.pattern).groups()
    assert not {"sign " + sign for sign in [*words.split("|"), *signs]} - used - {"sign ,"}
    for plain in {value for value in unitcalc._MARKS.values() if value}:
        assert any(chr(sign) in letters for sign, value in unitcalc._MARKS.items() if value == plain and not chr(sign).isascii()
                   or value == plain and plain in "()"), plain
    for target in set(unitcalc.SYN.values()):
        assert any(sign in letters for sign, value in unitcalc.SYN.items() if value == target and value != sign), target
    assert any(sign in letters for sign in unitcalc._TIMES)
    for written in (";", "；", " to ", " in ", "**", "^{", "²", "⁻", "½", "2½", "⅟", "√", "√(", "%", "‰", "°", "′", "″", "×10", "・", "·", " x ", "e23", "1,234,567", "ｋ", "㎏"):
        assert written in letters, written
    # 🌡️ every scale with a zero of its own
    assert all(scale in letters for scale in unitcalc.AFFINE)


def test_the_unit_pad_and_drawers_have_an_example_for_every_key(units) -> None:
    entries, answers = units
    reg, data = unitcalc.Reg(), rich_markdown.app_data(rich_markdown.read("docs/site.md#unit-studio"), "unit-studio")
    good = [entry["write"] for entry, got in zip(entries, answers) if got["ok"]]
    used, letters = set().union(*(unit_words(reg, text) for text in good)), "".join(good)
    for row in data["drawers"]:
        for key in map(str, row["keys"].split()):
            if row["label"] == "接頭語":
                assert f"10^{unitcalc.PREFIX[key]}" in used, key
            else:
                assert key in used or key in letters and not key.isalpha(), key
    for key in " ".join(map(str, data["pad"])).split():
        assert key in {"C", "⌫"} or key in letters, key


def test_quantity_symbols_names_and_refusals_have_an_example(units) -> None:
    entries, answers = units
    given = {name for entry, got in zip(entries, answers) if got["ok"] for name in re.findall(r"(?:^|[;；])\s*([^\W\d]\w*)\s*=", entry["write"])}
    assert not set(unitcalc._SYMBOLS) - given
    refused = [(entry["write"], got["error"]) for entry, got in zip(entries, answers) if not got["ok"]]
    for name, (why, *_) in unitcalc._UNSETTLED.items():
        assert any(re.search(rf"(?<!\w){name}(?!\w)", text) and why in error for text, error in refused), name
    # ❌ each kind of refusal the calculator tells apart
    kinds = set()
    for text, _ in refused:
        try:
            unitcalc.run(text, unitcalc.Reg())
        except unitcalc.CalcError as error:
            kinds.add(type(error).__name__)
    assert {kind.__name__ for kind in unitcalc.CalcError.__subclasses__()} - {"DimError"} <= kinds   # DimError is told as a CalcError: kg ≠ m
    assert any("kg ≠ m" in error for _, error in refused) and any("0 で割る" in error for _, error in refused)
    # Fixed-unit names use explicit English words, not inferred abbreviations.
    names = {entry["write"] for entry, got in zip(entries, answers) if "name" in got}
    assert names and all(unitcalc.name_unit(name) for name in names)
    for marker in ("_times_", "_per_", "_squared"):
        assert any(marker in name for name in names)
    for name in ("energy_j", "power_w", "duration_s"):
        assert not unitcalc.name_unit(name)
        assert any(text == name and "固定単位名" in error for text, error in refused)


# ---- 🧮 表作成工房 ----
def sheets(cases: list) -> dict:
    """🧮 The table editor's own reading of a text (its page script, the delimited reader and the matrix check it uses) and of its
    formulas (its ``sheet_values``, the Python its room runs), without its page: ``{read: [cells or error], steps}``."""
    from pswlib import sources

    script = (DRAW / "scripts/build_heatmap_page.py").read_text(encoding="utf-8")

    def cut(begin, end):
        return script[script.index(begin):script.index(end, script.index(begin))]

    exec(cut("def sheet_values(", "def page("), room := {})
    work = lambda raw: json.loads(room["sheet_values"](json.dumps(raw)))
    runner = (DRAW / "vendor/ironmate/ironlib/delimited.mjs").read_text(encoding="utf-8") + r"""
import fs from "node:fs";
globalThis.document = {querySelector: () => null, createElement: () => ({})};
const {provider, cases} = JSON.parse(fs.readFileSync(0, "utf8"));
const ui = await import("data:text/javascript," + encodeURIComponent(provider));
const fail = message => { throw Error(message); }, fields = {};
const el = id => fields[id] ??= {value: "", replaceChildren() {}};
""" + cut("  function parseCellToken(", "  // 🐍 sheet_values()") + cut("  const valued = ", "  let sheet = null;") + cut("  function cellPaint(", "  function transformData(") + r"""
const read = cases.map(([text, mode, answer]) => {
  try {
    const {source, matrixSource = source, traceCount} = parseInputSource(text, mode, 0), raw = matrixOf(matrixSource);
    if (!Array.isArray(raw) || !raw.every(Array.isArray)) fail("行列は行の配列にしてください");
    if (answer?.error) fail(answer.error);
    const values = valued(raw, answer), data = ui.matrix(withMatrix(matrixSource, values));
    return {values, raw, traceCount, x: data.xlabels, y: data.ylabels, low: data.low, high: data.high,
            paint: cellPaint(source.colors, raw.length, raw[0].length)};
  } catch (error) { return {error: error.message}; }
});
const steps = n => { try { ui.heatmapColor(0, 0, 1, n); return ""; } catch (error) { return error.message; } };
console.log(JSON.stringify({read, steps: Object.fromEntries([0, 1, 2, 5, 256, 257].map(n => [n, steps(n)]))}));
"""

    def node(cases):
        done = subprocess.run(["node", "--input-type=module", "-e", runner], text=True, capture_output=True, timeout=30,
                              input=json.dumps({"provider": sources.js_source("imagestudio.js"), "cases": cases}))
        assert done.returncode == 0, re.sub(r"data:text/javascript,\S+", "…", done.stderr)[-2000:]
        return json.loads(done.stdout)

    # as on the page: the cells are read, their formulas are worked out, and the values are drawn
    return node([[*case, work(one["raw"]) if "raw" in one else None] for case, one in zip(cases, node(cases)["read"])]) | {
        "functions": re.search("（(.*)）", work([["=NONE()"]])["error"])[1].split("・")}


def sheet_shown(got: dict) -> str:
    """🧮 What the cells of the formulas show (every cell, where there is no formula), or the refusal."""
    if "error" in got:
        return "❌ " + got["error"]
    cells = [pair for values, raw in zip(got["values"], got["raw"]) for pair in zip(values, raw)]
    return " ".join("欠測" if value is None else json.dumps(value) for value in
                    [value for value, raw in cells if isinstance(raw, str)] or [value for value, _ in cells])


@pytest.fixture(scope="module")
def tables():
    if not (DRAW / "scripts/build_heatmap_page.py").is_file():
        pytest.skip("the table editor's checkout is not here")
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    entries = [entry for entry in example_entries("simplex-cells") if entry["into"] in ("#source", "")]
    toon = rich_markdown._toon()
    texts = [json.dumps(toon.parse_toon(entry["write"]), ensure_ascii=False) if entry.get("language") == "text" else entry["write"]
             for entry in entries]
    return entries, sheets([[text, "auto"] for text in texts])


def test_every_table_example_gives_what_it_says(tables) -> None:
    entries, got = tables
    section = example_section("simplex-cells")
    for entry, one in zip(entries, got["read"], strict=True):
        if not entry["language"]:
            assert entry["shows"] == sheet_shown(one), entry["write"]
        elif "error" in one:   # ❌ a longer example says its refusal above it
            assert re.search(re.escape("❌ " + one["error"]) + r"[^`]*```\w+\n" + re.escape(entry["write"]), section), one
    by = {entry["write"].split("\n")[0]: one for entry, one in zip(entries, got["read"], strict=True)}
    assert by[",1月,2月,3月,合計"]["values"] == [[120, 135, 150, 405], [80, 95, 90, 265], [40, 40, 60, 140]]
    assert by["朝,昼,夜"] and by[",2025年,2026年"]["x"] == ["2025年", "2026年"]
    assert by['"りんご, みかん","通称 ""A"" 型"']["x"] == ["りんご, みかん", '通称 "A" 型']
    assert [one["traceCount"] for one in got["read"] if one.get("traceCount")] == [2]
    assert any((one.get("low"), one.get("high")) == (-1, 1) for one in got["read"])
    assert sum(bool(one.get("paint")) for one in got["read"]) == 2   # 📂 the two files with 🎨 colors


def test_every_formula_function_sign_and_setting_of_the_table_has_an_example(tables) -> None:
    entries, got = tables
    formulas = " ".join(raw for one in got["read"] if "error" not in one for row in one["raw"] for raw in row if isinstance(raw, str))
    assert not {name for name in got["functions"] if name + "(" not in formulas}
    script = (DRAW / "scripts/build_heatmap_page.py").read_text(encoding="utf-8")
    signs = {*re.findall(r'"([^\w"])": operator\.', script), *"(),:."}
    assert len(signs) == 10 and not {sign for sign in signs if sign not in formulas}
    section = example_section("simplex-cells")
    entries = example_entries("simplex-cells")
    options = {name: re.findall(r'<option value="([^"]*)"[^>]*>([^<]*)', script[script.index(f'id="{name}"'):].partition("</select>")[0])
               for name in ("palette", "format")}
    assert {entry["write"] for entry in entries if entry["into"] == "#palette"} == {value for value, _ in options["palette"]}
    checks = re.findall(r'<input type="checkbox"[^>]*> ([^<]+)</label>', script)
    for label in [label for _, label in options["format"]] + checks:
        assert label in section, label
    for kind in re.search(r'id="file"[^>]* accept="([^"]*)"', script)[1].split(","):
        assert "/" in kind or f"`{kind}`" in section, kind
    fonts = re.search(r"const tableFonts = \{(.*?)\};", script, re.S)[1]
    assert len(re.findall(r"^\s+\S.*?:", fonts, re.M)) == len(re.search(r"表の書体 \| ([^。]*)。", section)[1].split("・"))
    for entry in (entry for entry in entries if entry["into"] == "#steps"):
        refused = got["steps"][entry["write"]]
        assert entry["shows"] == ("❌ " + refused if refused else entry["write"] + "段階" if entry["write"] != "0" else "連続色")


def test_the_table_examples_go_to_fields_the_editor_has() -> None:
    entries = example_entries("simplex-cells")
    assert {entry["into"] for entry in entries} == {"#source", "#palette", "#steps", ""}
    if not (DRAW / "scripts/build_heatmap_page.py").is_file():
        pytest.skip("the table editor's checkout is not here")
    page = (DRAW / "scripts/build_heatmap_page.py").read_text(encoding="utf-8")
    for at in {entry[key] for entry in entries for key in ("into", "run") if entry[key]}:
        assert page.count(f'id="{at[1:]}"') == 1, at


# ── 🎵 音楽工房・⚛️ 分子ビューア


MUSIC, MOLECULE = "listen-compose", "molecule"


def constants(function, *names):
    """The set literal a function checks its names against, by some of the names it holds."""
    [held] = [value for value in function.__code__.co_consts if isinstance(value, frozenset) and set(names) <= value]
    return held


@functools.cache
def music():
    entries = example_entries(MUSIC)
    songs = [entry for entry in entries if entry["write"].startswith("song:")]
    sheets = [entry for entry in entries if entry["language"] == "xml"]
    return entries, songs, sheets


def rows_for(tool, into):
    return [entry for entry in example_entries(tool) if entry["into"] == into and not entry["language"]]


def drawn_songs():
    """Every song shown with its table: as its TOON says it, and as the studio opens it."""
    texts = [entry["write"] for entry in music()[1] if entry["language"] == "toon"]
    return [(song_toon.parse_toon(text)["song"], song_toon.read_document(text)) for text in texts]


def every_note(songs):
    return [note for song in songs for track in song["tracks"] for part in song_toon._parts(track) for note in part["notes"]]


def refusal(entry):
    """What the card says the tool answers (``⚠️ `…` ``), or None for an example that opens."""
    said = re.search(r"^⚠️ `([^`]+)`$", entry["said"], re.M)
    return said and said[1]


@functools.cache
def music_xml():
    sys.modules.setdefault("ironlib.xml_structure", load_module("ironlib.xml_structure", "vendor/ironlib/xml_structure.py"))
    return load_module("examples_music_xml", "vendor/ironlib/music_xml.py")


def test_every_song_example_opens_sounds_and_is_written_back() -> None:
    songs = drawn_songs()
    assert len(songs) == sum(entry["language"] == "toon" for entry in music()[1]) > 0
    for written, song in songs:
        assert song_toon.song_markdown(written)
        assert song_toon.read_document(song_toon.write_document(song)) == song
        for track in song["tracks"]:
            assert track["voice"] == "drums" or not song_toon._is_drums(every_note([{"tracks": [track]}]))
    for entry in music()[1]:
        assert (entry["language"] == "toon") == (refusal(entry) is None)
        if refusal(entry):
            with pytest.raises(ValueError) as caught:
                song_toon.read_document(entry["write"])
            assert str(caught.value) == refusal(entry)


def test_songs_sound_as_their_titles_say() -> None:
    """🎧 The pitches worked out apart from the tables: a scale's steps, twelve semitones, the lowest and highest note, the note values."""
    plans = {written["title"]: song_toon.track_plan(song["tracks"][0], song["key"], song["bpm"], song["order"])["notes"]
             for written, song in drawn_songs() if "title" in written}
    midis = {title: [note["midi"] for note in plan] for title, plan in plans.items()}
    assert midis["長調の音階"] == [67 + step for step in (0, 2, 4, 5, 7, 9, 11, 12)]
    assert midis["半音ずつ"] == list(range(60, 73))
    assert midis["短調"] == [69 + step for step in (0, 3, 4, 7, 8, 11, 12)]
    assert midis["きらきら星"] == [60, 60, 67, 67, 69, 69, 67]
    assert midis["いちばん低い音と高い音"] == [0, 60, 127]
    assert [note["duration_us"] for note in plans["長さ"]] == [2_000_000, 1_000_000, 500_000, 250_000, 125_000]
    assert [note["duration_us"] for note in plans["付点と休符"]] == [750_000, 250_000, 500_000, 1_750_000, 250_000]
    assert midis["呼びかけと答え"] == [77, 82, 77, 82, 86, 82]
    same = next(song for written, song in drawn_songs() if "C/E" in str(written))   # C/E is I on III, G7 is V7
    first, second = (song_toon.note_plan(part["notes"], key="C", chords=True) for part in same["tracks"][0]["parts"])
    assert [note["midi"] % 12 for note in first[:3]] == [note["midi"] % 12 for note in second[:3]] == [4, 0, 7]


def test_every_key_value_and_name_a_song_takes_has_an_example() -> None:
    written, songs = zip(*drawn_songs())
    assert constants(song_toon.song_markdown, "title", "tracks") <= set().union(*written)
    kept = song_toon._normalize({"key": "C", "bpm": 120, "tracks": [{"id": "a", "name": "a", "voice": "a", "octave_shift": 0, "pad": 0,
                                                                     "appearance": {"size": 16}, "notes": []}]})["tracks"][0]
    tracks = [track for song in written for track in song.get("tracks", ())]
    assert set(kept) | {"parts"} <= set().union(*tracks)
    notes = every_note(songs)
    assert constants(song_toon._note, "degree", "sound") <= set().union(*notes)
    assert {note["note_value"] for note in notes} == set(song_toon._MARKS)
    assert {note.get("dots", 0) for note in notes} == {0, 1, 2}
    assert {note["sound"] for note in notes if "sound" in note} == {*song_toon.DRUMS, None}
    assert None in {note["degree"] for note in notes if "degree" in note}
    assert {track["octave_shift"] for song in songs for track in song["tracks"]} >= {-1, 0, 1}
    degrees = {song_toon._DEGREE.match(note["degree"])[0].upper() for note in notes if note.get("degree")}
    assert degrees == {degree for _, names in publish_composition.KEYS for key in names.split() for degree in song_toon.degree_names(key)}
    looks = [look for song in written for look in (song.get("appearance"), *(track.get("appearance") for track in song.get("tracks", ()))) if look]
    with pytest.raises(ValueError) as caught:
        song_toon._explicit({"none": 1})
    assert set().union(*looks) == set(re.search(r"takes (.+) \(not", str(caught.value))[1].split(", "))


def test_every_chord_ending_has_an_example() -> None:
    """🎹 The endings SSIS reads (its ``ending`` pattern), and those the 🎹 keypad offers."""
    [pattern] = [text for text in song_toon._ssis().note_plan.__code__.co_consts if isinstance(text, str) and re.fullmatch(r"\(.*maj7.*\)\?", text)]
    endings = {ending.replace("\\", "") for ending in pattern[1:-2].split("|")}
    chords = [note["degree"] for _, song in drawn_songs() for track in song["tracks"] if track["chords"] for note in every_note([{"tracks": [track]}]) if note["degree"]]
    shown = {chord[song_toon._DEGREE.match(chord).end():] for chord in chords}
    assert shown == endings | {""} and set(publish_composition.WORDS["song_endings"].split("、")) <= shown
    assert {chord[0].isupper() for chord in chords if not chord.startswith("♭")} == {True, False}


def test_what_the_music_fields_take_shows_what_it_gives() -> None:
    names = publish_composition.KEYS
    keys = rows_for(MUSIC, "#song-key")
    assert [row["write"] for row in keys] == [key for _, listed in names for key in listed.split()]
    scale = [{"degree": degree, "octave": 4, "note_value": 4} for degree in song_toon._ROMAN]
    for row in keys:
        assert row["shows"] == " ".join(song_toon.flat_name(note["midi"], "♭")[:-1] for note in song_toon.note_plan(scale, key=row["write"]))
        other = row["note"].split()[-1]                      # the relative key: the same notes
        assert set(row["shows"].split()) == set(next(one for one in keys if one["write"] == other)["shows"].split()) and other.endswith("m") != row["write"].endswith("m")
    track = next(track for track in publish_composition.song()["tracks"] if "parts" in track)
    for row in rows_for(MUSIC, "#song-order"):               # 🧩 in the song the studio opens with
        if row["shows"].startswith("❌ "):
            with pytest.raises(ValueError) as caught:
                song_toon._played(track, row["write"])
            assert "❌ " + str(caught.value) == row["shows"]
        else:
            assert " ".join(part["name"] for part in song_toon._played(track, row["write"])) == row["shows"]
    tempos = rows_for(MUSIC, "#song-bpm")
    for row in tempos:
        [note] = song_toon.note_plan([{"degree": "I", "note_value": 4}], int(row["write"]))
        assert row["shows"] == f"1拍 {song_toon._seconds(note['duration_us'])}"
    low, high = re.search(r'id="song-bpm"[^>]* min="(\d+)" max="(\d+)"', publish_composition.editor_html()).groups()
    assert {low, high} <= {row["write"] for row in tempos}


def test_every_voice_has_an_example() -> None:
    """🎛 The studio's voices are its Tone build's; that builder is only here where CI checked it out."""
    shown = {row["write"].removeprefix("voice: "): row["shows"] for row in music()[0] if row["write"].startswith("voice: ")}
    assert set(json.loads(re.search(r"const WAVE_VOICES = new Set\((\[.+?\])\);", publish_composition.audition_js(""))[1])) < set(shown)
    assert {track["voice"] for _, song in drawn_songs() for track in song["tracks"]} <= set(shown)
    builder = ROOT / ".test-deps/MAKIMONO/tools/build/browser-modules/build.py"
    if not builder.is_file():
        pytest.skip("the Tone build that names the voices is not checked out")
    names = {}
    wanted = ("SAMPLED", "STAMPED", "VOICES")
    for node in ast.parse(builder.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) in wanted:
            exec(compile(ast.Module([node], []), str(builder), "exec"), names)
    assert {name: spec["icon"] for name, spec in names["VOICES"].items()} == {name: said.split()[0] for name, said in shown.items()}


def test_every_sheet_example_opens_and_uses_what_the_reader_reads() -> None:
    reader, kits = music_xml(), {"drums": sorted(song_toon.DRUMS.values())}
    opened = []
    for entry in music()[2]:
        assert entry["into"] == "#song-open" and entry["file"].endswith(".musicxml")
        if refusal(entry):
            with pytest.raises(ValueError) as caught:
                reader.read_score(entry["write"])
            assert str(caught.value) == refusal(entry)
            continue
        opened.append(song_toon.degrees(reader.read_score(entry["write"]), kits))
    said = [[song_toon.row_label(note) for note in every_note([song])] for song in opened]
    assert said == [["I♩", "III♩", "V🎵"], ["I♩", "III♪", "♭V♪", "V🎵"], ["I♩", "I♪", "⏸♪", "I♩", "V♩", "V🎶"],
                    ["I🎵", "V₃🎵", "🥁kick🎵", "🥁snare🎵"], ["I♪"]]
    assert [(song["key"], song["bpm"], song["order"], song["lyrics"]) for song in opened[1::3]] == [("Cm", 84, "", ""), ("C", 120, "A A", "らら")]
    low, kept = opened[3]["tracks"][0], opened[4]["tracks"][0]
    assert (low["octave_shift"], kept["chords"], kept["loop"], kept["parts"][0]["name"]) == (-1, True, True, "A")
    # 📥 every element, attribute and kept field its reader names is in one of the sheets
    names = set()
    for node in ast.walk(ast.parse(inspect.getsource(reader.read_score))):
        if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) in ("child", "said", "getElementsByTagName", "getAttribute", "get"):
            names |= {part.value for part in node.args if isinstance(part, ast.Constant) and isinstance(part.value, str)}
        elif isinstance(node, ast.Compare) and getattr(node.left, "attr", "") == "tagName":
            names |= {part.value for part in node.comparators}
        elif isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "tags":
            names |= {part.value for part in ast.walk(node.value) if isinstance(part, ast.Constant) and part.value}
    sheets = "\n".join(entry["write"] for entry in music()[2])
    assert {"pitch", "unpitched", "display-step", "chromatic", "mode", "order", "chord"} <= names
    names = {name for name in names if re.fullmatch(r"[a-z][a-z-]*", name)}
    assert not {name for name in names if not re.search(rf'<{name}\b|\b{name}="|name="{name}"', sheets)}


def test_every_sound_effect_value_has_an_example() -> None:
    from pswlib.sfx import EFFECTS, effect_html
    used = {name: {} for name in EFFECTS}
    for entry in music()[0]:
        if entry["write"].startswith("app: listen-compose"):
            for row in song_toon.parse_toon(entry["write"])["sfx"]:
                values = {name: value for name, value in row.items() if name not in ("id", "title", "effect") and value != ""}
                assert effect_html(row["effect"], id=row["id"], module_base=".", title=row["title"], params=values, edit=True, wav=row["id"] + ".wav")
                for name, value in values.items():
                    used[row["effect"]].setdefault(name, set()).add(value)
    for effect, values in EFFECTS.items():
        assert set(used[effect]) == set(values), effect
        assert all(used[effect][name] == set(choices) for name, choices in values.items() if isinstance(choices, tuple)), effect


@functools.cache
def structures():
    """⚛️ SSIS's reader and measurer, as the page mounts it (its package is on the path only while it is loaded)."""
    held = {name: sys.modules.pop(name) for name in list(sys.modules) if name.split(".")[0] == "ssislib"}
    sys.path.insert(0, str(ROOT / "vendor"))
    try:
        from ssislib import structure_tools
        return structure_tools
    finally:
        sys.path.remove(str(ROOT / "vendor"))
        for name in [name for name in sys.modules if name.split(".")[0] == "ssislib"]:
            del sys.modules[name]
        sys.modules.update(held)


def molecule_files():
    """``(file name, the viewer's format, text)`` of every file example that opens."""
    files = [entry for entry in example_entries(MOLECULE) if entry["into"] == "#molecule-file"]
    return [(entry["file"], project_pages.MOLECULE_FORMATS[entry["file"].rpartition(".")[2]], entry["write"]) for entry in files if not refusal(entry)]


def read_atoms(kind, text):
    """``([(element, (x, y, z))], [(i, j)])``, by each format's own columns; the counts the file states are the ones it holds."""
    lines = text.split("\n")
    if kind in ("pdb", "cif"):
        return [(atom.element, (atom.x, atom.y, atom.z)) for atom in structures().parse_structure(text, format=kind)["atoms"]], []
    if kind == "xyz":
        atoms, bonds = [line.split() for line in lines[2:]], []
        assert int(lines[0]) == len(atoms)
        return [(row[0], tuple(map(float, row[1:]))) for row in atoms], bonds
    if kind == "sdf":
        count, bonded = int(lines[3][:3]), int(lines[3][3:6])
        assert lines[3].endswith("V2000") and lines[4 + count + bonded] == "M  END"
        atoms = [(line[31:34].strip(), tuple(float(line[at:at + 10]) for at in (0, 10, 20))) for line in lines[4:4 + count]]
        return atoms, [(int(line[:3]) - 1, int(line[3:6]) - 1) for line in lines[4 + count:4 + count + bonded]]
    parts = {part.partition("\n")[0]: part.strip().split("\n")[1:] for part in text.split("@<TRIPOS>")[1:]}
    atoms, bonds = ([line.split() for line in parts[name]] for name in ("ATOM", "BOND"))
    assert parts["MOLECULE"][1].split()[:2] == [str(len(atoms)), str(len(bonds))]
    return [(row[5].partition(".")[0], tuple(map(float, row[2:5]))) for row in atoms], [(int(row[1]) - 1, int(row[2]) - 1) for row in bonds]


def test_every_format_opens_with_sound_geometry() -> None:
    """📂 Every extension the 📂 takes, each with bonds as long as its atoms' covalent radii say (Å; Cordero 2008)."""
    radius = {"H": .31, "C": .76, "N": .71, "O": .66, "P": 1.07, "S": 1.05}
    files = molecule_files()
    assert {name.rpartition(".")[2] for name, _, _ in files} == set(project_pages.MOLECULE_FORMATS)
    for name, kind, text in files:
        atoms, bonds = read_atoms(kind, text)
        if kind in ("pdb", "cif"):                           # models lie over each other: one at a time
            parsed = structures().parse_structure(text, format=kind)["atoms"]
            first = [atom.model == parsed[0].model for atom in parsed]
            atoms = [atom for atom, kept in zip(atoms, first) if kept]
        near = set()
        for at, (element, place) in enumerate(atoms):
            for to in range(at):
                other, there = atoms[to]
                if "MG" in (element, other):                 # 🧲 a coordination distance, not a covalent bond
                    assert math.dist(place, there) > 2
                    continue
                share = math.dist(place, there) / (radius[element] + radius[other])
                assert share > .8, (name, element, other)
                if share < 1.2:
                    near.add((to, at))
        assert not bonds or near == {tuple(sorted(bond)) for bond in bonds}, name
        assert {at for pair in near for at in pair} >= {at for at, (element, _) in enumerate(atoms) if element not in ("MG", "O")}, name


def test_every_contact_kind_and_record_is_measured_in_an_example() -> None:
    tools, kinds, records = structures(), set(), set()
    for _, kind, text in molecule_files():
        if kind in ("pdb", "cif"):
            report = tools.structure_analysis(text, format=kind, distance_bin=.1, include_connections=True)
            kinds |= set(report["geometry"]["contact_types"])
            for record in report["connections"]["records"]:
                records.add(record["record"])
                assert all(record.get("ends", [1]))          # 🔗 both ends are atoms of the file
    assert kinds == set(tools.CONTACT_LABELS) == {key for key, _, _ in project_pages.molecule_data()["labels"]}
    assert records == {*tools._PDB_CONNECTIONS, "_struct_conn"}


def test_what_the_molecule_fields_take_is_what_they_offer() -> None:
    import pysaiyanweboo as ui
    page = project_pages.molecule_panel(ui)["tools/#molecule"]
    page = page.decode() if isinstance(page, bytes) else page
    for name in ("style", "color"):
        select = re.search(rf'<select[^>]* id="molecule-{name}".*?</select>', page, re.S)[0]
        assert [(row["write"], row["shows"]) for row in rows_for(MOLECULE, f"#molecule-{name}")] == re.findall(r'<option value="(\w+)">(.*?)</option>', select)
    rule = re.search(r'if \(!/(.+?)/\.test\(id\)\) throw Error\(words\.pdb_id_rule\)', project_pages.MOLECULE_SCRIPT)[1]
    ids = rows_for(MOLECULE, "#molecule-id")
    assert {bool(re.fullmatch(rule, row["write"].upper())) for row in ids} == {True, False}
    for row in ids:
        assert row["shows"] == ("" if re.fullmatch(rule, row["write"].upper()) else "⚠️ " + project_pages.molecule_data()["words"]["pdb_id_rule"])
    words = project_pages.molecule_data()["words"]
    refused = {entry["file"]: refusal(entry) for entry in example_entries(MOLECULE) if entry["language"] and refusal(entry)}
    assert refused == {"water.smi": words["unsupported"].format(name="water.smi"), "empty.pdb": words["no_atoms"]}
    assert "smi" not in project_pages.MOLECULE_FORMATS
    with pytest.raises(ValueError):
        structures().parse_structure(next(entry["write"] for entry in example_entries(MOLECULE) if entry["into"] and entry["file"] == "empty.pdb"), format="pdb")
    tables = [rich_markdown._toon().parse_toon(entry["write"]) for entry in example_entries(MOLECULE) if entry["write"].startswith("app: molecule")]
    own = rich_markdown.app_data(rich_markdown.read("docs/site.md#molecule"), MOLECULE)
    shown = {name: rows for table in tables for name, rows in table.items() if name != "app"}
    assert set(shown) == {"library", "kinds"} and all(row in own["kinds"] for row in shown["kinds"])
    assert all(set(row) == set(own["library"][0]) and re.fullmatch(rule, row["case"]) for row in shown["library"])


@pytest.mark.parametrize("tool", (MUSIC, MOLECULE))
def test_the_examples_go_where_the_page_takes_them(tool) -> None:
    import pysaiyanweboo as ui
    page = publish_composition.editor_html() if tool == MUSIC else str(project_pages.molecule_panel(ui)["tools/#molecule"])
    places = {entry[key] for entry in example_entries(tool) for key in ("into", "run") if entry[key]}
    assert places and all(f'id="{place[1:]}"' in page for place in places)
    for entry in example_entries(tool):
        assert not entry["file"] or entry["language"], "a file example is a fence"


# ── 🪄 推定・推移工房・🔺 アルゴリズム可視化工房


SORTS = "pyramid-sort-wave"
toon = lambda text: rich_markdown._toon().parse_toon(text)


def topic_rows(tool, mark):
    found = [row for row in example_entries(tool) if row["title"].startswith(mark)]
    assert found, mark
    return found


def fences(tool, head):
    return [row["write"] for row in example_entries(tool) if row["write"].startswith(head)]


@functools.cache
def specs():
    """Each written topic, read by the function that reads the page's own topics."""
    found = [lab.topics(f"## 🧪 例\n\n```toon\n{body}\n```\n") for body in fences("simulation", "estimate:")]
    assert len(found) == body_count() and all(len(topic) == 1 for topic in found)
    return {topic[0]["id"]: topic[0]["spec"] for topic in found}


def body_count():
    return example_section("simulation").count("```text\nestimate:")


def shown(formula, names=None, run=None, lines=None):
    return lab.written(formula, lambda name: name, lines) + " = " + lab.figures_of(lab.number(formula, names or {}, run))


def test_every_written_topic_is_built_as_the_workshop_builds_its_own():
    assert len(specs()) == body_count() >= 13   # each id once
    assert not set(specs()) & {topic["id"] for topic in lab.topics()}   # none is a copy of a topic of the page
    for name, spec in specs().items():
        answer = lab.evaluate(spec)
        assert answer["figures"] and "—" not in answer["html"].split("<tbody")[1], name
        assert lab.csv_text(spec).count("\r\n") > 10, name
        if "check" in spec:
            names, run = lab.worked(spec)
            assert abs(lab.number(spec["check"]["formula"], names, run)) < 1e-6, name
        if spec.get("view", {}).get("kind") == "map":
            assert lab.gif_base64(spec)
        for param in [*spec.get("play", ()), *spec.get("asked", {}).values()]:
            assert param in {row["name"] for row in spec["params"]}, name
    assert [len(lab.evaluate(specs()[name])["figures"]) for name in ("free-fall", "phone-plan", "figure-eight")] == [2, 1, 2]


def test_formulas_show_what_the_calculation_shows_and_the_refused_ones_stop():
    spec = specs()["a-to-b-to-c"]
    names, run = lab.worked(spec)
    lines = {row["key"]: row["label"] for row in spec["lines"]}
    for mark in ("➕", "📏", "🔧", "➖"):
        for row in topic_rows("simulation", mark):
            assert shown(row["write"]) == row["shows"], row["write"]
            assert row["shows"].endswith("= —") == (mark == "➖")
    for row in topic_rows("simulation", "👀"):
        assert shown(row["write"], names, run, lines) == row["shows"], row["write"]
    for row in topic_rows("simulation", "❌ 止まる式"):
        assert row["shows"] == "❌"
        with pytest.raises((ValueError, SyntaxError)):
            lab.number(row["write"], {})


def test_every_operator_function_reading_and_view_the_implementation_takes_has_an_example():
    written = [row["write"] for mark in ("➕", "📏", "🔧", "👀") for row in topic_rows("simulation", mark)]
    nodes = [node for text in written for node in ast.walk(lab._tree(text))]
    assert {type(node.op) for node in nodes if isinstance(node, ast.BinOp)} == set(lab.OPERATORS)
    assert {node.func.id for node in nodes if isinstance(node, ast.Call)} == {*lab.FUNCTIONS, *lab.READINGS}
    source = Path(lab.__file__).read_text(encoding="utf-8")
    kinds = set(re.findall(r'view\["kind"\] == "(\w+)"', source))
    assert len(kinds) == 3 and {spec["view"]["kind"] for spec in specs().values() if "view" in spec} == kinds


def test_every_key_the_implementation_reads_of_a_topic_has_an_example():
    source = Path(lab.__file__).read_text(encoding="utf-8")
    read = lambda name: {key for pair in re.findall(rf'\b{name}(?:\["(\w+)"\]|\.get\("(\w+)")', source) for key in pair if key}
    keys = read("spec") | read(r'topic\["spec"\]') | set(re.findall(r'"(\w+)" in (?:topic\[")?spec\b', source)) | set(re.findall(r'cases\[case\]\["(\w+)"\]', source))
    assert {"id", "model", "args", "x", "params", "lines", "values", "y", "phase", "auxiliary", "view", "check", "play", "counted", "asked"} <= keys
    held = {key for spec in specs().values() for key in spec}
    assert keys <= held, keys - held
    for part in ("x", "view", "check"):
        given = {key for spec in specs().values() for key in spec.get(part, {})}
        assert read(part) | read(r'spec\["%s"\]' % part) <= given, part
    tables = {key for spec in specs().values() for table in (spec["params"], spec["lines"], spec["values"], spec.get("view", {}).get("colors", ()))
              for row in table for key in row}
    assert read("row") - {"case", "category", "note"} <= tables | {"repository", "source", "commit", "id", "text"}   # the lock's and the quiz's rows
    assert any("label" in row for spec in specs().values() for row in spec.get("view", {}).get("colors", ()))


def test_the_gathered_topics_and_simulators_are_the_library_and_what_is_installed():
    """🗃️ Every case of the library opens under its own title, and every simulator listed runs in a topic as its row says."""
    text = rich_markdown.read(lab.SOURCE)
    data = rich_markdown.app_data(text, lab.TOOL)
    written = [row for row in example_entries("simulation") if row["into"]]
    assert {row["into"] for row in written} == {"#simulation-case"}
    assert sorted((row["write"], row["shows"]) for row in written) == sorted(
        (case, title) for case, title in lab.case_options(text) if case in {row["case"] for row in data["library"]})
    assert len(written) == len(data["library"])
    listed = {row["write"].removeprefix("model: "): row for group in lab.example_models() for row in group["rows"]}
    assert len(listed) > 100
    takes = lambda model: inspect.signature(getattr(importlib.import_module("fluidlib." + model.partition(".")[0]), model.partition(".")[2])).parameters.values()
    unlisted = {topic["spec"]["model"] for topic in lab.topics(text) if "model" in topic["spec"]} - set(listed)
    assert all(any(one.default is one.empty for one in takes(model)) for model in unlisted), unlisted   # it only runs with its conditions
    assert {row["write"].removeprefix("model: ") for mark in ("🌊 動き", "🌊 生き物") for row in topic_rows("simulation", mark)} <= set(listed)
    for model, row in listed.items():
        columns, given = row["shows"].removeprefix("列 ").split("・"), row["note"].removeprefix("⚙️ ").split("・")
        assert len(columns) > 1 and given == [one.name for one in takes(model)], model


def test_conditions_simulators_and_refused_keys():
    heat = next(topic["spec"] for topic in lab.topics() if topic["id"] == "heat")
    for mark, name in (("🔥", "T0"), ("💧", "D")):
        for row in topic_rows("simulation", mark):
            assert lab.figures_of(lab.conditions(heat, {name: float(row["write"])})[name]) == row["shows"], row["write"]
    for row in topic_rows("simulation", "🌊 動き") + topic_rows("simulation", "🌊 生き物"):
        model = row["write"].removeprefix("model: ")
        module, _, function = model.partition(".")
        columns, given = row["shows"].removeprefix("列 ").split("・"), row["note"].partition("⚙️ ")[2].split("・")
        assert set(given) < set(inspect.signature(getattr(importlib.import_module(f"fluidlib.{module}"), function)).parameters), model
        spec = {"id": "one", "model": model, "args": {"sample_count": 21}, "x": {"key": columns[0], "label": "x"}, "params": [],
                "lines": [{"key": key, "label": key} for key in columns[1:]], "values": [{"name": "V", "label": "V", "formula": f"last({columns[1]})"}]}
        assert lab.evaluate(spec)["figures"], model
    plain, plate, line = specs()["first-order"], specs()["cooling-plate"], lambda text, table: toon(f"row[1]{{{table}}}:\n  {text}\n")["row"][0]
    broken = {
        "model": lambda text: {**plate, **toon(text)}, "kind": lambda text: {**plate, "view": {**plate["view"], **toon(text)}},
        "t": lambda text: {**plain, "params": [*plain["params"][:2], line(text, "name,label,unit,value,min,max,step")]},
        "C": lambda text: {**plain, "values": [line(text, "name,label,formula,unit")]}}
    for row in topic_rows("simulation", "❌ 止まる書き方"):
        assert row["shows"] == "❌"
        with pytest.raises(ValueError):
            lab.evaluate(broken[re.match(r"\w+", row["write"])[0]](row["write"]))


def test_the_page_tables_are_taken():
    from pswlib import theme
    import pysaiyanweboo as ui

    data = {}
    for tool, variables in (("simulation", ("--ui-pocket-space", "--ui-pocket-card")),
                            (SORTS, ("--ui-game-control-gap", "--ui-game-control-padding", "--ui-game-status-size"))):
        for body in fences(tool, "app:"):
            manuscript = f"# 例\n\n```toon\n{body}\n```\n"
            data[tool] = value = rich_markdown.app_data(manuscript, tool)
            if "design" in value:
                spec = rich_markdown.app_designs(ui, manuscript, tool)
                movable = ("conditions",) if tool == "simulation" else ("controls",)
                assert theme.validate_design_presets(spec, regions=tuple(value["layout"]), movable=movable, variables=variables)
            if "library" in value:
                assert lab.category_rows(value, [(row["case"], row["case"]) for row in value["library"]])
                assert {row["case"] for row in value["library"]} <= set(specs())
    assert set(data) == {"simulation", SORTS}


# 🔺
@functools.cache
def replay_words():
    return rich_markdown.app_words(rich_markdown.read(f"docs/site.md#{SORTS}"), SORTS)[1]


def replays(manuscript):
    """The five 🕸️ replays the page draws of one ``graph_replay`` table."""
    words = replay_words()
    return [sort_wave_lab.graph_replay(manuscript, words), sort_wave_lab.search_replay(manuscript, words, "bfs"),
            sort_wave_lab.search_replay(manuscript, words, "dfs"), sort_wave_lab.graph_replay(manuscript, words, "astar"),
            sort_wave_lab.forest_replay(manuscript, words)]


def test_every_graph_is_drawn_by_the_five_replays_and_comes_to_what_its_card_says():
    cards = re.findall(r"（([^（）]+)）\n\n```text\n(app: %s\ngraph_replay:.*?)\n```" % SORTS, example_section(SORTS), re.S)
    assert len(cards) == example_section(SORTS).count("\ngraph_replay:") >= 8
    seen = set()
    for said, body in cards:
        manuscript = f"# 例\n\n```toon\n{body}\n```\n"
        case, algorithms, graph, weights = sort_wave_lab._replay_graph(manuscript)
        trace = algorithms.a_star_trace(graph, case["start"], case["goal"], weights=weights, heuristic=case["heuristic"])
        path, distance = trace["result"]["path"], trace["result"]["distance"]
        assert said == (f"{' → '.join(path)}・コスト {distance:g}" if path else "着けない"), body
        assert distance == algorithms.dijkstra_trace(graph, case["start"], weights=weights)["result"]["distance"][case["goal"]]
        seen |= {"unreached"} if path is None else set()
        seen |= {"parallel"} if len({(row["source"], row["target"]) for row in case["edges"]}) < len(case["edges"]) else set()
        seen |= {"estimate"} if any(case["heuristic"].values()) else set()
        seen |= {event["kind"] for event in algorithms.minimum_spanning_forest_trace(graph, weights=weights)["events"]}
        if len(case["nodes"]) < 4:
            assert len(replays(manuscript)) == 5
    assert {"unreached", "parallel", "estimate", "skip"} <= seen
    source = Path(sort_wave_lab.__file__).read_text(encoding="utf-8")
    held = [sort_wave_lab._replay_graph(f"# 例\n\n```toon\n{body}\n```\n")[0] for _, body in cards]
    assert set(re.findall(r'case\["(\w+)"\]', source)) == set().union(*held)
    assert set(re.findall(r'(?<=row\[")(\w+)', source)) == {key for case in held for row in case["edges"] for key in row}


def test_the_refused_graphs_stop_the_page():
    base = next(body for body in fences(SORTS, "app:") if "nodes[2]: S,G" in body)
    for row in topic_rows(SORTS, "❌"):
        text = row["write"]
        line = r"nodes\[.*" if text.startswith("nodes") else r"S,道,G,3" if text.startswith("S,") else text[0] + r": \d+"
        broken, count = re.subn(line, lambda _: text, base)
        assert count == 1 and row["shows"] == "❌" and broken != base
        with pytest.raises(ValueError):
            replays(f"# 例\n\n```toon\n{broken}\n```\n")


def test_every_sort_and_speed_is_what_the_control_takes():
    import html
    import pysaiyanweboo as ui

    page = sort_wave_lab.pyramid_panel(ui)
    page = page if isinstance(page, str) else next(iter(page.values()))
    options = re.findall(r'<option value="(\d+)">\d+\. ([^<]+)</option>', page[page.index("data-psw-algo"):].partition("</select>")[0])
    written = topic_rows(SORTS, "🔀")
    assert [(row["write"], row["shows"]) for row in written] == [(value, html.unescape(name)) for value, name in options]
    assert {row["into"] for row in written} == {"[data-psw-algo]"}
    low, high, first = map(int, re.search(r'type="range" min="(\d+)" max="(\d+)" value="(\d+)" data-psw-speed', page).groups())
    speeds = topic_rows(SORTS, "⏩")
    assert [int(row["write"]) for row in speeds] == [low, first, high] and "data-psw-play" in page
    assert [row["shows"] for row in speeds] == [f"1/{first // low} 倍", "等倍", f"{high // first} 倍"]


# ── 🎬 動画・GIF工房・📽️ 画像・スライド工房


MODEL = ROOT / ".test-deps/Ironmate/ironlib/studio_model.cjs"
ARCHIFY = ROOT / ".test-deps/MAKIMONO/tools/build/browser-modules/archify.mjs"
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="Node is needed to run the page's own functions")


def parse(text: str):
    return json.loads(text) if text.lstrip()[:1] in "{[" else rich_markdown._toon().parse_toon(text)


def taken(tool: str, into: str) -> list[dict]:
    rows = [row for row in example_entries(tool, gathered=False) if row["into"] == into]
    assert rows, into
    return rows


def run_node(script: str, value):
    done = subprocess.run(["node", "-e", script], input=json.dumps(value), capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def between(source: str, start: str, end: str) -> str:
    """A piece of a page's module, from ``start`` up to ``end``: a rename there fails here."""
    begin = source.index(start)
    return source[begin:source.index(end, begin)]


# ---- 🎬 動画・GIF工房 ------------------------------------------------------------------------------------------------

def scenes(text: str) -> list[dict]:
    return rich_markdown.motion(text, draw=lambda body: rich_markdown.render_fragment(body, build_time={}))


def test_motion_manuscripts_become_scenes_with_the_frames_and_times_they_say() -> None:
    drawn = {}
    for row in taken("motion", "#motion-script"):
        if "speed:" in row["write"]:
            with pytest.raises(ValueError, match="appearance and tracks"):
                rich_markdown.motion_look(row["write"])
            continue
        rich_markdown.motion_look(row["write"])
        for scene in scenes(row["write"]):
            drawn[scene["caption"]] = (scene["ms"], len(scene["frames"]), len(scene["mocks"]))
    assert drawn == {
        "予告編": (1200, 0, 0), "長さは文字数から": (None, 0, 0), "東か|西か": (800, 0, 0), "": (None, 0, 0),
        "大きな字幕": (1500, 0, 0), "太い字幕": (1500, 0, 0), "好きな季節": (3000, 2, 0),
        "坂をのぼる線": (2400, 1, 0), "ふりこ": (1600, 1, 0), "写真がふえる": (2000, 0, 2), "予約の画面": (1800, 0, 1),
        "夜明け": (900, 1, 0), "朝になる": (1800, 2, 0)}


def test_the_table_of_figures_that_become_frames_is_what_the_catalogue_s_figures_do() -> None:
    """🎞 Each figure the catalogue shows, drawn as a scene: the ones that give a picture are the ones the table names."""
    table = {name for line in example_section("motion").splitlines() if line.startswith("| ") and "🎞" in line
             for name in re.findall(r"`([a-z-]+)`", line)}
    listed = rich_markdown.catalogue()
    pictured = set()
    for part in re.split(r"^(?=#{3,4} )", listed, flags=re.M):
        name = re.match(r"### `([a-z0-9-]+)`", part)
        fence = re.search(r"^```toon\n.*?^```$", part, re.S | re.M)
        if not name or not fence:
            continue
        try:
            drawn = scenes("# 図\n\n" + fence[0])
        except ValueError as error:   # ⛰️ a 3D figure needs a page of its own: no scene draws it
            assert "3D" in str(error)
            continue
        if any(one["frames"] or one["mocks"] for one in drawn):
            pictured.add(name[1])
    assert table == pictured


def test_motion_native_track_defaults_are_the_actual_shared_appearance_projection() -> None:
    from pswlib.element_appearance import TRACK_COLORS

    rows = rich_markdown.app_data(rich_markdown.read(motion_lab.MANUSCRIPT), "motion")["trackDefaults"]
    colors, sizes = motion_lab.video_track_defaults(rows)
    assert rows == [
        {"id": "speech", "palette": 0, "size": 36},
        {"id": "sfx", "palette": 2, "size": None},
        {"id": "gif", "palette": 1, "size": None},
    ]
    assert colors == motion_lab.VIDEO_TRACK_COLORS == {"speech": TRACK_COLORS[0], "sfx": TRACK_COLORS[2], "gif": TRACK_COLORS[1]}
    assert sizes == motion_lab.VIDEO_TRACK_SIZES == {"speech": 36}
    module = motion_lab.studio_js()
    assert f"const VIDEO_TRACK_COLORS = {json.dumps(colors)}, VIDEO_TRACK_SIZES = {json.dumps(sizes)};" in module
    changed = [{**row, "palette": 3, "size": 48} if row["id"] == "speech" else row for row in rows]
    assert motion_lab.video_track_defaults(changed) == ({**colors, "speech": TRACK_COLORS[3]}, {"speech": 48})
    for invalid in (None, rows[:-1], rows[::-1], [rows[0], rows[0], rows[2]],
                    [{**rows[0], "palette": True}, *rows[1:]], [{**rows[0], "palette": len(TRACK_COLORS)}, *rows[1:]],
                    [{**rows[0], "size": False}, *rows[1:]], [{**rows[0], "size": 97}, *rows[1:]],
                    [{**rows[0], "unknown": 1}, *rows[1:]]):
        with pytest.raises(ValueError):
            motion_lab.video_track_defaults(invalid)


def test_the_video_block_s_examples_set_every_track_and_every_appearance_field() -> None:
    from pswlib import element_appearance

    plans = [parse(row["write"]) for row in taken("motion", "#video-open-plan") if row["write"].startswith("schema:")]
    looks = [rich_markdown.motion_look(row["write"]) for row in taken("motion", "#motion-script") if "speed:" not in row["write"]]
    tracks = [track for look in looks for track in look["tracks"]]
    assert {track["id"] for track in tracks} == set(motion_lab.VIDEO_TRACK_COLORS)
    given = [track["appearance"] for track in tracks] + [look["appearance"] for look in looks]
    given += [part["appearance"] for plan in plans for part in [plan, *plan.get("tracks", [])] if "appearance" in part]
    for look in given:
        element_appearance.explicit_appearance(look)   # refuses what the page would drop
    assert {key for look in given for key in look} == {*element_appearance.DEFAULT_APPEARANCE, "bold", "italic"}


@needs_node
def test_speech_lines_last_what_the_examples_say() -> None:
    page = motion_lab.studio_js()
    lines = between(page, "const estimateSpeechMs", "const visualPlan")
    rows = taken("motion", "#video-speech")
    out = run_node(lines + 'process.stdout.write(JSON.stringify(JSON.parse(require("fs").readFileSync(0,"utf8")).map(textLines)))',
                   [row["write"] for row in rows])
    for row, clips in zip(rows, out, strict=True):
        if row["shows"]:
            clip, = clips
            said = row["shows"].partition("」 ")
            assert (said[2] or said[0]) == f"{clip['duration_ms']} ms", row
            assert not said[2] or said[0] == "「" + clip["text"]
        else:
            assert [(clip["text"], clip["duration_ms"]) for clip in clips] == [
                ("朝の放送です。", 1500), ("今日は晴れ、風はおだやかです。", 1350), ("体操は校庭で行います。", 2500)]


@needs_node
def test_a_line_lasts_until_its_voice_ends_and_carries_what_is_shown_over_it() -> None:
    """🗣️ With drawn lengths and voices: no line of a track starts before the line above it has been said, no written length is cut,
    the pictures and marks cut where the lines cut still do, and a 💿 starts where it did in its line."""
    import random

    page = motion_lab.studio_js()
    script = ('const mediaDurationUs = tracks => tracks.reduce((end, track) => track.clips.reduce((last, clip) => Math.max(last, clip.start_us + clip.duration_us), end), 0);'
              + between(page, "const extraKind", "const trackLabel")
              + between(page, "const defaultSpeechVoice", "const voiceLabel")
              + between(motion_lab.SPEECH_MJS, "export function voiceRecipe", "/** An explicit synthesis").replace("export ", "")
              + between(page, "const voiceForPlan", "const sfxPlan")
              + 'const durations = new Map(); const narrationAssets = {durationOf: recipe => durations.get(voiceAssetKey(recipe)) ?? 0};'
              'process.stdout.write(JSON.stringify(JSON.parse(require("fs").readFileSync(0,"utf8")).map(({voices, plan}) => {'
              'durations.clear(); for (const [text, us] of voices) durations.set(voiceAssetKey(voiceRecipe(defaultSpeechVoice,text)), us); return voicedPlan(plan); })))')
    draw = random.Random(20261229)
    span = lambda: draw.randint(40, 4000) * 1000   # noqa: E731

    def lane(name, spans):
        starts = [sum(spans[:index]) for index in range(len(spans))]
        return [{"id": f"{name}-{index}", "text": f"{name}-{index}", "start_us": start, "duration_us": length}
                for index, (start, length) in enumerate(zip(starts, spans))]

    cases = []
    for _ in range(40):
        speech, second = lane("speech", [span() for _ in range(4)]), lane("narration-1", [span() for _ in range(3)])
        clips = {"speech": speech, "sfx": [{**clip, "duration_us": 500000} for clip in speech], "gif": [dict(clip) for clip in speech],
                 "narration-1": second, "annotation-1": [dict(speech[1])]}
        cases.append({"voices": [[clip["text"], draw.randint(700, 6000) * 1000] for clip in [*speech, *second]],
                      "plan": {"speech": speech, "sfx": clips["sfx"], "visuals": clips["gif"], "tracks": [{"id": key, "clips": rows} for key, rows in clips.items()],
                               "text_tracks": [{"id": key, "clips": clips[key]} for key in ("narration-1", "annotation-1")]}})
    silent = {**cases[0], "voices": []}
    end = lambda clip: clip["start_us"] + clip["duration_us"]   # noqa: E731
    for case, heard in zip([*cases, silent], run_node(script, [*cases, silent]), strict=True):
        voices, plan = dict(case["voices"]), case["plan"]
        for name, lines in (("speech", heard["speech"]), ("narration-1", heard["text_tracks"][0]["clips"])):
            written = plan["speech"] if name == "speech" else plan["text_tracks"][0]["clips"]
            for index, (clip, was) in enumerate(zip(lines, written, strict=True)):
                assert clip["duration_us"] >= max(voices.get(clip["text"], 0), was["duration_us"]) - 1   # whole microseconds
                assert clip["start_us"] == (end(lines[index - 1]) if index else 0)
        cut = [(clip["start_us"], end(clip)) for clip in heard["speech"]]
        assert [(clip["start_us"], end(clip)) for clip in heard["visuals"]] == cut
        assert [(clip["start_us"], clip["duration_us"]) for clip in heard["sfx"]] == [(start, 500000) for start, _ in cut]
        assert [(clip["start_us"], end(clip)) for clip in heard["text_tracks"][1]["clips"]] == [cut[1]]
        assert {track["id"]: track["clips"] for track in heard["tracks"]}["speech"] == heard["speech"]
        assert heard["duration_us"] >= cut[-1][1]
        if not voices:
            assert heard["speech"] == plan["speech"]


@needs_node
def test_plans_open_or_are_refused_by_the_page_s_own_check() -> None:
    page = motion_lab.studio_js()
    check = between(page, "    if (plan?.schema !==", "    stopPlayback();\n    if (state.source)")
    script = (between(page, "const extraKind", "const trackLabel") + between(page, "const MARKS", "const addMarkFields")
              + between(page, "const defaultSpeechVoice", "const voiceLabel")
              + 'const ensureSpeechVoices = async () => speechVoices;'  # the real catalogue and choice path are separately exercised in Chromium
              + "const read = async plan => {" + check
              + 'return {speech, kinds: savedTracks.map(row => extraKind(row.id))}};'
              'Promise.all(JSON.parse(require("fs").readFileSync(0,"utf8")).map(async plan => { try { return await read(plan) } catch (error) { return {error: error.message} } }))'
              '.then(rows => process.stdout.write(JSON.stringify({rows, marks: MARKS, fields: Object.keys(markFields)})))')
    rows = [(row, parse(row["write"])) for row in taken("motion", "#video-open-plan")]
    plans = [(row, plan) for row, plan in rows if "diagram" not in plan and "diagram_type" not in plan]
    out = run_node(script, [plan for _, plan in plans])
    kinds, marks = set(), []
    for (row, plan), read in zip(plans, out["rows"], strict=True):
        assert ("error" in read) == bool(row["shows"]), (row, read)
        if row["shows"]:
            assert row["shows"] == motion_lab.WORDS["unreadable_plan"]
            continue
        assert read["speech"].splitlines() == [f"{clip['text']}|{clip['duration_us'] // 1000}" for clip in plan["speech"]]
        kinds |= set(read["kinds"])
        marks += [track["annotation"] for track in plan.get("text_tracks", ()) if "annotation" in track]
    assert kinds == set(re.search(r"\^\(([a-z|]+)\)-", page)[1].split("|"))   # extraKind's own list
    assert {mark["mark"] for mark in marks} == set(out["marks"])
    assert all(set(mark) == {"mark", *out["fields"]} for mark in marks)
    read = set(re.findall(r"\bplan\??\.(\w+)", between(page, "const openVideoPlan=async input=>{", "\nplanInput.addEventListener")))
    assert read - {"diagram_type", "diagram"} | {"appearance", "tracks"} <= {key for _, plan in plans for key in plan}


def test_the_diagrams_are_every_kind_the_viewer_draws() -> None:
    """🗺️ The viewer itself is built when the site is staged; here, the kinds it compiles and the Story's two versions."""
    rows = [parse(row["write"]) for row in taken("motion", "#video-open-plan") if "diagram_type" in row["write"]]
    shown = [row["diagram_type"] for row in rows if "diagram_type" in row]
    stories = [row for row in rows if "story" in row]
    assert sorted(row["story"]["version"] for row in stories) == [1, 2]
    for row in stories:
        nodes = {node["id"] for node in row["diagram"]["nodes"]}
        assert {point["anchor"] for scene in row["story"].get("scenes", ()) for point in scene["points"]} <= nodes
        assert {name for shot in row["story"].get("shots", ()) for name in shot["nodes"]} <= nodes
    assert {shot["preset"] for row in stories for shot in row["story"].get("shots", ())} == {"establish", "follow", "inspect", "resolve"}
    if not ARCHIFY.is_file():
        pytest.skip("MAKIMONO's checkout is not here")
    source = ARCHIFY.read_text(encoding="utf-8")
    kinds = set(re.findall(r"(\w+): compile\w+", source)) | set(re.findall(r"type === '(\w+)'\) return", source))
    kinds |= set(re.findall(r"'(\w+)'", re.search(r"!\[(.*?)\]\.includes\(type\)", source)[1]))
    assert len(kinds) == 10 and sorted(shown) == sorted(kinds)


def test_every_choice_of_the_gif_maker_is_an_example() -> None:
    from pswlib import gif

    page = gif.gif_maker_html(id="gif", filename="motion.gif", delay=1000, text_labels=True)
    selects = dict(re.findall(r'<select id="([^"]+)"[^>]*>(.*?)</select>', page, re.S))
    assert selects
    for name, inside in selects.items():
        assert [(row["write"], row["shows"]) for row in taken("motion", "#" + name)] == re.findall(r'<option value="([^"]*)"[^>]*>([^<]*)<', inside)
    hold = re.search(r'id="video-hold-ms"[^>]*', motion_lab.EDITOR_HTML)[0]
    assert {row["write"] for row in taken("motion", "#video-hold-ms")} == {re.search(rf'{key}="(\d+)"', hold)[1] for key in ("value", "min", "max")}
    limit = int(re.search(r'id="gif-pointer-label"[^>]*maxlength="(\d+)"', page)[1])
    assert all(len(row["write"]) <= limit for row in taken("motion", "#gif-pointer-label"))


def test_motion_examples_go_to_fields_the_page_has() -> None:
    from pswlib import gif

    ids = set(re.findall(r'id="([^"]+)"', motion_lab.EDITOR_HTML + gif.gif_maker_html(id="gif", filename="motion.gif", delay=1000, text_labels=True)))
    for row in example_entries("motion", gathered=False):
        assert row["into"].removeprefix("#") in ids and (not row["run"] or row["run"].removeprefix("#") in ids), row


# ---- 📽️ 画像・スライド工房 -------------------------------------------------------------------------------------------

OPEN = "[data-ui-file=open]"


def deck_of(value) -> dict:
    """What 📂 does with an opened file: one scene is a deck of one page."""
    from pswlib import slide_deck, studio

    one = isinstance(value, dict) and value.get("schema") == studio.STUDIO_SCHEMA
    return slide_deck.slide_deck_validate({"schema": slide_deck.SLIDE_DECK_SCHEMA, "slides": [value]} if one else value)


def opened_decks() -> list[dict]:
    return [deck_of(parse(row["write"])) for row in taken("slide-studio", OPEN) if not row["shows"]]


def test_slides_open_and_the_refused_ones_say_why() -> None:
    from pswlib import studio

    for deck in opened_decks():
        for scene in deck["slides"]:
            assert studio.studio_render(scene).startswith("<svg")
    refused = [row for row in taken("slide-studio", OPEN) if row["shows"]]
    assert refused
    for row in refused:
        with pytest.raises(studio.StudioError) as error:
            deck_of(parse(row["write"]))
        assert str(error.value) == row["shows"], row


def test_layers_show_every_kind_field_and_choice() -> None:
    from pswlib import studio, workbench

    layers = [layer for deck in opened_decks() for scene in deck["slides"] for layer in scene["layers"]]
    assert {layer["kind"] for layer in layers} == set(studio.STUDIO_KINDS)
    # 🔑 every field the checker and the drawing read of a layer, taken from their source
    source = inspect.getsource(studio)
    fields = {name for found in re.findall(r'\b(?:layer|l)(?:\.get\(|\[)"(\w+)"|_stu_(?:get|defined)\((?:layer|l), "(\w+)"\)|"(\w+)" in (?:layer|l)\b', source)
              for name in found if name}
    assert {"crop", "palette", "headStyle", "minute"} <= fields
    assert not fields - {key for layer in layers for key in layer}
    assert {layer["font"] for layer in layers if "font" in layer} == set(studio.STUDIO_FONTS)
    for key, _, kind, options in workbench._WORKBENCH_INSPECTOR_CHOICES:
        assert {layer[key] for layer in layers if layer["kind"] == kind and key in layer} == {value for value, _ in options}, key


def test_the_file_formats_the_studio_opens_each_have_an_example() -> None:
    from pswlib import workbench

    named = {row["file"].rpartition(".")[2] for row in example_entries("slide-studio") if row["file"]}
    accepts = {kind: set(re.findall(r"\.(\w+)", accept)) for kind, accept in workbench._WORKBENCH_CHOOSERS.items()}
    assert accepts["open"] <= named and accepts["markdown"] & named
    page = workbench.workbench_parts(design=True)["slides-toolbar"] + inspect.getsource(workbench.workbench_slides_html) + workbench.workbench_library_html() + inspect.getsource(workbench)
    for row in example_entries("slide-studio"):
        if row["into"].startswith("[data-ui-file="):
            assert f'data-ui-file="{row["into"][14:-1]}"' in page
        elif row["into"]:
            assert f'id="{row["into"][1:]}"' in page
        assert row["run"] in ("", "#slides-paste-form button[value=apply]")
    assert 'id="slides-paste-form"' in page and 'type="submit" value="apply"' in page


@needs_node
@pytest.mark.skipif(not MODEL.is_file(), reason="Ironmate's checkout is not here")
def test_markdown_base64_and_clock_times_are_read_by_the_page_s_own_functions() -> None:
    from pswlib import workbench

    page = workbench._WORKBENCH_SLIDES_JS
    core = between(workbench.workbench_static_assets()["studio.js"].decode(), "globalThis.StudioCore = ", "const WorkbenchPixelGrid = ")
    script = (core + f"const C = globalThis.StudioCore, {{slides: D, splitMarkdownSlides}} = require({json.dumps(str(MODEL))});"
              "let serial = 0, made; const uid = kind => kind + ++serial, replaceDeck = next => { made = D.validate(next); };"
              + between(page, "const blank =", "let deck =") + between(page, "function fit(", "// ✂️") + between(page, "const markdownData", "function replaceDeck")
              + between(page, "function openMarkdown", "async function importClipboard") + between(page, "const clockText", "function startEdit") + """
const asked = JSON.parse(require("fs").readFileSync(0, "utf8")), tried = read => value => { try { return read(value) } catch (error) { return {error: error.message} } };
const pages = text => { openMarkdown(text); return made.slides.map(s => s.layers.map(l => [l.name, l.fontSize, l.text])); };
process.stdout.write(JSON.stringify({
  markdown: asked.markdown.map(tried(pages)),
  paste: asked.paste.map(tried(text => markdownData.test(text.trim()) ? pages(readMarkdownData(text)).length + "枚" : C.imageText(text).mime)),
  clock: asked.clock.map(text => { const l = {hour: 0, minute: 1}; clockSet(l, text); return clockText(l); })}))""")
    markdown, paste = taken("slide-studio", "[data-ui-file=markdown]"), taken("slide-studio", "#slides-paste-text")
    clock = [row for row in taken("slide-studio", "") if not row["language"]]
    out = run_node(script, {"markdown": [row["write"] for row in markdown], "paste": [row["write"] for row in paste], "clock": [row["write"] for row in clock]})
    assert [len(pages) for pages in out["markdown"]] == [2, 3, 1]
    assert out["markdown"][1][0] == [["md-title", 48, "小さい見出しも同じ大きさ"]] and out["markdown"][1][2][1][2].count("---") == 1
    assert out["markdown"][2][0][1] == ["text", 32, "**大事** と [地図](https://example.com) と `code`"]
    assert [row["shows"] for row in paste] == [one["error"] if isinstance(one, dict) else one for one in out["paste"]]
    assert {"image/png", "image/jpeg", "image/webp"} <= {one for one in out["paste"] if isinstance(one, str)}
    assert [row["shows"] for row in clock] == ["変わらない" if time == "00:01" else time for time in out["clock"]]


def test_dot_art_shapes_sizes_effects_palettes_and_grids() -> None:
    from pswlib import pixel_grid

    section = example_section("slide-studio")
    shapes = taken("slide-studio", "#pixel-library")
    assert [row["write"] for row in shapes] == list(pixel_grid.PIXEL_GRID_MASKS)
    for row in shapes:
        least = min(size for size in pixel_grid.PIXEL_GRID_SIZES if size >= pixel_grid.PIXEL_GRID_MASK_BOUNDS[row["write"]][0])
        assert f"（{least} マスから）" in row["note"]
        grid = pixel_grid.pixel_grid_render(row["write"], "C01", "normal", 32)
        assert row["shows"] == f"{grid['width']} × {grid['height']} cells · {len(grid['colors'])} colors"
    assert "・".join(f"`{size}`" for size in pixel_grid.PIXEL_GRID_SIZES) in section
    effects = dict(zip(pixel_grid.PIXEL_GRID_EFFECTS, ("通常", "影", "ハイライト", "輪郭"), strict=True))   # 👾 the page's own names
    from pswlib import sources
    editor = sources.js_source("pixel-editor.js")
    assert all(f'{key}: "{word}"' in editor for key, word in effects.items()) and "・".join(effects.values()) in section
    assert re.findall(r"`(C\d\d)`", section) == list(pixel_grid.PIXEL_GRID_PALETTE_LABELS)
    grids = [parse(row["write"]) for row in taken("slide-studio", "#grid-file") if row["language"]]
    assert len(grids) == 2
    for grid in grids:
        assert pixel_grid.pixel_grid_validate(grid) == grid
    assert set(grids[1]) == {*pixel_grid.pixel_grid_header(grids[1]), "pixels", "parts"}


# ── 📍 地図・座標生成工房・🪐 仮想・拡張エリア


def said(rows: list[dict]) -> dict[str, str]:
    return {row["write"]: row["shows"] for row in rows}


# --- 📍 maps ---------------------------------------------------------------------------------------------------------------------

MAPS_JS = r"""
import {readFileSync} from "fs";
import * as c from "./coordinates.js";
import * as r from "./coordinate-route.js";
const {spec, calls} = JSON.parse(readFileSync(0, "utf8")), w = spec.words, places = spec.places,
  landmarks = places.filter(p => spec.landmarks.includes(p.id)), at = text => r.resolveReferencePoint(text, places),
  A = at(spec.point.label), B = at(spec.end.label),
  line = (a, b) => { const l = r.referenceLine(a, b); return r.meters(l.distance_m) + " / " + r.direction(l.bearing, w); };
const run = {
  start: t => [line(at(t), B), at(t).label + "：" + line(at(t), B)],
  end: t => [line(A, at(t))],
  observer: t => { const o = at(t), m = r.referenceOffset(A, B, o);
    return [line(o, B) + "、ずれ " + r.meters(m.cross_m) + " / " + w[Math.abs(m.cross_m) < .001 ? "on" : m.cross_m > 0 ? "left" : "right"] + " / " + w[m.position]]; },
  corridor: t => [!Number(t) ? w.none : r.corridorLandmarks(A, B, landmarks, Number(t)).map(p => p.label + " (" + r.meters(p.cross_m) + ")").join("、") || w.no_match],
  url: t => { const p = c.tryParseMapsUrl(t); if (!p) throw new Error("bad_url"); return [c.coordinateText(...p)]; },
  lat: t => [c.toDms(c.parseCoordinate(t, "0")[0], true)],
  lon: t => [c.toDms(c.parseCoordinate("0", t)[1], false)],
  area: t => [c.toleranceArea(A.lat, A.lon, Number(t)).radius_m],
  zoom: t => [c.xyzTile(A.lat, A.lon, Number(t)).path],
  link: t => { const q = new URL(t).searchParams, [lat, lon] = c.parseCoordinate(q.get("lat"), q.get("lon"));
    return [{lat, lon, label: q.get("name") ?? "", radius_m: Number(q.get("radius_m") ?? 100)}]; },
  make: p => [c.pointLink(p, "https://myon-bioinformatics.github.io/tools/", "maps")],
};
process.stdout.write(JSON.stringify(calls.map(([name, text]) => { try { return run[name](text); } catch (e) { return {error: e.message}; } })));
"""


@pytest.fixture(scope="module")
def in_node(tmp_path_factory):
    """📍 The page's own coordinate modules, run by Node on the page's own spec."""
    folder = tmp_path_factory.mktemp("maps-js")
    (folder / "package.json").write_text('{"type":"module"}', encoding="utf-8")
    (folder / "coordinates.js").write_text(js_source("coordinates.js"), encoding="utf-8")
    (folder / "coordinate-route.js").write_text(coordinate_route.JS + "\nexport {direction, meters};\n", encoding="utf-8")
    (folder / "run.js").write_text(MAPS_JS, encoding="utf-8")
    spec = map_tool.route_spec(world.example_data("cities"))
    spec["words"] = {**coordinate_route.WORDS, **spec["words"]}

    def run(calls):
        done = subprocess.run(["node", str(folder / "run.js")], input=json.dumps({"spec": spec, "calls": calls}), capture_output=True,
                              text=True, encoding="utf-8", timeout=30)
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)

    run.words = spec["words"]
    return run


MAP_FIELDS = {"#map-reference-start": "start", "#map-reference-end": "end", "#map-reference-observer": "observer", "[data-route-radius]": "corridor",
              "#map-url": "url", "#map-lat": "lat", "#map-lon": "lon", "#map-radius": "area", "#map-zoom": "zoom"}


def test_every_map_example_gives_what_it_says(in_node) -> None:
    rows = [row for row in example_entries("maps") if not row["language"] and row["into"] in MAP_FIELDS]
    results = in_node([[MAP_FIELDS[row["into"]], row["write"]] for row in rows])
    assert {MAP_FIELDS[row["into"]] for row in rows} == set(MAP_FIELDS.values())
    for row, got in zip(rows, results):
        field, where = MAP_FIELDS[row["into"]], (row["into"], row["write"], got)
        if isinstance(got, dict):   # refused: the words the page answers with
            words = {"url": map_tool.WORDS["bad_url"], "lat": map_tool.WORDS["bad_point"], "lon": map_tool.WORDS["bad_point"]}
            answer = {"area": "❌", "zoom": "❌"}.get(field) or "❌ " + (words.get(field) or in_node.words.get(got["error"]) or in_node.words["degenerate"])
            assert row["shows"] == answer, where
        elif field == "area":
            assert row["shows"] == map_tool.WORDS["radius"].replace("{n}", f"{got[0]:g}"), where
        else:
            assert row["shows"] in got, where


def test_the_map_url_examples_read_alike_in_python_and_use_every_form(in_node) -> None:
    """🔗 Each form the reader knows (``ll=``, ``q=`` and ``query=``, a pin, ``@``) is the one that reads at least one example."""
    rows = [row for row in example_entries("maps") if row["into"] == "#map-url"]
    used = set()
    for row in rows:
        point = coordinates.try_parse_maps_url(row["write"])
        assert (point is None) == row["shows"].startswith("❌"), row
        if point:
            assert coordinates.coordinate_text(*point) == row["shows"], row
            text = row["write"].translate(coordinates._COORD_FULLWIDTH).replace("+", " ")
            for _ in range(3):
                text = coordinates._percent_decode(text)
            used.add(next(number for number, form in enumerate(coordinates._MAPS_PATTERNS) if form.search(text)))
    assert used == set(range(len(coordinates._MAPS_PATTERNS)))
    names = re.search(r"\(\?:([a-z|]+)\)=", coordinates._MAPS_PATTERNS[1].pattern)[1].split("|")
    assert all(any(re.search(rf"[?&#]{name}=", row["write"]) for row in rows if not row["shows"].startswith("❌")) for name in names)
    assert sum(row["shows"].startswith("❌") for row in rows) >= 3


def test_every_field_and_place_of_the_map_tool_has_an_example() -> None:
    parts = coordinates.coordinate_route_html(map_tool.route_spec(world.example_data("cities"))) + coordinates.coordinates_html(map_tool.map_spec())
    rows = [row for row in example_entries("maps") if not row["language"]]
    into = {row["into"] for row in rows}
    for tag in re.findall(r"<(?:input|select)\b[^>]*>", parts):
        if 'type="radio"' in tag or "data-route-pick" in tag:   # the ranges are in the links below; the landmark list is what 表示 found
            continue
        name = re.search(r' id="([^"]+)"', tag)
        assert (name and "#" + name[1] in into) or any(key.strip("[]") in tag for key in into if key.startswith("[")), tag
    for place in map_tool.PLACES:
        assert place["label"] in said([row for row in rows if row["into"] == "#map-reference-start"])
        assert said([row for row in rows if row["into"] == "#map-place"])[place["id"]] == f'{place["label"]}：{coordinates.coordinate_text(place["lat"], place["lon"])}'
    for select in re.findall(r"<select\b[^>]*data-route-radius[^>]*>.*?</select>", parts, re.S):
        assert re.findall(r'value="(\d+)"', select) == [row["write"] for row in rows if row["into"] == "[data-route-radius]"]
    assert all(len(row["write"]) <= 80 for row in rows if row["into"] == "#map-name")
    ranges = {int(value) for value in re.findall(r'name="map-preset" value="(\d+)"', parts)}
    linked = {int(found[1]) for row in rows if not row["into"] and (found := re.search(r"radius_m=(\d+)", row["write"]))}
    assert ranges < linked   # and one of its own (自由指定)


def test_the_map_links_open_the_point_they_say(in_node) -> None:
    rows = [row for row in example_entries("maps") if not row["language"] and not row["into"]]
    points = in_node([["link", row["write"]] for row in rows])
    for row, point in zip(rows, points):
        assert row["write"].endswith("#maps"), row
        if isinstance(point, dict):
            assert row["shows"] == "❌ " + map_tool.WORDS["bad_point"], row
            continue
        point = point[0]
        radius = map_tool.WORDS["radius"].replace("{n}", str(point["radius_m"])) if point["radius_m"] else map_tool.WORDS["point_only"]
        assert row["shows"] == "、".join(filter(None, [point["label"], coordinates.coordinate_text(point["lat"], point["lon"]), radius])), row
        if row["title"].startswith("🔗"):   # as 地点リンクをコピー writes it
            assert in_node([["make", point]]) == [[row["write"]]], row


def test_the_map_manuscript_examples_are_taken_by_the_page() -> None:
    """✍️ Put over the page's own ``app: maps``, each still makes both parts of the page; every list of that manuscript has one."""
    toon, own, seen = rich_markdown._toon(), rich_markdown.read(map_tool.MANUSCRIPT), set()
    data = rich_markdown.app_data(own, "maps")
    ui = __import__("pysaiyanweboo")
    for entry in (entry for entry in example_entries("maps") if entry["language"]):
        first, _, body = entry["write"].partition("\n")
        assert first == "app: maps"
        given = toon.parse_toon(body)
        seen |= set(given)
        whole = {key: {**value, **given.get(key, {})} if isinstance(value, dict) else given.get(key, value) for key, value in data.items()}
        text = re.sub(r"```toon\napp: maps\n.*?```", lambda _: f"```toon\napp: maps\n{toon.dump_toon(whole).rstrip()}\n```", own, count=1, flags=re.S)
        _, words, places, _, route = map_tool.manuscript(text)
        assert coordinates.coordinates_validate({"places": places, "words": words})["places"]
        point, end = ({key: place[key] for key in ("label", "lat", "lon")} for place in (places[0], places[-1]))
        assert coordinates.coordinate_route_html({"id": "map", "point": point, "end": end, "places": places, "words": {k: v for k, v in route.items() if k != "legacy"}})
        layout = rich_markdown.app_layout(text, "maps", "workspace")
        rich_markdown.app_design(ui, text, "maps", layout["workspace"], **map_tool.DESIGN_VOCABULARY)
        assert all(value in json.dumps(whole, ensure_ascii=False) for value in map(str, given))
    assert {key for key, value in data.items() if isinstance(value, list)} - {"layout"} <= seen and "route" in seen


# --- 🪐 worlds -------------------------------------------------------------------------------------------------------------------

def world_cards() -> list[list[str]]:
    """The manuscripts of the section, a list for each ``:::samples`` (the first holds the village the others are added to)."""
    return [[body for _, language, body in rich_markdown.FENCE.findall(part) if language.strip() == "markdown"]
            for part in re.findall(r"^:::samples .*?^:::$", example_section("worlds"), re.S | re.M)]


def with_village(cards: list[str]) -> dict:
    """🌱 The village with ``cards`` added: a card with a ``#`` takes the place of its ``world:``, any other is ``##`` sections."""
    village, floors = re.split(r"^(?=## )", world_cards()[0][0], maxsplit=1, flags=re.M)
    head = next((card for card in cards if card.startswith("# ")), village)
    return world.world_manuscript("\n\n".join([head, floors, *(card for card in cards if not card.startswith("# "))]))


@functools.cache
def world_specs() -> tuple[dict, ...]:
    """Every manuscript example as a world, checked: on the village alone, else after the first cards of its own row."""
    first, *groups, _last = world_cards()
    specs = [world.world_manuscript(card) for card in first]
    for cards in groups:
        for number, card in enumerate(cards):
            errors = []
            for before in range(number + 1):
                try:
                    spec = with_village([*cards[:before], card])
                    world.world_validate(json.loads(json.dumps(spec)))
                    break
                except ValueError as error:
                    errors.append(str(error))
            else:
                raise AssertionError((card, errors))
            specs.append(spec)
    return tuple(specs)


def test_every_world_manuscript_is_taken_and_drawn() -> None:
    specs = world_specs()
    assert len(specs) == sum(map(len, world_cards())) - len(world_cards()[-1])
    for spec in specs:
        checked = world.world_validate(spec)
        assert world.world_html(checked)
        for floor in checked["floors"]:   # nobody stands where the player cannot go
            if floor.get("tile") and floor["player"]:
                tile = floor["tile"]
                reach = world.world_reach(world.world_blocked(floor["width"], floor["height"], tile, floor["props"]),
                                          (floor["player"]["x"] // tile, floor["player"]["y"] // tile))
                for spot in floor["spots"]:   # on a tile to walk to, or (a blackboard, a sign) beside one
                    x, y = spot["x"] // tile, spot["y"] // tile
                    assert any((x + dx, y + dy) in reach for dx in (-1, 0, 1) for dy in (-1, 0, 1)), (floor["id"], spot["id"])
    lessons, words = world_cards()[-1]
    assert world.school_lessons(lessons) and world.world_text(words)


def strings(node) -> list[str]:
    return [one.value for one in ast.walk(node) if isinstance(one, ast.Constant) and isinstance(one.value, str)]


@functools.cache
def checked_words() -> tuple[tuple[frozenset, ...], tuple[frozenset, ...]]:
    """🔎 What world.py's own checks name, read from them: the keys a part may hold (the sets a part's keys are compared with, and a
    detective node's, which are asked for one by one) and the values a key may take (``x not in (…)``)."""
    keys, values = [], []
    skip = {"start_cell", "effect"}   # worked out by the check itself: a manuscript does not write them
    checks = {"_expand_floor", "place_floor"}
    for function in ast.parse(inspect.getsource(world)).body:
        if not isinstance(function, ast.FunctionDef) or not (function.name in checks or re.search(r"validate$|^_world_(gauge|quests|badges|quizzes|item|talk|quiz|link)$", function.name)):
            continue
        listed = set()
        for node in ast.walk(function):
            if isinstance(node, ast.Compare) and isinstance(node.ops[0], (ast.In, ast.NotIn)) and isinstance(node.comparators[0], (ast.Tuple, ast.Set)):
                listed.add(id(node.comparators[0]))
                values.append(frozenset(strings(node.comparators[0])))
            if isinstance(node, ast.Compare) and isinstance(node.ops[0], ast.LtE):
                listed.add(id(node.left))   # the ones it must hold, all in the set beside it
        for node in ast.walk(function):
            if isinstance(node, ast.Set) and id(node) not in listed and len(strings(node)) > 1:
                keys.append(frozenset(strings(node)) - skip)
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("keys", "kinds") and strings(node.value):
                keys.append(frozenset(strings(node.value)))
        if function.name == "detective_validate":
            keys.append(frozenset(node.args[0].value for node in ast.walk(function) if isinstance(node, ast.Call)
                                  and isinstance(node.func, ast.Attribute) and node.func.attr == "get" and getattr(node.func.value, "id", "") == "nd"))
    keys += [frozenset(world._PLACE_KEYS), frozenset(world._PLACE_POINT_KEYS), frozenset(world._WORLD_TOOL_KEYS)]
    return tuple(keys), tuple(value for value in values if value != {"x", "y"})   # x and y: a node's own keys, worked out from tx and ty


def held(value) -> list[dict]:
    if isinstance(value, dict):
        return [value, *(one for inner in value.values() for one in held(inner))]
    return [one for inner in value for one in held(inner)] if isinstance(value, list) else []


def test_every_key_a_world_may_hold_is_in_an_example() -> None:
    """🔑 A key added to a check without an example fails here: it must be written in a part that holds no key the check refuses."""
    keys, _ = checked_words()
    beside = {"land", "classroom", "place", "reward_gold", "reward_medals", "floor", "spots", "href", "links", "body", *world._WORLD_TOOL_KEYS}
    parts = [set(part) for spec in world_specs() for part in held(spec)]
    assert len(keys) > 40
    for names in keys:
        written = {key for part in parts if part <= names | beside for key in part}
        assert not names - written, (sorted(names - written), sorted(names))


def row_world(line: str) -> dict:
    """One ``key: value`` line, in the smallest world that has a place for it."""
    key, value = line.split(": ", 1)
    value = value.strip('"')
    spec, floor = {"schema": world.WORLD_SCHEMA, "id": "t"}, {"id": "f", "label": "f", "land": {}}
    spot = {"id": "a", "x": 48, "y": 48, "label": "a"}
    if key in ("names", "move"):
        spec[key] = value
    elif key == "slot":
        spec["tools"] = {"💡": {"body": "a", "slot": value}}
    elif key == "theme":
        floor["land"] = {"theme": value}
    elif key in ("sign", "mark"):
        floor["spots"] = [{**spot, key: value}]
    elif key == "glyphs":
        spec["board"] = {"items": [{"text": "a", "gauge": {"from": "09:00", "to": "10:00", "glyphs": value}}]}
    elif key == "item_type":
        spec["rpg"] = {"loot": {"f-town": {"kind": "drop", "item_type": value}}}
    elif key == "kind" and value in world.WORLD_ITEM_KINDS:
        floor["spots"], spec["education"] = [{**spot, "item": {"emoji": "🔑", "label": "a", "kind": value}}], {"floors": ["f"]}
    else:
        assert key == "kind", line
        floor = {"id": "f", "label": "f", "width": 64, "height": 64, "tile": 32, "props": [{"kind": value, "x": 0, "y": 0, "w": 32, "h": 32}], "spots": [spot]}
    return {**spec, "floors": [floor]}


def value_rows() -> list[dict]:
    return [row for row in example_entries("worlds") if not row["language"] and not row["into"] and re.match(r"[a-z_]+: ", row["write"])]


def test_every_value_line_is_taken_and_shows_what_the_world_draws() -> None:
    for row in value_rows():
        spec, (key, value) = row_world(row["write"]), row["write"].split(": ", 1)
        if row["shows"].startswith("❌"):
            with pytest.raises(ValueError) as refused:
                world.world_validate(spec)
            assert row["shows"] == f"❌ {refused.value}"
            continue
        world.world_validate(spec)
        shows = ""
        if key == "theme":
            shows = world.LAND_THEMES[value]["label"]
        elif key == "glyphs":
            shows = world.gauge_cells(3, 5, world.GAUGE_GLYPHS[value])
        elif key == "kind" and value in world.WORLD_PROPS:
            glyph = world.WORLD_LOOK.get(value, ("", "", False))[1]
            shows = f"{glyph} {'通れない' if world.WORLD_PROPS[value] else '歩ける'}".strip()
        assert row["shows"] == shows, row


def test_every_value_a_world_may_hold_is_in_an_example() -> None:
    rows = [row["write"].split(": ", 1)[1] for row in value_rows() if not row["shows"].startswith("❌")]
    written = {value for spec in world_specs() for part in held(spec) for value in part.values() if isinstance(value, str)} | set(rows)
    listed = [world.WORLD_PROPS, world.LAND_THEMES, world.WORLD_SIGNS, world.WORLD_NAMES, world.GAUGE_GLYPHS, world.WORLD_ITEM_KINDS,
              world.RPG_LOOT_KINDS, world.RPG_ITEM_TYPES, world.RPG_QUEST_KINDS, world.RPG_SKILL_KINDS,
              world.RESCUE_NODE_KINDS, world.RESCUE_ITEM_TYPES, world.RESCUE_QUEST_KINDS, world.RESCUE_JET_KINDS,
              world.DETECTIVE_NODE_KINDS, world.DETECTIVE_ITEM_TYPES, world.DETECTIVE_QUEST_KINDS, world.DETECTIVE_TACTIC_KINDS]
    for names in listed + list(checked_words()[1]):
        assert not set(names) - written, sorted(set(names) - written)
    for kinds, game in ((world.RPG_QUEST_KINDS, "rpg"), (world.RESCUE_QUEST_KINDS, "rescue"), (world.DETECTIVE_QUEST_KINDS, "detective")):
        assert any({quest["kind"] for quest in spec.get(game, {}).get("quests", [])} == set(kinds) for spec in world_specs()), game


def test_what_a_player_writes_is_what_the_world_takes() -> None:
    rows, fields = [row for row in example_entries("worlds") if not row["language"]], {}
    for row in rows:
        fields.setdefault(row["into"], []).append(row)
    village = world.world_validate(world.example_data("overworld"))
    page = world.world_html(village)
    for row in fields[".ui-world-pick-form [name=emoji]"]:
        if row["shows"]:
            assert row["shows"] == "❌ " + world.WORLD_TEXT["invalid"][0]
            with pytest.raises(ValueError):
                world._world_avatar(row["write"])
        else:
            assert world._world_avatar(row["write"]) == row["write"]
    first = village["floors"][0]
    for axis, size in (("x", first["width"]), ("y", first["height"])):
        for row in fields[f".ui-world-walk [name={axis}]"]:
            assert (0 <= float(row["write"]) <= size) == (row["shows"] != "❌"), row
            assert not re.search(r"\d{3}$", row["note"]) or row["note"].endswith(str(size)), row
    lift = {value: html.unescape(label) for value, label in re.findall(r'value="([^"]*)">([^<]*)', world_shell.lift_options(world_shell.places(world), "overworld"))}
    assert said(fields[".ui-world-goto"]) == lift
    names = re.search(r"<select data-names-pick.*?</select>", page, re.S)[0]
    assert [row["write"] for row in fields["[data-names-pick]"]] == re.findall(r'value="([^"]+)"', names)
    for into, tag in (("[data-alpha]", r"<input[^>]*data-alpha[^>]*>"), (".ui-world-zoom [name=zoom]", r'<input[^>]*name="zoom"[^>]*>')):
        given = {key: float(value) for key, value in re.findall(r'(min|max|value)="([^"]+)"', re.search(tag, page)[0])}
        values = [float(row["write"]) for row in fields[into]]
        assert all(given["min"] <= value <= given["max"] for value in values) and {given["max"], given["value"]} <= set(values)


def test_the_world_links_and_spells_are_read() -> None:
    rows = [row for row in example_entries("worlds") if not row["language"] and not row["into"]]
    places = {world.spot_fragment(name, spot["id"]): spot["label"] for name in ("overworld", "school", "nagoya", "cities")
              for floor in world.world_validate(world.example_data(name))["floors"] for spot in floor["spots"]}
    places |= {route: label for route, (_, label) in world_shell.SPACES.items()}
    links = [row for row in rows if row["write"].startswith("https://")]
    assert links and all(row["shows"] == places[row["write"].split("/tools/#")[1]] for row in links)
    kinds, spells = set(), [row for row in rows if row["title"].startswith("📜")]
    for row in spells:
        got = None
        for kind in ((10,) if row["write"].isdigit() else (64, "kana", 128, 4096)):   # as ⚙️ 🔮 tries them
            try:
                got = save_state(row["write"], kind)
            except ValueError:
                continue
            kinds.add(kind)
            break
        if row["shows"] == "❌":
            assert got is None, row
        else:
            assert got["scope"] == "myon-portfolio"
            assert set(got["📜"]) <= {key for keys in project_pages.spell_keys().values() for key in keys} and row["shows"] == f'📜 {len(got["📜"])}'
    assert kinds == {10, 64, "kana", 128, 4096}


# --- both ------------------------------------------------------------------------------------------------------------------------

def test_where_the_examples_go_is_on_the_pages() -> None:
    maps = coordinates.coordinate_route_html(map_tool.route_spec(world.example_data("cities"))) + coordinates.coordinates_html(map_tool.map_spec())
    pages = {"maps": maps, "worlds": world.world_html(world.example_data("overworld"))}
    for tool, page in pages.items():
        for selector in {row[key] for row in example_entries(tool) for key in ("into", "run")} - {""}:
            for name in re.findall(r"#([a-z-]+)|\.([a-z-]+)|\[([^\]]+)\]", selector):
                want = name[0] and f'id="{name[0]}"' or name[1] or re.sub(r'=(.*)', r'="\1"', name[2])
                assert want in page, (tool, selector, want)


# ── 📄 PDF工房・🧊 3D工房・💬 横断チャット・⚖️ 多角的判断工房


TOON = rich_markdown._toon()


def node(script: str, given):
    run = subprocess.run(["node", "-e", script + ";(async()=>console.log(JSON.stringify(await main(JSON.parse(require('node:fs').readFileSync(0,'utf8'))))))()"],
                         input=json.dumps(given), text=True, capture_output=True, timeout=30)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def cut(text: str, start: str, end: str) -> str:
    """The part of a page's script from ``start`` up to ``end``, each there once from the start on."""
    assert text.count(start) == 1, start
    return text[text.index(start):text.index(end, text.index(start))]


# ── 📄 PDF工房 ──────────────────────────────────────────────────────────────────────────────────────────────

def test_pdf_examples_name_every_form_and_every_field_and_fit_them() -> None:
    entries = example_entries("pdf-studio")
    offered = {"library": "文書事例集・記入フォーム", **{case["id"]: case["label"] for case in rich_markdown.pdf_form_cases()}}
    assert {entry["write"]: entry["shows"] for entry in entries if entry["into"] == "#pdf-studio-case"} == offered
    fields = rich_markdown.document_fields()
    rows = {field["name"]: [entry for entry in entries if entry["into"] == f"#pdf-studio-field-form [name={field['name']}]"] for field in fields}
    for field in fields:   # 🧾 a field added to documentFields needs an example here
        assert rows[field["name"]], field["name"]
        for entry in rows[field["name"]]:
            assert 0 < len(entry["write"]) <= 100 and entry["shows"] in ("", entry["write"])
            assert field["label"] in entry["title"] and ("（必須）" in entry["title"]) == field["required"]
    values = example_entries("pdf-studio", "👤 記入欄")
    width = next(pos for doc in rich_markdown.pdf_form_documents() if doc["id"] == "jusho" for field in doc["fields"] if field["name"] == "address"
                 for pos in field["placements"])
    assert all(len(entry["write"]) <= 100 for entry in values) and len(values[-1]["write"]) * width["size"] > width["width"]   # 🤏 the narrowed one
    assert all(len(entry["write"]) <= 200 for entry in example_entries("pdf-studio", "📝 項目名の修正"))


@needs_node
def test_pdf_toon_examples_open_or_are_refused_as_the_page_does_it() -> None:
    body = cut(rich_markdown.PDF_STUDIO_JS, 'const text = await getText();', "if (picker.value!==selectedBefore")
    helper = cut(rich_markdown.PDF_LOCAL_REVIEW_HELPERS_JS, "const pdfLocalSupplementValid = ", "const pdfLocalSupplementNode = ")
    script = ('const cut=' + json.dumps(helper + rich_markdown.PDF_FRAME_HELPERS_JS + body) + ';const Run=Object.getPrototypeOf(async()=>{}).constructor;'
              'const main=({cases,files,selectedOnly=false,selectedBefore=cases[0].id})=>Promise.all(files.map(async parsed=>{try{return await new Run("config","getText","askToon","selectedOnly","selectedBefore",cut+'
              '"return {id:item.id,edits:[...edits],values:[...values]}")({geometries:cases},async()=>"file",'
              'async(op,text)=>structuredClone(text==="file"?parsed:JSON.parse(text)),selectedOnly,selectedBefore)}catch(error){return error.message}}))')
    cases = [{"id": doc["id"], "toon": json.dumps(doc), "texts": [1]} for doc in rich_markdown.pdf_form_documents()]
    good, bad = example_entries("pdf-studio", "開ける TOON"), example_entries("pdf-studio", "断られる TOON")
    assert {entry["into"] for entry in good + bad} == {"#pdf-studio-text-file"} and all(entry["file"].endswith(".toon") for entry in good + bad)
    results = node(script, {"cases": cases, "files": [TOON.parse_toon(entry["write"]) for entry in good + bad]})
    assert results[0] == {"id": "jusho", "edits": [], "values": [["applicantName", ""], ["address", ""]]}
    said = re.findall(r"「([^」]+)」と出ます", example_section("pdf-studio", gathered=True))
    assert results[len(good):] == said
    errors = set(re.findall(r'throw new Error\("([^"]+)"\)', body))
    assert errors == set(said) | {"TOONは256KBまでです", "編集中の様式IDが一致しません"}
    assert node(script, {"cases": cases, "files": [TOON.parse_toon(good[0]["write"])],
                         "selectedOnly": True, "selectedBefore": cases[-1]["id"]}) == ["編集中の様式IDが一致しません"]
    duplicate = json.loads(cases[0]["toon"])
    page = next(page for page in duplicate["pages"] if page["geometry"].get("texts"))
    page["geometry"]["texts"].append(dict(page["geometry"]["texts"][0]))
    assert node(script, {"cases": cases, "files": [duplicate]}) == ["文字データが一致しません"]


def test_pdf_toon_reading_examples_are_drawn_and_hold_every_key() -> None:
    parts = [TOON.parse_toon(entry["write"]) for entry in example_entries("pdf-studio", "TOON の読み方")]
    geometries, (fields,) = [part["geometry"] for part in parts if "geometry" in part], [part["fields"] for part in parts if "fields" in part]
    for geometry in geometries:
        assert rich_markdown.pdf_geometry_svg(geometry).startswith("<svg")
    doc = {**{key: rich_markdown.pdf_form_documents()[0][key] for key in ("label", "href", "source_sha256")}, "id": "sample", "fields": fields,
           "pages": [{"number": 1, "omitted_drawings": 0, "omitted_images": 0, "geometry": geometries[0]}]}
    drawn = rich_markdown.pdf_geometry_case(doc)["paged"]
    assert "見本 太郎" in drawn and 'writing-mode="vertical-rl"' in drawn
    for key in ("overlays", "texts", "strokes", "rects"):
        assert any(geometry.get(key) for geometry in geometries), key
    said = __import__("inspect").getsource(rich_markdown.pdf_geometry_svg)
    assert {row["kind"] for geometry in geometries for row in geometry.get("overlays", ())} == set(re.findall(r'row\.get\("kind"\) == "([a-z-]+)"', said))
    assert any(line["dash"] for geometry in geometries for line in geometry["strokes"])


def test_pdf_casebook_examples_make_and_refuse_a_form() -> None:
    import pysaiyanweboo  # noqa: F401  (the renderers' provider)

    good, table, bad = [entry["write"] for entry in example_entries("pdf-studio", "原稿と欄")]
    data = TOON.parse_toon(table)
    before = rich_markdown._manifest
    rich_markdown._manifest = lambda: {**before(), **data}
    try:
        fields = rich_markdown.document_fields()
    finally:
        rich_markdown._manifest = before
    assert [field["name"] for field in fields] == list(data["documentFields"]) and [field["name"] for field in fields if field["required"]] == data["requiredFields"]
    draw = functools.partial(rich_markdown.render_fragment, build_time={})
    made = rich_markdown.document_library_template(good, fields, draw)
    assert all(f'data-document-field="{field["name"]}"' in made for field in fields) and made.count('class="markdown-page') == 2
    with pytest.raises(ValueError):
        rich_markdown.document_library_template(bad, fields, draw)


# ── 🧊 3D工房 ───────────────────────────────────────────────────────────────────────────────────────────────

@needs_node
def test_model_examples_are_accepted_or_refused_by_the_editor() -> None:
    _, words, _ = rich_markdown.app_words(rich_markdown.read(model_studio.SOURCE), "model-studio")
    good = example_entries("model-studio", "で書く立体")
    bad = example_entries("model-studio", "断られる立体")
    given = []
    for entry in good + bad:
        assert (entry["into"], entry["run"]) == ("#model-source", "#model-apply")
        text = entry["write"]
        assert text.startswith("{") == (entry["language"] == "json")
        given.append([text, None if text.startswith("{") else TOON.parse_toon(text)])   # 📜 the room's decode() is this reader
    script = ("const words=" + json.dumps(words) + ",limit=256*1024,keys=['type','x','y','z','i','j','k'],read=new Map();"
              "const decodeToon=async text=>read.get(text);" + model_studio.VALIDATE +
              "const main=cases=>{for(const [text,value] of cases)read.set(text,value);"
              "return Promise.all(cases.map(async([text])=>{try{return await mesh(text)}catch(error){return error.message}}))}")
    results = node(script, given)
    meshes = [value or json.loads(text) for text, value in given[:len(good)]]
    assert results[:len(good)] == meshes and results[len(good):] == [words["invalid"]] * len(bad)
    assert words["invalid"].split("。")[0] in example_section("model-studio", gathered=True)
    for name in ("TOON で書く立体", "JSON で書く立体"):
        assert example_entries("model-studio", name)
    closed = 0
    for model in meshes:   # 🧭 every closed solid is wound outward: each edge once each way, and a positive volume
        points, faces = list(zip(model["x"], model["y"], model["z"])), list(zip(model["i"], model["j"], model["k"]))
        assert {n for face in faces for n in face} == set(range(len(points)))
        edges = [(face[n], face[(n + 1) % 3]) for face in faces for n in range(3)]
        assert len(set(edges)) == len(edges) or len(faces) < 4
        if len(faces) < 4:
            continue
        closed += 1
        assert {(b, a) for a, b in edges} == set(edges)
        assert sum(a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])
                   for a, b, c in (tuple(points[n] for n in face) for face in faces)) > 0
    assert closed >= 5
    tetrahedron = next(model for model in meshes if len(model["x"]) == 4 and len(model["i"]) == 4)
    corners = list(zip(tetrahedron["x"], tetrahedron["y"], tetrahedron["z"]))
    assert len({sum((p - q) ** 2 for p, q in zip(a, b)) for at, a in enumerate(corners) for b in corners[:at]}) == 1


@needs_node
def test_model_bell_profile_and_workspace_capability() -> None:
    data = rich_markdown.app_data(rich_markdown.read(model_studio.SOURCE), "model-studio")["bell"]
    shape = model_studio.bell_mesh(data["profile"], data["around"])
    assert len(shape["x"]) == len(data["profile"]) * data["around"]
    points, faces = list(zip(shape["x"], shape["y"], shape["z"])), list(zip(shape["i"], shape["j"], shape["k"]))
    edges = [(face[n], face[(n+1)%3]) for face in faces for n in range(3)]
    assert len(set(edges)) == len(edges) and {(b,a) for a,b in edges} == set(edges)
    assert sum(a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])
               for a,b,c in (tuple(points[n] for n in face) for face in faces)) > 0
    assert 0 < sum(x["volume"] for x in data["partials"]) <= .2
    assert all(20 <= x["frequency_hz"] <= 10000 and 0 < x["duration_s"] <= 1 and x["volume"] > 0 for x in data["partials"])
    with pytest.raises(ValueError):
        model_studio.bell_mesh([{"r":1,"z":0}]*3,16)
    script=model_studio.WORKSPACE_JS+r"""
const main=shape=>{
 const valid=obj=>JSON.stringify(obj)===JSON.stringify(shape);
 let w=createWorkspace(shape), added=applyWorkspaceOp(w,{type:"add_tool",label:"鈴",kind:"bell",shape});
 if(!added.ok)throw Error("bell add");w=added.state;const id=w.selected;
 const invalid=applyWorkspaceOp(w,{type:"add_tool",label:"bad",kind:"unknown",shape}).ok;
 const mixed=applyWorkspaceOp(w,{type:"add_tool",label:"bad",kind:"bell",dial:"12",shape}).ok;
 w=applyWorkspaceOp(w,{type:"add_copy"}).state;const copied=w.objects.at(-1).kind;
 w=applyWorkspaceOp(w,{type:"stow",id}).state;const stowed=w.objects.find(o=>o.id===id).kind;
 w=applyWorkspaceOp(w,{type:"recall",id}).state;const recalled=w.objects.find(o=>o.id===id).kind;
 w=applyWorkspaceOp(w,{type:"undo"}).state;const undone=w.objects.find(o=>o.id===id).stowed;
 w=applyWorkspaceOp(w,{type:"redo"}).state;const redone=w.objects.find(o=>o.id===id).kind;
 const saved=serializeWorkspace(w),bad=structuredClone(saved);bad.objects.at(-1).kind="unknown";
 return {saved,copied,stowed,recalled,undone,redone,invalid,mixed,good:validateWorkspaceData(saved,valid),
    bad:validateWorkspaceData(bad,valid),hydrated:hydrateWorkspace(saved).objects.at(-1).kind}
}
"""
    result=node(script,shape)
    assert all(result[key]=="bell" for key in ("copied","stowed","recalled","redone","hydrated"))
    assert result["undone"] and result["good"] and not any(result[k] for k in ("invalid","mixed","bad"))
    assert TOON.parse_toon(TOON.dump_toon(result["saved"]))==result["saved"]
    assert all("bellArmed" not in row and "audio" not in row and "motion" not in row for row in result["saved"]["objects"])

def test_model_hair_examples_are_made_and_their_keys_explained() -> None:
    *good, bad = [TOON.parse_toon(entry["write"])["hair"] for entry in example_entries("model-studio", "毛束の表")]
    counts = [int(n) for n in re.findall(r"、(\d+)束です", example_section("model-studio", gathered=True))]
    assert [len(spec["angles"]) * spec["around"] for spec in good] == counts
    for spec in good:
        assert hair_mesh(spec) != hair_mesh(spec, cut=True)
    with pytest.raises(ValueError):
        hair_mesh(bad)
    with pytest.raises(ValueError):   # 🏷️ and the very table is fine once the height is
        hair_mesh({**bad, "unknown": 1, "cut_z": 1.2})
    assert hair_mesh({**bad, "cut_z": 1.2})
    written = rich_markdown.app_data(rich_markdown.read(model_studio.SOURCE), "model-studio")["hair"]
    assert set(re.findall(r"^\| `(\w+)` \|", example_section("model-studio", gathered=True), re.M)) == set(written) == set(good[0])


# ── 💬 横断チャット ─────────────────────────────────────────────────────────────────────────────────────────

INDEX = {"owner": chat.OWNER, "commits": {}, "files": [["markdown", "package.json", 9], ["markdown", "data/index.jsonl", 9], ["markdown", "tests/case.json", 9]]}


def test_chat_examples_answer_what_they_show(monkeypatch) -> None:
    import markdown as md

    monkeypatch.setitem(chat._STATE, "lab", False)   # 🔌 only this chat's own tools: nothing is fetched
    monkeypatch.setitem(chat._STATE, "session", None)
    asked = [entry for entry in example_entries("chat") if entry["shows"]]
    assert len(asked) >= 25
    for entry in asked:
        text = entry["write"]
        reply = chat.ask_unit_reference(text) if text.startswith("/ask") else md.markdown_to_plain_text(chat.respond(text, index=INDEX))
        assert entry["shows"] in re.sub(r"<[^>]+>", "", reply), (text, reply)
    for entry in example_entries("chat", "改行を入れる例"):
        assert "\n" in entry["write"] and "❓" not in chat.respond(entry["write"], index=INDEX)[:2]


def test_chat_examples_cover_every_command_option_and_choice() -> None:
    writes = [entry["write"] for entry in example_entries("chat")]
    top = next(action for action in chat.parser()._actions if isinstance(action, argparse._SubParsersAction))
    for name, command in top.choices.items():
        mine = [text for text in writes if re.match(rf"/{name}(\s|$)", text)]
        assert mine, name
        for action in command._actions:   # ⚙️ what argparse declares: each option, each of its choices
            for option in action.option_strings:
                assert any(option in text.split() for text in mine), (name, option)
                assert all(any(f"{option} {choice}" in text for text in mine) for choice in action.choices or ()), (name, option)
        args = chat.COMMANDS[name].args   # ⚙️ what the manuscript says it takes: --flags and the words between |
        said = re.findall(r"--[a-z-]+", args) + ([] if name == "find" else [
            word for part in re.findall(r"\[([^\]]*)\]", args) for word in map(str.strip, part.split("|")) if re.fullmatch(r"[a-z]+|\?", word)])
        assert all(any(word in text.split() for text in mine) for word in said), (name, said)
    for kind in chat.KINDS:
        assert any(text == kind or f"--kind {kind}" in text for text in writes), kind
    assert {"こんにちは"} < set(writes) and any(alias in writes for alias in chat.KIND_ALIASES)
    calc = {word for text in writes if text.startswith("/olnm calc") for word in text.split()}
    import olnm
    assert set(olnm._CALC_WORDS) <= calc


def test_chat_examples_name_every_mcp_tool_and_argument() -> None:
    """🔌 This chat's tools, and (with the lab's checkout) the readers its server lists: each tool by name, each argument's key."""
    schemas = {name: props for name, (_, props, _) in chat.CHAT_TOOLS.items()}
    lab = ROOT / ".test-deps/MAKIMONO"
    if (lab / "makimonolib").is_dir():
        code = ("import sys,json;sys.path[:0]=sys.argv[1:];from scripts import chat;"
                "print(json.dumps({n:t['inputSchema'].get('properties',{}) for n,t in chat.server_tools().items()}))")
        run = subprocess.run([sys.executable, "-c", code, str(ROOT), str(lab)], capture_output=True, text=True, check=True, timeout=30)
        schemas |= json.loads(run.stdout)
    writes = [entry["write"] for entry in example_entries("chat") if entry["write"].startswith("/mcp ")]
    assert all(any(text.split()[1] == name for text in writes) for name in schemas)
    keyed = {key for text in writes for key in re.findall(r"(\w+)[=\"]", text)}
    first = {next(iter(props)) for props in schemas.values()}   # 🗣️ a tool's first argument may go without its name
    assert {key for props in schemas.values() for key in props} - first <= keyed


def test_chat_manuscript_examples_join_the_real_one() -> None:
    page = chat.manuscript_page((ROOT / "docs/site.md").read_text(encoding="utf-8"))
    block, = re.findall(r"^```toon\n(.*?)^```[ \t]*$", page, re.M | re.S)
    data, rows = TOON.parse_toon(block), {}
    for entry in example_entries("chat", "表に足す行"):
        rows |= TOON.parse_toon(entry["write"])
    assert set(rows) == {"commands", "typos", "tools", "kinds"}
    kinds = {row["name"]: row for row in rows["kinds"]}
    joined = {**data, "commands": data["commands"] | rows["commands"], "typos": rows["typos"], "tools": data["tools"] | rows["tools"],
              "kinds": [kinds.get(row["name"], row) for row in data["kinds"]]}
    commands, typos, tools, _, aliases, _ = chat.chat_manuscript("```toon\n" + TOON.dump_toon(joined).rstrip("\n") + "\n```\n")
    assert commands["dice"].examples == ("/dice", "/dice 3") and tools["dice"][2] == ["count"] and aliases["試験"] == "test" and len(typos) == 2


# ── ⚖️ 多角的判断工房 ──────────────────────────────────────────────────────────────────────────────────────

@needs_node
def test_judgment_concept_examples_are_what_the_page_picks_and_refuses() -> None:
    js = search_tool.SEARCH_JS
    evidence = cut(js, 'evidence.addEventListener("click", async () => {', "const token = ++researchVersion")
    limit = re.search(r"if \((!terms\.length .*?)\) \{\n", evidence)[1]
    script = ("const concepts={value:''};" + cut(js, "const candidateTerms = question =>", "const showCandidates") +
              "const main=({asked,terms})=>({asked:asked.map(q=>suggestedTerms(candidateTerms(q))),"
              "terms:terms.map(text=>{concepts.value=text;const terms=chosenTerms();return [terms," + limit + "]})})")
    asked, terms = example_entries("judgment", "質問から概念候補"), example_entries("judgment", "検索概念")
    result = node(script, {"asked": [entry["write"] for entry in asked], "terms": [entry["write"] for entry in terms]})
    assert ["・".join(words) for words in result["asked"]] == [entry["shows"] for entry in asked]
    refused = [entry for entry, (_, bad) in zip(terms, result["terms"]) if bad]
    assert refused == example_entries("judgment", "⛔ 断られる検索概念") and {entry["shows"] for entry in refused} == {search_tool.WORDS["evidence_limit"]}
    for entry, (words, bad) in zip(terms, result["terms"]):
        assert bad or entry["shows"] == "・".join(words) + f"（{len(words)}件）"


@needs_node
def test_judgment_feature_keywords_abstain_and_cap_without_probability() -> None:
    js = search_tool.SEARCH_JS
    script = ("const concepts={value:''};" + cut(js, "const candidateTerms = question =>", "const showCandidates") +
              "const main=({questions,manual})=>({normal:questions.map(q=>[candidateTerms(q),suggestedTerms(candidateTerms(q))]),"
              "manual:manual.map(q=>{concepts.value=q;return chosenTerms()}),fallback:(()=>{Intl.Segmenter=undefined;"
              "return questions.map(q=>candidateTerms(q))})()})")
    long_japanese = "温度 圧力 湿度 酸素 二酸化炭素 水素 風速 風向 地磁気 電圧 電流 電力 照度"
    long_english = "temperature pressure humidity oxygen hydrogen rainfall velocity orientation voltage current power illuminance"
    questions = ["", "？🤔123 !!", "2027年1月1日 12時34分 2027-01-01T10:00:00Z", "同じ 他の 何か",
                 "Why what and to the of", "2027年1月1日 会議資料", "ＡＢＣ ABC abc 酸素 空気",
                 "ISO9001 3D H2O", "なぜ亀は長生きするのか", "Pythonのリストと辞書の違いは？",
                 "緑茶とコーヒーのカフェイン量を比べると？", long_japanese, long_english,
                 "同じ 他の " + long_japanese, "9" * 10000,
                 "2027年度", "2027年1月1日（水）", "令和9年1月1日", "第1回", "3年生の勉強", "3分割の方法", "5月の気温",
                 "比較して詳しく教えてください。おすすめは何ですか？", "C と R の違いは？", "C言語とRを比較したい",
                 "Monday January 1 2027 at 10:30 AM", "Monday January 1 2027 at 10:30 AM meeting",
                 "亀について詳しく教えてください", "詳しい説明", "A is a test", "compare C and R", "Ａ と Ｂ の違い", "C R", "C と R を比較して詳しく教えてください", "詳しく説明して",
                 "午前10時30分からの会議", "10:30 AM meeting", "午前勤務と午後勤務", "AM radio", "AMとFMの違い",
                 "10:30 AM", "午前10時30分", "午後3時からの会議", "午後3時間の勤務"]
    got = node(script, {"questions": questions, "manual": ["2027年1月1日\nRFC 9110", "ISO9001、ISO9001、3D"]})
    expected = [[], [], [], [], [], ["会議資料"], ["ＡＢＣ", "酸素", "空気"], ["ISO9001", "3D", "H2O"],
                ["亀", "長生き"], ["Python", "リスト", "辞書", "違い"], ["緑茶", "コーヒー", "カフェイン量", "比べる"],
                long_japanese.split()[:10], long_english.split()[:10], long_japanese.split()[:10], [],
                [], [], [], [], ["3年生", "勉強"], ["3分割", "方法"], ["気温"],
                [], ["C", "R", "違い"], ["C", "言語", "R", "比較"], [], ["meeting"],
                ["亀"], ["詳しい", "説明"], ["test"], ["compare", "C", "R"], ["Ａ", "Ｂ", "違い"], [], ["C", "R"], [],
                ["会議"], ["meeting"], ["午前勤務", "午後勤務"], ["AM", "radio"], ["AM", "FM", "違い"],
                [], [], ["会議"], ["午後", "3時間", "勤務"]]
    assert [row[0] for row in got["normal"]] == expected
    assert all(len(row[0]) <= 10 and len(row[1]) <= 4 for row in got["normal"])
    assert got["normal"][9][1] == ["Python", "リスト", "辞書"]
    assert got["normal"][10][1] == ["緑茶", "コーヒー", "カフェイン量"]
    assert got["manual"] == [["2027年1月1日", "RFC 9110"], ["ISO9001", "3D"]]
    assert got["fallback"][8] == []  # no reliable Japanese word boundary, not a guessed sentence keyword
    assert got["fallback"][11] == expected[11] and got["fallback"][12] == expected[12]
    assert all(len(words) <= 10 for words in got["fallback"])


@needs_node
def test_judgment_material_examples_are_the_kinds_the_page_takes() -> None:
    js = search_tool.SEARCH_JS
    kinds = cut(js, "const kindOf = file =>", "const remember = entry")
    files = {entry["file"]: entry["write"] for entry in example_entries("judgment") if entry["into"] == "#search-file"}
    found = node(kinds + "const main=names=>names.map(name=>kindOf({name,type:''}))", list(files))
    assert dict(zip(files, found)) == {"page.html": "html", "memo.md": "text", "sample.pdf": "pdf", "data.csv": "text"}
    written = re.search(r"/\\\.\(([\w|]+)\)\$/", kinds)[1].split("|")
    for suffix in [*re.findall(r'name\.endsWith\("(\.\w+)"\)', kinds), *("." + name for name in written)]:   # 📎 every ending it knows is in the table
        assert f"`{suffix}`" in example_section("judgment", gathered=True), suffix
    assert set(found) - {""} | {"image"} == set(re.findall(r'return "(\w+)"', kinds)) and "画像（PNG・JPEG など）" in example_section("judgment", gathered=True)
    pdf = files["sample.pdf"]
    stream = re.search(r"/Length (\d+)>> stream\n(.*?)\nendstream", pdf, re.S)
    assert pdf.startswith("%PDF-1.4") and len(stream[2]) == int(stream[1])


@needs_node
def test_judgment_toon_examples_have_the_record_the_page_writes() -> None:
    js = search_tool.SEARCH_JS
    script = ("const cfg={vlm:{quant:'Q8_0',weights:'w'}},entry={kind:'text',name:'n',time:'t',width:null,height:null,crop:null,text:'x'};"
              "const entries=[entry],current=entry,research=null,prepared=[{image:true}],markdown='x',marks=[];"
              + cut(js, "const record = () => ({", "const askToon") + "const main=()=>record()")
    made = node(script, None)
    records = [TOON.parse_toon(entry["write"]) for entry in example_entries("judgment", "結果の TOON")]
    asked = re.search(r"research = \{(question:[^\n]*?)\};", js)[1]
    research = {key.strip().split(":")[0] for key in re.sub(r"\[\]", "", asked).split(",")}
    pages = re.search(r"prepared = pages\.map\(page => \(\{(.*?)\}\)\)", js)[1]
    for record in records:
        assert list(record) == list(made) and all(set(entry) == set(made["entries"][0]) for entry in record["entries"])
        assert record["reader"] is None or set(record["reader"]) == set(made["reader"])
        assert record["research"] is None or set(record["research"]) == research
        assert all(set(page) == set(re.findall(r"(\w+):", pages)) for page in record["prepared"])
        assert all(set(line) == {"text", "mark", "keep", "drop"} for line in record["lines"])
    marks = set(json.loads(re.search(r'for \(const mark of (\["keep"[^\]]*\])', js)[1]))
    assert {line["mark"] for record in records for line in record["lines"]} == marks
    assert any(record["research"] for record in records) and {row["status"] for record in records if record["research"]
                                                             for row in record["research"]["results"]} == {"found", "empty", "unavailable"}


@needs_node
def test_judgment_pdf_pages_fail_one_by_one_and_keep_their_text() -> None:
    # 📄 A page that cannot be drawn (a damaged embedded image, say) keeps its text layer and is
    # marked unread; the pages around it still prepare. A document that cannot be opened, or has
    # no pages, stops the whole preparation instead.
    stub = ("export const GlobalWorkerOptions={};"
            "export const getDocument=()=>({promise:Promise.resolve({numPages:4,getPage:async n=>{"
            "if(n===4)throw new Error('page');"
            "return{getTextContent:async()=>{if(n===3)throw new Error('text');"
            "return{items:[{str:'P'+n,hasEOL:true}]}},"
            "getViewport:()=>({width:100,height:50}),"
            "render:()=>({promise:n===2?Promise.reject(new Error('decode')):Promise.resolve(),cancel(){}})}}})});")
    broken = ("export const GlobalWorkerOptions={};"
              "export const getDocument=()=>({promise:Promise.reject(new Error('broken'))});")
    empty = ("export const GlobalWorkerOptions={};"
             "export const getDocument=()=>({promise:Promise.resolve({numPages:0,getPage:async()=>{throw new Error('page')}})});")

    def prepare(runtime: str) -> object:
        script = ("const cfg={pdf:{runtime:'data:text/javascript,'+encodeURIComponent(" + json.dumps(runtime) + "),worker:'w'}};"
                  "let pdfWork=null;const releasePdf=async()=>{};"
                  "const document={createElement:()=>({width:0,height:0,getContext:()=>({}),toBlob:cb=>cb({png:true})})};"
                  + cut(search_tool.SEARCH_JS, "const layerText", "const readImage")
                  + "const main=async()=>{try{const pages=await preparePdf({arrayBuffer:async()=>new ArrayBuffer(1)},()=>true);"
                    "return pages.map(page=>({...page,image:Boolean(page.image)}))}catch(error){return String(error.message)}}")
        return node(script, None)

    assert prepare(stub) == [
        {"page": 1, "textLayer": "P1", "image": True, "width": 100, "height": 50, "failure": None},
        {"page": 2, "textLayer": "P2", "image": False, "width": 100, "height": 50, "failure": "render"},
        {"page": 3, "textLayer": "", "image": True, "width": 100, "height": 50, "failure": "text"},
        {"page": 4, "textLayer": "", "image": False, "width": None, "height": None, "failure": "page"},
    ]
    assert prepare(broken) == "broken" and prepare(empty) == "pdf: no pages"


def test_judgment_judge_example_fits_its_page() -> None:
    given, = [TOON.parse_toon(entry["write"]) for entry in example_entries("judgment", "判定の2文")]
    page = rich_markdown.read(search_tool.MANUSCRIPT)
    old = TOON.dump_toon({"judge": search_tool.JUDGE}).rstrip("\n")
    data = rich_markdown.app_data(page, "judgment")
    assert set(given["judge"]) == set(data["judge"]) and all(given["judge"].values()) and "judge:" in old


# ── ▶ ──────────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("tool, make", [("pdf-studio", lambda ui: rich_markdown.pdf_panel_with_guide(ui)["tools/#pdf-studio"]), ("judgment", search_tool.search_panel),
                                        ("model-studio", lambda ui: model_studio.model_panel(ui)["tools/#model-studio"])])
def test_examples_go_where_the_tool_has_a_field(tool, make) -> None:
    import pysaiyanweboo as ui

    page = make(ui)
    aims = {entry[key] for entry in example_entries(tool) for key in ("into", "run") if entry[key]}
    assert aims
    for aim in aims:
        for part in re.findall(r"#([\w-]+)", aim):
            assert f'id="{part}"' in page, aim
        for name in re.findall(r"\[name=(\w+)\]", aim):
            assert f'name="{name}"' in page, aim


def test_the_examples_page_holds_no_section_that_no_tool_shows() -> None:
    """🧹 A heading that is no tool's card (a fence closed too early, a part pasted twice) would be dropped without a word."""
    text = rich_markdown.help_parts(__import__("pysaiyanweboo"), rich_markdown.read("docs/site.md#examples"), "examples")[0]
    written = [part.partition("\n")[0][3:].strip() for part in rich_markdown._sections(text) if part.startswith("## ")]
    assert written == [title for title, _ in rich_markdown.example_sections(text).values()]


# ── ✏️ 🧱 🧩 🧍 🌀 🪞


MAKE = {"etch-sketch": sort_wave_lab.etch_panel, "tetris-board": sort_wave_lab.tetris_panel, "pixel-toy": pixel_toy.pixel_toy_panel,
        "stick-studio": lambda ui: stick_studio.stick_panel(ui)["tools/#stick-studio"], "rotation-studio": lambda ui: rotation_lab.rotation_panel(ui)["tools/#rotation-studio"]}
DESIGNED = ("etch-sketch", "tetris-board", "rotation-studio")


@functools.cache
def panel(tool):
    return MAKE[tool](ui)


def field_rows(tool, into):
    """The one-line examples that go into the field whose selector ends so."""
    found = {row["write"]: row for row in example_entries(tool) if not row["language"] and row["into"].endswith(into)}
    assert found, (tool, into)
    return found


def group(tool, icon):
    value, = [one for body in rich_markdown.TOON_FENCE.findall(example_section(tool)) if body.startswith("examples:")
              for one in [rich_markdown._toon().parse_toon(body)["examples"]] if one.get("groups")]
    return [row for one in value["groups"] if one["title"].startswith(icon) for row in one["rows"]]


def cards(tool):
    """The longer examples as (caption, language, body); a caption with ❌ is one the tool refuses."""
    found = re.findall(r"^\*\*([^\n]+?)\*\*[^\n]*\n\n```(\w+)\n(.*?)^```$", example_section(tool), re.M | re.S)
    assert len(found) == sum(bool(row["language"]) for row in example_entries(tool)), tool
    return found


def written(tool, body):
    return rich_markdown.app_data(f"# 例\n\n```toon\n{body}```\n", tool)


def words(tool, body):
    data = written(tool, body)
    return rich_markdown._said_flat(data["words"], "words", tool) if "words" in data else {}


def laid_over(tool, body):
    """The tool's page with the example's lines in place of its own, as the page says to use one."""
    page = rich_markdown.read(f"docs/site.md#{tool}")
    data = rich_markdown.app_data(page, tool)
    data |= written(tool, body) | {"words": rich_markdown._said_flat(data["words"], "words", tool) | words(tool, body)}
    return f"# 例\n\n```toon\napp: {tool}\n{rich_markdown._toon().dump_toon(data).rstrip()}\n```\n"


@pytest.mark.parametrize("tool", MAKE)
def test_a_page_example_builds_its_tool_and_a_refused_one_does_not(tool, monkeypatch):
    real, taken = rich_markdown.read, []
    for caption, _, body in cards(tool):
        if not body.startswith("app: "):
            continue
        page = laid_over(tool, body)
        monkeypatch.setattr(rich_markdown, "read", lambda where: page if where == f"docs/site.md#{tool}" else real(where))
        if "❌" in caption:
            with pytest.raises((ValueError, KeyError)):
                MAKE[tool](ui)
        else:
            assert "<main" in MAKE[tool](ui), caption
        taken.append("❌" in caption)
        monkeypatch.undo()
    assert False in taken and (True in taken or tool == "stick-studio")


@pytest.mark.parametrize("tool", MAKE)
def test_every_word_of_a_page_is_in_an_example(tool):
    said = [words(tool, body) for caption, _, body in cards(tool) if body.startswith("app: ") and "❌" not in caption]
    page = rich_markdown._said_flat(rich_markdown.app_data(rich_markdown.read(f"docs/site.md#{tool}"), tool)["words"], "words", tool)
    names = [name for one in said for name in one]
    assert set(names) == set(page) | ({"noscript"} if tool != "pixel-toy" else set())   # 🧩 its page says random_noscript instead
    assert len(names) == len(set(names))


@pytest.mark.parametrize("tool", [*MAKE, "honesty"])
def test_every_field_of_a_page_has_an_example(tool):
    """Boxes to tick are pressed, not written; the scene slider is its select again."""
    page = re.sub(r"<(script|style)\b.*?</\1>", "", panel(tool), flags=re.S) if tool in MAKE else ""
    fields = [tag for tag in re.findall(r"<(?:input|select|textarea)\b[^>]*>", page)
              if not re.search(r'type="(?:radio|checkbox)"|class="ui-params-range"', tag)]
    intos = {row["into"] for row in example_entries(tool) if row["into"]}
    used = set()
    for into in intos:
        for part in into.split()[:-1]:
            assert f'id="{part[1:]}"' in page, into
        last = into.split()[-1]
        said = f' id="{last[1:]}"' if last[0] == "#" else " " + last[1:-1]
        found = [tag for tag in fields if re.search(re.escape(said) + r"[\s>=]", tag + " ")]
        assert len(found) == 1, into
        used.update(found)
    assert used == set(fields)
    for row in example_entries(tool):
        if row["run"]:
            assert row["run"].split()[-1][1:-1] in page


@pytest.mark.parametrize("tool,into", [("stick-studio", "#stick-studio-role"), ("stick-studio", "#stick-studio-step"), ("stick-studio", "#stick-studio-light"),
                                       ("stick-studio", "[data-choice]"),
                                       ("rotation-studio", "[data-rotor-shape]"), ("rotation-studio", "[data-rotor-drag]"),
                                       ("rotation-studio", "#rotation-cyclic-order"),
                                       *((tool, f"#{tool}-design-choice") for tool in DESIGNED)])
def test_every_option_of_a_select_has_its_row(tool, into):
    box = re.search(r"<select\b[^>]*" + re.escape(into.strip("#[]")) + r"\b.*?</select>", panel(tool), re.S)[0]
    options = dict(re.findall(r'<option value="([^"]*)"[^>]*>([^<]*)', box))
    given = field_rows(tool, into)
    assert list(given) == list(options)
    if into in {"[data-choice]", "#rotation-cyclic-order", "#stick-studio-light"} or into.endswith("design-choice"):
        assert [row["shows"] for row in given.values()] == list(options.values())


@pytest.mark.parametrize("tool", DESIGNED)
def test_a_design_example_adds_one_to_the_page_s_own(tool):
    """Its first rows are the page's; the labels and every unit a length takes are in one of them (``fr`` is for columns: no length here is one)."""
    page = rich_markdown.app_data(rich_markdown.read(f"docs/site.md#{tool}"), tool)
    added, = [written(tool, body) for caption, _, body in cards(tool) if caption.startswith("➕")]
    assert added["layout"] == page["layout"]
    assert added["design"][:-1] == page["design"] and len(added["design"]) == len(page["design"]) + 1


def test_the_design_examples_hold_every_label_and_unit():
    designs = [row for tool in DESIGNED for caption, _, body in cards(tool) if caption.startswith("➕") for row in written(tool, body)["design"]]
    assert {row["labels"] for row in designs} == {"iconic", "words"}
    units = set(re.search(r"\(\?:(px\|[^)]*)\)", theme._LAYOUT_VALUE.pattern)[1].split("|"))
    assert {re.sub(r"[\d.]", "", value) for row in designs for key, value in row.items() if key.startswith("game-")} == units - {"fr"}


def test_tetris_speeds_are_what_the_replay_takes_for_a_round():
    page = panel("tetris-board")
    low, high, first = (int(re.search(rf'{name}="(\d+)"[^>]*data-tb-speed', page)[1]) for name in ("min", "max", "value"))
    per = int(re.search(r"cursor \+= Number\(speedRange\.value\) / (\d+);", page)[1])
    frames = len(json.loads((ROOT / "vendor/tetris-board-trace.json").read_text(encoding="utf-8"))["frames"])
    given = field_rows("tetris-board", "[data-tb-speed]")
    assert {str(low), str(first), str(high)} <= set(given)
    for speed, row in given.items():
        assert low <= int(speed) <= high and row["shows"] == f"{frames * per / int(speed) / 60:g} 秒"


def test_the_puzzle_tables_list_every_shape_palette_effect_and_criterion():
    split = lambda icon: {key: (label, row) for row in group("pixel-toy", icon) for key, label in [row["write"].split(",")]}
    shapes, palettes, effects = split("🔺"), split("🎨"), split("✨")
    assert set(shapes) == set(pixel_grid.PIXEL_GRID_MASKS)
    assert list(palettes) == list(pixel_grid.PIXEL_GRID_PALETTE_BASE)
    assert list(effects) == list(pixel_grid.PIXEL_GRID_EFFECTS)
    cells = lambda *grid: [cell for row in pixel_grid.pixel_grid_render(*grid, pixel_toy.SIZE)["pixels"] for cell in row]
    for key, (_, row) in shapes.items():
        assert row["shows"] == f"{sum(map(bool, cells(key, 'C01', 'normal')))} マス"
    for key, (_, row) in palettes.items():
        assert row["shows"] == "{}・影 {}".format(*pixel_grid.PIXEL_GRID_PALETTE_BASE[key])
    for key, (_, row) in effects.items():
        assert row["shows"] == f"{len(set(cells('circle', 'C01', key)) - {0})}色"
    page = rich_markdown.app_data(rich_markdown.read("docs/site.md#pixel-toy"), "pixel-toy")   # 🔤 the page's own names for what it already uses
    for table, given in (("shapes", shapes), ("palettes", palettes), ("effects", effects)):
        assert all(given[row["id"]][0] == row["label"] for row in page[table])
    source = Path(pixel_toy.__file__).read_text(encoding="utf-8")
    assert [row["write"] for row in group("pixel-toy", "🔎")] == re.findall(r'if criterion == "(\w+)"', source)


def test_the_puzzles_use_them_all_and_answer_as_their_captions_say():
    used, refused = {key: set() for key in ("criterion", "mask", "palette", "effect")}, 0
    for caption, _, body in cards("pixel-toy"):
        data = written("pixel-toy", body)
        if "puzzles" not in data:
            continue
        if "❌" in caption:
            refused += 1
            with pytest.raises((ValueError, KeyError)):
                pixel_toy.puzzle_records(data)
            continue
        record, = pixel_toy.puzzle_records(data)
        told = example_section("pixel-toy").split(f"**{caption}**", 1)[1].splitlines()[0]
        assert f"正解は {'ABC'[record['answer']]} です" in told
        for row in data["puzzles"] + data["choices"]:
            for key in used.keys() & row.keys():
                used[key].add(row[key])
        for table, key in (("shapes", "mask"), ("palettes", "palette"), ("effects", "effect")):   # 🧹 no row that the puzzle does not use
            assert {row["id"] for row in data[table]} == {row[key] for row in data["puzzles"] + data["choices"]}
    assert refused == 4
    assert used == {"criterion": {row["write"] for row in group("pixel-toy", "🔎")}, "mask": set(pixel_grid.PIXEL_GRID_MASKS),
                    "palette": set(pixel_grid.PIXEL_GRID_PALETTES), "effect": set(pixel_grid.PIXEL_GRID_EFFECTS)}


def test_the_rehearsal_shows_what_its_roles_and_steps_say():
    state = stick_studio.initial_result()["state"]
    model = rich_markdown._module("stick_layout", ROOT / "vendor/stick_layout.py")
    said = rich_markdown.app_words(rich_markdown.read("docs/site.md#stick-studio"), "stick-studio")[1]
    for actor in state["actors"]:
        assert field_rows("stick-studio", "#stick-studio-role")[actor["id"]]["shows"] == (
            f'{actor["role"]}: ({actor["x_m"]:.1f}, {actor["y_m"]:.1f}) m / {actor["heading_deg"]:.1f}°')
    assert state["selected"] == "audience"   # 👀 the reader the steps' sound is told for
    for index, row in field_rows("stick-studio", "#stick-studio-step").items():
        got = model.project_experience(model.apply_experience(state, {"kind": "step", "index": int(index)}))
        sound = got["sound"]
        role = next((actor["role"] for actor in state["actors"] if actor["id"] == sound["speaker"]), "")
        assert row["note"] == got["step"]["cue"]
        assert row["shows"] == (f'{role} / {sound["distance_m"]:.2f} m / {sound["level_db"]:.1f} dB' if sound["status"] == "estimated" else said[sound["status"]])


def test_rehearsal_native_plan_variants_preserve_labels_and_state():
    from xml.etree import ElementTree as ET

    state = stick_studio.initial_result()["state"]
    model = rich_markdown._module("stick_layout", ROOT / "vendor/stick_layout.py")
    for actor in state["actors"]:
        for index in range(len(state["steps"])):
            chosen = model.apply_experience(state, {"kind": "select", "id": actor["id"]})
            chosen = model.apply_experience(chosen, {"kind": "step", "index": index})
            original = model.project_experience(chosen)
            got = stick_studio.initial_result(chosen)
            assert {key: value for key, value in got.items() if key != "svg"} == original
            views = ET.fromstring("<root>" + got["svg"] + "</root>")
            assert [v.get("data-stick-drawing") for v in views] == ["fit", "detail"]
            for wrapper, (width, height) in zip(views, ((280, 400), (480, 460)), strict=True):
                assert "data-stick-pan" not in wrapper.attrib
                svg, = wrapper
                assert (int(svg.get("width")), int(svg.get("height"))) == (width, height)
                names = {"".join(text.itertext()) for text in svg.iter("text")}
                assert {e["name"] for e in got["spatial"]["elements"]} <= names
                assert {got["spatial"]["title"], got["spatial"]["x_title"], got["spatial"]["y_title"]} <= names
                assert all(float(text.get("font-size")) >= 12 for text in svg.iter("text"))
    # A valid longer authored role keeps the whole label in a native, locally pannable fallback.
    long = {**state, "actors": [{**a, "role": "長い役割名" * 10} if a["id"] == state["selected"] else a for a in state["actors"]]}
    custom = stick_studio.initial_result(long)
    views = ET.fromstring("<root>" + custom["svg"] + "</root>")
    assert any("data-stick-pan" in wrapper.attrib for wrapper in views)
    for wrapper in views:
        svg, = wrapper
        names = {"".join(text.itertext()) for text in svg.iter("text")}
        assert {e["name"] for e in custom["spatial"]["elements"]} <= names


def test_a_seed_opens_the_scene_its_remainder_names():
    scenes = [row["shows"] for row in field_rows("stick-studio", "[data-choice]").values()]
    refused = 0
    for seed, row in field_rows("stick-studio", "[data-seed]").items():
        if seed.isdigit() and int(seed) <= interactive_preview._MAX_SEED:
            assert row["shows"] == scenes[int(seed) % len(scenes)]
        else:
            refused += 1
            assert row["shows"] == "もとの数に戻る" and "❌" in row["note"]
    assert refused == 3 and str(interactive_preview._MAX_SEED) in field_rows("stick-studio", "[data-seed]")
    spell, = field_rows("stick-studio", "[data-spell]").values()
    assert f'message.textContent="{spell["shows"]}"' in panel("stick-studio")


def test_a_rehearsal_s_data_is_drawn_or_refused():
    model = rich_markdown._module("stick_layout", ROOT / "vendor/stick_layout.py")
    refused = 0
    for caption, _, body in cards("stick-studio"):
        if not body.startswith("experience:"):
            continue
        state = rich_markdown._toon().parse_toon(body)["experience"]
        if "❌" in caption:
            refused += 1
            with pytest.raises(ValueError):
                stick_studio.initial_result(state)
            continue
        assert "<svg" in stick_studio.initial_result(state)["svg"]
        kinds = re.search(r'step\["kind"\] not in \(([^)]*)\)', Path(model.__file__).read_text(encoding="utf-8"))[1]
        assert {step["kind"] for step in state["steps"]} == set(re.findall(r'"(\w+)"', kinds))
        actor, step = state["actors"][0], state["steps"][0]
        for few, most, key, row in ((2, 8, "actors", actor), (1, 32, "steps", step)):   # 🔢 the numbers its line says
            make = lambda count: {**state, "selected": "p0" if key == "actors" else state["selected"], "step": 0, key: [
                {**row, "id": f"p{n}"} if key == "actors" else row for n in range(count)],
                **({"steps": [{**step, "focus": "p0"}]} if key == "actors" else {})}
            model.experience_state(make(few)), model.experience_state(make(most))
            for count in (few - 1, most + 1):
                with pytest.raises(ValueError):
                    model.experience_state(make(count))
    assert refused == 2


def test_the_rotor_rows_are_the_record_s_numbers():
    record = rotation_lab.read_record()
    models = {model["assumptions"]["id"]: {case["id"]: case for case in model["cases"]} for model in record["models"]}
    number = lambda value: f"{value:.7g}" if value >= 1e-4 or not value else f"{value:.10f}".rstrip("0")   # 🔢 as the page writes seven digits
    for shape, row in field_rows("rotation-studio", "[data-rotor-shape]").items():
        assert row["shows"] == f'慣性モーメント {number(models["custom" if shape == "golden" else shape]["ideal"]["inertia_kg_m2"])} kg m²'
    for drag, row in field_rows("rotation-studio", "[data-rotor-drag]").items():
        assert {f'{number(cases[drag]["rows"][-1]["omega_rad_s"])} rad/s' for cases in models.values()} == {row["shows"]}
    times = [observed["time_s"] for observed in models["ball"]["ideal"]["rows"]]
    steps = field_rows("rotation-studio", "[data-rotor-step]")
    assert {"0", str(len(times) - 1)} <= set(steps)
    for index, row in steps.items():
        assert row["shows"] == f"{number(times[int(index)])} s"
    longest = int(re.search(r'data-rotor-custom[^>]*maxlength="(\d+)"', panel("rotation-studio"))[1])
    assert max(map(len, field_rows("rotation-studio", "[data-rotor-custom]"))) == longest
    assert all(row["shows"] == text for text, row in field_rows("rotation-studio", "[data-rotor-custom]").items())
    named, = {row["file"] for row in example_entries("rotation-studio") if row["file"]}
    kinds = re.search(r'data-rotor-file[^>]*accept="([^"]*)"', panel("rotation-studio"))[1].split(",")
    assert kinds == ["image/png", "image/jpeg", "image/webp"] and named.endswith(".svg")   # ❌ not one of them


def test_the_honesty_table_is_drawn_with_every_key_and_tag_it_takes():
    keys, tags, refused, marked = set(), set(), 0, set()
    for caption, _, body in cards("honesty"):
        block, = rich_markdown._toon().parse_toon(body)["blocks"]
        if "❌" in caption:
            refused += 1
            with pytest.raises(ValueError):
                rich_markdown.render_fragment(f"```toon\n{body}```\n", build_time={})
            continue
        assert 'class="ui-filter"' in rich_markdown.render_fragment(f"```toon\n{body}```\n", build_time={})
        marked |= set(block)
        for row in block["items"]:
            keys |= set(row)
            tags |= set(row["tags"].split("|"))
    assert refused == 2
    page, = [block for value in rich_markdown.toon_values(rich_markdown.read("docs/site.md#honesty"), "blocks") for block in value]
    assert set(page["tags"]) <= tags and set(page) <= marked and set(page["items"][0]) <= keys
    source = Path(psw_page.__file__).read_text(encoding="utf-8")
    assert keys == set(re.findall(r'"(\w+)"', re.search(r'def _filter_rows.*?_block_rows\(block, \(([^)]*)\)\)', source, re.S)[1]))
