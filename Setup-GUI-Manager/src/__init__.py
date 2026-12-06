"""
Setup-GUI-Manager — Core Python package for Debian Dev Suite Manager.

Submodules:
    constants: Paths, suite version, user resolution, palette constants, and QSS styling.
    ansi: ANSIColorConverter for terminal ANSI escape translation to HTML.
    system_inspector: SystemInspector & SysInfoWorker for hardware/OS diagnostics.
    module_detector: ModuleDetector & StatusAuditWorker for rootless module status checks.
    modules_catalog: MODULES_CONFIG registry covering all 21 suite modules.
    autostart: AutostartManager for per-application Auto-Start vs Manual preferences.
    widgets: CleanNoFocusProxyStyle & ModuleCardWidget card component.
    dialogs: ModuleDetailsDialog & SettingsDialog modal dialogs.
    main_window: MainWindow dashboard controller & embedded QProcess terminal.
"""

from .ansi import ANSIColorConverter
from .autostart import AutostartManager
from .constants import (
    COLOR_ACCENT,
    COLOR_ACCENT_HOVER,
    COLOR_BG,
    COLOR_BORDER,
    COLOR_CARD,
    COLOR_CARD_HOVER,
    COLOR_CONSOLE_BG,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_MUTED,
    COLOR_RED,
    COLOR_TEXT,
    COLOR_YELLOW,
    CURRENT_USER,
    MODULE_BADGES,
    REPO_ROOT,
    SCRIPT_DIR,
    STATUS_INSTALLED,
    STATUS_NOT_INSTALLED,
    STATUS_PARTIAL,
    STATUS_STOPPED,
    STATUS_UNKNOWN,
    SUITE_VERSION,
    USER_HOME,
    ModernStyleSheet,
    ensure_xdg_runtime_dir,
)
from .dialogs import ModuleDetailsDialog, SettingsDialog
from .main_window import MainWindow
from .module_detector import ModuleDetector, StatusAuditWorker
from .modules_catalog import MODULES_CONFIG
from .system_inspector import SysInfoWorker, SystemInspector
from .widgets import CleanNoFocusProxyStyle, ModuleCardWidget

__all__ = [
    "ANSIColorConverter",
    "AutostartManager",
    "CleanNoFocusProxyStyle",
    "COLOR_ACCENT",
    "COLOR_ACCENT_HOVER",
    "COLOR_BG",
    "COLOR_BORDER",
    "COLOR_CARD",
    "COLOR_CARD_HOVER",
    "COLOR_CONSOLE_BG",
    "COLOR_CYAN",
    "COLOR_GREEN",
    "COLOR_MUTED",
    "COLOR_RED",
    "COLOR_TEXT",
    "COLOR_YELLOW",
    "CURRENT_USER",
    "MODULE_BADGES",
    "MODULES_CONFIG",
    "MainWindow",
    "ModernStyleSheet",
    "ModuleCardWidget",
    "ModuleDetailsDialog",
    "ModuleDetector",
    "REPO_ROOT",
    "SCRIPT_DIR",
    "SettingsDialog",
    "STATUS_INSTALLED",
    "STATUS_NOT_INSTALLED",
    "STATUS_PARTIAL",
    "STATUS_STOPPED",
    "STATUS_UNKNOWN",
    "SUITE_VERSION",
    "StatusAuditWorker",
    "SysInfoWorker",
    "SystemInspector",
    "USER_HOME",
    "ensure_xdg_runtime_dir",
]
