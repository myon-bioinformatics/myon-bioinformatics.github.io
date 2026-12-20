# Generated browser assets

The generator is the installed `pysaiyanweboo` dependency (the `pages` group). `[tool.uv.sources]` in
`pyproject.toml` follows PySaiyanWeBoo main; `uv.lock` resolves it to one full commit. The front page (`index.html`, from `scripts/front_page.py`: shell, 🧰 Tools
cards, the profile and projects rendered in every display mode, stylesheet and script in one file; from the refreshed `api/repos.json`), the generated CSS/JS and the pages are not kept in git
(`.gitignore`); only the license under `tools/vendor/pswb/` is. `--output DIR` writes the
generated files, `--stage DIR` writes the whole site (public static files plus generated files).

Normal generation checks the installed git provenance against the sole `uv.lock` pin and verifies
the declared public asset paths. `tools/vendor/pswb/generated.lock.json` (`pswb-generated/3`)
is generated alongside the shared CSS/JS: it records the pinned commit and the SHA-256 of the exact
output bytes. It is a receipt, not a build input or a second checked-in lock. CI compares two independent
generations byte for byte (not just file size or timestamps). Stable changes to a corrupted installation
are not independently authenticated by an expected output hash; the trusted source is the locked Git
dependency installed by uv.
The lab's `publication.json` separately identifies the imported report source.

🧰 The same generator also builds this site's own panels of the one screen: each 🧰 Tools card that names its maker (`make` in
`scripts/front_page.py`, `card_parts()` in `scripts/project_pages.py`): 🪐 the world, 📝 Better than Word, 🧾 PySaiyanWeBoo's JUnit
reader, 📍 the map, 🎞 the GIF workshop and 💬 the chat. Each is keyed `folder/#name`: the folder its document is built for (the
screen's, `tools/`) and its `#name` on `tools/index.html`. None is
published as a page of its own. 🔓 They and the files a maker brings beside its panel (the world's CSS and JS, Better than Word's
room, the chat's sources) are built from this repository's source at build time and are not in the shared-asset receipt: git already holds their source.

The two published pages share one chrome (`add_site_chrome()`): the header (the board with the clock and the page's description,
🏠 ⭐ ⚙️: PySaiyanWeBoo's chrome from the spec `tools_chrome()` makes), the side (🗒️ ⋯) and the foot (🚪 PySaiyanWeBoo's Door-to-Door,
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
A document table's number columns become bars (`table_bars()`), and the chat's Python and dependencies are embedded in its HTML for
Pyodide. The generation and recording steps write those pages, the chat index, and other built assets directly to the
output directory. Build scripts, development docs, tests, and caches stay in the checkout.

## Move the generator pin

1. Run `uv lock --upgrade-package pysaiyanweboo` and review the resolved full SHA in `uv.lock`.
2. Run `uv sync --locked --only-group pages` and generate the site with the commands above.
3. Review the output receipt and run the existing Python and browser checks.

`--refresh-content` is independent of asset generation: it rewrites `profile.json`, `projects.json`
and the README's tools table when their manuscript changes. It can be combined with `--output DIR`.
Invalid output paths are rejected before refreshing. Provenance or manuscript errors do not write the
checked-in content; filesystem write errors may still leave partial writes.

Rollback of the generator requires reverting the pin in `uv.lock`. Other repositories and the parent
child-head baseline require their own reviewed updates.
