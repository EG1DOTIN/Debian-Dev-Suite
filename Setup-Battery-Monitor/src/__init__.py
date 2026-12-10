"""
Setup-Battery-Monitor — Modular Low & Critical Battery Sound Alert Package.

Modules:
    config: JSON persistence (~/.config/battery-monitor/config.json), defaults, and path helpers.
    battery_reader: Rootless /sys/class/power_supply/BAT* reader + optional TLP battery summary.
    sound_alert: Offline WAV synthesizer, multi-backend player (paplay/pw-play/aplay), and notify-send.
    monitor: Background monitoring loop with hysteresis and anti-spam cooldowns.
    cli: Argparse command-line interface (--daemon, --check-once, --status, --configure, --test-sound).
    gui: Optional PySide6 (Qt6) settings and threshold tester window (--gui).
"""

from .battery_reader import BatteryReader, BatteryStatus
from .config import BatteryConfig, ConfigManager, ensure_xdg_runtime_dir
from .monitor import BatteryMonitorDaemon
from .sound_alert import SoundAlertEngine

__all__ = [
    "BatteryConfig",
    "BatteryMonitorDaemon",
    "BatteryReader",
    "BatteryStatus",
    "ConfigManager",
    "SoundAlertEngine",
    "ensure_xdg_runtime_dir",
]
