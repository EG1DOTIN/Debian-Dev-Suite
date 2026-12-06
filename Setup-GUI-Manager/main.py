#!/usr/bin/env python3
"""
Debian Dev Suite Manager — Main Entrypoint
Part of the Debian Dev Suite

Master Graphical Control Center built with PySide6 (Qt6 Official LGPLv3).
Provides live asynchronous status inspection for all 21 suite modules, one-click
installs/uninstalls, embedded ANSI terminal output, and per-app startup Settings.

Run:
    ./setup-manager.sh          Launch via automated .venv wrapper (recommended)
    ./main.py --version         Show suite manager version
    ./main.py --help            Show CLI help options
"""

import argparse
import os
import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

try:
    from PySide6.QtWidgets import QApplication
except ImportError as exc:
    repo_venv = APP_ROOT.parent / ".venv" / "bin" / "python3"
    if repo_venv.is_file() and os.access(repo_venv, os.X_OK) and sys.executable != str(repo_venv):
        os.execv(str(repo_venv), [str(repo_venv)] + sys.argv)
    print(f"ERROR: PySide6 is required to run Debian Dev Suite Manager ({exc}).", file=sys.stderr)
    print("Please install PySide6 via apt:", file=sys.stderr)
    print(
        "    sudo apt update && sudo apt install -y python3-pyside6.qtwidgets python3-pyside6.qtgui python3-pyside6.qtcore",
        file=sys.stderr,
    )
    sys.exit(1)

from src.constants import SUITE_VERSION, ensure_xdg_runtime_dir  # noqa: E402

ensure_xdg_runtime_dir()

from src import (  # noqa: E402
    MODULES_CONFIG,
    AutostartManager,
    CleanNoFocusProxyStyle,
    MainWindow,
    ModuleDetector,
    SettingsDialog,
    SystemInspector,
)

__all__ = [
    "MODULES_CONFIG",
    "AutostartManager",
    "MainWindow",
    "ModuleDetector",
    "SettingsDialog",
    "SystemInspector",
    "main",
]


def main() -> None:
    """Parse CLI arguments and launch the PySide6 Debian Dev Suite Manager GUI."""
    parser = argparse.ArgumentParser(
        prog="setup-manager",
        description="Debian Dev Suite Manager — Master Control Center (PySide6)",
    )
    parser.add_argument(
        "--version",
        "-v",
        action="version",
        version=f"Debian Dev Suite Manager {SUITE_VERSION}",
    )
    _, remaining_args = parser.parse_known_args()

    app = QApplication([sys.argv[0]] + remaining_args)
    app.setApplicationName("Debian Dev Suite Manager")
    app.setApplicationVersion(SUITE_VERSION.lstrip("v"))
    app.setStyle(CleanNoFocusProxyStyle("Fusion"))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
