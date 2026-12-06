"""Helper modules of the sequence tools; ssis.py is the sole root entry point."""

def load_vendored(name, relpath):
    """relpath under the repository as name, through the locked cli_args (which loads and checks itself)."""
    import runpy, sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    source = root / "vendor/cli_args.py"
    load = getattr(sys.modules.get("ssis_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load("ssis_cli_args", source).load_vendored(name, root / relpath)
