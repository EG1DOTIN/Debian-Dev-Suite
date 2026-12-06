"""
Configuration, safety constants, preset definitions, and profile persistence
for Setup-Brightness.
"""

import json
import os
import re
from typing import Any, Dict, Optional

CONFIG_DIR = os.path.expanduser("~/.config/brightness-controller")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

# Safety constraints (prevent screen blackouts or invalid X11 gamma)
MIN_SOFTWARE_BRIGHTNESS = 0.10  # 10% minimum to prevent pitch-black lockouts
MAX_SOFTWARE_BRIGHTNESS = 1.50  # 150% maximum
MIN_HW_BACKLIGHT = 1            # 1% minimum
MAX_HW_BACKLIGHT = 100
MIN_GAMMA = 0.10
MAX_GAMMA = 2.00

# Strictly allow safe monitor and sysfs device names only
NAME_REGEX = re.compile(r"^[A-Za-z0-9_\-]+$")

PRESETS: Dict[str, Dict[str, Any]] = {
    "day": {
        "name": "Daylight ☀️",
        "software_pct": 100,
        "hw_pct": 100,
        "warmth": 0,
        "desc": "100% Brightness • Pure Daylight (6500K)",
    },
    "office": {
        "name": "Office 💻",
        "software_pct": 80,
        "hw_pct": 80,
        "warmth": 15,
        "desc": "80% Brightness • Balanced Work Focus",
    },
    "evening": {
        "name": "Evening 🌆",
        "software_pct": 55,
        "hw_pct": 55,
        "warmth": 45,
        "desc": "55% Brightness • Relaxing Gentle Warmth",
    },
    "night": {
        "name": "Night 🌙",
        "software_pct": 35,
        "hw_pct": 35,
        "warmth": 75,
        "desc": "35% Brightness • High Blue Light Filter",
    },
    "ultradim": {
        "name": "Ultra-Dim 🕶️",
        "software_pct": 15,
        "hw_pct": 10,
        "warmth": 85,
        "desc": "15% Software Dimming • Pitch-Dark Room Reading",
    },
}


def ensure_xdg_runtime_dir() -> None:
    """
    Guarantee a user-owned XDG_RUNTIME_DIR with 0700 permissions so PySide6
    starts reliably on minimal SysVinit/antiX/MX Linux sessions.
    """
    if "XDG_RUNTIME_DIR" not in os.environ or not os.path.exists(os.environ["XDG_RUNTIME_DIR"]):
        temp_runtime = f"/tmp/runtime-{os.getuid()}"
        try:
            os.makedirs(temp_runtime, mode=0o700, exist_ok=True)
            os.environ["XDG_RUNTIME_DIR"] = temp_runtime
        except Exception:
            pass


class ProfileManager:
    """Atomic JSON persistence for saved display and backlight profiles."""

    @staticmethod
    def save_profile(data: Dict[str, Any]) -> bool:
        """
        Save configuration atomically to ~/.config/brightness-controller/config.json
        with strict 0600 permissions.
        """
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            temp_path = CONFIG_FILE + ".tmp"
            fd = os.open(temp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
            os.chmod(temp_path, 0o600)
            os.replace(temp_path, CONFIG_FILE)
            return True
        except Exception:
            return False

    @staticmethod
    def load_profile() -> Optional[Dict[str, Any]]:
        """Load the saved JSON profile if present and readable."""
        if not os.path.exists(CONFIG_FILE):
            return None
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except Exception:
            return None
