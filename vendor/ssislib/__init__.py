"""Helper modules of the sequence tools; ssis.py is the sole root entry point."""

from threading import RLock

_CLI_BOOTSTRAP_LOCK = RLock()

def load_vendored(name, relpath):
    """relpath under the repository as name, through the locked cli_args (which loads and checks itself)."""
    import runpy, sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    source = root / "vendor/cli_args.py"
    # Before the provider exists, runpy can create independent loader locks.
    # Serialize only bootstrap; the canonical loader owns subsequent imports.
    with _CLI_BOOTSTRAP_LOCK:
        load = getattr(sys.modules.get("ssis_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
        provider = load("ssis_cli_args", source)
    return provider.load_vendored(name, root / relpath)
