"""DRAgoWing sub-feature modules."""

import runpy
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]


def load_vendored(name, relpath):
    """relpath under the repository as name, through the locked cli_args (which loads and checks itself)."""
    source = _ROOT / "vendor/cli_args/cli_args.py"
    if not source.is_file():  # the wheel ships it beside dragolib
        source = Path(__file__).resolve().parent / "_cli_backend/cli_args.py"
    load = getattr(sys.modules.get("dragowing_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load("dragowing_cli_args", source).load_vendored(name, _ROOT / relpath)
