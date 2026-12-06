"""
Setup-Brightness — Core Python package for the Brightness & Color Controller.

Modules:
    config: Safety constants, night-light presets, and JSON ProfileManager.
    display_manager: Software brightness and RGB gamma management via xrandr.
    hardware: Kernel sysfs and brightnessctl hardware backlight control.
    warmth: Color-temperature (3000K-6500K) to RGB gamma multiplier math.
    cli: Non-GUI command-line interface and login session restoration.
    gui: PySide6 (Qt6) desktop control window and system tray applet.
"""

from .config import (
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
    ProfileManager,
    ensure_xdg_runtime_dir,
)
from .display_manager import DisplayManager
from .hardware import HardwareBacklightManager
from .warmth import WarmthEngine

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
    "ProfileManager",
    "ensure_xdg_runtime_dir",
    "DisplayManager",
    "HardwareBacklightManager",
    "WarmthEngine",
]
