"""Rotation workshop: project the Aoi verified record using PSWB and DRAW."""
import html
import json

from scripts.sort_wave_lab import _in_english, _own_words, _panel


def read_record():
    from scripts.cli_support import rich_markdown as rich
    return rich.locked_record("vendor/rotor-replay.md", "aoi-rotor-replay/1")[0]


def comparison_metrics(rows):
    """Only the exact provider fields and their corresponding unit labels may be arranged."""
    allowed = {"kinetic_energy_j": "energy_axis", "energy_lost_j": "loss_axis"}
    if (not isinstance(rows, list) or len(rows) != len(allowed)
            or any(not isinstance(row, dict) or set(row) != {"field", "axis"}
                   or not isinstance(row["field"], str) or row["field"] not in allowed
                   or row["axis"] != allowed[row["field"]] for row in rows)
            or {row["field"] for row in rows} != set(allowed)):
        raise ValueError("rotation metrics must name each provider field and its unit label once")
    return tuple((row["field"], row["axis"]) for row in rows)


def comparisons(record, words, metrics):
    """Draw exact provided samples in authored order without independently calculating a curve."""
    from scripts.cli_support import rich_markdown as rich

    figures = []
    for model in record["models"]:
        shape = words[model["assumptions"]["id"]]
        for field, axis in comparison_metrics(metrics):
            series = [{"name": words[case["id"]], "x": [r["time_s"] for r in case["rows"]],
                       "y": [r[field] for r in case["rows"]]} for case in model["cases"]]
            figures.append(f"**{shape}**\n\n" + rich.toon_fence("multi-series", {
                "title": words[axis], "x_title": words["time_axis"], "y_title": words[axis], "series": series}))
    # ↔️ one card a chart, side by side: each object's energy, then its loss
    source = ":::cards " + words["comparisons"] + "\n" + "\n---\n".join(figures) + "\n:::"
    fragment = rich.render_fragment(source, build_time={})
    return (f'<details id="rotation-comparisons"><summary>{html.escape(words["comparisons"])}</summary>'
            f'{fragment}</details>')


def read_cyclotomic_record():
    from scripts.cli_support import rich_markdown as rich
    return rich.locked_record("vendor/cyclotomic-replay.md", "aoi-cyclotomic-replay/2")


def _point(pair):
    return "(" + ", ".join(f"{v:.12g}" for v in pair) + ")"


def _figure(words, title, series):
    from scripts.cli_support import rich_markdown as rich
    return rich.toon_fence("multi-series", {
        "title": title, "x_title": words["complex_real"], "y_title": words["complex_imag"],
        "equal_axes": True, "width": 384, "height": 420, "font_size": 22, "series": series})


def _table(headers, rows):
    row = lambda values: "| " + " | ".join(map(str, values)) + " |"
    return "\n".join((row(headers), row(["---"] * len(headers)), *(row(values) for values in rows)))


def cyclic_case_source(a, words):
    """Read the exact phase sequence and coordinate projections, not a solver."""
    n, points, indices = a["order"], a["points"], a["phase_indices"]
    integers = a.get("integer_points")
    if (type(n) is not int or not 1 <= n <= 16 or len(points) != n + 1
            or indices != [*range(n), 0] or points[0] != points[-1]
            or (integers is not None and (len(integers) != n + 1 or integers[0] != integers[-1]))):
        raise ValueError("invalid canonical cyclic orbit")
    lattice = a["restriction"]
    family = words["complex_" + lattice["lattice_family"]] if lattice["allowed"] else words["complex_nonlattice"]
    title = f'{a["angle_deg"]:.12g}° · C{n}'
    source = [f"**{title}** · {words['complex_angles']}",
              _table([words["complex_generator"], words["complex_lattice"], words["complex_trace"]],
                     [(a["generator_symbol"], family, f'{lattice["trace"]:.12g}')])]
    if n == 1:
        source.append(words["complex_identity"])
    if integers is not None:
        source.append(words["complex_integer"])
    else:
        source.append(words["complex_projection"])
    trace = dict(name=f'C{n}', x=[p[0] for p in points], y=[p[1] for p in points], mode="lines+markers")
    # Dense rings keep their complete exact phase table rather than overlapping labels.
    if n <= 6:
        trace["point_labels"] = [str(k) for k in indices[:-1]] + [""]
    source.append(_figure(words, f'C{n}', [trace]))
    headings = [words["complex_phase"], words["complex_coordinates"]]
    if integers is not None:
        headings.append(words["complex_integer_coordinate"])
    source.append(_table(headings,
        [[f'{k} · {words["complex_identity"]}' if i == 0 else
          f'{k} · {words["complex_closure"]}' if i == n else k, _point(p)]
         + ([_point(integers[i])] if integers is not None else [])
         for i, (k, p) in enumerate(zip(indices, points, strict=True))]))
    return "\n\n".join(source)


def cyclotomic_source(record, words, href):
    """Project the independent monomial and spectral verification from the same record."""
    source = []
    monomial = record["monomial"]
    source.extend([words["complex_action"],
                   f'**{words["complex_operator_order"]}: {monomial["operator_order"]}**',
                   _table([words["complex_initial"], words["complex_vector_period"], words["complex_norm_error"]],
                         [("; ".join(_point(p) for p in c["initial"]),
                           c["return_step"] if c["return_step"] is not None else words["complex_not_returned"],
                           f'{c["max_norm_error"]:.12g}') for c in monomial["cases"]])])
    observations = monomial["cases"][0]["observations"]
    source.append(_figure(words, words["complex_orbit"], [
        dict(name=f'z{i+1}', x=[r["z"][i][0] for r in observations],
             y=[r["z"][i][1] for r in observations], mode="lines+markers")
        for i in range(monomial["dimension"])]))
    source.extend([":::details " + words["complex_bloch_title"], words["complex_bloch_note"],
                   _table(["Cₙ", words["complex_bloch_ev"], words["complex_bloch_rate"],
                          words["complex_norm_error"], words["complex_bloch_error"]],
                         [(f'C{b["sites"]}', ", ".join(f"{v:.12g}" for v in b["reference"]["levels_by_k"]),
                           ", ".join(f"{v:.12g}" for v in b["walk"]["bloch_energies"]),
                           f'{b["walk"]["max_norm_error"]:.12g}', f'{b["walk"]["max_bloch_error"]:.12g}')
                          for b in record["bloch"]]), ":::", f'[{words["complex_source"]}]({href})'])
    return "\n\n".join(source)


CYCLIC_ASSET = "tools/rotation-studio/cyclotomic-cases.json"
CYCLIC_DEFAULT = 6

# The static renderer draws every source case during the ordinary build; the
# browser opens one fragment on request without importing a chart runtime.
CYCLIC_PICKER_JS = r"""(()=>{
const root=document.getElementById("rotation-cyclotomic");
const pick=root?.querySelector("#rotation-cyclic-order"), slot=root?.querySelector("[data-cyclic-case]");
if(!pick||!slot||pick.dataset.bound)return;
pick.dataset.bound="1";
const initial=slot.innerHTML, first=slot.dataset.order, status=root.querySelector("[role=status]");
let loaded, turn=0;
const load=()=>loaded??=fetch(root.dataset.cases,{credentials:"same-origin"}).then(r=>{
  if(!r.ok)throw Error("cases unavailable");
  return r.json();
}).then(data=>{
  if(data.record_sha256!==root.dataset.recordSha||!data.cases)throw Error("cases mismatch");
  return data.cases;
}).catch(error=>{loaded=undefined;throw error});
pick.disabled=false;
pick.addEventListener("change",async()=>{
  const value=pick.value, current=++turn;
  status.textContent=root.dataset.loading;
  try{
    const fragment=value===first?initial:(await load())[value];
    if(current!==turn||!root.isConnected)return;
    if(typeof fragment!=="string")throw Error("case missing");
    const parsed=new DOMParser().parseFromString(fragment,"text/html");
    slot.replaceChildren(...parsed.body.childNodes);
    slot.dataset.order=value;
    status.textContent="";
  }catch{
    if(current!==turn||!root.isConnected)return;
    pick.value=slot.dataset.order;
    status.textContent=root.dataset.unavailable;
  }
});
})();"""


def cyclotomic_comparison(words):
    from pswlib import forms, render_market as market
    from scripts.cli_support import rich_markdown as rich
    record, digest, href = read_cyclotomic_record()
    angles = record["angles"]
    if [row["order"] for row in angles] != list(range(1, 17)):
        raise ValueError("canonical cyclic orders must be 1..16")

    def render(source):
        return market.scroll_markdown_tables(rich.render_fragment(source, build_time={}))

    cases = {str(a["order"]): render(cyclic_case_source(a, words)) for a in angles}
    first = str(CYCLIC_DEFAULT)
    default = cases.pop(first)
    # The initial case is already in the HTML and therefore not in the lazy asset.
    payload = json.dumps({"record_sha256": digest, "cases": cases}, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    picker = forms.select(tuple((str(a["order"]), f'C{a["order"]}') for a in angles),
                          id="rotation-cyclic-order", label=words["complex_choose"], selected=first, disabled=True)
    attrs = {"cases": CYCLIC_ASSET.removeprefix("tools/") + "?v=" + digest,
             "record-sha": digest, "loading": words["complex_loading"], "unavailable": words["complex_unavailable"]}
    data = "".join(f' data-{key}="{html.escape(value, quote=True)}"' for key, value in attrs.items())
    fragment = (f'<details id="rotation-cyclotomic"{data}><summary>{html.escape(words["complex_title"])}</summary>'
                f'{render(words["complex_intro"])}<p>{picker}</p><p role="status"></p>'
                f'<section data-cyclic-case data-order="{first}">{default}</section>'
                f'{render(cyclotomic_source(record, words, href))}</details>')
    return fragment, payload


def rotation_panel(ui):
    from pswlib.rotor_replay import rotor_replay_html
    from pswlib import page as psw_page
    assets = {}

    def make(title, words):
        # 🔢 The recorded values as a list, name left and number right, beside the object where there is room and under it where there is none.
        style = (
            "#rotation-studio-demo dl{grid-template-columns:minmax(0,1fr);gap:0}"
            "#rotation-studio-demo dl>div{display:flex;justify-content:space-between;align-items:baseline;gap:16px;padding-block:4px;"
            "border-block-end:thin solid var(--ui-border)}"
            "#rotation-studio-demo dd{flex:none;text-align:end}"
            "#rotation-studio-demo .rotor-stage>label{width:min(100%,416px)}#rotation-studio-demo [data-rotor-step]{width:100%}"
            "@media(min-width:800px){#rotation-studio-demo .rotor-stage{grid-template-columns:repeat(2,minmax(0,1fr));column-gap:32px;padding:16px}"
            "#rotation-studio-demo dl{grid-column:2;grid-row:1/span 2}#rotation-studio-demo .rotor-stage>p{grid-column:1/-1}}")
        record = read_record()
        import markdown
        from pswlib import render_market as market
        from scripts.cli_support import rich_markdown as rich
        own = _own_words(words, "comparisons", "time_axis", "energy_axis", "loss_axis",
                         *(key for key in words if key.startswith("complex_")))
        data = rich.app_data(rich.read("docs/site.md#rotation-studio"), "rotation-studio")
        cyclic, assets[CYCLIC_ASSET] = cyclotomic_comparison(words)
        figures = rich.figure_css_once(rich.region_html(data["results"], {
            "comparisons": comparisons(record, words, data["metrics"]),
            "cyclotomic": cyclic,
        }))
        return _in_english(rotor_replay_html(title=title, element_id="rotation-studio-demo", record=record,
                                             design=True, show_title=False, words=own)
                           + f"<style>{style}{rich.notation_css(figures, markdown)}{market.table_scroll_css()}</style>" + figures, words)
    page = _panel(ui, "rotation-studio", make, ("head", "controls", "stage"))
    return {"tools/#rotation-studio": psw_page.add_part(page, {"js": CYCLIC_PICKER_JS}), **assets}
