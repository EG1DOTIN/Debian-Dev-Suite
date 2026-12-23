"""
Shared constants, dynamic user/path resolution, theme palette, badges,
and Qt stylesheet definitions for Debian Dev Suite Manager.
"""

import getpass
import json
import os
import stat
import tempfile
from pathlib import Path
from typing import Any, Dict, Tuple

# Dynamic Paths & Zero Hardcoding (src/constants.py -> Setup-GUI-Manager/ -> repo root)
SCRIPT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SCRIPT_DIR.parent


def ensure_xdg_runtime_dir() -> None:
    """
    Guarantee a verified user-owned XDG_RUNTIME_DIR (0700) so Qt / PySide6
    starts reliably on minimal SysVinit, antiX, or MX Linux sessions without /tmp hijacking.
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
        fallback = tempfile.mkdtemp(prefix=f"runtime-{uid}-")
        os.chmod(fallback, 0o700)
        os.environ["XDG_RUNTIME_DIR"] = fallback
    except OSError:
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


# UI Zoom Scale Constraints (1.0 = baseline minimum size)
ZOOM_MIN = 1.0
ZOOM_MAX = 1.6
ZOOM_STEP = 0.1

GUI_PREFS_FILE = USER_HOME / ".config" / "debian-dev-suite" / "gui_manager.json"


def _clamp_gui_prefs(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and clamp persistent GUI Manager layout/zoom preferences."""
    try:
        z = float(raw.get("zoom_scale", ZOOM_MIN))
    except (TypeError, ValueError):
        z = ZOOM_MIN
    zoom = round(max(ZOOM_MIN, min(ZOOM_MAX, z)), 1)

    try:
        compact_h = int(raw.get("compact_console_size", 190))
    except (TypeError, ValueError):
        compact_h = 190
    compact_h = max(140, min(420, compact_h))

    capture_mode = str(raw.get("capture_default_mode", "screenshot")).strip().lower()
    if capture_mode not in ("screenshot", "video"):
        capture_mode = "screenshot"

    drawing_mode = str(raw.get("drawing_default_mode", "xournalpp")).strip().lower()
    if drawing_mode not in ("xournalpp", "kolourpaint"):
        drawing_mode = "xournalpp"

    return {
        "zoom_scale": zoom,
        "console_visible": bool(raw.get("console_visible", True)),
        "console_expanded": bool(raw.get("console_expanded", False)),
        "compact_console_size": compact_h,
        "is_maximized": bool(raw.get("is_maximized", False)),
        "capture_default_mode": capture_mode,
        "drawing_default_mode": drawing_mode,
    }


def load_gui_prefs(prefs_path: Path = GUI_PREFS_FILE) -> Dict[str, Any]:
    """Load persisted zoom/console UI preferences safely from JSON."""
    if not prefs_path.is_file():
        return _clamp_gui_prefs({})
    try:
        raw = json.loads(prefs_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return _clamp_gui_prefs(raw)
    except Exception:
        pass
    return _clamp_gui_prefs({})


def save_gui_prefs(prefs: Dict[str, Any], prefs_path: Path = GUI_PREFS_FILE) -> bool:
    """Persist zoom/console UI preferences atomically with 0600 permissions using mkstemp."""
    clean = _clamp_gui_prefs(prefs)
    tmp_path = ""
    try:
        prefs_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=str(prefs_path.parent), prefix=".gui_manager.", suffix=".tmp")
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(clean, handle, indent=2)
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            raise
        os.replace(tmp_path, str(prefs_path))
        return True
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        return False

# Monogram Developer Badges (Native Vector Colors - High-Contrast Dark UI Palette)
# Tuple: (2-3 char uppercase code, bright high-contrast accent hex)
MODULE_BADGES: Dict[str, Tuple[str, str]] = {
    "doctor": ("DOC", "#38bdf8"),
    "dev-tools": ("DEV", "#fbbf24"),
    "tmux": ("TMX", "#34d399"),
    "geany": ("IDE", "#c084fc"),
    "md-viewer": ("MD", "#60a5fa"),
    "config-sync": ("CFG", "#818cf8"),
    "forgejo": ("GIT", "#fb923c"),
    "llama-cpp": ("LLM", "#f472b6"),
    "llama-cpp-legacy": ("CPU", "#22d3ee"),
    "librechat": ("CHT", "#34d399"),
    "gdrive": ("DRV", "#60a5fa"),
    "virtualbox": ("VM", "#fbbf24"),
    "sync-time": ("RTC", "#22d3ee"),
    "brightness": ("DSP", "#facc15"),
    "deep-sleep": ("PWR", "#818cf8"),
    "hinglish": ("TYP", "#fb923c"),
    "detailed-conkey": ("CNK", "#a78bfa"),
    "lowram-boost": ("RAM", "#34d399"),
    "firewall-sandbox": ("FWL", "#fb7185"),
    "secrets": ("KEY", "#fbbf24"),
    "capture": ("CAP", "#22d3ee"),
    "battery-monitor": ("BAT", "#34d399"),
    "drawing": ("DRW", "#f472b6"),
    "notes": ("NTE", "#60a5fa"),
}


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Convert #RRGGBB hex string into (R, G, B) integers safely."""
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return (56, 189, 248)
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def build_badge_stylesheet(hex_color: str, code: str, scale: float = 1.0, radius: int = 10, border_px: float = 1.5) -> str:
    """Build crisp Qt stylesheet using true rgba() channels (avoiding Qt #AARRGGBB hex ambiguity)."""
    r, g, b = hex_to_rgb(hex_color)
    base_font = 13.5 if len(code) <= 2 else (12.0 if len(code) == 3 else 10.5)
    font_px = max(10, round(base_font * scale))
    r_px = max(6, round(radius * scale))
    return (
        f"background: qlineargradient(x1:0, y1:0, x2:1, y2:1, "
        f"stop:0 rgba({r}, {g}, {b}, 0.24), stop:1 rgba({r}, {g}, {b}, 0.11)); "
        f"color: rgb({min(255, r + 28)}, {min(255, g + 28)}, {min(255, b + 28)}); "
        f"border: {border_px}px solid rgba({r}, {g}, {b}, 0.58); "
        f"border-radius: {r_px}px; "
        f"font-size: {font_px}px; "
        f"font-weight: 800; "
        f"letter-spacing: 0.4px; "
        f"font-family: 'JetBrains Mono', 'DejaVu Sans Mono', 'Liberation Mono', monospace;"
    )


class ModernStyleSheet:
    """Central Qt Style Sheet (QSS) definitions for dark glassmorphic panels."""

    @staticmethod
    def build_style(scale: float = 1.0) -> str:
        """Generate scalable Qt stylesheet preserving the dark Slate aesthetic at any UI zoom."""
        s = max(ZOOM_MIN, scale)
        f_base = round(13 * s)
        f_btn = round(12 * s)
        f_term = round(12 * s)
        f_tab = round(12 * s)
        pad_v = round(7 * s)
        pad_h = round(12 * s)
        b_pad_v = round(5 * s)
        b_pad_h = round(12 * s)
        tab_pv = round(8 * s)
        tab_ph = round(16 * s)
        return f"""
    QMainWindow {{
        background-color: {COLOR_BG};
    }}

    QWidget {{
        color: {COLOR_TEXT};
        font-family: 'Inter', 'Ubuntu', 'DejaVu Sans', 'Liberation Sans', -apple-system, sans-serif;
        font-size: {f_base}px;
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
        padding: {pad_v}px {pad_h}px;
        color: {COLOR_TEXT};
        font-size: {f_base}px;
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
        padding: {b_pad_v}px {b_pad_h}px;
        color: {COLOR_TEXT};
        font-weight: 500;
        font-size: {f_btn}px;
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
    QPushButton:disabled {{
        color: #64748b;
        background-color: rgba(255, 255, 255, 0.02);
        border-color: #1e293b;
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
        font-size: {f_term}px;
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
        padding: {tab_pv}px {tab_ph}px;
        margin-right: 4px;
        font-weight: 600;
        font-size: {f_tab}px;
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
        font-size: {f_tab}px;
    }}
    QHeaderView::section {{
        background-color: #1e293b;
        color: #cbd5e1;
        padding: 6px 10px;
        font-weight: 700;
        font-size: {f_tab}px;
        border: 1px solid #334155;
    }}
    """


ModernStyleSheet.MAIN_STYLE = ModernStyleSheet.build_style(1.0)
