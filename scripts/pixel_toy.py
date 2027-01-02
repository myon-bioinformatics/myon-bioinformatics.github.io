"""Host an authored matching toy; PSWB owns pixel data and quiz UI; DRAW owns SVG rendering.

The manuscript defines the target/choice tuples, labels and matching criterion.
The only local logic is choosing the unique matching answer from provider data;
the browser's grading, feedback and retry remain PSWB's existing quiz.
"""
import html

from pswlib import pixel_grid
from pswlib.quiz import quiz_html


def _pixel_grid_svg(grid, scale):
    """Use the canonical vendored DRAW renderer; pixel grid data remains PSWB's."""
    from tools import rich_markdown
    return rich_markdown._dragowing().static_svg().pixel_grid_svg(grid, scale)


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
#pixel-toy-panel .ui-shelf-row>li {display:block;justify-items:stretch;width:min(100% - 32px,480px);min-width:0}
#pixel-toy-panel .ui-shelf-row>li>.ui-card {margin-block:0;height:100%;box-sizing:border-box}
/* 🧩 A card is one question: the quiz stands in it without its own boxes, its heading (the question says it) or a count to 1. */
#pixel-toy-panel :is(.ui-quiz,.ui-quiz-card) {margin:0;padding:0;border:0;background:none;box-shadow:none}
#pixel-toy-panel .ui-quiz>:is(h2,[data-quiz-controls],p.ui-muted) {display:none}
#pixel-toy-panel :is(h2,h3) {margin-block:0 8px}
#pixel-toy-random p {margin-block:8px}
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
    return (f'<figure class="pixel-toy-target"><div aria-hidden="true">{_pixel_grid_svg(grid, 6)}</div>'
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
        svg = _pixel_grid_svg(grid, 6).replace(
            "<svg ", f'<svg aria-hidden="true" data-pixel-toy-choice="{letter}" ', 1)
        quiz = quiz.replace(marker, svg + marker, 1)
    return quiz


def _random_panel(words, order, region_html):
    # A canonical quiz remains inert until the browser has generated the
    # first problem. Each new problem clones it, then PSWB binds the session.
    spec = dict(id="pixel-toy-random", title=words["answer"], questions=[dict(
        kind="choice", question=words["random_question"], answer=0,
        choices=[f'{words["random_card"]} {letter}' for letter in "ABC"],
        explain=words["random_explain"], hint=words["random_hint"])])
    regions = {
        "heading": f'<h3>{html.escape(words["random_title"])}</h3>',
        "new": f'<button type="button" class="ui-button" data-random-new disabled>{html.escape(words["random_new"])}</button>',
        "status": f'<p data-random-status role="status">{html.escape(words["random_loading"])}</p>',
        "target": (f'<figure class="pixel-toy-target"><div data-random-target role="img" aria-label="{html.escape(words["target"], quote=True)}"></div>'
                   f'<figcaption>{html.escape(words["target"])}</figcaption></figure>'),
        "quiz": f'<div data-random-quiz></div><template data-random-template>{quiz_html(spec)}</template>',
        "noscript": f'<noscript>{html.escape(words["random_noscript"])}</noscript>',
    }
    return ('<li><section class="ui-card" id="pixel-toy-random">'
            + region_html(order, regions) + '</section></li>')


RANDOM_SCRIPT = r"""/* The toy's content generator: connected random shapes, not a renderer or grader.
 * PSWB's pixelGridValidate/pixelGridSvg render the resulting records, and
 * bindQuiz handles the native radio labels, feedback and retry.
 */
const PUZZLE_SIDE = 10;
function puzzlePick(items, random) {
  const unit = random();
  if (!Number.isFinite(unit) || unit < 0 || unit >= 1 || !items.length) {
    throw new Error("invalid random puzzle draw");
  }
  return items[Math.floor(unit * items.length)];
}
function puzzleNeighbors(cell) {
  const x = cell % PUZZLE_SIDE, y = Math.floor(cell / PUZZLE_SIDE);
  return [x > 0 ? cell - 1 : -1, x + 1 < PUZZLE_SIDE ? cell + 1 : -1,
          y > 0 ? cell - PUZZLE_SIDE : -1, y + 1 < PUZZLE_SIDE ? cell + PUZZLE_SIDE : -1].filter(i => i >= 0);
}
function puzzleFrontier(cells) {
  return [...new Set([...cells].flatMap(puzzleNeighbors))].filter(i => !cells.has(i));
}
function puzzleConnected(cells) {
  const pending = [[...cells][0]], visited = new Set();
  while (pending.length) {
    const cell = pending.pop();
    if (visited.has(cell)) continue;
    visited.add(cell);
    pending.push(...puzzleNeighbors(cell).filter(i => cells.has(i) && !visited.has(i)));
  }
  return visited.size === cells.size;
}
function puzzlePoints(cells) {
  const points = [...cells].map(cell => [cell % PUZZLE_SIDE, Math.floor(cell / PUZZLE_SIDE)]);
  const minX = Math.min(...points.map(p => p[0])), minY = Math.min(...points.map(p => p[1]));
  return points.map(([x, y]) => [x - minX, y - minY]).sort((a, b) => a[1] - b[1] || a[0] - b[0]);
}
function puzzleShapeKey(cells) {
  return JSON.stringify(puzzlePoints(cells));
}
function puzzleAlternatives(cells) {
  // Move just one cell while keeping the silhouette connected. No unbounded
  // retries, even if an injected RNG always returns one value.
  const seen = new Set([puzzleShapeKey(cells)]), alternatives = [];
  for (const removed of cells) {
    const rest = new Set(cells);
    rest.delete(removed);
    if (!puzzleConnected(rest)) continue;
    for (const added of puzzleFrontier(rest)) {
      const candidate = new Set([...rest, added]), key = puzzleShapeKey(candidate);
      if (!seen.has(key)) {
        seen.add(key);
        alternatives.push(candidate);
      }
    }
  }
  return alternatives;
}
function puzzleGrid(cells, colors, pixel, side) {
  const points = puzzlePoints(cells);
  const padX = Math.floor((side - 1 - Math.max(...points.map(p => p[0]))) / 2);
  const padY = Math.floor((side - 1 - Math.max(...points.map(p => p[1]))) / 2);
  const pixels = Array.from({length: side}, () => Array(side).fill(0));
  for (const [x, y] of points) pixels[y + padY][x + padX] = 1;
  return pixel.pixelGridValidate({schema: pixel.PIXEL_GRID_SCHEMA, width: side, height: side,
                                  colors, pixels});
}
export function makeRandomShapePuzzle({pixel, palettes, random = Math.random, previous = ""}) {
  const count = puzzlePick([8, 9, 10, 11, 12, 13, 14], random);
  let target = new Set([Math.floor(PUZZLE_SIDE / 2) * (PUZZLE_SIDE + 1)]);
  while (target.size < count) target.add(puzzlePick(puzzleFrontier(target), random));
  // A deliberate new problem differs from the current silhouette, even in
  // the repeated-draw case. It is not a claim of globally unique shapes.
  if (puzzleShapeKey(target) === previous) target = puzzlePick(puzzleAlternatives(target), random);
  const key = puzzleShapeKey(target), alternatives = puzzleAlternatives(target);
  const first = puzzlePick(alternatives, random);
  const second = puzzlePick(alternatives.filter(cells => cells !== first), random);
  const answer = puzzlePick([0, 1, 2], random), shapes = [first, second];
  shapes.splice(answer, 0, target);
  const colors = ["#00000000", puzzlePick(palettes, random)];
  // Fit the whole round to one common board, so compact shapes fill the
  // available screen instead of being tiny in a 10x10 empty field.
  const side = Math.min(PUZZLE_SIDE, 2 + Math.max(2, ...shapes.flatMap(puzzlePoints).flat()));
  return {key, answer, target: puzzleGrid(target, colors, pixel, side),
          choices: shapes.map(cells => puzzleGrid(cells, colors, pixel, side))};
}
function puzzlePicture(grid, pixel) {
  const doc = new DOMParser().parseFromString(pixel.pixelGridSvg(grid, 16), "image/svg+xml");
  const picture = document.importNode(doc.documentElement, true);
  picture.setAttribute("aria-hidden", "true");
  return picture;
}
function puzzleDescription(grid, words) {
  // The exact rows are also available to a screen reader, not just color.
  return grid.pixels.map((row, i) => `${words.row} ${i + 1}: ${row.map(c => c ? "●" : "○").join("")}`).join(" / ");
}
export function bindRandomShapeToy(root, {pixel, palettes, bindQuiz, words, random = Math.random}) {
  if (!root || root.hasAttribute("data-random-mounted")) return;
  const button = root.querySelector("[data-random-new]"), status = root.querySelector("[data-random-status]");
  const target = root.querySelector("[data-random-target]"), quizHost = root.querySelector("[data-random-quiz]");
  const template = root.querySelector("template[data-random-template]");
  let previous = "";
  const next = () => {
    const puzzle = makeRandomShapePuzzle({pixel, palettes, previous, random});
    const fragment = template.content.cloneNode(true), quiz = fragment.querySelector("[data-ui-quiz]");
    const card = quiz.querySelector(".ui-quiz-card");
    card.dataset.quizAnswer = String(puzzle.answer);
    const labels = card.querySelectorAll(".ui-quiz-choice");
    if (labels.length !== 3) throw new Error("PSWB quiz choice contract changed");
    for (let i = 0; i < labels.length; i++) {
      const label = labels[i], text = label.querySelector("span"), svg = puzzlePicture(puzzle.choices[i], pixel);
      const letter = String.fromCharCode(65 + i);
      svg.dataset.pixelToyChoice = letter;
      label.setAttribute("aria-label", `${text.textContent} · ${puzzleDescription(puzzle.choices[i], words)}`);
      label.insertBefore(svg, text);
    }
    // Keep the provider's static explanation correct as well; the real
    // interactive grader reads only its existing data-quiz-answer contract.
    card.querySelector("[data-quiz-static] strong").textContent = words.correct + labels[puzzle.answer].querySelector("span").textContent;
    target.replaceChildren(puzzlePicture(puzzle.target, pixel));
    target.setAttribute("aria-label", words.target + " · " + puzzleDescription(puzzle.target, words));
    quizHost.replaceChildren(fragment);
    bindQuiz(quiz);
    previous = puzzle.key;
    status.textContent = words.ready;
  };
  const tryNext = () => {
    try { next(); }
    catch (error) { status.textContent = words.error; throw error; }
  };
  tryNext();
  button.disabled = false;
  button.addEventListener("click", tryNext);
  root.setAttribute("data-random-mounted", "");
}
"""


def _random_script(words, palettes):
    # Only the provider palettes and local module URL travel to the browser.
    # The freshly generated shape and quiz state live in the current DOM.
    from pswlib import shared as _psw_shared
    words = {name: words[f"random_{name}"] for name in ("ready", "error", "correct", "row")} | {"target": words["target"]}
    palettes = [pixel_grid.PIXEL_GRID_PALETTES[key][1] for key in palettes]
    return RANDOM_SCRIPT + "\n" + r"""
{
  const root = document.getElementById("pixel-toy-random");
  if (root) {
    const words = RANDOM_WORDS;
    import("./vendor/pswb/js/pixel-grid.js").then(pixel => {
      bindRandomShapeToy(root, {pixel, palettes: RANDOM_PALETTES, bindQuiz, words});
    }).catch(() => {root.querySelector("[data-random-status]").textContent = words.error;});
  }
}
""".replace("RANDOM_WORDS", _psw_shared.script_json(words)).replace("RANDOM_PALETTES", _psw_shared.script_json(palettes))


def pixel_toy_panel(ui):
    from pswlib import components as _psw_components
    from pswlib import sources as psw_sources
    from pswlib import page as psw_page
    from scripts.cli_support import rich_markdown as rich

    manuscript = rich.read(f"docs/site.md#{APP}")
    title, words, _ = rich.app_words(manuscript, APP)
    data = rich.app_data(manuscript, APP)
    layout = rich.app_layout(manuscript, APP, "shelf", "random", "fixed")
    records = puzzle_records(data)
    random = _random_panel(words, layout["random"], rich.region_html)
    fixed = []
    component = None
    for record in records:
        key, criterion = record["id"], record["criterion"]
        spec = dict(id=f"pixel-toy-{key}", title=words["answer"], questions=[dict(
            kind="choice", question=record["question"], choices=record["choice_labels"],
            answer=record["answer"], hint=words[f"hint_{criterion}"], explain=words[f"explain_{criterion}"])])
        if component is None:
            # A single provider CSS/module pair binds every quiz on this view.
            component = _psw_components.component_parts("quiz", spec)
            quiz = component["html"]
        else:
            quiz = quiz_html(spec)
        fixed.append(f'<li><section class="ui-card" id="pixel-toy-{key}">'
                     + rich.region_html(layout["fixed"], {
                         "target": _target_picture(record["target"], record["target_label"], words["target"]),
                         "quiz": _picture_choices(quiz, record),
                     }) + "</section></li>")
    assert component is not None
    # ↔️ The made-up puzzle, then the fixed ones, go sideways in PSWB's ui-shelf-row (as rich_markdown.figure_strip), not down the page.
    shelf = rich.region_html(layout["shelf"], {"random": random, "fixed": "".join(fixed)})
    body = (f'<main class="ui-page" id="pixel-toy-panel"><h1>{html.escape(title)}</h1><h2 id="pixel-toy-fixed">{html.escape(words["fixed"])}</h2>'
            f'<ul class="ui-shelf-row" tabindex="0" aria-labelledby="pixel-toy-fixed">{shelf}</ul></main>')
    page = psw_page.render_document(title=title, trusted_html=body, css=psw_sources.bundled_css() + CSS)
    return psw_page.add_part(page, {"css": component["css"], "js": component["js"] + "\n" + _random_script(words, [row["id"] for row in data["palettes"]])})
