"""📐 単位付き算出工房: Aoi's unitcalc, run in the page (Pyodide), on the one 🧰 Tools screen.

The arithmetic, the unit table and the reading of names such as ``length_meters`` are Aoi's ``unitcalc.answer`` (vendored at
``vendor/unitcalc.py``, pinned by vendor.lock.json); the list of units that SciSeqInfSuites, FluidFullSpeedSimulation and Aoi
use is Aoi's record ``vendor/units-in-use.toon``. This site only places a pocket calculator around them -- the input and its keys,
the preview, the value kept inside, and that list: its words, keys and examples are the manuscript's (``docs/site.md#unit-studio``).
No unit, factor or dimension is written here. What the calculator does not know (measured values, units that differ by country) is
handed to Wolfram|Alpha the way MAKIMONO registers it (``vendor/wolfram.py``): the question is copied and the site opened.
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = "tools/unit-studio/python.json"   # 🐍 fetched when the room starts (the first ▶)

# 🐍 MAKIMONO's room (PySaiyanWeBoo's async-task.js) calls unitcalc.answer(text, steps, unit); the page keeps no arithmetic.
#    🔒 The value stays inside unitcalc; the 🔁 prefix pull-downs only ask for the same value in another unit.
SCRIPT = r"""import {pythonRoom} from "./vendor/pswb/js/async-task.js";
import {copyText} from "./vendor/pswb/js/ui.js";
import {downloadText} from "./vendor/pswb/js/records.js";
const cfg = JSON.parse(document.querySelector("#unit-studio-config").textContent);
const home = document.getElementById("unit-studio-expr").closest("main") ?? document;
const $ = id => home.querySelector("#unit-studio-" + id);
const input = $("expr"), shown = $("shown"), out = $("out"), tries = $("tries"), status = $("status"), run = $("run");
let room, last, turn = 0, timer;
const clearResult = () => {
  last = undefined;
  shown.replaceChildren(); out.replaceChildren(); tries.replaceChildren();
  delete shown.dataset.ok;
};
const make = (tag, set) => Object.assign(document.createElement(tag), set);
// 🖍️ the answer's unit and dimension (unitcalc's own strings) get the mark a unit has in a sentence; the rest stays text
const marked = (line, units) => {
  const known = units.filter(Boolean).sort((a, b) => b.length - a.length).map(u => u.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!known.length) return [line];
  return line.split(new RegExp("(?<=^|\\s)(" + known.join("|") + ")(?=\\s|$)")).map((part, index) =>
    index % 2 ? make("span", {className: "md-unit", textContent: part}) : part);
};
const prefix = (part, index) => {                      // 🔁 mg ▾: the same value, shown with another power of ten
  if (typeof part === "string") return make("span", {className: "md-unit", textContent: part});
  const pick = make("select", {className: "md-unit"});
  pick.setAttribute("aria-label", cfg.words.prefix + " " + part.name);
  pick.append(...part.choices.map(name => new Option(name, name, name === part.name, name === part.name)));
  pick.addEventListener("change", () => {
    if (!last || last.expr !== input.value.trim()) return;
    const unit = last.parts.map((p, i) => typeof p === "string" ? p : i === index ? pick.value : p.name).join("");
    answer({unit, focus: index});
  });
  return pick;
};
const draw = (got, focus) => {
  last = got;
  const value = got.ok && got.parts;
  const lines = [...got.lines], head = lines.splice(got.kind === "eq" ? 1 : 0, 1)[0];       // ⚖️ an equation leads with its verdict
  shown.replaceChildren(...value ? [head.split(" ")[0] + " " + got.shown + " ", ...got.parts.map(prefix)] : [head]);
  const dim = got.dimensionless ? "" : got.dim;
  out.replaceChildren(...lines.flatMap((line, i) => [i ? "\n" : "", ...marked(line, [got.unit, dim])]));
  tries.replaceChildren(...(got.try ?? []).map(text => {
    const pick = make("button", {type: "button", className: "ui-button", textContent: "💡 " + text});
    pick.dataset.unitStudioFill = text;
    pick.dataset.unitStudioRun = "";
    return pick;
  }));
  tries.dataset.expanded = "false";
  if ((got.try ?? []).length > 1) {
    const more = make("button", {type: "button", className: "ui-button", textContent: "他の候補"});
    more.dataset.unitMore = "";
    more.setAttribute("aria-expanded", "false");
    more.addEventListener("click", () => {
      const open = tries.dataset.expanded !== "true";
      tries.dataset.expanded = String(open); more.setAttribute("aria-expanded", String(open));
      more.textContent = open ? "候補を閉じる" : "他の候補";
    });
    tries.append(more);
  }
  shown.dataset.ok = String(got.ok);
  if (focus !== undefined) shown.children[focus]?.focus();
};
// 🪜 途中式 is a switch under the header's 🔘 button (a row of this page): PySaiyanWeBoo's chrome keeps it and says it on <html>
const steps = () => (document.documentElement.dataset.uiOn || "").split(" ").includes("steps");
const ask = async (said, name, payload, module = "unitcalc") => {   // 🐍 one unitcalc function in the one room, which starts on the first ask
  room ??= pythonRoom({runtime: cfg.pyodide, sources: cfg.sources, module: "makimono_pyodide"});
  if (!room.ready) { said.textContent = cfg.words.booting; await room.boot(); }
  return JSON.parse(await room.call("invoke_json", [module, name, JSON.stringify(payload)]));
};
const answer = async ({unit = null, focus, live = false} = {}) => {
  clearTimeout(timer);
  const text = input.value.trim(), mine = ++turn;
  if (!text) { clearResult(); status.textContent = ""; run.disabled = false; return; }
  if (!live) run.disabled = true;
  try {
    const got = await ask(status, "answer", {args: [text], kwargs: {digits: Number($("digits").value), steps: steps(), unit}});
    if (mine !== turn) return;
    if (got.ok || !live) draw(got, focus);      // ⌨️ half-typed input never shows an error
    else clearResult();                       // but never display a different expression's answer
    status.textContent = "";
  } catch (error) {
    if (mine !== turn) return;
    room = undefined;
    clearResult();
    status.textContent = cfg.words.failed;
  } finally {
    if (mine === turn) run.disabled = false;
  }
};
const typed = () => {
  clearTimeout(timer);
  ++turn;                                  // invalidate asynchronous answers as soon as the input changes
  clearResult();
  status.textContent = ""; run.disabled = false;
  if (input.value.trim() && room?.ready) timer = setTimeout(() => answer({live: true}), 200);
};
run.addEventListener("click", () => answer());
$("digits").addEventListener("change", () => {
  if (!input.value.trim()) return;
  const current = last?.expr === input.value.trim();
  if (current || run.disabled) answer({unit: current && last.parts ? last.unit || null : null});
  else if (room?.ready) answer({live: true});
});
document.addEventListener("ui-chrome-action", event => { if (event.detail?.key === "steps") answer(); });
input.addEventListener("input", typed);
input.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.isComposing) { clearTimeout(timer); answer(); }
});
// Both modes use the same input and calculator; neither handwriting module is
// fetched by a PC-only visitor. The recognizer is loaded only when requested.
let handBinding;
const mountHandwriting = () => {
  if (home.dataset.uiDesign !== "reading" || handBinding) return;
  const hand = home.querySelector("[data-unit-handwriting]");
  handBinding = import("./vendor/pswb/js/handwriting.js").then(({bindHandwriting}) => {
    bindHandwriting(hand, input, async ({ink, w, h, box}) => {
      const {readLatin} = await import("./vendor/kana-power-number.mjs");
      return readLatin(ink, w, h, box, "number");
    }, {validate: text => /^-?\d+(?:\.\d+)?$/.test(text)});
  }).catch(() => {
    hand.querySelector("[data-hand-status]").textContent = "手書き入力を準備できませんでした。キーボードで入力できます。";
    handBinding = undefined;
  });
};
new MutationObserver(mountHandwriting).observe(home, {attributes: true, attributeFilter: ["data-ui-design"]});
mountHandwriting();
$("wolfram").addEventListener("click", () => {           // 🐺 copied inside the press; the link itself opens the site
  const text = input.value.trim();
  if (text) copyText(last?.expr === text ? last.ask : text).then(
    () => { status.textContent = cfg.words.copied; }, () => { status.textContent = cfg.words.not_copied; });
});
$("keys").addEventListener("pointerdown", event => { if (event.target.closest("[data-unit-studio-key]")) event.preventDefault(); });   // 📱 the phone keyboard stays as it is
const fill = (text, go) => { input.value = text; typed(); input.focus(); if (go) answer(); };
$("case").addEventListener("change", () => { if ($("case").value) fill($("case").value, true); });   // 📚 a sample is written in the field and worked out
// A formula's authored TOON holds the definitions, bounds and values. Edit only the variable values.
const formCases = cfg.formulas;
for (const form of home.querySelectorAll("[data-unit-formula]")) {
  const source = formCases[form.dataset.unitFormula];
  const fields = [...form.querySelectorAll("[data-formula-variable]")];
  const values = [...form.querySelectorAll("[data-formula-result]")];
  const submit = form.querySelector("button[type=submit]");
  const state = form.querySelector("[role=status]");
  let generation = 0;
  const invalidate = () => {
    ++generation;
    for (const field of values) {
      field.textContent = cfg.words.formula_pending;
      delete field.dataset.ok;
    }
    state.textContent = "";
    submit.disabled = false;
  };
  form.addEventListener("input", invalidate);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    invalidate();
    const mine = generation;
    const data = JSON.parse(JSON.stringify(source));
    for (const field of fields) data.symbols.find(row => row.id === field.dataset.formulaVariable).value = field.value.trim();
    submit.disabled = true;
    try {
      const got = await ask(state, "calculate", {args: [data]});
      if (mine !== generation) return;
      for (const output of values) {
        const row = got.results.find(row => row.id === output.dataset.formulaResult);
        output.textContent = row.ok ? row.shown : "❌ " + (row.error || row.shown);
        output.dataset.ok = String(row.ok);
      }
      state.textContent = got.results.every(row => row.ok) ? cfg.words.formula_updated : cfg.words.formula_invalid;
    } catch (error) {
      if (mine !== generation) return;
      for (const output of values) { output.textContent = "—"; output.dataset.ok = "false"; }
      state.textContent = room?.ready ? cfg.words.formula_invalid : cfg.words.failed;
    } finally {
      if (mine === generation) submit.disabled = false;
    }
  });
}
home.addEventListener("click", event => {
  const button = event.target.closest("[data-unit-studio-key]");
  const key = button?.dataset.unitStudioKey;
  if (key === "=") return answer();
  if (key) {
    const [from, to] = [input.selectionStart, input.selectionEnd];
    if (key === "C" && button.closest(".unit-studio-pad")) input.value = "";
    else if (key === "⌫") input.setRangeText("", from === to ? Math.max(0, from - 1) : from, to, "end");
    else input.setRangeText(key, from, to, "end");
    return typed();
  }
  const pick = event.target.closest("[data-unit-studio-fill]");
  if (pick) fill(pick.dataset.unitStudioFill, pick.dataset.unitStudioRun !== undefined);
});
"""
# 📐 ⚙️ 画面デザイン (docs/site.md#unit-studio design): only the gap and the answer's size change; the input, answer and list stay.
CSS = ("[data-unit-handwriting]{display:none}"
       "[data-ui-design=reading] [data-unit-handwriting]{display:block;border:1px solid #8884;border-radius:8px;padding:8px;margin-block:8px}"
       "[data-unit-handwriting] canvas{display:block;width:min(100%,320px);height:auto;touch-action:none;background:white;border:1px solid #8888;border-radius:8px}"
       "#unit-hand-target{display:flex;flex-wrap:wrap;gap:4px;min-width:0}#unit-hand-target button{min-width:44px;min-height:44px}"
       "#unit-hand-target button[aria-pressed=true]{outline:2px solid var(--ui-accent)}"
       "[data-ui-design=reading] .unit-studio-pad{gap:4px}"
       "[data-ui-design=reading] .unit-studio-pad .ui-button{min-width:0;min-height:48px}"
       "[data-ui-design=reading] [data-unit-studio-workspace]>#unit-studio-keys{grid-template-columns:minmax(0,1fr)}"
       "[data-unit-more]{display:none}[data-ui-design=reading] [data-unit-more]{display:inline-flex}"
       "[data-ui-design=reading] #unit-studio-tries[data-expanded=false] [data-unit-studio-fill]:nth-child(n+2){display:none}"
       "#unit-studio-expr{flex:1 1 16rem;min-width:0}"
       "[data-unit-studio-workspace],[data-unit-studio-workspace]>[data-ui-design-region]{display:grid;gap:var(--ui-unit-gap,8px);min-width:0}"
       # 📱 the wide unit list scrolls inside its box, never the page: a <details> lays its body out in ::details-content where the
       #    browser has it, and as direct children where it does not (two rules: an unknown pseudo-element drops its whole rule)
       "[data-unit-studio-workspace]>[data-ui-design-region]>*{min-width:0}[data-unit-studio-workspace]>details::details-content{min-width:0}"
       ".unit-studio-display{padding:8px 16px;border:1px solid #8884;border-radius:8px;min-height:96px;min-width:0}"
       "#unit-studio-shown{display:block;font-size:calc(var(--ui-unit-answer-size,16px) * 1.5);overflow-wrap:anywhere;min-height:1.5em}"
       "#unit-studio-shown:empty::before{content:attr(data-placeholder);color:var(--ui-muted);font-size:var(--ui-unit-answer-size,16px)}"
       "#unit-studio-shown select{font:inherit;color:inherit;background:transparent;border:1px solid #8884;border-radius:8px;padding:0 4px;min-height:40px}"
       "#unit-studio-shown select option{color:CanvasText;background:Canvas}"
       "#unit-studio-out{white-space:pre-wrap;overflow-wrap:anywhere;margin:8px 0 0;font-size:var(--ui-unit-answer-size,16px)}"
       ".unit-studio-pad{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;max-width:480px}"
       ".unit-studio-pad .ui-button,.unit-studio-row .ui-button{min-height:40px;min-width:40px;padding:0 8px;touch-action:manipulation}"
       # 🔢 | 📏 the keypad beside the rows of units, each row sent sideways; a phone puts the rows below
       ".unit-studio-drawers{display:grid;align-content:start;gap:8px;min-width:0}#unit-studio-status{margin:0}"
       "@media(min-width:901px){[data-unit-studio-workspace]>#unit-studio-keys{grid-template-columns:minmax(0,480px) minmax(0,1fr);column-gap:16px}}"
       ".unit-studio-row{display:flex;align-items:center;gap:8px;overflow-x:auto;padding-bottom:4px}.unit-studio-row>*{flex:none}"
       "#unit-studio-input-row{display:grid;grid-template-columns:minmax(0,1fr) auto auto;overflow-x:visible}#unit-studio-input-row:has(#unit-studio-tries:not(:empty)) #unit-studio-expr,#unit-studio-tries{grid-column:1/-1}#unit-studio-input-row:has(#unit-studio-tries:not(:empty)) #unit-studio-run{grid-column:2}#unit-studio-tries>.ui-button{max-width:100%;white-space:normal;overflow-wrap:anywhere}"
       "#unit-studio-panel a.ui-button{display:inline-flex;align-items:center;text-decoration:none}"
       ".unit-studio-chips{display:flex;flex-wrap:wrap;gap:var(--ui-unit-gap,8px)}.unit-studio-chips:empty{display:none}"
       "#unit-studio-formulas details{border:1px solid #8884;border-radius:8px;padding:8px;margin-block:8px;min-width:0}"
       ".unit-formula-grid{display:grid;gap:var(--ui-unit-gap,8px);grid-template-columns:repeat(auto-fit,minmax(min(100%,14rem),1fr));margin:8px 0}"
       ".unit-formula-cell{display:grid;gap:4px;min-width:0;border:1px solid #8884;border-radius:8px;padding:8px;overflow-wrap:anywhere}"
       ".unit-formula-cell label,.unit-formula-cell p{margin:0}.unit-formula-cell input{min-width:0;width:100%;box-sizing:border-box}"
       ".unit-formula-cell .symbol{font-style:italic;font-weight:700}.unit-formula-cell output{font-size:calc(var(--ui-unit-answer-size,16px) * 1.2);font-weight:700}"
       ".unit-formula-cell small{color:var(--ui-muted)}.unit-formula-cell [data-ok=false]{color:var(--ui-fg);font-weight:400}"
       ".unit-studio-scroll{overflow:auto;max-height:64vh}.unit-studio-table thead th{position:sticky;top:0;background:var(--ui-bg)}.unit-studio-table{border-collapse:collapse;width:100%}"
       ".unit-studio-table th,.unit-studio-table td{padding:4px 8px;border-bottom:1px solid #8884;text-align:right}"
       ".unit-studio-table th:nth-child(-n+2),.unit-studio-table td:first-child,.unit-studio-table td:nth-child(2){text-align:left}")


def units_in_use(root: Path = ROOT) -> dict:
    """🔎 Aoi's record of the units in use, read with Ironmate's TOON reader (both vendored)."""
    from scripts.cli_support import toon
    return toon.parse_toon((root / "vendor/units-in-use.toon").read_text(encoding="utf-8"))


def python_sources(root: Path = ROOT) -> dict[str, str]:
    """🐍 What the room loads: MAKIMONO's runtime from the pinned PSWB package and Aoi's one file."""
    from importlib.resources import files
    return {"makimono_pyodide.py": files("pswlib").joinpath("makimono_pyodide.py").read_text(encoding="utf-8"),
            "unitcalc.py": (root / "vendor/unitcalc.py").read_text(encoding="utf-8"),
            "application_assistance.py": (root / "vendor/aoi_application_assistance.py").read_text(encoding="utf-8")}



def formula_cases(data: dict, calc) -> dict:
    """Read the authored formula cases once, validating their default values with the canonical evaluator."""
    import re

    cases = {}
    for case in data.get("formulas", []):
        if not isinstance(case, dict) or set(case) != {"id", "calculation"} or not isinstance(case["id"], str) or not re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", case["id"]) or case["id"] in cases:
            raise ValueError("計算例には一意な id と calculation が必要")
        source = case["calculation"]
        checked = calc.calculate(source)
        if checked["graph"]["nodes"][0]["id"] != "id" or not checked["symbols"] or not any(row["role"] == "variable" for row in checked["symbols"]) or not all(row["ok"] for row in checked["results"]):
            raise ValueError(f"📐 初期値を検算できない式: {case['id']}")
        cases[case["id"]] = (source, checked)
    return cases


def formula_html(cases, words):
    """The formula, its fixed constants, editable scalar values and resulting quantities use the same TOON rows."""
    esc = lambda value: html.escape(str(value), quote=True)
    def unit(row):
        return ('<span class="md-unit">' + esc(row["shown_unit"]) + '</span>') if row.get("shown_unit") else esc(words["formula_dimensionless"])
    def head(row, role):
        return (f'<small>{esc(words["formula_" + role])} · {esc(words["formula_id"])}: <code>{esc(row["id"])}</code></small>')
    cards = []
    for ident, (_, checked) in cases.items():
        inputs, results = [], []
        for row in checked["symbols"]:
            field = f'unit-formula-{ident}-{row["id"]}'
            label = f'<span class="symbol">{esc(row["symbol"])}</span> {esc(row["label"])}'
            limits = ' ≤ '.join([*([row["minimum"]] if "minimum" in row else []), row["symbol"], *([row["maximum"]] if "maximum" in row else [])]) if "minimum" in row or "maximum" in row else ""
            if row["role"] == "variable":
                entry = (f'<label for="{field}">{label}</label><input id="{field}" type="text" inputmode="decimal" autocomplete="off" '
                         f'spellcheck="false" required value="{esc(row["value"])}" class="ui-input" data-formula-variable="{esc(row["id"])}">')
            else:
                entry = f'<p>{label}</p><strong>{esc(row["value"])}</strong>'
            inputs.append(f'<div class="unit-formula-cell">{head(row, row["role"])}{entry}<span>{unit(row)}</span>'
                          + (f'<small>{esc(words["formula_bounds"])}: {esc(limits)}</small>' if limits else "") + '</div>')
        for row in checked["results"]:
            symbol = f'<span class="symbol">{esc(row["symbol"])}</span> ' if row.get("symbol") else ""
            formula = f'{esc(row["symbol"])} = ' if row.get("symbol") else ""
            refs = row.get("constants") or []
            results.append(f'<div class="unit-formula-cell">{head(row, "result")}<p>{symbol}{esc(row["label"])}</p>'
                           f'<code>{formula}{esc(row["expression"])}</code><span>{unit(row)}</span>'
                           + (f'<small>{esc(words["formula_references"])}: {esc("、".join(refs))}</small>' if refs else "")
                           + f'<output data-formula-result="{esc(row["id"])}" data-ok="true">{esc(row["shown"])}</output></div>')
        cards.append(f'<details><summary>{esc(checked["title"])}</summary><p>{esc(checked["condition"])}</p>'
                     f'<form data-unit-formula="{esc(ident)}"><div class="unit-formula-grid">{"".join(inputs)}</div>'
                     f'<button type="submit" class="ui-button">▶ {esc(words["run"])}</button>'
                     f'<p role="status" class="ui-muted"></p><div class="unit-formula-grid">{"".join(results)}</div></form></details>')
    return "".join(cards)


def unit_panel(ui) -> dict[str, str]:
    """🧰 The 📐 card's maker (project_pages.py card_parts): its #panel of the one screen and tools/python/unit.json."""
    from scripts import application_assistance_ui as assistance
    application, _, application_link = assistance.definition()
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import chrome as psw_chrome, page as psw_page
    from scripts.cli_support import rich_markdown as rich   # 📝 the site's rich Markdown, one per process (#622)
    import markdown as md   # 🖍️ the unit mark's colors are Markdown's own stylesheet
    text = rich.read("docs/site.md#unit-studio")
    title, words, _ = rich.app_words(text, "unit-studio")
    data = rich.app_data(text, "unit-studio")
    # 🧮 the examples are one ``calculation`` value, written as in any other manuscript; a row that is not what its writer expected stops the build
    examples = [row | {"fill": row["expression"] + (f' -> {row["unit"]}' if row.get("unit") else "")}
                for row in rich._equation_unitcalc().calculate(data["calculation"])["results"]]
    if wrong := [row["label"] for row in examples if not row["ok"]]:
        raise ValueError(f"📐 見込みと違う見本: {wrong}")
    formulas = formula_cases(data, rich._equation_unitcalc())
    digits = data["digits"]
    if not isinstance(digits, list) or any(type(n) is not int or not 1 <= n <= 15 for n in digits) or len(set(digits)) != len(digits) or 15 not in digits:
        raise ValueError("電卓の表示有効桁は1〜15、既定15")
    digit_options = "".join(f'<option value="{n}"{" selected" if n == 15 else ""}>{n}</option>' for n in digits)
    wolfram = rich._module("makimono_wolfram", ROOT / "vendor/wolfram.py")   # 🐺 how to call it is MAKIMONO's; the questions are the manuscript's
    layout = rich.app_layout(text, "unit-studio", "workspace")
    design = rich.app_design(ui, text, "unit-studio", layout["workspace"], movable=(),
                                variables=("--ui-unit-gap", "--ui-unit-answer-size"), label="入力モード")
    said = {name: html.escape(value, quote=True) for name, value in words.items()}
    record = units_in_use()
    labels = [source["label"] for source in record["sources"]]
    # 📚 the same examples as the page's samples; the blank first one is the empty field the page opens with
    picker = rich.library_picker(ui, [("", words["own"]), *((row["fill"], row["label"]) for row in examples)], id="unit-studio-case",
                                 library=[{"case": "", "note": words["own_note"]}, *({"case": row["fill"], "note": row["premise"]} for row in examples)])
    def key(name, label=None):
        name = html.escape(str(name), quote=True)
        return f'<button type="button" class="ui-button" data-unit-studio-key="{name}"' + (
            f' aria-label="{said[label]}"' if label else "") + f'>{name}</button>'

    named = {"⌫": "erase", "C": "clear", "=": "run"}
    pad = "".join(key(name, named.get(name)) for row in data["pad"] for name in str(row).split())
    drawers = "".join(f'<div class="unit-studio-row" role="group" aria-label="{html.escape(row["label"], quote=True)}">'
                      f'<span title="{html.escape(row["label"], quote=True)}">{html.escape(row["icon"], quote=False)}</span>'
                      + "".join(key(name) for name in str(row["keys"]).split()) + "</div>" for row in data["drawers"])
    asked = "".join(f'<a class="ui-button" target="_blank" rel="noopener noreferrer" translate="no" title="{html.escape(row["question"], quote=True)}" '
                    f'href="{html.escape(wolfram.read("link", {"query": row["question"]})["url"], quote=True)}">{html.escape(row["label"], quote=False)} ↗</a>'
                    for row in data["wolfram"])
    handoff = wolfram.read("handoff", {"query": examples[0]["fill"]})   # 🔗 only its address is used here: the text is copied in the page

    def unit(name):   # 🖍️ the same mark a unit has in a sentence (Markdown's .md-unit)
        return f'<span class="md-unit">{html.escape(name, quote=False)}</span>'

    rows = "".join(
        "<tr><td>" + (f'<button type="button" class="ui-button" data-unit-studio-fill="1 {html.escape(row["unit"], quote=True)}" translate="no">'
                      f'{unit(row["unit"])}</button>' if row["dim"] else unit(row["unit"]))
        + f'</td><td translate="no">{unit(row["dim"]) if row["dim"] else html.escape(words["unknown"], quote=False)}</td>'
        + "".join(f"<td>{row[label]}</td>" for label in labels) + "</tr>" for row in record["units"])
    head = f'<tr><th scope="col">{said["unit"]}</th><th scope="col">{said["dimension"]}</th>' + "".join(
        f'<th scope="col">{html.escape(name, quote=False)}</th>' for name in words["units_in"].split(" / ")) + "</tr>"
    body = (f'<main class="ui-page" id="unit-studio-panel"{design["root"]}><h1>{html.escape(title, quote=False)}</h1>'
            + assistance.panel(application, application_link) + picker + design["chooser"] + f'<div class="ui-studio-row" id="unit-studio-input-row"><input type="text" class="ui-input" id="unit-studio-expr" translate="no" autocomplete="off" autocapitalize="off" '
            f'spellcheck="false" enterkeyhint="go" placeholder="{said["placeholder"]}" aria-label="{said["expression"]}">'
            f'<div class="unit-studio-chips" id="unit-studio-tries" role="group" aria-label="{said["tries"]}" translate="no"></div>'
            f'<button type="button" class="ui-button" id="unit-studio-run" title="{said["run"]}">▶ {said["run"]}</button>'
            f'<a class="ui-button" id="unit-studio-wolfram" target="_blank" rel="noopener noreferrer" href="{html.escape(handoff["open_url"], quote=True)}" '
            f'aria-label="{said["wolfram"]}" title="{said["wolfram"]}">🐺 ↗</a></div>'
            '<section data-unit-handwriting aria-label="手書き数字入力"><h2>✍️ 手書き数字を認識</h2>'
            '<p>置き換える文字を選んでから数字を書く。候補は確定するまで式に入りません。</p>'
            '<div id="unit-hand-target" data-hand-target></div><button type="button" class="ui-button" data-hand-all>式全体を選択</button>'
            '<p data-hand-selection role="status"></p>'
            '<canvas width="320" height="128" data-hand-pad aria-label="手書き数字"></canvas>'
            '<div class="ui-studio-row"><button type="button" class="ui-button" data-hand-clear>書き直す</button>'
            '<button type="button" class="ui-button" data-hand-read>認識</button>'
            '<label>認識した文字 <input type="text" class="ui-input" data-hand-draft inputmode="decimal" autocomplete="off" placeholder="例: 12.5"></label>'
            '<button type="button" class="ui-button" data-hand-confirm disabled>確定</button></div><p data-hand-status role="status"></p></section>'
            f'<div data-unit-studio-workspace data-ui-design-workspace><div data-ui-design-region="answer" data-ui-design-live>'
            f'<label for="unit-studio-digits" title="{said["digits_note"]}">{said["digits"]} '
            f'<select class="ui-input" id="unit-studio-digits">{digit_options}</select></label>'
            f'<p id="unit-studio-status" class="ui-muted" role="status"></p>'
            f'<div class="unit-studio-display" role="group" aria-label="{said["answer"]}" translate="no"><output id="unit-studio-shown" for="unit-studio-expr" data-placeholder="{said["answer_empty"]}"></output>'
            f'<pre id="unit-studio-out"></pre></div></div>'
            f'<div id="unit-studio-keys" data-ui-design-region="keys" data-ui-design-live translate="no"><div class="unit-studio-pad" role="group" aria-label="{said["keys"]}">{pad}</div><div class="unit-studio-drawers">{drawers}'
            f'<div class="unit-studio-row" id="unit-studio-asked" role="group" aria-label="{said["asked"]}"><span title="{said["asked"]}">🐺</span>{asked}</div></div></div>'
            f'<details id="unit-studio-formulas" data-ui-design-region="formulas" data-ui-design-live><summary>{said["formulas"]}</summary>'
            + formula_html(formulas, words) + '</details>'
            f'<details id="unit-studio-units" data-ui-design-region="units" data-ui-design-live><summary>{said["units"]}（{len(record["units"])}）</summary>'
            f'<p class="ui-muted">{said["units_note"]}</p>'
            f'<div class="unit-studio-scroll"><table class="unit-studio-table"><thead>{head}</thead><tbody>{rows}</tbody></table></div></details></div>'
            + f'<noscript><p>{said["noscript"]}</p></noscript></main>')
    rooms = rich.room_bundles(python_sources(), SOURCES)   # 📦 the room module is the bundle other rooms load too
    config = json.dumps({"pyodide": rich._module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"],
                         "sources": ["./" + path.removeprefix("tools/") for path in rooms],   # 🧰 from tools/
                         "application": application,
                         "formulas": {key: source for key, (source, _) in formulas.items()},
                         "words": {name: words[name] for name in ("booting", "failed", "prefix", "copied", "not_copied", "formula_pending", "formula_invalid", "formula_updated")}}, ensure_ascii=False).replace("</", "<\\/")
    page = psw_page.render_document(
        title=title, css=psw_sources.bundled_css() + rich.notation_css(body, md) + CSS + rich.LIBRARY_PICKER_CSS + design["css"],
        trusted_html=body + f'<script type="application/json" id="unit-studio-config">{config}</script>'
        + psw_chrome.chrome_rows_script({"settings": [*design["settings"], rich.emoji_sign_row("switch.steps", "steps", False)]})   # 🔘 🪜 under the header's 🔘 button; the sign is TaxOntOy's
        + _psw_shared.module_script(SCRIPT + assistance.SCRIPT))
    page = psw_page.add_part(page, {"js": rich.document_design_js(design, "unit-studio-panel")})   # ⚙️ the shared preference binder
    return {"tools/#unit-studio": page, **{path: json.dumps(files, ensure_ascii=False) for path, files in rooms.items()}}
