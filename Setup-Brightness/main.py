#!/usr/bin/env python3
"""
Brightness & Color Controller — Entrypoint
Part of the Debian Dev Suite

Ultra-lightweight, 100% open-source, zero-telemetry standalone display brightness,
hardware backlight, and night-light controller using PySide6 (Qt6), xrandr, and
sysfs/brightnessctl.

Run:
    ./main.py --gui         Launch PySide6 desktop GUI and tray icon
    ./main.py --list        Inspect X11 outputs and hardware backlight devices
    ./main.py --set 75      Set software brightness (10-150%)
    ./main.py --warmth 50   Set blue-light warmth filter (0-100%)
    ./main.py --preset night
"""

import os
import sys
from pathlib import Path

# Resolve symlinks (e.g. ~/.local/bin/brightness-controller -> ./main.py) so src/ always imports
APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from src import (  # noqa: E402
    CONFIG_DIR,
    CONFIG_FILE,
    MAX_GAMMA,
    MAX_HW_BACKLIGHT,
    MAX_SOFTWARE_BRIGHTNESS,
    MIN_GAMMA,
    MIN_HW_BACKLIGHT,
    MIN_SOFTWARE_BRIGHTNESS,
    NAME_REGEX,
    PRESETS,
    DisplayManager,
    HardwareBacklightManager,
    ProfileManager,
    WarmthEngine,
    ensure_xdg_runtime_dir,
)
from src.cli import build_parser, run_cli  # noqa: E402
from src.gui import launch_gui  # noqa: E402

ensure_xdg_runtime_dir()

__all__ = [
    "CONFIG_DIR",
    "CONFIG_FILE",
    "MAX_GAMMA",
    "MAX_HW_BACKLIGHT",
    "MAX_SOFTWARE_BRIGHTNESS",
    "MIN_GAMMA",
    "MIN_HW_BACKLIGHT",
    "MIN_SOFTWARE_BRIGHTNESS",
    "NAME_REGEX",
    "PRESETS",
    "DisplayManager",
    "HardwareBacklightManager",
    "ProfileManager",
    "WarmthEngine",
    "launch_gui",
    "run_cli",
    "main",
]


def main() -> None:
    """Parse CLI arguments and dispatch to PySide6 GUI or headless CLI."""
    parser = build_parser()
    args = parser.parse_args()

    if len(sys.argv) == 1:
        if os.environ.get("DISPLAY"):
            launch_gui()
        else:
            parser.print_help()
            sys.exit(0)

    if args.gui:
        launch_gui()
    else:
        run_cli(args)


if __name__ == "__main__":
    main()
