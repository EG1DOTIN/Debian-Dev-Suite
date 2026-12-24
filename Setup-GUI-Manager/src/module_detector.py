"""
Non-blocking, rootless module health inspection across all Debian Dev Suite modules.
"""

import os
import shutil
import socket
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from PySide6.QtCore import QThread, Signal

from .constants import (
    REPO_ROOT,
    STATUS_INSTALLED,
    STATUS_NOT_INSTALLED,
    STATUS_PARTIAL,
    STATUS_STOPPED,
    STATUS_UNKNOWN,
    USER_HOME,
)


class ModuleDetector:
    """Fast, rootless status checks returning (status_const, detail_str) per module."""

    @staticmethod
    def check_dev_tools() -> Tuple[str, str]:
        """Count active developer CLI tools, runtimes, containers, and AI CLI out of 14."""
        tools = ["rg", "fzf", "eza", "zoxide", "lazygit", "uv", "fnm", "docker", "lazydocker", "ai", "xh", "delta"]
        count = 0
        for tool in tools:
            if (
                shutil.which(tool)
                or (USER_HOME / ".local" / "bin" / tool).is_file()
                or (tool == "fnm" and (USER_HOME / ".local" / "share" / "fnm" / "fnm").is_file())
            ):
                count += 1
        if shutil.which("bat") or shutil.which("batcat") or (USER_HOME / ".local" / "bin" / "bat").is_file():
            count += 1
        if shutil.which("fd") or shutil.which("fdfind") or (USER_HOME / ".local" / "bin" / "fd").is_file():
            count += 1

        if count >= 10:
            return STATUS_INSTALLED, f"{count}/14 active tools (CLI, Git/Delta, HTTP, Runtimes, Copilot)"
        if count > 0:
            return STATUS_PARTIAL, f"{count}/14 tools installed (partial setup)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_tmux() -> Tuple[str, str]:
        """Check whether tmux binary and ~/.tmux.conf are present."""
        has_bin = bool(shutil.which("tmux"))
        has_conf = (USER_HOME / ".tmux.conf").is_file()
        if has_bin and has_conf:
            return STATUS_INSTALLED, "Installed with ergonomic ~/.tmux.conf"
        if has_bin:
            return STATUS_PARTIAL, "tmux installed, but ~/.tmux.conf missing"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_geany() -> Tuple[str, str]:
        """Check Geany IDE binary and deployed color schemes."""
        if shutil.which("geany"):
            theme_dir = USER_HOME / ".config" / "geany" / "colorschemes"
            theme_count = len(list(theme_dir.glob("*.conf"))) if theme_dir.is_dir() else 0
            return STATUS_INSTALLED, f"Geany active with {theme_count} dark themes & Copilot config"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_md_viewer() -> Tuple[str, str]:
        """Check md-viewer launcher presence."""
        if shutil.which("md-viewer") or (USER_HOME / ".local" / "bin" / "md-viewer").is_file():
            return STATUS_INSTALLED, "Active (Pandoc + Surf WebKit with dark/light themes)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_config_sync() -> Tuple[str, str]:
        """Count existing local and Google Drive configuration backup archives."""
        local_dir = USER_HOME / "Debian-Dev-Backups"
        gdrive_dir = USER_HOME / "GoogleDrive" / "Debian-Dev-Backups"
        local_count = len(list(local_dir.glob("*.zip"))) if local_dir.is_dir() else 0
        gdrive_count = len(list(gdrive_dir.glob("*.zip"))) if gdrive_dir.is_dir() else 0
        if (local_count + gdrive_count) > 0 or local_dir.is_dir():
            return STATUS_INSTALLED, f"Active ({local_count} local, {gdrive_count} cloud backup archives)"
        return STATUS_NOT_INSTALLED, "Not configured (run backup now)"

    @staticmethod
    def check_forgejo() -> Tuple[str, str]:
        """Probe localhost Forgejo HTTP port 127.0.0.1:3000 or binary installation."""
        try:
            res = subprocess.run(
                ["curl", "-s", "-f", "-m", "1", "http://127.0.0.1:3000/"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if res.returncode == 0:
                return STATUS_INSTALLED, "Running on http://127.0.0.1:3000 (Loopback Only)"
        except Exception:
            pass

        forgejo_canonical = USER_HOME / ".local" / "share" / "dev-setups" / "forgejo"
        forgejo_legacy = REPO_ROOT / "Setup-Local-GitHub" / "forgejo-data"
        if (
            (forgejo_canonical / "bin" / "forgejo").is_file()
            or (forgejo_legacy / "bin" / "forgejo").is_file()
            or (USER_HOME / ".local" / "bin" / "forgejo").is_file()
        ):
            return STATUS_STOPPED, "Installed & configured, but currently stopped"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_llama_cpp() -> Tuple[str, str]:
        """Check compiled llama.cpp binaries, GGUF models, and 127.0.0.1:8080 server."""
        cli_bin = USER_HOME / "llama.cpp" / "build" / "bin" / "llama-cli"
        alt_bin = USER_HOME / ".local" / "share" / "dev-setups" / "llama-cpp" / "build" / "bin" / "llama-cli"
        srv_bin = USER_HOME / "llama-bin" / "llama-server"
        run_srv = USER_HOME / ".local" / "bin" / "run-llama-server"
        alt_run_srv = USER_HOME / "llama-bin" / "run-llama-server"
        has_bin = (
            (cli_bin.is_file() and os.access(cli_bin, os.X_OK))
            or (alt_bin.is_file() and os.access(alt_bin, os.X_OK))
            or (srv_bin.is_file() and os.access(srv_bin, os.X_OK))
            or (run_srv.is_file() and os.access(run_srv, os.X_OK))
            or (alt_run_srv.is_file() and os.access(alt_run_srv, os.X_OK))
        )
        if not has_bin:
            return STATUS_NOT_INSTALLED, "Not installed"

        models_dir = USER_HOME / "models"
        alt_models = USER_HOME / ".local" / "share" / "dev-setups" / "llama-cpp" / "models"
        model_files = list(models_dir.glob("*.gguf")) if models_dir.is_dir() else []
        if not model_files and alt_models.is_dir():
            model_files.extend(alt_models.glob("*.gguf"))
        model_count = len(model_files)

        server_running = False
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.3)
                if sock.connect_ex(("127.0.0.1", 8080)) == 0:
                    server_running = True
        except Exception:
            pass

        if server_running:
            return STATUS_INSTALLED, f"Server running on 127.0.0.1:8080 ({model_count} .gguf models)"
        return STATUS_STOPPED, f"Installed, server stopped ({model_count} .gguf models)"

    @staticmethod
    def check_llama_cpp_legacy() -> Tuple[str, str]:
        """Check legacy SSE-safe llama.cpp build locations."""
        legacy_bin = USER_HOME / "llama.cpp-legacy" / "build" / "bin" / "llama-cli"
        alt_bin = USER_HOME / "llama.cpp" / "llama-cli"
        canonical_legacy = USER_HOME / ".local" / "share" / "dev-setups" / "llama-cpp-legacy" / "build" / "bin" / "llama-cli"
        if (
            (legacy_bin.is_file() and os.access(legacy_bin, os.X_OK))
            or (alt_bin.is_file() and os.access(alt_bin, os.X_OK))
            or (canonical_legacy.is_file() and os.access(canonical_legacy, os.X_OK))
        ):
            return STATUS_INSTALLED, "Installed (legacy low-RAM CPU build)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_librechat() -> Tuple[str, str]:
        """Probe LibreChat on 127.0.0.1:3080, Docker containers, or configured directories."""
        try:
            res = subprocess.run(
                ["curl", "-s", "-m", "1", "http://127.0.0.1:3080"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if res.returncode in (0, 52):
                return STATUS_INSTALLED, "Running on http://127.0.0.1:3080 (0 Telemetry)"
        except Exception:
            pass

        has_docker = bool(shutil.which("docker"))
        if has_docker:
            try:
                ps_res = subprocess.run(
                    ["docker", "ps", "--filter", "name=librechat_app", "--filter", "status=running", "--format", "{{.Names}}"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=5,
                )
                if "librechat_app" in ps_res.stdout:
                    return STATUS_INSTALLED, "Containers active (Initializing / Ready on :3080)"
            except Exception:
                pass

        chat_canonical = USER_HOME / ".local" / "share" / "dev-setups" / "librechat"
        chat_dir = chat_canonical / "LibreChat"
        env_file = chat_canonical / ".env"
        legacy_env = REPO_ROOT / "Setup-Libre-Chat" / ".env"
        legacy_dir = REPO_ROOT / "Setup-Libre-Chat" / "LibreChat"

        if has_docker:
            try:
                ps_res = subprocess.run(
                    ["docker", "ps", "-a", "--filter", "name=librechat", "--format", "{{.Names}}"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=5,
                )
                if "librechat" in ps_res.stdout:
                    return STATUS_STOPPED, "Docker containers ready (Stopped)"
            except Exception:
                pass

        if chat_canonical.is_dir() or chat_dir.is_dir() or env_file.is_file() or legacy_env.is_file() or legacy_dir.is_dir():
            return STATUS_STOPPED, "Configured & ready, but currently stopped"

        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_gdrive() -> Tuple[str, str]:
        """Check Rclone installation and active ~/GoogleDrive FUSE mount."""
        has_rclone = bool(shutil.which("rclone"))
        mount_dir = USER_HOME / "GoogleDrive"
        is_mounted = False
        try:
            res = subprocess.run(["mountpoint", "-q", str(mount_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            is_mounted = res.returncode == 0
        except Exception:
            pass

        if has_rclone and is_mounted:
            return STATUS_INSTALLED, "Active & Mounted at ~/GoogleDrive"
        if has_rclone:
            return STATUS_PARTIAL, "Rclone installed, but ~/GoogleDrive unmounted"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_virtualbox() -> Tuple[str, str]:
        """Check VirtualBox GUI binary and query VBoxManage version."""
        if shutil.which("VirtualBox") or shutil.which("virtualbox"):
            try:
                out = subprocess.check_output(["VBoxManage", "--version"], text=True, stderr=subprocess.DEVNULL).strip()
                ver = out.split("r")[0].strip() if out else "installed"
            except Exception:
                ver = "installed"
            return STATUS_INSTALLED, f"VirtualBox ({ver}) installed with hardened GUI"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_sync_time() -> Tuple[str, str]:
        """Check global /usr/local/bin/sync-time presence."""
        if shutil.which("sync-time") or Path("/usr/local/bin/sync-time").is_file():
            return STATUS_INSTALLED, "Installed globally (/usr/local/bin/sync-time)"
        return STATUS_NOT_INSTALLED, "Available (Setup-Sync-Time/sync-time.sh)"

    @staticmethod
    def check_brightness() -> Tuple[str, str]:
        """Check brightness-controller launchers and desktop menu integration."""
        if (
            shutil.which("brightness-controller")
            or Path("/usr/local/bin/brightness-controller").is_file()
            or (USER_HOME / ".local" / "bin" / "brightness-controller").is_file()
            or (USER_HOME / ".local" / "share" / "applications" / "brightness-controller.desktop").is_file()
        ):
            return STATUS_INSTALLED, "Active (Standalone GUI + CLI + X11 RandR & Backlight)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_deep_sleep() -> Tuple[str, str]:
        """Check kernel mem_sleep [deep] / GRUB flag and TLP installation."""
        is_deep = False
        try:
            if os.path.exists("/sys/power/mem_sleep"):
                with open("/sys/power/mem_sleep", "r", encoding="utf-8", errors="ignore") as f:
                    if "[deep]" in f.read():
                        is_deep = True
            if os.path.exists("/etc/default/grub"):
                with open("/etc/default/grub", "r", encoding="utf-8", errors="ignore") as f:
                    if "mem_sleep_default=deep" in f.read():
                        is_deep = True
        except Exception:
            pass

        has_tlp = bool(shutil.which("tlp"))
        if is_deep and has_tlp:
            return STATUS_INSTALLED, "Active (Kernel S3 deep sleep + TLP battery optimization)"
        if is_deep or has_tlp:
            return STATUS_PARTIAL, "Partially configured (S3 or TLP active)"
        return STATUS_NOT_INSTALLED, "Available (Setup-Deep-Sleep/setup-deep-sleep.sh)"

    @staticmethod
    def check_hinglish() -> Tuple[str, str]:
        """Check IBus m17n hi-itrans table, Easy Hindi Typing files, and port 8765."""
        has_mim = Path("/usr/share/m17n/hi-itrans.mim").is_file()
        has_ibus = bool(shutil.which("ibus"))
        canonical_dir = USER_HOME / ".local" / "share" / "dev-setups" / "easy-hindi-typing"
        has_pad = (
            (USER_HOME / ".local" / "bin" / "hinglish-launch").is_file()
            or (USER_HOME / ".local" / "bin" / "easy-hindi-typing").is_file()
            or (canonical_dir / "main.py").is_file()
            or (canonical_dir / "server.py").is_file()
            or Path("/usr/local/bin/easy-hindi-typing").is_file()
        )

        is_server_running = False
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.3)
                if sock.connect_ex(("127.0.0.1", 8765)) == 0:
                    is_server_running = True
        except Exception:
            pass

        if not is_server_running:
            for pid_file in (
                Path(f"/tmp/easy_hindi_typing_{os.getuid()}.pid"),
                Path("/tmp/easy_hindi_typing_server.pid"),
            ):
                if pid_file.is_file():
                    try:
                        pid = int(pid_file.read_text(encoding="utf-8").strip())
                        if pid > 0:
                            os.kill(pid, 0)
                            is_server_running = True
                            break
                    except Exception:
                        pass

        if is_server_running:
            ibus_info = " (IBus system active)" if (has_mim and has_ibus) else ""
            return STATUS_INSTALLED, f"Running on http://127.0.0.1:8765{ibus_info}"

        if has_mim and has_ibus:
            return STATUS_STOPPED, "Installed & IBus active, web server stopped (Click Start to launch)"
        if has_pad:
            return STATUS_STOPPED, "Notepad installed, web server stopped (Click Start to launch)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_detailed_conky() -> Tuple[str, str]:
        """Check running conky process and ~/.config/conky/conky.conf + autostart mode."""
        try:
            res = subprocess.run(["pgrep", "-x", "conky"], capture_output=True, text=True)
            if res.returncode == 0 and res.stdout.strip():
                pids = " ".join(res.stdout.split())
                return STATUS_INSTALLED, f"Active & Running (PID: {pids})"
        except Exception:
            pass
        autostart = USER_HOME / ".config" / "autostart" / "conky.desktop"
        conf = USER_HOME / ".config" / "conky" / "conky.conf"
        if conf.is_file():
            is_auto = autostart.is_file() and (
                "Hidden=true" not in autostart.read_text(encoding="utf-8", errors="ignore")
            )
            mode = "Autostart ON" if is_auto else "Manual mode"
            return STATUS_STOPPED, f"Configured ({mode}, stopped — click Start to launch)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_lowram_boost() -> Tuple[str, str]:
        """Check earlyoom daemon and /dev/zram0 or zramswap configuration."""
        has_earlyoom = bool(shutil.which("earlyoom"))
        has_zram = Path("/dev/zram0").exists() or bool(shutil.which("zramswap"))
        earlyoom_running = False
        try:
            earlyoom_running = subprocess.run(["pgrep", "-x", "earlyoom"], capture_output=True).returncode == 0
        except Exception:
            pass
        if has_earlyoom and (has_zram or earlyoom_running):
            return STATUS_INSTALLED, "Active (earlyoom + zram protection)"
        if has_earlyoom or Path("/etc/default/zramswap").is_file():
            return STATUS_PARTIAL, "Partially configured (earlyoom or zram installed)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_firewall_sandbox() -> Tuple[str, str]:
        """Check UFW firewall status and Firejail binary presence."""
        has_ufw = bool(shutil.which("ufw"))
        has_firejail = bool(shutil.which("firejail"))
        ufw_enabled = False
        try:
            conf = Path("/etc/ufw/ufw.conf")
            if conf.is_file() and "ENABLED=yes" in conf.read_text(encoding="utf-8", errors="ignore"):
                ufw_enabled = True
        except Exception:
            pass
        if has_ufw and ufw_enabled and has_firejail:
            return STATUS_INSTALLED, "Active (UFW firewall enabled + Firejail sandbox)"
        if has_ufw or has_firejail:
            return STATUS_PARTIAL, "Partially installed (check status or enable UFW)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_secrets() -> Tuple[str, str]:
        """Check KeePassXC password manager and ~/Documents/Vaults / ~/.ssh."""
        has_kpxc = bool(shutil.which("keepassxc"))
        has_vault_dir = (USER_HOME / "Documents" / "Vaults").is_dir()
        if has_kpxc:
            ssh_keys = len(list((USER_HOME / ".ssh").glob("*.pub"))) if (USER_HOME / ".ssh").is_dir() else 0
            return STATUS_INSTALLED, f"KeePassXC installed ({ssh_keys} SSH public key(s))"
        if has_vault_dir:
            return STATUS_PARTIAL, "Vault directory ready, KeePassXC package not installed"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_capture() -> Tuple[str, str]:
        """Check Flameshot screenshot tool and SimpleScreenRecorder binaries."""
        has_flameshot = bool(shutil.which("flameshot"))
        has_ssr = bool(shutil.which("simplescreenrecorder"))
        if has_flameshot and has_ssr:
            return STATUS_INSTALLED, "Active (Flameshot + SimpleScreenRecorder)"
        if has_flameshot or has_ssr:
            which = "Flameshot" if has_flameshot else "SimpleScreenRecorder"
            return STATUS_PARTIAL, f"{which} installed"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_battery_monitor() -> Tuple[str, str]:
        """Check battery-monitor daemon process, config thresholds, and launcher integration."""
        try:
            res = subprocess.run(
                ["pgrep", "-f", r"Setup-Battery-Monitor/main\.py.*--daemon|battery-monitor --daemon"],
                capture_output=True,
                text=True,
            )
            if res.returncode == 0 and res.stdout.strip():
                pids = " ".join(res.stdout.split())
                return STATUS_INSTALLED, f"Active & Monitoring (PID: {pids})"
        except Exception:
            pass
        if (USER_HOME / ".local" / "bin" / "battery-monitor").is_file() or (
            USER_HOME / ".config" / "battery-monitor" / "config.json"
        ).is_file():
            return STATUS_STOPPED, "Configured (daemon stopped — click Start or --gui)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_drawing() -> Tuple[str, str]:
        """Check KolourPaint and Xournal++ binaries for canvas drawing & PDF annotation."""
        has_kp = bool(shutil.which("kolourpaint"))
        has_xpp = bool(shutil.which("xournalpp"))
        if has_kp and has_xpp:
            return STATUS_INSTALLED, "Active (KolourPaint + Xournal++)"
        if has_kp or has_xpp:
            which = "KolourPaint" if has_kp else "Xournal++"
            return STATUS_PARTIAL, f"{which} installed"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_notes() -> Tuple[str, str]:
        """Check Joplin CLI and/or official Joplin Desktop AppImage installation."""
        cli_bin = USER_HOME / ".local" / "bin" / "joplin"
        has_cli = cli_bin.is_file() or bool(shutil.which("joplin"))
        desk_appimage = USER_HOME / ".local" / "share" / "dev-setups" / "joplin-desktop" / "Joplin.AppImage"
        has_desktop = (
            desk_appimage.is_file()
            or bool(shutil.which("joplin-desktop"))
            or Path("/opt/Joplin/joplin-desktop").is_file()
            or Path("/usr/bin/@joplinapp-desktop").is_file()
        )
        if has_cli and has_desktop:
            return STATUS_INSTALLED, "Active (Joplin CLI + Desktop)"
        if has_cli:
            return STATUS_INSTALLED, "Active (Joplin CLI — rootless Markdown notes)"
        if has_desktop:
            return STATUS_INSTALLED, "Active (Joplin Desktop)"
        return STATUS_NOT_INSTALLED, "Not installed"

    @staticmethod
    def check_doctor() -> Tuple[str, str]:
        """Setup-Doctor is always ready without installation."""
        return STATUS_INSTALLED, "Diagnostic & Health Audit Suite Ready"


class StatusAuditWorker(QThread):
    """Background worker iterating through MODULES_CONFIG checks asynchronously."""

    module_checked = Signal(str, str, str)
    audit_finished = Signal(int, int, int)

    def __init__(self, modules: List[Dict[str, Any]], parent=None):
        super().__init__(parent)
        self._modules = modules

    def run(self) -> None:
        """Execute each module's check_func and emit per-module & summary signals."""
        installed_count = 0
        partial_count = 0
        available_count = 0
        for mod in self._modules:
            if self.isInterruptionRequested():
                break
            check_fn = mod.get("check_func")
            if not check_fn:
                continue
            try:
                status, detail = check_fn()
            except Exception as exc:
                status, detail = STATUS_UNKNOWN, f"Check error: {exc}"
            self.module_checked.emit(mod["id"], status, detail)
            if status in (STATUS_INSTALLED, STATUS_STOPPED):
                installed_count += 1
            elif status == STATUS_PARTIAL:
                partial_count += 1
            else:
                available_count += 1
        self.audit_finished.emit(installed_count, partial_count, available_count)
