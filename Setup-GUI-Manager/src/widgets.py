"""
Custom Qt widgets and proxy style used across the Debian Dev Suite GUI Manager.
"""

from typing import Any, Dict

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProxyStyle,
    QPushButton,
    QSizePolicy,
    QStyle,
    QVBoxLayout,
)

from .constants import (
    COLOR_ACCENT,
    COLOR_ACCENT_HOVER,
    COLOR_BORDER,
    COLOR_CARD,
    COLOR_CARD_HOVER,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_MUTED,
    COLOR_RED,
    COLOR_TEXT,
    COLOR_YELLOW,
    MODULE_BADGES,
    STATUS_INSTALLED,
    STATUS_PARTIAL,
    STATUS_STOPPED,
    STATUS_UNKNOWN,
    build_badge_stylesheet,
)


class CleanNoFocusProxyStyle(QProxyStyle):
    """Style proxy suppressing dotted Qt focus marquees around buttons and tabs."""

    def drawPrimitive(self, element, option, painter, widget=None):
        """Skip PE_FrameFocusRect painting while delegating all other primitives."""
        if element == QStyle.PrimitiveElement.PE_FrameFocusRect:
            return
        super().drawPrimitive(element, option, painter, widget)


class ModuleCardWidget(QFrame):
    """Card widget displaying status badge, description, path, and action controls for one module."""

    action_triggered = Signal(str, str)  # (module_id, action_type)
    capture_mode_changed = Signal(str)  # ("screenshot" | "video") for Setup-Capture
    drawing_mode_changed = Signal(str)  # ("xournalpp" | "kolourpaint") for Setup-Drawing

    def __init__(self, module: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.module = module
        self.status = STATUS_UNKNOWN
        self.status_text = "Checking..."
        self._zoom_scale = 1.0
        self.setObjectName("moduleCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setup_ui()

    def setup_ui(self) -> None:
        """Build card header, description, path badge, and footer action buttons."""
        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(18, 16, 18, 16)
        self._main_layout.setSpacing(8)

        self._top_row = QHBoxLayout()
        self._top_row.setSpacing(12)

        badge_code, badge_color = MODULE_BADGES.get(self.module["id"], ("APP", "#38bdf8"))
        self._badge_code = badge_code
        self._badge_color = badge_color
        self.badge_lbl = QLabel(badge_code)
        self.badge_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge_lbl.setFixedSize(44, 44)
        self.badge_lbl.setStyleSheet(build_badge_stylesheet(badge_color, badge_code, scale=1.0))
        self._top_row.addWidget(self.badge_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.title_lbl = QLabel(self.module["title"])
        title_col.addWidget(self.title_lbl)

        self.category_lbl = QLabel(self.module["category"])
        title_col.addWidget(self.category_lbl)
        self._top_row.addLayout(title_col)
        self._top_row.addStretch()

        self.status_badge = QLabel(" AUDITING ")
        self._top_row.addWidget(self.status_badge)
        self._main_layout.addLayout(self._top_row)

        self.tagline_lbl = QLabel(self.module["tagline"])
        self.tagline_lbl.setWordWrap(True)
        self._main_layout.addWidget(self.tagline_lbl)

        self.desc_lbl = QLabel(self.module["description"])
        self.desc_lbl.setWordWrap(True)
        self._main_layout.addWidget(self.desc_lbl)

        path_box = QHBoxLayout()
        path_box.setSpacing(6)
        self.path_icon = QLabel("📍")
        path_box.addWidget(self.path_icon)
        install_path_str = self.module.get("install_path", "System / User Config")
        self.path_lbl = QLabel(f"Path: {install_path_str}")
        self.path_lbl.setWordWrap(True)
        path_box.addWidget(self.path_lbl)
        path_box.addStretch()
        self._main_layout.addLayout(path_box)

        self.status_detail_lbl = QLabel("• Status: Inspecting system...")
        self.status_detail_lbl.setWordWrap(True)
        self._main_layout.addWidget(self.status_detail_lbl)

        self.capture_video_checkbox: QCheckBox | None = None
        if self.module["id"] == "capture":
            self.capture_video_checkbox = QCheckBox("Open Video Recorder (SSR) instead of Screenshot")
            self.capture_video_checkbox.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.capture_video_checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
            self.capture_video_checkbox.setToolTip(
                "Unchecked: Open Screenshot (Flameshot)\nChecked: Open Video Recorder (SimpleScreenRecorder)"
            )
            self.capture_video_checkbox.toggled.connect(
                lambda checked: self.capture_mode_changed.emit("video" if checked else "screenshot")
            )
            self._main_layout.addWidget(self.capture_video_checkbox)

        self.drawing_kolourpaint_checkbox: QCheckBox | None = None
        if self.module["id"] == "drawing":
            self.drawing_kolourpaint_checkbox = QCheckBox("Open KolourPaint instead of Xournal++")
            self.drawing_kolourpaint_checkbox.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.drawing_kolourpaint_checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
            self.drawing_kolourpaint_checkbox.setToolTip(
                "Unchecked: Open Xournal++ (Whiteboard & PDF Markup)\nChecked: Open KolourPaint (Pixel Drawing & Quick Edits)"
            )
            self.drawing_kolourpaint_checkbox.toggled.connect(
                lambda checked: self.drawing_mode_changed.emit("kolourpaint" if checked else "xournalpp")
            )
            self._main_layout.addWidget(self.drawing_kolourpaint_checkbox)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"background-color: {COLOR_BORDER}; max-height: 1px; margin-top: 4px; margin-bottom: 2px;")
        self._main_layout.addWidget(sep)

        self.btn_row = QHBoxLayout()
        self.btn_row.setSpacing(8)

        self.btn_status = QPushButton("🔍 Status")
        self.btn_status.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_status.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_status.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "status"))
        self.btn_row.addWidget(self.btn_status)

        if self.module.get("install_cmd"):
            self.btn_install = QPushButton("⬇ Install")
            self.btn_install.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.btn_install.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_install.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "install"))
            self.btn_row.addWidget(self.btn_install)
        else:
            self.btn_install = None

        self.btn_launch = QPushButton("🚀 Open")
        self.btn_launch.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_launch.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_launch.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "launch"))
        self.btn_row.addWidget(self.btn_launch)

        if self.module.get("stop_cmd"):
            self.btn_stop = QPushButton("⏹ Stop")
            self.btn_stop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_stop.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "stop"))
            self.btn_stop.setVisible(False)
            self.btn_row.addWidget(self.btn_stop)
        else:
            self.btn_stop = None

        if self.module.get("uninstall_cmd"):
            self.btn_uninstall = QPushButton("🗑 Uninstall")
            self.btn_uninstall.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.btn_uninstall.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_uninstall.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "uninstall"))
            self.btn_row.addWidget(self.btn_uninstall)
        else:
            self.btn_uninstall = None

        self.btn_row.addStretch()

        self.btn_info = QPushButton("ℹ Details")
        self.btn_info.setToolTip("Complete Module Specifications, Commands & Attribution")
        self.btn_info.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_info.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_info.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "info"))
        self.btn_row.addWidget(self.btn_info)

        self._main_layout.addLayout(self.btn_row)
        for btn in self.findChildren(QPushButton):
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.apply_zoom(1.0)
        self.update_card_style()

    def apply_zoom(self, scale: float) -> None:
        """Scale fonts, monogram icon badge, paddings, and action buttons smoothly."""
        self._zoom_scale = max(1.0, scale)
        s = self._zoom_scale

        self._main_layout.setContentsMargins(round(16 * s), round(14 * s), round(16 * s), round(14 * s))
        self._main_layout.setSpacing(round(7 * s))
        self._top_row.setSpacing(round(10 * s))
        self.btn_row.setSpacing(round(6 * s))

        badge_px = round(44 * s)
        self.badge_lbl.setFixedSize(badge_px, badge_px)
        self.badge_lbl.setStyleSheet(build_badge_stylesheet(self._badge_color, self._badge_code, scale=s))

        self.title_lbl.setStyleSheet(f"font-size: {round(16 * s)}px; font-weight: bold; color: {COLOR_TEXT}; background: transparent;")
        self.category_lbl.setStyleSheet(
            f"font-size: {round(11 * s)}px; color: {COLOR_MUTED}; text-transform: uppercase; font-weight: 700; letter-spacing: 0.8px; background: transparent;"
        )
        self.tagline_lbl.setStyleSheet(f"font-size: {round(13 * s)}px; color: {COLOR_CYAN}; font-weight: 600; background: transparent;")
        self.desc_lbl.setStyleSheet(f"font-size: {round(13.5 * s)}px; color: #cbd5e1; line-height: 1.45; background: transparent;")
        self.path_icon.setStyleSheet(f"font-size: {round(11 * s)}px; background: transparent;")
        self.path_lbl.setStyleSheet(
            f"font-size: {round(11.5 * s)}px; color: #38bdf8; font-family: monospace; font-weight: 500; background: transparent;"
        )
        self.status_detail_lbl.setStyleSheet(f"font-size: {round(12.5 * s)}px; color: #94a3b8; font-style: italic; background: transparent;")

        pv = round(5 * s)
        ph = round(10 * s)
        f_btn = round(12 * s)
        self.btn_status.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(255, 255, 255, 0.07);
                border: 1px solid {COLOR_BORDER};
                color: {COLOR_TEXT};
                border-radius: 6px;
                padding: {pv}px {ph}px;
                font-size: {f_btn}px;
                font-weight: 500;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.15);
                border-color: {COLOR_ACCENT};
            }}
        """)
        self.btn_launch.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(6, 182, 212, 0.12);
                border: 1px solid {COLOR_CYAN};
                color: {COLOR_CYAN};
                border-radius: 6px;
                padding: {pv}px {ph}px;
                font-size: {f_btn}px;
                font-weight: 600;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: rgba(6, 182, 212, 0.25);
                color: #ffffff;
            }}
        """)
        if self.btn_stop:
            self.btn_stop.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(245, 158, 11, 0.12);
                    border: 1px solid rgba(245, 158, 11, 0.4);
                    color: {COLOR_YELLOW};
                    border-radius: 6px;
                    padding: {pv}px {ph}px;
                    font-size: {f_btn}px;
                    font-weight: 600;
                    outline: none;
                }}
                QPushButton:hover {{
                    background-color: rgba(245, 158, 11, 0.25);
                    color: #ffffff;
                }}
            """)
        if self.btn_uninstall:
            self.btn_uninstall.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(244, 63, 94, 0.12);
                    border: 1px solid rgba(244, 63, 94, 0.35);
                    color: #fb7185;
                    border-radius: 6px;
                    padding: {pv}px {ph}px;
                    font-size: {f_btn}px;
                    outline: none;
                }}
                QPushButton:hover {{
                    background-color: rgba(244, 63, 94, 0.25);
                    border-color: {COLOR_RED};
                    color: #ffffff;
                }}
            """)
        self.btn_info.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: 1px solid {COLOR_BORDER};
                border-radius: 6px;
                padding: {pv}px {ph}px;
                color: {COLOR_MUTED};
                font-size: {round(12 * s)}px;
                font-weight: 500;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: {COLOR_CARD_HOVER};
                border-color: {COLOR_CYAN};
                color: {COLOR_TEXT};
            }}
        """)
        self._apply_install_button_style()
        self._apply_status_badge_style()
        for cb in (self.capture_video_checkbox, self.drawing_kolourpaint_checkbox):
            if cb is not None:
                cb.setStyleSheet(
                    f"QCheckBox {{ color: {COLOR_TEXT}; font-size: {round(12 * s)}px; spacing: {round(6 * s)}px; background: transparent; }}"
                    f" QCheckBox::indicator {{ width: {round(14 * s)}px; height: {round(14 * s)}px; border-radius: 3px; border: 1px solid {COLOR_CYAN}; background: #0f172a; }}"
                    f" QCheckBox::indicator:checked {{ background: {COLOR_CYAN}; border-color: {COLOR_CYAN}; }}"
                )
        self.updateGeometry()

    def set_capture_mode(self, mode: str) -> None:
        """Sync the Setup-Capture Video/Screenshot checkbox without emitting a change signal."""
        if self.capture_video_checkbox is None:
            return
        self.capture_video_checkbox.blockSignals(True)
        self.capture_video_checkbox.setChecked(mode == "video")
        self.capture_video_checkbox.blockSignals(False)

    def get_capture_mode(self) -> str:
        """Return 'video' when SSR checkbox is checked, otherwise 'screenshot'."""
        if self.capture_video_checkbox is not None and self.capture_video_checkbox.isChecked():
            return "video"
        return "screenshot"

    def set_drawing_mode(self, mode: str) -> None:
        """Sync the Setup-Drawing KolourPaint/Xournal++ checkbox without emitting a change signal."""
        if self.drawing_kolourpaint_checkbox is None:
            return
        self.drawing_kolourpaint_checkbox.blockSignals(True)
        self.drawing_kolourpaint_checkbox.setChecked(mode == "kolourpaint")
        self.drawing_kolourpaint_checkbox.blockSignals(False)

    def get_drawing_mode(self) -> str:
        """Return 'kolourpaint' when checked, otherwise 'xournalpp'."""
        if self.drawing_kolourpaint_checkbox is not None and self.drawing_kolourpaint_checkbox.isChecked():
            return "kolourpaint"
        return "xournalpp"

    def _primary_btn_style(self) -> str:
        s = self._zoom_scale
        return f"""
            QPushButton {{
                background-color: {COLOR_ACCENT};
                border: 1px solid {COLOR_ACCENT};
                color: white;
                font-weight: bold;
                border-radius: 6px;
                padding: {round(5 * s)}px {round(10 * s)}px;
                font-size: {round(12 * s)}px;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: {COLOR_ACCENT_HOVER};
                border-color: {COLOR_ACCENT_HOVER};
            }}
        """

    def _secondary_btn_style(self) -> str:
        s = self._zoom_scale
        return f"""
            QPushButton {{
                background-color: rgba(255, 255, 255, 0.06);
                border: 1px solid {COLOR_BORDER};
                color: {COLOR_TEXT};
                border-radius: 6px;
                padding: {round(5 * s)}px {round(10 * s)}px;
                font-size: {round(12 * s)}px;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.14);
                border-color: {COLOR_ACCENT};
            }}
        """

    def _apply_install_button_style(self) -> None:
        if not self.btn_install:
            return
        if self.status in (STATUS_INSTALLED, STATUS_STOPPED):
            self.btn_install.setStyleSheet(self._secondary_btn_style())
        else:
            self.btn_install.setStyleSheet(self._primary_btn_style())

    def _apply_status_badge_style(self) -> None:
        s = self._zoom_scale
        pv = round(4 * s)
        ph = round(10 * s)
        f_sz = round(11 * s)
        r_px = round(12 * s)
        is_doctor = self.module.get("id") == "doctor"
        if is_doctor or self.status == STATUS_INSTALLED:
            style = f"background-color: rgba(16, 185, 129, 0.2); color: {COLOR_GREEN}; border: 1px solid {COLOR_GREEN};"
        elif self.status == STATUS_STOPPED:
            style = f"background-color: rgba(6, 182, 212, 0.15); color: {COLOR_CYAN}; border: 1px solid {COLOR_CYAN};"
        elif self.status == STATUS_PARTIAL:
            style = f"background-color: rgba(245, 158, 11, 0.2); color: {COLOR_YELLOW}; border: 1px solid {COLOR_YELLOW};"
        else:
            style = f"background-color: rgba(148, 163, 184, 0.15); color: {COLOR_MUTED}; border: 1px solid {COLOR_BORDER};"
        self.status_badge.setStyleSheet(f"{style} padding: {pv}px {ph}px; border-radius: {r_px}px; font-size: {f_sz}px; font-weight: bold;")

    def update_status(self, status: str, detail_text: str) -> None:
        """Update card badge, button visibility/labels, and status summary string."""
        self.status = status
        self.status_text = detail_text
        self.status_detail_lbl.setText(f"• Current: {detail_text}")
        is_doctor = self.module.get("id") == "doctor"

        if is_doctor or status == STATUS_INSTALLED:
            badge_text = " ✔ READY " if is_doctor else (" ✔ RUNNING " if self.module.get("stop_cmd") else " ✔ INSTALLED ")
            self.status_badge.setText(badge_text)
            if self.btn_install:
                self.btn_install.setText("⟳ Reinstall")
            if self.btn_uninstall:
                self.btn_uninstall.setVisible(True)
            if self.btn_launch:
                self.btn_launch.setVisible(True)
                self.btn_launch.setText("🚀 Run Audit" if is_doctor else "🚀 Open")
            if self.btn_stop:
                self.btn_stop.setVisible(True)
        elif status == STATUS_STOPPED:
            self.status_badge.setText(" ⏸ STOPPED ")
            if self.btn_install:
                self.btn_install.setText("⟳ Reinstall")
            if self.btn_uninstall:
                self.btn_uninstall.setVisible(True)
            if self.btn_launch:
                self.btn_launch.setVisible(True)
                self.btn_launch.setText("▶ Start & Open")
            if self.btn_stop:
                self.btn_stop.setVisible(False)
        elif status == STATUS_PARTIAL:
            self.status_badge.setText(" ⚠ PARTIAL ")
            if self.btn_install:
                self.btn_install.setText("⬇ Complete Install")
            if self.btn_uninstall:
                self.btn_uninstall.setVisible(True)
            if self.btn_launch:
                self.btn_launch.setVisible(True)
                self.btn_launch.setText("▶ Start & Open" if self.module.get("start_cmd") else "🚀 Open")
            if self.btn_stop:
                self.btn_stop.setVisible(False)
        else:
            self.status_badge.setText(" ○ AVAILABLE ")
            if self.btn_install:
                self.btn_install.setText("⬇ Install")
            if self.btn_uninstall:
                self.btn_uninstall.setVisible(False)
            if self.btn_launch:
                if not self.module.get("install_cmd"):
                    self.btn_launch.setVisible(True)
                    self.btn_launch.setText("🚀 Run Audit" if is_doctor else "🚀 Run")
                else:
                    self.btn_launch.setVisible(False)
            if self.btn_stop:
                self.btn_stop.setVisible(False)

        self._apply_install_button_style()
        self._apply_status_badge_style()
        self.updateGeometry()

        for btn in self.findChildren(QPushButton):
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.update_card_style()

    def update_card_style(self) -> None:
        """Apply border tint corresponding to current installation state."""
        border_color = COLOR_BORDER
        if self.status == STATUS_INSTALLED:
            border_color = "#1e3a47"
        elif self.status == STATUS_STOPPED:
            border_color = "#1b3842"
        elif self.status == STATUS_PARTIAL:
            border_color = "#42321c"

        self.setStyleSheet(f"""
            QFrame#moduleCard {{
                background-color: {COLOR_CARD};
                border: 1px solid {border_color};
                border-radius: 10px;
            }}
            QFrame#moduleCard:hover {{
                border-color: {COLOR_ACCENT};
                background-color: {COLOR_CARD_HOVER};
            }}
        """)
