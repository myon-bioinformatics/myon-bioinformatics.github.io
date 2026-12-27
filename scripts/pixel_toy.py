"""Host an authored matching toy; PSWB owns both pixel rendering and quiz UI.

The manuscript defines the target/choice tuples, labels and matching criterion.
The only local logic is choosing the unique matching answer from provider data;
the browser's grading, feedback and retry remain PSWB's existing quiz.
"""
import html
from pathlib import Path

from pswlib import pixel_grid
from pswlib.quiz import quiz_html


APP = "pixel-toy"
SIZE = 16
CSS = """
#pixel-toy-panel .ui-quiz fieldset {
  display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px
}
#pixel-toy-panel .ui-quiz fieldset>:not(.ui-quiz-choice) {grid-column:1/-1}
#pixel-toy-panel .ui-quiz-choice {
  display:grid;justify-items:center;align-content:start;text-align:center;
  min-width:0;border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:8px 4px
}
#pixel-toy-panel .ui-quiz-choice:has(input:checked) {outline:2px solid var(--ui-accent);outline-offset:-2px}
#pixel-toy-panel .ui-quiz-choice span {overflow-wrap:anywhere}
#pixel-toy-panel figure {margin:0;text-align:center;min-width:0}
#pixel-toy-panel svg {display:block;max-width:100%;height:auto;margin-inline:auto}
#pixel-toy-panel figcaption {overflow-wrap:anywhere}
#pixel-toy-panel .pixel-toy-target {margin-block:8px}
#pixel-toy-random [data-quiz-controls] {gap:4px}
#pixel-toy-random [data-quiz-controls] p {margin-block:0}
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


def _target_picture(grid, label, caption):
    """Only layout and text surround the provider SVG; no image generator here."""
    return (f'<figure class="pixel-toy-target"><div aria-hidden="true">{pixel_grid.pixel_grid_svg(grid, 6)}</div>'
            f"<figcaption><strong>{html.escape(caption)}</strong><br>{html.escape(label)}</figcaption></figure>")


def _picture_choices(quiz, record):
    """Attach the provider drawings to its own native radio labels.

    Keep exactly one text span per label; the existing quiz uses those spans
    when it explains the right answer. No synthetic click or grading handler.
    """
    for i, (grid, text) in enumerate(zip(record["choices"], record["choice_labels"], strict=True)):
        letter = chr(65 + i)
        marker = f"<span>{letter}. {html.escape(text)}</span>"
        if quiz.count(marker) != 1:
            raise ValueError("PSWB quiz choice label changed")
        svg = pixel_grid.pixel_grid_svg(grid, 6).replace(
            "<svg ", f'<svg aria-hidden="true" data-pixel-toy-choice="{letter}" ', 1)
        quiz = quiz.replace(marker, svg + marker, 1)
    return quiz


def _random_panel(words):
    # A canonical quiz remains inert until the browser has generated the
    # first problem. Each new problem clones it, then PSWB binds the session.
    spec = dict(id="pixel-toy-random", title=words["answer"], questions=[dict(
        kind="choice", question=words["random_question"], answer=0,
        choices=[words[f"random_card_{letter}"] for letter in "abc"],
        explain=words["random_explain"], hint=words["random_hint"])])
    return (f'<section class="ui-card" id="pixel-toy-random"><h2>{html.escape(words["random_title"])}</h2>'
            f'<button type="button" class="ui-button" data-random-new disabled>{html.escape(words["random_new"])}</button>'
            f'<p data-random-status role="status">{html.escape(words["random_loading"])}</p>'
            f'<figure class="pixel-toy-target"><div data-random-target role="img" aria-label="{html.escape(words["target"], quote=True)}"></div>'
            f'<figcaption>{html.escape(words["target"])}</figcaption></figure>'
            f'<div data-random-quiz></div><template data-random-template>{quiz_html(spec)}</template>'
            f'<noscript>{html.escape(words["random_noscript"])}</noscript></section>')


def _random_script(ui, words):
    # Only the provider palettes and local module URL travel to the browser.
    # The freshly generated shape and quiz state live in the current DOM.
    words = {name: words[f"random_{name}"] for name in ("ready", "error", "correct", "row")} | {"target": words["target"]}
    palettes = [pixel_grid.PIXEL_GRID_PALETTES[key][1] for key in ("C01", "C02", "C09", "C10")]
    code = Path(__file__).with_name("pixel_toy_random.mjs").read_text(encoding="utf-8")
    return code + "\n" + r"""
{
  const root = document.getElementById("pixel-toy-random");
  if (root) {
    const words = RANDOM_WORDS;
    import("./vendor/pswb/js/pixel-grid.js").then(pixel => {
      bindRandomShapeToy(root, {pixel, palettes: RANDOM_PALETTES, bindQuiz, words});
    }).catch(() => {root.querySelector("[data-random-status]").textContent = words.error;});
  }
}
""".replace("RANDOM_WORDS", ui.script_json(words)).replace("RANDOM_PALETTES", ui.script_json(palettes))


def pixel_toy_panel(ui):
    from scripts.cli_support import rich_markdown as rich

    manuscript = rich.read(f"docs/site.md#{APP}")
    title, words, _ = rich.app_words(manuscript, APP)
    records = puzzle_records(rich.app_data(manuscript, APP))
    sections = [_random_panel(words)]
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
            quiz = quiz_html(spec)
        sections.append(f'<section class="ui-card" id="pixel-toy-{key}">'
                        + _target_picture(record["target"], record["target_label"], words["target"])
                        + _picture_choices(quiz, record) + "</section>")
    assert component is not None
    body = f'<main class="ui-page" id="pixel-toy-panel"><h1>{html.escape(title)}</h1>' + "".join(sections) + "</main>"
    page = ui.render_document(title=title, trusted_html=body, css=ui.bundled_css() + CSS)
    return ui.add_part(page, {"css": component["css"], "js": component["js"] + "\n" + _random_script(ui, words)})
