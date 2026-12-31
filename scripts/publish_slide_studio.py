"""Assemble the Portfolio slide editor from PSWB and current Ironmate Office data."""
import json
import re


# 🖼 Beside the controls (a wide screen), the slide keeps a 16px gutter from the 🧰 frame's left edge, and the controls keep their room (#809).
FRAME_CSS = '\n@media not all and (max-width:960px){:where([data-page~="slides"]:not([data-ui-design="cards"])) .slides>.ui-stage{margin-inline-start:16px;max-width:calc(100vw - 392px)}}\n'


def preset_catalog():
    from pswlib import pixel_grid
    # 📐 PSWB's sizes; a shape is drawn only where PIXEL_GRID_MASK_BOUNDS allows (the page says so for the rest)
    sizes = pixel_grid.PIXEL_GRID_SIZES
    ids, grids = {}, {}
    for mask in pixel_grid.PIXEL_GRID_MASKS:
        low, high = pixel_grid.PIXEL_GRID_MASK_BOUNDS[mask]
        for effect in pixel_grid.PIXEL_GRID_EFFECTS:
            for size in (size for size in sizes if low <= size <= high):
                pixels = pixel_grid.pixel_grid_render(mask, "C01", effect, size)["pixels"]
                rows = ["".join(map(str, row)) for row in pixels]
                grids[f"{mask}/{effect}/{size}"] = [ids.setdefault(row, len(ids)) for row in rows]
    return list(ids), dict(masks=pixel_grid.PIXEL_GRID_MASKS, sizes=sizes, effects=pixel_grid.PIXEL_GRID_EFFECTS,
                           palettes=pixel_grid.PIXEL_GRID_PALETTES, labels=pixel_grid.PIXEL_GRID_PALETTE_LABELS,
                           grids=grids)


def slide_app(manuscript=None):
    """Read the existing PSWB layout and its designs (PSWB's own scope, ``workbench``) from the same TOON fence."""
    import pysaiyanweboo as ui
    from scripts.cli_support import rich_markdown as rich   # 📝 the site's rich Markdown, one per process (#622)

    text = rich.read("docs/site.md#slide-studio") if manuscript is None else manuscript
    layout = rich.app_layout(text, "slide-studio", "page", "deck", "toolbar")
    design = rich.app_designs(ui, text, "slide-studio", "workbench") if "design" in rich.app_data(text, "slide-studio") else None
    return layout, design


def slide_layout(manuscript=None):
    return slide_app(manuscript)[0]


def publish(office, output, *, manuscript=None):
    from pswlib import workbench

    shell = json.loads((office / "ironlib/slide_shell.json").read_text(encoding="utf-8"))
    model = (office / "ironlib/studio_model.cjs").read_bytes()
    layout, design = slide_app(manuscript)
    page = workbench.workbench_pages(shell, preset_catalog(), layout=layout, design_presets=design,
                                   handwriting_module="../handwriting-text.mjs")["index.html"].decode()
    # The embedded editor has no standalone app, icon or manifest; Portfolio owns those.
    page = re.sub(r'^ +<link [^\n]*href="brand/[^"]+"[^\n]*\n', '', page, flags=re.M)
    page = page.replace('<meta name="apple-mobile-web-app-title" content="Ironmate" />', '')
    page = page.replace('<title>Ironmate</title>', '<title>画像・スライド工房</title>')
    # 🎨 the 🧰 screen's own palette (modern), not the standalone editor's light green, until ⚙️ picks another (#808 #809)
    page = page.replace('data-ui-theme="green"', 'data-ui-theme="modern"', 1)
    # 🔰 the app fence's library rows on 👾's shapes: the first is the one 👾 opens drawn, each with its note
    from scripts.cli_support import rich_markdown as rich
    text = rich.read("docs/site.md#slide-studio") if manuscript is None else manuscript
    page = rich.library_marked(page, rich.app_data(text, "slide-studio").get("library"), id="pixel-library")
    assets = workbench.workbench_static_assets(design_presets=design)
    output.mkdir(parents=True, exist_ok=True)
    for name, data in {"index.html": page.encode(), "model.js": model,
                       "studio.js": assets["studio.js"], "style.css": assets["style.css"] + FRAME_CSS.encode()}.items():
        (output / name).write_bytes(data)
