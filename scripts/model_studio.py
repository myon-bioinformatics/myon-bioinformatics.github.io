"""Portfolio mesh editor: native Plotly mesh3d data, not a second 3D engine."""
import html
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/tool-model-studio.md"
SAMPLE = {"type": "mesh3d", "x": [-1, 1, 1, -1, 0], "y": [-1, -1, 1, 1, 0],
          "z": [0, 0, 0, 0, 1.5], "i": [0, 0, 0, 1, 2, 3], "j": [2, 3, 1, 2, 3, 0],
          "k": [1, 2, 4, 4, 4, 4]}
CSS = """
[data-model-workspace]>*{min-width:0}
#model-view{width:100%;height:clamp(240px,48vh,480px);min-width:0;overflow:hidden}
#model-source{width:100%;box-sizing:border-box;resize:vertical;font-family:var(--ui-font-mono)}
"""
# The validation is just the accepted subset of mesh3d input; geometry/rendering
# (including orbit controls, lighting, projection, export) belongs to Plotly.
VALIDATE = r"""
function mesh(text) {
  if (new TextEncoder().encode(text).length > limit) throw Error(words.too_large);
  let data;
  try { data = JSON.parse(text); } catch { throw Error(words.invalid); }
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
const $ = id => document.getElementById("model-" + id);
const source = $("source"), view = $("view"), status = $("status"), save = $("save");
const words = input.words;
const say = key => { status.textContent = words[key]; };
const limit = 256 * 1024;
const keys = ["type", "x", "y", "z", "i", "j", "k"];
""" + VALIDATE + r"""
let url, plotly, disposed = false;
function clearSave() {
  if (url) URL.revokeObjectURL(url);
  url = undefined;
  save.removeAttribute("href");
  save.hidden = true;
}
function prepareSave(data) {
  clearSave();
  url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2) + "\n"], {type:"application/json"}));
  save.href = url;
  save.hidden = false;
}
source.addEventListener("input", () => { clearSave(); say("changed"); });
async function render() {
  if ($("apply").disabled) return;
  clearSave();
  let data;
  const text = source.value;
  try { data = mesh(text); }
  catch (error) { status.textContent = error.message; return; }
  prepareSave(data);
  $("apply").disabled = $("sample").disabled = $("file").disabled = true;
  say("ready");
  try {
    plotly ??= await load();
    if (disposed) return;
    await plotly.renderFigure(view, {data:[{...data, color:"#3b82a0", flatshading:true}],
      layout:{autosize:true, margin:{l:0,r:0,b:0,t:0}, scene:{aspectmode:"data"}, uirevision:"model-studio"},
      config:{responsive:true, displaylogo:false}}, {inheritTheme:true});
    if (!disposed && source.value === text) say("rendered");
  } catch {
    if (!disposed && source.value === text) say("unavailable");
  } finally {
    if (!disposed) $("apply").disabled = $("sample").disabled = $("file").disabled = false;
  }
}
$("apply").addEventListener("click", render);
$("sample").addEventListener("click", () => {
  source.value = JSON.stringify(input.sample, null, 2);
  source.dispatchEvent(new Event("input", {bubbles:true}));
  render();
});
$("file").addEventListener("change", async event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  try {
    if (file.size > limit) throw Error(words.too_large);
    const text = await file.text();
    const data = mesh(text);
    if (disposed) return;
    source.value = JSON.stringify(data, null, 2);
    source.dispatchEvent(new Event("input", {bubbles:true}));
    render();
  } catch (error) { if (!disposed) status.textContent = error.message; }
});
function leave(event) {
  if (event.detail?.name === "model-studio" || view.isConnected) return;
  disposed = true;
  clearSave();
  plotly?.purge(view);
  document.removeEventListener("ui-chrome-view", leave);
}
document.addEventListener("ui-chrome-view", leave);
render();
"""


def model_panel(ui):
    """One joined panel, with words from the existing manuscript reader."""
    title, words, _ = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))["app_words"](
        (ROOT / SOURCE).read_text(encoding="utf-8"), "model-studio")
    values = {key: html.escape(value, quote=True) for key, value in words.items()}
    values.update(title=html.escape(title, quote=True),
                  specimen=html.escape(json.dumps(SAMPLE, indent=2), quote=False))
    body = """<main class="ui-page"><h1>{title}</h1>
<div class="ui-studio-row">
<button type="button" class="ui-button" id="model-apply">{apply}</button>
<button type="button" class="ui-button" id="model-sample">{sample}</button>
<label class="ui-button">{open}<input type="file" id="model-file" accept=".json,application/json" data-chrome-io="{open}" hidden></label>
<a class="ui-button" id="model-save" download="mesh3d.json" data-chrome-io="{save}" hidden>{save}</a>
</div>
<p id="model-status" role="status" aria-live="polite">{ready}</p>
<div class="ui-grid" data-model-workspace>
<section aria-label="{preview}"><div id="model-view" role="img" aria-label="{preview}"></div></section>
<label for="model-source">{source}
<textarea class="ui-input" id="model-source" rows="15" spellcheck="false" autocomplete="off" placeholder="{source}">{specimen}</textarea></label>
</div><noscript><p>{noscript}</p></noscript></main>""".format_map(values)
    entry = runpy.run_path(str(ROOT / "vendor/browser_entry.py"))["entry_module"](
        "./vendor/plotly.min.mjs", SCRIPT, data={"words": words, "sample": SAMPLE})
    return ui.render_document(title=title, trusted_html=body + ui.module_script(entry), css=ui.bundled_css() + CSS)
