#!/usr/bin/env python3
"""
Battery Low & Critical Sound Alert Monitor — Entrypoint
Part of the Debian Dev Suite (Zero Telemetry • 100% Offline)

Monitors /sys/class/power_supply/BAT* with customizable low (e.g. 20–25%) and
critical (e.g. 10%) thresholds, playing multi-backend sound alarms (PulseAudio,
PipeWire, ALSA, ffplay) and desktop notifications via notify-send.

Usage:
    ./main.py --daemon               Run ultra-light background monitor (~10 MB RAM)
    ./main.py --status               Inspect live battery, TLP & threshold JSON
    ./main.py --low 25 --critical 10 Customize percentage thresholds
    ./main.py --test-sound critical  Test urgent acoustic alarm & popup
    ./main.py --gui                  Open PySide6 customization dashboard
"""

import os
import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from src import (  # noqa: E402
    BatteryConfig,
    BatteryMonitorDaemon,
    BatteryReader,
    BatteryStatus,
    ConfigManager,
    SoundAlertEngine,
    ensure_xdg_runtime_dir,
)
from src.cli import build_parser, run_cli  # noqa: E402

ensure_xdg_runtime_dir()

__all__ = [
    "BatteryConfig",
    "BatteryMonitorDaemon",
    "BatteryReader",
    "BatteryStatus",
    "ConfigManager",
    "SoundAlertEngine",
    "main",
]


def _lazy_gui() -> None:
    """Import PySide6 GUI module only when --gui or interactive window launch is requested."""
    from src.gui import launch_gui

    launch_gui()


def main() -> None:
    """Parse CLI options and launch background daemon, headless CLI, or PySide6 GUI."""
    parser = build_parser()
    args = parser.parse_args()

    if len(sys.argv) == 1:
        if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
            _lazy_gui()
            return
        parser.print_help()
        sys.exit(0)

    run_cli(args, gui_launcher=_lazy_gui)


if __name__ == "__main__":
    main()
