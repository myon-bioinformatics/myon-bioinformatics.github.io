"""The rehearsal UI only: Aoi computes the state and DRAW draws it."""
import hashlib
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = "stick-studio"
ROOM = "tools/stick-studio/python.json"

SCRIPT = r"""import {pythonRoom} from "./vendor/pswb/js/async-task.js";
const root = document.getElementById("stick-studio-panel");
const cfg = JSON.parse(document.getElementById("stick-studio-config").textContent);
const $ = id => root.querySelector("#stick-studio-" + id);
const controls = [...root.querySelectorAll("[data-stick-control]")];
let state = cfg.initial, result = cfg.result, room, busy = false, generation = 0;
let settledStatus = $("status").textContent;
const val = (v,n=1) => v === null ? cfg.words.unknown : Number(v).toFixed(n);
const role = id => state.actors.find(a => a.id === id)?.role ?? cfg.words.unknown;
const draw = got => {
  result = got; state = got.state;
  $("role").value = state.selected; $("step").value = String(state.step);
  const current = state.actors.find(a => a.id === state.selected);
  $("position").textContent = current.role + ": (" + val(current.x_m) + ", " + val(current.y_m) + ") m / " + val(current.heading_deg) + "°";
  $("cue").textContent = got.step.cue;
  $("reply").textContent = got.step.reply;
  $("focus-name").textContent = got.attention.role;
  $("focus").disabled = !got.attention.can_turn;
  $("scene").innerHTML = got.svg;
  $("rows").replaceChildren(...got.view.map(v => {
    const tr = document.createElement("tr");
    tr.dataset.actor = v.actor; tr.dataset.visible = String(v.in_view);
    for (const label of [v.role, val(v.distance_m,2)+" m", v.relative_deg === null ? cfg.words.unknown : val(v.relative_deg)+"°",
      v.in_view === null ? cfg.words.unknown : cfg.words[v.in_view ? "inside" : "outside"]]) {
      const td = document.createElement("td"); td.textContent = label; tr.append(td);
    }
    return tr;
  }));
  $("sound").textContent = got.sound.status === "estimated" ?
    role(got.sound.speaker) + " / " + val(got.sound.distance_m,2) + " m / " + val(got.sound.level_db) + " dB" :
    cfg.words[got.sound.status];
  $("sound").dataset.status = got.sound.status;
  root.dataset.step = String(state.step);
  root.dataset.selected = state.selected;
};
const enableControls = () => {
  controls.forEach(c => c.disabled = false); $("focus").disabled = !result.attention.can_turn;
};
const restoreControls = () => {
  $("role").value = state.selected; $("step").value = String(state.step);
  $("status").textContent = settledStatus;
  busy = false; enableControls();
};
const leave = () => {
  if (!room) return;
  generation++;
  room.close(); room = undefined;
  restoreControls();
};
for (const event of ["ui-chrome-view", "ui-view-loading"]) {
  document.addEventListener(event, ev => {
    if (ev.detail?.name && ev.detail.name !== "stick-studio") leave();
  });
}
addEventListener("pagehide", leave);
async function act(action, reset = false) {
  if (busy) return;
  const version = ++generation;
  busy = true; controls.forEach(c => c.disabled = true);
  try {
    $("status").textContent = cfg.words.booting;
    room ??= pythonRoom({runtime: cfg.pyodide, sources: cfg.sources, module:"makimono_pyodide"});
    const currentRoom = room;
    if (!currentRoom.ready) await currentRoom.boot();
    if (version !== generation) return;
    const ask = async (module, name, given) => JSON.parse(await currentRoom.call("invoke_json", [module, name, JSON.stringify(given)]));
    const got = await ask("stick_layout", "render_experience", {args: [reset ? cfg.initial : state, action]});
    // 🌗 The same DRAW figure as the first paint: it follows the page's light or dark by itself.
    const figure = await ask("dragowing", "spatial_figure", {kwargs: got.spatial});
    got.svg = await ask("dragowing", "figure_themed_svg", {args: [figure], kwargs: {label:
      got.state.actors.find(a => a.id === got.state.selected).role + " / " + got.step.cue}});
    if (version !== generation) return;
    draw(got);
    settledStatus = $("status").textContent = cfg.words.ready;
  } catch(error) {
    if (version !== generation) return;
    $("role").value = state.selected; $("step").value = String(state.step);
    settledStatus = $("status").textContent = cfg.words.failed;
  } finally {
    if (version === generation) { busy = false; enableControls(); }
  }
}
$("role").addEventListener("change", () => act({kind:"select",id:$("role").value}));
$("step").addEventListener("change", () => act({kind:"step",index:Number($("step").value)}));
// 🗂️ A field filled from outside (例の工房の ▶) opens the tab it stands in.
for (const [at, panel] of [...root.querySelectorAll(":scope>[data-ui-tabs]>.ui-tab-panel")].entries())
  panel.addEventListener("change", () => { root.querySelectorAll(":scope>[data-ui-tabs]>.ui-tab-row input")[at].checked = true; });
root.addEventListener("click", ev => {
  const button = ev.target.closest("[data-stick-action]");
  if (!button) return;
  if (button.dataset.stickAction === "reset") return act(null,true);
  act(JSON.parse(button.dataset.stickAction));
});
"""

CSS = """#stick-studio-panel{min-width:0}
#stick-studio-panel .stick-controls{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
#stick-studio-panel .stick-controls>*{min-width:0;max-width:100%}
#stick-studio-panel :is(.ui-button,.ui-input){min-height:44px;max-width:100%}
#stick-studio-scene{width:clamp(704px,100%,760px);margin:auto}
#stick-studio-scene svg{display:block;width:100%;height:auto}
#stick-studio-panel .stick-table{overflow-x:auto}
#stick-studio-panel table{width:100%;border-collapse:collapse}
#stick-studio-panel th,#stick-studio-panel td{padding:6px;border-bottom:1px solid var(--ui-border);text-align:left}
#stick-studio-panel [data-visible=true]{font-weight:600}
#stick-studio-panel h2{margin:0 0 8px;font-size:1.125rem}
#stick-studio-panel :is(.stick-rehearsal,.stick-rehearsal>div) p{margin:0 0 8px}
#stick-studio-panel .stick-rehearsal{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;margin:8px 0 0}
#stick-studio-scene svg{margin-block:-32px 0}   /* the figure's own empty top */
#stick-scene{margin:0}
#stick-scene>h2{display:none}   /* 🗂️ its tab says it */
/* ↔️ the buttons stand over the plan they move; on a wide screen the parts pair up in rows instead of one tall column */
@media(min-width:901px){
  #stick-studio-panel .stick-rehearsal{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
  #stick-studio-panel .stick-rehearsal>.stick-table{grid-column:1/-1}
  #stick-scene .ui-preview-controls{grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px 16px;align-items:end}
  #stick-scene .ui-preview-controls>:is(.ui-params,label:has(textarea)){grid-row:span 3}
}
#stick-scene:has(#stick-fit:checked) .ui-preview-screen figure.dragowing-figure svg {max-width:100%!important;height:auto}
"""

def python_sources():
    from scripts.cli_support import rich_markdown as rich
    drawing = {name: path for name, path in rich._room_paths().items() if name.startswith(
        ("dragowing.py", "dragolib/", "vendor/cli_args/", "vendor/sakanalytics/", "vendor/ssislib/"))}
    return {**{name: Path(path).read_text(encoding="utf-8") for name, path in drawing.items()},
            "cli_args.py": Path(drawing["vendor/cli_args/cli_args.py"]).read_text(encoding="utf-8"),
            "makimono_pyodide.py": Path(rich._room_paths()["makimono_pyodide.py"]).read_text(encoding="utf-8"),
            "stick_layout.py": (ROOT / "vendor/stick_layout.py").read_text(encoding="utf-8"),
            **{f"ssislib/{name}": (ROOT / "vendor/ssislib" / name).read_text(encoding="utf-8")
               for name in ("__init__.py", "vacuum_validation.py", "sound_intensity_reference.py")}}

def initial_result(state=None):
    from scripts.cli_support import rich_markdown as rich
    if str(ROOT / "vendor") not in sys.path:
        sys.path.insert(0, str(ROOT / "vendor"))
    model = rich._module("stick_layout", ROOT / "vendor/stick_layout.py")
    if state is None:
        source = (ROOT / "vendor/stick-experience.md").read_text(encoding="utf-8")
        state = rich.toon_block(source, "expected Aoi experience TOON")["experience"]
    got = model.project_experience(state)
    draw = rich._dragowing()
    role = next(a["role"] for a in got["state"]["actors"] if a["id"] == got["state"]["selected"])
    got["svg"] = draw.figure_themed_svg(draw.spatial_figure(**got["spatial"]), label=f'{role} / {got["step"]["cue"]}')   # 🌗 follows the page
    return got

def stick_scene(title):
    """🖼️ The five posture and sense scenes under ``title``: project the verified record; Aoi owns the scene data and SSIS/DRAW own its geometry."""
    from pswlib import forms as psw_forms
    import ascii_artist
    import pysaiyanweboo as ui
    from pswlib import render_market
    from scripts.cli_support import rich_markdown as rich

    destination = "vendor/stick-scene-replay.md"
    raw = (ROOT / destination).read_bytes()
    entries = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
    entry, = [row for row in entries if row["destination"] == destination]
    digest = hashlib.sha256(raw).hexdigest()
    if (entry["repository"] != "myon-bioinformatics/Aoi"
            or entry["source"] != "research/stick_scene_replay.md" or entry["sha256"] != digest):
        raise ValueError("stick scene does not match locked Aoi record")
    source = raw.decode("utf-8")
    record = rich.toon_block(source, "expected one Aoi stick scene record")
    if record.get("preview", {}).get("revision") != "stick-scene/1":
        raise ValueError("unsupported stick scene")
    # The record opens with this workshop's own name and its premises: here it is one section, whose premises docs/site.md folds below.
    fragment = rich.figure_css_once(rich.render_fragment(f"## {title}\n\n" + source[source.index("```toon\n"):], build_time={}))
    href = f'https://github.com/{entry["repository"]}/blob/{entry["commit"]}/{entry["source"]}'
    fit = psw_forms.checkbox("図全体を表示（文字は縮小）", id="stick-fit")
    fragment = fragment.replace('<section class="ui-preview"', fit + '<section class="ui-preview"', 1)
    return (f'<section id="stick-scene" class="ui-card ui-elements" data-stick-source-sha="{digest}">'
            f'{fragment}<p><a href="{html.escape(href, quote=True)}">📄 元の記録</a></p></section>',
            render_market.fragment_css(fragment, ascii_artist=ascii_artist))


def stick_panel(ui):
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import page as psw_page
    from scripts.cli_support import rich_markdown as rich
    title, words, _ = rich.app_words(rich.read("docs/site.md#stick-studio"), TOOL)
    e = lambda value: html.escape(str(value), quote=True)
    w = lambda key: e(words[key])
    got = initial_result()
    state = got["state"]
    def opt(value, label, selected):
        return f'<option value="{e(value)}"{" selected" if value == selected else ""}>{e(label)}</option>'
    def button(key, act):
        action = act if isinstance(act,str) else json.dumps(act,separators=(",",":"))
        disabled = " disabled" if key == "focus" and not got["attention"]["can_turn"] else ""
        return f'<button type="button" class="ui-button" id="stick-studio-{key}" data-stick-control data-stick-action="{e(action)}"{disabled}>{w(key)}</button>'
    def move(x=0,y=0,t=0):
        return dict(kind="move",dx_m=x,dy_m=y,turn_deg=t)
    roles = "".join(opt(a["id"],a["role"],state["selected"]) for a in state["actors"])
    steps = "".join(opt(i,f'{i+1}. {s["cue"]}',state["step"]) for i,s in enumerate(state["steps"]))
    current = next(a for a in state["actors"] if a["id"] == state["selected"])
    def relative(v):
        return w("unknown") if v["relative_deg"] is None else f'{v["relative_deg"]:.1f}°'
    def visibility(v):
        return w("unknown" if v["in_view"] is None else "inside" if v["in_view"] else "outside")
    rows = "".join(f'<tr data-actor="{e(v["actor"])}" data-visible="{json.dumps(v["in_view"])}"><td>{e(v["role"])}</td>'
                   f'<td>{v["distance_m"]:.2f} m</td><td>{relative(v)}</td><td>{visibility(v)}</td></tr>' for v in got["view"])
    sound = got["sound"]
    sound_text = w(sound["status"]) if sound["status"] != "estimated" else (
        e(next(a["role"] for a in state["actors"] if a["id"] == sound["speaker"]))
        + f' / {sound["distance_m"]:.2f} m / {sound["level_db"]:.1f} dB')
    lock = json.loads((ROOT / "vendor.lock.json").read_text())["files"]
    entry, = [r for r in lock if r["destination"] == "vendor/stick-experience.md"]
    link = f'https://github.com/{entry["repository"]}/blob/{entry["commit"]}/{entry["source"]}'
    poses, poses_css = stick_scene(words["poses"])
    rehearsal = (
            f'<div class="stick-controls"><label for="stick-studio-role">{w("role")}</label><select class="ui-input" id="stick-studio-role" data-stick-control>{roles}</select>'
            f'<label for="stick-studio-step">{w("step")}</label><select class="ui-input" id="stick-studio-step" data-stick-control>{steps}</select></div>'
            f'<section class="ui-card stick-rehearsal"><div><strong id="stick-studio-cue">{e(got["step"]["cue"])}</strong><p id="stick-studio-reply">{e(got["step"]["reply"])}</p>'
            f'<p>{w("position")}: <output id="stick-studio-position">{e(current["role"])}: ({current["x_m"]:.1f}, {current["y_m"]:.1f}) m / {current["heading_deg"]:.1f}°</output></p>'
            f'<p>{w("focus")}: <output id="stick-studio-focus-name">{e(got["attention"]["role"])}</output></p></div>'
            f'<div><h2>{w("movement")}</h2><div class="stick-controls">'
            + button("left",move(x=-.5))+button("right",move(x=.5))+button("forward",move(y=.5))+button("back",move(y=-.5))
            + button("turn_left",move(t=45))+button("turn_right",move(t=-45))+button("focus",{"kind":"focus"})+button("reset","reset")
            + '</div></div>'
            # ↔️ a narrow screen moves the plan sideways, not shrinks its words
            f'<div class="stick-table" role="region" tabindex="0" aria-label="{w("plan")}"><div id="stick-studio-scene">{got["svg"]}</div></div>'
            f'<div><h2>{w("view")}</h2><div class="stick-table"><table><thead><tr><th>{w("actor")}</th><th>{w("distance")}</th><th>{w("relative")}</th><th>{w("view")}</th></tr></thead>'
            f'<tbody id="stick-studio-rows">{rows}</tbody></table></div></div><div><h2>{w("sound")}</h2>'
            f'<output id="stick-studio-sound" data-status="{e(sound["status"])}">{sound_text}</output>'
            f'<p id="stick-studio-status" role="status"></p><p><a href="{e(link)}">{w("original")}</a></p></div></section>')
    # 🗂️ the plan and the posture scenes are each a page wide: a tab shows one of them
    body = (f'<main class="ui-page" id="stick-studio-panel" data-step="{state["step"]}" data-selected="{e(state["selected"])}"><h1>{e(title)}</h1>'
            + psw_page.tabs_html([(words["plan"], rehearsal), (words["poses"], poses)], id=TOOL)
            + f'<noscript>{w("noscript")}</noscript></main>')
    rooms = rich.room_bundles(python_sources(), ROOM)
    cfg = json.dumps(dict(initial=state,result={k:v for k,v in got.items() if k not in ("svg","spatial")},
                          pyodide=rich._module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"],
                          sources=["./"+path.removeprefix("tools/") for path in rooms],words=words),
                     ensure_ascii=False).replace("</","<\\/")
    page = psw_page.render_document(title=title, css=psw_sources.bundled_css()+psw_page.tabs_css()+CSS+poses_css,
        trusted_html=body+f'<script type="application/json" id="stick-studio-config">{cfg}</script>'+_psw_shared.module_script(SCRIPT))
    return {"tools/#stick-studio":page, **rich.room_files(rooms)}
