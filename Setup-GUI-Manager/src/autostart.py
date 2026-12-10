"""
Per-application Auto-Start vs Manual Start querying helper for Debian Dev Suite.
"""

import re
import subprocess
from typing import Any, Dict, List

from .constants import REPO_ROOT


class AutostartManager:
    """Queries and catalogs per-application Auto-Start vs Manual Start preferences."""

    AUTOSTART_ITEMS: List[Dict[str, Any]] = [
        {
            "id": "detailed-conky",
            "title": "Conky System Monitor",
            "group": "Desktop & Hardware",
            "desc": "Desktop stats overlay (starts with 3s login settle delay)",
            "script": "Setup-Detailed-Conkey/Setup-Detailed-Conky.sh",
            "flag": "--autostart",
            "requires_root": False,
            "desktop_default": True,
        },
        {
            "id": "brightness",
            "title": "Brightness & Warmth Restore",
            "group": "Desktop & Hardware",
            "desc": "Restores saved screen brightness and night-light profile on login",
            "script": "Setup-Brightness/setup-brightness.sh",
            "flag": "--autostart",
            "requires_root": False,
            "desktop_default": True,
        },
        {
            "id": "hinglish",
            "title": "Hinglish IBus Daemon",
            "group": "Desktop & Hardware",
            "desc": "Starts offline phonetic Hindi typing daemon on login",
            "script": "Setup-Hinglish/hinglish-to-hindi-typing.sh",
            "flag": "--autostart",
            "requires_root": False,
            "desktop_default": False,
        },
        {
            "id": "capture",
            "title": "Flameshot Screenshot Tray",
            "group": "Desktop & Hardware",
            "desc": "Keeps Flameshot icon ready in system tray for PrintScreen shortcuts",
            "script": "Setup-Capture/setup-capture.sh",
            "flag": "--autostart",
            "requires_root": False,
            "desktop_default": True,
        },
        {
            "id": "secrets",
            "title": "KeePassXC Password Vault",
            "group": "Desktop & Hardware",
            "desc": "Opens KeePassXC vault and SSH agent integration automatically on login",
            "script": "Setup-Secrets/setup-secrets.sh",
            "flag": "--autostart",
            "requires_root": False,
            "desktop_default": False,
        },
        {
            "id": "battery-monitor",
            "title": "Battery Low & Critical Alert",
            "group": "Desktop & Hardware",
            "desc": "Plays sound alarm and popup notification below custom Low (20-25%) / Critical (10%) %",
            "script": "Setup-Battery-Monitor/setup-battery-monitor.sh",
            "flag": "--autostart",
            "requires_root": False,
            "desktop_default": True,
        },
        {
            "id": "gdrive",
            "title": "Google Drive Auto-Mount",
            "group": "Local Services & Sync",
            "desc": "Mounts ~/GoogleDrive via Rclone automatically on desktop login",
            "script": "Setup-GDrive/setup-GoogleDrive.sh",
            "flag": "--autostart",
            "requires_root": False,
            "desktop_default": False,
        },
        {
            "id": "librechat",
            "title": "LibreChat AI Stack (Docker)",
            "group": "Local Services & Sync",
            "desc": "Starts LibreChat + MongoDB + MeiliSearch containers automatically on boot",
            "script": "Setup-Libre-Chat/setup-librechat.sh",
            "flag": "--autostart",
            "requires_root": False,
            "desktop_default": False,
        },
        {
            "id": "local-github",
            "title": "Forgejo Localhost Git",
            "group": "Local Services & Sync",
            "desc": "Starts private 127.0.0.1:3000 Git service automatically via systemd --user",
            "script": "Setup-Local-GitHub/forgejo-localhost.sh",
            "flag": "autostart",
            "requires_root": False,
            "desktop_default": False,
        },
        {
            "id": "notes",
            "title": "Joplin Notes Desktop",
            "group": "Local Services & Sync",
            "desc": "Launches Joplin Desktop Markdown notebook automatically at login",
            "script": "Setup-Notes/setup-notes.sh",
            "flag": "--autostart",
            "requires_root": False,
            "desktop_default": False,
        },
        {
            "id": "lowram-boost",
            "title": "Low-RAM Boost (earlyoom + zram)",
            "group": "System Daemons (Root)",
            "desc": "Boot protection against RAM lockups and OOM freezes",
            "script": "Setup-LowRAM-Boost/setup-lowram-boost.sh",
            "flag": "--autostart",
            "requires_root": True,
            "desktop_default": True,
        },
        {
            "id": "firewall-sandbox",
            "title": "UFW Host Firewall",
            "group": "System Daemons (Root)",
            "desc": "Enables default-deny incoming firewall rules on boot",
            "script": "Setup-Firewall-Sandbox/setup-firewall-sandbox.sh",
            "flag": "--autostart",
            "requires_root": True,
            "desktop_default": True,
        },
    ]

    @classmethod
    def get_mode(cls, item: Dict[str, Any]) -> str:
        """
        Query a module's configured startup policy and return 'ENABLED', 'MANUAL', or 'UNKNOWN'.
        Parses explicit 'Status :' lines before scanning full output so toggle hints
        do not override an 'On-Demand' status.
        """
        script_path = REPO_ROOT / item["script"]
        if not script_path.is_file():
            return "UNKNOWN"
        try:
            res = subprocess.run(
                ["bash", str(script_path), item["flag"], "status"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=4,
            )
            raw_out = res.stdout + "\n" + res.stderr
            clean_out = re.sub(r"\x1b\[[0-9;]*m", "", raw_out).upper()
            status_line = ""
            for line in clean_out.splitlines():
                stripped = line.strip()
                if stripped.startswith("STATUS"):
                    status_line = stripped
                    break
            target = status_line or clean_out
            if any(
                token in target
                for token in ("ON-DEMAND", "MANUAL", "DISABLED", "NOT CONFIGURED", "BROKEN")
            ):
                return "MANUAL"
            if "AUTO-START" in target or "ENABLED" in target:
                return "ENABLED"
        except Exception:
            pass
        return "MANUAL"
