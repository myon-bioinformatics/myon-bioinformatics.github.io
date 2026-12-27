"""📐 単位付き算出工房: Aoi's unitcalc, run in the page (Pyodide), on the one 🧰 Tools screen.

The arithmetic, the unit table and the reading of names such as ``length_m`` are Aoi's ``unitcalc.answer`` (vendored at
``vendor/unitcalc.py``, pinned by vendor.lock.json); the list of units that SciSeqInfSuites, FluidFullSpeedSimulation and Aoi
use is Aoi's record ``vendor/units-in-use.toon``. This site only places an input, the answer and that list around them: its
words and examples are the manuscript's (``docs/site.md#unit-studio``). No unit, factor or dimension is written here.
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = "tools/python/unit.json"   # 🐍 fetched when the room starts (the first ▶)

# 🐍 MAKIMONO's room (PySaiyanWeBoo's async-task.js) calls unitcalc.answer(text, digits, steps); the page keeps no arithmetic.
SCRIPT = r"""import {pythonRoom} from "./vendor/pswb/js/async-task.js";
const cfg = JSON.parse(document.querySelector("#unit-studio-config").textContent);
const home = document.getElementById("unit-studio-expr").closest("main") ?? document;
const $ = id => home.querySelector("#unit-studio-" + id);
const input = $("expr"), out = $("out"), status = $("status"), run = $("run");
let room;
// 🖍️ the answer's unit and dimension (unitcalc's own strings) get the mark a unit has in a sentence; the rest stays text
const marked = (line, units) => {
  const known = units.filter(Boolean).sort((a, b) => b.length - a.length).map(u => u.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!known.length) return [line];
  return line.split(new RegExp("(?<=^|\\s)(" + known.join("|") + ")(?=\\s|$)")).map((part, index) => {
    if (index % 2 === 0) return part;
    const unit = document.createElement("span");
    unit.className = "md-unit";
    unit.textContent = part;
    return unit;
  });
};
// 🪜 途中式 is a switch under the header's 🔘 button (a row of this page): PySaiyanWeBoo's chrome keeps it and says it on <html>
const steps = () => (document.documentElement.dataset.uiOn || "").split(" ").includes("steps");
const answer = async () => {
  const text = input.value.trim();
  if (!text) return;
  run.disabled = true;
  try {
    room ??= pythonRoom({runtime: cfg.pyodide, sources: cfg.sources, module: "makimono_pyodide"});
    if (!room.ready) { status.textContent = cfg.words.booting; await room.boot(); }
    const got = JSON.parse(await room.call("invoke_json", ["unitcalc", "answer",
      JSON.stringify({args: [text], kwargs: {steps: steps()}})]));
    out.replaceChildren("▸ " + text, ...got.lines.flatMap(line => ["\n", ...marked(line, [got.unit, got.dimensionless ? "" : got.dim])]));
    out.dataset.ok = String(got.ok);
    status.textContent = "";
  } catch (error) {
    room = undefined;
    out.textContent = "";
    status.textContent = cfg.words.failed;
  } finally {
    run.disabled = false;
  }
};
run.addEventListener("click", answer);
document.addEventListener("ui-chrome-action", event => { if (event.detail?.key === "steps") answer(); });
input.addEventListener("keydown", event => { if (event.key === "Enter") answer(); });
home.addEventListener("click", event => {
  const pick = event.target.closest("[data-unit-studio-fill]");
  if (!pick) return;
  input.value = pick.dataset.unitStudioFill;
  input.focus();
  if (pick.dataset.unitStudioRun !== undefined) answer();
});
"""
# 📐 ⚙️ 画面デザイン (docs/site.md#unit-studio design): only the gap and the answer's size change; the input, answer and list stay.
CSS = ("#unit-studio-expr{flex:1 1 16rem;min-width:0;font:inherit;padding:8px}"
       "[data-unit-studio-workspace],[data-unit-studio-workspace]>[data-ui-design-region]{display:grid;gap:var(--ui-unit-gap,8px);min-width:0}"
       # 📱 the wide unit list scrolls inside its box, never the page: a <details> lays its body out in ::details-content where the
       #    browser has it, and as direct children where it does not (two rules: an unknown pseudo-element drops its whole rule)
       "[data-unit-studio-workspace]>[data-ui-design-region]>*{min-width:0}[data-unit-studio-workspace]>details::details-content{min-width:0}"
       "#unit-studio-out{white-space:pre-wrap;overflow-wrap:anywhere;min-height:4.5em;padding:8px;border:1px solid #8884;border-radius:8px;"
       "font-size:var(--ui-unit-answer-size,16px)}"
       ".unit-studio-chips{display:flex;flex-wrap:wrap;gap:var(--ui-unit-gap,8px)}"
       ".unit-studio-scroll{overflow-x:auto}.unit-studio-table{border-collapse:collapse;width:100%}"
       ".unit-studio-table th,.unit-studio-table td{padding:4px 8px;border-bottom:1px solid #8884;text-align:right}"
       ".unit-studio-table th:first-child,.unit-studio-table td:first-child,.unit-studio-table td:nth-child(2){text-align:left}")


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
    from scripts.cli_support import rich_markdown as rich   # 📝 the site's rich Markdown, one per process (#622)
    import markdown as md   # 🖍️ the unit mark's colors are Markdown's own stylesheet
    text = rich.read("docs/site.md#unit-studio")
    title, words, _ = rich.app_words(text, "unit-studio")
    examples = rich.app_data(text, "unit-studio")["examples"]
    layout = rich.app_layout(text, "unit-studio", "workspace")
    design = rich.app_design(ui, text, "unit-studio", layout["workspace"], movable=(),
                                variables=("--ui-unit-gap", "--ui-unit-answer-size"))
    said = {name: html.escape(value, quote=True) for name, value in words.items()}
    record = units_in_use()
    labels = [source["label"] for source in record["sources"]]
    reviewed = rich._equation_unitcalc().review_calculation_examples(examples)
    chips = "".join(
        f'<article class="ui-card" data-example-kind="{kind}"><strong>{html.escape(row["label"])}</strong>'
        f'<p>{html.escape(row["premise"])}</p>'
        f'<button type="button" class="ui-button" data-unit-studio-fill="{html.escape(row["expression"], quote=True)}" '
        f'data-unit-studio-run>{html.escape(row["expression"], quote=False)}</button></article>'
        for row, kind, _ in reviewed)
    def unit(name):   # 🖍️ the same mark a unit has in a sentence (Markdown's .md-unit)
        return f'<span class="md-unit">{html.escape(name, quote=False)}</span>'

    rows = "".join(
        "<tr><td>" + (f'<button type="button" class="ui-button" data-unit-studio-fill="1 {html.escape(row["unit"], quote=True)}" translate="no">'
                      f'{unit(row["unit"])}</button>' if row["dim"] else unit(row["unit"]))
        + f'</td><td translate="no">{unit(row["dim"]) if row["dim"] else html.escape(words["unknown"], quote=False)}</td>'
        + "".join(f"<td>{row[label]}</td>" for label in labels) + "</tr>" for row in record["units"])
    head = f'<tr><th scope="col">{said["unit"]}</th><th scope="col">{said["dimension"]}</th>' + "".join(
        f'<th scope="col" translate="no">{html.escape(label, quote=False)}</th>' for label in labels) + "</tr>"
    body = (f'<main class="ui-page" id="unit-studio-panel"{design["root"]}><h1>{html.escape(title, quote=False)}</h1>'
            + design["chooser"] + f'<div class="ui-studio-row"><input type="text" id="unit-studio-expr" translate="no" autocomplete="off" autocapitalize="off" '
            f'spellcheck="false" enterkeyhint="go" placeholder="{said["placeholder"]}" aria-label="{said["expression"]}">'
            f'<button type="button" class="ui-button" id="unit-studio-run" aria-label="{said["run"]}">▶</button></div>'
            f'<div data-unit-studio-workspace data-ui-design-workspace><div data-ui-design-region="answer" data-ui-design-live>'
            f'<p id="unit-studio-status" class="ui-muted" role="status"></p>'
            f'<pre id="unit-studio-out" role="status" aria-label="{said["answer"]}" translate="no"></pre>'
            f'<details data-example="true"><summary>{said["examples"]}・前提を開く</summary><div class="unit-studio-chips" aria-label="{said["examples"]}">{chips}</div></details></div>'
            f'<details id="unit-studio-units" data-ui-design-region="units" data-ui-design-live><summary>{said["units"]}（{len(record["units"])}）</summary>'
            f'<p class="ui-muted">{said["units_note"]}</p>'
            f'<div class="unit-studio-scroll"><table class="unit-studio-table"><thead>{head}</thead><tbody>{rows}</tbody></table></div></details></div>'
            f'<noscript><p>{said["noscript"]}</p></noscript></main>')
    rooms = rich.room_bundles(python_sources(), SOURCES)   # 📦 the room module is the bundle other rooms load too
    config = json.dumps({"pyodide": rich._module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"],
                         "sources": ["./" + path.removeprefix("tools/") for path in rooms],   # 🧰 from tools/
                         "words": {name: words[name] for name in ("booting", "failed")}}, ensure_ascii=False).replace("</", "<\\/")
    page = ui.render_document(
        title=title, css=ui.bundled_css() + rich.notation_css(body, md) + CSS + design["css"],
        trusted_html=body + f'<script type="application/json" id="unit-studio-config">{config}</script>'
        + ui.chrome_rows_script({"settings": [*design["settings"], {"label": said["steps"], "key": "steps", "on": False}]})   # 🔘 🪜 under the header's 🔘 button
        + ui.module_script(SCRIPT))
    page = ui.add_part(page, {"js": rich.document_design_js(design, "unit-studio-panel")})   # ⚙️ the shared preference binder
    return {"tools/#unit-studio": page, **{path: json.dumps(files, ensure_ascii=False) for path, files in rooms.items()}}
