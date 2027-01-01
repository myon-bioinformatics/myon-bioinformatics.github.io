"""Project one Aoi-verified Markdown+TOON record into the two existing workshops."""
from __future__ import annotations

import html
import json
import re

import markdown

from scripts.cli_support import rich_markdown as rich


def read_record():
    return rich.locked_record("vendor/math-replay.md", "aoi-math-replay/1")


def _cards(title, cards):
    if not cards:
        raise ValueError("cannot display an empty record")
    return ":::cards " + title + "\n" + "\n---\n".join(cards) + "\n:::"


def _series(rows, x, y, title, x_title, y_title, *, scale=1, reference=None, compact=False):
    args = {"title": title, "x": [r[x] for r in rows],
            "y": [r[y]/scale if scale != 1 else r[y] for r in rows],
            "x_title": x_title, "y_title": y_title, "mode": "lines+markers"}
    if reference is not None:
        # One dashed reference through DRAW's existing coincident-guide contract.
        args.update(name=y_title, y_guides=[reference] * 3)
    source = rich.toon_fence("series", args)
    # A private rendering fence: it takes exactly the same TOON series, not a
    # second data definition. It only chooses a smaller native DRAW layout.
    return source.replace("```toon", "```math-limit-series", 1) if compact else source


def _compact_series_html(body):
    draw = rich._dragowing()
    spec = draw.series_figure(**rich._toon().parse_toon(body)["series"])
    layout = spec["layout"]
    layout.update(width=300, height=260, margin={"l": 70, "r": 14, "t": 44, "b": 54})
    layout["font"]["size"] = 16
    raw = draw.figure_svg(spec)
    image = draw.figure_themed_svg(spec, label=draw.figure_fence_alt(spec)).replace(
        "<svg ", '<svg style="max-width:100%;height:auto" ', 1)
    # DRAW's interpolated cursor, exact readings and responsive SVG all use
    # this same native geometry; no second plot or re-computation of values.
    frame = draw._series_scrub(spec, raw, image)
    if not frame:
        raise ValueError("expected a numerical series with unique x for the limit replay")
    return frame.replace('class="dragowing-figure"', 'class="dragowing-figure compact-math-series"', 1)


# The four rank matrices belong to an existing, lazily loaded workshop view.
# Keep the original SVG and its shared size/print control unchanged. On a
# narrow screen the compact SVG is the alternate of that same control.
_RANK_MATRIX_SIZE_CSS = (
    '#pyramid-math-replay figure[data-rank-native]>svg[data-rank-compact]{display:none}'
    '@media screen{#pyramid-math-replay figure[data-rank-native]{container-type:inline-size}'
    '@container (min-width:280px){'
    '#pyramid-math-replay figure[data-rank-native]:not(:has(>.ui-figure-size>input:checked))'
    '>svg:not([data-rank-compact]){display:none}'
    '#pyramid-math-replay figure[data-rank-native]:not(:has(>.ui-figure-size>input:checked))'
    '>svg[data-rank-compact]{display:block;width:min(100%,420px);height:auto;margin-inline:auto}}}'
    '@media screen and (max-width:520px){'
    '#pyramid-math-replay:has(>.fold-tabs>details[data-rank-topic][open])::details-content{padding-inline:0}'
    '#pyramid-math-replay details[data-rank-topic]::details-content{padding-inline:0}'
    '#pyramid-math-replay details[data-rank-topic]>.markdown-cards{padding-inline:0;scroll-padding-inline:0}'
    '#pyramid-math-replay details[data-rank-topic] .markdown-card:has(>figure[data-rank-native])'
    '{flex-basis:100%;padding-inline:4px}}'
)


def _rank_matrix_html(body):
    """Project the same rank TOON through DRAW, with the original available for detail and print."""
    from pswlib import render_market
    draw = rich._dragowing()
    render = render_market.fence_renderers(dragowing=draw, blocks=False, figure_spacing="narrow",
                                           figure_display="fit")["dragowing-figure"]
    matrix = rich._toon().parse_toon(body)["matrix"]
    record = {"kind": "matrix", "args": matrix}
    original = render(json.dumps(record, ensure_ascii=False, allow_nan=False))
    # Only this generated implicit layout is eligible. Explicit author sizes
    # (including spacing) are not replaced by a screen preset.
    if any(key in matrix for key in ("width", "height", "font_size", "margin", "spacing")):
        return original
    compact_record = {**record, "args": {**matrix, "width": 280, "height": 360, "font_size": 14}}
    try:
        compact = render(json.dumps(compact_record, ensure_ascii=False, allow_nan=False))
    except ValueError as error:
        if str(error) not in ("figure dimensions leave insufficient room for data and labels",
                              "figure dimensions leave insufficient room for automatic axis labels"):
            raise
        return original
    if (not original.startswith('<figure class="dragowing-figure"')
            or original.count("<svg ") != 1 or compact.count("<svg ") != 1
            or not original.endswith("</svg></figure>") or not compact.endswith("</svg></figure>")):
        return original
    svg = compact[compact.index("<svg "):-len("</figure>")].replace("<svg ", '<svg data-rank-compact="" ', 1)
    return (original.replace('<figure class="dragowing-figure"',
                             '<figure class="dragowing-figure" data-rank-native=""', 1)[:-len("</figure>")]
            + svg + "</figure>")


def _spin(values):
    if not values or any(type(v) is not int or v not in (-1, 1) for v in values):
        raise ValueError("invalid spin state")
    return " ".join("↑" if v == 1 else "↓" for v in values)


def _section(identifier, title, help_text, source, sha, href, other_id, other_label, *, case="", note=""):
    """A fold of its own, or with ``case`` one of 推定・推移工房's library entries: a card like the topics', shown when it is picked."""
    fragment = rich.figure_strips(rich.figure_css_once(rich.render_fragment(source, build_time={"math-limit-series": _compact_series_html,
                                                                                     "math-rank-matrix": _rank_matrix_html})))
    opened, closed = (f'<details id="{identifier}" name="pyramid-replays" data-math-source-sha="{sha}"><summary>{html.escape(title)}</summary>', "</details>") if not case else (
        f'<article id="{identifier}" class="ui-card" data-math-source-sha="{sha}" data-library-of="simulation-case" data-library-case="{case}" hidden>'
        f'<h2>{html.escape(title)}</h2><p class="pocket-note">{html.escape(note)}</p>', "</article>")
    if not case:      # 🏷️ its topics side by side as labels, one open at a time (rich.fold_tabs_css, as the row it stands in)
        before, *topics = re.split(r"<h3[^>]*>(.*?)</h3>", fragment, flags=re.S)
        def topic(at, title, body):
            # Reclaim the two existing fold paddings only for a topic made up
            # entirely of implicit rank matrices. An authored layout in the
            # same topic keeps the old card geometry.
            compact = body.count('data-rank-native=""')
            rank = ' data-rank-topic=""' if compact and compact == body.count('<figure class="dragowing-figure"') else ""
            return f'<details name="{identifier}-topic"{"" if at else " open"}{rank}><summary>{title}</summary>{body}</details>'
        fragment = before + '<div class="fold-tabs">' + "".join(
            topic(at, title, body) for at, (title, body) in enumerate(zip(topics[::2], topics[1::2]))) + "</div>"
    # 📱 The fixed-size DRAW SVG shrinks as a whole, not as a clipped
    # viewport. The scrub's reading strip keeps its own horizontal control.
    fit = ("#pyramid-math-replay .dragowing-figure{min-width:0;max-width:100%;margin-inline:0}"
           "#pyramid-math-replay .dw-plot{min-width:0;max-width:100%}"
           "#pyramid-math-replay .dw-plot>svg{width:100%!important;min-width:0!important;max-width:100%!important;height:auto!important}"
           "#pyramid-math-replay .compact-math-series .dw-plot{width:min(100%,560px)}") if not case else ""
    rank_css = _RANK_MATRIX_SIZE_CSS if 'data-rank-native=""' in fragment else ""
    return (f'{opened}<p>{html.escape(help_text)}</p>'
            f'<p><a href="#{other_id}">{html.escape(other_label)}</a> · '
            f'<a href="{html.escape(href, quote=True)}">📄 元の記録</a></p>'
            f'<style>{rich.notation_css(fragment, markdown)}{fit}{rank_css}</style>{fragment}{closed}')


def algorithm_replay(words):
    data, sha, href = read_record()
    portions = []
    for case in data["cumulative"]:
        operation = case["operation"]
        title = words["math_sum"] if operation == "sum" else words["math_product"]
        rows = case["rows"]
        cards = [f"**{r['step']}. {words['math_initial'] if r['term'] is None else words['math_term'].format(term=r['term'])}**"
                 f"\n\n{words['math_value']}：{r['value']}" for r in rows]
        portions.append(f"### {title}\n\n" + _series(rows, "step", "value", title, words["math_step"], words["math_value"])
                        + "\n\n" + _cards(title, cards))
    matrix = data["matrix"]
    labels = [str(i + 1) for i in range(len(matrix["source"]))]
    columns = [str(i + 1) for i in range(len(matrix["source"][0]))]

    scale_values = [v for row in matrix["source"] for v in row]
    color_range = [min(scale_values), max(scale_values)]

    def matrix_figure(values, title):
        source = rich.toon_fence("matrix", {"title": title, "x": columns, "y": labels,
                                           "z": values, "color_range": color_range})
        return source.replace("```toon", "```math-rank-matrix", 1)
    matrices = [f"**{words['math_matrix_source']}**\n\n" + matrix_figure(matrix["source"], words["math_matrix_source"])]
    for row in matrix["rows"]:
        title = words["math_rank"].format(rank=row["requested_rank"])
        verdict = words["math_within"] if row["accepted"] else words["math_exceeds"]
        matrices.append(f"**{title}**\n\n" + matrix_figure(row["approximation"], title)
                        + "\n\n" + words["math_error"].format(error=row["max_abs_error"], budget=row["error_budget"], verdict=verdict))
    portions.append(f"### {words['math_matrix']}\n\n" + _cards(words["math_matrix"], matrices))
    limit = data["limit"]
    rows = limit["rows"]
    cards = [f"**n = {r['n']:,}**\n\n"
             f"{words['math_limit_log_value']}：{r['scaled_natural_log']:.12g}\n\n"
             f"{words['math_limit_exp_value']}：{r['value']:.12g}\n\n"
             f"{words['math_limit_log_error']}：{r['natural_log_error']:.6g} / "
             f"{words['math_limit_error']}：{r['absolute_error']:.6g}" for r in rows]
    portions.append(f"### {words['math_limit']}\n\n{words['math_limit_note']}\n\n"
                    + words["math_limit_log_reference"].format(reference=limit["natural_log_reference"]) + "\n\n"
                    + _series(rows, "natural_log_n", "scaled_natural_log", words["math_limit_log"], "ln n",
                              words["math_limit_log_value"], reference=limit["natural_log_reference"], compact=True)
                    # Keep the two figures vertically separate, not a clipped strip.
                    + "\n\n" + words["math_limit_exp_reference"].format(reference=limit["reference"]) + "\n\n"
                    + _series(rows, "natural_log_n", "value", words["math_limit_exp"], "ln n",
                              words["math_limit_exp_value"], reference=limit["reference"], compact=True)
                    + "\n\n" + _cards(words["math_limit"], cards))
    ising = data["ising"]
    partition = ising["finite_partition"]
    states = partition["rows"]
    cards = [f"**{i}. {_spin(r['spins'])}**\n\n{words['math_weight']}：{r['weight']:.8g}\n\n"
             f"Σ：{r['partition_partial']:.10g}" for i, r in enumerate(states, 1)]
    p = ising["premises"]
    portions.append(f"### {words['math_partition']}\n\n"
                    + words["math_partition_note"].format(n=p["spins"], t=p["temperature_k"], j=p["coupling_j"], z=partition["partition"])
                    + "\n\n" + _cards(words["math_partition"], cards))
    product = partition["bond_product_example"]["rows"]
    portions.append(f"### {words['math_bonds']}\n\n" + _cards(words["math_bonds"], [
        f"**{r['step']}. {words['math_initial'] if r['term'] is None else format(r['term'], '.8g')}**\n\nΠ：{r['value']:.10g}"
        for r in product]))
    trace = ising["metropolis"]["rows"]
    portions.append(f"### {words['math_metropolis']}\n\n{words['math_metropolis_note']}\n\n"
                    + _cards(words["math_metropolis"], [
                        f"**{r['step']}. {words['math_accept'] if r['accepted'] else words['math_reject']}**\n\n"
                        f"{_spin(r['before'])} → {_spin(r['candidate'])}\n\n"
                        f"{words['math_after']}：{_spin(r['after'])}\n\n"
                        f"ΔE = {r['delta_energy_j']:.6g} J" for r in trace]))
    return _section("pyramid-math-replay", words["math_open"], words["math_help"], "\n\n".join(portions),
                    sha, href, "simulation-ising-replay", words["math_physical_link"])


def physical_replay(words, note):
    data, sha, href = read_record()
    ising = data["ising"]
    p = ising["premises"]
    phys = ising["physical_reference"]
    scale = phys["energy_scale_j"]
    rows = phys["rows"]
    trace = ising["metropolis"]["rows"]
    source = words["ising_premise"].format(n=p["spins"], t=p["temperature_k"], j=p["coupling_j"], seed=p["seed"], steps=p["steps"])
    source += "\n\n" + words["ising_limit_note"] + "\n\n"
    source += _series(rows, "temperature_k", "energy_per_spin_j", words["ising_energy"], "T (K)", "U/N (10^-21 J)", scale=scale)
    source += "\n\n" + _series(rows, "temperature_k", "free_energy_per_spin_j", words["ising_free"], "T (K)", "F/N (10^-21 J)", scale=scale)
    source += "\n\n" + words["ising_trace_note"] + "\n\n"
    source += _series(trace, "step", "magnetization_per_spin", words["ising_magnetization"], words["ising_attempt"], "m")
    source += "\n\n" + _series(trace, "step", "energy_j", words["ising_total_energy"], words["ising_attempt"], "E (10^-21 J)", scale=scale)
    source += "\n\n" + _cards(words["ising_states"], [
        f"**{words['ising_attempt']} {r['step']}**\n\n{_spin(r['after'])}\n\nE = {r['energy_j']:.6g} J / m = {r['magnetization_per_spin']}"
        for r in trace])
    return _section("simulation-ising-replay", words["ising_open"], words["ising_help"], source,
                    sha, href, "pyramid-math-replay", words["ising_algorithm_link"], case="ising-chain", note=note)
