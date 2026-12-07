"""EQForge's interactive terminal interface."""
from __future__ import annotations


def run_tui() -> int:
    """Run the Textual application, returning a process exit code."""
    try:
        from eqforge.tui.app import EQForgeApp
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.startswith("textual"):
            print("The EQForge terminal UI needs Textual.")
            print("Install it with: python3 -m pip install 'textual>=8.2,<9'")
            return 1
        raise
    app = EQForgeApp()
    app.run()
    return int(app.return_code or 0)