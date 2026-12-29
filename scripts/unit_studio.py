"""📐 単位付き算出工房: Aoi's unitcalc, run in the page (Pyodide), on the one 🧰 Tools screen.

The arithmetic, the unit table and the reading of names such as ``length_m`` are Aoi's ``unitcalc.answer`` (vendored at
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
SOURCES = "tools/python/unit.json"   # 🐍 fetched when the room starts (the first ▶)

# 🐍 MAKIMONO's room (PySaiyanWeBoo's async-task.js) calls unitcalc.answer(text, steps, unit); the page keeps no arithmetic.
#    🔒 The value stays inside unitcalc; the 🔁 prefix pull-downs only ask for the same value in another unit.
SCRIPT = r"""import {pythonRoom} from "./vendor/pswb/js/async-task.js";
import {copyText} from "./vendor/pswb/js/ui.js";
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
  shown.dataset.ok = String(got.ok);
  if (focus !== undefined) shown.children[focus]?.focus();
};
// 🪜 途中式 is a switch under the header's 🔘 button (a row of this page): PySaiyanWeBoo's chrome keeps it and says it on <html>
const steps = () => (document.documentElement.dataset.uiOn || "").split(" ").includes("steps");
const answer = async ({unit = null, focus, live = false} = {}) => {
  clearTimeout(timer);
  const text = input.value.trim(), mine = ++turn;
  if (!text) { clearResult(); status.textContent = ""; run.disabled = false; return; }
  if (!live) run.disabled = true;
  try {
    room ??= pythonRoom({runtime: cfg.pyodide, sources: cfg.sources, module: "makimono_pyodide"});
    if (!room.ready) { status.textContent = cfg.words.booting; await room.boot(); }
    const got = JSON.parse(await room.call("invoke_json", ["unitcalc", "answer",
      JSON.stringify({args: [text], kwargs: {steps: steps(), unit}})]));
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
document.addEventListener("ui-chrome-action", event => { if (event.detail?.key === "steps") answer(); });
input.addEventListener("input", typed);
input.addEventListener("keydown", event => { if (event.key === "Enter" && !event.isComposing) { clearTimeout(timer); answer(); } });
$("wolfram").addEventListener("click", () => {           // 🐺 copied inside the press; the link itself opens the site
  const text = input.value.trim();
  if (text) copyText(last?.expr === text ? last.ask : text).then(
    () => { status.textContent = cfg.words.copied; }, () => { status.textContent = cfg.words.not_copied; });
});
$("keys").addEventListener("pointerdown", event => { if (event.target.closest("[data-unit-studio-key]")) event.preventDefault(); });   // 📱 the phone keyboard stays as it is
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
  if (!pick) return;
  input.value = pick.dataset.unitStudioFill;
  typed(); input.focus();
  if (pick.dataset.unitStudioRun !== undefined) answer();
});
"""
# 📐 ⚙️ 画面デザイン (docs/site.md#unit-studio design): only the gap and the answer's size change; the input, answer and list stay.
CSS = ("#unit-studio-expr{flex:1 1 16rem;min-width:0}"
       "[data-unit-studio-workspace],[data-unit-studio-workspace]>[data-ui-design-region]{display:grid;gap:var(--ui-unit-gap,8px);min-width:0}"
       # 📱 the wide unit list scrolls inside its box, never the page: a <details> lays its body out in ::details-content where the
       #    browser has it, and as direct children where it does not (two rules: an unknown pseudo-element drops its whole rule)
       "[data-unit-studio-workspace]>[data-ui-design-region]>*{min-width:0}[data-unit-studio-workspace]>details::details-content{min-width:0}"
       ".unit-studio-display{padding:8px 16px;border:1px solid #8884;border-radius:8px;min-height:96px;min-width:0}"
       "#unit-studio-shown{display:block;font-size:calc(var(--ui-unit-answer-size,16px) * 1.5);overflow-wrap:anywhere;min-height:1.5em}"
       "#unit-studio-shown select{font:inherit;color:inherit;background:transparent;border:1px solid #8884;border-radius:8px;padding:0 4px;min-height:40px}"
       "#unit-studio-shown select option{color:CanvasText;background:Canvas}"
       "#unit-studio-out{white-space:pre-wrap;overflow-wrap:anywhere;margin:8px 0 0;font-size:var(--ui-unit-answer-size,16px)}"
       ".unit-studio-pad{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;max-width:480px}"
       ".unit-studio-pad .ui-button,.unit-studio-row .ui-button{min-height:40px;min-width:40px;padding:0 8px;touch-action:manipulation}"
       ".unit-studio-row{display:flex;align-items:center;gap:8px;overflow-x:auto;padding-bottom:4px}.unit-studio-row>*{flex:none}"
       ".unit-studio-chips{display:flex;flex-wrap:wrap;gap:var(--ui-unit-gap,8px)}.unit-studio-chips:empty{display:none}"
       "#unit-studio-keys .ui-shelf-row>li{grid-template-rows:auto 1fr auto;justify-items:start}#unit-studio-keys .ui-shelf-row .ui-button{max-width:100%;overflow-wrap:anywhere;text-align:start}"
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
            "unitcalc.py": (root / "vendor/unitcalc.py").read_text(encoding="utf-8")}


def unit_panel(ui) -> dict[str, str]:
    """🧰 The 📐 card's maker (project_pages.py card_parts): its #panel of the one screen and tools/python/unit.json."""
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
    wolfram = rich._module("makimono_wolfram", ROOT / "vendor/wolfram.py")   # 🐺 how to call it is MAKIMONO's; the questions are the manuscript's
    layout = rich.app_layout(text, "unit-studio", "workspace")
    design = rich.app_design(ui, text, "unit-studio", layout["workspace"], movable=(),
                                variables=("--ui-unit-gap", "--ui-unit-answer-size"))
    said = {name: html.escape(value, quote=True) for name, value in words.items()}
    record = units_in_use()
    labels = [source["label"] for source in record["sources"]]
    chips = "".join(
        f'<li class="ui-card" data-example-kind="{row["kind"]}"><strong>{html.escape(row["label"])}</strong>'
        f'<p>{html.escape(row.get("premise", ""))}</p>'
        f'<button type="button" class="ui-button" data-unit-studio-fill="{html.escape(row["fill"], quote=True)}" '
        f'data-unit-studio-run>{html.escape(row["fill"], quote=False)}</button></li>'
        for row in examples)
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
                    f'href="{html.escape(wolfram.read("link", {"query": row["question"]})["url"], quote=True)}">🐺 {html.escape(row["label"], quote=False)} ↗</a>'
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
            + design["chooser"] + f'<div class="ui-studio-row"><input type="text" class="ui-input" id="unit-studio-expr" translate="no" autocomplete="off" autocapitalize="off" '
            f'spellcheck="false" enterkeyhint="go" placeholder="{said["placeholder"]}" aria-label="{said["expression"]}">'
            f'<button type="button" class="ui-button" id="unit-studio-run" aria-label="{said["run"]}">▶</button>'
            f'<a class="ui-button" id="unit-studio-wolfram" target="_blank" rel="noopener noreferrer" href="{html.escape(handoff["open_url"], quote=True)}" '
            f'aria-label="{said["wolfram"]}" title="{said["wolfram"]}">🐺 ↗</a></div>'
            f'<div data-unit-studio-workspace data-ui-design-workspace><div data-ui-design-region="answer" data-ui-design-live>'
            f'<p id="unit-studio-status" class="ui-muted" role="status"></p>'
            f'<div class="unit-studio-display" role="group" aria-label="{said["answer"]}" translate="no"><output id="unit-studio-shown" for="unit-studio-expr"></output>'
            f'<pre id="unit-studio-out"></pre></div><div class="unit-studio-chips" id="unit-studio-tries" aria-label="{said["tries"]}" translate="no"></div></div>'
            f'<div id="unit-studio-keys" data-ui-design-region="keys" data-ui-design-live translate="no"><div class="unit-studio-pad" role="group" aria-label="{said["keys"]}">{pad}</div>{drawers}'
            f'<details data-example="true"><summary>{said["examples"]}（{len(examples)}）</summary><ul class="ui-shelf-row" tabindex="0" aria-label="{said["examples"]}">{chips}</ul></details>'
            f'<details id="unit-studio-asked"><summary>{said["asked"]}</summary><p class="ui-muted">{said["asked_note"]}</p><div class="unit-studio-chips">{asked}</div></details></div>'
            f'<details id="unit-studio-units" data-ui-design-region="units" data-ui-design-live><summary>{said["units"]}（{len(record["units"])}）</summary>'
            f'<p class="ui-muted">{said["units_note"]}</p>'
            f'<div class="unit-studio-scroll"><table class="unit-studio-table"><thead>{head}</thead><tbody>{rows}</tbody></table></div></details></div>'
            f'<noscript><p>{said["noscript"]}</p></noscript></main>')
    rooms = rich.room_bundles(python_sources(), SOURCES)   # 📦 the room module is the bundle other rooms load too
    config = json.dumps({"pyodide": rich._module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"],
                         "sources": ["./" + path.removeprefix("tools/") for path in rooms],   # 🧰 from tools/
                         "words": {name: words[name] for name in ("booting", "failed", "prefix", "copied", "not_copied")}}, ensure_ascii=False).replace("</", "<\\/")
    page = psw_page.render_document(
        title=title, css=psw_sources.bundled_css() + rich.notation_css(body, md) + CSS + design["css"],
        trusted_html=body + f'<script type="application/json" id="unit-studio-config">{config}</script>'
        + psw_chrome.chrome_rows_script({"settings": [*design["settings"], rich.emoji_sign_row("switch.steps", "steps", False)]})   # 🔘 🪜 under the header's 🔘 button; the sign is TaxOntOy's
        + _psw_shared.module_script(SCRIPT))
    page = psw_page.add_part(page, {"js": rich.document_design_js(design, "unit-studio-panel")})   # ⚙️ the shared preference binder
    return {"tools/#unit-studio": page, **{path: json.dumps(files, ensure_ascii=False) for path, files in rooms.items()}}
