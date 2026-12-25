"""Assemble the Portfolio slide editor from PSWB and current Ironmate Office data."""
import json
import re
import runpy
from pathlib import Path


def preset_catalog(ui):
    # 📐 PSWB's sizes; a shape is drawn only where PIXEL_GRID_MASK_BOUNDS allows (the page says so for the rest)
    sizes = ui.PIXEL_GRID_SIZES
    ids, grids = {}, {}
    for mask in ui.PIXEL_GRID_MASKS:
        low, high = ui.PIXEL_GRID_MASK_BOUNDS[mask]
        for effect in ui.PIXEL_GRID_EFFECTS:
            for size in (size for size in sizes if low <= size <= high):
                pixels = ui.pixel_grid_render(mask, "C01", effect, size)["pixels"]
                rows = ["".join(map(str, row)) for row in pixels]
                grids[f"{mask}/{effect}/{size}"] = [ids.setdefault(row, len(ids)) for row in rows]
    return list(ids), dict(masks=ui.PIXEL_GRID_MASKS, sizes=sizes, effects=ui.PIXEL_GRID_EFFECTS,
                           palettes=ui.PIXEL_GRID_PALETTES, labels=ui.PIXEL_GRID_PALETTE_LABELS,
                           grids=grids)


def slide_layout(manuscript=None):
    """The manuscript orders the existing PSWB regions; no second workbench UI."""
    rich = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/rich_markdown.py"))
    text = rich["read"]("docs/site.md#slide-studio") if manuscript is None else manuscript
    return rich["app_layout"](text, "slide-studio", "page", "deck", "toolbar")


def publish(office, output):
    import pysaiyanweboo as ui

    shell = json.loads((office / "ironlib/slide_shell.json").read_text(encoding="utf-8"))
    model = (office / "ironlib/studio_model.cjs").read_bytes()
    page = ui.workbench_pages(shell, preset_catalog(ui), layout=slide_layout())["index.html"].decode()
    # The embedded editor has no standalone app, icon or manifest; Portfolio owns those.
    page = re.sub(r'^ +<link [^\n]*href="brand/[^"]+"[^\n]*\n', '', page, flags=re.M)
    page = page.replace('<meta name="apple-mobile-web-app-title" content="Ironmate" />', '')
    page = page.replace('<title>Ironmate</title>', '<title>画像・スライド工房</title>')
    assets = ui.workbench_static_assets()
    output.mkdir(parents=True, exist_ok=True)
    for name, data in {"index.html": page.encode(), "model.js": model,
                       "studio.js": assets["studio.js"], "style.css": assets["style.css"]}.items():
        (output / name).write_bytes(data)
