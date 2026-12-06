"""
Hardware backlight discovery and rootless sysfs/brightnessctl control.
"""

import glob
import os
import shutil
import subprocess
from typing import Dict, List, Optional

from .config import MAX_HW_BACKLIGHT, MIN_HW_BACKLIGHT, NAME_REGEX


class HardwareBacklightManager:
    """Manages laptop hardware backlight via brightnessctl or /sys/class/backlight."""

    @staticmethod
    def get_backlight_devices() -> List[Dict]:
        """Discover all valid kernel backlight controllers in /sys/class/backlight."""
        devices: List[Dict] = []
        for path in glob.glob("/sys/class/backlight/*"):
            dev_name = os.path.basename(path)
            if not NAME_REGEX.match(dev_name):
                continue
            max_p = os.path.join(path, "max_brightness")
            cur_p = os.path.join(path, "brightness")
            if os.path.exists(max_p) and os.path.exists(cur_p):
                try:
                    with open(max_p, "r", encoding="utf-8") as handle:
                        max_val = int(handle.read().strip())
                    with open(cur_p, "r", encoding="utf-8") as handle:
                        cur_val = int(handle.read().strip())
                    pct = round((cur_val / max_val) * 100) if max_val > 0 else 100
                    devices.append({
                        "device": dev_name,
                        "path": path,
                        "current": cur_val,
                        "max": max_val,
                        "percent": max(1, min(100, pct)),
                        "writable": os.access(cur_p, os.W_OK),
                    })
                except Exception:
                    pass
        return devices

    @staticmethod
    def is_writable() -> bool:
        """Return True if at least one backlight device can be modified rootlessly."""
        devs = HardwareBacklightManager.get_backlight_devices()
        if not devs:
            return False
        if any(d.get("writable") for d in devs):
            return True
        bctl_path = shutil.which("brightnessctl")
        if bctl_path and os.path.exists(bctl_path) and (os.stat(bctl_path).st_mode & 0o4000):
            return True
        return False

    @staticmethod
    def set_backlight_percent(
        percent: int,
        device: Optional[str] = None,
        allow_pkexec: bool = False,
    ) -> bool:
        """Set hardware backlight level (clamped to 1-100%) using brightnessctl or sysfs."""
        pct = max(MIN_HW_BACKLIGHT, min(MAX_HW_BACKLIGHT, percent))

        if shutil.which("brightnessctl"):
            cmd = ["brightnessctl", "set", f"{pct}%"]
            if device and NAME_REGEX.match(device):
                cmd.extend(["-d", device])
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if res.returncode == 0:
                return True

        devs = HardwareBacklightManager.get_backlight_devices()
        target_devs = [d for d in devs if (device is None or d["device"] == device)]
        for dev in target_devs:
            if dev.get("writable"):
                try:
                    target_val = int(round((pct / 100.0) * dev["max"]))
                    target_val = max(1, min(dev["max"], target_val))
                    with open(os.path.join(dev["path"], "brightness"), "w", encoding="utf-8") as handle:
                        handle.write(f"{target_val}\n")
                    return True
                except Exception:
                    pass

        if allow_pkexec and shutil.which("pkexec") and shutil.which("brightnessctl"):
            cmd = ["pkexec", "brightnessctl", "set", f"{pct}%"]
            if device and NAME_REGEX.match(device):
                cmd.extend(["-d", device])
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if res.returncode == 0:
                return True

        return False
