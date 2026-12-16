# Generated browser assets

The generator is the installed `pysaiyanweboo` dependency (the `pages` group). `[tool.uv.sources]` in
`pyproject.toml` follows PySaiyanWeBoo main; `uv.lock` resolves it to one full commit. The front page (`index.html`, from `scripts/front_page.py`: shell, 🧰 Tools
cards, the profile and projects rendered in every display mode, stylesheet and script in one file; outside the
lock because it follows the refreshed `api/repos.json`), the generated CSS/JS and the pages are not kept in git
(`.gitignore`); only the license under `tools/vendor/pswb/` is. `--output DIR` writes the
generated files, `--stage DIR` writes the whole site (public static files plus generated files).

`pswb-assets.lock.json` (`pswb-generated/3`) records the commit and SHA-256
of what the locked generator writes: PySaiyanWeBoo's shared assets under `tools/vendor/pswb/`. Normal generation
checks the installed git provenance, the uv.lock commit, lock schema, public paths and every output hash before writing.
A mismatch fails the build before upload; there is no fallback to stale assets. The lock changes only when `uv lock --upgrade-package pysaiyanweboo` moves the commit; `--refresh-lock` then rewrites it.
`tools/vendor/pswb/generated.lock.json` publishes this provenance beside the assets.
The lab's `publication.json` separately identifies the imported report source.

🧰 The same generator also builds this site's own panels of the one screen: each 🧰 Tools card that names its maker (`make` in
`scripts/front_page.py`, `card_parts()` in `scripts/project_pages.py`): 🪐 the world, 📝 Better than Word, 🧾 PySaiyanWeBoo's JUnit
reader, 📍 the map, 🎞 the GIF workshop and 💬 the chat. Each is keyed `folder/#name`: the folder its document is built for (the
screen's, `tools/`) and its `#name` on `tools/index.html`. None is
published as a page of its own. 🔓 They and the files a maker brings beside its panel (the world's CSS and JS, Better than Word's
room, the chat's sources) are built from this repository's source at build time and are not in the lock: git already holds
that source, and a hash of every panel made each change to a tool rewrite the lock, so two such pull requests always conflicted
on it.

The two published pages share one chrome (`add_site_chrome()`): the header (the board with the clock and the page's description,
🏠 ⭐ ⚙️: PySaiyanWeBoo's chrome from the spec `tools_chrome()` makes), the side (☰ ⋯) and the foot (🚪 PySaiyanWeBoo's Door-to-Door,
every tool as a pull-down, then 🐦 who made the site (a card) and 📦 the page's own size: `tools_door()`, PySaiyanWeBoo's `door_html(foot=True)` and
`stamp_page_size()`).

## Reproduce

```sh
uv run --locked --only-group pages python scripts/project_pages.py --output /tmp/generated-pswb
uv run --locked --only-group pages python -c "from scripts.project_pages import main; main(['--output', '/tmp/generated-pswb'])"
uv run --locked --only-group pages python scripts/project_pages.py --stage .generated-site
```

For a small local build use only the commands above. Printing from an existing browser
(including Save as PDF) does not require Playwright. The Stagehand screenshot job uses
`preview` for the generator and BTK static server, and Node Playwright for actual screenshots.
Use `samples` for Python browser recordings and GIF encoding.

Run tests separately:

```sh
uv run --locked pytest tests
uv run --locked --only-group browser python -m pytest tests/test_front_page.py
```

The front page tests stage the site themselves; stage `.generated-site` before running the MCP lab's Node specs.
Use a fresh output directory to reproduce a deployment.

`--copy-source` copies the files in `PUBLIC_SOURCE_FILES` from `scripts/project_pages.py`. Add a path there when a new
file needs to be served verbatim. The list covers public JSON endpoints and browser settings, icons and the web app
manifest, the HTML import guide, demo GIFs and their browser receipt, Niconico's browser script, and licenses.
The weekly note (`docs/weekly-view.md`; a table's number columns become bars, `table_bars()`) is rendered into `index.html`, and the chat's Python and dependencies are embedded in its HTML for
Pyodide. The generation and recording steps write those pages, the chat index, and other built assets directly to the
output directory. Build scripts, development docs, tests, and caches stay in the checkout.

## Move the generator pin

1. Review the upstream commit; set its full SHA in both dependency definitions.
2. Run `uv lock` and `uv sync --locked --only-group pages`.
3. Run `uv run --locked --only-group pages python scripts/project_pages.py --refresh-lock`.
4. Review the changed hashes, then run Python and browser checks.

`--refresh-lock --output DIR` supports refreshing and building together.
Refresh rejects an installed commit that differs from the dependency pin. All
rendering and provenance checks finish before the lock is touched.
Invalid output paths are rejected before refreshing. Filesystem write errors may
still leave partial writes; restore the reviewed snapshot from git and retry.
CI verifies hashes and never refreshes expected hashes automatically.

Rollback requires reverting the dependency pin, lock and generated assets together.
Other repositories and the parent child-head baseline require their own reviewed
updates; this change does not move those pins.
