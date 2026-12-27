"""Host an authored matching toy; PSWB owns both pixel rendering and quiz UI.

The manuscript defines the target/choice tuples, labels and matching criterion.
The only local logic is choosing the unique matching answer from provider data;
the browser's grading, feedback and retry remain PSWB's existing quiz.
"""
import html

from pswlib import pixel_grid


APP = "pixel-toy"
SIZE = 16
CSS = """
#pixel-toy-panel .pixel-toy-choices {
  display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px
}
#pixel-toy-panel figure {margin:0;text-align:center;min-width:0}
#pixel-toy-panel figure svg {display:block;max-width:100%;height:auto;margin-inline:auto}
#pixel-toy-panel figcaption {overflow-wrap:anywhere}
#pixel-toy-panel .pixel-toy-target {margin-block:8px 16px}
"""


def _grid(row):
    return pixel_grid.pixel_grid_validate(
        pixel_grid.pixel_grid_render(row["mask"], row["palette"], row["effect"], SIZE))


def _match_key(grid, criterion):
    """Answer identity depends on the actual rendered grid, not a choice label."""
    if criterion == "shape":
        return tuple(tuple(bool(i) for i in row) for row in grid["pixels"])
    if criterion == "palette":
        return tuple(grid["colors"])
    if criterion == "pattern":
        return tuple(tuple(row) for row in grid["pixels"])
    if criterion == "picture":
        return pixel_grid.pixel_grid_rgba(grid)
    raise ValueError("unknown matching criterion")


def puzzle_records(data):
    """Resolve the authored puzzles to canonical grids; refuse missing/ambiguous answers."""
    labels = {key: {row["id"]: row["label"] for row in data[key]}
              for key in ("shapes", "palettes", "effects")}
    records = []
    seen = set()
    for puzzle in data["puzzles"]:
        key, criterion = puzzle["id"], puzzle["criterion"]
        if key in seen:
            raise ValueError("duplicate pixel toy puzzle")
        seen.add(key)
        target = _grid(puzzle)
        choices = [_grid(row) for row in data["choices"] if row["puzzle"] == key]
        if len(choices) != 3:
            raise ValueError("a matching puzzle has three choices")
        target_key = _match_key(target, criterion)
        matches = [i for i, grid in enumerate(choices) if _match_key(grid, criterion) == target_key]
        if len(matches) != 1:
            raise ValueError("a matching puzzle has exactly one correct choice")

        def describe(grid):
            return "・".join(labels[k][grid[field]] for k, field in
                            (("shapes", "mask"), ("palettes", "palette"), ("effects", "effect")))

        records.append(dict(id=key, criterion=criterion, question=puzzle["question"], target=target,
                            target_label=describe(target), choices=choices,
                            choice_labels=[describe(grid) for grid in choices], answer=matches[0]))
    if not records or {row["puzzle"] for row in data["choices"]} != seen:
        raise ValueError("choices must belong to an authored matching puzzle")
    return records


def _picture(grid, label, caption, *, choice=None):
    """Only layout and text surround the provider SVG; no image or CSS generator here."""
    attr = ' class="pixel-toy-target"' if choice is None else f' data-pixel-toy-choice="{choice}"'
    return (f"<figure{attr}><div aria-hidden=\"true\">{pixel_grid.pixel_grid_svg(grid, 6)}</div>"
            f"<figcaption><strong>{html.escape(caption)}</strong><br>{html.escape(label)}</figcaption></figure>")


def pixel_toy_panel(ui):
    from scripts.cli_support import rich_markdown as rich

    manuscript = rich.read(f"docs/site.md#{APP}")
    title, words, _ = rich.app_words(manuscript, APP)
    records = puzzle_records(rich.app_data(manuscript, APP))
    sections = []
    component = None
    for record in records:
        key, criterion = record["id"], record["criterion"]
        spec = dict(id=f"pixel-toy-{key}", title=words["answer"], questions=[dict(
            kind="choice", question=record["question"], choices=record["choice_labels"],
            answer=record["answer"], hint=words[f"hint_{criterion}"], explain=words[f"explain_{criterion}"])])
        if component is None:
            # A single provider CSS/module pair binds every quiz on this view.
            component = ui.component_parts("quiz", spec)
            quiz = component["html"]
        else:
            quiz = ui.quiz_html(spec)
        options = "".join(_picture(grid, label, chr(65 + i), choice=chr(65 + i))
                          for i, (grid, label) in enumerate(zip(record["choices"], record["choice_labels"], strict=True)))
        sections.append(f'<section class="ui-card" id="pixel-toy-{key}"><h2>{html.escape(record["question"])}</h2>'
                        + _picture(record["target"], record["target_label"], words["target"])
                        + f'<div class="pixel-toy-choices" role="group" aria-label="{html.escape(words["choose"], quote=True)}">'
                        + options + "</div>" + quiz + "</section>")
    assert component is not None
    body = f'<main class="ui-page" id="pixel-toy-panel"><h1>{html.escape(title)}</h1>' + "".join(sections) + "</main>"
    page = ui.render_document(title=title, trusted_html=body, css=ui.bundled_css() + CSS)
    return ui.add_part(page, {"css": component["css"], "js": component["js"]})
