"""Rotation workshop: project the Aoi verified record using PSWB and DRAW."""
import hashlib
import html
import json
from pathlib import Path

from scripts.sort_wave_lab import _panel

ROOT = Path(__file__).resolve().parents[1]
RECORD = "vendor/rotor-replay.md"


def read_record():
    from scripts.cli_support import rich_markdown as rich
    lock = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
    rows = [row for row in lock if row["destination"] == RECORD]
    raw = (ROOT / RECORD).read_bytes()
    if len(rows) != 1 or rows[0]["repository"] != "myon-bioinformatics/Aoi" or rows[0]["source"] != "research/rotor_replay.md" or hashlib.sha256(raw).hexdigest() != rows[0]["sha256"]:
        raise ValueError("rotation TOON does not match locked Aoi record")
    record = rich.toon_block(raw.decode("utf-8"), "expected one verified rotor record")
    if record.get("schema") != "aoi-rotor-replay/1":
        raise ValueError("wrong rotor schema")
    return record


def comparisons(record, words):
    """Draw exact provided samples without independently calculating a curve."""
    import markdown
    from scripts.cli_support import rich_markdown as rich

    figures = []
    for model in record["models"]:
        shape = words[model["assumptions"]["id"]]
        snippets = [f"## {shape}\n\n"]
        for field, axis in (("kinetic_energy_j", "energy_axis"), ("energy_lost_j", "loss_axis")):
            series = [{"name": words[case["id"]], "x": [r["time_s"] for r in case["rows"]],
                       "y": [r[field] for r in case["rows"]]} for case in model["cases"]]
            snippets.append(rich.toon_fence("multi-series", {
                "title": words[axis], "x_title": words["time_axis"], "y_title": words[axis], "series": series}))
        figures.append("\n".join(snippets))
    fragment = rich.figure_css_once(rich.render_fragment("\n\n".join(figures), build_time={}))
    return (f'<details id="rotation-comparisons"><summary>{html.escape(words["comparisons"])}</summary>'
            f'<style>{rich.notation_css(fragment, markdown)}</style>{fragment}</details>')


def rotation_panel(ui):
    from pswlib.rotor_replay import rotor_replay_html

    def make(title, words):
        record = read_record()
        chart_words = {"noscript", "comparisons", "time_axis", "energy_axis", "loss_axis"}
        return (rotor_replay_html(title=title, element_id="rotation-studio-demo", record=record,
                                  design=True, show_title=False, words={k: v for k, v in words.items() if k not in chart_words})
                + comparisons(record, words))
    return _panel(ui, "rotation-studio", make, ("head", "controls", "stage"))
