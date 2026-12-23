"""
Configuration, safety constants, preset definitions, and profile persistence
for Setup-Brightness.
"""

import json
import os
import re
import stat
import tempfile
from copy import deepcopy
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

PROFILE_SLOTS = ("1", "2")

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
    Guarantee a verified user-owned XDG_RUNTIME_DIR with 0700 permissions so PySide6
    starts reliably on minimal SysVinit/antiX/MX Linux sessions without /tmp hijacking.
    """
    uid = os.getuid()
    existing = os.environ.get("XDG_RUNTIME_DIR", "")
    if existing:
        try:
            st = os.lstat(existing)
            if stat.S_ISDIR(st.st_mode) and st.st_uid == uid and (stat.S_IMODE(st.st_mode) & 0o077) == 0:
                return
        except OSError:
            pass

    temp_runtime = f"/tmp/runtime-{uid}"
    try:
        try:
            st = os.lstat(temp_runtime)
            if stat.S_ISDIR(st.st_mode) and st.st_uid == uid:
                os.chmod(temp_runtime, 0o700)
                os.environ["XDG_RUNTIME_DIR"] = temp_runtime
                return
        except FileNotFoundError:
            os.mkdir(temp_runtime, 0o700)
            os.chmod(temp_runtime, 0o700)
            os.environ["XDG_RUNTIME_DIR"] = temp_runtime
            return
        # Existing path is unsafe (symlink or wrong owner): use a unique private dir
        fallback = tempfile.mkdtemp(prefix=f"runtime-{uid}-")
        os.chmod(fallback, 0o700)
        os.environ["XDG_RUNTIME_DIR"] = fallback
    except OSError:
        pass


def _clamp_preset_entry(entry: Dict[str, Any], base: Dict[str, Any]) -> Dict[str, Any]:
    """Clamp and normalize a preset override dict against a built-in base preset."""
    merged = deepcopy(base)
    try:
        sw = int(entry.get("software_pct", base["software_pct"]))
        merged["software_pct"] = max(int(MIN_SOFTWARE_BRIGHTNESS * 100), min(int(MAX_SOFTWARE_BRIGHTNESS * 100), sw))
    except (TypeError, ValueError):
        pass
    try:
        hw = int(entry.get("hw_pct", base["hw_pct"]))
        merged["hw_pct"] = max(MIN_HW_BACKLIGHT, min(MAX_HW_BACKLIGHT, hw))
    except (TypeError, ValueError):
        pass
    try:
        warmth = int(entry.get("warmth", base["warmth"]))
        merged["warmth"] = max(0, min(100, warmth))
    except (TypeError, ValueError):
        pass
    merged["desc"] = (
        f"{merged['software_pct']}% Soft / {merged['hw_pct']}% HW • Warmth {merged['warmth']}%"
    )
    return merged


class ProfileManager:
    """Atomic JSON persistence for saved display profiles and custom preset defaults."""

    @staticmethod
    def save_profile(data: Dict[str, Any]) -> bool:
        """
        Save configuration atomically to ~/.config/brightness-controller/config.json
        with strict 0600 permissions using mkstemp (prevents symlink/race issues).
        """
        temp_path = ""
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            fd, temp_path = tempfile.mkstemp(dir=CONFIG_DIR, prefix=".config.", suffix=".tmp")
            try:
                os.fchmod(fd, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(data, handle, indent=2)
            except Exception:
                try:
                    os.close(fd)
                except OSError:
                    pass
                raise
            os.replace(temp_path, CONFIG_FILE)
            return True
        except Exception:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass
            return False

    @staticmethod
    def load_profile() -> Optional[Dict[str, Any]]:
        """Load the saved JSON profile if present, readable, and a valid dict."""
        if not os.path.exists(CONFIG_FILE):
            return None
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    @staticmethod
    def get_effective_presets() -> Dict[str, Dict[str, Any]]:
        """Return built-in PRESETS overlaid with any user-saved preset defaults."""
        effective = deepcopy(PRESETS)
        cfg = ProfileManager.load_profile() or {}
        overrides = cfg.get("preset_overrides")
        if isinstance(overrides, dict):
            for key, base in PRESETS.items():
                ov = overrides.get(key)
                if isinstance(ov, dict):
                    effective[key] = _clamp_preset_entry(ov, base)
        return effective

    @staticmethod
    def save_preset_override(preset_key: str, software_pct: int, hw_pct: int, warmth: int) -> bool:
        """Persist custom default values for a named preset (day, office, evening, night, ultradim)."""
        key = preset_key.lower()
        if key not in PRESETS:
            return False
        cfg = ProfileManager.load_profile() or {}
        overrides = cfg.get("preset_overrides")
        if not isinstance(overrides, dict):
            overrides = {}
        overrides[key] = {
            "software_pct": max(int(MIN_SOFTWARE_BRIGHTNESS * 100), min(int(MAX_SOFTWARE_BRIGHTNESS * 100), int(software_pct))),
            "hw_pct": max(MIN_HW_BACKLIGHT, min(MAX_HW_BACKLIGHT, int(hw_pct))),
            "warmth": max(0, min(100, int(warmth))),
        }
        cfg["preset_overrides"] = overrides
        return ProfileManager.save_profile(cfg)

    @staticmethod
    def reset_preset_overrides() -> bool:
        """Clear all user-customized preset defaults, restoring factory PRESETS."""
        cfg = ProfileManager.load_profile() or {}
        cfg.pop("preset_overrides", None)
        return ProfileManager.save_profile(cfg)

    @staticmethod
    def get_saved_slot(slot: str) -> Optional[Dict[str, Any]]:
        """Return saved custom profile dict for slot '1' or '2', or None."""
        slot_id = str(slot)
        if slot_id not in PROFILE_SLOTS:
            return None
        cfg = ProfileManager.load_profile() or {}
        slots = cfg.get("saved_profiles")
        if isinstance(slots, dict):
            entry = slots.get(f"profile{slot_id}")
            if isinstance(entry, dict):
                return entry
        return None

    @staticmethod
    def save_slot(slot: str, profile_data: Dict[str, Any], label: Optional[str] = None) -> bool:
        """Save an independent custom profile into slot '1' or '2' without overwriting default profile."""
        slot_id = str(slot)
        if slot_id not in PROFILE_SLOTS:
            return False
        cfg = ProfileManager.load_profile() or {}
        slots = cfg.get("saved_profiles")
        if not isinstance(slots, dict):
            slots = {}
        entry = deepcopy(profile_data)
        entry["label"] = (label or f"Profile {slot_id}").strip()[:32] or f"Profile {slot_id}"
        slots[f"profile{slot_id}"] = entry
        cfg["saved_profiles"] = slots
        return ProfileManager.save_profile(cfg)

    @staticmethod
    def save_default_profile(profile_data: Dict[str, Any]) -> bool:
        """Update the startup default profile while preserving preset_overrides and saved_profiles."""
        cfg = ProfileManager.load_profile() or {}
        cfg["link_displays"] = bool(profile_data.get("link_displays", True))
        if "hw_backlight" in profile_data:
            cfg["hw_backlight"] = profile_data["hw_backlight"]
        cfg["displays"] = deepcopy(profile_data.get("displays", {}))
        return ProfileManager.save_profile(cfg)
