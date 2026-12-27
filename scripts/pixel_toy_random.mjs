/* The toy's content generator: connected random shapes, not a renderer or grader.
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
