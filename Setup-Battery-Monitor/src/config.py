"""
Configuration schema, validation, and atomic JSON persistence for Setup-Battery-Monitor.
Zero telemetry; stores settings locally under ~/.config/battery-monitor/config.json (0600).
"""

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict

CONFIG_DIR = Path.home() / ".config" / "battery-monitor"
CONFIG_FILE = CONFIG_DIR / "config.json"
SOUNDS_DIR = CONFIG_DIR / "sounds"


def ensure_xdg_runtime_dir() -> None:
    """Guarantee XDG_RUNTIME_DIR (0700) and fallback X11 display vars for early-boot user daemons."""
    if "XDG_RUNTIME_DIR" not in os.environ or not os.path.exists(os.environ["XDG_RUNTIME_DIR"]):
        temp_runtime = f"/tmp/runtime-{os.getuid()}"
        try:
            os.makedirs(temp_runtime, mode=0o700, exist_ok=True)
            os.environ["XDG_RUNTIME_DIR"] = temp_runtime
        except Exception:
            pass
    if "DISPLAY" not in os.environ and "WAYLAND_DISPLAY" not in os.environ:
        if os.path.exists("/tmp/.X11-unix/X0"):
            os.environ["DISPLAY"] = ":0"
    if "XAUTHORITY" not in os.environ:
        xauth = Path.home() / ".Xauthority"
        if xauth.is_file():
            os.environ["XAUTHORITY"] = str(xauth)


@dataclass
class BatteryConfig:
    """User-customizable battery alert thresholds, timings, and audio preferences."""

    low_threshold: int = 20
    critical_threshold: int = 10
    poll_interval_sec: int = 30
    low_repeat_sec: int = 300
    critical_repeat_sec: int = 60
    critical_ring_count: int = 2
    volume_percent: int = 85
    enable_notifications: bool = True
    enable_sound: bool = True
    enable_power_connected_sound: bool = True
    low_sound_path: str = ""
    critical_sound_path: str = ""
    power_sound_path: str = ""

    def clamped(self) -> "BatteryConfig":
        """Normalize thresholds and intervals into safe, coherent ranges."""
        crit = max(2, min(40, self.critical_threshold))
        low = max(crit + 2, min(60, self.low_threshold))
        poll = max(5, min(300, self.poll_interval_sec))
        low_rep = max(0, min(3600, self.low_repeat_sec))
        crit_rep = max(15, min(600, self.critical_repeat_sec))
        rings = max(1, min(5, self.critical_ring_count))
        vol = max(10, min(100, self.volume_percent))
        return BatteryConfig(
            low_threshold=low,
            critical_threshold=crit,
            poll_interval_sec=poll,
            low_repeat_sec=low_rep,
            critical_repeat_sec=crit_rep,
            critical_ring_count=rings,
            volume_percent=vol,
            enable_notifications=bool(self.enable_notifications),
            enable_sound=bool(self.enable_sound),
            enable_power_connected_sound=bool(self.enable_power_connected_sound),
            low_sound_path=(self.low_sound_path or "").strip(),
            critical_sound_path=(self.critical_sound_path or "").strip(),
            power_sound_path=(self.power_sound_path or "").strip(),
        )


class ConfigManager:
    """Atomic JSON loader and saver for BatteryConfig."""

    @staticmethod
    def load(config_path: Path = CONFIG_FILE) -> BatteryConfig:
        """Load configuration from JSON, falling back safely to defaults on missing/corrupt files."""
        if not config_path.is_file():
            return BatteryConfig()
        try:
            raw: Dict[str, Any] = json.loads(config_path.read_text(encoding="utf-8"))
            defaults = asdict(BatteryConfig())
            merged = {k: raw.get(k, defaults[k]) for k in defaults}
            return BatteryConfig(**merged).clamped()
        except Exception:
            return BatteryConfig()

    @staticmethod
    def save(cfg: BatteryConfig, config_path: Path = CONFIG_FILE) -> bool:
        """Persist BatteryConfig atomically with 0600 permissions."""
        clean = cfg.clamped()
        try:
            config_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = config_path.with_suffix(".json.tmp")
            fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(asdict(clean), handle, indent=2)
            os.chmod(str(tmp_path), 0o600)
            os.replace(str(tmp_path), str(config_path))
            return True
        except Exception:
            return False
