"""
Shared constants, dynamic user/path resolution, theme palette, badges,
and Qt stylesheet definitions for Debian Dev Suite Manager.
"""

import getpass
import os
from pathlib import Path
from typing import Dict, Tuple

# Dynamic Paths & Zero Hardcoding (src/constants.py -> Setup-GUI-Manager/ -> repo root)
SCRIPT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SCRIPT_DIR.parent


def ensure_xdg_runtime_dir() -> None:
    """
    Guarantee a valid XDG_RUNTIME_DIR directory (0700) so Qt / PySide6
    starts reliably on minimal SysVinit, antiX, or MX Linux sessions.
    """
    if "XDG_RUNTIME_DIR" not in os.environ or not os.path.exists(os.environ["XDG_RUNTIME_DIR"]):
        temp_runtime = f"/tmp/runtime-{os.getuid()}"
        try:
            os.makedirs(temp_runtime, mode=0o700, exist_ok=True)
            os.environ["XDG_RUNTIME_DIR"] = temp_runtime
        except Exception:
            pass


def load_suite_version() -> str:
    """Load the single-source-of-truth suite version from the VERSION file."""
    for candidate in (REPO_ROOT / "VERSION", SCRIPT_DIR / "VERSION"):
        if candidate.is_file():
            try:
                version = candidate.read_text(encoding="utf-8").strip()
                if version:
                    return version if version.startswith("v") else f"v{version}"
            except Exception:
                pass
    return "v1.0.0"


def resolve_target_user() -> Tuple[str, Path]:
    """Resolve invoking non-root username and home directory safely (handles sudo/pkexec)."""
    target_user = os.environ.get("SUDO_USER")
    if not target_user and os.environ.get("PKEXEC_UID"):
        try:
            import pwd

            target_user = pwd.getpwuid(int(os.environ["PKEXEC_UID"])).pw_name
        except Exception:
            target_user = None
    if not target_user:
        target_user = getpass.getuser()
    try:
        import pwd

        home_dir = Path(pwd.getpwnam(target_user).pw_dir)
    except Exception:
        home_dir = Path(os.environ.get("HOME") or Path.home())
    return target_user, home_dir


SUITE_VERSION = load_suite_version()
CURRENT_USER, USER_HOME = resolve_target_user()

# Module Status Constants
STATUS_INSTALLED = "INSTALLED"
STATUS_STOPPED = "STOPPED"
STATUS_PARTIAL = "PARTIAL"
STATUS_NOT_INSTALLED = "NOT_INSTALLED"
STATUS_UNKNOWN = "UNKNOWN"

# Dark Theme Color Palette Constants
COLOR_BG = "#0f172a"           # Slate 900
COLOR_CARD = "#1e293b"         # Slate 800
COLOR_CARD_HOVER = "#24324a"   # Slate 750
COLOR_BORDER = "#334155"       # Slate 700
COLOR_ACCENT = "#0284c7"       # Sky 600
COLOR_ACCENT_HOVER = "#0369a1" # Sky 700
COLOR_CYAN = "#06b6d4"         # Cyan 500
COLOR_GREEN = "#10b981"        # Emerald 500
COLOR_YELLOW = "#f59e0b"       # Amber 500
COLOR_RED = "#f43f5e"          # Rose 500
COLOR_TEXT = "#f8fafc"         # Slate 50
COLOR_MUTED = "#94a3b8"        # Slate 400
COLOR_CONSOLE_BG = "#090d16"   # Deep Terminal Black


# Monogram Developer Badges (Native Vector Colors - Zero Font Dependencies)
MODULE_BADGES: Dict[str, Tuple[str, str]] = {
    "doctor": ("DOC", "#38bdf8"),
    "dev-tools": ("DEV", "#f59e0b"),
    "tmux": ("TMX", "#10b981"),
    "geany": ("IDE", "#a855f7"),
    "md-viewer": ("MD", "#3b82f6"),
    "config-sync": ("CFG", "#6366f1"),
    "forgejo": ("GIT", "#f97316"),
    "llama-cpp": ("LLM", "#ec4899"),
    "llama-cpp-legacy": ("CPU", "#06b6d4"),
    "librechat": ("CHAT", "#10b981"),
    "gdrive": ("DRV", "#2563eb"),
    "virtualbox": ("VM", "#d97706"),
    "sync-time": ("RTC", "#0891b2"),
    "brightness": ("DISP", "#eab308"),
    "deep-sleep": ("PWR", "#6366f1"),
    "hinglish": ("TYP", "#ea580c"),
    "detailed-conkey": ("CNK", "#8b5cf6"),
    "lowram-boost": ("RAM", "#10b981"),
    "firewall-sandbox": ("FWL", "#f43f5e"),
    "secrets": ("KEY", "#f59e0b"),
    "capture": ("CAP", "#06b6d4"),
}


class ModernStyleSheet:
    """Central Qt Style Sheet (QSS) definitions for dark glassmorphic panels."""

    MAIN_STYLE = f"""
    QMainWindow {{
        background-color: {COLOR_BG};
    }}

    QWidget {{
        color: {COLOR_TEXT};
        font-family: 'Inter', 'Ubuntu', 'DejaVu Sans', 'Liberation Sans', -apple-system, sans-serif;
        font-size: 13px;
    }}

    QLabel {{
        background: transparent;
        background-color: transparent;
    }}

    QScrollArea {{
        background: transparent;
        background-color: transparent;
        border: none;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
        background-color: transparent;
    }}

    QScrollBar:vertical {{
        background: {COLOR_BG};
        width: 8px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {COLOR_BORDER};
        min-height: 24px;
        border-radius: 4px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {COLOR_MUTED};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QLineEdit {{
        background-color: {COLOR_CARD};
        border: 1px solid {COLOR_BORDER};
        border-radius: 8px;
        padding: 7px 12px;
        color: {COLOR_TEXT};
        font-size: 13px;
    }}
    QLineEdit:focus {{
        border: 1px solid {COLOR_ACCENT};
        background-color: {COLOR_CARD_HOVER};
    }}

    QPushButton {{
        outline: none;
        background-color: rgba(255, 255, 255, 0.06);
        border: 1px solid {COLOR_BORDER};
        border-radius: 6px;
        padding: 5px 12px;
        color: {COLOR_TEXT};
        font-weight: 500;
        font-size: 12px;
    }}
    QPushButton:focus, QPushButton::focus {{
        outline: none;
        border-color: {COLOR_BORDER};
    }}
    QPushButton:hover {{
        background-color: rgba(255, 255, 255, 0.12);
        border-color: {COLOR_ACCENT};
    }}
    QPushButton:pressed {{
        background-color: rgba(255, 255, 255, 0.18);
    }}

    QPushButton.primary {{
        outline: none;
        background-color: {COLOR_ACCENT};
        border: 1px solid {COLOR_ACCENT};
        color: #ffffff;
        font-weight: 600;
    }}
    QPushButton.primary:focus {{
        outline: none;
    }}
    QPushButton.primary:hover {{
        background-color: {COLOR_ACCENT_HOVER};
    }}

    QPushButton.danger {{
        outline: none;
        background-color: rgba(244, 63, 94, 0.12);
        border: 1px solid rgba(244, 63, 94, 0.35);
        color: #fb7185;
    }}
    QPushButton.danger:focus {{
        outline: none;
    }}
    QPushButton.danger:hover {{
        background-color: rgba(244, 63, 94, 0.25);
        border-color: {COLOR_RED};
        color: #ffffff;
    }}

    QPushButton.filter-active {{
        outline: none;
        background-color: {COLOR_ACCENT};
        border: 1px solid {COLOR_ACCENT};
        color: #ffffff;
        font-weight: bold;
    }}
    QPushButton.filter-active:focus {{
        outline: none;
    }}

    QSplitter::handle {{
        background-color: {COLOR_BORDER};
        height: 5px;
    }}
    QSplitter::handle:hover {{
        background-color: {COLOR_ACCENT};
    }}

    QTextEdit {{
        background-color: {COLOR_CONSOLE_BG};
        border: 1px solid {COLOR_BORDER};
        border-radius: 8px;
        color: #e2e8f0;
        font-family: 'JetBrains Mono', 'DejaVu Sans Mono', 'Noto Sans Mono', 'Liberation Mono', monospace;
        font-size: 12px;
        line-height: 1.4;
        padding: 8px 10px;
    }}

    QDialog {{
        background-color: {COLOR_BG};
        color: {COLOR_TEXT};
    }}

    QTabWidget::pane {{
        border: 1px solid #334155;
        border-radius: 8px;
        background-color: #1e293b;
        top: -1px;
    }}
    QTabBar::tab {{
        background-color: #0f172a;
        color: #94a3b8;
        border: 1px solid #334155;
        border-bottom: none;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        padding: 8px 16px;
        margin-right: 4px;
        font-weight: 600;
        font-size: 12px;
    }}
    QTabBar::tab:selected {{
        background-color: #1e293b;
        color: #38bdf8;
        border-bottom: 2px solid #38bdf8;
    }}
    QTabBar::tab:hover:!selected {{
        background-color: #1e293b;
        color: #f8fafc;
    }}

    QTableWidget {{
        background-color: #0f172a;
        border: 1px solid #334155;
        border-radius: 8px;
        gridline-color: #1e293b;
        color: #f8fafc;
        selection-background-color: #0284c7;
        font-size: 12px;
    }}
    QHeaderView::section {{
        background-color: #1e293b;
        color: #cbd5e1;
        padding: 6px 10px;
        font-weight: 700;
        font-size: 12px;
        border: 1px solid #334155;
    }}
    """
