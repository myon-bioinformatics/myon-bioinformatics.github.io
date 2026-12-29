"""Rotation workshop: project the Aoi verified record using PSWB and DRAW."""
import html

from scripts.sort_wave_lab import _in_english, _own_words, _panel


def read_record():
    from scripts.cli_support import rich_markdown as rich
    return rich.locked_record("vendor/rotor-replay.md", "aoi-rotor-replay/1")[0]


def comparisons(record, words):
    """Draw exact provided samples without independently calculating a curve."""
    import markdown
    from scripts.cli_support import rich_markdown as rich

    figures = []
    for model in record["models"]:
        shape = words[model["assumptions"]["id"]]
        for field, axis in (("kinetic_energy_j", "energy_axis"), ("energy_lost_j", "loss_axis")):
            series = [{"name": words[case["id"]], "x": [r["time_s"] for r in case["rows"]],
                       "y": [r[field] for r in case["rows"]]} for case in model["cases"]]
            figures.append(f"**{shape}**\n\n" + rich.toon_fence("multi-series", {
                "title": words[axis], "x_title": words["time_axis"], "y_title": words[axis], "series": series}))
    # ↔️ one card a chart, side by side: each object's energy, then its loss
    source = ":::cards " + words["comparisons"] + "\n" + "\n---\n".join(figures) + "\n:::"
    fragment = rich.figure_css_once(rich.render_fragment(source, build_time={}))
    return (f'<details id="rotation-comparisons"><summary>{html.escape(words["comparisons"])}</summary>'
            f'<style>{rich.notation_css(fragment, markdown)}</style>{fragment}</details>')


def rotation_panel(ui):
    from pswlib.rotor_replay import rotor_replay_html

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
        own = _own_words(words, "comparisons", "time_axis", "energy_axis", "loss_axis")
        return _in_english(rotor_replay_html(title=title, element_id="rotation-studio-demo", record=record,
                                             design=True, show_title=False, words=own)
                           + f"<style>{style}</style>" + comparisons(record, words), words)
    return _panel(ui, "rotation-studio", make, ("head", "controls", "stage"))
