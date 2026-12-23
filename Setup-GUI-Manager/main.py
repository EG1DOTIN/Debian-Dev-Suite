#!/usr/bin/env python3
"""
Debian Dev Suite Manager — Main Entrypoint
Part of the Debian Dev Suite

Master Graphical Control Center built with PySide6 (Qt6 Official LGPLv3).
Provides live asynchronous status inspection for all 24 suite modules, one-click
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


def _acquire_gui_lock(lock_path: Path):
    """Acquire non-blocking flock so only one GUI Manager window runs at a time."""
    import fcntl

    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    except OSError:
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return False
    try:
        os.ftruncate(fd, 0)
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
    except OSError:
        pass
    return fd


def _signal_existing_gui(lock_path: Path) -> bool:
    """Send SIGUSR1 to raise an already-open GUI Manager window."""
    import signal

    try:
        pid = int(lock_path.read_text(encoding="ascii").strip().splitlines()[0])
        if pid <= 0 or pid == os.getpid():
            return False
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().decode("utf-8", errors="ignore")
        if "Setup-GUI-Manager" not in cmdline and "debian-dev-manager" not in cmdline:
            return False
        os.kill(pid, signal.SIGUSR1)
        return True
    except (OSError, ValueError, IndexError):
        return False


def main() -> None:
    """Parse CLI arguments and launch the PySide6 Debian Dev Suite Manager GUI."""
    import fcntl
    import signal
    from PySide6.QtCore import Qt, QTimer
    from src.constants import GUI_PREFS_FILE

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

    lock_path = GUI_PREFS_FILE.parent / "gui.lock"
    lock_fd = _acquire_gui_lock(lock_path)
    if lock_fd is False:
        _signal_existing_gui(lock_path)
        print("[ℹ] Debian Dev Suite Manager is already running — raising existing window.")
        sys.exit(0)

    app = QApplication([sys.argv[0]] + remaining_args)
    app.setApplicationName("Debian Dev Suite Manager")
    app.setApplicationVersion(SUITE_VERSION.lstrip("v"))
    app.setStyle(CleanNoFocusProxyStyle("Fusion"))
    window = MainWindow()

    show_flag = {"pending": False}

    def _on_sigusr1(_signum, _frame) -> None:
        show_flag["pending"] = True

    signal.signal(signal.SIGUSR1, _on_sigusr1)
    ipc_timer = QTimer(window)
    ipc_timer.setInterval(150)

    def _poll_show() -> None:
        if show_flag["pending"]:
            show_flag["pending"] = False
            if window.isMinimized():
                window.showNormal()
            window.setWindowState(
                (window.windowState() & ~Qt.WindowState.WindowMinimized) | Qt.WindowState.WindowActive
            )
            window.show()
            window.raise_()
            window.activateWindow()

    ipc_timer.timeout.connect(_poll_show)
    ipc_timer.start()

    def _cleanup() -> None:
        ipc_timer.stop()
        if isinstance(lock_fd, int):
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)
            except OSError:
                pass

    app.aboutToQuit.connect(_cleanup)
    window.show()
    try:
        sys.exit(app.exec())
    finally:
        _cleanup()


if __name__ == "__main__":
    main()
