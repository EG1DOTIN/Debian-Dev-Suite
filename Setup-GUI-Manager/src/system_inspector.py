"""
Rootless hardware, OS, init system, and GPU inspection worker and utilities.
"""

import os
import re
import shutil
import subprocess
from typing import Dict

from PySide6.QtCore import QThread, Signal


class SystemInspector:
    """Collects real-time hardware, OS, init, and GPU specifications rootlessly."""

    @staticmethod
    def get_system_summary() -> Dict[str, str]:
        """Inspect /etc/os-release, uname, PID 1 init, /proc/cpuinfo, /proc/meminfo, and GPU."""
        info = {
            "os": "Linux",
            "kernel": "Unknown",
            "arch": "x86_64",
            "init": "Unknown",
            "cpu": "CPU",
            "ram": "0 GB",
            "gpu": "None detected",
        }

        try:
            if os.path.exists("/etc/os-release"):
                with open("/etc/os-release", "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if line.startswith("PRETTY_NAME="):
                            info["os"] = line.split("=", 1)[1].strip().strip('"')
                            break
        except Exception:
            pass

        try:
            info["kernel"] = subprocess.check_output(["uname", "-r"], text=True).strip()
            info["arch"] = subprocess.check_output(["uname", "-m"], text=True).strip()
        except Exception:
            pass

        try:
            if os.path.exists("/run/systemd/system") or (
                subprocess.run(["pidof", "systemd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
            ):
                info["init"] = "systemd"
            else:
                info["init"] = "SysVinit / antiX / MX mode"
        except Exception:
            info["init"] = "SysVinit / antiX"

        try:
            if os.path.exists("/proc/cpuinfo"):
                with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if "model name" in line:
                            info["cpu"] = line.split(":", 1)[1].strip()
                            break
            if os.path.exists("/proc/meminfo"):
                with open("/proc/meminfo", "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if "MemTotal:" in line:
                            kb = int(line.split()[1])
                            info["ram"] = f"{kb / (1024 * 1024):.1f} GB"
                            break
        except Exception:
            pass

        try:
            if shutil.which("nvidia-smi"):
                res = subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                ).strip()
                if res:
                    info["gpu"] = res.splitlines()[0]
            elif shutil.which("lspci"):
                res = subprocess.check_output(["lspci"], text=True, stderr=subprocess.DEVNULL)
                for line in res.splitlines():
                    if re.search(r"vga|3d", line, re.I):
                        parts = line.split(":", 2)
                        info["gpu"] = parts[-1].strip()
                        break
        except Exception:
            pass

        return info


class SysInfoWorker(QThread):
    """Background thread gathering SystemInspector specs without stalling UI paint."""

    info_ready = Signal(dict)

    def run(self) -> None:
        """Run SystemInspector.get_system_summary and emit info_ready."""
        try:
            info = SystemInspector.get_system_summary()
        except Exception:
            info = {
                "os": "Linux",
                "kernel": "Unknown",
                "arch": "x86_64",
                "init": "Unknown",
                "cpu": "CPU",
                "ram": "0 GB",
                "gpu": "Unknown",
            }
        self.info_ready.emit(info)
