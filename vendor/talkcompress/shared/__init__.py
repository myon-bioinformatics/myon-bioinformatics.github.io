"""Shared helpers for TalkCompress subprojects (stdlib-only)."""

import importlib.util
import runpy
import sys
from functools import lru_cache
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]


def load_vendored(name, relpath):
    """relpath under the repository as name, through the locked cli_args (which loads and checks itself)."""
    source = _ROOT / "vendor/cli_args.py"
    load = getattr(sys.modules.get("talkcompress_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load("talkcompress_cli_args", source).load_vendored(name, _ROOT / relpath)


@lru_cache(maxsize=None)
def json_structure():
    """📜 Ironmate's JSON/TOON reader and writer (parse_toon / dump_toon), pinned in vendor.lock.json (codec beside it in
    vendor/ironmate/toon_format): the one loader every TOON original goes through. Stdlib only, without cli_args,
    so the portfolio's staged ShorthandSessionEdge set reads it too."""
    spec = importlib.util.spec_from_file_location("talkcompress_json_structure", _ROOT / "vendor/ironmate/ironlib/json_structure.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
