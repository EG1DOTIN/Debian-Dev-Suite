"""
Main PySide6 control center window orchestrating status scans, module filters,
embedded interactive terminal execution, and application launchers.
"""

import html
import os
import re
import shlex
import shutil
import subprocess
import webbrowser
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6 import QtCore
from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .ansi import ANSIColorConverter
from .constants import (
    COLOR_ACCENT,
    COLOR_ACCENT_HOVER,
    COLOR_BORDER,
    COLOR_CARD,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_MUTED,
    COLOR_RED,
    COLOR_TEXT,
    COLOR_YELLOW,
    GUI_PREFS_FILE,
    REPO_ROOT,
    SCRIPT_DIR,
    STATUS_INSTALLED,
    STATUS_PARTIAL,
    STATUS_STOPPED,
    STATUS_UNKNOWN,
    SUITE_VERSION,
    ZOOM_MAX,
    ZOOM_MIN,
    ZOOM_STEP,
    ModernStyleSheet,
    load_gui_prefs,
    load_suite_version,
    save_gui_prefs,
)
from .dialogs import ModuleDetailsDialog, SettingsDialog
from .module_detector import StatusAuditWorker
from .modules_catalog import MODULES_CONFIG
from .system_inspector import SysInfoWorker
from .widgets import ModuleCardWidget


class MainWindow(QMainWindow):
    """Master control center window hosting module grid and live terminal console."""

    def __init__(self, prefs_path: Optional[Path] = None):
        super().__init__()
        self._prefs_path = prefs_path or GUI_PREFS_FILE
        saved_prefs = load_gui_prefs(self._prefs_path)

        self.setWindowTitle(f"Debian Dev Suite Manager ({SUITE_VERSION})")
        self._base_width = 1240
        self._base_height = 840
        self._base_min_width = 920
        self._base_min_height = 640
        self.resize(self._base_width, self._base_height)
        self.setMinimumSize(self._base_min_width, self._base_min_height)

        self.current_process: Optional[QProcess] = None
        self.active_module_id: Optional[str] = None
        self._audit_worker: Optional[StatusAuditWorker] = None
        self._sysinfo_worker: Optional[SysInfoWorker] = None
        self._closing = False
        self.auto_scroll_enabled = True
        self.splitter: Optional[QSplitter] = None
        self.console_visible: bool = bool(saved_prefs["console_visible"])
        self.console_collapsed = not self.console_visible
        self.console_expanded: bool = bool(saved_prefs["console_expanded"])
        self.compact_console_size: int = int(saved_prefs["compact_console_size"])
        self.last_console_size: int = self.compact_console_size
        self._saved_maximized: bool = bool(saved_prefs["is_maximized"])
        self._current_col_count = 2
        self.zoom_scale: float = float(saved_prefs["zoom_scale"])
        self.capture_default_mode: str = str(saved_prefs["capture_default_mode"])
        self.drawing_default_mode: str = str(saved_prefs["drawing_default_mode"])

        self.module_cards: Dict[str, ModuleCardWidget] = {}
        self.current_filter_category = "All"
        self.current_status_filter = "all"
        self.search_query = ""
        self.status_filter_buttons: Dict[str, QPushButton] = {}

        icon_path = SCRIPT_DIR / "debian-dev-suite.svg"
        if not icon_path.is_file():
            icon_path = SCRIPT_DIR / "debian-dev-manager.svg"
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.setup_ui()
        self.setup_shortcuts()
        self.apply_styles()
        if self._saved_maximized:
            self.setWindowState(self.windowState() | Qt.WindowState.WindowMaximized)

        QTimer.singleShot(100, self.start_sysinfo_scan)
        QTimer.singleShot(200, self.refresh_all_statuses)

    def setup_shortcuts(self) -> None:
        """Bind standard zoom keyboard shortcuts (Ctrl++, Ctrl+-, Ctrl+0)."""
        for seq, handler in [
            ("Ctrl++", self.zoom_in),
            ("Ctrl+=", self.zoom_in),
            ("Ctrl+-", self.zoom_out),
            ("Ctrl+0", self.zoom_reset),
        ]:
            shortcut = QShortcut(QKeySequence(seq), self)
            shortcut.activated.connect(handler)

    def setup_ui(self) -> None:
        """Assemble dashboard header, filter bars, zoom controls, responsive grid, and console."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        self.main_layout = QVBoxLayout(central_widget)
        self.main_layout.setContentsMargins(12, 10, 12, 10)
        self.main_layout.setSpacing(8)

        self.header_frame = QFrame()
        self.header_frame.setObjectName("headerFrame")
        self.header_frame.setStyleSheet(
            f"QFrame#headerFrame {{ background-color: {COLOR_CARD}; border: 1px solid {COLOR_BORDER}; border-radius: 9px; }}"
        )
        self.header_layout = QVBoxLayout(self.header_frame)
        self.header_layout.setContentsMargins(12, 8, 12, 8)
        self.header_layout.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        brand_layout = QHBoxLayout()
        brand_layout.setSpacing(10)

        self.app_logo_lbl = QLabel()
        self._icon_file = SCRIPT_DIR / "debian-dev-suite.svg"
        if not self._icon_file.is_file():
            self._icon_file = SCRIPT_DIR / "debian-dev-manager.svg"
        if self._icon_file.is_file():
            self.app_logo_lbl.setPixmap(QIcon(str(self._icon_file)).pixmap(30, 30))
            self.app_logo_lbl.setStyleSheet("background: transparent;")
        else:
            self.app_logo_lbl.setText("⚙")
            self.app_logo_lbl.setStyleSheet("font-size: 20px; color: #38bdf8; background: transparent;")
        brand_layout.addWidget(self.app_logo_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        self.app_title_lbl = QLabel(f"Debian Dev Suite Manager ({SUITE_VERSION})")
        self.app_subtitle_lbl = QLabel("Master Control Center • 0 Telemetry • Offline-First")
        title_col.addWidget(self.app_title_lbl)
        title_col.addWidget(self.app_subtitle_lbl)
        brand_layout.addLayout(title_col)
        top_row.addLayout(brand_layout)
        top_row.addStretch()

        self.btn_run_doctor = QPushButton("✦ Doctor Audit")
        self.btn_run_doctor.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_run_doctor.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_run_doctor.clicked.connect(self.run_doctor_audit)
        top_row.addWidget(self.btn_run_doctor)

        self.btn_refresh = QPushButton("⟳ Refresh")
        self.btn_refresh.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.clicked.connect(self.refresh_all_statuses)
        top_row.addWidget(self.btn_refresh)

        self.btn_update = QPushButton("⬆ Update")
        self.btn_update.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_update.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_update.setToolTip("1-Click Pull Latest Debian Dev Suite Updates (Fast-Forward Git Pull)")
        self.btn_update.clicked.connect(self.run_suite_update)
        top_row.addWidget(self.btn_update)

        self.btn_settings = QPushButton("⚙ Settings")
        self.btn_settings.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_settings.setToolTip("Configure Auto-Start vs Manual Start per application")
        self.btn_settings.clicked.connect(self.open_settings_dialog)
        top_row.addWidget(self.btn_settings)

        # UI Zoom Controls (100% minimum -> up to 160%)
        zoom_group = QHBoxLayout()
        zoom_group.setSpacing(2)
        self.btn_zoom_out = QPushButton("−")
        self.btn_zoom_out.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_zoom_out.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zoom_out.setToolTip("Zoom Out UI (minimum 100%, Ctrl+-)")
        self.btn_zoom_out.clicked.connect(self.zoom_out)
        self.btn_zoom_out.setEnabled(False)
        zoom_group.addWidget(self.btn_zoom_out)

        self.btn_zoom_reset = QPushButton("100%")
        self.btn_zoom_reset.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_zoom_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zoom_reset.setToolTip("Reset UI Zoom to 100% (Ctrl+0)")
        self.btn_zoom_reset.clicked.connect(self.zoom_reset)
        zoom_group.addWidget(self.btn_zoom_reset)

        self.btn_zoom_in = QPushButton("+")
        self.btn_zoom_in.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_zoom_in.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zoom_in.setToolTip("Zoom In UI (up to 160%, Ctrl++)")
        self.btn_zoom_in.clicked.connect(self.zoom_in)
        zoom_group.addWidget(self.btn_zoom_in)
        top_row.addLayout(zoom_group)

        self.btn_top_console = QPushButton("💻 Hide Terminal")
        self.btn_top_console.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_top_console.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_top_console.setToolTip("Hide or Show the Bottom Execution Terminal")
        self.btn_top_console.clicked.connect(self.toggle_console_visibility)
        top_row.addWidget(self.btn_top_console)
        self.header_layout.addLayout(top_row)

        specs_row = QHBoxLayout()
        specs_row.setSpacing(8)
        self.specs_label = QLabel(
            f"<span style='color:{COLOR_CYAN}; font-weight:600;'>System:</span> Inspecting OS, CPU, RAM & GPU hardware..."
        )
        self.specs_label.setTextFormat(Qt.TextFormat.RichText)
        specs_row.addWidget(self.specs_label, stretch=1)

        self.stat_total = QLabel(f"Total: {len(MODULES_CONFIG)}")
        specs_row.addWidget(self.stat_total)

        self.stat_installed = QLabel("✔ 0 Installed")
        specs_row.addWidget(self.stat_installed)

        self.stat_partial = QLabel("⚠ 0 Partial")
        specs_row.addWidget(self.stat_partial)

        self.stat_available = QLabel("○ 0 Available")
        specs_row.addWidget(self.stat_available)
        self.header_layout.addLayout(specs_row)
        self.main_layout.addWidget(self.header_frame)

        # Row 1: Search + Category Filter Pills
        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Filter setups by name, command, or keyword...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.on_search_changed)
        filter_row.addWidget(self.search_input, stretch=2)

        cat_counts = Counter(m.get("category", "Other") for m in MODULES_CONFIG)
        self.filter_buttons: Dict[str, QPushButton] = {}
        for cat_key, display_label in [
            ("All", f"All ({len(MODULES_CONFIG)})"),
            ("Core Developer", f"Core Dev ({cat_counts.get('Core Developer', 0)})"),
            ("AI & Machine Learning", f"AI / ML ({cat_counts.get('AI & Machine Learning', 0)})"),
            ("System & Hardware", f"System / Hardware ({cat_counts.get('System & Hardware', 0)})"),
            ("Cloud & Productivity", f"Cloud / Productivity ({cat_counts.get('Cloud & Productivity', 0)})"),
        ]:
            btn = QPushButton(display_label)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, k=cat_key: self.on_category_selected(k))
            filter_row.addWidget(btn)
            self.filter_buttons[cat_key] = btn
        self.main_layout.addLayout(filter_row)

        # Row 2: Status Filter Pills (All / Installed / Running / Ready / Stopped / Partial / Available)
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.status_filter_lbl = QLabel("Status:")
        status_row.addWidget(self.status_filter_lbl)

        self._status_filter_meta = [
            ("all", "All", COLOR_ACCENT),
            ("installed", "✔ Installed", COLOR_GREEN),
            ("running", "▶ Running", "#34d399"),
            ("ready", "✦ Ready", "#38bdf8"),
            ("stopped", "⏸ Stopped", COLOR_CYAN),
            ("partial", "⚠ Partial", COLOR_YELLOW),
            ("available", "○ Available", COLOR_MUTED),
        ]
        for key, label, _accent in self._status_filter_meta:
            btn = QPushButton(label)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, k=key: self.on_status_filter_selected(k))
            status_row.addWidget(btn)
            self.status_filter_buttons[key] = btn
        status_row.addStretch()
        self.main_layout.addLayout(status_row)

        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setChildrenCollapsible(False)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(6, 6, 6, 6)
        self.grid_layout.setSpacing(14)
        self.grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self._current_col_count = 2
        for idx, mod in enumerate(MODULES_CONFIG):
            card = ModuleCardWidget(mod)
            card.action_triggered.connect(self.handle_module_action)
            if mod["id"] == "capture":
                card.set_capture_mode(self.capture_default_mode)
                card.capture_mode_changed.connect(self._on_capture_mode_changed)
            elif mod["id"] == "drawing":
                card.set_drawing_mode(self.drawing_default_mode)
                card.drawing_mode_changed.connect(self._on_drawing_mode_changed)
            self.module_cards[mod["id"]] = card
            self.grid_layout.addWidget(card, idx // self._current_col_count, idx % self._current_col_count)

        self.empty_filter_lbl = QLabel("No modules match the selected Category, Status, and Search filters.")
        self.empty_filter_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_filter_lbl.setVisible(False)
        self.grid_layout.addWidget(self.empty_filter_lbl, len(MODULES_CONFIG), 0, 1, 2)

        self.scroll_area.setWidget(self.grid_container)
        self.splitter.addWidget(self.scroll_area)

        self.console_widget = QWidget()
        self.console_layout = QVBoxLayout(self.console_widget)
        self.console_layout.setContentsMargins(0, 4, 0, 0)
        self.console_layout.setSpacing(6)

        console_header = QHBoxLayout()
        console_header.setSpacing(8)
        self.term_title_lbl = QLabel("💻 Live Execution Console")
        console_header.addWidget(self.term_title_lbl)

        self.execution_status_lbl = QLabel("● Ready")
        self.execution_status_lbl.setStyleSheet(f"font-size: 11px; color: {COLOR_GREEN}; font-weight: 600; background: transparent;")
        console_header.addWidget(self.execution_status_lbl)
        console_header.addStretch()

        self.btn_stop = QPushButton("⏹ Stop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.clicked.connect(self.stop_current_process)
        console_header.addWidget(self.btn_stop)

        self.btn_clear_console = QPushButton("🧹 Clear")
        self.btn_clear_console.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_clear_console.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_console.clicked.connect(self.clear_console)
        console_header.addWidget(self.btn_clear_console)

        self.btn_copy_console = QPushButton("📋 Copy Log")
        self.btn_copy_console.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_copy_console.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy_console.clicked.connect(self.copy_console_output)
        console_header.addWidget(self.btn_copy_console)

        self.btn_toggle_console = QPushButton("⤢ Expand")
        self.btn_toggle_console.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_toggle_console.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_console.setToolTip("Expand or Collapse Terminal Height at Bottom")
        self.btn_toggle_console.clicked.connect(self.toggle_console_expand)
        console_header.addWidget(self.btn_toggle_console)

        self.btn_hide_console = QPushButton("✕ Hide")
        self.btn_hide_console.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_hide_console.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_hide_console.setToolTip("Hide Terminal Panel (re-open anytime from top Terminal button)")
        self.btn_hide_console.clicked.connect(self.toggle_console_visibility)
        console_header.addWidget(self.btn_hide_console)
        self.console_layout.addLayout(console_header)

        self.console_output = QTextEdit()
        self.console_output.setReadOnly(True)
        self.console_output.document().setMaximumBlockCount(5000)
        self.console_output.setPlaceholderText("Live shell output (installations, uninstalls, status diagnostics) will stream here in real time...")
        self.console_layout.addWidget(self.console_output)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.terminal_input = QLineEdit()
        self.terminal_input.setPlaceholderText("Type command or response to send to running script (stdin)...")
        self.terminal_input.returnPressed.connect(self.send_terminal_input)
        input_row.addWidget(self.terminal_input)

        self.btn_send_input = QPushButton("Send Input")
        self.btn_send_input.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_send_input.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_send_input.clicked.connect(self.send_terminal_input)
        input_row.addWidget(self.btn_send_input)
        self.console_layout.addLayout(input_row)

        self.splitter.addWidget(self.console_widget)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 1)
        if self.console_expanded:
            self.splitter.setSizes([320, 440])
            self.btn_toggle_console.setText("⤡ Collapse")
        else:
            self.splitter.setSizes([610, self.compact_console_size])
            self.btn_toggle_console.setText("⤢ Expand")
        self.console_widget.setVisible(self.console_visible)
        self.main_layout.addWidget(self.splitter)

        for btn in self.findChildren(QPushButton):
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def apply_styles(self) -> None:
        """Apply theme stylesheet and refresh responsive sizes at current zoom scale."""
        self.setStyleSheet(ModernStyleSheet.build_style(self.zoom_scale))
        self._apply_zoom_to_chrome()

    def _apply_zoom_to_chrome(self) -> None:
        """Update header widgets, filter pills, console chrome, and all cards to match zoom_scale."""
        s = self.zoom_scale
        self.main_layout.setContentsMargins(round(12 * s), round(10 * s), round(12 * s), round(10 * s))
        self.main_layout.setSpacing(round(8 * s))
        self.header_layout.setContentsMargins(round(12 * s), round(8 * s), round(12 * s), round(8 * s))
        self.header_layout.setSpacing(round(6 * s))

        if self._icon_file.is_file():
            logo_px = round(30 * s)
            self.app_logo_lbl.setPixmap(QIcon(str(self._icon_file)).pixmap(logo_px, logo_px))
        else:
            self.app_logo_lbl.setStyleSheet(f"font-size: {round(20 * s)}px; color: #38bdf8; background: transparent;")

        self.app_title_lbl.setStyleSheet(
            f"font-size: {round(15.5 * s)}px; font-weight: 800; color: {COLOR_TEXT}; letter-spacing: -0.3px; background: transparent;"
        )
        self.app_subtitle_lbl.setStyleSheet(
            f"font-size: {round(11 * s)}px; color: {COLOR_CYAN}; font-weight: 500; background: transparent;"
        )

        f_top = round(11.5 * s)
        pv_top = round(6 * s)
        ph_top = round(10 * s)
        self.btn_run_doctor.setStyleSheet(f"""
            QPushButton {{
                background-color: #0284c7;
                color: #ffffff;
                font-weight: bold;
                font-size: {f_top}px;
                padding: {pv_top}px {round(14 * s)}px;
                border-radius: 6px;
                border: 1px solid #38bdf8;
                outline: none;
            }}
            QPushButton:hover {{ background-color: #0369a1; border-color: #7dd3fc; }}
            QPushButton:pressed {{ background-color: #075985; }}
        """)
        base_top_btn = f"""
            QPushButton {{
                background-color: rgba(255, 255, 255, 0.06);
                color: {COLOR_TEXT};
                font-size: {f_top}px;
                padding: {pv_top}px {ph_top}px;
                border: 1px solid {COLOR_BORDER};
                border-radius: 6px;
                outline: none;
            }}
            QPushButton:hover {{ background-color: rgba(255, 255, 255, 0.12); border-color: {COLOR_ACCENT}; }}
            QPushButton:pressed {{ background-color: rgba(255, 255, 255, 0.18); }}
            QPushButton:disabled {{ color: #475569; border-color: #1e293b; background-color: rgba(255, 255, 255, 0.02); }}
        """
        self.btn_refresh.setStyleSheet(base_top_btn)
        self.btn_update.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(16, 185, 129, 0.14);
                color: {COLOR_GREEN};
                font-size: {f_top}px;
                font-weight: 600;
                padding: {pv_top}px {ph_top}px;
                border: 1px solid rgba(16, 185, 129, 0.42);
                border-radius: 6px;
                outline: none;
            }}
            QPushButton:hover {{ background-color: rgba(16, 185, 129, 0.25); color: #ffffff; border-color: {COLOR_GREEN}; }}
            QPushButton:pressed {{ background-color: rgba(16, 185, 129, 0.32); }}
        """)
        self.btn_settings.setStyleSheet(base_top_btn)
        zoom_btn_style = f"""
            QPushButton {{
                background-color: rgba(255, 255, 255, 0.06);
                color: {COLOR_TEXT};
                font-size: {round(11.5 * s)}px;
                font-weight: 600;
                padding: {pv_top}px {round(8 * s)}px;
                border: 1px solid {COLOR_BORDER};
                border-radius: 6px;
                outline: none;
            }}
            QPushButton:hover {{ background-color: rgba(255, 255, 255, 0.14); border-color: {COLOR_CYAN}; }}
            QPushButton:disabled {{ color: #475569; border-color: #1e293b; background-color: rgba(255, 255, 255, 0.02); }}
        """
        self.btn_zoom_out.setStyleSheet(zoom_btn_style)
        self.btn_zoom_reset.setStyleSheet(zoom_btn_style)
        self.btn_zoom_in.setStyleSheet(zoom_btn_style)
        self.btn_zoom_reset.setText(f"{round(s * 100)}%")
        self.btn_zoom_out.setEnabled(s > ZOOM_MIN + 1e-6)
        self.btn_zoom_in.setEnabled(s < ZOOM_MAX - 1e-6)
        self._update_top_console_btn_style()

        f_stat = round(11 * s)
        spv = round(4 * s)
        sph = round(8 * s)
        self.specs_label.setStyleSheet(
            f"font-size: {f_stat}px; color: #94a3b8; background-color: rgba(255, 255, 255, 0.04); padding: {spv}px {round(10 * s)}px; border-radius: 6px; border: 1px solid rgba(255, 255, 255, 0.08);"
        )
        self.stat_total.setStyleSheet(
            f"font-size: {f_stat}px; font-weight: 600; color: {COLOR_TEXT}; background-color: rgba(255, 255, 255, 0.04); padding: {spv}px {sph}px; border-radius: 6px; border: 1px solid rgba(255, 255, 255, 0.08);"
        )
        self.stat_installed.setStyleSheet(
            f"font-size: {f_stat}px; font-weight: bold; color: {COLOR_GREEN}; background-color: rgba(16, 185, 129, 0.15); padding: {spv}px {sph}px; border-radius: 6px; border: 1px solid rgba(16, 185, 129, 0.3);"
        )
        self.stat_partial.setStyleSheet(
            f"font-size: {f_stat}px; font-weight: bold; color: {COLOR_YELLOW}; background-color: rgba(245, 158, 11, 0.15); padding: {spv}px {sph}px; border-radius: 6px; border: 1px solid rgba(245, 158, 11, 0.3);"
        )
        self.stat_available.setStyleSheet(
            f"font-size: {f_stat}px; font-weight: 600; color: {COLOR_MUTED}; background-color: rgba(255, 255, 255, 0.04); padding: {spv}px {sph}px; border-radius: 6px; border: 1px solid rgba(255, 255, 255, 0.08);"
        )

        self.status_filter_lbl.setStyleSheet(
            f"font-size: {round(11.5 * s)}px; font-weight: 700; color: {COLOR_MUTED}; background: transparent; padding-right: 2px;"
        )
        self.empty_filter_lbl.setStyleSheet(
            f"font-size: {round(14 * s)}px; color: {COLOR_MUTED}; padding: {round(32 * s)}px; background: transparent;"
        )
        self._update_category_filter_styles()
        self._update_status_filter_styles()
        self._fit_pill_widths()

        # Console Chrome Scaling
        self.term_title_lbl.setStyleSheet(f"font-weight: bold; font-size: {round(13 * s)}px; color: {COLOR_TEXT}; background: transparent;")
        self.execution_status_lbl.setStyleSheet(f"font-size: {round(11 * s)}px; color: {COLOR_GREEN}; font-weight: 600; background: transparent;")
        cpv = round(4 * s)
        cph = round(10 * s)
        cf = round(11 * s)
        self.btn_stop.setStyleSheet(f"""
            QPushButton {{ background-color: rgba(244, 63, 94, 0.15); border: 1px solid rgba(244, 63, 94, 0.4); color: #fb7185; padding: {cpv}px {cph}px; font-size: {cf}px; border-radius: 5px; outline: none; }}
            QPushButton:enabled:hover {{ background-color: rgba(244, 63, 94, 0.3); border-color: {COLOR_RED}; color: white; }}
            QPushButton:disabled {{ color: #64748b; border-color: #334155; background-color: transparent; }}
        """)
        c_neutral = (
            f"QPushButton {{ background-color: rgba(255, 255, 255, 0.05); border: 1px solid {COLOR_BORDER}; color: {COLOR_MUTED}; padding: {cpv}px {cph}px; font-size: {cf}px; border-radius: 5px; outline: none; }} "
            f"QPushButton:hover {{ color: {COLOR_TEXT}; background-color: rgba(255, 255, 255, 0.1); border-color: {COLOR_ACCENT}; }}"
        )
        self.btn_clear_console.setStyleSheet(c_neutral)
        self.btn_copy_console.setStyleSheet(c_neutral)
        self.btn_hide_console.setStyleSheet(c_neutral)
        self.btn_toggle_console.setStyleSheet(
            f"QPushButton {{ background-color: rgba(6, 182, 212, 0.10); border: 1px solid rgba(6, 182, 212, 0.45); color: {COLOR_CYAN}; padding: {cpv}px {cph}px; font-size: {cf}px; font-weight: 600; border-radius: 5px; outline: none; }} "
            f"QPushButton:hover {{ background-color: rgba(6, 182, 212, 0.22); border-color: {COLOR_CYAN}; color: #ffffff; }}"
        )
        self.btn_send_input.setStyleSheet(
            f"QPushButton {{ background-color: {COLOR_ACCENT}; border: 1px solid {COLOR_ACCENT}; color: white; font-weight: 600; font-size: {round(12 * s)}px; padding: {round(6 * s)}px {round(14 * s)}px; border-radius: 6px; outline: none; }} "
            f"QPushButton:hover {{ background-color: {COLOR_ACCENT_HOVER}; }}"
        )

        self.grid_layout.setSpacing(round(14 * s))
        for card in self.module_cards.values():
            card.apply_zoom(s)
        self.grid_layout.invalidate()
        self.grid_container.updateGeometry()

    def _update_top_console_btn_style(self) -> None:
        s = self.zoom_scale
        f_top = round(11.5 * s)
        pv = round(6 * s)
        ph = round(10 * s)
        if self.console_visible:
            self.btn_top_console.setText("💻 Hide Terminal")
            self.btn_top_console.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(6, 182, 212, 0.14);
                    color: {COLOR_CYAN};
                    font-size: {f_top}px;
                    font-weight: 600;
                    padding: {pv}px {ph}px;
                    border: 1px solid rgba(6, 182, 212, 0.45);
                    border-radius: 6px;
                    outline: none;
                }}
                QPushButton:hover {{ background-color: rgba(6, 182, 212, 0.25); color: #ffffff; border-color: {COLOR_CYAN}; }}
            """)
        else:
            self.btn_top_console.setText("💻 Show Terminal")
            self.btn_top_console.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(255, 255, 255, 0.06);
                    color: {COLOR_MUTED};
                    font-size: {f_top}px;
                    padding: {pv}px {ph}px;
                    border: 1px solid {COLOR_BORDER};
                    border-radius: 6px;
                    outline: none;
                }}
                QPushButton:hover {{ color: {COLOR_TEXT}; background-color: rgba(255, 255, 255, 0.12); border-color: {COLOR_ACCENT}; }}
            """)

    def zoom_in(self) -> None:
        """Increase overall UI zoom factor cleanly above baseline minimum."""
        self.set_zoom(self.zoom_scale + ZOOM_STEP)

    def zoom_out(self) -> None:
        """Decrease UI zoom factor without going smaller than baseline minimum (100%)."""
        self.set_zoom(self.zoom_scale - ZOOM_STEP)

    def zoom_reset(self) -> None:
        """Restore UI zoom and window minimum size to the default 100% baseline."""
        self.set_zoom(ZOOM_MIN)

    def set_zoom(self, scale: float) -> None:
        """Scale internal UI elements cleanly without jumping or corrupting X11/Wayland window frames."""
        clamped = round(max(ZOOM_MIN, min(ZOOM_MAX, scale)), 1)
        if abs(clamped - self.zoom_scale) < 1e-6:
            return
        self.zoom_scale = clamped

        # Prevent partial/ghost X11 frame repaints while rescaling all widgets in place
        self.setUpdatesEnabled(False)
        try:
            self.apply_styles()
            self.reflow_grid(force=True)
        finally:
            self.setUpdatesEnabled(True)

        central = self.centralWidget()
        if central:
            central.updateGeometry()
            central.update()
        self.scroll_area.viewport().update()
        self.update()
        self._save_prefs()
        QTimer.singleShot(0, self._post_zoom_reflow)

    def _save_prefs(self) -> None:
        """Persist zoom level, console layout, and window maximize preference."""
        save_gui_prefs(
            {
                "zoom_scale": self.zoom_scale,
                "console_visible": self.console_visible,
                "console_expanded": self.console_expanded,
                "compact_console_size": self.compact_console_size,
                "is_maximized": self.isMaximized(),
                "capture_default_mode": self.capture_default_mode,
                "drawing_default_mode": self.drawing_default_mode,
            },
            self._prefs_path,
        )

    def _on_capture_mode_changed(self, mode: str) -> None:
        """Persist Setup-Capture Video (SSR) vs Screenshot (Flameshot) checkbox immediately."""
        self.capture_default_mode = "video" if mode == "video" else "screenshot"
        self._save_prefs()

    def _on_drawing_mode_changed(self, mode: str) -> None:
        """Persist Setup-Drawing KolourPaint vs Xournal++ checkbox immediately."""
        self.drawing_default_mode = "kolourpaint" if mode == "kolourpaint" else "xournalpp"
        self._save_prefs()

    def _post_zoom_reflow(self) -> None:
        if not self._closing:
            self.reflow_grid(force=True)
            self.grid_layout.activate()
            self.scroll_area.viewport().update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.reflow_grid()

    def reflow_grid(self, force: bool = False) -> None:
        """Dynamically adjust grid columns between 1 and 2 based on viewport width."""
        if not hasattr(self, "scroll_area") or not hasattr(self, "grid_layout"):
            return
        threshold = round(840 * self.zoom_scale)
        cols = 2 if self.scroll_area.width() >= threshold else 1
        if not force and self._current_col_count == cols:
            return
        self._current_col_count = cols
        self.relayout_cards()

    def relayout_cards(self) -> None:
        """Pack visible module cards into active grid without leaving holes."""
        if not hasattr(self, "grid_layout"):
            return
        cols = getattr(self, "_current_col_count", 2)
        visible_idx = 0
        for mod in MODULES_CONFIG:
            card = self.module_cards.get(mod["id"])
            if card:
                self.grid_layout.removeWidget(card)
                if not card.isHidden():
                    self.grid_layout.addWidget(card, visible_idx // cols, visible_idx % cols)
                    visible_idx += 1
        if hasattr(self, "empty_filter_lbl"):
            self.grid_layout.removeWidget(self.empty_filter_lbl)
            self.empty_filter_lbl.setVisible(visible_idx == 0)
            if visible_idx == 0:
                self.grid_layout.addWidget(self.empty_filter_lbl, 0, 0, 1, max(1, cols))

    def toggle_console_visibility(self) -> None:
        """Hide or show the bottom terminal panel while preserving its bottom dock position."""
        if not hasattr(self, "console_widget"):
            return
        if self.console_visible:
            if self.splitter:
                sizes = self.splitter.sizes()
                if len(sizes) == 2 and sizes[1] >= 120 and not self.console_expanded:
                    self.compact_console_size = sizes[1]
            self.console_widget.setVisible(False)
            self.console_visible = False
        else:
            self.console_widget.setVisible(True)
            self.console_visible = True
            if self.splitter:
                sizes = self.splitter.sizes()
                total = max(500, sum(sizes))
                target = round(total * 0.60) if self.console_expanded else max(170, self.compact_console_size)
                self.splitter.setSizes([max(220, total - target), target])
        self._update_top_console_btn_style()
        self._save_prefs()

    def toggle_console_expand(self) -> None:
        """Expand or collapse the bottom terminal vertically without moving it from the bottom."""
        if not self.splitter:
            return
        if not self.console_visible:
            self.console_widget.setVisible(True)
            self.console_visible = True
            self._update_top_console_btn_style()

        sizes = self.splitter.sizes()
        total = max(540, sum(sizes))
        if not self.console_expanded:
            if len(sizes) == 2 and 120 <= sizes[1] <= int(total * 0.45):
                self.compact_console_size = sizes[1]
            expanded_h = max(320, int(total * 0.62))
            self.splitter.setSizes([max(180, total - expanded_h), expanded_h])
            self.console_expanded = True
            self.btn_toggle_console.setText("⤡ Collapse")
        else:
            compact_h = max(170, min(self.compact_console_size, int(total * 0.38)))
            self.splitter.setSizes([max(280, total - compact_h), compact_h])
            self.console_expanded = False
            self.btn_toggle_console.setText("⤢ Expand")
        self.console_collapsed = False
        self._save_prefs()

    def toggle_console(self) -> None:
        """Backward-compatible alias toggling bottom terminal visibility."""
        self.toggle_console_visibility()

    def ensure_console_expanded(self) -> None:
        """Show and open the bottom terminal drawer before streaming command output."""
        if hasattr(self, "console_widget") and not self.console_visible:
            self.console_widget.setVisible(True)
            self.console_visible = True
            self._update_top_console_btn_style()
        if not self.splitter:
            return
        sizes = self.splitter.sizes()
        if len(sizes) == 2 and sizes[1] < 160:
            total = max(520, sum(sizes))
            target = max(190, self.compact_console_size)
            self.splitter.setSizes([max(280, total - target), target])
            self.console_expanded = False
            self.console_collapsed = False
            self.btn_toggle_console.setText("⤢ Expand")

    def on_search_changed(self, text: str) -> None:
        self.search_query = text.strip().lower()
        self.apply_card_filters()

    def _update_category_filter_styles(self) -> None:
        s = self.zoom_scale
        f_sz = round(12 * s)
        pv = round(6 * s)
        ph = round(12 * s)
        for cat, btn in self.filter_buttons.items():
            if cat == self.current_filter_category:
                btn.setStyleSheet(f"background-color: {COLOR_ACCENT}; color: white; font-weight: bold; font-size: {f_sz}px; border-radius: 6px; padding: {pv}px {ph}px; border: 1px solid {COLOR_ACCENT}; outline: none;")
            else:
                btn.setStyleSheet(f"background-color: {COLOR_CARD}; color: {COLOR_TEXT}; font-size: {f_sz}px; border-radius: 6px; padding: {pv}px {ph}px; border: 1px solid {COLOR_BORDER}; outline: none;")

    def _update_status_filter_styles(self) -> None:
        s = self.zoom_scale
        f_sz = round(11.5 * s)
        pv = round(4 * s)
        ph = round(10 * s)
        for key, _label, accent in self._status_filter_meta:
            btn = self.status_filter_buttons.get(key)
            if not btn:
                continue
            if key == self.current_status_filter:
                btn.setStyleSheet(
                    f"background-color: {accent}; color: #0f172a; font-weight: 800; font-size: {f_sz}px; border-radius: 11px; padding: {pv}px {ph}px; border: 1px solid {accent}; outline: none;"
                )
            else:
                btn.setStyleSheet(
                    f"background-color: rgba(255, 255, 255, 0.05); color: {COLOR_MUTED}; font-weight: 600; font-size: {f_sz}px; border-radius: 11px; padding: {pv}px {ph}px; border: 1px solid {COLOR_BORDER}; outline: none;"
                )

    def on_category_selected(self, category: str) -> None:
        self.current_filter_category = category
        self._update_category_filter_styles()
        self.apply_card_filters()

    def on_status_filter_selected(self, status_key: str) -> None:
        """Select active runtime/installation status filter pill and re-filter grid."""
        self.current_status_filter = status_key
        self._update_status_filter_styles()
        self._fit_pill_widths()
        self.apply_card_filters()

    @staticmethod
    def _matches_status_filter(card: ModuleCardWidget, mod: Dict[str, Any], status_key: str) -> bool:
        """Evaluate whether a card satisfies the selected runtime/installation status filter."""
        if status_key == "all":
            return True
        st = card.status
        is_doctor = mod.get("id") == "doctor"
        has_service = bool(mod.get("stop_cmd"))
        if status_key == "installed":
            return st in (STATUS_INSTALLED, STATUS_STOPPED)
        if status_key == "running":
            return st == STATUS_INSTALLED and has_service
        if status_key == "ready":
            return is_doctor or (st == STATUS_INSTALLED and not has_service)
        if status_key == "stopped":
            return st == STATUS_STOPPED
        if status_key == "partial":
            return st == STATUS_PARTIAL
        if status_key == "available":
            return (not is_doctor) and st not in (STATUS_INSTALLED, STATUS_STOPPED, STATUS_PARTIAL)
        return True

    def apply_card_filters(self) -> None:
        """Show cards matching active category pill, status pill, and search query string."""
        for mod in MODULES_CONFIG:
            card = self.module_cards.get(mod["id"])
            if not card:
                continue
            matches_cat = (self.current_filter_category == "All") or (mod["category"] == self.current_filter_category)
            matches_status = self._matches_status_filter(card, mod, self.current_status_filter)
            matches_search = True
            if self.search_query:
                haystack = f"{mod['title']} {mod['tagline']} {mod['description']} {' '.join(mod['tags'])} {card.status_text} {card.status}".lower()
                matches_search = self.search_query in haystack
            card.setVisible(matches_cat and matches_status and matches_search)
        self.relayout_cards()

    def start_sysinfo_scan(self) -> None:
        if self._closing or self._is_worker_running(self._sysinfo_worker):
            return
        worker = SysInfoWorker(self)
        worker.info_ready.connect(self._on_sysinfo_ready)
        worker.finished.connect(self._clear_sysinfo_worker)
        worker.finished.connect(worker.deleteLater)
        self._sysinfo_worker = worker
        worker.start()

    def _clear_sysinfo_worker(self) -> None:
        self._sysinfo_worker = None

    def _on_sysinfo_ready(self, sys_info: Dict[str, str]) -> None:
        os_clean = html.escape(sys_info.get("os", "Linux").replace("GNU/Linux", "").replace("Linux", "").strip())
        cpu_clean = re.sub(r"\(R\)|\(TM\)|CPU|@.*", "", sys_info.get("cpu", "CPU")).strip()
        cpu_clean = html.escape(re.sub(r"\s+", " ", cpu_clean))
        gpu_clean = html.escape(
            sys_info.get("gpu", "None detected").replace("NVIDIA GeForce", "NVIDIA").replace("Intel(R) UHD Graphics", "Intel UHD").strip()
        )
        init_clean = html.escape(sys_info.get("init", "Unknown").split("/")[0].strip())
        ram_clean = html.escape(sys_info.get("ram", "0 GB"))
        self.specs_label.setText(
            f"<span style='color:{COLOR_CYAN}; font-weight:600;'>OS:</span> {os_clean} ({init_clean}) &nbsp;•&nbsp; "
            f"<span style='color:{COLOR_CYAN}; font-weight:600;'>CPU:</span> {cpu_clean} &nbsp;•&nbsp; "
            f"<span style='color:{COLOR_CYAN}; font-weight:600;'>RAM:</span> {ram_clean} &nbsp;•&nbsp; "
            f"<span style='color:{COLOR_CYAN}; font-weight:600;'>GPU:</span> {gpu_clean}"
        )

    def refresh_all_statuses(self) -> None:
        """Run StatusAuditWorker across all modules asynchronously."""
        if self._closing or self._is_worker_running(self._audit_worker):
            return
        self.btn_refresh.setEnabled(False)
        self.btn_refresh.setText("⟳ Scanning...")
        worker = StatusAuditWorker(MODULES_CONFIG, self)
        worker.module_checked.connect(self._on_module_checked)
        worker.audit_finished.connect(self._on_audit_finished)
        worker.finished.connect(self._clear_audit_worker)
        worker.finished.connect(worker.deleteLater)
        self._audit_worker = worker
        worker.start()

    def _clear_audit_worker(self) -> None:
        self._audit_worker = None
        self.btn_refresh.setEnabled(True)
        self.btn_refresh.setText("⟳ Refresh")

    def _on_module_checked(self, module_id: str, status: str, detail: str) -> None:
        card = self.module_cards.get(module_id)
        if card:
            card.update_status(status, detail)
            if self.current_status_filter != "all":
                self.apply_card_filters()

    def _refresh_status_counts(self) -> None:
        """Recompute header stat pills and status filter pill counters across all modules."""
        installed_count = sum(1 for c in self.module_cards.values() if c.status in (STATUS_INSTALLED, STATUS_STOPPED))
        partial_count = sum(1 for c in self.module_cards.values() if c.status == STATUS_PARTIAL)
        available_count = sum(1 for c in self.module_cards.values() if c.status not in (STATUS_INSTALLED, STATUS_STOPPED, STATUS_PARTIAL))

        self.stat_total.setText(f"Total: {len(MODULES_CONFIG)}")
        self.stat_installed.setText(f"✔ {installed_count} Installed")
        self.stat_partial.setText(f"⚠ {partial_count} Partial")
        self.stat_available.setText(f"○ {available_count} Available")
        for lbl in (self.stat_total, self.stat_installed, self.stat_partial, self.stat_available):
            lbl.adjustSize()
            lbl.updateGeometry()

        for key, base_label, _accent in self._status_filter_meta:
            btn = self.status_filter_buttons.get(key)
            if not btn:
                continue
            count = sum(
                1
                for mod in MODULES_CONFIG
                if (c := self.module_cards.get(mod["id"])) and self._matches_status_filter(c, mod, key)
            )
            btn.setText(f"{base_label} ({count})")
        self._fit_pill_widths()

    def _fit_pill_widths(self) -> None:
        """Ensure header stat pills and filter buttons never truncate after dynamic text/zoom updates."""
        s = self.zoom_scale
        for lbl in (self.stat_total, self.stat_installed, self.stat_partial, self.stat_available):
            lbl.setMinimumWidth(lbl.fontMetrics().horizontalAdvance(lbl.text()) + round(20 * s))
            lbl.adjustSize()
        for btn in self.status_filter_buttons.values():
            btn.setMinimumWidth(btn.fontMetrics().horizontalAdvance(btn.text()) + round(24 * s))
            btn.adjustSize()
        for btn in self.filter_buttons.values():
            btn.setMinimumWidth(btn.fontMetrics().horizontalAdvance(btn.text()) + round(28 * s))
            btn.adjustSize()

    def _on_audit_finished(self, installed_count: int, partial_count: int, available_count: int) -> None:
        self._refresh_status_counts()
        self.apply_card_filters()

    def refresh_single_status(self, module_id: str) -> None:
        card = self.module_cards.get(module_id)
        if not card:
            return
        check_fn = card.module.get("check_func")
        if check_fn:
            status, detail = check_fn()
            card.update_status(status, detail)

        self._refresh_status_counts()
        self.apply_card_filters()

    def execute_shell_command(self, cmd_args: List[str], working_dir: Path, module_id: Optional[str] = None) -> None:
        """Spawn QProcess asynchronously and stream formatted ANSI output into the console."""
        if self.current_process and self.current_process.state() == QProcess.ProcessState.Running:
            QMessageBox.warning(
                self,
                "Process Already Running",
                "Another task is currently running in the console. Please wait for it to complete or click 'Stop'.",
            )
            return

        self.ensure_console_expanded()
        self.active_module_id = module_id
        cmd_str = " ".join(shlex.quote(arg) for arg in cmd_args)
        self.append_console_html(f"<br><b style='color:{COLOR_CYAN}'>[EXEC]</b> <span style='color:{COLOR_TEXT}'>{html.escape(cmd_str)}</span><br>")
        self.execution_status_lbl.setText(f"Running: {cmd_args[0]}...")
        self.execution_status_lbl.setStyleSheet(f"color: {COLOR_YELLOW}; font-weight: bold; background: transparent;")
        self.btn_stop.setEnabled(True)

        proc = QProcess(self)
        proc.setWorkingDirectory(str(working_dir))
        env = QtCore.QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        env.insert("FORCE_COLOR", "1")
        env.insert("TERM", "xterm-256color")
        proc.setProcessEnvironment(env)
        proc.readyReadStandardOutput.connect(self.on_process_stdout)
        proc.readyReadStandardError.connect(self.on_process_stderr)
        proc.errorOccurred.connect(self.on_process_error)
        proc.finished.connect(self.on_process_finished)
        self.current_process = proc
        proc.start(cmd_args[0], cmd_args[1:])

    def on_process_stdout(self) -> None:
        if self.current_process:
            data = bytes(self.current_process.readAllStandardOutput().data()).decode("utf-8", errors="replace")
            self.append_console_html(ANSIColorConverter.to_html(data))

    def on_process_stderr(self) -> None:
        if self.current_process:
            data = bytes(self.current_process.readAllStandardError().data()).decode("utf-8", errors="replace")
            self.append_console_html(ANSIColorConverter.to_html(data))

    def on_process_error(self, error) -> None:
        err_msg = self.current_process.errorString() if self.current_process else str(error)
        self.append_console_html(f"<br><b style='color:{COLOR_RED}'>[PROCESS ERROR] {html.escape(err_msg)}</b><br>")
        if error == QProcess.ProcessError.FailedToStart:
            self.btn_stop.setEnabled(False)
            self.execution_status_lbl.setText("Failed to Start Process")
            self.execution_status_lbl.setStyleSheet(f"color: {COLOR_RED}; font-weight: bold; background: transparent;")
            self.current_process = None
            self.active_module_id = None

    def on_process_finished(self, exit_code: int, exit_status) -> None:
        self.btn_stop.setEnabled(False)
        if exit_code == 0 and exit_status == QProcess.ExitStatus.NormalExit:
            self.execution_status_lbl.setText("Completed Successfully (exit code 0)")
            self.execution_status_lbl.setStyleSheet(f"color: {COLOR_GREEN}; font-weight: bold; background: transparent;")
            self.append_console_html(f"<br><b style='color:{COLOR_GREEN}'>[SUCCESS] Process completed with code 0</b><br>")
        else:
            self.execution_status_lbl.setText(f"Terminated with Exit Code {exit_code}")
            self.execution_status_lbl.setStyleSheet(f"color: {COLOR_RED}; font-weight: bold; background: transparent;")
            self.append_console_html(f"<br><b style='color:{COLOR_RED}'>[ERROR] Process exited with status code {exit_code}</b><br>")

        if self.active_module_id == "__suite_update__":
            new_ver = load_suite_version()
            self.setWindowTitle(f"Debian Dev Suite Manager ({new_ver})")
            self.app_title_lbl.setText(f"Debian Dev Suite Manager ({new_ver})")
            self.refresh_all_statuses()
        elif self.active_module_id:
            self.refresh_single_status(self.active_module_id)
        else:
            self.refresh_all_statuses()
        self.current_process = None
        self.active_module_id = None

    def stop_current_process(self) -> None:
        proc = self.current_process
        if proc and proc.state() == QProcess.ProcessState.Running:
            reply = QMessageBox.question(
                self,
                "Terminate Process",
                "Are you sure you want to stop the currently executing process?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes and proc.state() == QProcess.ProcessState.Running:
                proc.terminate()
                QTimer.singleShot(1500, lambda p=proc: p.kill() if p and p.state() == QProcess.ProcessState.Running else None)
                self.append_console_html(f"<br><b style='color:{COLOR_RED}'>[STOPPED] Terminate signal sent by user.</b><br>")

    def send_terminal_input(self) -> None:
        text = self.terminal_input.text()
        if self.current_process and self.current_process.state() == QProcess.ProcessState.Running:
            self.current_process.write((text + "\n").encode("utf-8"))
            echo = html.escape(text) if text else "&lt;enter&gt;"
            self.append_console_html(f"<span style='color:{COLOR_MUTED}'>&gt; {echo}</span><br>")
            self.terminal_input.clear()
        else:
            QMessageBox.information(self, "No Active Process", "No process is currently awaiting input in the terminal.", QMessageBox.StandardButton.Ok)

    def append_console_html(self, html_content: str) -> None:
        cursor = self.console_output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(f"<span style='white-space:pre-wrap'>{html_content.replace(chr(10), '<br>')}</span>")
        if self.auto_scroll_enabled:
            self.console_output.moveCursor(QTextCursor.MoveOperation.End)

    def clear_console(self) -> None:
        self.console_output.clear()
        self.execution_status_lbl.setText("Ready")
        self.execution_status_lbl.setStyleSheet(f"color: {COLOR_MUTED}; background: transparent;")

    def copy_console_output(self) -> None:
        QApplication.clipboard().setText(self.console_output.toPlainText())
        QMessageBox.information(self, "Copied", "Console output copied to clipboard.", QMessageBox.StandardButton.Ok)

    def handle_module_action(self, module_id: str, action: str) -> None:
        """Dispatch button actions (status/install/uninstall/launch/stop/info)."""
        card = self.module_cards.get(module_id)
        if not card:
            return
        mod = card.module
        if action == "status":
            cmd = mod.get("status_cmd")
            if cmd:
                self.execute_shell_command(cmd, REPO_ROOT, module_id)
            else:
                self.refresh_single_status(module_id)
        elif action == "install":
            self.trigger_install(mod)
        elif action == "uninstall":
            self.trigger_uninstall(mod)
        elif action == "launch":
            self.trigger_launch(mod)
        elif action == "stop":
            self.trigger_stop(mod)
        elif action == "info":
            self.show_module_info_dialog(mod)

    def _wrap_privileged_cmd(self, cmd: List[str], module: Dict[str, Any], default_flag: str) -> List[str]:
        if module.get("requires_root") and os.geteuid() != 0:
            if shutil.which("pkexec"):
                return ["pkexec", "bash", str(REPO_ROOT / module["script_rel"])] + (cmd[1:] if len(cmd) > 1 else [default_flag])
            return ["sudo"] + cmd
        return cmd

    def trigger_install(self, module: Dict[str, Any]) -> None:
        cmd = module.get("install_cmd")
        if not cmd:
            QMessageBox.information(self, "Info", f"No automated install command defined for {module['title']}.", QMessageBox.StandardButton.Ok)
            return
        wrapped = self._wrap_privileged_cmd(cmd, module, "--install")
        reply = QMessageBox.question(
            self,
            f"Install {module['title']}",
            f"Do you want to proceed with installing <b>{html.escape(module['title'])}</b>?<br><br><code>{html.escape(' '.join(shlex.quote(a) for a in wrapped))}</code>",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.execute_shell_command(wrapped, REPO_ROOT, module["id"])

    def trigger_uninstall(self, module: Dict[str, Any]) -> None:
        cmd = module.get("uninstall_cmd")
        if not cmd:
            QMessageBox.information(self, "Info", f"No uninstaller available for {module['title']}.", QMessageBox.StandardButton.Ok)
            return
        wrapped = self._wrap_privileged_cmd(cmd, module, "--uninstall")
        reply = QMessageBox.warning(
            self,
            f"Uninstall {module['title']}",
            f"Are you sure you want to clean uninstall <b>{html.escape(module['title'])}</b>?<br><br>Command: <code>{html.escape(' '.join(shlex.quote(a) for a in wrapped))}</code>",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.execute_shell_command(wrapped, REPO_ROOT, module["id"])

    @staticmethod
    def find_terminal_emulator() -> Optional[str]:
        for term in (
            "x-terminal-emulator", "xfce4-terminal", "gnome-terminal", "konsole",
            "mate-terminal", "alacritty", "kitty", "tilix", "urxvt", "lxterminal", "xterm",
        ):
            if shutil.which(term):
                return term
        return None

    def trigger_launch(self, module: Dict[str, Any]) -> None:
        card = self.module_cards.get(module["id"])
        is_stopped = card and card.status in (STATUS_STOPPED, STATUS_PARTIAL)
        start_cmd = module.get("start_cmd")
        launch_type = module.get("launch_type")
        launch_url = module.get("launch_url")
        launch_cmd = module.get("launch_cmd")

        if start_cmd and is_stopped:
            self.ensure_console_expanded()
            self.append_console_html(f"<b style='color:{COLOR_CYAN}'>[START]</b> Starting service for {html.escape(module['title'])}...<br>")
            self.execute_shell_command(start_cmd, REPO_ROOT, module["id"])
            if launch_type == "browser" and launch_url:
                QTimer.singleShot(2500, lambda u=launch_url: webbrowser.open(u))
            return

        if launch_type == "browser" and launch_url:
            webbrowser.open(launch_url)
            safe_url = html.escape(launch_url, quote=True)
            self.append_console_html(f"<b style='color:{COLOR_CYAN}'>[LAUNCH]</b> Opened web interface: <a href='{safe_url}' style='color:{COLOR_CYAN}'>{safe_url}</a><br>")
            return

        if launch_type == "gui" and launch_cmd:
            if module["id"] == "capture":
                mode = card.get_capture_mode() if card else self.capture_default_mode
                if mode == "video":
                    if not shutil.which("simplescreenrecorder"):
                        QMessageBox.warning(
                            self,
                            "SimpleScreenRecorder Not Installed",
                            "SimpleScreenRecorder is not installed yet.\nClick 'Complete Install' on Setup-Capture first.",
                        )
                        return
                    launch_cmd = "simplescreenrecorder"
                else:
                    launch_cmd = "flameshot gui"
            elif module["id"] == "drawing":
                mode = card.get_drawing_mode() if card else self.drawing_default_mode
                if mode == "kolourpaint":
                    if not shutil.which("kolourpaint"):
                        QMessageBox.warning(
                            self,
                            "KolourPaint Not Installed",
                            "KolourPaint is not installed yet.\nClick 'Install' on Setup-Drawing first.",
                        )
                        return
                    launch_cmd = "kolourpaint"
                else:
                    launch_cmd = "xournalpp"
            try:
                subprocess.Popen(shlex.split(launch_cmd), cwd=str(REPO_ROOT), start_new_session=True)
                self.append_console_html(f"<b style='color:{COLOR_CYAN}'>[LAUNCH]</b> Launched GUI application: {html.escape(launch_cmd)}<br>")
                return
            except Exception as exc:
                QMessageBox.critical(self, "Launch Error", f"Failed to launch GUI application: {exc}")
                return

        if launch_type == "terminal" and launch_cmd:
            term = self.find_terminal_emulator()
            bash_script = f"{launch_cmd}; exec bash"
            if term:
                try:
                    if term in ("gnome-terminal", "mate-terminal"):
                        subprocess.Popen([term, "--", "bash", "-c", bash_script], cwd=str(REPO_ROOT))
                    elif term == "konsole":
                        subprocess.Popen([term, "-e", "bash", "-c", bash_script], cwd=str(REPO_ROOT))
                    elif term == "xfce4-terminal":
                        subprocess.Popen([term, "--hold", "-e", f"bash -c {shlex.quote(bash_script)}"], cwd=str(REPO_ROOT))
                    else:
                        subprocess.Popen([term, "-e", f"bash -c {shlex.quote(bash_script)}"], cwd=str(REPO_ROOT))
                    self.append_console_html(f"<b style='color:{COLOR_CYAN}'>[LAUNCH]</b> Spawned {html.escape(launch_cmd)} in terminal ({html.escape(term)})<br>")
                    return
                except Exception as exc:
                    self.append_console_html(f"<b style='color:{COLOR_YELLOW}'>[WARN]</b> Terminal launch failed ({html.escape(str(exc))}), running in embedded console...<br>")
            self.ensure_console_expanded()
            self.execute_shell_command(["bash", "-c", launch_cmd], REPO_ROOT, module["id"])
            return

        if launch_type == "console" or (not launch_type and launch_cmd):
            self.ensure_console_expanded()
            cmd = ["bash", "-c", launch_cmd] if launch_cmd else module.get("status_cmd", ["echo", "Ready"])
            self.execute_shell_command(cmd, REPO_ROOT, module["id"])
            return

        status_cmd = module.get("status_cmd")
        if status_cmd:
            self.ensure_console_expanded()
            self.execute_shell_command(status_cmd, REPO_ROOT, module["id"])

    def trigger_stop(self, module: Dict[str, Any]) -> None:
        cmd = module.get("stop_cmd")
        if cmd:
            self.ensure_console_expanded()
            self.append_console_html(f"<b style='color:{COLOR_YELLOW}'>[STOP]</b> Stopping service for {module['title']}...<br>")
            self.execute_shell_command(cmd, REPO_ROOT, module["id"])

    def run_doctor_audit(self) -> None:
        doctor_script = REPO_ROOT / "doctor.sh"
        if not doctor_script.is_file():
            doctor_script = REPO_ROOT / "Setup-Doctor" / "doctor.sh"
        self.ensure_console_expanded()
        self.execute_shell_command(["bash", str(doctor_script)], REPO_ROOT)

    def run_suite_update(self) -> None:
        """Pull latest Debian Dev Suite updates cleanly (git pull --ff-only) into embedded console."""
        reply = QMessageBox.question(
            self,
            "Check & Update Debian Dev Suite",
            "Fetch and fast-forward pull the latest updates for Debian Dev Suite from git?\n\n"
            "• Runs cleanly via setup-manager.sh --update\n"
            "• Preserves your local settings and uncommitted notes/configs\n"
            "• Syncs .venv dependencies and desktop shortcuts automatically",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        manager_script = SCRIPT_DIR / "setup-manager.sh"
        self.ensure_console_expanded()
        self.execute_shell_command(["bash", str(manager_script), "--update"], REPO_ROOT, "__suite_update__")

    def show_module_info_dialog(self, module: Dict[str, Any]) -> None:
        card = self.module_cards.get(module["id"])
        status = card.status if card else STATUS_UNKNOWN
        status_text = card.status_text if card else "Unknown"
        dialog = ModuleDetailsDialog(module, status, status_text, self, zoom_scale=self.zoom_scale)
        dialog.action_requested.connect(self.handle_module_action)
        dialog.exec()

    def open_settings_dialog(self) -> None:
        """Open per-app Auto-Start vs Manual Start Settings dialog and apply pending changes."""
        dialog = SettingsDialog(self.module_cards, self, zoom_scale=self.zoom_scale)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.pending_commands:
            self.ensure_console_expanded()
            user_applied = 0
            root_cmds = []
            for item, cmd, desired in dialog.pending_commands:
                label = "AUTO-START" if desired == "ENABLED" else "MANUAL"
                if item.get("requires_root") and os.geteuid() != 0:
                    root_cmds.append((item, cmd, label))
                    continue
                try:
                    res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=10)
                    color = COLOR_GREEN if res.returncode == 0 else COLOR_RED
                    self.append_console_html(f"<b style='color:{color}'>[SETTINGS]</b> {html.escape(item['title'])} -> <b>{label}</b><br>")
                    if res.returncode == 0:
                        user_applied += 1
                    elif res.stderr.strip():
                        self.append_console_html(f"<span style='color:{COLOR_RED}'>{html.escape(res.stderr.strip())}</span><br>")
                except Exception as exc:
                    self.append_console_html(
                        f"<b style='color:{COLOR_RED}'>[SETTINGS ERROR]</b> {html.escape(item['title'])}: {html.escape(str(exc))}<br>"
                    )

            if root_cmds:
                labels_summary = ", ".join(f"{item['title']} -> {lbl}" for item, _, lbl in root_cmds)
                self.append_console_html(
                    f"<b style='color:{COLOR_CYAN}'>[SETTINGS]</b> Requesting root authorization for {html.escape(labels_summary)}...<br>"
                )
                if len(root_cmds) == 1:
                    item, cmd, _ = root_cmds[0]
                    self.execute_shell_command(cmd, REPO_ROOT, item["id"])
                else:
                    chained = " && ".join(
                        " ".join(shlex.quote(arg) for arg in cmd) for _, cmd, _ in root_cmds
                    )
                    self.execute_shell_command(["pkexec", "bash", "-c", chained], REPO_ROOT, root_cmds[0][0]["id"])

            if user_applied > 0 and not root_cmds:
                self.refresh_all_statuses()

    @staticmethod
    def _is_worker_running(worker: Optional[Any]) -> bool:
        """Safely check QThread.isRunning(), handling already-deleted C++ objects."""
        if not worker:
            return False
        try:
            return bool(worker.isRunning())
        except RuntimeError:
            return False

    @staticmethod
    def _stop_worker(worker: Optional[Any], request_interrupt: bool = False) -> None:
        """Safely stop and wait on a QThread even if Qt already deleted its C++ wrapper."""
        if not worker:
            return
        try:
            if worker.isRunning():
                if request_interrupt:
                    worker.requestInterruption()
                worker.wait(5000)
        except RuntimeError:
            pass

    def closeEvent(self, event) -> None:
        """Cleanly persist UI preferences and terminate active background threads/QProcess."""
        self._closing = True
        if self.splitter and self.console_visible and not self.console_expanded:
            sizes = self.splitter.sizes()
            if len(sizes) == 2 and sizes[1] >= 120:
                self.compact_console_size = sizes[1]
        self._save_prefs()
        self._stop_worker(self._audit_worker, request_interrupt=True)
        self._audit_worker = None
        self._stop_worker(self._sysinfo_worker, request_interrupt=False)
        self._sysinfo_worker = None
        if self.current_process:
            try:
                if self.current_process.state() == QProcess.ProcessState.Running:
                    self.current_process.terminate()
                    self.current_process.waitForFinished(1000)
            except RuntimeError:
                pass
        super().closeEvent(event)
