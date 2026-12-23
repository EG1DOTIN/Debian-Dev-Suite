"""
Rootless Linux /sys/class/power_supply battery reader with optional TLP diagnostics.
"""

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

POWER_SUPPLY_DIR = Path("/sys/class/power_supply")


@dataclass
class BatteryStatus:
    """Snapshot of system batteries and AC adapter state."""

    has_battery: bool
    batteries: List[Dict[str, object]]
    capacity: Optional[int]
    state: str  # "Discharging", "Charging", "Full", "Not charging", "Unknown"
    ac_online: bool
    power_watts: Optional[float]
    tlp_active: Optional[bool]
    tlp_summary: str


class BatteryReader:
    """Reads kernel sysfs battery metrics and optional TLP battery stats without root."""

    @staticmethod
    def _read_text(path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8", errors="ignore").strip()
        except Exception:
            return ""

    @classmethod
    def _read_ac_online(cls, supply_dir: Path) -> bool:
        for entry in supply_dir.iterdir():
            supply_type = cls._read_text(entry / "type").lower()
            if supply_type == "mains":
                if cls._read_text(entry / "online") == "1":
                    return True
        return False

    @classmethod
    def read_ac_online_fast(cls, power_supply_dir: Path = POWER_SUPPLY_DIR) -> Optional[bool]:
        """Lightweight sysfs Mains/online probe (no subprocesses) for instant plug-in detection."""
        if not power_supply_dir.is_dir():
            return None
        saw_mains = False
        try:
            for entry in power_supply_dir.iterdir():
                if cls._read_text(entry / "type").lower() == "mains":
                    saw_mains = True
                    if cls._read_text(entry / "online") == "1":
                        return True
        except Exception:
            return None
        return False if saw_mains else None

    @classmethod
    def _read_watts(cls, bat_dir: Path) -> Optional[float]:
        power_now = cls._read_text(bat_dir / "power_now")
        if power_now.isdigit():
            return round(int(power_now) / 1_000_000.0, 2)
        current_now = cls._read_text(bat_dir / "current_now")
        voltage_now = cls._read_text(bat_dir / "voltage_now")
        if current_now.isdigit() and voltage_now.isdigit():
            watts = (int(current_now) * int(voltage_now)) / 1_000_000_000_000.0
            return round(watts, 2)
        return None

    @staticmethod
    def query_tlp_summary() -> tuple[Optional[bool], str]:
        """Inspect whether TLP power management is installed and active."""
        tlp_stat = shutil.which("tlp-stat") or ("/usr/bin/tlp-stat" if Path("/usr/bin/tlp-stat").is_file() else None)
        tlp_bin = shutil.which("tlp") or ("/sbin/tlp" if Path("/sbin/tlp").is_file() else None)
        if not tlp_stat and not tlp_bin:
            return None, "TLP not installed (optional: cd Setup-Deep-Sleep && sudo ./setup-deep-sleep.sh --install)"
        if tlp_stat:
            try:
                res = subprocess.run(
                    [tlp_stat, "-s"],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    check=False,
                )
                for line in res.stdout.splitlines():
                    if "State" in line or "Mode" in line:
                        return True, line.split("=", 1)[-1].strip() if "=" in line else line.strip()
            except (OSError, subprocess.SubprocessError):
                pass
        return True, "TLP installed"

    @classmethod
    def read(cls, power_supply_dir: Path = POWER_SUPPLY_DIR, include_tlp: bool = True) -> BatteryStatus:
        """Read all sysfs Battery devices and compute combined capacity & state."""
        if not power_supply_dir.is_dir():
            tlp_ok, tlp_msg = cls.query_tlp_summary() if include_tlp else (False, "")
            return BatteryStatus(False, [], None, "Unknown", False, None, tlp_ok, tlp_msg)

        batteries: List[Dict[str, object]] = []
        total_energy_now = 0
        total_energy_full = 0
        cap_values: List[int] = []
        states: List[str] = []
        watts_total: Optional[float] = None

        for entry in sorted(power_supply_dir.iterdir()):
            if cls._read_text(entry / "type").lower() != "battery":
                continue
            cap_str = cls._read_text(entry / "capacity")
            if not cap_str.isdigit():
                continue
            cap = max(0, min(100, int(cap_str)))
            st = cls._read_text(entry / "status") or "Unknown"
            watts = cls._read_watts(entry)

            e_now_str = cls._read_text(entry / "energy_now") or cls._read_text(entry / "charge_now")
            e_full_str = cls._read_text(entry / "energy_full") or cls._read_text(entry / "charge_full")
            if e_now_str.isdigit() and e_full_str.isdigit() and int(e_full_str) > 0:
                total_energy_now += int(e_now_str)
                total_energy_full += int(e_full_str)

            cap_values.append(cap)
            states.append(st)
            if watts is not None:
                watts_total = round((watts_total or 0.0) + watts, 2)

            batteries.append({
                "name": entry.name,
                "capacity": cap,
                "status": st,
                "power_watts": watts,
            })

        ac_online = cls._read_ac_online(power_supply_dir)
        tlp_ok, tlp_msg = cls.query_tlp_summary() if include_tlp else (False, "")

        if not batteries:
            return BatteryStatus(False, [], None, "Unknown", ac_online, None, tlp_ok, tlp_msg)

        if total_energy_full > 0:
            combined_cap = max(0, min(100, round((total_energy_now / total_energy_full) * 100)))
        else:
            combined_cap = round(sum(cap_values) / len(cap_values))

        if any(s == "Charging" for s in states):
            overall_state = "Charging"
        elif any(s == "Discharging" for s in states):
            overall_state = "Discharging"
        elif all(s == "Full" for s in states):
            overall_state = "Full"
        else:
            overall_state = states[0]

        return BatteryStatus(
            has_battery=True,
            batteries=batteries,
            capacity=combined_cap,
            state=overall_state,
            ac_online=ac_online,
            power_watts=watts_total,
            tlp_active=tlp_ok,
            tlp_summary=tlp_msg,
        )
