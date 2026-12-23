"""
Display detection and X11 RandR brightness/gamma management.
"""

import os
import re
import subprocess
from typing import Dict, List, Sequence

from .config import (
    MAX_GAMMA,
    MAX_SOFTWARE_BRIGHTNESS,
    MIN_GAMMA,
    MIN_SOFTWARE_BRIGHTNESS,
    NAME_REGEX,
)


class DisplayManager:
    """Manages display discovery and xrandr brightness / gamma updates."""

    @staticmethod
    def get_connected_displays() -> List[Dict]:
        """Query xrandr for connected outputs and their current brightness/gamma."""
        displays: List[Dict] = []
        try:
            res = subprocess.run(
                ["xrandr", "--verbose"],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                return displays

            current_disp = None
            for line in res.stdout.splitlines():
                conn_match = re.match(r"^([A-Za-z0-9_\-]+)\s+(dis)?connected(?:\s+(primary))?", line)
                if conn_match:
                    if conn_match.group(2):
                        current_disp = None
                        continue
                    name = conn_match.group(1)
                    if NAME_REGEX.match(name):
                        current_disp = {
                            "name": name,
                            "primary": bool(conn_match.group(3)),
                            "brightness": 1.0,
                            "gamma": [1.0, 1.0, 1.0],
                            "warmth": 0,
                        }
                        displays.append(current_disp)
                    else:
                        current_disp = None
                elif current_disp and re.match(r"^\s+Brightness:\s*", line):
                    try:
                        b_val = float(line.split(":", 1)[1].strip())
                        current_disp["brightness"] = max(
                            MIN_SOFTWARE_BRIGHTNESS,
                            min(MAX_SOFTWARE_BRIGHTNESS, b_val),
                        )
                    except ValueError:
                        pass
                elif current_disp and re.match(r"^\s+Gamma:\s*", line):
                    try:
                        g_parts = line.split(":", 1)[1].strip().split(":")
                        if len(g_parts) == 3:
                            current_disp["gamma"] = [
                                max(MIN_GAMMA, min(MAX_GAMMA, float(g_parts[0]))),
                                max(MIN_GAMMA, min(MAX_GAMMA, float(g_parts[1]))),
                                max(MIN_GAMMA, min(MAX_GAMMA, float(g_parts[2]))),
                            ]
                    except (ValueError, IndexError):
                        pass
        except Exception:
            pass

        if not displays:
            try:
                res = subprocess.run(
                    ["xrandr", "--current"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                for line in res.stdout.splitlines():
                    match = re.match(r"^([A-Za-z0-9_\-]+)\s+connected(?:\s+(primary))?", line)
                    if match and NAME_REGEX.match(match.group(1)):
                        displays.append({
                            "name": match.group(1),
                            "primary": bool(match.group(2)),
                            "brightness": 1.0,
                            "gamma": [1.0, 1.0, 1.0],
                            "warmth": 0,
                        })
            except Exception:
                pass

        return displays

    @staticmethod
    def apply_display_settings(
        display: str,
        brightness: float,
        gamma: Sequence[float],
    ) -> bool:
        """
        Safely apply clamped brightness and RGB gamma to an X11 output and mirror
        to MX-Tweak configuration when present.
        """
        if not NAME_REGEX.match(display):
            return False

        b_safe = max(MIN_SOFTWARE_BRIGHTNESS, min(MAX_SOFTWARE_BRIGHTNESS, float(brightness)))
        g_r = max(MIN_GAMMA, min(MAX_GAMMA, float(gamma[0])))
        g_g = max(MIN_GAMMA, min(MAX_GAMMA, float(gamma[1])))
        g_b = max(MIN_GAMMA, min(MAX_GAMMA, float(gamma[2])))

        gamma_str = f"{g_r:.3f}:{g_g:.3f}:{g_b:.3f}"
        bright_str = f"{b_safe:.2f}"

        # Omit --gamma at neutral 1.0:1.0:1.0 to avoid NVIDIA Prime / X11 glitches
        if abs(g_r - 1.0) < 0.005 and abs(g_g - 1.0) < 0.005 and abs(g_b - 1.0) < 0.005:
            cmd = ["xrandr", "--output", display, "--brightness", bright_str]
        else:
            cmd = ["xrandr", "--output", display, "--brightness", bright_str, "--gamma", gamma_str]

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            success = res.returncode == 0
            if success:
                mx_tweak_dir = os.path.expanduser("~/.config/MX-Linux/MX-Tweak/brightness")
                if os.path.exists(os.path.dirname(mx_tweak_dir)):
                    try:
                        os.makedirs(mx_tweak_dir, exist_ok=True)
                        mx_file = os.path.join(mx_tweak_dir, display)
                        with open(mx_file, "w", encoding="utf-8") as handle:
                            handle.write(
                                f"xrandr --output {display} --brightness {bright_str} --gamma {gamma_str}\n"
                            )
                    except Exception:
                        pass
            return success
        except Exception:
            return False
