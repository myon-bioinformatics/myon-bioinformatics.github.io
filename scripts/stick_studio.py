"""The rehearsal UI only: Aoi computes the state and DRAW draws it."""
import html
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = "stick-studio"
ROOM = "tools/stick-studio/python.json"
def light_settings(data, words, draw=None):
    """One authored decoration catalogue for both DRAW renderers, the picker and the guide examples."""
    rows = data.get("light_presets")
    if not isinstance(rows, list) or len(rows) != 4 or not all(isinstance(row, dict) and isinstance(row.get("id"), str) for row in rows):
        raise ValueError("stick-studio light_presets must contain four named modes")
    if {row["id"] for row in rows} != {"off", "hue", "palette", "cycle"}:
        raise ValueError("stick-studio light_presets must name each existing mode once")
    if draw is None:
        from scripts.cli_support import rich_markdown as rich
        draw = rich._dragowing()
    check = draw.static_svg().check_illumination
    presets, notes = {}, {}
    for row in rows:
        name = row["id"]
        fields = {"id"} | ({"colors"} if name == "palette" else {"cycle_s"} if name == "cycle" else set())
        if set(row) != fields:
            raise ValueError("stick-studio light_presets must carry only the mode's parameters")
        note = words["light_note_" + name]
        if name == "palette":
            colors = row["colors"]
            if not isinstance(colors, list) or not colors or not all(
                    isinstance(c, dict) and set(c) == {"hex", "label"} and isinstance(c["label"], str) and c["label"].strip()
                    for c in colors):
                raise ValueError("stick-studio light_presets palette must carry named hex colors")
            try:
                checked, _ = check(colors=[c["hex"] for c in colors])
            except ValueError as error:
                raise ValueError(f"stick-studio light_presets: {error}") from error
            presets[name] = {"colors": checked}
            note = note.format(colors="・".join(c["label"] for c in colors))
        elif name == "cycle":
            seconds = row["cycle_s"]
            if seconds is None:
                raise ValueError("stick-studio light_presets cycle must have a period")
            try:
                check(cycle_s=seconds)
            except ValueError as error:
                raise ValueError(f"stick-studio light_presets: {error}") from error
            presets[name] = {"cycle_s": seconds}
            note = note.format(seconds=f"{seconds:g}")
        else:
            presets[name] = None if name == "off" else {}
        notes[name] = note
    return presets, notes


def light_examples(data, words, draw=None):
    presets, notes = light_settings(data, words, draw)
    return {"tool": TOOL, "into": "#stick-studio-light", "groups": [
        {"title": words["light"], "rows": [{"write": name, "shows": words["light_" + name], "note": notes[name]} for name in presets]}]}


def _light_options(light, presets):
    # Unlit calculations and the initial render have no decoration; all other modes come from the page's native data.
    if presets is None and light == "off":
        return None
    if presets is None or light not in presets:
        raise ValueError("light is one of " + ", ".join(repr(name) for name in (presets or {"off": None})))
    return presets[light]

SCRIPT = r"""import {pythonRoom} from "./vendor/pswb/js/async-task.js";
const root = document.getElementById("stick-studio-panel");
const cfg = JSON.parse(document.getElementById("stick-studio-config").textContent);
const $ = id => root.querySelector("#stick-studio-" + id);
const controls = [...root.querySelectorAll("[data-stick-control]")];
let state = cfg.initial, turns = cfg.turns, room, busy = false, generation = 0;
let settledStatus = $("status").textContent;
// 💡 The posture scenes are built with the page: keep them as built, and let the room light copies of them.
const scenes = [...root.querySelectorAll("#stick-scene figure.dragowing-figure")];
const unlit = scenes.map(figure => figure.innerHTML);
let sceneLight = "off";
const draw = got => {
  state = got.state; turns = got.turns;
  for (const [id, shown] of Object.entries(got.shown)) $(id).innerHTML = shown;
  $("sound").dataset.status = got.sound;
  $("role").value = root.dataset.selected = state.selected;
  $("step").value = root.dataset.step = String(state.step);
};
const enableControls = () => {
  controls.forEach(c => c.disabled = false); $("focus").disabled = !turns;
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
    // 🌗 The same Python, words and DRAW figure as the first paint: it follows the page's light or dark by itself.
    const got = JSON.parse(await currentRoom.call("invoke_json", ["stick_studio", "act", JSON.stringify({args: [reset ? cfg.initial : state, action, cfg.words, $("light").value, cfg.light_presets]})]));
    if (version !== generation) return;
    draw(got);
    const light = $("light").value;
    if (light !== sceneLight) {
      const lit = light === "off" ? unlit : JSON.parse(await currentRoom.call("invoke_json", ["stick_studio", "lit", JSON.stringify({args: [unlit, light, null, cfg.light_presets]})]));
      if (version !== generation) return;
      scenes.forEach((figure, i) => { figure.innerHTML = lit[i]; });
      sceneLight = light;
    }
    $("light-note").textContent = cfg.light_notes[light];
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
$("light").addEventListener("change", () => act(null));   // 💡 the same state and scenes, drawn again in the chosen light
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
#stick-studio-panel .stick-plan{min-width:0}
#stick-studio-scene{min-width:0;margin:auto}
#stick-studio-scene svg{display:block;max-width:100%;height:auto;margin-inline:auto}
#stick-studio-scene [data-stick-drawing=fit] svg{width:min(100%,320px)}
#stick-studio-scene [data-stick-drawing=detail]{display:none}
#stick-studio-scene [data-stick-pan] svg{width:auto;max-width:none;margin-inline:0}
@media(min-width:521px){
  #stick-studio-scene [data-stick-drawing=fit]{display:none}
  #stick-studio-scene [data-stick-drawing=detail]{display:block}
  #stick-studio-panel label:has(#stick-plan-detail){display:none}
}
#stick-studio-panel:has(#stick-plan-detail:checked) #stick-studio-scene [data-stick-drawing=fit]{display:none}
#stick-studio-panel:has(#stick-plan-detail:checked) #stick-studio-scene [data-stick-drawing=detail]{display:block}
#stick-studio-panel:has(#stick-plan-detail:checked) #stick-studio-scene [data-stick-drawing=detail] svg{width:auto;max-width:none;margin-inline:0}
#stick-studio-panel .stick-table{overflow-x:auto}
#stick-studio-panel table{width:100%;border-collapse:collapse}
#stick-studio-panel th,#stick-studio-panel td{padding:6px;border-bottom:1px solid var(--ui-border);text-align:left}
#stick-studio-panel [data-visible=true]{font-weight:600}
#stick-studio-panel h2{margin:0 0 8px;font-size:1.125rem}
#stick-studio-panel :is(.stick-rehearsal,.stick-rehearsal>div) p{margin:0 0 8px}
#stick-studio-panel .stick-rehearsal{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;margin:8px 0 0}
@media(max-width:600px){
  #stick-studio-panel .stick-rehearsal{padding-inline:6px;gap:12px}
}
#stick-scene{margin:0}
#stick-scene>h2{display:none}   /* 🗂️ its tab says it */
/* ↔️ the buttons stand over the plan they move; on a wide screen the parts pair up in rows instead of one tall column */
@media(min-width:901px){
  #stick-studio-panel .stick-rehearsal{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
  #stick-studio-panel .stick-rehearsal>.stick-plan{grid-column:1/-1}
  #stick-scene .ui-preview-controls{grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px 16px;align-items:end}
  #stick-scene .ui-preview-controls>:is(.ui-params,label:has(textarea)){grid-row:span 3}
}
#stick-scene:has(#stick-fit:checked) .ui-preview-screen figure.dragowing-figure svg {max-width:100%!important;height:auto}
"""

def python_sources():
    from scripts.cli_support import makimono_room_source, rich_markdown as rich
    drawing = {name: path for name, path in rich.room_paths().items() if name.startswith(
        ("dragowing.py", "dragolib/", "vendor/cli_args/", "vendor/sakanalytics/", "vendor/ssislib/"))}
    return {**{name: Path(path).read_text(encoding="utf-8") for name, path in drawing.items()},
            "cli_args.py": Path(drawing["vendor/cli_args/cli_args.py"]).read_text(encoding="utf-8"),
            **makimono_room_source(),
            "stick_studio.py": Path(__file__).read_text(encoding="utf-8"),
            "stick_layout.py": (ROOT / "vendor/stick_layout.py").read_text(encoding="utf-8"),
            **{f"ssislib/{name}": (ROOT / "vendor/ssislib" / name).read_text(encoding="utf-8")
               for name in ("__init__.py", "vacuum_validation.py", "sound_intensity_reference.py")}}

def _drawn(got, draw, light="off", presets=None):
    options = _light_options(light, presets)
    role = next(a["role"] for a in got["state"]["actors"] if a["id"] == got["state"]["selected"])
    label = f'{role} / {got["step"]["cue"]}'
    drawings = []
    # A native phone figure keeps readable type and wraps its own legend. Both sizes use the same
    # Aoi record and the canonical DRAW spacing/renderer; the CSS chooses just one without booting Python.
    for kind, width, height, font_size in (("fit", 280, 400, 12), ("detail", 480, 460, 13)):
        for w, h in ((width, height), (760, 720), (2048, 1000)):
            try:
                spec = draw.spatial_figure(**{**got["spatial"], "width": w, "height": h,
                                              "font_size": font_size, "spacing": "narrow"})
                break
            except ValueError as error:
                # Custom scenes can be denser or have longer labels than this verified stage.
                # A native-fit refusal alone may try a wider, locally scrollable figure.
                if str(error) not in ("figure dimensions leave insufficient room for data and labels",
                                      "figure dimensions leave insufficient room for automatic axis labels") or w == 2048:
                    raise
        pan = ' data-stick-pan=""' if w != width else ""
        if options is not None:   # 💡 display only: the same record and geometry, DRAW's night colours and glow
            spec = draw.figure_illumination(spec, **options)
        drawings.append(f'<div data-stick-drawing="{kind}"{pan}>{draw.figure_themed_svg(spec, label=label)}</div>')
    got["svg"] = "".join(drawings)
    return got

def lit(figures, light, draw=None, presets=None):
    """💡 The built posture scenes in the chosen light: DRAW's illumination for any finished SVG."""
    options = _light_options(light, presets)
    if options is None:
        return figures
    if draw is None:   # in the page's Python room; a caller outside it hands in DRAW, as for _drawn
        import dragowing as draw
    shine = draw.static_svg().illuminate_svg
    return [shine(svg, id_prefix=f"scene-{at}", **options) for at, svg in enumerate(figures)]

def initial_result(state=None):
    from scripts.cli_support import rich_markdown as rich
    if str(ROOT / "vendor") not in sys.path:
        sys.path.insert(0, str(ROOT / "vendor"))
    model = rich._module("stick_layout", ROOT / "vendor/stick_layout.py")
    if state is None:
        state = rich.locked_record("vendor/stick-experience.md")[0]["experience"]
    return _drawn(model.project_experience(state), rich._dragowing())

def act(state, action, words, light="off", presets=None):
    """🧍 One press, in the page's Python room: Aoi moves the state, DRAW draws it, and ``shown`` says it."""
    import dragowing
    import stick_layout
    got = _drawn(stick_layout.project_experience(state if action is None else stick_layout.apply_experience(state, action)), dragowing, light, presets)
    return dict(state=got["state"], turns=got["attention"]["can_turn"], sound=got["sound"]["status"], shown=shown(got, words))

def shown(got, words):
    """🧍 What the page says of one state, by the id of its element: at build time and after each press."""
    e = lambda value: html.escape(str(value), quote=True)
    actors = {a["id"]: a for a in got["state"]["actors"]}
    current, sound = actors[got["state"]["selected"]], got["sound"]
    said = lambda value, unit: words["unknown"] if value is None else f"{value:.1f}{unit}"
    return {
        "position": e(f'{current["role"]}: ({current["x_m"]:.1f}, {current["y_m"]:.1f}) m / {current["heading_deg"]:.1f}°'),
        "cue": e(got["step"]["cue"]), "reply": e(got["step"]["reply"]), "focus-name": e(got["attention"]["role"]), "scene": got["svg"],
        "rows": "".join(
            f'<tr data-actor="{e(v["actor"])}" data-visible="{json.dumps(v["in_view"])}">' + "".join(f"<td>{e(cell)}</td>" for cell in (
                v["role"], f'{v["distance_m"]:.2f} m', said(v["relative_deg"], "°"),
                words["unknown" if v["in_view"] is None else "inside" if v["in_view"] else "outside"])) + "</tr>" for v in got["view"]),
        "sound": e(words[sound["status"]] if sound["status"] != "estimated" else
                   f'{actors[sound["speaker"]]["role"]} / {sound["distance_m"]:.2f} m / {sound["level_db"]:.1f} dB')}

def stick_scene(title):
    """🖼️ The five posture and sense scenes under ``title``: project the verified record; Aoi owns the scene data and SSIS/DRAW own its geometry."""
    from pswlib import forms as psw_forms
    import ascii_artist
    import pysaiyanweboo as ui
    from pswlib import render_market
    from scripts.cli_support import rich_markdown as rich

    record, sha, href = rich.locked_record("vendor/stick-scene-replay.md")
    if record.get("preview", {}).get("revision") != "stick-scene/1":
        raise ValueError("unsupported stick scene")
    source = (ROOT / "vendor/stick-scene-replay.md").read_text(encoding="utf-8")
    # The record opens with this workshop's own name and its premises: here it is one section, whose premises docs/site.md folds below.
    fragment = rich.figure_css_once(rich.render_fragment(f"## {title}\n\n" + source[source.index("```toon\n"):],
                                                         build_time={}, figure_display="native"))
    fit = psw_forms.checkbox("図全体を表示（文字は縮小）", id="stick-fit")
    fragment = fragment.replace('<section class="ui-preview"', fit + '<section class="ui-preview"', 1)
    return (f'<section id="stick-scene" class="ui-card ui-elements" data-stick-source-sha="{sha}">'
            f'{fragment}<p><a href="{html.escape(href, quote=True)}">📄 元の記録</a></p></section>',
            render_market.fragment_css(fragment, ascii_artist=ascii_artist))



def movement_buttons(data, words, can_turn):
    """Project authored movement controls into the existing Aoi action records and PSWB buttons."""
    rows = data.get("movement_controls")
    fields = {"id", "kind", "dx_m", "dy_m", "turn_deg"}
    required = {"left", "right", "forward", "back", "turn_left", "turn_right", "focus", "reset"}
    if not isinstance(rows, list) or len(rows) != len(required) or not all(
            isinstance(row, dict) and set(row) == fields and isinstance(row["id"], str) for row in rows):
        raise ValueError("stick-studio movement_controls must contain eight complete action rows")
    if {row["id"] for row in rows} != required:
        raise ValueError("stick-studio movement_controls must name each existing control once")
    e = lambda value: html.escape(str(value), quote=True)
    buttons = []
    for row in rows:
        key = row["id"]
        kind = key if key in ("focus", "reset") else "move"
        values = [row[name] for name in ("dx_m", "dy_m", "turn_deg")]
        valid_values = (all(type(v) is int or type(v) is float and math.isfinite(v) for v in values)
                        if kind == "move" else all(v is None for v in values))
        if row["kind"] != kind or not valid_values:
            raise ValueError("stick-studio movement_controls has an invalid action")
        if kind == "move":
            action = dict(kind=kind, dx_m=values[0], dy_m=values[1], turn_deg=values[2])
        elif kind == "focus":
            action = {"kind": kind}
        else:
            action = "reset"
        action = action if isinstance(action, str) else json.dumps(action, separators=(",", ":"))
        disabled = " disabled" if key == "focus" and not can_turn else ""
        buttons.append(f'<button type="button" class="ui-button" id="stick-studio-{key}" data-stick-control data-stick-action="{e(action)}"{disabled}>{e(words[key])}</button>')
    return "".join(buttons)

def stick_panel(ui):
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import page as psw_page
    from pswlib import forms as psw_forms
    from scripts.cli_support import rich_markdown as rich
    manuscript = rich.read("docs/site.md#stick-studio")
    title, words, _ = rich.app_words(manuscript, TOOL)
    data = rich.app_data(manuscript, TOOL)
    e = lambda value: html.escape(str(value), quote=True)
    w = lambda key: e(words[key])
    got = initial_result()
    state = got["state"]
    def opt(value, label, selected):
        return f'<option value="{e(value)}"{" selected" if value == selected else ""}>{e(label)}</option>'
    roles = "".join(opt(a["id"],a["role"],state["selected"]) for a in state["actors"])
    steps = "".join(opt(i,f'{i+1}. {s["cue"]}',state["step"]) for i,s in enumerate(state["steps"]))
    presets, notes = light_settings(data, words)
    lights = "".join(opt(name, words["light_" + name], "off") for name in presets)
    said = shown(got, words)
    link = rich.locked_record("vendor/stick-experience.md")[2]
    poses, poses_css = stick_scene(words["poses"])
    rehearsal = (
            f'<div class="stick-controls"><label for="stick-studio-role">{w("role")}</label><select class="ui-input" id="stick-studio-role" data-stick-control>{roles}</select>'
            f'<label for="stick-studio-step">{w("step")}</label><select class="ui-input" id="stick-studio-step" data-stick-control>{steps}</select></div>'
            f'<section class="ui-card stick-rehearsal"><div><strong id="stick-studio-cue">{said["cue"]}</strong><p id="stick-studio-reply">{said["reply"]}</p>'
            f'<p>{w("position")}: <output id="stick-studio-position">{said["position"]}</output></p>'
            f'<p>{w("focus")}: <output id="stick-studio-focus-name">{said["focus-name"]}</output></p></div>'
            f'<div><h2>{w("movement")}</h2><div class="stick-controls">'
            + movement_buttons(data, words, got["attention"]["can_turn"])
            + '</div></div>'
            # The initial plan fits the phone at its own font size; detail can be panned locally.
            '<div class="stick-plan">'
            + psw_forms.checkbox(words["plan_detail"], id="stick-plan-detail")
            + f'<div class="stick-table" role="region" tabindex="0" aria-label="{w("plan")}"><div id="stick-studio-scene">{said["scene"]}</div></div></div>'
            f'<div><h2>{w("view")}</h2><div class="stick-table"><table><thead><tr><th scope="col">{w("actor")}</th><th scope="col">{w("distance")}</th><th scope="col">{w("relative")}</th><th scope="col">{w("view")}</th></tr></thead>'
            f'<tbody id="stick-studio-rows">{said["rows"]}</tbody></table></div></div><div><h2>{w("sound")}</h2>'
            f'<output id="stick-studio-sound" data-status="{got["sound"]["status"]}">{said["sound"]}</output>'
            f'<p id="stick-studio-status" role="status"></p><p><a href="{e(link)}">{w("original")}</a></p></div></section>')
    # 🗂️ the plan and the posture scenes are each a page wide: a tab shows one of them
    body = (f'<main class="ui-page" id="stick-studio-panel" data-step="{state["step"]}" data-selected="{e(state["selected"])}"><h1>{e(title)}</h1>'
            f'<div class="stick-controls"><label for="stick-studio-light">{w("light")}</label><select class="ui-input" id="stick-studio-light" data-stick-control aria-describedby="stick-studio-light-note">{lights}</select>'
            f'<small id="stick-studio-light-note" role="status">{e(notes["off"])}</small></div>'
            + psw_page.tabs_html([(words["plan"], rehearsal), (words["poses"], poses)], id=TOOL)
            + f'<noscript>{w("noscript")}</noscript></main>')
    rooms = rich.room_bundles(python_sources(), ROOM)
    cfg = _psw_shared.script_json(dict(initial=state,turns=got["attention"]["can_turn"],
                          pyodide=rich._module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"],
                          sources=["./"+path.removeprefix("tools/") for path in rooms],words=words,
                          light_presets=presets, light_notes=notes))
    page = psw_page.render_document(title=title, css=psw_sources.bundled_css()+psw_page.tabs_css()+CSS+poses_css,
        trusted_html=body+f'<script type="application/json" id="stick-studio-config">{cfg}</script>'+_psw_shared.module_script(SCRIPT))
    return {"tools/#stick-studio":page, **rich.room_files(rooms)}
