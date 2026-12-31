"""Bootstrap the SHA-locked cli_args provider for Portfolio CI and tests, load sibling modules by path (#622), 📜 the
checkout's one TOON reader and writer (``toon``) and 📝 its one rich Markdown (``rich_markdown``: tools/rich_markdown.py)."""

import importlib.util, runpy, sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
_source = ROOT / "vendor/dragowing/vendor/cli_args/cli_args.py"


def load_module(name: str, relative_path: str | Path) -> ModuleType:
    """Load a Python module from an absolute path or a path relative to the repository root."""
    path = Path(relative_path)
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_file():
        raise FileNotFoundError(f"Vendor module file not found: {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {name} from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def onto_graph():
    """The locked ONTO Graph and algorithms, shared by page metrics and workshop replay."""
    onto = load_module("onto", "vendor/onto.py")
    sys.modules["onto"] = onto
    return onto.Graph, load_module("graph_algorithms", "vendor/ontolib/graph_algorithms.py")


def makimono_room_source() -> dict[str, str]:
    """🐍 MAKIMONO's Pyodide room module as a room lays it out (``{file: text}``), read once here from the pinned PSWB
    package: every studio room that ships it (🧊 🎵 📐 🧭 🥢 💾 ⚛️) spreads this instead of restating the path."""
    from importlib.resources import files
    return {"makimono_pyodide.py": files("pswlib").joinpath("makimono_pyodide.py").read_text(encoding="utf-8")}


def __getattr__(name: str):
    # cli_args, toon and rich_markdown are bootstrapped on first use, so importing load_module alone (world.py,
    # publish_composition.py, project_pages.py) loads none of them. 📜 toon is Ironmate's json_structure (parse_toon, dump_toon over the pinned
    # toon_format beside it), registered once under one name: every script, test and tools/rich_markdown.py shares it.
    if name == "rich_markdown":   # 📝 one instance per process, the same one ``from tools import rich_markdown`` gives
        module = sys.modules.get("tools.rich_markdown") or load_module("tools.rich_markdown", "tools/rich_markdown.py")
        globals()[name] = sys.modules["tools.rich_markdown"] = module
        return module
    if name not in ("cli_args", "toon"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    load = getattr(sys.modules.get("portfolio_cli_args"), "load_vendored", None) or runpy.run_path(str(_source))["load_vendored"]
    cli_args = load("portfolio_cli_args", _source)  # vendored cli_args loads and source-checks itself (its README bootstrap)
    globals().update(cli_args=cli_args, toon=cli_args.load_vendored("portfolio_toon", ROOT / "vendor/ironlib/json_structure.py"))
    return globals()[name]
