"""
Modal dialogs for Debian Dev Suite Manager:
  - ModuleDetailsDialog: Overview, CLI Reference, Third-Party Attribution, and README viewer.
  - SettingsDialog: Per-application Auto-Start vs Manual Start preference editor.
"""

import html
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from PySide6 import QtGui
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .autostart import AutostartManager
from .constants import (
    COLOR_ACCENT,
    COLOR_ACCENT_HOVER,
    COLOR_BG,
    COLOR_BORDER,
    COLOR_CARD,
    COLOR_CARD_HOVER,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_MUTED,
    COLOR_TEXT,
    COLOR_YELLOW,
    MODULE_BADGES,
    REPO_ROOT,
    SCRIPT_DIR,
    STATUS_INSTALLED,
    STATUS_NOT_INSTALLED,
    STATUS_PARTIAL,
    STATUS_STOPPED,
    USER_HOME,
    ModernStyleSheet,
    build_badge_stylesheet,
)
from .widgets import ModuleCardWidget


class ModuleDetailsDialog(QDialog):
    """Comprehensive module details modal with specifications, CLI commands, and attribution."""

    action_requested = Signal(str, str)  # (module_id, action)

    def __init__(self, module: Dict[str, Any], status: str, status_text: str, parent=None, zoom_scale: float = 1.0):
        super().__init__(parent)
        self.module = module
        self.status = status
        self.status_text = status_text
        self._zoom_scale = max(1.0, zoom_scale)
        self.setWindowTitle(f"Module Details — {module['title']}")
        self.resize(round(780 * self._zoom_scale), round(620 * self._zoom_scale))
        self.setMinimumSize(700, 520)
        self.setStyleSheet(ModernStyleSheet.build_style(self._zoom_scale))
        self.setup_ui()

    def setup_ui(self) -> None:
        """Construct the 4-tab modal layout (Overview, CLI, Third-Party, README)."""
        s = self._zoom_scale
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(round(22 * s), round(20 * s), round(22 * s), round(20 * s))
        root_layout.setSpacing(round(14 * s))

        header = QHBoxLayout()
        header.setSpacing(round(14 * s))
        badge_code, badge_color = MODULE_BADGES.get(self.module["id"], ("APP", "#38bdf8"))
        badge_lbl = QLabel(badge_code)
        badge_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_px = round(50 * s)
        badge_lbl.setFixedSize(badge_px, badge_px)
        badge_lbl.setStyleSheet(build_badge_stylesheet(badge_color, badge_code, scale=s, radius=11, border_px=2.0))
        header.addWidget(badge_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title_lbl = QLabel(f"{self.module['icon']} {self.module['title']}")
        title_lbl.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {COLOR_TEXT}; background: transparent;")
        title_col.addWidget(title_lbl)

        tagline_lbl = QLabel(self.module["tagline"])
        tagline_lbl.setStyleSheet(f"font-size: 13px; color: {COLOR_CYAN}; font-weight: 600; background: transparent;")
        title_col.addWidget(tagline_lbl)
        header.addLayout(title_col)
        header.addStretch()

        status_pill = QLabel(f" {self.status} ")
        if self.status == STATUS_INSTALLED:
            status_style = f"background-color: rgba(16, 185, 129, 0.2); color: {COLOR_GREEN}; border: 1px solid {COLOR_GREEN};"
        elif self.status == STATUS_STOPPED:
            status_style = f"background-color: rgba(6, 182, 212, 0.15); color: {COLOR_CYAN}; border: 1px solid {COLOR_CYAN};"
        elif self.status == STATUS_PARTIAL:
            status_style = f"background-color: rgba(245, 158, 11, 0.2); color: {COLOR_YELLOW}; border: 1px solid {COLOR_YELLOW};"
        else:
            status_style = f"background-color: rgba(148, 163, 184, 0.15); color: {COLOR_MUTED}; border: 1px solid {COLOR_BORDER};"
        status_pill.setStyleSheet(f"{status_style} padding: 5px 12px; border-radius: 12px; font-size: 11px; font-weight: bold;")
        header.addWidget(status_pill)
        root_layout.addLayout(header)

        tabs = QTabWidget()

        # Tab 1: Overview & Architecture
        tab_overview = QWidget()
        tab_ov_layout = QVBoxLayout(tab_overview)
        tab_ov_layout.setContentsMargins(14, 14, 14, 14)
        desc_box = QTextEdit()
        desc_box.setReadOnly(True)
        script_full = str(REPO_ROOT / self.module["script_rel"])
        root_req_text = "Required (APT packages / System configs)" if self.module.get("requires_root") else "None (User-space execution / Rootless)"

        launch_info = "N/A"
        if self.module.get("launch_url"):
            safe_url = html.escape(self.module["launch_url"], quote=True)
            launch_info = f"<a href='{safe_url}' style='color:{COLOR_CYAN}; font-weight:bold;'>{safe_url}</a>"
        elif self.module.get("launch_cmd"):
            launch_info = f"<code>{html.escape(self.module['launch_cmd'])}</code> ({html.escape(self.module.get('launch_type', 'CLI'))})"

        desc_box.setHtml(f"""
        <div style="font-size: 13.5px; line-height: 1.5; color: #f1f5f9;">
        <h3 style="color: {COLOR_TEXT}; margin-top: 0;">Overview</h3>
        <p>{html.escape(self.module['description'])}</p>
        <hr style="border: 0; border-top: 1px solid #334155; margin: 12px 0;">
        <table cellpadding="4" style="width: 100%; font-size: 12.5px;">
            <tr><td style="color: #94a3b8; width: 170px;"><b>Category:</b></td><td style="color: {COLOR_CYAN}; font-weight: 600;">{html.escape(self.module['category'])}</td></tr>
            <tr><td style="color: #94a3b8;"><b>Current State:</b></td><td style="color: #f8fafc;">{html.escape(self.status_text)}</td></tr>
            <tr><td style="color: #94a3b8;"><b>Installation Path:</b></td><td style="color: #38bdf8; font-family: monospace; font-weight: 600;">{html.escape(self.module.get('install_path', 'System / User Config'))}</td></tr>
            <tr><td style="color: #94a3b8;"><b>Module Script Path:</b></td><td><code>{html.escape(script_full)}</code></td></tr>
            <tr><td style="color: #94a3b8;"><b>Root Privileges:</b></td><td style="color: {'#fb7185' if self.module.get('requires_root') else '#34d399'}; font-weight: 600;">{html.escape(root_req_text)}</td></tr>
            <tr><td style="color: #94a3b8;"><b>Application Access:</b></td><td>{launch_info}</td></tr>
            <tr><td style="color: #94a3b8;"><b>Network Binding:</b></td><td style="color: #34d399; font-weight: 600;">127.0.0.1 (Strict Localhost Loopback Only)</td></tr>
            <tr><td style="color: #94a3b8;"><b>Telemetry Status:</b></td><td style="color: #34d399; font-weight: 600;">Absolute 0 Telemetry / Offline-First (No tracking/analytics)</td></tr>
            <tr><td style="color: #94a3b8;"><b>Init System Support:</b></td><td style="color: #38bdf8;">Dual Compatible (systemd & SysVinit / antiX / MX Linux)</td></tr>
        </table>
        </div>
        """)
        tab_ov_layout.addWidget(desc_box)
        tabs.addTab(tab_overview, "📋 Overview & Architecture")

        # Tab 2: CLI Commands & Controls
        tab_cli = QWidget()
        tab_cli_layout = QVBoxLayout(tab_cli)
        tab_cli_layout.setContentsMargins(14, 14, 14, 14)
        cli_box = QTextEdit()
        cli_box.setReadOnly(True)

        status_cmd_str = html.escape(" ".join(self.module.get("status_cmd") or ["N/A"]))
        install_cmd_str = html.escape(" ".join(self.module.get("install_cmd") or ["N/A"]))
        uninstall_cmd_str = html.escape(" ".join(self.module.get("uninstall_cmd") or ["N/A"]))
        start_cmd_str = html.escape(" ".join(self.module.get("start_cmd") or ["N/A"]))
        stop_cmd_str = html.escape(" ".join(self.module.get("stop_cmd") or ["N/A"]))
        safe_repo_root = html.escape(str(REPO_ROOT))
        sudo_prefix = "sudo " if self.module.get("requires_root") else ""

        cli_html = f"""
        <div style="font-size: 13px; line-height: 1.45; color: #f1f5f9;">
        <h3 style="color: {COLOR_TEXT}; margin-top: 0;">Command-Line Interface & Automated Control</h3>
        <p style="color: #94a3b8;">Every module in Debian Dev Suite is fully usable and automatable directly from the terminal without the GUI.</p>
        <div style="margin-bottom: 12px;">
            <b style="color: {COLOR_CYAN}; font-size: 13px;">1. Status Audit (Rootless)</b><br>
            <span style="color: #94a3b8; font-size: 12px;">Checks real-time prerequisites, services, ports, and configuration integrity.</span><br>
            <pre style="background: #090d16; border: 1px solid #334155; padding: 6px 10px; border-radius: 6px; color: #38bdf8;">cd {safe_repo_root} && {status_cmd_str}</pre>
        </div>
        <div style="margin-bottom: 12px;">
            <b style="color: {COLOR_GREEN}; font-size: 13px;">2. Installation & Configuration</b><br>
            <span style="color: #94a3b8; font-size: 12px;">{html.escape(self.module.get('install_guide', 'Installs and configures the module.'))}</span><br>
            <pre style="background: #090d16; border: 1px solid #334155; padding: 6px 10px; border-radius: 6px; color: #4ade80;">cd {safe_repo_root} && {sudo_prefix}{install_cmd_str}</pre>
        </div>
        <div style="margin-bottom: 12px;">
            <b style="color: #fb7185; font-size: 13px;">3. Clean Revert / Uninstallation</b><br>
            <span style="color: #94a3b8; font-size: 12px;">{html.escape(self.module.get('uninstall_guide', 'Reverts changes and removes installed packages.'))}</span><br>
            <pre style="background: #090d16; border: 1px solid #334155; padding: 6px 10px; border-radius: 6px; color: #fb7185;">cd {safe_repo_root} && {sudo_prefix}{uninstall_cmd_str}</pre>
        </div>
        """
        if self.module.get("start_cmd"):
            cli_html += f"""
            <div style="margin-bottom: 12px;">
                <b style="color: {COLOR_YELLOW}; font-size: 13px;">4. Service Daemon Control (Start / Stop)</b><br>
                <span style="color: #94a3b8; font-size: 12px;">Start background service:</span><br>
                <pre style="background: #090d16; border: 1px solid #334155; padding: 6px 10px; border-radius: 6px; color: #fbbf24;">cd {safe_repo_root} && {start_cmd_str}</pre>
                <span style="color: #94a3b8; font-size: 12px;">Stop background service:</span><br>
                <pre style="background: #090d16; border: 1px solid #334155; padding: 6px 10px; border-radius: 6px; color: #fbbf24;">cd {safe_repo_root} && {stop_cmd_str}</pre>
            </div>
            """
        cli_box.setHtml(cli_html + "</div>")
        tab_cli_layout.addWidget(cli_box)
        tabs.addTab(tab_cli, "⚙️ How to Install / Control (CLI)")

        # Tab 3: Third-Party Attribution
        tab_thirdparty = QWidget()
        tab_tp_layout = QVBoxLayout(tab_thirdparty)
        tab_tp_layout.setContentsMargins(14, 14, 14, 14)
        tp_banner = QLabel("""
            <div style="background-color: rgba(56, 189, 248, 0.08); border: 1px solid rgba(56, 189, 248, 0.25); border-radius: 6px; padding: 10px; font-size: 12px; color: #cbd5e1; line-height: 1.4;">
                <b style="color: #38bdf8;">Respect for Upstream Open Source & Third-Party Authors:</b><br>
                Debian Dev Suite is an <b>orchestration, automation, configuration, and integration framework</b>.<br>
                The third-party open-source components below are credited with their original authors and licenses.
            </div>
        """)
        tp_banner.setWordWrap(True)
        tab_tp_layout.addWidget(tp_banner)

        components = self.module.get("upstream_components", [])
        if components:
            table = QTableWidget()
            table.setColumnCount(4)
            table.setHorizontalHeaderLabels(["Component", "Upstream Author", "License", "Integration Role"])
            table.setRowCount(len(components))
            table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
            table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            table.setAlternatingRowColors(True)
            table.verticalHeader().setVisible(False)
            for row_idx, comp in enumerate(components):
                for col_idx, (field, color) in enumerate((
                    ("name", COLOR_CYAN),
                    ("author", COLOR_TEXT),
                    ("license", COLOR_YELLOW),
                    ("role", "#cbd5e1"),
                )):
                    cell = QTableWidgetItem(comp.get(field, ""))
                    cell.setForeground(QtGui.QBrush(QtGui.QColor(color)))
                    table.setItem(row_idx, col_idx, cell)
            tab_tp_layout.addWidget(table)
        else:
            no_tp = QLabel("No external third-party daemons; 100% native Debian Linux utilities and shell automation.")
            no_tp.setStyleSheet(f"color: {COLOR_MUTED}; font-style: italic; padding: 20px;")
            tab_tp_layout.addWidget(no_tp)
        tabs.addTab(tab_thirdparty, "🧩 Third-Party Components & Attribution")

        # Tab 4: Module README Documentation
        tab_doc = QWidget()
        tab_doc_layout = QVBoxLayout(tab_doc)
        tab_doc_layout.setContentsMargins(14, 14, 14, 14)
        doc_box = QTextEdit()
        doc_box.setReadOnly(True)
        doc_rel = self.module.get("doc_file")
        doc_content = ""
        if doc_rel:
            doc_file = REPO_ROOT / doc_rel
            if doc_file.is_file():
                try:
                    doc_content = doc_file.read_text(encoding="utf-8", errors="replace")
                except Exception as exc:
                    doc_content = f"Error reading {doc_file}: {exc}"
        if doc_content:
            try:
                doc_box.setMarkdown(doc_content)
            except Exception:
                doc_box.setPlainText(doc_content)
        else:
            doc_box.setPlainText(f"No specific README.md found for {self.module['title']}.\nRefer to root README.md.")
        tab_doc_layout.addWidget(doc_box)
        tabs.addTab(tab_doc, "📖 README Documentation")
        root_layout.addWidget(tabs)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        btn_open = QPushButton("🚀 Open / Start Application")
        btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_open.setStyleSheet(
            f"QPushButton {{ background-color: {COLOR_ACCENT}; border: 1px solid {COLOR_ACCENT}; color: white; font-weight: bold; border-radius: 6px; padding: 7px 16px; font-size: 12.5px; outline: none; }} QPushButton:hover {{ background-color: {COLOR_ACCENT_HOVER}; }}"
        )
        btn_open.clicked.connect(self.on_open_clicked)
        if self.status == STATUS_NOT_INSTALLED and self.module.get("install_cmd"):
            btn_open.setEnabled(False)
            btn_open.setToolTip("Install this module first before launching")
        footer.addWidget(btn_open)

        btn_run_status = QPushButton("🔍 Run Status Audit")
        btn_run_status.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_run_status.setStyleSheet(
            f"QPushButton {{ background-color: rgba(255, 255, 255, 0.08); border: 1px solid {COLOR_BORDER}; color: {COLOR_TEXT}; border-radius: 6px; padding: 7px 14px; font-size: 12.5px; outline: none; }} QPushButton:hover {{ background-color: rgba(255, 255, 255, 0.16); border-color: {COLOR_CYAN}; }}"
        )
        btn_run_status.clicked.connect(self.on_status_clicked)
        footer.addWidget(btn_run_status)

        if doc_rel and (REPO_ROOT / doc_rel).is_file():
            btn_md = QPushButton("📖 Open in MD-Viewer")
            btn_md.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_md.setStyleSheet(
                f"QPushButton {{ background-color: transparent; border: 1px solid {COLOR_BORDER}; color: {COLOR_MUTED}; border-radius: 6px; padding: 7px 12px; font-size: 12px; outline: none; }} QPushButton:hover {{ background-color: {COLOR_CARD_HOVER}; color: {COLOR_TEXT}; border-color: {COLOR_ACCENT}; }}"
            )
            btn_md.clicked.connect(self.on_view_readme_clicked)
            footer.addWidget(btn_md)

        footer.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(
            f"QPushButton {{ background-color: rgba(255, 255, 255, 0.06); border: 1px solid {COLOR_BORDER}; color: {COLOR_TEXT}; padding: 7px 20px; border-radius: 6px; font-size: 12.5px; outline: none; }} QPushButton:hover {{ background-color: rgba(255, 255, 255, 0.14); }}"
        )
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        root_layout.addLayout(footer)

    def on_open_clicked(self) -> None:
        self.action_requested.emit(self.module["id"], "launch")
        self.accept()

    def on_status_clicked(self) -> None:
        self.action_requested.emit(self.module["id"], "status")
        self.accept()

    def on_view_readme_clicked(self) -> None:
        doc_rel = self.module.get("doc_file")
        if doc_rel:
            doc_file = str(REPO_ROOT / doc_rel)
            if shutil.which("md-viewer"):
                subprocess.Popen(["md-viewer", doc_file], cwd=str(REPO_ROOT))
            elif shutil.which("xdg-open"):
                subprocess.Popen(["xdg-open", doc_file], cwd=str(REPO_ROOT))


class SettingsDialog(QDialog):
    """Per-app Default Autostart vs Manual Start preferences dialog."""

    def __init__(
        self,
        module_cards: Dict[str, ModuleCardWidget],
        parent=None,
        zoom_scale: float = 1.0,
        capture_default_mode: str = "screenshot",
    ):
        super().__init__(parent)
        self._zoom_scale = max(1.0, zoom_scale)
        self.setWindowTitle("Suite Settings — Startup & Capture Preferences")
        self.resize(round(760 * self._zoom_scale), round(650 * self._zoom_scale))
        self.setModal(True)
        self.module_cards = module_cards
        self._controls: Dict[str, Tuple[Dict[str, Any], QComboBox, str]] = {}
        self.pending_commands: List[Tuple[Dict[str, Any], List[str], str]] = []
        self._orig_capture_mode = "video" if capture_default_mode == "video" else "screenshot"
        self.selected_capture_mode: str = self._orig_capture_mode
        self.capture_mode_changed: bool = False
        self._build_ui()

    def _build_ui(self) -> None:
        """Render grouped Auto-Start/Manual selectors and preset quick buttons."""
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG}; color: {COLOR_TEXT}; }} QLabel {{ background: transparent; }}")
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        title = QLabel("⚙ Individual App Startup Behavior (Auto-Start vs Manual)")
        title.setStyleSheet(f"font-size: 16px; font-weight: bold; color: {COLOR_CYAN};")
        root.addWidget(title)

        subtitle = QLabel(
            "Choose which applications start automatically on system boot/login versus starting only on-demand.\n"
            "Note: Changing Conky to 'Auto-Start' also repairs any stale login autostart entries with a 3s desktop delay."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(f"font-size: 12px; color: {COLOR_MUTED};")
        root.addWidget(subtitle)

        preset_row = QHBoxLayout()
        btn_preset_desk = QPushButton("✨ Recommended Desktop Defaults")
        btn_preset_desk.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_preset_desk.setStyleSheet(
            f"background-color: {COLOR_CARD}; border: 1px solid {COLOR_BORDER}; color: {COLOR_TEXT}; padding: 5px 12px; border-radius: 6px; font-size: 12px;"
        )
        btn_preset_desk.clicked.connect(self._apply_desktop_defaults)
        preset_row.addWidget(btn_preset_desk)

        btn_preset_min = QPushButton("🪶 Minimal RAM (All Heavy Services Manual)")
        btn_preset_min.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_preset_min.setStyleSheet(
            f"background-color: {COLOR_CARD}; border: 1px solid {COLOR_BORDER}; color: {COLOR_TEXT}; padding: 5px 12px; border-radius: 6px; font-size: 12px;"
        )
        btn_preset_min.clicked.connect(self._apply_minimal_ram)
        preset_row.addWidget(btn_preset_min)
        preset_row.addStretch()
        root.addLayout(preset_row)

        # Desktop Shortcut Icon Card (1-Click Create/Remove on ~/Desktop)
        shortcut_card = QFrame()
        shortcut_card.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_CARD}; border: 1px solid {COLOR_BORDER}; border-radius: 8px; }}"
        )
        sc_row = QHBoxLayout(shortcut_card)
        sc_row.setContentsMargins(12, 8, 12, 8)
        sc_row.setSpacing(10)

        sc_info = QVBoxLayout()
        sc_info.setSpacing(2)
        sc_title = QLabel("<b>Desktop Shortcut Icon</b> (manager.sh Launcher)")
        sc_title.setTextFormat(Qt.TextFormat.RichText)
        sc_title.setStyleSheet(f"font-size: 13px; color: {COLOR_TEXT}; border: none;")
        sc_info.addWidget(sc_title)

        self.desktop_icon_status_lbl = QLabel("")
        self.desktop_icon_status_lbl.setStyleSheet(f"font-size: 11.5px; color: {COLOR_MUTED}; border: none;")
        sc_info.addWidget(self.desktop_icon_status_lbl)
        sc_row.addLayout(sc_info, stretch=1)

        self.btn_create_desk_icon = QPushButton("🖥 Create Desktop Icon")
        self.btn_create_desk_icon.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_create_desk_icon.setStyleSheet(
            f"background-color: rgba(6, 182, 212, 0.14); border: 1px solid {COLOR_CYAN}; color: {COLOR_CYAN}; padding: 5px 12px; border-radius: 6px; font-size: 12px; font-weight: 600;"
        )
        self.btn_create_desk_icon.clicked.connect(lambda: self._toggle_desktop_icon(True))
        sc_row.addWidget(self.btn_create_desk_icon)

        self.btn_remove_desk_icon = QPushButton("✖ Remove")
        self.btn_remove_desk_icon.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_remove_desk_icon.setStyleSheet(
            f"background-color: rgba(244, 63, 94, 0.12); border: 1px solid rgba(244, 63, 94, 0.4); color: #fb7185; padding: 5px 10px; border-radius: 6px; font-size: 12px;"
        )
        self.btn_remove_desk_icon.clicked.connect(lambda: self._toggle_desktop_icon(False))
        sc_row.addWidget(self.btn_remove_desk_icon)

        root.addWidget(shortcut_card)
        self._refresh_desktop_icon_status()

        # Default Capture Mode Card (Setup-Capture Open Button: Screenshot vs SSR Video)
        capture_card = QFrame()
        capture_card.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_CARD}; border: 1px solid {COLOR_BORDER}; border-radius: 8px; }}"
        )
        cap_row = QHBoxLayout(capture_card)
        cap_row.setContentsMargins(12, 8, 12, 8)
        cap_row.setSpacing(10)

        cap_info = QVBoxLayout()
        cap_info.setSpacing(2)
        cap_title = QLabel("<b>Default Capture Tool</b> (Setup-Capture Open Button)")
        cap_title.setTextFormat(Qt.TextFormat.RichText)
        cap_title.setStyleSheet(f"font-size: 13px; color: {COLOR_TEXT}; border: none;")
        cap_info.addWidget(cap_title)
        cap_desc = QLabel("Choose whether clicking Open on Setup-Capture launches Flameshot or SimpleScreenRecorder.")
        cap_desc.setStyleSheet(f"font-size: 11.5px; color: {COLOR_MUTED}; border: none;")
        cap_info.addWidget(cap_desc)
        cap_row.addLayout(cap_info, stretch=1)

        self.capture_mode_combo = QComboBox()
        self.capture_mode_combo.addItem("Screenshot (Flameshot)", "screenshot")
        self.capture_mode_combo.addItem("Video Recording (SimpleScreenRecorder)", "video")
        self.capture_mode_combo.setMinimumWidth(240)
        self.capture_mode_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: #0f172a;
                color: {COLOR_TEXT};
                border: 1px solid {COLOR_BORDER};
                border-radius: 6px;
                padding: 5px 10px;
                font-size: 12px;
            }}
            QComboBox QAbstractItemView {{
                background-color: #1e293b;
                color: {COLOR_TEXT};
                selection-background-color: {COLOR_ACCENT};
            }}
        """)
        self.capture_mode_combo.setCurrentIndex(1 if self._orig_capture_mode == "video" else 0)
        cap_row.addWidget(self.capture_mode_combo)
        root.addWidget(capture_card)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        list_layout = QVBoxLayout(container)
        list_layout.setContentsMargins(2, 2, 6, 2)
        list_layout.setSpacing(8)

        last_group = None
        for item in AutostartManager.AUTOSTART_ITEMS:
            if item["group"] != last_group:
                last_group = item["group"]
                grp_lbl = QLabel(last_group)
                grp_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: bold; color: {COLOR_CYAN}; margin-top: 6px;")
                list_layout.addWidget(grp_lbl)

            row_frame = QFrame()
            row_frame.setStyleSheet(f"QFrame {{ background-color: {COLOR_CARD}; border: 1px solid {COLOR_BORDER}; border-radius: 8px; }}")
            row_layout = QHBoxLayout(row_frame)
            row_layout.setContentsMargins(12, 8, 12, 8)
            row_layout.setSpacing(12)

            text_col = QVBoxLayout()
            text_col.setSpacing(2)
            card = self.module_cards.get(item["id"])
            installed_hint = ""
            if card and card.status == STATUS_NOT_INSTALLED:
                installed_hint = "  <span style='color:#94a3b8; font-size:11px;'>(Not Installed)</span>"

            name_lbl = QLabel(f"<b>{html.escape(item['title'])}</b>{installed_hint}")
            name_lbl.setTextFormat(Qt.TextFormat.RichText)
            name_lbl.setStyleSheet(f"font-size: 13px; color: {COLOR_TEXT}; border: none;")
            text_col.addWidget(name_lbl)

            desc_lbl = QLabel(item["desc"])
            desc_lbl.setWordWrap(True)
            desc_lbl.setStyleSheet(f"font-size: 11.5px; color: {COLOR_MUTED}; border: none;")
            text_col.addWidget(desc_lbl)
            row_layout.addLayout(text_col, stretch=1)

            combo = QComboBox()
            combo.addItem("Auto-Start on Boot / Login", "ENABLED")
            combo.addItem("Manual Start Only (On-Demand)", "MANUAL")
            combo.setMinimumWidth(225)
            combo.setStyleSheet(f"""
                QComboBox {{
                    background-color: #0f172a;
                    color: {COLOR_TEXT};
                    border: 1px solid {COLOR_BORDER};
                    border-radius: 6px;
                    padding: 5px 10px;
                    font-size: 12px;
                }}
                QComboBox QAbstractItemView {{
                    background-color: #1e293b;
                    color: {COLOR_TEXT};
                    selection-background-color: {COLOR_ACCENT};
                }}
            """)
            cur_mode = AutostartManager.get_mode(item)
            combo.setCurrentIndex(0 if cur_mode == "ENABLED" else 1)
            self._controls[item["id"]] = (item, combo, cur_mode)
            row_layout.addWidget(combo)
            list_layout.addWidget(row_frame)

        list_layout.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, stretch=1)

        footer = QHBoxLayout()
        footer.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setStyleSheet(
            f"background-color: rgba(255,255,255,0.06); border: 1px solid {COLOR_BORDER}; color: {COLOR_TEXT}; padding: 7px 18px; border-radius: 6px;"
        )
        btn_cancel.clicked.connect(self.reject)
        footer.addWidget(btn_cancel)

        btn_apply = QPushButton("✔ Save && Apply Startup Settings")
        btn_apply.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_apply.setStyleSheet(
            f"background-color: {COLOR_ACCENT}; border: 1px solid #38bdf8; color: #ffffff; font-weight: bold; padding: 7px 18px; border-radius: 6px;"
        )
        btn_apply.clicked.connect(self._on_apply)
        footer.addWidget(btn_apply)
        root.addLayout(footer)

    def _apply_desktop_defaults(self) -> None:
        for item, combo, _ in self._controls.values():
            combo.setCurrentIndex(0 if item.get("desktop_default") else 1)

    def _apply_minimal_ram(self) -> None:
        for item_id, (_, combo, _) in self._controls.items():
            combo.setCurrentIndex(0 if item_id in ("lowram-boost", "firewall-sandbox") else 1)

    @staticmethod
    def _desktop_shortcut_path() -> Path:
        """Resolve Desktop directory dynamically and return the manager shortcut path."""
        desk_dir = USER_HOME / "Desktop"
        if shutil.which("xdg-user-dir"):
            try:
                res = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=2, check=False)
                out = res.stdout.strip()
                if out and Path(out) != USER_HOME:
                    desk_dir = Path(out)
            except Exception:
                pass
        return desk_dir / "debian-dev-manager.desktop"

    def _refresh_desktop_icon_status(self) -> None:
        desk_file = self._desktop_shortcut_path()
        exists = desk_file.is_file()
        if exists:
            self.desktop_icon_status_lbl.setText(f"<span style='color:{COLOR_GREEN};'>✔ Installed</span> at {html.escape(str(desk_file))}")
            self.btn_create_desk_icon.setText("⟳ Refresh Desktop Icon")
        else:
            self.desktop_icon_status_lbl.setText(f"Places clickable shortcut icon at {html.escape(str(desk_file))}")
            self.btn_create_desk_icon.setText("🖥 Create Desktop Icon")
        self.btn_remove_desk_icon.setVisible(exists)

    def _toggle_desktop_icon(self, create: bool) -> None:
        flag = "--desktop-icon" if create else "--remove-desktop-icon"
        manager_sh = SCRIPT_DIR / "setup-manager.sh"
        res = subprocess.run(["bash", str(manager_sh), flag], cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        self._refresh_desktop_icon_status()
        if res.returncode != 0:
            QMessageBox.warning(self, "Desktop Shortcut", res.stderr.strip() or "Failed to update Desktop shortcut icon.")

    def _on_apply(self) -> None:
        self.selected_capture_mode = str(self.capture_mode_combo.currentData() or "screenshot")
        self.capture_mode_changed = self.selected_capture_mode != self._orig_capture_mode
        self.pending_commands = []
        for item_id, (item, combo, orig_mode) in self._controls.items():
            desired = combo.currentData()
            if desired != orig_mode or (item_id == "detailed-conkey" and desired == "ENABLED"):
                arg = "on" if desired == "ENABLED" else "off"
                script_path = REPO_ROOT / item["script"]
                cmd = ["bash", str(script_path), item["flag"], arg]
                if item.get("requires_root") and os.geteuid() != 0:
                    cmd = (["pkexec"] if shutil.which("pkexec") else ["sudo"]) + cmd
                self.pending_commands.append((item, cmd, desired))
        self.accept()
