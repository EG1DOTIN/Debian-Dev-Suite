"""
Custom Qt widgets and proxy style used across the Debian Dev Suite GUI Manager.
"""

from typing import Any, Dict

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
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

    def __init__(self, module: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.module = module
        self.status = STATUS_UNKNOWN
        self.status_text = "Checking..."
        self.setObjectName("moduleCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setup_ui()

    def setup_ui(self) -> None:
        """Build card header, description, path badge, and footer action buttons."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        badge_code, badge_color = MODULE_BADGES.get(self.module["id"], ("APP", "#0284c7"))
        badge_lbl = QLabel(badge_code)
        badge_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_lbl.setFixedSize(42, 42)
        badge_lbl.setStyleSheet(f"""
            background-color: {badge_color}22;
            color: {badge_color};
            border: 1.5px solid {badge_color}66;
            border-radius: 9px;
            font-size: 13px;
            font-weight: 900;
            font-family: 'JetBrains Mono', 'DejaVu Sans Mono', 'Liberation Mono', monospace;
        """)
        top_row.addWidget(badge_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.title_lbl = QLabel(self.module["title"])
        self.title_lbl.setStyleSheet(f"font-size: 16px; font-weight: bold; color: {COLOR_TEXT}; background: transparent;")
        title_col.addWidget(self.title_lbl)

        self.category_lbl = QLabel(self.module["category"])
        self.category_lbl.setStyleSheet(
            f"font-size: 11px; color: {COLOR_MUTED}; text-transform: uppercase; font-weight: 700; letter-spacing: 0.8px; background: transparent;"
        )
        title_col.addWidget(self.category_lbl)
        top_row.addLayout(title_col)
        top_row.addStretch()

        self.status_badge = QLabel(" AUDITING ")
        self.status_badge.setStyleSheet(
            "background-color: #334155; color: #cbd5e1; padding: 4px 10px; border-radius: 12px; font-size: 11px; font-weight: bold;"
        )
        top_row.addWidget(self.status_badge)
        layout.addLayout(top_row)

        self.tagline_lbl = QLabel(self.module["tagline"])
        self.tagline_lbl.setStyleSheet(f"font-size: 13px; color: {COLOR_CYAN}; font-weight: 600; background: transparent;")
        self.tagline_lbl.setWordWrap(True)
        layout.addWidget(self.tagline_lbl)

        self.desc_lbl = QLabel(self.module["description"])
        self.desc_lbl.setStyleSheet("font-size: 13.5px; color: #cbd5e1; line-height: 1.45; background: transparent;")
        self.desc_lbl.setWordWrap(True)
        layout.addWidget(self.desc_lbl)

        path_box = QHBoxLayout()
        path_box.setSpacing(6)
        path_icon = QLabel("📍")
        path_icon.setStyleSheet("font-size: 11px; background: transparent;")
        path_box.addWidget(path_icon)
        install_path_str = self.module.get("install_path", "System / User Config")
        self.path_lbl = QLabel(f"Path: {install_path_str}")
        self.path_lbl.setStyleSheet("font-size: 11.5px; color: #38bdf8; font-family: monospace; font-weight: 500; background: transparent;")
        self.path_lbl.setWordWrap(True)
        path_box.addWidget(self.path_lbl)
        path_box.addStretch()
        layout.addLayout(path_box)

        self.status_detail_lbl = QLabel("• Status: Inspecting system...")
        self.status_detail_lbl.setStyleSheet("font-size: 12.5px; color: #94a3b8; font-style: italic; background: transparent;")
        self.status_detail_lbl.setWordWrap(True)
        layout.addWidget(self.status_detail_lbl)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"background-color: {COLOR_BORDER}; max-height: 1px; margin-top: 4px; margin-bottom: 2px;")
        layout.addWidget(sep)

        self.btn_row = QHBoxLayout()
        self.btn_row.setSpacing(8)

        self.btn_status = QPushButton("🔍 Status")
        self.btn_status.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_status.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_status.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(255, 255, 255, 0.07);
                border: 1px solid {COLOR_BORDER};
                color: {COLOR_TEXT};
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12.5px;
                font-weight: 500;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.15);
                border-color: {COLOR_ACCENT};
            }}
        """)
        self.btn_status.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "status"))
        self.btn_row.addWidget(self.btn_status)

        if self.module.get("install_cmd"):
            self.btn_install = QPushButton("⬇ Install")
            self.btn_install.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.btn_install.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_install.setStyleSheet(self._primary_btn_style())
            self.btn_install.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "install"))
            self.btn_row.addWidget(self.btn_install)
        else:
            self.btn_install = None

        self.btn_launch = QPushButton("🚀 Open")
        self.btn_launch.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_launch.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_launch.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(6, 182, 212, 0.12);
                border: 1px solid {COLOR_CYAN};
                color: {COLOR_CYAN};
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12.5px;
                font-weight: 600;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: rgba(6, 182, 212, 0.25);
                color: #ffffff;
            }}
        """)
        self.btn_launch.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "launch"))
        self.btn_row.addWidget(self.btn_launch)

        if self.module.get("stop_cmd"):
            self.btn_stop = QPushButton("⏹ Stop")
            self.btn_stop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_stop.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(245, 158, 11, 0.12);
                    border: 1px solid rgba(245, 158, 11, 0.4);
                    color: {COLOR_YELLOW};
                    border-radius: 6px;
                    padding: 6px 14px;
                    font-size: 12.5px;
                    font-weight: 600;
                    outline: none;
                }}
                QPushButton:hover {{
                    background-color: rgba(245, 158, 11, 0.25);
                    color: #ffffff;
                }}
            """)
            self.btn_stop.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "stop"))
            self.btn_stop.setVisible(False)
            self.btn_row.addWidget(self.btn_stop)
        else:
            self.btn_stop = None

        if self.module.get("uninstall_cmd"):
            self.btn_uninstall = QPushButton("🗑 Uninstall")
            self.btn_uninstall.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.btn_uninstall.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_uninstall.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(244, 63, 94, 0.12);
                    border: 1px solid rgba(244, 63, 94, 0.35);
                    color: #fb7185;
                    border-radius: 6px;
                    padding: 6px 14px;
                    font-size: 12.5px;
                    outline: none;
                }}
                QPushButton:hover {{
                    background-color: rgba(244, 63, 94, 0.25);
                    border-color: {COLOR_RED};
                    color: #ffffff;
                }}
            """)
            self.btn_uninstall.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "uninstall"))
            self.btn_row.addWidget(self.btn_uninstall)
        else:
            self.btn_uninstall = None

        self.btn_row.addStretch()

        self.btn_info = QPushButton("ℹ Details")
        self.btn_info.setToolTip("Complete Module Specifications, Commands & Attribution")
        self.btn_info.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_info.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_info.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: 1px solid {COLOR_BORDER};
                border-radius: 6px;
                padding: 6px 14px;
                color: {COLOR_MUTED};
                font-size: 12px;
                font-weight: 500;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: {COLOR_CARD_HOVER};
                border-color: {COLOR_CYAN};
                color: {COLOR_TEXT};
            }}
        """)
        self.btn_info.clicked.connect(lambda: self.action_triggered.emit(self.module["id"], "info"))
        self.btn_row.addWidget(self.btn_info)

        layout.addLayout(self.btn_row)
        for btn in self.findChildren(QPushButton):
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.update_card_style()

    @staticmethod
    def _primary_btn_style() -> str:
        return f"""
            QPushButton {{
                background-color: {COLOR_ACCENT};
                border: 1px solid {COLOR_ACCENT};
                color: white;
                font-weight: bold;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12.5px;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: {COLOR_ACCENT_HOVER};
                border-color: {COLOR_ACCENT_HOVER};
            }}
        """

    @staticmethod
    def _secondary_btn_style() -> str:
        return f"""
            QPushButton {{
                background-color: rgba(255, 255, 255, 0.06);
                border: 1px solid {COLOR_BORDER};
                color: {COLOR_TEXT};
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12.5px;
                outline: none;
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.14);
                border-color: {COLOR_ACCENT};
            }}
        """

    def update_status(self, status: str, detail_text: str) -> None:
        """Update card badge, button visibility/labels, and status summary string."""
        self.status = status
        self.status_text = detail_text
        self.status_detail_lbl.setText(f"• Current: {detail_text}")
        is_doctor = self.module.get("id") == "doctor"

        if is_doctor or status == STATUS_INSTALLED:
            badge_text = " ✔ READY " if is_doctor else (" ✔ RUNNING " if self.module.get("stop_cmd") else " ✔ INSTALLED ")
            self.status_badge.setText(badge_text)
            self.status_badge.setStyleSheet(
                f"background-color: rgba(16, 185, 129, 0.2); color: {COLOR_GREEN}; border: 1px solid {COLOR_GREEN}; padding: 4px 10px; border-radius: 12px; font-size: 11px; font-weight: bold;"
            )
            if self.btn_install:
                self.btn_install.setText("⟳ Reinstall")
                self.btn_install.setStyleSheet(self._secondary_btn_style())
            if self.btn_uninstall:
                self.btn_uninstall.setVisible(True)
            if self.btn_launch:
                self.btn_launch.setVisible(True)
                self.btn_launch.setText("🚀 Run Audit" if is_doctor else "🚀 Open")
            if self.btn_stop:
                self.btn_stop.setVisible(True)
        elif status == STATUS_STOPPED:
            self.status_badge.setText(" ⏸ STOPPED ")
            self.status_badge.setStyleSheet(
                f"background-color: rgba(6, 182, 212, 0.15); color: {COLOR_CYAN}; border: 1px solid {COLOR_CYAN}; padding: 4px 10px; border-radius: 12px; font-size: 11px; font-weight: bold;"
            )
            if self.btn_install:
                self.btn_install.setText("⟳ Reinstall")
                self.btn_install.setStyleSheet(self._secondary_btn_style())
            if self.btn_uninstall:
                self.btn_uninstall.setVisible(True)
            if self.btn_launch:
                self.btn_launch.setVisible(True)
                self.btn_launch.setText("▶ Start & Open")
            if self.btn_stop:
                self.btn_stop.setVisible(False)
        elif status == STATUS_PARTIAL:
            self.status_badge.setText(" ⚠ PARTIAL ")
            self.status_badge.setStyleSheet(
                f"background-color: rgba(245, 158, 11, 0.2); color: {COLOR_YELLOW}; border: 1px solid {COLOR_YELLOW}; padding: 4px 10px; border-radius: 12px; font-size: 11px; font-weight: bold;"
            )
            if self.btn_install:
                self.btn_install.setText("⬇ Complete Install")
                self.btn_install.setStyleSheet(self._primary_btn_style())
            if self.btn_uninstall:
                self.btn_uninstall.setVisible(True)
            if self.btn_launch:
                self.btn_launch.setVisible(True)
                self.btn_launch.setText("▶ Start & Open" if self.module.get("start_cmd") else "🚀 Open")
            if self.btn_stop:
                self.btn_stop.setVisible(False)
        else:
            self.status_badge.setText(" ○ AVAILABLE ")
            self.status_badge.setStyleSheet(
                f"background-color: rgba(148, 163, 184, 0.15); color: {COLOR_MUTED}; border: 1px solid {COLOR_BORDER}; padding: 4px 10px; border-radius: 12px; font-size: 11px; font-weight: bold;"
            )
            if self.btn_install:
                self.btn_install.setText("⬇ Install")
                self.btn_install.setStyleSheet(self._primary_btn_style())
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
