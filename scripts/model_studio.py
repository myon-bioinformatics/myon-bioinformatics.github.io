"""Portfolio mesh editor: native Plotly mesh3d data, not a second 3D engine."""
import html
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/site.md#model-studio"
SAMPLE = {"type": "mesh3d", "x": [-1, 1, 1, -1, 0], "y": [-1, -1, 1, 1, 0],
          "z": [0, 0, 0, 0, 1.5], "i": [0, 0, 0, 1, 2, 3], "j": [2, 3, 1, 2, 3, 0],
          "k": [1, 2, 4, 4, 4, 4]}
CSS = """
[data-model-workspace]{gap:var(--ui-model-gap,.75rem)}
@media(min-width:901px){[data-ui-design-scope=model-studio][data-ui-design=editing] [data-model-workspace]{grid-template-columns:minmax(0,1fr) minmax(0,var(--ui-model-source))}}
[data-model-workspace]>*{min-width:0}
#model-view{width:100%;height:clamp(240px,48vh,480px);min-height:240px;min-width:0;overflow:hidden}
#model-view[data-state]{display:grid;place-items:center;box-sizing:border-box;padding:16px;text-align:center;border:1px dashed var(--ui-border,#8888);border-radius:8px}
#model-status{text-wrap:balance}
#model-format:empty{display:none}
#model-source{width:100%;box-sizing:border-box;resize:vertical;font-family:var(--ui-font-mono)}
/* Observation desk: the existing input, toolbar and status form one card.
   Both live regions retain their native nodes and DOM order. */
[data-ui-design-scope=model-studio][data-ui-design=inspection] [data-ui-design-region=source]{
  display:grid;align-content:start;gap:var(--ui-model-gap);min-width:0;box-sizing:border-box;
  padding:.75rem;border:1px solid var(--ui-border);border-radius:var(--ui-radius,8px)}
[data-ui-design-scope=model-studio][data-ui-design=inspection] [data-ui-design-region=source] .ui-studio-row{
  display:flex;flex-wrap:wrap;gap:.5rem;min-width:0;padding:.5rem;
  border:1px solid var(--ui-border);border-radius:var(--ui-radius,8px)}
[data-ui-design-scope=model-studio][data-ui-design=inspection] [data-ui-design-region=source] .ui-button{
  min-width:0;min-height:44px;max-width:100%;white-space:normal;overflow-wrap:anywhere}
[data-ui-design-scope=model-studio][data-ui-design=inspection] #model-status{margin:0;overflow-wrap:anywhere}
@media(min-width:901px){
  [data-ui-design-scope=model-studio][data-ui-design=inspection] [data-model-workspace]{
    grid-template-columns:minmax(0,1fr) minmax(0,var(--ui-model-source));align-items:start}
  [data-ui-design-scope=model-studio][data-ui-design=inspection] #model-view{height:clamp(280px,55vh,520px)}
}
"""
# The validation is just the accepted subset of mesh3d input; geometry/rendering
# (including orbit controls, lighting, projection, export) belongs to Plotly.
VALIDATE = r"""
const format = text => /^[{[]/.test(text.trimStart()) ? "json" : "toon";
async function mesh(text) {
  if (new TextEncoder().encode(text).length > limit) throw Error(words.too_large);
  let data;
  if (format(text) === "json") {
    try { data = JSON.parse(text); } catch { throw Error(words.invalid); }
  } else {
    const decoded = await decodeToon(text);
    if (decoded === null) throw Error(words.invalid);
    data = decoded;
  }
  if (!data || typeof data !== "object" || Object.keys(data).length !== keys.length ||
      !keys.every(key => Object.hasOwn(data, key)) || data.type !== "mesh3d") throw Error(words.invalid);
  const axes = ["x", "y", "z"], faces = ["i", "j", "k"];
  if (!axes.every(key => Array.isArray(data[key]) && data[key].length === data.x.length &&
      data[key].every(Number.isFinite)) || data.x.length < 3 || data.x.length > 1000 ||
      !faces.every(key => Array.isArray(data[key]) && data[key].length === data.i.length &&
        data[key].every(n => Number.isInteger(n) && n >= 0 && n < data.x.length)) ||
      !data.i.length || data.i.length > 2000 || data.i.some((n, p) =>
        new Set([n, data.j[p], data.k[p]]).size !== 3)) throw Error(words.invalid);
  return data;
}
"""
SCRIPT = r"""
const home = document.getElementById("model-source").closest("main") ?? document;   // ♻️ the view's own nodes, in the page or held out of it while another view shows
const $ = id => home.querySelector("#model-" + id);
const source = $("source"), view = $("view"), status = $("status"), save = $("save");
const words = input.words, picker = $("case");
const currentSample = () => Object.keys(input.samples).find(key => input.samples[key] === source.value) ?? "";
const syncSample = () => { picker.value = currentSample(); };
const say = key => { status.textContent = words[key]; };
const limit = 256 * 1024;
let room;
const formatLabel = $("format");
// 📜 Ironmate's TOON reader and writer (ironlib.json_structure), in the Python room that starts on the first TOON read or 💾.
async function toonRoom() {
  if (!room) {
    const {pythonRoom} = await import(input.modules + "/js/async-task.js");
    if (disposed) return null;
    room ??= pythonRoom({runtime: input.pyodide, sources: input.sources, module: "mesh_toon"});
  }
  try { await room.boot(); }
  catch (error) { room?.close(); room = undefined; throw error; }   // 🔁 a room that could not start is tried afresh next time
  return room;
}
async function decodeToon(text) {
  try {
    const booted = await toonRoom();
    return booted && JSON.parse(await booted.call("decode", [text]));
  } catch (error) {   // 🔎 with the reason: a room that did not start and a line it could not read otherwise look the same
    throw Error(`${words.toon_unavailable} ⚠️ ${String(error?.message ?? error).trim().split("\n").at(-1)}`);
  }
}
const keys = ["type", "x", "y", "z", "i", "j", "k"];
""" + VALIDATE + r"""
let saved, plotly, webgl, disposeDesign, disposed = false, revision = 0;
// 🧊 Plotly's mesh3d needs WebGL; without it Plotly writes its own notice in the frame and does not throw, so ask the browser once.
const hasWebgl = () => webgl ??= (() => { const gl = document.createElement("canvas").getContext("webgl");
  gl?.getExtension("WEBGL_lose_context")?.loseContext(); return Boolean(gl); })();
function clearSave() {
  saved = undefined;
  save.hidden = true;
}
function prepareSave(data) {
  saved = data;
  save.hidden = false;
}
// 💾 The mesh is kept as a TOON original; if the room cannot start, the same mesh is kept as JSON instead.
save.addEventListener("click", async event => {
  event.preventDefault();
  const data = saved;
  if (!data) return;
  let blob, name;
  try {
    const booted = await toonRoom();
    const text = booted && JSON.parse(await booted.call("encode", [JSON.stringify(data)]));
    if (typeof text !== "string") throw Error();
    [blob, name] = [new Blob([text], {type: "text/plain"}), "mesh3d.toon"];
  } catch {
    [blob, name] = [new Blob([JSON.stringify(data, null, 2) + "\n"], {type: "application/json"}), "mesh3d.json"];
    say("toon_unavailable");
  }
  if (disposed || saved !== data) return;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});
source.addEventListener("input", () => {
  revision++; clearSave(); formatLabel.textContent = ""; syncSample(); say("changed");
});
async function render(imported) {
  if ($("apply").disabled) return;
  clearSave();
  let data, failure = "webgl_unavailable";
  const startedAt = revision, text = imported ?? source.value;
  $("apply").disabled = $("case").disabled = $("file").disabled = true;
  formatLabel.textContent = "";
  say("ready");
  try {
    try { data = await mesh(text); }
    catch (error) {
      if (!disposed && revision === startedAt) status.textContent = error.message;
      return;
    }
    if (disposed || revision !== startedAt) return;
    if (imported !== undefined) { source.value = text; syncSample(); }
    formatLabel.textContent = format(text).toUpperCase();
    prepareSave(data);
    if (!hasWebgl()) throw Error();
    failure = "plotly_unavailable";
    plotly ??= await load();
    if (disposed || revision !== startedAt) return;
    failure = "unavailable";
    if (view.dataset.state) { view.replaceChildren(); delete view.dataset.state; view.setAttribute("aria-label", words.preview); }
    await plotly.renderFigure(view, {data:[{...data, color:"#3b82a0", flatshading:true}],
      layout:{autosize:true, margin:{l:0,r:0,b:0,t:0}, scene:{aspectmode:"data"}, uirevision:"model-studio"},
      config:{responsive:true, displaylogo:false}}, {inheritTheme:true});
    for (const tagged of view.querySelectorAll(".gl-container > [id]")) tagged.removeAttribute("id");   // 🆔 Plotly's id="scene", as 🪄 does
    if (!disposed && revision === startedAt) say("rendered");
  } catch {
    if (!disposed && revision === startedAt) {
      say("editable");
      // The failed current preview is not the old mesh; keep the validated source and export.
      try { plotly?.purge(view); } catch {}
      view.dataset.state = "unavailable"; view.textContent = words[failure]; view.setAttribute("aria-label", words[failure]);
    }
  } finally {
    if (!disposed) $("apply").disabled = $("case").disabled = $("file").disabled = false;
  }
}
$("apply").addEventListener("click", () => render());
picker.addEventListener("change", () => {   // 📚 the pull-down at the top: the existing pyramid and generated hair specimens.
  const next = input.samples[picker.value];
  if (next === undefined || (!currentSample() && !window.confirm(words.replace_sample))) {
    syncSample();
    return;
  }
  source.value = next;
  source.dispatchEvent(new Event("input", {bubbles:true}));
  render();
});
syncSample();
$("file").addEventListener("change", async event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  const startedAt = ++revision;
  try {
    if (file.size > limit) throw Error(words.too_large);
    const text = await file.text();
    if (disposed || revision !== startedAt) return;
    render(text);
  } catch (error) { if (!disposed && revision === startedAt) status.textContent = error.message; }
});
const shown = view.closest("[data-ui-view]") ?? view;   // ♻️ a view held out of the page while another shows comes back: gone only with its section
function leave(event) {
  if (event.detail?.name === "model-studio" || shown.isConnected) return;
  disposed = true;
  disposeDesign?.();
  clearSave();
  room?.close();
  plotly?.purge(view);
  document.removeEventListener("ui-chrome-view", leave);
}
document.addEventListener("ui-chrome-view", leave);
// The provider owns the only preference, settings projection, labels and existing-node placement.
import(input.modules + "/js/records.js").then(({bindDesignPresets}) => {
  if (!disposed) disposeDesign = bindDesignPresets(home,input.design,{chromeKey:"model-design",view:"model-studio"});
});
render();
"""


def model_panel(ui):
    """One joined panel: the manuscript orders real regions; Plotly and the editor keep their existing behavior."""
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import theme as psw_theme
    from pswlib import chrome as psw_chrome, page as psw_page
    from scripts.cli_support import rich_markdown as rich   # 📝 the site's rich Markdown, one per process (#622)
    manuscript = rich.read(SOURCE)
    title, words, _ = rich.app_words(manuscript, "model-studio")
    layout = rich.app_layout(manuscript, "model-studio", "page", "workspace")
    design = rich.app_design(ui, manuscript, "model-studio", layout["workspace"],
                                movable=(), variables=("--ui-model-gap","--ui-model-source"), key="model-design")
    values = {key: html.escape(value, quote=True) for key, value in words.items()}
    values["apply_attrs"] = psw_theme.design_label_attrs(words["apply"])
    values.update(title=html.escape(title, quote=True),
                  specimen=html.escape(json.dumps(SAMPLE, indent=2), quote=False))
    from scripts.hair_mesh import hair_mesh
    data = rich.app_data(manuscript, "model-studio")
    hair = data["hair"]
    samples = {"json": json.dumps(SAMPLE, indent=2), "toon": rich._toon().dump_toon(SAMPLE).rstrip("\n"),
               "hair-original": json.dumps(hair_mesh(hair), indent=2),
               "hair-cut": json.dumps(hair_mesh(hair, cut=True), indent=2)}
    values["picker"] = rich.library_picker(ui, [("json", words["sample"] + "（JSON）"), ("toon", words["sample"] + "（TOON）"),
                                               ("hair-original", words["hair_original"]), ("hair-cut", words["hair_cut"])],
                                              id="model-case", library=data.get("library"))   # 📚 as 📄 PDF工房's, at the top of the page
    preview = '<section data-ui-design-region="preview" data-ui-design-live aria-label="{preview}"><div id="model-view" data-state="pending" role="img" aria-label="{preview}">{ready}</div></section>'.format_map(values)
    editor = """<section data-ui-design-region="source" data-ui-design-live aria-label="{source}">
<label for="model-source">{source} <output id="model-format" class="ui-tag" for="model-source"></output>
<textarea class="ui-input" id="model-source" rows="15" spellcheck="false" autocomplete="off" placeholder="{source}">{specimen}</textarea></label>
<div class="ui-studio-row">
<button type="button" class="ui-button" id="model-apply"{apply_attrs}>{apply}</button>
<label class="ui-button">{open}<input type="file" id="model-file" accept=".json,.toon,application/json" data-chrome-io="{open}" hidden></label>
<button type="button" class="ui-button" id="model-save" data-chrome-io="{save}" hidden>{save}</button>
</div>
<p id="model-status" role="status" aria-live="polite">{ready}</p>
</section>""".format_map(values)
    workspace = '<div class="ui-grid" data-model-workspace data-ui-design-workspace>' + rich.region_html(layout["workspace"], {
        "preview": preview, "source": editor,
    }) + '</div>'
    body = ('<main class="ui-page"' + design["root"] + '><h1>{title}</h1>').format_map(values) + rich.region_html(layout["page"], {
        "library": values["picker"] + design["chooser"], "workspace": workspace,
    }) + '<noscript><p>{noscript}</p></noscript></main>'.format_map(values)
    runtime = rich._module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"]
    sources = rich.toon_sources()
    sources["mesh_toon.py"] = """import json
from ironlib.json_structure import dump_toon, parse_toon

def decode(text):
    try:
        return json.dumps(parse_toon(text), allow_nan=False)
    except (ValueError, TypeError, OverflowError, RecursionError):
        return "null"

def encode(text):
    try:
        return json.dumps(dump_toon(json.loads(text)))
    except (ValueError, TypeError, OverflowError, RecursionError):
        return "null"
"""
    rooms = rich.room_bundles(sources, "tools/model/python.json")   # 📦 the TOON codec is the bundle other rooms load too
    entry = runpy.run_path(str(ROOT / "vendor/browser_entry.py"))["entry_module"](
        "./vendor/plotly.js", SCRIPT, data={"words": words, "design": design["data"], "samples": samples,
              "sources": ["./" + path.removeprefix("tools/") for path in rooms], "modules": "./vendor/pswb", "pyodide": runtime})
    chrome = psw_chrome.chrome_rows_script({"settings": design["settings"]})
    page = psw_page.render_document(title=title, trusted_html=body + chrome + _psw_shared.module_script(entry),
                              css=psw_sources.bundled_css() + CSS + design["css"] + rich.LIBRARY_PICKER_CSS)
    return {"tools/#model-studio": page, **rich.room_files(rooms)}
